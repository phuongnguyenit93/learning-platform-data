# Identity Provider Outage: Detection, Response, and Recovery When the IdP Is Disrupted

## 1. Context: An IdP Incident Extends Beyond the Login Screen

An **Identity Provider (IdP)** is the system that verifies identities and supplies authentication results to applications. In enterprises, the IdP is typically central to **Single Sign-On (SSO)** via OpenID Connect (OIDC) or SAML, integrating **Multi-Factor Authentication (MFA)**, user directories, and session/token issuance mechanisms. Depending on the architecture, the IdP also connects with IAM orchestration, **SCIM provisioning**, **RBAC/ABAC** policies, service accounts, and auditing systems.

An **Identity Provider outage** occurs when one or more IdP-dependent functions fail to complete properly within required timeframes. An outage may involve total service loss, a single region failure, the `/token` endpoint returning 503, MFA failing to send challenges, OIDC/SAML metadata becoming unreachable, or new verification keys not being distributed to applications.

Example: at 09:00, an IdP cluster suffers a database connection failure:

- Employees **who have not logged in** cannot complete SSO.
- Already-logged-in users **may continue** calling an API that verifies JWTs locally if tokens and public keys remain valid.
- Users attempting to refresh access tokens may fail.
- An application performing **token introspection** on each request may stop serving even when users already hold tokens.
- **Joiner** events may fail to create new accounts; **Mover** events may fail to update permissions; **Leaver** requests risk failing to fully disable sessions and target systems.
- Services obtaining tokens from the IdP via **client credentials** may stop once existing tokens expire.

Therefore, an incident cannot be assessed merely by asking "is the IdP returning HTTP 200?". One must know **which flows are affected, which permission states remain accurate, and how long recovery will take**.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize an IdP outage and distinguish failures in login, token issuance, token validation, identity administration, and provisioning.
2. Evaluate which applications can keep serving when the IdP loses connectivity, rather than assuming all sessions die or all sessions are safe.
3. Design approaches to reduce synchronous dependencies, implement failover, bound caches, handle revocation, and provide emergency administrative access.
4. Execute a response runbook following detection → isolation → mitigation → recovery → reconciliation.
5. Verify impacts on the **Joiner–Mover–Leaver (JML)** lifecycle and reduce **residual access** after an incident.

## 2. Understanding the Roles and Boundaries of the IdP

### 2.1 The IdP Is Not Synonymous with Every IAM Component

In a real deployment, a single product may bundle multiple roles; architecturally, however, they should be distinguished:

| Component | Primary Role | Related Failures |
|---|---|---|
| **IdP / SSO** | Authenticate users, coordinate login federation | New logins fail, SSO redirects break |
| **Authorization Server** | Issue access tokens, refresh tokens, and client tokens | APIs fail to get new tokens; workloads fail upon token expiry |
| **Directory / identity store** | Store accounts, attributes, lock/disable status | Logins or identity updates fail if the IdP depends on it directly |
| **MFA provider** | Verify additional authentication factors | Logins stall or are denied when MFA is mandatory |
| **Resource server / API gateway** | Validate tokens and enforce access permissions | May continue or stop depending on local validation vs. introspection |
| **Policy Decision Point (PDP)** | Evaluate policies, roles, attributes | Dynamic authorization decisions unavailable or using stale policies |
| **IAM orchestrator / SCIM client** | Propagate account/group changes per JML | Provisioning and revocation at target apps are delayed |
| **Audit / SIEM / PAM** | Monitor, alert, support privileged administration | Reduced visibility and incident response capability |

An **IdP outage** is an operational event; an **IAM outage** is a business-function impact. The two concepts are related but not necessarily identical.

### 2.2 Dependency Diagram

```mermaid
flowchart TB
    HR["HR / identity source"] --> ORCH["IAM JML Orchestrator"]
    ORCH --> IDP["IdP / Authorization Server"]
    ORCH --> QUEUE["Durable queue / SCIM"]
    QUEUE --> SAAS["SaaS / target apps"]
    DIR["Directory / DB"] --> IDP
    MFA["MFA / KMS / DNS / TLS"] --> IDP
    USER["User"] --> APP["Application / SSO Client"]
    APP --> IDP
    IDP --> TOK["Access token / session"]
    TOK --> API["API / Resource Server"]
    JWKS["JWKS key distribution"] -. "key cache" .-> API
    IDP --> JWKS
    PDP["RBAC / ABAC PDP"] --> API
    ORCH --> AUD["Audit / SIEM"]
    IDP --> AUD
    API --> AUD
```

The diagram illustrates logical dependencies. Depending on the system, a single cluster may run both the IdP and authorization server; JWKS may be served by the IdP itself or dedicated trusted distribution infrastructure. Actual dependency paths must be verified before designing redundancy.

## 3. What Forms Can an Outage Take?

| Failure Scope | Observed Symptoms | Diagnostic Questions |
|---|---|---|
| **Entire IdP cluster** | New logins, refreshes, token issuance simultaneously time out or 5xx | Do load balancers, DB, storage, DNS, or networking share an issue? |
| **Single zone or region** | Only a subset of users/endpoints fail; traffic shifts to healthy areas | How are routing, replication, and session continuity behaving? |
| **External MFA dependency** | Logins reach the challenge step and stall | Is primary/password auth healthy while the MFA channel fails? |
| **Token endpoint** | `/authorize` runs, but code exchange/refresh fails | Isolated `/token` failure, client authentication, or signing service? |
| **JWKS / key rotation** | Sudden spike in `unknown_kid` or `invalid_signature` | Was the new key published, cache refreshed, and issuer accurate? |
| **Metadata/certificate** | OIDC discovery or SAML federation breaks | Expired certificate, changed metadata, wrong issuer/ACS/redirect URL? |
| **Directory / policy store** | A subset of users cannot log in; wrong attributes/permissions | Read replica lag, LDAP/DB connectivity, mismatched policy version? |
| **Overload / rate limit** | 429s, rising p99 latency, retry storms | Login surge, bot traffic, or uncontrolled client retries? |
| **Logic / configuration issue** | Multiple systems reject new tokens despite healthy infrastructure | Changed `iss`, `aud`, signing algorithm, or client configuration? |
| **Security incident** | IdP must be isolated due to suspected compromise | Should the issuer be halted, keys rotated, and investigation started instead of immediate failover? |

For a **partial outage**, only specific tenants, clients, realms, regions, browsers, or authentication methods are affected. Simple health checks may miss this—for instance, `GET /health` returning 200 while real logins fail due to MFA or database issues.

## 4. What Actually Happens to Sessions and Tokens?

### 4.1 Distinguishing IdP Sessions, Application Sessions, and Access Tokens

The following states have different lifetimes and validation mechanisms:

- **SSO login session at the IdP**: lets users sign into federated apps while the IdP operates. IdP downtime typically breaks creating or checking new SSO sessions.
- **Local application session**: an app can maintain its own session cookie after receiving an IdP assertion/token. If its local session store is healthy, this session may keep working.
- **Access token**: used to call APIs; can be a self-verifying JWT or an opaque token requiring introspection, depending on design.
- **Refresh token**: used to request new access tokens, usually requiring a working authorization server; may be rejected if the session was revoked.
- **SAML assertion**: a signed authentication message generated at SSO time; once the Service Provider establishes its own session, subsequent requests may not call the IdP again until session/reauthentication expires.

The statement "users can still log in" must specify what it means: do those users **hold an active application session**, or can they **complete a new SSO transaction**?

### 4.2 Behavior Matrix When the IdP Loses Connectivity

| Scenario | Ability to Continue | Conditions and Limitations |
|---|---|---|
| New OIDC login | Usually no | `/authorize`, `/token`, or MFA verification may require the IdP online |
| OIDC app with existing local session | Possible | Local session store, authorization logic, and lifetime limits remain intact |
| API verifying JWTs locally | Possible | Signature, `iss`, `aud`, `exp`, `nbf`, and permissions valid; required keys present |
| API using per-request opaque token introspection | Usually affected | Needs introspection endpoint; any cache must have bounded TTL and clear policy |
| API needing online PDP/attributes | May be affected | If policy engine is unavailable, follow approved strategy |
| Refresh token | Usually no | Authorization server must accept refresh requests |
| New M2M client credentials | Usually no | Workloads cannot obtain new tokens when the token endpoint is broken |
| SAML Service Provider with existing session | Possible | Local session persists; no new SAML assertion needed |
| Federated SSO logout | May fail to complete | Back-channel/front-channel logout depends on IdP and applications |

**No caching mechanism is permitted to turn a token with an invalid signature, wrong audience, or expired timestamp into a valid one.** Caches help locate already-trusted data for a bounded period; caches do not replace proving a request is authorized.

### 4.3 Timeline Example

Suppose:

- 10:00: a JWT access token is issued with `exp=10:15`.
- 10:02: the IdP loses all connectivity.
- 10:05: the resource server still holds the JWKS key and validates JWTs locally.
- 10:08: HR records the user's departure, but the disable request at the IdP cannot complete.
- 10:15: the old token expires; refresh cannot execute while the IdP remains down.

From 10:08 until at most 10:15, the user **may** still access the API if the token remains valid and no independent blocking mechanism exists. This maximum window applies only to that specific token; application sessions, other tokens, standalone SaaS credentials, and clock skew can create different residual windows. State must be measured at **each enforcement system**, not inferred solely from IdP status.

## 5. Safe Choices in Degraded Mode

**Degraded mode** is a predefined operating mode providing partial functionality when a critical dependency fails. It must have explicit scope, entry/exit conditions, TTLs, and logging.

| Requirement | Generally Appropriate Approach | What to Avoid |
|---|---|---|
| View low-sensitivity data with an existing valid JWT | Allow if token validation and API authorization remain intact | Accepting expired tokens or unknown `kid`s |
| Approve wire transfers / change admin roles | Deny or queue request if mandatory checks are missing | Bypassing MFA, approval steps, or PDP |
| Create Joiner account | Persist request durably; process after IdP recovers | Creating ad-hoc local accounts unlinked from canonical identity |
| Revoke Leaver access | Disable via remaining active paths, prioritizing targets and alerting; reconcile | Marking "revoked" merely because a message was enqueued |
| Unable to issue new M2M tokens | Limit functionality or use a pre-approved, tightly constrained fallback | Using a permanent shared secret to replace tokens |
| Administrators unable to log in | Activate a pre-drilled independent break-glass path | Disabling MFA tenant-wide or granting bulk admin access |

### 5.1 Fail Closed and Read-Only Mode

**Fail closed** means denying when a mandatory security condition cannot be verified. An API requiring current role data from a PDP that cannot reach the PDP can deny privileged write operations while still permitting certain read operations based on valid tokens and already-verified policies, provided this was designed and approved.

Principle: **Never expand permissions because the IdP is broken.** Separate the availability decision (can the request be served?) from the authorization decision (is the request permitted?).

### 5.2 Caches Must Have Lifetimes and Risk Limits

Classify caches by purpose:

1. **JWKS cache**: stores public keys to verify signatures; must handle key rotation and revoked keys.
2. **Introspection cache**: temporarily caches token active results; increases risk of continuing to accept revoked tokens within the TTL.
3. **Policy/attribute cache**: uses older decisions when the control plane is unavailable, creating risk that newly changed roles or attributes are not yet applied.
4. **Application session store**: continues local sessions; must account for timeouts, logout, and forced reauthentication.

A practical strategy sets **shorter TTLs for high-sensitivity decisions**, consumes independent revocation events whenever possible, and restricts cached-data fallback to low-risk read flows. Appropriate TTLs must be tested against the product and aligned with the organization's revocation requirements.

## 6. Reducing Runtime API Dependency on the IdP

### 6.1 Verifying JWTs at the Resource Server

With signed JWTs, APIs can validate locally without introspecting every request. Full checks include:

- Verify signature using allowed algorithms and keys from a trusted source; handle `kid` properly.
- Strictly match `iss` (issuer) and `aud` (audience) for the protected API.
- Check `exp`, `nbf`, and related time constraints with small, bounded clock skew.
- Check required scopes, roles, and ABAC conditions; claims data may lag behind the authoritative source.
- Prevent token-type confusion: accept only access tokens matching the API's expected format, issuer, audience, and policy.
- Establish a public-key cache refresh strategy; do not implicitly accept unknown `kid` values when the JWKS endpoint is unavailable.

Example **Spring Security OAuth2 Resource Server** configuration for JWT:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.org/realms/workforce
          jwk-set-uri: https://id.example.org/realms/workforce/protocol/openid-connect/certs
```

Explicitly configuring `jwk-set-uri` can help the application know the key endpoint at startup without calling discovery metadata during initialization; `issuer-uri` still enforces the issuer. **This does not guarantee handling new tokens if JWKS is unreachable**: initial caching, TTL, refresh, and validation depend on the library version and actual configuration. Test the deployed version, especially during key rotation.

Beyond validating the JWT, the application must still enforce endpoint-specific authorization. A cryptographically valid JWT does not automatically authorize every API.

### 6.2 Decision Model During an Outage

```mermaid
flowchart TD
    A["API receives request"] --> B{"Valid token / session present?"}
    B -- "No" --> X["401 / require authentication"]
    B -- "Yes" --> C{"Signature, issuer, audience, expiry checks pass?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Mandatory permissions verifiable?"}
    D -- "Yes" --> E{"Policy allows?"}
    D -- "No" --> F{"Pre-approved degraded policy for this flow?"}
    F -- "No" --> G["Safe deny / defer"]
    F -- "Yes" --> H["Check TTL + permission limits"]
    H --> E
    E -- "Yes" --> I["Process and write audit"]
    E -- "No" --> J["403 / deny"]
```

The diagram is a **decision model**, not complete code. If the token cannot be verified, do not route to a degraded policy to bypass authentication. If the client has no token yet, the application still requires a valid token issuance flow.

### 6.3 Notes for OIDC, SAML, and Legacy Applications

**OIDC:** validate authorization codes, state/nonce, and redirect URIs during login; never implement a "login bypass" when `/authorize` fails. If the application maintains its own session, it must enforce timeouts and session revocation capability.

**SAML:** the Service Provider must only accept assertions with valid signatures, matching recipient/audience, valid lifetimes, and replay protection. When the IdP fails, new assertions stop arriving; existing SP sessions may continue under designed policy. Never extend assertion lifetimes or skip signature checks to restore logins.

**Legacy applications:** if they depend on an online IdP for every request or query the directory on every screen, measure actual behavior before claiming token caching at a gateway is sufficient. Session architecture improvements, circuit breakers, or protocol migration paths may be needed while preserving authentication guarantees.

## 7. Designing Failover for the IdP

### 7.1 Redundancy by Failure Domain, Not Just Instance Count

A realistic high-availability IdP must evaluate:

- Multiple instances across independent hosts/zones.
- Database, directory, session cache, and transaction state; their RPO/RTO and consistency.
- DNS, load balancers, TLS certificates, reverse proxies, NAT, and outbound networking.
- KMS/HSM, signing keys, OIDC discovery, JWKS, SAML metadata, and session encryption keys.
- MFA, email/SMS/push channels, clock/time sync, and external federated providers.
- Client configurations, redirect URIs, realms/tenants, group mappings, policies, and admin permissions.

Two IdP instances sharing a single database can still fail together. Two regions sharing a single signing key service likewise lack the intended independence.

### 7.2 Active-Passive and Active-Active

| Deployment Style | Advantages | Risks to Resolve |
|---|---|---|
| **Active-passive** | Clear regional failover path; fewer write conflicts | Failover RTO, data freshness, configuration and keys at standby site |
| **Active-active** | Load distribution and ability to continue when one region is lost | Replication/consistency, network partitions, session conflicts, and account disable operations |

Ensure the **issuer trusted by applications** and metadata/keys/claims remain compatible when rerouting. Changing `iss` to a new untrusted hostname causes tokens to be rejected. Conversely, automatically adding an unvetted issuer to "rescue logins" expands the trust boundary.

Do not assume DNS failover alone suffices: resolver TTLs, existing connections, cookie domains, session continuity, certificates, and discovery caching all matter. Test end-to-end from browsers and API clients.

### 7.3 Security-Significant Data Failover

In IAM, **disabled** status, revoked sessions, revoked refresh tokens, and role removals require special scrutiny. For example:

1. Region A receives `disable user U` and returns success.
2. Replication to region B lags.
3. Region A fails; traffic routes to B.
4. Region B still sees `U.active=true` and allows login.

This is a security failure caused by **stale identity state**, even if login availability looks high. Define an invariant: *once disablement is confirmed complete per contract, failover paths must not grant access based on stale state beyond acceptable thresholds*. Mitigations may include prioritized revocation replication, watermark/version checks before failover, fencing old writers, restricting logins in lagging regions, and immediate post-failover reconciliation. Feasibility depends on the DBMS and topology.

### 7.4 Key Rotation and JWKS Availability

Key rotation must be rehearsed alongside outages:

1. Distribute new public keys to verifiers before the IdP starts signing with the new key, where product and process allow.
2. Keep old public keys published long enough to verify unexpired tokens per policy.
3. Monitor `unknown_kid` or `invalid_signature` errors after key rollover.
4. Revoke compromised keys under a dedicated incident procedure; a compromise may require immediate token invalidation rather than keeping acceptance solely for availability.

Never copy private signing keys across regions in an uncontrolled manner. Key management, retrieval permissions, and backups must be approved, audited, and restore-tested.

## 8. Identity Lifecycle During an IdP Disruption

An IdP outage affects **Joiner–Mover–Leaver** asymmetrically:

### 8.1 Joiner: Missing Permissions Disrupt Work

A new employee requires identity verification, IdP account creation, group/role assignment, and provisioning to target applications. When the IdP is down, **persist the request into a durable store/queue**, clearly report `PENDING_IDP` status, and execute idempotent retries once service recovers.

Never create ad-hoc local backup users across SaaS apps while bypassing canonical identity mapping. That creates duplicate accounts, lacks auditability, and complicates later revocation.

### 8.2 Mover: Permission State Can Drift Across Targets

Someone transferring from group A to group B must lose old permissions and gain new ones. If role removal has not reached a SaaS target while adding role B succeeded, the user can hold both permission sets simultaneously.

The IAM orchestrator should persist **desired state**, audit every transition, and reconcile **actual state** from target apps. For sensitive roles, prioritizing old-role removal or blocking privileged actions until state converges may be necessary.

### 8.3 Leaver: Prioritize Revocation and Record Drift

A Leaver event should be acted upon immediately along any remaining healthy paths:

1. Persist the termination event and effective timestamp in durable storage with a unique event ID.
2. Send `disable` to the IdP if the endpoint is reachable; on failure, record `PENDING_CRITICAL` and alert.
3. Issue session/token revocation, group/role removal, and disablement to each target via approved paths; do not wait for all targets to be synchronous before processing independent ones.
4. Check actual outcomes at targets; clearly record confirmed, retrying, failed, or unreachable.
5. After IdP recovery, replay/reconcile all incomplete requests and verify each target's **residual access** window.

**IdP disablement does not mean all JWTs, application sessions, and other credentials are instantaneously revoked.** This is especially critical when APIs verify JWTs offline or SaaS apps maintain independent sessions.

Example workflow tracking record (illustrative values):

```json
{
  "eventId": "hr-leaver-20261123-0087",
  "subjectId": "user-0087",
  "desiredState": "DISABLED",
  "effectiveAt": "2026-11-23T09:00:00Z",
  "targets": {
    "central-idp": "PENDING_CRITICAL",
    "payroll-saas": "CONFIRMED_DISABLED",
    "crm-saas": "RETRYING"
  }
}
```

This record is not a standard SCIM schema. It illustrates **per-target request tracking**. Production requires PII protection, event integrity, appropriate retention, and auditing.

### 8.4 Service Accounts and Workload Identity

OAuth 2.0 `client_credentials` flows or workload token issuance may also depend on the authorization server/IdP. Services holding valid tokens keep running until token expiry, while obtaining new tokens may fail. Use multi-region issuers, preflight key distribution, and bounded retries where appropriate; never extend credential lifetimes indefinitely or hardcode shared secrets as a rescue path.

With workload identity federation, verify the exact issuer and trust chain in use; a workload does not necessarily depend on the workforce IdP. Assess based on actual topology rather than lumping all machine accounts together.

## 9. Runbook for Handling an Identity Provider Outage

A runbook needs assigned owners, failover authorization, out-of-band communication channels outside primary SSO, emergency credential storage, and criteria for declaring recovery. Below is a practical framework.

### Phase A — Detection and Confirmation (T0)

1. Check **synthetic logins** for OIDC and SAML across multiple regions/tenants; inspect `/authorize`, `/token`, refresh, MFA, and JWKS.
2. Check error rates, timeouts, 429/5xx, p95/p99 latency, recent DNS/TLS changes, signing keys, and config changes.
3. Distinguish an IdP outage from a single-app outage: multiple clients failing login while a JWT API stays healthy looks different from an isolated resource server failure.
4. Identify affected tenants, user cohorts, applications, regions, new vs. existing users, and machine services.
5. Classify the incident: infrastructure, configuration, upstream provider, or suspected compromise. If key or admin account compromise is suspected, transition to the appropriate security incident response procedure.

### Phase B — Stabilization and Impact Mitigation

1. Activate incident coordination (incident commander, operator, security contact) using communication channels independent of the broken SSO.
2. Curb retry storms, cap login retries, and freeze out-of-band configuration changes outside the response process.
3. Allow **only flows designed to operate offline** to continue, with valid JWTs/sessions and verifiable permissions.
4. Durably record JML events, prioritize Leavers, and alert on potential residual permissions.
5. If admin access is required, use pre-provisioned and drilled **break-glass** access with logging and procedural approval.
6. Choose failover/rollback based on evidence of data, keys, and configuration; verify freshness of disabled states before shifting traffic.

### Phase C — Service Recovery

1. Restore health of the IdP and its dependencies (DB, directory, MFA, network, KMS).
2. Test actual OIDC authorization-code flows and SAML SSO, **not** just pinging health endpoints.
3. Verify issuer, client redirects, certificates, JWKS, sessions, token refreshes, MFA, policies, and logout/revocation.
4. Ramp traffic gradually; monitor load, login success, token errors, and queues.
5. Clear provisioning/revocation backlogs using idempotent retries; verify each target.

### Phase D — Reconciliation and Incident Closure

1. Reconcile all JML events generated during the outage against actual state in the IdP and each target application.
2. Prioritize verifying all Leavers, privileged role changes, break-glass sessions, and token/credential revocations.
3. Check for gaps in audit logs and recover from buffers or independent sources if available.
4. Revoke emergency access, rotate used credentials per policy, and verify no unauthorized sessions/roles remain.
5. Document timeline, MTTD, MTTR, actual RTO, SLO/error budget impact, root cause, and preventive actions.

**Never close an incident merely because the login page works again.** If unapplied Leaver events, stale roles, or unreconciled audits remain, security impact persists.

## 10. Monitoring and Alerting for Early Detection

Measure metrics by **functional flow**, not just host resources:

| Signal | Meaning | Recommended Action |
|---|---|---|
| Synthetic OIDC/SAML login failure | Real login experience is failing | Page on-call, inspect authorize/token/MFA |
| `/token` 5xx, timeout, p99 | Unable to issue tokens | Check authorization server, DB, signing service |
| Rising refresh failures | Users may lose sessions over time | Track impact against token TTL/app sessions |
| JWKS fetch errors, unknown `kid` | APIs may fail to verify new tokens | Check key rotation/metadata/cache |
| API JWT validation errors | Could indicate clock, issuer, audience, key issue, or attack | Isolate root cause; do not disable checks |
| Introspection timeout | Resource server depends on online IdP | Check circuit breaker, TTL, and impact scope |
| SCIM backlog / oldest event age | JML is delayed | Prioritize Leavers, retry, and reconcile |
| Leaver residual access age | Departed user permissions still exist | Escalate to security per deadline |
| Break-glass activation | Emergency privileged access used | Alert Security immediately, preserve evidence |
| Audit pipeline delivery lag | Loss of security visibility or delayed logs | Restore sink, identify event gaps |

### 10.1 Dedicated SLI/SLO and RTO/RPO for the IdP

Metrics to define upfront:

- **Login availability SLI** = percentage of valid login transactions completing successfully within the latency threshold.
- **Token issuance availability SLI** = percentage of valid token requests handled successfully; split authorization code, refresh, and client credentials.
- **Provisioning latency** = delay from event acceptance until the target confirms the desired state.
- **Revocation latency** = time from when revocation is needed until enforcement points confirm access is blocked.
- **RTO** = target time to restore a function; **RPO** = target acceptable data loss.

For example, a 99.95% login SLO over 30 days equals **21.6 minutes of time-based error budget** when using time-based measurement with appropriately distributed traffic. If the SLI counts requests, the error budget must be calculated in transactions. These figures are illustrative only, not universal standards for every organization.

Monitor **security correctness** alongside availability: a login flow that unexpectedly lets MFA be bypassed might report success while violating safety requirements.

## 11. Break-Glass: Administrative Access Path When SSO Is Unusable

Break-glass is an approved privileged access recovery mechanism for emergencies. A sound design requires:

- As few accounts as possible, defined permission scope, and never used for daily operations.
- An authentication path **independent of the failing component**, strong authentication, and secure credential storage.
- Activation and approval procedures (when feasible), time boxing, logging, and immediate alerting upon use.
- Full auditability of all changes made, session revocation, and credential rotation post-incident.
- Periodic drills, especially simulating MFA, directory, or IdP loss.

A "backup" admin account that still needs to contact the failing IdP to verify authentication is not an effective break-glass path. Conversely, a shared, static-password, unaudited admin account creates major new risk.

## 12. Outage Drills: Scenarios Requiring Evidence

| Test | What to Confirm | Data to Collect |
|---|---|---|
| Stop one IdP instance | Logins continue via healthy instances within SLO | Login rate, latency, health transitions |
| Loss of one IdP region | Failover within RTO with matching issuer, keys, and sessions | Failover time, end-to-end login, policy version |
| Block `/token` | Login/refresh/client credentials fail as expected; existing APIs diverge by validation mode | Token endpoint errors, API acceptance timeline |
| Block JWKS while cache holds keys | Old tokens verify per policy; unknown `kid` rejected | Cache age, `unknown_kid` logs |
| Rotate signing keys during network fault | Signature validation is not automatically disabled | New/old `kid`, validation failure rate |
| MFA provider outage | Denied/degraded per pre-approved plan | Login traces, policy decisions, alerts |
| Directory lag during failover | Disabled accounts do not become active | User state across both regions, replication watermark |
| SCIM target failure during Leaver | Healthy paths still disable; failing targets retried/escalated | Target states, residual access window |
| Audit path broken | Handled per policy; exact log gap known | Event counts, buffer durability |
| Break-glass activation | Emergency access works via independent path and logs fully | Who activated, commands executed, cleanup |

A drill's finish line is not merely "users can log in again," but also "no unauthorized permissions or forgotten revocations remain after recovery."

### Sample Acceptance Criteria

A failover test might define criteria such as:

1. Synthetic logins succeed through a real OIDC flow after regional cutover, within the defined RTO.
2. JWTs issued by the new region carry valid issuer/audience and verify at resource servers; tampered tokens are still rejected.
3. No recently disabled accounts are reopened by a stale replica.
4. Every Leaver event during the test has recorded target-level confirmation or escalation.
5. Break-glass audits and config changes are traceable; no emergency permissions persist after conclusion.

## 13. Common Mishandling Patterns

**"If the IdP is down, turn off API authentication."** Dropping signature, issuer, or audience checks exposes APIs to forged tokens. Keep authentication boundaries intact and rely on pre-approved degraded modes.

**"Offline JWT means Leavers are already blocked."** Validly signed JWTs can persist until `exp`; short token lifetimes, appropriate revocation/invalidation, and measuring residual access at each API are required.

**"Two regions make us automatically safe."** Replication lag can revert a disabled user back to active on the standby region. Consistency and versioning of security-significant state must be checked.

**"Copy tokens or secrets to rescue the system."** Passing tokens over logs/chat, hardcoding secrets, or using shared accounts typically spawns new incidents. Use designed, audited, scoped credential recovery paths.

**"If the MFA provider fails, turn off MFA system-wide."** This breaks policy and opens accounts to attack. Use only pre-approved fallbacks tailored to each risk tier.

**"Applications returning 200 mean we are recovered."** Backlogged SCIM queues, role mismatches, and audit gaps can persist long after HTTP health turns green.

**"Just restart the IdP."** Restarting may clear symptoms while hiding root causes in DB, KMS, DNS, certificates, key changes, or attacks; investigate and preserve evidence.

## 14. Operational Checklist: Before, During, and After an Outage

### Before an Incident

- [ ] Map the dependency chain across OIDC/SAML, directory, MFA, DB, KMS, JWKS, DNS, SCIM, and policy.
- [ ] Classify new logins, existing sessions, JWT/opaque APIs, M2M, and JML by IdP outage impact.
- [ ] Define SLOs, RTO/RPO, and revocation deadlines by system/sensitivity.
- [ ] Drill failover, key rotation, signing service failures, and disabled-state consistency.
- [ ] Maintain durable queues/idempotency/reconciliation for JML, with dedicated alerts for Leavers.
- [ ] Maintain runbooks, assigned owners, communication channels, and an independent break-glass path.

### During an Incident

- [ ] Confirm scope using synthetic logins and end-to-end telemetry.
- [ ] Enforce required authentication, authorization, and auditing; keep degraded mode bounded.
- [ ] Avoid retry storms; distinguish upstream failures, 429s, and misconfigurations.
- [ ] Write JML requests to durable storage and flag unconfirmed Leavers.
- [ ] If failing over, verify issuer/keys, sessions, policies, and freshness of revoked/disabled states.

### After an Incident

- [ ] Test new logins, refreshes, client credentials, JWT validation, and SAML.
- [ ] Reconcile all Joiner–Mover–Leaver events per target and drain backlogs.
- [ ] Audit residual access, privileged sessions, credentials, and audit gaps.
- [ ] Revoke break-glass access, document the incident, verify RTO/RPO/SLO, and update runbooks.

## 15. Self-Check Questions

**Question 1.** Why can a JWT-based API keep operating during an IdP outage while an API performing per-request introspection fails? Under what conditions must the JWT API also reject requests?

*Hint:* Consider JWKS caching, unknown `kid`, `iss`/`aud`/`exp`, dynamic permissions, and revocation.

**Question 2.** An employee is disabled at 11:05 when IdP region A fails, but region B has not received the replication and still allows login. Describe the risk and the checks required before failover.

*Hint:* Confirmed disable state, replication watermark, event ordering, fencing, and security invariant testing.

**Question 3.** During a 20-minute outage, HR emits 15 Joiner events, 4 Mover events, and 2 Leaver events. The SCIM client records success on one SaaS app but fails on two others. What should the runbook record, in what order should actions be prioritized, and when can lifecycle processing be declared complete?

*Hint:* Per-target desired/actual state, idempotent retries, revocation deadlines, residual access, and auditing.

**Question 4.** A team wants to reduce login outages by disabling MFA when the provider fails. What evidence and alternatives would you require to improve availability while preserving security?

*Hint:* Independent backup MFA, access scope, risk labels, break-glass, monitoring, and drills.

## 16. Conclusion

An **Identity Provider outage** simultaneously tests SSO architecture, token design, policies, and identity lifecycle management. A resilient system must answer three questions: **who can still authenticate, which permissions remain valid, and how far revocation states have propagated**. Prepare explicit degraded-mode boundaries, strict token validation, identity-state-aware failover, drilled break-glass access, and full post-recovery Joiner–Mover–Leaver reconciliation. True IAM availability is the ability to maintain functions **accurately and securely**, not merely bringing the login page back online.
