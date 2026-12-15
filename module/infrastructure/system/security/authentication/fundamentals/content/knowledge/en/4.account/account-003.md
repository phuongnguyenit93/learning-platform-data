# Account Status — Account Status in Authentication Systems

## Learning Objectives

A sign-in request may supply the right password or passkey signature and still must be rejected if the account is disabled. Similarly, a newly suspended account may still have previously issued cookies or access tokens. That is why **account status** must be part of the access decision enforced on the server side throughout the account's lifecycle.

After this lesson, you can:

- Distinguish account status from identity verification status, credentials, sign-in attempts, sessions, tokens, and permissions.
- Propose statuses, meanings, and state transition rules tailored to a product.
- Design sign-in, re-authentication, token issuance, session revocation, and recovery behavior when status changes.
- Separate temporary sign-in lockouts caused by abuse from account suspension or deactivation.
- Apply access control, atomic transactions, logging, and testing to prevent blocked accounts from continuing to operate.

This lesson belongs to the **Account** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module examines credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. All of these mechanisms are affected by account status, but **status must never be inferred from a credential or a token alone**.

## 1. What questions does account status answer?

**Account status** is a system-managed lifecycle attribute used to determine whether an account is still permitted to participate in business workflows. It typically answers questions such as:

- Has the account completed activation requirements?
- Is the account currently allowed to sign in and use resources?
- Has the account been suspended by security or administrative decision?
- Has the owner proactively deactivated or requested deletion of the account?
- Is the account still allowed to recover, reactivate, or link new credentials?

For example, An's account has a verified email, the correct password, and a valid passkey. An administrator detects compromise and transitions the account to `SUSPENDED`. At this point, password/passkey verification can still prove the sender knows the secret or holds the key, **but access policy must deny use of the account**.

### Distinguishing layers of state

| Concept | Question Answered | Why Is It Different from Account Status? |
| --- | --- | --- |
| **Account status** | What stage is the account in, and is it allowed to operate? | Lifecycle policy applied to the account |
| **Identity verification** | How far have email, phone number, or external identity been verified? | An `ACTIVE` account might not need legal identity verification; email verification does not automatically enable all permissions |
| **Credential/authenticator status** | Is the password, passkey, certificate, or MFA registered, revoked, or expired? | A broken or revoked credential does not necessarily suspend the entire account |
| **Authentication result** | Did the current authentication succeed, and how strong was it? | Successful authentication does not guarantee the account is allowed to operate |
| **Session/token status** | Is the session/token valid, unexpired, bound to the right subject, and unrevoked? | A token issued before the account was locked may still be unexpired |
| **Authorization** | Does the subject have permission to perform the action on the specific resource? | `ACTIVE` does not automatically grant admin rights or access to others' resources |
| **Risk/abuse signals** | Does the request show signs of anomaly or attack? | Signals can trigger temporary controls without changing the account's lifecycle state |

You can think of an access decision as comprising multiple conditions:

```text
Allow =
    valid authentication/session proof
    AND account status permits
    AND no applicable security hold/block
    AND authentication level sufficient for action
    AND valid resource access permission
```

This is a **design rule of thumb**: every condition must be evaluated using trusted data on the server or from an identity provider verified by the system. The browser must never send `accountStatus=ACTIVE` itself to bypass policy.

## 2. Building a meaningful set of statuses

There is no single mandatory list of statuses for every product. Name them clearly, define them consistently, and use only statuses that actually change system behavior. The model below is an **example** for an application with self-service registration and account administration.

| Status | Meaning | Key Behavior |
| --- | --- | --- |
| `PENDING_VERIFICATION` | Account created but has not completed activation requirements, such as email confirmation or required approval | Allow only specified registration-completion steps; deny access to protected resources |
| `ACTIVE` | Account has met lifecycle requirements to operate | Can sign in and access **if** authentication, session, and authorization checks pass |
| `SUSPENDED` | Suspended by security, fraud-control, or administrative decision | Block sign-in and resource usage; only authorized actors/flows may lift it |
| `DEACTIVATED` | Deactivated at the valid request of the account owner or organizational workflow | Disallow usage; reactivation requires a dedicated verification flow and policy |
| `PENDING_DELETION` | Deletion workflow started, potentially within a policy-defined grace period | Block normal operations; handle data/sessions per deletion policy |
| `DELETED` | Account has completed deletion from a lifecycle perspective | No sign-in, no recovery via normal sign-in; retaining a minimal tombstone depends on law and design |

**Warning on naming:** One product may call `DISABLED` `DEACTIVATED`, or call `BLOCKED` `SUSPENDED`. What matters is defining cause, scope, authority to change, and recovery rules. If two statuses share identical policies, consider whether separating them is necessary.

### Do not mix every condition into one enum

A real-world system typically needs **multiple independent state dimensions**:

| Attribute | Example | Purpose |
| --- | --- | --- |
| `accountStatus` | `ACTIVE`, `SUSPENDED`, `PENDING_DELETION` | Account lifecycle |
| `emailVerified` | `true/false` | Email control verified |
| `loginLockUntil` | Expiration time of temporary sign-in lock | Mitigate bulk password or OTP guessing |
| `securityHold` | Pending compromise review | Block or restrict actions per policy |
| `credentialStatus` | Active, lost, revoked | Status of **each individual** authenticator |
| `sessionRevocationVersion` or `authEpoch` | Monotonically increasing number on session revocation | Invalidate old sessions/tokens |
| `riskTier` | Server-computed risk level | Decide whether to require step-up, alert, or deny |

For example, a user is `ACTIVE` but repeatedly enters the wrong password. The system can apply `loginLockUntil` together with rate limiting while keeping `accountStatus=ACTIVE`. If an administrator simultaneously suspends the account, expiration of the temporary login lock **must not automatically change `SUSPENDED` back to `ACTIVE`**.

Account status should reflect meaningful decisions with clear ownership; applying temporary lockouts, CAPTCHAs, or increasing sign-in attempt friction are separate mechanisms.

## 3. Designing state transitions as a state machine

Each transition must be defined by **source state, triggering event, precondition checks, authorized actor/mechanism, and side effects**. Never allow the client to send a new value directly to be written to the database.

The diagram illustrates several valid paths:

```mermaid
stateDiagram-v2
    [*] --> PENDING_VERIFICATION: Create account
    PENDING_VERIFICATION --> ACTIVE: Complete verification/approval
    PENDING_VERIFICATION --> PENDING_DELETION: Cancel registration
    ACTIVE --> SUSPENDED: Security/admin decision
    SUSPENDED --> ACTIVE: Review and restore operation
    ACTIVE --> DEACTIVATED: Account owner/org deactivates
    DEACTIVATED --> ACTIVE: Approved reactivation
    ACTIVE --> PENDING_DELETION: Valid deletion request
    DEACTIVATED --> PENDING_DELETION: Valid deletion request
    SUSPENDED --> PENDING_DELETION: Permitted deletion flow
    PENDING_DELETION --> DELETED: Complete deletion
    PENDING_DELETION --> DEACTIVATED: Cancel deletion if policy permits
    DELETED --> [*]
```

The diagram shows an example policy, **not** mandatory transitions. Whether canceling deletion, reactivating, or deleting suspended accounts is allowed depends on product policy, data retention rules, and authorized decision-makers.

### Specifying critical transitions

| Transition | Who/What Is Authorized? | Typical Checks and Side Effects |
| --- | --- | --- |
| `PENDING_VERIFICATION → ACTIVE` | Trusted verification flow, approval system | Verify unexpired, single-use challenge bound to right account; complete mandatory conditions |
| `ACTIVE → SUSPENDED` | Security mechanism or authorized administrator | Store reason, increment revocation version, revoke sessions/refresh tokens, emit appropriate alerts |
| `SUSPENDED → ACTIVE` | Actor/flow authorized to lift suspension | Verify root cause resolved; consider resetting credentials/MFA and requiring fresh sign-in |
| `ACTIVE → DEACTIVATED` | Properly authenticated owner or authorized organization | Re-authenticate for sensitive operation, revoke sessions, disable access |
| `DEACTIVATED → ACTIVE` | Verified reactivation workflow | Evaluate identity, credentials, and organizational permissions; do not blindly restore old tokens |
| `ACTIVE/DEACTIVATED → PENDING_DELETION` | Account owner or authorized workflow | Verify authority, block normal access, create auditable deletion request |
| `PENDING_DELETION → DELETED` | Trusted deletion job per policy | Delete/anonymize data per applicable scope and deadline; revoke all remaining access paths |

### Invariants to maintain

1. **Deny by default:** Unrecognized status, unexpected `null`, or missing record must never be interpreted as `ACTIVE`.
2. **Suspension takes precedence:** Sign-in, password recovery, email verification, or temporary lock expiration must never automatically lift a suspension.
3. **Verify the exact subject:** Verification events, credential linking, and deletion cancellations must bind to the exact target account, not a client-chosen ID.
4. **Effective revocation:** When transitioning to a blocking status, previously issued access tokens/sessions must not continue passing checks merely because they have not expired yet.
5. **No silent resurrection:** A `DELETED` account must not silently revert to `ACTIVE` due to a late email verification or an IdP callback.
6. **Auditable:** Record the deciding actor, reason, before/after states, timestamp, and event ID in a controlled manner.

## 4. From status to sign-in and access decisions

Account status must be checked **at least at the boundaries where the system grants or continues access**:

- Before issuing a session/token after credentials have been verified.
- At the access control point of signed-in APIs/resources, according to revocation immediacy requirements.
- Before performing sensitive actions: changing email, adding/removing passkeys, updating MFA, granting roles, transferring funds, exporting data.
- When a refresh token is used to obtain a new access token.
- After events changing status, credentials, security locks, or completing recovery.

### Old sessions must also be checked

Suppose a service issues a JWT valid for 30 minutes. At minute 5, the account transitions to `SUSPENDED`. If APIs only verify the JWT signature and `exp`, whoever holds the token can continue sending requests until minute 30. **Changing status in the database does not automatically invalidate already-issued stateless JWTs.**

Control options include:

- Checking account and session status server-side on every access, or at a gateway/authorization service with reliable synchronization.
- Binding `authEpoch`/revocation version to the session or token; reject if the verified version is older than the current one.
- Revoking refresh tokens, blocking issuance of new access tokens, and revoking server-side sessions immediately upon status change.
- Shortening access token lifetime to **limit** the risk window if immediate revocation checking is not yet feasible; short lifetimes **do not replace** immediate revocation requirements for sensitive operations.

If status caching is used, define synchronization latency bounds, disconnect handling, and stale-token tolerance. For critical operations, unverifiable status data generally must be handled **fail closed**. At the same time, balance availability via a sufficiently reliable status source rather than arbitrarily skipping security checks.

### Logical check ordering

```mermaid
flowchart TD
    A["Request arrives at app/API"] --> B{"Valid session/token proof?"}
    B -- "No" --> X["Deny request"]
    B -- "Yes" --> C["Get account ID from verified source"]
    C --> D{"Account status permits?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Security block applies?"}
    E -- "Yes" --> Y["Deny or require security resolution"]
    E -- "No" --> F{"Auth level recent and strong enough?"}
    F -- "No" --> G["Require re-authentication / step-up"]
    F -- "Yes" --> H{"Authorized for resource?"}
    H -- "No" --> X
    H -- "Yes" --> I["Execute operation and log appropriately"]
```

Design rule: **valid authentication is a necessary condition, not the final access decision**. Boundaries such as client ↔ backend, backend ↔ IdP, and gateway ↔ business services must agree on what a suspended account means.

### Java code example: server-side policy

The example below illustrates an account lifecycle check layer. `VerifiedSession` must be created **after** middleware verifies signature/token, issuer, audience, expiration, and session status. `AccountSnapshot` must be read from a trusted data store and must never come directly from the request body.

```java
import java.time.Instant;
import java.util.UUID;

enum AccountStatus {
    PENDING_VERIFICATION,
    ACTIVE,
    SUSPENDED,
    DEACTIVATED,
    PENDING_DELETION,
    DELETED
}

enum AccessDecision {
    ALLOW,
    DENY,
    REAUTHENTICATE
}

record AccountSnapshot(
        UUID id,
        AccountStatus status,
        long authEpoch,
        boolean securityHold) {}

record VerifiedSession(
        UUID accountId,
        long issuedAtAuthEpoch,
        boolean active,
        Instant strongAuthAt) {}

class AccountAccessPolicy {
    static AccessDecision evaluate(
            AccountSnapshot account,
            VerifiedSession session,
            Instant now,
            boolean sensitiveAction,
            boolean authorizedForResource) {

        if (account == null || session == null || !session.active()) {
            return AccessDecision.DENY;
        }

        if (!account.id().equals(session.accountId())
                || account.status() != AccountStatus.ACTIVE
                || account.securityHold()) {
            return AccessDecision.DENY;
        }

        // authEpoch increments when all sessions of the account are revoked.
        if (account.authEpoch() != session.issuedAtAuthEpoch()) {
            return AccessDecision.DENY;
        }

        if (!authorizedForResource) {
            return AccessDecision.DENY;
        }

        // Illustrative application threshold only, not an AAL standard.
        if (sensitiveAction
                && (session.strongAuthAt() == null
                    || session.strongAuthAt().isAfter(now)
                    || session.strongAuthAt().isBefore(
                            now.minusSeconds(600)))) {
            return AccessDecision.REAUTHENTICATE;
        }

        return AccessDecision.ALLOW;
    }
}
```

Important limitations of this sample:

- `strongAuthAt` must be set only after an authentication strong enough **for the action's policy** (e.g., phishing-resistant auth for critical credential changes). Recency alone does not prove a strong method.
- `authorizedForResource` must be checked server-side against the **specific resource**; an `ACTIVE` account does not mean it is authorized.
- `loginLockUntil` typically blocks **new sign-in attempts**, without automatically killing all active sessions. If compromise is suspected, `securityHold` and `authEpoch` can block existing sessions per security decision.
- The “10 minutes” value in the example is purely illustrative. Product rules may differ by risk level and compliance requirements.
- The sample assumes account status is fetched with sufficient freshness. Stale caches or delayed revocation events require dedicated handling.

## 5. Login lockouts, risk restrictions, and suspensions are not the same

Authentication systems must defend against credential stuffing, password guessing, bulk OTP trials, and MFA fatigue. However, **permanently locking an account after a fixed number of failed attempts** can be abused by attackers to cause denial of service for legitimate users.

Multiple coordinated measures should be considered:

| Scenario | Appropriate Mechanism | Notes |
| --- | --- | --- |
| Repeated failed attempts on one account | Rate limiting, increasing backoff, time-bound temporary login lock | Do not turn automatically into a long-term `SUSPENDED` decision |
| One source trying many accounts | Rate limit by source, account, network/device, and signal analysis | Do not rely solely on IP because IPs can be shared or rotated |
| Repeated MFA push prompts | Limit request count, number matching/transaction context where appropriate, abuse detection | Prevent users from approving out of fatigue |
| Sign-in from unusual context | Additional verification step, temporarily block action, alert | Risk is a signal; do not treat location/IP itself as an authentication factor |
| Evidence of credential/session compromise | `securityHold`, revoke sessions, investigate; possibly `SUSPENDED` | Requires controlled unblocking and audit logs |

Suppose there are 100 failed attempts for account A. The system sets `loginLockUntil = 10:30`. At 10:30, the temporary login attempt lock can expire; **no event should implicitly allow `SUSPENDED → ACTIVE`**. Lifecycle state and automated anti-abuse blocks must be managed independently.

When displaying sign-in errors, consider a generic message like “Unable to sign in with the provided credentials” to avoid revealing whether an account exists or is suspended. Once the account owner is securely authenticated, the system can provide more detailed support guidance. Internal logs must be specific enough for incident response without exposing sensitive reasons to strangers.

## 6. Account status in special flows

### 6.1. Registration and email verification

Users create a new account in `PENDING_VERIFICATION` status. A verification code or email confirmation link proves the actor performing that step has access to the communication channel at verification time; it **does not by itself prove legal identity**.

The activation flow should:

1. Generate an unpredictable, expiring, single-use challenge bound to `accountId` and verification purpose.
2. Rate-limit issuing/resending challenges to prevent spam and abuse.
3. Upon receiving the challenge, check exact purpose, expiration, target account, and source state.
4. Transition `PENDING_VERIFICATION → ACTIVE` only if all other prerequisites are satisfied. If the account is already suspended or pending deletion, do not transition to `ACTIVE` from a late event.
5. Decide whether the registration session may continue or requires signing in again; do not grant out-of-scope privileges prior to activation.

Likewise, an old email verification link must **never** restore a deleted account or lift an administrative suspension.

### 6.2. Forgot password and account recovery

Resetting a password is a credential operation, **not implicitly an account status transition**. Check status and apply separate recovery policies:

- For `ACTIVE`, allow reset via sufficiently strong verification, single-use, expiring, anti-enumeration recovery tokens.
- For `SUSPENDED`, do not automatically clear the suspension flag after resetting the password; lifting suspension requires separate authority.
- For `DEACTIVATED`, reactivation may require extra verification and need not occur automatically upon password change.
- For `PENDING_DELETION` or `DELETED`, disallow normal recovery if policy prohibits it.

Recovery email or SMS OTP that is weaker than the primary sign-in mechanism can become a bypass around MFA/passkeys. After recovery, consider revoking sessions, requiring re-enrollment of appropriate factors, alerting on changes, and temporarily restricting sensitive operations. Do not carry over high assurance from old sessions or authenticators.

### 6.3. Federated sign-in and SSO

When an application trusts an Identity Provider (IdP), two decision layers can exist:

- The IdP verifies authentication identity, account status at the IdP, and issues an assertion/token.
- The application (relying party) checks the assertion/token and **local account status** per application policy.

An application must not assume “the IdP just succeeded at login, so the local account is definitely `ACTIVE`.” The application account might already be suspended, have its membership revoked, or be pending deletion.

When syncing accounts from an organization (e.g., provisioning/deprovisioning flows), clearly define the mapping: whether disabling a user at the source blocks sign-in, blocks APIs, revokes sessions, and revokes group permissions in the application. Handle duplicate or out-of-order updates using trusted versions/timestamps and precedence rules; **never let a stale activation event overwrite a newer suspension decision**.

When using OIDC, validate tokens per protocol—especially `iss`, `aud`, signature, `exp`, and required constraints. When linking accounts, use the issuer's stable identifier key, typically the `iss + sub` pair, instead of auto-linking solely because email addresses match. Identical email strings do not prove two accounts belong to the same subject.

### 6.4. Account deletion, data, and re-registration

`PENDING_DELETION` requires explicit policy on cancellation rights, grace period (if any), session handling, and evidence preservation for audits under applicable law. Once deletion completes, `DELETED` is a logical state; personal data can be deleted/anonymized, while a minimal tombstone record is kept **only if** there is a clear legal basis and purpose.

Prevent the following:

- **Identifier reuse:** a new registrant using the same email must not inherit resources, permissions, tokens, or IdP links of the deleted account.
- **Late callbacks:** delayed verification emails, async jobs, IdP webhooks, or old billing events must not reactivate the account.
- **Unrevoked sessions:** APIs continuing to allow access during pending deletion or after deletion.
- **Concurrent race conditions:** a deletion cancellation request and a background deletion job running simultaneously; enforce ordering and atomicity.

Do not treat “deactivation” and “data deletion” as the same operation: one blocks access, while the other handles the data lifecycle under product and legal obligations.

## 7. Storing and updating status safely

### Illustrative data model

```text
Account
  id                       UUID (stable, never use email as primary key)
  status                   AccountStatus
  statusReasonCode         internal reason code
  statusChangedAt          server timestamp
  statusChangedBy          acting subject/system
  version                  record version number
  authEpoch                session revocation version
  loginLockUntil           temporary login lock (if any)
  securityHold             risk control flag (if any)

AccountStatusEvent
  eventId, accountId
  fromStatus, toStatus
  reasonCode, actorId, occurredAt
  correlationId, previousVersion, newVersion
```

Do not put recovery tokens, passwords, private keys, or MFA secrets in event logs. Logs must be protected from unauthorized modification/deletion with restricted access; reason codes can be stored in place of detailed sensitive data.

### State transitions must be atomic

Two concurrent requests can lead to an invalid state. For example, an email verification flow activates an account while an administrator suspends it. If each flow simply does “read → write”, the later operation can overwrite the earlier one.

One approach is **optimistic concurrency control**: update only when the record still has the expected source state and version that were read.

```sql
-- Example: suspend an account only if currently ACTIVE at the expected version.
UPDATE accounts
SET status = 'SUSPENDED',
    status_reason_code = :reason,
    auth_epoch = auth_epoch + 1,
    version = version + 1,
    status_changed_at = :now,
    status_changed_by = :actor_id
WHERE id = :account_id
  AND status = 'ACTIVE'
  AND version = :expected_version;
```

If the updated row count is **0**, the operation failed: the status may have changed, the version may be stale, or the account may not exist. The service must re-read and decide whether to retry or return a conflict error; **never drop the version condition to force a write**.

Within the same transaction, an event can be written to an outbox for publishing after commit to drive notifications and revocation across other systems. Consumers must process duplicate events idempotently and never apply an event older than the latest known version.

### Permission to change status is sensitive

APIs like `PATCH /admin/accounts/{id}/status` require administrative authentication, narrowly scoped authorization, organization/tenant scope checks, and auditing. The `status` field sent by a client is only a **transition request**, not the final decision authority. For sensitive actions, require re-authentication/step-up, separation of duties, or two-person approval if the risk model demands it.

In multi-tenant systems, a globally `ACTIVE` account does not mean the user remains a member of every organization. **Membership** status (e.g., `ENABLED`/`REVOKED` in a tenant) should be stored and checked independently. Suspending in one tenant does not necessarily block the account system-wide; policy must specify the scope.

## 8. Real-world scenarios and verification

### Scenario A: Sign-in abuse followed by support request

An attacker tries many wrong passwords on Linh's account. The system rate-limits, applies `loginLockUntil`, and alerts if needed. Linh remains `accountStatus=ACTIVE`; once the temporary lock expires and authentication checks pass, Linh can sign in. If there are signs the account was compromised, the system can set `securityHold`, revoke sessions, and transition to `SUSPENDED` via an authorized flow. Expiration of `loginLockUntil` must not clear `securityHold` or `SUSPENDED`.

### Scenario B: Suspended while old token is still unexpired

An admin account is issued a 20-minute access token; after 5 minutes, security suspends the account. The system increments `authEpoch`, revokes refresh tokens, and blocks sessions at the access control layer. APIs checking status/version reject the old token even though its signature is still valid. If an API checks only token signature and expiration, that is an **access revocation vulnerability** that must be fixed according to the product's assurance requirements.

### Scenario C: Self-service password reset to bypass suspension

A `SUSPENDED` account requests password recovery and successfully verifies the email link. The service may record the credential update per policy, but **must not** transition the account to `ACTIVE`. The user receives guidance to contact support through an appropriate channel; authorized administrators examine the cause before lifting the suspension.

### Scenario D: Employee offboarding while SSO app session persists

HR/IdP disables an employee's account. The application receives the deprovisioning event, resolves the exact identifier pair, and updates the corresponding account status or membership. Any active sessions in the application must be handled per revocation policy. SSO does not automatically clear cookies already issued by the application; the application must actively enforce local status or revocation mechanisms.

### Recommended test matrix

| Condition | Expected Result |
| --- | --- |
| `PENDING_VERIFICATION` + correct password | Allow only verification-completion steps; do not grant normal access |
| `ACTIVE` + wrong credential | Deny, apply appropriate anti-abuse controls |
| `ACTIVE` + valid session + sufficient permissions | Allow if no blocks apply and required auth level is met |
| `SUSPENDED` + valid passkey | Deny use of account |
| `SUSPENDED` + unexpired old token | Deny access per revocation policy |
| `DEACTIVATED` + password reset request | Do not auto-transition to `ACTIVE` |
| `PENDING_DELETION` + old email verification callback | Do not reactivate account |
| `DELETED` + email registered by someone else | Create new identity/account; do not inherit old permissions or sessions |
| `ACTIVE` + unexpired `loginLockUntil` | Block new sign-in attempts; do not change lifecycle status |
| `SUSPENDED` + `loginLockUntil` just expired | Remains `SUSPENDED` |
| Two tasks updating account with same `version` | Only the task satisfying atomic condition writes; the other handles conflict |
| Client sends `status=ACTIVE` while backend stores `SUSPENDED` | Backend does not trust client; still denies |
| IdP active but local account suspended | Application still denies |
| Valid token but missing resource permission | Deny resource access |

Beyond functional testing, monitor failed attempt counts, reactivation rates, status-change events, session revocation latency, IdP sync errors, and status mismatches with caches. Alert on anomalous behavior while avoiding sensitive credentials in telemetry.

## 9. Design checklist and practice exercise

Before implementing account status, verify these questions:

1. Does every status have a clear **meaning, entry condition, exit condition, and authorized actor**?
2. Does the system genuinely distinguish `PENDING_VERIFICATION`, `SUSPENDED`, `DEACTIVATED`, and `DELETED` in actual behavior?
3. Are temporary login lockouts, risk signals, credentials, sessions/tokens, and tenant membership states separated from the account lifecycle?
4. When an account is suspended, are issued sessions/tokens revoked or rejected within the timeframe required by the business?
5. Could registration, password reset, identity linking, or recovery accidentally move a blocked account back to `ACTIVE`?
6. Do state transitions check authorization, source state, data version, and write audit logs?
7. Does the application handle late callbacks, duplicate webhooks, IdP sync failures, and concurrent update requests?
8. Do APIs continue checking permissions for the specific resource after authentication and status checks?
9. When status is unknown or the status store fails, does the system fail closed appropriately for the risk rather than defaulting to allow?

### Case study exercise

An online learning platform marks accounts `ACTIVE` when learners verify their email. Learners can sign in with passwords or passkeys; sessions last 7 days. The system automatically locks sign-in for 15 minutes after too many failed attempts, and administrators can suspend accounts. After forgetting a password, a learner uses email to recover.

Design a complete policy:

- Draw the account state machine and indicate where temporary failed-login locks reside.
- Identify the points where account status must be checked when issuing a new session, refreshing tokens, and accessing lessons or admin actions.
- Describe what happens to an unexpired 7-day session immediately after an administrator suspends the account.
- Handle the case where a `SUSPENDED` learner still completes a password reset via email.
- Design safe handling when a delayed email verification event and a suspension request arrive nearly simultaneously.

**Self-assessment criteria:** No email verification, password reset, temporary lock expiration, or IdP callback may bypass a suspension order. Unexpired tokens must not implicitly bypass status checks; all critical transitions must have preconditions, authorized actors, and an audit trail.

---

**Core takeaway:** Account status is a lifecycle decision governing **account lifecycle and operational eligibility**. It is distinct from whether a credential is valid, MFA is enabled, a session is alive, or a user has permissions on a resource. Secure authentication systems must enforce status during both sign-in and ongoing access, control state transitions strictly, and close bypasses via account recovery, stale tokens, or asynchronous events.
