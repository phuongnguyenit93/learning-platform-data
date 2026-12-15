# Removing trusted devices during account recovery after device loss

## 1. The goal is to revoke privileges the device still holds

In the **Device Loss Recovery** chapter, **Trusted device removal** is the process of removing trust granted to a device or device context while handling related access privileges within a defined scope. The result must be enforced server-side, rather than merely making a row disappear from a device list.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, users may lose passwords, MFA, passkeys, or authentication devices. A lost phone may still contain signed-in sessions, refresh tokens, MFA remember markers, authentication keys, and the ability to receive approval prompts. Recovering access on a new machine does not automatically invalidate privileges on the old machine.

For example, An loses phone D1 and uses computer D2 to reclaim the account. If the system only removes D1 from the UI while D1's refresh token can still exchange for new tokens, whoever holds D1 can continue accessing the account. If only the session is revoked while D1's dedicated authentication key is still accepted, that device can sign back in with the still-valid key.

A complete design must answer:

- What data identifies the device, and how certain is that association?
- Which privileges are revoked, and which require separate handling?
- From what point onward will each authorization check point reject old requests?
- What access or recovery paths remain for the user after the operation?

The data models, pseudocode, and states in this lesson are reference designs. Revocation scope must follow the product's identity model and risk level.

## 2. Clarifying what "trusted device" means

### 2.1. One label can mask many different privileges

| Object | Possible role | Why it needs separate handling |
|---|---|---|
| App device registration | Links account with an app installation or device key | Does not fully represent every browser on the same machine |
| Login session | Maintains authenticated state | May remain valid even after trust markers are removed |
| Refresh token or refresh token family | Continues issuing access tokens | Revoking one access token does not automatically block new issuance |
| MFA remember marker | Allows skipping an authentication step under certain conditions | May persist after the current session ends |
| Authentication credential | Allows proving sign-in authority | One credential may appear across multiple devices |
| Key used to approve push | Authenticates approval responses | Deleting a push destination does not guarantee revoking the approval key |
| Routing push token | Helps the service deliver notifications to the app | Primarily a delivery target, not an account privilege by itself |
| Identifying data like User-Agent or machine name | Helps the user recognize entries | May change, collide, or be spoofed |

"Trust" must be expressed as specific privileges, such as remembering MFA, maintaining sessions, or approving logins. Do not use a single general flag to implicitly grant all of those capabilities.

### 2.2. A physical device does not always match server-side records

One machine can have multiple browsers, user profiles, and app installations. Conversely, a copied credential or cookie can be used from multiple different machines.

If the system knows only an app registration, the message should state that the registration and identified associated privileges were revoked. Do not promise that every context on the same hardware was found and locked.

If the link between device and sessions is incomplete, record that limitation and choose a broader scope when risk demands it. Do not guess from the name "An's Phone" and revoke sessions with a similar name belonging to someone else or miss sessions with different labels.

### 2.3. Device fingerprints are not proof of ownership

IP, OS type, screen size, and User-Agent can support display or risk evaluation. They do not replace account authorization and an authoritative link to a device registration.

An arbitrary client-sent `device_id` also does not create a security binding. If an endpoint allows someone holding an old token to simply change `device_id` to evade revocation, the control model relies on untrusted data.

## 3. Determining request authority and urgency level

### 3.1. Distinguishing sign-out, trust removal, and lost-device handling

Signing out the current session is an operation users should be able to perform conveniently. The same complex verification requirements should not be imposed on every session termination operation.

Removing privileges of another device, revoking credentials, or changing recovery methods has broader impact. The system must verify the requester has authority for that exact account, scope, and action, with step-up verification when policy requires.

A live session on D2 can help initiate an operation, but could also be a compromised session. Do not assume an active cookie is sufficient for every authentication-method change decision.

### 3.2. Do not force the lost device to approve removing itself

If D1 is lost, requiring An to tap approve on D1 before revocation is allowed deadlocks the recovery flow. Another registered still-safe method or a policy-accepted alternative verification path is required.

When an authenticator is discovered compromised, NIST SP 800-63B-4 requires timely suspension, invalidation, or removal. Invalidation requests must also be evaluated for authenticity according to risk. [NIST — Loss and invalidation](https://pages.nist.gov/800-63-4/sp800-63b.html#invalidation).

It is not necessary to wait for full recovery completion before taking urgent containment measures. The product may offer a loss-report path with limited conditions and authority, such as temporarily suspending a specific factor for review. Loss-reporting authority can differ from authority to register new methods or reclaim the entire account.

However, a public request knowing only an account name must not have authority to delete all methods or indefinitely lock the account owner. Suspension conditions, durations, anti-abuse controls, and independent verification paths must be clearly defined.

### 3.3. Checking authorization on specific objects

The server must confirm the device registration belongs to the account and permitted identity scope. Do not trust `accountId` in the body merely because it appears alongside a valid `deviceId`.

Tenant admin privileges, support privileges, and user self-management privileges must be distinguished. Support staff should not use direct data-modification paths to bypass evidence or operation logs.

For cookie-based sessions, state-changing actions need appropriate anti-CSRF mechanisms. A `GET` link in an email or list page should not automatically perform sensitive credential revocation.

## 4. Choosing revocation scope before acting

### 4.1. Scope decision table

| Situation | Reference scope | What to state clearly |
|---|---|---|
| Only want to stop remembering MFA on one browser | Revoke related remember marker | Sessions and login methods may still remain |
| Sign out one session | Revoke the logical session and its still-accepted session IDs | Does not automatically remove all account credentials |
| Loss of an app installation with clear linkage | Remove trust, sessions, grants, and dedicated keys of that registration per policy | Shared privileges need separate assessment |
| Unclear how far privileges were copied | Expand session or grant scope per risk | May affect devices still safe |
| Signs of account takeover | Account-wide incident response workflow | Removing one device row is insufficient to remediate the incident |
| Synced credential appearing on multiple machines | Revoke at credential scope if needed | May lose ability to use that credential even on safe machines |

A valid "forget MFA" operation need not be advertised as having signed out a lost device. Conversely, a "lost device" flow needs to review more privilege types than deleting a remember marker.

### 4.2. Do not equate device revocation with permanent hardware banning

After D1's registration is revoked, old cookies, grants, and keys must not automatically restore trust. That does not mean the service can identify and permanently ban the physical machine across every reinstall or browser switch.

A new login using a still-valid method must be processed under current policy and must not inherit old trust. If an adversary still knows the password or holds another method, those privileges must be handled within incident scope.

### 4.3. Do not delay containment merely to ensure replacement factors exist

When the user knows D1 is lost and has sufficient evidence to request invalidation, do not force D1 to stay active until registering a new machine completes. Preparing an alternative access path and blocking compromised privileges must be coordinated per policy.

The UI should explain the risk of losing remaining access paths and the corresponding recovery direction, without turning convenience preservation into a reason to keep a credential known to be unsafe.

## 5. Revocation must happen where privileges are checked

### 5.1. Deleting cookies on D2 does not sign out D1

A response to D2 directly affects only the browser receiving it. Deleting cookies, local storage, or sending instructions to D2's UI cannot invalidate cookies on D1.

OWASP emphasizes that session termination must include server-side invalidation. Client-side actions only supplement that control. [OWASP — Manual session expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#manual-session-expiration).

If D1 is offline, revocation must still be recorded server-side so the next use is rejected. Do not wait for the D1 app to receive a push or reply "signed out" before starting to block privileges.

### 5.2. Refresh token revocation must cover continuation relationships

An app session can have an entire family of refresh tokens across multiple rotations. Deleting only the token currently displayed in one record can miss a successor token issued in a race.

RFC 9700 describes refresh token rotation with maintaining parent-child token relationships to detect reuse and handle related privileges. That relationship is also useful for determining the scope to block after device loss. [RFC 9700 — Refresh token protection](https://www.rfc-editor.org/rfc/rfc9700#section-4.14).

In the reference design, the token family and grant associated with a revoked registration must not issue further tokens. Predecessor tokens still accepted within a tolerance window must also fall under the revocation policy, rather than handling only the latest value.

### 5.3. Issued access tokens may have different revocation limits

A resource server checking only a JWT's signature and expiration will not automatically know that device state just changed. Mechanisms such as online status check, introspection, revocation list, or effective privilege version at the check point are required.

RFC 7009 notes potential propagation delay and cases where access tokens are not immediately invalidated after a refresh token is revoked. Therefore, revocation outcomes must account for both authorization server policy and how resource servers enforce it. [RFC 7009 — Token revocation](https://www.rfc-editor.org/rfc/rfc7009#section-2.1).

A token merely containing a `device_epoch` claim is not enough. The check point must compare it against current state or a corresponding revocation mechanism; re-reading the value inside the token itself provides no change-detection capability.

## 6. Credentials, synced passkeys, and shared keys

### 6.1. A registration's dedicated key can be revoked per registration

If D1 has a dedicated key independently bound to the account, the server can stop accepting that key for corresponding actions. A mathematically valid signature does not mean the key is still authorized.

Similarly, push approvals need to check key and registration status when accepting the response. Deleting a push token only cuts off a delivery target; a signed response or pending request still needs a current privilege check.

### 6.2. One passkey may exist on multiple devices

WebAuthn distinguishes backup-eligible credentials from non-backup-eligible credentials; backed-up credentials can appear on other authenticators. Backup eligibility and backup state flags describe this property, without providing a full list of physical machines holding copies. [W3C WebAuthn — Credential backup state](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup).

If a synced passkey sharing the same credential is used on D1 and D2, revoking that credential at the relying party disables authentication for all copies at the service. The system should not promise to disable only the copy on D1 if it lacks a mechanism that actually distinguishes and controls that copy.

Removing an app registration also does not automatically revoke passkeys residing in a credential manager on the same machine. Assess which credentials are affected, revocation scope, and still-safe replacement methods.

### 6.3. TOTP or copied secrets have similar limits

If the same TOTP seed was entered into two apps, a typical server verifies codes from the seed bound to the account without knowing which physical app generated the code. To render a lost copy unusable in that model, the seed must be invalidated or replaced, affecting all copies sharing that seed.

Removing trust does not prove private keys, seeds, locally stored passwords, or downloaded data were wiped from D1. OS-level remote wipe or lock is a separate management capability; its result cannot be inferred from application revocation status.

## 7. Data model that retains meaning after revocation

### 7.1. Registration and privilege links

```text
device_registration:
  registration_id
  account_id
  identity_scope
  display_label
  state = ACTIVE | SUSPENDED | REVOKED
  revocation_version
  registered_at
  revoked_at
  revocation_reason_code

related_security_records:
  session_or_grant_id
  refresh_family_id if any
  remembered_mfa_grant_id if any
  authenticator_binding_reference if any
  approval_key_reference if any
  pending_security_action_id if any
  bound_registration_id
  issued_registration_version
```

Not every privilege type has a one-to-one link with a device. Shared credentials or sessions of undetermined origin need dedicated relationships and policies, rather than forcing a fake mapping to make the UI look complete.

### 7.2. Do not erase traces so old privileges can revive

Instead of merely deleting a device row, keep a revocation record or minimal trace sufficient to reject privileges that may still be presented. Retention duration must consider grant lifetime, tokens, caches, and legitimate investigation needs.

Do not interpret "registration not found" as "new device so trust it" when a request presents an old privilege. New registrations must go through fresh authorization conditions, without inheriting revoked cookies or keys.

### 7.3. Per-device version and per-account version have different scopes

Incrementing D1's `revocation_version` marks privileges issued under D1's old state. An account-wide security version can be used when policy wants broader revocation.

Do not increment a global version and still report that only D1 is affected if that mechanism causes all sessions to be rejected. Displayed scope must match the scope that privilege check points actually apply.

In the illustrative design, a registration in `REVOKED` state does not automatically transition back to `ACTIVE`. If a new installation needs to be trusted, the system creates a new relationship after appropriate verification and does not reuse old privileges.

## 8. Revocation transaction and propagation are two phases

### 8.1. Record the authoritative decision first

```mermaid
flowchart TD
    A[Device removal request] --> B[Verify authority, account, and scope]
    B --> C[Lock state and check version]
    C --> D[Record revocation and related privileges in local scope]
    D --> E[Commit with audit and outbox]
    E --> F[Check points use revocation state]
    E --> G[Propagate to services, caches, and connections]
    G --> H[Track confirmations and reconcile]
    E --> I[Notify result with accurate scope]
```

If the data store and architecture permit, marking the registration revoked, blocking further token issuance, revoking local grants, and writing events should occur in a consistent transaction.

An HTTP call to an external service does not automatically sit inside a database transaction. An outbox ensures propagation work is not lost after commit, but the outbox itself does not make every place apply the decision immediately.

### 8.2. Pseudocode for the revocation decision

```text
removeTrustedDevice(securityContext, registrationId, requestedScope, requestKey):
    accountId = securityContext.boundAccountId

    transaction:
        account, registration = lockBoundRecordsInSharedOrder(
            accountId, registrationId
        )
        requireAuthorizedAccountScopeAndTarget(securityContext, account, registration)
        requireCurrentEvidenceForRequestedAction(securityContext, requestedScope)

        operation = loadOrCreateBoundIdempotentOperation(
            accountId, registrationId, requestedScope, requestKey
        )
        rejectSameRequestKeyWithDifferentMeaning(operation)
        returnExistingAuthorizedReceiptIfAlreadyCommitted(operation)

        plan = resolveActualRevocationScopeAndSharedCredentialImpact(
            account, registration, requestedScope
        )
        requirePlanWithinGrantedAuthority(plan, securityContext)

        markRegistrationRevokedAndAdvanceVersion(registration)
        revokeLocalSessionsGrantsAndRememberedTrust(plan)
        invalidatePendingApprovalsAndDependentSecurityProofs(plan)
        revokeTargetedAuthenticatorBindingsIfAuthorized(plan)
        applyAccountWideBarrierOnlyWhenPlanRequiresIt(account, plan)

        recordRevocationOperationAndAudit(operation, plan)
        appendPropagationAndNotificationOutboxOnce(operation, plan)

    returnReceiptWithActualScopeAndPropagationState(operation)
```

If the user only stops remembering MFA, a narrower action can be used instead of running the full lost-device flow above. In this example, the revocation plan must be determined and authorized before mutating state.

### 8.3. Do not report complete everywhere merely because queued

Operational states can be separated into `COMMITTED_LOCALLY`, `PROPAGATING`, `ENFORCED_FOR_REQUIRED_TARGETS`, and `NEEDS_RECONCILIATION`. State names must reflect actual evidence observed by the system.

`COMMITTED_LOCALLY` means the decision was recorded at the local authoritative source, not that every resource server has cleared its cache. If one place has not confirmed or has not passed a proven validity window, the UI should not declare all access has stopped.

Operational states must not let an old registration become active again. A worker failing to send a notification or an unresponsive service must not roll back a committed revocation decision by re-granting old privileges.

## 9. Blocking new privilege issuance from revoked state

### 9.1. Refresh must check state and version

```text
refreshSession(presentedRefreshToken):
    transaction:
        grant, registration = lockGrantAndRegistrationInSharedOrder(
            presentedRefreshToken
        )
        requireValidTokenAndActiveGrant(grant)
        requireRegistrationNotRevoked(registration)
        requireIssuedVersionMatchesCurrentVersion(grant, registration)
        rotateRefreshTokenAndIssueAccessTokenBoundToCurrentVersion(grant)
```

Function names alone do not guarantee consistency. The refresh flow and revocation flow must use the same arbiter or an equivalently guaranteed protocol, with a shared lock ordering design.

If each service reads only its own cache and issues tokens without a final decision constraint, one service can keep issuing tokens after another has revoked D1.

### 9.2. Prior successful authentication is insufficient for later sensitive steps

A request to register a key, change email, recover MFA, or approve a device may have started on D1 before An reported the loss. If the final step only checks that the challenge is unexpired without checking whether the source privilege was revoked, D1 could add a new access path after being removed.

Evidence for sensitive actions must record appropriate security dependencies, such as account, grant, registration, and privilege version. Once a dependency is revoked, the completion step must reject or require re-verification per policy.

Do not review only login tokens. Independent capabilities such as API keys, signed download links, or access permissions already granted to another service must be identified if within incident scope. Removing a device does not automatically invalidate every type of capability the system ever created.

### 9.3. MFA remember markers also need an invalidation mechanism

An MFA remember cookie with a valid signature may still be unexpired after D1 is removed. The validator needs grant state or a versioning mechanism to know the MFA-bypass privilege has been revoked.

After revocation, presenting the old cookie again must not automatically create a new remember grant. If the user signs in validly again, remembering the device must be a new authorization decision under current policy.

## 10. Handling races through authoritative ordering

### 10.1. Example of refresh racing with revocation

```text
10:00:00  D1 has refresh family F, registration_version=7.
10:00:01  D1 starts refresh while D2 requests removal of D1.

Branch A: Revocation commits first.
          D1 transitions to REVOKED, version=8; F loses renewal authority.
          Refresh checks current state and is rejected.

Branch B: Refresh commits first.
          Newly issued token still binds to D1 and version=7.
          Subsequent revocation blocks F and version=7 per chosen enforcement mechanism.
```

In Branch B, the newly issued token must not be treated as out of scope merely because it was not in the token list snapshot when the UI loaded. Revocation rules by grant, registration, and version must cover that privilege.

If resource servers verify JWTs offline only, the newly issued privilege may remain accepted within the token lifetime limit. That is a limit to manage and communicate accurately, not hide behind an empty refresh token list.

### 10.2. Other races

| Race | Expected outcome |
|---|---|
| Push approval arrives after revocation | Must not be accepted merely because signature is still valid |
| Re-remember device request runs concurrently with removal | Must not regenerate trust from an already-blocked old grant |
| Method-addition action started before device loss | Re-check security dependencies at completion step |
| Two removal operations on the same registration | Idempotent, no duplicate grant creation or privilege restoration |
| Old revocation event arrives after new event | Must not regress state or version |
| User registers new installation with same display name | Must not be confused with old registration or inherit its privileges |
| Removing the very session calling the API | Decision still commits, response does not recreate the just-removed session |
| In-flight business request when privileges are revoked | Clear rules on final privilege check point and committed side effects |

Revocation cannot automatically reverse already-downloaded data or previously completed business actions. For sensitive in-flight actions, identify a privilege check point close to the final decision rather than checking only once when the connection opened.

## 11. Propagating to caches, APIs, and long-lived connections

### 11.1. Consumers must update monotonically by version

A revocation event can carry operation identifier, internal account, target registration, revocation version, scope, and timestamp. It does not need to contain access tokens, refresh tokens, or private keys.

Consumers must authenticate the event source, deduplicate, and apply only valid versions per system rules. An older event must not overwrite a newer state. Cleanup jobs must also target only the exact registration or generation involved, not delete by machine name.

A reconciliation path with the authoritative state source is needed when events are lost, consumers restart, or caches are rebuilt. Having a "revoke" message on a bus alone does not guarantee every node will always remember the decision.

### 11.2. Residual window limits must be calculated per access path

For example, an issued access token expires at 10:05:00 and the device is revoked at 10:01:30. If an API only verifies tokens offline per request, issues no more tokens, and allows a clock-skew margin, new requests may still be accepted during the remaining time until token expiry plus practical tolerance.

Changing token issuance lifetime configuration does not retroactively shorten the `exp` field in already-signed tokens. Blocking earlier requires a mechanism that check points actually use.

For privilege-state caches, measure and bound maximum staleness, behavior when the primary source is unreachable, and when each service applies versions. Do not claim "immediate revocation" simply because events are usually processed quickly.

### 11.3. Already-open connections require separate handling

WebSockets, event streams, background jobs, or sync connections may only be authenticated when opened. Expired tokens or revoked sessions do not automatically close connections unless the application continues checking.

A mapping from connections to sessions or grants can be used to request closure, along with re-checking privileges on critical messages or operations. When closing the connection fails, the server must still reject subsequent actions per effective policy.

For offline devices, locally stored data may still be readable depending on on-device protections. `REVOKED` status at the service is not a hardware data-wipe receipt.

## 12. Federated login and external services

### 12.1. App sessions and identity provider sessions are distinct

Removing a device at an application does not automatically end every session at the identity provider. Conversely, ending a session at the identity provider does not guarantee every application session has lost validity without a coordination mechanism.

OpenID Connect Back-Channel Logout defines how providers send logout requests directly to relying parties. Recipients must validate the Logout Token and identify the right related sessions before deleting state. [OpenID Connect — Back-channel logout](https://openid.net/specs/openid-connect-backchannel-1_0.html#LogoutTokenValidation).

If an integration only identifies the subject without a suitable session identifier, logout may affect more sessions than one device. The product must know the integration's actual scope and not label it narrower than what it enforces.

### 12.2. Logout is not automatically revocation of all external grants

Offline grants, other apps' tokens, or API keys have separate lifecycles. When a device is lost, check which privilege types can still be used and which revocation APIs are supported by integrated parties.

Do not equate a success response from a logout endpoint with proof that all external tokens have been revoked. If a dependency does not support per-device scope or is failing, record the limitation, apply feasible containment measures, and display an accurate status.

## 13. Idempotency, retries, and states that must not self-recover

### 13.1. Retries must preserve operation meaning

Idempotency keys must be bound to account, target registration, and revocation scope. Same key but switching devices or escalating from one session to the whole account must be rejected or handled as a new request per policy.

If commit succeeded but the response was lost, retry returns the recorded result to the authorized party. It does not re-issue sessions, erase history, or transition the registration back to `ACTIVE` to "re-execute."

When the calling API session itself has been revoked, reading the result requires an appropriately authorized path. Do not waive authorization checks for every retry request merely because it knows the operation ID.

### 13.2. Workers may retry already-determined effects

Stopping push routing, sending logout events, or refreshing caches must handle duplicates. Consumers may record a target already in revoked state as a matching outcome, while still verifying the exact object.

Notification delivery failure does not invalidate revocation. An unresponsive service must be retried or reconciled within clear limits, rather than silently marked complete.

### 13.3. Finding the device does not restore trust with an undo button

An may find D1 but cannot know whether the device was unlocked or secrets copied. To use it again, An must sign in and register trust under current conditions, with fresh privileges.

Do not re-enable old refresh families, remember markers, or old keys merely because the user clicked "found." Revoked privileges may already be in someone else's hands, even when physical hardware returns to the owner.

## 14. User experience and accurate impact messaging

### 14.1. Aid recognition without creating false precision

The list may display device name, app type, last active time, and estimated location if permitted. Clarify that this information only aids recognition; network-derived location is not the exact location of whoever holds the device.

Clearly distinguish the currently used device from the target device. If a synced credential or account-wide scope will be affected, present that impact before the user authorizes the operation.

Do not put "all data has been erased from the device" in trust-removal results. An appropriate completion message might be:

```text
Trust privileges and identified associated sessions for this device
have been revoked within the displayed scope.

Enforcement status across services: {{actual_enforcement_status}}.
This action does not confirm that data stored on the device has been erased.
```

The final text must use the system's actual state. Do not use the template above to assert sessions were revoked if the product only removed an MFA remember marker.

### 14.2. Alerting via still-appropriate channels

Notifications should tie to committed events, stating time, scope, and a path to report anomalies. Do not send only a push to D1 and consider the account owner alerted.

Do not include recovery tokens, backup codes, key details, or links that automatically restore old trust in notifications. If an incident-reporting link is included, its authority must be scoped strictly to that purpose and must not grant a full session.

If a contact channel is suspected compromised as well, choose another policy-allowed channel or an appropriate support workflow. Readers of notifications may not be the account owner, so content must limit disclosure.

## 15. Audit trails, reconciliation, and anti-abuse

A decision record may include internal account and actor, referenced evidence type, target registration, scope, before and after versions, commit time, propagation outcomes, and reason code.

Do not log cookie values, access tokens, refresh tokens, recovery codes, or private keys. Device history and location info also need purpose-limited access and retention periods.

Useful metrics include time from valid request to commit, application time per service group, reconciliation errors, requests blocked after revocation, and cases where privileges could not be fully mapped to devices.

Confirmation from a resource server does not prove the device failed to read data beforehand. A period with no access also does not prove the token was invalidated. Operational evidence must distinguish control status from unobserved behavior.

Loss-report and device-removal paths need protection against bulk requests, enumeration of others' registrations, and support-privilege abuse. However, anti-abuse limits must not deprive account owners of a verified emergency containment path; controlled exception paths are needed.

## 16. End-to-end scenario: lost phone holding multiple privilege types

An loses D1. The device has a signed-in app, refresh family F1, MFA remember marker M1, push approval key K1, and a synced passkey P that may also appear on safe machine D2.

1. An uses an accepted independent verification path on D2 to request lost-device handling. The system does not require D1 to approve revoking itself.
2. The server identifies D1's registration R1 and known associations. Display name only helps An verify, not act as the authorization key.
3. The plan to remove R1 includes sessions, F1, M1, and K1 within authorized scope. P's impact is assessed separately because revoking a synced credential may disable P on D2 as well.
4. The decision to revoke R1 commits with a new version, local states, and outbox. D1 is offline so it cannot reply, yet the authorization source has already begun rejecting old privileges.
5. D1 attempts to refresh. If revocation won the race, F1 is not renewed. If a token was issued right before, it still falls under revocation scope by registration and version, within designed access token enforcement limits.
6. A previously created push approval is sent to the server using K1. The signature is valid, yet the privilege state is revoked, so it cannot be used to sign in or register new factors.
7. Caches and long-lived connections receive events, reconcile state, and enforce policy. A failing external integration is recorded as needing handling; the UI does not claim all services have completed.
8. An receives notifications via an allowed channel. If evidence shows P or saved passwords on the device may also be compromised, those privileges are handled under corresponding response workflows.
9. When An recovers D1, the app must sign in and re-register per policy. Old R1, F1, M1, and K1 do not automatically reactivate.

The outcome to prove is that privileges in handling scope are no longer accepted under published effectiveness guarantees. Account presence on D2 or D1 disappearing from the list are only UI views of that process.

## 17. Behavioral criteria for implementers to verify

| Scenario | Expected behavior |
|---|---|
| Removing a row in the UI | Shows success only when a corresponding server decision exists |
| Deleting cookies on the operating machine | Not treated as proof the lost device is signed out |
| D1 is offline | Server-side privileges are still revoked without waiting for D1 confirmation |
| Client changes `device_id` | Cannot escape authoritative grant or link checks |
| Caller selects another account's registration | Rejected, no out-of-scope data disclosed |
| User loses device needing removal | Appropriate verification path exists, does not always force that device to approve |
| Loss-report request lacks sufficient evidence | Does not auto-grant method replacement or indefinite account-wide lock |
| Refresh runs concurrently with revocation | No renewal from revoked state; prior-issued tokens obey validity policy |
| Predecessor refresh token still in tolerance window | Cannot be used to bypass revocation scope |
| JWT checked only for signature and expiry | Residual window accurately documented, instant block not promised |
| Valid-signature MFA remember marker | Cannot bypass MFA once privilege is revoked |
| Late push approval or credential addition | Re-checks security state and dependencies |
| Deleting only push token | Not treated as revoking approval key or all sessions |
| Synced passkey with copies across machines | Does not promise revoking a single copy if system cannot distinguish it |
| Two apps using same TOTP seed | Does not assume one app can be disabled separately from the same seed |
| Duplicate or out-of-order events | No repeated sensitive effects, no state regression |
| Long-lived connection authenticated before revocation | Has policy to close or re-check privileges appropriately |
| One integration fails to apply | Displays and reconciles true state, does not re-enable old registration |
| Revoking the API-calling session itself | Does not recreate session or waive authorization checks on retry |
| New registration has same old machine name | Has new privilege relationship, does not inherit revoked privileges |
| Lost device is found | Old tokens or keys are not automatically restored |
| Device removal succeeds | Does not infer offline data was erased or the entire incident resolved |

These are design and verification criteria for an implemented system, not test results of a specific product.

The decision record must clearly capture the meaning of trusted device, evidence source for removal requests, mappings to sessions and factors, impact scope of shared credentials, mechanisms preventing re-issuance of privileges, and validity limits at each enforcement point. Implementers must be able to explain why old privileges cannot revive via refresh, pending approvals, retries, or out-of-policy re-registration, while users know accurately which parts of their account are protected.
