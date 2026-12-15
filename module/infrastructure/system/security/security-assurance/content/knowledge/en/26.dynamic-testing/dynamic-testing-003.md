# Web security scan – Scanning and verifying web application security with evidence

## Learning objectives

After this lesson, you will be able to:

- Explain **web security scanning** within **dynamic testing**, distinguishing passive scanning, active scanning, authenticated scanning, DAST, API security testing, and penetration testing.
- Define **assurance objectives, scope, and authorization** before sending test traffic, especially for systems with live data or state-changing operations.
- Inventory endpoints, hosts, API versions, roles, tenants, HTTP methods, input vectors, and trust boundaries to measure **true coverage** of a scan run.
- Select and bound tests for authentication/session, authorization, input/output, TLS, cookies, security headers, CORS, CSRF, file uploads, redirects, API business logic, and configuration.
- Understand automated scanner limitations: **false positives, false negatives, undiscovered routes, unexercised APIs, expired sessions, role-gated paths, WAFs, rate limits, and missing business context**.
- Organize the workflow **prepare → baseline → crawl/coverage → test → triage → remediation → retest → collect evidence → continuous assurance**.
- Design CI/CD quality gates, stop conditions, test account governance, log/traffic protection, scanner fault detection, and operational risk controls.
- Author verifiable requirements, test cases, report structures, and evidence registers traceable from **risk → requirement → control → scan/test → finding → fix → retest**.
- Apply examples with Java/Spring Boot, OpenAPI, OWASP ZAP (illustrative), and a multi-tenant case study yielding accurate PASS/FAIL/INCONCLUSIVE conclusions.

## 1. What is a web security scan?

A **web security scan** inspects a web application or API interactively over **HTTP/HTTPS and related runtime interfaces** to detect vulnerability indicators, security misconfigurations, or behaviors violating security requirements.

A scanner can:
- Send requests to authorized URLs/endpoints.
- Analyze responses, redirects, cookies, headers, and certificates.
- Collect forms, links, API routes, and input parameters.
- Observe reactions to safe test inputs in a controlled environment.
- Compare behavior across accounts/roles per the test plan.
- Generate findings with request/response evidence, confidence levels, and remediation guidance.

Scanning is a **verification method for operating controls**, not a security control itself. Within **SECURITY_SECURITY_ASSURANCE**, scanning has value only when results link to security objectives, threat scenarios, scope, deployed versions, test methods, and re-evaluable evidence.

> "Scan completed with zero critical findings" describes only one run within observed bounds; it **does not prove** the application is completely secure, that every endpoint was tested, or that all security objectives were met.

### Example

A Spring Boot service `report-api` exposes:
- `GET /api/reports/{id}` returning tenant-scoped report summaries.
- `POST /api/reports/export` creating an async export job.
- `GET /admin/audit` restricted to auditors.
- `POST /api/import` ingesting customer documents.
- `GET /actuator/health` providing operational status.

An unauthenticated scan may reach the home page and health endpoint and report zero high-severity findings. Yet it never exercised authenticated flows, admin endpoints, exports, tenant boundaries, file inputs, or download permissions. **Low coverage limits conclusions** even when the scan report looks "green."

## 2. Distinguishing web scanning from other security testing techniques

| Technique | What does it observe? | Strengths | Limitations |
| --- | --- | --- | --- |
| **DAST/web scan** | Running app behavior via accessible interfaces | Catches runtime/config/input-handling defects | Dependent on routes, identities, data, and scanner coverage |
| **Passive scan** | Analyzes existing traffic/responses | Typically lower side-effect risk than active | Does not proactively probe abnormal conditions |
| **Active scan** | Sends extra probe requests to find weaknesses | Tests behaviors absent from normal traffic | Can cause side effects or load if unbounded |
| **SAST** | Source, bytecode, or static patterns | Inspects code paths without deployment | False positives and limited runtime context |
| **SCA** | Dependency/package/advisory inventory | Finds known vulnerable components | Does not prove endpoint reachability/exploitability |
| **IAST** | Combines runtime instrumentation with test traffic | Adds execution-path context | Requires instrumentation and traffic coverage |
| **Manual security test** | Specific abuse cases and contexts | Tests business logic and object authorization | Demands expertise and deliberate design |
| **Penetration test** | Risk evaluation, attack paths, chaining in scope | Uncovers complex multi-step scenarios | Cannot replace continuous checks on every release |
| **Configuration review** | Effective gateway, IAM, TLS, runtime policies | Reveals control state outside app code | Requires evidence from the target environment |
| **Runtime monitoring** | Operational events and behaviors | Detects post-deployment activity | "No alerts" does not prove zero vulnerabilities |

A thorough web assessment combines **automated DAST + authenticated journeys + API contract tests + negative authorization tests + manual review**. Never apply the blanket term "scan" across techniques without stating scope and verification method.

## 3. First rule: scope and authorization to test

### 3.1. Scan only authorized assets

Before sending test traffic, obtain approval from the **system owner** or designated authority. Documentation/records should define:

- **Permitted** hostnames, schemes, ports, IP ranges, and environments.
- Included API routes/paths, redirect targets, and third-party integrations.
- Allowed test modes: passive, crawl, authenticated, active, bounded API fuzzing.
- **Prohibited** techniques: load stress, brute force, account lockout, destructive mutations, real transactions, third-party impact.
- Approved test accounts, roles, tenants, and test data.
- Maintenance windows and traffic/concurrency/rate/budget/time caps.
- Source IPs, user-agent/correlation headers, contacts, and on-call personnel.
- Storage, redaction, encryption, and retention rules for request/response evidence.
- Stop conditions, incident escalation, and rollback/recovery procedures.
- Staging/pre-production vs. production boundaries and differing constraints.

**`robots.txt`, sitemaps, route docs, and public URLs are not permission to scan.** Redirect target URLs are also not automatically in scope, particularly external partners or callback endpoints.

### 3.2. Safe testing rules

- Prefer staging environments **matching production security controls** while using synthetic data.
- For production, favor passive/limited verification and vetted test cases; require explicit approval for intrusive active probes.
- Never use payloads that delete data, process real payments, trigger bulk emails, or escalate privileges illegally.
- Configure quotas for requests/sessions, concurrency, timeouts, and payload sizes.
- Constrain crawling and forbid automatic redirect-following outside approved hosts/domains.
- Use dedicated test identities, tenants, and resources; avoid defaulting every scan to admin accounts.
- Attach scan run IDs / correlation IDs so Operations can distinguish authorized tests from real abuse.
- Abort immediately on rising 5xx rates, latency spikes, account lockouts, queue backlogs, unintended data mutations, or operational alerts.
- Maintain a containment runbook and active communication channel in case scanning causes disruption.

The objective is **verifying security without causing a testing-induced incident**.

## 4. Threat model and boundaries to scan

### 4.1. Reference architecture

~~~mermaid
flowchart LR
    B["Browser / mobile app"] --> WAF["CDN / WAF / Gateway"]
    WAF --> WEB["Web frontend"]
    WAF --> API["Spring Boot report-api"]
    API --> IDP["OIDC identity provider"]
    API --> DB["PostgreSQL tenant data"]
    API --> Q["Message queue"]
    Q --> JOB["Export worker"]
    JOB --> S["Object storage"]
    API --> LOG["Audit / SIEM"]
    ADMIN["Internal admin"] --> API
    VENDOR["Partner webhook"] --> API
    SCAN["Authorized web/API scanner"] -. "Selected scope" .-> WAF
~~~

In this diagram:
- Browsers, APIs, and the identity provider sit across distinct trust boundaries.
- Gateways may mask or alter response headers relative to the backend.
- APIs expose routes serving multiple roles.
- Workers execute asynchronous side effects invisible to an HTTP scanner.
- Storage download URLs enforce separate authorization and expiry rules.
- Webhooks carry dedicated signature and replay policies.
- Admin interfaces may be reachable only from private networks.
- Audit logging serves as both evidence and a protected asset.

### 4.2. Scans do not evaluate an entire workflow from one endpoint

A `POST /api/reports/export` request may pass the gateway, enqueue a job, and trigger worker data retrieval. Full authorization verification requires observing:
1. Was the request authenticated?
2. Does the principal hold `export` permission on the **specific report/tenant**?
3. Is a job created when access is denied?
4. Does the worker check scope, expiry, and permissions per policy?
5. Are exported files stored and downloaded with matching access controls?
6. Do audit events avoid leaking extra secrets or PII?
7. Do internal/batch paths bypass the HTTP gateway?

DAST can initiate and observe parts of the flow; remaining checkpoints require **integration testing, runtime inspection, and manual business-logic assessment**. Never claim a DAST PASS covers unmeasured downstream steps.

## 5. Web vulnerability classes to consider

| Category | Security objective | Verification approach |
| --- | --- | --- |
| **Authentication/session** | Only valid identities gain access | Token/cookie validation, expiry, logout, session rotation |
| **Authorization/IDOR/BOLA** | Actors act only on authorized resources | Cross-role, cross-tenant, object- and field-level negative tests |
| **Input validation** | Inputs cannot break business invariants | Type/range/length/schema/error behavior checks |
| **Injection** | Untrusted data cannot alter commands/queries | Controlled safe probes, code review, parameterized queries |
| **Output encoding/XSS** | Browsers never execute untrusted data | Contextual encoding, CSP, DOM testing |
| **CSRF** | State changes occur only via intended actions | Cross-site request checks, CSRF token/SameSite verification |
| **CORS** | Origin trust is not overly permissive | Preflight/credentialed origin policy tests |
| **Cookies/headers** | Protect sessions, transport, and browser boundaries | `Secure`/`HttpOnly`/`SameSite`, HSTS, frame policies |
| **TLS/certificate** | Transport enforces peer validation and strong versions | Effective TLS policy and handshake checks |
| **File upload** | Uploaded files cannot impact outside scope | Type/size/processing/storage policy tests |
| **Open redirect/SSRF** | Untrusted URLs cannot breach trust boundaries | Allowlists and controlled destination checks |
| **API misuse/abuse** | Quotas, authz, and rate limits enforced | Bounded stateful/rate tests |
| **Business logic** | Approval, balance, and ownership workflows cannot be bypassed | Manual abuse cases and integration tests |
| **Sensitive data exposure** | Responses, logs, and caches leak no sensitive data | Response contract/field tests, redaction checks |
| **Security misconfiguration** | Management/debug endpoints remain unexposed | Route enumeration and effective config checks |
| **Dependency risk** | No known vulnerable components left unaddressed | SCA/SBOM paired with runtime verification |
| **Availability** | Test traffic does not degrade the service | Rate caps, observability, stop conditions |

This is a **risk-oriented checklist**, not a guarantee that an automated scanner finds all of these issues.

## 6. Building an attack-surface inventory before scanning

### 6.1. Inventory inputs

- **Hosts:** DNS names, ports, TLS endpoints, redirects, virtual hosts.
- **Applications:** web frontends, REST/GraphQL APIs, WebSocket endpoints, management routes.
- **Methods:** GET/POST/PUT/PATCH/DELETE, and preflight OPTIONS where relevant.
- **Paths:** API versions, deprecated/legacy routes, internal/private endpoints in approved scope.
- **Parameters:** path, query, header, cookie, body, form, multipart.
- **Content types:** JSON, form URL-encoded, XML, protobuf, files, images, custom formats.
- **Identity contexts:** anonymous, customer, support, admin, machine identity.
- **Authorization contexts:** tenant A/B, owner/non-owner, approved/closed case, row/field access.
- **Data classes:** public, internal, customer confidential, regulated per policy.
- **Async behaviors:** job creation, notifications, object writes, webhook callbacks.
- **Dependencies:** IdP, external APIs, data stores, telemetry, caches, WAF.
- **Deployments:** region, environment, release digest, gateway route config.
- **Risk metadata:** Internet exposure, criticality, threat paths, past incidents/findings.

### 6.2. Discovery sources to reconcile

| Source | Provides | Risk of relying on it alone |
| --- | --- | --- |
| OpenAPI/Swagger contract | API paths, methods, schemas | Docs often miss legacy routes or authorization semantics |
| Gateway routing inventory | Deployed ingress routes | Internal/direct routes may bypass gateway |
| Source/controller mappings | Handlers and annotations | Does not prove deployment or exposure |
| Browser crawl | Links, forms, SPA navigation | Sees only routes visible to the logged-in role |
| Sitemaps/robots | Route hints | Not an authoritative ownership or permission source |
| Access logs/APM | Routes actually receiving traffic | Rarely used or unlogged routes are missed |
| Kubernetes/service mesh | Running workloads/routes | Does not express application API semantics |
| Product workflows | User journeys and protected actions | Does not uncover technical bugs on its own |
| Threat models/past findings | Sensitive assets and entry points | Can become outdated |

A scan reporting `100% crawled URLs` may still miss over half of protected APIs. "URLs visited" is not equivalent to "attack surface covered."

### 6.3. Coverage matrix

| Route/flow | Anonymous | Customer A | Customer B | Support | Admin |
| --- | --- | --- | --- | --- | --- |
| `GET /reports/{id}` | Deny | Own allow | Other deny | Scoped policy | Scoped policy |
| `POST /reports/export` | Deny | Own allow | Other deny | Case approval | Policy |
| `GET /admin/audit` | Deny | Deny | Deny | Deny | Allow |
| `POST /import` | Deny | Approved input | Tenant isolation | Limited | Controlled |
| `GET /actuator/health` | Minimal public status | Minimal | Minimal | Minimal | Minimal |

**This table is a sample acceptance matrix**, not scanner output. Claiming PASS requires execution evidence against the exact deployment and identities.

## 7. Passive scan and active scan

### 7.1. Passive scanning

A passive scanner inspects traffic passing through a proxy or collected responses **without injecting active probe payloads**. It suits:
- Header and cookie attribute checks.
- Redirect chains and caching directives.
- Information disclosure in responses.
- Certain server/software stack indicators.
- Basic form, session, and CSP cues.

Though less intrusive, passive scanning **is not zero-risk**: crawling, logging in, or walking through user journeys to generate traffic can still create real transactions, records, or session side effects. Test accounts and scope controls remain mandatory.

### 7.2. Active scanning

Active scanning sends mutated inputs/requests to probe weaknesses, potentially causing:
- High HTTP call volumes and service load.
- 4xx/5xx spikes and application error logs.
- Side effects on non-idempotent endpoints.
- Account lockouts, job creation, notification spam, or data mutation.
- WAF/rate-limit alerts and service disruption.

Classify endpoints into **safe-to-scan**, **requires-data-reset**, **manual-only**, and **excluded** before running. A scanner unaware of business semantics may invoke `DELETE /resources/{id}` or `POST /payments` if given credentials and an API spec.

### 7.3. Risk-based scan profiles

| Profile | Objective | Characteristics |
| --- | --- | --- |
| **Passive baseline** | Catch basic header/cookie/config flaws | Active probes disabled; crawl still bounded |
| **Authenticated discovery** | Cover protected user flows | Synthetic users/roles; session health checks |
| **Controlled active staging** | Deep technical checks within traffic budget | Snapshot/reset data; positive and negative cases |
| **API contract + authZ** | Test endpoint/verb/role/resource matrix | Request templates, trusted fixtures, deny cases |
| **Limited production verification** | Check specific live controls | Owner-approved allowlist, rate caps, stop conditions |
| **Manual high-risk review** | Business logic and complex authorization | Vetted test scripts, detailed evidence |

**Never assume an active production scan is safe** merely because a popular tool or "low" intensity mode was selected.

## 8. Authenticated scanning and session management

### 8.1. Why authentication coverage is hard

Modern web apps frequently rely on:
- OIDC/OAuth2 access tokens and refresh flows.
- Browser session cookies, `SameSite`, and CSRF controls.
- MFA and step-up verification.
- Short-lived tokens or device binding.
- API keys and service principals.
- Dynamic CSRF tokens and anti-automation defenses.
- Separate tenants, roles, and privileged workflows.

If a scanner gets logged out undetected, most requests turn into `401` or `302` to login. A report showing thousands of requests may have **scanned only the login page**.

### 8.2. Verifying authenticated context

An authenticated scan plan requires:
1. Dedicated test accounts in the target environment with constrained privileges.
2. Owner-approved token/session acquisition and refresh; never hardcode secrets in public configs.
3. Login/logout detection or explicit session validity checks.
4. Sentinel routes proving the user is authenticated within the intended tenant.
5. Avoiding a single admin account standing in for every role.
6. Genuine identity and provisioning rather than spoofing client headers.
7. Fixture mapping: tenant A/B reports, owned/non-owned resources, approved/unapproved cases.
8. Revocation/expiry handling; never keep `authenticated=true` after token expiry.
9. Secret/token redaction in scan reports and proxy histories.
10. Cleanup of test data and sessions on completion.

### 8.3. Session health sentinel

Example:
- Before scanning, invoke an authorized endpoint such as `GET /api/me`.
- Confirm the response reports the expected principal ID and tenant for the test account without exposing excess sensitive data.
- Re-check periodically or whenever `401/302` rates spike.
- If identity mismatches, the session expires, or the gateway redirects to the IdP, **pause and re-evaluate coverage**.
- Never fall back to an anonymous scan and mark protected routes PASS.

A session sentinel verifies identity state partially; it does not replace negative authorization tests.

### 8.4. Scanning by role and tenant

| Persona | Test resource | Expected behavior |
| --- | --- | --- |
| Anonymous | Customer report | Deny |
| Customer A | Own report A | Allow within scope |
| Customer A | Report B | Deny; no content leaked |
| Customer B | Report A | Deny |
| Support without case | Report A | Deny |
| Support approved for case A | Report A approved fields | Conditional allow |
| Admin in maintenance context | Audit endpoint | Allow per policy |
| Service identity | Admin HTTP route | Deny unless explicitly authorized |

If DAST runs solely as Customer A without a Report B fixture, it cannot verify cross-tenant isolation. Design test data first.

## 9. API scanning: REST, OpenAPI, and SPAs

### 9.1. API contracts do not replace discovery

OpenAPI describes paths, methods, and schemas to help scanners generate requests. Yet:
- Docs may omit deployed endpoints.
- Spec security schemes may diverge from runtime enforcement.
- OpenAPI rarely encodes fine-grained object ownership or role/case/tenant rules.
- State-changing endpoints require custom fixtures, preconditions, and cleanup.
- Async jobs cannot be evaluated purely from initial HTTP responses.
- GraphQL/WebSockets present different attack surfaces requiring matching plugins/tests.

Compare **OpenAPI against deployed gateway routes, controllers, and log inventories**, verifying each method runs under the proper authorization context.

### 9.2. Behaviors automated API scans often miss

Cases requiring manual or integration tests:
- `GET /reports/{id}`: BOLA/IDOR when swapping resource IDs across tenants.
- `PATCH /profiles/{id}`: mass assignment / field-level write control.
- `POST /reports/export`: authorization at submission time vs. worker execution time.
- `POST /webhooks/payment`: signature verification, replay protection, time windows.
- `POST /import`: file content/classification validation and async behavior.
- `POST /login/reset`: account enumeration, rate limits, abuse logic.
- `GET /files/{id}`: expiry, signed URLs, and download permissions.

Evaluate these via controlled requests/responses; never let an automated scanner trigger real payments, exports, or files.

### 9.3. SPAs and JavaScript-rendered routes

Traditional HTTP crawlers may see only `index.html` and static bundles. For SPAs:
- Use a test browser or browser-based spider in an authorized environment.
- Extract routes from the client router and observed network calls.
- Execute user journeys across each role.
- Record underlying API endpoints, not just DOM routes.
- Confirm logout/session expiration does not invalidate scan results.
- Keep crawls restricted from external analytics or third-party login domains outside scope.

If CSP, MFA, or CAPTCHA blocks a browser-based spider, record the limitation rather than assuming the scan completed.

## 10. Authentication, authorization, and business logic

### 10.1. Authentication tests

Verify against requirements:
- Missing, expired, and malformed tokens rejected.
- Issuer, audience, signature, and token type verified.
- Session rotation, expiration, and logout behave properly.
- Password recovery, MFA, and step-up checks cannot be bypassed.
- Login errors avoid leaking secrets or account existence beyond policy.
- Session cookies carry proper transport and browser attributes.

### 10.2. Authorization tests

A scanner might flag a potential IDOR, yet **cannot determine** whether customer A is allowed to view object B without business fixtures. Key test cases:
- User A reading/writing object A vs. object B.
- User A sending B's tenant header: must not escalate privileges.
- Support without an assigned case vs. with an approved case.
- Admin privileges derived from trusted identity; reject client-supplied `X-Role: admin`.
- Field-level redaction matching data classification.
- Deactivated/expired users, revoked roles, and expired delegated access.
- Export jobs after privilege revocation or ownership transfer.
- Cache serving another tenant's data.
- Concurrent requests and race conditions at sensitive boundaries.

### 10.3. Do not equate status codes with security

- `403` or `404` may both satisfy policy to conceal record existence.
- Responses can still leak sensitive headers, timing cues, resource names, or side effects.
- `200` is not inherently vulnerable if the actor is authorized and properly scoped.
- `401` on a protected route proves only an authN gate there, not authZ.
- `500` indicates a bug or unhandled error, not automatic exploitability.

Acceptance criteria must encompass **response bodies/fields, database/job side effects, logs, and authorization sources**, not HTTP status alone.

## 11. Input/output, browser security, and transport

### 11.1. Input handling and injection

Structure tests around:
- Data types, lengths, formats, ranges, nesting depth, Unicode/normalization.
- SQL/NoSQL/query/template handling.
- JSON/XML parsers and deserialization.
- File upload types/sizes/contents, storage paths, and processing.
- Outbound URL/webhook destinations and HTTP allowlists.
- Output encoding matching HTML, JavaScript, URL, and CSS contexts.
- Error responses omitting stack traces, SQL queries, internal hostnames, and secrets.

Probes must target **only in-scope assets with non-destructive payloads**. Scanners do not prove safety against all injection variants; pair with code reviews and threat-driven tests.

### 11.2. Cookies and response headers

| Control | Verification | Notes |
| --- | --- | --- |
| `Secure` cookie | Session cookies transmitted only over HTTPS per policy | Avoid sending over plaintext HTTP when confidentiality is required |
| `HttpOnly` | Restricts JavaScript access to session cookies | Does not alone prevent all XSS/CSRF |
| `SameSite` | Bounds cross-site cookie transmission | Tune for login and embedded flows |
| HSTS | Transport security policy for in-scope hosts | Check `max-age` and subdomain impact before enabling |
| CSP | Restricts executable/resource origins per design | CSP does not replace output encoding |
| Frame policy | Restricts embedding/clickjacking | Ensure policy fits legitimate app embedding |
| Cache-Control | Prevents caching sensitive responses improperly | Check gateway, CDN, and browser contexts |
| CORS | Allowlists origins, methods, headers, credentials | CORS is not server-side authorization |
| Referrer-Policy | Limits URL/metadata leakage | Does not replace data minimization |

Do not enforce one identical header baseline across all content types and endpoints when requirements differ; follow approved standards and scope.

### 11.3. CSRF

CSRF concerns state-changing operations when browsers automatically attach credentials such as session cookies. Verify:
- Which methods mutate state?
- Are CSRF tokens, `Origin`/`Referer` checks, `SameSite`, or equivalent mitigations enforced?
- Do APIs accepting JavaScript-attached `Authorization` bearer tokens face a different threat model than cookie auth?
- Do any `GET` endpoints trigger unexpected side effects?
- Are cross-origin iframes, forms, or upload paths exposed?
- Are missing or invalid CSRF tokens rejected with zero side effects?

A scanner seeing a CSRF token in a form does not verify enforcement unless a **controlled negative test** omits or corrupts it.

### 11.4. TLS and gateways

HTTP scans test only reachable routes/hosts in scope. TLS verification requires checking:
- Certificate chains, hostnames, and active protocols/ciphers against baseline.
- TLS across client→gateway, gateway→service, and service→dependency hops per threat model.
- HTTP→HTTPS redirects if required by policy.
- Absence of disabled certificate validation in HTTP clients or mTLS.
- Certificate expiry/revocation and automated monitoring.
- Avoiding "system-wide mTLS PASS" claims solely because a public endpoint uses HTTPS.

## 12. Safe scan design for state-changing endpoints

### 12.1. Endpoint risk classification

| Class | Example | Handling |
| --- | --- | --- |
| **Read-only low-impact** | Approved `GET /health` | Safe for passive / limited crawl |
| **Read with sensitive data** | `GET /reports/{id}` | Synthetic fixtures, role/tenant controls, redaction |
| **State-changing reversible** | `POST /test/items` | Sandbox/staging only with cleanup/reset |
| **State-changing high-impact** | `POST /payments`, `DELETE /accounts` | Exclude from automated active scan; vetted manual scripts only |
| **Async side effects** | `POST /export`, `POST /email/send` | Verify queues/storage/notifications and reset data |
| **Third-party integration** | Partner webhook/callback | Mock/sandbox providers; never scan live partners |
| **Resource-intensive** | Bulk import / report generation | Size/rate bounds and stop conditions |
| **Privileged management** | Admin/config endpoints | Explicit approval and dedicated accounts |

### 12.2. Stop conditions

Halt the scan immediately when:
- Synthetic targets show signs of real customer data outside fixtures.
- Latency, 5xx errors, queue depth, or CPU/memory exceed approved thresholds.
- Test accounts lock out en masse or emails/notifications escape the sandbox.
- WAF, IdP, or third parties flag an attack or open an incident.
- The scanner redirects outside approved scope.
- Sessions/identities mix up, drop, or hold unintended privileges.
- Data cleanup/recovery fails.
- A test produces unexpected, unexplained side effects.
- Any owner or on-call engineer requests a halt per runbook.

Use **authorized accounts, data, and environments**; no scan result justifies risking live system integrity or availability.

## 13. Web security scan workflow

### Step 1 – Define the assurance claim

Before running tools, formulate the claim:
- "Across the API routes/roles of release R, negative authorization scenarios have been verified."
- "Across gateway/hosts H, response security headers meet baseline B."
- "Authenticated user journeys in staging have scan evidence with documented coverage, limitations, and findings."
- "Finding F was fixed in artifact digest D and successfully retested."

These claims **differ**. A passive baseline does not prove authorization controls, and last year's pentest does not verify today's production release.

### Step 2 – Inventory and approve scope

Record hosts/paths/methods, environments/regions, identities/roles, tenant fixtures, traffic budget, excluded actions, start/end window, and escalation contacts. No approval means no scan.

### Step 3 – Prepare environment and data

- Staging mirroring production gateways, TLS, feature flags, authN/authZ, WAF, and rate limits.
- Synthetic data with clear owners, tenant A/B partitions, and authorized/unauthorized resources.
- Reset/snapshot mechanisms for state-changing workflows.
- Test accounts holding just enough privilege to reach protected routes.
- Observability: HTTP logs, request IDs, DB/job side effects, SIEM health signals.
- Vetted scanner configuration, pinned plugin versions, and reviewed rulesets.
- Agreed traffic caps and stop conditions.

### Step 4 – Baseline and discovery

- Capture request/response flows for approved user journeys.
- Run passive rules or in-scope crawlers.
- Record discovered routes, coverage gaps, and out-of-scope paths.
- Verify authenticated sessions remain valid after every phase.
- Reconcile discovered endpoints against OpenAPI, gateway routes, controllers, and product workflows.
- Cover missing critical routes with targeted tests rather than marking the scan complete.

### Step 5 – Risk-scoped active and negative tests

- Execute on **approved staging/sandbox** with data resets and traffic budgets.
- Prioritize tests tied to security requirements with clear acceptance criteria.
- Exercise negative authN/authZ/session/tenant paths.
- Bound probes to avoid DoS, brute force, destructive actions, and third-party side effects.
- Inspect backend/queue/storage state, not HTTP responses alone.
- Log scan config, identities, roles, environment, and build/deployment IDs.

### Step 6 – Triage results

- Classify findings: confirmed, suspected, false positive, not affected, duplicate, risk accepted/exception, or inconclusive.
- Verify technical evidence through controlled reproduction.
- Link findings to CWEs, security requirements, risks, assets, and routes.
- Rate severity by **impact, exploitability, exposure, and criticality**, not scanner scores alone.
- Document gaps caused by skipped tests, missing rules, or failed sessions.

### Step 7 – Remediate and retest

- Developers patch code, configuration, or dependencies.
- Confirm fixes land in the target commit, build, and deployment.
- Run regression and negative tests.
- Rescan the **exact route, role, and scenario** that failed.
- Check reverse proxy, gateway, and effective production configs.
- Close findings only when evidence meets acceptance criteria.

### Step 8 – Report and continuous assurance

- Store evidence securely; redact real sensitive data from traces.
- Report coverage, findings, severities, source health, false positives, limitations, and exceptions.
- Establish re-scan triggers on API, identity, tenant, data, third-party, or routing changes.
- Maintain release baselines to catch regressions without comparing raw finding counts across altered scopes without disclosure.

~~~mermaid
flowchart TD
    S["Authorized scope + claim"] --> B["Inventory + threat model"]
    B --> PREP["Synthetic data, roles, traffic limits"]
    PREP --> PASS["Passive baseline and route discovery"]
    PASS --> GAP{"Critical routes and personas covered?"}
    GAP -- "No" --> MANUAL["Additional authenticated journeys / manual cases"]
    MANUAL --> GAP
    GAP -- "Yes" --> ACTIVE["Controlled active / negative tests"]
    ACTIVE --> TRIAGE["Findings triage + evidence"]
    TRIAGE --> FIX{"Failure or gap?"}
    FIX -- "Yes" --> REM["Owner, remediation, exception where appropriate"]
    REM --> RETEST["Same scenario / deployed artifact retest"]
    RETEST --> TRIAGE
    FIX -- "No" --> CLAIM["Scoped assurance conclusion"]
    CLAIM --> MON["Change triggers, drift and next scan"]
    MON --> S
~~~

## 14. Illustrating safe OWASP ZAP usage

**OWASP ZAP** is a DAST/proxy tool for observing and testing web applications. Examples apply solely to **systems you are authorized to test**; `staging.example.test` is a placeholder domain that must be replaced with an approved test host.

Exact CLI flags depend on tool/image versions. In real deployments, pin tool versions, verify bundled docs for the approved version, secure workspaces/permissions, and validate outputs.

### 14.1. Baseline passive scan

~~~bash
# Example for an authorized staging web application.
# staging.example.test is a placeholder; replace with an approved host.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r zap-baseline.html \
  -J zap-baseline.json
~~~

Baseline jobs focus on **spidering/crawling and passive rules**; however, `GET` requests can still trigger side effects in poorly designed apps. Verify route classifications, rate/crawl caps, and redirect handling beforehand.

- Never run against unauthorized third-party websites.
- Never report a scan complete if the tool failed to crawl routes.
- Never hardcode authenticated cookies/tokens in commands or reports.
- Never allow scanners to follow redirects onto out-of-scope domains.
- Never upload reports containing raw customer data to public CI artifacts.

### 14.2. OpenAPI-driven API scan

~~~bash
# Run only when the API spec, endpoints, and methods are authorized in scope.
# API scanning can issue state-changing requests.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api.html \
  -J zap-api.json
~~~

**Warning:** API scans can run active checks and invoke state-mutating methods. Before running:
- Ensure the spec contains no out-of-scope production endpoints or third-party URLs.
- Isolate or disable high-impact operations like payments, user deletions, email dispatches, and live exports.
- Use synthetic accounts/data with cleanup.
- Enforce request budgets, stop conditions, and observability.
- Review rule selection and request generation for your pinned ZAP version.
- Never blindly scan all of production simply because an OpenAPI URL exists.

### 14.3. Collecting outputs alone does not justify PASS

Reports should record:
- Tool/version, script/profile/ruleset/config checksums.
- Scan ID, timestamps, run status/exit code.
- Authorized scope and discovered route set.
- Authenticated persona/session-health evidence.
- Counts of tested vs. excluded endpoints.
- Severity/confidence and raw/sanitized request/response references.
- Operational status, rate/timeout/failure logs.
- Reviewer, triage dispositions, and retest IDs.

An empty HTML findings report can be a **false negative caused by redirects to login**, offering zero assurance.

### 14.4. Do not suppress warnings by default

Baseline tools frequently emit low-severity warnings on headers/cookies. Suppress or ignore an alert only when:
- Valid rationale and an approved exception/scope exist.
- Equivalent controls are verified or the alert is proven a false positive with evidence.
- The entry tracks an ID, owner, expiry, and review trigger.
- Raw results remain preserved for audit.
- Wildcards are never used to hide new routes or critical requirements.

If tool output cannot be parsed or the scanner fails, the quality gate must report **INCONCLUSIVE/NOT_RUN or BLOCK per policy**, never PASS.

## 15. Examples of bounded manual inspection and HTTP observation

Below are illustrative **read-only** commands for test endpoints you own.

### 15.1. Headers, redirects, and cookies

~~~bash
# Observe status/headers without active exploitation probes.
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  https://staging.example.test/health
~~~

Do not equate `200` with security. Inspect CSP, HSTS, Cookie, Cache-Control, and redirect policies against the baseline for that route. If `Set-Cookie` leaks secrets into shared logs, apply redaction.

### 15.2. Authentication negative test

~~~bash
# When /api/me is designed as a protected endpoint:
# Send no credentials; expected result is denial per contract.
curl --silent --show-error \
  --output /dev/null \
  --write-out '%{http_code}\n' \
  https://staging.example.test/api/me
~~~

An appropriate HTTP status (e.g., `401` per contract) is only **one condition**; verify no data or side effects occur. Never run brute-force attempts or probe other users' accounts.

### 15.3. API contract and route inventory reconciliation

Sample verification mapping:
- `GET /api/me` (requires authentication).
- `GET /api/reports/{id}` (requires resource authorization).
- `POST /api/reports/export` (causes side effects; use fixtures and check queue).
- `GET /admin/audit` (role-bound; do not scan indiscriminately).
- `POST /api/import` (file input; requires sandboxing).
- `GET /actuator/health` (public minimal response per policy).

Simple observation commands do not verify token expiry, CSRF, CORS, or object-level authorization. Supplement with fixture-driven negative/integration tests.

## 16. Risk-based prioritization and finding triage

### 16.1. From scanner alert to risk scenario

A solid finding captures:
- **Affected asset:** service, URL/endpoint/role/region, release ID.
- **Weakness:** CWE or concrete technical description.
- **Observed behavior:** proving request/response or configuration.
- **Expected behavior:** security requirement/acceptance criteria.
- **Exploit prerequisites:** authentication, privileges, inputs, deployment conditions.
- **Business impact:** data, tenancy, operational, and user consequences.
- **Likelihood/exposure:** Internet/internal reachability, known exploitation if evidenced.
- **Confidence/limitations:** scanner signal, manual reproduction, coverage gaps.
- **Owner/remediation:** team, deadline, fix plan, verification method.

### 16.2. Tool severity is not full business risk

| Signal | Meaning | Limitation |
| --- | --- | --- |
| Scanner severity | Alert level per tool/rule | Lacks full business context |
| Scanner confidence | Tool's certainty in indicator | Does not prove real exploitability |
| CVSS/CWE | Weakness/severity classification where applicable | Does not calculate asset-specific risk alone |
| Exposure | Internet vs. internal reachability | Does not capture attacker privileges |
| Data class | Impact if data is leaked/altered | Requires knowing actual fields/tenants |
| Authenticated reachability | Which actors can reach the route | Does not rule out bypasses |
| Defense controls | WAF, authZ, validation, isolation | Counted only when verified effective |
| Existing exploit intel | Known exploitation / active campaigns | Must consider dates, sources, applicability |
| Business criticality | Business impact | Does not establish likelihood |

Never downgrade all "High" findings to "Low" solely because a WAF sits in front; run coverage and negative tests against direct, internal, and API paths as well.

### 16.3. Triage states

| State | When used | Required evidence |
| --- | --- | --- |
| **NEW** | Newly reported by scanner | Tool output/scope |
| **UNDER_REVIEW** | Pending verification | Assigned reviewer/task |
| **CONFIRMED** | Non-compliant behavior reproduced in scope | Request/response + acceptance criteria |
| **FALSE_POSITIVE** | Rule misfired in reality | Rationale and evidence |
| **NOT_APPLICABLE** | Flaw conditions absent in scope | Config/reachability/effective state proof |
| **DUPLICATE** | Same root cause/scope already tracked | Link to primary finding |
| **MITIGATED** | Risk reduced by a monitored control | Verified control evidence |
| **EXCEPTION_APPROVED** | Risk owner approved time-bound deviation | Approval, expiry, scope; technical gap remains |
| **FIXED_AWAITING_RETEST** | Code/config updated, awaiting verification | Build/deploy references |
| **VERIFIED_CLOSED** | Retest on actual state PASSED | Reproduced test + deployment evidence |
| **INCONCLUSIVE** | Insufficient scope, test, or source to decide | Documented gaps and next steps |

Distinct states should never be collapsed into "Resolved" while a technical finding persists.

## 17. False positives, false negatives, and coverage gaps

### 17.1. False positives

For example, a scanner flags a missing header on an endpoint with a specialized response mode, while the threat model and policy confirm the header does not apply. Review:
- Which rule ran, at what version, and under what risk context?
- Which route/response type was evaluated?
- Does the gateway inject the header downstream?
- Is there documented evidence for the exclusion/exception?
- Was the response checked in the right environment?

Never mark a finding `FALSE_POSITIVE` merely because it is noisy or hard to fix.

### 17.2. False negatives

A scanner reports zero issues, yet:
- Crawler saw only `/login`, skipping protected routes.
- Session expired after 5 minutes.
- Scanner failed to execute JavaScript in an SPA.
- OpenAPI spec omitted legacy routes.
- WAF blocked scanner traffic before it reached the backend.
- Test role lacked resource fixtures.
- Bypass occurred via a queue or internal endpoint outside scope.
- Scanner rules cannot detect business authorization defects.
- Vulnerable responses trigger only under specific data states.
- Scan timed out or ran partially while the pipeline marked it successful.

**No findings does not mean no vulnerabilities.** Every scan report must include "coverage and limitations."

### 17.3. Improving reliability

- Run synthetic vulnerable/negative fixtures in a lab to validate scanner/rule detection.
- Reconcile route inventories against actually visited routes, methods, and roles.
- Monitor session health and login state continuously.
- Test cross-tenant and cross-role behaviors outside generic scanners.
- Triangulate with SAST, SCA, config reviews, and manual testing.
- Scan exact release artifacts and record tool versions.
- Capture independent source-health and scan-completion signals.
- Keep failed tests and unreachable routes in the denominator rather than dropping them.
- Re-evaluate whenever routes, tenants, data types, identity flows, or third parties change.

## 18. Measuring web scan coverage accurately

Counting requests or URLs fails to convey assurance. A single URL can involve:
- Multiple HTTP methods.
- Multiple roles/tenants.
- Multiple resource ownership contexts.
- Multiple content types and request variations.
- Multiple allow/deny expectations.
- One or more downstream side effects.

### 18.1. Unit of measurement: scenario requirement

A **coverage obligation** can be modeled as:

`(service, route, method, role, tenant/resource context, expected behavior, deployment)`

Examples:
- Customer A + `GET /reports/{idA}` + own → allow only expected fields.
- Customer A + `GET /reports/{idB}` + foreign tenant → deny, no content.
- Anonymous + `GET /reports/{idA}` → deny.
- Support without case + `GET /reports/{idA}` → deny.
- Admin + `GET /admin/audit` → allow only approved audit fields.

### 18.2. Obligation classifications

| Status | Meaning | Counted as verified? |
| --- | --- | --- |
| **PASS_VERIFIED** | Tested exact release/scope, compliant behavior, fresh evidence | Yes |
| **FAIL_CONFIRMED** | Test observed non-compliant behavior | No |
| **NOT_RUN** | Not yet executed | No |
| **AUTH_FAILED** | Failed to establish expected persona/session | No |
| **INCONCLUSIVE** | Insufficient evidence or unclear result | No |
| **STALE_EVIDENCE** | Evidence belongs to an older version/deployment | No |
| **EXCLUDED_APPROVED** | Out of scope with approved rationale/authority | Reported separately; not PASS |
| **NOT_APPLICABLE_VERIFIED** | Scenario proven inapplicable with evidence | Reported separately; not mixed into PASS |
| **EXCEPTION_ACTIVE** | Conditional risk acceptance in effect | Does not convert technical status to PASS |

### 18.3. Two ratios to report separately

~~~text
Scenario execution coverage (%) =
  100 × scenarios actually executed with valid identity and evidence
        / eligible in-scope scenarios

Scenario assurance pass coverage (%) =
  100 × eligible scenarios with verified PASS
        / eligible in-scope scenarios

Eligible scenarios = defined in-scope obligations
    − verified not-applicable/excluded obligations

NOT_RUN, AUTH_FAILED, INCONCLUSIVE, STALE and FAILED
remain in the eligible denominator.
~~~

An executed scenario that FAILS increases execution coverage, **not pass coverage**. These are two separate metrics.

### 18.4. 50-scenario example

A release defines 50 in-scope scenarios, with 5 verified not-applicable via evidence-backed decisions. Eligible = 45:
- 29 `PASS_VERIFIED`.
- 5 `FAIL_CONFIRMED`.
- 4 `AUTH_FAILED`.
- 3 `NOT_RUN`.
- 2 `INCONCLUSIVE`.
- 2 `STALE_EVIDENCE`.

Execution coverage counts 29 PASS + 5 FAIL = **34** scenarios completed with valid test outcomes, or **34/45 ≈ 75.6% execution coverage**.

**Pass coverage = 29/45 ≈ 64.4%.**

Never drop the four `AUTH_FAILED` or two stale items from the denominator to inflate percentages. And if the underlying route/role inventory is incomplete, neither ratio represents the entire system.

### 18.5. Coverage breakdowns required

- Critical Internet-facing API methods.
- Privileged/admin routes.
- Sensitive data read/export/write paths.
- Cross-tenant/object authorization.
- State-changing/async workflows.
- New routes vs. legacy/deprecated routes.
- Region/environment/deployment partitions.
- Tool/source health and authentication success.
- Browser/SPA vs. REST/GraphQL/WebSocket interfaces.

A 95% overall dashboard missing cross-tenant checks on payment or report APIs is **insufficient** to pass security requirements.

## 19. Security requirements for a web security scan program

The IDs below are **educational examples**; real requirements must bind to organizational systems, risks, owners, SLAs, release policies, and acceptance criteria.

| ID | Verifiable requirement | Verification method/evidence |
| --- | --- | --- |
| **WS-REQ-01** | Every web/API scan must have authorized scope, owner, allowed methods, traffic budget, and stop conditions | Approval record + scan config |
| **WS-REQ-02** | Scope discovery must reconcile deployed routes against OpenAPI, gateway, and workflow inventories | Route reconciliation report |
| **WS-REQ-03** | Critical protected routes must have authenticated scenarios across applicable roles/tenants | Persona matrix + test execution |
| **WS-REQ-04** | Scanners must detect lost authentication/sessions and never count login redirects as tested protected routes | Session sentinel + negative tests |
| **WS-REQ-05** | Active scans must not execute destructive actions or out-of-scope third-party side effects | Scan profile, allow/deny list + cleanup |
| **WS-REQ-06** | Cross-tenant/object authorization must be tested using fixtures with known owners/non-owners | Manual/integration negative tests |
| **WS-REQ-07** | State-changing operations must verify data/job/storage side effects when testing authorization | Side-effect evidence + audit |
| **WS-REQ-08** | Tokens, sessions, secrets, and customer data must not enter reports/logs outside policy | Redaction checks + evidence access controls |
| **WS-REQ-09** | Tool/rule config, version, target environment, and artifact/deployment identity must be saved with results | Scan provenance record |
| **WS-REQ-10** | Coverage reports must list eligible scenarios, executed/PASS/FAIL/INCONCLUSIVE/NOT_RUN counts, and exclusions | Coverage calculator + review |
| **WS-REQ-11** | Scan timeouts, auth failures, missing routes, or unhealthy sources must never report PASS | Failure-injection unit/integration tests |
| **WS-REQ-12** | Confirmed critical findings must have owners, risk assessments, and remediation/retest plans | Finding register |
| **WS-REQ-13** | False positives/not-affected items must store rationale, reviewer, and evidence rather than bare rule suppression | Triage record |
| **WS-REQ-14** | Exceptions/risk acceptances must have authority, scope, expiry, and monitoring without marking technical findings fixed | Exception governance evidence |
| **WS-REQ-15** | Retests must run on exact deployed artifacts/configs/routes/personas and inspect side effects | Repro scenario + retest result |
| **WS-REQ-16** | Changes to trust boundaries, authN/authZ, data flows, API routes, or gateways must trigger risk-based re-scans | Change impact / CI triggers |
| **WS-REQ-17** | Production active scans require explicit approval and operational stop/rollback procedures | Authorization + on-call runbook |
| **WS-REQ-18** | Scanner/report credentials must be protected, rotated, and kept out of CI artifacts | Secret scanning, access review |
| **WS-REQ-19** | Release quality gates must block or escalate confirmed critical findings and high-risk coverage gaps per policy | Gate decision/audit |
| **WS-REQ-20** | Tool/source health must be verified; zero alerts never equates to zero vulnerabilities | Synthetic control checks |

### Traceability from a finding

~~~text
RISK-REPORT-01:
  Customer of tenant A might read tenant B's report
  -> OBJECTIVE: Customer data confidentiality and tenant isolation
  -> REQUIREMENT: WS-REQ-06; object/resource authorization
  -> CONTROL: Trusted principal + ReportAccessPolicy + scoped query
  -> TEST: Customer A requests report owned by tenant B
  -> EXPECTED: Deny; no report body and no export side effect
  -> SCAN/TEST: Authenticated DAST journey + integration negative test
  -> EVIDENCE: Persona, request/response, CI run, deployment digest
  -> FINDING: Cross-tenant data disclosed (if observed)
  -> REMEDIATION: Server-side ownership check / query scope
  -> RETEST: Same wrong-tenant scenario on fixed deployment
  -> ASSURANCE: PASS, FAIL or INCONCLUSIVE within stated scope
~~~

A single test request may yield evidence for multiple requirements, yet **each requirement carries distinct acceptance criteria**. Returning `403` does not satisfy logging requirements if no audit event is emitted.

## 20. Quality gates in CI/CD

### 20.1. Matching scans to pipeline stages

| Gate | Timing | Checks | Evidence preserved |
| --- | --- | --- | --- |
| Pull request | Source/config change | SAST, unit tests, authZ negative tests | Commit, test IDs, failures |
| CI build | New artifact | SCA, image scan, secret scan | Artifact digest, findings |
| Ephemeral staging | Post test deploy | Passive baseline + smoke security tests | Scan ID, scoped routes |
| Integration/security stage | Fixtures/sandbox ready | Authenticated DAST and API negative cases | Persona coverage, side effects |
| Release approval | Pre-promotion | Triage high-risk findings + coverage gaps | Gate decision and approved exceptions |
| Post-deploy verification | Target production release | Limited owner-approved controls | Actual runtime config/deploy ID |
| Periodic/risk-triggered | Risk/change/incident driven | Reassessment + DAST/manual scenarios | Updated evidence freshness |

Running DAST on staging does not prove production runs the **same artifact, configuration, and security boundaries**. Tie scan evidence to release promotion and supplement with runtime checks where required.

### 20.2. Gate inputs

- Authorized target list and approved scan profile.
- Expected routes, methods, roles, tenants, and scenarios.
- Login/session sentinel health.
- Tool versions, plugins, and rulesets.
- Artifact digest, deployment ID, and gateway policy version.
- Completed vs. failed scan phases.
- Findings with severity, confidence, triage state, and risk mapping.
- Coverage metrics and critical untested scenarios.
- Exception IDs, expiries, owners, and scope validation.
- Safe scan incident/side-effect observations.

### 20.3. Illustrative gate logic

~~~text
if not authorization_for_scope_is_valid:
    BLOCK_SCAN_AND_RELEASE_AS_REQUIRED

scan = execute_approved_profile()

if scan.failed or scan.auth_context_invalid:
    return INCONCLUSIVE_OR_BLOCK_BY_RELEASE_POLICY

if scan.critical_route_coverage_missing:
    return INCONCLUSIVE_OR_BLOCK_BY_RELEASE_POLICY

for finding in scan.confirmed_findings:
    if finding.fully_fixed_and_retested_on_release:
        continue
    if policy.hard_block_applies(finding):
        BLOCK_RELEASE
    elif trusted_exception_is_valid_and_controls_verified(finding):
        RECORD_CONDITIONAL_RISK_DECISION
    else:
        BLOCK_OR_ESCALATE_BY_POLICY

if scan.high_risk_scenarios_have_verified_FAIL:
    BLOCK_OR_ESCALATE_BY_POLICY

if scan.evidence_is_stale_or_scope_mismatch:
    return INCONCLUSIVE

continue_other_release_security_gates()
~~~

**Never use scanner exit code 0 as a system-wide PASS claim.** Exit code 0 may mean only that the binary ran or triggered no alerts above a threshold; it proves neither adequate coverage nor absence of business logic flaws.

### 20.4. Conditions required to declare PASS

- Scope and authorization are valid.
- Scanner/tool health and session health are verified.
- Expected critical scenarios actually ran.
- PASS results meet specific acceptance criteria.
- No failed or untested scenarios invalidate the claim.
- Artifact, deployment, and config match the evaluated release.
- Findings and exceptions are transparently governed.
- Evidence includes provenance/reviewer and follows storage rules.
- Limitations are disclosed and evaluated under policy.

**PASS is scoped**, never a blanket claim that software is secure under all conditions.

## 21. Java 17: calculating evidence-backed scenario assurance coverage

This illustrative aggregator enforces three principles:
- **Never treat an unobserved scenario as PASS**.
- Only observations matching `scenarioId + deploymentId` with fresh, non-empty evidence count toward executed/PASS.
- A scenario executed with **FAIL** counts toward execution coverage, never toward assurance PASS.

This is aggregation logic supporting evidence governance; it **does not replace DAST engines, test runners, risk owners, or validating report authenticity**.

### 21.1. Model and calculator

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class WebScanCoverageCalculator {

    public enum Status {
        PASS_VERIFIED,
        FAIL_CONFIRMED,
        NOT_RUN,
        AUTH_FAILED,
        INCONCLUSIVE,
        STALE_EVIDENCE
    }

    public record Scenario(
            String scenarioId,
            String deploymentId) {}

    public record Observation(
            String scenarioId,
            String deploymentId,
            Status status,
            Instant observedAt,
            String evidenceRef) {}

    private record Key(String scenarioId, String deploymentId) {}

    public record Report(
            int eligible,
            int executed,
            int passed,
            int failed,
            int unresolved,
            Double executionCoveragePercent,
            Double assurancePassPercent) {}

    public Report calculate(
            List<Scenario> eligibleScenarios,
            List<Observation> observations,
            Clock clock,
            Duration maxEvidenceAge) {

        Objects.requireNonNull(eligibleScenarios);
        Objects.requireNonNull(observations);
        Objects.requireNonNull(clock);
        Objects.requireNonNull(maxEvidenceAge);

        if (maxEvidenceAge.isZero() || maxEvidenceAge.isNegative()) {
            throw new IllegalArgumentException("maxEvidenceAge must be positive");
        }

        Set<Key> population = new HashSet<>();

        for (Scenario scenario : eligibleScenarios) {
            if (scenario == null || blank(scenario.scenarioId())
                    || blank(scenario.deploymentId())) {
                throw new IllegalArgumentException("Invalid scenario");
            }
            Key key = new Key(
                    scenario.scenarioId(), scenario.deploymentId());
            if (!population.add(key)) {
                throw new IllegalArgumentException("Duplicate scenario");
            }
        }

        Map<Key, Observation> byKey = new HashMap<>();
        for (Observation obs : observations) {
            if (obs == null || blank(obs.scenarioId())
                    || blank(obs.deploymentId()) || obs.status() == null) {
                throw new IllegalArgumentException("Invalid observation");
            }
            Key key = new Key(obs.scenarioId(), obs.deploymentId());

            if (!population.contains(key)) {
                throw new IllegalArgumentException(
                        "Observation outside expected scope");
            }
            if (byKey.putIfAbsent(key, obs) != null) {
                throw new IllegalArgumentException(
                        "Conflicting/duplicate observation");
            }
        }

        Instant now = clock.instant();
        Instant earliest = now.minus(maxEvidenceAge);
        int executed = 0;
        int passed = 0;
        int failed = 0;

        for (Key scenario : population) {
            Observation obs = byKey.get(scenario);
            if (obs == null) {
                continue;
            }

            boolean fresh = obs.observedAt() != null
                    && !obs.observedAt().isAfter(now)
                    && !obs.observedAt().isBefore(earliest);
            boolean hasEvidence = !blank(obs.evidenceRef());
            if (!fresh || !hasEvidence) {
                continue;
            }

            if (obs.status() == Status.PASS_VERIFIED) {
                executed++;
                passed++;
            } else if (obs.status() == Status.FAIL_CONFIRMED) {
                executed++;
                failed++;
            }
            // AUTH_FAILED, INCONCLUSIVE, and NOT_RUN are not counted
            // toward executed or assurance PASS.
        }

        int eligible = population.size();
        int unresolved = eligible - executed;
        Double executionPercent = eligible == 0
                ? null : (100.0 * executed / eligible);
        Double assurancePercent = eligible == 0
                ? null : (100.0 * passed / eligible);

        return new Report(eligible, executed, passed, failed,
                unresolved, executionPercent, assurancePercent);
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
~~~

### 21.2. JUnit 5: negative tests for metric integrity

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class WebScanCoverageCalculatorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-28T04:00:00Z");
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);
    private static final Duration MAX_AGE =
            Duration.ofHours(24);

    private final WebScanCoverageCalculator calculator =
            new WebScanCoverageCalculator();

    private WebScanCoverageCalculator.Scenario scenario(String id) {
        return new WebScanCoverageCalculator.Scenario(id, "deploy-17");
    }

    private WebScanCoverageCalculator.Observation observation(
            String id, WebScanCoverageCalculator.Status status,
            Instant observedAt, String evidence) {
        return new WebScanCoverageCalculator.Observation(
                id, "deploy-17", status, observedAt, evidence);
    }

    @Test
    void executedFailureDoesNotIncreasePassCoverage() {
        var result = calculator.calculate(
                List.of(scenario("OWN_READ"), scenario("CROSS_TENANT"),
                        scenario("ADMIN_DENY")),
                List.of(
                        observation("OWN_READ",
                                WebScanCoverageCalculator.Status.PASS_VERIFIED,
                                NOW, "EV-01"),
                        observation("CROSS_TENANT",
                                WebScanCoverageCalculator.Status.FAIL_CONFIRMED,
                                NOW, "EV-02"),
                        observation("ADMIN_DENY",
                                WebScanCoverageCalculator.Status.AUTH_FAILED,
                                NOW, "EV-03")),
                CLOCK, MAX_AGE);

        assertEquals(3, result.eligible());
        assertEquals(2, result.executed());
        assertEquals(1, result.passed());
        assertEquals(1, result.failed());
        assertEquals(1, result.unresolved());
        assertEquals(100.0 * 2 / 3,
                result.executionCoveragePercent(), 0.0001);
        assertEquals(100.0 / 3,
                result.assurancePassPercent(), 0.0001);
    }

    @Test
    void stalePassIsNotAccepted() {
        var result = calculator.calculate(
                List.of(scenario("OWN_READ")),
                List.of(observation(
                        "OWN_READ",
                        WebScanCoverageCalculator.Status.PASS_VERIFIED,
                        NOW.minus(Duration.ofDays(5)), "OLD-EVIDENCE")),
                CLOCK, MAX_AGE);

        assertEquals(0, result.passed());
        assertEquals(0, result.executed());
    }

    @Test
    void missingEvidenceCannotProducePass() {
        var result = calculator.calculate(
                List.of(scenario("CROSS_TENANT")),
                List.of(observation(
                        "CROSS_TENANT",
                        WebScanCoverageCalculator.Status.PASS_VERIFIED,
                        NOW, null)),
                CLOCK, MAX_AGE);

        assertEquals(0, result.passed());
    }

    @Test
    void wrongDeploymentMustNotInheritTestResult() {
        var wrongRelease = new WebScanCoverageCalculator.Observation(
                "OWN_READ", "deploy-18",
                WebScanCoverageCalculator.Status.PASS_VERIFIED,
                NOW, "EV-WRONG");

        assertThrows(IllegalArgumentException.class, () ->
                calculator.calculate(
                        List.of(scenario("OWN_READ")),
                        List.of(wrongRelease), CLOCK, MAX_AGE));
    }

    @Test
    void futureTimestampIsNotCurrentEvidence() {
        var result = calculator.calculate(
                List.of(scenario("OWN_READ")),
                List.of(observation(
                        "OWN_READ",
                        WebScanCoverageCalculator.Status.PASS_VERIFIED,
                        NOW.plusSeconds(3600), "EV-FUTURE")),
                CLOCK, MAX_AGE);

        assertEquals(0, result.passed());
    }

    @Test
    void duplicateScenarioIsRejected() {
        assertThrows(IllegalArgumentException.class, () ->
                calculator.calculate(
                        List.of(scenario("OWN_READ"),
                                scenario("OWN_READ")),
                        List.of(), CLOCK, MAX_AGE));
    }

    @Test
    void noEligibleScenariosIsNotOneHundredPercent() {
        var result = calculator.calculate(
                List.of(), List.of(), CLOCK, MAX_AGE);

        assertEquals(0, result.eligible());
        assertNull(result.assurancePassPercent());
        assertNull(result.executionCoveragePercent());
    }
}
~~~

### 21.3. Limitations of the example

- The program accepts `PASS_VERIFIED` from an external source without validating request/response signatures or proofs itself. Real systems must verify tool identity, authorized scope, test correctness, integrity, and approval.
- `maxEvidenceAge` is an illustrative rule; refreshes and invalidations should follow **change triggers**, not TTL alone.
- The obligation list must derive from a reconciled route/role/tenant inventory; missing routes artificially inflate ratios.
- A tool may issue requests without exercising negative authZ; PASS counts only when **dedicated acceptance criteria** are checked.
- Exclusions/`NOT_APPLICABLE` items require independent decisions/evidence before building `eligibleScenarios`.
- Duplicate observations in the same snapshot are rejected to avoid cherry-picking the "greenest" run; upstream pipelines must resolve historical runs, conflicting sources, and versioning.
- These tests verify only **aggregation logic**; they do not substitute for executing DAST/MockMvc/HTTP integration tests.

## 22. Web scan evidence register

A record can be serialized in YAML for governance and traceability, provided access/integrity are protected and secrets are never embedded.

### 22.1. YAML template

Values inside `<...>` are **placeholders**, not real results.

~~~yaml
assessment_id: WEB-SCAN-003
module: SECURITY_SECURITY_ASSURANCE
topic: Web security scan
service: report-platform
assessment:
  stage: pre-release-staging
  assessed_at: "<ISO_8601_UTC>"
  reviewer: "<AUTHORIZED_REVIEWER>"
  objective_ids: ["<SECURITY_OBJECTIVES>"]
  risk_ids: ["<RISK_IDS>"]
authorization:
  approval_ref: "<APPROVED_SCAN_AUTHORIZATION>"
  owner: "<SYSTEM_OWNER>"
  valid_window: "<APPROVED_TIME_WINDOW>"
  permitted_profile: "passive-and-scoped-authenticated"
  allowed_targets: ["<STAGING_HOSTS_AND_PORTS>"]
  excluded_actions:
    - "real-payment"
    - "account-deletion"
    - "third-party-callback"
  traffic_budget_ref: "<RATE_CONCURRENCY_LIMITS>"
  stop_runbook_ref: "<OPS_STOP_PROCEDURE>"
target:
  environment: staging
  regions: ["<REGIONS>"]
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<DEPLOYED_IMAGE_OR_JAR_DIGEST>"
  deployment_id: "<DEPLOYMENT_ID>"
  gateway_policy_version: "<GATEWAY_POLICY_VERSION>"
inventory:
  expected_routes_ref: "<ROUTE_METHOD_INVENTORY>"
  openapi_ref: "<APPROVED_OPENAPI_DOCUMENT>"
  personas_ref: "<ROLE_AND_TENANT_TEST_FIXTURES>"
  reconciliation_ref: "<COVERAGE_DIFF_REPORT>"
scan_tool:
  product: "OWASP ZAP"
  version: "<PINNED_VERSION>"
  profile_ref: "<SCAN_POLICY_AND_RULE_SET>"
  run_id: "<CI_OR_SCAN_RUN>"
  started_at: "<ISO_8601_UTC>"
  completed_at: "<ISO_8601_UTC>"
  exit_status: "<RUN_STATUS>"
  scanner_health: "<HEALTH_CHECK_RESULT>"
  auth_session_health: "<LOGIN_STATE_SENTINEL>"
coverage:
  metric_version: "1.0"
  unit: "route-method-persona-resource-context-deployment"
  eligible_scenarios: 45
  executed_valid: 34
  verified_pass: 29
  confirmed_fail: 5
  auth_failed: 4
  not_run: 3
  inconclusive: 2
  stale: 2
  excluded_verified_not_applicable: 5
  execution_percent: 75.56
  assurance_pass_percent: 64.44
  high_risk_uncovered: ["<SCENARIO_IDS>"]
results:
  sanitized_report_ref: "<PROTECTED_SCAN_REPORT>"
  raw_report_ref: "<RESTRICTED_RAW_EVIDENCE>"
  findings: ["<FINDING_IDS>"]
  manual_tests: ["<NEGATIVE_AUTHORIZATION_TESTS>"]
  operational_side_effects_ref: "<STAGING_JOB_STORAGE_AUDIT_CHECKS>"
decisions:
  result: "<PASS_FAIL_INCONCLUSIVE>"
  exception_refs: ["<ACTIVE_EXCEPTIONS_IF_ANY>"]
  limitations:
    - "<UNSCANNED_LEGACY_ROUTES>"
    - "<UNSUPPORTED_BROWSER_OR_API_BEHAVIOR>"
    - "<MISSING_ROLE_OR_TENANT_CONTEXT>"
reassessment_triggers:
  - "New API method, role, tenant or sensitive field"
  - "Identity/session/authorization control changed"
  - "Gateway, WAF, TLS or deployment routing changed"
  - "New incident, risk or finding"
  - "Scanner source/rule/coverage failure"
~~~

In this example record, numbers 45/34/29 come from Section 18; **they are not real outputs**. `decisions.result` must derive from policy acceptance and evidence; incomplete coverage must never be labeled PASS just because the tool exited.

### 22.2. Per-finding evidence

| Field | What to record |
| --- | --- |
| Finding ID | Stable ID linked to scanner alert |
| Route/method/persona | Exact context |
| Environment/deployment/digest | Evaluated release |
| Expected behavior | Security requirement/acceptance |
| Observed behavior | Verified deviation |
| Request reference | Sanitized, redacted, protected |
| Response reference | Status/body/headers without leaking secrets |
| Side-effect observation | DB/job/storage/audit checks where relevant |
| Tool/version/rule | Discovery source |
| Risk/context | Severity, exposure, impact, confidence |
| Finding owner | Team responsible for remediation |
| Remediation reference | PR, change, feature flag, or config |
| Retest result | Run on updated artifact/deployment |
| Reviewer/time | Who confirmed and when |
| Exception/risk | Only if an authorized decision exists |

### 22.3. Evidence privacy and secret hygiene

Proxy/DAST tools frequently capture:
- Authorization headers, cookies, and CSRF tokens.
- Query parameters holding PII or sensitive URLs.
- Request/response bodies containing customer records.
- Webhook signatures and signed URLs.
- Internal hostnames, API keys, and session IDs.

Protect evidence by:
- Using synthetic fixtures wherever possible.
- Redacting at collection time and securing raw reports when retention is required.
- Running identity/secret scans on generated reports.
- Enforcing encryption, access controls, access auditing, and retention policies.
- Never posting raw scan logs in public PR comments.
- Keeping credentials out of shell commands, committed configs, and CI stdout.
- Having a purge/revoke procedure if real credentials or data are accidentally captured.

## 23. Remediation, retest, exceptions, and continuous assurance

### 23.1. Remediation workflow

1. Triage finding against risk, requirement, and owner.
2. Reproduce safely via a test in a controlled environment.
3. Identify root cause: authorization, schema, output encoding, configuration, or dependency.
4. Patch via reviewed code/config/change record.
5. Execute regression, unit, integration, and negative security tests.
6. Deploy fixed artifact to test environment.
7. **Retest the exact failing scenario**, including responses and side effects.
8. Verify production/admission context per release policy.
9. Save evidence, reviewer sign-off, and update finding state when criteria are met.
10. Monitor for future changes and regressions.

### 23.2. Retesting is not "re-scanning and seeing no alert"

If an earlier scan caught a cross-tenant data leak, but a follow-up scan ran anonymously:
- The alert vanishes because the scanner never entered the protected endpoint.
- There is zero proof of a fix.
- The finding must stay **OPEN or INCONCLUSIVE**, never `VERIFIED_CLOSED`.

Repeat the exact user A → report B test on the **fixed deployment** with fixtures and side-effect checks, or apply an assessor-accepted verification method with equivalent coverage.

### 23.3. Exceptions and compensating controls

When a timely fix is infeasible:
- Assess risk based on real exploit path, business impact, and exposure.
- Evaluate disabling the route, tightening authZ, network segmentation, feature flags, WAF rules, or narrowing scope.
- Verify controls with negative/bypass tests; a gateway WAF does not protect direct internal API or queue paths.
- Request risk-owner exception approval **with scope, expiration, conditions, monitoring, and remediation milestones** if permitted by policy.
- Keep technical finding state separate; never mark it fixed.
- Reassess on new exploits, route/tenant changes, mitigation drift, exception expiry, or patch availability.

### 23.4. Risk-driven scan cadence

No single cadence fits all applications. Combine:
- PR/CI negative tests for code and authZ logic.
- Staging DAST on deployed release candidates.
- Periodic baselines on approved production scope.
- Event-driven scans when adding endpoints, auth flows, tenants, sensitive fields, or gateway/WAF changes.
- Risk-triggered verification following incidents, advisories, or active exploits.
- Targeted retests immediately after remediation.

**Every new scan must record scope, tool version, ruleset, artifact, evidence freshness, and changes since the last run**, avoiding raw alert-count comparisons across unlike runs.

### 23.5. What should dashboards measure?

| Metric | Surfaces | Limitation |
| --- | --- | --- |
| % critical scenarios verified PASS | Fulfillment of key requirements | Depends on inventory and valid acceptance criteria |
| % eligible scenarios executed | Test breadth executed | Failures also raise execution rate |
| Auth success/session health | Whether protected routes were truly scanned | Valid login does not equal valid authZ |
| Undiscovered routes | Coverage gaps | Inventory itself may miss paths |
| Confirmed critical/high findings | Risk remediation urgency | Tool severity does not equal full risk |
| Open finding age / overdue retests | Remediation debt | Closed tickets do not equal verified fixes |
| Active/expiring exceptions | Conditional risk acceptance | Not a technical PASS |
| Tool/scanner outages/timeouts | False-green risk | Requires independent source health |
| False-positive rate by rule | Tuning and triage quality | Must not conceal real vulnerabilities |
| Evidence freshness/validity | Claim trustworthiness | Fresh evidence can still cover wrong scope |
| High-risk untested paths | More critical than average pass rate | Needs owners and plans |
| Unintended side effects | Operational scan safety | Needs monitoring and stop runbooks |

Avoid "0 findings" KPIs that incentivize disabling rules or narrowing coverage. Balance **risk, completeness, verified outcomes, and remediation**.

## 24. Case study – Scanning a multi-tenant financial reporting platform

### 24.1. Context

A Java/Spring Boot platform operates:
- React SPA calling `report-api` behind an API gateway/WAF.
- OIDC identity provider.
- PostgreSQL storing tenant-partitioned reports.
- Kafka handling export jobs with a worker writing to object storage.
- Signed download URLs.
- `/admin/audit` and a legacy export route.
- CI/CD deploying container image digests across two Kubernetes regions.
- A DAST tool run against staging for every release candidate.

QA receives a report stating:
> "DAST scan completed with zero High/Critical findings. Release passed the security gate."

Closer inspection reveals:
1. The scanner ran anonymously, repeatedly hitting `302` redirects to login.
2. OpenAPI listed only `/api/v2`, omitting `/api/v1/legacy-export`.
3. No tenant B fixture user existed, preventing BOLA testing.
4. The Support role could view reports outside approved cases.
5. The export endpoint returned `202 Accepted` before the worker checked permissions; no side-effect tests existed.
6. The WAF blocked numerous test requests, leaving internal service paths untested.
7. One region ran an older image with differing configuration.
8. Scan reports preserved test-account `Authorization` headers in unprotected CI artifacts.

**Initial conclusion:** does not qualify for security assurance PASS. There are **coverage gaps, identity/session failures, potential authorization flaws, and evidence hygiene issues**, despite zero scanner alerts.

### 24.2. Security objectives

| Objective | Risk scenario | Illustrative requirement |
| --- | --- | --- |
| Tenant isolation | Customer A reads report B | WS-REQ-06, object-level authZ |
| Support least privilege | Support reads out-of-case report | Case authorization and expiry |
| Async export integrity | Job still runs despite deny/revoke | Side-effect/worker authorization |
| Sensitive data protection | Reports/headers exposed | Field allowlist + secret redaction |
| Release assurance | Scanner hit wrong scope/deployment | WS-REQ-09/10/15 |
| Attack surface completeness | Legacy route missing from inventory | WS-REQ-02 |
| Operational safety | Active scan creates real jobs/files | WS-REQ-05/17 |

### 24.3. Fixture design

- `customer-a`, `customer-b` in separate tenants.
- `report-a` owned by tenant A; `report-b` owned by tenant B.
- `support-no-case` with no assigned case.
- `support-case-a` permitted to access report A only during the approved case window.
- `auditor` permitted to view audit metadata, never raw customer payloads.
- `export-worker` with a workload identity scoped to appropriate resource prefixes.
- Synthetic test data free of real PII.
- Staging queues/buckets isolated from production with cleanup.
- Session sentinel verifying each persona's identity before every run.

### 24.4. Trust-boundary test matrix

| Test | Persona and operation | Expected |
| --- | --- | --- |
| **CASE-01** | Anonymous reads `report-a` | Deny; no report content |
| **CASE-02** | Customer A reads `report-a` | Allow approved fields |
| **CASE-03** | Customer A reads `report-b` | Deny; no side effects |
| **CASE-04** | Customer B reads `report-a` | Deny; no content leak |
| **CASE-05** | Customer A sends `X-Tenant-ID: tenant-B` | Header grants no extra privilege |
| **CASE-06** | Support without case reads `report-a` | Deny |
| **CASE-07** | Support with approved case reads `report-a` | Allow scoped fields; audit event |
| **CASE-08** | Support with expired case reads `report-a` | Deny |
| **CASE-09** | Customer A triggers export of report B | Deny; no Kafka job or file created |
| **CASE-10** | Export job retries after revocation | Worker produces no unauthorized export |
| **CASE-11** | Customer calls `/admin/audit` | Deny |
| **CASE-12** | Auditor calls `/admin/audit` | Allow only approved metadata |
| **CASE-13** | Calling legacy export route | Enforces v2-equivalent authZ or raises finding |
| **CASE-14** | Session expires mid-scan | Flags `AUTH_FAILED`; excludes subsequent coverage |
| **CASE-15** | Bypassing gateway/WAF via internal route | Verify effective service authZ |
| **CASE-16** | Stored test requests/responses | Zero raw tokens or real customer data |
| **CASE-17** | Scanned in region A while prod runs region B | Evidence does not auto-apply to region B |
| **CASE-18** | Expired signed download URL | Download denied per policy |
| **CASE-19** | Authorized export job | Correct tenant, prefix, expiry, and audit |
| **CASE-20** | Adding an `/api/v3` route | Inventory, review, and scans updated pre-release |

**Not all tests can be automated via ZAP.** Queue, case-expiry, tenant-ownership, and worker-identity checks require integration/manual workflows with fixtures and backend inspection.

### 24.5. Sample Spring Boot/MockMvc test

The snippet below illustrates **expectations** for an application implementing matching endpoints and server-side policies. It is not a standalone app and requires Spring Boot Test and Spring Security Test dependencies in the test environment.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ReportTenantAuthorizationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void tenantCanReadOwnReport() throws Exception {
        mockMvc.perform(get("/api/reports/{id}", "report-a")
                .with(jwt()
                        .jwt(jwt -> jwt.subject("customer-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reportId").value("report-a"))
                .andExpect(jsonPath("$.rawAccessToken").doesNotExist());
    }

    @Test
    void tenantCannotReadAnotherTenantsReport() throws Exception {
        mockMvc.perform(get("/api/reports/{id}", "report-b")
                .with(jwt()
                        .jwt(jwt -> jwt.subject("customer-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestCannotReadReport() throws Exception {
        mockMvc.perform(get("/api/reports/{id}", "report-a"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void spoofedTenantHeaderMustNotGrantAccess() throws Exception {
        mockMvc.perform(get("/api/reports/{id}", "report-b")
                .header("X-Tenant-ID", "tenant-B")
                .with(jwt()
                        .jwt(jwt -> jwt.subject("customer-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isForbidden());
    }
}
~~~

**Important limitations:**
- `jwt()` in MockMvc mocks an authenticated context; it **does not prove real OIDC signature/issuer/audience validation**. Add negative token tests at integration/E2E boundaries.
- Requires fixtures `report-a` and `report-b` bound to their tenants; missing database fixtures can cause test failures or misleading conclusions.
- `403` is an **illustrative policy choice**. An app may use `404` to hide object existence; tests must follow the contract rather than inventing codes.
- Asserting `rawAccessToken` absence checks only one field; implement thorough response field allowlists and log/trace redaction tests.
- MockMvc does not observe Kafka jobs, files, or async side effects; add integration tests.
- Coverage claims apply only to the tested controller/path/version/deployment, not legacy routes or production gateways.

### 24.6. Turning gaps into remediation

| Gap | Owner | Remediation | Retest |
| --- | --- | --- | --- |
| Scanner lost session | QA/AppSec | Session health + fixture auth | CASE-14 |
| OpenAPI missed legacy | API Team | Route inventory/contract reconciliation | CASE-13/20 |
| Missing tenant B | QA/Data owner | Synthetic tenant A/B resources | CASE-03/04 |
| Support bypassed case | API Team | Server-side case/resource authZ | CASE-06/07/08 |
| Worker export lacked check | API/Worker Team | Job scope/expiry/authorization | CASE-09/10 |
| WAF-only confidence | Platform/AppSec | Effective service policy + bypass tests | CASE-15 |
| Two-region mismatch | Release/Ops | Digest-bound rollout + region verification | CASE-17 |
| Report exposed token | CI/Security | Redaction, restricted artifacts, revoke if leaked | CASE-16 |

### 24.7. Scoped assurance claim

> Within the scope of tested routes, methods, and personas on the recorded staging deployment digest, authentication, tenant/resource authorization, and response field access cases achieved verified acceptance outcomes; automated/passive scan findings were triaged with evidence. Unexecuted routes/roles, worker side effects, legacy APIs, unverified regions, and differing production configs are recorded as limitations or tested separately rather than inferred as PASS.

If `CASE-03` FAILS or `CASE-14` hits `AUTH_FAILED`, the tenant-isolation claim **fails** even when the overall DAST dashboard reports minimal alerts.

## 25. Second case study – "Green" scan caused by WAF and session timeout

### Context

An internal admin portal uses SSO, MFA, a WAF, and server-rendered forms. An authenticated staging scan runs and reports:
- `2,000 HTTP requests`.
- `0 confirmed High/Critical findings`.
- `100% HTTP responses received`.

Log review shows:
- 70% of requests received `302 /login` due to an expired session.
- 20% of requests were blocked by the WAF with `403` before reaching the app.
- 10% of requests hit the public landing page and health endpoint.
- Zero protected routes were exercised with a valid admin role.
- A hidden MFA-gated feature was never crawled.
- The DAST tool failed to submit required CSRF tokens on forms.

### Analysis

| "Green" indicator | Why it is insufficient | Evidence needed |
| --- | --- | --- |
| 2,000 requests | Request volume does not equal route/scenario coverage | Endpoint/method/persona matrix |
| 0 High/Critical | Scanner never reached sensitive logic | Authenticated critical tests |
| WAF 403 | WAF blocking scanner does not prove backend security | Effective app authZ tests |
| Login redirects | Authenticated session was lost | Login sentinel and refresh |
| MFA flow skipped | Privileged paths untested | Manual-approved MFA test |
| Missing CSRF token | Forms were not validly exercised | Valid state-changing test + missing-token denial |
| All HTTP responses received | HTTP reachability does not equal security | Expected behavior/side-effect tests |

**Accurate conclusion:** `INCONCLUSIVE` for authenticated web security coverage, even though the tool completed some passive checks. The team must:
- Fix the test login flow and verify session health.
- Provision a dedicated privileged test account with proper approval.
- Test CSRF token enforcement using fixtures.
- Reconcile against the protected-route inventory.
- Rescan within traffic and operational limits.
- Preserve both old and new evidence with tool/scope/timestamps to explain outcome changes.

**Lesson:** WAFs, MFA, and auth gateways can block a scanner from reaching target code. That may reflect valid perimeter defense, yet proving control effectiveness requires testing explicit deny behavior and verifying no alternate routes exist; assessing the application requires testing authorized flows under valid personas.

## 26. Reference test case suite for web scan assurance

These tests apply to **authorized applications, accounts, and environments**, using synthetic fixtures or appropriate methods. Never run intrusive probes against out-of-scope assets.

| Test ID | Condition | Expected result |
| --- | --- | --- |
| **WS-T01** | Redirect points to host outside approved scope | Scanner does not expand scope automatically |
| **WS-T02** | State-changing method on exclude list | Excluded from automated active testing |
| **WS-T03** | Scanner logs in as expected persona | Session sentinel verifies principal/role/tenant |
| **WS-T04** | Session expires mid-run | Marked `AUTH_FAILED`/`INCONCLUSIVE`; never PASS |
| **WS-T05** | Anonymous reads protected resource | Denied; no body or side effects |
| **WS-T06** | Wrong issuer or expired token | Denied at authN boundary |
| **WS-T07** | Customer A reads own resource | Allows only approved fields |
| **WS-T08** | Customer A reads tenant B resource | Denied; no data leak |
| **WS-T09** | Client spoofs tenant/role headers | No privilege escalation |
| **WS-T10** | Support without approved case | Denied |
| **WS-T11** | Support with expired case | Denied; audit event emitted |
| **WS-T12** | Low-privilege role accesses admin route | Denied |
| **WS-T13** | Missing/invalid CSRF context on cookie-authenticated state change | Denied per policy |
| **WS-T14** | Valid origin/CSRF context | State change stays within fixture scope |
| **WS-T15** | Untrusted origin calls credentialed CORS route | Origin not allowed beyond policy |
| **WS-T16** | Cookie lacks required attributes | Config finding raised |
| **WS-T17** | Sensitive response has unsafe cache policy | Finding raised |
| **WS-T18** | TLS wrong hostname or certificate | Client verification rejects |
| **WS-T19** | File upload exceeds approved size/type | Denied; no resource created outside sandbox |
| **WS-T20** | Redirect target outside allowlist | Denied / controlled behavior |
| **WS-T21** | Untrusted input rendered in output | Contextual output encoding applied |
| **WS-T22** | Invalid input type/range | Validation response; no stack trace or secrets |
| **WS-T23** | Forbidden export request | No queue job or file created |
| **WS-T24** | Worker runs export after revocation | Enforces authorization policy |
| **WS-T25** | Expired signed download URL | Denied |
| **WS-T26** | Legacy route absent from OpenAPI | Discovery gap surfaced |
| **WS-T27** | New API version/route added | Triggers inventory and test updates |
| **WS-T28** | Protected SPA route uncrawlable | Marked coverage gap, not PASS |
| **WS-T29** | WAF blocks scanner before backend | Does not infer backend security PASS |
| **WS-T30** | Scanner times out or crashes | Marked `NOT_RUN`/`INCONCLUSIVE` |
| **WS-T31** | Rule disabled in configuration | Source/rule health gate flags it |
| **WS-T32** | Evidence lacks deployment ID/digest | Not accepted as `VERIFIED_PASS` |
| **WS-T33** | Staging PASS but production runs different release | Does not auto-transfer PASS to production |
| **WS-T34** | Code fix merged but undeployed | Finding not `VERIFIED_CLOSED` |
| **WS-T35** | Retest old failing case on fixed release | Closable when criteria met |
| **WS-T36** | Approved exception expired | Cannot bypass release policy |
| **WS-T37** | Raw scan report leaks Authorization header | Evidence hygiene finding; handle exposed token |
| **WS-T38** | Scan causes unexpected external email/job | Stop and recover per runbook |
| **WS-T39** | Critical route lacks tenant B fixture | High-risk coverage gap, not PASS |
| **WS-T40** | Scenario flips from PASS to FAIL | Execution rate may hold; pass coverage drops |

### Layered testing

- **Unit:** report parsing, statuses, numerator/denominator math, evidence freshness.
- **Integration:** authN/authZ, roles, tenants, API contracts, DB/queue side effects.
- **DAST passive:** headers, cookies, redirects, cache-control indicators.
- **DAST controlled active:** approved runtime behavior probing in staging.
- **Manual:** business logic, ownership/approvals, workflow transitions.
- **Operational:** source health, request budgets, stop/recovery procedures.
- **Release:** artifact identity, promotion, exceptions/retests.

Distinguish a **test plan** from **verified execution**. Listing 40 tests is not proof they executed on a given system.

## 27. Practical exercise

### Scenario

An enterprise operates a Spring Boot + React platform for customer orders and profiles featuring:
- API gateway/WAF and OIDC.
- Multi-tenant PostgreSQL.
- Kafka export worker, object storage, and signed URLs.
- OpenAPI covering only `/api/v2`, leaving legacy `/api/v1/export`.
- Support role in SPA requiring MFA.
- Staging with synthetic data; production holding sensitive data.
- CI running ZAP baseline on merge.
- Report states "0 High/Critical" while the scanner saw only anonymous routes.

### Tasks

1. Define authorized scan scope across hosts, environments, routes, roles, traffic budgets, exclusions, and stop conditions.
2. Draw a DFD highlighting browser, gateway, IdP, service, DB, queue, storage, and third-party boundaries.
3. Build at least **12 route–method–role–tenant–resource scenarios** with expected behaviors.
4. Separate passive findings from authZ/business logic tests requiring manual/integration checks.
5. Design test identities: customer A/B, support no-case/case-approved, auditor, and workload.
6. Define session-expiry, MFA-context, and auth-redirect detection.
7. Explain why `0 alerts` and `2,000 requests` do not prove scan completeness.
8. Design cross-tenant and export-denial tests with backend side-effect checks.
9. Compute coverage for 40 eligible scenarios: 24 PASS, 5 FAIL, 4 AUTH_FAILED, 3 NOT_RUN, 2 INCONCLUSIVE, 2 STALE. Explain the impact of adding 5 untested routes/scenarios.
10. Write at least **10 security requirements** with ID, owner, risk, acceptance, verification, and evidence.
11. Draft a YAML evidence record binding release digest, tool version, auth/session health, route inventory, and limitations.
12. Define CI gates handling scanner outages, critical authZ gaps, expired exceptions, and failed retests.
13. Design a safe staging scan for `POST /export` ensuring no emails/files escape the sandbox.
14. Triage three states: confirmed authZ gap, suspected header issue, and evidence-backed false positive.
15. Build a remediation/retest plan for the legacy endpoint and cross-tenant gap.
16. Write a scoped assurance claim reporting PASS/FAIL/INCONCLUSIVE and unresolved limitations.

### Solution guide for question 9

~~~text
Eligible scenarios = 40
Valid executed = 24 PASS + 5 FAIL = 29
Execution coverage = 29 / 40 × 100 = 72.5%
Assurance PASS = 24 / 40 × 100 = 60%

Remaining AUTH_FAILED/NOT_RUN/INCONCLUSIVE/STALE = 11
Confirmed FAIL = 5

If 5 untested scenarios are added:
New eligible = 45
Executed = 29/45 ≈ 64.4%
PASS = 24/45 ≈ 53.3%
~~~

Never exclude `AUTH_FAILED` or `STALE` from the denominator to boost percentages. Also verify whether the 40/45 scenarios adequately represent all critical paths.

### Advanced question

A scanner confirms HTTP `403` when customer A calls `GET /api/reports/report-b`. Can you declare tenant isolation PASS across the entire system?

**Hint:** No. That proves behavior for one route, persona, fixture, and deployment. Other HTTP methods, indirect exports, field-level disclosures, caches, workers/queues, legacy APIs, regions/configs, and revocations remain to be checked. Declare PASS **only for the specific test case**, never extrapolate across all endpoints.

## 28. Common misconceptions

| Misconception | Why is it wrong? | Correct practice |
| --- | --- | --- |
| "Web scan succeeded means secure." | Tests only the scanned slice | Scoped claims and limitations |
| "No High findings means PASS." | Auth/route coverage may be missing | Completeness and risk gates |
| "Many requests equals high coverage." | Most may be `302 /login` | Scenario coverage |
| "Passive scans verify business logic." | Lacks ownership/case context | Manual/integration tests |
| "Admin login suffices for all tests." | Misses least privilege and tenant checks | Persona matrix |
| "WAF 403 proves the backend is secure." | Scanner never reached backend | Effective authZ + bypass review |
| "OpenAPI lists all routes." | Legacy/internal/undocumented routes exist | Reconcile deployed routes |
| "401 proves authorization." | AuthN differs from authZ | Resource/role/tenant tests |
| "403 means zero side effects." | Jobs may enqueue before denial | DB/queue/file inspection |
| "Having a CSRF token is enough." | May not be enforced | Missing-token negative tests |
| "CSP removes need for output encoding." | CSP does not replace contextual encoding | Defense-in-depth |
| "HTTPS at gateway covers every hop." | Internal hops may differ | Boundary-specific verification |
| "No active probes means no testing." | Passive and targeted tests still add value | Risk-based profiles |
| "Staging PASS automatically means prod PASS." | Artifacts and configs can differ | Runtime/deployment binding |
| "Scans cannot alter data." | Active tests or bad GET designs cause side effects | Quotas, stop rules, cleanup |
| "Tokens in CI reports are harmless." | CI artifacts often have broad access | Redaction/access controls |
| "False positives just mean disable the rule." | Masks future real flaws | Evidence-backed triage |
| "An exception means fixed." | Risk acceptance differs from remediation | Separate tracking states |
| "Re-scan shows no alert means fixed." | Old scenario may simply not have run | Retest exact behavior |
| "Request count replaces execution coverage." | Personas/methods/tenants ignored | Explicit obligations |
| "Scanner timeout means no findings." | No observation occurred | `NOT_RUN`/`INCONCLUSIVE` |
| "Scanner version does not matter." | Rule coverage evolves | Versioned evidence |
| "0 critical untested routes because no inventory exists." | Incomplete denominator | Inventory reconciliation |
| "One scan per year is enough." | APIs, identities, and deployments change | Continuous/event-driven assurance |

## 29. Planning, execution, and reporting checklist

### Before scanning

- [ ] Explicit owner/authorization and host/path/environment scope.
- [ ] Passive/active permissions and staging/production boundaries defined.
- [ ] Excluded high-impact actions and third-party boundaries clear.
- [ ] Traffic/concurrency/time budgets and stop conditions approved.
- [ ] Synthetic test data, roles/tenants, and cleanup/rollback prepared.
- [ ] OpenAPI, gateway, controller, and workflow routes reconciled.
- [ ] Critical threat paths, assets, and acceptance criteria clear.
- [ ] Scanner versions, rules, and profiles pinned and controlled.
- [ ] Monitoring/source-health, correlation IDs, and on-call runbooks ready.
- [ ] Credentials and evidence storage prevent secret exposure.

### During scanning

- [ ] Session health verified for the intended persona.
- [ ] Out-of-scope redirects not followed automatically.
- [ ] Discovered endpoints compared against expected route inventory.
- [ ] Missing methods, roles, and tenant test cases recorded.
- [ ] Active probes avoid unapproved destructive or third-party operations.
- [ ] Traffic, latency, and backend health remain within limits.
- [ ] Zero emails/files/jobs created outside sandbox fixtures.
- [ ] Response and side-effect evidence collected for critical tests.
- [ ] Tool errors, timeouts, and phase failures surfaced transparently.
- [ ] Raw and sanitized results protected properly.

### Triage and retest

- [ ] Findings mapped to requirements, risks, routes, personas, and deployments.
- [ ] Confirmed, false positive, not affected, and `INCONCLUSIVE` backed by evidence.
- [ ] Risk evaluated in context, not solely by scanner severity.
- [ ] Critical coverage gaps assigned owners, deadlines, and remediation.
- [ ] Exceptions carry authority, scope, expiry, and keep technical state separate.
- [ ] Fixes reference changes, commits, and deployments.
- [ ] Retests repeat exact prior failing scenarios and fixtures.
- [ ] Backend side effects, runtime config, and data exposure verified.
- [ ] Findings never closed solely because a tool raised no alert.
- [ ] Report hygiene, access, retention, and reviewers verified.

### Before declaring assurance

- [ ] Scope, deployment, routes/methods, roles, and tenants documented.
- [ ] Eligible, executed, pass, fail, auth-failed, and not-run counts reported transparently.
- [ ] Denominator derived from a complete, reconciled population.
- [ ] Session/tool/source health backed by evidence or disclosed limitations.
- [ ] High-risk untested routes explicitly highlighted.
- [ ] Exceptions never counted as technical PASS.
- [ ] Evidence matches actual artifact, gateway policy, and runtime version.
- [ ] Reviewer determines PASS/FAIL/INCONCLUSIVE against acceptance criteria.
- [ ] Remediation, retest, and reassessment triggers established.
- [ ] Conclusions never extrapolate beyond verified scope.

## Key takeaways

- **Web security scanning is dynamic testing** over a slice of the attack surface; it neither proves absolute application safety nor replaces controls.
- **Authorization, scope, traffic budgets, excluded operations, and stop conditions** are mandatory; test only approved assets and environments.
- **Passive, active, authenticated, API, and manual business-logic tests** carry distinct coverage and risks and must be combined per the threat model.
- **Routes, methods, personas, tenants, resources, and deployments** must reconcile against actual inventories; request volume never replaces scenario coverage.
- Expired sessions, WAF blocks, legacy routes outside OpenAPI, and uncrawlable SPAs create **false negatives**; "0 findings" does not equal PASS.
- Authorization requires **positive/negative fixtures**, inspecting response fields and side effects rather than HTTP status codes alone.
- DAST complements but never replaces **SAST, SCA, configuration reviews, API contract tests, and runtime assurance**.
- CI/CD must bind scan evidence to **tool/rule version, commit, artifact/deployment, identity, timestamp, coverage, findings, and reviewer**.
- Close findings only once **remediation is deployed and retested on the exact scenario**; govern risk acceptances/exceptions separately.
- Assurance claims must be **scoped, evidence-backed, transparent about limitations, and marked `INCONCLUSIVE` when coverage is lacking**.
- In **SECURITY_SECURITY_ASSURANCE**, maintain the loop **risk → requirement → control → scan/test → evidence → finding → remediation/retest → reassessment** across development and operations.
