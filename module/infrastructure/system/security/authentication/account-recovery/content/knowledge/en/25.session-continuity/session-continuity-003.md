# Post recovery session issuance

## Scope and objectives

**Post recovery session issuance** is the process of deciding whether to issue a session after account recovery, which kind of session to issue, and based on which authentication event. It is the boundary transitioning from authority to modify authentication methods to authority to use the account.

Within the **Session Continuity** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on this boundary when a user loses a password, MFA, passkey, or authentication device. A secure recovery flow must connect risk assessment, single-use tokens, identity verification, abuse prevention, and session controls; merely changing a credential is not enough to conclude all old sessions are invalid or that the user should immediately receive full privileges.

After this lesson, learners should be able to:

- Separate recovery completion, authentication completion, and session issuance into explicit decisions.
- Choose among issuing no session, a recovery session, a restricted post-recovery session, and a standard session.
- Issue a new session after security changes have committed, with the right account, privileges, and trust level.
- Handle old session revocation, refresh tokens, retries, and distributed failures without reopening revoked access.

The state names, lifetimes, and policies in this lesson are an illustrative design of a hypothetical service. They are not default values of every framework or sufficient requirements on their own to claim compliance with an authentication assurance standard.

## 1. Completing recovery is not equivalent to being signed in

### 1.1. Three distinct events

A user clicking “Save new password” can trigger three independent events:

1. The server accepts evidence permitting a password reset.
2. The server updates the credential and the account's security state.
3. The server authenticates the user under sign-in policy and issues a session.

If step 2 succeeds, one can only assert that the credential change has been recorded. One must not assume step 3 has occurred.

OWASP recommends that after resetting a password, the user sign in via the normal mechanism rather than being automatically logged in, to avoid complicating and introducing bugs in authentication and session handling. This is an appropriate default for a password reset flow. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password)

For other recovery types, the product must still define an explicit session issuance policy. If immediate continuation into the account is desired, identify which ceremony actually satisfies authentication requirements, rather than merely adding cookie-creation code to the recovery completion endpoint.

### 1.2. Separating types of authority-bearing artifacts

| Component | What does it prove or allow? | What must it not be mistaken for |
| --- | --- | --- |
| Recovery token | Authority to perform a specific recovery step within a lifetime | Full sign-in authority |
| Recovery session | Authority to progress through permitted recovery steps | Normal business session |
| Authentication event | Result of verifying one or more authenticators in a ceremony | Authority to perform every account action |
| Internal login grant | Authority to exchange an accepted authentication result for a session, if the design uses this step | Reusable recovery token |
| Application session | Authority to maintain interaction per application policy | Fresh authentication proof on every request |
| Access token | Authority to call resources per token audience, scope, and conditions | Authority to mint a session in an arbitrary application |
| Refresh token | Authority to request a new access token under a specific grant | Proof the user just performed MFA |
| ID Token in OpenID Connect | Information about user authentication provided by the issuer to the client | Access token substitute for calling APIs |

A system does not necessarily implement every component in the table. However, each component used must have its own clear purpose and verification path.

### 1.3. A session must not have a higher trust level than the event that created it

NIST describes a session secret as created to bind user software to the session provider. A session may inherit a lower AAL, but it must not be considered higher than the authentication event that created it. [NIST SP 800-63B-4 — Session Bindings](https://pages.nist.gov/800-63-4/sp800-63b/session/#session-bindings)

Therefore, do not set `mfaCompleted=true` merely because helpdesk approved recovery. Likewise, do not treat the user's recent creation of a new passkey as independent proof that they are the original account owner. Someone wrongly granted recovery authority can also successfully enroll and use a new credential.

## 2. Choosing the session issuance outcome

A post-recovery decision should describe the actual authority granted, rather than returning only `success=true`.

| Illustrative outcome | When appropriate? | Possible privileges |
| --- | --- | --- |
| `NO_SESSION_REQUIRE_LOGIN` | Credential changed successfully, but no authentication satisfying sign-in policy has occurred | View completion notice and enter the sign-in flow |
| `RECOVERY_ONLY` | Permitted recovery steps remain incomplete | Only necessary recovery endpoints |
| `POST_RECOVERY_RESTRICTED` | Accepted authentication occurred, but post-recovery restrictions apply | A policy-permitted subset of application actions |
| `STANDARD_SESSION` | Authentication requirements met and no restrictions block this session type | Account privileges per current policy |
| `SECURITY_REVIEW_REQUIRED` | Hold exists, signs of compromise, or unresolved conditions | No business session issued; route to appropriate handling |

A `POST_RECOVERY_RESTRICTED` session is not necessarily cryptographically weak. The user may have just authenticated with a phishing-resistant passkey, yet the account remains restricted from changing recovery channels or exporting data for a period due to incident policy.

Conversely, a narrowly scoped recovery session is not a business sign-in session. Do not pass it to an API that only checks “has session” and then permits all functionality.

### 2.1. Scenario matrix

| Situation after recovery step | Appropriate decision in the example |
| --- | --- |
| Password reset via link, required MFA not yet performed | Require normal sign-in; preserve MFA requirement |
| MFA reset, new factor still awaiting verification | Continue recovery only within granted authority |
| Sufficiently authenticated with current credential, post-recovery sensitive-action cooldown remains | Issue restricted post-recovery session |
| Privileged account recovery completed without administrative authentication path | Do not issue administrative session |
| New credential verified, but account has a security hold | Do not issue business session bypassing the hold |
| Fresh authentication satisfies policy and no relevant restrictions remain | May issue standard session |

Decisions must rely on server-side state. Do not accept flags such as `recoveryDone`, `isTrustedDevice`, or `mfaVerified` from the client and use them as grounds to issue a session.

## 3. Preconditions before issuance

### 3.1. Security changes have committed

Before issuing a session based on a recovery outcome, verify:

- The recovery attempt matches the right account, tenant, and purpose.
- The replacement credential has been persisted in an appropriate state.
- The recovery token or completion grant has been consumed per policy.
- The revocation scope for old credentials/sessions has been determined and authoritative state updated.
- Post-recovery restrictions, security holds, and security versions have been recorded.

Do not issue a cookie first and then attempt to update the credential. If the transaction later rolls back, the client may hold a session representing a change that never succeeded.

Success messages must also reflect the actual outcome. For example: “Your password has been changed. Please sign in again to continue.” This statement does not promise that all federated applications have been logged out if the system cannot enforce that.

### 3.2. A valid and sufficiently fresh authentication result exists

Issuance policy must know what the user authenticated with, when, for what purpose, and against which security version. An authentication result from before the credential was replaced may no longer be suitable for creating a new post-recovery session.

If using a new sign-in ceremony, the server issues a new challenge/context and verifies via normal mechanisms. If integrating an authentication ceremony at the end of recovery, that ceremony must still meet the corresponding requirements, with clear boundaries and purpose.

Do not use “just confirmed the new factor works” to erase missing evidence at the start of recovery. Authenticating with a new credential is trustworthy only when the prior authority to attach that credential had a sound basis.

### 3.3. Current permissions and current restrictions

Roles, account status, and access permissions must be fetched from the authoritative source at issuance time. Do not copy roles from an old session, a recovery token, or a stale cache.

Authentication conditions and authorization conditions must be checked separately. Someone may authenticate successfully while the account is disabled, stripped of roles, or no longer permitted in the target tenant.

If a post-recovery restriction period remains, record the restriction at the account level or in a shared policy mechanism. A new session from another browser must also be subject to that restriction.

### 3.4. The receiving context belongs to the right flow

The session must be issued to the exact client or browser context that completed authentication. Knowing a recovery attempt ID, email, or transaction ID is insufficient to receive a session.

For cookies, protect issuance against CSRF and login CSRF according to application architecture. For callbacks, bind the account, issuer, client, and redirect per the protocol used. Do not accept arbitrary return URLs or a `userId` in the request body to determine the subject.

If a browser is signed in to account B while completing recovery for A, do not silently attach A's credential or privileges to session B. An explicit account-switch flow and a new session for the right subject are required.

## 4. Processing order and transaction boundaries

### 4.1. Proposed baseline flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery service
    participant A as Account state
    participant V as Verifier
    participant S as Session service
    U->>R: Complete change with valid grant
    R->>A: Commit credential, revocation state, restrictions, and version
    A-->>R: Recovery committed
    R-->>U: Notify result and require sign-in
    U->>V: Perform fresh authentication
    V->>A: Check credential and current state
    V-->>S: Auth result bound to right account and version
    S->>A: Check current issuance conditions
    S->>S: Generate new session ID and store session
    S-->>U: Deliver cookie or token per policy
~~~

In this baseline flow, completing recovery does not issue a business session. A session is issued only upon a subsequent accepted authentication event.

If recovery requires a few follow-up steps, a narrow context or recovery session may be issued for those steps. Do not call it a normal session merely to reuse existing middleware.

### 4.2. Recovery completion transaction

A local model can commit together:

1. Credential state change.
2. Marking the recovery attempt completed.
3. Consuming the completion grant.
4. Updating revocation state and incrementing `securityEpoch` per policy.
5. Recording account restrictions and outbox events.

`securityEpoch` is an internal security version number in the example. Once incremented, sessions or grants carrying an older version are no longer valid if the system checks that version.

There is no need to increment the epoch on every sign-in. The epoch changes when a security event requires invalidating prior state; new sessions simply carry the current version they are authorized to use.

### 4.3. Session issuance transaction

A separate transaction can consume the internal login grant created from successful authentication, check account state, and store the new session. This grant is distinct from the already-consumed recovery token.

If the session store, account store, and token system live in different services, do not assume a single local SQL transaction covers all of them. Coordination protocols and appropriate authoritative state checks are needed.

An outbox is useful for delivering notifications and propagating retryable events. However, merely writing a “revoke sessions” event to a queue does not prove old tokens are already rejected by every API.

## 5. Contents of the new session

### 5.1. Do not copy the pre-recovery session verbatim

When issuing a new session, generate a new identifier/secret rather than elevating privileges directly on a recovery cookie or retaining a client-supplied ID.

OWASP requires regenerating the session ID when privilege levels change to mitigate session fixation; the old session ID must no longer be accepted for the corresponding protected resources. [OWASP — Renew the Session ID After Any Privilege Level Change](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change)

If using a framework, use the framework's supported session and authentication management, and understand which attributes are migrated to the new session. Rotating the ID while copying old `mfaCompleted`, `rememberedDevice`, or `adminMode` attributes can still preserve wrong privileges.

### 5.2. Data groups to store

| Group | Illustrative data | Source of truth |
| --- | --- | --- |
| Identity | Subject/account ID, tenant ID | Authentication result and account store |
| Session | Session ID or digest, session class, status | Session service |
| Authentication | Authentication event ID, timestamp, methods, policy compliance level | Verified verifier or IdP |
| Security | Security epoch, policy version, committed recovery reference | Account and policy store |
| Authorization | Allowed scope/actions, post-recovery restrictions | Current policy |
| Timing | CreatedAt, absoluteExpiresAt, idle timeout | Server clock and policy |
| Lifecycle | RevokedAt, refresh family if any, termination reason | Session/token service |

Do not place recovery secrets, passwords, TOTP seeds, or private keys into the session. The recovery reference serves control and audit, not evidence permitting the client to self-elevate.

### 5.3. Illustrative internal data model

~~~json
{
  "subject": "server-resolved-account",
  "tenant": "server-resolved-tenant",
  "sessionClass": "POST_RECOVERY_RESTRICTED",
  "authenticationEventId": "verified-event-reference",
  "securityEpoch": 18,
  "recoveryCompletionId": "committed-recovery-reference",
  "authorizationProfile": "POST_RECOVERY_BASELINE",
  "refreshAllowed": false
}
~~~

This is an internal data description, not a mandatory set of standard OAuth or OpenID Connect claims. A real implementation must add timestamps, lifecycle bounds, and integrity protection mechanisms.

Do not store only a list of roles while ignoring `sessionClass`. Every resource accepting the session must know how to enforce the restrictions, or else that session must not be granted access to that resource.

## 6. Atomic session issuance and preventing reuse

### 6.1. Java backend pseudocode

The pattern below illustrates a system where the account store and session registry share the same transaction boundary. It is not complete production code for Spring Security, OAuth, or WebAuthn.

The login grant in the example has already been created from a valid post-recovery authentication event. The grant carries account, tenant, client context, purpose, lifetime, and security version; it is not a recovery token.

~~~java
SessionEnvelope issuePostRecoverySession(VerifiedLoginContext context) {
    return transaction.execute(() -> {
        Account account = accounts.lock(context.accountId());
        LoginGrant grant = loginGrants.lock(context.loginGrantId());
        RecoveryCompletion completion =
            recoveries.requireCommitted(context.recoveryCompletionId());
        Instant now = clock.instant();

        requireBoundToSameAccountAndTenant(context, account, grant, completion);
        requireGrantPurpose(grant, "ISSUE_APPLICATION_SESSION");
        requireGrantClientContext(grant, context);
        requireValidUnusedGrant(grant, now);
        requireAuthenticationAfterRecovery(grant.authentication(), completion);
        requireCurrentSecurityEpoch(account, grant.securityEpoch());
        requireAuthenticationStillAccepted(grant.authentication(), account, now);

        IssuanceDecision decision =
            policy.evaluateCurrentSessionIssuance(account, completion, grant, now);
        requireIssuanceAllowed(decision);
        requireAllTargetServicesCanEnforce(decision);

        NewSessionSecret secret = sessionSecrets.generate();
        Session session = sessions.create(
            account.id(),
            account.tenantId(),
            secret.digest(),
            account.securityEpoch(),
            grant.authentication(),
            decision.sessionClass(),
            decision.permissions(),
            decision.deadlines(now)
        );

        grant.consumeFor(session.id(), now);
        recoverySessions.closeBoundContext(context, now);
        outbox.appendSessionCreated(account, session, completion);

        return SessionEnvelope.forDeliveryAfterCommit(
            session.id(), secret.value(), decision
        );
    });
}
~~~

The input context must be backend-verified. Do not map client-declared `accountId`, `securityEpoch`, `authentication`, or `sessionClass` directly into trusted records.

`requireAuthenticationAfterRecovery` must check the relationship to the committed recovery and credential/epoch state, not merely compare two timestamps. Clock skew or a forged timestamp cannot substitute for proper ceremony evidence and a still-valid credential.

`sessionSecrets.generate()` should use framework mechanisms or an appropriate cryptographic random generator. For self-managed opaque bearer secrets, an example might use 32 random bytes and store a digest/HMAC, never logging the raw secret.

If a required state component is unavailable or the account has a hold, do not issue a broader session “just to let the user in first”. Return a retryable status or route to an appropriate workflow.

### 6.2. Consuming the grant and creating the session are one mutation

If the grant is consumed first and session creation fails in a non-rollbackable step, an error between the two steps can cost the user their grant without giving them a session. If the session is created first while the grant remains unconsumed, two concurrent requests can create multiple sessions.

In a local model, a transaction or equivalent compare-and-set mechanism is needed to atomically record:

- The grant transitions from unused to used.
- The grant binds to exactly one issuance outcome.
- The new session exists with the right account, privileges, and deadlines.
- The recovery context retains no authority beyond what remains permitted.

The state “session created” and the state “delivered to the client” are two different things. Do not write an audit event saying “user successfully signed in on browser” merely because the server inserted a session row in the database.

### 6.3. Lost response after commit

Suppose the server committed the new session, but the connection dropped before the browser received `Set-Cookie`. Recovery has still completed; do not roll the credential or recovery attempt back to an earlier state.

Do not solve this by letting the client reuse a consumed recovery token to request another session. Nor should raw secrets be returned merely because a client submits a guessable or copyable idempotency key.

There are two design directions:

1. Provide a retry protocol bound to the exact client/context that returns the same result under a designed protection mechanism.
2. Do not re-emit the secret; record that client delivery was unconfirmed, revoke orphaned sessions via appropriate cleanup, and require a fresh sign-in.

If only a digest of the secret is stored, the server cannot read the raw secret back from the digest to send again. Retry design must account for this from the start. A simple choice is accepting a re-login and cleaning up unused sessions, rather than adding a decryptable secret store without evaluating the risk.

## 7. Revoking old authority before allowing continuation

### 7.1. Changing a credential does not automatically invalidate all sessions

Passwords are usually checked only at sign-in, whereas session cookies or access tokens continue to be used on subsequent requests. Thus, a session issued before a password change can remain active if the system does not check revocation state.

Scope must be determined by incident:

| Scenario | Scope to evaluate |
| --- | --- |
| Forgotten password, no signs of compromise | Existing sessions and the service's revocation options/policies |
| Lost device | Sessions, refresh families, and trust mechanisms tied to that device, within observable limits |
| Suspected account takeover | Pre-incident sessions, refresh tokens, unauthorized credentials, and related long-lived grants |
| Privileged account recovery | Privileged sessions, administrative tokens, and related privilege-grant paths |

Do not invalidate all sessions from an unverified public recovery request. Authority to alter state must rest on appropriate evidence or security decisions to avoid denial of service.

### 7.2. Security epoch must be checked on both use and refresh

Example:

~~~text
Before recovery:
  Account.securityEpoch = 17
  Old session.epoch       = 17
  Old refresh family.epoch = 17

After recovery commits:
  Account.securityEpoch = 18

After fresh authentication:
  New session.epoch = 18
~~~

APIs or session middleware must accept a session only when its version matches current account state and it has not been revoked.

A critical bug is accepting an old refresh token, then reading the current epoch and stamping `18` onto the new access token. That turns a refresh token from a revoked state into current authority.

The refresh path must check the version, status, and original grant of the refresh family before issuing a token. If a family carrying an old epoch is no longer valid, reject it and require reauthentication; never silently upgrade the epoch, assurance, or scope for that family.

### 7.3. Limits in distributed systems

Incrementing an epoch is effective only where the epoch is actually checked. A resource server that checks only JWT signatures and `exp` will not automatically know recovery just happened.

Implementation options include centralized session state checks, introspection, epoch lookup with appropriate consistency, revocation lists, or short-lived access tokens combined with refresh token revocation. Each option has different latency and availability trade-offs.

If a resource server caches the epoch for 30 seconds, account for the stale-state acceptance window matching the cache and actual updates. If relying solely on 5-minute token expiration, do not claim instantaneous revocation.

For high-impact actions, an authoritative state check may be required at execution time. Successfully issuing a new session does not prove every in-flight old request has been aborted; operations committed before the revocation mark do not automatically roll back.

If policy requires a revocation barrier before accessing a resource, open that access only once enforcement conditions are met. Queuing an asynchronous outbox event and immediately granting full access does not replace that barrier.

### 7.4. Do not handle only the current cookie

An incident may involve mobile app refresh families, SSO cookies, linked-app tokens, “remember device” mechanisms, or API keys. These authorities have different lifecycles and managing principals.

Do not revoke everything blindly, yet maintain an explicit inventory and scope decision. Deleting cookies in the current browser does not delete a stolen copy or a session on another machine.

## 8. Delivering the new session to the client

### 8.1. Web using cookies

Example header for an application on a single host:

~~~http
Set-Cookie: __Host-account_session=<new-opaque-secret>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

A cookie using the `__Host-` prefix in the example omits the `Domain` attribute, sets `Path=/`, and includes `Secure`. The `SameSite` choice must match actual flows; it complements CSRF controls rather than replacing the entire CSRF design.

Do not place session secrets in query strings, fragments, HTML, or email messages. Do not let an arbitrary redirect receive a bearer secret or a session-exchange code.

After creating the new session, update the required CSRF context and revoke the recovery context per policy. Recovery cookies and application cookies may have distinct names to reduce confusion, though separating names does not replace server-side authorization checks.

Do not inherit pre-recovery “remember me” choices by default. Long-lived access and device-trust mechanisms must be re-evaluated rather than copied from a session that lost trust.

### 8.2. Native apps and app-opening links

If recovery takes place in a browser while a native app needs to sign in, do not place access tokens or refresh tokens directly in the link that opens the app.

Use an authentication/authorization flow supported for that client, with short-lived codes, pre-registered redirects, and corresponding protocol bindings. For OAuth authorization code flow in public clients, apply PKCE and appropriate controls; do not turn a recovery token into an authorization code usable across arbitrary clients. [RFC 9700 — Authorization Code Grant](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1)

The link opening the right app does not by itself prove the person holding the app is the account owner. The server still needs valid authentication results and the right issuance context.

### 8.3. Do not automatically splice into another session

After A recovers an account in one tab, other tabs in the same browser profile may share the new cookie. Do not describe cookies as if they were isolated per tab.

The UI must refresh account state and permissions, avoiding a stale page displaying B's info and then sending actions under A's new session. Sensitive actions must derive the target account from the authenticated context and re-verify server-side.

Non-sensitive UI drafts may be kept to reduce disruption, but restore data only into the matching account after verifying the subject. Do not migrate authentication context, administrative privileges, or secrets between two sessions to maintain “continuity”.

## 9. Lifetimes, refresh, and authentication freshness

### 9.1. Separating clock types

| Timestamp | Meaning |
| --- | --- |
| Recovery completed at | When recovery changes committed |
| Authentication time | When the user performed accepted authentication |
| Session created at | When the session record was created |
| Absolute expiry | Latest time the session ceases to be valid |
| Idle expiry | How long after no valid counted activity the session ends |
| Restriction ends at | When a restriction condition becomes eligible for review/removal |
| Access/refresh expiry | How long an individual token or family remains valid |

These timestamps must not substitute for one another. A recent refresh request does not prove the user just completed MFA. A restriction's timer expiring also does not guarantee removal if other conditions remain unmet.

NIST distinguishes total session duration limits from inactivity limits. Activity may update inactivity timers; reauthentication is the basis for resetting the corresponding limits per policy. [NIST SP 800-63B-4 — Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/session/#reauthentication)

### 9.2. Example post-recovery short-lived policy

A hypothetical service might use:

- An internal login grant exchangeable once within 2 minutes.
- A `POST_RECOVERY_RESTRICTED` session with a 15-minute absolute timeout and 3-minute idle timeout.
- No refresh token issued for this restricted session.
- Operations such as data export, API key creation, changing recovery channels, or privilege elevation excluded from the allowed profile.
- Receiving a session with different privileges requires satisfying the new issuance policy and active account restrictions.

The values above are illustrative. Normal sessions need lifetimes appropriate to assurance level, environment, and application type; do not take this example as mandatory configuration for every service.

Do not use background activity, heartbeats, or refreshes to extend a post-recovery session indefinitely. If valid reauthentication occurs, update state from the real result while still checking account restrictions.

### 9.3. Refresh tokens are a separate decision

RFC 9700 requires the authorization server to evaluate risk before issuing refresh tokens. For public clients, sender-constrained refresh tokens or rotation must be used to detect replay. [RFC 9700 — Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

If policy allows refresh after recovery, create a new grant/family matching the new authentication, new scope, and current account state. Do not continue an old revoked family merely to reduce sign-in prompts.

The refresh path must preserve active restrictions, never automatically upgrading `POST_RECOVERY_RESTRICTED` into a full session. Rotation is a token lifecycle control; it does not raise the assurance level of recovery evidence.

### 9.4. Claims must reflect real events

In OpenID Connect, `iat` is the JWT issuance time, while `auth_time` is when the user authenticated. `amr` describes authentication methods, and `acr` describes the Authentication Context Class. These values must originate from the issuer and verified results, not frontend flags. [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

Do not use recovery completion time as a new `auth_time` without a corresponding authentication event. When issuing a new token via refresh, also do not reset `auth_time` merely because `iat` changes.

If the system needs to record recovery provenance, use an internal field or an extension with an explicit contract, such as a recovery completion reference. Do not redefine standard claims to reduce the number of data fields.

## 10. SSO and multiple federated applications

### 10.1. A new RP session may originate from an old IdP authentication

An application may clear its old session and redirect the user to the IdP. If the IdP still holds a pre-recovery SSO session, it may return an assertion based on that session without prompting the user for fresh authentication.

Creating a new cookie at the RP in this situation does not prove fresh post-recovery evidence occurred. If policy requires a fresh authentication event, the RP must request and validate freshness according to the protocol and its contract with the IdP. In OpenID Connect, `max_age` can be used to request an authentication age limit; the client must check the corresponding `auth_time` and related context requirements. [OpenID Connect Core 1.0 — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest)

Do not check only whether the token was issued after recovery via `iat`. A newly issued token may describe an authentication event that occurred earlier.

Verification of issuer, audience, subject, nonce/state, and flow bindings must be performed by appropriate libraries/protocol handlers. Account linking uses stable identifiers per the IdP contract; do not automatically merge two accounts merely because they share a display email.

### 10.2. Recovery scope and logout scope may differ

Resetting a local password in application A does not automatically reset credentials at the IdP, clear the SSO cookie, or close sessions in application B.

During a compromise incident, identify who manages:

- The user's credentials.
- Sessions at the IdP.
- Sessions at each RP.
- Access tokens and refresh grants.
- Previously issued long-lived grants or connections.

If infrastructure supports event propagation or federated logout, implement per protocol and track outcomes. Do not treat a browser visiting a logout page as proof that every session on every device has terminated.

When revocation capability is lacking in one component, document the enforcement limit and apply an appropriate access policy. Do not issue a full session based on assuming another component definitely closed old access.

## 11. Audit, notifications, and operations

### 11.1. Record the right event milestones

A useful audit sequence may include:

~~~text
RECOVERY_CREDENTIAL_CHANGE_COMMITTED
ACCOUNT_SECURITY_EPOCH_ADVANCED
AUTHENTICATION_SUCCEEDED
SESSION_ISSUANCE_ALLOWED or SESSION_ISSUANCE_DENIED
SESSION_CREATED
LOGIN_GRANT_CONSUMED
SESSION_FIRST_VALID_USE
SESSION_REVOKED or SESSION_EXPIRED
~~~

The names above are internal examples. `SESSION_FIRST_VALID_USE` indicates the server received a valid request using the session; it does not prove the caller is definitely the account owner. If the secret was stolen after issuance, an attacker can generate this request as well.

Each event needs account/tenant, recovery reference, authentication event, session reference, policy version, timestamp, and appropriate outcome. Log denial reasons sufficiently for investigation, while limiting details returned to unauthenticated parties.

Do not log raw cookies, recovery tokens, access tokens, refresh tokens, passwords, or MFA seeds. Use references or correlation values that cannot be used directly to authenticate; protect audit data from tampering and unauthorized access.

### 11.2. Notifications must match what actually happened

Post-recovery notifications should clearly state what changed and the next step. For example:

> Your authentication method has been updated. Please sign in again. Certain account security changes remain restricted as shown in your security settings.

If a new session was issued, the UI can display the restriction type and applicable deadline. Do not claim “your account is completely safe” solely because recovery committed.

Send notifications to previously established appropriate channels, avoiding relying solely on a new address provided by the requester. If sending fails, retry via a durable mechanism; do not revert committed credentials and do not arbitrarily reissue grants.

### 11.3. Metrics to detect issues during issuance

| Metric | Possible issue to investigate |
| --- | --- |
| Recovery commits successfully without subsequent authentication | Confusing instructions, broken redirect flow, or user drop-off |
| One login grant sees multiple concurrent exchanges | Faulty retries, race condition, or replay |
| Many sessions created but few first valid requests | Cookie/token delivery failure or orphaned sessions |
| Old-epoch refresh tokens still obtain new tokens | Version check or revocation bug |
| Restricted sessions calling out-of-scope APIs | Inconsistent middleware or abuse |
| Resource servers accepting old tokens past designed window | Failing cache, queue, or state-check mechanism |
| Recoveries repeatedly yielding long-lived sessions on unfamiliar clients | Review issuance policy and evidence quality |

Do not use these metrics to automatically conclude every case is an attack. They help pinpoint where to inspect across the recovery, authentication, and session pipeline.

## 12. Illustrative scenarios

### 12.1. Password reset without MFA completed yet

Lan receives a password reset link, enters a new password, and saves it successfully. Lan's account still requires an enrolled MFA factor.

The reset endpoint issues neither a business session nor a refresh token. It closes the corresponding reset authority and directs Lan to sign in. After Lan completes password and MFA per policy, the session service creates a new session ID reflecting current account state.

If Lan has also lost MFA, she must enter an eligible MFA recovery path. Do not use successful password reset to bypass a still-required factor.

Key takeaway: authority to change a password and authority to sign in are two different authorities.

### 12.2. New session must not revive an old refresh family

Minh recovers his account after suspected compromise. The recovery commit advances the epoch from 17 to 18 and invalidates old refresh families per policy.

An attacker still holds a refresh token from epoch 17. The refresh endpoint must reject that token based on family state and version. It must not read the current account and issue an epoch-18 access token for the old token.

Minh authenticates freshly and can receive an epoch-18 session. Resource servers must still enforce state checks so old tokens do not continue to be accepted beyond the designed window.

Key takeaway: merely incrementing a version number in the database is insufficient; every token issuance and consumption path must check the version properly.

### 12.3. Strong authentication while post-recovery restrictions remain

Ha received appropriate recovery authority, enrolled a replacement passkey, and then completed sign-in with the passkey. The account retains a 24-hour restriction on changing recovery channels per application policy.

The system may issue a `POST_RECOVERY_RESTRICTED` session if other conditions pass. That session remains blocked from changing recovery channels. Signing in again from another browser or rotating access tokens must not lift account-level restrictions.

The 24-hour mark is only an example. When evaluating removal later, the system must still check related conditions; a waiting period alone does not fix missing evidence or a security hold.

Key takeaway: authentication strength and action authorization are two distinct control dimensions.

### 12.4. Server committed the session but the client disconnected

Quan completes fresh authentication. The server consumes the login grant and saves the session, but the connection drops before the cookie reaches the browser.

A retry call must not create another session using an old recovery token or return the secret from a request carrying only a transaction ID. The system executes a securely bound retry path, or directs Quan to sign in again and handles the orphaned session per policy.

The new credential and recovery outcome remain intact. A response-delivery failure does not revert recovery to an incomplete state.

Key takeaway: committing changes, creating a session, and delivering the secret to the client are distinct milestones.

### 12.5. SSO returns a new token from an old authentication session

An's application requires sign-in after recovery. The IdP returns an ID Token with a recent `iat` but an `auth_time` predating the event requiring reauthentication.

The application must not treat that token as proof An just reauthenticated merely because the signature is valid and the token is unexpired. It checks freshness and context requirements per policy, and requests an appropriate ceremony if unmet.

Key takeaway: issuing a new token does not equal performing a new authentication.

## 13. Implementation invariants

- Completing recovery grants only policy-defined permissions; it does not implicitly create a full session.
- Credential and security state changes must commit before any session relying on them is issued.
- A new session binds to the exact account, tenant, client context, and a still-valid authentication result.
- A new session ID/secret does not inherit unverified permissions, assurance, or trust state from an old session.
- Single-use login grants are distinct from recovery tokens and are consumed atomically with the issuance outcome.
- Roles, security epoch, holds, and account restrictions are checked at issuance time and at authorization enforcement points.
- Old tokens must not self-upgrade their epoch, scope, or authentication freshness via refresh.
- Revocation takes effect only where corresponding state checks occur; old-token acceptance windows must be clearly understood.
- Post-recovery restrictions are not cleared by creating a new session or switching to another application.
- Retries create no unintended authority, never resurrect spent recovery grants, and never leak secrets via transaction IDs.
- Audits distinguish recovery committed, session created, and first request using the session.

Post-recovery session issuance is a fresh authentication and authorization decision based on current security state. By keeping this boundary clear, a service can help users resume using their accounts while blocking old sessions, exposed tokens, and inadequately grounded access.
