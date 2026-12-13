# Administrative session limits

## 1. Administrative sessions should not retain privileges indefinitely

An administrator logs in at the start of a shift, opens multiple tabs, and leaves the browser running all day. One tab auto-refreshes data every minute; another tab keeps a transaction approval screen open. If the system only checks whether a login cookie exists, privileges can persist far longer than actually needed. An unattended computer, a stolen cookie, or an account whose permissions were just revoked can all become sources of dangerous business commands.

**Administrative session limits** are server-enforced restrictions on the duration, privilege level, and count of administrative sessions. They determine when a session may still submit administrative actions, when re-authentication is required, and when it must be invalidated.

In business logic protection, session limits narrow the window during which permissions can be abused. However, a still-valid session must still obey object-level permissions, state machines, approvals, quotas, and idempotency. "Just authenticated with MFA" must not be treated as proof that every administrative command is valid.

After this lesson, you can:

- Distinguish idle timeout, absolute timeout, elevation timeout, and authentication freshness.
- Design session revocation, concurrent session limits, and permission-change handling.
- Place validity checkpoints where business commands are accepted, including under concurrency.
- Separate user session lifecycles from already-accepted background task lifecycles.
- Test session-extension bypasses, stale session reuse, and resending sensitive requests.

The numbers in this lesson are illustrative policies for a multi-tenant system. They are not universal timeout recommendations for every application.

## 2. Distinguishing types of deadlines

### 2.1. Four clocks serving different purposes

| Limit | Measured from | Termination condition | Illustrative example |
| --- | --- | --- | --- |
| Idle timeout | Most recent policy-accepted interaction | No qualifying interaction within allowed interval | Expires after 10 minutes of inactivity |
| Absolute timeout | Administrative session creation time | Maximum lifetime reached despite activity | Maximum session lifetime of 8 hours |
| Elevation timeout | Time temporary privilege level was granted | Elevation window closes | Elevated for 5 minutes |
| Authentication freshness | Time authentication met required level | Authentication proof is too old for the specific action | Sensitive operation requires authentication within last 2 minutes |

**Idle timeout** reduces risk from unattended sessions. **Absolute timeout** sets a hard ceiling on lifetime, even with continuous interaction. **Elevation timeout** bounds the window for using higher privileges. **Authentication freshness** checks how recently authentication occurred for a specific operation.

Do not conflate these limits with access token lifetime, tab open time, approval expiration, or grant expiration. A newly re-issued access token does not prove the user just performed step-up authentication. An unexpired approval also does not extend the executor's session expiration.

### 2.2. Validity is a logical conjunction

For an action requiring elevation and fresh authentication, at check time all of the following must hold simultaneously:

```text
now < idle_expires_at
now < absolute_expires_at
now < elevation_expires_at
now < action_authentication_fresh_until
session has not been revoked
actor and relevant grants remain valid
elevation scope covers the exact action and object
```

If grants or approvals have separate expirations, they must also be valid. Not every action requires elevation or approval; the server determines requirements from the action's policy, never letting the client opt out.

The convention in this example is to reject at the exact expiration instant: `now >= expires_at` means expired. An explicit convention prevents services from interpreting time boundaries differently.

### 2.3. Timeline illustration

Suppose a session starts at 08:00, expires absolutely at 16:00, and has a 10-minute idle timeout. An administrator performs step-up authentication at 09:00 and receives elevation until 09:05; policy modification requires authentication proof no older than 2 minutes.

| Time | Scenario | Outcome under example policy |
| --- | --- | --- |
| 09:01 | Modify policy within scope, with sufficient approval | May proceed to business checks |
| 09:03 | Has not re-authenticated step-up | Reject action requiring authentication within last 2 minutes |
| 09:06 | Base session still has interaction | May read data within base permissions; temporary privileges expired |
| 11:10 | No qualifying interaction since 11:00 | Administrative session has idle timed out |
| 16:00 | Another session under same policy active continuously from 08:00 | Still hits absolute expiration |

If the session idle timed out at 11:10, do not wait until 16:00 to invalidate it. Each limit must independently block actions when its condition is no longer met.

## 3. Defining what counts as activity

### 3.1. Polling and heartbeats must not keep privileges alive forever

An admin UI might automatically send heartbeats, refresh lists, receive WebSocket messages, or renew access tokens. If every request updates `last_activity_at`, an unattended browser keeps the session alive indefinitely against idle timeout.

Policy should distinguish:

- Interactions the system chooses to count for updating activity time, such as a user-initiated lookup or valid command submission.
- Background traffic such as heartbeats, prefetching data, notification sync, or token refresh.
- Rejected or unauthenticated requests, which must never revive or extend a session.

The client may declare an interaction source to assist the UI, but that is not certain proof a human is sitting at the machine. Someone holding a stolen token can craft requests resembling real operations. Thus, idle timeout does not replace absolute timeout, re-authentication, or risk detection.

Do not use mouse movement or a `userActive=true` flag as the sole basis for granting more privileged time. If a "continue session" button exists, the server must still verify the session has not expired and whether policy requires re-authentication.

### 3.2. Do not update activity before checking expiration

A common bug is receiving a request, immediately writing `last_activity_at = now`, and only then computing idle timeout. The first request after hours of inactivity could revive the session itself.

The proper order in the example is:

1. Load session state from the authoritative source.
2. Read the current server time using the chosen time mechanism.
3. Check deadlines and revocation state against the prior values.
4. Check interaction eligibility, permissions, and the corresponding action.
5. Update activity only if the request qualifies and the session remains valid.

When multiple requests run concurrently, activity time must not move backward because an older request writes after a newer one. Monotonic updates, version conditions, or appropriate locking can be used. Updating idle time must also preserve the session's absolute ceiling.

## 4. Session and temporary privilege model

### 4.1. Server-side data

An illustrative model separating administrative sessions and elevation events:

```text
AdministrativeSession
  session_id
  session_secret_hash
  actor_id
  state
  created_at
  last_qualifying_activity_at
  absolute_expires_at
  actor_security_epoch_at_issue
  revoked_at
  version

AdministrativeElevation
  elevation_id
  session_id
  actor_id
  permission_scope
  tenant_and_object_scope
  verified_at
  expires_at
  consumed_at, if single-use
  revoked_at
  version
```

`session_secret_hash` represents storing a verification value for an opaque session secret on the server. Session secrets must be generated from a cryptographically strong, unpredictable random source—never derived from actor ID, timestamp, or sequential numbers. If an implementation uses signed tokens, verification and revocation mechanics differ, but must still uphold lifetime and validity invariants.

`actor_security_epoch_at_issue` is the actor's security version at session issuance. For instance, to log out all sessions, the system increments the actor's current epoch. Sessions carrying an old epoch are rejected on comparison. Epoch does not replace checking current permissions and scope; a permission change only takes effect as required if checking mechanisms and caches reflect it too.

Elevation binds to a specific actor, session, and scope. One elevation to read tenant A diagnostics does not implicitly allow changing tenant B payout info. If policy requires authentication bound to a sensitive command, also bind command ID or the fingerprint of normalized content.

### 4.2. Separating session state and elevation state

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> IDLE_EXPIRED: Exceeded idle timeout
    ACTIVE --> ABSOLUTE_EXPIRED: Reached maximum lifetime
    ACTIVE --> REVOKED: Revocation or security event
    ACTIVE --> LOGGED_OUT: User logged out
    IDLE_EXPIRED --> [*]
    ABSOLUTE_EXPIRED --> [*]
    REVOKED --> [*]
    LOGGED_OUT --> [*]
```

Elevation has its own lifecycle: absent, active, expired, consumed, or revoked. An expired elevation may merely drop the session back to base permissions; if the session expires or is revoked, no child elevation can be used anymore.

Never transition an expired session back to `ACTIVE` solely via refresh or heartbeat. Re-authenticating to open a new session is an explicit session-issuance event, with a new identifier and timestamps per policy; never accidentally revive an old session.

## 5. Refresh tokens and step-up authentication must not erase limits

### 5.1. A new token does not mean a new session

An access token may expire before the administrative session and be re-issued via a refresh token. When re-issuing, the server must verify the root session is still valid, unrevoked, and has not exceeded absolute timeout. The new token's lifetime must not allow performing actions past the root session's limit.

For example, the session expires absolutely at 16:00. A token refreshed at 15:59 must not implicitly allow operations until 16:14 merely because access token configuration specifies a 15-minute lifetime. Token lifetimes can be capped and sessions still cross-checked at use time, depending on the chosen architecture.

Refresh token rotation helps control token reuse per deployment model, but does not reset `created_at`, refresh MFA proof, or override grant expirations. The entire refresh token family must be handled consistently upon session revocation; merely deleting the access token from the browser does not stop a still-valid refresh token from granting access.

For self-contained signed tokens, verifying signature and expiration only proves the token satisfies checked claims. If revocation before token expiry is required, add state comparison, epochs, revocation lists, or an equivalent mechanism. If the system accepts a bounded revocation delay, state that delay explicitly; do not describe it as immediate revocation.

### 5.2. Step-up authentication must bind to the exact session and action

Step-up authentication proof should identify the actor, session, verification time, achieved authentication level, and usable scope. The server verifies proof from a trusted source; an `mfaPassed=true` field in JSON holds no authorization value.

Distinguish the following decisions:

- Re-authenticating to continue an existing valid session per policy.
- Granting short-lived elevation for a group of actions.
- Confirming a specific command with locked parameters.
- Creating a new administrative session after the old session expired.

Do not let an elevation-granting endpoint accidentally extend absolute lifetime. Also do not reuse one old re-authentication proof to keep minting new elevations. For single-use proofs, consumption must be atomic so two requests cannot both succeed.

If a confirmed command has its amount, tenant, object, or target set modified, re-evaluate confirmation and approval constraints. Authenticating the right person does not mean that person confirmed every payload variant.

## 6. Session revocation and permission changes

### 6.1. Events requiring explicit policy

| Event | Illustrative handling | What to avoid |
| --- | --- | --- |
| User logs out | Invalidate session and related refresh capability on server | Only deleting client-side cookies |
| Admin account suspended | Block sessions and elevations by actor | Waiting until next login to check |
| Suspected credential compromise | Revoke sessions in incident scope, require re-authentication | Letting old sessions continue elevating |
| MFA change or account recovery | Apply defined revocation and verification workflow | Trusting an existing session is enough to skip checks |
| Grant revoked or tenant scope changed | Check current permissions or invalidate related sessions per policy | Continuing to use old role snapshots indefinitely |
| Shift ends or temporary grant expires | Block new actions using that permission | Extending grants via session activity |
| Suspicious session detected | Terminate or require re-authentication based on risk level | Automatically granting more time for suspicious session to continue |

Not every profile change requires logging out everywhere; what matters is that policy specifies which events affect sessions, grants, elevations, and pending tasks. Authorization data changes must be reflected at check time, not masked by overly stale caches.

### 6.2. When multiple services verify sessions

One service checking the database while another only trusts stale tokens creates a revocation bypass. Define the authoritative state source, consistency requirements, and invalidation propagation.

Cache record TTL or data cleanup schedules must not serve as the sole expiration mechanism. An expired record might not be deleted yet; the server must check the timestamp inside the record. Conversely, a missing session record must not be interpreted as having default privileges.

For state-mutating administrative actions, if session state cannot be verified as required by policy, do not accept sensitive commands on the assumption the session is probably still valid. Responses when the session service is temporarily unavailable should distinguish infrastructure errors from rejected credentials, without either leading to unauthorized data writes.

## 7. Transaction boundaries and revocation races

### 7.1. Middleware checks alone are insufficient for all guarantees

Consider this event sequence:

```text
T1: Request A passes the session check in middleware.
T2: Security staff revokes A's session; change commits.
T3: A begins a transaction to approve a policy change.
T4: A successfully writes the approval without re-checking the session.
```

If policy says "revocation blocks all unaccepted commands," the outcome at T4 violates policy. Place an authoritative check at the command-acceptance point and protect it against concurrent changes.

One viable convention is serializing revocation and command acceptance over the relevant security state:

- Revocation takes effect before acceptance point: command is rejected.
- Command was accepted before revocation: handled under policy for pending commands.
- New command after revocation: rejected, even if holding an access token unexpired by token timestamp.

Define a concrete acceptance point, such as a locked check before writing the command in a transaction. Do not promise transactions will abort at the exact microsecond of expiration if the actual design only checks at one point. Keeping transactions short and re-checking at protected boundaries limits the gap between decision and effect.

### 7.2. Illustrative command acceptance algorithm

```text
resolve actor and session from verified credentials
validate command schema

begin local transaction
  synchronize actor security state
  synchronize session and required elevation
  read authoritative current time after relevant waits
  reject revoked, idle-expired or absolute-expired session
  reject missing or stale elevation and authentication proof
  verify current permission, tenant and object scope
  claim idempotency and check immutable command content
  verify approval, business state and impact limits
  accept exactly one command or perform the local transition
  consume one-use evidence when required
  update qualifying activity without extending absolute expiry
  persist command result, audit event and outbox event
commit
```

Steps must be adapted to actual locking mechanisms and data stores. A simple example can lock actor security state first, then session, elevation, command, and target object in a consistent order. Revocation, session issuance, and epoch updates must follow matching synchronization rules. Locking only the session in one flow is insufficient if global revocation only flips an epoch elsewhere without coordination.

Coarse actor-level locking can reduce throughput. Systems can substitute versioning, conditional updates, or authorization services with suitable guarantees. What must be proven is that acceptance decisions do not rely on state invalidated prior to the stated effective boundary.

Do not hold transactions open while waiting for MFA input, approvers, or payment responses. Those steps occur before or after short transactions; upon returning to command acceptance, re-verify current conditions.

### 7.3. Illustrative deadline check in Java

```java
// Illustrative snippet: inputs must come from a trusted source.
static boolean beforeAllDeadlines(
        Instant now,
        Instant lastQualifyingActivityAt,
        Duration idleTimeout,
        Instant absoluteExpiresAt,
        Instant elevationExpiresAt,
        Instant authenticationFreshUntil) {
    Instant idleExpiresAt = lastQualifyingActivityAt.plus(idleTimeout);
    return now.isBefore(idleExpiresAt)
            && now.isBefore(absoluteExpiresAt)
            && now.isBefore(elevationExpiresAt)
            && now.isBefore(authenticationFreshUntil);
}
```

The example assumes required timestamps are present and durations are validated within representable ranges. It only illustrates the conjunction of deadlines. It does not check revocation, epoch, object permissions, proof integrity, approvals, or transactions. Never turn this helper into the entire administrative session protection mechanism.

Use server time from the chosen trusted source, never browser-submitted timestamps. In multi-node clusters, synchronize clocks and define drift handling. If token verification allows clock skew, never let skew accidentally extend privilege lifetimes beyond policy. After waiting long for a lock, never reuse a `now` value captured prior to waiting to conclude a session is still valid.

## 8. Limiting concurrent administrative sessions

### 8.1. Counting the right session unit

An illustrative policy can state: each actor has at most two base administrative sessions and only one elevated session. These are two distinct limits. Multiple tabs sharing one cookie typically belong to the same session; do not count each tab as an independent login.

When the limit is reached, the system must choose an explicit behavior: reject the new session, prompt the user to end another session, or revoke an old session per published rules. Never silently kick out a session currently performing approvals while the UI continues displaying as though the approval succeeded.

Checking and issuing sessions must be atomic. If two concurrent logins both see count below threshold and both insert records, the limit is exceeded. Actor locks, unique session slots, or equivalent mechanisms can be used.

Expired sessions not yet purged from storage must not occupy slots forever. Conversely, do not free a still-valid session's slot merely because a heartbeat was missed. Server-side state and deadlines are the source of truth.

### 8.2. Do not treat session limits as complete identity-sharing prevention

A cookie can be copied to another device while sharing the same session ID. Session counting does not automatically detect all such cases. Strong authentication, risk signals, or appropriate device-binding mechanisms can supplement it, while understanding each measure's limits.

IP addresses and User-Agent strings can change legitimately or be spoofed. They are useful as observational signals; hard binding must be weighed in operational policy, not treated as sole proof of device identity.

Never use shared admin accounts to bypass session quotas. Individual identities enable targeted revocation, requester/approver separation, and incident attribution.

## 9. Separating session lifecycle from business command lifecycle

### 9.1. Session expiration does not automatically undo accepted commands

Suppose an administrator submits a report export or batch command while session and elevation are valid. The server verifies scope, locks the target set, and accepts the command. One minute later, the session expires while the worker is still processing.

Define a policy for in-flight commands rather than assuming all tasks must forever use the submitter's session. Two options can apply to different action types:

- **Commit at acceptance:** the worker proceeds with the exact immutable accepted command, within locked quotas and scope.
- **Re-check before effect:** the command executes only if required permission or session conditions still hold; otherwise, transition to paused, safely canceled, or awaiting fresh confirmation per state machine.

Never let workers auto-renew sessions or elevations to keep the second condition true. If a command executed partially, per-item state and remaining-item handling are needed. A logout event cannot recall external effects already emitted; compensation is a separate business operation.

Operator sessions and executing service identities must be stored separately. Broad technical privileges on a service account must not expand tenant, target count, or parameters beyond the accepted command.

### 9.2. Session expiring mid-request does not mean the request never ran

A common scenario:

```text
1. Client sends command with idempotency key K.
2. Server accepts command C and commits.
3. Response is lost; session expires before retry.
4. Client logs back in and prepares to send another new command.
```

If step 4 uses a new intent unlinked to C, effects can duplicate. After re-authenticating, the client should query or retry the old intent per the idempotency contract. The server authenticates the new session, checks current view or resume permissions, and returns C's state—never forgetting an accepted command just because the old session expired.

Idempotency scope must be designed around business identity and intent. Binding keys solely to session ID and purging all records on logout allows a new session to resubmit the same intent as a new command. Actor, tenant, action, and key scope can be used, combined with constraints that an approved proposal executes at most once. The choice must fit the business model, not just cookie lifetime.

Same key with different content rejects as a conflict. If the command is running, return current status per current permissions. If the new session no longer has permission to view the object, do not disclose saved sensitive response content solely because it knows the old key.

The UI should not automatically replay a dangerous action right after login without determining the prior outcome and current intent. Where re-confirmation is needed, keep an appropriate draft while requiring fresh confirmation; never store tokens or authentication secrets in drafts.

## 10. Protecting session usage paths

### 10.1. Time limits do not replace token protection

For cookie-based web applications, protect cookie transmission and usage per architecture: HTTPS, `Secure`, `HttpOnly` where appropriate, restricted cookie scope, and an appropriate `SameSite` policy. State-mutating requests require suitable CSRF protections; never turn a data-reading URL into a state-mutating operation.

Browser-side cookie expiry is insufficient as an authoritative source. Clients can keep old cookies or replay copied values. The server must enforce session state and deadlines per policy.

When transitioning from regular login to an administrative context or elevating privileges, apply session fixation defenses, such as rotating session identifiers and invalidating old values per design. Never merely attach an admin flag to an identifier someone else may already know. If a brief overlap window between two identifiers exists for in-flight requests, bound it strictly and never grant the old identifier extra privileged time.

Never write tokens into URLs, audit logs, or error messages. Never pass user tokens to workers for long-term storage and reuse. Workers execute accepted commands using service identities and controlled persisted context.

### 10.2. Long-lived connections must still check validity

WebSockets, streaming connections, or long-open tabs must not retain permissions solely because the initial handshake succeeded. Verify every message capable of mutating data and stop delivering sensitive data when the session expires or is revoked.

A UI timer helps warn users before expiration, but neither grants nor revokes permissions. User clocks may be wrong, tabs suspended, or JavaScript altered. Authoritative responses still belong to the server.

Renewal, introspection, report download, and connection-resume endpoints also need appropriate checks. If a file download path bypasses session limits after the main UI logged out, data can still leak through that path.

## 11. Operational policy and audit trails

### 11.1. Writing verifiable policies

An example policy can be specified as follows:

| Rule | Illustrative value | Enforcement condition |
| --- | --- | --- |
| Idle timeout | 10 minutes | Only qualifying interactions update activity timestamp |
| Absolute timeout | 8 hours | Refresh and heartbeats do not reset start timestamp |
| Elevation | 5 minutes | Bound to actor, session, permission, and scope |
| Fresh authentication for sensitive actions | Within last 2 minutes | Checked at command acceptance point |
| Concurrent base admin sessions | Maximum 2 | Atomic slot allocation per actor |
| Elevated sessions | Maximum 1 | Checked separately from base session limit |
| Revocation | Blocks unaccepted commands per defined boundary | Services share validity source or equivalent guarantee |
| Accepted background commands | Per each command type's policy | Do not auto-extend sessions to keep tasks running |

Behavior when policy changes must be defined. For example, does reducing absolute timeout apply immediately to open sessions or only to new sessions? If immediate, validity limits must be computed and checked against the authoritative policy version—not merely changing defaults on the login screen.

Increasing time limits is also a sensitive change. An administrator should not be able to extend their own session by altering configuration without going through appropriate policy-management permissions and workflows. Emergency access also needs separate duration and scope limits, not a mode disabling all timeouts.

### 11.2. Events that must be linked

Meaningful events should be recorded:

- Session creation, re-authentication, termination, revocation, and expiration when detected.
- Elevation granting, denial, expiration, revocation, or consumption.
- Denials due to concurrent session limits or stale authentication proof.
- Epoch, grant, or policy changes affecting sessions.
- Acceptance and completion of sensitive commands, linked to the session and authorization basis at acceptance.

Useful data includes real actor, secret-free session reference, tenant, elevation ID, command ID, policy version, authentication timestamps, termination reason, and correlation ID. Not every heartbeat needs logging; capture enough data to distinguish background traffic, privilege usage, and business effects.

An "expired" log might only appear when the system detects an expired session or when a cleanup job runs. Validity must never depend on whether that event was emitted. A post-deadline request is still rejected even if no prior expiration log line exists.

Signals useful for investigation include rapid successive elevations, refresh attempts after revocation, administrative activity right near absolute timeout, reusing single-use proofs, and multiple devices sharing the same session reference. These are signals requiring contextual review, not automatic proof of malicious intent.

## 12. Testing session limits via business outcomes

Do not check only for a "session expired" message. Assert that rejected requests create no unauthorized commands, consume no approvals improperly, write no partial data, and emit no execution outbox events.

| Scenario | How to test | Guarantee to verify |
| --- | --- | --- |
| Exact idle boundary | Send command at `now == idle_expires_at` | Rejected per time convention |
| Reviving via request | Send first interaction after idle timeout | Does not update activity and revive the session |
| Polling keeping session alive | Run only heartbeats and background loads | Does not extend idle per chosen policy |
| Absolute timeout | Generate continuous interaction up to max lifetime | Still hits absolute expiration |
| Refresh near limit | Issue new token just before absolute timeout | Grants no permissions past root session ceiling |
| Refresh after revocation | Use old refresh token after logout | Does not mint token with admin permissions |
| Elevation expired | Base session valid while elevation expired | Only actions within base permissions considered |
| Stale authentication proof | Elevation valid but authentication not fresh enough | Blocks actions requiring higher freshness |
| Time spoofing | Send timestamps and MFA flags from client | Does not change server's conclusion |
| Reusing proof | Two requests concurrently consume single-use proof | At most one consumption succeeds |
| Changing scope post-auth | Change bound tenant or command content | Old proof not used to expand impact |
| Concurrent revocation | Revocation commits before command acceptance point | No new command accepted under old session |
| Global logout | Increment actor epoch then use another old session | Old session rejected per policy |
| Grant revoked | Use unexpired session with newly lost permission | Does not execute based on stale permission snapshot |
| Concurrent logins | Two requests compete for last slot | Allowed active session count not exceeded |
| Multiple tabs | Open multiple tabs sharing same session ID | Does not miscount slots; expiration applies uniformly |
| Old identifier post-elevation | Resend cookie from before ID rotation | Does not retain or gain extra privileges outside policy |
| Stale WebSocket | Send admin message after revocation | Causes no mutation even though socket remains open |
| Session service outage | Authoritative state cannot be verified | Sensitive writes not permitted by default assumption |
| Lock wait crosses deadline | Capture `now`, wait long, then check | Does not use stale time to accept an expired session |
| Background task post-expiry | Let session expire after command accepted | Follows pending-task policy without auto-extending session |
| Retry after re-login | Lost response then retry same intent | Resolves to old command; no duplicate effect |
| Download results post-revocation | Read saved idempotency response or old report | Discloses no data outside current permissions |

Use controllable clocks in tests to verify before, at, and after deadlines without waiting real minutes. For distributed systems, add clock-skew and cache-invalidation-lag scenarios per defined operational assumptions.

For concurrency, create overlapping timing using barriers or test synchronization primitives. Running two requests sequentially does not prove slot allocation, revocation, or proof consumption is atomic. Afterward, inspect session state, epoch, elevation, commands, business data, and related execution events.

## 13. Design flaws to avoid

**Relying solely on UI countdowns.** The UI helps users know to save work and re-authenticate; the server decides validity.

**One timeout for everything.** Idle, absolute, elevation, and authentication freshness protect against different risks. Merging them easily creates unintended extension paths.

**Treating every refresh as a fresh login.** That can erase the lifetime ceiling without the user performing corresponding re-authentication.

**Revoking by deleting cookies.** Copied values or still-alive refresh tokens remain usable if the server does not invalidate them.

**MFA substituting for business authorization.** Authenticating the right actor does not grant extra tenants, permit self-approval, or bypass order states.

**Workers keeping user sessions alive to finish jobs.** This turns background tasks into an excuse to prolong privileges. Use scoped commands and dedicated pending-task policies.

**Assuming a session expiry means prior commands never ran.** A command may have committed before the response was lost. Use idempotency and status queries rather than guessing with a new intent.

**Stale caches while claiming immediate revocation.** Validity guarantees must match actual checking and state propagation design. If lag exists, document and test that lag.

## 14. Applied exercise

Design session management for a multi-tenant administrative application capable of proposing, approving, and executing operational policy-change commands. Some commands run in the background; sessions and grants can be revoked at any time.

Produce the following deliverables:

1. Policies for idle timeout, absolute timeout, elevation, authentication freshness, and concurrent sessions, with rationale for each limit.
2. Data model separating session, elevation, grant, and command; specify authoritative time and state sources.
3. List of requests counted as qualifying activity and background requests that do not extend idle time.
4. Flows for login, step-up authentication, refresh, single-session logout, and global revocation.
5. Command acceptance boundary and how it synchronizes with session revocation, epoch changes, or permission updates.
6. Policy for accepted commands when a session expires, plus idempotency mechanics after re-login.
7. Audit events and at least eight tests covering time boundaries, concurrency, stale tokens, and background tasks.

A satisfactory design must explain why polling does not retain privileges forever, refresh does not erase lifetime ceilings, revocation cannot be bypassed via another call path, and session expiration does not create duplicate business requests. Every permitted command must still obey scope, approvals, state machines, and business invariants.
