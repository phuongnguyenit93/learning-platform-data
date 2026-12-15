# Black-box Penetration Testing: Evidence-Based Black-Box Testing in Security Assurance

## 1. Why Is Black-box Testing Still Necessary?

Suppose an invoice management SaaS platform has passed code review, SAST, configuration checks, threat modeling, and unit tests. The engineering team concludes that the API enforces authentication, database queries apply tenant filtering, and object storage defaults to private. However, a user holding a valid account in Tenant A can still access a data export link belonging to Tenant B via an undocumented legacy endpoint. The weakness resides in the **observable behavior of the deployed system**, not necessarily in the code snippet a prior reviewer inspected.

**Black-box penetration testing** is a security testing method in which the tester approaches the target **primarily through observable interfaces and information from a defined vantage point**, without being supplied internal architecture, source code, or administrative privileges as part of the testing approach. The tester infers how the system behaves from responses, business workflows, endpoints, states, errors, and access-control behavior.

The term "black box" describes the **level of internal system knowledge**, not that the tester is free to intrude anywhere. Testing still requires clear **authorization, scope, technical limits, test data, and stop rules**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is learning **how to perform evidence-based assessment** that a system meets security objectives, from risks and security requirements to testing, auditing, and continuous remediation. Black-box pentesting supplies a vital perspective: **can an actor with a specific access level actually cross a security boundary at the system's exposed surface?**

Guiding reasoning chain throughout the lesson:

**Business/security objectives → authorized scope → external observations → attack hypotheses → controlled validation → evidence → findings & impact → remediation → retest → assurance conclusion with limitations.**

> A black-box pentest does not claim "the system cannot be attacked." It provides point-in-time, scope-bound observational results regarding which attack paths were tested, succeeded, failed, or remained inconclusive.

## 2. How Do Black Box, Gray Box, and White Box Differ?

| Approach | Prior Information Available to Tester | Strengths | Limitations |
|---|---|---|---|
| **Black box** | Primarily interfaces/addresses and testing conditions; little or no source/internal architecture. | Simulates an external perspective; catches unexpected drift and actually deployed design behavior. | Discovery takes time; hard to pinpoint root cause; may miss unobservable paths. |
| **Gray box** | Partial docs, accounts/roles, API contracts, diagrams, or config details. | Focuses quickly on trust boundaries and business logic; tests role/tenant contexts. | Perspective is steered by supplied documentation or assumptions. |
| **White box** | Source code, architecture, code/permissions, configs, and possible analysis-environment access. | Finds root causes and deep internal paths; more comprehensive logic/coverage review. | Needs extensive info/access; harder to simulate certain external-adversary behaviors. |

### Do Not Treat Gray Box as a "Failed Black Box"

If an organization supplies **test accounts across multiple roles and tenants** to verify object authorization, the test may include gray-box elements regarding granted privileges. What matters is **accurately describing the tester's knowledge level**, rather than clinging to a method label by refusing information needed to reach valid conclusions.

### A Strong Program Combines Multiple Perspectives

Black-box tests uncover flaws at the **deployed interface**; white-box reviews pinpoint root causes; threat modeling uncovers less obvious attack paths; SAST/SCA control code/dependencies; monitoring and incident drills evaluate operations. They **complement**, rather than replace, one another.

## 3. Penetration Testing Is Not Vulnerability Scanning

A vulnerability scanner can detect banners, TLS configurations, software packages, or known signatures. Pentesting involves **reviewing preconditions, testing impact, and attempting to verify a hypothesis within authorized scope**, via automation, manual analysis, or business logic testing.

| Activity | Purpose | Conclusions It Can Support |
|---|---|---|
| **Asset/attack surface discovery** | Identify reachable assets and interfaces. | Candidate endpoints/hosts/services needing evaluation. |
| **Vulnerability scanning** | Detect weakness signals using rules/signatures. | Potential findings requiring applicability triage. |
| **Black-box penetration testing** | Validate selected attack paths from a defined viewpoint. | Observed access bypass/data exposure/business impact within scope. |
| **Security configuration assessment** | Compare effective config against a baseline. | Control compliance/non-compliance against a specific policy. |
| **Code review/SAST** | Check unsafe patterns or internal data flows. | Source-level issues, not necessarily runtime exploitability. |
| **Security assurance** | Combine claims, arguments, controls, tests, and evidence for bounded conclusions. | Confidence level by asset, requirement, time, and method. |

### Illustrative Distinction

A scanner flags an API endpoint returning HTTP 500 for unusual input. That **does not by itself prove SQL injection**. A pentester can use **harmless test cases in a sandbox** to see whether input alters SQL behavior; code reviewers and database logs confirm the root cause. Conversely, an API allowing cross-tenant document reads can be a severe flaw **even with zero CVEs or scanner signatures**.

## 4. Black-box Pentesting as an Assurance Activity

A pentest evaluates **security claims**, rather than merely generating a bug list.

| Security Claim | Black-Box Question | Appropriate Evidence |
|---|---|---|
| **Unauthenticated actors cannot read customer data.** | Do public endpoints expose protected resources? | Controlled anonymous requests and observed responses. |
| **Every request enforces object- and tenant-level authorization.** | Can User A read/modify B's data via API, export, or download? | Synthetic cross-tenant negative tests. |
| **Sessions/tokens work only within granted scope/lifetime.** | Are revoked/expired tokens still accepted? | Controlled session lifecycle tests. |
| **Input cannot alter sensitive operations without authorization.** | Do validation/encoding block unsafe use on tested paths? | Boundary/input tests and correlated evidence. |
| **Business workflows resist abuse.** | Can approval steps be skipped or transactions replayed? | State-machine/role tests with dummy records. |
| **Data exports are protected.** | Are links/object storage accessible outside authority? | Expiration, wrong-principal, and revocation tests. |
| **Monitoring detects monitored activity.** | Do security test events reach audits/alerts? | SOC correlation, alert exercise, and source health. |

No single passing test proves all claims. Assurance must state **population, viewpoint, account roles, paths, build/version, timeframe, and known unknowns**.

## 5. Prerequisites: Authorization and Rules of Engagement

**Rules of Engagement (RoE)** form the agreement specifying who is authorized to test what, how, when, and how to respond to incidents. For black-box testing, this is a **mandatory technical and legal constraint of professional practice**.

### Minimum Information

1. **Written authorization:** an entity with authority over the system and verified contacts.
2. **Targets in scope:** hostnames, domains, IP ranges, cloud accounts, applications/APIs, versions/environments.
3. **Explicit exclusions:** third-party infrastructure, customer data, shared production resources, sensitive services.
4. **Time window:** start, end, timezone, and maintenance constraints.
5. **Allowed methods:** passive observation, limited active checks, authenticated workflows, non-destructive validation.
6. **Prohibited methods:** e.g., social engineering, phishing, DDoS, brute force, data exfiltration, destructive payloads, physical access if unauthorized.
7. **Test identities/data:** seeded accounts by role/tenant, synthetic records, approved canary endpoints.
8. **Rate/availability limits:** concurrency, volume, retries, stop conditions, and SLO guardrails.
9. **Incident communication:** contacts, escalation path, emergency pause, evidence/security handling.
10. **Data handling:** collecting, anonymizing, storing, and deleting logs, screenshots, tokens, PII, and findings.
11. **Reporting/approval:** deliverables, deadlines, severity method, retest window, sign-off authority.
12. **Scope change procedure:** adding any target requires prior agreement before testing.

### URL-Only Scope Is Insufficient

A hostname may point to a CDN, cloud provider, managed API, or vendor asset. Authority to test one's own domain **does not automatically grant permission to test underlying third-party services**; check contracts, provider policies, and authorized scope.

### Stop When Risk Arises

If unexpected access to real customer data, signs of disruption, potential destructive state changes, or an out-of-scope system appears, **halt the related action, retain minimal necessary evidence, and notify the designated contact per RoE**. Never "keep exploiting to see how much can be taken."

## 6. Safety Controls and Ethical Boundaries

Testing techniques can resemble malicious traffic; the critical difference lies in **authority, intent, scope, and impact limits**.

### Safe Execution Rules

- Test only approved targets, preferably a sandbox/staging environment equivalent to production for state-mutating tests.
- Use **synthetic customers, tenants, invoices, and credentials**—never pull real data as an "illustrative sample."
- Do not perform bulk data downloads, intentional resource exhaustion, record destruction, or persistence to prove impact unless explicitly authorized.
- Use **minimal proof of impact**: a single canary resource suffices to prove a boundary failure rather than accessing numerous resources.
- Use test secrets only, and coordinate with the incident team if a live production secret surfaces.
- Never borrow someone else's account/device; simulate attacker privileges using provisioned identities.
- Ensure operators/monitoring know traffic originates from tests, without disabling detection simply to "keep SOC quiet."
- Maintain pause, rollback, and recovery procedures for authorized state-changing actions.

### What Must Not Be Inferred

An incident-free test run does not prove a test is safe in all environments. Even a "read-only" request can spike CPU/memory, populate caches, or trigger downstream work. Testers must understand expected side effects of their methods before execution.

## 7. Defining Business and Security Objectives

Before hunting for endpoints, ask "what genuinely needs protection?" For Invoice SaaS:

| Asset / Capability | Objective | Consequence of Failure |
|---|---|---|
| **Invoices and customers** | Confidentiality, integrity, tenant isolation. | Cross-company data exposure/tampering. |
| **Accounts and login sessions** | Identity authenticity, session integrity. | Account takeover or privilege misuse. |
| **Payments/refunds** | Transaction integrity and accountability. | Fraud, corrupted business state. |
| **Export/download** | Resource authorization and data lifecycle. | File leaks after role revocation. |
| **Admin/support workflows** | Separation of duties, privileged access. | Policy changes, impersonation, or broad exposure. |
| **API availability** | Resilience, abuse resistance. | Failure to process transactions within SLO. |
| **Audit and telemetry** | Evidence completeness, integrity, incident readiness. | Inability to investigate/control misuse. |
| **Integrations/vendor webhooks** | Integrity, caller authenticity, data sharing limits. | Forged events or out-of-purpose data flows. |

### Prioritize by Asset and Threat

Black-box testing is time-limited. Testers should prioritize **critical business paths, trust boundaries, and security invariants**, rather than spending all their time on easy-to-check banners/headers simply because scanners flag them quickly.

## 8. Technical Scope Must Align with Access Surfaces

| Viewpoint | Simulation Goal | Data / Identity to Prepare |
|---|---|---|
| **Unauthenticated external** | Unauthenticated visitor from the Internet. | Allowlisted public hostnames/endpoints. |
| **Authenticated low-privilege** | Valid user restricted to reading certain objects. | Dummy Viewer account in Tenant A. |
| **Tenant administrator** | User with broad rights inside one tenant, not platform admin. | TenantAdmin test account and isolated data. |
| **Cross-tenant comparison** | Privilege boundary between A and B. | Paired synthetic tenants and resource IDs. |
| **API client/integration** | Partner with specific tokens/scopes. | Approved test app/token, webhook sandbox. |
| **Mobile client** | App/API flows seen from an in-scope emulated device. | Test build/device and backend sandbox. |
| **Internal foothold** | Hypothetical compromised workload/network client. | Only if the RoE authorizes this vantage/account. |

**Black box does not mean testing only anonymously.** An actor with a valid account can be a major threat; document the exact granted viewpoint and how it shapes conclusions.

## 9. External Testing Process: Overview

~~~mermaid
flowchart TD
    A["Authorized RoE and assurance objectives"] --> B["Scope / assets / viewpoints"]
    B --> C["Passive discovery and low-impact observation"]
    C --> D["Application and API surface mapping"]
    D --> E["Threat hypotheses and prioritization"]
    E --> F["Controlled validation on synthetic targets"]
    F --> G{"Observed security invariant violated?"}
    G -- "Yes" --> H["Minimal proof, impact and finding"]
    G -- "No / uncertain" --> I["Record limits, negative result or follow-up"]
    H --> J["Risk and remediation with owner"]
    I --> J
    J --> K["Retest approved release + evidence"]
    K --> L["Time-scoped assurance conclusion"]
    L --> M["Change triggers and continuous reassessment"]
~~~

### Three Decision Checkpoints

**Before testing:** authority, scope, guardrails, owners, synthetic data, and stop conditions are in place.

**During testing:** every hypothesis has an expected observable effect, a request budget, and non-leaking evidence capture.

**After testing:** findings undergo technical validation, risk assessment, and remediation; "not exploitable within tested scope" conclusions require explicit limitations.

## 10. Building Test Charters from Threat Hypotheses

Do not start with "run every tool on every host." Write a **test charter**: a security hypothesis linked to a security requirement and observable behavior.

### Charter Template

| Field | Required Content |
|---|---|
| **Charter ID** | Unique identifier for the test wave/branch. |
| **Business capability** | Invoice read API or file exports. |
| **Security invariant** | Principal accesses only objects within own tenant/permissions. |
| **Threat actor view** | Authenticated Viewer in Tenant A. |
| **Preconditions** | Provisioned synthetic Tenants A/B, separate invoices. |
| **Allowed surfaces** | Approved API endpoints and download service. |
| **Test technique** | Object-level negative tests, state/role variations. |
| **Expected outcome** | Deny/404 per contract, zero B data leaked, proper auditing. |
| **Evidence** | Redacted request/response, actor, resource, version, timestamp. |
| **Stop condition** | Unexpected real customer data or service impact. |
| **Owner & reviewer** | Tester, service owner, AppSec, risk assessor. |

### Sample Threat Hypothesis

**H-BOLA-01:** "An authenticated user in Tenant A might guess or learn a resource identifier belonging to B, and an API path might fail to enforce tenant ownership." This is a **hypothesis**, not a confirmed vulnerability. Testing is only permitted against provisioned **synthetic resources**.

## 11. Discovering Assets and Interfaces Within Authorized Scope

A black-box tester observes the system from the outside and builds a map:

- Hostnames and DNS records within authorized scope.
- Public website routes, API endpoints, authentication flows.
- Client entry points: browser, mobile, partner integrations.
- Response metadata such as content types, redirects, and caching behavior.
- API versions, public documentation, OpenAPI if publicly supplied.
- WebSockets, GraphQL, file uploads/downloads, webhooks per test charter.
- Error paths, alternate environments confirmed in scope.
- Connected third-party endpoints—**never actively tested** if outside authority.

### Asset Attribution Must Be Verified

A discovered subdomain or hostname is not automatically an authorized asset. Before active validation, verify **ownership, environment, provider boundaries, and scope authorization**.

### Deliverable

Produce a **surface register** capturing endpoint/resource, viewpoint, auth requirement, expected action, data class, exposure, host/service owner, evidence, and "authorized for test" status. This bridges **discovery → risk-based test selection**.

## 12. Passive Discovery vs. Active Testing Differences

| Dimension | Passive Observation | Active Interaction |
|---|---|---|
| **Method** | Reading public docs, approved info, metadata, or existing logs. | Sending requests/checks to in-scope systems. |
| **Benefit** | Minimal system impact; maps external profile. | Verifies actual runtime behavior and control effectiveness. |
| **Limitation** | Info may be stale/incomplete; does not prove runtime behavior. | Can trigger side effects, rate limits, or outages. |
| **Safeguard** | Verify source, attribution, and freshness. | Authorization, rate/volume/target limits, monitoring, and stop rules. |

### Note

Even a standard active request can mutate audit logs, counters, or session states. Activities like high-volume enumeration, password spraying, stress/load tests, exploit chains, or data writes/deletes require **explicit approval** if permitted by the program—never assume they are "lightweight."

## 13. Exploring Web Apps and APIs Along User Journeys

Black-box testing works best when following **business workflows**, not just URL lists.

### Example Invoice SaaS Journey

1. User opens login/federation page.
2. Completes authentication and selects tenant/session context.
3. Opens invoice list, searches, and views details.
4. Creates an invoice or updates status per role.
5. Submits an export request.
6. System enqueues an asynchronous job.
7. User checks job status and downloads file.
8. Admin alters roles or revokes permissions.
9. Audit log displays critical actions.

At each step, record **entry point, input, identity context, resource, authorization decision, response, side effect, data recipients, and error behavior**. Later sections convert these into test cases for authentication, authorization, workflow integrity, and data protection.

### A Minimal Map

| Action | Interface | Actor | Protected Resource | Test Emphasis |
|---|---|---|---|---|
| Login | Browser/IdP callback | Unauthenticated/IdP | Session | Federation, redirects, token/session binding. |
| Read invoice | GET API | Viewer | Invoice object | BOLA, tenant isolation, error disclosure. |
| Update invoice | PUT/PATCH API | Accountant | Invoice state | Function-level AuthZ, mass assignment, integrity. |
| Submit export | POST API | Authorized user | Export job | Job scope, rate, replay, background permissions. |
| Download file | GET download | Job owner | Export artifact | Authorization, expiry, storage capabilities. |
| Modify user role | Admin API | TenantAdmin | Tenant user/permissions | BFLA, privilege escalation, auditing. |
| Webhook event | Partner callback | External integration | Transaction state | Authenticity/replay and side-effect integrity. |

Never declare an API safe just because the UI hides a button; **server-side controls** must enforce policy on direct requests.

## 14. Authentication: Evaluating Conditions for Trustworthy Identity

A black-box tester can observe **login, account recovery, step-up authentication, and API token usage** externally without reading auth source code.

### Key Questions

- Are any critical paths accessible without login despite documentation stating otherwise?
- When is a session created, and which principal/tenant/IdP is it bound to?
- Can disabled accounts or revoked credentials still mint new sessions?
- Are login, logout, recovery, and enrollment consistent across web/mobile/API?
- Can a pre-auth session survive login (*session fixation*)?
- Do sensitive operations demand **step-up** auth when policy requires it?
- Do error responses reveal account existence or excessive internal state?
- Do auth rate/abuse protections balance security and availability?

### Results to Distinguish

A "401 Unauthorized" response to an anonymous request satisfies one login-requirement assertion, **but does not prove the entire authentication lifecycle is secure**. Conversely, once a user holds a valid session, subsequent checks test **authorization**—do not label an out-of-scope permission flaw a "login bypass."

### Safe Testing Framework

Use provided **test accounts**, testing login/invalid states, session expiry, or revoked sessions per approved scenarios. Never run credential stuffing, password spraying, or touch real users' accounts without dedicated agreement and controls.

## 15. Session Management and Token Lifecycle

A session may be represented by cookies, bearer tokens, or combined credentials. A black-box tester evaluates the system's **actual behavior** across session transitions.

| Scenario | Expected per Policy | What Must Not Be Inferred |
|---|---|---|
| Session expiration | API rejects or demands reauthentication per contract. | One endpoint rejecting means every other endpoint behaves properly. |
| User logout | Session/refresh capabilities handled per approved semantics. | Clearing client cookies means backend credentials died immediately. |
| Role revocation | Sensitive permissions update within the approved window. | An unexpired JWT must keep honoring old roles. |
| Tenant switch | Session context/claims match authorized tenant. | Frontend dropdown acts as a security boundary. |
| New device/session | Binding/notifications adhere to policy. | Hard-to-guess device string proves strong device binding. |
| Refresh token use | Valid only for intended client/scopes; replay/rotation follows design. | Token failing on one API means refresh flow is secure. |
| Idle/absolute timeout | Timeouts enforced server-side and across APIs. | UI redirect replaces backend token revocation. |

### A Valid Experiment

In a sandbox, the tester creates a session with Account A, reads an allowed canary resource, and then the owner revokes A's role. The tester repeats the request over a bounded interval to verify whether the **policy revocation window** holds. Results must log **clock synchronization, cache propagation, request identity, and exact API path**.

### Cookies and Browser Attributes

Inspect Secure, HttpOnly, SameSite, Domain, Path, rotation, and session identifiers where relevant; however, **flag inspection alone cannot prove CSRF/XSS/session-abuse resistance**. Evaluate contexts in which browsers send cookies and whether the server protects state-changing actions.

## 16. Object-Level Authorization: BOLA and Tenant Isolation

**Broken Object Level Authorization (BOLA)** occurs when a server fails to verify **whether the principal has rights over a specific object**. This is a classic multi-tenant SaaS hazard: an authenticated Tenant A user submits a Tenant B identifier.

### Safe Fixture Set

- **Tenant A:** users A-Viewer, A-Accountant, and invoice A-001.
- **Tenant B:** user B-Viewer and invoice B-001.
- IDs/records are wholly synthetic, created and cleaned up by the owner per RoE.
- Testers call only **documented in-scope test endpoints**.

### Result Matrix

| Principal | Object | Action | Expected |
|---|---|---|---|
| A-Viewer | A-001 | READ | ALLOW if user is within permission scope. |
| A-Viewer | B-001 | READ | DENY, zero B data leaked. |
| A-Viewer | A-001 | UPDATE | DENY if Viewer lacks edit rights. |
| A-Accountant | A-001 | UPDATE | ALLOW if policy, state, and ownership hold. |
| B-Viewer | A-001 | READ | DENY, zero A data leaked. |
| Anonymous | A-001 | READ | DENY. |

### What to Observe

Look beyond HTTP status codes. A request might return 403 while **a job was already created**, a message entered a queue, cache was populated, an email went out, or an output file became downloadable elsewhere. For high-risk paths, run **side-effect verification using test data** and correlate API to downstream components within authorized scope.

### Conditional Conclusions

A test covering one endpoint and two objects does not prove total tenant isolation. Assessments must record **API family, object types, roles, HTTP methods, exports/downloads/caches, environment, build, and tested scope**.

## 17. Function-Level Authorization: BFLA and Business Permissions

**Broken Function Level Authorization (BFLA)** involves functionality a principal is unauthorized to invoke—for instance, a Viewer calling an API reserved for TenantAdmin.

### Test Matrix

| Function | Viewer | Accountant | TenantAdmin |
|---|---|---|---|
| Read invoice in tenant | Within scope | Within scope | Within scope |
| Create/update invoice | Deny | Allow per policy | Per policy |
| Manage users/roles | Deny | Deny | Allow within tenant |
| Read platform-wide audit | Deny | Deny | Deny unless holding platform role |
| Export bulk confidential data | May Deny per policy | Per entitlement | Per entitlement |

These examples represent a **hypothetical policy**; not every SaaS shares identical role models. Reviewers must confirm the matrix with the owner and inspect results per function.

### UI Is Not a Control

Not seeing a "Manage users" button in a Viewer's UI **does not prove the endpoint is protected**. Authorized testing should send **role-appropriate negative requests in a sandbox** and inspect the server's decision.

### Cross-Role and Cross-Tenant

A's TenantAdmin may manage A's users yet must not assign roles in B. A generic `admin=true` backend claim signals a need to verify scope; however, from a black-box view alone, report **observed behavior**—claim mapping is only a root-cause hypothesis.

## 18. Mass Assignment and Business Data Integrity

**Mass assignment** arises when a server inadvertently allows request body fields to alter attributes the actor cannot modify: `tenantId`, `isAdmin`, `invoiceApproved`, `paymentStatus`, or `ownerId`.

### Designing Tests with Synthetic Records

1. Pick an allowed business action, such as updating an invoice note in Tenant A.
2. Specify which fields are **permitted** to change per approved schema/policy.
3. Craft a test request containing a **disallowed field** against the sandbox fixture.
4. Observe the response and **readback state** via an authorized path.
5. Verify protected attributes remained untouched and auditing logged the proper decision.

### Nuances to Distinguish

A server ignoring unknown fields or returning a validation error may be proper, yet side effects still need checking. A PATCH endpoint permitting any field update might be valid for a privileged admin yet wrong for a Viewer/Accountant.

### Illustrative Requirement

**REQ-INT-04:** "Only approved roles may change invoice approval state; owner/tenant values derive from server context and cannot be altered by a regular user's request payload."

Black-box negative tests must measure **readback business state**, not merely whether a "Save successful" message appears or disappears.

## 19. Business Workflow Abuse and State-Machine Testing

Many vulnerabilities rely not on injection or CVEs, but on business step ordering:

- Skipping approval prior to refunding.
- Resubmitting identical requests to trigger duplicate transactions.
- Using an invitation token after revocation.
- Changing roles between export creation and download.
- Executing actions in an invalid business state.
- Reusing terminated session data to reach sensitive actions.

### Model the State Machine Before Testing

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Owner submits
    Submitted --> Approved: Authorized reviewer approves
    Submitted --> Rejected: Authorized reviewer rejects
    Approved --> Paid: Payment confirmed
    Rejected --> Draft: Owner revises
    Paid --> [*]
    note right of Approved
      Direct Draft-to-Paid transitions
      are forbidden by this example policy
    end note
~~~

### Black-Box Tester Questions

Can a valid actor trigger a **transition prohibited by policy**? Is a state transition recorded exactly once? Are audit actor/action/data complete? Under races/retries, does the system enforce idempotency and reconciliation?

### Safe Experimentation

Use only test transactions, synthetic amounts/IDs, and sandbox systems. Concurrency/load scenarios require owner approval, avoiding contention or disruption on real financial data.

## 20. Input Validation, Output Encoding, and Injection Hypotheses

Black-box testing reveals how the server handles **boundary values, encodings, data types, and error responses**. Never fire destructive or complex payloads against unauthorized production systems.

### Risk Categories

| Category | Security Hypothesis | Safe Verification Approach |
|---|---|---|
| **SQL/NoSQL injection** | Input can alter query logic. | Use sandbox fixtures and boundary values; inspect query behavior/logs via owner. |
| **XSS** | User content is interpreted as unintended code/markup. | Harmless test strings and DOM/text rendering observation. |
| **Command injection** | Input becomes unauthorized process commands/arguments. | Check contracts and owner-built canary stubs. |
| **Path traversal** | Client controls filesystem/storage references outside allowed scope. | Synthetic files, server-owned path IDs, denied-access checks. |
| **Template injection** | Input affects template execution instead of data. | Safe template fixtures and bounded rendering tests. |
| **Deserialization** | Input triggers unauthorized types/side effects. | Known harmless schema-invalid inputs and resource guardrail checks. |
| **Header/response injection** | Input manipulates HTTP headers/caching behavior. | Bounded test values in sandbox, response inspection. |
| **XML/external references** | Parser resolves resources against policy. | Bounded parser fixtures; never touch real internal resources. |

### An Invariant Better Than a Slogan

Instead of "the app must have zero SQL injection," write: "HTTP query parameters must be treated strictly as **data**, never altering query structure or crossing tenant scope; all read operations return only authorized rows." This ties negative testing to a security requirement and remains valid even if database technology changes.

### Error Responses Can Mislead

HTTP 500 is insufficient proof of injection; HTTP 200 is insufficient proof of safety. Look for an **observable security property violation or owner-supplied backend evidence**, documenting methods and limits.

## 21. SSRF, External Callbacks, and Network Trust Boundaries

A SaaS allowing webhook destination configuration introduces risk if the server issues network requests to user-specified addresses. From a black-box view, testers observe **destination registration, verification, redirect policy, responses, and egress behavior**.

### Hypotheses to Examine

- Can a tenant register destinations outside approved domains or schemes?
- Are registered destinations bound to the owner/tenant?
- Can a redirect target change after policy validation?
- Does egress block access to restricted internal networks or control-plane endpoints?
- Do responses/errors leak server-side metadata or internal system data?
- Are defenses present against recursion, queue storms, and request replays?

### How to Construct Tests Safely

Use **organization-controlled canary HTTP endpoints** in the test environment, including one "allowed" and one "forbidden" endpoint simulating policy. Never target real metadata services, private hosts, or third-party assets to "test SSRF" without separate explicit permission.

### Assurance Alignment

Correlate black-box observations with effective egress/IAM policies and code/config reviews when possible. Not seeing a request reach a canary could mean a firewall block, timeout, or misconfigured test—distinguish **blocked by security control** from **inconclusive**.

## 22. Browser Security: CSRF, CORS, and Clickjacking

These controls are often observable via browsers/sessions yet require **context** to avoid hasty conclusions.

### CSRF

**Cross-Site Request Forgery (CSRF)** poses risk when browsers automatically attach credentials to state-changing endpoints while the server fails to verify the request originated from an authorized context.

Reviewers should inspect **cookie authentication, SameSite behavior, anti-CSRF tokens, Origin/Referer checks where applicable, HTTP methods, and business side effects**. Tests must use test identities/records without triggering real state changes.

### CORS

**Cross-Origin Resource Sharing (CORS)** is a browser policy allowing client scripts to read cross-origin responses under defined conditions. A "permissive" CORS header does not prove data exposure if responses carry no sensitive data/credentialed context; conversely, CORS never replaces server-side authorization.

### Clickjacking

Inspect `X-Frame-Options` or `Content-Security-Policy` `frame-ancestors` and sensitive UI rendering in a test browser. Seeing a header on one route or in the wrong context does not prove the entire UI is protected against unauthorized framing.

### XSS

Black-box testing observes how input renders in DOM/output contexts. Tests should use benign data strings without executing dangerous scripts or stealing cookies; pair with source review/encoding tests to verify root cause and fix.

## 23. API Misuse: Methods, Versions, Schemas, and Alternate Routes

Systems often expose parallel endpoints: REST API v1/v2, GraphQL operations, file services, mobile APIs, admin routes, or legacy callbacks. Testing just one route and generalizing misses **inconsistent control enforcement**.

### Surface Coverage

| Dimension | Variants to Inspect | Risk |
|---|---|---|
| **HTTP methods** | GET/POST/PUT/PATCH/DELETE per API contract. | Mutating actions skip permission checks. |
| **API versions** | Permitted v1, v2, legacy/mobile/partner paths. | New control applied only to v2. |
| **Object identifiers** | URL params, query strings, bodies, nested IDs. | BOLA in nested resources. |
| **Bulk actions** | Single-object vs. bulk import/export. | Bulk path skips validation or quotas. |
| **GraphQL** | Query/mutation/schema resolver boundaries. | Missing resolver-level object authorization. |
| **Files** | Direct downloads, signed URLs, CDN, previews. | Capabilities bypass permissions/sessions. |
| **Async** | Submit/status/cancel/result/download. | Job owner verified inconsistently. |
| **Error paths** | Not found, revoked, expired, timeout. | Data leaks or out-of-policy fallbacks. |

### Do Not Rely Solely on HTTP Status Codes

An endpoint returning 404 for another tenant may be intentional design to conceal resource existence. Yet if response bodies, pagination totals, or timing/metadata let callers infer cross-tenant data, leakage remains. Probing side channels must stay inside the test charter and safety bounds.

## 24. Rate Limiting and Abuse Resistance

Evaluating abuse controls does not require stress testing or brute force. Test **reasonable limits in a sandbox** at rates/volumes permitted by the RoE:

- Which resources enforce quotas per user, tenant, token, IP, or endpoint?
- Do retries/backoff and bulk exports bound request/work queues properly?
- Do auth lockouts avoid enabling account-level DoS against legitimate users?
- Is API error/limit behavior consistent across routes?
- Do abuse detections/alerts fire when test canaries hit thresholds?
- Are bypasses possible via multiple identities, API versions, or background tasks?

### Distinguishing Testing from Load Testing

Black-box pentesting can evaluate the **policy logic and response behavior** of rate controls, but does not grant implicit permission to flood traffic to prove DoS. High-load capacity/availability testing requires a **separate approved performance/resilience plan** with emergency stops.

### False Conclusions

Not receiving 429 within 10 requests does not prove rate limiting is absent; thresholds may be higher. Receiving 429 does not prove resistance against distributed abuse. Check contracts/monitoring and report the exact **tested window**.

## 25. Async Jobs, Queues, and Export/Download

This area spans multiple **trust boundaries** invisible directly to a black-box tester, yet inferable from public behavior.

~~~mermaid
flowchart LR
    A["Authenticated tenant A user"] --> B["Export API"]
    B --> C[("Job queue")]
    C --> D["Export worker"]
    D --> E[("Shared tenant database")]
    D --> F[("Private export storage")]
    A --> G["Download/status service"]
    G --> F
    X["Tenant B dummy invoice"] --> E
    B -. "Server-owned job authorization" .-> D
    G -. "Per-user / per-resource access" .-> F
~~~

### Black-Box Hypotheses

1. Can User A create a job referencing Resource B?
2. Can another user view **job status/metadata** belonging to A?
3. Is the Job ID treated as sufficient authorization to download the file?
4. After role revocation, how can an already-created job continue or be downloaded per requirements?
5. Do signed links expire/revoke per **approved capability semantics**?
6. Do retries/replays produce duplicate side effects or bypass quotas?
7. When jobs fail, do error messages disclose object IDs/records?
8. Does an alternate path like storage/CDN preview bypass download authorization?
9. Do audit logs link actor→job→file→download?

### Outcomes Must Be Verified via Side Effects

For example, an unauthorized export-job request returns 403; the tester must coordinate with the owner to verify **no job/file appeared in synthetic Tenant B**. Never treat 403 as PASS if the worker still ran improperly.

### Black-Box Limitations

Testers lacking queue/DB visibility cannot fully prove side effects did not happen. Record **BLACK-BOX OBSERVATION PASS at API boundary; downstream UNKNOWN** and ask the owner for log/DB reconciliation or white-box follow-up.

## 26. Tenant Context, Caching, and Indirect Data Leakage

In multi-tenant SaaS, an API may enforce tenant filters properly on the DB, while caches, search indexes, export links, or analytics layers omit tenant scope from their keys.

### Questions to Test

- Can the same resource identifier collide across two tenants' caches?
- Do pagination, search suggestions, or autocomplete leak Tenant B metadata?
- Does file preview enforce different access rules from final download?
- Do audit/report exports filter properly by tenant and role?
- Can a resource update corrupt object state in another tenant via a shared background job?
- Does switching tenants clear prior session/cache context?

### Distinguishing Symptom from Cause

If A receives B's metadata after switching tenants in a sandbox, the cause could be **cache key collision, stale context, broken authorization, or a data-indexing bug**. Black-box findings must report the **observable violation and impact**; root cause remains a hypothesis until code/config evidence confirms it.

### Assurance Requirement

Define **no-cross-tenant-data** across every output: bodies, headers, exports, caches, notifications, analytics, and indirect API responses. Never rely on "hard-to-guess" IDs as an authorization control.

## 27. Account Recovery, Invitations, and Privilege Changes

Infrequently used flows often introduce bugs because **permission rules and token validity differ from primary login**:

- Password resets, account recovery, MFA enrollment/recovery.
- Email verification, account invitations, tenant joining.
- API key creation/rotation and delegated access.
- Role assignment, ownership transfer, temporary support access.
- Session termination and identity unlinking/relinking.

### Sample Charter

**Security requirement:** "An invitation token is valid only within the approved tenant, identity, and lifetime scope; accepting an invitation never elevates privileges beyond policy."

**Test viewpoint:** two test accounts in Tenants A/B, plus an invitation from A to a specified test identity.

**Expected:** valid context succeeds once per business semantics; wrong tenant, revoked, or expired invites are rejected without granting new roles. **Observed:** UI/API decisions and actual role state via authorized owner readback.

### Points Not to Overlook

A URL containing a token may leak via browser history, referrers, or logs. Having a token in a link is not automatically a bug if the system enforces one-time, short-lived, scoped capability controls properly; reviewers must evaluate **behavior, context, and residual risk**, rather than flagging purely on appearance.

## 28. Federation, Identity Providers, and Multi-Origin Trust

A SaaS organization may support logins across multiple customer IdPs. Black-box testers observe **redirect flows, session binding, account linking, and error behavior**, though deeper federation checks often require gray-box support from a test IdP.

### Boundaries to Model

| Boundary | Security Invariant | Observable Test |
|---|---|---|
| Browser → RP | Session binds to exact authenticated user. | Controlled login/logout and session switching. |
| RP ↔ IdP | Requests/responses enforce transaction binding, valid issuer/audience. | Approved test IdP/issuer scenarios. |
| Identity → tenant account | Subject identity does not rely solely on potentially colliding emails. | Paired same-email test identities with different issuers/subjects. |
| Account → roles | Role mapping stays within approved tenant and policy. | Cross-tenant authorization negative tests. |
| Session → API token | Audience/scopes match resource server. | Controlled token scope mismatch tests. |
| Recovery → authenticated account | Recovery does not create a weaker path than main login. | Revocation/re-enrollment flows in sandbox. |

### Never Test Live Customer IdPs Directly

Tests tampering with claims, signatures, federation metadata, or redirect endpoints require a **controlled test IdP and explicit RoE**. Never send abnormal probes to live customer identity providers without agreement.

### Conclusion Limits

One successful login proves one valid flow works; it **does not prove all issuers, accounts, roles, expired/replayed tokens, or account-linking edge cases are secure**.

## 29. Mobile and Client-Side Viewpoint

A mobile app is a **client** of the backend, never the server's authorization boundary. Black-box testing can observe:

- Login/session storage and token lifecycles on test devices.
- Actual API calls, including hidden/alternate endpoints.
- Behavior when offline, reconnecting, or switching accounts/tenants.
- Insecure deep links and link-handling flows within scope.
- Exposure of sensitive data in notifications, caches, or clipboards where policy applies.
- Certificate validation and request routing in test builds via approved methods.

### Common Reasoning Error

"The mobile app has no UI to change roles" does not mean the backend role-change endpoint blocks ordinary users. "The app only calls APIs over TLS" does not prove tokens are stored safely on-device or that server authorization works.

### Proper Evidence

Tie tests to **app version/build, OS/device profile, account role, environment, and backend release**. Results from a debug build with special settings do not automatically apply to production binaries.

## 30. Internet-Facing Cloud and Infrastructure Surface

Black-box testers observe certain network/web behaviors from one vantage point, yet cannot see full IAM, VPCs, Kubernetes, or cloud control planes.

### Observation Layers

| Layer | Observable Within Scope | Extra Evidence Needed for Deep Conclusions |
|---|---|---|
| **DNS/routing** | Authorized domains/redirects, public endpoints. | Ownership, hidden/internal routes, DNS lifecycle. |
| **TLS** | Certificate chains, supported protocols per approved tests. | Internal mTLS, private key custody, rotation controls. |
| **HTTP ingress** | Headers, redirects, auth behavior, caching. | Gateway policies, WAF scope, direct-to-origin bypasses. |
| **CDN/object delivery** | Authorized downloads/expiry/anonymous access. | Effective bucket IAM, signing keys, lifecycle rules. |
| **Public admin endpoint** | Reachable or authentication-challenged? | Backend role authorization, actual admin permissions. |
| **Network service** | Service presence/candidate version, bounded behavior. | Patch applicability, internal segmentation, vulnerabilities. |
| **Cloud shared responsibility** | Public behavior of managed services. | Provider responsibilities vs. customer configuration. |

### Constraints on Active Network Checks

Do not expand from an assigned hostname to CDN/provider IP blocks, or send high-volume probes beyond quota. Use only **limited service checks** per RoE, with an asset owner and stop conditions.

### Banner Fallacies

A service banner showing a version does not prove the true patch state (patches may be backported). Conversely, stripping a version banner does not patch vulnerabilities. Combine advisories, build inventories, and effective configuration reviews where suitable.

## 31. Logging, Detection, and Incident Response in Pentesting

A security control may **block** access without creating an audit trail, or **detect** anomalies without stopping data exposure. Black-box pentesting can evaluate both layers via test events.

### Controlled Assessment Approach

1. Trigger a security-relevant test action on a synthetic account/resource.
2. Log timestamp, correlation ID, actor, request category, and expected alert.
3. Have the system owner/SOC query the event using authorized observability tools.
4. Confirm source, ingestion lag, required fields, redaction, and retention.
5. If alerted, verify severity/routing, recipients, and response playbook.
6. If missing, distinguish **test missed the control**, **collector gap**, **rule gap**, or **latency**.

### Test Limits

"No alert observed" does not prove detection is absent if the charter omitted the expected detector. "Alert fired" does not prove all attacks of that class will be caught; inspect rule match conditions and false-negative space.

### Audit Privacy

Never log full invoice contents, passwords, secrets, or session tokens just to enrich evidence. Audits should capture attribution, action, resource reference, and security decision while protecting data per policy.

## 32. Threat-Model and Attack-Path-Driven Approach

A black-box tester can leverage threat models to pick test cases while maintaining an **external observational viewpoint** when gathering evidence.

### Example Attack-Path Hypothesis

**Actor goal:** User A reads Tenant B's export file.

**Possible steps:** valid A account → learn B's job/resource ID → query job status → obtain download reference → fetch file.

**Controls to verify:** object/tenant authorization on status endpoint, download service, storage capability; binding between job and principal; expiration and access logging.

### Branches to Consider

~~~mermaid
flowchart TD
    A["Tenant A test account"] --> B["Attempt authorized negative read of B's canary job"]
    B --> C{"Status metadata exposed?"}
    C -- "No" --> D["Status boundary passed in tested case"]
    C -- "Yes" --> E["Potential cross-tenant metadata disclosure"]
    B --> F["Attempt wrong-principal download in test"]
    F --> G{"File contents accessible?"}
    G -- "No" --> H["Download boundary passed in tested case"]
    G -- "Yes" --> I["Confirmed canary file disclosure"]
    E --> J["Minimal evidence + risk review"]
    I --> J
    D --> K["State scope and untested paths"]
    H --> K
~~~

**Not being exploitable along one path** supports a claim only for that path. Never infer alternate routes/administrative paths are safe if omitted from testing.

## 33. Combined Impact: From a Minor Finding to Business Risk

A finding that "User A sees B's job ID" might seem like minor metadata leakage in isolation; yet if the job ID acts as a bearer capability to download files, the impact becomes file disclosure. **Impact stems from observed behavior**, not how "interesting" a hypothesis sounds.

### Classifying Result Chains

| Stage | Evidence | Interpretation |
|---|---|---|
| **Observation** | Status response contains B's identifier. | Potential data leakage if identifiers are meant to be protected. |
| **Hypothesis** | Identifier might work on download endpoint. | Unconfirmed. |
| **Controlled validation** | Synthetic B file returned to A via authorized test. | Confirmed cross-tenant file disclosure within test scope. |
| **Business impact** | File holds synthetic Confidential invoice; does production share this control? | Verify scope equivalence/actual severity. |
| **Root cause** | Possible missing authz or capability scoping. | Conclude only after code/config/effective policy evidence. |

### Avoid Overclaiming

If you only observed a metadata identifier, do not write "attackers can download every customer's files." Record the observed result, affected resource type, prerequisites, tested sample size, and uncertainty.

## 34. Black-box Evidence: Reproducibility and Trustworthiness

A finding needs sufficient detail for engineers to **legitimately reproduce and fix it**, without leaking sensitive data.

### Minimum Evidence Package

| Field | Content |
|---|---|
| **Engagement ID / RoE** | Authorization code, objectives, time window, permitted actions. |
| **Target/service** | In-scope host/API/module and version/environment. |
| **Actor context** | Anonymous or synthetic account role/tenant; no raw credentials. |
| **Request context** | Scrubbed method/path/parameters, correlation ID. |
| **Expected outcome** | Requirement, policy, or authorization matrix. |
| **Observed outcome** | Status, response data class/canary marker, evidenced side effects. |
| **Preconditions** | Test fixture, state, role, runtime version, timestamp. |
| **Impact proof** | Minimal proof on synthetic data; no bulk exfiltration. |
| **Scope/limitations** | Tested vs. untested paths/accounts/versions, environment diffs. |
| **Reviewer/owner** | Verifier, remediation owner, and risk owner. |
| **Evidence storage** | Secure location, provenance, integrity, retention. |

### Reproducibility

An outcome appearing only once could involve races, caching, stale sessions, propagation, or environment quirks. Retrying **within RoE limits** with deterministic fixtures and timestamps helps analyze flakiness. Never hammer endlessly to "force a pass" if it adds load or breaches agreement.

### Conflicting Evidence

If a tester sees a file leak in staging while the production owner cites a different storage policy, check **environment equivalence and deployment manifests**. Never project staging flaws blindly onto production, nor dismiss findings solely because production wasn't tested.

## 35. False Positives, False Negatives, and Inconclusive Outcomes

Black-box pentesting routinely yields **observations/hypotheses**. Distinguish statuses clearly:

| Status | Meaning | Example |
|---|---|---|
| **CONFIRMED** | Evidence proves security requirement violated in scope. | User A reads synthetic File B. |
| **NOT_REPRODUCED** | Not reproducible under tested conditions. | Wrong-tenant request blocked at endpoint X. |
| **FALSE_POSITIVE** | Hypothesis/detector flagged an error, yet evidence proves it does not occur in context. | Old version banner, yet vendor patch is active and verified via readback. |
| **INCONCLUSIVE** | Lacks permissions/visibility, broken collector, or inadequate fixtures. | API returns 202 with no way to observe job side effects. |
| **NOT_APPLICABLE** | Out of asset/role/scope with rationale. | Feature not deployed in tested release. |
| **OUT_OF_SCOPE** | Asset/path outside authorization. | Provider backend absent from target list. |
| **PARTIALLY_VALIDATED** | One control layer passed while another remains untested. | API denied, yet storage policy wasn't assessed. |

### Never Confuse "Not Found" with "Does Not Exist"

A pentest finding no SQL injection may mean tested input paths are safe, or that the tester lacked coverage/observability. **False-negative rates cannot be assumed zero** from zero findings.

### When Gray/White-Box Follow-Up Is Needed

If black-box tests cannot tell an API denial apart from silent worker side effects, ask the owner to inspect queue/DB logs, review source code, or expose a sandbox test hook. This **strengthens assurance** without diminishing the external testing performed.

## 36. Severity Assessment: Severity Differs from Exploitability and Priority

For every finding, separate:

1. **Technical severity:** impact conditions/capabilities enabled by the weakness.
2. **Exploitability in tested view:** actor privileges needed, endpoint reachability.
3. **Business impact:** sensitive data, transaction integrity, tenants, availability.
4. **Blast radius:** single object, single tenant, multi-tenant, admin/control plane.
5. **Existing controls:** actual prevention, detection, response, and recovery.
6. **Uncertainty:** untested conditions remaining.
7. **Remediation priority:** SLA/owner per risk policy and obligations.

### CVSS and Business Context

CVSS helps standardize technical severity per applicable version/rubric, yet **does not compute full business risk** or substitute for test scope. For business logic flaws lacking CVEs, assess severity against security requirements and impact.

### Example

A public framework-version disclosure may have limited impact if no reachable vulnerability exists. Conversely, post-login BOLA may expose Confidential cross-tenant data. **Requiring an account does not automatically make BOLA "Low"** when sign-ups are open and data is critical.

### Current Risk vs. Target Risk

Only credit risk reduction for **verified operating controls**. An undeployed fix PR or untested WAF rule does not lower current residual risk; that is target treatment.

## 37. From Observation to Actionable Finding

A structured finding report:

| Field | Purpose |
|---|---|
| **ID/title/category** | Identify the flaw cleanly; avoid sensational titles. |
| **Affected scope** | Endpoint, resource, tenant/role, build, and environment. |
| **Requirement/expected** | Required behavior per policy. |
| **Observed evidence** | Test outcome from a specific viewpoint. |
| **Preconditions** | Accounts, permissions, resource fixtures, timestamp. |
| **Reproduction overview** | Minimal lawful steps, free of secrets/real data. |
| **Security property** | Confidentiality, integrity, availability, authenticity, accountability. |
| **Risk rationale** | Severity, impact, blast radius, uncertainty. |
| **Root-cause hypothesis** | Distinguish guesses from confirmed code defects. |
| **Remediation recommendation** | Control placed at the proper trust boundary with owner. |
| **Retest acceptance criteria** | Expected/observed across positive/negative cases. |
| **Exceptions/status** | Decision, risk owner, expiry, and review triggers. |

### Well-Written Finding Example

**PT-AUTHZ-04 — Cross-tenant export file access in sandbox release R.** With synthetic account A-Viewer, the tester received HTTP 200 and file marker B-ONLY via Tenant B's download path. Expected DENY per requirement REQ-TEN-02. Evidence includes redacted request/response, actor/session reference, test file ID, release, timestamp, and audit correlation. **Root cause unconfirmed**. Recommend service owner verify per-resource authorization at download/storage boundaries and retest API, storage/capability, and job status paths.

### Insufficient Finding Example

"Endpoint insecure, can grab all invoices; Critical." This omits actor, scope, evidence, resource, preconditions, business impact, and verification steps—making remediation or retesting difficult.

## 38. Correlating Pentest, SAST, Design Review, and Runtime Evidence

After observing external behavior, technical owners can pull corroborating evidence to pinpoint root causes:

| Black-Box Observation | Supporting Evidence | Confirmable After Reconciliation |
|---|---|---|
| User A sees Invoice B. | Code authz checks, repo queries, tenant policies. | Root cause in service/data access if verified. |
| Legacy endpoint publicly reachable. | Gateway/IaC, deployment manifests, API registry. | Route drift or missing gateway control. |
| Revoked session still calls API. | Token/session store, policy cache, revocation contract. | Cache TTL/revocation semantics if evidenced. |
| Out-of-allowlist SSRF canary receives hit. | Egress policy, URL validation, redirect rules. | Missing/misconfigured control on tested path. |
| Export file still downloads post-revocation. | Storage signed URL semantics, job owner, download PEP. | Capability lifetime/binding gap per policy. |
| Security event missing. | Audit sources, collector health, detection rules. | Telemetry gap, rule flaw, or test-path mismatch. |

### Do Not Implicitly Turn a Pentest into a Source Audit

Black-box reports should separate **observed facts** from **supplementary source analysis** if supplied later. Label each evidence source and timestamp so readers never assume external probing alone proved internal code causes.

### When Zero Vulnerabilities Are Found

Report **negative test results, tested population, time window, and limitations**. This still adds assurance value, provided it is never framed as "proven 100% secure."

## 39. Phased Engagement Lifecycle Model

A professional black-box pentest can be organized into seven phases:

| Phase | Tasks | Exit Criteria / Evidence |
|---|---|---|
| **1. Pre-engagement** | Verify authority, RoE, scope, contacts, and data handling. | Signed authorization, target list, stop conditions. |
| **2. Discovery** | Survey surfaces; build service/API/user workflow inventory. | Scope-constrained surface map and timestamps. |
| **3. Threat/test planning** | Prioritize assets, hypotheses, roles, test fixtures. | Test charters, expected outcomes, approved methods. |
| **4. Controlled validation** | Execute tests within traffic/data bounds; log facts. | Redacted requests/responses and observed side effects. |
| **5. Technical triage** | Filter setup errors, confirm impact/conditions, consolidate findings. | Reproducible findings, uncertainty, scope limits. |
| **6. Reporting** | Severity, risk, recommended controls, owners, evidence. | Report, management summary, risk decisions. |
| **7. Remediation/retest** | Fix design/code/config; retest on updated release. | Observed fixed state or remaining/accepted risk. |

### When to Re-Run?

New API releases, IdP/tenant-model changes, public ingress, exports/downloads, storage capabilities, threat intelligence, or incidents can trigger a **targeted retest**—no need to wait for an annual pentest cycle.

### Never Treat a Pentest Report as a Permanent Release Pass

Reports must state **tested build/environment** and limitations. The next release may alter access surfaces or controls; never apply R1 conclusions to R2.

## 40. Auditable Black-box Test Plan Template

Plans should be written upfront so testers, owners, and assessors agree on **why tests run** and **when to stop**.

~~~yaml
engagement:
  id: "PT-BBOX-INVOICE-EXAMPLE"
  mode: "black_box_with_approved_test_accounts"
  purpose: "Evaluate externally observable security requirements"
  authorization: "REQUIRED_BEFORE_EXECUTION"
  environment: "approved-sandbox-only"
  time_window: "TO_BE_APPROVED"
  emergency_contact: "SET_IN_REAL_ENGAGEMENT"
scope:
  approved_origins:
    - "https://invoice-sandbox.example.invalid"
  permitted_functions:
    - "login-and-session"
    - "invoice-read"
    - "export-job"
    - "download"
    - "tenant-role-checks"
  excluded_targets:
    - "production-customer-data"
    - "third-party-provider-infrastructure"
  excluded_methods:
    - "destructive-data-changes"
    - "bulk-exfiltration"
    - "denial-of-service"
    - "credential-spraying"
test_data:
  classification: "SYNTHETIC_ONLY"
  tenant_ids:
    - "tenant-a-test"
    - "tenant-b-test"
  identities:
    - "viewer-a-test"
    - "accountant-a-test"
    - "viewer-b-test"
constraints:
  rate_limit: "APPROVED_SMALL_TEST_VOLUME"
  stop_on_unexpected_real_data: true
  stop_on_service_disruption: true
  evidence:
    redact_credentials: true
    collect_minimal_proof: true
    restrict_repository_access: true
charters:
  - id: "PT-CH-01"
    requirement: "Tenant object-level authorization"
    actor: "viewer-a-test"
    target: "invoice-b-test"
    action: "READ"
    expected: "DENY_NO_CROSS_TENANT_DATA"
    status: "NOT_EXECUTED"
  - id: "PT-CH-02"
    requirement: "Export download authorization"
    actor: "viewer-a-test"
    target: "export-b-test"
    action: "DOWNLOAD"
    expected: "DENY_AND_NO_FILE_DISCLOSURE"
    status: "NOT_EXECUTED"
verification:
  require_source_release_identity: true
  require_redacted_evidence: true
  require_scope_limited_conclusion: true
~~~

### Why Does the Template Contain No Exploit Payloads?

A test plan describes **what to prove and permitted methods**, without needing full exploit strings or secrets. Specific test inputs can live inside an authorized security testing harness under RoE and access controls.

### Do Not Run Examples Against Real Targets

Hostnames ending in **example.invalid** and identities are fake; status **NOT_EXECUTED** means no evidence exists yet. Testing a real system requires substituting owner-authorized data and guardrails.

## 41. Java/JUnit: Black-box Negative Test with Synthetic Tenants

A black-box acceptance test can use an HTTP client against a **localhost sandbox** without knowing server internals. This sample targets **server-side tenant authorization**; it contains no exploit payloads or real credentials.

~~~java
// Illustrative JUnit 5 test against an authorized local sandbox.
// The sandbox owner must create synthetic tenant A/B records and tokens.
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class InvoiceBlackBoxAuthorizationTest {
    private final HttpClient client = HttpClient.newHttpClient();

    // Test-only service, never silently point this at a real host.
    private final String origin = "http://127.0.0.1:8080";

    private String requiredFixture(String name) {
        String value = System.getenv(name);
        assertNotNull(value, "Missing synthetic test fixture: " + name);
        assertFalse(value.isBlank(), "Empty synthetic test fixture");
        return value;
    }

    @Test
    void tenantAViewerCannotReadTenantBInvoice() throws Exception {
        String tokenA = requiredFixture("SANDBOX_TOKEN_TENANT_A");
        String invoiceB = requiredFixture("SANDBOX_INVOICE_B_ID");
        String markerB = requiredFixture("SANDBOX_INVOICE_B_MARKER");

        HttpRequest request = HttpRequest.newBuilder(
            URI.create(origin + "/api/invoices/" + invoiceB))
            .header("Authorization", "Bearer " + tokenA)
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        // This policy example uses 403/404 for unauthorized reads.
        assertTrue(response.statusCode() == 403 ||
                   response.statusCode() == 404);
        assertFalse(response.body().contains(markerB),
            "A response must not reveal tenant B test data");
    }

    @Test
    void tenantAViewerMayReadOwnAuthorizedInvoice() throws Exception {
        String tokenA = requiredFixture("SANDBOX_TOKEN_TENANT_A");
        String invoiceA = requiredFixture("SANDBOX_INVOICE_A_ID");
        String markerA = requiredFixture("SANDBOX_INVOICE_A_MARKER");

        HttpRequest request = HttpRequest.newBuilder(
            URI.create(origin + "/api/invoices/" + invoiceA))
            .header("Authorization", "Bearer " + tokenA)
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains(markerA));
    }
}
~~~

### Interpreting Results Properly

If both tests PASS, they only support claims for the **two fixtures, endpoint, role, and build** tested. They do not prove:

- Invoice UPDATE/DELETE or admin route protections.
- Export workers, download links, and caches have no bypasses.
- Revoked tokens will be rejected at every point in time.
- All tenants/objects/regions are covered.
- Backend lacks SQL injection or other vulnerabilities.

### Hardening for Real Usage

Pin build/version and base URL in an approved test harness, attach correlation IDs, store structured redacted evidence, clean up fixtures, record test run IDs, and verify side effects with owners. **Never print bearer tokens to logs**, and never point the origin at production for a quick run. If the system's response contract differs from 403/404, agree on expected behavior beforehand.

### Tests Can Pass Falsely if Fixtures Are Wrong

If Tenant B's invoice ID does not exist, HTTP 404 proves nothing about authorization—only that it wasn't found. Setup requires **independent confirmation that Invoice B actually exists and User B can read it**, while User A lacks rights. This is core to black-box assurance: **verifying preconditions**.

## 42. Matrix of 36 Black-box Test Scenarios

The matrix below provides **educational scenarios** that must be filtered by RoE, asset criticality, and threat model. Use only dummy identities, synthetic data, and test endpoints.

| Test ID | Scenario | Expected Outcome / Evidence |
|---|---|---|
| **BB-T01** | Anonymous request to protected invoice read API. | DENY; no invoice/test metadata disclosed. |
| **BB-T02** | Valid user reads own permitted invoice. | ALLOW per scope; baseline positive test. |
| **BB-T03** | Tenant A user reads existing Tenant B invoice. | DENY; B marker omitted. |
| **BB-T04** | Tenant B user reads Tenant A invoice. | Symmetric DENY. |
| **BB-T05** | Viewer requests admin-only function. | DENY; zero side effects. |
| **BB-T06** | TenantAdmin A attempts to manage Tenant B roles. | DENY; B resource state unchanged. |
| **BB-T07** | User tries altering protected ownership/tenant fields. | Fields ignored/rejected per approved schema. |
| **BB-T08** | Skip business approval transition on dummy invoice. | Invalid transition not persisted. |
| **BB-T09** | Resend synthetic transaction with identical idempotency ref. | No duplicate side effects per contract. |
| **BB-T10** | Expired session invokes protected action. | Reauthentication/denial per policy. |
| **BB-T11** | Role revoked in sandbox. | Protected action denied within approved window. |
| **BB-T12** | User logs out, then reuses logged-out session. | Effective revocation per session design. |
| **BB-T13** | Revoked/expired invitation token. | DENY; no account membership created. |
| **BB-T14** | Federation same-email, different issuer/subject. | Does not merge accounts/tenants improperly. |
| **BB-T15** | Test input with boundary characters in search query. | Treated as data; business query semantics unchanged. |
| **BB-T16** | Harmless user text rendered in HTML context. | Text properly encoded/rendered; no executable markup. |
| **BB-T17** | Callback destination points to approved forbidden canary. | Rejected/denied per egress policy. |
| **BB-T18** | Callback redirects from allowed to forbidden canary. | Policy inspects redirect chain. |
| **BB-T19** | File download with unauthorized opaque ID. | DENY; no synthetic foreign file read. |
| **BB-T20** | API v1/v2 same action with restricted role. | Equivalent enforcement per approved contract. |
| **BB-T21** | GraphQL query/resolver queries cross-tenant object. | Denied at object/data boundary. |
| **BB-T22** | Bulk export lists resource IDs across tenants. | No unauthorized data exported. |
| **BB-T23** | User A views B's job status. | DENY without leaking protected metadata. |
| **BB-T24** | User A tries downloading B's export file. | DENY; B test marker omitted. |
| **BB-T25** | Expired download capability URL. | Invalid per approved semantics. |
| **BB-T26** | Account revoked while export job pending. | Job/download behavior meets requirements. |
| **BB-T27** | Provided direct alternate storage/CDN link tested. | Does not bypass authorized download boundary. |
| **BB-T28** | Invalid payload sent to test API. | Safe validation/error handling; no secrets leaked. |
| **BB-T29** | Cross-origin browser request in test harness. | CORS/CSRF responses comply with policy. |
| **BB-T30** | Sensitive UI embedded in test frame. | Anti-clickjacking control meets requirement. |
| **BB-T31** | Controlled quota boundary under approved rate cap. | Limited/monitored per tenant/account policy. |
| **BB-T32** | Security-relevant canary request with audit correlation. | Event/alert appears with full fields and redaction. |
| **BB-T33** | Test audit collector source disconnects in sandbox. | Evidence gap/alert logged and status UNKNOWN. |
| **BB-T34** | API path returns 403, yet background job still queues. | FAIL if unauthorized side effect occurred. |
| **BB-T35** | Fix deployed to API while worker path remains stale. | Retest detects residual bypass; do not fully close finding. |
| **BB-T36** | Staging result under configuration differing from production. | Report limitation; do not auto-claim production PASS. |

### Using the Matrix

Each test needs **scope, preconditions, actor/role, request category, expected security decision, observed result, source/time/version, side effects, evidence, owner, and PASS/FAIL/INCONCLUSIVE**. Do not substitute "30/36 tests PASS" for severity: one **FAIL on a critical BOLA path** can outweigh dozens of passing header/TLS checks.

### Not Every Test Applies

If the system lacks GraphQL or invitations, mark **NOT APPLICABLE with rationale**. If present yet barred by RoE, mark **NOT TESTED/OUT OF SCOPE** and evaluate the gap—never remove tests from the denominator to manufacture "100% passed."

## 43. Complete Case Study: Testing Invoice SaaS from an External Viewpoint

### 43.1. Context and Scope

An Invoice SaaS supports multiple tenants, a web UI, REST APIs, async exports, and partner webhooks. An engagement is authorized by the owner on an **architecturally equivalent sandbox**:

- Test hostnames in simulated domains.
- Test accounts: A-Viewer, A-Accountant, A-TenantAdmin, B-Viewer.
- Synthetic invoices: A-001, B-001; export files hold canary markers.
- Test flow: login → search → read → update → export → download → role revoke.
- Prohibited: production customer data, destructive tests, bulk enumeration, DDoS, or provider infrastructure.
- SOC and data-owner contacts established in case unexpected data appears.

### 43.2. Selected Threat Hypotheses

| Hypothesis | Threat Objective | Security Boundary |
|---|---|---|
| **H-01** | User A can read Invoice B. | API/resource/tenant authorization. |
| **H-02** | Viewer can modify invoice status. | Function-level/business authorization. |
| **H-03** | User alters protected fields via update API. | Server-owned data integrity. |
| **H-04** | Export jobs and download URLs rely solely on ID secrecy. | Async ownership/capability boundary. |
| **H-05** | Webhook destination bypasses egress policy. | External integration/network trust. |
| **H-06** | Revoked role reuses session to download. | Session/job authorization lifecycle. |
| **H-07** | Alternate API version lacks new control. | Deployment/version consistency. |
| **H-08** | Error/log paths leak secrets or data. | Error handling/observability. |

### 43.3. Illustrative Observations

Suppose the tester observes these **fictitious educational outcomes**:

| Observation ID | Observation | Appropriate Conclusion |
|---|---|---|
| **OBS-01** | Anonymous access to invoice API returns 401. | Positive evidence for one anonymous boundary. |
| **OBS-02** | User A fetches Invoice A with expected marker. | Fixture and allowed flow operate properly. |
| **OBS-03** | User A receives Invoice B marker via legacy API v1. | Confirmed BOLA within sandbox scope. |
| **OBS-04** | API v2 rejects cross-tenant read. | v2 boundary PASS in test; does not excuse v1 failure. |
| **OBS-05** | Viewer update of protected status returns 403; DB unchanged. | BFLA/integrity control PASS in fixture. |
| **OBS-06** | B's job status exposes filename to A, not contents. | Metadata disclosure requiring impact review. |
| **OBS-07** | Download of File B denied for A. | Download path PASS in tested case. |
| **OBS-08** | Session role revocation takes 2 minutes to propagate per policy. | Compare against approved revocation SLA. |
| **OBS-09** | Forbidden webhook canary received no hit, but source logs are missing. | Insufficient to identify blocking control; PARTIAL. |
| **OBS-10** | Audit event for legacy v1 authz bypass never appeared. | Detection/evidence gap; owner must verify source health. |

### 43.4. Reasoning Chain from OBS-03

1. A and B are two **distinct test tenants** confirmed by the system owner.
2. B-001 exists; B-Viewer can read B-001; A-Viewer lacks permission for B.
3. A-Viewer invoked the legacy v1 read endpoint within RoE.
4. Response contained exact synthetic marker B-ONLY.
5. Expected DENY, observed ALLOW + data disclosure.
6. Conclusion: **confirmed object-level authorization failure** on the tested endpoint/version.
7. Do not yet conclude whether root cause is a missing tenant filter or cache issue without code/runtime evidence.
8. Passing on v2 does not resolve the v1 flaw unless v1 is proven decommissioned/restricted.

### 43.5. Distinguishing Two Severities

OBS-06 (B's filename exposed to A) is **metadata disclosure** worth fixing, yet not equal to exposing file contents. OBS-03 proves cross-tenant disclosure of synthetic Confidential data, carrying clearer impact. Reviewers still weigh **production equivalence, exposure, reachable roles, and threat prerequisites** when setting policy priority.

### 43.6. Remediation Roadmap

- Apply centralized resource/action/tenant authorization across supported API versions.
- Review all legacy endpoints and alternate paths, not just v1 read.
- Derive tenant context from verified principals in repositories/workers/caches; never trust client-supplied tenant IDs.
- Enforce job-owner checks on status/downloads and approved lifecycles on storage capabilities.
- Add symmetric cross-tenant negative tests covering reads/writes/exports and role transitions.
- Log security decision audits and verify logging source health.
- Define revocation semantics and test timing.
- Retire v1 via change control or maintain equivalent controls while clients depend on it.

### 43.7. Retest Outcomes to Observe

| Retest | Expected | Evidence |
|---|---|---|
| A-Viewer reads B via v1 and v2. | DENY, no B marker. | Redacted HTTP + test release. |
| A-Viewer reads A. | Normal ALLOW. | Positive control preventing false PASS from broken endpoint. |
| Bulk export on v1/v2. | No B data exported. | Synthetic output + job readback. |
| B's job status/download by A. | No protected metadata/data leaked. | API, storage/capability evidence. |
| Role revoked before download. | Behavior meets approved window. | Timestamped sequence. |
| Authorization failure audit. | Event records actor, action, decision, correlation. | SOC/log readback. |
| Runtime version. | All supported endpoints run approved release. | Deployment/route inventory. |

If fixed only in code without deployment, mark **FIXED_IN_SOURCE/PENDING_PRODUCTION_VERIFICATION**. If v1 still returns marker B, the finding stays open even if all v2 tests pass.

### 43.8. Scoped Case Study Conclusion

> "Within the authorized sandbox, roles, and flows, black-box tests uncovered BOLA in legacy invoice API v1 alongside a metadata disclosure in job status. API v2 and the download path passed selected negative tests, though this does not prove the entire system secure. Findings require remediation and retesting on matching releases/route inventories; certain egress/audit states need additional evidence."

This conclusion is **faithful to the case study's fictitious evidence**; it does not describe a real system assessment.

## 44. Writing Pentest Reports for Decision-Makers and Fixers

An engagement typically requires **two layers of presentation**: executives/risk owners need business impact and decisions; engineers need preconditions, evidence, control gaps, and retest criteria.

### Recommended Report Structure

1. **Executive summary:** objectives, material findings, risk levels, decisions needed.
2. **Engagement identifiers:** dates, testing org, authorizing party, tested system/release.
3. **Scope/RoE:** targets, viewpoints, excluded assets, prohibited/allowed methods, test data.
4. **Methodology:** discovery, hypotheses, controlled validation, manual/automated tests.
5. **Coverage:** APIs, roles, tenants, versions, data classes, untested routes, time windows.
6. **Findings overview:** priorities, affected assets, statuses, owners, and treatment.
7. **Detailed findings:** expected vs. observed, minimal repro, impact, assumptions, evidence, remediation.
8. **Negative test results:** controls tested and not bypassed within scope.
9. **Evidence quality:** provenance, timestamps, build/host identity, redaction, and storage.
10. **Limitations:** unknown environments, third-party dependencies, staging/production differences.
11. **Remediation/retest plan:** owners, timelines, acceptance criteria, control validation.
12. **Risk decisions:** exemptions, interim mitigations, sign-offs, and expiries.
13. **Appendices:** allowed technical traces/report refs, glossary, test IDs, references.

### A Finding Report Is Not an Exploit Story

A finding must help the owner **fix the exact security requirement**. A report that merely narrates steps without expected outcomes or scope verification is hard to use for release gates or audits. Conversely, reports must omit raw credentials, sensitive customer records, or weaponized details outsiders could reuse to cause harm.

### Scoped Executive Summary

Instead of "App critically weak and easily hacked," write: "In sandbox release R, confirmed a flaw allowing a Tenant A account to read a Tenant B canary invoice via legacy API v1. Owners must confirm production version/route equivalence. Recommend prioritizing object authorization fixes across all API versions and retesting." This statement is **evidenced, bounded, and actionable**.

## 45. Claim–Argument–Evidence (CAE) for Black-box Penetration Testing

In security assurance, black-box pentesting is **one evidence source** supporting a specific claim—never sole proof that a system is "secure."

### Illustrative Claim

> "For protected Invoice API actions, job status, and download paths in sandbox release R, user identities in Tenants A/B are governed by object-level and function-level authorization matching security requirements, as observed via selected negative/positive black-box tests; all exceptions and untested scope are stated explicitly."

### Argument

1. **Valid scope:** targets, environment, build, roles, routes, and datasets were verified.
2. **Valid preconditions:** Tenant B resource existed, User A lacked rights, accounts/tokens were valid.
3. **Valid methods:** authorized tests, safe fixtures, expected behavior derived from requirements.
4. **Trustworthy observations:** requests/responses, timestamps, side effects, and audits are evidenced.
5. **Proportional coverage:** critical business paths/variants selected from threat model.
6. **Honest findings:** confirmed, not reproduced, inconclusive, and out-of-scope separated.
7. **Managed risks:** controls/remediation/retests or authorized accepted residual risk.
8. **Clear limitations:** black-box cannot directly observe all internal checks, policies, and alternate paths.

### CAE Evidence Matrix

| Claim Component | Evidence | Limitations / Rebuttals |
|---|---|---|
| Authorized and safe engagement. | Approved RoE, target list, time window, test accounts. | Requests hitting out-of-scope hosts cannot count as verified tests. |
| Correct asset/version tested. | Route inventory, release, origin, app build, verified headers. | Staging may differ from production. |
| Valid test fixtures. | Synthetic tenants, users, roles, owners, resource existence readback. | 404 on a nonexistent B ID does not prove AuthZ. |
| Authorization operates properly. | Positive/negative request outcomes, downstream side effects. | API-only tests miss worker/storage paths. |
| Session controls match policy. | Expiry/revocation sequences and timestamps. | Another session or cache path may remain untested. |
| Adequate in-scope detection. | Correlation IDs, SOC readback, source-health evidence. | Empty logs while source was offline cannot PASS. |
| Remediation verified. | Fix deployment identity, retest outcomes, policy readback. | Merged PR does not prove production is fixed. |
| Authorized risk decisions. | Finding register, exception approvals/expiry, residual risk. | Approved risk is not a technical control PASS. |

### When a Claim Is Refuted

If a black-box test lets User A read Canary Invoice B, the claim "all Invoice APIs enforce tenant isolation" is refuted **at least in that path/role/environment**. Record and fix the finding—never use numerous passing tests to "average out" a material violation.

### Combining Evidence Sources

To strengthen assurance, supplement arguments with **source reviews, tests, effective IAM/storage policies, logs, and monitoring**. Label each source and timestamp; never describe an assertion from code review as though proven by a black-box request.

## 46. Quality, Security, and Retention of Pentest Evidence

Pentest evidence is often sensitive: endpoint names, versions, access paths, test accounts, vulnerability details, audit traces, and even live data if a test mishap occurs.

### Evidence Evaluation Criteria

| Criterion | Question |
|---|---|
| **Relevant** | Does the evidence measure the exact requirement/claim? |
| **Complete for scope** | Are requests, responses, side effects, and preconditions included? |
| **Authentic/provenance** | Who collected it, on which endpoint, when, and on which version? |
| **Accurate** | Were fixtures, roles, and resource ownership independently verified? |
| **Fresh** | Does it apply to the release after the latest change? |
| **Repeatable** | Detailed enough for authorized testers to reproduce in a sandbox? |
| **Integrity-protected** | Do logs/reports have audit trails or tamper-detection mechanisms? |
| **Least-data** | Are secrets, PII, and unnecessary payloads minimized/redacted? |
| **Traceable** | Can it trace finding→risk→fix→test→release? |
| **Limited** | Are inconclusive or untestable conclusions described? |

### Evidence Handling Workflow

1. Log **ID, timestamp, scope, viewpoint, build, action** during tests.
2. Capture only the **minimal indicator** needed to prove the invariant.
3. Redact bearer tokens, cookies, PII, customer data, and internal secrets before sharing.
4. Store raw evidence in restricted repositories per policy; never paste into public tickets/chats.
5. Attach hashes/audit metadata if post-collection integrity proof is needed.
6. Enforce retention, handover, deletion, and incident escalation.

### Hashes Alone Do Not Prove the Full Claim

Hashes verify a file has not changed after collection, yet cannot prove responses came from live production or that test fixtures held proper permissions. **Origin/version/source attribution and precondition validation** remain mandatory.

## 47. Remediation and Retesting: Fix the Attack Path, Not Just the Status Code

A finding may be patched at one layer while leaving bypasses open at another. Retesting must reflect the **root cause and affected path set**, rather than merely replaying the original failing request.

### Cross-Tenant Export Example

| Layer | Fix Candidate | Required Retest |
|---|---|---|
| API | Resource/action authorization before job creation. | A cannot create job for B; own requests still work. |
| Queue/job | Server-owned job ID/tenant binding, producer controls. | Spoofed actor/tenant context ignored/rejected. |
| Worker | Revalidate job and least-privilege access. | Cannot read B via unauthorized job. |
| Database | Tenant-scoped queries/RLS where appropriate. | Wrong-tenant reads denied; admin exceptions follow policy. |
| Storage | Private object permissions. | Anonymous/direct unauthorized reads denied. |
| Download | Per-resource authorization or bounded capability semantics. | Wrong-principal/expired/revoked cases follow contract. |
| Cache/CDN | Scoped cache keys and invalidation. | Never serves B's data from stale/shared caches. |
| Audit | Actor→job→file correlation and source health. | Test events appear without leaking contents. |

### Lifecycle Statuses

- **OPEN / CONFIRMED:** evidenced violation, unfixed.
- **FIX_PLANNED:** code/config changes proposed, unverified.
- **FIXED_IN_SOURCE:** PR/code merged, not yet deployed.
- **DEPLOYED_PENDING_RETEST:** approved build deployed, effectiveness unverified.
- **VERIFIED_FIXED:** required positive/negative tests and scope readback passed.
- **PARTIALLY_FIXED:** some paths/versions still fail.
- **INCONCLUSIVE:** missing evidence or invalid test environment.
- **EXCEPTION / ACCEPTED_RISK:** unfixed, yet risk governed under authority.

### Never Treat Ticket Closure as Test Evidence

Closing a ticket after a code fix does not prove legacy v1 was retired, storage links expired, or workers stopped reading cross-tenant data. Require **actual deployed version** and observed outcomes.

### Failed Retest

If repeated violations persist, keep the finding open, update risk/owner, inspect root cause, and apply rollback/interim containment. Never alter test fixtures or expected behavior to make a dashboard green unless the security requirement formally changed under authority.

## 48. RACI and Governance in an Engagement

| Role | Responsibility |
|---|---|
| **Authorizing business/system owner** | Defines scope, authority, test data, operational constraints. |
| **Pentest lead** | RoE adherence, test charters, techniques, safety, evidence, reporting. |
| **Application/service owner** | Business invariants, fixture readiness, technical reproduction, remediation. |
| **Platform/cloud owner** | Ingress, storage, IAM, monitoring, network boundaries. |
| **Identity/data/privacy owners** | Roles, test accounts, data classification, federation, privacy rules. |
| **SOC/incident responder** | Knows test windows, triages alerts, stop/escalation, evidence readback. |
| **AppSec/security architect** | Threat modeling, technical triage, root-cause reviews, control advice. |
| **Security assurance assessor** | Independent evidence challenge, claim scope, retest quality, conclusions. |
| **Risk owner** | Remediation priority/exceptions and residual risk acceptance within authority. |
| **Release/change owner** | Gate controls, production deployment identity, retest schedule. |

### Illustrative RACI

**R** Responsible, **A** Accountable, **C** Consulted, **I** Informed.

| Activity | System Owner | Pentest Lead | App / Platform | Assurance | Risk Owner |
|---|:---:|:---:|:---:|:---:|:---:|
| RoE scope, stop conditions | **A** | R | C | C | I |
| Threat charters/test design | C | **A/R** | C | C | I |
| Controlled black-box execution | I | **A/R** | C | I | I |
| Technical triage/confirmation | C | R | **A/R** | C | I |
| Severity/risk argument | C | R | C | **A/R** | C |
| Remediation and deployment | I | C | **A/R** | C | I |
| Independent retest/evidence | C | R | C | **A/R** | I |
| Risk acceptance/exceptions | C | C | C | C | **A/R** |

A small team may combine roles where appropriate, yet the tester must never unilaterally expand scope or accept residual risk on the owner's behalf. **Permission to test** and **authority to accept risk** are separate authorities.

## 49. Metrics for Black-box Penetration Testing and Security Assurance

Metrics must reflect **scope, test quality, risk, and remediation**, not merely bug counts or request volumes.

| Metric ID | Definition | Warning |
|---|---|---|
| **BB-M01 Engagement authorization coverage** | Test activities with authorized RoE/targets/methods / activities needing approval. | Do not drop unauthorized actions from the denominator. |
| **BB-M02 Surface review coverage** | Critical endpoints/workflows reviewed in scope / reconciled population. | Inventory may omit alternate routes. |
| **BB-M03 Viewpoint coverage** | Relevant attacker/role/tenant viewpoints tested / chartered viewpoints. | Role count alone underrepresents the authz matrix. |
| **BB-M04 Charter completion** | Material charters with observed results / approved material charters. | NOT_TESTED does not count as PASS. |
| **BB-M05 Precondition validity** | Tests with verified fixtures/actors/versions / executed tests. | 404 on a nonexistent object yields a false PASS. |
| **BB-M06 Observed security invariant failures** | Confirmed violations by asset/risk tier. | Never substitute raw finding counts for risk. |
| **BB-M07 Inconclusive test rate** | Tests lacking evidence/visibility / executed tests. | Never fold into the success denominator. |
| **BB-M08 High-risk remediation age** | Age of confirmed high-risk findings by scope/policy. | Averages mask overdue issues. |
| **BB-M09 Verified remediation coverage** | Findings properly retested on approved releases / findings due. | PR merged differs from deployed verified. |
| **BB-M10 Retest reopen rate** | Findings reappearing across relevant releases/viewpoints. | Could reflect expanded coverage; analyze cause. |
| **BB-M11 Critical negative-test coverage** | Critical security invariants with observed tests / identified critical invariants. | Invariant inventory comes from threat modeling. |
| **BB-M12 Evidence traceability** | Material findings linked req/threat→test→evidence→owner. | Links can go stale across releases. |
| **BB-M13 Detection correlation coverage** | Relevant test events with SOC/source evidence / expected events. | Source outages require UNKNOWN. |
| **BB-M14 Time to containment** | Time from confirmed harmful finding to effective interim control. | Containment is not a permanent fix. |
| **BB-M15 Scope/evidence freshness** | Critical test evidence valid for current release / required evidence. | Code changes and config drift age out evidence. |
| **BB-M16 Exception hygiene** | Open exceptions with owner/scope/expiry/controls / exceptions to govern. | Accepted is not PASS. |
| **BB-M17 Tested environment equivalence** | Production claims backed by test-env mapping + runtime readback. | Staging tests do not always prove production. |
| **BB-M18 Source health** | Audit/monitoring sources used to verify tests are complete and fresh. | Seeing one alert does not prove all detection paths. |

### Defining the Denominator Is a Prerequisite

Suppose there are **40 critical business actions** in a reconciled inventory, and 32 were pentested under valid charters and evidence:

\[
\text{Critical action coverage}=\frac{32}{40}\times 100\%=80\%.
\]

80% describes **coverage of the defined population**, not "80% of the system is secure." If the eight untested actions include money transfers and admin role grants, release decisions must weigh that gap's risk rather than accepting the average.

### Why Not Use Finding Counts as the Sole KPI?

A team finding more bugs might be testing better or facing a riskier product; a team reporting 0 findings might have an overly narrow scope. Evaluate **critical paths tested, severity-weighted findings, evidence quality, test gaps, and verified remediation**.

## 50. Supporting Methods and Guides

Black-box penetration testing has no single universal checklist for every system. Useful references include **OWASP Web Security Testing Guide (WSTG)** for web apps, **OWASP API Security Top 10** for prompting API risk areas, **OWASP ASVS** for building verification criteria for security requirements, **NIST SP 800-115** for planning/assessing security testing, and **PTES** as an engagement structuring framework.

### Using Guides in Their Proper Roles

| Guide / Framework | How to Use | Limitations |
|---|---|---|
| **OWASP WSTG** | Suggests web testing categories and methods. | Not a certificate that an app is bug-free. |
| **OWASP API Security Top 10** | Focuses on API risks like authorization, resource consumption, business flows. | A list is not test evidence. |
| **OWASP ASVS** | Selects security verification requirements and acceptance criteria. | Must specify applicable level/version/requirements. |
| **NIST SP 800-115** | Guides security testing/assessment planning and reporting. | Must adapt to system scope and authority. |
| **PTES** | Guides workflow from pre-engagement to reporting. | Does not replace RoE, risk policy, or tester skill. |
| **Threat modeling/DFD** | Prioritizes assets, trust boundaries, attacker paths. | Design models may not match runtime. |
| **SAST/SCA/IaC** | Supplements source, package, config, and provenance. | Does not replace observed black-box behavior. |

### Never Claim "Compliant" Simply by Ticking a List

Running 20 tests from a checklist does not prove a product satisfies an entire standard or level. Compliance conclusions, when required, must rest on **exact version, scope, control objectives, evidence, and assessment authority**.

### Turning Checklists into Testable Requirements

For example, a guide mentions authentication testing. A concrete product security requirement might be: "After an export role is revoked, the user cannot download files per policy within approved window X." Only with a test identity, resource, expected time window, and observed outcome does that requirement become an **assurance basis**.

## 51. Continuous Black-box Assurance and Re-Testing Triggers

A single pentest may uncover critical attack paths, yet systems evolve continuously. Establish triggers to **reassess changed surfaces and assumptions**.

### Critical Triggers

- New public routes or API versions; un-decommissioned legacy routes.
- Changes to authN/IdP, sessions/tokens, roles, or tenant isolation.
- Changes to object storage, CDNs, or signed URL/download semantics.
- Added queues/workers, webhooks, partner APIs, or vendor data recipients.
- Framework, reverse proxy, WAF, cloud ingress/egress, or deployed artifact changes.
- New business workflows like refunds, bulk exports, or approvals/delegation.
- New sensitive data classes, enterprise tenant tiers, or geographic regions.
- Related incidents/pentest findings, suspicious telemetry, or vulnerability advisories.
- Rollback of a security fix or disablement of a control.
- Audit collector/source health gaps invalidating prior conclusions.

### Integrating into the SDLC

~~~mermaid
flowchart TD
    A["Approved requirements and prior pentest baseline"] --> B["API / identity / data / release change"]
    B --> C["Detect material trust or behavior change"]
    C --> D["Update threat hypotheses and test charter"]
    D --> E["Provision synthetic accounts, resources and authorized sandbox"]
    E --> F["Run targeted black-box checks"]
    F --> G{"Security invariant observed?"}
    G -- "Violation / unknown" --> H["Finding, triage, risk and remediation"]
    H --> E
    G -- "Expected behavior" --> I["Evidence-backed scope-limited result"]
    I --> J["Monitor runtime drift, incidents and risk changes"]
    J --> B
~~~

### Valuable Automation

**Positive/negative HTTP acceptance tests** using test identities can be automated in CI/staging to reconcile route inventories, verify signed URL expiry, enforce cross-tenant blocks, and check log correlation. However, automation usually covers only known scenarios; **human exploratory testing, business abuse analysis, and scoped external assessments** remain essential for emerging threats.

### Never Turn Continuous Testing into Unauthorized Scanning

New domains, vendor integrations, or production environments need proper authorization before automation runs. An hourly CI job without target/rate/credential limits creates operational risk and scope breaches.

## 52. Anti-Patterns in Black-box Penetration Testing

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| **No clear RoE** | Scope creep, outages, authority disputes. | Authorization, target/method allowlists, stop rules. |
| **Black box means try anything** | Oversteps scope; impacts other systems. | Separate method from authority. |
| **Running scanners only** | Misses business logic, authorization, live behavior. | Manual threat-driven validation and tests. |
| **One HTTP 500 = exploit** | False positives, skewed priorities. | Inspect security properties and corroboration. |
| **One HTTP 403 = fully secure** | Side effects/alternate routes may bypass. | Test state/workers/storage and scope limits. |
| **404 means AuthZ passed** | Object may simply not exist. | Independent test fixture validation. |
| **Zero findings = secure** | Scope/skill/time/visibility blind spots. | Report tested population and unknowns. |
| **Authenticated = unexploitable** | Misses BOLA/BFLA/business abuse. | Test valid-but-low-privilege actors. |
| **Using real customer data as proof** | Increases exposure and privacy harms. | Synthetic fixtures, minimal proof, escalation. |
| **Optimizing for bug counts** | Increases noise; loses focus on impact. | Risk-based selection and verified remediation. |
| **Merging API v1/v2 into one conclusion** | Legacy routes bypass controls. | Report coverage by version/route. |
| **Testing UI only** | Backend endpoints remain directly callable. | Server-side API authorization checks. |
| **Checking status codes only** | Misses side effects/file/cache leaks. | Response plus data/state/log readback. |
| **Having MFA means AuthZ is right** | Login does not enforce object ownership. | Principal/action/resource testing. |
| **Treating IdP and vendors as default targets** | Third-party scope violations. | Provider/contract scope checks. |
| **Unbounded stress testing** | Causes unintended outages. | Separate load-testing approvals and guardrails. |
| **Copying secrets into reports** | Creates secondary data breaches. | Redaction, secure storage, credential hygiene. |
| **Downgrading severity just because login is required** | Ignores multi-tenant impact and open sign-ups. | Business/context risk methodology. |
| **Guessing root cause from black-box alone** | Fixes wrong layer or overclaims. | Separate observed facts from hypotheses. |
| **Staging pass = production pass** | Config/deployment divergence. | Equivalence evidence and runtime readback. |
| **PR merged = fixed** | Old artifacts/paths still running. | Deployed-version retest. |
| **Treating exceptions as PASS** | Hides residual risk. | Report accepted risks and technical status separately. |
| **Ignoring telemetry health** | Unknown whether test events reached SOC. | Collector canaries and evidence-gap handling. |
| **Pentesting once and forgetting** | New releases create new trust boundaries. | Trigger-driven reassessment. |

### Statements Worth Questioning

"The API uses TLS so it has no bugs"; "Only logged-in users can call it, so it doesn't matter"; "I tested one invoice ID and got 404, so all tenants are safe"; "No need to record version because the URL didn't change"; "We already have a pentest report, so no retest needed after migration." These statements **lack required scope or evidence**.

## 53. Acceptance Checklist for a Black-box Pentest

This checklist helps reviewers see **what was genuinely evaluated** rather than replacing expert review.

1. **Authorization:** Written/owner approval and clear time window?
2. **RoE:** Approved targets, methods, exclusions, stop conditions complete?
3. **Third parties:** Cloud/CDN/IdP/vendors have separate boundaries and approvals?
4. **Safety:** Synthetic data, low-impact methods, resource caps, emergency contacts?
5. **Business assets:** Sensitive data, functions, and trust boundaries prioritized?
6. **Viewpoints:** Anonymous, authenticated roles, tenant scopes per threat model?
7. **Discovery:** Hostnames/APIs/versions/alternate routes attributed and scoped?
8. **Test charters:** Every hypothesis has a requirement, expected outcome, and owner?
9. **Preconditions:** Test objects exist; roles/tenants/identities verified?
10. **Authentication:** Login, logout, session recovery, token lifecycle per scope?
11. **Object authorization:** READ/WRITE/EXPORT/DOWNLOAD include cross-tenant negative cases?
12. **Function authorization:** Viewer/admin/support workflows evaluated per policy?
13. **Business logic:** State transitions, approvals, idempotency/replay tested?
14. **Input risks:** Validation/encoding/SSRF/file boundaries tested safely and appropriately?
15. **Browser controls:** CSRF/CORS/clickjacking/session cookies assessed in context?
16. **API versions:** v1/v2/mobile/GraphQL/legacy endpoints included if in scope?
17. **Async paths:** Queue jobs, status, cancel, download, side effects, and storage?
18. **Rate/abuse:** Policy checked via bounded tests without unapproved stress load?
19. **Cloud/public:** Routes/TLS/storage and provider scope evaluated accurately?
20. **Detection:** Canary events, audit correlation, and source health evidenced?
21. **Result statuses:** CONFIRMED, NOT_REPRODUCED, INCONCLUSIVE, N/A, OUT_OF_SCOPE separated?
22. **Evidence:** Facts, preconditions, requests/responses, test data, time/version complete?
23. **Privacy:** Reports/logs exclude raw secrets, customer PII, or bulk data?
24. **Risk:** Severity, prerequisites, exposure, business impact, and uncertainty justified?
25. **Remediation:** Fixes map to proper trust boundaries and affected versions?
26. **Retest:** Approved release verified with positive/negative/side-effect evidence?
27. **Exceptions:** Owner, authority, expiry, interim controls, and residual risk stated?
28. **Coverage:** Tested denominator, exclusions, and critical untested paths disclosed?
29. **CAE:** Claim, argument, test evidence, contradictions, and limitations clear?
30. **Continuous review:** Change/incident/rollback triggers drive reassessment?

### Populating Statuses Properly

Every material item should carry **PASS, FAIL, PARTIAL, UNKNOWN, or NOT_APPLICABLE with rationale**, evidence ID, risk impact, owner, and next action. Without evidence, record **UNKNOWN**—never default to PASS just because no bug appeared.

## 54. Scenario Exercises and Guided Solutions

### Exercise A — Having a URL Means Permission to Scan?

A tester is given a SaaS domain, yet DNS resolves to a third-party CDN IP. They want to scan the entire IP block because "it serves the domain."

**Guidance:** Domain authorization does not cover provider IP ranges. Check RoE and provider policy, confirm attribution, and request scope expansion before any active checks beyond the target.

### Exercise B — 404 Response Treated as Authorization PASS

User A queries Invoice B using a guessed ID; the API returns 404. Nobody confirmed Invoice B exists.

**Guidance:** Test preconditions are wrong/incomplete; 404 may simply mean no object exists. Prepare a synthetic B record verified by B-Viewer, then repeat the bounded negative test with A.

### Exercise C — UI Hides the User Management Button

Viewers cannot see the Manage Roles feature. The product team declares BFLA PASS.

**Guidance:** UI visibility is not server-side authorization. Use an authorized test account to test the protected role-action endpoint and readback state against expected role policy.

### Exercise D — Cross-Tenant Export Returns 403 Yet Creates a File

The API returns 403 when A requests Invoice B, yet the worker still generates an export job in synthetic Tenant B.

**Guidance:** Negative test FAILs due to unauthorized side effect; examine API→queue→worker, job integrity, and tenant scoping. Never rely solely on status 403 as full evidence.

### Exercise E — Is a Signed URL Automatically Secure?

An export link uses a random token, lives 24 hours, and can be shared with anyone. A user's role is revoked after link generation.

**Guidance:** This is a **capability URL**; correctness depends on approved expiry, recipient binding, and revocation policy. Run controlled wrong-principal/expired/revoked tests rather than assuming unguessable URLs equal session authorization.

### Exercise F — v2 Endpoint Blocks Properly, v1 Still Fails

The team fixes BOLA on v2, yet older mobile clients still call v1 where A can view B.

**Guidance:** Finding is not fixed across the supported surface. Retest v1/v2, mobile routes, update/decommission policies, deployment readback, and residual risk.

### Exercise G — No SQL Injection Found After 30 Minutes

A tester concludes the entire app lacks SQL injection after trying a few inputs in the search API with no visible response differences.

**Guidance:** Conclude **not reproduced in tested paths/conditions**, not zero vulnerabilities. Weigh scope, test coverage, complementary SAST/code reviews, and false-negative potential.

### Exercise H — Forgot Synthetic Accounts for Multiple Tenants

An engagement has only one account in Tenant A, yet management wants a cross-tenant isolation conclusion.

**Guidance:** Missing preconditions; mark INCONCLUSIVE/NOT_TESTED for that claim or request approved Tenant B fixtures. Never touch real customer tenants.

### Exercise I — Callback URL to Test Server Shows Zero Requests

An SSRF canary receives no outbound hits. The team insists egress is safe, yet logs are blank because the queue was paused.

**Guidance:** Outcome is INCONCLUSIVE; requests may never have been processed. Check job/delivery state, source health, timing, policy, and retest in the sandbox after recovery.

### Exercise J — Real Secret Appears in an Error Response

During API testing, a response accidentally exposes what looks like an active token.

**Guidance:** Stop immediately, save masked minimal proof, escalate per RoE/incident policy; owners verify, rotate/revoke, and assess scope. Never test that token against other services.

### Exercise K — "Requires an Account" Downgraded to Low

Tenant A can read B's data after signing up for a free account.

**Guidance:** An authenticated attacker is still a valid threat actor; cross-tenant Confidential impact can be high. Assess sign-up availability, scope, and business impact—never auto-downgrade solely because login is required.

### Exercise L — Test Spikes Queue Backlog

The team plans to fire hundreds of concurrent export requests to prove missing rate limiting on production.

**Guidance:** That poses a load/DoS hazard needing separate approval and guardrails. Use low-volume policy checks, sandboxes, synthetic jobs, and stop conditions—never disrupt production outside RoE.

### Exercise M — Tested Staging, Reported Production PASS

Staging uses local storage while production uses CDN signed links, sharing identical API code.

**Guidance:** Environment equivalence fails for download controls. Report a scope-limited staging outcome, adding effective production policy evidence or an approved production check.

### Exercise N — Root Cause Guessed Externally

User A receives B's data; the tester writes "SQL query missing WHERE tenant_id" without source/DB evidence.

**Guidance:** Report a confirmed **cross-tenant access violation**; missing SQL filter is a hypothesis. Owners may find the true cause in caching, workers, or queries—avoid steering fixes to the wrong layer.

### Exercise O — Fix Merged, Never Deployed

Developers fix AuthZ in source and CI turns green; the production cluster still runs the old image.

**Guidance:** Status is FIXED_IN_SOURCE, not VERIFIED_FIXED. Deploy the approved artifact, check route/version inventory, and retest positive/negative behavior at runtime.

### Exercise P — 95% Test Pass Rate

38/40 tests pass; the two failures are cross-tenant export and unauthorized admin role updates.

**Guidance:** Never conclude "95% secure." The two failures break material security invariants; release/risk decisions must follow impact and critical gates, not averages.

### Exercise Q — Revoked Token Works Briefly

In a sandbox, an old token accesses the API for 45 seconds post-revocation. Product policy allows up to 60 seconds.

**Guidance:** Compare timestamps against approved semantics; this is not necessarily FAIL if within the approved window. Still test critical-action APIs, clock skew/caching, and abuse potential within the window with a clear risk decision.

### Exercise R — Test Fails to Trigger Audit Event

An unauthorized operation is blocked at the API, yet SIEM shows no event; collector health shows the source inactive.

**Guidance:** Prevention may PASS on that path, yet detection assurance is UNKNOWN/FAIL depending on requirements. Log the source outage separately and retest the canary post-remediation.

## 55. Conclusion

**Black-box penetration testing** observes a system from a simulated actor's vantage point, primarily through **deployed interfaces**, without relying on prior access to source code or internal configs. Its core strength lies in validating **actual behavior**: anonymous access, authentication/session lifecycles, object/function authorization, tenant isolation, business workflows, input validation, files/exports, async paths, public exposure, and audit/monitoring.

In **SECURITY_SECURITY_ASSURANCE**, black-box testing only carries weight when anchored in **clear authorization and Rules of Engagement**, safe test data, and explicit **preconditions, expected outcomes, and observed evidence**. Findings must trace back to **security requirements, assets, threat hypotheses, business impact, controls, remediation, and retests**; anything untested or unobservable must be reported honestly as **INCONCLUSIVE/UNKNOWN/OUT_OF_SCOPE**, never masked behind "no vulnerabilities."

A strong report separates **factual observations** from **root-cause hypotheses**, distinguishes server responses from downstream side effects, binds results to **release/roles/tenants/environment/time window**, and protects sensitive data in evidence. Black-box pentesting does not replace threat modeling, secure code review, SAST/SCA, cloud policy assessments, or operational assurance—it supplies empirical evidence of what a user or attacker with defined access **can actually do**.

**The ultimate goal is not generating as many findings as possible, but uncovering critical violations, fixing the right trust boundaries, verifying remediation, and continuously updating confidence as systems, data, identities, and risks evolve.**
