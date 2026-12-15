# Handling remembered devices after account recovery

## 1. Why changing the sign-in method is not enough

Within the **Session Continuity** chapter, **Remembered device treatment** is the identification and handling of privileges a service granted to a remembered browser or device before, during, and after account recovery.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a user may lose a password, MFA, passkey, or authentication device. Recovery not only issues a new method, but must also assess whether old access paths continue to be accepted. A still-valid “remember this browser” cookie can alter sign-in behavior even after the password has changed and visible on-screen sessions have been terminated.

For example, Ha previously opted not to be prompted for MFA on her personal computer. An adversary obtained a copy of the remembered cookie and her old password. Ha detected the incident, changed her password, and replaced her MFA. If the adversary later obtains the new password via another route, the old cookie should not keep helping bypass authentication requirements that needed to be restored after the incident.

Another variant needs no password: a “keep me signed in” feature may carry authority to recreate sessions. Clearing only the current session while ignoring that recreation authority leaves the user thinking they signed out everywhere while the adversary reappears with a new session.

This lesson focuses on **privilege scope, revocation, re-verification, and re-issuance of remembered state**. The table names, states, and algorithms below are a reference design; they must be adapted to the service's authentication policy and architecture.

## 2. “Remembered” can mean several different mechanisms

### 2.1. Read actual authority instead of UI labels alone

| Mechanism | Typical privilege or role | What to distinguish during recovery |
|---|---|---|
| Session cookie | Continues an authenticated session | Revoking a session does not ensure all session-creation grants are revoked |
| Persistent login or “remember me” | May restore signed-in state per policy | This can be a long-lived access secret |
| MFA-remembered cookie | May affect re-prompting MFA in permitted contexts | Must not be assumed equivalent to a fresh MFA verification |
| Browser ID for risk evaluation | Recognizes history or links activity | Not independent proof of account ownership |
| Enrolled passkey | Participates in credential authentication ceremonies | A distinct authentication method, not a remembered cookie |
| Device management certificate or attestation | Proves an attribute verified by a management system | Does not automatically mean the current operator is the account owner |

Not every product has all of the above. Some products label both persistent login and MFA-prompt suppression as “trusted device”, even though the two privileges differ significantly.

An investigation step must answer: does this data merely aid recognition, can it reduce authentication prompts, or does it actually grant access? That answer determines the handling scope.

### 2.2. A familiar browser does not replace all authentication requirements

NIST SP 800-63B-4 restricts using cookies or browser-remembering features in place of authentication; the standard mentions only an AAL2 reauthentication exception under specific session-duration conditions. Do not interpret that exception as authority to skip MFA indefinitely on a familiar machine. [NIST — Session bindings](https://pages.nist.gov/800-63-4/sp800-63b.html#session-bindings).

OWASP describes risk evaluation as a way to adjust MFA prompting frequency contextually. That is a policy decision, not a guarantee that a “trusted” label satisfies every assurance level. [OWASP — Risk based authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#risk-based-authentication).

If the application does not permit cookies to reduce authentication steps, a remembered cookie should serve only as supporting data. If permitted in certain flows, explicitly define time limits, action types, and conditions forcing reauthentication.

### 2.3. One record is not necessarily one physical device

One computer with multiple browser profiles can produce multiple records. Conversely, copied or restored profile data can cause one remembered secret to appear elsewhere.

A name like “Ha's Laptop” is usually only a user label or a string derived from the user agent. It is not proof that the server is talking to that exact physical laptop.

Design and UI should describe what is actually observable: “remembered browser”, “remembered grant”, or “this enrollment”, rather than claiming to identify every copy on each physical device.

## 3. Risk paths to account for

### 3.1. Remembered secret stolen or copied

If the mechanism uses a bearer token, whoever presents the token can receive its effect until it expires, is revoked, or no longer satisfies policy. Checking user agent changes, adding a device label, or recording first-seen IP does not turn that token into an uncopyable key.

A well-protected cookie reduces some theft vectors, but does not solve all incidents stemming from malware, unlocked unattended devices, or compromised browser environments.

### 3.2. Lost device still retains long-lived privileges

A lost phone may hold a session, persistent login, and MFA-remembering privileges. Those three privileges have distinct lifecycles. Revoking a passkey on the phone does not automatically end all of them.

If there is no reliable way to link remembered privileges specifically to the lost device, the system should not promise “only untrust that exact machine”. Evaluate a broader scope and explain the impact on remaining browsers.

### 3.3. State created earlier by an adversary

Before the victim starts recovery, an adversary may already have registered their own browser as remembered. A list of “frequently used” entries therefore does not prove all items in it are safe.

Pay particular attention to records created near the incident, issued from sessions showing compromise indicators, or relying on an authenticator later identified as exposed.

### 3.4. Weak recovery privilege turned into long-lived privilege

A flow granting only limited authority to replace a method should not automatically issue long-term login-remembering privileges. Otherwise, an adversary bypassing one recovery step can retain access after that flow expires.

Also avoid circular reasoning: a browser skips MFA because it was remembered, and then that skip itself is recorded as “fresh MFA” to extend remembering. Grant history must reflect methods that were genuinely verified.

## 4. Handling policy by event type

### 4.1. A public request lacks revocation authority

Merely entering an email on the “I lost my MFA” page should not automatically wipe all remembered devices or sign out the entire account. Adversaries can weaponize that behavior for disruption.

Requests can be logged, rate-limited, or factored into risk scoring per policy. Revocations affecting the account require appropriate authority or a substantiated response decision.

### 4.2. Reference decision matrix

| Event | Handling of remembered state | Notes on other privileges |
|---|---|---|
| Normal sign-out | Apply published logout semantics; optionally offer to forget browser | Do not implicitly promise logging out one session revokes all persistent logins |
| Password change using current secure method | Re-evaluate per security-change policy | Decide separately on sessions and session-creation grants |
| Completing recovery after lost password | A cautious policy may force reauthentication of pre-recovery remembered grants | Do not leave unintended old session-creation paths |
| Recovering or replacing lost MFA | Invalidate prompt-reduction grants tied to old proof; consider account-wide expansion | Check related authenticators, sessions, and recovery grants |
| Reporting one device lost while another safe factor remains | Revoke grants identified as belonging to that device; expand if identification is uncertain | Do not forget persistent login just because passkey was revoked |
| Suspected account takeover | Block related grants; consider revoking all pre-incident remembered state | Review sessions, new methods, and contact channels |
| Remembered token detected exposed | Revoke the token and derived privileges that may be affected | Do not merely ask to delete a cookie in one browser |
| Completing recovery and validly signing back in | Issue new remembered state only if separate criteria pass | Never automatically reactivate old records |

This is a design matrix, not a mandatory rule uniform across all services. Revocation scope must be grounded in evidence and the system's correlation capabilities.

OWASP recommends reauthentication after risk events such as account recovery, password reset, and sensitive information changes. [OWASP — Reauthentication after risk events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

### 4.3. Define forgetting and signing out separately

A product may define:

```text
Sign out of this session:
    End the current session per logout policy.

Forget this browser:
    Revoke the corresponding remembered grant.
    Does not automatically revoke passkeys or all other sessions.

Sign out and forget everywhere:
    Handle both sessions and remembered grants within the published scope.
    Also cover persistent login and refresh grants if present.
```

If “Sign out of this session” allows persistent login to immediately recreate a session without policy-required authentication, logout semantics must be redesigned or explained accurately. Do not let the UI promise more than the backend enforces.

## 5. Limiting effect by action

Even a valid remembered record should not become administrative authority over the account.

| Action | Maximum effect policy may permit |
|---|---|
| Recognizing a returning browser | Assist UI or risk evaluation |
| Starting sign-in | Provide context; does not prove all required factors |
| Reducing MFA prompts under permitted conditions | Applies only to the exact flow type, lifetime, and risk level |
| Continuing a session | Still checks session and separate deadlines |
| Recovering when all methods are lost | Never use remembered state as sole evidence |
| Adding or replacing an authenticator | Separate sensitive-privilege check |
| Changing email, phone number, or recovery codes | Must not skip verification simply because the machine is familiar |
| Remembering a new browser | Requires fresh evidence and a new grant decision |
| Viewing or revoking other grants | Verify exact account and execution authority |

In the reference design, a restricted recovery session may allow reaching guidance pages, presenting additional evidence, or enrolling a method under an issued grant. It cannot on its own issue new persistent logins or unlock all security operations.

When an enrolled method satisfying policy remains, the user can reauthenticate with that method. When none remains, the system routes to an appropriate recovery path instead of treating a familiar-machine cookie as the missing factor.

## 6. Revocable remembered-grant model

### 6.1. Store authority on the server, not just a flag on the client

A `trusted=true` flag in local storage or a client-chosen device ID is insufficient for a decision to skip an authentication step.

Reference model:

```text
account_security_state:
  identity_scope_id
  account_id
  security_version
  trust_epoch
  session_epoch
  recovery_state

remembered_browser_grant:
  grant_id
  identity_scope_id
  account_id
  purpose
  token_digest
  status
  issued_in_trust_epoch
  source_authentication_event_id
  source_credential_references
  binding_source
  policy_version_at_issue
  created_at
  absolute_expires_at
  last_used_at
  revoked_at
  revocation_reason

session:
  session_id_digest
  identity_scope_id
  account_id
  issued_in_session_epoch
  authentication_context
  remembered_grant_reference_if_used
  created_at
  expires_at
  status
```

`purpose` distinguishes, for example, a grant serving a prompt-reduction policy from a persistent-login grant. Never issue a single token interpretable as either purpose depending on the endpoint.

`source_credential_references` contains references needed for evaluation, never OTP seeds, private keys, or recovery codes. If the system does not know what evidence created an old grant, it should not guess in order to preserve that grant after an incident.

### 6.2. Three version types with distinct roles

| Field | Role in the example |
|---|---|
| `security_version` | Controls security changes and currency of recovery authority |
| `trust_epoch` | Bulk-invalidates remembered grants issued before a milestone |
| `session_epoch` | Invalidates sessions no longer permitted to continue |

A system may use a unified version or another mechanism. Splitting them in the example makes clear: revoking MFA prompt-reduction capability does not automatically end all sessions, and ending sessions does not automatically revoke all remembered grants.

Incrementing `trust_epoch` from 7 to 8 causes grants carrying epoch 7 to be rejected upon use. There is no need to wait for browsers to clear tokens or a batch job to update every row.

However, that rule takes effect only at places that actually read and verify the epoch. An endpoint skipping the check or using a stale cache can still accept an invalid grant.

### 6.3. Invalidated states must not self-revive

States may include:

```text
ACTIVE:
    May be evaluated for its exact purpose and policy.

NEEDS_REAUTH:
    Cannot currently be used to reduce authentication requirements.

REVOKED:
    The grant has been revoked.

EXPIRED:
    The grant has expired.
```

An `ACTIVE` record can still be rejected due to an old epoch, wrong account, or risk. Do not check only the status name.

In this design, successful reauthentication leads to a decision to issue a new grant if permitted. It does not make an exposed old token valid again. The old record is retained or cleaned up per data policy while preserving the necessary revocation decision.

## 7. Conditions for granting remembered state

### 7.1. Remembering is an authorized action

The following conditions may be required before creating a grant:

1. Target account resolved from a controlled authentication context.
2. Policy-required methods verified sufficiently recently.
3. Issuance does not rely circularly on the very remembering exemption being renewed.
4. Current security state permits issuing the corresponding long-lived grant.
5. The user opts to remember in an appropriate context.
6. The server can record evidence provenance, purpose, and lifetime.

Do not check only `session.authenticated=true`. The session might stem from an old persistent login, a restricted recovery flow, or an authentication that does not satisfy the requirements for issuing this grant.

OWASP treats adding trusted devices and sensitive changes as triggers for considering reauthentication. [OWASP — Reauthentication triggers](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#when-to-trigger-reauthentication).

### 7.2. Do not grant by default on shared machines

The UI should explain what remembering does and advise users against selecting it on public or shared machines. Do not promise the system always detects shared machines accurately.

A managed environment may provide signals from a device-management system, but those must be verified through an appropriate mechanism. A `managedDevice=true` field self-reported by the browser does not substitute for that evidence.

If the user chooses not to remember, the normal authentication flow must still work. A convenience option must not become mandatory for recovery.

### 7.3. Enforce absolute lifetime and re-evaluation conditions

`last_used_at` indicates most recent activity, not when fresh MFA was performed. Do not extend remembered grants indefinitely merely because the browser keeps making requests.

The design can use absolute lifetimes, inactivity limits, and invalidation upon security changes. Exact numbers depend on policy, assurance level, and usage context; there is no single “device trust” duration suitable for every product.

If rotating tokens, define rotation points and multi-tab handling. Rotating on every request without concurrency handling can cause valid requests to invalidate one another. If a grace window exists, it must not allow revoked tokens to keep passing epoch checks.

## 8. Protecting remembered secrets in the browser

### 8.1. Tokens must hold real secrecy

For an opaque bearer token model, a reference choice is generating 32 random bytes from a cryptographic source and encoding for transport. The server stores an appropriate digest for lookup or comparison, never using `grant_id`, email, or a fingerprint as the secret.

High-entropy random tokens differ from short OTPs and user-chosen passwords. Do not copy a single password-hashing recipe onto every data type without understanding their properties; use secret-storage mechanisms and libraries suited to the token being implemented.

Remembered tokens typically have a multi-use lifecycle per policy. They do not inherently share the single-use property of recovery codes. When a token is replaced or revoked, ensure the old copy has no effect beyond any permitted grace window.

### 8.2. Example cookie with clear scope

```http
Set-Cookie: __Host-remembered-browser=<opaque-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

The seven-day `Max-Age` only illustrates syntax, not a universal lifetime recommendation. The server still governs expiration and revocation; changing the client clock or extending the cookie on the client must not extend the grant.

MDN recommends scoping cookies tightly, using `Secure`, setting `HttpOnly` when JavaScript does not need to read it, and choosing an appropriate `SameSite`. Cookies prefixed with `__Host-` require `Secure`, `Path=/`, and no `Domain`. [MDN — Secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies).

In the example, the cookie applies only to the host that set it. Do not broaden it to the entire parent domain merely for convenience across applications that do not share a security boundary.

`HttpOnly` prevents scripts from reading the cookie directly through standard APIs, but does not stop all XSS impacts. In-origin scripts can still issue requests or manipulate the UI. `SameSite` also does not replace all CSRF controls.

### 8.3. Deleting cookies is part of cleanup, not global revocation

When forgetting a browser, the server can return an expired cookie with the exact name, host, and path used. That handles only the copy in the browser context receiving the response.

A stolen copy or an offline browser does not receive that deletion instruction. Server-side refusal of the grant is what prevents reuse.

Never place tokens in URLs, logs, analytics tools, or support tickets. If a record only needs to be displayed in a list, use a reference identifier without bearer privileges.

## 9. Checks before letting remembered privileges affect sign-in

### 9.1. A syntactically valid token is not enough

```mermaid
flowchart TD
    A[Login context and remembered token] --> B{Baseline policy evidence met?}
    B -->|No| C[Require appropriate authentication]
    B -->|Yes| D{Exact account, identity domain, and purpose?}
    D -->|No| C
    D -->|Yes| E{Grant unexpired, active, and current epoch?}
    E -->|No| C
    E -->|Yes| F{Action and risk state permit?}
    F -->|No| C
    F -->|Yes| G[Apply only the policy-permitted effect]
    C --> H[If methods lost, use recovery path]
```

The login context must be server-managed. An entered email, an account ID in the body, or a cookie from another account must not make a grant switch owners.

### 9.2. Evaluation pseudocode

```text
evaluateRememberedGrant(loginContext, rawToken, action):
    if not baseAuthenticationPolicySatisfied(loginContext):
        return REQUIRE_REQUIRED_AUTHENTICATION

    if actionDoesNotAllowRememberedExemption(action):
        return EVALUATE_ACTION_WITHOUT_REMEMBERED_EXEMPTION

    grant = lookupGrantUsingProtectedTokenVerification(rawToken)

    if grant is absent:
        return REQUIRE_REQUIRED_AUTHENTICATION

    if grant.target != loginContext.target:
        return REQUIRE_REQUIRED_AUTHENTICATION

    if grant.purpose != expectedPurposeFor(action):
        return REQUIRE_REQUIRED_AUTHENTICATION

    security = loadCurrentAuthoritativeSecurityState(grant.target)

    if grant.status != ACTIVE or grant.isExpired(serverTime):
        return REQUIRE_REQUIRED_AUTHENTICATION

    if grant.issuedInTrustEpoch != security.trustEpoch:
        return REQUIRE_REQUIRED_AUTHENTICATION

    if sourceEvidenceNoLongerAccepted(grant, security):
        return REQUIRE_REQUIRED_AUTHENTICATION

    if not currentPolicyAndRiskAllow(grant, security, action):
        return REQUIRE_REQUIRED_AUTHENTICATION

    return ELIGIBLE_FOR_ONLY_THE_ALLOWED_REDUCTION
```

`REQUIRE_REQUIRED_AUTHENTICATION` does not mean forcing only the exact method just lost. The system can offer a permitted alternative method or guide toward recovery. It means the remembered token is insufficient to skip the current requirement.

The evaluation outcome is also not permanent authority. If subsequently issuing a session or completing a sensitive action, ensure state has not changed at the decision point.

If security state cannot be read, do not assume the grant remains safe. Failure policy may require independent authentication, retain restricted access, or pause completion; never convert a cache error into an MFA bypass.

## 10. Revoking within the recovery transaction

### 10.1. Defining privilege-change boundaries

For an incident requiring revocation of all old remembered state and sessions, an example can be:

```text
completeRecovery(authorizedRecoveryContext):
    transaction:
        account = lockTargetAccount()
        recovery = lockExactRecoveryTransaction()

        requireRecoveryAuthorizedUnexpiredAndUnused()
        requireTargetAndSecurityVersionMatch()
        requireCurrentPolicyAllowsCompletion()

        applyAuthorizedAuthenticatorChanges()

        account.trustEpoch += 1
        account.sessionEpoch += 1
        account.securityVersion += 1

        consumeRecoveryAuthority()
        commitRecoveryResult()
        appendSecurityEventAndNotificationIntent()

    continueThroughExplicitPostRecoveryAuthenticationPolicy()
```

This is the global revocation case chosen in the example. If handling only a single record or a group of devices, update the exact grants and handle dependent sessions rather than pretending a global epoch can target a single machine.

Recovery grants, remembered grants, and sessions are three distinct privilege types. Consumption and revocation steps must apply to the right type; deleting a row in the session table does not substitute for incrementing `trust_epoch`.

### 10.2. Concurrent requests must not recreate old access paths

A request using an old token may be preparing to create a session while recovery completes.

If it creates the session before the global revocation boundary, the session carries the old epoch and must be rejected once the epoch changes. If it reaches the decision point after that boundary, the old remembered token must not be accepted.

The session-issuance point must coordinate with account state via transactions, locks, or appropriate version checks. Never read the current epoch and attach it to a new session simply because an old token previously passed an earlier check.

If policy revokes selectively, trace which sessions were created from which grant or maintain an equivalent mechanism to handle derived privileges. Blocking only the next use of the token can leave intact a session the adversary just created.

### 10.3. The account owner's current session also needs an explicit decision

With global revocation, the user's active working session may also be affected. After recovery, the service can continue via a separately issued context or require signing in again per policy before issuing a new session.

Do not preserve the old cookie via an unverified “this is the recovering machine” exception. Likewise, never turn a restricted recovery grant into a full session or new remembered state merely to spare the user a sign-in screen.

## 11. Effectiveness of revocation in distributed systems

### 11.1. Database updates may not block all requests

A login service may check `trust_epoch`, while another API still trusts old cookies or cached sessions. If enforcement paths do not uniformly apply the revocation decision, the account retains an unintended access door.

Enumerate all places capable of consuming remembered state or deriving privileges from it:

- Sign-in on web and mobile apps.
- Prompt-reduction or MFA-verification endpoints.
- Persistent login and session-recreation paths.
- Method and contact management APIs.
- Admin portals, linked applications, or SSO components if present.

Do not assume a change in the application automatically revokes sessions at an external identity provider. Conversely, an existing external session must not bypass the application's post-recovery requirements.

### 11.2. Caches need a revocation latency model

If the service uses caches, define which decisions must read live state and which may tolerate policy-bounded staleness.

Authoritative state updates, invalidation events, and bounded cache TTLs can be combined. However, events may arrive late or be reprocessed. An old-epoch event must never overwrite a newer epoch or flip a revoked grant back to `ACTIVE`.

For sensitive actions or post-incident session issuance, a cache that does not know whether it is fresh should not be used to relax authentication requirements. If the system accepts a latency window elsewhere, measure that window and reflect it accurately in operational commitments.

### 11.3. Self-contained tokens do not remove the need for revocation

A signed token may contain account, purpose, expiry, and issuance epoch. The signature verifies the payload was not tampered with, but does not tell you the account recovered after the token was issued.

If checking only signature and `exp`, an old token can remain effective until expiration. Stopping it early requires checking current state, revocation lists, or an equivalent mechanism.

The same applies to derived access tokens or sessions. Revoking a refresh token prevents minting new tokens, but does not prove every currently accepted access token has stopped immediately. The architecture must address or clearly disclose this practical limit.

### 11.4. Do not roll back revocation because auxiliary tasks fail

If an email alert fails to send or a cookie-cleanup job fails, do not restore remembered privileges that were revoked for an incident. Those tasks need retries or separate handling.

Security decisions and notification delivery are operationally related, not the same state. An email saying “all browsers forgotten” should be generated only from a confirmed revocation result within the described scope.

## 12. Re-issuing after recovery without wrongly inheriting trust

### 12.1. Start from fresh evidence and current policy

A user who just recovered may still want to remember their personal browser. That can be permitted once necessary conditions are satisfied.

A reference flow:

```text
Recovery authorized
    -> Handle old methods and old privileges
    -> Subsequent authentication using accepted method
    -> Evaluate remembering privilege by recovery source and risk
    -> User chooses to remember if permitted
    -> Issue new grant in current epoch
```

Do not copy the `trustedDevices` list from a pre-incident snapshot into the new state. Never take an old token, swap the epoch field, and keep accepting the same secret.

Successfully using a new method proves the ability to use that method in a verified transaction. It does not make the initial recovery evidence stronger. Policy may keep post-recovery restrictions or delay long-term remembering privileges when risk is not yet appropriate.

### 12.2. Preserve accurate history of methods used

If a sign-in used a password and a remembering exemption, the record should not log it as having had a fresh OTP or MFA assertion.

What can be stored:

```text
base_authentication_event
last_actual_required_factor_verification_at
remembered_grant_used
remembered_policy_decision
recovery_source_reference_if_relevant
effective_authorization_context
```

This information enables sensitive endpoints to require the right additional evidence. If every use of the cookie updates “MFA just performed”, changing an email or adding a passkey might accidentally be allowed based on false history.

NIST specifies that a session must not be regarded as having higher assurance than the authentication event that created it. That is also why assurance must not be elevated solely from a familiar-browser label. [NIST — Session binding properties](https://pages.nist.gov/800-63-4/sp800-63b.html#session-bindings).

### 12.3. Users may need to reauthenticate on still-safe machines

Under a global revocation policy, a machine that was not lost may still be prompted again. The UI should explain that this results from a security change, not a conclusion that the machine was compromised.

If a valid method remains, the user uses it to continue. If no method meeting policy remains, a pre-designed recovery path is required; do not merely loop an impossible MFA prompt.

An illustrative message:

```text
You recently recovered your account. This browser's prior
remembered status can no longer be used to skip verification steps.

Please authenticate using a currently accepted method.
If you cannot use any method, select Account Recovery
to view appropriate support options.
```

Never ask users to send cookies or remembered tokens to support staff to “re-enable trust”.

## 13. Management UI and revocation actions

### 13.1. Show users which privilege type they are managing

The list can display browser label, issuance time, last used time, expiration, and status. Estimated geographic or device details should be presented with accurate caveats.

Never display bearer tokens or digests as strings for users to copy. Browser identification data and usage history also require appropriate access controls and retention periods.

If the product has sessions, passkeys, and remembered grants, the UI must distinguish their effects. A user un-remembering a browser does not necessarily want to delete a passkey stored in their password manager.

### 13.2. Describe outcomes according to actual scope

| Action | Accurate outcome phrasing |
|---|---|
| Forget one grant | The token for that remembering instance is no longer accepted |
| Revoke related sessions | In-scope sessions no longer have continuation authority per enforcement mechanism |
| Forget all | Remembered grants within account scope have been invalidated |
| Revoke passkey | That credential is no longer accepted by the RP |
| Request cookie deletion | The browser receiving the response was instructed to delete the corresponding data |

Do not call revoking a grant “erased data from the lost device”. The server usually controls only privilege acceptance, and cannot prove all copies of a secret on a remote machine were deleted.

For a copied bearer token, revoking a grant blocks all copies of the same token when they reach server checks. It does not tell which copy belongs to the account owner.

### 13.3. Verify action authority to avoid remote disruption

Forget-device endpoints must verify account and identity domain from an authorized context. Never allow tampering with `accountId` or `grantId` to revoke another account's privileges.

State-changing actions require CSRF protections and appropriate authorization checks. A preview link or public report must not automatically act as a sign-out-everywhere command.

If a user reports an unfamiliar entry without retaining needed authentication capability, the system can intake the report and apply incident workflows. Do not assume the reporter is authorized merely because they know a browser name or approximate timestamp.

## 14. Three comparative scenarios

### 14.1. Lost MFA while a remembered browser remains

Lan loses her OTP-generating phone. Her laptop retains MFA-remembering privileges, so she previously received fewer prompts.

The laptop can help reach support flows or provide context, but that cookie does not confer authority to replace MFA. The service requires accepted recovery evidence or another enrolled method satisfying policy.

If Lan still has an enrolled, working security key, she can authenticate with it through the appropriate path. That reflects the value of a still-working factor, not privilege from a “trusted machine” label.

After replacing MFA, the service handles grants based on the old method per policy. Do not automatically reissue them solely because Lan is still using the same laptop.

### 14.2. Adversary holds a pre-incident token

An adversary holds token T issued at `trust_epoch=7`. The account completes recovery under a global revocation policy, transitioning to `trust_epoch=8` and incrementing session versions.

T remains in a browser and has not reached `Max-Age`. When presented, the server rejects it because the epoch mismatches. If the adversary created a session using T before the recovery mark, that session must also be handled per session version and chosen revocation scope.

Checking T only on the login page while leaving another persistent-login endpoint able to create new sessions is insufficient. All paths consuming that privilege must enforce the same rules.

### 14.3. User signs out on a public machine

Minh signs in on a shared machine and accidentally selects remember. He clicks sign out and leaves the machine.

If logout only ends the session, remembered privileges may remain. Minh needs a forget-browser action or remote management with appropriate authority; the product should also clarify or unify behaviors consistently.

When Minh forgets the record from his personal machine, there is no need to assume the public browser is online to receive a cookie-deletion command. The server must reject that grant on subsequent use.

If the public machine still holds another session, forgetting the grant does not prove that session stopped. The system must handle sessions according to the scope of the chosen action.

## 15. Tracking decisions and verification criteria

### 15.1. Record privilege provenance and reasons for change

Events may include:

```text
REMEMBERED_GRANT_ISSUED
REMEMBERED_GRANT_USED
REMEMBERED_GRANT_REAUTH_REQUIRED
REMEMBERED_GRANT_REVOKED
ACCOUNT_TRUST_EPOCH_ADVANCED
DEPENDENT_SESSION_INVALIDATED
POST_RECOVERY_REMEMBERING_DENIED
```

Record internal account, identity domain, grant reference, epoch, action, authentication origin, and reason code. Never log raw tokens, cookies, OTPs, private keys, or recovery secrets.

Useful metrics include attempts presenting old tokens post-recovery, revocation enforcement latency across components, remembered grants issued from ineligible sessions, and MFA prompt loops blocking users from continuing.

Do not optimize prompt-reduction counts by skipping required reauthentication states. Nor treat every new IP as certain proof of attack; users may switch networks or use shared networks.

### 15.2. Behaviors to verify during implementation

| Scenario | Expected behavior |
|---|---|
| Knowing only device ID or self-sending `trusted=true` | Does not grant authentication-reduction privilege |
| Cookie exists but grant is revoked | Does not continue accepting grant |
| Token valid in format but belongs to another account | Not usable for the account being processed |
| Two tenants share the same local ID | No identity-domain collision |
| MFA-prompt-reduction token sent to persistent-login endpoint | Cannot switch purpose to mint a session |
| Unverified public recovery request | Does not automatically revoke all of the victim's privileges |
| Recovery completed with decision to increment trust epoch | Old-epoch tokens cease to take effect |
| Session already created from old grant before incident | Handled within chosen session revocation scope |
| Session-issuance request runs concurrently with recovery | Does not stamp new epoch onto decision based on now-invalid old privilege |
| Endpoint uses stale cache | Does not bypass latency policy or current verification rules |
| Old-epoch event arrives after new epoch | Does not decrement epoch or reactivate grant |
| Unexpired signed token while account changed epoch | Does not check only signature and expiration |
| Cannot read security state | Does not default to skipping MFA |
| Cookie used repeatedly | Does not record multiple fresh MFA verifications |
| Recovery session has restricted privileges | Cannot issue persistent login or new remembered grant |
| Reauthenticated and permitted to remember | Issues new grant without reviving revoked token |
| User forgets only one browser | Does not automatically delete unrelated passkeys |
| Cookie copied to two locations | Revoking grant blocks both copies when routed through server |
| Browser offline or misses cookie-deletion command | Revocation decision still enforced server-side |
| Notification fails after revocation | Does not roll back the security decision |
| User has no MFA left to reauthenticate | Appropriate recovery branch exists instead of an impossible loop |

This table describes criteria for an implemented system, not executed test results.

To conclude that post-recovery treatment of remembered state is complete, you must know which grants existed, from which evidence they were issued, at which endpoints they apply, how far revocation reached, and what conditions permit re-issuance. Session continuity is secure only when it preserves legitimate access without preserving exemptions that have lost their trust basis.
