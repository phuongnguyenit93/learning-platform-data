# Locked Account State

## 1. "Locked" Needs a Specific Meaning

**The locked account state represents that the system is blocking one or more access capabilities of an account pursuant to a decision with a clear reason, scope, and termination condition.** Locking may aim to slow secret guessing, prevent continued use of a suspicious authentication path, or hold an account in a restricted state for review.

The word "locked" standing alone is insufficient for implementation. You must specify whether new password logins are blocked, a single MFA factor is blocked, all new authentications are blocked, or existing sessions are also blocked. These scopes lead to different security behaviors.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an account may require recovery when a user loses their password, MFA, passkey, or authentication device. The locking model must protect the account in those situations while not creating a shortcut for outsiders to lock victims out or use recovery to bypass active restrictions.

For example, Ha enters the wrong password multiple times and the password login path is temporarily locked. This does not automatically prove the account is compromised, does not automatically revoke the session on Ha's computer, and does not mean all backup passkeys are invalidated. Each effect must be stated by policy and enforced by the backend.

## 2. Distinguishing Locks from Related States

| Concept | Meaning | How it differs from temporary login lockout |
| --- | --- | --- |
| Throttling | Limits the count or rate of requests within a scope | Can slow down a sender without locking the account |
| Authentication lockout | Stops accepting attempts within the locked scope | Usually has a counting window, duration, or specific unlock path |
| Review hold | Holds a restriction until an authorized decision is made | Does not necessarily expire automatically when failed-attempt counters reset |
| Disabled account | Disallows account operation under lifecycle or administrative policy | Resetting a password does not automatically return the account to active |
| Revoked authenticator | A specific authenticator is no longer accepted | Other valid authenticators may still be usable |
| Session revocation | Ongoing access from a prior authentication is terminated | Locking new logins does not necessarily affect existing sessions |
| Recovery pending | A recovery case has not yet completed | Opening a case does not automatically mean the account is locked |
| Expired authenticator | The authenticator is no longer usable because it expired | Not a conclusion that the user failed attempts or is suspicious |

A response like "the account is temporarily unable to sign in" can hide sensitive details in public UI. Internally, causes must still be distinguished so the right handling is chosen.

In particular, **unlocking is not the same as account recovery, and successful recovery does not implicitly remove every type of lock**. A user might only need to wait out a failed-attempt lockout; conversely, someone who just reset their password may still have to wait for review of another security restriction.

## 3. Placing Locks in a Multi-Dimensional Model

### 3.1. Avoid Overloading a Single Status Field

A design with only the values `ACTIVE`, `LOCKED`, `RECOVERING`, `DISABLED` runs into trouble when multiple events happen together. For example, an account undergoing recovery can still be disabled by an administrative decision. Replacing `DISABLED` with `RECOVERING` can erase critical restriction information.

These conceptual dimensions can be separated:

```text
Account lifecycle          : active / disabled
Access restrictions        : none / one or more restrictions
Per-authenticator state    : valid / temporarily locked / revoked
Recovery case state        : none / verifying / completed / other terminal state
Per-session state          : valid / re-authentication required / revoked
```

This is a conceptual model, not a requirement that every system create five exact tables or five fields. What matters is that a change in one dimension does not automatically erase conditions in another.

### 3.2. Access Decisions Must Evaluate Currently Effective Conditions

A general rule for a new sign-in can be expressed as:

```text
Allow sign-in to proceed
    = lifecycle allows
      AND no active restriction applies to this login path
      AND authenticator is allowed to be used
      AND remaining authentication requirements are met
```

Passing one condition does not make the other conditions pass automatically. For instance, a correct password does not disable a review hold; a temporary lockout expiring does not make a disabled account active.

### 3.3. Scope May Be Account, Authenticator, or Source

NIST SP 800-63B-4 describes limiting the number of failed authentication attempts bound to a specific authenticator on an account and disabling the authenticator when the applicable limit is reached. Therefore, you should not assume every rate-limiting or attempt-limiting mechanism must disable the entire account and all sign-in methods. [Source: NIST, Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#throttle).

A PIN lock directly on a device holding a passkey is also not necessarily a service-side account lockout state. The user may still have another device or backup authenticator. The backend must understand the state it actually manages rather than guessing the internal state of every authentication device.

## 4. Describing a Lock Decision

### 4.1. Attributes to Express

A lock decision can be represented with the following information:

| Attribute | Purpose |
| --- | --- |
| Restriction identifier | Precisely identifies the restriction being created or removed |
| Account and organization scope | Applies to the right subject, avoiding impact on other accounts |
| Lock reason | Distinguishes failed attempts, compromise indicators, or administrative decisions |
| Impact scope | Which login path, authenticator, operation, or session is blocked |
| Start time | Determines when the restriction takes effect |
| Expiration time, if any | Indicates whether the restriction automatically expires over time |
| Unlock condition | Waiting for expiration, appropriate verification, or specific approval |
| Decision source | Automated policy, authorized staff, or security workflow |
| Version and audit trail | Controls concurrent updates and explains outcomes later |

Conceptual example for a failed-attempt restriction:

```text
lock_id             : L-104
target_account_id   : U-287
reason              : FAILED_PASSWORD_ATTEMPTS
scope               : PASSWORD_LOGIN
started_at          : time decision takes effect
expires_at          : started_at plus policy lock duration
release_policy      : EXPIRE_OR_VERIFIED_UNLOCK
version             : 3
```

Values are illustrative only. Never take `reason`, `scope`, or `release_policy` directly from client input and treat them as authoritative decisions.

### 4.2. Do Not Collapse All Reasons into One Expiration Timestamp

An account may simultaneously hold a failed-attempt lock and a review hold. If both are collapsed into a single `locked=true` and `locked_until` pair, the failed-attempt expiration job may accidentally lift the review hold as well.

The design must preserve each restriction independently or use a structure capable of representing them equivalently. When removing one restriction, the backend must recompute effective permissions from the remaining active restrictions.

An empty timestamp value must also have clear semantics. It may denote a restriction that does not auto-expire rather than indicating "not locked." Different system components must not interpret the same data differently.

## 5. Failed-Attempt Lockout and Denial-of-Service Risk

### 5.1. Three Foundational Parameters

For failed-attempt lockout, define:

- **Lockout threshold:** how many failures trigger the restrictive action.
- **Observation window:** whether failures are counted consecutively or within a specific time interval.
- **Lock duration or condition:** when the authentication path is permitted to operate again.

OWASP highlights these parameters and warns that lockout mechanisms can be abused to cause denial of service to other users. Consequently, the design must balance hindering secret guessing with preserving access for the legitimate account owner. [Source: OWASP, Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout).

There is no universal set of numbers for every service. Values must fit the authenticator type, automated guessing feasibility, account impact, applicable standards, and other protective layers. Illustrative numbers in a design should not be treated as security standards merely because they are easy to remember.

### 5.2. Defining What Counts as One Failure

A password entry error, an OTP verification error, an unresponsive identity provider, and a client connection drop are distinct events. Do not automatically increment the same failed-attempt counter for every technical error.

Specify which account, authenticator, or flow a counter belongs to; which events increment it; which events reset it; and what outcome counts as full authentication. Entering the correct password while a required MFA step has not yet succeeded should not accidentally erase failure records on other steps.

If using asynchronous event processing, the same attempt must not be counted multiple times due to message redelivery. Conversely, deduplication must be system-controlled so an attacker cannot reuse a request ID to mask new guesses.

### 5.3. Account Lockout Does Not Replace Source and System-Wide Limits

Limiting by IP alone easily misses distributed attacks. Locking by account identity alone lets outsiders send repeated wrong attempts to deny login access to victims.

A design can combine limits by source, target account, authenticator, recovery case, and system-wide thresholds. Progressive delays or anti-automation steps can serve as supplementary controls, but must not replace identity verification requirements.

In particular, do not extend a lockout indefinitely simply because an outsider keeps sending requests while the account is locked. Policy must specify whether blocked requests extend the lockout, the maximum extension, and an appropriate path for legitimate users.

### 5.4. Do Not Lock Solely on an Unauthenticated Recovery Request

If entering an email on the "Forgot password" form immediately locks the account, anyone knowing the email can cause disruption. Receiving a recovery case should be separated from decisions that alter the account's security state.

If locking is needed due to incident evidence, that decision must go through a policy-authorized evaluation or reporting mechanism. An unverified claim must not be treated as sufficient evidence to disable all of a victim's permissions.

## 6. State Transitions and Unlocking

### 6.1. Illustrative Flow Per Restriction

```mermaid
stateDiagram-v2
    [*] --> NoApplicableLock
    NoApplicableLock --> TemporaryLock: Temporary lock condition reached
    TemporaryLock --> NoApplicableLock: This restriction expires or is validly lifted
    NoApplicableLock --> ReviewHold: Decision requiring review occurs
    ReviewHold --> NoApplicableLock: Conditions met and removal decision made
```

The diagram represents two types of restrictions conceptually. In a model allowing concurrent restrictions, `TemporaryLock` and `ReviewHold` can coexist on the same account. Removing one restriction does not mean the account has no remaining restrictions.

### 6.2. Different Unlock Paths Have Different Conditions

| Unlock path | What must be checked | What must not happen automatically |
| --- | --- | --- |
| Lockout duration expiration | Correct restriction, server-side expiration met, and no remaining hold conditions for that restriction | Clearing a review hold or another disabled state |
| Verification via alternative authenticator | Authenticator is permitted, still valid, and meets requirements for the unlock action | Lowering required authentication level for subsequent sign-ins |
| Password reset | Does policy allow lifting this type of lock; does the token have the right scope? | Removing MFA or bypassing all security locks |
| Support staff handling | Authority, verification grounds, and necessary approvals | Unlocking based on urgency pleas or self-claimed titles |
| Security review | Root-cause remediation conditions met and decision recorded | Treating waiting long enough as having resolved takeover risk |

Unlocking only restores the ability to attempt or use an access path under policy. It does not prove a new login succeeded and does not automatically issue a full session.

### 6.3. Expiration Must Be Enforced at Decision Points

If the system uses periodic jobs to clean up expired locks, a slow job must not cause a temporary lock to persist longer than its published meaning. Authorization checkpoints can evaluate validity against server time and perform consistent state transitions when needed.

Conversely, a previously scheduled unlock job must not delete a newer restriction created later. It must bind to the exact identifier and version, or equivalent condition, of the restriction being processed.

Client-sent timestamps must not determine whether a lock has expired. Backend components need a consistent view of timestamps and validity, especially when data is cached or replicated.

## 7. Relationship Between Locks, Recovery, and Sessions

### 7.1. A Locked Account Still Needs a Valid Remediation Path

A failed-attempt lock may allow the user to use another authenticator or perform recovery with appropriate evidence. This path must be defined in policy beforehand and have its own abuse limits.

If recovery requires signing in through the very path that is locked with no alternative, the system can create an inescapable loop. However, avoiding loops does not mean lowering evidence requirements or opening an endpoint that unconditionally bypasses locks.

For example, a password reset link might be permitted to clear a password failed-attempt lock after the user completes the approved flow. That same link must not automatically clear a hold awaiting review of takeover indicators.

### 7.2. Locking New Logins Does Not Automatically Terminate Old Sessions

If lock checks exist only at the login endpoint, existing sessions may still call APIs. This may suit a password-guessing lock, but may be insufficient when needing to stop a lost device from continuing access.

The design must decide separately whether to retain, require re-authentication for, or revoke sessions. For independently verified access tokens, define how restrictions are enforced at token-accepting services; changing a lock field in a database does not automatically affect all issued tokens.

Conversely, a valid session is not implicitly authorized to remove locks. If that session itself was stolen, allowing it to clear all restrictions defeats the protective lock.

### 7.3. Completing Recovery Does Not Erase Lifecycle State

Suppose a work account is disabled because membership ended. The user still receives a password reset email. Successfully changing the password must not automatically turn the account active if the administrative decision remains in force.

Similarly, a factor revoked for secret exposure must not become active again simply because failed-attempt counters were reset. Each state must be handled according to its cause and authority.

## 8. Concurrency, Consistency, and Dependency Failures

### 8.1. Counters and State Transitions Must Be Consistent

When multiple instances handle logins simultaneously, reading counters, incrementing, and deciding to lock can conflict. Read-then-write without protection can lose failed attempts or produce conflicting decisions.

Atomic updates, version control, or an equivalent mechanism suited to the datastore are required. Unlocking must also check conditions at update time, not solely rely on previously read data.

### 8.2. Remove the Right Restriction, Then Recompute Effective Permissions

A conceptual sequence can look like this:

```text
1. Identify the restriction and target account.
2. Check authority, expiration, and unlock conditions for that restriction.
3. Remove or terminate that exact restriction with concurrency control.
4. Record the decision trail and required effects consistently.
5. Recompute permissions from lifecycle, remaining active restrictions, and authenticator states.
6. Return a scoped result; do not automatically turn the account into full-access.
```

Data transactions and mechanisms for propagating effects to other services must be chosen to fit the architecture. Ensure success notifications do not precede required changes that the system has not actually executed.

### 8.3. Unknown State Does Not Mean Unlocked

If the restriction store or policy decision service fails, defaulting all accounts to unlocked can open access paths that must remain blocked. Error-handling policies must be defined per operation type and risk level.

At the same time, an outage in the recovery flow should not automatically invalidate all otherwise valid authenticators or sessions. Separate dependency failures, failed-attempt records, and security decisions to preserve access rules while limiting blast radius.

## 9. Example: Temporary Lock Expires While Review Hold Remains Active

Suppose account `U-287` is active and has two independent restrictions:

```text
L-104: failed password attempts; blocks PASSWORD_LOGIN only; has expiration time.
L-205: suspected unauthorized security change; blocks operations per policy;
       requires review, does not auto-expire on failed-attempt counters.
```

| Step | Event | State and correct outcome |
| --- | --- | --- |
| 1 | Failed-attempt lock threshold reached | Create L-104; do not conclude account takeover yet |
| 2 | Additional evidence suffices to require review | Create L-205 with its own scope and basis |
| 3 | User completes password reset via allowed flow | Save new password; lift only restrictions this decision is authorized to handle |
| 4 | L-104 expires and old job runs | End L-104; L-205 still exists |
| 5 | User tries to sign in or perform an operation still blocked by L-205 | Backend continues enforcing L-205 within its scope |
| 6 | Review passes, decision to lift L-205 made, required measures done | End L-205; recompute permissions from remaining conditions |

A common design flaw is executing `locked=false` across the whole account at step 4. A timer created for an old reason then accidentally deletes a newer restriction with higher security impact.

Another flaw is always setting the account to `ACTIVE` and clearing all restrictions at step 3. Changing a password should only produce policy-allowed effects; it cannot substitute for a review decision.

If L-205 requires session revocation, the record must track whether revocation actually took effect. Merely logging a revocation request event is insufficient to confirm an untrusted device stopped accessing the account.

## 10. Responses and Operational Audit Trails

### 10.1. Provide Remediation Guidance Without Over-Disclosure

Before the user proves an appropriate context, responses must avoid letting outsiders distinguish whether an account exists, is locked, or is absent from the system via messages, response codes, or obvious timing differences.

In an authorized viewing context, more helpful information can be provided: which authentication path is restricted, when retries are allowed, which fallback options are permitted, and when support is needed. There is no need to expose all detection signals or details that help adversaries tune attacks.

Messages should accurately reflect scope. "Password sign-in is temporarily restricted" is more accurate than "all devices have been locked" when old sessions remain active by design.

### 10.2. Log Enough to Explain Decisions

Logs should answer which account was affected, which restriction was created or lifted, for what reason, within what scope, under which policy, and by which authorized actor.

Unlock events must tie to the exact restriction, condition check results, and remaining state. Do not log attempted passwords, OTPs, raw recovery tokens, or unnecessary sensitive data.

Operationally, you can track lock rates by reason, number of legitimate users disrupted, time to unlock, support escalation rate, and repeated lock patterns from attack sources. A higher count of locked accounts should not be equated with a safer system.

## 11. Properties to Preserve in the Specification

| Scenario | Behavior to guarantee |
| --- | --- |
| Outsider submits forgot-password request | Does not automatically lock account or invalidate valid authenticators |
| Failed-attempt threshold reached for one scope | Applies exact restriction per policy; does not lose other state data |
| Two attempts processed concurrently | Counters and lock decisions are not overwritten, losing protection |
| Temporary lock expires | Does not keep lock merely because a cleanup job runs slowly; does not lift independent restrictions |
| Support staff unlocks | Has grounds and permission for the exact restriction type; outcome is recorded |
| Password reset succeeds | Lifts only policy-permitted locks; continues preserving MFA requirements and related lifecycle states |
| Existing session on a lost device | Handles sessions by separate decision; does not assume login lock revoked sessions |
| Account is disabled | Recovery or failed-attempt unlock does not automatically reactivate the account |
| State service errors | Does not interpret unreadable state as no restrictions remaining |

A locking model is useful when it clearly answers four questions: what is being blocked, why it must be blocked, who or what conditions may lift it, and what restrictions remain afterward. In account recovery, this clarity prevents both granting access too early and trapping legitimate users in a lock loop with no path forward.
