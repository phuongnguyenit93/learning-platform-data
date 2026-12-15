# IAM Availability

## 1. Why Is IAM Availability a Special Problem?

**Identity and Access Management (IAM)** manages identities and access rights throughout the **Joiner – Mover – Leaver** lifecycle: a person or workload joins the system, changes roles, and then leaves the system. IAM typically connects human resources (HR) systems, identity directories, **Identity Providers (IdPs)**, **Single Sign-On (SSO)**, the **SCIM** protocol, and applications that enforce permissions via **RBAC/ABAC**.

If IAM is unavailable, the impact does not stop at the login screen:

- New employees may fail to receive the accounts or permissions needed to start working (**Joiner**).
- Employees transferring departments may not receive new permissions or may retain old permissions for too long (**Mover**).
- Departing employees' accounts may remain enabled in target systems (**Leaver**).
- Existing users may continue working or experience disruptions depending on how applications manage sessions, validate access tokens, and retrieve policies.
- Applications and service accounts may fail to obtain new tokens, leading to cascading failures across services.
- Operators may lose the access path needed to remediate the IAM incident itself.

**IAM availability** is the ability of essential identity and access control functions to respond correctly as required within committed timeframes, even when dependencies fail. The word *correctly* is critical: a system that allows all access when the IdP fails may appear to keep running, but it has lost security.

The goal is **maintaining availability within safe policy boundaries**. Identity verification or access revocation should never be traded off for an uncontrolled check-bypass mechanism.

### After This Lesson, You Will Be Able To

1. Distinguish availability across login, API validation, session management, provisioning, and revocation.
2. Identify single points of failure in the chain HR → IAM → IdP/SSO → SCIM → applications.
3. Design redundancy, monitoring, recovery, and IAM operations aligned with SLO, RTO, and RPO.
4. Explain when to use caching, local token validation, queues, and *break-glass* while limiting risk.
5. Build incident test scenarios and evaluate residual access after recovery.

## 2. Separating IAM Planes and Functions

All IAM operations should not be lumped into a single "IdP is alive" metric. Different flows have different availability conditions:

| Function | Example Operations | Common Dependencies | When Disrupted |
|---|---|---|---|
| **Interactive login** | SSO via OIDC/SAML, MFA, passwordless | DNS, IdP, directory, MFA, HSM/KMS, browser | New users cannot establish sessions |
| **Session/token renewal** | OAuth 2.0 refresh token, session renewal | Authorization Server, session/token store | Existing sessions may expire and fail to renew |
| **API request validation** | Verify JWT signature, issuer, audience, expiry | API gateway/resource server, cached JWKS or introspection | JWTs with known keys may still verify; tokens requiring introspection may fail |
| **Authorization decisions** | RBAC role, ABAC attribute/policy | Policy Engine, role/attribute data | New decisions may fail or rely on stale data |
| **Provisioning** | SCIM create/update/disable user, group assignment | HR, event bus, SCIM client/server | Identity changes are delayed |
| **Deactivation/revocation** | Disable account, remove groups, revoke token/session | IdP, directory, target applications, revocation mechanism | Risk of **residual access** |
| **Machine identities** | Workload identity, service account, credential retrieval | Token issuer, KMS/HSM, workload platform | Services cannot establish sessions or rotate credentials |
| **Auditing and response** | Write audit logs, emergency administrative access | Log pipeline, SIEM, PAM, operational channels | Difficult to detect or respond to anomalous behavior |

A design can achieve high availability for **already-authenticated API requests** while having low availability for **new logins**. Each flow must be measured separately instead of relying on a single generic health check.

### 2.1 Control Plane and Data Plane

IAM can be conceptualized in two parts:

- **Control plane**: managing accounts, establishing roles and policies, issuing or revoking tokens, serving public keys, orchestrating provisioning.
- **Data plane**: gateways, applications, and services enforcing token, session, and access checks on each request.

A resource server verifying JWT signatures with cached public keys can process requests while the IdP is temporarily unavailable. However, this does **not** guarantee that new logins, token refreshes, or immediate token revocations still work. When policies or attributes require online queries, the data plane may continue to depend on the control plane.

### 2.2 Dependency Model

```mermaid
flowchart LR
    HR["HR / identity source"] --> ORCH["JML Orchestration"]
    ORCH --> DIR["Directory / IAM"]
    ORCH --> SCIM["SCIM + queue"]
    SCIM --> APP["Target applications"]
    DIR --> IDP["IdP / SSO / MFA"]
    IDP --> USER["User session"]
    IDP --> JWKS["JWKS / public keys"]
    USER --> API["API Gateway / Resource Server"]
    JWKS -. "key cache" .-> API
    POLICY["RBAC / ABAC policy"] --> API
    API --> APP
    ORCH --> AUDIT["Audit log"]
    IDP --> AUDIT
    API --> AUDIT
```

The diagram depicts logical flows and does not prescribe that every component must be a separate service. The dashed line indicates that using cached public keys can reduce direct dependency on the IdP per API request.

## 3. Real-World Incidents to Distinguish

### 3.1 Unresponsive IdP

Users with open application sessions **may** continue accessing resources until the session or access token expires, depending on the architecture. Users who have not logged in usually cannot initiate SSO flows; token refreshes may also fail.

One cannot conclude either "if the IdP is down, all APIs are down" or "if the IdP is down, APIs always stay up." The answer depends on:

- Does the API validate JWTs **locally** or call **introspection** on every token?
- Is the matching public key already cached, or does a request encounter an unknown `kid`?
- Does the gateway have to query a policy engine or session store online?
- When do the access token, application session, and cache expire?
- Does the system need to check for recently locked accounts or revocation events?

### 3.2 Infrastructure Zone or Database Failure

Multiple IdP replicas in the same availability zone, sharing the same database, the same Redis, or the same KMS **can still constitute a shared single point of failure**. The full dependency chain must be mapped, including DNS, certificates, time synchronization, mail/SMS/push MFA, and anti-bot components.

### 3.3 Delayed Role Synchronization and SCIM

Failures in SCIM or the event bus can leave target applications holding stale groups/permissions even after the IdP has been updated. For **Leavers**, this is a security failure with a bounded impact window; for **Joiners**, it is primarily an availability failure; for **Movers**, both can occur.

### 3.4 Disconnected Audit or Operational Channels

Applications continuing to serve requests without recording events can leave subsequent investigations incomplete. For sensitive operations, the policy when the audit sink fails must be predetermined: block the operation, write to a bounded durable buffer, or fail over to an alternate logging channel. Audits must never be silently dropped.

## 4. Measuring Availability Aligned with User Behavior

### 4.1 Defining Per-Flow SLIs and SLOs

An **SLI (Service Level Indicator)** is an observable measurement. An **SLO (Service Level Objective)** is the target for that measurement over a time window.

Examples for 30 days:

| Flow | Suggested SLI | Illustrative SLO |
|---|---|---|
| SSO login | Percentage of valid login transactions completed within the defined latency threshold | ≥ 99.95% |
| API validation | Percentage of requests with valid tokens processed within the latency threshold | ≥ 99.99% |
| Joiner provisioning | Percentage of valid events synchronized to target systems within 5 minutes | ≥ 99.9% |
| Leaver revocation | Percentage of valid requests enforced at control points within the mandated security deadline | Dedicated, strict target |
| Audit | Percentage of critical security events durably stored and auditable | Dedicated target |

These numbers are **design examples only**, not mandatory standards. SLOs must be based on criticality, user experience, system capability, and the organization's legal obligations.

When computing the login SLI, classify clearly:

- Wrong password, legitimately locked user, or policy-compliant MFA denial: **not a service availability failure**.
- IdP returning 5xx, timeouts, infinite redirect loops, MFA provider unreachable: typically **availability failures**.
- Login blocked due to an active security policy: must be reported separately as a security decision, not unconditionally lumped into system errors.

A basic calculation:

\[
\text{Availability SLI} = \frac{\text{successful valid transactions}}{\text{total measured valid transactions}} \times 100\%
\]

For example, a **99.95% SLO over a 30-day month** corresponds to an *error budget* of roughly **21.6 minutes**, if measured by time and assuming uniform distribution. For request-based SLIs, the error budget is calculated in number of transactions; it cannot automatically be converted into minutes when traffic fluctuates heavily.

### 4.2 Measuring Both Latency and Correctness

Metrics to include: success rates for login/token issuance/refresh, p95–p99 latency, token validation failures by reason, JWKS fetch error rate, SCIM queue lag, retry/dead-letter event counts, time from account disablement until target applications revoke access, number of sessions remaining valid after a leaver event, audit pipeline latency, and break-glass activation rate.

IAM incidents may not immediately cause HTTP 5xx errors. For instance, the SCIM queue can grow from 20 to 20,000 events while existing applications still return HTTP 200. Therefore, alerting on **backlog and event age** is essential, especially for revocation operations.

### 4.3 RTO, RPO, and Consistency Limits

- **RTO (Recovery Time Objective)**: maximum target time to restore a function after an incident.
- **RPO (Recovery Point Objective)**: maximum acceptable data loss, measured in data time.
- **MTTD / MTTR**: mean time to detect and mean time to recover, used to evaluate operational capability.

One cannot simply claim "RPO = 0" by having two regions. One must verify how account data, keys, sessions, policies, and logs are replicated; replication lag, write conflicts, and failover can lose or revert revocation states.

## 5. Design Principles for Higher Availability

### 5.1 Eliminating Single Points of Failure Across the Dependency Chain

Typical design elements include:

1. Running multiple IdP instances across multiple failure domains; load balancers remove unhealthy instances.
2. Databases/directories with replication, backups, and tested failover procedures.
3. Appropriate redundancy for DNS, certificates, key services, MFA, and network paths.
4. Consistent management of critical state such as signing keys, client registrations, policies, and realm/tenant configurations.
5. Capacity headroom and rate limiting to absorb login surges when the system recovers or employees must re-authenticate simultaneously.

**Multi-region** deployments can operate *active-passive* or *active-active*. Active-active requires rigorously solving consistency, routing, write conflicts, sessions, and key lifecycles. For systems that do not yet meet those requirements, regularly drilled active-passive may carry lower risk.

During IdP failover, ensure that issuer/metadata, redirect URIs, OIDC state/nonce, SAML metadata, client configurations, certificates, keys, and JWKS endpoints remain consistent with the contract applications trust. Never arbitrarily change `iss` or accept an unapproved additional issuer just to bypass an incident.

### 5.2 Avoiding Calling the IdP on Every API Request When Architecture Allows

With properly signed **JWT access tokens**, resource servers can often validate locally:

- Verify the signature against trusted JWKS.
- Check `iss`, `aud`, `exp`, and `nbf` with bounded clock skew.
- Verify required scopes, roles, or policies for the endpoint.
- Handle unknown `kid` values via a bounded key-reload mechanism without skipping signature verification.

This removes per-request round-trip dependency on the IdP for API calls, at a trade-off: issued tokens may remain valid until expiration unless a sufficiently fast revocation mechanism exists. Especially for Leavers, consider short-lived access tokens, session revocation, denylists/revocation events, or risk-based account status checks.

If using **opaque tokens** and introspection, design high availability for the introspection endpoint and a caching policy with bounded lifetime. Never cache "active" results indefinitely.

### 5.3 Decoupling Startup Dependencies from Runtime Validation

Reference example with **Spring Security OAuth2 Resource Server**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com/realms/engineering
          jwk-set-uri: https://id.example.com/realms/engineering/protocol/openid-connect/certs
```

With appropriate Spring Security configuration, providing both `issuer-uri` and `jwk-set-uri` explicitly specifies where to fetch keys and avoids needing IdP metadata discovery at startup. `issuer-uri` remains an issuer verification constraint. Example URLs are illustrative only and must be replaced with the real IdP.

**Limitation:** A newly started process with an empty key cache still needs to fetch JWKS; an unreachable IdP or key endpoint can prevent it from validating tokens. Key rotation, TTL, and caching behavior depend on the library version and runtime component. To survive prolonged outages, an available, controlled JWKS distribution mechanism tested against the exact running implementation is required. Never hardcode keys or disable signature verification.

### 5.4 Availability Must Not Break Security Boundaries

When authorization checks fail, distinguish two concepts:

- **Fail closed**: deny the action if mandatory security conditions cannot be verified; preferred for sensitive permission changes and decisions lacking sufficient evidence.
- **Controlled degraded mode**: continue a pre-approved, authenticated subset of operations, bounded in time and permissions, based on still-valid cached data.

Do not use "fail open" to mean automatically granting admin rights, skipping MFA, allowing expired tokens, or accepting arbitrary scopes. Systems can present read-only states, defer sensitive operations, or instruct users to re-authenticate once the IdP recovers.

## 6. Availability Across Joiner – Mover – Leaver

### 6.1 Joiner: Safely Retryable Account Creation

Example flow: HR emits hire event → IAM validates attributes and identity → creates IdP account → applies default groups/roles → SCIM provisions to applications.

To ensure availability:

- Each event carries a stable identifier and an **idempotency key** so retries do not create duplicate users.
- Decouple event ingestion from each target system using durable queues; failure of one application must not lose the entire request.
- Separate retryable errors (timeouts, 429, 503) from errors requiring manual intervention (bad mapping, missing required attributes).
- Track per-target status: pending, succeeded, retrying, failed; reconcile until complete.
- Report "fully provisioned" only after verifying state at the required target systems.

### 6.2 Mover: Avoiding Privilege Accumulation When One Step Fails

An employee transferring from Finance to Operations needs old roles removed and new roles granted. If "new grant succeeds, old revocation fails," the person may retain both sets of permissions.

The design should treat permission changes as a **controlled workflow**: persist the desired state, prioritize privilege-reducing actions per policy, retry, and reconcile until all target systems converge. If atomic changes across multiple applications are not possible, detect and remediate transitional states.

### 6.3 Leaver: Security Criteria Are Typically Stricter Than Convenience Criteria

When a user leaves the organization, the goal is to disable new logins, prevent token refreshes, terminate sessions where supported, revoke groups/roles and permissions across connected applications, handle user-managed credentials, and verify no residual access remains.

A possible processing order:

1. Persist the termination event to durable storage and flag it for urgent processing.
2. Disable the central identity and block paths for obtaining new sessions/tokens.
3. Issue session/token revocation and permission removal commands to each application/SCIM target.
4. Reconcile outcomes per target; retry, alert, and escalate when thresholds are exceeded.
5. Check residual tokens and sessions according to each application's mechanisms; store audit evidence.

**Disabling an account in the IdP does not necessarily immediately invalidate already-issued JWTs.** If APIs only check signatures and token expiration, JWTs may continue to be accepted until `exp`. The design must define and verify the *maximum residual access window* according to resource risk.

### 6.4 Service Accounts and Workload Identity

Service accounts also have a lifecycle: creation, scope changes, credential rotation, and revocation. A secret expiring while the KMS or token endpoint is down can break inter-service communication. Use short-lived credentials or workload identity with redundant issuance paths and tested renewal conditions; avoid sharing service accounts across applications. When a service account is compromised, rapid revocation must still take priority over keeping untrusted connections alive.

## 7. Architectural Patterns for Fault-Tolerant IAM

### 7.1 Separating Synchronous and Asynchronous Flows

- **Synchronous when immediate results are required**: login, token issuance, authorization decisions for sensitive resources.
- **Asynchronous when bounded delay is acceptable**: SCIM provisioning, group updates, reconciliation, notifications, report exports.

Asynchronous flows require **at-least-once delivery**, idempotent consumers, retries with exponential backoff and jitter, dead-letter queues, controlled replay, target state tables, and periodic reconciliation. Durable queues increase fault tolerance, but do not guarantee every change applies instantaneously.

```mermaid
sequenceDiagram
    participant H as HR
    participant I as IAM Orchestrator
    participant Q as Durable Queue
    participant S as SCIM Target
    participant R as Reconciler
    H->>I: Leaver event (eventId)
    I->>I: Persist desired state = DISABLED
    I->>Q: Enqueue disable + revoke
    Q->>S: PATCH active=false / remove roles
    alt Target available
        S-->>Q: Success
        Q-->>I: Mark target confirmed
    else Timeout / temporary failure
        Q-->>Q: Retry with backoff
        Q-->>I: Alert if deadline exceeded
    end
    R->>S: Read back actual state
    S-->>R: Current roles / active state
    R->>I: Confirm or repair drift
```

For Leavers, the central disable path should be prioritized for immediate execution; the queue handles propagation and reconciliation at targets. If a target system still accepts separately issued credentials, disabling at the IdP does not substitute for revoking them at that target system itself.

### 7.2 Protecting Weak Dependencies

Apply reasonable timeouts, circuit breakers, bounded retries, and bulkheads to outbound calls to IdPs, directories, SCIM endpoints, and policy engines. Never retry a pending login request indefinitely; multiplying retries can crash an overloaded IdP faster.

When downstream returns `429 Too Many Requests`, honor `Retry-After` if present and apply backoff. For permission-modifying commands, retry automatically only when idempotency is guaranteed or state can be verified after an ambiguous failure.

### 7.3 Signing Keys, Certificates, and Clocks

Token signing keys and SAML/OIDC certificates directly affect availability. You should:

- Publish new keys before using them to sign if supported by the contract and IdP product; retain old keys for the acceptance window of existing tokens, then retire them on schedule.
- Monitor certificate expiration, unknown `kid` occurrences, signature error rates, and JWKS distribution latency.
- Maintain reliable time synchronization; excessive clock skew causes valid tokens to be rejected or widens acceptance windows improperly.
- Protect private keys in an appropriate key management mechanism with verified backup/recovery that does not expose keys.

Do not issue long-lived tokens merely to reduce IdP dependency. Balance token lifetime, refresh capability, and revocation speed.

## 8. Break-Glass and Administrative Access Recovery

**Break-glass access** is an approved emergency access path used when primary IAM/PAM/SSO fails. This is a high-risk recovery measure and should have:

1. A minimal number of emergency accounts with clearly defined permissions.
2. Strong authentication independent of the component being rescued; credentials stored securely and tested for usability.
3. An activation mechanism with approver/role separation when circumstances allow, short usage windows, and handover procedures.
4. Logging, alerting upon use, session/admin monitoring, and post-incident review.
5. Credential rotation, session revocation, and change verification immediately after closing the situation.

Break-glass paths must be **drilled**. If emergency authentication still depends on the same failing IdP, directory, or MFA device, it does not solve availability. Never use an unaudited, permanently shared admin account as a fallback plan.

## 9. Design Example: HR System and Internal APIs

Suppose an organization has:

- Employees logging in via OIDC SSO with MFA.
- Internal APIs receiving **JWT access tokens** and validating them at the gateway.
- IAM receiving Joiner–Mover–Leaver events from HR and pushing changes to SaaS apps via SCIM.
- Certain sensitive APIs requiring up-to-date policies/attributes.

### 9.1 Tiering Service Levels During Incidents

| State | New Login | APIs with Valid Tokens | Permission Changes / Leaver | Privileged Operations |
|---|---|---|---|---|
| Normal | Operational | Operational | Processed + reconciled | Via policy and MFA |
| Temporary IdP disruption | May fail | May continue if self-verifying JWT, valid keys, and no online check dependency | Persist events; execute available steps, alert on incomplete targets | Deny if mandatory checks are missing; use break-glass per procedure when needed |
| SCIM target disruption | Not necessarily affected | Not necessarily affected | Queue/retry/reconcile; alert on deadline breach, especially Leaver | Do not automatically expand permissions |
| Policy engine unavailable | Login may still work | Allow only under pre-approved degraded policy, if any | Defer unverifiable operations | Fail closed |
| JWKS keys need refresh while endpoint fails | May fail | Tokens with unknown `kid` cannot be verified | Continue persisting change requests and escalate | Do not bypass signature |

Here **"may continue"** refers to technical capability under a tested architecture, not a default guarantee of every IdP or library.

### 9.2 Establishing Clear Recovery Contracts

Example internal contract:

- Login SLO: 99.95% over 30 days; RTO after single-region loss: 30 minutes.
- API requests with valid access tokens: 99.99% SLO; gateway does not call IdP per request.
- SCIM Joiner: 95% completed within 5 minutes, remainder alerted with assigned owner.
- Leaver: each target system has its own revocation deadline; unverified targets appear on the dashboard with mandatory escalation.
- Break-glass: drilled periodically, immediate alert to security team on activation.

Each target must be validated for feasibility against the architecture and actual measurements; never copy these illustrative numbers blindly into production.

## 10. Observability, Alerting, and Runbooks

### 10.1 Minimum Dashboard

Monitor simultaneously:

- Success rate and p95/p99 latency of OIDC authorization/token endpoints; MFA and refresh token error rates.
- Token validation error rates broken down by `expired`, `invalid_signature`, `unknown_kid`, `issuer_mismatch`, and JWKS fetch errors.
- Health of IdP, database, directory, KMS/HSM, DNS, certificates, and cross-region links.
- Provisioning queue: depth, **oldest event age**, retries, dead-letter count, overdue Leavers, and drift between desired/actual state.
- Role/attribute change success rates, policy distribution lag, and detected residual access.
- Break-glass events, admin actions, and audit log latency/durability.

Propagate correlation IDs and event IDs end-to-end across HR → IAM → SCIM → applications, without logging access tokens, passwords, secrets, private keys, or unnecessary sensitive information.

### 10.2 Sample Runbook for an IdP Outage

1. **Verify scope**: where are new logins, refreshes, token validation, policy evaluation, and provisioning affected? Compare synthetic checks with live traffic.
2. **Isolate the fault**: check DNS/TLS, IdP, directory, MFA, database, JWKS, key service, network, and recent configuration changes.
3. **Stabilize the system**: prevent retry storms, shed load in a controlled manner, fail over to standby replicas/regions after confirming sync state.
4. **Protect boundaries**: do not pass unverifiable tokens; identify affected Leaver deadlines and sensitive permissions.
5. **Recover**: fail over or roll back per runbook, confirm issuer, keys, sessions, and policies remain accurate; verify new logins and ongoing API traffic.
6. **Post-incident reconciliation**: replay queues, review failed provisioning, Leaver events, revocations, audit gaps, and all break-glass actions.
7. **Record**: measure MTTD/MTTR, update SLOs, and re-test the failure scenario.

The IdP returning HTTP 200 again does **not** mean the incident is over: stuck offboarding events, stale policies, and missing logs still require remediation.

## 11. Testing Fault Tolerance Before Incidents Occur

Game days or chaos tests should be conducted in appropriate environments using safe test data and permissions:

| Scenario | Expected Behavior | Evidence to Collect |
|---|---|---|
| Stop one IdP instance | Load balancer shifts traffic, logins remain within SLO | Login success rate, latency, failover time |
| Loss of entire IdP region | Regional failover within RTO, consistent metadata/keys/issuer | Failover events, actual RTO, E2E transactions |
| JWKS endpoint failure | Tokens with valid cached keys handled per policy; unverifiable tokens rejected | `kid`, cache age, validation errors |
| SCIM target returns 503/429 | Events enter retry, zero lost events, no duplicate users/roles | Event ID, retries, DLQ, reconciliation |
| Leaver during SCIM outage | Central disable runs if available; failed targets flagged and escalated | Residual duration, per-target status |
| Signing key rotation | New tokens verify, old tokens handled per designed key lifecycle | `kid` before/after, JWKS, signature failure rate |
| Policy engine or directory failure | Decisions follow approved degraded policy; unverified privileges denied | Allow/deny decisions, audit trail |
| Audit channel loss | Behavior conforms to system policy without unacceptable loss of critical events | Log buffer, sink recovery, event counts |
| SSO admin login failure | Break-glass activated via independent path and audited | Who activated, timestamps, commands run, post-incident revocation |

From each test, measure **both availability and security correctness**. A test that "passes" because every request returned 200 while policies were bypassed is a failure.

## 12. Common Mistakes

**"Having two IdP instances is high availability."** If both share the same database, zone, key service, or broken DNS, a single point of failure remains. Inventory by failure domain.

**"Offline JWT validation completely solves IdP outages."** It only reduces dependency when validating tokens with matching keys and data. New logins, refreshes, revocations, and dynamic policies can still be affected.

**"Longer permission caching is always better."** Long caches boost short-term availability but extend the window for using stale permissions, especially during Movers or Leavers. Clear TTLs, invalidation/revocation, and resource classification are required.

**"SCIM returning 202/200 means the lifecycle step is done."** An API response does not replace verifying actual state in target systems, especially in multi-step workflows.

**"Allow temporary access when checks cannot run."** For sensitive operations, this can become an access vulnerability. Degraded mode is valid only when pre-designed with explicit boundaries.

**"Successful failover means we're done."** Queues, account states, sessions, roles, logs, and residual access must be reconciled after recovery.

## 13. Design Checklist and Review Questions

### Checklist

- [ ] Have separate SLOs been defined for new logins, refreshes, API validation, provisioning, revocation, and auditing?
- [ ] Have all dependencies been inventoried, especially databases, directories, MFA, JWKS/KMS, DNS, and policy engines?
- [ ] Have instance/zone/region failures been tested and RTO/RPO verified with real results?
- [ ] Have token/policy caches been designed with TTLs and strategies for revoked permissions?
- [ ] Are idempotent retries, dead-letter queues, reconciliation, and event-age alerts in place?
- [ ] Have per-target revocation deadlines been set and Leaver residual access measured?
- [ ] Is an independent, least-privilege, audited, and drilled break-glass path available?
- [ ] Have key rotation, certificates, backups, and data recovery mechanisms been verified?
- [ ] Are backlogged events and incorrect permissions reviewed after every failover?

### Scenario Exercises

**Scenario A.** The IdP is down for 12 minutes. APIs still accept issued JWTs for 15 minutes; an employee leaves at minute 2. Identify the ways that person could still retain access after the IdP account is disabled, and propose measures to shrink the residual window without calling the IdP on every request.

*Hint:* Consider access token lifetime, refresh tokens, applications using opaque tokens, application sessions, revocation events, sensitive APIs, and policy convergence time.

**Scenario B.** HR sends the same Joiner event three times due to a lost ACK while the SaaS target is returning 429. Design the event ID, idempotency, retry/backoff, per-target state tracking, and reconciliation so the user is created only once yet eventually receives full permissions.

**Scenario C.** Two IdP regions run active-active; after a replication failure, region A receives an account disable while region B continues allowing logins. State the invariant to preserve, acceptable consistency/failover choices, and post-recovery verification steps.

### Key Takeaways

IAM availability is the capability to sustain **correct identity and access control functions** when dependencies fail. Good design does not stop at multi-replica IdPs: it encompasses token and session controls, policy consistency, Joiner–Mover–Leaver durability, verifiable revocation, break-glass operations, and end-to-end recovery testing.
