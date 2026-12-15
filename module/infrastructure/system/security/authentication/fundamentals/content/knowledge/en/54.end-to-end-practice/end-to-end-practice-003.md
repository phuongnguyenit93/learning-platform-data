# Choosing the Right Credential — Decision-Making Practice for Authentication Systems

## Practice Context

You are on the IAM design team for a SaaS platform named An Tam Cloud. The platform serves mid-to-large enterprises, storing customer data, contracts, and orders; it supports payments, tenant administration, partner integrations, and cloud workloads. Currently, the system uses passwords for users, TOTP on some accounts, long-lived API keys for service accounts, and client secrets stored in environment variables for CI/CD pipelines.

Following a credential stuffing wave, the team discovered several passwords reused from external breaches. An employee was also tricked into entering an OTP on a phishing site. During a subsequent audit, the team found a shared API key used across multiple workers and a client certificate with no clear owner. Leadership asked to redesign the credential policy without forcing the same method onto every principal.

Your task is to **choose suitable credentials by principal, asset, action, and threat model**, then describe how credentials are enrolled, used, rotated, revoked, and verified. The deliverable must explain why a credential fits a given context, what residual risks remain, and which accompanying controls are needed.

This is a capstone practice for the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module covers credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery; the goal is to know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows. Organizations, figures, roles, and scenarios in this exercise are hypothetical for decision-making practice.

## 1. Objectives and Deliverables

After this practice, you can:

- Classify principals: human user, privileged user, external partner, service workload, and CI/CD workload.
- Classify assets, actions, and consequences if a credential is compromised.
- Build a threat model for credential theft, phishing, replay, brute force, recovery abuse, and key compromise.
- Compare passwords, TOTP, push MFA, passkeys/security keys, client certificates, API keys, managed identities, and workload federation.
- Select credentials based on assurance, phishing resistance, replay resistance, key protection, usability, and operational cost.
- Design the credential lifecycle from issuance/enrollment through rotation, revocation, recovery, and decommissioning.
- Distinguish authentication from authorization; define audience, scope, session, and delegation.
- Write test cases proving invalid or revoked credentials are rejected.

**Required deliverable** is a credential decision record containing:

1. Principal and action classification table.
2. Threat model and trust boundaries.
3. Credential selection matrix with rationale.
4. Enrollment/login or service authentication flows.
5. Session/token and authorization rules.
6. Recovery, rotation, and revocation plan.
7. Test plan and acceptance evidence.
8. List of assumptions, exceptions, and residual risks.

## 2. An Tam Cloud System Profile

### 2.1. Components

| Component | Function | Data/Permissions |
| --- | --- | --- |
| Customer Portal | Enterprise users manage orders | Tenant-scoped data |
| Tenant Admin Console | Manage users, roles, and integrations | Tenant-level administrative privileges |
| Platform Operations | An Tam Cloud staff operating the platform | Can affect multiple tenants |
| Partner API | Partners send/receive order statuses | Contract- and scope-bound API |
| Order Service | Processes orders | Order read/write permissions |
| Payment Service | Creates payment intents and payment status | Sensitive financial operations |
| Reporting Worker | Generates asynchronous reports | Reads data granted per task |
| CI/CD Pipeline | Builds and deploys workloads | Can modify production |

### 2.2. Principals

| Principal | Trust Context | What Needs Protection |
| --- | --- | --- |
| Customer user | Browser/mobile, untrusted network | Account and tenant data |
| Tenant admin | Browser and tenant admin privileges | Roles, user lifecycle, integrations |
| Platform operator | Employee device, privileged workstation | Entire platform and multiple tenants |
| External partner client | External organizational system | API contract and shared data |
| Order/Payment workload | Internal cloud runtime | Calling right services and scopes |
| Reporting worker | Job runner/queue | Processing only authorized tasks |
| CI/CD workload | Pipeline and build environment | Deploying right repo, branch, environment |

### 2.3. Assets and Impact Levels

| Asset | Impact if Compromised | Reference Priority |
| --- | --- | --- |
| Customer account | Exposure or modification of tenant data | High |
| Tenant admin account | Add users, change roles, configure integrations | Very high |
| Platform operator account | Impact multiple tenants and control plane | Critical |
| Partner API credential | API access per contract | High, depending on scope |
| Payment workload identity | Create or alter payment intents | Critical |
| Reporting worker identity | Read/export data across tenants if misconfigured | High |
| CI/CD deploy identity | Alter artifacts or production workloads | Critical |

Priority levels are only initial assessments. The team must determine owners, blast radius, data classification, and specific actions before finalizing policy.

## 3. Step 1 — Threat Model Analysis

Before selecting technology, answer these questions:

- Can an attacker obtain passwords from breaches, phishing, or malware?
- Can an attacker relay OTPs or trick users into approving pushes?
- Can private keys be exported, copied from images, or leaked via CI logs?
- Can tokens be replayed, used against the wrong audience, or stored in queues?
- Can recovery email/phone be hijacked or support socially engineered?
- Do multiple services share a single API key?
- Are credentials issued by a trusted issuer/CA for the right environment?
- Might any validator miss revocation events or use stale caches?

### 3.1. Threat Register

| Threat | Principal/Asset | Signals | Controls to Consider |
| --- | --- | --- | --- |
| Credential stuffing | Customer user | Login failures from many sources, password reuse | MFA/passkey, breached password checks, rate limit |
| Phishing/OTP relay | Customer user, tenant admin | Anomalous login context, MFA challenge sequence | Passkey/security key, origin binding, step-up |
| MFA fatigue | User/admin | Multiple push denies/timeouts then approval | Number matching, challenge limit, alerts |
| Session theft | User/operator | Session reuse from another context | Secure cookie, session revoke, short lifetime, device/risk checks |
| API key leakage | Partner/workload | Key appears in repo/log or anomalous requests | Per-client key, secret manager, scope, rotation |
| Certificate compromise | Workload | Certificate/private key copied or used from unknown runtime | mTLS, short-lived cert, attestation, revocation |
| Token replay | User/workload | Reuse of nonce, refresh token, or proof | One-time consume, token family, sender constraint |
| Recovery abuse | User/admin | Recovery method changed right after risky login | Step-up, proofing, hold, notification |
| CI/CD trust abuse | Pipeline | Token issued from unexpected branch/repo | Workload federation with subject/environment constraints |

### 3.2. Trust Boundaries

~~~mermaid
flowchart TD
    H[Human user / admin] -->|Password, passkey, MFA| IDP[Identity provider]
    P[Partner system] -->|Client credential| EDGE[API gateway]
    CI[CI/CD runner] -->|Federated workload proof| WIA[Workload identity authority]
    IDP -->|Session / access token| PORTAL[Customer and admin APIs]
    WIA -->|Short-lived workload credential| OS[Order service]
    WIA -->|Short-lived workload credential| PS[Payment service]
    EDGE --> PARTNER[Partner API]
    PORTAL --> AUTHZ[Authorization policy]
    OS --> AUTHZ
    PS --> AUTHZ
    AUTHZ --> DATA[(Tenant and payment data)]
    IDP --> AUDIT[Audit / monitoring]
    WIA --> AUDIT
    EDGE --> AUDIT
~~~

Browsers, partner networks, CI runners, and message queues are not automatically trusted. Each boundary requires authenticating callers, validating context, and separate authorization. Human credentials must not replace workload identities; workload mTLS likewise does not prove an end user is authorized to execute a transaction.

## 4. Step 2 — Define Selection Criteria

Do not pick a credential merely because it is familiar or easy to integrate. Score each option against criteria:

| Criterion | Question to Answer |
| --- | --- |
| Assurance | Does the credential meet the trust level required for the principal/action? |
| Phishing resistance | Can the proof be relayed from a spoofed domain? |
| Replay resistance | Can an old proof/challenge be reused? |
| Key protection | Where is the private/shared secret stored; can it be exported/copied? |
| Binding | Which origin, RP ID, audience, workload, or transaction is the credential bound to? |
| Lifecycle | Are enrollment, rotation, recovery, and revocation feasible? |
| Availability | Does it depend on a single device, network, IdP, or provider? |
| Usability/accessibility | Can users use and recover it safely? |
| Scalability | Can it be managed at user, service, and tenant scale? |
| Auditability | Can you prove who used which credential, when, and under what policy? |
| Blast radius | If the credential leaks, how large is the impact? |
| Operational cost | Can the team operate PKI, device fleet, key rotation, and incident response? |

### 4.1. Credential Comparison Matrix

| Credential/Method | Common Fit | Strengths | Limits/Risks |
| --- | --- | --- | --- |
| Password | Human login, broad compatibility | Easy to deploy, easy to change | Phishing, reuse, stuffing; needs KDF and rate limit |
| TOTP | Transitional MFA or environments lacking passkey support | Offline, widespread | OTP can be phished/relayed; seed needs protection |
| Push MFA | User login if number matching and context exist | Convenient UX | Fatigue, device/push channel compromise |
| Passkey/WebAuthn | Human login, admins, and high-risk operations | Origin binding, strong phishing resistance | Enrollment/recovery and device sync need policy |
| Hardware security key | Admins/operators and high-risk users | Private key protected inside device | Requires managing lost devices and spare keys |
| Client certificate/mTLS | Partners and service-to-service | Cryptographic auth, can be mutual | PKI, key custody, rotation/revocation |
| API key | Legacy or scope-limited partner integrations | Simple, easy per-client scoping | Long-lived bearer secret, easy to leak/copy |
| Managed identity | Supported cloud workloads | Reduces static secrets, issues short-lived credentials | Tied to cloud trust/config and runtime permissions |
| Workload federation/OIDC | CI/CD and external workloads | Short-lived credentials, no long-lived secrets needed | Trust conditions must constrain repo/branch/environment |

### 4.2. Do Not Score Mechanically

A scorecard aids comparison but does not replace a threat model. For instance, an API key may be acceptable for a partner webhook permitted only to write status within one tenant, yet unsuitable for Payment Service holding broad financial authority. Passkeys suit admins well, yet are not interactive credentials for headless workers. State conditions and limits rather than declaring one method universally best.

## 5. Step 3 — Choose Credentials per Principal

### 5.1. Customer User

**Recommended choice:** passkey as the preferred method; TOTP retained as transitional MFA or controlled fallback; password kept only if compatibility requires and accompanied by stuffing protections.

Rationale:

- Browser/mobile is an untrusted environment exposed to phishing.
- Passkeys bind proof to origin/RP ID, reducing the risk of credentials being entered on fake domains.
- TOTP improves protection over password-only but can still be relayed.
- Recovery must be designed strongly enough not to turn plain email into a bypass.

Accompanying controls:

- Passkey enrollment after verifying current session and appropriate step-up.
- Random, one-time, expiring challenges with origin/RP ID verification.
- Password KDF, breached-password screening, and rate limiting if passwords remain supported.
- Session idle/absolute lifetime, revoke, and step-up for exports/sensitive actions.
- Notifications when authenticators or recovery methods change.

### 5.2. Tenant Admin

**Recommended choice:** phishing-resistant passkey or hardware security key mandatory by policy; TOTP only as a conditional fallback with restricted privileges and time limit.

Rationale:

- Admins can alter roles, invite users, and configure integrations.
- One compromised admin account can expand blast radius within the tenant.
- Phishing resistance outweighs OTP convenience.

Accompanying controls:

- Re-authentication before adding/removing authenticators and changing roles.
- Shorter session freshness than regular users for admin actions.
- Audit all role assignments, recovery overrides, and policy changes.
- Do not let admins exempt themselves from MFA without approval.

### 5.3. Platform Operator

**Recommended choice:** hardware-backed passkey/security key, privileged access workflow, and separate administrative account.

Rationale:

- Operators can impact multiple tenants and the control plane.
- Password/TOTP fallback could degrade assurance of the entire flow.
- Regular work accounts must be separated from high-privilege accounts.

Accompanying controls:

- Mandatory phishing-resistant MFA.
- Just-in-time elevation, approval, and short permission duration.
- Managed workstation/device posture per risk policy.
- Dedicated break-glass accounts, monitored and rotated after use.
- Session recording/audit for privileged operations per policy.

### 5.4. External Partner Client

**Recommended choice:** prefer mTLS client certificates or OAuth client authentication with private keys; use API keys only when the partner does not yet support stronger methods and scope is restricted.

Rationale:

- No human interaction per request.
- Partners must authenticate the system calling the API.
- Credentials must have owners, expiry, rotation, and audit.

Accompanying controls:

- Dedicated credentials per partner/environment, never shared.
- Audience/resource and scope per API operation.
- Rate limits, request signing, or sender constraints when the threat model demands.
- Certificate/key rotation with short overlap, deadlines, and verification.
- Revoke partner credentials when contracts or access end.

### 5.5. Order and Payment Workloads

**Recommended choice:** cloud managed identity or workload federation issuing short-lived tokens; mTLS/workload certificates for service-to-service authentication per architecture.

Rationale:

- Workloads are not human users and should not use interactive password/MFA.
- Static secrets in environment variables are easily copied from runtimes, logs, or images.
- Short-lived identities shrink the abuse window and support per-workload auditing.

Accompanying controls:

- Each service has its own workload identity.
- Payment accepts only tokens with Payment API audience and required scopes.
- Order authenticates caller workloads via mTLS/identity assertions.
- Authorization checks user subject if the request executes on behalf of a user.
- Do not use Order Service's privileges to bypass user permissions; prevent confused deputy.

### 5.6. Reporting Worker

**Recommended choice:** dedicated workload identity plus task authorization/reference. Do not store long-lived user bearer tokens in queues.

Rationale:

- Jobs may run after user sessions expire.
- Messages may be retried or replayed.
- Workers must prove workload identity and verify the task was authorized.

Accompanying controls:

- Message envelope carries only subject reference, tenant, purpose, and authorization reference.
- Consumer authenticates producer/broker and worker identity.
- Explicitly define authorize-at-enqueue vs authorize-at-consume.
- Idempotency and one-time task capabilities if needed.

### 5.7. CI/CD Workload

**Recommended choice:** OIDC workload federation with trust conditions binding repository, workflow, branch/tag, and environment; do not hold long-lived cloud client secrets in pipelines.

Rationale:

- CI runners may be ephemeral and outside the cloud runtime.
- The identity provider can issue short-lived credentials based on pipeline assertions.
- Trust conditions limit which pipelines can deploy to production.

Accompanying controls:

- Specific subject/audience allowlists.
- Approval for production environments.
- Do not trust branch or repository self-reported via workflow inputs.
- Audit artifact digests, workflow runs, and token-issuing principals.
- Revoke federation trust if a repo/runner is compromised.

## 6. Step 4 — Decide by Use Case, Not Just by Principal

The same user may need different assurance for different actions:

| Action | Required Credential/Session | Why |
| --- | --- | --- |
| Sign in and view dashboard | Passkey or password + MFA per policy | Verify account at baseline risk |
| View tenant data | Valid session and tenant-aware authorization | Prevent cross-tenant access |
| Large data export | Recent step-up near export time | Reduce risk of stolen old sessions being abused |
| Add new passkey | Strong re-authentication | Prevent attacker from attaching their credential |
| Change recovery email | Step-up, notification, and risk-based hold | Prevent hijacking the recovery path |
| Add beneficiary | Step-up and transaction confirmation | Bind proof to financial change |
| Change admin role | Phishing-resistant re-authentication and approval | High permission impact |
| Order calls Payment | Workload identity + dedicated token audience/scope | Authenticate caller and limit downstream permissions |
| CI deploys production | Federated workload credential + environment approval | Bind identity to authorized pipeline |

A strong credential does not automatically grant authorization. Payment Service must still check subject, actor, tenant, order ownership, and scope. Passkeys verify the user; policy decides whether that user is allowed to pay for that order.

## 7. Step 5 — Design the Credential Lifecycle

A suitable credential must have an operational lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ISSUED: valid policy and identity proof
    ISSUED --> ACTIVE: enrollment/verification complete
    ACTIVE --> ROTATION_PENDING: nearing expiry or key replacement
    ROTATION_PENDING --> ACTIVE: new credential verified
    ACTIVE --> SUSPENDED: suspected compromise or risk
    SUSPENDED --> REVOKED: revocation confirmed
    ACTIVE --> REVOKED: access ended / incident / offboarding
    REVOKED --> [*]
~~~

### 7.1. Enrollment/Issuance

- Verify principal and authority to request the credential.
- Select a trusted issuer/authority.
- Bind credential to subject, purpose, audience, or workload.
- Store metadata/references securely; private/shared secrets are protected.
- Verify proof-of-possession before marking active.
- Record audit covering actor, policy version, and credential reference.

### 7.2. Rotation/Replacement

- Generate new keys/credentials with suitable entropy and algorithms.
- Issue through controlled authorities.
- Update consumers in a rollout.
- Limit overlap windows.
- Monitor requests using old credentials.
- Revoke old credentials and verify validators reject them.

### 7.3. Revocation

Revocation must propagate to every point accepting credentials: IdP, gateway, API, service mesh, caches, and downstream services. For self-verifying JWTs, marking revoked at the issuer does not invalidate signatures automatically; short TTLs, introspection, denylists, session epochs, or other mechanisms are needed per SLA.

### 7.4. Recovery

Recovery must not be weaker than login or enrollment. Define independent proof, support approvals, delays, notifications, session revocation, and capability limits on recovery sessions. Do not use a potentially compromised email/phone as sole proof.

### 7.5. Decommissioning

When a user leaves, a partner contract ends, or a workload is deleted:

- Revoke credentials, token families, certificates, and delegated grants.
- Remove unneeded role bindings and federation trusts.
- Check for copies in CI, secret managers, images, backups, and configs.
- Retain audit tombstones per retention policy.
- Verify no requests are accepted from old credentials.

## 8. Step 6 — Design Sessions, Tokens, and Delegation

Human authentication and workload authentication typically lead to different tokens/sessions:

| Flow | Input Credential | Output | Constraints |
| --- | --- | --- | --- |
| Human login | Passkey or password + MFA | Browser session/access token | Principal, tenant, auth time, assurance |
| Admin action | Session + step-up proof | Time-limited elevated assurance session context | Action, freshness, policy version |
| Partner API | Client certificate/private key | Client access token or mTLS-authenticated request | Client, audience, scope |
| Service-to-service | Workload identity | Short-lived token or mTLS identity | Workload subject, audience, scope |
| User-delegated call | User context + workload actor | Token exchange/OBO result | Subject, actor, audience, scope |
| Async job | Authorized task reference + worker identity | Task-scoped execution | Purpose, tenant, idempotency |

### 8.1. Audience and Scope

Tokens for Order API are not automatically accepted by Payment API. If Order must call Payment, use token exchange or an issuer-supported delegation flow to obtain a token with Payment audience and minimal scope. Payment must verify issuer, audience, expiry, scope, subject/actor, and tenant.

### 8.2. Do Not Forward Bearer Tokens Across Every Hop

Do not forward a token simply because it is available. Do not put tokens in URLs, logs, or message queues. Token caches must key on issuer, subject, actor, audience, scope, and tenant. Refresh tokens must not be shared across services as a common secret.

### 8.3. Authorization Remains a Separate Step

Authentication proves the principal controls the credential. Authorization checks permissions against resources/actions. Do not trust client-supplied roles or tenants; derive them from verified policy/data and enforce at the resource server.

## 9. Step 7 — Consolidated Decision Matrix

The matrix below is proposed for An Tam Cloud. When completing the exercise, adjust cells if hypothetical organizational threat models or constraints differ.

| Principal | Primary Credential | Backup/Fallback | Token/Session | Mandatory Controls |
| --- | --- | --- | --- | --- |
| Customer user | Passkey | TOTP or password + MFA per policy | Session with idle/absolute lifetime | Secure recovery, rate limit, tenant authorization |
| Tenant admin | Phishing-resistant passkey/security key | Restricted fallback with approval | Short session freshness for admin actions | Step-up, audit, notification |
| Platform operator | Hardware-backed security key/passkey | Controlled break-glass | Privileged session/JIT | PAM, approval, device posture, audit |
| Partner client | mTLS certificate/private key | Per-client API key if temporarily needed | Narrow audience/scope client token | Rotation, owner, rate limit, revoke |
| Order workload | Managed identity/workload federation | No shared static secrets | Short-lived token for Order API | Dedicated workload identity, mTLS if needed |
| Payment workload | Managed identity/workload federation | Time-limited emergency credential | Payment API audience token | Least-privilege scope, subject/actor checks |
| Reporting worker | Workload identity + task reference | Limited task capability | Task-scoped execution | Queue ACL, idempotency, tenant isolation |
| CI/CD workload | OIDC federation | Dual-control emergency deploy path | Short-lived deployment token | Repo/branch/environment binding, approval |

### 9.1. Elimination Rules

Eliminate an option if:

- You cannot prove which principal or workload owns the credential.
- Secrets lack controlled storage and rotation.
- Credentials cannot be revoked within the required timeframe.
- Tokens fail to restrict audience/scope across multiple resources.
- Recovery is weaker than the required assurance level.
- The method fails to defend against threats mandated by policy.
- Evidence cannot be collected without logging secrets.

## 10. Step 8 — Detailed Decision Examples

### Scenario A: Password-Only User

**Context:** Customer user needs to sign in from a personal browser; passwords may be reused.

**Decision:** Require MFA; recommend passkey, keeping TOTP during transition. If password-only must still be supported due to constraints, limit permissions and require enrollment before accessing sensitive data.

**Residual risks:** TOTP phishing/relay, recovery abuse, malware stealing session cookies.

**Evidence:** MFA policy, enrollment report, tests showing password-only does not create a full session, audits, and alerts.

### Scenario B: Tenant Admin Changes Roles

**Context:** Admin has a session from the morning and wants to grant admin permissions to a new employee.

**Decision:** Phishing-resistant re-authentication within freshness window, check current permissions, approval if policy requires, and audit.

**Residual risks:** Role assignment endpoint could be called directly or tenant context spoofed.

**Evidence:** API tests with wrong audience/tenant, step-up expiry tests, actor/resource audit, and authorization denials.

### Scenario C: Partner Webhook

**Context:** Partner sends order status updates under contract.

**Decision:** mTLS client certificate or profile-based signed requests; dedicated credentials per partner and environment. API keys only as a narrowly scoped transitional option.

**Residual risks:** Private key copied, partner compromised, delayed certificate revocation cache.

**Evidence:** Certificate inventory, SAN/issuer validation, rotation drill, revoked cert negative test, and request audit.

### Scenario D: Payment Service Called from Order Service

**Context:** Order Service creates a payment intent on behalf of a user.

**Decision:** Authenticate Order workload via managed identity/mTLS; use token exchange/OBO for user delegation if Payment needs user authority. Token has Payment API audience and minimal payment intent scope.

**Residual risks:** Confused deputy if Payment blindly trusts Order's role and skips user authorization.

**Evidence:** Wrong audience test, actor/subject audit, tenant isolation, scope downscoping, and workload identity verification.

### Scenario E: CI/CD Production Deployment

**Context:** Pipeline builds and deploys from repository.

**Decision:** OIDC federation with subject/audience conditions binding repo, workflow, branch/tag, and protected environment. Store no long-lived client secrets.

**Residual risks:** Compromised pipeline or dependency, bypassed approvals, overly broad trust conditions.

**Evidence:** Token exchange from unauthorized branch denied; production environment requires approval; audit ties workflow run and artifact digest.

## 11. Step 9 — Test Plan Proving the Chosen Credentials Work Correctly

A credential decision is complete only when tested. Cover positive, negative, lifecycle, and abuse cases.

| Group | Test | Expected Result |
| --- | --- | --- |
| Password | Wrong password, unknown user, corrupted verifier | No full session created; public error does not enumerate |
| MFA | Wrong, expired, replayed OTP | Denied; challenge consumed at most once |
| Passkey | Wrong origin/RP ID/challenge/signature | Assertion rejected |
| Enrollment | Add authenticator with old/weak session | Re-authentication required per policy |
| Recovery | Lost all factors, email suspected compromised | That email not used as sole proof |
| Session | Revoked or stale session | Protected action denied/step-up requested |
| Token | Wrong issuer/audience/scope/expiry | Resource server rejects |
| Delegation | Valid workload but user lacks permission | Payment authorization denies |
| Certificate | Expired/revoked/wrong SAN | mTLS/client authentication fails |
| API key | Old key after rotation | Old key rejected after deadline |
| Workload | Non-allowlisted CI branch | No deployment token issued |
| Async | Message replay or consumer retry | Idempotency prevents duplicate side effects |
| Revocation | Stale validator cache | Propagation test catches it; not marked complete before SLA |
| Privacy | Log/trace contains secret marker | Redaction test must pass |
| Resilience | IdP/KMS/replay store timeout | Does not fail-open outside policy |

### 11.1. Test Oracle

Do not check only HTTP 401/403. For denied requests, verify:

- No session/access token/refresh token or grant is created.
- No authenticator/recovery mapping is altered.
- No unauthorized downstream operation is invoked.
- No cross-tenant data access occurs.
- Audit records reason category and correlation reference.
- No passwords, OTPs, tokens, cookies, or private keys appear in logs.

### 11.2. Rotation/Revocation Testing

1. Issue test credential.
2. Use credential to call a valid resource.
3. Revoke credential at authority.
4. Wait per defined propagation SLA.
5. Retry at each gateway/resource server/worker.
6. Verify every validator rejects the old credential.
7. Verify the new credential works within the right scope.

## 12. Rollout and Operations Plan

### Phase 1: Inventory and Policy

- Inventory human, partner, service, and CI/CD principals.
- Assign owners, purposes, scopes, expiries, and credential storage locations.
- Classify actions by risk.
- Select authenticator profiles and define fallbacks.
- Define session/revocation SLAs and audit evidence.

### Phase 2: Pilot

- Pilot passkeys with volunteer customer users and admins.
- Enforce phishing-resistant MFA for operators.
- Migrate one partner to mTLS.
- Migrate one workload and one CI pipeline to short-lived identities.
- Run negative tests, recovery drills, and revoke drills.

### Phase 3: Enforce and Migrate

- Enforce policy by tenant/role/action.
- Retire shared API keys and long-lived secrets on schedule.
- Narrow fallbacks, log time-bounded exceptions.
- Monitor enrollment, login success, recovery volume, and support load.

### Phase 4: Continuous Review

- Periodically review credential owners and scopes.
- Audit certificate/key expiry and rotation.
- Measure revocation propagation.
- Drill account takeover, token theft, and workload compromise.
- Review alert false positives/false negatives.
- Update policy for new incidents, threat models, and requirements.

## 13. Credential Decision Record — Fillable Template

Use this template to record decisions per principal/action:

~~~yaml
decision_id: AUTH-CRED-EXAMPLE
principal_type: tenant_admin
action: change_role
asset: tenant_access_control
threats:
  - phishing
  - session_theft
  - privilege_escalation
primary_credential: phishing_resistant_passkey
fallback:
  method: controlled_recovery
  allowed: true
  restrictions:
    - require_independent_proof
    - notify_existing_contact
    - temporary_action_hold
session:
  max_authentication_age: policy_defined
  require_step_up: true
authorization:
  tenant_binding: required
  resource_scope: tenant_role_management
lifecycle:
  owner: IAM_team
  rotation_or_replacement: on_compromise_or_policy
  revocation_sla: defined_by_risk
evidence:
  - enrollment_inventory
  - authentication_audit
  - negative_test_report
  - revocation_verification
exceptions:
  allowed: false
  approval: none
~~~

This is an illustrative structure, not a configuration schema to load directly into a system. Placeholders such as `policy_defined` or `defined_by_risk` must be replaced with approved parameters prior to deployment.

## 14. Common Wrong Decisions

| Wrong Decision | Consequence | Fix |
| --- | --- | --- |
| Pick one credential for all principals | Unsuited for humans, admins, partners, and workloads | Choose by principal/action/threat |
| Treat TOTP as phishing-resistant | Overestimates assurance | Document that OTP can be relayed |
| Use long-lived API keys for all services | Secrets copied, huge blast radius | Per-workload identity and short-lived tokens |
| Only change password after an incident | Old sessions/tokens remain valid | Revoke related sessions/tokens/factors |
| Recovery via email alone | Attacker owning email bypasses MFA | Independent proofing and controlled recovery |
| Share tokens across all audiences | Confused deputy and token substitution | Token exchange, narrow audience/scope |
| Trust client-sent user/role headers | Identity spoofing and privilege escalation | Server-side verified context |
| No owner for certificates/keys | Orphaned credentials go unrotated | Inventory, owner, and expiry |
| Indefinite allowlisted fallback | Fallback becomes permanent weak path | Scoped, expiring exceptions with review |
| Mark revoke complete right after API 200 | Validators may still accept old credentials | Probe each validator and measure propagation |

## 15. Evaluation Rubric

| Criterion | Meets Bar | Needs Improvement |
| --- | --- | --- |
| Principals and actions | Distinguishes human, admin, partner, workload, CI/CD, and actions | Lumps all principals into one group |
| Threat model | Includes phishing, replay, theft, recovery abuse, and blast radius | Lists only wrong password |
| Credential selection | Justified by assurance, binding, lifecycle, and operations | Chosen by popularity or convenience |
| MFA/passkey | Distinguishes OTP from phishing-resistant authenticators | Calls all MFA phishing-resistant |
| Workload identity | No interactive MFA/shared passwords for services | Shares long-lived API keys |
| Session/token | Covers audience, scope, freshness, revoke, and delegation | Describes login only |
| Recovery | Not weaker than the assurance level being recovered | Sends email reset links only |
| Lifecycle | Has owner, expiry, rotation, revoke, and decommission | No lifecycle |
| Testing | Verifies response, state, side effects, replay, and fail-closed | Checks status codes only |
| Evidence | Includes audits, test reports, inventories, and revoke proofs | Config screenshots only |
| Exceptions | Has owner, approval, expiry, and compensating controls | Unbounded allowlists |

## 16. Self-Check Exercises

Complete decisions for the following scenarios:

1. A customer user only has an older phone without passkey support; they still need to access personal data.
2. A tenant admin wants to use SMS OTP because they do not want to carry a security key.
3. A partner only supports API keys but needs to write order statuses.
4. Payment Service is sharing an API key with Order Service.
5. Reporting Worker receives a message containing a user access token and processes it several hours later.
6. A CI pipeline stores a production client secret in an environment variable.
7. A certificate whose contract expired is still accepted by the API gateway.
8. A user reports a lost device after refresh token reuse is detected.

For each scenario, document:

- Principal, action, asset, and threats.
- Chosen or rejected credentials.
- Required assurance/phishing/replay properties.
- Enrollment/issuance and binding.
- Session/token/authorization context.
- Fallback/recovery and exceptions.
- Rotation/revocation/decommissioning.
- Tests and evidence proving the decision.

**Evaluation tip:** a good answer does not merely name a credential. It explains which principal/action the credential fits, which threats remain, how the lifecycle operates, and what evidence proves the system actually enforces policy.

---

**Remember:** choosing a credential is a decision grounded in **principal, action, asset, threat model, and lifecycle**. Human users may need passkey/MFA; privileged users need phishing-resistant authentication and privileged controls; partners need dedicated credentials with owners/scopes/rotation; workloads and CI/CD need short-lived identities, narrow audiences, and explicit trust conditions. No single credential solves authorization, recovery, session theft, or revocation on its own. A decision is complete only when backed by threat rationale, controlled fallbacks, negative tests, and operational evidence.
