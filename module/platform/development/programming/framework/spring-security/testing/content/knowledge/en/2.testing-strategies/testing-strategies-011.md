# Limits of Application Testing vs. Holistic Security Assessment

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson separates the evidence that `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC helpers can produce from what requires system-wide security assessment.

## 1. A Strong Application Test Suite Does Not Mean the System Is Secure

Spring Security tests can prove very specific behaviors:

- Anonymous requests to `GET /api/reports` are challenged for authentication.
- Authenticated users missing `REPORT_READ` receive `403`.
- Users with read permission can view only data belonging to their own tenant.
- POST requests missing a CSRF token are blocked.
- Expired JWTs are rejected by the decoder when tests go through a real decoder.
- Denied requests neither write data nor call the payment gateway.

That is important evidence of **application behavior under the tested conditions**. Yet it does not by itself prove:

- Every endpoint, HTTP method, API version, and admin route is protected.
- Real deployment configuration matches test configuration.
- Reverse proxies, TLS, DNS, firewalls, cloud IAM, containers, and Kubernetes are securely configured.
- There are no XSS, SSRF, injection, deserialization, or logic vulnerabilities outside written cases.
- Dependencies have no unaddressed CVEs.
- Secrets are not leaked in images, logs, CI/CD, backups, or observability systems.
- The system withstands real attacks, anomalous traffic, or multi-component exploit chains.
- Incident detection, response, and recovery processes work effectively.

**Application security testing is one source of evidence, not a security certificate for the entire system.** A passing test states only that its assertions were satisfied within that test's environment, data, and execution scope.

The goal of this lesson is to help you:

1. Precisely define the scope and limits of unit, slice, integration, and end-to-end security tests.
2. Distinguish application policy testing from holistic security assessment.
3. Know when threat modeling, code/config review, SAST, SCA, DAST, penetration testing, and infrastructure review are needed.
4. Combine evidence types by risk without over-extrapolating from test coverage.
5. Plan assessments, handle findings, and verify fixes with appropriate retesting.

## 2. What Spring Security Tests Actually Observe

A test observes only the components it places on its execution path. Annotation names do not determine the entire scope.

| Test Approach | Evidence Obtainable | What Is Not Proved by Itself |
|---|---|---|
| Policy/service unit test | Role, owner, tenant, and state logic branches | Filter chain, HTTP mapping, deployment configuration |
| `@WebMvcTest` + `MockMvc` | MVC slice and Servlet security filters if properly loaded | Real network, TLS, reverse proxy, browser |
| `@WebFluxTest` + context-bound `WebTestClient` | WebFlux handlers and security web filters integrated into test client | Network/proxy infrastructure and real browser |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Multiple beans and filter chain inside application context | HTTP socket, TLS termination, load balancer |
| `WebTestClient.bindToServer()` or HTTP client to live server | Requests through a running HTTP stack | Full production environment if test server differs from production |
| Browser E2E | User journeys, cookies, redirects, UI, and API in test environment | All cloud/network configurations and every exploit path |

### Examples of Boundaries

- `@WithMockUser` creates mock authentication. It can test authority-based authorization, yet does not verify passwords, account locking, session fixation, or login flows.
- `jwt()`/`mockJwt()` can test authorization against constructed claims/authorities. They do not verify signature, issuer, audience, or expiration through a real decoder.
- `with(csrf())` supplies a valid token on a test request. It does not by itself prove the browser fetches tokens, stores cookies, and submits tokens properly across the full UI flow.
- `MockMvc` runs simulated requests in-process. It does not check TLS handshakes, ingress-injected headers, proxy trust, CDN, WAF, or browser cookie behavior.
- A mocked repository can isolate authorization, yet does not prove the real database query restricts tenants properly.

Record clearly in test reports: **which components are real, which are mocked, which profile is loaded, which client type executes requests, and the exact scope to which conclusions apply.**

## 3. Map of Security Assessment Types

Assessment techniques answer different questions. No single tool replaces all the others.

| Activity | Timing / Perspective | Core Question | Example Findings |
|---|---|---|---|
| Threat modeling | Design, architecture | What are the assets, trust boundaries, attackers, and attack paths? | Missing tenant-isolation control; overly broad token permissions |
| Security code review | Reading code and changes | Are logic, APIs, and framework usage flawed? | IDOR, permission check after mutation, exception handling leaking data |
| SAST | Source/bytecode analysis | Are there dangerous code patterns or suspicious data flows? | SQL injection, command injection, unsafe deserialization |
| SCA | Dependencies and packages | Do third-party components carry vulnerabilities or license/supply risks? | Dependencies with CVEs, unsupported legacy libraries |
| Secret scanning | Source, history, artifacts, CI | Were credentials or private keys committed or stored insecurely? | API keys, cloud tokens, private signing keys |
| IaC/container scanning | Terraform, manifests, images, builds | Do infrastructure and artifacts contain dangerous configs? | Containers running as root, outdated image packages, public storage |
| DAST | Running application, external view | How do endpoints react to anomalous requests? | Missing headers/cookies, unsafe input handling, exposed routes |
| API security testing | Contract and live API | Are authentication, authorization, object access, and rate limits right? | BOLA, mass assignment, excessive data exposure |
| Penetration testing | Purposeful assessment within scope | Can weakness chains be exploited for real impact? | Account takeover, cross-tenant breach, data leak, privilege escalation |
| Infrastructure/cloud review | Network, cloud, identity, runtime | Is the system deployed and operated securely? | Open security groups, over-privileged IAM, exposed metadata endpoint |
| Operational readiness | Monitoring, response, recovery | Can incidents be detected and handled? | Missing alerts, insufficient logs, unrecoverable backups |

Activities can overlap. For instance, API DAST may catch BOLA; penetration tests may combine BOLA with business-workflow bugs; code review may locate the root cause inside a service. Value comes from each perspective and evidence type, not merely tool names.

## 4. Threat Modeling: Finding What Test Cases Have Not Considered Yet

Threat modeling starts from assets and data flows, not from an existing test list.

For an order management application:

- **Assets:** customer information, shipping addresses, payment references, revenue reports, access tokens.
- **Actors:** customers, support, tenant admins, platform admins, API partners, anonymous callers.
- **Trust boundaries:** browser → ingress → application, application → identity provider, application → database, application → payment gateway.
- **Threats:** identity spoofing, ID tampering, cross-tenant access, token theft, request replay, support privilege abuse, data leakage via logs.
- **Controls:** authentication, authorization, tenant isolation, CSRF, validation, rate limiting, auditing, secret management.

A data-flow diagram makes boundaries visible:

```mermaid
flowchart LR
    B["Browser / Partner"] --> I["Ingress / API Gateway"]
    I --> A["Spring Boot API"]
    A --> S["Spring Security"]
    S --> D["Domain services"]
    D --> DB[("Database")]
    D --> P["Payment provider"]
    A <--> IDP["Identity Provider"]
    A --> O["Logs / Metrics / Audit"]
```

Application security tests can verify part of the rules in Spring Security and domain services. Threat modeling also asks:

- Does ingress verify TLS and forward headers safely?
- Does the app trust `X-Forwarded-For` or tenant headers supplied by clients?
- Do tokens carry an audience matching the exact service?
- Do payment provider callbacks verify signatures and prevent replay?
- Do logs accidentally record tokens, passwords, or personal data?
- If the database is read, is sensitive data protected at an appropriate level?

Threat models generate new test cases. If a threat model identifies “a customer can change an order ID to view someone else's order”, create different-owner fixtures and test IDOR. If it identifies “a partner token can be replayed against the wrong API”, verify audience and scope. Yet a threat model does not by itself prove controls are implemented; corresponding tests, reviews, or runtime checks are still required.

## 5. SAST and Code Review: Examining Execution Paths in Source Code

SAST analyzes source or bytecode for potentially vulnerable patterns. Security code review examines the intent of logic and how components connect.

Example service:

```java
public Order readOrder(Long id, Authentication authentication) {
    Order order = repository.findById(id).orElseThrow();
    return order;
}
```

A URL test for `hasAuthority("ORDER_READ")` may stay green, yet the service above checks neither owner nor tenant. SAST may not flag this as BOLA on its own because domain semantics are required; code review and object-ownership tests catch it.

Another example:

```java
public void refund(Long paymentId) {
    gateway.refund(paymentId);
    authorization.checkCanRefund(paymentId);
}
```

Checking permissions after calling the gateway is an execution-order bug. Side-effect tests catch this if they verify the gateway is never called when permission is denied. Code review can catch it even before a matching test exists.

SAST is effective for injection, path traversal, unsafe APIs, hardcoded secret patterns, and certain data flows. However, tools can have false positives and false negatives, and usually do not understand:

- Who owns a record?
- Which tenant is allowed access?
- Is a workflow valid under business state?
- Does a new endpoint require special privileges under organizational policy?

Therefore, SAST results must be triaged by people who understand the code and domain. Never treat “no findings” as proof that no logic bugs or architectural flaws exist.

## 6. SCA and Secret Scanning: What Application Tests Usually Miss

An application can pass every Spring Security test while still using a dependency with a known vulnerability. SCA inspects direct and transitive dependencies, versions, licenses, and vulnerability advisories from the tool's database.

Questions to review:

- Does a dependency have a CVE affecting the version in use?
- Does the vulnerability impact the actual configuration and code paths?
- Is a patched version or mitigation available?
- Has a dependency reached end-of-life support?
- Are there unnecessary or untrusted packages?

Secret scanning searches for credentials in source, commit history, configs, images, and build artifacts. Tests cannot prove a secret was never committed or never leaked in CI logs.

When a secret is detected:

1. Check whether the secret is still active.
2. Revoke/rotate it per the provider's procedure.
3. Inspect logs, history, and where artifacts were distributed.
4. Remove it from active source and handle history according to policy.
5. Identify why the secret entered source to prevent recurrence.

Deleting a string in a new commit does not automatically invalidate old credentials. Exposed secrets must be revoked and rotated.

## 7. DAST and API Security Assessment: Observing the Running Application

DAST sends requests to a deployed application to observe responses. It can uncover issues unit or slice tests miss:

- Unprotected routes under a deployment profile.
- Missing security headers or cookie attributes in live responses.
- Redirect, CORS, or caching behavior differing from expectations.
- Anomalous inputs exposing stack traces or internal data.
- Legacy endpoints or older API versions still reachable.
- Rate limits or request size policies not functioning as intended.

API security assessment focuses on API contracts and logic:

- Anonymous access, tokens missing scope, expired tokens.
- Modifying IDs and tenants to probe for BOLA.
- Mass assignment or over-posting.
- Excessive data exposure.
- Out-of-order state transitions.
- Replay, duplicate requests, and idempotency.
- Rate limiting and abuse controls.

DAST cannot see all internal logic and may fail to discover routes requiring complex workflows. It can also miss bugs if test accounts lack needed roles or sample data. Combine results with route inventories, API specifications, clearly scoped test accounts, and manual testing.

**Run DAST/active scans only against authorized systems**, within agreed scope and time windows. Scans can generate load, mutate data, or trigger emails/payments/jobs; use test environments with synthetic data and safety limits.

## 8. Penetration Testing: Testing Exploitability Within Defined Scope

Penetration testing is a purposeful assessment simulating an attacker's perspective to determine exploitable weaknesses and impact. It may combine:

- Reconnaissance and attack-surface mapping.
- Authentication/session weaknesses.
- Authorization bypass, IDOR/BOLA, and privilege escalation.
- Input validation, injection, and business-logic flaws.
- Deployment misconfigurations.
- Chaining multiple vulnerabilities for higher impact.

An automated test can prove `binh` cannot read order `42` in a fixture. A pentest may try multiple ways to harvest IDs, switch tenants, abuse an export endpoint, reuse tokens from another flow, or combine gateway quirks to bypass policy.

Yet penetration testing also has limits:

- Covers only the systems, accounts, timeframe, and techniques in scope.
- Cannot try every input, state, and combination.
- Finding no vulnerabilities once does not prove none exist.
- Results age as code, dependencies, cloud configuration, or architecture change.
- Does not replace continuous testing in CI/CD.

Pentest reports should document scope, dates, environment, methodology, limitations, findings, severity/impact, evidence, recommendations, and retest results. Never simply state “passed” without scope and assessment conditions.

## 9. Infrastructure, Cloud, and Deployment Review

Spring Security tests primarily observe application behavior. Outer layers can make or break protection:

| Component | Risk to Assess | Appropriate Evidence |
|---|---|---|
| TLS / certificates | Unencrypted connections or invalid certificates | TLS config scan, certificate inventory, HTTPS tests |
| Reverse proxy / ingress | Wrong header trust, exposed routes, flawed TLS termination | Config review, deployment tests, external scans |
| Firewall / security groups | Admin or DB ports exposed publicly | Network rule review, external exposure scan |
| Cloud IAM | Over-privileged service identities | IAM policy review, cloud posture assessment |
| Containers / images | Running as root, outdated packages, excess capabilities | Image scan, runtime configuration review |
| Kubernetes | Broad RBAC, improper secret/config mounts, public services | Manifest/IaC scan, cluster review |
| Database | Network access, privileges, backups, encryption | DB config review, restore tests |
| Object storage | Public buckets, overly broad policies | Storage policy review, access tests |
| CI/CD | Pipelines able to tamper with artifacts or over-read secrets | Pipeline permission review, provenance/signing checks |
| Observability | Tokens/PII written to logs, missing alerts | Log review, data masking tests, incident drills |

A local test cannot verify production security groups. A `MockMvc` assertion on `Strict-Transport-Security` does not by itself prove TLS termination at ingress is right. Conversely, a network scan does not prove owner/tenant business policies inside a service are right.

Verify deployment configuration where it actually takes effect, and document the evaluated environment and version/configuration.

## 10. Browsers, Sessions, and Protocols: Where Mock Tests Commonly Have Limits

Some protections materialize fully only in a browser or over real protocols:

- Cookie `Secure`, `HttpOnly`, `SameSite`, and domain/path attributes.
- Login/logout redirects and retaining sessions across multiple requests.
- CSRF token acquisition and resubmission via forms/headers.
- Browser CORS enforcement.
- CSP, framing, mixed content, and JavaScript behavior.
- OAuth2 authorization code flow, `state`, PKCE, and OIDC `nonce`.
- Token refresh, revocation, logout, and session expiration.

`MockMvc` can inspect response headers/cookies and in-process filter behavior. Context-bound `WebTestClient` can test the WebFlux pipeline. Yet only a real browser observes how browsers handle cookies, redirects, CORS, CSP, and UI flows; HTTP integration tests against a live server exercise the network stack but still do not replace full browser behavior.

For OAuth2/OIDC:

- `oauth2Login()`/`oidcLogin()` and Reactive helpers create a logged-in principal to test authorization against attributes/claims.
- They do not by themselves test IdP redirects, authorization code exchange, `state`/`nonce` validation, issuer, token signatures, or provider-side logout.
- When those steps are in scope, use a test IdP or sandbox with realistic protocol behavior and run matching integration/E2E tests.

## 11. Using OWASP ASVS and Standards as a Requirements Framework

An ad-hoc test list easily misses entire control categories. Use a requirements standard such as the OWASP Application Security Verification Standard (ASVS) to organize verification groups, tailored to architecture and risk.

Categories commonly reviewed:

- Authentication and credential lifecycle.
- Session management.
- Access control and tenant/object authorization.
- Input validation and output encoding.
- Cryptography and key management.
- Error handling and logging.
- Data protection and privacy.
- Communication security.
- Secure configuration.
- API and business logic.
- File upload, export, and resource handling.

ASVS is a **requirements and verification framework**, not a single scanning tool. Choose the version, level, and applicable requirements fitting your system; document non-applicable items and rationale. Never claim compliance with a level based solely on a handful of Spring Security tests.

Link each requirement to evidence:

| Requirement | Automated Application Test | Supporting Evidence |
|---|---|---|
| Only authorized users read reports | `MockMvc`/`WebTestClient` allow/deny | Code review of matchers and route inventory |
| Users cannot cross tenants | Integration test with cross-tenant fixtures | DAST/API assessment, query and data-model review |
| JWT must match issuer/audience | Decoder integration test | Identity provider/config review |
| Session cookies carry secure flags | HTTP integration / browser test | Deployment/proxy review |
| Dependencies have no unaddressed vulnerabilities | — | SCA and vulnerability triage |
| Database is not publicly reachable | — | Cloud/network configuration assessment |
| No secrets in source/artifacts | — | Secret scanning and rotation evidence |

## 12. Combining Evidence According to Risk

Not every endpoint warrants the same depth of assessment. Prioritize by:

- Data sensitivity.
- Impact of the action (read, edit, delete, transfer funds, export data).
- Public exposure surface.
- Required privileges and escalation potential.
- Number of tenants/partners and trust-boundary complexity.
- Rate of change in code, dependencies, and deployment.
- Regulatory, contractual, or internal policy mandates.

Example planning matrix:

| Area | Application Tests | Review / Scan | Deeper Assessment |
|---|---|---|---|
| Personal-data read API | Anonymous/role/owner/tenant tests | SAST, code review, API inventory | DAST / BOLA testing |
| Refund / payment | Authorization, state, idempotency, side-effect tests | Threat model, code review, SCA | Workflow pentest, gateway integration review |
| JWT resource server | Scope tests, decoder integration tests | Config review, secret/key review | IdP/OIDC integration assessment |
| Admin console | Session/role/CSRF tests | SAST, dependency scan | Browser E2E, penetration test |
| Cloud deployment | Health/config smoke tests | IaC/container/cloud posture review | Network and IAM assessment |

An application handling payments or personal data needs more evidence layers than a public status endpoint. Yet multiplying unit tests never substitutes for checking network, IAM, dependencies, and real workflows.

## 13. Managing Findings and Verifying Remediation

A finding is valuable only when traceable from risk to root cause, fix, and retest evidence.

Recommended workflow:

1. **Record:** describe the asset, endpoint/component, environment, reproduction steps, and evidence.
2. **Assess impact:** which data is affected, which permissions can be bypassed, exploitability, and tenant blast radius.
3. **Identify root cause:** wrong matcher, missing policy, code path skipping owner checks, vulnerable dependency, leaked secret, or deployment config.
4. **Remediate:** fix code/config, rotate secrets, update dependencies, or adjust architecture.
5. **Add regression test:** write an automated test for repeatable behavior, e.g., non-owner gets `403` with no side effects.
6. **Retest appropriately:** rerun the scanner, integration test, DAST, or pentest targeting the fixed layer.
7. **Close finding:** record version, environment, verifier, retest evidence, and residual risk.

Not every finding turns into a unit test. For example, a public bucket requires checking cloud policy; a CVE requires SCA; TLS ciphers require testing the live endpoint. Add regression tests where suitable while keeping specialized assessment activities in place.

### Severity and Prioritization

Use a risk rating methodology consistent with your organization. Do not rely solely on CVSS scores for business-logic flaws; weigh data impact, exploitability, exposure, privilege required, and blast radius. An IDOR flaw can be critical even without injection or memory corruption.

## 14. A Holistic Security Assessment Workflow for Spring Applications

A cycle can be organized in these steps:

1. **Define scope:** applications, API versions, browsers, identity providers, cloud accounts, environments, and third-party components.
2. **Build inventory:** endpoints, roles, service identities, data stores, secrets, trust boundaries, and data flows.
3. **Threat model:** identify attackers, assets, attack paths, and required controls.
4. **Application tests:** unit/slice/integration/E2E tests for authentication, authorization, CSRF, owner/tenant, state transitions, and side effects.
5. **Code and supply-chain review:** SAST, SCA, secret scans, code review.
6. **Runtime/API assessment:** DAST, API security tests, manual workflow testing.
7. **Infrastructure review:** TLS, ingress, network, cloud IAM, containers, Kubernetes, DBs, storage, and CI/CD.
8. **Scoped penetration testing:** purposeful exploitation attempts and attack-chain evaluation.
9. **Remediation and retest:** fix issues, add regression evidence, and re-assess affected layers.
10. **Document residual risk:** what was not tested, assumptions, exceptions, and next review date.

Overview diagram:

```mermaid
flowchart TD
    A["Scope & asset inventory"] --> B["Threat model"]
    B --> C["Application security tests"]
    B --> D["Code / SCA / secret scans"]
    B --> E["DAST / API assessment"]
    B --> F["Infrastructure / cloud review"]
    C --> G["Findings & risk triage"]
    D --> G
    E --> G
    F --> G
    G --> H["Remediation"]
    H --> I["Regression tests & retest"]
    I --> J["Residual risk / release decision"]
```

Steps repeat whenever architecture, code, dependencies, or environments change. Security assessment is not a one-off pre-release gate.

## 15. Writing Conclusions Without Overstating Evidence

An accurate conclusion states clearly **what was tested**, **where**, **how**, **what was not tested**, and **residual risks**.

Example well-grounded conclusion:

> Under the recorded build and test profile, `MockMvc` tests verified that anonymous requests and users missing `REPORT_READ` are denied, while authorized users are permitted. Integration tests verified expired JWTs are rejected by the decoder. Owner/tenant tests used distinct fixtures and confirmed denied requests write no data. These results prove the documented policies hold within the loaded application context and test configuration.

A conclusion **should not** state:

> The application is completely secure because all Spring Security tests pass.

A good report includes:

- Commit/build or version tested.
- Test profile, properties, security chains, and environment.
- Real components vs. mocked components.
- Endpoints, roles, tenants, token/credential types, and executed cases.
- Results, findings, and impact ratings.
- Complementary tools/activities performed.
- Items out of scope or lacking evidence.
- Residual risks, remediation owners, and retest dates.

If DAST, pentesting, or cloud review was not conducted, explicitly mark them out of scope. Never infer “no vulnerabilities” from zero findings in a single test type.

## 16. Exercise: Planning an Assessment for a Multi-Tenant Payment System

A Spring Boot system has:

- Web admin using session/form login.
- Partner API using an OAuth2 Resource Server with JWT.
- `GET /api/payments/{id}` requiring `PAYMENT_READ` and matching tenant.
- `POST /api/payments/{id}/refund` requiring `PAYMENT_REFUND`, same tenant, `SETTLED` payment, and CSRF on web sessions.
- External payment gateway, relational database, object storage for receipts, and Kubernetes deployment.

Draft an assessment plan covering:

1. **Application tests:** anonymous, authenticated lacking permission, authorized, wrong tenant, state transitions, CSRF, JWT scope and decoder validation, and zero side effects when a refund is denied.
2. **Threat model:** identify assets, trust boundaries, attackers, IDOR/BOLA, token misuse, replay, and workflow abuse.
3. **Code/SCA/secrets:** specify flaw classes for SAST, dependency scanning, and secret scanning to target.
4. **DAST/API assessment:** select endpoints and flows to probe in an authorized environment with synthetic data and impact limits.
5. **Infrastructure review:** TLS/ingress, Kubernetes RBAC, cloud IAM, DB network, storage policy, secrets, and CI/CD.
6. **Penetration test:** define scope, provided accounts/roles, data, testing window, and finding triage.
7. **Remediation:** tie each finding to a regression test or appropriate retest type; do not force every finding into a unit test.

For each activity, state the question it answers and the evidence it cannot substitute for.

**Completion criteria:** You can explain why green `MockMvc`/`WebTestClient` tests are necessary yet bounded evidence; identify which concerns require code review, SAST/SCA, DAST, pentesting, or infrastructure review; and write conclusions true to the assessed scope. The goal is to build complementary layers of evidence rather than crediting one application test suite with guaranteeing whole-system security.
