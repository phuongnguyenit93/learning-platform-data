# Token revocation

## 1. Token revocation is an access-validity requirement

Token revocation is the act of making a token, a group of tokens, or an authorization relationship no longer accepted before they naturally expire under their initial policy.

Common triggers include user logout, lost devices, credential leakage, account locking, permission removal, integration termination, or discovering a compromised signing key.

In security requirements design, "having a revoke function" is insufficient. You need to know:

- What is being revoked: a single token, session, refresh family, grant, client, or entire account?
- Who has authority to issue the command and under what conditions?
- Where can already issued tokens still be used, and for how long?
- How do caches, replicas, and open connections behave?
- How can revocation be proven effective at access decision points?

A "revocation succeeded" message from an administrative console does not automatically prove every API has stopped accepting the token. Requirements must connect administrative actions to enforcement-point effectiveness.

## 2. Distinguishing revocation, expiration, and related actions

| Concept | What it changes | What must not be assumed |
|---|---|---|
| Token expiry | Token passes its set time limit | Not necessarily sufficient for early blocking during incidents |
| Token revocation | Validity of a token or token group prior to expiry | Does not automatically reverse completed actions |
| Client logout | Client-held state and credentials | Copies of credentials elsewhere may still work |
| Stopping refresh | Ability to request new access tokens | Already issued access tokens may remain valid |
| Account lock | Subject state | Offline-validating APIs may not know the change yet |
| Permission removal | Authority to perform actions | Validly signed tokens may still hold stale permission claims |
| Credential rotation | New credential replaces old via workflow | If the old credential is still accepted, it is not yet revoked |
| Signing-key rotation | New key is used to issue tokens | The old key may still sit in trusted verification key sets |

Revocation is a condition causing an access request to be denied. APIs still need to verify signatures or token proof, issuer, audience, expiration, and resource permissions.

An unrevoked token is not automatically a valid token. Conversely, an unexpired token with a valid signature may still need to be rejected because it was revoked.

### Bearer tokens and sender-constrained tokens

With bearer tokens, possessing a copy can suffice for use under the deployed mechanism. Tokens bound to proof of possession or sender constraints can reduce risk when only the token string is stolen.

However, sender binding does not replace revocation. An account may be locked, or a device holding both token and key may be compromised. The system still needs appropriate privilege-termination policies.

## 3. Define revocation scope before choosing a mechanism

| Scope | Example | Required bindings |
|---|---|---|
| Single token | Leaked access token | Reliable token identifier or reference |
| Refresh family | Refresh credential stolen from one device | Relationship across refresh generations and session or grant |
| Session | User chooses to log out of current device | Which tokens belong to that session, including issued credentials |
| Grant or delegation | User revokes an application's access | Tokens and clients tied to the grant |
| Client or workload | Partner integration terminated | Principal, credentials, and tokens of the integration |
| Subject | Lock all access for an account | All sessions, clients, and domains within policy scope |
| Key domain or issuer | Signing key compromised | Trusted key sets and affected tokens |

Avoid saying "revoke the user" when the actual intent is merely to revoke one refresh token on one device.

Too narrow a scope fails to contain incidents. Too broad a scope can disrupt unrelated users or systems. Requirements must choose scope based on event type.

### Example: logging out one session

Suppose session S has:

~~~text
Refresh token R1 -> R2 -> R3
Access tokens A1, A2, A3 previously issued
~~~

Revoking R3 may prevent the next refresh. However, unexpired A2 or A3 do not automatically lose validity if APIs check only signatures and timestamps.

If the requirement is "logging out session S blocks all new requests from S within 60 seconds," the design must address previously issued access credentials as well, not just the current refresh credential.

### Relationship to new sessions after re-authentication

A user can validly re-authenticate after an old session is revoked and establish a new session, if the account remains permitted. Doing so does not resurrect old tokens.

Distinguish revoking a single session from locking an entire account; if an account lock is active, new token-issuance paths must also enforce the lock policy.

## 4. From threat model to concrete requirements

| Event | Risk | Behavior to specify |
|---|---|---|
| User logs out yet token was copied | Holder of the copy continues accessing resources | Scope of blocked tokens and effective deadline |
| Lost device containing refresh credential | Persistent ability to mint new tokens | Revoke related family and handle issued access tokens |
| Admin privileges removed | Use of stale permissions inside token | Evaluate live permissions or invalidate stale claims within set limits |
| Account locked | Other sessions remain active | Stop new issuance, refreshes, and token acceptance across lock scope |
| Revocation event lost in transit | Some nodes continue allowing access | Durable storage, retries, reconciliation, and latency bounds |
| Stale request overwrites new state | Revoked token becomes active again | Ordered updates, versioning, and no-resurrection semantics |
| Signing key stolen | Attacker mints unlisted tokens | Stop trusting the affected key and re-handle token domain |
| Unauthorized caller invokes revoke | Causes denial of service for others | Authentication, authorization, and abuse controls on revocation paths |

From the risk table, each requirement also needs an owner, enforcement points, measurement milestones, time thresholds, and acceptance evidence.

Do not pick a denylist merely because adding a database table is easy; you must prove the list is checked everywhere and has sound retention semantics.

## 5. Models for enforcing revocation

### 5.1. Opaque tokens and status lookup

With opaque tokens, an API or validation component can query a status service. Once invalidated, the check path must return a non-acceptance outcome per policy.

This centralizes state yet still leaves questions:

- Are valid results cached?
- How long are cache entries kept?
- Do any API paths skip status checks?
- When the status service is unreachable, how are requests handled?
- Are locked subjects or grants reflected in the result?

Verification results must be protected in transit and bound to the exact token, caller, and required context. APIs must not treat an "active" result as replacing audience or business authorization checks.

### 5.2. Self-contained tokens validated offline

A signed token can be checked locally by an API without contacting the issuer. If the API knows only the signature, expiration, and static token claims, it cannot automatically know a revocation event just occurred.

Design options may include:

- Querying a revoked-token list.
- Checking state or version of the session, grant, or principal.
- Delivering state-update events to enforcement points.
- Using short lifetimes within an approved risk appetite.
- Combining approaches based on API type.

Not every system must use the same approach. Requirements must specify the desired outcome and blocking window; architecture must prove the chosen approach meets them.

### 5.3. Per-token denylists

A denylist can store reliable identifiers or designed fingerprints to reject specific tokens. Collisions across issuers, environments, or token domains must be avoided.

An identifier sent by the client itself is insufficient to decide whether a token is revoked. The identifier must be extracted or verified within the context of an appropriately validated token.

Entries must persist long enough that the token can never be accepted again. If a token can remain accepted until expiration plus clock tolerance, purging the entry earlier can resurrect the token.

If tokens lack a reliable upper bound, never pick an arbitrary short TTL for a denylist and claim permanent revocation.

Denylisting known tokens is insufficient for compromised signing keys: an attacker can forge new tokens not yet on the list.

### 5.4. Session and grant versions or generations

Tokens can be linked to a versioned session or grant. Upon revocation, the system updates the version or state; tokens tied to older states are rejected.

This can reduce the need to list individual tokens, yet still requires checking live state or distributing it to enforcement points.

Prevent stale replicas or late update requests from overwriting newer versions. Routine rotation must also never accidentally reset revocation markers.

### 5.5. Short-lived tokens

Short lifetimes cap the usage window when early blocking is unavailable. This may suit certain resources, yet must be described accurately.

If an access token lives up to 10 minutes and APIs only verify offline, a freshly minted token can remain usable for nearly 10 minutes, plus clock tolerance and time-comparison semantics. That mechanism does not satisfy a 60-second revocation requirement.

Waiting for expiration can be chosen under approved risk levels, but must not be labeled "instant revocation."

### 5.6. Stopping trust in signing keys

During a signing-key compromise, trusted key sets at receiving points must be addressed. Merely stopping new signing with that key does not stop old tokens or newly forged tokens from verifying against a still-trusted key.

Distinguish scheduled rotation—where old keys may remain to verify live tokens—from incident handling, where trust in affected keys may need early termination.

Impact scope can be broad; requirements need controlled procedures, trust-state distribution, re-authentication, and recovery. Never treat signing-key rotation as a per-user revocation button.

## 6. Specifying revocation latency

### 6.1. Choosing start and end milestones

A clear measurement might use:

- T0: the management system confirms a valid revocation command has been durably persisted.
- Ti: the time enforcement point i begins rejecting all new in-scope requests.
- D: maximum allowable delay.

~~~text
For every enforcement point i in scope:
Ti - T0 <= D
~~~

"Request received," "database written," "event emitted," and "all APIs rejecting" are distinct milestones.

If a UI only confirms receiving the command, represent that state accurately. Never claim a system-wide completion without corresponding evidence.

### 6.2. Caches and state propagation paths

Actual latency can be affected by command processing, replication, events, caches, retry schedules, and clock drift. Evaluate the entire path rather than a single query's runtime.

For example, a 60-second blocking requirement is incompatible with a 5-minute "token valid" cache lacking invalidation or extra checks.

Cache lifetimes must also never exceed the token's final policy deadline. A valid decision cached prior to expiration does not remain valid past expiry merely because the cache has not purged yet.

### 6.3. New requests and in-flight work

A requirement to block "new requests" does not automatically mandate aborting every in-flight request. Specify the decision points:

- Upon receiving the request.
- Before sensitive actions.
- Before committing.
- Upon each message or continuous data streaming.

Already open WebSockets and streams need separate re-evaluation or termination requirements. Rejecting a token on new connections does not prove existing connections stopped receiving data.

Revocation also does not roll back completed transactions. Handling side effects and task cancellation are business requirements requiring coordination.

## 7. Protecting the revocation capability itself

### 7.1. Authentication and authorization

The revocation path can disrupt access. Define which actors may revoke which objects:

- Users may revoke their own sessions within application scope.
- Clients may revoke credentials belonging to grants issued to them per policy.
- Incident responders may revoke broader scopes under controlled privileges.
- Automated workloads may act only within their granted scope.

Never allow clients to supply an arbitrary user ID, session ID, or token code to revoke out-of-scope objects.

If the revocation endpoint uses automatically sent browser cookies, evaluate CSRF for that action. Sensitive administrative flows may require step-up authentication or approval based on risk.

### 7.2. Idempotency and responses

Resending the same revocation request must never reactivate a token. Valid retries must lead to an equivalent revoked state rather than creating new grants or sessions.

Responses should not act as an oracle to probe token existence or ownership. A design may return responses that hide the difference between nonexistent and already-revoked objects, depending on protocol and caller privileges.

Therefore, a generic success response alone is not proof a specific token existed and was invalidated. Verification evidence must additionally check appropriate administrative state and resource access results.

When a client times out, never infer the command definitely failed and restore active state. Looking up task status by ID or retrying with defined idempotent semantics may be needed.

### 7.3. Abuse limits and observability

Control call rates, task scope, and enumeration permissions. Broad revocation commands may require different workflows than single-session logouts.

Audits should record actor, target reference, scope, reason, received time, durable-commit time, and effective status as observable.

Never log raw tokens in audits or incident tools. Investigation task IDs and reference codes must never become directly usable credentials.

## 8. Revoking refresh tokens and handling reuse detection

Refresh tokens typically can mint new credentials, so exposure can extend impact beyond a single access token's lifetime.

With rotation, each valid use can replace the current refresh token with a new one. Generations must link to the chosen revocation scope, such as session, device, or grant.

A conceptual chain:

~~~text
Grant G / Session S
  R1 -> R2 -> R3
              -> access tokens issued at each point
~~~

When reuse of an old token is detected, requirements must decide:

1. Which mechanism handles this signal.
2. Whether the current token or the entire chain is revoked.
3. How already issued access tokens are affected.
4. Whether re-authentication or subject notification is required.
5. Behavior for concurrent requests or valid retries.

Not every reuse definitively proves an attacker. Two tabs or a client retrying after a lost response can produce similar scenarios. Design must specify handling explicitly rather than relying on unproven absolute assertions.

Conversely, allowing old tokens to be reused indefinitely to avoid UI errors defeats the purpose of rotation.

If policy picks strict single use, ensure at most one consumption succeeds under concurrent requests. Remaining requests follow the defined error or recovery contract without spawning unauthorized independent credential chains.

If a retry window exists, it must be bounded and risk-analyzed. Never use the term "grace period" to mask uncontrolled credential issuance from old tokens.

## 9. Distribution, failures, and recovery

### 9.1. Revocation commands must persist and not be reversed out of policy

A system that emits revocation events without persisting authoritative state can lose effect after restarts. Define durable persistence points and reconciliation.

Events can arrive duplicated, delayed, or out of order. Receivers must process using versions or appropriate semantics so an older event cannot overwrite newer state.

For instance, an "active" update created prior to a revocation command must not overwrite the revocation result merely by arriving later.

If a privilege-restoration workflow exists, treat it as a separate privileged, conditional action. Never automatically resurrect revoked tokens; issuing a new token after conditions pass may be required.

### 9.2. Absence of state does not mean valid

An empty denylist on a node might mean no tokens were revoked, yet could also mean the node has not loaded data, lost connectivity, or restarted.

Design must distinguish "verified not revoked" from "unable to verify mandatory condition." Otherwise, data loss becomes an access-granting bypass.

For high-risk APIs, the requirement may be to deny when required state cannot be verified. For low-risk access types, cached results may be allowed within an approved bound.

In all cases, never extend tokens or create new sessions merely because the verification path failed.

### 9.3. Key caches and trust lists

During signing-key incidents, recipients may still hold old keys in cache. Response plans must include updating accepted key sets and per-point latency.

Deleting a key on the issuing server does not prove all consumers stopped trusting it. Verify offline consumers or consumers on independent refresh schedules within commitment scope.

If consumers cannot ingest changes within the required deadline, define actual limits and risk policy; never report domain-wide blocking without evidence.

### 9.4. Backups and state recovery

Restoring a snapshot can reintroduce pre-revocation state. The system must ensure expired or revoked tokens do not become accepted again merely because management data reverted to an older copy.

Independent sufficiently fresh revocation histories, post-backup event reconciliation, or invalidating unverifiable credential groups after restore may be required.

Revocation state retention must cover all potentially still-acceptable credentials and related caches. Never purge security-critical history merely because an admin job reported completion.

### 9.5. Acceptance paths outside main APIs

Also check credentialed download URLs, partner portals, background tasks, streams, and other in-scope enforcement points.

A time-limited signed URL or task-issued credential may use a revocation mechanism different from primary access tokens. If covered by a "logout blocks all access" commitment, design corresponding bindings or explicitly document scope differences.

Never treat main-API rejection as proof that all derived access rights have ended.

## 10. Illustrative requirement set and acceptance criteria

Suppose a management platform chooses 10-minute max access tokens, stopping new issuance within at most 5 seconds, and blocking new requests for revoked scopes within at most 60 seconds. These thresholds are lesson assumptions; real systems must choose and approve bounds based on risk.

| ID | Requirement | Acceptance criterion |
|---|---|---|
| RV-01 | Each event type has a clear revocation scope: token, session, grant, client, or account | From an admin command, affected and out-of-scope objects can be identified |
| RV-02 | Actors may revoke only objects within their granted authority | Users cannot revoke others' sessions; clients cannot alter unauthorized grants |
| RV-03 | After durable revocation persistence, new issuance and credential refreshes in scope stop within at most 5 seconds | Continuously invoke issuance and refresh paths post-command; all points reject after limit |
| RV-04 | All in-scope APIs reject new requests using revoked tokens within at most 60 seconds, even if unexpired | Use tokens issued right before revocation across all nodes and caches; none accepted past limit |
| RV-05 | Session revocation covers refresh generations and session access tokens per policy | Current tokens and unexpired old credentials grant no access past commitments |
| RV-06 | Caches never extend valid decisions past token expiry or revocation deadlines | Warm caches before command, then re-test at boundary; TTLs create no hidden exceptions |
| RV-07 | Retrying the same command does not reverse revocation or create new grants | Resend commands, induce timeouts, then retry; final state stays accurate and audit-linked |
| RV-08 | Out-of-order events or late updates never reactivate revoked tokens | Apply older state after newer state; enforcement points continue rejecting |
| RV-09 | Management APIs deny when mandatory revocation state cannot be verified | Status-service or update-path outages do not cause validation bypass |
| RV-10 | Persistent connections of revoked sessions stop delivering protected data within a separate agreed threshold | Test streams opened prior to command, not only new connection handshakes |
| RV-11 | State restoration never makes revoked or expired tokens accepted again | Restore a pre-command snapshot and test old tokens at receiving points |
| RV-12 | Audits link commands, scope, and effectiveness evidence without raw credential values | Actor, timestamps, and enforcement points are traceable via safe reference IDs |

RV-10 requires a concrete threshold before serving as a final specification, such as 10 seconds for the stream type under review. Do not leave "agreed threshold" without a number, owner, and measurement method.

RV-03 and RV-04 cover two different timeframes. During the window before issuance stops completely, if credentials are still issued under an approved design, those credentials must still fall under RV-04 blocking scope. Never let tokens minted during a race escape session or grant bindings.

### Example revocation requirement specification

~~~yaml
requirement_id: RV-04
trigger: Session revocation command durably persisted and confirmed
subject: All access tokens linked to the revoked session
scope:
  - All APIs in the protected application domain
  - All nodes and caches deciding token acceptance
maximum_effect_delay_seconds: 60
required_behavior: Reject new requests using tokens belonging to the revoked session
includes:
  - Previously issued and unexpired tokens
  - Credentials issued during the command-processing window that still belong to the session
verification:
  - Record confirmation timestamp of revocation command
  - Continuously send requests with test tokens to each enforcement point
  - Cross-check rejection timestamps and reasons in audit logs
separate_requirements:
  - Stop new credential issuance and refreshes
  - Terminate active streams or connections
owner: Identity team and in-scope API teams
~~~

This is example requirement content, not deployment configuration. Time sources, measurement precision, and the specific system's enforcement-point inventory must be added.

## 11. An illustrative timeline

~~~text
09:59:50  Access token A issued, nominal lifetime 10 minutes
10:00:00  Session S revocation command durably persisted and confirmed
10:00:05  Latest by this point, all new issuance and refreshes for S must reject
10:01:00  Latest by this point, all in-scope APIs must reject A
10:09:50  Point where A would expire naturally per nominal lifetime
~~~

If A still works at 10:02 merely because 10:09:50 has not arrived, the design fails the example's 60-second revocation limit.

Likewise, testing only A is insufficient if session S holds other tokens. Use a representative set of credentials across related generations and issuance paths, alongside structural evidence that all bind to scope S.

After a new permitted authentication, the system may create an independent session S2. S2 being active is no reason to accept token A from S again.

## 12. Risk-based verification design

### 12.1. Testing command authorization

Test valid actors, unauthenticated actors, under-privileged actors, different clients, and different tenant scopes. Compare both operation outcomes and audit trails.

Ensure responses do not leak out-of-scope data, yet do not let generic responses skip testing actual effectiveness.

### 12.2. Testing unexpired tokens

Using already-expired tokens to test revocation proves nothing about the revocation mechanism. Use tokens that are still unexpired and valid on all other criteria.

Standard sequence:

1. Successfully call the resource with a test token prior to revocation.
2. Record the command and timestamp T0.
3. Continue calling across each enforcement point.
4. Identify when rejection occurs due to revoked status.
5. Compare against committed limits.

Reason-code evidence helps avoid confusing token expiration, network errors, or missing permissions with active revocation enforcement.

### 12.3. Testing caches and events

Include warm caches, cold caches, newly started nodes, duplicate events, delayed events, and out-of-order events. For update disruptions, verify which failure policy the system executes.

One node receiving an event properly does not prove the entire pool updated. An enforcement-point inventory and scope-wide observation method are required.

### 12.4. Testing credential chains and races

Test multiple access tokens from the same session, current refresh tokens, pre-rotation tokens, and refresh requests concurrent with revocation commands.

If the system mints a new token while the command is processing, that token must not escape the intended revocation scope. Session or grant linkage must exist across related issuance paths.

For refresh token reuse detection, include both modeled attack scenarios and valid retry scenarios to verify response policy—not just a "reuse errors out" check.

### 12.5. Testing signing-key incidents and recovery

This is a different scope from revoking one token. Verify consumers stop trusting affected keys per commitments, including key caches and update paths.

In verification environments, never use production keys or mint credentials with out-of-scope real privileges. Evidence should rely on test data and isolated mechanisms.

Recovery workflows must check old tokens, revocation state, and cache decisions. Successfully restoring a service does not prove no revoked privileges were resurrected.

## 13. Audits and operations

Useful fields in a revocation event include:

- Task ID and target reference ID.
- Issuing actor, event type, and reason.
- Scope: token, session, grant, client, or subject.
- Received, durably persisted, and confirmed timestamps.
- State or policy version.
- Distribution status and enforcement points if available.
- Errors, retries, and reconciliation results.

Never log raw access tokens or refresh tokens in events. Support tools should provide sufficient correlation details without turning audit readers into credential holders.

Distinguish two observation groups:

- Control plane: command received, stored, and distributed.
- Enforcement plane: requests actually blocked within scope and deadline.

Counting successful revocation commands alone does not show what percentage of enforcement points still use stale state.

When latency exceeds thresholds, know which APIs, nodes, clients, and timeframes are affected for remediation. Never automatically report "all tokens invalidated" simply because background queues are empty.

## 14. Common flawed requirement phrasings

| Phrasing | Problem | How to clarify |
|---|---|---|
| JWTs cannot be revoked | Ignores state-checking mechanisms or trust domains | State offline-validation conditions and the chosen mechanism |
| Logout only needs to delete the token | Misses credential copies | State server-side rejection deadline for issued tokens |
| Revoking refresh logs out everything | Access tokens and other sessions may stay active | State binding scope and behavior per credential type |
| Short-lived tokens revoke immediately | Confuses expiration with early blocking | State remaining usable window and accepted threshold |
| Database updated means done | Enforcement points may hold caches or stale replicas | Measure effectiveness at access decision points |
| Rotating signing keys revokes one user | Impact scope may be far broader | Separate token revocation from key-trust handling |
| API returned success so token is invalidated | Responses may intentionally hide state | Verify via access outcomes and appropriate admin evidence |
| Revoke must cancel every transaction | Fails to define decision points and rollback capability | Write separate requirements for in-flight requests, commits, and streams |

A complete revocation design connects risk events with credential scope, command authority, state propagation, and rejection evidence at resources. Only when those elements are clearly specified does "token revoked" become a verifiable outcome rather than merely a label in an admin console.
