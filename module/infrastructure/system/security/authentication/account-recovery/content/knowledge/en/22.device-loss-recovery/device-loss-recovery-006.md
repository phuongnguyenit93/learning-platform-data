# Remote sign out action — Signing out remotely during device loss

## 1. Objective and scope

A user loses their phone yet can still sign in on a computer. They choose "Sign out lost phone." If the system only deletes cookies on the computer or sends a push notification asking the phone to sign itself out, access privileges on the lost device may remain intact.

**Remote sign out** is the action of invalidating session privileges within a chosen scope through server-side control points. Results must be evaluated by whether sessions and tokens can continue to be used, not merely by whether the UI displayed a success message.

This lesson belongs to the **Device Loss Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, within designing secure account recovery when users lose passwords, MFA, passkeys, or authentication devices. The focus is revoking access privileges upon device loss, coordinating with recovery flows, and reducing the ability of whoever holds the device to continue using the account.

After this lesson, learners can:

- Define the exact scope of remote sign out: one session, a session group, or all existing sessions.
- Distinguish revoking sessions, refresh tokens, access tokens, and authenticators.
- Design operations with authorization checks, replay protection, and consistency with concurrent refreshes.
- Handle limitations of JWTs, caches, WebSockets, and federated sign-in via identity providers.
- Define completion criteria, accurate status messaging, and operational evidence to retain.

The APIs, schemas, state names, and mechanisms in this lesson are reference designs. They must be adapted to the architecture and practical capabilities of the authorization server, identity provider, and resource servers.

## 2. Which privileges does remote sign out affect?

### 2.1. Inventorying components holding privileges

| Component | Privilege or function | What to clarify during remote sign out |
| --- | --- | --- |
| Application session | Maintains user's authenticated state | Where can the server mark it invalid and enforce it? |
| Cookie holding session handle | Helps the browser resend session reference | Does deleting it on the current browser affect other devices? |
| Refresh token | Can request new access tokens per grant | Revoke only the current token or the entire family/grant in scope? |
| Access token | Permits API calls within lifetime and scope | How do resource servers learn about revocation? |
| Remembered-device token | May reduce or skip a later authentication step | Is it within scope to revoke upon device loss? |
| SSO session at identity provider | Can create new sessions in applications | Has app sign-out handled this session yet? |
| Long-lived connections | Maintains WebSocket, stream, or interactive channel | Are they closed or re-checked for privileges after revocation? |
| Passkeys, TOTP, keys, or other credentials | Can allow signing back in | Do they need suspension or revocation via a separate authenticator flow? |

One device can hold multiple components simultaneously. Revoking a refresh token does not prove access tokens have lost effect. Revoking an app session also does not automatically invalidate passkeys or SSO sessions still on that device.

### 2.2. Distinguishing related actions

| Action | Direct outcome | Limitations |
| --- | --- | --- |
| Local sign out | Client stops holding or sending current session credentials per design | Does not prove token or session copies on other devices were revoked |
| Remote sign out | Server stops accepting selected session privileges | Does not automatically erase data stored offline on the device |
| Authenticator revocation | Credential cannot be used to authenticate under new state | Previously issued sessions need separate policy |
| Password change | Replaces password-type login secret | Does not by default revoke all sessions, tokens, or passkeys |
| Remote device lock or wipe | Device management effect per platform capability | A different action from signing out of an application account |
| Account recovery | Re-establishes privileges via recovery evidence and policy | May include remote sign out yet has broader scope |

If whoever holds the device still has a valid credential or SSO session sufficient to sign back in, a new session can be created after the old session is revoked. Remote sign out handles session privileges; lost-device workflows must also evaluate affected credentials and new-session creation paths.

### 2.3. An offline device is no reason to delay revocation

The server can revoke privileges even while the lost device is powered off or unreachable by push notifications. When the device reconnects, requests relying on revoked privileges must be handled according to the new state.

The phone may still display cached data while offline. That does not prove the API still permits access, yet it also shows server sign out cannot delete all data copies. The UI should express scope accurately rather than promising all information on the device was deleted.

## 3. Choosing scope and identifying revocation targets

### 3.1. Common scopes

| Illustrative scope | Meaning to disclose | Risks to control |
| --- | --- | --- |
| `CURRENT_SESSION` | Ends the session performing the action | Do not confuse with signing out a lost device |
| `TARGET_SESSION` | Revokes one server-identified session | One device may still have other sessions |
| `TARGET_SESSION_GROUP` | Revokes a group of sessions per managed registration link | Do not infer groups solely from machine name or user agent |
| `ALL_EXISTING_SESSIONS` | Revokes the account's session set at a defined boundary | Must define concurrently created sessions and SSO privileges |
| `ALL_EXCEPT_CURRENT` | Revokes session set per policy, keeping approved current session | Kept session may also be suspicious or lack trust level |

Clearly define the boundary of "all." In one design, it may mean all sessions of the application; in another, all clients and SSO sessions the system has authority to orchestrate. Do not use the same label for two different levels of guarantee.

If keeping the current session, the server identifies the kept session from the authenticated context. Do not trust an arbitrary `keep_session_id` sent by the client to exempt it from revocation. When the current session itself is the target being revoked, the response flow must handle losing continuation authority without automatically restoring that session.

### 3.2. Device labels only help users choose

Session lists can display browser, device type, recent activity time, and approximate location. This is recognition-aid info, not certain proof of a physical device or who holds it.

User agents can collide or be altered; IPs can be shared networks; device names can be set by users. Do not let a string like `deviceName=My Phone` determine which tokens to revoke.

On the backend, use server-controlled session references or registration groups. Relationships among sessions, refresh families, clients, and device registrations must be created via grounded workflows. Do not assume all synced passkeys on the same account belong to a single distinct device.

### 3.3. Defining the target set before execution

For bulk operations, clear rules are needed for concurrently created sessions:

- Revoking a session set snapshotted at decision time may miss sessions created right after.
- Using an account security version can invalidate privileges under old versions, yet privilege check points and token issuance points must enforce that version.
- If keeping one session, a mechanism is needed to migrate or exempt that exact approved session, without creating a broad exception for every token of the same device.
- Revoking existing sessions does not mean forbidding new logins with still-valid credentials. Blocking that path requires a separate decision and action.

The reference model in this lesson stores the target set or rule with the operation, while specifying how to handle pending privileges spawned from revoked sessions.

## 4. Who is permitted to perform remote sign out?

### 4.1. Checking authorization from a trusted context

Typically, a user signed in from a still-safe device opens session management and picks sessions to revoke. The server retrieves the actor's account, tenant, and permissions from the authenticated context, then verifies targets fall within permitted scope.

Do not accept an `account_id` in the body as grounds to sign out that account. Knowing a session ID also does not grant authority to revoke or read session metadata. Support staff or admins need role-based permissions, organizational scope, and explicit grounds for action.

For broad-impact operations or sessions showing suspicious signs, re-authentication may be required per policy. If the device holding MFA is lost, a suitable alternative path must exist; do not create a dead end by allowing confirmation only through the lost device itself.

### 4.2. Separating containment from issuing new credentials

A limited recovery privilege can be designed solely for reporting loss or revoking identified sessions. The evidence level for containment needs its own policy, balancing ongoing access risk against the risk of others triggering mass sign-outs.

This privilege does not automatically allow reading broad personal data, changing email, removing MFA, adding passkeys, or issuing full login sessions. The system must not turn "allowed signing out lost device" into "sufficiently verified for all recovery actions."

An unauthenticated person who only enters an email or phone number must not directly command signing out all sessions. If reports are accepted from such channels, treat them as information to process through a controlled workflow.

### 4.3. Preventing forged requests and abuse

- Use state-changing operations via an appropriate method; do not allow opening a GET link to revoke sessions.
- With cookie authentication, apply CSRF protections and request checks per application design.
- Rate-limit frequency, scope, and target count to prevent mass disruption.
- Idempotency must bind to actor, account, and action payload; do not use keys to bypass authorization.
- Support actions, session list accesses, and revocation commands require task-based auditing.

Do not require the lost device to tap confirm before allowing the server to revoke its privileges. Whoever holds the device should not have veto power over containment measures executed by the account owner or authoritative actor.

## 5. Operation contract and result states

### 5.1. Application-level API example

This is an illustrative product endpoint, not a standard OAuth revocation endpoint:

```http
POST /v1/account/sessions/session_example_42/revoke
Content-Type: application/json
Idempotency-Key: operation_example_73

{
  "scope": "TARGET_SESSION",
  "reason": "DEVICE_LOST"
}
```

The request still requires an authenticated context or appropriate recovery authority and request protection per the mechanism in use. The target session is looked up server-side and ownership verified. The ID in the example is only a label; it contains no cookies, access tokens, or refresh tokens.

If execution requires asynchronous coordination, the response may look like:

```json
{
  "operation_id": "op_example_73",
  "status": "ENFORCING",
  "scope": "TARGET_SESSION",
  "target_ref": "session_example_42",
  "authority_revoked_at": "2026-11-23T10:00:01Z",
  "required_components": [
    "session-authority",
    "api-enforcement",
    "refresh-authority",
    "live-connection-control"
  ],
  "pending_components": [
    "live-connection-control"
  ]
}
```

`authority_revoked_at` is when the authoritative source recorded the revocation. It does not prove every enforcement point has applied it. Component lists must reflect the real architecture, not symbolic names treated as proof of control.

### 5.2. States must have verifiable meaning

| Illustrative state | Meaning |
| --- | --- |
| `ACCEPTED` | Command authorized and durably stored; does not assert yet revoked |
| `ENFORCING` | Started or effective at source, remaining enforcement conditions pending |
| `COMPLETED` | Mandatory revocation conditions within declared scope achieved |
| `PARTIAL` | Partially achieved, remaining components or scope not yet guaranteed |
| `FAILED` | Prerequisites to execute command unmet; need to know what occurred if anything |

A push "sent" callback is insufficient to transition to `COMPLETED`. Conversely, a device failing to send an ACK does not mean server revocation failed if enforcement points reject old privileges per contract.

HTTP `202` fits when the system has only accepted asynchronous processing. A synchronous API may return an already-effective result, yet content and status must reflect real conditions. Progress-viewing endpoints also need authorization; knowing an operation ID must not allow reading someone else's revocation record.

RFC 7009 specifies that the token revocation endpoint may return HTTP `200` both when a token is revoked and when the submitted token is invalid; it also notes possible propagation delay. Therefore, responses from that endpoint must be understood within the token scope and authorization server policy. See [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html).

## 6. Server-side enforcement mechanisms

### 6.1. Stateful sessions

For a session handle pointing to a server record, a simple design stores `status`, `revoked_at`, version, and reason. Every request authentication must verify the session is still active, matches the right account, and has not exceeded time conditions.

```text
session_ref: app_session_example_42
account_ref: acct_example
status: REVOKED
revoked_at: 2026-11-23T10:00:01Z
revocation_operation_ref: op_example_73
session_version: 4
```

Cookies on the lost device may remain intact, yet the server no longer accepts them. Cookie-deletion instructions can be sent when the client reconnects to clean up UX, as a supplementary step.

If sessions are cached, invalidation or cache-age limits are needed to meet revocation requirements. Reading an old `ACTIVE` entry from cache is no valid reason to claim immediate enforcement everywhere.

Do not delete revocation records too early and allow an old privilege to be interpreted as valid. In a session-lookup model, missing sessions must have clear authentication behavior, typically rejection; do not automatically create a new session from an unfamiliar cookie.

### 6.2. Self-contained access tokens and JWTs

Validating a JWT's signature, issuer, audience, and expiration only confirms the token matches those conditions. If the token is unexpired, the user clicking sign out does not invalidate the signature.

Enforcement options include:

| Option | How it supports revocation | What must be accounted for |
| --- | --- | --- |
| Lookup session state tied to token | Token carries session ref; API checks corresponding state | Latency, availability, and caching of the lookup |
| Session version | Token accepted only while version matches | Token-issuing and checking points must share rules |
| Account security version | Changes version so old-generation privileges become invalid | May affect whole account; do not use arbitrarily for single-session revocation |
| Revocation list by token ID | Rejects specific tokens before expiration | Needs proper IDs, data protection, and retaining revocation marks long enough |
| Short-lived access token, block refresh | Old privileges expire as tokens age out | Residual usage window exists; must not promise instant effect |
| Reference token and source lookup | Resource server checks state instead of only reading self-contained token | Check results still need cache and source-outage rules |

Options can be combined. What matters is accurately describing guarantees and measuring how long old privileges remain accepted. Do not choose "stateless JWT" while simultaneously promising immediate invalidation of all access tokens without additional enforcement points.

If using a revocation list, retain state until affected tokens can no longer be accepted, including clock skew rules and effective lifetimes. With versioning, do not roll back to old versions or reuse identifiers in ways that make old tokens valid again.

### 6.3. Refresh tokens and token families

Refresh tokens on the lost device are a path to request further privileges. Revoking an access token while leaving the refresh path active may cause only a brief interruption.

When using refresh rotation, link token generations to their family or grant and originating session. Remote sign out within a session's scope must revoke the exact family or grant set belonging to that session per policy, including child tokens issued before the revocation command was recorded.

RFC 9700 describes rotation and sender-constrained refresh tokens as replay countermeasures for public clients, while allowing authorization servers to revoke refresh tokens on security events such as logout. This does not mean every provider automatically revokes under the exact same policy. See [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html).

Sender-constrained tokens restrict token use where the corresponding key is absent. If whoever holds the lost device can still use both the token and key on the device, that binding does not replace remote revocation. Rotation is also not by itself a sign-out command; it requires enforced family state and revocation rules.

### 6.4. Privileges capable of regenerating sessions

Inventory remembered-device tokens, pending authorization codes awaiting exchange, incomplete login flows, and grants linked to the target session. If a privilege created before revocation can still issue new sessions or tokens afterwards, it can create an escape path outside intended scope.

Token issuance points must check the state of the related session/grant or security version. Do not let refresh create an unrelated session ID that accidentally bypasses revocation of the originating session.

Long-lived credentials such as passwords, passkeys, or API keys are assessed within their own scopes. Remote sign out does not by default delete all credentials; device loss reporting may require additionally suspending credentials on the device per evidence and policy.

## 7. Workflow and concurrency handling

### 7.1. Reference flow

```mermaid
sequenceDiagram
    participant U as Still-safe device
    participant API as Session Management
    participant S as Privilege State Source
    participant W as Orchestration Worker
    participant R as API & Connection Enforcement
    participant L as Lost device
    U->>API: Select session and send revoke command
    API->>API: Verify actor, scope, and authority
    API->>S: Record revocation, block refresh, store operation and outbox
    S-->>API: Commit succeeded
    API-->>U: Actual operation status
    S->>W: Durable revocation event
    W->>R: Invalidate caches and related privileges
    R->>R: Close or restrict long-lived connections
    W->>S: Record enforcement results and reconcile
    L->>R: Call API with old privileges
    R-->>L: Reject per revocation state
    L->>S: Request refresh with old privileges
    S-->>L: Reject issuing new privileges
    U->>API: Check progress if permitted
    API-->>U: COMPLETED or missing status
```

The lost device does not need to receive a command or send an ACK for the server to stop accepting old privileges. Push can help clients clean up UI, yet does not replace controls at the source and resource servers.

### 7.2. Pseudocode for recording revocation

Assume session state, refresh family, and operation can update within the same transaction boundary. If they reside in different providers, orchestration and reconciliation are needed rather than assuming a DB transaction spans every API.

```text
remoteSignOut(actorContext, command, idempotencyKey):
    requireProtectedStateChangingRequest()
    validateCommandShapeAndAllowedScope(command)

    begin transaction
        actor = resolveTrustedActor(actorContext)
        target = loadTargetInActorAuthorizedScope(command.targetRef)
        authorizeRemoteSignOut(actor, target, command.scope)
        requireAppropriateFreshEvidenceWhenPolicyDemands(actor, command)

        existing = findOperationForActorAndKey(actor, idempotencyKey)
        if existing exists:
            assertSameAuthorizedCommand(existing, command)
            return existing.publicResultWithoutSecrets

        roots = lockSessionAndGrantRootsInConsistentOrder(target)
        recheckOwnershipScopeAndCurrentState(actor, roots, command)

        operation = createOperationWithExactTargetDefinition(command)
        markTargetSessionRootsRevoked(roots, operation)
        revokeRefreshFamiliesAndPendingRightsInApprovedScope(roots)
        applyAccountEpochOnlyIfRequestedScopeRequiresIt(command)
        recordRequiredEnforcementTargets(operation)
        appendOutboxRevocationEvent(operation, roots)
        setOperationStatusFromActualLocalResult(operation)
    commit

    dispatchOrScheduleRequiredEnforcement(operation)
    return currentAuthorizedOperationResult(operation)
```

Verify authorization before returning idempotent results so others cannot use a key to read the account owner's operation. Same key with a different target or scope must be handled as a conflict per contract, not silently apply the old result.

Updating state and outbox in the same transaction avoids cases where revocation committed yet orchestration events were lost because the process stopped right afterwards. Consumers deduplicate by event ID and operation; there is no need to assume exactly-once event delivery.

### 7.3. Race between refresh and revocation

Suppose refresh token `R1` creates `R2` while the user revokes the session:

| Actual ordering | Risk if poorly designed | What to guarantee |
| --- | --- | --- |
| Refresh commits before revocation | Only `R1` revoked, `R2` missed | Revoke related family/grant or root, not just the initially observed token value |
| Revocation commits before refresh | Refresh still reads stale state and issues token | Check authoritative state and synchronize at issuance point |
| Both operations see same stale snapshot | Both commit inconsistent results | Locking, version control, or suitable consistency mechanism |
| Access token issued before revocation | API still accepts token even though refresh blocked | Access token enforcement points apply published revocation mechanism |

Privilege-issuing and revoking endpoints need the same concurrency rule, such as locking roots in a consistent order or conditional updates by version. Placing locks only in the logout endpoint without matching checks in refresh does not solve the race.

If refresh issued a token before revocation committed, the token must still carry a link to the revoked root or be blocked via the appropriate mechanism. Do not let late-arriving events mark a revoked family active again.

### 7.4. Requests already authorized before revocation time

Remote sign out does not automatically undo an already-completed action. A request may have been authenticated and executing business logic when the revocation command arrived.

Define a guaranteed cutoff point: from what time or condition onward **new authorization decisions** based on the old session must be rejected. For long-running sensitive operations, re-checking privileges before critical commit steps or using business-specific cancellation mechanisms may be necessary.

A data response reaching the client after revocation time is not enough to conclude every mechanism failed; check when the request was authorized and what the in-flight handling contract specifies. Conversely, do not use "in-flight request" as an excuse to legitimize APIs continuing to grant new privileges indefinitely after revocation.

## 8. Caches, long-lived connections, and propagation latency

### 8.1. Timing model to observe

```text
T0: Authorized actor submits command
T1: Authoritative source commits revocation state
T2: Mandatory enforcement points apply per contract
T3: Client receives error response or UI updates
```

`T3` depends on whether the device is connected and makes requests. It should not be a mandatory condition for completing server-side revocation. The `T2 - T1` interval is the key portion when evaluating enforcement latency in distributed systems.

The design needs grounded timing targets, measurement methods, and behavior when targets are exceeded. Do not use an illustrative number as a universal standard for every system. If access tokens only lose privileges upon expiration, place that window in published guarantees rather than calling it instantaneous.

### 8.2. Caches need both invalidation and recovery mechanisms

Invalidation events are fast yet can suffer disconnects, delays, or processing errors. Caches also need age limits and appropriate reconciliation mechanisms. Consumers process versions or ordering so an older event does not restore `ACTIVE` state after `REVOKED`.

When the state-check source is unavailable, rules can differ by operation sensitivity. Clearly design fail-closed, restricted, or bounded-cache behavior within an assessed limit; do not let an exception accidentally turn into allowing every request.

One cannot simultaneously default to accepting stale state indefinitely on disconnect and promise instant revocation at every point. Availability limits and safety guarantees must appear in operational state and result reporting.

### 8.3. WebSockets, streams, and background jobs

If privileges are checked only when opening a WebSocket, an open connection can continue receiving data after logout. Registering connections by session, handling revocation events, closing connections, and re-checking privileges at operations or suitable intervals may be needed.

Apply the same thinking to data-download streams, realtime channels, and jobs running on the user's behalf. Background jobs may carry independent authority or already-approved business decisions; classify clearly rather than canceling or keeping all solely from the label "user's job."

For streams that already sent data off the server, logout cannot recall those bytes. Controls must focus on authority to continue streaming data and business decisions after the effective time.

### 8.4. Do not complete based on meaningless ACKs

A worker receiving an event does not prove every resource server stopped accepting tokens. A closed connection also does not prove refresh is blocked. Choose enforcement evidence by mechanism: source state, enforcement version, cache state, reconciliation outcomes, and appropriate integration checks.

If the architecture cannot confirm down to every component, define guarantees based on token/cache age limits and verified mechanisms. Do not invent an `all_devices_logged_out=true` field to mask unknowns.

## 9. Sign out in federated systems and SSO

### 9.1. App sessions and identity provider sessions differ

A user may have signed out of app A while the browser on the lost device still holds a session at the identity provider. Upon reopening the app, SSO may create a new session without requiring the user to re-enter their password. Revoking app A's session alone does not remove that path.

Determine whether the action applies only to the app, to an SSO session, or to the entire scope the system can orchestrate. An app should not report having signed out all services when it only has authority to terminate a local session.

For suspected compromise, combining ending sessions at the authentication source, revoking appropriate grants, and assessing affected authenticators may be required. Do not rely on the lost device itself walking through a logout redirect chain to achieve containment.

### 9.2. Back-channel logout

OpenID Connect Back-Channel Logout uses messages from an OpenID Provider to a Relying Party over a server channel to request ending corresponding sessions. Logout Tokens must be validated per specification; do not treat any JWT with a `sub` field as a valid logout command. See [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html).

When integrating, verify requirements for signature, algorithm, issuer, audience, timestamps, event type, and required claims of the applicable spec version. Map identifiers by exact issuer and subject or session; an `sid` from one issuer is not a global session ID across all providers.

Per specification, a Logout Token contains `sub`, `sid`, or both; when `sid` is absent, scope targets sessions of the user identified by issuer and subject at the RP. Therefore, do not drop or substitute claims during mapping in a way that turns a per-session command into an account-wide command.

### 9.3. Do not equate SSO logout with all OAuth tokens

OAuth grants can have different lifecycles and policies from browser sessions. Specifically check which grants, refresh tokens, and access tokens are affected by a given logout type. Do not assume a logout notification invalidates all `offline_access` privileges, API keys, or authorized grants.

When those privileges must be revoked due to device loss, include them in the authorized plan and invoke mechanisms at the right authoritative sources. If an external component has not finished, record the pending part or guarantee limit; do not treat one application's success response as proof for the entire SSO federation.

## 10. Notifications and user experience

### 10.1. Show users the exact target and impact

Before submitting the command, display understandable scope: which sessions are selected, whether the action affects the current session, and whether it includes other apps. Machine names, IPs, or approximate locations are only recognition hints; avoid presenting them as verified hardware identities.

If a button actually revokes only one session, use appropriate wording such as "Sign out this session." If the product has a reliable mechanism to group sessions of one device registration, explain that group scope. Do not promise signing out all apps on a phone merely because a row with a phone icon was selected.

### 10.2. Notifications matching actual state

| State | Appropriate message example |
| --- | --- |
| Command accepted | "Session sign-out request received. The system is revoking access privileges." |
| Source revoked, propagating | "Session invalidated at authentication system. Some access points are still updating." |
| Completed within app scope | "Selected session privileges in this app have been revoked within the displayed scope." |
| Full scope not yet guaranteed | "Partially revoked. Pending components are listed in progress." |
| Unable to execute | "Unable to complete request yet. You may retry or proceed through official support." |

Messaging must match the guarantees the product actually provides, including access token or cache windows if still present. Do not display "device is safe" or "data erased" when only session privileges were blocked.

If the very session submitting the command was revoked, do not preserve old privileges merely to keep polling. The UI can conclude based on the received result, guide re-login, or provide a separately designed scoped status-viewing mechanism. Do not silently create a new full session to replace the session just revoked.

### 10.3. Independent security notifications

Send notifications of the action via an established and still-policy-appropriate channel, not solely to the lost device. Content can include timestamp, scope, and instructions to report if the user does not recognize the action; do not attach cookies, tokens, or links enabling unconditional restoration of old sessions.

A push notification to the lost device can be a client state-update step, yet is not proof the legitimate user was notified. When suspecting someone else holds the device, limit sensitive content in notifications per product policy.

If the user finds the device, require signing back in via the appropriate flow. There must be no "undo" button making old tokens or sessions active again simply because an operation was canceled or a notification opened.

## 11. Audit and operational metrics

### 11.1. Milestones to record

| Illustrative event | Content to explain |
| --- | --- |
| `remote_signout.requested` | Who requested, from which context, which targets and scope |
| `remote_signout.authorized` | Authority grounds, policy, and satisfied authentication requirements |
| `remote_signout.authority_committed` | At which source revocation state became durable |
| `remote_signout.enforcement_reported` | Which components enforced, based on what kind of evidence |
| `remote_signout.completed` | Which mandatory conditions in scope were achieved |
| `remote_signout.partial` / `failed` | What succeeded, what is missing, and handling plan |
| `session.use_rejected` | In which context privileges were rejected due to revocation |
| `refresh.use_rejected` | Family or grant no longer permitted to issue privileges |

Common fields can include event ID, operation ID, actor reference, account and tenant reference, internal session reference, scope, policy version, occurrence time, and collection time. For support or admin actions, also record appropriate task or ticket and authority used.

**Session references used for audit must be separated from secret values usable for access.** Do not log real session cookies, bearer tokens, refresh tokens, OTPs, or recovery codes. Operation IDs must also not be treated as permission to read any account's progress.

Retain audits after revocation for investigation; do not delete trails simply because active sessions were deleted. Retention duration and read permissions must fit purpose, covering exports and backups. Device metadata, location, or network addresses may still constitute personal data requiring restriction.

### 11.2. Metrics must be defined precisely

| Metric | Meaning in reference model | Limitations |
| --- | --- | --- |
| Command intake to source commit time | `authority_committed_at - accepted_at` | Does not yet reflect all enforcement points |
| Enforcement latency | `required_enforcement_at - authority_committed_at` | Meaningful only with clear enforcement criteria and sufficiently reliable clocks |
| Completion rate | Completed operations / operations with sufficient observation time in cohort | Do not count every retry request as a new operation |
| Operations pending past target | Operations not meeting criteria after policy window | Must group by failure source and scope |
| Old-privilege uses rejected | Rejection counts linked to revoked roots | Shows usage attempts occurred, does not prove no other gaps exist |
| New-issuance decisions after cutoff | Cases still accepting old roots outside contract | Must compare authorization time, not just response return time |
| Orchestration error rate | Operations hitting component errors / operations in that scope | Do not lump devices missing push with server revocation failures |

A cohort is the set of operations started in the same interval with sufficient observation time. Deduplicate replays, retry requests, and late events to avoid miscounting.

Reconcile against source state and appropriate independent integration checks. Dashboards relying entirely on `completed` events emitted by workers themselves do not prove APIs stopped accepting tokens. Absence of requests from a lost device after logout also does not prove revocation was enforced.

### 11.3. Error handling must not revive old privileges

If the source committed revocation yet a consumer failed, retain revocation state and retry orchestration per policy. Do not roll back the session to `ACTIVE` merely to stay consistent with a slow-updating component.

If state has not yet been recorded at the source, reflect clearly that revocation is not yet effective at that source. A queued command can be considered accepted, yet is insufficient to announce privileges have been invalidated.

Retries need backoff, resource limits, idempotency, and alerts when exceeding targets. Incident handlers need to know what already occurred to continue safely rather than issuing a new command with an unexpectedly broader scope.

## 12. Two practical examples

### 12.1. Phone lost while keeping a sufficiently trusted laptop

Lan loses her phone, which has a mobile app and a browser session. Her laptop still has a session Lan controls and Lan has a suitable independent re-authentication method. The system has clear enough registration linkage to list both phone sessions, though command scope belongs only to this product.

1. Lan opens session management, checks hint info, and selects the exact session set to revoke.
2. The server verifies authority and requires re-authentication per policy. The laptop session is kept only if policy permits and the server identifies it.
3. The state source marks both session roots revoked, closes related refresh families, and records the operation and outbox.
4. Gateway and resource servers apply the new state per privilege check mechanisms. Realtime channels tied to those sessions are closed or restricted.
5. When mandatory enforcement conditions are met, the operation transitions to `COMPLETED`. The phone may remain offline and not yet show a login screen.
6. Lan receives notifications via an appropriate channel. The system guides evaluating credentials still on the phone and SSO sessions if they lie outside the just-handled scope.

The accurate conclusion is that selected session privileges in the product were revoked per contract. It cannot yet be concluded that all credentials on the phone were deleted, all other apps signed out, or offline data disappeared.

### 12.2. Refresh blocked yet API still accepts JWT

A system issues access tokens valid until 10:10. The user requests remote sign out at 10:00. The source blocks refresh at 10:00:01, yet an API only verifies token signature and expiration, without reading session state.

| Observation | Interpretation |
| --- | --- |
| Refresh at 10:00:02 rejected | Path to issue new tokens via refresh is blocked |
| API accepts old token at 10:01 | Old access token remains valid at that API |
| Client disconnects at 10:02 | Does not mean the API enforced revocation |
| Token expires at 10:10 | Old-privilege window can extend until expiry per actual check mechanism |

If the product only commits that old privileges expire when access tokens expire with no new privilege-issuance path in scope, the UI must display that guarantee. If the product requires blocking earlier, the current design fails; state checks, versioning, revocation lists, or equivalent mechanisms must be added.

Do not fix the conclusion by logging "logout success." Also do not assume rotating the system-wide signing key is suitable for signing out one session: that action has massive blast radius and does not replace per-object revocation models.

## 13. Remote sign out test matrix

Execute with controlled accounts, sessions, and integrations. The scenarios below are a behavioral verification plan, not proof a specific system already satisfies them.

| Scenario | Outcome to achieve |
| --- | --- |
| Actor passes session ID of another account or tenant | Cannot read or revoke outside permitted scope |
| Request lacks authentication or appropriate recovery privilege | Does not turn claim into account sign-out command |
| Opening GET link or scanner hitting notification | Does not automatically revoke or restore sessions |
| Cross-origin forged cookie request | CSRF protection and request policy enforced |
| Resending same key and same command | Does not expand scope or repeat effects outside contract |
| Same key but changed target or scope | Conflict handled; does not silently reuse old result |
| Lost device powered off or misses push | Server still revokes and rejects old privileges per contract |
| Deleting cookies only on commanding device | Not treated as having remotely signed out another device |
| Presenting revoked session cookie from another copy | Rejected at session authentication point |
| Refresh and logout run concurrently | Child tokens do not escape revoked root/family |
| Using old and new generation refresh tokens | Privileges within revoked family/grant create no new privileges |
| Using unexpired old access token | Handled per published mechanism and time limit |
| One node holds stale cache or misses event | Bounded and recovers per contract; does not report false completion |
| Consumer receives duplicate or out-of-order events | Does not recreate active state or record wrong result |
| WebSocket open prior to logout | Does not continue receiving privileges or data outside contract |
| Business request authorized before cutoff | Handled per in-flight rules, not confused with post-revocation decisions |
| SSO session still active and client tries re-login | Behavior matches scope; does not claim SSO handled if unexecuted |
| Logout Token has invalid signature, issuer, audience, or context | Does not become valid revocation command |
| Command for one `sid` mapped to all sessions | Detected and prevented from erroneous scope expansion |
| All-sessions branch with concurrent login or token issuance | Enforces defined target set boundary and version |
| Source revoked yet external component fails | Status and retries preserve partial success, do not re-enable old privileges |
| Commanding session itself is in revoked set | Does not auto-recreate privileges just to keep UI running |
| Lost device found and app reopened | Requires appropriate login flow; old tokens not auto-restored |
| Logs, traces, or dead-letter queues record real tokens | Detected and remediated against data leaks, replaced with suitable references |

Test evidence must record environment, version, scope, timestamp, and operation ID. Cross-check session authority, token issuance, resource servers, long-lived connections, and in-contract integrations. A UI success message or a single endpoint unit test does not cover the full mechanism.

## 14. Common design mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Only sending push asking client to self-logout | Device may be offline or uncooperative | Revoke at server source and enforcement points |
| Deleting cookies on the current machine | Does not affect privileges on target device | Identify exact session or privilege group on backend |
| Revoking only one visible refresh token | Child tokens or related grants may remain valid | Manage roots/families and revocation scope |
| Assuming JWT expires when clicking logout | Signature and expiry do not change from UI actions | Add revocation mechanism or clearly disclose residual validity window |
| Checking authorization only when opening WebSocket | Existing connection can continue streaming data | Bind connections to sessions and handle revocation state |
| Using machine name or IP as revocation ID | May collide, mislead, or be spoofed | Use server-managed session/registration relationships |
| Treating app logout as system-wide SSO logout | Session at another source can regenerate privileges | Orchestrate right sources and bound claims to scope |
| Reporting complete when worker receives event | Does not prove enforcement points applied it | Define and measure mandatory enforcement criteria |
| Rolling back by re-enabling old session | Can restore privileges to whoever holds the device | Preserve revocation, handle retries, and require fresh login when appropriate |
| Using containment privilege to remove MFA or issue full session | Expands privilege beyond verification grounds | Separate scopes and policies per recovery action |

## 15. Completion criteria and limits to state explicitly

A well-designed remote sign out action must prove:

1. The actor has authority to execute that exact action for the exact account, tenant, and target set.
2. Revocation scope is clearly defined, including concurrently created sessions and privileges that can regenerate sessions.
3. Revocation state at the source is durably recorded; refresh and related privileges in scope do not continue issuing unexpected privileges.
4. Access token, session, and long-lived connection enforcement points meet published mechanisms and time limits.
5. SSO or external components are handled within exact scope; unhandled parts are not masked by global success notices.
6. Retries and local errors do not revive old privileges, expand scope, or create unauthorized new sessions.
7. Audits suffice to reconstruct the decision and revocation effectiveness without exposing tokens or unnecessary sensitive data.
8. Users understand next steps: signing back in when appropriate, assessing credentials on the lost device, and continuing account recovery if needed.

Remote sign out is effective when the system stops issuing and stops accepting old privileges within the promised scope. Device-side display state is only part of the experience; decisive proof lies in server-side privilege enforcement behavior and honestly disclosed limits.
