# Recent authentication window in account recovery

## 1. Concept and objective

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the **recent authentication window** is the maximum age an operation accepts for verified authentication evidence. It helps answer: "Has the requester authenticated recently enough to perform this operation?"

For example, a session may still be valid for viewing ordinary content, yet the authentication event that created it took place hours earlier. When the user wants to change their recovery email or remove the last MFA method, the application can require fresh evidence rather than relying solely on an active cookie.

In recovery flows, this question is especially critical. An attacker could hold an old session, abuse a verification result reused for too long, or make the system treat a newly refreshed token as if the user just authenticated. A properly designed window must rely on genuine authentication events and operation policy, not on the browser having just sent a request.

After this lesson, learners will be able to:

- Distinguish authentication freshness from session age, latest activity, and token lifetime.
- Set clear timing conditions for each sensitive recovery operation.
- Store authentication evidence alongside principal, method, timestamp, and relevant security version.
- Handle unexpired sessions with stale evidence, fresh evidence that is insufficiently strong, and security events that invalidate prior results.
- Enforce checks server-side, including when using an IdP and under concurrent requests.

Values such as two or five minutes in this lesson are **illustrative policies**, not mandatory universal recent authentication windows for all systems.

## 2. "Recent" is only one dimension of the decision

### 2.1. Questions that must be answered separately

| Evaluation dimension | Question | Failing example |
| --- | --- | --- |
| Session validity | Is the current session still accepted? | Session was revoked after a reset |
| Principal and scope | Does evidence belong to the right account, tenant, and context? | Reauthenticated with the wrong account on an SSO screen |
| Freshness | How long ago did the evidence occur? | MFA succeeded in the morning but operation happens in the afternoon |
| Assurance properties | Does evidence satisfy the required method and conditions? | Password only when the operation requires another plan |
| Business permissions | Is this user allowed to perform the operation? | Fresh authentication but lacks admin privileges |
| Security state | Are the credential, account, and authentication result still valid? | Credential was just revoked due to suspected compromise |
| Operation binding | Can this evidence/temporary grant be used for this purpose? | Permission to re-enroll MFA used to change recovery email |

Do not use a single `recently_authenticated = true` flag to represent all of these dimensions. Such a flag does not tell who was authenticated, how, when, for what purpose, or under what account state.

### 2.2. Fresh does not automatically mean strong

A password entry ten seconds ago may be fresh yet insufficient for an MFA replacement policy. A strong authentication three hours ago may satisfy the properties yet lack freshness. Both cases require handling, though not necessarily the same additional step.

The required level must derive from the operation and risk model. Do not rank methods solely by client-supplied labels like `strong`, `trusted`, or `passkey`. The server must know which evidence was verified and under what conditions.

### 2.3. Recent window differs from session timeout

NIST distinguishes overall timeout and inactivity timeout for sessions. They govern session continuation and do not automatically replace freshness requirements for a specific operation. See [NIST SP 800-63B-4, Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

In application design, a session can continue permitting ordinary data reads after the email-change window has expired. Conversely, a just-occurred authentication event cannot rescue a revoked session. There must first be a valid access context in which to use the evidence.

## 3. Choosing the right timestamps

### 3.1. Commonly confused timestamps

| Timestamp | Meaning in the application model | Does it prove recent authentication by itself? |
| --- | --- | --- |
| `authenticated_at` | Time suitable authentication evidence was actually verified successfully | Input baseline if source and context are valid |
| `completed_at` | Time a multi-step authentication transaction finished | Does not make all prior steps fresh again |
| `session_created_at` | Time the session was created | No, if the session inherited old results |
| `session_rotated_at` | Time the session secret was rotated | No, if no fresh authentication occurred |
| `last_activity_at` | Time of latest activity in the session | No; could just be page loads or polling |
| `token_issued_at` | Time a token was issued | No; a new token may rest on an old event |
| `token_expires_at` | Acceptance deadline of a specific token | No; an unexpired token does not mean fresh evidence |
| `proof_received_at` | Time the service received a result from another source | Must not replace when the evidence actually occurred |

Example: a user signs in at 08:00, refreshes at 10:00, and rotates the session ID at 10:01. Without new authentication, the authentication event remains 08:00. Recording a new time just because an HTTP request was processed extends freshness without corresponding evidence.

### 3.2. Multi-step evidence must retain component timestamps

Suppose an illustrative policy requires a combination of password and TOTP, both fresh within five minutes. The password is checked at 10:00, TOTP at 10:04. Do not record a single 10:04 timestamp and treat the password as also fresh from 10:04.

If policy truly requires every component to still be fresh, the expiration can be calculated from each component:

```text
evidence_end = min(
    password_verified_at + password_max_age,
    totp_verified_at + totp_max_age
)
```

The combined result must also be bound to the same transaction/context permitted by policy. Do not combine a password from an attempt in tab A with a TOTP from an independent attempt in tab B just because both timestamps are recent.

This is an illustrative model for per-component requirements. If policy accepts another authenticator that satisfies the entire plan on its own, evaluate that plan separately; do not force it to inherit the timestamp of an unneeded password step.

### 3.3. Never accept client-supplied timestamps

Fields like `authenticated_at`, method used, and verification result must be established on the verifier side or from a protocol-trusted source. A body containing `reauthenticated_at = now` is not evidence.

When receiving an assertion or token, timestamps are meaningful only after protocol validity checks and binding to the pending request. Reading an unverified JSON payload does not turn its values into authoritative facts.

## 4. Defining windows and per-operation policies

### 4.1. Basic formula

For an event satisfying the required method, a simple policy can state:

```text
age = trusted_now - authenticated_at
recent when: 0 <= age < allowed_max_age

window_end = authenticated_at + allowed_max_age
```

In this model, at exactly `window_end` the evidence is already too old for the operation. Timestamp precision and comparison operators must be consistent across all enforcement points. A boundary-closed policy must not be treated as inclusive of the final second in one place and exclusive in another.

This is an application design convention. When integrating external protocols, read the protocol parameter semantics and translate them into clear local decisions; do not assume every library uses the same boundary operator.

### 4.2. Maximum age does not refresh with activity

The window measured from verified evidence is not a sliding window recalculated after every request. An operation allowed at 10:03 does not turn the 10:00 checkpoint into 10:03.

Refreshes, session ID rotations, reading recovery status, generating challenges, or logging do not refresh the authentication event. Only a new policy-compliant verification event produces fresh evidence.

### 4.3. Illustrative policy table

| Operation | Example freshness condition | Conditions beyond time |
| --- | --- | --- |
| View ordinary information | Per session policy | Valid session and read permissions |
| Change recovery address | Evidence meeting allowed plan within 5 minutes | Check permissions, verify new address, and handle notifications separately |
| Remove MFA method | Suitable evidence within 2 minutes | Evaluate remaining methods and account lockout risk |
| Complete method replacement in recovery | Per recovery grant policy and this step's evidence | Right-purpose grant, unused, valid account state |
| Extra-sensitive operation | May require per-transaction authentication | Content binding and grant consumption per design |

Numbers in this table do not replace risk evaluation. Consider impact, data sensitivity, method characteristics, session theft likelihood, and realistic time for users to complete verification.

Do not shorten the window to "compensate" for evidence that fails requirements. An insufficient plan should be excluded or supplemented per policy rather than allowed for fewer seconds.

### 4.4. Risk events can force immediate fresh authentication

OWASP mentions reauthentication after events such as recovery, password reset, and suspicious activity. See [OWASP, Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

In an application, a security change can render recently verified evidence unusable even before the time window expires. This decision requires an authoritative source and clear reason codes rather than relying solely on timestamp age comparisons.

## 5. Authentication evidence model

### 5.1. Store events, not just "allowed until"

An illustrative record:

```json
{
  "authentication_event_ref": "AE42",
  "tenant_ref": "T1",
  "account_ref": "U123",
  "session_context_ref": "SC42",
  "authentication_transaction_ref": "AT42",
  "source": "LOCAL_VERIFIER",
  "authenticated_at": "2026-11-23T03:00:00Z",
  "completed_at": "2026-11-23T03:00:00Z",
  "verified_method_refs": ["METHOD-7"],
  "assurance_profile": "APP_PROFILE_FOR_RECOVERY_SETTINGS",
  "security_version": 17,
  "credential_binding_refs": ["F04"],
  "state": "VALID"
}
```

`assurance_profile` and reference values in the example are internal vocabulary, not default standard labels understood across all systems. The server must maintain explicit policy mappings to know which plans an event satisfies.

An operation's deadline is computed from the event and current policy. Storing only `reauthenticated_until` easily loses track of the origin timestamp and misapplies a duration intended for a different operation.

### 5.2. Constraints that must accompany time

| Data group | Role |
| --- | --- |
| Principal, tenant, issuer | Prevents using evidence from another person or administrative domain |
| Session context and transaction | Prevents transferring verification results across independent flows outside policy |
| Method and binding | Tracks which method was checked and whether it remains valid |
| Verification and completion timestamps | Prevents stale steps from appearing fresh when a transaction concludes |
| Relevant security/credential versions | Detects resets or revocations between steps |
| Verifier source and outcome code | Distinguishes authoritative evidence from client assertions |

A session secret rotation can remain within the same authentication context if the application designed that relationship. Using `session_context_ref` does not allow transferring evidence to arbitrary sessions of the account; inheritance relationships must be server-controlled.

### 5.3. Reusable evidence or single-use operation grant?

A five-minute window does not automatically mean single-use. If the product permits reusing evidence across an appropriate group of operations, multiple requests may be valid within that window.

For operations requiring tight binding, the server can create a separate grant after reauthentication: bound to the right account, operation type, confirmed payload, short lifetime, and limited usage count. This is supplementary authorization data, distinct from the authentication event itself.

OWASP distinguishes user authentication from authorizing a specific transaction. See [OWASP, Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). In the illustrative model, still-fresh evidence to adjust settings does not automatically authorize changing an unconfirmed recovery address.

## 6. Reauthentication flow when evidence is too old

### 6.1. Deciding which step is needed

When a user requests a sensitive operation, the server must distinguish at least three outcomes:

| Outcome | Meaning | Next behavior |
| --- | --- | --- |
| `ALLOW` | Context, permissions, method, freshness, and other conditions pass | Execute operation with rechecks at required points |
| `REAUTH_REQUIRED` | A suitable reauthentication path exists to satisfy missing conditions | Initiate a properly scoped reauthentication transaction |
| `DENY_OR_ALTERNATE_RECOVERY` | Lacks permissions, account blocked, or required methods are gone | Deny or route to a separately designed recovery workflow |

These are illustrative internal decision codes, not standard HTTP codes for every API. Returning a generic "please sign in again" message for every error can create loops when the real problem is missing permissions or a revoked method.

### 6.2. Creating a contextualized challenge

A reauthentication transaction should bind to the identified account and tenant, session context, pending operation, accepted plans, challenge expiration, and relevant security version.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Sensitive API
    participant V as Verifier
    participant S as State Store
    U->>A: Request to change recovery settings
    A->>S: Read session, evidence, and policy
    A-->>U: Reauthentication required
    U->>V: Complete context-bound challenge
    V->>S: Store verified authentication event
    V-->>U: Complete verification step
    U->>A: Resubmit confirmed operation
    A->>S: Check freshness, state, and current permissions
    A->>S: Write change and consume single-use grant if any
    A-->>U: Operation result
```

Challenge lifetime and post-verification evidence window are two distinct limits. A challenge created at 10:00 and solved at 10:01 does not mean all transaction data may persist indefinitely from then on.

### 6.3. The user must authenticate the right principal

With an IdP holding multiple logged-in accounts, the user might select the wrong account on the verification screen. A fresh result for account B must not be attached to account A's session.

Authoritative identity and pending context must be compared. A `login_hint` or display name only aids UX and does not replace principal verification. Switching accounts during step-up must be handled as a separate context switch, never granting permission to the original request.

### 6.4. When no methods remain to reauthenticate

In the account recovery module, this is a practical situation: the user has a session yet has lost MFA or their passkey. The system should not infinitely repeat a challenge they cannot complete.

Other registered plans can be offered if policy permits. If none exist, route to a recovery workflow with its own evidence and controls. Never accept an old session, security questions, or a newly entered email merely because the authentication window expired.

User messages should explain that the operation is protected and how to proceed, without leaking inventory details to unauthorized viewers.

## 7. Server-side checks and write-time enforcement

### 7.1. Freshness evaluator

The following pseudocode only illustrates decision organization, not a replacement for protocol-specific verifiers:

```text
function assessRecentAuthentication(session, event, action, account, policy, now):
    require session.isActiveAndUnexpired(now)
    require session.belongsTo(account)
    require userHasBusinessPermission(account, action)

    if event is missing:
        return REAUTH_REQUIRED

    require event.matchesSubjectAndAllowedContext(account, session)

    if not event.isValidUnderCurrentSecurityState(account):
        return REAUTH_REQUIRED_OR_DENY

    route = policy.findSatisfiedAuthenticationRoute(event, action)
    if route is missing:
        return REAUTH_REQUIRED

    if event.hasUnacceptableTimestamp(now):
        return REAUTH_REQUIRED_OR_DENY

    end = computeEvidenceEnd(route, event, policy)
    if now >= end:
        return REAUTH_REQUIRED

    if policy.requiresNewProofForCurrentRisk(action, account):
        return REAUTH_REQUIRED

    return ALLOW_WITH_EVIDENCE_END(end)
```

Principal mismatches or signs of tampered evidence may require denial and investigation rather than just re-prompting. `REAUTH_REQUIRED_OR_DENY` branches must map to specific behavior based on cause and policy.

Do not simply pick the event with the highest timestamp among all account events. Select a plan suitable for the operation and permitted usage context. A fresh event from a restricted recovery flow does not replace a full login event.

### 7.2. Do not hold allow decisions for too long

Suppose an API checks freshness at 10:04:59, then waits on a lock until 10:05:02 before changing the email. If the window ends at 10:05, checking only at the start of the request may violate policy.

In this design, sensitive operations are re-evaluated at the authoritative decision point, after significant waits and coordinated with state mutations. Obtain the appropriate time at that point; a value captured at the start of the request or transaction may already be stale.

A valid decision already recorded before the deadline may return its response after the deadline. That differs from accepting a request before the deadline and using it to hold authority for an undecided task.

### 7.3. Example single-use grant bound to content

For changing a recovery address, the server can create a pending operation record containing the account, change type, canonicalized target value, and record version. Once the user authenticates and confirms the exact operation, the single-use grant references that confirmed version.

```text
begin transaction
    load account, pendingAction, evidence, actionGrant
        with appropriate concurrency control
    now = trustedTimeAtDecision()

    require account and session are still valid
    require pendingAction matches approved type and payload version
    require evidence satisfies current method and freshness requirements
    require actionGrant is active, unexpired and belongs to this context
    require security state and business permission still allow the action

    applyApprovedChange(pendingAction)
    consumeActionGrant(actionGrant)
    recordSecurityChangeAndAudit()
commit transaction
```

If the user alters the address after confirmation, do not use the old grant for the new payload. If only a reusable window is needed for a group of operations, the system may skip creating a single-use grant while still verifying the corresponding conditions on every request.

### 7.4. Temporary grants must not extend the original window

A sub-grant may carry its own lifetime, but does not automatically extend the evidence required at execution time:

```text
action_grant_end = min(
    issued_at + configured_action_grant_lifetime,
    evidence_window_end,
    parent_recovery_grant_end if any,
    applicable_session_end
)
```

This formula assumes policy requires evidence to still be fresh at execution. If another workflow only requires fresh evidence when issuing an independent grant, clearly document those semantics and the new grant's limits. Do not leave two services with conflicting assumptions about whether issuing a grant "freezes" freshness.

## 8. Security events and time sources

### 8.1. Fresh evidence when state has changed

An event at 10:06 may be under a minute old when the account resets or a credential is revoked at 10:06:30. Simple time comparison still returns "recent", yet the event may no longer be usable.

Events can be tied to the account's security version and related binding versions. Before operating, check them against current policy. Increment the version when old contexts must be invalidated, not merely when updating a display field.

Invalidation scope must be explicit. Not every metadata change must invalidate every event. However, an event based on a credential confirmed compromised must not continue to be accepted just because it is very recent.

### 8.2. Recovery must not create circular trust reasoning

Suppose a recovery flow grants restricted permission only to enroll a new MFA. The user successfully verifies the newly enrolled method, and the application marks "fresh MFA" and allows changing all recovery channels or granting admin rights. That design may have bypassed the initial recovery decision's restrictions.

Verifying a new method proves control over that method; it does not resolve all prior identity doubts or incidents. If there are additional verification steps, post-recovery restriction periods, or independent approvals, those conditions must still be enforced.

Do not use writing a new password as `authenticated_at` just because the user typed the password into a reset form. Establishing a new credential and verifying a credential to authenticate for a specific context are two actions with different purposes.

### 8.3. Clocks, future timestamps, and skew

Store authentication timestamps as uniform instants. Use server-side time for decisions; never let time zone changes or client clock edits extend a window.

For local events, future timestamps or negative ages must be treated as unacceptable under `0 <= age`. For federated sources, the application needs a small, bounded, monitored skew policy; do not clamp every negative age to zero and accept an event far in the future.

If tolerance exists, specify at which protocol check layer it applies and how it affects business boundaries. Tolerance must not turn into several minutes of implicit extension per service. When a sufficiently trustworthy clock or state cannot be guaranteed, do not grant sensitive permissions based on guesswork.

Monotonic clocks help measure intervals within one process, yet cannot replace durable timestamps across multiple machines or restarts. Skew monitoring and appropriate operational policies are required.

## 9. OIDC and OAuth API integration

### 9.1. Requesting and verifying freshness in OIDC

In OIDC, `auth_time` is when the user authenticated; `iat` is when the ID Token was issued. When using `max_age`, the ID Token must contain `auth_time`. The RP must still check the result against policy. See [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

For example, requesting `max_age=300` expresses a maximum age of 300 seconds. To require active reauthentication, `max_age=0` is equivalent to `prompt=login`. These parameters do not guarantee the exact method needed for the operation.

In application design, callbacks must bind to the pending reauthentication transaction and exact principal. After protocol verification, the result must still pass the local policy evaluator; a successful response does not replace that step.

### 9.2. Refresh does not create a new authentication event

OIDC specifies that `auth_time` in an ID Token returned via refresh, if present, reflects the original authentication; it is not replaced by the new token issuance time. See [OpenID Connect Core, Successful Refresh Response](https://openid.net/specs/openid-connect-core-1_0.html#RefreshTokenResponse).

If required timestamp data is missing, the application must not adopt response receipt time as recent evidence. It can require an appropriate flow to obtain evaluable evidence, or deny the sensitive step when conditions cannot be determined.

### 9.3. Signaling step-up requirements for OAuth APIs

RFC 9470 defines the `insufficient_user_authentication` challenge with `max_age` and `acr_values` to express freshness or context requirements. Illustrative example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", max_age="300"
Cache-Control: no-store
```

The client can initiate a flow meeting the requirement; the resource server still evaluates the new token. See [RFC 9470, Authentication Requirements Challenge](https://www.rfc-editor.org/rfc/rfc9470.html#section-3).

The API needs sufficiently trustworthy authentication data via an appropriate integration mechanism. An ID Token meant for the client does not automatically become an API access token. Do not accept a timestamp read and forwarded separately by the client as a step-up result.

### 9.4. Do not infer context from claim names

Applications must map provider-supported context values to an agreed local policy. Do not compare two `acr` strings alphabetically or assume a method list automatically proves phishing resistance, user verification, or desired assurance level.

If the provider cannot produce evidence satisfying requirements, display an appropriate handling path instead of looping redirects endlessly or lowering requirements just to get a successful token.

## 10. End-to-end example: changing recovery settings

### 10.1. Application assumptions

Account U123 has a valid ordinary session. Illustrative policy requires evidence of an accepted plan within five minutes to change recovery settings. The time rule is `0 <= age < 5 minutes`.

Event AE42 was verified at 10:00, matching the principal and context, satisfying the required plan, and bound to `security_version = 17`. Other conditions such as business permissions and credential state are also checked at every decision.

### 10.2. Timeline

| Time | Event | Freshness-related decision |
| --- | --- | --- |
| 10:00 | AE42 verified successfully | Operation window ends at 10:05 |
| 10:03 | User views settings page | Does not change the 10:00 authentication timestamp |
| 10:04:30 | Client refreshes token | Does not change the 10:00 authentication timestamp |
| 10:04:59 | Change decision checked | AE42 is not expired yet, though other conditions must still pass |
| 10:05:00 | A new operation is decided | AE42 window expired per illustrative convention |
| 10:06 | User completes valid new authentication AE43 | Can open a new window from the fresh evidence |
| 10:06:30 | A reset event moves security version to 18 and invalidates old contexts | AE43 does not remain valid just because it is very recent |
| 10:07 | Request uses session/evidence from version 17 | Blocked due to stale security context |

If a request arrives at 10:04:59 yet waits until 10:05:02 to decide the change, it fails the timing condition. Conversely, if the decision and change were already valid at 10:04:59, the response returning at 10:05:02 does not invalidate that transaction.

### 10.3. Composite evidence must not be "rejuvenated"

Consider a separate history: policy requires password and TOTP, each within five minutes. Password is checked at 10:00, TOTP at 10:04, within the same permitted transaction and without exceeding other limits.

At 10:04:30, the two components are four minutes thirty seconds and thirty seconds old, respectively. At 10:06, the password component is six minutes old. One cannot take the 10:04 completion timestamp and claim the entire combination is only two minutes old.

If the user performs another independent plan satisfying the full requirement at 10:04, that plan has its own timestamp. The evaluator must rely on the plan actually selected and verified, not pick the smallest age among every method ever used on the account.

### 10.4. Changing payload after authentication

Suppose the user reauthenticates and confirms changing the recovery email to address E2. Afterward, a request is modified to change it to E3. If the design uses a single-use grant bound to E2, the E3 request must be denied even though the authentication event is still within five minutes.

If the product intentionally uses reusable evidence for a settings group, clearly document the allowed scope and still require appropriate confirmation, address verification, and business controls. A time window does not itself mean "the user consented to any change during that interval".

## 11. Concurrent requests, replay, and multi-service systems

### 11.1. Verified before reset, received after reset

A challenge started at version 17 may be solved successfully before a reset, yet its result is processed after the account has moved to version 18. The service must not re-attach the old result to version 18 just because the callback just arrived.

Results must retain links to the verified transaction and state. When accepting the event or issuing a grant, check whether a security change invalidated that context. When needed, start a new transaction under the current state.

### 11.2. Re-receiving the same result does not refresh evidence

Retrying the same callback or request ID must not overwrite `authenticated_at` with the later receipt time. A recorded event should preserve its actual timestamp and stable identifier.

Challenge protocols need appropriate anti-replay mechanisms; single-use operation grants must be consumed atomically. Two concurrent requests must not both use one grant to apply two changes when policy permits only one.

If a request already completed and the response was lost, retries may return the status of that same operation per authorized idempotency mechanisms. It does not create fresh authentication evidence or reopen an expired window.

### 11.3. Do not trust externally set authentication headers

Some architectures use a gateway to verify and forward identity, timestamp, and context to backends. These headers are trustworthy only when backends are protected from direct client injection or gateway bypass, and when transport/source bindings are properly designed.

Do not accept `X-Authenticated-At` or `X-Reauthenticated: true` from a public request and treat it as a verifier result. Backends must know which data is established by authoritative components and which checks must still run locally.

### 11.4. Caching only within defined limits

If caching an event's evaluation result, cache TTL must not exceed the operation window, parent grant lifetime, or relevant token expiration. The same event might satisfy operation A while being too old for operation B; cache keys must reflect full policy and context.

Caches must also account for revocations and version changes. A result that was "fresh and valid" ten seconds ago may be unusable after a reset. For operations requiring current state, use an authoritative source or equivalent coordination at the execution point.

Self-contained tokens verified offline can provide signed timestamps and contexts, yet cannot by themselves reveal whether the account's session was just revoked or policy changed. Evidence freshness and security-state freshness are two issues that must be solved separately.

### 11.5. Queues do not preserve freshness slots

A sensitive command enqueued before the window closes is not guaranteed to be permitted for execution later. It must be defined where final authorization is decided and where changes are applied.

If policy requires evidence to still be fresh at mutation time, workers must recheck or use an authorization design with clear semantics. A timestamp showing the command entered the queue before the deadline does not waive that condition. For services with separate databases, checking in one place and writing in another also requires evaluating consistency gaps; an event bus does not automatically create cross-system atomic transactions.

## 12. User experience and abuse prevention

### 12.1. Prompting for reauthentication at the right time

Do not force users to fill out a long form only to tell them their evidence is too old, if the application can detect it early and prepare the verification flow. However, early guidance checks do not replace rechecking at write time.

A message might read:

```text
To change your recovery information, you need to reauthenticate.
This step helps protect your account while your login session remains open.
After verifying, please review and confirm the change you want to make.
```

If the regular session remains valid, it is not necessary to log out completely just because an event expired for one operation. That specific operation can be paused and routed to reauthentication, unless risk events demand terminating the session.

### 12.2. Reducing friction without extending timestamps

Non-sensitive drafts and checked navigation targets may be preserved while the user reauthenticates. Upon return, verify the pending payload and check permissions before executing.

Do not automatically resubmit a sensitive change just upon returning from a callback if the user has not confirmed the payload required by policy. Also do not copy `reauthenticated` state from the client to skip verification.

If too many users time out before finishing, measure step durations, accessibility, IdP latency, and redundant prompts. Adjust the flow or policy with proper review; never adjust timestamps to current time to make success metrics look better.

### 12.3. Controlling challenge initiation and evidence attempts

Reauthentication endpoints still require appropriate rate limits and attempt caps. Someone holding a session could attempt brute force or send repeated pushes to harass the account owner. Having a session does not make every challenge request harmless.

Distinguish anti-abuse limits, challenge lifetimes, and post-verification windows. Challenge expiration must not automatically reset failed-attempt counters to zero on each new challenge if that enables unlimited guessing.

Do not ask users to send passwords, seeds, or recovery codes over support chats to "authenticate recently". Evidence must go through verifiers and workflows designed for that purpose.

### 12.4. When continuation is impossible

If the user has lost all methods, messages must guide them to an allowed recovery workflow. If business permissions are lacking, explain the outcome appropriately instead of continuing to prompt for MFA. If provider evidence lacks sufficiently trustworthy timestamps, do not trap the user in an infinite login loop with no resolution path.

Internal error details should suffice for operations, while public messages should not leak account security configuration or methods not yet permitted to be shown.

## 13. Common mistakes and operational data

### 13.1. Comparison table

| Mistake | Why wrong? | Mitigation |
| --- | --- | --- |
| Treating last activity as authentication timestamp | Activity can come from polling or a stolen session | Use verified verifier events |
| Treating new token issuance time as freshness | Tokens can be based on old authentication | Preserve the appropriate original authentication timestamp |
| Storing a single `recently_authenticated` flag | Lacks age, method, principal, or scope | Store event with context and evaluate per operation |
| Checking only that evidence is within a few minutes | Evidence may have wrong principal or lack strength | Evaluate dimensions independently |
| Setting a new timestamp when multi-step MFA finishes | Makes stale components appear artificially fresh | Retain timestamps of required components |
| Letting pre-reset events continue under a new version | Ignores context-invalidating events | Verify current versions and bindings |
| Checking only at the start of a request | Can expire while waiting for processing | Check at the sensitive decision point |
| Sub-grant expiring later than still-required evidence | Unintentionally extends window | Bind expiration to parent grants and chosen semantics |
| Changing operation content after confirmation | Freshness does not prove consent to new content | Bind single-use grants to approved operation/version when needed |
| Downgrading methods when the user lacks MFA | Turns recovery into a control bypass | Route to recovery workflow with its own policy |

### 13.2. Auditing freshness decisions

An audit event can include account reference, session context, authentication event, operation type, policy version, decision time, evidence age or deadline, outcome, and reason code.

Distinguish reasons such as `MISSING_EVENT`, `TOO_OLD`, `METHOD_NOT_ACCEPTED`, `SUBJECT_MISMATCH`, `SECURITY_CONTEXT_CHANGED`, and `ACTION_GRANT_CONSUMED`. These codes prevent fixing one issue by expanding time windows for every case.

Do not log credentials, TOTP codes, bearer tokens, session secrets, or sensitive recovery data content. Event references must suffice for investigation without becoming reusable authentication material.

### 13.3. Useful metrics

- Rate of operations requiring reauthentication, broken down by cause rather than endpoint alone.
- Time from challenge start to verification, and from verification to change decision.
- Rate blocked due to staleness right before write, to detect abnormal latency flows.
- Rate of principal or context mismatches during IdP authentication.
- Number of pre-reset/revocation events attempted for reuse after security changes.
- Number of refreshes or rotations corrupting authentication timestamps in integration data.
- Rate of repeated uncompletable challenges because users lost methods or the IdP did not meet requirements.

When reviewing these metrics, keep evidence age, security-state freshness, and transaction processing time separate. Three different quantities can trigger the same reauthentication prompt, yet require different design changes to resolve properly.
