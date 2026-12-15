# Account lock in the IAM lifecycle

Account lock is a control that interrupts one or more authentication, session-usage, or access capabilities of an identity according to a defined policy. When seeing an "account locked" message, operators need to know clearly: why it was locked, where it takes effect, who has authority to release it, and which conditions allow release.

In an identity and access management (IAM) platform, account lock sits at the intersection of authentication, account lifecycle, and security operations. A user may remain an active employee with the right roles assigned, yet be temporarily unable to sign in due to multiple failed authentication attempts. Conversely, an identity suspended by an administrative decision must not become active again merely because a password-guessing lock duration expired.

This lesson focuses on defining lock scopes, designing lock and unlock conditions, handling active sessions, synchronizing with SSO, and recording audit accountability. Data models, durations, and thresholds in examples are illustrative choices to explain design, not standard configurations for every system.

## 1. How does account lock differ from other lifecycle operations?

Systems may name states differently. What must be aligned is the business meaning of each operation.

| Operation | Primary purpose | Recoverability | Key considerations |
| --- | --- | --- | --- |
| Temporary lock due to failed authentication | Slow down online secret guessing | May auto-expire or be released via workflow | Does not prove the account was compromised |
| Security lock | Prevent continued use of a suspected compromised identity | Released only after incident-handling conditions are met | May require blocking issued sessions and tokens too |
| Administrative lock | Enforce an authorized decision | Handled by authorized people or workflows | Does not auto-expire unless policy specifies |
| Disable or suspend | Temporarily halt the account's active status | Requires a reactivation decision | Login counters do not govern this state |
| Revoke an authenticator | Stop accepting a specific authentication factor, such as a security key or password | May require enrolling a replacement factor | Does not necessarily lock the entire identity |
| Revoke permissions | Remove roles, groups, or entitlements | Follows permission-granting workflow | User may still be able to sign in |
| Delete or close account | End part of the identity lifecycle | Depends on retention and recovery policies | Should not be used as a substitute for temporary locking |

**Example:** Lan enters the wrong password on the HR portal and gets locked out of the password method for a short duration. This does not automatically delete the `EMPLOYEE` role. If Lan resigns, the offboarding workflow must revoke permissions and related access capabilities; it cannot be replaced with a `locked_until` timestamp waiting for expiration.

Locking also does not replace RBAC or ABAC. After authentication is allowed to proceed, every action must still be authorized against the target resource.

## 2. What dimensions does a lock decision require?

### 2.1. Cause and deciding principal

Separating causes helps the system choose the right recovery path:

- `AUTH_FAILURE`: exceeded the failed-authentication threshold of a policy.
- `SECURITY_HOLD`: suspected compromise, leaked secret, or anomalous activity requiring investigation.
- `ADMIN_HOLD`: approved administrative request.

Do not use a single boolean field `locked` as the entirety of lock information. A `true` value does not show whether the lock can auto-expire, whether support staff may clear it, or whether incident handling is required before reopening.

### 2.2. Enforcement scope

A lock decision may apply to:

| Scope | Example | Desired outcome |
| --- | --- | --- |
| A single authentication method | Temporarily block password login for account A | Alternative methods may only be used if policy permits and meets required assurance |
| A single application or tenant | Lock access to organization X's admin portal | Must not automatically affect an account with the same name in organization Y |
| All sign-ins for the identity | Block every login path for A | Password, SSO, and fallback paths must all undergo corresponding checks |
| Sessions and tokens | Block continued use of a suspected compromised identity | Requires revocation or rejection mechanisms where sessions/tokens are used |

Locking a username on one screen does not mean locking the identity across every application. The design must specify where decisions are made and where those decisions are enforced.

### 2.3. Duration and release conditions

A temporary lock may have `expires_at`. A lock requiring investigation may have no automatic expiration time. Beyond time, reopening conditions may include verifying the account owner, rotating exposed secrets, re-enrolling MFA, revoking sessions, or a decision from the incident handler.

An illustrative record:

```text
lock_id          = lock-7f2
subject_id       = usr-184
tenant_id       = tenant-acme
reason           = AUTH_FAILURE
scope            = PASSWORD_LOGIN
created_by       = auth-policy-engine
created_at       = 2026-11-26T02:00:00Z
expires_at       = 2026-11-26T02:10:00Z
state            = OPEN
revision         = 3
policy_version   = password-policy-7
case_reference   = null
```

`subject_id` is the stable identifier after the system resolves the login name. Valid aliases such as email and username must resolve to the same identity per system identity rules. Never arbitrarily lowercase or transform identifier types unless the identity provider specifies so.

## 3. Do not collapse lifecycle state and locks into one switch

A simple model keeps three independent data groups:

```text
lifecycle_status: ACTIVE | SUSPENDED | TERMINATED
lock_records: multiple locks with distinct reasons, scopes, and conditions
access_grants: roles, groups, entitlements, and policy attributes
```

At sign-in time, part of the allow condition can be expressed as:

```text
allowed_to_continue_authentication
    = lifecycle_allows
      AND no_active_lock_covers_current_method
      AND method_is_still_allowed
      AND request_passes_relevant_rate_controls
```

This is only the condition to continue the authentication process, not a conclusion that authentication succeeded or that resource access is granted.

```mermaid
flowchart TD
    A[Sign-in request] --> B{Lifecycle allows?}
    B -- No --> X[Deny per policy]
    B -- Yes --> C{Covering admin or security lock?}
    C -- Yes --> X
    C -- No --> D{Active temporary lock?}
    D -- Yes --> E[Return generic response and recovery path]
    D -- No --> F[Check rate limits and authenticate]
    F --> G{All mandatory steps completed?}
    G -- No --> H[Record outcome by error type]
    G -- Yes --> I[Re-check status before issuing session]
```

If an identity simultaneously has a temporary lock and a `SECURITY_HOLD`, expiration of the temporary lock only invalidates that lock. `SECURITY_HOLD` continues blocking access within its scope. Unlock commands must target specific records and causes, avoiding generic actions like "set account to ACTIVE."

## 4. Brute-force lockouts and abuse risks

Login attempts take different shapes:

| Activity type | Basic signal | Limitation of a single counter |
| --- | --- | --- |
| Brute force on one account | Trying many secrets for the same identity | Counting by IP can be bypassed using multiple sources |
| Password spraying | Trying a few common passwords across many accounts | Each individual account may stay below its lock threshold |
| Credential stuffing | Trying leaked username/password pairs | Some attempts may succeed immediately |
| Deliberate lockout (DoS) | Failing intentionally against a target account to block the owner | Overly sensitive locks become a denial-of-service tool |
| Application misconfiguration | Devices or jobs keep using an old secret | Lock recurs right after support unlocks it |

Per OWASP, lockout policies must define failure thresholds, observation windows, and lock durations; account-bound counters help address IP rotation. Policies must also weigh the risk of attackers locking out legitimate users. See [OWASP Authentication Cheat Sheet — Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout).

From these scenarios, the HR portal design in this lesson uses multiple layers: rate-limiting traffic before running expensive secret verification, tracking per identity, and observing attempt patterns across multiple identities. IP and device are supporting signals; one IP may represent an entire office or mobile carrier, while source addresses may be distributed across many machines.

Locking does not cure theft of an existing session or immediate use of a leaked valid password. Therefore, when suspected compromise is the cause, transition to incident response rather than merely extending brute-force lock durations.

## 5. Designing a temporary lock policy

### 5.1. Parameters must have clear semantics

The example below illustrates a policy for educational purposes:

| Component | Illustrative value | Meaning |
| --- | --- | --- |
| Threshold | 5 failures | The 5th failure triggers the lock within the evaluated scope |
| Observation window | 10-minute sliding | Counts only failures within the most recent 10 minutes |
| Lock duration | 10 minutes | Measured from when the lock was triggered |
| Locked path | Password login | Does not imply all other methods are banned |
| Requests during lock | Rejected, logged separately | Must not auto-extend lock duration with every new attempt |
| When lock expires | Reopen password path if no other block remains | Must not auto-issue sessions or restore revoked permissions |

A sliding window differs from a fixed window. With fixed 10-minute intervals, a burst of attempts can cluster at the end of one interval and the start of the next. If documentation says "10-minute sliding" but implementation resets counters on clock boundaries, the policy semantics have changed.

Another throttling approach is progressive backoff, such as increasing wait times up to an upper cap. The design still needs an overall cap on attempts and must define when counters reset; adding wait delays alone does not express every authenticator protection requirement.

### 5.2. Temporary lock vs. disabling an authenticator

NIST SP 800-63B-4, section 3.2.2, specifies limiting consecutive failed authentication attempts using a specific authenticator; unless otherwise required, the upper limit is 100 and exceeding it must disable that authenticator. A disabled authenticator must be rebound through an appropriate process before further use. This is an upper bound within the standard's scope, not a recommendation to set a threshold of 100 for every application. See [NIST SP 800-63B-4 — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html#rate-limiting).

Therefore, the short-window counter in the example and the consecutive-failure counter for authenticator policy may be two separate data points. Wiping all failure traces after 10 minutes will not automatically satisfy consecutive-failure limit requirements. A design specification must clarify what each counter protects.

### 5.3. Identifying the exact events counted

Do not lump every error outcome under "wrong password":

- Wrong passwords are recorded in the password method's failure stream.
- Wrong OTPs are counted per the OTP step and corresponding authenticator policy.
- Connection errors to the IdP or secret-store timeouts are dependency failures, not evidence the user entered a wrong secret.
- Requests blocked before authentication by rate limits are measured separately.
- Resent identical requests from retries need identification to avoid double-counting outcomes.

Similarly, a right password does not mean full login succeeded if MFA remains mandatory. Specify which counter resets after a successful step; never let password success continuously clear the OTP counter and allow unlimited OTP guessing.

## 6. Login processing flow and consistency

In a multi-instance application, in-memory counters per process do not form a shared limit. Web paths, mobile apps, and other login channels may also authenticate the same identity.

Illustrative flow:

```text
1. Apply pre-authentication rate controls.
2. Resolve tenant and identifier per system rules.
3. Read lifecycle state, locks, and applicable policy.
4. If the authentication path is blocked, return a generic response.
5. Verify the allowed authenticator.
6. Record the outcome via a consistent per-identity/method operation.
7. If MFA is incomplete, create only a scoped intermediate auth state.
8. Before issuing a full session, re-check currently active conditions.
9. Issue the session only if the final decision still permits.
```

This is a processing model, not complete server code. Secret management, replay protection, securing intermediate MFA states, and protocol verification require dedicated authentication mechanisms.

### 6.1. Counter and lock updates must be atomic

Suppose the counter is 4 and the threshold is 5. Two instances reading 4 and both writing 5 can lose an event. Another instance might decide to issue a session based on stale state.

Recording failures, detecting threshold breaches, and creating locks require appropriate atomicity. Use database transactions, atomic operations in a shared state store, or per-identity serialization. Identity keys must include tenant when tenants have separate account spaces.

If product requirements strictly prohibit any further secret verification attempts after the threshold, control in-flight requests via admission control or serialization. Atomically incrementing only after verification finishes can still let concurrent requests pass verification before the lock is created.

Do not hold a long database transaction across an entire external IdP call or expensive password verification. Secret verification can run outside a short transaction, followed by using a state version to confirm the result still applies. If the credential changed or the account just received a security lock, results from a stale snapshot must not auto-issue a session.

### 6.2. Session issuance and state changes can race

Scenario to handle:

```text
T1: request A verifies successfully against old data
T2: SOC creates SECURITY_HOLD for the same identity
T3: request A prepares to issue a session
```

At T3, the system must observe T2's decision or have a mechanism making the newly issued session unusable after the committed effective point. Checking status only at the start of a request is insufficient.

One design option binds sessions to an identity security version and checks that version at enforcement points. Another option is a centralized session store with controlled revocation. Each option must describe enforcement latency and behavior when status cannot be read; never promise "system-wide instant lock" if enforcement points only sync periodically.

### 6.3. Expiration must take effect immediately in checks

For time-bounded locks, the active condition can be:

```text
state == OPEN
AND (expires_at is unset OR server_time < expires_at)
```

Server or data-store clocks serve as the reference; never use clocks sent by the browser. Background jobs may transition expired records for reporting, but allowing login must not depend entirely on whether a job ran on that exact minute.

## 7. Unlocking is an authorized operation

Unlocking changes the usability of an identity, so define clearly who may act and which evidence is accepted.

| Principal | Example scope | Limits to enforce |
| --- | --- | --- |
| User | Self-recover temporary lock via registered channel | Must complete verification; cannot self-clear investigation locks |
| Support agent | Clear `AUTH_FAILURE` for users in assigned tenants | Cannot self-grant roles, disable MFA, or modify termination status |
| SOC analyst | Release `SECURITY_HOLD` in assigned incidents | Requires incident-handling basis and corresponding audit |
| Identity administrator | Handle administrative locks within granted scope | Privileged accounts may require an independent approver |
| Policy engine | Expire temporary locks by time | Must not release locks with other causes |

RBAC can provide permissions like `account.lock.release.auth_failure`. ABAC can add conditions that the actor belongs to the right organization, the target account is within managed scope, and the case is under active handling. Holding a support role does not imply permission to unlock every account across every tenant.

### 7.1. Manual unlock procedure

1. Authenticate the acting staff member and verify permissions on the target account.
2. Re-read the current lock, cause, scope, and record version.
3. Verify the recovery request per procedure; never treat knowing an email or employee ID as sufficient proof of account ownership.
4. Remediate ongoing causes, such as a device still using an old password or a suspected stolen session.
5. Release only the eligible lock, recording actor and justification.
6. Notify via verified channel and require re-authentication per policy.

If a new lock appears while support is acting, the stale command must not accidentally erase the new lock. Conditional updates matching `lock_id`, tenant, and `revision` catch that situation.

The SQL example below only illustrates **auto-releasing an expired brute-force lock**; it is not a complete unlock API:

```sql
UPDATE account_lock
SET state = 'RELEASED',
    released_at = CURRENT_TIMESTAMP,
    released_by = :policy_engine_id,
    revision = revision + 1
WHERE lock_id = :lock_id
  AND tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND revision = :expected_revision
  AND state = 'OPEN'
  AND reason = 'AUTH_FAILURE'
  AND expires_at IS NOT NULL
  AND expires_at <= CURRENT_TIMESTAMP;
```

The caller must check affected row counts. If zero rows updated, re-read status and determine why; never blindly report unlock success. Releasing one lock also does not prove the entire account is allowed access, because other locks or disallowing lifecycle states may remain.

### 7.2. Self-recovery must not become a lock-bypass path

In an illustrative design, an unlock token can bind to the account, purpose, lock record, or state version. Tokens expire after use or when relevant conditions change. A token issued before a security lock appeared must not clear the new security lock.

For mechanisms using tokens via email or recovery channels, OWASP requires attention to unpredictability, expiration, single-use, and rate controls. Submitting a forgot-password request should not automatically lock the account, as outsiders could abuse it to cause disruption. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Changing a password and unlocking are two distinct outcomes. Workflows may combine them when clearly designed, but changing a password does not automatically lift a suspension decision, disable MFA, or restore revoked permissions.

## 8. How do locks affect sessions and tokens?

There are at least three independent decisions:

1. Allow starting or completing new sign-ins?
2. Allow using already-issued sessions or access tokens?
3. Allow using refresh tokens to keep obtaining new tokens?

A lock flag read only at the login screen fails to address the latter two decisions.

| Scenario | Illustrative handling | Aspect to evaluate |
| --- | --- | --- |
| Multiple wrong passwords, no signs of compromise | Block password path; may keep existing valid sessions | Killing all sessions could let a lock-inducing attacker widen impact |
| Suspected account compromise | Block sign-in per incident scope, revoke related sessions and refresh tokens | On which APIs and for how long do access tokens remain valid? |
| Lock within one application only | Enforce at that application and related APIs | Are other applications within the decision's scope? |
| Privileged identity lock | Restrict admin access and handle privileged sessions | Is there a controlled backup admin path for incident response? |

Session revocation requires server-side action or action at the session validation point. Deleting a cookie on one browser does not invalidate copies of stolen session data. See [OWASP Session Management Cheat Sheet — Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

For JWTs verified completely offline by APIs, account state changes do not automatically edit signed tokens. Designs may combine short-lived access tokens, online status checks, revocation lists, or security versions backed by updated state sources. Embedding a version number into a token that the API never checks against current state provides no revocation mechanism.

A useful operational metric is "time from accepting a security lock until relevant access points reject requests." This metric must tie to actual verification paths, cache lifetimes, and sync-failure detection.

## 9. Account lock in SSO and identity federation

In SSO, the IdP authenticates the user and the application relies on that authentication result. The two systems may hold separate operational states:

- The IdP has not locked the user, but the application is locking that person's local account.
- The IdP has locked the user, yet the application still holds an earlier session.
- The application permits both SSO and local passwords, while a new lock was applied on only one path.

A valid OIDC result only proves authentication per protocol and checked conditions. The application must still decide whether the local account is allowed to operate before issuing its own session. SSO callbacks must never become a bypass around identity-wide locks or `SUSPENDED` status.

Conversely, a lock scoped solely to `PASSWORD_LOGIN` may allow an enrolled alternative authenticator to continue operating if policy accepts it. This must be an explicit decision based on assurance level, not an accidental side effect of one login path forgetting to read lock status.

For accounts with multiple federated identities, define whether locks apply to the internal account or only one link. In OIDC systems, information like the issuer and subject pair distinguishes identities from an issuer; never use matching emails as the sole basis to conclude two identities are the same.

Lock notifications between IdP and applications can assist synchronization, but must account for delayed, lost, or out-of-order events. Each side must know the authoritative source for each state type and enforce decisions within its own scope.

## 10. Workload identities and privileged accounts

### 10.1. Workloads can be repeatedly locked by their own retries

Suppose a sync service keeps using an old password after a secret rotation. Each instance retry increments failures and can repeatedly lock the service account. Unlocking without fixing configuration merely repeats the outage.

Suitable handling for this scenario includes identifying the failing workload, stopping or throttling retries, updating configuration with the new secret, checking for exposed credentials if applicable, and only then releasing eligible locks. The workload owner must be pre-identified; never apply an end-user "email the account owner to reset password" flow.

Where infrastructure supports it, workload identities with short-lived credentials and narrow permission scopes reduce reliance on a shared long-lived password. Regardless of mechanism, know which jobs or services a lock operation will disrupt.

### 10.2. High privileges require stricter unlock authorization

Anyone who can unlock an administrative account can restore a sensitive access path. Least-privilege authorization applies to this operation as well: scoped target accounts, permitted lock reasons, and additional verification levels.

An organization may require independent approval to release a security lock on an administrator. If emergency access accounts exist, those paths must be protected, audited, and rehearsed separately; their existence is no excuse to drop all lock controls on regular admin accounts.

## 11. User notifications and auditing

### 11.1. Public responses and operational details have different goals

Before proving account control, a detailed message like "email exists and is locked by SOC" leaks identity information. A generic message may be used:

> Unable to complete sign-in. Please try again later or use the account recovery support channel.

More specific recovery information is provided through appropriate channels after verification. Design must also inspect differences in status codes, response payloads, and processing times; changing one text string alone does not cover all account-state inference vectors.

When simulating password checks for nonexistent identifiers to reduce timing differences, maintain rate and cost limits. Do not turn anti-enumeration protection into an unbounded resource-consumption vector.

### 11.2. Audit events must answer who, what, and why

Example event releasing a temporary lock:

```json
{
  "event_type": "account_lock_released",
  "event_id": "evt-8c1",
  "occurred_at": "2026-11-26T02:10:01Z",
  "tenant_id": "tenant-acme",
  "subject_id": "usr-184",
  "lock_id": "lock-7f2",
  "reason": "AUTH_FAILURE",
  "scope": "PASSWORD_LOGIN",
  "actor_id": "auth-policy-engine",
  "release_method": "EXPIRED",
  "policy_version": "password-policy-7",
  "correlation_id": "req-b31",
  "outcome": "RELEASED"
}
```

The event above only confirms a lock was released. Do not interpret `outcome: RELEASED` as "the account can definitely sign in," because other conditions remain.

For manual actions, include staff identifier, justification or case ID, and approval if required by policy. Never log passwords, OTPs, recovery tokens, or raw session tokens. Log read permissions and retention periods must also match the recorded identity data.

If state changes and event emission cross two systems, handle the possibility of one succeeding while the other fails. State and event records can be written in the same transaction, then delivered via an outbox mechanism. Consumers must handle duplicates and check versions to prevent an old unlock event from overriding a newer lock.

### 11.3. Metrics to distinguish attacks from operational errors

Track lock counts by cause, percentage of affected users, recovery time, repeat locks after unlock, and security-lock enforcement latency. A cluster of locks on workload accounts after a deployment may suggest a misconfiguration; a failure pattern spread across many users may warrant password-spraying investigation.

High lock counts do not automatically prove a policy is good. The policy may be disrupting legitimate users. Metrics must be read alongside verification outcomes, failure traffic, and support volume.

## 12. End-to-end example: an account with two blocking reasons

The company HR portal uses SSO and a separately managed recovery password path. Mai has an `ACTIVE` lifecycle account and the `EMPLOYEE` role.

| Time | Event | State and handling |
| --- | --- | --- |
| 09:00–09:04 | 5 wrong passwords within the illustrative window | Create `AUTH_FAILURE` lock for `PASSWORD_LOGIN` until 09:14 |
| 09:06 | SOC receives evidence that one of Mai's sessions was stolen | Create `SECURITY_HOLD` covering access; handle related sessions and tokens |
| 09:08 | Mai contacts support to unlock | Support verifies request but lacks permission to clear security locks |
| 09:14 | Temporary lock expires | Password brute-force lock clears; account remains blocked by `SECURITY_HOLD` |
| 09:20 | Incident response workflow completes required conditions | SOC releases only the security lock, recording justification and actor |
| 09:22 | Mai signs in again and completes MFA | Application checks lifecycle, locks, and current permissions before granting access |

With only a `locked_until` field, the system could automatically reopen all access paths at 09:14 even though the incident remained unresolved. If support staff had an undifferentiated "clear all locks" button, the same mistake could happen even earlier.

The `EMPLOYEE` role is not re-added by the unlock operation. If Mai's permissions changed via another workflow in the meantime, access decisions must use current permission data.

## 13. Common design mistakes

| Mistake | Consequence | Clearer design formulation |
| --- | --- | --- |
| Storing only `locked = true/false` | Cannot distinguish causes or release authority | Store cause, scope, duration, and accountable actor |
| Extending lock on every new request | Outsiders can keep an account locked indefinitely | Define separately how requests during a lock are handled |
| Counting only per IP | Misses one identity being probed from many sources | Combine per-identity state with source and behavioral controls |
| Per-instance in-memory counters | Limits fragment across instance counts | Use shared state and consistent atomic updates |
| Unlocking by setting lifecycle to `ACTIVE` | May reactivate suspended accounts | Release only the specific authorized lock record |
| Disabling MFA to "help users get in fast" | Lowers recovery assurance | Handle unlocking and authenticator replacement under separate conditions |
| Blocking only the password login screen | SSO or fallback paths can bypass identity-wide locks | Enforce lock scope across all relevant paths |
| Locking account yet keeping all sessions on compromise | Stolen sessions can keep operating | Define revocation behavior and enforcement window |
| Auto-unlocking without investigating workload retries | Lock reappears and service outage continues | Fix the source using faulty credentials before unlocking |
| Recording success when zero rows updated | Reports diverge from actual state | Check update row counts and re-read on conflict |

An effective account lock requires a decision with clear cause, scope, and recovery conditions. Done properly, this mechanism curbs abuse while preserving operational accountability: which locks are active, who has authority to release them, which sessions must be blocked, and what evidence proves the change was enforced.
