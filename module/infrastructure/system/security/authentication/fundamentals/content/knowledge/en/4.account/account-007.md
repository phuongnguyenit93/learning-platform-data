# Account Disabling

> **Chapter:** Account  
> **Topic:** Account disabling — revoking the ability to use an account in an identity authentication system  
> **Scope:** Security Authentication Fundamentals: credentials, passwords, MFA, passkeys, certificates, tokens/sessions, identity linking, account recovery, and trust boundaries.

## Learning Objectives

After this lesson, you can:

1. Explain what **account disabling** is and distinguish it from temporary lockout, session revocation, permission suspension, account deletion, and disabling an individual authenticator.
2. Identify the trust boundaries and access paths that must be blocked when an account transitions to a disabled state.
3. Design an account disabling workflow with authorization, reason recording, consistency controls, and revocation of active access mechanisms.
4. Explain why disabling an account record does not necessarily invalidate JWTs, session cookies, or federated access immediately.
5. Design re-enabling conditions, handling for compromised accounts, testing, and measuring the effectiveness of disabling mechanisms.

## 1. What is account disabling?

**Account disabling** is the action of placing an account into a state where it is **no longer permitted to establish or continue a valid access context**, according to system policy. This state is typically represented by `DISABLED`, `SUSPENDED`, or an equivalent attribute in the **authoritative account data source**.

Example: An employee leaves the company, and an administrator disables that person's admin account. Once the decision takes effect, the system must reject new sign-ins, stop issuing tokens, block existing sessions, and prevent sensitive APIs from executing under that identity. This is a requirement spanning **multiple layers**, not merely a “Disable” button in an admin UI.

Do not interpret `disabled = true` as proof that **every access path is blocked**. Actual enforcement depends on where status is checked, session/token revocation capabilities, synchronization latency, and recovery or federated login channels.

### Distinguishing closely related concepts

| Action | Affected Target | Primary Meaning | What May Still Exist? |
| --- | --- | --- | --- |
| **Disable account** | Account/identity used in the application | Prevents the account from using the system per policy | Profile data, logs, credentials retained under control |
| **Lock account** | Sign-in state, typically due to suspected attack | Temporary block, sometimes auto-lifting after a timer | Account is not administratively disabled |
| **Suspend access** | Access permissions or organizational relationship | Temporarily pause operations per business rules | Identity still exists; access may be restored |
| **Revoke a session/token** | A specific session or token | Invalidates existing access credentials | Account can still sign in again if active |
| **Disable an authenticator** | Specific password, MFA device, passkey, or certificate | Stops accepting one authentication method | Account may still have other methods |
| **Delete account** | Data lifecycle and account record | Deletes/anonymizes per data policy and applicable law | Mandatory logs or records may be kept for a retention period |

An application might use `SUSPENDED` instead of `DISABLED` or apply custom business workflows. When discussing technical design, define the **concrete consequences** of each state: whether login, token refresh, API calls, SSO use, reopening via email reset, or enrolling new authenticators is permitted.

## 2. When is disabling needed?

Common scenarios include:

- **Offboarding:** Employees, contractors, or organization members no longer qualify for access.
- **Incident response:** Detected or suspected credential leakage, session hijacking, anomalous sign-in, MFA abuse, or unauthorized actions.
- **Organizational policy:** Account suspended by authorized decision, license/contract expiration, or terms-of-service violation.
- **Unused accounts:** After a period of inactivity and policy-defined notices and reviews.
- **Service accounts:** Decommissioned machines/apps, leaked keys or certificates, or discontinued integrations.
- **Account owner request:** User wishes to pause usage while preserving data, if supported by the product.

Not every scenario shares the same urgency. When signs of account takeover appear, the system may need to **block as immediately as enforceable**, while revoking sessions and investigating. For scheduled offboarding, timely triggers, reviewer assignment, and completion tracking may be required.

> **Core principle:** For a disabled account, never let successful authentication **in the past** turn into **indefinite** access.

## 3. Modeling the account state lifecycle

Status should be modeled as a **state machine** with explicit transition rules. Example:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create account
    PENDING --> ACTIVE: Complete activation
    ACTIVE --> LOCKED: Suspected guessing/takeover
    LOCKED --> ACTIVE: Unlock after review
    ACTIVE --> DISABLED: Authorized actor disables
    LOCKED --> DISABLED: Incident response/revoke access
    DISABLED --> ACTIVE: Re-enable with verification and approval
    ACTIVE --> DELETED: Account deletion workflow
    DISABLED --> DELETED: Data retention/deletion workflow
```

This diagram is illustrative only. Real systems may include `PENDING_REVIEW`, `SUSPENDED`, `DEPROVISIONING`, or non-reactivatable states. Not every product needs to permit every arrow.

### Example data model

```text
Account {
  id: opaque_internal_id
  status: ACTIVE | LOCKED | DISABLED | DELETED
  status_version: monotonically_increasing_integer
  disabled_at: trusted_server_timestamp | null
  disabled_by: actor_or_automation_reference | null
  disable_reason_code: OFFBOARDING | COMPROMISE | POLICY | USER_REQUEST | ...
  reenable_policy: REQUIRES_REVIEW | ALLOWED_AFTER_VERIFICATION | NEVER
}
```

This is an **illustrative model**, not a mandatory schema. The `status_version` field prevents concurrent update races and can invalidate old contexts if sessions/tokens or authorization checks reference the account version. Reasons should be categorized via **reason codes** rather than stuffing personal data or sensitive investigative details into general logs.

Invariants to preserve:

1. A `DISABLED` account **cannot sign in anew or obtain new sessions/tokens to use resources belonging to that account**.
2. Resource-enforcing systems must know and respect inactive states per policy; an unexpired session/token alone is insufficient to bypass this rule.
3. Paths for **password reset, account recovery, adding MFA, adding passkeys, or IdP linking** must not automatically turn a `DISABLED` account into `ACTIVE`.
4. Transitioning `DISABLED → ACTIVE` must be an **authorized, controlled, and auditable action**; never triggered merely by a “valid login” event.
5. All synchronous or asynchronous mechanisms must behave deterministically when status is uncertain or data is delayed.

## 4. Trust boundaries: who has authority to decide to disable?

Consider the components of a web application supporting federated sign-in:

```mermaid
flowchart LR
    A["Admin / policy source"] -->|"Authenticated and authorized request"| M["Account Management API"]
    M -->|"Write authoritative status"| DB[("Account Store")]
    M -->|"Emit disable event"| EV["Event Bus / sync"]
    EV --> S["Session & Token Service"]
    EV --> DS["Related Services"]
    U["User / client"] -->|"Sign in"| IDP["Verifier / IdP"]
    IDP -->|"Check account status"| DB
    U -->|"Cookie / access token"| API["Resource API"]
    API -->|"Verify status and permissions"| DB
```

The diagram highlights two complementary forms of control:

- **Control at the source:** account status is written by an authorized component in an authoritative system. Clients must never send `status=ACTIVE` to override status.
- **Control at the point of use:** verifiers, token issuers, session middleware, and resource APIs must enforce that status. Asynchronous events speed up revocation, **but should not be the sole control** if the application commits to immediate disabling.

An authenticated admin is **not automatically authorized** to disable every account. Authorization must evaluate **tenant, organization, role, target account, and special privileges**. For instance, company A's admin cannot disable company B's account; ordinary admins might not be allowed to disable “break-glass” or supreme owner accounts without an approval workflow.

For high-impact actions, consider **step-up authentication**, two-person approval, or safeguards preventing an admin from arbitrarily locking out all organizational recovery paths. These are risk-based decisions, not necessarily required for every product.

## 5. Secure account disabling workflow

The workflow should separate **accepting the decision** from **propagating enforcement** across access mechanisms.

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Authorized Actor
    participant Mgmt as Account Management API
    participant DB as Account Store
    participant Rev as Session/Token Revoker
    participant API as Resource API
    Admin->>Mgmt: Request disable target_id, reason
    Mgmt->>Mgmt: Verify AuthN, AuthZ, tenant, policy
    Mgmt->>DB: Transition status to DISABLED and increment version
    DB-->>Mgmt: Commit status and audit/outbox
    Mgmt->>Rev: Order revocation of sessions/refresh tokens
    Mgmt-->>Admin: Return execution state and revocation status
    Rev-->>API: Update status/denylist/cache if present
    API->>DB: Check status at protected decision point
    DB-->>API: DISABLED
    API-->>API: Reject account's request
```

**Recommended flow:**

1. **Receive request:** Authenticate the actor; check exact permission on the target account, org scope, and approval conditions; use stable internal identifiers rather than trusting email as a sole key.
2. **Transition state atomically:** Update `status = DISABLED`, timestamp, reason, actor, and status version in a reliable transaction; handle concurrent requests with locks or compare-and-swap.
3. **Record audit trail:** Log the transition event and coded reason with correlation ID and policy version; never log raw credentials or tokens.
4. **Revoke access capability:** Revoke server sessions, refresh tokens, sign out or invalidate related sessions, and signal dependent systems.
5. **Verify enforcement:** Confirm sign-in endpoints, token issuance/refresh, and resource APIs reject access. If latency occurs or a component has not responded, report incomplete propagation rather than silently assuming everything finished.
6. **Send appropriate notifications:** Notify administrators and, per policy, the account owner; omit sensitive investigation details or info that helps attackers probe defenses.

Repeating the same operation on an `account_id` that is already `DISABLED` should usually be **idempotent**: return “already disabled” without creating meaningless versions or overwriting the prior disable audit data. If a different reason or actor needs recording, treat it as a separate audit event.

### Server-side pseudocode

```text
disableAccount(operatorContext, targetAccountId, reasonCode, requestId):
    requireAuthenticated(operatorContext)
    requireStepUpIfPolicyDemands(operatorContext, "disable_account")

    transaction:
        target = getAccountForUpdate(targetAccountId)
        requirePermission(operatorContext, "disable", target)
        requireBusinessSafeguards(operatorContext, target)

        if target.status == DISABLED:
            return ALREADY_DISABLED
        if target.status == DELETED:
            return INVALID_TRANSITION

        target.status = DISABLED
        target.statusVersion += 1
        target.disabledAt = serverNow()
        target.disabledBy = operatorContext.subjectId
        target.disableReasonCode = reasonCode

        save(target)
        appendAuditEvent("ACCOUNT_DISABLED", target.id, requestId)
        enqueueOutboxEvent("ACCOUNT_DISABLED", target.id, target.statusVersion)

    # A reliable worker processes events with retries and deduplication.
    requestSessionRevocation(targetAccountId)
    requestRefreshTokenRevocation(targetAccountId)
    return DISABLED_WITH_PROPAGATION_STATUS
```

In distributed systems, a **transactional outbox** helps avoid cases where the database commits `DISABLED` while the revocation message gets lost in transit. Whether using an outbox, queue, or other sync mechanism, every consumer must be idempotent, discard stale events by `statusVersion`, and be monitored for backlog/errors.

## 6. Which access paths must disabling affect?

This is the part most often overlooked. Every component consuming identity needs a documented and tested behavior.

| Access Path or Operation | Requirement When Account Is Disabled |
| --- | --- |
| **Password sign-in** | Verifier checks status and creates no new session even if password is right |
| **MFA, passkeys, certificates** | Must not complete sign-in/grant access to disabled account merely due to valid cryptographic proof |
| **SSO / OIDC / SAML** | Application checks local account status before issuing a session, even when IdP just authenticated successfully |
| **Session cookies** | Invalidate old sessions or check status before executing actions; do not block only the login page |
| **Access tokens / JWTs** | APIs must account for account status and token validity; valid signature/TTL alone is insufficient |
| **Refresh tokens** | Block refreshing/issuing new access tokens; revoke related tokens and sessions per policy |
| **Password reset / recovery** | May accept requests per designed UX, but must not auto-reactivate or issue resource-access sessions |
| **Adding/changing authenticators** | Disallow registering new passkeys, MFA, or keys to bypass disabled state |
| **Identity linking** | Sign-in from another IdP or matching email must not auto-attach to disabled account and grant access |
| **API keys / personal access tokens** | If key belongs to account, revoke or check owner status; define clearly for standalone service keys |
| **Jobs, background integrations, delegations** | Evaluate delegated permissions, tasks running under the account, and active webhooks/integrations |
| **Sessions on other devices** | Revoke or block fully across all devices, not just the browser submitting the disable request |

Notably, **federated login does not absolve the receiving application of responsibility**. An IdP may still allow the user to authenticate in another organization, yet the application must inspect the disabled local account and deny access within its own scope.

Some applications intentionally allow disabled users to access a **status explanation page, billing history, or legally mandated data export**. In such cases, define a **dedicated restricted context** with explicit authorization and avoid accidentally re-enabling business privileges. The rule is “deny normal usage,” while exceptions require specific requirements and boundaries.

## 7. Hard problems: JWTs, caches, and consistency

Suppose an account is disabled at 10:00, while a previously signed JWT remains valid until 10:15. An API verifying only signature, `exp`, and `aud` can **still accept the token until 10:15**. Flipping a database flag does not automatically invalidate the cryptographic signature.

Commonly combined strategies:

| Strategy | How It Works | Trade-offs |
| --- | --- | --- |
| **Status lookup at API** | At the access decision point, fetch status from authoritative source | Fast enforcement but adds latency/load; requires handling data source outages |
| **Sessions or opaque tokens with server lookup** | Token looks up revocable session/status state | Easy central revocation; requires reliable session/introspection store |
| **Short token TTL** | Shrinks lifetime of access tokens post-disable | Reduces risk window but **does not guarantee immediate blocking** |
| **Revocation list / session version / account version** | API compares token/session against revocation list or active version | Requires sync and control over cache lag, data size, and fallback |
| **Token introspection** | Resource server asks an authority whether token is still active | Fits some OAuth architectures; adds network and availability dependency |
| **Event invalidation** | Broadcasts messages to evict caches/revoke sessions across services | Speeds up status propagation, but can lag or drop without retries |

**Define an enforcement SLA:** for example, “all administrative APIs reject access for a disabled account within at most X seconds of status commit.” The value X is a **risk-based architectural decision**, not a universal standard constant.

If caching account status, set TTLs, invalidation mechanisms, and **behavior when the cache or data source fails**. Sensitive financial APIs may require denying access when status cannot be verified (*fail closed*); public content may have a different policy. Avoid designs where stale caches retain `ACTIVE` forever due to lost events.

### Race condition: in-flight requests during disable

A real-world scenario:

1. 09:59:59 API A checks and sees the account is `ACTIVE`.
2. 10:00:00 Administrator commits `DISABLED`.
3. 10:00:01 API A completes a funds transfer based on step 1's check.

Simply “checking at the start of the request” may fail the requirement that **no sensitive transaction completes after disabling**. If the business needs such a strong guarantee, re-verify the status version **at the commit point of the action**, using transactions/locks or appropriate fencing between the account store and business service. In distributed systems, instantaneous cross-store consistency is costly; therefore clearly define the **effective point**, achievable guarantees, and monitoring.

## 8. Disabling upon account compromise

When account takeover is suspected, the goal is not merely blocking new sign-ins. The attacker may already have:

- Obtained session cookies or bearer tokens;
- Enrolled a passkey, MFA device, or recovery method they control;
- Created API keys/personal access tokens;
- Changed recovery email, linked a new IdP, or invited accomplice accounts;
- Enabled a job or configured an integration to maintain indirect access.

Response steps to consider:

1. Place the account in a restricted/disabled state according to appropriate authority and urgency.
2. Revoke sessions, tokens, API keys, and related access sessions; halt new token issuance.
3. Review changes to authenticators, recovery, IdPs, permissions, and resources during the suspected compromise window.
4. Preserve forensic evidence, record events, and notify via trusted channels when appropriate.
5. Re-enable only after verifying the legitimate controller, replacing suspicious credentials, and auditing modified permissions.

Never “unlock” automatically just because the password is entered correctly or the user supplies an OTP: those very credentials may already be in the attacker's hands. Recovery must have **assurance commensurate with the threat** and a path when all authenticators are lost, without creating a shortcut around disable policy.

## 9. Re-enabling: reactivation is not just a login

**Re-enabling** transitions an account from `DISABLED` back to an operable state. This is an administrative/lifecycle decision, distinct from a user proving they know a password or hold a passkey.

Before re-enabling, confirm:

- **Does the disable reason still hold?** For instance, completed offboarding does not auto-reopen even if the user still knows the password; temporary suspension may require a fresh organizational decision.
- **Who has authority?** Is approval, separation of duties, or step-up authentication required for the administrator?
- **Who controls the account?** Is it the rightful user? Were unauthorized authenticators, recovery channels, or linked identities added?
- **To what extent are permissions restored?** Do not automatically restore all prior roles, old keys, and revoked tokens. Re-provisioning from scratch under least privilege may be needed.
- **Do old sessions come back to life?** Typically, revoked sessions/tokens must **stay revoked**, requiring a fresh sign-in after re-enabling.

Example:

```text
reenableAccount(operator, accountId, approval):
    requireAuthorizedOperator(operator, accountId)
    requireApprovalIfNeeded(approval)
    requireOriginalDisableReasonResolved(accountId)
    requireAuthenticatorAndRecoveryReview(accountId)

    atomicTransition(accountId, DISABLED, ACTIVE)
    recordAudit("ACCOUNT_REENABLED", operator, accountId)

    # Never restore old sessions, refresh tokens, or API keys.
    requireFreshLoginForUser(accountId)
```

In multi-tenant environments, there can be a distinction between **global identity** and **per-organization membership**. Disabling membership in tenant A does not necessarily disable the account in tenant B; conversely, a global disable must override permissions across all tenants. Design must clearly define scopes and precedence rules for disable commands.

## 10. Auditing, monitoring, and measuring effectiveness

A disable request is meaningful for security only if it can answer **who requested it, why, when it took effect, and whether any access paths remain unrevoked**.

### Recommended events

| Event / Field | Purpose |
| --- | --- |
| `account_disable_requested` | Records requester, account ID, tenant, request/correlation ID |
| `account_status_changed` | Records before/after status, version, server-side timestamp |
| `session_revocation_completed` | Confirms number of sessions handled, complete/incomplete state |
| `refresh_token_revocation_completed` | Tracks ability to halt new token issuance |
| `downstream_disable_ack` | Shows which services received and enforced the event |
| `disabled_account_access_denied` | Detects continued attempts to use a disabled account |
| `account_reenable_requested/approved` | Traces origin of decision allowing account reactivation |
| `disable_propagation_failed` | Alerts when synchronization or revocation fails |

Never log passwords, OTPs, raw session IDs, access/refresh tokens, reset links, private keys, or excessive investigative content. Logs must have restricted access, integrity protection, policy-based retention, and avoid exposing sensitive reasons to unauthorized parties.

### Suggested operational metrics

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| **Disable propagation latency** | Elapsed time from `DISABLED` commit until required enforcement points confirm no access is granted | Compared against set access-blocking SLA |
| **Revocation completion rate** | Disable requests with full revocation confirmations in period / total applicable disable requests | Identifies incomplete revocations |
| **Post-disable accepted request count** | Requests by a disabled account still accepted by APIs after the defined effective cutoff | Critical safety metric requiring investigation |
| **Blocked login/refresh attempts** | Sign-ins or refreshes rejected due to disabled status | Reveals paths being retried; does not alone prove an attack |
| **Unauthorized disable attempts** | Disable requests lacking permissions or cross-tenant | Monitors admin function abuse |
| **Erroneous disable / recovery time** | Count of mistaken disables and time for valid remediation | Measures operational and UX impact |

**Numerators and denominators must be clear.** If an account has 10 sessions across 3 services, receiving ACKs from only 2 services and reporting “100% sessions revoked” is wrong. Likewise, the absence of post-disable access logs is not solid proof if that API path lacks telemetry. For incidents, reconcile **access decision** logs at APIs, not just logs of the disable button being clicked.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only hiding the login button or changing UI to “Account locked” | Direct API calls still succeed | Check status at verifiers and resource servers |
| Blocking passwords while leaving SSO/passkeys open | Users or attackers sign in via another method | Bind every method to the same account status |
| Clearing cookies in one browser and treating it as global sign-out | Sessions on other devices remain alive | Revoke sessions server-side or use equivalent mechanism |
| Revoking only refresh tokens while long-lived JWTs stay accepted | APIs allow operations until access token expires | Check status/version or apply appropriate revocation mechanism |
| Password reset path auto-transitions `DISABLED → ACTIVE` | Account takeover via recovery path | Separate authenticator recovery authority from reactivation authority |
| Disable event lags in processing while UI reports full completion | Operators assume access was cut immediately | Track propagation status and alert on failures |
| Disable action ignores tenant/role scope | Admins affect the wrong accounts | Authorize against target account and privilege policy |
| Re-enabling restores all old sessions and API keys | Anyone holding old tokens regains access | Require fresh login/new credentials; keep revoked tokens invalid |
| Failing to check jobs/integrations running under the account | Integrations keep acting indirectly | Inventory delegated access and credential ownership |
| Hard-deleting the account to “disable quickly” | Loses audit context or violates retention policy | Distinguish disabling, retention, and deletion |

## 12. Design scenario: disabling an administrator account

A SaaS platform has three components:

- **Web Admin:** SSO/OIDC sign-in creating a cookie session.
- **Billing API:** accepts 15-minute JWT access tokens and processes refunds.
- **Background Worker:** runs jobs created by administrators, some carrying permissions of the scheduling account.

At **14:00**, operations disables administrator An's account due to suspected session compromise. The system only updates `accounts.status = 'DISABLED'`, while the Billing API checks only the JWT signature. At **14:02**, a refund request carrying a JWT issued before 14:00 is accepted.

**Analysis:** This is a failure at the **authorization enforcement point**. The account record is already disabled, yet the Billing API checks neither status nor an equivalent revocation mechanism. An unexpired JWT can prove the token was issued by the issuer, but **does not prove the identity is currently permitted to use resources**.

A redesigned solution needs:

1. Web Admin stops issuing sessions while revoking existing sessions.
2. Token service stops refreshing/issuing new access tokens for disabled accounts.
3. Billing API checks status or revocation state with adequate guarantees, alongside `iss`, `aud`, `exp`, signature, and refund permission.
4. Worker re-evaluates actor status at job execution time; jobs with sensitive privileges must be canceled, held, or re-delegated when the account owner is disabled.
5. Record full transition timestamps and when each component begins blocking, alerting if requests are accepted past the committed cutoff.

A design may proactively **cancel pending jobs**, or allow certain neutral jobs to finish under an approved **separate service identity**. These rules must be explicit upfront; never arbitrarily elevate jobs of a disabled account into higher-privileged jobs.

### Acceptance tests

| Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Valid disable | Admin authorized to disable user in same tenant | Status becomes `DISABLED`, audited, access revoked within SLA |
| Insufficient privilege | Regular user calls admin disable API | Rejected, status unchanged |
| Cross-tenant | Tenant A admin disables tenant B user | Rejected, no account details leaked |
| Login after disable | Correct password / valid passkey | No session and no access token issued |
| SSO after disable | IdP authenticates successfully | App still refuses to create session for disabled account |
| Old JWT | Unexpired access token from before disable | Sensitive API rejects per chosen enforcement mechanism |
| Old refresh token | Refresh called after disable | No new access token issued |
| Password reset | Valid reset link for disabled account | Does not auto-transition status to active |
| Re-enable | Authorized admin, reason resolved | Allows **fresh** sign-in; revoked sessions/tokens stay dead |
| Concurrent disable and business request | API called right at disable moment | Meets committed cutoff/race-condition rules |
| Failed or duplicate events | Consumer gets duplicate or out-of-order disable events | Idempotent; does not accidentally re-enable account |
| Service loses account store connection | API cannot confirm status | Applies defined fail-closed/failover policy for corresponding sensitivity |

Run tests using authorized accounts and environments. For SSO or multi-service flows, testing only the login page is insufficient; verify requests at **resource APIs** and actual token issuance.

## 13. Implementation checklist

Before considering account disabling complete, answer:

- **Scope:** Disabling global account, tenant membership, in-app rights, or a single authenticator? Do all services interpret the same decision identically?
- **Authority:** Who can disable, who can re-enable, who approves edge cases? Are permissions checked on the target object?
- **State:** Is there a clear state machine, valid transitions, timestamps, and source of truth? Are idempotency and race controls in place?
- **Access issuance:** Can login, SSO, passkeys, certificates, MFA, password reset, or recovery bypass it?
- **Active contexts:** Are session cookies, access/refresh tokens, API keys, delegated access, and background jobs blocked per policy?
- **Consistency:** Are effective cutoffs, cache lag, propagation, retry/ACK, stale events, and failure modes measured?
- **Reactivation:** Is the re-enable decision separated from login, and do revoked credentials/sessions stay invalid?
- **Monitoring:** Are audits sufficient for investigation, alerts firing on post-disable accepted requests, and revocation failures detected?
- **Data:** Is sensitive info protected, disabling distinguished from deletion, and retention/deletion governed by policy?
- **Testing:** Are all entry points, cross-tenant cases, post-disable API calls, and concurrency scenarios tested?

### Self-check questions

1. Why doesn't updating `status = DISABLED` in the database automatically invalidate already-issued JWTs?
2. How does disabling an account differ from locking a passkey or revoking a session?
3. If the IdP authenticates successfully while the local account is disabled, should the application create a session? Why?
4. Why shouldn't the password reset flow automatically re-enable a disabled account?
5. In an architecture with caches and an event bus, what must be measured to know a disable decision has taken effect across all access points?
6. What additional policy is needed when disabling an administrator who has running refund jobs?
7. When re-enabling after an account takeover incident, why must MFA, passkeys, linked IdPs, and old sessions/tokens be reviewed?

## Conclusion

**Account disabling is an access-control decision enforced across the entire account lifecycle**, not merely flipping a flag or hiding a sign-in button. To be secure, a system must have an authoritative status, authorization over disable/re-enable actions, revocation and re-verification of sessions/tokens, protection across all authentication methods and identity links, controlled recovery, consistent cross-service synchronization, and measurable real-world blocking times. Threats such as phishing, replay, credential theft, or session hijacking demonstrate why **authentication evidence that was once valid** must never override **a decision that the account is no longer permitted access**.
