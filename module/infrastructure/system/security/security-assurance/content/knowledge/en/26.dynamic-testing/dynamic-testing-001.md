# What is DAST

A multi-tenant document-processing SaaS platform deploys a new version of its search and data export API. The development team has already run unit tests, code reviews, and static analysis. After the service is deployed to staging, a testing tool sends HTTP requests to the running application, observing responses, cookies, headers, and indicators of unsafe input handling. The tool detects an endpoint returning overly detailed error information and a cookie missing a protective attribute required by policy. However, the tool does not automatically recognize that a tenant B account can use the export path to retrieve tenant A documents, because it lacks the two accounts, sample data, and corresponding business flow.

This example illustrates both the **value** and the **limitations** of **DAST**. It can help uncover signs of vulnerabilities in a running application without reading source code, yet reliability and coverage depend on the environment, endpoint scope, authenticated sessions, test data, tool configuration, and how reviewers verify findings.

**DAST** stands for **Dynamic Application Security Testing** — *security testing of an application by interacting with it while it is running*. DAST sends requests or performs actions like a client, observes responses and behavior, and analyzes whether the application exhibits symptoms of vulnerabilities or security policy violations. Many DAST tools operate in a **black-box** manner, meaning they do not require source code to run tests; some solutions combine credentials, API specifications, and architectural knowledge to increase coverage.

In the **SECURITY_SECURITY_ASSURANCE** module, DAST is an evidence-gathering method toward the goal of **evidence-based evaluation that a system meets security requirements and controls**. DAST results must be placed within the chain **risk → security requirement → control → test → evidence → finding/remediation → assurance decision**, rather than merely reporting how many alerts were raised.

## 1. What does DAST test?

DAST examines **observable behavior** at the interaction points of a live application or service. For a web application or API, DAST typically interacts over HTTP(S), sessions, forms, URLs, request bodies, headers, query parameters, or simulatable business workflows.

Questions DAST can help answer include:

- When receiving abnormal input, how does the application respond?
- Is there behavior indicating that data reaches a dangerous processing context?
- Does an endpoint expose debug information, configuration, versions, or unnecessary data?
- Are cookies and certain HTTP security headers configured according to policy?
- Do some endpoints allow unauthenticated access?
- Do sessions behave and get revoked as expected in the tested cases?
- Do the UI and APIs expose entry points outside the known inventory?
- Are controls operating on the tested environment's version and configuration?

The outcome of a test must be interpreted **within the bounds of the requests, sessions, data, and environment used**. For example, a single rejected request does not prove that every other unauthorized request is blocked.

### 1.1. DAST does not need source code, but it needs context

A scanner might observe that a request triggers a suspicious error message. However, to determine whether that is a real vulnerability or normal error handling, a reviewer may need to cross-check logs, configuration, source code, or business tests.

DAST does not have to be completely "blind" to the application. Teams typically provide:

- **Base URL** and the list of permitted hosts;
- **API specifications** such as OpenAPI to identify endpoints and parameters;
- **Test accounts** mapped by role, tenant, or scope;
- **Login workflows** and session maintenance mechanisms;
- **Test data** with clear ownership;
- **List of permitted functions** and allowed impact levels;
- **Security criteria** against which results are evaluated;
- **Version metadata** of the running artifact and configuration.

Context-enriched DAST remains dynamic testing because the primary evidence comes from the **behavior of the executing system**.

## 2. Comparing DAST with SAST, SCA, IAST, and pentesting

Security testing methods complement one another. Choosing the right technique depends on the type of risk to be evaluated.

| Method | What does it observe? | Strengths | Notable limitations |
| --- | --- | --- | --- |
| **SAST** (*Static Application Security Testing*) | Source code or static representation, without full application execution | Finds bug patterns early, pinpoints code locations; useful on PRs | May miss runtime behavior, real configuration, and business flows |
| **DAST** | Behavior of the running application through permitted entry points | Observes real responses and controls on exercised paths; does not necessarily need source | May miss hidden endpoints or complex business flows; hard to pinpoint root cause |
| **SCA** (*Software Composition Analysis*) | Components/dependencies and known advisories | Identifies vulnerable versions and supply-chain risks | Does not prove a dependency is exploitable or an app API is flawed |
| **IAST** (*Interactive Application Security Testing*) | In-app telemetry during execution combined with requests/tests | Adds code-path/dataflow context; can reduce observation gaps | Depends on instrumented runtime, traffic coverage, and operational overhead |
| **Manual penetration testing** | Attack scenarios and action chains designed by specialists within authorized scope | Discovers logic flaws, multi-condition combinations, and assesses real impact | Dependent on scope/time/skill; does not exhaustively verify every path |
| **Security integration/negative tests** | Specific scenarios proactively written by the team | Easy to verify permissions, tenants, and business rules with clear outputs | Covers only the scenarios explicitly designed |

**SAST cannot replace DAST, and vice versa.** SAST can trace dangerous data flows in code without knowing the deployment environment; DAST can observe headers, cookies, or error behavior without seeing every code branch; manual testing can uncover IDOR/BOLA from workflows a crawler cannot infer.

### 2.1. Example of the same requirement across multiple methods

**Requirement:** `SR-AUTH-017` — only authorized users may read a document; no cross-tenant access is permitted.

- **SAST:** detects repository calls lacking tenant context in identified modules; requires semantic review.
- **DAST:** sends a request from an unauthorized session to a known document of another tenant and observes the response, provided the scan has the right accounts and fixtures.
- **Integration test:** provisions two tenants, two users, and a document owned by tenant A; verifies user B receives neither metadata nor content via read, download, and export APIs.
- **Pentest:** inspects indirect paths such as share links, caches, workers, and permission combinations.
- **Assurance review:** synthesizes all evidence, checks missing scope, findings, and risk decisions.

A "DAST passed" result without tenant B credentials and tenant A test objects is **insufficient** to prove this requirement.

## 3. How does DAST work?

DAST typically consists of **application surface discovery**, **session context setup**, **passive inspection**, **sending active probes within authorized scope**, **response analysis**, followed by **triage and retesting**.

```mermaid
flowchart TD
    A["Scope, test authorization, and test data"] --> B["Identify target, version, API spec"]
    B --> C["Discover URLs / endpoints / workflows"]
    C --> D["Authenticate and maintain session/role"]
    D --> E["Passive observations"]
    E --> F["Policy-scoped active checks"]
    F --> G["Results, requests/responses, and coverage"]
    G --> H{"Is the finding substantiated?"}
    H -->|"Needs verification"| I["Triage / manual verification"]
    H -->|"Insufficient evidence"| J["Keep unknown or add targeted tests"]
    I --> K["Fix / mitigation / risk decision"]
    K --> L["Retest on exact version and environment"]
    L --> M["Evidence + release assurance"]
```

Not every scanner follows this exact sequence. For an API-only service, discovery may start from an OpenAPI specification rather than a crawler; for a single-page application, an automated browser may be needed; for services without a UI, API-level tests can provide better coverage than web page crawling.

### 3.1. Step 1 — Declare target and enforce scope

For example, the approved target is `https://staging.example.test` and APIs under `/api/documents/*`. The team must specify which domains, paths, methods, credentials, and request rates are permitted.

Scope should clearly state:

- Staging or production environment; owner and authorization approval;
- Passive/active testing level; rate and concurrency limits;
- Allowed URLs/hosts, redirects, and excluded external hosts;
- Endpoints that may create transactions, send emails, delete data, or incur costs;
- How test data, tenants, webhooks, queues, and downstream services are isolated;
- Points of contact and stop conditions if the system becomes unstable;
- How logs, reports, and collected sensitive data are managed.

**Do not run active scanning on systems without testing authorization or outside the approved scope.** Even a common scanner can cause significant state changes or load.

### 3.2. Step 2 — Discover the attack surface

The scanner needs to know the entry points. Discovery methods include:

- Following links from the UI;
- Parsing forms, parameters, JavaScript, and client-side routes;
- Importing an endpoint inventory or OpenAPI specification;
- Recording legitimate traffic from a browser/proxy;
- Providing workflows for authenticated functionality;
- Checking URLs or services sharing the same authentication mechanism.

A crawler will miss endpoints not linked from the UI, mobile-only APIs, or routes visible only to another role. If discovery is weak, a scan may report very few findings even when vulnerabilities exist.

### 3.3. Step 3 — Maintain authentication context

An unauthenticated DAST scan usually checks only public pages and APIs returning `401` or redirecting to login. Testing internal functionality requires test accounts with:

- Well-defined roles and permissions;
- Authorized account data;
- Valid sessions/cookies or tokens;
- A mechanism to refresh/renew sessions upon expiration;
- CSRF tokens or login workflows when required by the application;
- Rules to detect unexpected logouts;
- Isolated sessions when testing multiple roles/tenants.

If a scanner loses its session mid-scan, it may scan hundreds of login responses and still report "scan completed". You must inspect **authentication health** and actual coverage, not just job status.

### 3.4. Step 4 — Test and observe

The scanner records headers, cookies, responses, input-handling behavior, and anomalies. During active scanning, the tool sends mutated requests within permitted scope and compares results against a baseline. Sending mutated requests can alter data or load the system, so impact must be assessed beforehand.

### 3.5. Step 5 — Verify findings and preserve evidence

A useful finding requires: **endpoint, method, sanitized request/response, rule/plugin ID, timestamp, severity/confidence, session/role, service version, environment, and safe verification steps**.

An unusual error response may be caused by a WAF, rate limiter, application state, or missing fixture data; not every response difference means exploitation succeeded.

## 4. Passive scanning vs. active scanning

This distinction matters because **impact levels and approval requirements** differ.

| Aspect | Passive scanning | Active scanning |
| --- | --- | --- |
| Approach | Observes existing traffic/responses and analyzes characteristics | Proactively sends requests or mutates parameters to probe behavior |
| Example checks | Cookie attributes, security headers, error leakage in responses, data sent over HTTP | Input-handling behavior and endpoint anomalies |
| Application impact | Generally lower impact if only observing existing traffic | Can generate load, alter state, or trigger resource-intensive processing |
| Coverage | Dependent on observed traffic | Dependent on discovered endpoints, policy, and executed scenarios |
| Best suited for | Observation and response configuration checks | Verifying certain vulnerability classes on approved test systems |
| Limitations | Cannot detect issues requiring proactive mutated inputs | Has false positives/negatives and operational risks |

**Passive scan does not mean the entire discovery phase is passive**: a crawler still sends requests, and `GET` requests can cause side effects if an application is poorly designed. Distinguish **traffic collection itself** from **passive analysis** performed on that traffic.

### 4.1. Configuring impact levels by environment

- **Isolated test/staging environment:** can allow broader active checks with synthetic data.
- **Shared staging environment:** consider impact on other teams, queues, email sandboxes, and upstreams.
- **Production:** run only owner-approved checks; favor safe observation, strict rate caps, and stop controls. Some probes are unsuitable for automated execution.
- **Vendor systems:** testing scope is governed by contract and authorization; having a user account does not grant permission for active scanning.

**Rate, duration, and scope limits** are security controls of the testing process itself, not merely performance options.

## 5. What issue categories can DAST detect?

Specific capabilities depend on the tool, rulepack, and context provided. DAST is generally useful for signals at the web/API layer:

| Issue category | Signals or checks | Limitations to explain |
| --- | --- | --- |
| **Input handling / injection** | Abnormal responses when parameters are processed | Does not automatically prove all injection variants; needs careful triage |
| **Error information disclosure** | Stack traces, system details, or unnecessary data in responses | May be a debug environment setting not present in production |
| **HTTP headers** | Missing or misconfigured policy-required headers | Appropriate headers depend on content type and app flow |
| **Cookie/session settings** | `Secure`, `HttpOnly`, `SameSite` attributes and cookie scope | Requires browser, HTTPS, and session context |
| **Authentication workflows** | Unauthenticated endpoints returning protected content | Could be intentionally public resources |
| **TLS/certificate-related observations** | Connection configuration at tested endpoints | Scanner does not prove every internal hop enforces TLS properly |
| **Redirect and URL handling** | Unexpected redirects or abnormal URL processing | Must verify actual impact and URL policy |
| **Exposure of sensitive information** | Responses containing sensitive data in test cases | Does not prove all data types are protected |
| **Some misconfigurations** | Debug pages, diagnostic endpoints, accessible listings | Does not replace full configuration/IaC review |
| **Some authorization flaws** | Unauthorized requests with clear fixtures returning data | Generic scanners usually lack tenant/role logic for full coverage |

Issues such as **business logic authorization, multi-tenant isolation, race conditions, workflow abuse, server-side permissions, and asynchronous processing** typically require dedicated test cases or supplemental review. A "no findings" status from one tool does not guarantee all those categories are safe.

### 5.1. DAST does not guarantee SQL Injection detection

DAST can probe for abnormal SQL input handling, but accuracy depends on the endpoint, data, returned errors, query behavior, and controls. If no observable response difference occurs or the execution path is never reached, the scanner may miss it. SAST, query review, parameterized query tests, and negative tests provide stronger assurance.

### 5.2. DAST does not fully evaluate authorization on its own

An endpoint returning `200` for a logged-in account does not mean authorization is correct. For BOLA/IDOR, the scanner must know **which object belongs to whom** and **when access is unauthorized**. Without owner/tenant metadata, a tool cannot reliably distinguish a valid response from data leakage.

### 5.3. DAST and dependency vulnerabilities

If a dependency has a CVE whose vulnerable code path is never triggered during the scan, DAST may not see it. **SCA/SBOM** is better suited for matching versions against advisories; DAST can complement by verifying behavior within permitted scope. Conversely, SCA reporting an affected version does not by itself prove an endpoint is exploitable.

## 6. End-to-end example: DAST for a multi-tenant SaaS

Suppose `document-api` serves two tenants A and B, exposing:

- `POST /api/documents`: create a document;
- `GET /api/documents/{id}`: read metadata;
- `GET /api/documents/{id}/download`: download content;
- `POST /api/documents/export`: create an export job;
- `GET /api/exports/{id}`: track and retrieve export results;
- `GET /api/documents/search`: search;
- asynchronous worker and object storage.

Account `user-a` belongs to tenant A; `user-b` belongs to tenant B. Document `doc-a` belongs to A and `doc-b` belongs to B. Both accounts are **authorized test identities** operating on synthetic data.

### 6.1. Security objective and threat scenario

**Objective `OBJ-DATA-01`:** Prevent cross-tenant data disclosure.

**Threat scenario `RISK-AUTH-09`:** User B uses an object ID or export job ID belonging to A to read metadata, download a file, or retrieve export results because the API or worker fails to check object-level authorization.

**Security requirement `SR-AUTH-017`:**

> Every document read, download, and export path must verify that the authenticated principal is authorized for the target object and tenant; unauthorized requests must not return protected data.

### 6.2. Required tests

| Test ID | Session | Request or behavior | Expected outcome to verify |
| --- | --- | --- | --- |
| `TC-DAST-01` | User A | Read `doc-a` | Permitted access per policy |
| `TC-DAST-02` | Unauthenticated | Read `doc-a` | Denied per API contract |
| `TC-DAST-03` | User B | Read `doc-a` | Denied; no sensitive metadata exposed |
| `TC-DAST-04` | User B | Download `doc-a` content | Returns neither file nor usable retrieval URL |
| `TC-DAST-05` | User B | Create export containing `doc-a` | Denied or excludes unauthorized documents |
| `TC-DAST-06` | User B | View A's export job result | Unauthorized result inaccessible |
| `TC-DAST-07` | User A/B | Search same keyword and check cache | Never returns another tenant's results |
| `TC-DAST-08` | Revoked-privilege account | Attempt access after revocation event | Behavior conforms to defined revocation window |

These checks can be executed by an **automation harness** using dynamic requests, whereas a generic DAST scanner cannot synthesize them completely without test identities, fixtures, and expected logic. Document clearly which tests are scanner-generated and which are custom-designed.

### 6.3. Safe HTTP request example in an authorized environment

Illustrative example against a test service running at `http://localhost:8080`. Tokens are **synthetic data** for test accounts. Never send requests to live systems outside authorized scope.

```bash
# User A: read an object belonging to tenant A in the test fixture.
curl -i \
  -H "Authorization: Bearer $TEST_TOKEN_A" \
  "http://localhost:8080/api/documents/doc-a"

# User B: same object doc-a, must be denied per API contract.
curl -i \
  -H "Authorization: Bearer $TEST_TOKEN_B" \
  "http://localhost:8080/api/documents/doc-a"
```

Replace `doc-a` and tokens with valid fixtures in the test environment. If `doc-a` does not exist, receiving `404` in both cases proves nothing about authorization. A positive control is required: account A succeeds, account B is denied. A system may return `403` or `404` for unauthorized access; acceptance criteria must match the API contract and information-hiding policy.

### 6.4. Why status code alone is insufficient

Suppose user B's request returns `403`, yet the response body still includes document A's title or label. That can still be data disclosure. Conversely, returning `404` may be intentional if policy requires hiding object existence.

Tests must inspect **status, body, headers, generated URLs, side effects, audit events, and created resources** where applicable. If an export job is created asynchronously, checking only the initial `202 Accepted` response is insufficient: the test must follow the job to completion to confirm no unauthorized data was exported.

### 6.5. Synchronous and asynchronous paths

```mermaid
flowchart LR
    A["Test user A / tenant A"] --> G["API Gateway"]
    B["Test user B / tenant B"] --> G
    G --> API["Document API"]
    API --> DB[("Metadata DB")]
    API --> OBJ[("Object Storage")]
    API --> Q[("Export Queue")]
    Q --> W["Export Worker"]
    W --> OBJ
    API --> IDX[("Search Index / Cache")]
    W --> OUT[("Export Result")]
    OUT --> API
```

DAST at the API gateway observes external behavior, but deeper assurance requires knowing which identity the worker uses, how jobs are authorized, and what permissions apply to object storage. This is where **scripted DAST**, integration tests, security architecture reviews, and runtime configuration checks combine.

## 7. Scanning authenticated applications: common challenges

### 7.1. Session expiration skews coverage

If a session expires mid-scan, the tool may receive the login page for every endpoint and falsely conclude all paths were tested. Use an authorized session-check endpoint to monitor authentication state; if expired, renew safely or mark the scan as partial.

### 7.2. One account does not represent every role

Admins, staff, support, regular users, and service accounts hold different privileges. Define a role matrix and test per permission level. Never run a single admin account and claim authorization was verified: admins may legitimately access resources regular users cannot.

### 7.3. CSRF tokens and multi-step flows

Forms protected by CSRF tokens or session-specific nonces require valid workflows. If a scanner replays stale tokens, requests are rejected at the input gate and never reach the underlying logic. Distinguish **blocked by anti-CSRF** from **underlying functionality verified secure**.

### 7.4. MFA, CAPTCHA, and external identity providers

DAST needs organization-approved authentication mechanisms, such as test accounts with compatible auth flows or short-lived tokens issued by the test environment. Do not weaken or disable production controls just to make scanner login easier. If the test environment uses a special auth flow, document that results **do not cover the full production login flow**.

### 7.5. Tokens and secrets in reports

Scan logs and request/response traces may contain cookies, bearer tokens, personal data, and sensitive synthetic data. Protect scanner credentials, redact tokens before storing evidence, restrict report access, and enforce retention. Avoid committing production tokens in repository configs.

## 8. DAST for REST APIs, GraphQL, SPAs, and WebSockets

Traditional hyperlink-following DAST may be inadequate for modern architectures.

### 8.1. REST APIs

An API has no HTML pages for a crawler to follow. Use an **OpenAPI specification**, endpoint inventory, test data, and workflows. Reconcile spec completeness against actual routes: internal or deprecated endpoints might be undocumented.

Pay special attention to state-changing methods such as `POST`, `PUT`, `PATCH`, and `DELETE`. These require isolated test fixtures and cleanup plans; never run automated scans against real transactions.

### 8.2. GraphQL

Multiple operations share a single endpoint, so URL-based coverage metrics are misleading. Evaluate **operations, fields, resolvers, identities, objects, and access permissions**, including nested queries and resource limits. A scanner seeing `POST /graphql` does not mean every resolver was tested.

### 8.3. Single-page applications (SPAs)

Routes and requests may be dynamically generated by JavaScript. Tools with browser automation or traffic recording capture more entry points than static crawlers. Still, UI flows gated behind special interactions, feature flags, or specific roles can be missed.

### 8.4. WebSockets and non-standard HTTP protocols

Part of a workflow may use WebSockets, gRPC, or message queues. Not every web DAST scanner supports them fully. Evaluate tools by protocol and supplement with custom test harnesses or integration tests for paths the scanner cannot observe.

### 8.5. Undocumented APIs

Shadow APIs, legacy still-active endpoints, or mobile-client routes may be absent from the spec. Cross-checking **API gateway routes, service inventories, telemetry, and API specs** reveals gaps, though telemetry also has limits. DAST only tests entry points it knows or discovers.

## 9. Planning DAST with measurable coverage

A scan sending thousands of requests does not necessarily have good coverage. Define **test-scope coverage**, rather than equating URL counts with verified security requirements.

### 9.1. Illustrative coverage matrix

| Area | Priority | Included in scan? | Verification type | Gaps |
| --- | --- | --- | --- | --- |
| Login / session | High | Yes | Passive + workflow checks | Session revocation needs separate test |
| Metadata API | High | Yes | Active checks and negative authorization | Requires tenant A/B fixtures |
| Download URL | High | Partial | Response and URL lifetime checks | Sharing policy not yet tested |
| Export worker | Very high | Insufficient | Business workflow test | Scanner observes only initial request |
| Search/cache | High | Partial | Authenticated requests | Needs cross-tenant cache hit/miss check |
| Admin API | Very high | No | Role-specific test | Approved test account not yet provisioned |
| Public help pages | Low | Yes | Passive scan | Lower priority than data APIs |

State **the reason** an endpoint is excluded: out of scope, unsafe to scan, unsupported by scanner, or missing fixtures. Different reasons require different follow-up decisions.

### 9.2. Test data quality

Test data must represent the security objectives:

- At least one authorized object and one unauthorized object for authorization tests;
- Distinct roles matching policy;
- Synthetic sensitive documents/metadata to detect data exposure;
- Successful baseline workflows before testing prohibited workflows;
- Cleanable data that avoids irreversible side effects;
- Fixtures for expired tokens, revoked permissions, and in-flight jobs if targeted by tests.

If a scanner runs against an empty database, many endpoints return `404` and never execute core logic, causing false negatives in coverage conclusions.

### 9.3. Synthetic data and environment protection

Use test tenants, test email sinks, mocked downstreams where appropriate, dedicated storage, and proper quotas. If the test system connects to external services, ensure no data or requests leak beyond authorized boundaries.

## 10. Integrating DAST safely into CI/CD

DAST can operate at multiple tiers:

- **Smoke security checks:** short, low-impact checks verifying critical endpoints after deployment.
- **PR/preview environment scan:** tests changes in an isolated per-branch environment.
- **Nightly or scheduled deep scan:** broader scope on an environment built for active testing.
- **Pre-release scan:** ties results to a release candidate and policy gate.
- **Post-deploy verification:** safe checks confirming new artifacts/configs behave as expected.
- **Manual workflow testing:** scenarios hard to auto-discover, especially authorization and business logic.

Each tier must declare its **coverage and safety conditions**; never substitute a smoke scan for a deep scan.

### 10.1. Illustrative pipeline logic

```yaml
# Architectural pipeline pattern, not a runnable config for a specific CI product.
dynamic_security_testing:
  target:
    environment: "<approved-staging-environment>"
    release_id: "<release-id>"
    artifact_digest: "sha256:<digest>"
    base_url: "<approved-url>"
  prerequisites:
    - "authorized-scope-reviewed"
    - "test-accounts-and-fixtures-ready"
    - "data-reset-or-cleanup-defined"
    - "traffic-limits-approved"
    - "stop-contact-and-rollback-defined"
  discovery:
    api_spec_ref: "<openapi-ref>"
    authenticated_workflow_ref: "<workflow-ref>"
    allowed_paths: ["<allowed-paths>"]
    excluded_paths: ["<excluded-paths-with-reason>"]
  scans:
    passive: true
    active: "<enabled-only-if-authorized>"
    rate_limit: "<approved-limit>"
  evaluation:
    required_coverage: "<requirements-and-flows>"
    on_scan_failure: "BLOCK_OR_NEEDS_REVIEW"
    on_missing_authentication: "NEEDS_REVIEW"
    on_unaccepted_high_risk_finding: "BLOCK"
  evidence:
    scan_run_id: "<run-id>"
    policy_version: "<policy-version>"
    report_ref: "<report-ref>"
    retest_refs: ["<test-run-ids>"]
```

Do not place real tokens or passwords inside policy files. Secrets should be injected via the CI environment's credential manager with least privilege and short lifetimes, and kept out of logs/artifacts.

### 10.2. Release gates must distinguish four states

| Situation | Appropriate outcome |
| --- | --- |
| Scan covered required scope; no unresolved findings above threshold | Can `PASS` **for the specific DAST criteria** |
| Scanner errored, timed out, lost session, or ran partially | `INCOMPLETE` / `NEEDS_REVIEW`; never default to `PASS` |
| Confirmed high-risk finding remains unresolved | `BLOCK` per policy |
| Residual risk covered by properly authorized exception | `CONDITIONAL_APPROVAL` when policy allows, with expiry and compensating controls |

A gate may require **DAST + SAST + SCA + security regression + architecture review** before release. DAST is one source of evidence; passing one gate does not prove all security objectives are met.

### 10.3. Do not decouple scan results from artifacts

Suppose DAST scans staging running image digest `sha256:A`, while production deploys `sha256:B`. If B differs from A in relevant code or configuration, DAST evidence does not automatically apply to B. Ensure trustworthy build/promotion pipelines and verify release artifacts and environment configurations.

If scanning runs post-deploy, record the timestamp, running version, and any configuration changes during the scan. DAST results are not immutable properties of a repository; they depend on the **running state**.

## 11. How should a DAST finding be triaged?

Scanner output is a **finding candidate**. Follow-up triage verifies applicability and risk level.

### 11.1. Triage steps

1. Confirm endpoint/method, account, request/response, and environment are accurate.
2. Verify sensitive information is redacted in preserved evidence.
3. Review what signal the tool reported and how the rule/plugin works.
4. Distinguish application behavior from WAF/proxy, caching, rate limiting, or test data issues.
5. Determine impact on confidentiality, integrity, availability, and which users/tenants are affected.
6. Safely re-test using synthetic data within authorized scope.
7. Cross-check code, config, logs, or architecture review as needed.
8. Record `CONFIRMED`, `FALSE_POSITIVE`, `INCONCLUSIVE`, or appropriate status.
9. If risk exists, assign owner, priority, SLA, remediation, and retest.
10. Close only when remediation evidence covers the scope or a valid risk decision exists.

### 11.2. False positive, false negative, and unknown

- **False positive:** scanner alerted, but evidence-backed review proves the pattern causes no violation in scope.
- **False negative:** vulnerability exists in reality, but the scanner missed it.
- **Unknown/untested:** scanner did not test it or lacked data to conclude.

Never label `UNKNOWN` as `FALSE_POSITIVE` simply because reproduction failed. For findings requiring login or multi-step flows, missing test data easily causes incomplete assessments.

### 11.3. Finding vs. proof of exploitation

Some scanners rely on signatures, differential behavior, or heuristics. Results must be weighed against confidence levels; do not report a full system compromise when a tool only observed a suspicious error string.

At the same time, do not demand full weaponized exploitation proof before fixing clear findings. For obvious high-severity risks, technical evidence of vulnerable conditions can suffice to trigger remediation, containment, or urgent review per policy.

## 12. Remediation and re-verification after DAST

Every finding must link to a **security requirement**, **control to fix**, **artifact/config**, and **retest result**.

For example, a finding shows the metadata endpoint exposes detailed errors on invalid input:

- **Requirement:** do not disclose implementation details or sensitive data beyond necessary scope.
- **Finding:** error response contains internal details for a specific test request.
- **Suspected root cause:** exception handler exposes stack traces in HTTP responses under a specific config profile.
- **Fix:** adjust exception handling and config, retaining a correlation ID for internal investigation.
- **Test:** the original request now returns only a safe message; internal logs retain diagnostic detail without secrets.
- **Evidence:** PR/config version, test run, DAST retest, artifact digest, and deployment record.
- **Closure:** responsible reviewer evaluates results and confirms scope.

### 12.1. Distinguishing fix merged from verified remediation

| Milestone | Evidentiary value |
| --- | --- |
| PR created | A fix proposal exists |
| PR reviewed/merged | Source changed with review |
| CI build and tests pass | Specific criteria met in test environment |
| Retest on new artifact passes | Original symptom absent in test case |
| Artifact/config deployed | Change is present in target environment |
| Retest/verification on target scope completes | Basis to conclude remediation within scope |

If production still runs an older image, a clean staging DAST scan cannot auto-close the finding across production.

### 12.2. Pairing DAST with durable regression tests

When a scanner uncovers a reproducible vulnerability, add an **automated security regression test** capturing the exact failure condition. Purpose-built tests are more stable and explainable than expecting a generic crawler to repeat the exact discovery path.

DAST remains valuable for catching other issues or regressions outside written test cases.

## 13. DAST in threat modeling and security requirements

Select scan coverage based on **risk-driven requirements**, not merely a tool's default plugin set.

### 13.1. From risk to test objective

| Risk scenario | Security requirement | DAST/test objective | Required evidence |
| --- | --- | --- | --- |
| User reads another tenant's document | Object/tenant authorization | Cross-tenant check with A/B fixtures | Request, response, test identity, outcome |
| Token appears in logs/responses | Data protection and logging | Inspect responses and controlled test logs | Redacted trace, logging review |
| Session not revoked | Session management | Replay token/session after revocation event | Test run, expiration rules |
| Internal info leaked in errors | Error handling | Invalid input within scope | Response, config/version |
| Sensitive endpoint unprotected | Access control and least privilege | Send approved unauthorized requests | Auth matrix, request/response, audit event |
| Worker exports files without authz check | Background job authorization | Job creation and unauthorized output access flow | Job fixture, status, output verification |
| Vulnerable library processing input | Software supply chain | Safe authorized behavior test if applicable | SCA/advisory + regression; DAST supports partially |

If the security goal concerns cryptographic key controls or cloud IAM separation, web DAST is not the primary method. Assess configuration, key management, IAM, and architecture appropriately.

### 13.2. DAST is verification, not a substitute for an assurance argument

Passing `TC-DAST-03` supports the claim that one specific cross-tenant path is blocked. To claim all read, download, and export paths are protected, you must explain **why the tested endpoints and accounts represent the claimed scope** and identify unverified areas.

## 14. Collecting trustworthy DAST evidence

A report used for security assurance should answer: **Who tested? What was tested? How? With what results? On which version and environment? What was not tested?**

### 14.1. Scan run metadata

- `scan_run_id` and start/end timestamps;
- Target host, environment, asset, service, release, and artifact digest;
- Scanner name/version, rule/plugin set, and policy version;
- Endpoint, protocol, method, role, and tenant scope;
- Discovery method: crawler, API spec, traffic recording, scripted workflow;
- Authentication state and session health;
- Passive/active mode, limits, exclusions;
- Coverage results, scan errors, timeouts, and unassessed areas;
- Findings list with rule ID, severity/confidence, and triage status;
- Test results, retests, dispositions, and exception decisions;
- References to raw report, sanitized logs, and reviewer.

### 14.2. Illustrative assurance record template

```yaml
dast_assurance_record:
  service: "document-api"
  release_id: "<release-id>"
  environment: "<approved-staging>"
  artifact_digest: "sha256:<artifact-digest>"
  scan:
    id: "<scan-run-id>"
    scanner: "<name-and-version>"
    ruleset_version: "<policy-version>"
    started_at: "<UTC-timestamp>"
    completed_at: "<UTC-timestamp>"
    execution_status: "<complete|partial|failed>"
    target: "<authorized-target-url>"
    discovery:
      api_spec_ref: "<openapi-version>"
      workflow_ref: "<authenticated-workflow>"
    scope:
      allowed_paths: ["<path-pattern>"]
      excluded_paths: ["<path-and-reason>"]
      identities:
        - "test-user-tenant-a"
        - "test-user-tenant-b"
      methods: ["GET", "POST"]
    scan_modes: ["passive", "<active-if-authorized>"]
    safeguards:
      rate_limit: "<approved-value>"
      test_data_ref: "<isolated-fixture>"
      stop_conditions_ref: "<runbook-ref>"
    authentication:
      verified: "<true|false>"
      session_health_ref: "<result-ref>"
    coverage:
      endpoints_tested: "<list-or-report-ref>"
      requirements_covered: ["SR-AUTH-017", "SR-ERROR-02"]
      unknowns: ["<missing-coverage>"]
  findings:
    report_ref: "<redacted-findings-report>"
    confirmed: ["<finding-ids>"]
    untriaged: ["<finding-ids>"]
    false_positives_with_justification: ["<finding-ids>"]
  remediation:
    fix_refs: ["<PR-or-config>"]
    retest_run_ids: ["<retest-id>"]
    deployment_ref: "<deployment-evidence>"
  assurance_decision:
    status: "<pass|block|needs-review|conditional>"
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    limitations: ["<scope-and-test-limitations>"]
    residual_risk: "<description>"
```

This YAML template is an **illustrative governance model**, not a direct schema for a specific scanner. Placeholders are not existing evidence. In real usage, link to original evidence, protect tokens and test data, and preserve timestamps and access controls.

### 14.3. Ensuring trustworthiness and repeatability

Trustworthy evidence must be:

1. **Relevant:** directly supports the security requirement or claim.
2. **Traceable:** tied to scan run, rule, artifact/config, and test case.
3. **Reliable:** backed by appropriate fixtures, sessions, behavior verification, and test conditions.
4. **Current:** remains valid after code, config, identity, or workflow changes.
5. **Complete enough:** reflects scope and critical paths examined.
6. **Transparent:** exposes false positives, untriaged findings, coverage gaps, and exceptions.
7. **Protected:** logs/reports do not leak tokens, customer data, or sensitive details.

A dashboard screenshot showing "Success" is **insufficient** without knowing whether the scanner actually reached the required APIs.

## 15. Claim – Argument – Evidence for DAST

In security assurance, an **assurance case** links security claims to structured arguments and evidence.

### 15.1. Scoped claim

> **CLM-DAST-01:** The `document-api` release in the evaluated environment has completed approved dynamic testing for the in-scope APIs and workflows; findings exceeding policy thresholds have been resolved or covered by valid risk decisions.

This claim does **not** mean "no vulnerabilities exist" or "all business paths are secure."

### 15.2. Argument

- Target and artifact are accurately identified.
- Endpoint/workflow inventory is sourced validly and reconciled against critical scope.
- Authenticated sessions and fixtures suffice for required auth tests.
- Passive/active scans ran within safety limits with recorded logs.
- Findings are triaged with evidence; tool errors are not ignored.
- High-risk requirements such as cross-tenant authorization have dedicated tests where generic scanners fall short.
- Fixes are retested and verified on the exact version.
- Exclusions, unknowns, and residual risks are explicitly documented.

### 15.3. Evidence matrix

| Evidence ID | Document/artifact | What it supports | Limitations |
| --- | --- | --- | --- |
| `EV-DAST-01` | Approved test plan/scope | Objectives, authorization, and safety bounds | Does not prove the scan executed |
| `EV-DAST-02` | API inventory and auth workflow | Expected surface and access methods | Inventory may miss endpoints |
| `EV-DAST-03` | Scanner run, version, config, logs | Scan executed in a specific context | Covers only reached paths |
| `EV-DAST-04` | Coverage/authentication health | Scope and authenticated sessions used | Does not by itself prove correct behavior |
| `EV-DAST-05` | Findings and triage record | Risks detected/evaluated | Subject to FP/FN and untested areas |
| `EV-DAST-06` | Negative business tests | Specific unauthorized cases blocked | Does not represent every scenario |
| `EV-DAST-07` | Fix PR, config, retest run | Remediation for tested cases | Must be tied to artifact and environment |
| `EV-DAST-08` | Release/deployment evidence | Tested version corresponds to deployed release | Drift or older instances may exist |
| `EV-DAST-09` | Exception and risk approval | Basis for handling unmet criteria | Does not mean the vulnerability disappeared |

### 15.4. Traceability from requirement to release

```mermaid
flowchart LR
    O["Security objective"] --> R["Risk / threat"]
    R --> SR["Security requirement"]
    SR --> C["Control / implementation"]
    SR --> T["DAST and negative tests"]
    C --> T
    T --> EV["Scan run / response / evidence"]
    EV --> F["Finding + triage"]
    F --> X["Fix / risk decision / retest"]
    X --> DEC["Release assurance decision"]
```

Do not attach a generic "DAST report" link to a requirement and mark it satisfied. Specify the **concrete test case**, outcome, evaluated code/artifact, and untested paths.

## 16. Metrics for evaluating DAST quality

An effective program does not maximize alert volume. It demonstrates **meaningful coverage and evidence-backed risk reduction**.

| Metric | Question answered | Interpretation caveat |
| --- | --- | --- |
| **Target coverage** | How many in-scope services/releases were validly scanned? | "Scanned" does not mean thoroughly scanned |
| **Endpoint/operation coverage** | Were critical APIs, methods, and operations exercised? | Counting URLs misleads for GraphQL or workflows |
| **Authenticated coverage** | How many flows ran with valid sessions? | Sessions can expire silently |
| **Role/tenant coverage** | Which privilege partitions were tested? | One admin account does not cover standard users |
| **Scan completion rate** | How many runs finished without errors/timeouts/skips? | Job success can mask unparsed paths |
| **Confirmed finding rate** | Among triaged alerts, how many are real issues? | Review sampling may be biased |
| **Time to triage** | How long from finding to initial assessment? | Does not equal remediation |
| **Time to verified remediation** | How long from finding to retest + deployment evidence? | Do not substitute PR merge time |
| **False positive / suppression debt** | How many alerts are suppressed, why, and with what expiry? | Disabling rules artificially improves numbers |
| **High-risk coverage gaps** | Which critical requirements/flows remain untested? | Often the biggest risk despite a clean report |
| **Repeat findings** | Do fixed bugs recur across releases? | Requires regression tests and root-cause analysis |

A "0 vulnerabilities" metric may reflect a strong system, or failed login, missed endpoint discovery, or skipped scans. Always review alongside **coverage, scan status, exclusions, and evidence quality**.

## 17. Common pitfalls when using DAST

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Scanning only the login page and claiming "app tested" | Misses all internal business logic | Configure authentication and coverage checks |
| Running active scans on production without approval | Causes load, side effects, or data leakage | Scope, approval, rate limits, stop conditions |
| Treating every alert as a confirmed vulnerability | High false positives and misplaced priority | Evidence- and context-based triage |
| Treating "0 findings" as safe | Out-of-scope flaws and false negatives go unnoticed | Report coverage, unknowns, supplemental tests |
| Neglecting test accounts/fixtures | Scanner never reaches target flows | Role/tenant test identities and valid data |
| Using one admin account for all tests | Fails to verify user-level authorization | Role/tenant matrix and negative tests |
| Checking only HTTP status codes | Misses body data leaks or side effects | Inspect response content and state impacts |
| Treating every `404` as a passing IDOR test | Test object may simply not exist | Positive control confirming object existence |
| Scanning async endpoints and stopping at `202` | Worker and output remain untested | Follow workflow through to final result |
| Ignoring UI-less APIs | Shadow/internal APIs go untested | API spec, gateway inventory, traffic review |
| Scanner errors yet pipeline stays green | Missing evidence treated as passing | Fail closed or mark needs-review per policy |
| Reports storing real tokens/sessions | Creates a new vulnerability in evidence | Redaction, least privilege, retention |
| Applying staging results to a different production artifact | Claims unbound from released build | Digest/config verification |
| Closing findings on source fix without retesting | Risk may persist in running deployment | Scoped retest and deployment evidence |
| Using DAST instead of SAST/IAST/pentesting | Flaws requiring other techniques are missed | Combine methods per threat model |
| Not versioning scanner and rulepack | Cannot reproduce or compare results | Versioned scan config and audit trail |

## 18. DAST implementation workflow for a development team

### Step 1: Define security objectives and scope

Select target risks and requirements to prove, such as session protection, response data exposure, authorization, error handling, and API exposure. List services, environments, assets, and excluded endpoints.

### Step 2: Establish a safe environment

Ensure isolated test data, explicitly scoped accounts/tenants, cleanup mechanisms, rate limits, emergency contacts, and active testing policies. Ensure downstreams and vendors are unaffected outside scope.

### Step 3: Standardize API/workflow inventory

Gather OpenAPI specs, route inventories, and login flows. Reconcile against the running application to uncover gaps. Never assume a crawler discovers everything.

### Step 4: Configure the scanner and verify active sessions

Choose a technology-appropriate scanner, import specs where applicable, and run passive and policy-approved active checks. Verify the scanner reaches protected endpoints under valid identities.

### Step 5: Execute scans and record metadata

Record run ID, target, release, artifact/config, scanner version, ruleset, coverage, errors, and report. Do not save only a dashboard screenshot.

### Step 6: Triage and verify findings

Confirm risk, separating false positives, unknowns, and true findings. Assign owners, priorities, remediation plans, and SLA statuses.

### Step 7: Add business tests for remaining gaps

For multi-tenancy, exports, payments, approval workflows, and dynamic permissions, design fixture-backed negative tests. Use reviews, integration tests, or pentests where generic DAST is unsuitable.

### Step 8: Retest and bind to release

After fixing, rerun original test cases on the updated artifact/config; reconcile against target deployment for the release gate. Unresolved risks require time-bound exception approval and compensating controls.

### Step 9: Post-release monitoring and re-evaluation

When endpoints, roles, identity integrations, workers, API specs, or security configs change, update DAST workflows and test data. Review production escapes to improve coverage.

## 19. DAST checklist before accepting results

- [ ] Approved testing scope exists, including hosts, URLs, methods, environment, and time window.
- [ ] Passive/active levels are defined with rate limits, stop conditions, and responsible contacts.
- [ ] Authorized test data and accounts are used; no destructive out-of-scope testing is performed.
- [ ] Target release, artifact digest, and running configuration are identified.
- [ ] API/workflow inventory exists and critical endpoints are confirmed discovered.
- [ ] Authentication/session health is verified throughout the scan.
- [ ] Roles, tenants, admin/user boundaries, permission states, and authz flows are covered.
- [ ] Endpoints with side effects have dedicated fixtures, cleanup, and policies.
- [ ] API, SPA, GraphQL, async worker, or WebSocket flows are covered using appropriate methods.
- [ ] Scanner/ruleset versions and scan config are preserved.
- [ ] Scan errors, timeouts, and skips are not misread as clean results.
- [ ] Coverage and exclusions are documented with rationale.
- [ ] Findings are triaged; alerts are not equated with confirmed vulnerabilities.
- [ ] Negative tests exist for critical security requirements a crawler cannot infer.
- [ ] Findings requiring fixes have owners, priorities, remediation SLAs, and reproduction tests.
- [ ] Retesting on the exact artifact/config verifies changed behavior.
- [ ] Production and staging results are not conflated when versions or configs differ.
- [ ] Reports, tokens, logs, and responses are protected and properly redacted.
- [ ] Release gate distinguishes pass, incomplete, block, and conditional approval.
- [ ] Assurance claim states scope, evidence, limitations, and residual risk.

## 20. Scenario questions for application

### Scenario A: scanner reports zero vulnerabilities

DAST runs on staging and returns "0 findings." Log inspection shows all requests to `/api/documents/*` redirected to login. Can the team report that sensitive documents were tested?

**No.** The scanner never tested protected endpoint behavior under a valid session. Authentication must be configured and coverage evaluated; the accurate state for that scope is insufficient evidence.

### Scenario B: cross-tenant check using a non-existent document

Account B calls `GET /api/documents/doc-a` and gets `404`. The team concludes authorization works. What else must be checked?

Prove `doc-a` exists and user A can read it, then verify user B receives no data. If the document does not exist, `404` cannot distinguish proper authorization from missing fixture data.

### Scenario C: active scan could generate transactions

A scanner is configured to probe `POST /api/orders` on production and might place real orders. Is running it by default acceptable because the goal is security?

**No.** Scope approval, side-effect controls, environment, and test data protections are required. Prefer a test environment with synthetic transactions; never create unauthorized real orders.

### Scenario D: DAST flags a missing header

The scanner flags a missing HTTP security header on a JSON API. Is it automatically a Critical vulnerability?

**No.** Assess whether the header applies to that content type/flow, whether equivalent controls exist, and the technical consequence. A rule finding is a triage signal, not a substitute for risk assessment.

### Scenario E: SAST flags injection, DAST finds nothing

SAST traces data potentially reaching SQL execution; DAST finds nothing on tested requests. Can the SAST alert be closed?

**Not solely on negative DAST results.** The scanner may not have reached the vulnerable path, used the right input, or controls altered responses. Triage the code path, exploitation conditions, and add targeted tests.

### Scenario F: export worker processes after API returns 202

DAST sends an export request, receives `202 Accepted`, and reports no alerts. Is that enough to confirm export authorization?

**No.** Inspect the asynchronous job and result, worker identity, document permissions, and output access rights. Initial request status does not reflect the full workflow.

### Scenario G: report contains a bearer token

An automated DAST report stores request headers containing a broadly privileged test token. Is this only a documentation issue?

**No.** Tokens in reports can be reused while valid. Restrict token privileges, protect and redact reports, revoke/rotate exposed tokens, and fix the evidence collection pipeline.

### Scenario H: clean scan on staging, production runs a different image

Staging was scanned on image digest A, but production deployed digest B. Can scan A serve as direct evidence for B?

**Not automatically.** Prove differences do not affect tested conditions or run appropriate verification on the target artifact/config. Evidence must bind to the exact object of the claim.

### Scenario I: GraphQL API cannot be parsed by the current crawler

The scanner discovers only `/graphql`; the team reports 100% endpoint coverage. What does this conclusion mean?

**Very little.** One URL can back many operations and resolvers with distinct permissions and data. Measure coverage by operation, field, and role with an appropriate test harness, not URL count.

## 21. Conclusion

**DAST (Dynamic Application Security Testing)** is a method of **security testing based on the behavior of a running application**, typically by sending requests to web/API endpoints within authorized scope and observing responses. DAST helps identify issues at the client–server boundary, responses, sessions, web configurations, and input handling. It complements SAST, SCA, design reviews, integration tests, IAST, and penetration testing.

A credible DAST program needs more than a scanner: it requires **the right target version, authorized scope, suitable accounts and fixtures, stable sessions, safety guardrails, clear coverage metrics, evidence-based triage, and retesting on the fixed artifact**. Gaps—especially business logic, multi-tenant authorization, asynchronous flows, and undiscovered endpoints—must be documented and verified by other methods.

In **security assurance**, DAST results have value only when connected to **security requirements, controls, findings, remediation, evidence, and release decisions** with transparent limitations.

**DAST does not prove a system is "vulnerability-free"; it provides observable evidence of tested security behaviors within a defined scope, enabling informed engineering decisions and grounded software security improvements.**
