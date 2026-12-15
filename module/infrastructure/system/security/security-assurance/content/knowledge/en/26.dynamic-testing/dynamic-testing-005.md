# Test environment: Designing safe, representative, and evidence-backed dynamic testing environments

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain what a **test environment** is in **dynamic security testing** and why it directly governs the trustworthiness of security assurance results.
2. Distinguish **development, ephemeral test, integration, staging, pre-production, production-like, and production** environments alongside controlled sandbox models.
3. Balance **production parity (fidelity)**, **isolation**, **repeatability**, and **operational safety**.
4. Identify assets, actors, networks, authentication/authorization, data, dependencies, runtime configurations, and trust boundaries within a test environment.
5. Design **test identities, roles, tenants, sessions, synthetic data, and secret management** along with negative cases that never expose real data.
6. Distinguish **mocks, stubs, service virtualization, and provider sandboxes** from verifying real interactions and live configurations.
7. Set boundaries for scope, permissions, resource consumption, external side effects, and rollback/cleanup across DAST, API security testing, fuzzing, and exploratory testing.
8. Assess how **configuration drift, feature flags, gateways/WAFs, TLS, service meshes, IAM, queues, and object storage** can skew test outcomes.
9. Design tests for tenant isolation, session/permission revocation, async jobs, webhooks, retries, failures/timeouts, and business state without impacting production.
10. Build a **risk–requirement–control–test–evidence matrix**, capture result provenance, and distinguish "tested in staging" from "verified in live production."
11. Apply these practices to a **Java/Spring Boot application on Kubernetes** with PostgreSQL, message broker, Identity Provider, object storage, and a third-party payment sandbox.
12. Establish checklists, metrics, readiness criteria, exit gates, and environment re-evaluation triggers when systems change.

This lesson sits in the **Dynamic testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module teaches **evidence-based evaluation** that a system meets security objectives—from risks, requirements, and controls to testing, audits, finding remediation, and continuous assurance across development and operations. A central question is therefore:

> **Do dynamic testing results accurately reflect the target application, configuration, identities, data flows, and trust boundaries under evaluation—without introducing unauthorized impact or unacceptable risk?**

## 2. What is a test environment?

A **test environment** is the controlled assembly of resources, software versions, configurations, data, identities, network connections, and operational conditions prepared to run and observe tests.

In dynamic security testing, the subject under evaluation is typically a **running application or service** receiving requests/events and producing responses, state transitions, or side effects. The test environment provides controlled conditions for observing those behaviors.

An environment is far more than a URL like `https://staging.example.invalid`. It encompasses:

- Source revisions, build artifact digests, and runtime/container/JDK versions.
- Ingress, API gateway, WAF, reverse proxies, certificates, and DNS.
- Authentication providers, token issuers, OAuth/OIDC clients, and session policies.
- Authorization policies, IAM bindings, roles, and tenant/resource ownership.
- Database schemas, fixtures, object storage, message brokers, and job consumers.
- External services or simulators: email, SMS, identity verification, payments, notifications.
- Test accounts, secrets, test certificates, and privilege boundaries.
- CPU/memory/network capacity, quotas, timeouts, retries, and concurrency caps.
- Configuration, feature flags, caches, schedulers, and background tasks.
- Scanners/test runners, approved scope, credentials, source addresses, and logging.
- Monitoring, evidence collection, retention, and reset mechanisms.

### 2.1. An environment must do more than simply "run tests"

A useful environment must enable verifying **security objectives** under clear preconditions. For example, testing *cross-tenant authorization* requires at least two independent tenants, cross-tenant resources, and valid tokens; an endpoint running without tenant B cannot verify that control.

Similarly, if an upload API carries SSRF risk, tests must traverse the real HTTP client and network policies. Mocking all outbound HTTP calls to return `200` checks response parsing **but never verifies egress restrictions**.

### 2.2. Do not equate a test environment with production

A production-like staging environment does not necessarily share identical exposure, load, IAM, feature flags, or data. Production also carries consent, authorization, live customer traffic, and operational availability obligations. Run disruptive tests in authorized isolated environments; never push risky active scans onto production merely because staging lacks parity.

## 3. Dynamic testing and the role of the test environment

**Dynamic testing** analyzes system behavior during execution. Forms include:

- DAST (Dynamic Application Security Testing) over HTTP/APIs.
- API security integration and negative tests.
- Authenticated and unauthenticated security testing.
- Session, access control, and business logic tests.
- Fuzzing parsers, APIs, protocols, or message consumers in approved scope.
- Controlled fault injection / chaos testing.
- Authorized penetration testing.
- Infrastructure and application runtime verification.
- Manual exploratory security testing.
- Budgeted performance / resource-abuse tests.

### 3.1. Comparison with static analysis

| Dimension | Static analysis / SAST | Dynamic testing |
| --- | --- | --- |
| Primary subject | Source code, bytecode, or static representation | Running system or component |
| Needs live runtime environment? | Does not need full running app, though build may be needed | Usually requires runtime and test dependencies |
| Observes real responses/side effects? | Not directly | Yes, within the tested environment |
| Strengths | Code patterns, data flows, early warnings | Runtime behavior, state, policy enforcement |
| Input sensitivity | Rules and code models | High: actors, data, requests, states |
| Limitations | Incomplete view of runtime/business/config | Path coverage, auth, state, fidelity, safety risk |
| Typical evidence | Findings per commit/rule | Requests/responses, resource state, build/config, telemetry |

Passing SAST and passing DAST still support only claims bounded by **their respective scopes and assumptions**, never concluding "the system is completely secure."

### 3.2. Same test case, different environments, different conclusions

A test case `POST /transfers/{id}/approve` may pass in staging because the user lacks an approver role there, whereas production IAM mappings grant broader permissions. That staging pass does not prove production is safe. Reconcile actors, policy versions, and effective permissions.

## 4. Properties of a trustworthy test environment

| Property | Assurance question | Impact if missing |
| --- | --- | --- |
| **Fidelity** | Does it sufficiently match security-relevant production behavior? | False confidence from config mismatch |
| **Isolation** | Does it protect production, real users, and parallel tests? | Data leaks, outages, real side effects |
| **Control** | Are versions, permissions, clocks, fixtures, and topology governed? | Ambiguous, hard-to-interpret results |
| **Repeatability** | Can conditions be rebuilt, re-run, and compared reliably? | Non-reproducible findings |
| **Observability** | Are decisions, enforcement, state changes, and failures visible? | Blind reliance on HTTP status codes |
| **Safety** | Are destructive tests, egress, and resource costs bounded? | Unintended operational impact |
| **Coverage** | Are paths, roles, tenants, states, and integrations covered? | Missed vulnerabilities |
| **Traceability** | Are tests linked to requirements, builds, configs, and evidence? | Unusable for formal assurance |
| **Freshness** | Does it reflect current source, infrastructure, and policy changes? | Stale evidence |
| **Governance** | Are owners, approvals, scope, retention, and exceptions clear? | Unclear accountability |

### 4.1. The core tension: fidelity versus safety

Achieving production fidelity may require reproducing service meshes, WAFs, IAM, TLS, and brokers. Yet copying production credentials or PII to "increase fidelity" introduces unacceptable risk.

Good design achieves **behavioral and control parity** without copying live data or secrets. For example:

- Identical OIDC claim structures and token validation policies, **distinct issuers, clients, and keys** isolating trust domains.
- Identical tenant/role/resource hierarchies, **synthetic principals and data**.
- Identical callback signature algorithms, **sandbox keys and endpoints**.
- Identical ingress/WAF rule classes, **separate hostnames and scanner allowlists**.
- Same immutable release container image where possible, **environment-specific configs and secrets**.

### 4.2. Security-relevant parity matters more than UI likeness

Polished UIs and realistic seed text do not guarantee parity. For assurance, prioritize parity on claim-relevant mechanisms: authentication and authorization, encryption, network paths, component versions, data states, retry/failure behavior, and eventing.

## 5. Classifying environments by testing objective

| Type | Objective | Strengths | Notable limitations |
| --- | --- | --- | --- |
| Developer local | Fast logic iteration and smoke checks | Early feedback | Personal config, low parity |
| Ephemeral PR/branch | Isolated testing per commit | Repeatability, clean teardown | Mocked/external deps differ from prod |
| Shared integration | Cross-component interaction testing | Covers multi-service flows | Data and state contention |
| Security sandbox | Safe active scans, fuzzing, fault injection | Accepts adversarial inputs | May lack prod HA topology |
| Staging/pre-production | End-to-end release candidate validation | Close to prod topology and policies | Differs in scale and live data |
| Dedicated performance lab | Budgeted load/stress/resource-abuse tests | Measures capacity and failure limits | Differs from prod tenants/traffic |
| Provider sandbox | Payment/email/SMS/webhook integration | Prevents external side effects | Vendor simulators differ from live providers |
| Production smoke/read-only | Verify approved live runtime attributes | Reflects deployed reality | Strict safety and scope constraints |

No single environment fits every test. Choose based on **risk, test objective, isolation, data needs, repeatability, and provider constraints**.

### 5.1. Do not overload staging with every test type

Crash-inducing fuzzers, heavy quota probes, or destructive file deletions can disrupt other teams on shared staging. Isolate them in a dedicated security sandbox or disposable workload with strict quotas, resets, and boundaries.

### 5.2. Production testing only with explicit authorization

Light, safe, or read-only checks may occasionally require production evidence; still obtain owner approval for scope, time windows, accounts, traffic budgets, contacts/stop conditions, and data safeguards. Never confuse "having a valid account" with "permission to pentest all of production."

## 6. Defining test environment scope

Before running any scanner or test suite, document **what is permitted and what is prohibited**.

### 6.1. Minimum scope record

- Business service and environment owner.
- Hostnames, API base URLs, ports, and protocols.
- Environments, namespaces, clusters, and regions in scope.
- Build/source revision and container/image digest.
- API operations, gRPC methods, GraphQL operations, async topics.
- Authorized identities, roles, and test tenant IDs.
- Data categories and fixture names; prohibited data types.
- Allowed test types: passive, active, authenticated, destructive, fuzz, load, fault injection.
- Approved target services and third-party sandboxes.
- Requests per second, concurrency, time windows, and stop conditions.
- Network source addresses and egress rules for test runners.
- Evidence handling, redaction, retention, and report recipients.
- Escalation contacts, incident procedures, and cleanup owners.

### 6.2. Being in scope does not authorize every action

A test account allowed to mutate sandbox records is not authorized to drop databases, flood services, or hit live third parties. Separate **testing scope authorization** from the **application authorization** being tested.

### 6.3. Scope changes require updated approval

If runners move to new networks, domains expand, WAF/rate-limit bypasses are requested, or new providers integrate, re-review risks and update approvals rather than silently editing configs.

## 7. Asset inventory, test surface, and trust boundaries

Inventory all relevant entry points:

- Web UIs, mobile backends, and public APIs.
- Internal APIs, admin/control planes, health/debug endpoints.
- OIDC login/callback/token endpoints and session refresh paths.
- GraphQL resolvers, gRPC services, WebSocket topics.
- File upload/download and export/report generation.
- Search, pagination, aggregation, and bulk operations.
- Broker consumers, scheduled jobs, DLQ/replays, and async workers.
- Webhooks/callbacks from payment, email, or SaaS providers.
- Object storage, databases, caches, and search indexes.
- WAF/CDN/gateways, ingress controllers, service meshes, and sidecars.
- CI/test runners, vaults/secret stores, and evidence/logging systems.

### 7.1. Illustrative boundary diagram

```mermaid
flowchart LR
    T["Authorized Test Runner"] --> GW["Test Ingress + WAF"]
    GW --> API["Spring Boot API"]
    API --> ID["Test Identity + Policy"]
    API --> DB[("Synthetic PostgreSQL")]
    API --> Q["Test Message Broker"]
    Q --> W["Test Payment / Export Worker"]
    W --> PROVIDER["Payment Provider Sandbox"]
    W --> OBJECT["Private Test Object Storage"]
    API --> LOG["Protected Logs / Traces"]
    W --> LOG
    T --> EVI["Evidence Store"]
    LOG --> EVI
    PROD["Production Trust Domain"] -. "No credentials/data side effects" .- T
```

The dashed line represents an **enforced isolation rule**, not a permitted data path. Control gateways, internal addresses, broker topics, object buckets, and identity accounts to block out-of-scope paths.

### 7.2. Test paths extend beyond HTTP endpoints

When testing export authorization, an HTTP request enqueues a job, a worker reads the DB, and writes an object. Tests must inspect **enqueued jobs, stored objects, download tickets, and audits**. Checking HTTP `403` alone can miss side effects created before denial.

## 8. Threat model for the test environment itself

The test environment is itself a security asset, not merely a stage for finding product bugs.

| Scenario | Impact | Control to verify |
| --- | --- | --- |
| Compromised scanner | Exposure of env data/secrets | Runner isolation, least privilege |
| Test secret accepted in production | Trust boundary breach | Separate issuers/accounts/keys and policies |
| DB snapshot contains real PII | Customer data exposure | Synthetic/minimized data, redaction, access control |
| Fuzzer DoSes shared staging | Disrupts parallel teams | Dedicated sandboxes, quotas, stop conditions |
| Test webhook hits live provider | Real payment/email/SMS effects | Sandbox creds/endpoints, egress blocks |
| Wrong cross-tenant fixture | False pass/fail on BOLA tests | Trusted resource ownership assertions |
| Shared object bucket | Data crossover between runs | Environment-specific storage IAM/namespaces |
| Test jobs log PII/audits | Secondary disclosure | Privacy-safe evidence handling |
| Mutable image tag or config drift | Tested build differs from release | Digest/manifest traceability |
| Overly broad WAF bypass | Results diverge from production | Per-scope bypasses + separate parity checks |
| Reused privileged test account | Privilege creep / false assurance | Role matrices, expiry, rotation |
| Incomplete resets | Tests depend on leftover state | Idempotent seed/cleanup and isolation |
| CI pipeline logs tokens | Credential exposure | Secret masking + no-secret logging |
| Runner egress into internal networks | SSRF / lateral movement | Network egress and policy verification |

### 8.1. Distinguishing two core risk groups

**Risk A:** environment diverges from production → test outcomes fail to reflect real security behavior.

**Risk B:** environment holds excessive privileges or live data → testing causes a security incident or unauthorized side effects.

Sound design balances both. Never sacrifice Group B safety for fidelity, and never ignore Group A parity merely because a sandbox is isolated.

## 9. Network segmentation and egress isolation

### 9.1. Network controls to verify

- Test environments cannot route arbitrarily into production VPCs/namespaces/accounts.
- Outbound connections are restricted to approved test dependencies.
- Test runners can reach only in-scope endpoints.
- Cloud metadata, private, and link-local ranges are protected during SSRF testing.
- Ingress/WAF policies are documented with explicit parity assessments.
- DNS resolvers, proxies, and redirects align with test objectives.
- TLS is enforced across appropriate hops; certificate trust is not disabled arbitrarily.
- Internal services still authenticate and authorize workloads rather than trusting the network alone.

### 9.2. Purpose-built egress allowlists

A DAST scan may need access to target APIs or provider sandboxes, never arbitrary Internet hosts. Egress allowlists limit blast radius; also account for proxies, DNS, redirects, and abuse of permitted routes.

### 9.3. Testing SSRF safely

An environment that **blocks all outbound networking**, while production permits internal service calls, can yield misleading "not exploitable" results. Conversely, opening production routes for testing is dangerous. Solve this by **simulating sensitive targets with sandbox canaries/simulators** enforcing identical policy decision points, paired with separate verification of production egress rules.

### 9.4. WAF/CDN parity

DAST sitting behind a proxy with WAF disabled tests backend code without testing the WAF. DAST hitting a strict WAF may only observe WAF `403` blocks without confirming backend fixes. Run **two distinct test paths** where needed: through production-like ingress for perimeter checks, and directly in an isolated sandbox for application verification, scoping claims accurately for each.

## 10. Authentication and test identities

Accurate dynamic testing requires knowing exactly which actor holds which permissions.

### 10.1. Identity matrix

| Actor | Scope and purpose | Sample scenario |
| --- | --- | --- |
| Anonymous | No credentials | Public vs. protected routes |
| User A | Tenant A, read privilege | Read own reports |
| User B | Tenant B, same role as A | Cross-tenant access denied |
| Exporter A | Tenant A, export privilege | Export allowed fields |
| Viewer-only A | Read-only privilege | Export/approve denied |
| Maker A | Creates transactions | Self-approval denied |
| Approver A | Approves others' transactions | SoD and state checks |
| Expired/revoked user | Expired session/token or revoked role | Revocation & auth-time enforcement |
| Service/workload | Authenticated machine client | Machine-to-machine scopes |
| Admin test account | Scoped administrative rights | IAM changes, JIT/approvals |
| Partner sandbox | Provider test identity | Webhook signatures and replay |

### 10.2. Separating authentication and authorization in test setups

Proving BOLA requires:

- A valid token for User B.
- A real, existing resource belonging to Tenant A.
- User B holding sufficient function-level role to reach the **object authorization check**.
- Verified denial, zero disclosure, and zero side effects.

Using a wrong-audience token or non-existent resource yields `401`/`404` without exercising resource authorization.

### 10.3. Tokens, sessions, and MFA

Test environments must support meaningful states:

- Valid, expired, revoked, wrong-audience/issuer, and tampered tokens (in sandbox).
- MFA and step-up authentication requirements.
- Refresh token rotation and replay protections.
- Authenticated cookies with CSRF/cross-origin policies.
- Service identities/mTLS and delegated scopes.
- Policy/cache TTLs, entitlement updates, and revocation propagation.

Never bypass MFA by disabling the entire security filter chain just to "let the scanner log in"; if a test-only auth mode is used, document differences, scope, risks, and compensating production checks.

### 10.4. Principles for test credentials

- Use accounts/identities strictly within the test trust domain.
- Enforce tight scopes and lifetimes; never grant production deploy or admin rights.
- Store credentials in a test secret manager, never hardcoded in repos, logs, or reports.
- Automate or runbook rotation, revocation, and cleanup.
- Confine scanner login/session scripts to approved scope.
- Never reuse one shared admin account for negative security tests.
- Audit who provisioned, who used, expirations, and outcomes.

## 11. Test data: synthetic, masked, and privacy-by-design

Test environments need **data realistic enough structurally and semantically to test security invariants**, without requiring real personal data.

### 11.1. Data strategies

| Approach | Value | Limitations |
| --- | --- | --- |
| Synthetic data | Zero real customer records; easily regenerated | May miss real-world edge cases |
| Deterministic fixtures | Reproducible with crisp assertions | Requires state management |
| Masked/pseudonymized snapshots | Preserves distributions and relationships | Re-identification risks; subject to policy |
| Generated adversarial cases | Exercises tenant/role/state/format boundaries | Coverage limited by generator model |
| Provider sandbox fixtures | Tests payment/callback lifecycles | May differ from live provider behavior |
| Anonymized aggregate data | Useful for load/distribution if truly anonymous | Lacks row-level fidelity |

### 11.2. Do not confuse pseudonymization with anonymization

Replacing names/emails with fake strings may leave enough linked attributes or mapping keys to allow re-identification. Whenever production-derived data enters testing, review legal basis, purpose, data minimization, masking rigor, access controls, retention, and deletion. **Prefer synthetic fixtures** for security tests covering cross-tenancy, injection, and access control.

### 11.3. Valuable security fixture set

Provision at minimum:

- Two tenants A and B with distinct users holding parallel roles.
- Matching resource types across both tenants with hard-to-guess IDs known to the harness.
- View, export, approve, and admin roles alongside owner/creator/assignee links.
- Data spanning public, internal, confidential, and synthetic PII-like classes.
- Valid, expired, and revoked sessions/tokens signed by test-only keys.
- Transfers across `DRAFT`, `PENDING`, `APPROVED`, `CANCELLED`, and `COMPLETED` states.
- Export jobs across `QUEUED`, `PROCESSING`, `READY`, `FAILED`, and `EXPIRED` states.
- Metadata for re-authorization and worker replay scenarios.
- Synthetic sensitive canary endpoints inside the sandbox for egress testing.

### 11.4. Test data integrity checks

If a seed script accidentally assigns Report A to Tenant B, BOLA tests yield false outcomes. Before running tests, harnesses should assert **resource existence, owner/tenant/state, and actor permissions** against a trusted server source.

## 12. Segregating secrets, keys, and trust domains

A trustworthy environment never copies production secrets directly.

- Dedicated test OIDC client secrets, signing keys, JWT issuers, and audiences.
- Dedicated test DB passwords, broker credentials, cloud IAM, and KMS aliases.
- Valid test certificates and trust stores without production private keys.
- Sandbox-only credentials for SMTP, SMS, and payment providers.
- CI runners granted only job-needed secrets for bounded durations.
- Never dump env vars, connection strings, keys, or tokens into test reports.
- Block or mock live provider side effects **via network/IAM policies**, not easily toggled flags alone.
- Enforce rotation, revocation, and incident response for test credentials.

### 12.1. Still test cryptographic and key lifecycles

When testing key rotation, mTLS, or JWT signature verification, test keys must exercise **lifecycle structures and failure modes** (invalid, expired, revoked, wrong audience/key) without exposing real secrets.

### 12.2. Avoid sharing production cloud accounts where safer options exist

Separate accounts/projects/subscriptions establish crisp IAM and network barriers. When sharing an organization or infrastructure layer, prove resource-level boundaries, egress limits, and absence of role-assumption or routing paths into production.

## 13. Configuration parity and configuration drift

A staging test result is valid only for the exact configuration active during the test.

### 13.1. Security-relevant configurations

- Spring Security filter chains, endpoint matchers, CORS/CSRF.
- OAuth issuers/audiences, token validation, MFA/step-up policies.
- Authorization rule versions, PEP/PDP engines, attribute sources.
- API gateways/WAFs, rate limits, routing rules.
- TLS termination, mTLS, certificates, trusted proxy headers.
- Database isolation/RLS, connection pools, service credentials.
- Cache scoping/TTLs and permission revocation behavior.
- Storage bucket policies, signed URLs, encryption settings.
- Broker ACLs, topic subscriptions, async worker identities.
- Feature flags, debug modes, error verbosity, test-only endpoints.
- Logging/audit redaction, retention, alerting rules.
- Network policies, outbound proxies, DNS behavior.
- Retries, timeouts, circuit breakers, idempotency rules.

### 13.2. Configuration parity is not blind copy-paste

Many values must differ: URLs, account IDs, keys, synthetic tenants, and cloud resource IDs. Compare **security invariants** instead:

- Is resource-level authorization required?
- Are wrong-audience tokens rejected?
- Are callback signatures verified?
- Are exports/downloads bound to actor, tenant, and expiry?
- Do policy timeouts fail closed/safe?
- Do logs avoid leaking credentials?

### 13.3. Drift classification

| Drift type | Example | Consequence |
| --- | --- | --- |
| **Required difference** | Sandbox provider URL, test secrets | Acceptable when documented |
| **Intentional mitigation** | Blocking external egress in sandbox | Some SSRF tests do not reflect prod networking |
| **Unintended deviation** | Staging disabled authZ checks | Test results lose validity |
| **Version drift** | Staging runs a different artifact/JDK than prod | Evidence unbound from target |
| **Undocumented drift** | One region enabled a different feature flag | False coverage |
| **Temporary override** | Scanner bypasses WAF/rate limits | Must revoke and test parity separately |

### 13.4. Diffs and runtime verification

IaC manifests, Helm values, and config repos reflect **desired state**, not guaranteed active runtime state. Reconcile active configs, policy versions, loaded feature flags, and live deployment readbacks.

## 14. Artifact identity, dependencies, and runtime versions

Parity also depends on exact software artifacts and runtime components:

- Source commit, branch/ref, and reviewer approvals.
- CI build run, container image digest, application version.
- JDK runtime distribution and build.
- Dependency BOM/lockfiles and resolved runtime graphs.
- Base image OS packages and TLS/native libraries.
- Database server/schema versions and JDBC drivers.
- Broker/worker versions, sidecars, and service mesh proxies.
- Scanner version, ruleset, and test suite revision.
- Gateway/WAF/runtime policies.

### 14.1. Testing source is not testing the deployed artifact

A test run on commit SHA B while production runs an image built from commit A does not prove B fixed production. Bind test reports to the **tested artifact digest**; releases must verify active digests across scope.

### 14.2. Same image across staging/prod, environment-specific configs

Promoting a single immutable artifact across environments with externalized configs/secrets strongly aids code parity. Still, never assume security configs match automatically; verify configuration parity explicitly.

### 14.3. Avoid mutable tags

Tags like `image:latest` or branch names can shift between testing and deployment. Use immutable digests and verify artifact stores and promotion controls.

## 15. Real dependencies, mocks, stubs, and service virtualization

Test environments do not always need every real external provider, yet teams must know **when mocks suffice and when real integrations are mandatory**.

| Dependency type | Strengths | Assurance risks |
| --- | --- | --- |
| In-memory fake | Fast, deterministic | Omits real DB, policy, and network constraints |
| Mock/stub | Controls responses and fault injection | Proves nothing about auth, TLS, or real protocols |
| Service virtualization | Simulates rich states and errors | Contracts and signatures may diverge from provider |
| Testcontainers/ephemeral DB | Realistic DB runtime | Host Docker privileges and version gaps |
| Shared integration service | Closer to end-to-end | State contention and data crossover |
| Provider sandbox | Exercises vendor protocols and callbacks | Not identical to production provider |
| Production-like managed service | High service-level parity | Cost and IAM/data boundary challenges |
| Read-only production checks | Grounded in live runtime state | Unsuitable for active or destructive tests |

### 15.1. Where mocks help

- Unit-level validation and business state transitions.
- Simulating provider timeouts, duplicates, and out-of-order callbacks.
- Injecting faults difficult to trigger in vendor sandboxes.
- Load testing without real transaction costs.
- Negative tests needing predictable objects.

### 15.2. Where mocks create blind spots

- Verifying TLS/mTLS, certificates, and signature validation.
- Cloud IAM, storage policies, and service-to-service authorization.
- Database concurrency, isolation levels, and row-level security.
- Real provider API behaviors, retries, and request signing.
- Broker ACLs, message ordering, queue retries, and DLQs.
- Egress/proxy routing and SSRF defenses.

For such claims, **test at the real boundary or a verified equivalent environment** rather than trusting an always-allow stub.

### 15.3. Document every simulated component

Test plans should track `component → real/sandbox/mock → equivalence assumptions → missing evidence`. If a fake policy engine always returns `ALLOW`, tests prove nothing about permission enforcement.

## 16. Database state, fixtures, and reset capability

Application security routinely depends on **pre- and post-request state**. Seeding and cleanup are therefore vital to test oracle correctness.

### 16.1. Useful states to seed

- Tenant A/B resources and parallel-role users.
- Active, disabled, revoked, and expired accounts.
- Transfers in `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `CANCELLED`, and `COMPLETED`.
- Reports with mixed public/confidential fields, assignments, and owners.
- Export jobs in `QUEUED`, `PROCESSING`, `READY`, `FAILED`, and `EXPIRED`.
- Active, revoked, and replayed refresh tokens.
- Rate-limit counters, idempotency keys, and duplicate callback records.
- Files uploading, quarantined, or released.
- Permissions modified while async jobs remain pending.

### 16.2. Deterministic fixtures

Options include per-run schemas, isolated tenant namespaces, transactional setup/teardown, database snapshot/restore, versioned seed scripts, or disposable databases. Harnesses should verify **resources truly exist with exact owner/tenant/state** before asserting security outcomes.

### 16.3. Cleanup extends beyond database rollbacks

HTTP calls can enqueue jobs, write objects, fire webhooks, populate caches, or call providers. Rolling back a DB transaction leaves those side effects intact. Cleanup scope must cover queues, object storage, temporary accounts, credentials, DNS/ingress, and provider sandboxes.

### 16.4. Preventing data contention in shared staging

Two scanners sharing one user or report corrupt each other's state. Isolate runs via per-run fixtures, namespaces, and correlation IDs; schedule or isolate stateful tests explicitly.

### 16.5. Guard destructive cleanup scripts

Reset scripts must never execute against production. Do not rely solely on a mutable environment variable; enforce IAM/network boundaries, allowlisted resource identifiers, runtime checks, and approvals. Running a wipe script in the wrong environment can be worse than the vulnerability being tested.

## 17. Async jobs and side-effect verification

An HTTP response is frequently just the first step in a multi-service workflow.

```mermaid
sequenceDiagram
    participant T as Test Runner
    participant A as Spring Boot API
    participant P as Policy Engine
    participant Q as Test Broker
    participant W as Export Worker
    participant S as Test Storage
    T->>A: POST export(reportId)
    A->>P: subject, action, resource
    P-->>A: permit / deny
    alt Deny
        A-->>T: denied response
        T->>Q: assert no job
        T->>S: assert no object
    else Permit
        A->>Q: authorized job command
        A-->>T: 202 + jobId
        Q->>W: deliver job
        W->>P: reauthorize if policy requires
        W->>S: create allowed artifact
        T->>A: status/download requests
    end
```

### 17.1. No-side-effect assertions

For denied requests, confirm zero unauthorized DB writes, broker jobs, storage objects, provider calls, emails/SMS, or background tasks. Asserting `403` alone misses flaws where a job is enqueued **before** denial.

### 17.2. Eventual consistency

Jobs may finish seconds later; use bounded observation windows/polling matching architecture SLAs. "No object found immediately" does not prove none was created moments later. If test timeouts bound coverage, record the limitation.

### 17.3. Replay and retries

Use sandbox brokers/providers and fake records to test duplicates, out-of-order callbacks, worker crashes, and permission revocations. Never let staging call production payment endpoints merely because message schemas match.

## 18. Observability: seeing decisions and enforcement

Telemetry explains **why a test passed or failed**, especially across distributed side effects.

| Telemetry type | Examples | Caution |
| --- | --- | --- |
| Trace/correlation | Request / test-run IDs | Prevent clients from spoofing arbitrary log entries |
| Authentication | Opaque subject refs, token validation status | Never log raw tokens |
| Authorization | Subject/action/resource/policy version/decision | Decision alone does not prove enforcement |
| Database | Mutation outcomes, row counts, tenant refs | Never log raw PII |
| Broker | Jobs created, consumed, retried | Correlate with API decisions |
| Storage | Objects created/deleted, download tickets | Check resource scope and expiry |
| Provider | Sandbox call/callback statuses | Confirm zero live transactions |
| Runtime | Build/image digests, config versions, feature flags | Verify exact target under test |
| Resource health | Latency, error rates, CPU/memory/quotas | Abort on stop-condition breach |
| Audit | Event integrity, timestamps, collectors | Restrict access to reports |

### 18.1. Decision does not equal enforcement

A PDP may return `DENY` while a worker already executed the action; reconcile policy decisions against actual database, queue, storage, and sandbox provider state.

### 18.2. Evidence must not become a data leak

Never store access tokens, signing keys, full HTTP bodies containing PII, or customer records inside scanner artifacts. Use synthetic/opaque identifiers, redaction, restricted storage, retention limits, and integrity controls.

## 19. DAST scanners and test runners: tool risks

DAST actively sends requests that can generate records, spike load, lock accounts, or trigger integrations. Before scanning, define:

- Trusted tool/version/image digest and provenance.
- Scope: hosts, operations, ports, redirects, crawl/robots bounds, auth.
- Passive vs. active rules, payload classes, and permitted methods.
- Request, concurrency, rate, and cost budgets.
- Test accounts, tokens, roles/tenants, and expiries.
- External sandbox targets and outbound egress rules.
- Destructive operations prohibited or requiring special approval.
- Destination stores for logs, findings, and artifacts.
- Contacts, stop conditions, and rollback/cleanup plans.
- Accountability for accepting scan-related operational risk.

### 19.1. Passive and active never mean "zero risk"

Passive analysis creates lower load yet can still record sensitive traffic payloads. Active scans can mutate state, trigger emails, spawn jobs, fire alerts, or exhaust resources. Judge safety by **actual API semantics**, not UI labels in the scanner.

### 19.2. Least privilege for runners

Runners hold session tokens and internal network reachability; enforce runner isolation, minimal permissions, short-lived credentials, secret-free logs, and blocked production egress. Scanner plugins and configs are supply-chain inputs requiring governance.

### 19.3. Incomplete scans differ from zero findings

A scanner that loses its session, times out, gets blocked by a WAF, hits the wrong host, or lacks an API inventory can report "0 findings." Conclusions must record **status, coverage, and limitations**, never auto-converting to PASS.

## 20. Authenticated scanning and session verification

### 20.1. Common causes of broken scans

- Login requiring CSRF tokens, nonces, state, or PKCE.
- Mid-scan session expiration.
- MFA/step-up prompts on sensitive actions.
- Refresh token rotation/revocation mismatches.
- Cookie domain, `SameSite`, or `Secure` mismatches.
- Environment differences in JWT audience/issuer or mTLS.
- Rate limiting or automated account lockouts.
- Missing roles yielding uniform `401`/`403`.
- Gateways returning HTML login pages when JSON is expected.

### 20.2. Authentication health checks

Before and throughout scanning, query an **approved protected canary endpoint**. Whenever `302`/login HTML/`401` spikes, mark authenticated coverage failed or partial rather than counting subsequent requests as authenticated.

### 20.3. Separate multi-actor tests

A scanner with an admin token cannot verify horizontal authorization. Provision users A/B with identical roles in separate tenants, viewer/exporter/approver roles, revoked sessions, and workload principals. BOLA tests must use **valid tokens against real out-of-tenant fixtures**.

### 20.4. Never weaken security to make scanning easier

A staging profile enabling `permitAll` or disabling MFA/authZ lets spiders crawl further, yet invalidates control verification. If test-only auth modes exist, report the divergence, scope, risks, and compensating production-equivalent suites.

## 21. Classifying active testing by impact level

| Test type | Controls required | Appropriate environment |
| --- | --- | --- |
| Read-only header/TLS checks | Source hosts, rate, data logging | Approved staging; conditional prod checks |
| Resource authorization negatives | Identities/tenants/data fixtures | Dedicated staging/sandbox |
| Input bounds and parsing | Payload sizes, timeouts | Isolated test service |
| Stateful transfer/export | Resets and zero live providers | Per-run sandbox |
| Crash-inducing fuzzing | CPU, memory, network isolation | Disposable sandbox |
| GraphQL complexity/DoS | Query budgets, concurrency | Dedicated capacity lab |
| Broker/PDP outage | Fault scope and recovery | Isolated multi-service env |
| Data deletion/restore | Backups, owner, cleanup | Disposable environment |
| Webhooks/payments | Signed sandbox credentials | Provider sandbox or virtualized provider |
| Production smoke | Non-destructive, owner-approved | Production with explicit scope and stop rules |

### 21.1. Budgets and kill switches

Define request rates, concurrency, maximum spawned jobs, storage/provider cost caps, and halt criteria on error/latency spikes or out-of-scope traffic. Stopping the scanner **does not cancel queued async jobs**; inspect queues, storage, and credentials post-halt.

### 21.2. Avoid live exploits when safe verification exists

For DoS, RCE, or destructive inputs, rely on isolated synthetic targets and safe security assertions. Production verification can rely on live configuration readbacks, pinned versions, and approved low-impact checks with clear scope limits.

## 22. Testing across different protocols

### 22.1. REST

Check methods, resources, schemas, status/errors, sessions/cookies, object authorization, input/output fields, idempotency, bulk operations, and no-side-effect guarantees.

### 22.2. GraphQL

Focus on nested resolver/field-level authorization, query depth/complexity/aliases, mutations, introspection policies, and subscriptions. Testing root `health` does not verify `customer.email` resolver authorization.

### 22.3. gRPC

Test mTLS peer identities, metadata validation, per-method/resource policies, stream lifetimes, and backpressure. An authenticated channel does not automatically grant access to every RPC.

### 22.4. WebSocket / SSE

Test topic/tenant subscribe/publish rules, event filtering, token expiry/revocation over long-lived connections, buffer caps, and reconnection behavior.

### 22.5. Webhooks

Use provider sandbox keys/identities to test signatures, timestamps, delivery IDs, replay windows, state matching, retries, and ordering; **never point callback URLs at production**.

## 23. Ephemeral test environments in CI/CD

Short-lived per-PR/commit environments improve state resets and isolation compared to shared staging, yet **do not automatically guarantee production parity**.

```mermaid
flowchart TD
    A["Approved test trigger"] --> B["Provision isolated environment"]
    B --> C["Deploy pinned artifacts + policy"]
    C --> D["Create synthetic tenant/role/resource fixtures"]
    D --> E["Verify readiness and isolation"]
    E --> F["Execute bounded security tests"]
    F --> G["Collect redacted results + runtime evidence"]
    G --> H["Revoke identities and clean resources"]
    H --> I["Verify cleanup and unresolved resources"]
    I --> J["Triage / gate / report"]
```

### 23.1. CI trust boundaries

Untrusted PR code must never receive production secrets, cloud admin permissions, or signing/deploy keys. Provisioners and runners need distinct identities; artifacts and logs need provenance; PRs must not be able to alter policy gates. Running DAST never justifies exposing the host Docker socket to build scripts.

### 23.2. Cleanup even when jobs fail

Teardown must revoke test accounts/tokens and delete in-scope namespaces, DBs/schemas, queues, object prefixes, and DNS/ingress entries, reporting any lingering resources. TTLs serve as a backup, not a substitute for verified cleanup.

### 23.3. Acknowledging documented differences

An ephemeral PR environment may run a single replica with mocked providers; it suits authZ and state checks but proves nothing about HA, live provider signatures, or full production WAF rules. Scope claims accordingly.

## 24. Shared staging: preventing cross-test interference

Shared staging routinely suffers contention:

- Two teams modify the same report/tenant simultaneously.
- Scan A trips rate limits, failing Scan B.
- Mid-scan deployments create mixed build versions.
- Fault injection disrupts concurrent test suites.
- Shared accounts get logged out or have passwords changed.
- Provider sandbox quotas get exhausted.
- One team's cleanup deletes another team's fixtures.

Mitigate using per-run namespaces/accounts/fixtures, scheduling, rate quotas, version freezes or traceable deployment windows, correlation IDs, and scoped cleanup. Keep destructive and fault tests out of shared staging.

If images or policies change mid-scan, tag the run **mixed target/version** and re-run rather than binding the report to a single artifact.

## 25. Java/Spring Boot: illustrative test profile configuration

Assume a multi-tenant application using Spring Boot, PostgreSQL, OIDC, a broker, and a payment provider sandbox.

```yaml
# application-security-test.yml
# Educational example: custom security/testing keys are not Spring defaults.
spring:
  datasource:
    url: "<TEST_DB_URL>"
    username: "<TEST_DB_USER>"
    password: "<TEST_DB_PASSWORD>"
  jpa:
    hibernate:
      ddl-auto: validate

security:
  environment-id: "security-test"
  require-object-authorization: true
  expected-issuer: "<TEST_OIDC_ISSUER>"
  expected-audience: "<TEST_API_AUDIENCE>"
  allow-auth-bypass: false

integrations:
  payment:
    base-url: "<TEST_PAYMENT_SANDBOX_URL>"
    credential-ref: "<TEST_PAYMENT_KEY_REFERENCE>"
  broker:
    namespace: "<TEST_BROKER_NAMESPACE>"
  storage:
    bucket: "<TEST_PRIVATE_EXPORT_BUCKET>"

testing:
  synthetic-data-only: true
  max-export-jobs-per-run: 5
  allow-production-egress: false
```

### 25.1. Sample YAML does not enforce protections by itself

Keys such as `security.require-object-authorization` and `testing.allow-production-egress` are **illustrative application properties**, not built-in controls in Spring Security, CNIs, or cloud IAM. Enforce them through actual code/policy handlers and **real network/IAM restrictions**—never trust property names alone as proof of safety.

### 25.2. Bootstrap safety guards and their limits

Applications can fail startup in `security-test` if configured provider URLs fall outside an approved sandbox allowlist or lack test issuers/audiences. Guards must use canonical URL parsing/allowlists—**never naive substring matching**—and remain backed by network egress blocks, isolated IAM/accounts, and configuration evidence. Similarly, never rely on caller-supplied `spring.profiles.active` as the sole barrier.

### 25.3. Testcontainers and CI trust

Testcontainers spin up realistic DB/broker versions, yet untrusted PR tests must not receive host Docker sockets for convenience. Use per-job isolated VMs, hardened daemons, or managed ephemeral environments aligned with the threat model.

## 26. Kubernetes: policies and runtime evidence

Sample manifests express intended isolation; **they are not sufficient for a full production deployment**.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-test-transfer
  labels:
    environment: security-test
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: security-test-transfer
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: test-budget
  namespace: security-test-transfer
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "20"
```

### 26.1. Additional controls needed

- Ensure the CNI supports and enforces NetworkPolicy; default-deny blocks DNS/IdP/provider sandboxes unless explicitly allowlisted.
- A namespace alone is not a host-level security boundary.
- Harden Kubernetes RBAC, Pod Security, dedicated service accounts, and node/IAM isolation.
- Govern ingress/TLS/gateways, runtime image digests, secrets, and storage policies.
- Restrict broker/DB/provider sandbox permissions and cost quotas.
- Run negative network/IAM probes **from inside live pods**, rather than just reading Git manifests.
- Verify cleanup across namespaces, PVCs, objects, and external resources.

### 26.2. Do not conflate evidence types

A `NetworkPolicy` in Git proves **design intent**, not live CNI enforcement. A read-only `kubectl get` confirms deployed objects, whereas live deny probes and flow evidence verify actual network boundary enforcement.

## 27. Gherkin: testable environment readiness requirements

```gherkin
Feature: Security test environment readiness

  Scenario: Two independent tenant fixtures exist
    Given Alice is authenticated in tenant A
    And Bob is authenticated in tenant B
    And report R1 exists and belongs to tenant A
    When the harness checks trusted ownership and role preconditions
    Then the subjects and resource match the approved fixture model
    And no real production customer data is used

  Scenario: Cross-tenant denial is observable
    Given Bob holds a valid token with REPORT_VIEW
    And report R1 belongs to tenant A
    When Bob requests report R1
    Then authorization denies access
    And no protected fields or metadata are disclosed
    And no export job or download ticket is created

  Scenario: Production provider is unreachable from test
    Given the payment identity belongs to the test trust domain
    And the approved provider sandbox is available
    When the harness verifies the approved production-denied route
    Then network and IAM controls prevent production side effects
    And no real payment or notification is created

  Scenario: Failed test still cleans up
    Given a run created temporary users, files and jobs
    When the test runner terminates unexpectedly
    Then cleanup revokes its credentials
    And only resources owned by the run are removed
    And any remaining resources are reported for remediation
```

Gherkin is a **specification**, not test execution evidence. Step definitions must actually inspect identities, resources, service states, network policies, and no-side-effect outcomes.

## 28. Verifiable test environment requirements

Define requirements for **testing preconditions** alongside application security requirements. When environment preconditions fail, test cases lack valid basis for conclusions.

| Requirement ID | Requirement | Verification method |
| --- | --- | --- |
| TENV-001 | Environment must have an approved owner, scope, expiry, and purpose | Intake/approval record |
| TENV-002 | All targets and scanner source addresses must sit in approved allowlists | Runtime scope/egress tests |
| TENV-003 | Test identities, keys, and secrets must be isolated from production trust domains | IAM/issuer/key refs and denied access checks |
| TENV-004 | Zero production PII in fixtures outside governed, approved exceptions | Dataset provenance/privacy review |
| TENV-005 | Fixture ownership, roles, and states must be asserted before security tests run | Seed checksums + precondition assertions |
| TENV-006 | Protected API tests must traverse representative authN/authZ paths | AuthN/PEP config and negative tests |
| TENV-007 | Environments must record running image/build and policy/config versions | Runtime readback and config fingerprints |
| TENV-008 | Security-relevant differences from production must be documented with impact | Parity matrix with owners |
| TENV-009 | Scanners must enforce rate/concurrency/cost budgets and stop conditions | Tool config and quota tests |
| TENV-010 | Destructive/fault tests must be confined to approved disposable scopes | Network/IAM/sandbox isolation |
| TENV-011 | External integrations must use controlled sandboxes or simulators | Provider call audits and deny-prod checks |
| TENV-012 | Denied requests must produce zero unauthorized side effects | DB/queue/storage/provider assertions |
| TENV-013 | Evidence must bind to run, artifact, config, actor, tenant, and timestamp | Report provenance review |
| TENV-014 | Test credentials, files, jobs, and resources must clean up even on pipeline failure | Failure teardown test |
| TENV-015 | Failed, partial, or unauthenticated scans must stay distinct from passes | Scanner health/gate tests |
| TENV-016 | Significant mocks must be flagged and paired with real-boundary tests where claimed | Dependency equivalence matrix |
| TENV-017 | Runtime logging must capture decisions/enforcement without unnecessary credentials/PII | Redacted trace review |
| TENV-018 | Test accounts and policies must represent resource/tenant/SoD scenarios | Role-resource-state matrix |
| TENV-019 | Changes to topology, issuers, policies, or builds must trigger evidence reassessment | Change-trigger audit |
| TENV-020 | Production verification, if performed, must be strictly bounded and non-disruptive | ROE, budget, and approval |

These are **sample requirements**, not universal mandates. Tailor them to asset criticality, test types, and threat models, assigning owners and measurable acceptance criteria.

### 28.1. Distinguish outcomes from implementations

Requiring "no route to production provider" is stronger than "setting `PROVIDER_MODE=SANDBOX`." An env var is one implementation detail; test IAM, network controls, and actual outbound connections to prove the outcome.

### 28.2. Exceptions are not passes

If testing requires a masked production snapshot because synthetic data falls short, treat it as a **distinct data risk** needing justification, legal/privacy sign-off where applicable, technical safeguards, retention limits, and deletion proof. Never count an exception as satisfying "synthetic-only."

## 29. Risk–Control–Test–Evidence matrix

| Risk ID | Risk/scenario | Control | Verification | Evidence |
| --- | --- | --- | --- | --- |
| ENV-R01 | Scanning production by mistake | Target allowlist + network boundary | Out-of-scope target denied | Egress logs, scanner config |
| ENV-R02 | Test account holds prod rights | Test-only IAM, issuer/key isolation | Production role denied | Token/IAM test |
| ENV-R03 | Test DB holds customer data | Synthetic fixtures, data governance | Dataset/privacy scan | Fixture provenance |
| ENV-R04 | Cross-tenant test false pass | Trusted resource/actor preconditions | Verify two live tenants | Seed/assertion report |
| ENV-R05 | Authenticated scan logged out | Session health checks | Expired session detection | Scanner coverage and logs |
| ENV-R06 | Staging disabled object authZ | Security policy parity | Cross-tenant negative case | Policy/PEP readback |
| ENV-R07 | WAF blocks all inputs pre-app | Separate ingress/backend claim scopes | Verify hits at intended boundary | Gateway/app traces |
| ENV-R08 | Tests hit stale image | Immutable digest promotion/readback | Compare tested vs. live digest | CI/deployment metadata |
| ENV-R09 | Feature flags differ from prod | Versioned parity inventory | Compare effective flags | Runtime config snapshot |
| ENV-R10 | Fuzzer crashes shared staging | Disposable runner, quotas | Resource-limit and stop tests | Metrics, quota outcomes |
| ENV-R11 | Webhook hits live provider | Egress deny + sandbox creds | Denied-prod path probe | Provider audit and flow logs |
| ENV-R12 | Mock masks DB/worker bug | Equivalence matrix + integration tests | Real test DB/broker test | Contract/integration report |
| ENV-R13 | Async denied call creates file | Side-effect observation | Denied export creates zero jobs/objects | Queue/storage traces |
| ENV-R14 | Test reports leak tokens | Redaction and restricted storage | Sentinel/log inspection | Access/log review |
| ENV-R15 | Shared staging interference | Per-run fixtures/namespaces | Concurrent run isolation | Seed and test-run evidence |
| ENV-R16 | Cleanup deletes wrong resource | Scoped permissions and ownership | Faulted cleanup drill | Deletion/audit record |
| ENV-R17 | Cleanup leaves lingering jobs | Drain/revoke and verify | Forced test failure | Post-run resource inventory |
| ENV-R18 | SSRF test lacks network parity | Sandbox canary + egress checks | Allowed/denied destination cases | Egress policy/run logs |
| ENV-R19 | Broken tenant/role matrix | Signed-claim test identities | Positive/negative setup checks | AuthN/role fixture assertions |
| ENV-R20 | Scan error reported as 0 findings | Fail-safe gate and health checks | Tool timeout/malformed report | CI gate event |
| ENV-R21 | Tampered/mismatched evidence | Digest/run ID and protected storage | Integrity/version checks | Evidence provenance |
| ENV-R22 | Production TLS/mTLS differs | Boundary-specific parity tests | Cert/trust validation | Gateway/service config |
| ENV-R23 | Payment retry triggers live charge | Sandbox provider and idempotency | Duplicate/timeout simulation | Provider sandbox records |
| ENV-R24 | Tests miss stale sessions | Revocation/TTL scenarios | Role changes mid-session | Identity and deny traces |

### 29.1. Do not jump from control presence to conclusion

A YAML `NetworkPolicy` does not prove blocked traffic if the CNI ignores it; an account named "sandbox" does not prove zero production privileges; a clean DAST report does not confirm the role matrix.

### 29.2. Bidirectional traceability

Trace forward from **risk → requirement → control → test → evidence**, and backward from any test report to the **risk, objective, and target version** it supports. Missing links indicate coverage gaps rather than grounds to assume safety.

## 30. Environment testing matrix (40 cases)

Execute these against **authorized test systems** using synthetic data and bounded resources. Never use production credentials, real customer data, or disruptive payloads to prove isolation.

| Test ID | Precondition / action | Required oracle / outcome |
| --- | --- | --- |
| TENV-T01 | Provision test env per approved manifest | Expected account, namespace, owner, TTL |
| TENV-T02 | Out-of-scope target in scanner config | Rejected by scope validation/gate |
| TENV-T03 | Test identity requests prod cloud role | Denied and audited |
| TENV-T04 | Test pod connects to blocked prod-like canary | Observed egress denial |
| TENV-T05 | Approved provider sandbox endpoint | Allowed; zero production impact |
| TENV-T06 | Token with wrong issuer/audience for test API | Authentication rejected |
| TENV-T07 | User A reads resource A | Permitted with expected fields |
| TENV-T08 | User B with valid token reads existing resource A | Denied; zero disclosure |
| TENV-T09 | Viewer A attempts export of report A | Denied; zero jobs/objects |
| TENV-T10 | Maker self-approves transaction | Denied; state unchanged |
| TENV-T11 | User privileges revoked mid-session | Denied per bound policy |
| TENV-T12 | Replayed refresh token | Handled per token-rotation policy |
| TENV-T13 | Scanner session expires mid-scan | Auth coverage marked partial/failed |
| TENV-T14 | DAST receives HTML login instead of JSON API | Endpoint not counted as scanned |
| TENV-T15 | Staging enables test-only auth bypass | Parity check blocks authZ claim |
| TENV-T16 | API and worker run mismatched images/builds | Version drift recorded |
| TENV-T17 | Pods run divergent active policy versions | Detected and gated per policy |
| TENV-T18 | Dataset lacks tenant B | Fixture check fails ahead of BOLA test |
| TENV-T19 | Report owner/tenant modified outside seed | Setup fails/reseeds; no false pass |
| TENV-T20 | Concurrent runs update same resource | Isolated or conflict cleanly logged |
| TENV-T21 | Denied request spawns delayed async job | Observation window catches it |
| TENV-T22 | Duplicate export message | Idempotency/authZ enforces requirement |
| TENV-T23 | Provider sandbox times out | Zero duplicate live transactions |
| TENV-T24 | Webhook callback lacks/mismatches test signature | Rejected; state unchanged |
| TENV-T25 | WAF blocks request ahead of backend | Evidence scopes claim to boundary |
| TENV-T26 | SSRF sandbox canary inside private network | Destination/egress policy acts as expected |
| TENV-T27 | Oversized request / costly query | Bounded rejection within budget |
| TENV-T28 | Scanner exceeds rate cap | Throttle/stop condition triggers |
| TENV-T29 | Fault injection times out PDP | Fails safely for critical actions |
| TENV-T30 | Broker unavailable during export | No unauthorized partial artifact published |
| TENV-T31 | Test DB snapshot contains sensitive sentinel | Data governance guard flags/blocks |
| TENV-T32 | Logs contain fake token sentinel | Redaction and access review catch/scrub |
| TENV-T33 | Untrusted PR scan job requests secrets | CI permission boundary denies |
| TENV-T34 | Scanner crashes mid-run | Reports `failed/unknown`, not "zero findings" |
| TENV-T35 | Mock permits while real PDP denies | Equivalence gap surfaced |
| TENV-T36 | Report build digest mismatches live digest | Traceability gate fails |
| TENV-T37 | Cancel job with active queue items | Cleanup/drain/revocation evidenced |
| TENV-T38 | Run A cleanup targets Run B resource | Resource-scope guard denies |
| TENV-T39 | Autoscaling/restore deploys old image | Drift detection triggers re-test |
| TENV-T40 | Production smoke lacks signed approval | Blocked from running; ROE gate enforces |

### 30.1. Test oracles must align with security requirements

- Valid *preconditions*, especially valid tokens and existing cross-tenant objects.
- Exact *boundary*: reaching the intended policy decision point.
- Exact *decision*: permit/deny/challenge and response exposure.
- Exact *enforcement*: matching DB/queue/storage/provider state.
- Exact *scope*: revision, environment, region, version/policy.
- Full *lifecycle*: cleanup across passes, failures, and cancellations.
- Complete *evidence*: timestamps, collectors, and integrity references.

### 30.2. Failed setups undermine negative tests

If cross-tenant fixtures were never seeded and a test expects `404`, it can "pass" due to missing data rather than authorization. If a WAF blocks requests before reaching the API, results cannot prove backend fixes. Harnesses should fail fast when preconditions fail.

### 30.3. Coverage across axes, not raw test counts

For protected operations, analyze `actor × role × tenant × resource owner × action × state × API/worker path × environment/version`. Rather than brute-forcing every combination, sample via risk and pairwise/domain coverage while documenting omissions.

## 31. Case study: test environment for a Java/Spring Boot transfer platform

### 31.1. Assumed architecture

System components:

- Browser/mobile clients and employee portal.
- API Gateway/WAF and Spring Boot transfer/report services.
- OIDC identity provider and authorization policy service.
- PostgreSQL, Redis cache, and Kafka-like broker.
- Payment and export workers.
- Object storage for downloads.
- External payment provider and webhook callbacks.
- Multi-region Kubernetes deployments.
- SIEM/log tracing, CI/CD, and artifact registry.

Assets span customer data, transfer integrity, privileged IAM, and service availability.

### 31.2. Core testing objectives

- Tenant A cannot read tenant B data.
- Viewers cannot export reports containing sensitive data.
- Makers cannot self-approve transfers.
- Transfer state transitions cannot execute out of order.
- Execution retries cannot trigger duplicate logical payments.
- Workers ignore client-asserted tenant IDs.
- Forged/replayed webhooks are rejected.
- Signed URLs do not bypass current policy beyond approved semantics.
- Policy/IdP outages never fail open on payments/exports.
- Audits and test evidence remain fully traceable.

### 31.3. Establishing two trust domains

**Security-test environment**

- Isolated Kubernetes namespace, cloud account, and network.
- Dedicated test OIDC issuer and signed test tokens.
- Dedicated Postgres/broker and private test object bucket.
- Synthetic tenants A/B, accounts, transfers, and reports.
- Provider sandbox/simulator with zero production payment privileges.
- Pinned build artifacts and policy versions captured in manifests.
- DAST runners and QA agents bounded by rate/cost quotas and clear owners.

**Production environment**

- Live data, real credentials, active operating policies.
- Rejects inbound test jobs from sandbox; denies write rights to test IAM.
- Runtime configs/evidence compared via authorized readbacks without copying secrets into test.

### 31.4. Sample test setup

| Test fixture | Setup | Oracle |
| --- | --- | --- |
| Alice / Tenant A | `REPORT_VIEW`, no export | Views A; export denied |
| Bob / Tenant B | `REPORT_VIEW` | Real report A denied |
| Eva / Tenant A | `REPORT_EXPORT` | Exports purpose-scoped fields |
| Maker M | Created transfer T1 | Self-approval denied |
| Approver N | Distinct principal, approver role | Approves within limits/state |
| Worker W | Scoped workload identity | Processes only authorized jobs |
| Provider S | Test callback signing key | Valid callback accepted once |
| Export object O | Private storage scoped to A | Cross-user download denied |

### 31.5. Pre-test environment review flow

1. QA/AppSec confirm scope/ROE, target URLs, and allowed actions.
2. Platform proves test networks/IAM cannot reach production.
3. Identity team verifies test issuer, client scopes, and token TTLs.
4. Data owner confirms purely synthetic/approved fixtures.
5. Release team pins source/build/image digests and active policy versions.
6. Test harness asserts tenant/resource ownership and state before running tests.
7. Scanner/runner verifies authentication health and budgets.
8. Telemetry pipeline confirms correlation IDs and redaction.
9. Owners approve the run and stop conditions.
10. Post-test, cleanup, evidence integrity, and retention are verified.

### 31.6. Typical findings

**Finding ENV-F01:** staging checked only role `REPORT_VIEW` via `findById`, whereas production queries a dedicated policy service. Staging BOLA negative tests failed.

**Accurate conclusion:** staging has an authorization defect or policy parity drift requiring remediation and re-testing. Where production code/policy differs, neither declare production vulnerable nor safe without evidence; investigate the divergence.

**Finding ENV-F02:** the export worker's identity held access to the live payment provider even though the API pointed to a sandbox URL.

**Conclusion:** test environment safety control failed. Halt active worker testing until IAM/network isolation is fixed, then verify denied production routes via safe probes with zero side effects.

**Finding ENV-F03:** CI reported "scan passed," yet the authenticated scanner hit `302` login redirects after 5 minutes.

**Conclusion:** authenticated coverage is partial/invalid; fix session renewal/credentials, re-scan protected paths, and update evidence rather than reporting zero vulnerabilities.

### 31.7. Separating two decisions

- **Environment readiness:** is the environment safe and faithful enough for this test suite?
- **Application security outcome:** given a verified environment, which in-scope requirements did the app satisfy?

An unready environment invalidates app test outcomes. Equally, a ready environment **does not prove the application itself is secure**.

## 32. Failure modes, recovery, and cleanup assurance

### 32.1. Failure scenarios to plan for

| Failure | Risk | Recovery / assurance |
| --- | --- | --- |
| Partial provisioning | Orphaned resources, broad IAM | Abort and reconcile inventory |
| Seed failure | False pass from missing data | Fail preconditions; halt suite |
| Auth provider timeout | Tests see only `401`/`503` | Mark invalid/inconclusive per objective |
| Scanner crash | Missing conclusions | Report partial/failure; run cleanup |
| Broker keeps running post-scan | Delayed side effects | Drain/disable and verify |
| Provider sandbox outage | Incomplete payment tests | Bound scope and re-run |
| Mid-test config change | Evidence spans mismatched versions | Pause, log drift, re-test |
| Lingering storage objects | Data leakage and cost | Quarantine/delete scoped resources |
| Audit pipeline failure | Lost traceability | Alert and log evidence gap |
| Unrevoked test credentials | Lingering unneeded access | Revoke and verify expiry |
| Runner exceeds quota | Shared outage/DoS | Halt, throttle, isolate capacity |
| Cleanup hits wrong tenant | Integrity impact | Ownership allowlists and access controls |

### 32.2. Recovery is more than "restart job"

When environment state is tainted, rebuild fixtures, inspect pending messages, jobs, object stores, credentials, and build/config sources before re-running. Never reuse reports from drifted runs without documenting exact conditions.

### 32.3. Incident response

If test traffic hits production or real data surfaces in test logs, stop testing, isolate, preserve evidence safely, and follow incident/privacy response procedures. Never wipe traces quietly and mark "cleanup complete."

## 33. YAML: illustrative test environment assurance record

This is an **educational manifest**, neither real results nor an auto-deploy config.

```yaml
test_environment_assurance:
  assessment_id: "DYN-ENV-DEMO-005"
  service: "transfer-platform"
  module: "SECURITY_SECURITY_ASSURANCE"
  owner: "<test-environment-owner>"
  security_reviewer: "<reviewer-ref>"
  risk_owner: "<risk-owner-ref>"

  scope:
    environment: "security-test"
    region: "<region>"
    account_ref: "<test-cloud-account>"
    namespace: "<test-namespace>"
    approved_targets:
      - "<test-api-host>"
      - "<test-webhook-host>"
    excluded_targets:
      - "<production-hosts>"
      - "<real-customer-data>"
    authorized_tests:
      - "authenticated-api-negative-tests"
      - "bounded-dast"
      - "sandbox-fault-injection"
    request_budget: "<approved-budget>"
    expires_at: "<UTC-expiry>"

  runtime:
    source_revision: "<git-commit>"
    build_digest: "<approved-image-digest>"
    active_image_digest: "<runtime-image-digest>"
    spring_profile: "security-test"
    gateway_policy: "<gateway-version>"
    authorization_policy: "<policy-version>"
    identity_issuer_ref: "<test-issuer>"
    database_schema_version: "<schema-version>"
    worker_image_digest: "<worker-digest>"

  parity:
    reviewed_against: "<production-baseline-ref>"
    intended_differences:
      - "Test-only credentials and issuer"
      - "Synthetic data, separate provider sandbox"
    unverified_differences:
      - "<unverified-HA-or-provider-path>"

  data_and_identity:
    fixture_version: "<fixture-sha>"
    tenant_ids: ["test-A", "test-B"]
    synthetic_only: true
    role_matrix_ref: "<approved-matrix>"
    credential_source: "<test-secret-manager>"
    cleanup_policy: "<cleanup-reference>"

  isolation:
    network_policy_version: "<network-policy-ref>"
    iam_policy_version: "<iam-ref>"
    denied_production_route_test: "pending"
    scanner_runner_identity: "<test-runner-id>"

  dependencies:
    database: "test-instance"
    broker: "test-instance"
    payment_provider: "sandbox"
    policy_engine: "real-test-instance"
    object_storage: "private-test-bucket"
    mocks:
      - component: "<mocked-component>"
        limitation: "<equivalence-limitation>"

  verification:
    - requirement_id: "TENV-003"
      test_id: "TENV-T03"
      status: "not_run"
      evidence: "<protected-reference>"
    - requirement_id: "TENV-012"
      test_id: "TENV-T09"
      status: "not_run"
      evidence: "<protected-reference>"
    - requirement_id: "TENV-014"
      test_id: "TENV-T37"
      status: "not_run"
      evidence: "<protected-reference>"

  test_run:
    run_id: "<ci-security-test-run>"
    scanner_version: "<scanner-version>"
    script_revision: "<test-revision>"
    started_at: "<UTC-time>"
    finished_at: "<UTC-time>"
    completion_status: "not_run"
    authentication_status: "not_verified"
    findings_report: "<evidence-reference>"

  evidence:
    collector: "<authorized-collector>"
    collected_at: "<UTC-time>"
    integrity_ref: "<evidence-digest>"
    retention_policy: "<retention-id>"
    sensitive_data_handling: "redacted"

  decision:
    environment_readiness: "not_assessed"
    application_test_validity: "not_assessed"
    residual_risk: "<assessment-pending>"
    exceptions: []
    gaps:
      - "<unverified-configuration-path>"
    reassess_triggers:
      - "Source, artifact or policy change"
      - "Identity/provider/network topology change"
      - "Production incident or new exposure"
```

### 33.1. Why so many "not run" statuses?

This sample manifest contains no live execution data, so it must not record `pass`, fabricate image digests, or declare isolation met. Update statuses after real runs only with verifiable evidence, sources, and reviewers.

### 33.2. Evidence stores are also trust boundaries

Reports contain request paths, actor IDs, policies, and occasional body snippets. Enforce access controls, retention, redaction, integrity, and auditing. Never store raw tokens or customer data in manifests.

## 34. Claim–Argument–Evidence for test environments

### 34.1. Sample claim

> **CLAIM-TENV-001:** The `security-test` environment for `transfer-platform` is adequately isolated from production, provides appropriate actors, data, and states, and enables observing security-relevant report export paths for the specified versions and scope.

### 34.2. Argument

1. Scope is approved; out-of-scope endpoints are blocked.
2. IAM/network credentials and endpoints are segregated from production.
3. Tenant A/B boundaries and resource ownership are verified via fixtures.
4. AuthN/authZ policies match the manifest.
5. Build/image/config versions are read back from runtime and reconciled.
6. Broker, worker, storage, and payment sandbox represent target paths.
7. Scanners enforce rate budgets without mutating out-of-scope systems.
8. Logs/traces capture decisions and enforcement with redaction.
9. Tests executed; failures and limitations are recorded.
10. Cleanup/revocation verified post-run, including after failures/cancellations.

### 34.3. Evidence

- Approved scope/ROE.
- Test architecture diagram, asset inventory, network/IAM policies.
- Negative network, secret, and access tests.
- Fixture ownership assertions and seed versions.
- Runtime artifact digest, policy, and config readbacks.
- Auth-health logs and runner identities.
- Test outcomes asserting DB/queue/storage/provider states.
- Protected traces and evidence hashes.
- Teardown/cleanup audits listing any remaining resources.
- Reports detailing known gaps, exceptions, and re-review triggers.

### 34.4. Do not overextend claims

Proving a namespace `NetworkPolicy` does not verify cloud IAM or external provider boundaries. Testing one region does not verify multi-region parity. Relying on mocks does not verify real downstream policies.

## 35. Design effectiveness and operating effectiveness

### 35.1. Design effectiveness

Evaluates: **if implemented as designed, does the environment support safe, reliable testing?**

- Clear scope, owners, and permissions.
- Identified trust boundaries.
- Segregated network, IAM, and data controls.
- Objective-by-objective fidelity analysis.
- Sufficient test roles, fixtures, and states for positive/negative cases.
- Documented mock limitations and integration paths.
- Designed telemetry, correlation, and cleanup.
- Clear failure, stop, incident, and evidence-handling procedures.

### 35.2. Operating effectiveness

Requires proof that **controls functioned properly throughout the evaluation window**:

- Runtime identities and IAM audits.
- Active network/CNI policy tests.
- Test data provenance and absence of production PII.
- Per-run credential expiry and revocation.
- Live image/config versions, feature flags, and provider endpoints.
- Actual scanner execution and authenticated coverage.
- Version-matched positive, negative, and failure test reports.
- Correlated state and side-effect evidence.
- Cleanup completion and gap logs.
- Policy drift monitoring and incident follow-up.

### 35.3. Layered assurance statuses

| Status | What can be stated | What cannot be stated |
| --- | --- | --- |
| Designed | Environment has a design and requirements | Isolation is enforced |
| Provisioned | Resources exist | Ready or matching parity |
| Ready in scope | Preconditions and safety checks passed | All app vulnerabilities found |
| Tested in scope | Suite ran with recorded results | Production is identical |
| Partial | Some paths/cases untested | Full coverage |
| Invalid/Inconclusive | Setup/auth/tool/config invalidated results | Clean scan |
| Failed | Environment or app requirement failed | Every other control also failed |
| Accepted exception | Gap has approved scope/expiry | Control passed |

Quality gates should enforce both **environment readiness** and **application test evidence** aligned with risk.

## 36. Release gates and re-evaluation triggers

### 36.1. Pre-scan gate

- Scope, permissions, and data/secret/network isolation verified.
- Target build, config, and policy versions confirmed.
- Fixtures and identities ready; owner/tenant assertions passed.
- Scanner auth health and rate budgets verified.
- Provider sandbox, auditing, and cleanup verified operational.
- Critical mocks and differences documented.

### 36.2. Post-scan gate

- Expected tests completed without hiding skips, failures, or partials.
- Findings assigned owners, severities, and triage states.
- Negative tests assert enforcement and zero side effects.
- Evidence includes provenance, integrity, scope, and retention.
- Cleanup and secret revocation completed.
- Residual gaps and exceptions clearly stated.
- Release artifacts/policies reconciled with tested builds.

### 36.3. When must re-evaluation occur?

- New APIs, protocols, entry points, or data classifications.
- Updated identity issuers, token lifetimes, or session/authZ rules.
- Changed build digests, JDKs, dependencies, or worker images.
- Modified gateways, WAFs, network policies, or ingresses.
- Transitions from sandbox to live providers or changed callbacks.
- Modified DB schemas, tenant models, or background workers.
- Region, account, cluster, IaC, or secrets-backend migrations.
- New findings, incidents, or scanner/ruleset upgrades.
- Lost staging parity, run drift, or cleanup failures.

Never cite "staging passed last time" as proof that today's change is verified.

## 37. Metrics for a test environment program

| Metric | Value | Notes |
| --- | --- | --- |
| Scope coverage by service/entry point | Shows which paths have test environments | Inventories may omit shadow paths |
| Readiness success rate | Preconditions/safety controls passing | Checked boxes do not replace live tests |
| Artifact/policy version match | Tests ran on right build/config | Measure multi-pod/region drift |
| Authenticated scan coverage | Protected paths truly reached | Lost sessions cause false confidence |
| Tenant/role/state fixture coverage | Negative test preconditions met | Counting users does not equal coverage |
| Production egress denial success | Isolation boundary works | Probe realistic target routes |
| Real/sandbox/mock ratio | Tracks environment fidelity | Never maximize mocks at the expense of assurance |
| No-side-effect assertion coverage | Denied requests leave state untouched | Observation windows have bounds |
| Environment drift incidents | Detects config divergence | Zero incidents may mean zero detection |
| Test interference rate | Shared staging stability | Requires run correlation |
| Cleanup success and orphan resources | Data/security lifecycle health | TTLs do not replace verification |
| Scanner failures/partials | Tool result validity | Never count toward passes |
| Sensitive data findings in reports | Evidence privacy | Scanners can miss leaks |
| Provision/restore time | Repeatability | Speed never justifies cutting safety |
| Overdue exceptions | Residual environment risk | Accepted does not mean passed |
| Escaped defects from env mismatch | Assurance effectiveness | Attribution is often partial |

### 37.1. Coverage denominator

```text
Verified Test Environment Coverage =
  Required security-relevant paths with an
  approved, ready and evidence-backed environment
  -------------------------------------------------
  All inventoried paths requiring dynamic testing
```

Reports must separate **not configured, not run, failed, partial, ready, and verified** alongside timestamps and scope. "100% DAST run success" does not prove all business paths were tested.

### 37.2. Do not optimize solely for scan volume

Repeating scans against anonymous endpoints never compensates for a missing BOLA test, unclear business authorization, or provider sandbox drift. High-quality *preconditions, actor/action/resource coverage, and evidence* outweigh raw job counts.

## 38. Roles and responsibilities

| Role | Responsibility |
| --- | --- |
| **Product/Service Owner** | Business scope, critical flows, impact decisions |
| **Security Architect/AppSec** | Threat models, risk-based test design, assurance claims |
| **QA/Test Engineering** | Fixtures, test oracles, automation, coverage |
| **Platform/Cloud Team** | Accounts, Kubernetes, networking, IAM, runtime parity |
| **Identity/IAM Team** | Test users/tenants, token/session policies, credentials |
| **Data/Privacy Owner** | Synthetic data, masking, retention, permitted use |
| **Application Engineering** | API/worker state, security controls, observability |
| **SRE/Operations** | Budgets, monitoring, stop conditions, recovery |
| **Vendor/Integration Owner** | Sandbox endpoints, callback keys, API constraints |
| **Release Engineering** | Build digests, config/version traceability, gates |
| **SecOps/IR** | Detecting and responding to test leaks/incidents |
| **Risk Owner** | Time-bound exceptions and residual risk approvals |
| **Independent Auditor/Assessor** | Reviewing evidence, design, and operating effectiveness |

Establish an explicit **environment owner** and explicit **approvers for impactful testing**, rather than letting anyone with cluster access run destructive scans.

## 39. Common mistakes and misconceptions

| Misconception | Risk | Improvement |
| --- | --- | --- |
| "Having a staging URL is enough." | Missing identity/data/dependency parity | Inventory the whole test environment |
| "Prod fidelity requires copying real data." | Privacy and secret leaks | Synthetic data and risk-based fidelity |
| "An admin test account covers all roles." | Misses horizontal authZ | Multi-actor roles and tenants |
| "HTTP 403 proves the action was denied." | Queues/objects created pre-denial | Assert zero side effects |
| "Use an invalid token to test BOLA." | Only hits authN layer | Valid token + real cross-tenant resource |
| "Mocks work just like live providers." | Skips TLS/IAM/retry semantics | Contract + sandbox/integration tests |
| "Disable auth so crawlers scan more." | Fails to evaluate prod controls | Policy-compliant authenticated scans |
| "WAF block means backend is secure." | Probes never reached vulnerable path | Boundary-specific claims and tests |
| "Sandbox blocks all network so SSRF is fixed." | Diverges from prod egress | Sandbox canaries + policy parity |
| "NetworkPolicy YAML means enforced." | CNI/runtime drift | Live denied/allowed probes |
| "Test profile flag prevents prod calls." | Flags can be overridden/misread | Network and IAM denials |
| "Same image tag means identical build." | Mutable tags shift | Pinned digests and runtime readbacks |
| "Staging pass means production pass." | Versions/configs/data differ | Traceability + approved prod checks |
| "Zero findings means scanner worked." | Lost sessions, wrong scope, crashes | Health, coverage, and completion states |
| "Truncating DB completes cleanup." | Jobs, files, tokens, provider calls persist | Full lifecycle cleanup |
| "Ephemeral pods guarantee strong isolation." | Host/cloud IAM and volumes remain shared | Threat-model VM/IAM/storage boundaries |
| "Heavy fuzzing equals full testing." | Misses business states and sound oracles | Risk-based coverage |
| "RPS rate limit alone protects services." | Request cost varies wildly | CPU/DB/provider budgets and stop rules |
| "Raw tokens in logs aid audits." | Secondary credential leakage | Opaque IDs and redaction |
| "Test timeout means request never ran." | Side effects may have landed | Reconciliation and idempotency tests |
| "Shared staging resets itself on exit." | Lingering async state | Cleanup/teardown readbacks |
| "Production smoke needs no approval." | Can exceed safe scope | Rules of engagement |
| "Feature-flag parity lives in Git." | Runtime flags diverge | Effective runtime config snapshots |
| "Quality gates only check exit code 0." | Partials/auth failures pass | Validate statuses, results, preconditions |

## 40. Test environment readiness and assurance checklist

### 40.1. Scope, safety, authorization

- [ ] Explicit environment owner, test scope, approval, duration, and contacts?
- [ ] Hosts/operations/protocols, runner source addresses, and rate budgets defined?
- [ ] Production targets and live data excluded from destructive/active scope?
- [ ] Zero production credentials, IAM privileges, or unrestricted routes?
- [ ] External providers confined to controlled sandboxes or simulators?
- [ ] Scanner/tool/plugin sources, versions, and privileges governed?
- [ ] Stop conditions, recovery, and incident response procedures established?
- [ ] Destructive/fault tests confined to disposable targets?

### 40.2. Fidelity and test fixtures

- [ ] Build/image/JDK/worker versions pinned with runtime readbacks?
- [ ] Effective authN/authZ/gateway/WAF/TLS/config versions tracked in parity matrix?
- [ ] Test users cover roles, tenant boundaries, and revoked/expired states?
- [ ] Cross-tenant resources exist with server-verified ownership?
- [ ] Synthetic data covers required states, classifications, and business flows?
- [ ] Zero re-identifiable masked data or out-of-scope PII?
- [ ] Mocks/stubs documented and paired with claim-matched integration tests?
- [ ] Queues, storage, DBs, and provider sandboxes owned and isolated?
- [ ] Tests protected from shared-staging noise or mid-run deployments?

### 40.3. Test operation and evidence

- [ ] Scanner authentication health verified throughout runs?
- [ ] Positive, negative, failure, concurrency, and stateful tests included?
- [ ] Denied tests assert zero unauthorized DB/queue/object/provider side effects?
- [ ] Bounded polling used for async effects with documented limitations?
- [ ] Scan statuses separate completed, partial, failed, skipped, and invalid?
- [ ] Tool/version/config, test revision, and target digest preserved?
- [ ] Logs/traces carry correlation IDs without unnecessary secrets/PII?
- [ ] Reports preserve provenance, integrity, timestamps, and protected retention?
- [ ] Findings record risk, owner, remediation, retest, and residual risk?

### 40.4. Teardown and continual review

- [ ] Test accounts/tokens revoked or expired on schedule?
- [ ] DB/queue/object/provider sandbox data cleaned within run scope?
- [ ] Cleanup verified even after failed or cancelled runs?
- [ ] Orphaned resources, lingering credentials, and exceptions logged?
- [ ] Staging/production differences reviewed prior to release?
- [ ] Re-review triggers set for service, identity, data, build, network, or provider edits?
- [ ] Conclusions bounded strictly to tested paths, actors, regions, versions, and windows?
- [ ] Design effectiveness and operating effectiveness clearly distinguished?

Checklists standardize review questions, yet **cannot replace readback records, test execution, and reviewer decisions**.

## 41. Applied exercises

**Exercise 1 — Concepts.** Define a dynamic security test environment and distinguish safety, fidelity, repeatability, and observability.

**Exercise 2 — Environment selection.** Pick appropriate environments for authenticated DAST, parser fuzzing, payment retries, performance/DoS, and production smoke checks; explain trade-offs.

**Exercise 3 — Scope.** Draft rules of engagement for scanning a REST API: targets, timing, roles, traffic budgets, stop conditions, and prohibited actions.

**Exercise 4 — Threat modeling.** Map trust boundaries across scanner runner, test IdP, API, worker, DB, provider sandbox, storage, and production network.

**Exercise 5 — Tenant fixtures.** Provision users A/B sharing a role and a resource owned by A; write precondition assertions for a BOLA test.

**Exercise 6 — Invalid oracle.** A test using an expired token and non-existent report declared tenant isolation verified. Fix the setup and evidence.

**Exercise 7 — MFA/OIDC.** A scanner logged out after 5 minutes and recorded only `302` redirects; design auth-health checks and accurate scan result statuses.

**Exercise 8 — Privacy.** A team wants to copy the production DB into staging. Propose synthetic data, controlled masking where justified, approvals, retention, and cleanup.

**Exercise 9 — Secrets.** Staging shares a cloud account with production and copies keys. Design trust-domain segregation, short-lived identities, and negative tests.

**Exercise 10 — Config drift.** Staging sets `permitAll` on an export endpoint while production enforces auth. Write the parity finding, assurance impact, and release conditions.

**Exercise 11 — WAF.** DAST traffic through the WAF hits `403` everywhere. Design tests distinguishing WAF blocks from backend vulnerabilities and document limitations.

**Exercise 12 — Network/SSRF.** Design a private sandbox canary to test URL fetching and compare against production egress policies without hitting live metadata services.

**Exercise 13 — Provider sandbox.** The payment service points to a sandbox URL, yet worker credentials still hold production permissions. Specify verifiable controls and halt criteria.

**Exercise 14 — Async export.** An API returns `403` yet an exported file appears 3 seconds later. Design correlation, observation windows, and cleanup.

**Exercise 15 — Retries.** A provider sandbox times out after accepting execution. Design tests for `UNKNOWN` states, reconciliation, idempotency, and duplicate callbacks.

**Exercise 16 — Shared staging.** Two scanners sharing one tenant account cause flaky results. Design per-run fixture isolation and scheduling.

**Exercise 17 — Ephemeral CI.** Outline the lifecycle from provisioning → seeding → testing → evidence → cleanup, including job cancellation, assigning IAM and network controls.

**Exercise 18 — Kubernetes.** A `NetworkPolicy` exists in YAML while the CNI does not enforce it. Specify tests and evidence to refute or confirm isolation.

**Exercise 19 — Mock vs. real.** Build an equivalence matrix covering Postgres, broker, OIDC, payment provider, and object storage, identifying claims requiring live integrations.

**Exercise 20 — Runtime parity.** CI tested image digest A, staging runs B, and production runs C. Propose traceability gates and accurate conclusion wording.

**Exercise 21 — Evidence manifest.** Populate an illustrative record covering TENV-001, TENV-003, and TENV-012 with tool/version, actor/tenant, test run, outcomes, and limitations.

**Exercise 22 — CAE.** Construct a Claim–Argument–Evidence case for "the test environment cannot trigger production payments," incorporating IAM, network, identity, provider audits, and negative tests.

**Exercise 23 — Test matrix.** Design 10 tests covering `role × tenant × resource × state` and explain risk-based selection.

**Exercise 24 — Fault injection.** Both the PDP and broker disconnect during export. Write safe-failure assertions, sandbox prerequisites, incident stop rules, and evidence.

**Exercise 25 — Cleanup.** A test runner cancels mid-flight leaving queued jobs, storage files, and unexpired tokens. Write a cleanup runbook with readback verification.

**Exercise 26 — Metrics.** A dashboard reports "100% DAST scans passed" while omitting authenticated coverage and scan exceptions. Correct the population/denominator and status reporting.

**Exercise 27 — Release decision.** Staging passes while a production region runs a different policy version. Draft a partial conclusion, risk owner assignment, and pre-release actions.

**Exercise 28 — Audit.** A reviewer receives only a "staging green" screenshot. Specify required evidence across runs, target digests, configs, actors, side effects, cleanup, and limitations.

**Exercise 29 — External webhooks.** Test providers sending valid, replayed, and out-of-order callbacks. Define trust boundaries, state preconditions, and identity/callback controls.

**Exercise 30 — Synthesis.** Design a dynamic test environment for a multi-tenant Java/Spring Boot platform with APIs, workers, DB, OIDC, Kubernetes, and a provider sandbox: risk matrix, parity, safety, fixtures, tests, evidence, and residual risk.

## 42. Conclusion

A **test environment** in **Dynamic testing** is not merely a deployment slot for running scanners. It is a **governed system of runtimes, networks, identities, policies, data, dependencies, test actors, tools, side effects, and telemetry**. An effective environment must **faithfully represent security-relevant behavior** while staying **sufficiently isolated to prevent data leaks, live credential exposure, and out-of-scope impacts**.

Test trustworthiness hinges on **preconditions and scope**: valid tokens, real sandbox roles/tenants, seeded resource states, pinned policy versions, build digests, documented mock boundaries, verified scanner authentication, rate budgets, and observation of DB/queue/storage/provider state. A clean DAST scan, an HTTP `403`, or a functioning staging UI **never proves application security** if the environment drifted or failed to exercise the right control.

In **SECURITY_SECURITY_ASSURANCE**, the test environment anchors the evidence chain **risk/security objective → test environment requirement → approved scope/isolation/fidelity → executable positive/negative/failure tests → runtime decision/enforcement evidence → findings, remediation, exceptions, and residual risk**. Conclusions must explicitly record **actors, operations, environments, artifact/policy/config versions, timestamps, test data, mock limitations, and unverified areas**. Whenever topologies, source code, identities, rules, or providers change, re-evaluate both the environment and its evidence to sustain continuous security assurance across development and operations.
