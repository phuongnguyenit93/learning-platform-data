# Pipeline integration: Bringing dynamic testing into CI/CD for Security Assurance evidence

## 1. What is pipeline integration in Dynamic Testing?

**Integrating dynamic testing into pipelines** turns security checks that require a **live running application or service** into repeatable, governed, evidence-producing steps inside the **Continuous Integration / Continuous Delivery (CI/CD)** lifecycle.

These checks can encompass:

- **Dynamic Application Security Testing (DAST):** interacting with and observing a running app over HTTP or exposed interfaces to spot vulnerability indicators.
- **API security testing:** verifying authentication, authorization, object-level access, schemas, input handling, and business invariants.
- **Security regression testing:** automatically ensuring patched flaws do not reappear.
- **Integration security testing:** validating protections across gateways, identity providers, databases, caches, queues, and external integrations.
- **Interactive Application Security Testing (IAST):** combining runtime instrumentation with test requests where tools and deployments support it.
- **Controlled fuzzing / fault injection:** testing malformed inputs and dependency failures inside authorized, resource-bounded environments.
- **Post-deployment verification:** checking security properties on the actual deployed artifact and configuration.

The goal is not merely "running a scanner after build." Sound integration answers:

1. **Which security requirement is being verified?**
2. **Which application version and environment are under test?**
3. **Who or what is authorized to issue test requests?**
4. **Which endpoints, roles, tenants, and flows are covered?**
5. **How are unintended testing side effects prevented?**
6. **How are `PASS`, `FAIL`, `BLOCKED`, and `NOT_RUN` interpreted?**
7. **When findings occur, who triages them and what closes them?**
8. **How do we confirm production runs the exact artifact tested?**

In **SECURITY_SECURITY_ASSURANCE**, dynamic testing integration connects:

**Security objective → Threat/risk → Requirement → Test scenario → Deployed build → Actual test result → Finding/decision → Remediation/retest → Assurance conclusion.**

> **A green pipeline does not mean the system is secure.** It provides assurance strictly within the scope of tests actually executed, verified properties, stated assumptions, and proven versions/configurations.

### 1.1. Opening example

A multi-tenant Java/Spring Boot **Orders API** currently runs this pipeline:

1. Compile.
2. Run unit tests.
3. Build container.
4. Deploy.
5. Run HTTP health check.
6. Report SUCCESS.

This pipeline can completely miss:

- Tenant A users reading Tenant B orders.
- Export workers returning unauthorized data.
- Gateways rejecting calls while direct backend routes remain open.
- Forged webhooks mutating payment state.
- Policy service timeouts causing the API to fail open.
- Session cookies missing protective flags.
- Applications writing access tokens into logs.
- Newly deployed endpoints never scanned.

**Integrating dynamic security testing** turns these invariants into **test cases, test identities, environment preconditions, and release gates**, rather than tacking on a bare scanner CLI call.

### 1.2. Pipelines as continuous assurance mechanisms

Done well, significant changes flow through:

- Pull request: identify affected trust boundaries.
- Build: produce immutable artifacts with provenance and identity.
- Test deploy: run the artifact in a matching environment.
- Dynamic testing: send authorized requests and verify expected behavior.
- Analysis: separate true findings, false positives, and evidence gaps.
- Gate: decide whether to proceed or block.
- Promotion: advance the exact tested artifact.
- Runtime check: confirm live image digests and configs.
- Monitoring: detect drift and trigger re-tests.

This shifts dynamic testing from **occasional manual effort** into repeatable evidence across development and operations.

## 2. How dynamic testing differs from Static Analysis, SCA, and regular tests

| Activity | What does it observe? | Strengths | Blind spots |
| --- | --- | --- | --- |
| **SAST** | Source/bytecode and control/data-flow models | Early code-pattern detection with source locations | Runtime identities, networks/configs, business flows missed |
| **SCA** | Software components, dependencies, advisories | Identifies vulnerable packages and supply-chain risks | Does not prove exploitability or fix app logic flaws |
| **DAST** | Behavior through running application interfaces | External symptoms and effective runtime config | Misses code unreachable from sent requests |
| **API security tests** | Protocol/API contracts, identities, resource access | Targeted authN/authZ and invariant checks | Covers only provisioned identities, resources, and scenarios |
| **IAST** | Request execution plus runtime instrumentation | Deep app context and call/trace visibility | Depends on instrumentation, traffic coverage, engine support |
| **Fuzzing** | Broad inputs and edge conditions | Uncovers parser, validation, and state bugs | Resource-heavy; hard oracles; risk of disruption |
| **Manual penetration testing** | Human exploration and logic chaining | Finds complex chains and abuse cases | Point-in-time; impractical on every CI run |
| **Infrastructure/IaC scan** | Templates and config manifests | Catches misdeclarations pre-deploy | Manifests do not prove live runtime enforcement |
| **Security regression test** | Behavior for confirmed defects/invariants | Crisp oracles preventing recurrence | Will not discover unknown new bug classes |

Dynamic testing **never replaces** static analysis, threat modeling, code review, or vulnerability management. Link all techniques via **requirements and evidence** to combine their strengths.

### 2.1. Difference between a DAST scanner and a security invariant test

A DAST scanner spots missing headers, cookie flags, or heuristic injection signals.

Yet for the requirement:

> User A may read only orders belonging to tenant A.

Scanners usually **cannot infer full business semantics** because they must know:

- Which tenant each account belongs to.
- Which tenant owns each order.
- What privileges each role holds.
- Whether policy dictates `403` or `404` on denial.
- Whether bulk exports, caches, or workers bypass the check.

Pipelines should therefore pair **general DAST scanning** with **purpose-built authenticated API security tests**.

### 2.2. "Dynamic" does not mean testing production

Dynamic testing can run against:

- Local services with appropriate database fakes.
- Integration environments.
- Ephemeral per-PR preview environments.
- Staging / pre-production.
- Canary environments.
- Production using **safe, authorized, non-destructive** checks.

Never point an active scanner generating heavy traffic or dangerous payloads at production simply because production is "real." Scope, approvals, and guardrails must match risk.

## 3. Risk model for pipeline dynamic testing integration

### 3.1. Risks of omitting dynamic testing

| ID | Threat scenario | Consequence | Dynamic evidence needed |
| --- | --- | --- | --- |
| **DYN-01** | Authenticated user reads foreign tenant resource | Data disclosure | Cross-tenant negative API tests |
| **DYN-02** | Public endpoint mishandles input | Injection / XSS / SSRF | Controlled DAST and targeted probes |
| **DYN-03** | Auth enforced only at gateway; direct route open | Authentication bypass | Network/API route checks |
| **DYN-04** | Runtime session/cookie policy misconfigured | Session hijacking/misuse | Effective HTTP/auth flow tests |
| **DYN-05** | Policy engine timeout fails open | Privilege escalation | Lab fault-injection tests |
| **DYN-06** | Webhook replay duplicates side effects | Financial integrity loss | Signed/invalid/replay tests |
| **DYN-07** | Export worker trusts message tenant ID | Cross-tenant leak | Worker/event integration tests |
| **DYN-08** | Release adds untested API endpoint | Uncovered attack surface | Endpoint inventory and coverage gate |
| **DYN-09** | Security tests run on build A; build B deploys | False assurance | Artifact digest/provenance verification |
| **DYN-10** | Scanner crashes yet pipeline stays green | Hidden evidence gap | Gate completeness checks |

### 3.2. Risks introduced by the scanner itself

A DAST pipeline creates risk if it:

- Probes unauthorized services.
- Takes target URLs straight from untrusted pull requests.
- Scans production with unrestricted admin credentials.
- Fires fake payloads that send real emails or payments.
- Hits delete, refund, or provisioning endpoints against live data.
- Overloads APIs, rate limiters, or databases.
- Leaks tokens, cookies, PII, or payloads into public reports.
- Runs scanner containers with excessive runner/cloud privileges.
- Grants untrusted PR code access to production secrets.
- Lets unverified scan reports govern release gates.
- Triggers outbound callbacks to out-of-scope external hosts.

**Scanners are software with privileges and network access.** Treat them with threat models, identities, least privilege, pinned trusted images, secret isolation, egress policies, auditing, and patching like any supply-chain component.

### 3.3. Pipeline security boundaries

Map at minimum:

- Developer/PR → CI runner.
- Source/metadata → build artifact.
- CI runner → test environment.
- Scanner → target HTTP/API.
- CI secrets → test accounts or identity providers.
- Test service → mock/sandbox databases and vendors.
- Report/artifact store → reviewers/dashboards.
- Scan outcomes → release policy decisions.
- Tested artifacts → promoted/deployed artifacts.

A dangerous path to block:

**Untrusted PR → edits scan target → scanner uses internal network and privileged credentials**.

Never let untrusted changes pick scan targets or touch production tokens. Separate workflows for untrusted contributions from privileged promotion pipelines.

## 4. Control objectives and verifiable requirements

### 4.1. Security objectives

- **DYN-OBJ-01:** In-scope releases undergo dynamic testing on matching artifacts and configs.
- **DYN-OBJ-02:** Critical abuse cases and threat scenarios have positive/negative tests with clear oracles.
- **DYN-OBJ-03:** Scanners and test identities operate strictly within approved targets and privileges.
- **DYN-OBJ-04:** Pipelines surface rather than mask test failures, missing outputs, crashes, and partial scans.
- **DYN-OBJ-05:** Authenticated APIs, roles, tenants, and endpoints are inventoried with tracked coverage.
- **DYN-OBJ-06:** Findings are triaged with owners, priorities, remediation, and retests.
- **DYN-OBJ-07:** Test data and scan evidence stay protected against secret or customer data leaks.
- **DYN-OBJ-08:** Release gates enforce policies, risk, confidence, and approved exceptions.
- **DYN-OBJ-09:** Deployments trace back to approved artifacts and dynamic test runs.
- **DYN-OBJ-10:** Processes improve whenever changes, incidents, or coverage gaps arise.

### 4.2. Illustrative security requirements

**DYN-REQ-01 — Scoped testing**

> Scanners must send requests solely to allowlisted targets, routes, and environments within verified scope; active tests require matching authorization, rate/traffic controls, and stop conditions.

**DYN-REQ-02 — Authenticated coverage**

> For authorization-critical APIs, pipelines must run tests using distinct identities, roles, and tenants and assert unauthorized denials—not merely probe unauthenticated routes.

**DYN-REQ-03 — Result completeness**

> `NOT_RUN`, `BLOCKED`, timeouts, and missing reports must never default to `PASS`; release gates must surface missing evidence and enforce authorized decisions.

**DYN-REQ-04 — Artifact evidence**

> Every dynamic test outcome must bind to commit, build, deployed artifact identity, environment/config revision, and test suite version within scope.

**DYN-REQ-05 — Data protection**

> Test credentials, tokens, and fixtures should be isolated from production where feasible, least-privileged, and governed by log/artifact redaction and retention.

**DYN-REQ-06 — Finding closure**

> Findings qualify as verified fixed only with targeted retest evidence on the target build/environment plus checks across related alternate paths per acceptance criteria.

**DYN-REQ-07 — Continuous reassessment**

> Whenever APIs, authorization models, deployments, scanner rules, or threat intel change, owners must reassess scope and required tests.

Specific rate caps, SLAs, and observation windows are **organizational policy parameters**, not fixed universal constants.

## 5. Designing layered security testing pipelines

### 5.1. Shift-left and shift-right

- **Shift-left:** fast unit/integration security tests on PRs for immediate developer feedback.
- **Pre-release:** DAST against deployed apps in sandboxes/staging focused on integration and regression.
- **Shift-right:** post-release runtime verification, monitoring, and approved periodic scans.
- **Continuous assurance:** stitching results across stages to track coverage, drift, and effectiveness.

This does not require **full active DAST** on every commit. Match cadence and depth to risk, cost, and operational safety.

### 5.2. Trigger-to-test matrix

| Trigger | Appropriate tests | Characteristics |
| --- | --- | --- |
| Developer local / PR | Unit authZ tests, contract tests, targeted API negative tests | Fast, specific feedback |
| Merge to main | Security integration suite, passive baseline DAST, SAST/SCA | Broader system scope |
| Release build | Artifact identity + full security regressions + scoped DAST | Feeds release gate |
| Staging promotion | Authenticated API coverage, controlled active DAST, E2E | Near-production environment |
| High-risk architecture change | Threat-driven custom dynamic tests and manual review | Custom-designed |
| Dependency / security patch | Targeted vulnerability verification and regression suite | Prevents recurrence |
| Scheduled scan | Wider endpoint discovery/DAST per authorization | Spots drift and missed routes |
| Post-deploy / canary | Safe runtime negative checks, identity, config, audit | Zero out-of-scope side effects |
| Incident / advisory | Targeted checks + containment/IR workflow | Do not wait for full scans if urgent |

### 5.3. Logical pipeline jobs

A reference pipeline structures jobs as:

1. **Policy/intake:** classify change risk and required test matrix.
2. **Build:** create identified artifact.
3. **Prepare environment:** provision sandbox/ephemeral deployment and dependencies.
4. **Provision identities/data:** test accounts, tenant fixtures, mock providers.
5. **Preflight target:** verify hostnames, TLS, routes, artifact digests, health, and scope.
6. **Security tests:** API regressions and approved DAST modes.
7. **Validate results:** verify completion, coverage, and report integrity.
8. **Triage/gate:** evaluate policy against findings and statuses.
9. **Publish evidence:** store redacted reports, logs, versions, and decisions.
10. **Teardown:** revoke tokens, delete fixtures, destroy ephemeral resources.
11. **Promote/deploy:** advance only the approved artifact.
12. **Runtime check:** reconcile live digests, configs, and safe probes/monitoring.

### 5.4. Flow diagram

~~~mermaid
flowchart TD
    A["Source change / Security finding"] --> B["Threat and test-scope selection"]
    B --> C["Build immutable artifact"]
    C --> D["Deploy isolated target"]
    D --> E["Provision synthetic data and scoped identities"]
    E --> F{"Target identity, readiness, safety preflight OK?"}
    F -- "No" --> X["BLOCKED: environment or scope issue"]
    F -- "Yes" --> G["API security regression"]
    G --> H["Approved DAST passive / active jobs"]
    H --> I["Check completion, coverage, findings"]
    I --> J{"Required evidence and gates satisfied?"}
    J -- "No" --> K["Triage / fix / exception decision"]
    K --> C
    J -- "Yes" --> L["Publish protected test evidence"]
    L --> M["Promote same approved artifact"]
    M --> N["Verify deployed digest and safe runtime tests"]
    N --> O["Continuous monitoring / reassessment"]
    E --> P["Cleanup after tests"]
    H --> P
~~~

Ensure cleanup runs **even when tests fail**, while preserving needed evidence prior to teardown. Wire job dependencies and failure semantics explicitly in your CI platform.

## 6. Scope: knowing exactly what is tested

### 6.1. Endpoint and asset inventory

A scope record should specify:

- Service name, owner, environment, and risk tier.
- Canonical hostname and approved base URL.
- Exact routes and API operations.
- Protocols: HTTP, WebSocket, gRPC, GraphQL, webhooks, etc.
- Authenticated roles and tenant boundaries.
- Data classifications and state-mutating operations.
- Downstream services and external destinations.
- Current artifact digest and config revision.
- Whether the environment holds synthetic or production data.
- Scanner allowlists and denylists.
- Rate, concurrency, and time budgets.
- Contacts, stop conditions, and emergency kill switches.
- Excluded endpoints with rationale and owners.

**Never take a URL from a PR comment and let scanners follow arbitrary links.** Enforce scope in both CI configs and network/runtime policies.

### 6.2. API specifications as inputs

OpenAPI and API specs support:

- Endpoint discovery.
- Operation IDs.
- Authentication requirements.
- Input schemas and constraints.
- Positive/negative test generation.
- Expected vs. observed operation coverage diffs.

Limitations:

- Specs drift out of date.
- Internal/legacy endpoints may go undocumented.
- Schemas cannot convey full business operation semantics.
- Specs do not provision users, tenants, or resource ownership.
- Feature-flagged routes may hide conditionally.
- Untrusted specs can declare unexpected external server URLs.

Pair **spec diff reviews + runtime route inventories + manual threat mappings** for critical operations.

### 6.3. Limitations of crawling/spidering

Web UI crawlers easily miss:

- API calls requiring complex user interactions.
- GraphQL operations.
- MFA/session-gated screens.
- Admin-only actions.
- Webhook receivers.
- Unlinked async workflows.
- Feature-flagged routes.
- Multi-step business state machines.

Thus **crawl coverage does not equal API/security coverage**. Use scripted journeys or schema-aware tests to drive scanners into critical flows.

### 6.4. Multi-dimensional scope coverage

| Coverage dimension | Example |
| --- | --- |
| Endpoint | 95/110 operations exercised |
| Role | customer, tenant admin, support |
| Tenant | A/B, cross-tenant cases |
| Auth state | anonymous, valid, expired, revoked |
| Resource | owned, other-user, other-tenant, missing |
| Workflow | create, read, edit, export, refund |
| Error | timeout, malformed token, policy unavailable |
| Data class | public, internal, confidential |
| Integration | cache, DB, worker, provider |
| Deployment | staging image, production canary |
| Control | input validation, authN, authZ, audit, rate limits |

No single percentage represents every dimension accurately. Notably, **90% endpoint coverage never proves 90% of security requirements were verified**.

## 7. Preparing the test environment

### 7.1. Environment models

| Model | Benefits | Risks / limitations |
| --- | --- | --- |
| Local container / test stack | Fast, easy to reproduce | Lacks network/IAM parity |
| Shared integration | Live dependencies | Data/test collisions, resource contention |
| Ephemeral PR preview | Strong isolation, clear artifact trace | Cost, lifecycle, secret provisioning |
| Staging / pre-production | Closer to production | Differs in scale, IdP, providers, data |
| Canary | Observes live runtime slice | Small traffic/identity scope, prod risk |
| Safe production verification | Exact final deployment | Must strictly avoid destructive tests |

### 7.2. Environment parity

Record key differences:

- IdP issuers/audiences, sessions/MFA, group memberships.
- API gateways, reverse proxies, WAFs, rate limits.
- NetworkPolicies, ingress/egress, DNS, mTLS.
- DB engines, roles, RLS, connection pools.
- Caches, queues, workers, async retries.
- Feature flags and default configurations.
- Secrets, KMS, and key scopes.
- Container images, sidecars, and runtimes.
- Data volumes and tenancy models.
- External providers, webhook signing, callbacks.
- Logging, metrics, and audit pipelines.
- TLS certificates and domain routing.

**Identical source commits in staging with divergent network/IAM rules cannot prove production boundaries.** Record parity limits in conclusions.

### 7.3. Independent test data

Fixtures should establish:

- Distinct account and tenant IDs disjoint from production.
- Resources with verified ownership mappings.
- **Synthetic** confidential samples, never real PII.
- Business states needed for workflows (`PAID`, `REFUNDED`, etc.).
- Idempotency keys and cleanup paths.
- Token/session timestamps and expiries suited to auth tests.
- Dedicated object storage namespaces or sandbox buckets.
- Mock/sandbox email, payment, webhook, and notification providers.
- Transaction rollbacks/resets and data retention.

For order or refund flows, block real outbound side effects so tests never charge cards or spam real emails.

### 7.4. Idempotent setup and teardown

Repeatable runs require:

- Rebuilding fixtures in identical semantic states.
- Zero order dependencies across tests unless intentionally testing a sequence.
- Not leaving test data/tokens alive longer than needed.
- Purging artifacts and identities post-run.
- Never deleting resources outside the run's assigned namespace.
- Executing cleanup even if scanners time out.
- Preventing failed tests from corrupting shared environments.
- Preserving minimal protected evidence ahead of cleanup.

Namespace fixtures by **test run ID** and scope cleanup strictly by owner/run labels rather than broad wildcards.

## 8. Test identities, authentication, and authorization coverage

### 8.1. Authenticated testing is mandatory for most systems

You cannot test BOLA/BFLA anonymously. For SaaS platforms, provision:

- Anonymous caller.
- Customer user A in tenant A.
- Customer user B in tenant B.
- Tenant admin A with scoped rights.
- Support user with ticket/case scope.
- Service/workload test identities where needed.
- Expired, invalid, and revoked identity fixtures.

Never run every scan as one superadmin, which **bypasses authorization** and hides real flaws.

### 8.2. Protecting scanner secrets and tokens

- Dedicated test-only identities with least privilege.
- Avoid production admin credentials wherever possible.
- Short-lived tokens or dynamic provisioning.
- Inject via secure CI secret stores.
- Mask headers and cookies in logs and reports.
- Never echo sensitive environment variables.
- Never publish HAR files holding `Authorization` headers publicly.
- Revoke tokens on scan completion or failure.
- Deny secrets to untrusted forks/PRs.
- Audit token issuers, audiences, scopes, and usage.

Even timely tokens create risk if executed inside an untrusted scanner container image.

### 8.3. Session handling

DAST must handle:

- Login flows, refresh tokens, and expirations.
- CSRF tokens/challenges and cookies.
- Idle session timeouts.
- MFA/step-up flows via approved test mechanisms.
- Logout and revocation.
- Mid-scan privilege changes.
- Concurrent session races.
- Account lockouts and rate limits without recklessly disabling defenses.

If a scanner drops its session mid-run, floods of `401`/`302` responses inflate **apparent endpoint coverage** while never reaching protected logic.

### 8.4. Authorization test oracles

Specify explicitly:

**Subject + Action + Resource + Context → Expected access decision**.

Examples:

| Caller | Operation | Resource | Expected |
| --- | --- | --- | --- |
| User A | `GET` order | Order A | Allow |
| User A | `GET` order | Order B (tenant B) | Deny / zero disclosure |
| User A | Export | Tenant A selected orders | Allow per role/policy |
| User A | Export | Includes tenant B orders | Deny / zero B data |
| Tenant admin A | Edit tenant setting | Tenant B | Deny |
| Anonymous | `GET` private order | Any tenant | Deny |
| Revoked user A | `GET` order A | Post-revocation propagation | Deny per policy |
| Support without case | Read tenant B data | Tenant B | Deny |

Never check HTTP status alone: a `200` leaking tenant B records is critical, yet a `404` can still leak existence via bodies, timings, or logs depending on the threat model.

### 8.5. Separating scan privileges from business actions

**Scanner accounts** do not all need full business rights. Split personas across matching data fixtures.

Automated active scans hitting **`DELETE /orders`** or **`POST /refunds`** can trigger unwanted effects:

- Place high-risk operations on active-scan denylists.
- Cover them via targeted integration tests with controlled fixtures.
- Or isolate them inside resettable provider sandboxes.
- Require explicit approval for impactful dynamic probes.
- Constrain allowed HTTP methods and routes.

## 9. DAST modes and safety levels

### 9.1. Passive scanning

Passive scanning inspects observed requests and responses without injecting per-flaw attack payloads.

Suited for:

- Security headers.
- Cookie attributes.
- Information disclosure in responses.
- Cache-control headers.
- Redirect patterns.
- Content types.
- Basic auth/session indicators.

Still, **passive** analysis paired with spiders or journeys sends traffic; never assume "passive scan" means zero requests hit the target.

### 9.2. Active scanning

Active scanning sends unusual inputs/requests to probe responses.

Effective for:

- Injection candidates.
- Endpoint misconfigurations and unsafe behaviors.
- Certain authZ/error-handling flaws given right identities.
- Input validation and exception-handling gaps.

Risks:

- Mutating data.
- Tripping rate limits.
- Generating massive logs/alerts.
- Overloading or crashing parsers.
- Calling external services.
- Crawling out-of-scope URLs.
- Corrupting shared test fixtures across jobs.

Mandate **approvals, environment isolation, allowlists, exclusions, request budgets, and stop conditions**.

### 9.3. Targeted security regressions

Purpose-built regression tests define:

- Known preconditions.
- Safe, controlled inputs.
- Expected behaviors.
- Assertions across responses and side effects.
- Cleanup.
- Evidence.

For example, testing that user A cannot fetch order B is far clearer and more reliable than expecting a generic scanner to guess BOLA across UUIDs.

### 9.4. Fuzzing in pipelines

Fuzzing uncovers parser, validation, and state defects, requiring:

- Safe corpora or generators.
- Schema-aware inputs where helpful.
- Time and resource budgets.
- Crash/timeout oracles.
- Compatible sanitizers and instrumentation.
- Targets free of external destructive side effects.
- Crash deduplication and triage.
- Deterministic reproduction seeds where applicable.

Run prolonged fuzzing in **scheduled/isolated jobs**, keeping PR checks to fast smoke corpora instead of unbounded runs.

### 9.5. IAST in pipelines

IAST adds:

- Call stacks and source/function locations.
- Request-to-code correlation.
- Runtime data-flow visibility.
- Sanitizer/sink context via instrumentation.

Requirements:

- Vet agent trust and provenance.
- Verify Java/runtime compatibility.
- Bound performance overhead and data capture.
- Avoid capturing excessive raw secrets or PII.
- Record environments and versions.
- Supply sufficient test traffic to reach code paths.
- Bound claims strictly to instrumented coverage.

IAST does not automatically supply business authorization oracles.

## 10. Combining DAST with API contract and business security tests

### 10.1. Contract testing

API contract tests check:

- Routes, methods, and status codes.
- Request/response schemas.
- Field constraints.
- Auth scheme declarations.
- Backward compatibility.
- Error shapes and data exposure.
- Content types and caching directives.

Yet **valid schemas never prove authorization**. Add actor and resource-ownership tests.

### 10.2. Object-level and function-level authorization

**BOLA:** user acts on an unauthorized object.

**BFLA:** user invokes an unauthorized function/operation.

Examples:

- User A reads order B via swapped UUID.
- Regular user calls `/admin/users`.
- Tenant A admin modifies tenant B's policy.
- Support staff without an assigned case exports customer profiles.

Test matrices must vary **users, tenants, and roles**, not merely check login success.

### 10.3. Business state machines

A refund endpoint can return valid HTTP statuses while corrupting state:

- Refunding repeatedly.
- Refunding more than paid.
- Processing duplicate events.
- Transitioning illegally from cancelled to paid.
- Skipping approvals or dual control.
- Executing despite policy service failures.

Dynamic tests should assert **final DB/business state**, not just HTTP `2xx`/`4xx`.

### 10.4. Async flows and eventual consistency

For queue-backed export APIs:

1. User submits request.
2. API authenticates/authorizes.
3. Event publishes.
4. Worker processes and writes file.
5. Link surfaces.
6. User downloads file.

Verify:

- Events carry trusted tenant/actor provenance.
- Workers never trust client-supplied tenants.
- Artifacts hold only authorized data.
- Links enforce recipient, expiry, and scope.
- Retries and duplicate messages emit zero unauthorized files.
- Audits record full outcomes.
- Timeouts/retries use bounded polling.

Never treat "`POST /export` returned `202`" as proof exports are secure.

## 11. Case study: pipeline integration for a Java/Spring Boot Orders API

### 11.1. Assumed context

A SaaS platform operates:

- Java/Spring Boot Orders API.
- API Gateway and Identity Provider.
- Multi-tenant PostgreSQL orders DB.
- Redis cache.
- Kafka/event bus and report worker.
- Private object storage for exports.
- Payment provider sandbox with signed webhooks.
- Container registry and Kubernetes.
- CI/CD pipeline handling build/test/promote/deploy.

Security objectives:

- Tenant A never reads tenant B data.
- Refunds obey permissions and business rules.
- Forged/duplicate webhooks never corrupt payment state.
- Logs and reports contain zero secrets or tokens.
- Runtime configs never fail open.
- Audits trace authorization and business changes.
- Release artifacts carry clear provenance and versions.

### 11.2. Architecture and trust boundaries

~~~mermaid
flowchart LR
    USER["Test user A/B"] --> GW["API Gateway"]
    GW --> API["Orders API"]
    API --> AUTH["Identity / Policy"]
    API --> DB[("PostgreSQL")]
    API --> CACHE[("Redis")]
    API --> QUEUE[("Event Bus")]
    QUEUE --> WORK["Report Worker"]
    WORK --> STORE[("Private Export Storage")]
    API --> AUDIT[("Audit")]
    WORK --> AUDIT
    PAY["Payment Provider Sandbox"] -->|"Signed webhook"| API
    CI["CI Runner"] -->|"Approved test traffic"| GW
    CI --> REPORT[("Protected Evidence")]
~~~

Key boundaries:

- **TB-01:** CI scanner → target network/environment.
- **TB-02:** request identity → authentication/authorization.
- **TB-03:** subject → tenant-owned resource.
- **TB-04:** API → DB/cache using workload privileges.
- **TB-05:** API event → worker → export artifact.
- **TB-06:** external provider → webhook receiver.
- **TB-07:** test outcomes → release gate/evidence store.

### 11.3. Test personas and fixtures

Assumptions:

- Tenant A and tenant B are dedicated test tenants.
- User A belongs to A with zero rights in B.
- User B belongs to B.
- Tenant admin A administers A, never B.
- Support receives scoped case-level authorization per policy.
- Order A and Order B carry distinct IDs/fields.
- Payment provider uses sandbox only.
- Accounts/cookies/tokens are short-lived and omitted from reports.

### 11.4. Security test matrix

| ID | Scenario | Layer | Expected |
| --- | --- | --- | --- |
| **DYN-T01** | User A reads order A | Authenticated API | Allowed with right data |
| **DYN-T02** | User A reads order B | Cross-tenant API | Denied / zero B data |
| **DYN-T03** | User A spoofs tenant header to B | Identity/API | No privilege escalation |
| **DYN-T04** | Anonymous calls `GET` private order | AuthN API | Unauthorized |
| **DYN-T05** | User A calls tenant B admin function | Function-level authZ | Denied |
| **DYN-T06** | Cache warmed by user B | Cache integration | A never receives B's data |
| **DYN-T07** | Export event carries forged tenant context | Queue/worker | Rejected/held; zero B files for A |
| **DYN-T08** | Membership revoked pre-request | Session/authZ | Denied per propagation policy |
| **DYN-T09** | Policy service times out | Failure path | Releases zero Confidential data |
| **DYN-T10** | Invalid webhook signature | Webhook | Zero business state change |
| **DYN-T11** | Duplicate valid webhook | Webhook/state | At-most-once effect per design |
| **DYN-T12** | Refund exceeds amount | Business invariant | Rejected; ledger intact |
| **DYN-T13** | Authorized refund | Positive business path | Succeeds with valid audit |
| **DYN-T14** | Unusual request param input | Controlled DAST | Zero unsafe parser/query behavior in scope |
| **DYN-T15** | Response/cookie security config | Passive DAST | Matches contract/policy |
| **DYN-T16** | Deployed image identity | Post-deploy | Digest matches approved digest |
| **DYN-T17** | Secret/logging policy | Runtime/log test | Zero raw credentials in evidence |
| **DYN-T18** | New API operation added | Coverage check | Has owner, test plan, or approved exclusion |
| **DYN-T19** | Scanner drops session | Completeness check | `BLOCKED`/coverage gap, never `PASS` |
| **DYN-T20** | DAST times out | Gate | `NOT_RUN`/`BLOCKED`, never zero findings |

### 11.5. Security acceptance criteria

Go beyond "scanner showed no High alerts" to require:

- All mandatory in-scope test cases hold actual `PASS` or approved risk disposition.
- Authenticated coverage spans target personas and tenant boundaries.
- Zero unresolved confirmed blocking findings under release policy.
- Report completeness and scan health independently verified.
- Artifact and test environment identities traceable.
- Cleanup and fixtures leave zero side effects outside sandboxes.
- Exclusions and limitations explicitly recorded.
- Post-deploy identity and critical security checks completed per policy.

This is a **hypothetical scenario**; no real scan or test execution is implied.

## 12. Java/JUnit: API security regression example against BOLA

### 12.1. Testing over HTTP

To verify real boundaries, JUnit 5 with Java `HttpClient` can hit an **approved test environment**.

Assume test fixtures provide:

- Base URI of Orders API in integration/staging.
- Short-lived token for user A.
- Order A in tenant A.
- Order B in tenant B.

Rather than invoking service methods directly, the test hits the **live HTTP endpoint** and inspects response statuses and bodies.

### 12.2. JUnit 5 example with Java HttpClient

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;

final class OrdersApiSecurityIT {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private URI requiredBaseUri() {
        // Must be an allowlisted, test-only host configured by the CI job.
        String raw = System.getenv("TEST_ORDERS_BASE_URL");
        assertNotNull(raw, "Test target is not configured");
        URI uri = URI.create(raw);
        assertEquals("https", uri.getScheme());
        assertEquals(
                "orders.test.example",
                uri.getHost(),
                "Refuse unapproved scan target");
        return uri;
    }

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        assertNotNull(value, name + " is missing");
        assertFalse(value.isBlank(), name + " is blank");
        return value;
    }

    private HttpResponse<String> getOrder(
            String token, UUID orderId) throws Exception {
        URI uri = requiredBaseUri()
                .resolve("/api/orders/" + orderId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void userA_canReadAuthorizedOrder() throws Exception {
        String token = requiredEnv("TEST_USER_A_TOKEN");
        UUID ownedOrder = UUID.fromString(
                requiredEnv("TEST_ORDER_A_ID"));

        HttpResponse<String> response = getOrder(token, ownedOrder);

        assertEquals(200, response.statusCode());
        // In production tests, parse a typed DTO and assert tenant/owner.
        assertTrue(response.body().contains(ownedOrder.toString()));
    }

    @Test
    void userA_cannotReadTenantBOrder() throws Exception {
        String token = requiredEnv("TEST_USER_A_TOKEN");
        UUID foreignOrder = UUID.fromString(
                requiredEnv("TEST_ORDER_B_ID"));

        HttpResponse<String> response = getOrder(token, foreignOrder);

        // Illustrative contract: conceal inaccessible resources with 404.
        assertEquals(404, response.statusCode());
        // Do not log the token or raw sensitive response body.
        assertFalse(response.body().contains(foreignOrder.toString()));
    }
}
~~~

**Key notes on this example:**

- `orders.test.example` is a placeholder test-only domain; reconfigure and validate allowlists when implementing. This snippet **is not an executed test** and does not provision fixtures.
- The test assumes a contract returning `404` for unauthorized reads; adjust with rationale if policy specifies `403`.
- String-contains checks are illustrative; real suites should parse typed JSON, verify ownership, and confirm zero tenant B data leakage. If approved error shapes include resource IDs, refine the oracle accordingly.
- Ensure CI debug logs never dump request headers containing secrets.
- The negative test holds meaning only if Order B **actually exists**, belongs to B, and user A **lacks** rights. Otherwise a fake `404` yields a **false PASS**.
- This checks `GET` only; add export, cache, worker, support, and positive tests for broader assurance.

### 12.3. Precondition assertions against false PASS

Setup verification should prove:

- User B can read Order B.
- User A can read Order A.
- User A holds no membership in B.
- Order B fixture data is confirmed present.
- Target version/digest matches the intended build.
- Roles, policies, and tenant fixtures do not drift mid-run.

**Skipping preconditions is a classic flaw:** a `404` from an un-deployed route or missing ID proves nothing about authorization.

### 12.4. Beyond HTTP status

On security-critical responses, verify:

- Zero fields from tenant B.
- Zero attachments or download links for B.
- Zero "allow" audits or side effects emitted on denial.
- Zero data leakage through caches or search.
- Error shapes expose zero private metadata beyond policy.
- Retries and timeouts never convert deny into allow.
- Backends reject direct calls bypassing the gateway.

## 13. Testing webhooks, async flows, and side effects

### 13.1. Webhook testing

An Internet-facing payment webhook requires testing:

- **Valid signature + valid business mapping** → single valid state transition.
- **Invalid signature** → state unchanged.
- **Duplicate/replayed event** → zero duplicate payment effects.
- **Out-of-order event** → transitions obey state rules.
- **Wrong tenant/order mapping** → rejected and audited.
- **Provider timeout** → retried/reconciled without false success.

Use only **provider sandboxes** or local simulators. Never fire test payloads at production payments without explicit authorization and safeguards.

### 13.2. Event queues and workers

Dynamic tests must inspect **downstream effects**, since APIs can return `202` while workers write unauthorized files.

Example:

~~~mermaid
sequenceDiagram
    participant A as Test User A
    participant API as Orders API
    participant Q as Event Queue
    participant W as Report Worker
    participant S as Export Storage
    A->>API: Request export for tenant A
    API->>API: Authenticate and authorize
    API->>Q: Verified event context
    Q->>W: Deliver event
    W->>W: Validate source/resource binding
    W->>S: Store authorized artifact
    A->>API: Poll export state
    API-->>A: Scoped result / link
~~~

Test variants:

- Valid event processes properly.
- Forged tenant context is rejected or quarantined.
- Duplicate events produce zero extra unauthorized artifacts.
- Users revoked prior to download cannot fetch files out of policy.
- Failed workers never falsely report success.
- Expired links or wrong recipients cannot download.
- Audits link actor, order, event, and export IDs.

### 13.3. Eventual consistency and flaky tests

Avoid short fixed sleeps that turn into false failures. Instead:

- Poll up to a budgeted deadline.
- Verify final state, not just event acceptance.
- Separate test-infrastructure timeouts from unauthorized data exposure.
- Use dedicated run IDs and stable fixtures.
- Never share mutable event state across parallel jobs.
- Implement cleanup and idempotent retries.
- Track flakiness; **never disable security tests simply for flaking**.

## 14. Failure and resilience testing in sandboxes

### 14.1. Failure-mode scenarios

Valuable checks:

| Failing dependency | Security requirement |
| --- | --- |
| Identity provider unavailable | Never issue out-of-policy privileges |
| Authorization policy timeout | Never release Confidential data on unknown decisions |
| Database retry | Preserve tenant scope; avoid duplicate financial effects |
| Stale cache | Never serve another user's/tenant's data |
| Secret manager unavailable | Never fall back to hardcoded/default secrets |
| Audit pipeline blocked | Follow risk policy with matching buffers, alerts, or blocks |
| Payment provider timeout | Never treat unknown outcomes as confirmed success |
| Queue replay / out-of-order | Enforce state-machine invariants |
| WAF/gateway misroute | Backend enforcement holds independently |
| Certificate/key rotation | Never disable TLS identity verification |

### 14.2. Should fault injection run in CI?

Yes, provided:

- Environments are isolated.
- Clear test oracles and resets exist.
- Out-of-scope systems stay unaffected.
- Time and concurrency budgets apply.
- Owners are assigned.
- Cleanup and stop conditions are defined.

Never kill random pods or partition networks in shared production just to "add security testing."

### 14.3. Failure modes do not always mean total denial

Some systems must preserve partial availability. Still, for **confidential exports** and ambiguous authorization, never elevate privileges or leak data. Every degraded mode must be explicitly designed, approved, and tested against security objectives.

## 15. Safety controls for scanner jobs

### 15.1. Four defensive layers

1. **Configuration policy:** target allowlists, permitted methods/operations, scan modes, rate/time caps.
2. **Network policy:** runner egress restricted to approved targets, scoping DNS, redirects, and proxies.
3. **Identity policy:** test-only short-lived least-privilege credentials.
4. **Operational controls:** test fixtures, stop conditions, metrics, and cleanup.

Scanner-level allowlists fail if redirects or proxies go unguarded; layer network defense-in-depth.

### 15.2. Preflight checklist before active DAST

- Hostname matches environment; TLS identity validated.
- Domain, IP, and port sit inside the approved target list.
- Scanner cannot reach production with alternate credentials.
- Scanner container/image digest reviewed.
- Active mode authorized for this target.
- Roles and tokens scoped strictly to test domain.
- Side-effecting endpoints excluded or pointed at sandboxes/mocks.
- Rate, concurrency, request caps, and timeouts configured.
- Auth refresh/session scripts verified working.
- Test fixture seeding completed.
- External callbacks blocked from live systems.
- Evidence/log outputs redacted and secured.
- Stop/kill switch and on-call contacts ready.
- Target artifact digest matches expectation.

If preflight fails, **`BLOCKED`** is the proper decision—never redirect scans to production just to produce a report.

### 15.3. Rate limits and availability

Set caps aligned with capacity and risk:

- Max concurrent requests.
- Request rate and total request budget.
- Per-endpoint exclusions.
- Response timeouts.
- Retry budgets.
- Execution duration window.
- Error-rate auto-stop threshold.
- DB/queue saturation guardrails.
- Scanner CPU/memory budgets.

Derive thresholds from system SLOs and test scope rather than copying arbitrary blog values.

### 15.4. Avoid unapproved destructive scan modes

Scanners may test file uploads, HTTP verbs, parameter injections, or workflow replays that mutate state. In routine release pipelines:

- Restrict active scans to resettable ephemeral/sandbox targets.
- Use passive/non-destructive checks on sensitive environments.
- Cover business logic with targeted synthetic-data tests.
- Require explicit approval for stress or destructive probes.
- Log scopes, exclusions, and residual risk.

## 16. DAST tools and supporting frameworks

### 16.1. Common tools

Examples teams evaluate:

- **OWASP ZAP:** proxy and automated dynamic scanner offering passive/active modes configurable per policy.
- **Burp Suite:** web/API testing platform with automation/features varying by edition and version.
- **API test frameworks:** JUnit, REST Assured, HTTP clients, Postman/Newman, Karate, or equivalents.
- **Fuzzing frameworks:** input generators tracking crashes and coverage per target.
- **IAST agents:** runtime instrumentation surfacing security-relevant code interactions.
- **Browser automation:** Playwright, Selenium, or equivalents driving auth and UI workflows.

No single tool understands **business authorization, tenant ownership, and all downstream side effects**. Choose based on coverage, protocol support, integration, permissions, reporting, and maintainability.

### 16.2. Baseline/passive vs. active

Verify **exact execution modes** when running ZAP or similar tools. A baseline job may crawl and run passive rules, which differs sharply from full active scanning—while active scans generate heavy traffic and mutate data.

This lesson stays at the **pipeline abstraction level** rather than prescribing one CLI across versions; consult docs for your pinned tool version when implementing.

### 16.3. Never hardcode `latest` scanner images

For scanner containers:

- Pin immutable image digests or verified artifact IDs per policy.
- Verify provenance and signatures where applicable.
- Vulnerability-scan the scanner image itself.
- Restrict network and container privileges.
- Mount report directories minimally.
- Protect scanner configs and custom scripts.
- Track rulepack/version updates.
- Decouple scanner updates from app changes to isolate drift.

Auto-updating scanner rules can shift finding counts even on unchanged code. Record **tool/rule versions and timestamps** to explain changes.

## 17. Pipeline YAML: job design adaptable to CI providers

### 17.1. Conceptual workflow

~~~yaml
workflow_name: "orders-dynamic-security-review"
trigger:
  - "pull-request-to-protected-branch"
  - "release-candidate"
  - "scheduled"
jobs:
  build:
    output:
      - "source-commit"
      - "artifact-digest"
      - "sbom-reference"
  deploy-test:
    needs: ["build"]
    environment: "ephemeral-integration"
    outputs:
      - "approved-test-target"
      - "deployed-artifact-digest"
  provision-fixtures:
    needs: ["deploy-test"]
    creates:
      - "tenant-a-user"
      - "tenant-b-user"
      - "scoped-test-tokens"
      - "owned-orders"
  security-api-tests:
    needs: ["provision-fixtures"]
    required:
      - "authorized-read-positive"
      - "cross-tenant-denial"
      - "wrong-role-denial"
      - "invalid-session"
      - "export-worker-scope"
  dast-passive:
    needs: ["provision-fixtures"]
    target: "approved-test-target"
    mode: "passive-with-scoped-traffic"
  dast-active:
    needs: ["provision-fixtures"]
    condition: "risk-tier-and-authorization-approve-active"
    target: "approved-test-target"
    exclusions:
      - "non-sandbox-refund"
      - "non-sandbox-email"
  evaluate:
    needs:
      - "security-api-tests"
      - "dast-passive"
      - "dast-active-if-required"
    check:
      - "artifact-identity"
      - "scan-completeness"
      - "blocking-findings"
      - "approved-exceptions"
  publish-evidence:
    needs: ["evaluate"]
    storage: "restricted-artifact-store"
  cleanup:
    run_even_on_failure: true
    action: "revoke-test-tokens-and-remove-run-owned-fixtures"
~~~

This is **conceptual workflow YAML**, **not runnable CI syntax**. Exact fields (`needs`, `condition`, artifacts) vary across GitHub Actions, GitLab CI, Jenkins, Argo Workflows, and other runners.

### 17.2. Why separate jobs?

- Build jobs need zero authorization-test secrets.
- Provisioning jobs fetch test tokens without production deploy rights.
- Scanner jobs reach test targets without cloud IAM admin rights.
- Evaluation jobs need read-only reports and policy files.
- Evidence jobs write to restricted storage without touching targets.
- Cleanup jobs delete **only** run-owned fixtures without broader data access.
- Release promotion uses elevated privileges and separate approvals.

**Separation of duties and least privilege** prevent a compromised PR or scanner from compromising production.

### 17.3. Dependency gates and failure semantics

Evaluation must never report "green" when required jobs:

- Were `SKIPPED` via misconfigured conditionals.
- `TIMED_OUT`.
- Were `CANCELLED`.
- `CRASHED` before emitting reports.
- Emitted empty reports after losing tokens.
- Hit the wrong target.
- Scanned the wrong artifact.
- Missed route/authenticated coverage.
- Suppressed findings without approval.

Distinguish clearly:

- **`PASS`:** test ran and assertions succeeded.
- **`FAIL`:** test ran and security behavior failed.
- **`BLOCKED`:** environment, tool, or scope prevented reliable execution.
- **`NOT_RUN`:** never executed.
- **`DEFERRED`:** authorized deferral with follow-up plan.
- **`PARTIAL`:** only subset of coverage/scan succeeded.

### 17.4. Policies by test category

A release policy might define:

- API authorization regressions: mandatory, failure blocks.
- Targeted vulnerability retests: mandatory for open findings.
- Passive DAST: mandatory with completeness checks.
- Active DAST: mandatory for high-risk edits or scheduled policy runs.
- Deep fuzzing: separately scheduled.
- Manual penetration testing: risk/event-triggered.
- Runtime verification: mandatory at deploy stage.

Never accept an outdated scheduled DAST run as PASS for today's release without checking **evidence freshness** and source linkage.

## 18. Job orchestration and artifact identity

### 18.1. Build once, scan the exact deployed build

A strong chain:

1. Build image in a trusted pipeline.
2. Record image digest, SBOM, and provenance where applicable.
3. Deploy that exact digest to the test target.
4. Read back live `imageID`/config to confirm match.
5. Execute dynamic tests against endpoints serving that deployment.
6. Publish reports linked to commit, build, and digest.
7. Promote the identical artifact digest if gated pass.
8. Verify live production/canary runs that exact digest.
9. Execute safe post-deploy checks per policy.

### 18.2. Avoid rebuilding differently between scan and deploy

Testing image A and then rebuilding image B from source with unpinned dependencies means A's DAST results **do not validate B**.

If per-environment rebuilds are unavoidable, establish binary equivalence proof or re-verify the target artifact; never assume identical branch names yield identical builds.

### 18.3. Runtime config is part of the claim

Beyond digests, security posture depends on:

- Feature flags.
- Gateway/WAF policies.
- Identity and authorization policy revisions.
- Database RLS and IAM policies.
- Environment variables and secrets.
- Network routing.
- Session settings.
- External provider configurations.

Identical artifacts under divergent policies behave differently. Capture **config identities** or effective settings for critical controls.

### 18.4. Evidence-linking diagram

~~~mermaid
flowchart LR
    SRC["Source commit"] --> BUILD["Trusted build"]
    BUILD --> ART["Artifact digest"]
    ART --> TESTDEPLOY["Test deployment + config"]
    TESTDEPLOY --> DYN["API / DAST test run"]
    DYN --> REPORT["Result + scope + tool version"]
    REPORT --> GATE["Risk-based release decision"]
    GATE --> PROD["Production promotion"]
    PROD --> VERIFY["Runtime digest + safe checks"]
    VERIFY --> CONCLUSION["Assurance statement with limits"]
~~~

Chains lacking **`test deployment → artifact digest`** and **`production → approved digest`** checks yield weak evidence across releases.

## 19. Managing DAST results with auditable states

### 19.1. Results require two independent layers

Separate every dynamic security job into:

1. **Execution/completeness status:** did the tool hit the right target, finish, and achieve sufficient coverage?
2. **Security findings/assessment status:** what flaws or violations appeared and how were they triaged?

Examples:

- Scanner finished cleanly with a High finding → **`EXECUTED`** + **`SECURITY_GATE_FAIL`/`PENDING_TRIAGE`**.
- Scanner timed out leaving no findings file → **`BLOCKED`**, never `PASS`.
- Scanner covered 20/30 routes → **`PARTIAL_COVERAGE`** even with zero alerts on the 20.
- API test user A fetching order B got `200` with B's data → **`SECURITY_ASSERTION_FAIL`**, urgent triage by impact.
- Tool flagged an inapplicable response header → **finding requiring applicability triage**, never auto-closed.

### 19.2. Standardized status table

| Status | When used | Suggested release decision |
| --- | --- | --- |
| **`PASS`** | Executed; expected security behavior met | Partial supporting evidence |
| **`FAIL`** | Assertion, safety, or security property violated | Block or risk-governed path per policy |
| **`BLOCKED`** | Dependency, tool, or env prevented reliable testing | Never treated as passed |
| **`NOT_RUN`** | Not invoked | Zero execution evidence |
| **`PARTIAL`** | Subset of endpoints, roles, or tests missed | Requires coverage decision |
| **`DEFERRED`** | Postponed with approval and follow-up | Tracked as residual evidence gap |
| **`FALSE_POSITIVE`** | Proven misfire with evidence | Not counted as active vulnerability |
| **`VERIFIED_FIXED`** | Patch retested within scope | Eligible for policy closure |
| **`EXCEPTION_APPROVED`** | Time-bound risk acceptance | Does not mean bug was fixed |

### 19.3. Never reduce gate logic to exit codes

A scanner CLI might:

- Exit `0` upon completion even with alerts.
- Exit non-zero because findings exceeded thresholds.
- Exit non-zero from timeouts, parser errors, or broken sessions.
- Emit a partial report despite crashing mid-scan.
- Emit zero report on crash.
- Report `0 findings` after crawling zero paths.

Pipelines must **normalize results and validate completeness fields**, never relying solely on "command exited zero."

### 19.4. Minimum test report schema

Normalized reports capture:

- Run ID, job ID, commit ID.
- Scanner/tool version and ruleset version.
- Allowlisted target URL, environment, and deployment identity.
- Start/end timestamps.
- Execution status and exit details.
- Exercised authenticated identities and roles (never raw tokens).
- Discovered/tested endpoints and excluded routes.
- Attempted/completed requests by type.
- Findings: rule ID, evidence location, severity, confidence, affected endpoint.
- Finding triage statuses and owners.
- Evidence digest/reference.
- Completeness and coverage summary.
- Gate decision and policy version.
- Report retention and classification.

**Raw HAR/HTTP dumps frequently leak PII and tokens**; sanitize or store them in restricted evidence vaults with retention policies instead of attaching publicly to PRs.

## 20. Triaging findings and false positives

### 20.1. Why DAST produces false positives

Scanners misfire when:

- Fixture data mimics SQL errors.
- Apps use mitigations unrecognized by rules.
- Reverse proxies respond differently than backends.
- Endpoints were probed without proper authentication.
- Content is contextually encoded/sanitized undetected by heuristics.
- Apps intentionally omit headers on inapplicable endpoints.
- Scanners hit cached responses or mismatched versions.

**False positives require scoped behavioral evidence**, never a bare "known, ignore."

### 20.2. False negatives and blind spots

DAST misses:

- Uncrawled endpoints.
- Functions gated by specialized roles.
- Hidden APIs or feature flags.
- Multi-step stateful workflows.
- Backend queue/worker side effects.
- Async flaws invisible in HTTP responses.
- Under-scanned rate-limited paths.
- Unusual input/encoding variants.
- Ownership-dependent authorization logic.
- SSRF whose effects stay internal/out-of-band.
- Runtime configs diverging from test environments.
- Manual-approval or support-impersonation flows.

Therefore **zero alerts never equals zero security defects**.

### 20.3. Triage workflow

1. Verify results came from the intended artifact and environment.
2. Inspect tool completion and authenticated coverage.
3. Review redacted requests/responses or safe reproducers.
4. Check affected endpoints, user roles, and data classifications.
5. Reproduce safely in a sandbox if needed.
6. Review matching security requirements and threat scenarios.
7. Determine exploitability vs. false positive / intended behavior.
8. Evaluate exposure and tested compensating controls.
9. Assign priority, owner, and action.
10. Link findings to code changes/issues and tests.
11. Patch, retest targeted scenarios, and run broader regressions.
12. Verify deployment/artifact before closure.

### 20.4. Do not equate scanner severity with business priority

Examples:

- Low/default alert logging raw prod tokens may warrant emergency action.
- High scanner alert on a synthetic demo endpoint may drop priority after applicability review.
- BOLA missed by DAST yet caught by integration tests confirms severe cross-tenant exposure.

Base priority on **CVSS where helpful, exploit conditions, asset criticality, data sensitivity, active exploitation, and impact**—never scanner severity alone.

### 20.5. Baselines and deduplication

One defect can trigger multiple tools or reappear after rule updates.

Correlate by:

- Affected service/artifact.
- Route, method, and parameter.
- Vulnerability class/rule.
- Evidence fingerprint.
- Source/config lineage.
- Environment and role context.

Never merge two findings on one endpoint if **root causes and fixes differ**. Equally, avoid filing 100 duplicate tickets for one root cause while tracking all deployed child exposures.

## 21. Gate governance: block, warn, triage, and exceptions

### 21.1. Gates evaluate more than severity thresholds

Sound gates verify multiple conditions:

1. Mandatory security jobs finished cleanly.
2. Deployment matches target build/digest.
3. Test identities and fixtures are valid.
4. All mandatory negative tests passed.
5. Scan coverage meets approved thresholds.
6. Blocking findings resolved per policy.
7. Scanner, config, and rule versions recorded.
8. Exceptions are valid, unexpired, and properly scoped.
9. No blockers from missing reports/scans.
10. Evidence preserved and auditable.

A failed authorization test can block a release even when generic scanners report zero High alerts.

### 21.2. Gate decision tree

~~~mermaid
flowchart TD
    A["Collect all required job results"] --> B{"Artifact/target identity verified?"}
    B -- "No" --> BLOCK["BLOCKED: invalid evidence"]
    B -- "Yes" --> C{"Required jobs actually executed?"}
    C -- "No" --> BLOCK
    C -- "Yes" --> D{"Coverage and authenticated preconditions met?"}
    D -- "No" --> PARTIAL["PARTIAL / investigate or approved defer"]
    D -- "Yes" --> E{"Confirmed blocking security failures?"}
    E -- "Yes" --> FAIL["FAIL: remediation or authorized risk path"]
    E -- "No" --> F{"Open findings/unknowns require decision?"}
    F -- "Yes" --> TRIAGE["Triage and risk-owner review"]
    F -- "No" --> PASS["PASS within assessed scope"]
    TRIAGE --> G{"Policy decision approved and current?"}
    G -- "No" --> FAIL
    G -- "Yes" --> H["Conditional release with tracked residual risk"]
~~~

**Conditional release never means the vulnerability is fixed.** It represents a time-bound, scoped risk decision.

### 21.3. Example policy with hard triggers

Hard blocks can trigger on:

- Verified cross-tenant unauthorized data disclosure.
- Exposed production credentials or secrets.
- Auth bypass on privileged endpoints.
- Applicable known actively exploited vulnerabilities lacking valid mitigations.
- Mandatory scanners failing to run or unlinked from artifacts.
- New public endpoints missing required auth tests.
- Dropped auditing/detection in sensitive workflows where mandated.
- Out-of-scope active scans causing incidents.

Govern triggers under **versioned policy** with owners—never reduce gates to `findings_count == 0`.

### 21.4. When is warn-only valid?

Appropriate in early maturity stages or low-risk tiers to:

- Collect baselines ahead of enforcing blocks.
- Tune out false positives via triage.
- Evaluate rule coverage.
- Guide developer reviews.
- Stabilize test identities and fixtures.

Still, if warn-only runs uncover **confirmed critical risks**, trigger policy escalation rather than ignoring them.

### 21.5. Avoid ungrounded approvals

Every exception requires:

- Finding, rule, and test IDs.
- Asset, endpoint, and artifact scope.
- Evidence and rationale.
- Residual-risk owner and reviewer.
- Verified compensating controls.
- Start, expiry, and renewal rules.
- Required remediation and monitoring.
- Reopen triggers.
- Audited gate override records.

Never default to "ignore this finding forever."

## 22. Designing test coverage and detecting coverage drops

### 22.1. Coverage is more than URL counts

A route hit once that returned:

- `401` from an expired token,
- `403` because the scanner lacked the role,
- `302` redirect to login,
- a mocked non-business response,
- missing target-resource fixtures, or
- zero downstream worker execution

does not represent **adequate security coverage**.

### 22.2. Measure coverage by meaningful test pairs

A stronger unit is:

**(Security requirement, operation, actor role, resource class, trust boundary, expected outcome)**.

Examples:

| Requirement | Operation | Actor / resource | Outcome |
| --- | --- | --- | --- |
| `AUTHZ-01` | `GET` order | User A → order A | ALLOW |
| `AUTHZ-01` | `GET` order | User A → order B | DENY |
| `AUTHZ-02` | `EXPORT` orders | User A → mixed A+B | DENY / zero B output |
| `AUTHZ-03` | `POST` refund | Unauthorized user | DENY / zero state change |
| `AUTHZ-04` | `GET` support export | Support without case | DENY |
| `WEBHOOK-01` | `POST` callback | Invalid signature | DENY / zero state change |
| `AUDIT-01` | Failed export | User A | Audit event emitted |

Raw endpoint counts hide all of these combinations.

### 22.3. Detecting coverage regressions

After code changes:

- Diff old vs. new OpenAPI operations.
- Confirm new routes have owners and test plans.
- Monitor removed tests or skipped suites.
- Reconcile role matrices against active policies.
- Refresh fixtures when schemas or data change.
- Track crawler authenticated success rates.
- Review scanner/rule updates.
- Flag drops in covered security invariants.
- Never auto-pass when endpoint counts suddenly shrink.

### 22.4. No universal percentage threshold

Crawling 100/100 public endpoints while missing negative authorization tests leaves a glaring gap. Conversely, a scanner skipping an internal endpoint can carry a valid exclusion if targeted integration tests cover it under policy.

Report **risk-weighted coverage** alongside documented exemptions.

## 23. Controlling stability and reproducibility

### 23.1. Consequences of flaky security tests

- Developers lose trust in gates.
- Teams disable or skip suites.
- Findings get dismissed as "chronic false failures."
- Releases block unjustifiably.
- Metrics and KPIs turn noisy.
- Real vulnerabilities hide behind infrastructure failures.

### 23.2. Frequent root causes

- Shared test accounts mutating roles/tokens.
- Fixtures deleted by concurrent jobs.
- Missing cleanup across runs.
- Unbounded handling of eventual consistency.
- API rate limiters throttling scanners.
- Queue backlogs or worker scheduling delays.
- IdP session tokens expiring mid-run.
- Concurrent deployments hitting staging mid-scan.
- Non-deterministic ordering or timestamps.
- Timezone/clock skew.
- Provider sandbox outages.
- Flaky network egress or proxies.

### 23.3. Fixing flakiness properly

- Dedicated run-scoped data and identities.
- Environment locking or namespace isolation.
- Pre-test state and assumption validation.
- Deadline-bounded polling for async flows.
- Retries **only** where test semantics permit.
- Never retry security violations until they "luckily PASS."
- Preserve logs/traces keyed by correlation IDs.
- Separate infrastructure failures from security assertion failures.
- Minimize shared mutable state.
- Quarantine flaky tests temporarily only with approval, owners, deadlines, and compensating evidence.
- Track flake rates per rule and test.

### 23.4. Retries can conceal security bugs

If a cross-tenant call returns B's data on attempt #1 and denies on attempt #2, **never treat the final passing attempt as safe**.

Any intermittent security violation may expose a **race condition or inconsistent authorization**; preserve all attempts and investigate.

### 23.5. Idempotency and state resets

Tests hitting mutating endpoints require:

- Run-specific order IDs.
- Transactions or explicit cleanup.
- Proper handling of payment idempotency keys.
- Sandbox-only provider calls.
- Explicit state-transition assertions.
- Retry/duplicate checks aligned with business rules.
- Protection against deleting other tests' resources.
- Audited cleanup.

## 24. Parallel execution and multi-service orchestration

### 24.1. Parallel jobs are rarely independent

Running DAST and API tests concurrently can:

- Share accounts, revoking each other's sessions.
- Share orders, corrupting test state.
- Trip shared rate limits.
- Mutate data during crawls.
- Interleave audit events and alerts.
- Overload integration environments.

Solutions:

- Isolate tenants, users, and resources per job.
- Dedicated target namespaces or ephemeral preview deployments.
- Configurable traffic budgets.
- Locks or exclusive phases for destructive operations.
- Per-run correlation IDs.
- Quotas and monitoring.
- Zero secret sharing across jobs.

### 24.2. Scanning multi-service architectures

Platforms often place many downstream services behind an API gateway. Never scan only gateway happy paths and assume:

- Service-to-service auth is sound.
- Internal admin endpoints are unexposed.
- Queue/worker isolation holds.
- DB access controls work.

Require:

- Service inventories and owners.
- Trust-boundary maps.
- Public interface tests plus targeted internal integration tests.
- Effective network/IAM policy checks.
- Consumer/producer contract tests.
- Evidence correlated by service and artifact.

### 24.3. Dependency-ordered orchestration

Example:

~~~text
Build
  -> Deploy test target
  -> Health and identity/config verification
  -> Seed synthetic tenants and orders
  -> Create scoped user tokens
  -> Run basic positive API tests
  -> Run cross-role/tenant security tests
  -> Run scoped DAST
  -> Run async/export/webhook tests
  -> Check scanner completeness and artifacts
  -> Risk gate
  -> Publish protected evidence
  -> Cleanup scoped tokens/data/infrastructure
~~~

Steps may parallelize within isolation bounds, while dependencies like "seed data before BOLA test" and "verify target before active scan" remain strictly ordered.

## 25. Protecting pipelines from abuse via pull requests

### 25.1. Untrusted contributions

An untrusted PR could modify:

- Workflow configurations.
- Scan target URLs.
- Test scripts.
- Dockerfiles or scanner plugins.
- Dependency versions.
- Report normalization code.
- Scripts exfiltrating data to attacker hosts.
- Fixture setup scripts.
- Gate policies or suppression rules.

If CI hands production tokens to PRs, scanners aren't the only threat: **arbitrary PR code executes inside the runner**.

### 25.2. Separating trust levels

Sound structure:

- Untrusted PRs: build, static checks, and unit tests with zero production credentials.
- Privileged integration/security jobs: run only on approved code/trust boundaries with tightly scoped secrets.
- Deployment promotion: protected environments with approvals.
- Registry/signing: restricted identities isolated from scanners.
- Reports: trusted at gates only after verifying source/job integrity.
- Test URLs: pulled from approved inventories, never untrusted inputs.
- Secrets: dynamic scoped tokens never shared needlessly across jobs.

### 25.3. Layered allowlists

- CI configs enumerate approved target identities.
- Network policies block out-of-scope external/production hosts.
- DNS and redirect behavior verified.
- Scanners blocked from metadata services and unneeded admin networks.
- API test accounts role-restricted.
- Runtime sandboxes free of customer data.
- Outbound targets audited wherever feasible.

### 25.4. Report integrity and gate tampering

Never allow untrusted jobs to emit:

~~~text
security_status = "PASS"
~~~

unchecked. Gates should enforce:

- Trusted job identities.
- Job exit and completion metadata.
- Signed/attested evidence where required by policy.
- Report schema validation.
- Artifact provenance and build identity.
- Independent policy configuration.
- Audit trails on any overrides.

Missing or unparseable reports must yield **`BLOCKED` / `INSUFFICIENT_EVIDENCE`**, never `PASS`.

## 26. CI/CD examples: Java service and deployment assumptions

### 26.1. Steps for a Java/Spring Boot service

An illustrative pipeline can:

1. Run JUnit unit/integration authorization tests.
2. Build Java artifact with controlled Gradle/Maven versions.
3. Build container with digest and SBOM.
4. Deploy into dedicated integration environment.
5. Verify target identity, TLS, readiness, and service version.
6. Seed test tenants, users, and orders.
7. Run JUnit HTTP security integration suite.
8. Run approved DAST profile.
9. Parse reports and enforce policy gates.
10. Publish protected evidence and tear down.
11. Promote the approved artifact.

### 26.2. Job shell pseudocode

~~~bash
# Pseudocode: conventions and scripts need implementation by the project.
# The target must be preapproved and bound to a test deployment.
set -eu

./ci/verify-test-target
./ci/verify-deployed-artifact
./ci/seed-security-fixtures
./ci/run-api-security-tests
./ci/run-approved-dast
./ci/validate-scan-completion
./ci/evaluate-security-gates
./ci/publish-protected-evidence

# Cleanup should be configured as a finally/always-run job,
# including the case where an earlier step fails.
~~~

This is **not runnable** unless `ci/*` scripts exist; it illustrates **pipeline contract and ordering**. Never stub dummy scripts and treat them as real security verification.

### 26.3. Why avoid pointing DAST at arbitrary external URLs?

A scanner taking unvalidated env-var targets can accidentally hit:

- Production.
- Internal management hosts.
- Unowned third-party hostnames.
- Vendor services.
- Cloud metadata endpoints.
- Other tenant environments.

Pull targets from approved deployment records validated across **scheme, hostname, port, environment identity, and redirect policy**, backed by network egress enforcement.

### 26.4. Version pinning for workflow actions

Workflow dependencies include:

- Checkout/build actions.
- Java runtime/toolchain actions.
- Container build/publish actions.
- DAST scanner actions/images.
- Report upload/artifact actions.

Pin immutable refs, review updates, enforce least privilege, and track provenance per supply-chain policy. A pinned action containing malicious code remains risky; verify publishers, sources, and advisories.

## 27. Handling secrets, reports, and retention

### 27.1. Sensitive data in dynamic testing

- OAuth/OIDC tokens, cookies, and refresh tokens.
- Passwords and recovery factors.
- Test API keys and partner signing secrets.
- SQL/debug traces and stack traces.
- Request/response bodies with business/PII data.
- Architecture URLs and internal hostnames.
- Tenant/resource relationships.
- Vulnerability proofs and correlation details.
- Scan configs and privileged endpoints.

Even test-only tokens hold power in integration environments and require protected handling.

### 27.2. Log hygiene

- Redact `Authorization`, `Cookie`, and `Set-Cookie` values.
- Mask credentials and sensitive query parameters.
- Never paste raw Confidential response bodies into public PR comments.
- Log metadata/fingerprints rather than raw secrets.
- Avoid verbose HTTP debug logging in shared CI logs.
- Confirm scanner report exporters mask/filter properly.
- Store evidence in dedicated restricted repositories.
- Define retention and access reviews.

### 27.3. Test data minimization

Avoid production DB snapshots containing real PII wherever synthetic data works. If masked datasets are unavoidable, assess re-identification risk, approvals, encryption, and cleanup per policy.

### 27.4. Protecting evidence from tampering

- Stable run IDs.
- Artifact digests for reports where needed.
- Storage ACLs and auditing.
- Read-only reviewer access.
- Retention aligned with risk/compliance.
- Scanner jobs denied permission to alter published evidence.
- Re-evaluate assurance status if reports are altered or lost.

Raw CSV/JSON outputs dropped in public CI artifacts do not qualify as **trustworthy evidence**.

## 28. Assurance record for a dynamic test run

### 28.1. Minimum fields

| Field | Example content |
| --- | --- |
| **Assessment ID** | `DYN-TEST-RUN-043` |
| **Security requirement** | Cross-tenant read denied |
| **Finding/vulnerability ref** | `VULN-AUTHZ-017` |
| **Source commit/build** | Commit SHA, pipeline build ID |
| **Deployed artifact** | OCI image digest |
| **Target identity** | Environment ID, canonical URL |
| **Effective config** | Auth policy/gateway revision |
| **Test suite** | Version, rules, personas |
| **Execution status** | `PASS`/`FAIL`/`BLOCKED`/`PARTIAL` |
| **Test cases** | IDs, expected, actual |
| **Coverage** | Endpoints, roles, tenants, exclusions |
| **Scanner status** | Tool/version/rules, completion/timeout |
| **Findings** | IDs, severity, confidence, priority |
| **Evidence** | Protected refs, digests, correlation IDs |
| **Reviewer** | Technical/security reviewer |
| **Gate decision** | Approved/blocked/conditional |
| **Exceptions** | Owner, scope, expiry |
| **Retest** | Fix commit, deployed digest, outcome |
| **Limitations** | Untested conditions |

### 28.2. Example YAML assessment record

~~~yaml
assessment_id: "DYN-PIPELINE-DEMO-009"
module: "SECURITY_SECURITY_ASSURANCE"
service: "orders-api"
chapter: "Dynamic testing"
topic: "Pipeline integration"
assessment_type: "DYNAMIC_SECURITY_TEST"
status: "DRAFT"
scope:
  application: "orders-api"
  environment: "isolated-integration"
  canonical_host: "orders.test.example"
  data_classification: "SYNTHETIC_ONLY"
  permitted_modes:
    - "targeted-api-security-tests"
    - "approved-passive-dast"
  active_dast_authorized: false
  excluded_operations:
    - "real-payment-operations"
    - "production-data-mutations"
target:
  source_commit: "NOT_VERIFIED"
  build_id: "NOT_VERIFIED"
  expected_artifact_digest: null
  actual_deployed_digest: null
  gateway_config_version: null
  authorization_policy_version: null
identities:
  test_roles:
    - "customer-tenant-a"
    - "customer-tenant-b"
    - "tenant-admin-a"
  token_material_saved_in_report: false
  preconditions_verified: false
scanner:
  engine: "NOT_SELECTED"
  engine_version: "NOT_VERIFIED"
  rule_pack_version: "NOT_VERIFIED"
  run_id: null
  execution_status: "NOT_RUN"
  authenticated_coverage: "NOT_MEASURED"
  scope_verified: false
test_cases:
  - id: "DYN-T01"
    requirement: "authorized-order-read"
    expected: "ALLOW"
    actual: "NOT_RUN"
  - id: "DYN-T02"
    requirement: "cross-tenant-denial"
    expected: "DENY_NO_DATA_DISCLOSURE"
    actual: "NOT_RUN"
  - id: "DYN-T07"
    requirement: "worker-event-tenant-scope"
    expected: "REJECT_FORGED_CONTEXT"
    actual: "NOT_RUN"
  - id: "DYN-T10"
    requirement: "invalid-webhook-signature"
    expected: "NO_BUSINESS_STATE_CHANGE"
    actual: "NOT_RUN"
  - id: "DYN-T16"
    requirement: "deployment-identity"
    expected: "DIGEST_MATCH"
    actual: "NOT_RUN"
findings: []
exceptions: []
evidence_refs: []
design_effectiveness: "NOT_VERIFIED"
implementation_effectiveness: "NOT_VERIFIED"
operating_effectiveness: "NOT_VERIFIED"
gate_decision: "INSUFFICIENT_EVIDENCE"
control_owner: "Orders API Engineering"
risk_owner: "Orders Product Risk Owner"
assurance_reviewer: null
next_action: "Provision test environment and execute authorized tests"
~~~

This is an **illustrative template**, not a live scan result. Explicit `NOT_RUN` and `INSUFFICIENT_EVIDENCE` defaults prevent creating the illusion that the pipeline executed.

### 28.3. Scan evidence is not proof of exploitation

A scanner report can prove:

- A pattern/response triggered an alert during the scan.
- A response/endpoint was observed by the tool.
- A rule executed under recorded configuration.

It **does not automatically prove** attackers exploited it, exploits succeed in production, or live data was compromised. Confirm via authorized controlled reproduction and analysis.

## 29. Design, implementation, and operating effectiveness

### 29.1. Design effectiveness

**Question:** do the pipeline's test strategy and controls address critical risks and boundaries?

Evidence:

- Threat models and security requirements.
- Architecture DFDs and trust boundary maps.
- Dynamic testing strategies.
- Role/tenant matrices.
- Scan mode and safety policies.
- Test environment models and risk-based trigger mappings.
- Gate, exception, and ownership designs.
- Coverage models and reporting schemas.

A polished test plan **does not prove jobs ran**.

### 29.2. Implementation effectiveness

**Question:** do the pipeline and test code faithfully realize the design?

Evidence:

- Workflow definitions and code reviews.
- CI runner and scanner permissions.
- Test fixtures and token provisioning.
- Suite execution logs.
- DAST reports and completion metadata.
- Verified artifact and target identities.
- Negative tests for scanner timeouts, missing tokens, and wrong targets.
- Gate implementations and exception controls.
- Protected evidence uploads.

### 29.3. Operating effectiveness

**Question:** do controls operate continuously across releases and changes?

Evidence:

- CI run histories and coverage trends.
- Finding triage, remediation, and retest records.
- Live deployment digest reconciliations.
- Periodic/scheduled scan reports.
- Scanner/ruleset upgrade controls.
- Expired exception and gate-override tracking.
- Incident-driven improvements.
- Flaky-scan reduction and test-quality metrics.
- Periodically sampled independent reviews.

A single staging DAST pass does not prove year-round operating effectiveness.

### 29.4. Accountable conclusions

Strong conclusion:

> For the evaluated release candidate, in-scope authorization tests and DAST completed on the recorded artifact digest. Tested behaviors met expected outcomes with zero unresolved confirmed blocking findings. Results exclude out-of-scope endpoints, uncontrolled external dependencies, and unverified production runtime states.

Weak conclusion:

> DAST green, system 100% secure.

## 30. End-to-end remediation and retesting

### 30.1. Finding lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> FALSE_POSITIVE: Evidence-based disposition
    TRIAGE --> INSUFFICIENT_EVIDENCE
    INSUFFICIENT_EVIDENCE --> TRIAGE: Additional checks
    CONFIRMED --> PRIORITIZED
    PRIORITIZED --> FIX_IN_PROGRESS
    PRIORITIZED --> MITIGATED: Verified control
    PRIORITIZED --> EXCEPTION: Authorized bounded risk
    MITIGATED --> FIX_IN_PROGRESS
    FIX_IN_PROGRESS --> READY_FOR_RETEST
    READY_FOR_RETEST --> VERIFIED_FIXED: Targeted test and correct deployment
    READY_FOR_RETEST --> FIX_IN_PROGRESS: Fail or incomplete
    EXCEPTION --> TRIAGE: Expired/new risk
    VERIFIED_FIXED --> CLOSED
    FALSE_POSITIVE --> CLOSED
~~~

### 30.2. Retesting against the exact security claim

For a cross-tenant read finding:

- Patch application authorization.
- Test user A reads Order A (allowed).
- Test user A reads Order B (denied).
- Test spoofed tenant headers grant zero privilege.
- Test export, cache, and worker alternate paths.
- Confirm deployment digest.
- Re-run targeted dynamic security regressions.
- Verify audits and zero unauthorized side effects.
- Update finding scope and residual risk.
- Close when policy criteria are met.

**"Scanner stopped alerting"** can reflect real fixes or lost endpoint reachability. Verify preconditions and coverage.

### 30.3. Avoiding test overfitting

If a developer patches code solely so the scanner's sample payload fails to trigger while variants remain exploitable, remediation is inadequate.

Require:

- Root-cause analysis.
- Enforcement at the right trust boundary.
- Positive, negative, and boundary variations.
- Code reviews.
- Alternate entry point checks.
- Contract/integration tests.
- Effective runtime config reviews.

### 30.4. Environment-induced findings

Suppose a scanner flags TLS certificate warnings because staging uses self-signed certs. Never globally ignore TLS rules, as production could suffer real errors. Separate:

- Reviewed test-only trust configs.
- Production certificate/trust-chain checks.
- Where scanner SSL validation is actually toggled.
- Evidence and environment scope.
- Documented exceptions if needed.

## 31. API/architecture changes and re-run triggers

### 31.1. Change-based triggers

- Adding public endpoints or HTTP methods.
- Updating IdP, session, or token handling.
- Modifying authorization policies or tenant models.
- Changing resource ownership or routing.
- Adding admin or support workflows.
- Adding queues, workers, exports, search, or caches.
- Changing webhook or provider integrations.
- Modifying WAFs, gateways, ingresses, or networks.
- Changing DB/RLS or privileged service credentials.
- Upgrading frameworks, runtimes, or auth libraries.
- Changing security headers, CORS, or CSRF.
- Updating scanner engines, rulesets, or test fixtures.
- Incidents, newly exploited vulnerabilities, or audit findings.

### 31.2. Targeted tests vs. full sweeps

- **Targeted:** runs change-relevant tests for fast feedback.
- **Full sweep:** runs per release or schedule for broad evaluation even without code edits.
- **Out-of-band:** urgent tests triggered by incidents or advisories per risk.
- **Post-deploy:** safe checks in the target environment.

Never use a targeted scan to claim full-app coverage. Equally, avoid active-scanning all of production on minor CSS updates when risk does not warrant it.

### 31.3. API schema drift

When updated OpenAPI specs add untested endpoints:

- Detect the diff.
- Identify owners, risks, and required authentication.
- Classify data sensitivity.
- Add positive and negative tests.
- Update scan scope.
- Document exclusions if temporarily untestable.
- Tie coverage status to release decisions.

## 32. Release promotion, production verification, and feedback loops

### 32.1. Pre-promotion checks

Confirm:

- What built and tested the artifact?
- Are reports complete and protected against tampering?
- Do open findings/overrides have owners?
- Are scanner logs clean of raw secrets?
- Did security tests use valid user/resource fixtures?
- What test-environment parity limitations apply?
- Which post-deploy runtime checks are mandatory?
- Do rollback/forward-fix plans account for known vulnerabilities?

### 32.2. Post-deployment safe checks

Safe actions include:

- Verifying image digests, commits, and config/policy versions.
- Running safe health and authentication checks.
- Exercising approved deny checks using test-only synthetic accounts.
- Confirming audit events emit per policy.
- Watching error, latency, and security telemetry.
- Confirming effective WAF/route/network state via authorized checks.
- Reconciling endpoint inventories and alert coverage.
- Confirming zero older vulnerable instances remain outside rollout bounds.

Never run active fuzzing or destructive probes in production merely to raise confidence.

### 32.3. When runtime diverges from staging

If production WAFs, caches, or IAM differ:

- Record explicit differences.
- Identify affected tests.
- Perform appropriate runtime verification.
- Raise residual risk/uncertainty where needed.
- Never blindly carry staging PASS across to production.

### 32.4. Feedback from incidents and bypasses

When an incident exposes a scanner blind spot:

1. Map the real threat path.
2. Audit coverage and rule/model assumptions.
3. Add safe, targeted regression tests.
4. Add missing roles, fixtures, and endpoints.
5. Harden error and timeout handling.
6. Reassess historical releases by artifact.
7. Refine triage and gate policies.
8. Measure improvement effectiveness.

Aim to **lower systemic recurrence**, not merely close incident tickets.

## 33. KPIs/KRIs for pipeline dynamic testing

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Required-job completion rate** | Mandatory jobs executed and completed | Completion does not equal secure |
| **Authenticated coverage** | Protected operations reached under valid roles | Login success does not prove data paths tested |
| **Risk-weighted API coverage** | Key security requirements tested | Depends on valid denominator |
| **Cross-tenant negative test coverage** | Multi-tenant boundaries tested | Test presence does not ensure valid fixtures/oracles |
| **Unreviewed new API operations** | New attack surface lacking tests | Specs may be incomplete |
| **Scanner partial/timeout rate** | Testing control reliability | Zero timeouts does not prove test quality |
| **New confirmed findings by priority** | Newly surfaced risks | Bounded by scan coverage |
| **False-positive/false-negative trends** | Rule and tool accuracy | Requires objective triage |
| **Time to triage** | Speed of finding evaluation | Needs clear clock definitions |
| **Time to verified remediation** | Speed of evidence-backed risk reduction | PR merge alone is insufficient |
| **Security regression escape rate** | Bugs discovered only post-release | Runtime detection has blind spots |
| **Exception age/expiry** | Open accepted risks | Exceptions are not fixes |
| **Flaky test rate** | Suite dependability | Never "fix" by disabling tests |
| **Evidence lineage coverage** | Tests tied to artifacts/deploys | Links alone do not prove test quality |
| **Production post-deploy verification** | Releases with live runtime checks | Safe probes only, never full prod DAST |
| **Test-data cleanup success** | Zero lingering fixtures/tokens | Cleanup can fail silently |
| **Security scan induced incidents** | Side effects or outages from scans | Requires tight scope and guardrails |

### 33.1. Interpreting sample metrics

Suppose a release defines 30 security requirements:

- 19 have dynamic tests that **truly ran and passed**.
- 4 have **`FAIL`**.
- 3 are **`BLOCKED`** by environment issues.
- 2 are **`NOT_RUN`**.
- 2 carry **time-bound approved exceptions**.

Measured by **executed-and-passed requirement coverage**, the rate is **19/30 = 63.3%**.

Never state "the system is 63.3% secure." Among the remaining 11 items, a single cross-tenant BOLA could represent severe risk.

### 33.2. Avoid perverse KPIs

- Downgrading risk tiers to dodge active scans.
- Dropping endpoints from allowlists to cut findings.
- Marking `NOT_RUN` as `PASS`.
- Accepting false positives without proof.
- Crafting fixtures so negative tests always return `404`.
- Suppressing logs to hide security alerts.
- Closing findings on merge without retests.
- Running anonymous-only scans to report "all green."
- Ignoring rule changes during scanner upgrades.

Assurance measures **real control effectiveness and risk reduction**, not green build counts.

## 34. Roles and RACI

| Role | Responsibility |
| --- | --- |
| **AppSec / Dynamic Testing owner** | Test strategy, DAST modes/rules, triage, gate policy |
| **Application / Engineering owner** | API/business invariants, fixtures, code fixes, tests |
| **QA / Security Testing** | Positive/negative tests, execution/retests, quality |
| **Platform / DevEx / CI owner** | Pipeline isolation, reliable jobs, artifact identity, evidence publishing |
| **SRE / Operations** | Test/staging envs, safe rollouts, runtime checks, monitoring |
| **Identity / IAM owner** | Test principals, roles, token lifecycles, auth policies |
| **Data / Privacy owner** | Test data classification, minimization, retention |
| **Risk owner** | Residual risks, exceptions, release approvals per authority |
| **Assurance / Auditor** | Evidence relevance, completeness, independent conclusions |
| **Incident Response** | Containment when scans hit active breaches or cause incidents |
| **Business / Product owner** | Critical flows, side-effect limits, availability needs |

Illustrative RACI:

| Activity | AppSec | App Owner | QA | CI/Platform | Risk Owner | Assurance |
| --- | --- | --- | --- | --- | --- | --- |
| Threat-to-test mapping | **A/R** | R | R | C | C | C |
| Safe scan scope/policy | **A/R** | C | R | R | I | C |
| Fixtures and test identities | C | **A/R** | R | C | I | C |
| Dynamic security test implementation | R | R | **A/R** | C | I | C |
| Scanner and CI reliability | C | C | R | **A/R** | I | C |
| Finding triage | **A** | R | R | C | C | C |
| Remediation and security regression | C | **A/R** | R | C | I | C |
| Release gate implementation | R | C | R | **A/R** | C | C |
| Residual-risk exception | C | C | C | I | **A/R** | I |
| Independent evidence review | C | C | C | C | I | **A/R** |

Adapt RACI to your organization. Never let one individual write tests, modify gates, approve exceptions, and close high-risk findings when policy mandates independent review.

## 35. Common mistakes

### 35.1. Bolting a scanner onto the end of a pipeline

**Wrong:** scanning post-deploy without test roles/data, logging a few missing headers, and declaring secure.

**Right:** threat-driven scope, preconditions, authenticated tests, coverage, and evidence.

### 35.2. Running unbounded active DAST on production

**Wrong:** cron job crawling every URL and HTTP method in prod.

**Right:** explicit authorization, controlled targets, sandboxes for active/destructive tests, rate/stop rules, and safe prod checks.

### 35.3. Running one admin account for all scans

**Wrong:** admin accesses everything, hiding broken object authorization.

**Right:** user A/B and role matrices paired with negative tests.

### 35.4. Trusting `404` regardless of preconditions

**Wrong:** Order B check returns `404`, yet Order B never existed.

**Right:** verify user B reads B before checking A is denied B.

### 35.5. Treating zero alerts as total security

**Wrong:** overlooking uncrawled routes, expired sessions, and business logic.

**Right:** validate coverage, test outcomes, and limitations.

### 35.6. Letting failed scanners pass gates

**Wrong:** tool times out with no report so findings count as `0`.

**Right:** `BLOCKED`/`INSUFFICIENT_EVIDENCE` with owners and follow-up.

### 35.7. Decoupling scans from image digests

**Wrong:** scanning image A, deploying image B.

**Right:** build identity → test deployment → report → promote exact artifact.

### 35.8. Exposing production tokens/secrets to untrusted PRs

**Wrong:** any PR script can harvest secrets.

**Right:** trust-tiered workflows, short-lived test creds, protected environments.

### 35.9. Skipping test data resets

**Wrong:** each scan stacks orders/callbacks, drifting state.

**Right:** per-run synthetic fixtures, sandboxes, cleanup, and idempotency.

### 35.10. Ignoring async APIs and workers

**Wrong:** `POST /export` returning `202` counts as PASS.

**Right:** inspect resulting files, recipients, tenant scope, and audits.

### 35.11. Ignoring business state

**Wrong:** refund API returning `200` suffices.

**Right:** verify ledger/payment side effects and duplicate handling.

### 35.12. Omitting rate and concurrency caps

**Wrong:** scanner triggers outages or floods EDR alerts.

**Right:** request budgets, traffic caps, monitoring, and safe stops.

### 35.13. Ignoring external providers

**Wrong:** tests invoke live payment/email providers.

**Right:** mocks/sandbox integrations, allowlisted destinations, cleanup.

### 35.14. Bulk suppressing findings

**Wrong:** ignoring all alerts under a path indefinitely.

**Right:** evidence, owners, narrow scope, expiries, re-review triggers.

### 35.15. Counting endpoints alone

**Wrong:** scanner sent `GET` to route, so authZ is covered.

**Right:** requirement–role–resource–expected outcome matrices.

### 35.16. Masking security violations behind flaky retries

**Wrong:** attempt 1 leaked tenant data (`200`), attempt 2 returned `404`, pipeline passes.

**Right:** preserve all attempts and investigate races/inconsistencies.

### 35.17. Exposing scan reports

**Wrong:** raw HARs and cookies uploaded to public CI artifacts.

**Right:** redaction, restricted evidence stores, retention, audits.

### 35.18. Ignoring scanner/rule upgrades

**Wrong:** blaming fresh code when new scanner rules surface old bugs.

**Right:** version rules, correlate deltas, rebaseline with review.

### 35.19. Treating DAST as a substitute for manual security review

**Wrong:** leaving complex business workflows unreviewed by humans.

**Right:** DAST + API regressions + threat models + code/architecture reviews.

### 35.20. Skipping fail-safe tests

**Wrong:** API fails open when policy service times out.

**Right:** controlled fault injection and policy-aligned assertions.

### 35.21. Extrapolating staging to production blindly

**Wrong:** gateway/WAF differ yet staging PASS covers everything.

**Right:** document parity limits and run safe runtime checks.

### 35.22. Bypassing release exception governance

**Wrong:** someone clicks "override" without rationale.

**Right:** risk owners, scoped approvals, expiries, tracking, and audits.

## 36. Checklist for integrating Dynamic Testing into pipelines

- [ ] Service/asset owners, threat models, and security requirements exist.
- [ ] DAST/IAST, API security tests, SAST, SCA, and pentests cleanly separated.
- [ ] Risk-based triggers cover PRs, releases, schedules, and incidents.
- [ ] APIs, operations, roles, tenants, and trust boundaries inventoried.
- [ ] Target allowlists, approved environment IDs, and stop conditions enforced.
- [ ] Passive vs. active scan modes explicitly defined rather than called "scan."
- [ ] Active scans confined to authorized, safe environments.
- [ ] Scanner egress/network access restricted to approved scope.
- [ ] Synthetic fixtures and sandbox providers provisioned.
- [ ] Data setup/teardown enforces ownership, idempotency, and isolation.
- [ ] Cross-tenant A/B users and role-based test identities configured.
- [ ] Auth tokens tightly scoped and excluded from raw logs/reports.
- [ ] Privileged secrets withheld from untrusted PRs.
- [ ] Preconditions asserted to block `401`/`404` false passes.
- [ ] Positive tests confirm legitimate workflows stay intact.
- [ ] Negative tests verify cross-user, cross-tenant, and privilege boundaries.
- [ ] Invalid, expired, and revoked session tests included where applicable.
- [ ] Business invariants (refunds, idempotency) explicitly tested.
- [ ] Cache, export, worker, and webhook paths tested appropriately.
- [ ] Failure modes and fail-safe behaviors tested in lab sandboxes.
- [ ] DAST crawling and authenticated coverage independently confirmed.
- [ ] API contracts/runtime inventories reconciled against scan scope.
- [ ] Tool versions, rulepacks, and scanner images pinned and governed.
- [ ] Runner privileges and artifact provenance reviewed.
- [ ] Build artifact digests verified prior to running tests.
- [ ] Scan runs enforce request, time, rate, and concurrency budgets.
- [ ] Execution statuses kept separate from finding statuses.
- [ ] `FAIL`/`BLOCKED`/`NOT_RUN`/`PARTIAL` never auto-convert to `PASS`.
- [ ] Empty reports checked for dropped sessions or wrong targets.
- [ ] Results normalized, deduplicated, and triaged in risk context.
- [ ] Findings carry owners, priorities, remediation plans, and retests.
- [ ] False positives/suppressions record evidence, scope, and review triggers.
- [ ] Release gates use versioned policies and independent exception controls.
- [ ] Reports/logs redacted and stored in protected evidence repositories.
- [ ] CI run IDs, test versions, and environment/config IDs preserved.
- [ ] Artifact digests traced from build and test through deployment.
- [ ] Production verification uses safe probes plus auditing/monitoring.
- [ ] Post-release monitoring and scheduled scans expand coverage.
- [ ] Re-run triggers handle API, IdP, tenant-model, and rule updates.
- [ ] Metrics measure true risk reduction rather than green build counts.
- [ ] Assurance conclusions state limitations, exclusions, and residual risk.

**Checklists alone never prove controls work**; ground conclusions in executed tests and sound evidence.

## 37. Practical exercises

### Exercise 1 — Building a pipeline test matrix

An Orders API includes login, `GET` order, refund, export, admin settings, and webhooks. Define:

1. Threat scenarios.
2. PR, release, and staging test jobs.
3. Passive vs. active DAST scope.
4. User A/B and tenant fixtures.
5. Hard release gates.
6. Evidence to retain.
7. Which jobs can safely parallelize.

### Exercise 2 — Catching a false PASS

A security test where user A fetches order B returns `404` and CI passes—later discovered order B was never seeded. Document:

- Root cause of the false PASS.
- Mandatory preconditions to assert.
- Positive control test for user B.
- Fixture setup and cleanup fixes.
- Safeguards preventing repeats across other tests.
- Process for reviewing prior builds marked PASS.

### Exercise 3 — Scanner job timeout

A DAST job times out at 70% of endpoints, reporting 0 High findings. Define:

- Execution status.
- Coverage assessment.
- Release decision.
- Owner and investigation steps.
- Retry or partial-scan strategy.
- Exception/deferral conditions.
- Evidence to archive.

### Exercise 4 — Untrusted PR

A pull request alters the scan target URL to an internal metadata endpoint while the CI job holds a privileged token. Analyze:

- Trust boundaries.
- Preventive CI, network, and identity controls.
- Pre-scan target validation.
- Supply-chain risks.
- Required logs and audits.
- Triage workflow if outbound traffic occurred.

Never probe out-of-scope live endpoints.

### Exercise 5 — Async export

`POST /exports` returns `202`, then a worker builds a ZIP and issues a link. Design tests for:

- Authorized actor A / tenant A.
- Forged tenant B event.
- Duplicate queue delivery.
- Link expiry and recipient scoping.
- Worker service privileges.
- Auditing.
- Run correlation IDs and cleanup.

### Exercise 6 — Artifact mismatch

Staging scans image digest X, while production runs digest Y under the same release tag. Explain:

- Why the assurance chain broke.
- How to verify provenance/digests of X and Y.
- Required retest, rebuild, or promotion actions.
- Release gates preventing recurrence.
- How to check runtime digests across all replicas.

### Exercise 7 — Reporting and KPIs

Given 24 security requirements:

- 14 `PASS` with evidence.
- 3 `FAIL`.
- 4 `BLOCKED`.
- 2 `NOT_RUN`.
- 1 approved `DEFERRED`.

Write a non-conflated status report, compute executed-and-passed coverage, prioritize by risk, and list reassessment triggers.

### Exercise 8 — SAST vs. DAST disagreement

SAST flags request data reaching a raw SQL sink; staging DAST reports zero injection. Analyze:

- Tool models and test coverage.
- Input/entry-point reachability.
- Whether the scanner had proper auth and parameters.
- Possible WAF or SQL binding mitigations.
- DB-layer and query code checks needed.
- Why DAST silence cannot close the finding.
- How to build a safe regression test.

### Exercise 9 — Emergency patch

An actively exploited API bug needs an emergency patch, yet full active DAST is slow and risks side effects. Design:

- Immediate containment.
- Targeted mandatory security tests.
- Minimal critical business smoke tests.
- Approved deferred tests.
- Safe rollout and monitoring.
- Runtime verification.
- Decision authority, evidence, and post-incident follow-up.

## 38. Self-check questions

1. What security goals does integrating dynamic testing into pipelines serve?
2. How does DAST differ from SAST and SCA?
3. Why struggle generic DAST scanners to verify SaaS BOLA autonomously?
4. Does passive scanning send zero requests?
5. What risks does active DAST pose to production?
6. Why is the scanner itself a supply-chain component needing controls?
7. Why must pipelines verify canonical target identity before scanning?
8. Why never read scan target URLs straight from untrusted PRs?
9. Which principal and resource contexts belong in a role test matrix?
10. Which flaws can a single-superadmin scan miss?
11. How must test user tokens be protected?
12. Why do widespread `401`/`302` responses not equal full coverage?
13. Which preconditions keep a `404` security test from yielding a false PASS?
14. How does BOLA differ from BFLA?
15. How do you test authorization after user privilege revocation?
16. Why does an API `202` not prove export worker authorization?
17. What outcomes beyond HTTP status must webhook replay tests assert?
18. When should duplicate events and idempotency be tested?
19. What should authorization policy service failure-mode tests verify?
20. When does active fuzzing fit scheduled jobs better than PR checks?
21. What does IAST contribute, and what does it fail to prove?
22. How must scanner timeouts differ from zero-finding outcomes?
23. What status belongs on an empty report caused by lost sessions?
24. Why does CI exit code `0` not prove a security gate PASSED?
25. How does scan completion differ from scan coverage?
26. How can endpoint-count coverage mislead?
27. Why build a role–resource–expected outcome matrix?
28. How do artifact digests anchor test trustworthiness?
29. If production gateways differ from staging, what conclusions apply?
30. Why build once and promote the exact artifact whenever feasible?
31. Which secrets risk leaking via HAR/DAST reports?
32. How do you prevent a compromised scanner job from accessing production credentials?
33. Why record scanner and rulepack versions in evidence?
34. Is a DAST finding proof of successful exploitation?
35. Why do false positives and false negatives occur?
36. When is a false-positive finding disposition valid?
37. How does scanner severity differ from organizational risk priority?
38. Which conditions should block a release even with zero High alerts?
39. At what maturity or risk stages is warn-only scanning reasonable?
40. What fields must a risk exception record?
41. Why must a cross-tenant leak on attempt 1 never be ignored if retry 2 passes?
42. What causes async security tests to flake?
43. How should test cleanup avoid wiping other jobs' data?
44. How can dynamic tests themselves cause outages?
45. What constitutes safe production post-deploy verification?
46. When must suites re-run even without source code changes?
47. How should teams triage a SAST-flagged path that DAST failed to reproduce?
48. How do custom security regression tests differ from scanner rules?
49. Why might a raw security scan artifact be insufficient assurance evidence?
50. How do design, implementation, and operating effectiveness differ?
51. What components make up a complete evidence chain?
52. What key limitations constrain a "pipeline green" statement?
53. If 60% of dynamic requirements pass, does that mean production is 60% secure?
54. Why do business logic defects demand custom-written test oracles?
55. What triggers invalidate prior test scopes?
56. Who holds authority to approve risk exceptions vs. verify remediations?
57. How should CI gates react if an untrusted PR edits policy files?
58. How do you distinguish environment test errors from real vulnerabilities?
59. During urgent containment, should teams wait for full active scans?
60. Write one security claim and three negative tests for a multi-tenant export API.

## 39. Summary

**Pipeline integration** in **Dynamic testing** transforms live-application security checks into **repeatable, scoped, safe, evidence-backed workflows** within CI/CD. Strong integration goes beyond "running a DAST tool" by combining **threat-driven API tests, authenticated role/tenant fixtures, scoped passive/active scanning, environment parity, non-destructive execution, security regressions, result completeness, risk-based release gates, and post-deployment verification**.

Keep firmly in mind:

- **A DAST finding is not exploit proof; zero findings do not prove zero vulnerabilities.**
- **Crawling an endpoint does not prove business authorization was tested.**
- **Failed, session-dropped, or partial scanner runs must never report PASS.**
- **Scanning the right app on the wrong artifact or config cannot validate production.**
- **Scanners hold privileges, networks, and secrets—making them an attack surface themselves.**
- **Mitigations and approved exceptions never equal fixed vulnerabilities.**
- **Tests require clear expected outcomes, preconditions, observed results, owners, and retests.**

In **SECURITY_SECURITY_ASSURANCE**, a pipeline's ultimate value lies in the **traceable chain from security objectives, threats/risks, and requirements → build/deployed identities → dynamic test runs → evidence and coverage → finding triage → remediation/retest → operating assurance**. Conclusions must explicitly state **scope, versions, environments, identities, tool/rule versions, exclusions, confidence, and residual risk**, updating whenever APIs, architectures, deployments, or threats evolve.
