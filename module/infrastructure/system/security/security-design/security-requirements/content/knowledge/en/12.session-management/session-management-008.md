# Concurrent session policy

## 1. What problem does a concurrent session policy solve?

**A concurrent session policy** is the set of rules specifying how many simultaneous access sessions a principal may maintain, which sessions count toward the limit, and what the system does when a request exceeds that limit. The policy must also govern how sessions are terminated, when access actually loses validity, and how competing operations are handled in distributed systems.

For example, a user might log into a service portal from a work browser, a home browser, and a mobile app. For regular accounts, three sessions may be a legitimate need. For privileged operations accounts, an organization may select a single administrative session at a time. No single number fits every account type and every system.

In security requirements specifications, “allow only one device to log in” is usually too vague. Answer:

- How do a session, a device, a browser, and a token differ?
- Is the limit enforced per account, tenant, application, or application group?
- When full, does the system reject the new session, replace an old session, or let the user choose?
- After a session is revoked, how long can existing tokens or open connections still be used?
- Can two nodes accepting new logins simultaneously cause the limit to be exceeded?

The goal is turning product and risk choices into measurable, testable, and operationally explainable behavior.

### 1.1. Session limits do not prove an account has not been compromised

Limiting session counts can reduce independent access points, help users manage logins, and clarify revocation workflows. However, it does not replace strong authentication, authorization, anomaly detection, or credential protection.

If an attacker copies the cookie of a valid session, two parties can share **one** logical session. The counter stays at one. Under a “new login evicts old session” policy, someone holding compromised credentials could also repeatedly log in to disrupt the legitimate user.

Therefore, state the objective accurately: controlling session counts per an agreed definition, rather than claiming the limit prevents all account sharing or session hijacking.

## 2. Define the counting unit before picking a limit

### 2.1. Logical sessions, tokens, tabs, and devices

| Object | Is it necessarily a separate session? | What to clarify |
| --- | --- | --- |
| Two tabs sharing a cookie jar | Typically the same web session | Opening tabs should not consume extra slots while using the same session |
| Two independent browser profiles | Can create two sessions | Depends on each profile completing a separate session issuance |
| Multiple access tokens issued from the same session | Not necessarily | Do not count each refresh as a new session if they belong to the same grant/logical session |
| One refresh-token family | May represent one application session | Define linkage among family, session record, and revocation rights |
| One phone | Can hold multiple sessions or accounts | Physical device does not automatically equal one session record |
| One session at Identity Provider | Can create multiple application sessions | Limits at the IdP do not automatically mean per-application limits |
| One cookie copied to another client | Can still be the same logical session | Do not use session count to infer how many actual clients hold the cookie |

An easily enforceable and verifiable policy usually picks a **server-managed logical session** as its unit. The session carries a stable administrative ID across its lifecycle, whereas cookies or access tokens may rotate many times.

Example:

```text
Logical session L1 of browser profile A
    -> pre-rotation session cookie
    -> post-rotation session cookie
    -> same single slot per policy

Logical session L2 of mobile app
    -> refresh-token family F2
    -> access tokens T1, T2, T3 issued sequentially
    -> same single slot if defined by contract
```

The administrative session ID need not be the bearer token clients use for access. If the ID displayed on an “Active sessions” page is also a credential usable for login, the session management page introduces another credential exposure path.

### 2.2. Do not use device fingerprints as the sole counting source

IP, User-Agent, device name, and browser fingerprints can support display or risk assessment, but are not conclusive proof of a physical device. Multiple users can share an IP; one user can change IPs; clients can self-declare several attributes.

If a product genuinely requires limiting registered devices, it needs a dedicated device enrollment, attestation, and revocation model. Do not rename a session counter “device limit” and treat that requirement as met.

### 2.3. Lock down the policy scope key

The limit key must identify the principal via a stable source, avoiding mutable display names or emails. If multiple identity sources exist, avoid confusing two different subjects sharing the same ID string.

A conceptual representation:

```text
policyKey = (identityIssuer, subjectId, applicationGroup, sessionClass)
```

If policy counts separately per tenant, add tenant according to defined semantics. Clarify whether switching tenants changes context within the same session or creates a new session. Do not accidentally create a separate limit per tenant when business requirements intend an account-wide limit.

Similarly, if web and mobile share one limit, they must use the same counting scope. If each channel has its own quota, state that explicitly so users and testers do not interpret “max three sessions” as their combined total.

## 3. Choose behavior when the limit is reached

### 3.1. Three common options

| Option | Behavior when full | Benefit | Risk or trade-off |
| --- | --- | --- | --- |
| Reject new session | Keep existing sessions; issue no new session | Avoids automatically disrupting active users | Users may get stuck without a safe way to close old sessions |
| Replace an old session | Pick a session per rules, revoke it, then issue new session | Convenient when switching machines | Credential holders can kick out the real user; requires real revocation enforcement |
| Let user choose | After appropriate verification, prompt user to select a session to end | Clearer decision and fewer surprises | Needs a limited-privilege flow to manage sessions before receiving a full new app session |

Behavior must not depend arbitrarily on which node processes the request or which library is called. Specifications must pick explicit behavior per account class and state exception conditions.

For an old-session replacement policy, define “old”:

- Earliest created per system-managed ordering.
- Most distant valid recent activity.
- User-designated session.

If using most recent activity, define which activities count and update latency. A background heartbeat does not necessarily show the user is present. Clients must not send arbitrary timestamps to keep their session looking newest.

Selection ordering also needs tie-breaking, such as creation sequence assigned by the session store or a secondary ID for stable sorting. Do not rely purely on client clocks or assume all nodes have identical clocks.

### 3.2. Do not let an unauthenticated request evict someone else

Incomplete password or MFA checks should not automatically revoke valid sessions merely because someone entered the right username. Doing so lets external parties cause denial of service by submitting login attempts.

The point permitted to replace sessions must be specified after verification commensurate with account and risk. For MFA-required accounts, verifying only a password is insufficient to grant the caller authority to claim an admin session slot.

If letting users select sessions after full authentication but before obtaining a new slot, create a **scoped authentication transaction**, not an application session with full privileges. That transaction may only list or terminate permitted sessions for the defined purpose, with expiration and anti-abuse constraints.

### 3.3. Policy examples by risk level

| Session group | Illustrative limit | When limit reached | Scope |
| --- | --- | --- | --- |
| Regular user | Three active logical sessions | Reject new session; offer choice to end a session after full verification | Combined web and mobile within an application group |
| Privileged admin | One administrative session | Require strong authentication and process-compliant replacement decision | Explicitly named administrative scope |
| Emergency support access | Time-bound exception workflow | No automatic bypass from ordinary login requests | Account, scope, and approver locked down |

The numbers above are design examples, not mandatory standard values. Consider usability needs, recoverability, blast radius, and system enforcement capabilities.

## 4. Define what makes a session “active”

### 4.1. States and counted conditions

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> AUTH_PENDING
    AUTH_PENDING --> ACTIVE: Sufficient auth and slot acquired
    AUTH_PENDING --> ABORTED: Expired or auth failed
    ACTIVE --> REVOKED: Logout or revoked
    ACTIVE --> EXPIRED: Expired per policy
    REVOKED --> [*]
    EXPIRED --> [*]
    ABORTED --> [*]
```

Policy must define which states occupy slots. For example:

> A session counts when its state is `ACTIVE`, it has not hit absolute expiry, has not hit idle timeout, and has no effective revocation decision under the contract. Incomplete authentication transactions do not occupy access slots, yet are subject to separate anti-abuse limits.

This is one option, not the only model. If using a reservation to hold a slot while completing a transaction, specify whether reservations count toward capacity, their lifetime, and how they are released. Reservations must not persist indefinitely when clients abandon flows.

### 4.2. Logical expiry does not depend on record-cleanup timing

A record may remain in the database after a session expires because a cleanup job has not run yet. Cleanup delay must not deprive users of slots unnecessarily. Quota calculations must rely on effective state and deadlines, not merely `COUNT(*)` over all existing rows.

Conversely, deleting a record from the list does not prove client-held tokens lost validity. Access rights and quota state must connect to the actual authentication enforcement at resources.

For idle timeout, align qualifying activities, authoritative time source, and update mechanics. A rejected request or refresh arriving after revocation must not revive a session. Every session-extending update must verify valid state/version.

### 4.3. Rotation must not accidentally increase quota

Rotating session IDs against fixation, rotating tokens periodically, or re-authenticating within the same session must not create a new slot unnecessarily. The system must link consecutive credentials to the same logical session per contract.

If elevating a regular session into an administrative session, decide explicitly whether it changes the session’s class or creates a separate administrative session. Either way, the operation must check the target class’s limit and avoid creating a quota bypass via repeated class switching.

## 5. Counting accurately while revoking poorly still fails the goal

### 5.1. Distinguish registry quota from still-accessible sessions

Two quantities are easily confused:

```text
R = number of sessions recorded by the registry as ACTIVE per policy
E = number of sessions actually still accepted for access at enforcement points
```

If the registry marks session A revoked and issues session D, `R` may still respect a limit of three. Yet if A’s tokens remain accepted by APIs for ten minutes, four sessions can effectively access concurrently during that window.

Therefore, specifications must clarify whether the limit is:

- A hard limit on actual sessions still accepted at authorization decision points; or
- An allocation limit in the registry, paired with a disclosed overlap window from unpropagated revocations.

If a hard limit is required, an overrun cannot be explained away with “the record was deleted”. Sufficiently strong revocation checks are needed, or replacement slots may open only after the old session loses access across committed scope. If the architecture tolerates overlap, disclose the duration and accepted risk explicitly; do not call it a hard limit.

### 5.2. Cookies, access tokens, refresh tokens, and long connections

| Component | What to check when revoking a session |
| --- | --- |
| Cookie pointing to server-side session | Can nodes still find/restore the old session’s auth state? |
| Offline-verified access token | Will the token remain accepted until expiry, and is an early-blocking mechanism present? |
| Refresh token | Can the revoked session still request new access tokens? |
| Authorization decision cache | How long can the cache continue permitting the old session? |
| WebSocket or stream | Is the connection checked only on open or re-checked/closed upon revocation? |
| Tasks accepted prior to revocation | Continue, abort, or re-check at which point per business requirements? |

Blocking new refresh tokens while letting old access tokens run until expiry can be a valid choice, provided it matches specified revocation latency limits. Client-side token deletion does not replace enforcement-side revocation, because compromised clients may not comply.

Data already downloaded by clients cannot be recalled merely by ending a session. For already-started tasks, avoid using “immediately” without defining authorization decision points and in-flight work handling.

### 5.3. One session vs. all sessions are different scopes

Requirements must distinguish:

- Logging out the current session.
- Revoking a specific session from the session management page.
- Revoking all sessions of the account.
- Revoking a session class, such as all administrative sessions.
- Ending a session in one application or coordinating multi-app/IdP logout.

Incrementing an account-wide version/epoch can assist bulk revocation if enforcement points check it properly. However, using that mechanism for “close one session” would cut off all other devices unintentionally. Conversely, revoking one session record does not automatically end sessions in other apps or at the IdP.

## 6. Enforcing quotas in multi-node systems

### 6.1. Avoid non-atomic “count then insert” patterns

Suppose the limit is three and two sessions exist. Two nodes concurrently handle two valid logins:

```text
Node A reads: 2 sessions active -> one slot left.
Node B reads: 2 sessions active -> one slot left.
Node A inserts session C.
Node B inserts session D.
Result: 4 sessions granted despite limit of 3.
```

Putting `if count < limit` in code is insufficient if counting and slot allocation lack concurrency control under the same policy key.

The desired contract can be described as follows. This is requirement pseudocode, not an out-of-the-box product API or transaction:

```text
activateSession(policyKey, authenticationTransaction):
    require authenticationTransaction reached required auth level
    require transaction belongs to right principal and is uncancelled

    atomically for policyKey:
        read active policy version
        identify sessions/reservations still holding slots per authoritative time
        return existing outcome if this is a valid retry of the same transaction

        if no slots left:
            execute defined over-limit behavior
            do not allocate out-of-policy session
        else:
            allocate exactly one logical session and record slot
            store result bound to transaction using suitable protection

    return result without exposing credentials to unauthorized parties
```

“Atomically” here refers to observable properties of the quota decision. Implementations may use transactions, conditional operations, versioning, or suitable coordination. In-memory per-process locks do not enforce shared limits across multiple nodes.

### 6.2. Session replacement must coordinate slot allocation and revocation

If policy replaces an old session, manage both actions:

1. Select the session to replace per rules and policy version.
2. Terminate usability of the old session per revocation contract.
3. Issue or activate the new session within committed limits.

Updating the registry atomically alone is insufficient for a hard limit if resources still accept old cached tokens. Designs must connect registry decisions to enforcement points, or hold the new session pending for the required duration. Do not resolve this by silently allowing both to work while reporting a hard limit is enforced.

### 6.3. Retries, crashes, and slot release

Network timeouts can cause clients to retry even after the server granted a session. If every retry claims a new slot, a user can hit their own limit from a single login attempt.

Idempotency requirements must bind to the authentication transaction and appropriate principal, with expiration and protection against unauthorized reuse. Never let an arbitrary idempotency key fetch credentials of a session issued to someone else.

Similarly, repeated logouts or multiple nodes processing one revocation event must not decrement counters multiple times. Use conditional state transitions or an authoritative state source instead of simply running `counter--` per request.

If a server crashes after claiming a slot but before returning the cookie/token, establish a policy to recover the outcome or clean up the unused session. Do not re-allocate indefinitely per retry, nor keep reservations without expiration. Automatic expiry must prevent terminated sessions/reservations from being updated back to active by late requests.

### 6.4. When the quota check source fails

Choose behavior in advance when session count or revocation status cannot be determined:

- Block new session creation or allow temporarily?
- How long may existing sessions continue based on cached state?
- Do privileged session classes carry stricter requirements?
- Upon recovery, in what order are over-limit sessions handled?

For example, a system might block new administrative sessions when quota cannot be verified, while having a separate policy for regular user sessions. If temporary overruns are allowed, document that as an availability exception with explicit scope and bounds. One cannot allow uncoordinated issuance while claiming a strict system-wide hard limit always holds.

## 7. Session management for users and administrators

### 7.1. Session listings must not become a session-access API

The UI may display client type, creation time, recent activity, and source info at appropriate granularity. Client-declared device names must be treated as untrusted data, not identity evidence.

Every operation to view or terminate a session must check the principal’s permission to manage that session. Knowing an administrative session ID or modifying a URL parameter must not allow terminating another person’s session. Support administrator privileges must be granted separately and audited, not inferred from accessing an admin screen.

Do not return raw cookies, access tokens, or refresh tokens in session listing APIs. For revocation calls, use an administrative reference that grants no session access and still checks ownership server-side.

### 7.2. Over-limit notifications and session replacement

Notifications should help users understand decisions: limit reached, verification required to manage sessions, or a session ended due to policy. Do not disclose session lists or account details to someone who has only entered a username.

If a new login terminates an old session, policy should specify which notification is sent, via which channel, and what follow-up actions it supports. Notifications must not contain session credentials and do not replace actual revocation enforcement.

Recovery flows must avoid deadlocks: if all old devices are lost, users need an appropriate verification method to end inaccessible sessions. Do not use a weak recovery path that undermines primary login controls.

### 7.3. Policy changes while sessions remain active

When lowering the limit from five to three, decide how to handle the two excess sessions. Options include revoking per fixed ordering or letting existing sessions continue while blocking new allocations until back under limit.

If keeping old sessions, that is a time/scope-bounded transition rule, not proof the new limit is fully enforced. Record policy version, effective time, and how decisions apply to previously issued sessions.

## 8. Example verifiable requirements specification

Suppose the service portal defines one logical session per independent access grant, sharing quota across web and mobile. Illustrative limit is three sessions for regular users; when full, reject new sessions until the user ends one via a verified flow.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| CS-01 | Quota applies per defined issuer, subject, and application group; web/mobile share the same scope | Logins across channels for the same principal consume one quota; two distinct subjects are never merged |
| CS-02 | Each active logical session occupies one slot; shared-session tabs, rotations, and refreshes do not increase slot count | Opening tabs, rotating IDs, and issuing subsequent tokens do not increment logical session count |
| CS-03 | When three sessions are full, a new login transaction must not receive a privileged app session | Three existing sessions continue working; fourth issuance is rejected per contract |
| CS-04 | Slot allocation decisions stay consistent when multiple nodes process concurrent logins | With two active sessions and two competing requests, only one new session activates |
| CS-05 | A valid retry of the same transaction does not create an extra logical session | Simulate timeout after session issuance; retry does not consume a second slot |
| CS-06 | Expired or revoked sessions must not revive from late refreshes/heartbeats | After state transition, renewal requests fail; counter does not increment again from stale updates |
| CS-07 | Revoking a session blocks new token issuance and blocks access with old tokens within the committed time limit | Use old credentials across enforcement points in scope, measured from authoritative revocation timestamp |
| CS-08 | Slot release and replacement issuance must align with hard-limit commitments or disclosed overlap windows | Reconcile registry against actual access, not just counting `ACTIVE` records |
| CS-09 | Only authorized principals may view/end sessions; session listings return no bearer credentials | Cross-account access attempts fail; responses contain no login-usable cookies/tokens |
| CS-10 | Repeated logouts or revocations must not release more than one slot | Send concurrent revocations for the same session; state and quota stay accurate |
| CS-11 | When quota cannot be verified, the system applies the agreed failure behavior per session class | Simulate state-store outage; no out-of-policy session-issuance path opens automatically |
| CS-12 | Every grant, denial, replacement, and revocation decision traces its reason and policy version | Audit logs contain correlation ID, appropriate actor/scope, outcome, and reason code, with no raw tokens |

CS-07 needs a project-specific timeframe. For example, “at most ten seconds from when the revocation command is successfully persisted by the authoritative source” is a measurable target, but only viable if all token/cache verification mechanisms can satisfy it. If access tokens remain accepted for five minutes, one cannot report meeting a ten-second target merely because refreshes were blocked.

For true hard limits, CS-08 must also be verified: do not open a replacement slot while the old session retains privileges causing total active sessions to exceed the limit. Revocation latency targets and non-exceeding quota targets are related yet distinct requirements.

## 9. Core acceptance scenarios

### 9.1. Reaching limit and rejecting new session

```gherkin
Feature: Limit of three logical sessions for regular accounts

  Scenario: Fourth login is not granted access
    Given the test account has three valid ACTIVE logical sessions
    And the three sessions belong to the same policy key
    When an independent client completes authentication and requests a new session
    Then no privileged application session is granted to the new client
    And the three existing sessions are not revoked outside policy
    And audit records SESSION_LIMIT_REACHED with policy version
```

Test requests to protected resources from the new client, not just UI alerts. A response reporting “limit reached” that simultaneously returns a privileged token is still a failure.

### 9.2. Concurrent logins on the final slot

```text
Setup: limit 3, 2 sessions currently active.
Clients C and D use independent cookie jars/authentication transactions.
Have C and D concurrently request session activation via different nodes.
Expected under reject-new-session policy:
    exactly one transaction receives the remaining slot;
    the other transaction has no access privileges of a new session;
    total effective sessions do not exceed commitment;
    audit is sufficient to reconcile both competing decisions.
```

Tests must create contention right at slot allocation, not just send two sequential requests or log in twice on one shared-session client. Evidence must include authoritative store state and actual access behavior, because record counts alone do not show which tokens remain accepted.

### 9.3. Revocation and slot release

Test using tokens/cookies issued **before** revocation. After revocation time, test resource access, refresh, long-lived connections if in scope, and logging in to claim the replacement slot. Confirm the session is not restored by caches or late extension requests.

If measurements have time limits, specify T0, clock source, nodes/enforcement points, and cache conditions. Achieving an average or p99 sample does not prove a requirement stated as “at most in all in-scope cases”. Requirements and evidence types must share the same semantics.

### 9.4. Valuable boundary cases

- Two logout requests revoking one session concurrently with a new login.
- Expired session whose record has not yet been cleaned up.
- Rotating session ID against fixation when the account is already at full quota.
- Refreshing tokens within the same session does not occupy extra slots.
- Server crashes after reserving a slot but before returning the result.
- Retrying a login transaction via another node.
- Transitioning from a regular session to an administrative session with a separate quota.
- Reducing the limit while active session count exceeds the new limit.
- Quota-check store or revocation-sync channel outage.
- One account attempting to view or terminate another account’s session.

These scenarios are criteria for the designed system, not test results already run while authoring the document.

## 10. Audit and operational metrics

Audits need to help explain why a session was admitted, rejected, or ended. A decision event might include:

```json
{
  "eventType": "session.admission_decision",
  "principalRef": "subject-28",
  "applicationGroup": "customer-portal",
  "sessionClass": "regular",
  "policyVersion": "concurrency-v4",
  "limit": 3,
  "countAtDecision": 3,
  "decision": "DENY",
  "reason": "SESSION_LIMIT_REACHED",
  "correlationId": "login-flow-6c21"
}
```

If replacing a session, add administrative reference to the replaced session, actor, and reason per log access permissions. Never log raw cookies, access tokens, or refresh tokens. IP data, device characteristics, and session history also require appropriate retention scopes and access permissions.

Useful metrics include limit-hit counts, admission-denial rates, expired reservations, actual revocation latency, and discrepancies between registry counts and observed access. Session counts on a dashboard are insufficient to confirm revocation mechanisms meet requirements.

Alerts must have owners and handling procedures. For instance, a spike in session replacements might reflect users switching devices, leaked credentials, or retry bugs creating duplicate sessions; correlate before concluding.

## 11. Common specification mistakes

**“One account, one device.”** The requirement defines neither device nor how to prove it. If implementation only counts session records, state accurately that it is a logical session limit.

**“Count access tokens to know session count.”** One session can have multiple consecutive tokens or tokens for multiple resources. Define the mapping from tokens to quota-bearing sessions/grants.

**“Evict old session by deleting cookie.”** Changing only one client does not stop another client from continuing to use a copied token. Revocation must take effect where access is decided.

**“Registry has three records so there cannot be four sessions.”** Tokens of revoked records may still be accepted. Check allocation quota and actual access validity separately, then link them per commitment.

**“Count-then-insert already has an `if` check.”** Without concurrency control, two nodes can both claim the final slot.

**“A retry is a new login.”** Lacking idempotency can make one user action spawn multiple sessions, exhausting quota or continuously evicting legitimate sessions.

**“Every reservation request is trustworthy.”** Pre-authentication reservations can be abused to exhaust capacity. They need lifetimes, anti-abuse limits, and proper grant points.

**“The system always keeps the limit even when allowing offline session issuance.”** Without suitable coordination, shared limits cannot be guaranteed. Availability exceptions must be explicitly described and accepted.

## 12. Self-check questions

1. In the system being designed, is one slot a logical session, registered device, or grant? Do rotation and refresh change slot count?
2. Do web, mobile, tenants, and applications share or separate quotas? Does the principal key avoid collisions across identity sources?
3. When the limit is reached, who is authorized to terminate old sessions and what verification level must precede it?
4. Can old tokens still access resources after the registry marks revocation? How does that affect hard-limit commitments?
5. How are two nodes concurrently issuing the final slot coordinated? Do retries and repeated logouts corrupt the quota?
6. When caches or session stores fail, what behavior does the system choose for new and existing sessions?
7. How can a user who lost all old devices recover session-management access without creating an authentication bypass?

A verifiable concurrent session policy must connect **counting unit, enforcement scope, slot allocation decisions, actual revocation, and behavior under contention or failure**. Simply putting a limit number in configuration is insufficient to prove those behaviors.
