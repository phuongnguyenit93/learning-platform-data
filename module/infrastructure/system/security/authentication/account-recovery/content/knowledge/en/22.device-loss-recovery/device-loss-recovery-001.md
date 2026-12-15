# Lost device response — Responding when an authentication device is lost

## 1. Device loss is a security event, not merely a login failure

In the **Device Loss Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, "losing a device" may mean losing a phone, laptop, security key, or a device holding sessions, passwords, MFA, and passkeys. A lost device can simultaneously prevent the account owner from signing in and allow someone else to access existing privileges.

**Lost device response** is the workflow for receiving a loss report, assessing scope, restricting related privileges, verifying the requester, and restoring access safely. Two objectives must be handled together:

- **Prevent privilege use from the lost device:** sessions, tokens, authenticators, and trust relationships must be evaluated, suspended, or revoked according to risk level.
- **Maintain a path back for the account owner:** use a remaining valid independent method or recovery with appropriate evidence to re-establish authentication capability.

For example, Lan's phone has a push MFA app, TOTP, a recovery mailbox, and an active signed-in session. Changing only the password may still leave the old session active. Removing only the phone from the "trusted devices" list also does not guarantee that TOTP, passkeys, or refresh tokens are revoked.

NIST SP 800-63B-4 treats a lost or stolen authenticator as compromised and requires timely handling through suspension, invalidation, or destruction as appropriate. This lesson applies that principle to design responses by privilege type; the states and data models below are implementation illustrations. [NIST — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b/events/#loss-theft-damage-and-compromise).

Screen locks, PINs, and hardware key protection can reduce exploitability, but are not sufficient to conclude that a lost device carries no remaining risk. The system still needs to evaluate existing privileges and access to recovery channels.

## 2. What to do from an environment still under control

Users should access the service through the official application or domain on a device they still control. Do not enter recovery codes into pages sent by someone claiming to "help find your phone."

Illustrative sequence:

1. **Identify which independent methods remain usable.** For example: a backup security key, a passkey in a still-safe environment, offline-stored recovery codes, or an established recovery channel.
2. **Report the loss through the official flow.** Select the relevant device or authentication relationship using data the system permits viewing; do not infer every credential from a single device name.
3. **Restrict existing privileges on the lost device.** Close related sessions, revoke refresh tokens, and remove "remember device" relationships within the authorized scope.
4. **Suspend or revoke at-risk authenticators.** Clearly identify which credentials are affected and whether copies on other devices may also be affected.
5. **Protect channels that can re-issue privileges.** Check the mailbox, phone number, passkey sync account, and pending security change requests.
6. **Set up replacement methods in a safe environment.** Perform this only after meeting authorization requirements or completing the corresponding recovery.
7. **Re-check activity and sign-in capability.** Ensure old credentials are no longer accepted per the decision made, the new method works, and no unauthorized changes were missed.

This is not a chain where each step must finish before starting the next. If there are already signs that someone else is using the device, access-blocking measures should be executed early within the verified scope while preparing the recovery path in parallel.

### Remote lock or wipe has its own scope

The owner can use remote lock or wipe functions provided by the device platform, if they have permission and still have access to the corresponding management account. An offline device may not receive the command immediately.

Remote lock or wipe does not automatically prove that all server-side sessions have been invalidated, all tokens have been revoked, or all secret copies have disappeared. Conversely, wiping data may destroy certain evidence or recovery methods remaining on the device. The workflow needs to consider both data protection and the path to regaining the account.

For organization-managed devices, handling through administrators or device management tools is a separate branch with its own authority. Do not equate device administration authority with authority to bypass all application account-owner verification requirements.

## 3. Mapping privileges before deciding on revocation

### 3.1. A single device can hold multiple types of privileges

| Asset or relationship | Risk when device is lost | Response to evaluate |
| --- | --- | --- |
| Web or app session | Using authenticated privileges without signing in again | Invalidate the session server-side, including fallback IDs still accepted |
| Refresh token | Continuously obtaining new access tokens | Revoke the related family or grant, control concurrent token issuance |
| Access token | Accessing APIs while still valid | Revocation check mechanism or acceptance window limit per architecture |
| "Remember device" cookie | Bypassing MFA challenges under prior policy | Delete the trust privilege server-side, not just request cookie deletion |
| TOTP seed | Generating new codes from the same secret | Invalidate the binding or rotate the seed when needed; do not only block one current code |
| Push MFA enrollment | Receiving and approving challenges | Suspend the enrollment, cancel pending challenges, and prevent push token use for authentication |
| Passkey or security key | Using the bound credential to sign in | Suspend or revoke the appropriate credential, understand the scope of copies |
| Email, SIM, and messaging apps | Receiving recovery codes or links | Identify still-trusted channels, use independent methods when needed |
| Password vault or sync account | Spawning privileges across multiple services and devices | Protect the root account, assess information that may have been exposed |
| Locally stored API key or app token | Access outside normal user sessions | Inventory and revoke according to actual grant scope |

This list does not prove that every device holds all these privilege types. The system must use actual data and user-provided information to determine scope, while clearly stating unknowns.

If it cannot be determined with certainty which sessions belong to the lost device, broader revocation may be needed. That decision must come with appropriate authorization and explain the impact on remaining devices.

### 3.2. A physical device does not map 1:1 to software records

A name like "Lan's Phone," browser cookies, or fingerprints can help with identification in the UI, but they are not reliable security identifiers for every credential on the machine.

One phone can contain multiple browser profiles and multiple sessions. One synced credential can appear on multiple devices. One backed-up TOTP seed can generate codes in multiple places while the server sees only a single binding.

Therefore, a "revoke device" function must define which objects it actually affects:

```text
Displayed device
  -> reliably associated sessions
  -> corresponding grants and refresh-token families
  -> push enrollments belonging to the device
  -> identified credentials within scope
  -> remembered-trust relationships and channels requiring assessment
```

Do not claim "all privileges on the device have been revoked" if the available data is only sufficient to close a single browser session.

### 3.3. Multiple methods on the same device do not create independent redundancy

Passwords in a password manager, email, SMS, TOTP, and recovery codes all residing on one phone can all be lost or accessed together. Counting them as multiple independent backup methods will overestimate recovery capability.

When building policy, consider storage location, sync accounts, accessibility, and recovery paths of each method. A recovery code screenshot stored in the photo library of the lost device itself does not carry the same independence as an offline copy kept separately.

## 4. Receiving loss reports without creating an account-lockout path against others

### 4.1. Authority to report loss differs from authority to bind a new authenticator

Someone who only knows a victim's email address must not be allowed to call an endpoint and immediately delete all authenticators or set a new recovery email.

Flows must be distinguished:

| Information or evidence level | Actions that may be considered per policy | Privileges not granted from this level alone |
| --- | --- | --- |
| Unverified public report | Record with restrictions, prevent abuse, guide next steps | Viewing device list, locking the entire account, or transferring recovery control |
| Evidence sufficient for loss report and specific scope restriction | Suspend or revoke identified objects within the authorized scope | Automatically adding a new authenticator or opening a full session |
| Valid independent authenticator meeting operation requirements | Manage related objects and bind new methods per policy | Bypassing all risk checks or expanding to other accounts |
| Recovery verified through the appropriate workflow | Grant narrow recovery privilege to re-establish authentication capability | Permanently trusting any device or accepting any new address |

A policy may accept lighter evidence for protective suspension actions than for binding a replacement credential. This must be stated explicitly; do not use a narrowly scoped loss-report privilege as a general account-administration privilege.

### 4.2. Do not mechanically verify using the very channel reported lost

If the lost phone holds SMS and push MFA, requiring the user to approve a push on that device to report it lost creates a loop or lets whoever holds the device decide.

Allow an already-bound backup method or an appropriate recovery flow. If the user still has a session on a laptop, evaluate the session's authentication level and require step-up per action; do not treat an active cookie as sufficient evidence for every sensitive operation.

Device, IP, location, and usage history are risk signals. They do not themselves replace authentication evidence or accepted recovery proof.

### 4.3. Controlling disclosure and abuse

Public responses should not reveal whether an email has an account, how many devices exist, which passkeys are active, or which backup methods the user still has.

Apply limits on requests, open cases, notifications, and evidence attempts at appropriate scopes. An attacker must not be able to create unlimited cases to spam alerts or repeatedly push the legitimate owner into a restricted state.

Support paths must verify according to product procedures, with audit trails of the staff member, evidence, and decision. Do not ask users to read passwords, OTPs, or recovery codes to staff over a call for "quick unlocking."

## 5. Restricting sessions and tokens server-side

### 5.1. Signing out in the UI is not enough

Deleting cookies on the laptop currently in use does not invalidate the session on the phone. A revocation operation must affect server-side records or authorization checks.

OWASP requires sessions to be invalidated server-side and recommends letting users view, manage, and terminate active sessions. For device loss reports, this capability helps the account owner close remaining access paths on machines no longer under control. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

If a logical session has rotated its ID, old IDs still accepted within a transition window must also be considered. Closing the current ID while leaving the previous ID usable leaves an access path open.

The revocation decision must be clear on whether it targets:

- Only sessions identified as belonging to the lost device.
- All sessions of an application or a grant.
- All user sessions, when scope is unclear or there are signs of broader takeover.

Broad revocation may cause the user to lose remaining safe sessions. Prepare an appropriate authentication or recovery path, while not delaying blocking privileges known to be used without authorization.

### 5.2. Refresh tokens and access tokens have different lifecycles

Revoking a refresh token aims to prevent issuing further new access tokens. Already-issued access tokens may still be accepted by APIs until expiration, unless the architecture has revocation checks or privilege versioning at the point of use.

| Model | What is needed to enforce a revocation decision |
| --- | --- |
| Server-side stored session | Check session state in the authoritative store |
| Opaque token with introspection | Check results and caches must reflect revocation state per commitment |
| Self-contained JWT | APIs need an additional check mechanism if rejection before expiration is required |
| Access token relying only on short TTL | Must disclose and accept the remaining risk window; do not call it instant revocation |
| Refresh token with rotation | Revoke the family or grant with the right scope, handle races with in-flight refreshes |

A JWT with a still-valid signature does not mean its privileges have not been revoked. Conversely, adding a `revoked=true` column in the account service has no effect if APIs only verify the signature and do not read the related state.

One implementation approach is to bind tokens to a security version of the account, grant, or device. After a revocation decision, request handlers must compare against the current version from a sufficiently fresh source. Caches and propagation latency must be factored into protection bounds.

In-flight requests may have already passed the authorization check before revocation. For hard-to-reverse actions such as transferring permissions or exporting secrets, consider re-checking at the authoritative commit point. Do not claim to have revoked data that the device already downloaded earlier.

### 5.3. Preventing privilege-regeneration races

Suppose a worker is revoking a refresh token while another refresh request is issuing a new token. If the two paths do not coordinate, the new token may escape the revoked set.

Serialize or perform conditional checks on the grant, family, or security version state. After a revocation decision has committed, no further tokens belonging to the closed privilege may be issued merely because a request started earlier.

Similarly, a new push registration, passkey binding, or email-change completion running concurrently must re-check the loss-report event if it invalidates the prior authorization evidence.

Long-lived connections such as WebSockets also need a revocation enforcement policy. Invalidating new HTTP requests does not automatically close already-established connections.

### 5.4. Removing remembered trust and notification endpoints

A "trusted device" may be a grant allowing MFA bypass. Revoking it must invalidate the privilege server-side, not merely delete a display name.

A push endpoint has at least two roles to distinguish: receiving notifications and participating in authentication. Stop sending private information to the lost device's endpoint, while suspending the related authentication enrollment if within the handling scope.

Do not treat a push provider's acceptance of a cancellation command as proof that all account tokens have been revoked. Provider state and application access privileges are two different layers.

## 6. Handling authenticators by secret type

### 6.1. TOTP, push, and security keys

For **TOTP**, rejecting only a single current code does not address the seed remaining on the device. If the seed is at risk of use, suspend the binding or set up a new seed via an authorized workflow; the old seed must no longer be accepted.

If the same seed was backed up to another device, invalidating the binding usually affects every place generating codes from that seed. A TOTP code cannot serve as certain proof of which copy generated it.

For **push MFA**, cancel pending challenges that the lost device could approve. Replacing the enrollment must bind to the right account with appropriate evidence; do not automatically assume reinstalling the app on a new phone makes everything from it trustworthy.

For **physical security keys**, identify related credentials per service. Revoking a key in one application does not automatically invalidate it in other applications. If the key holds multiple credentials, the user or organization needs to inventory affected accounts.

### 6.2. Device-bound passkeys and synced passkeys

OWASP distinguishes device-bound credentials from synced credentials: syncing enables credentials to be used in multiple places, while also making security additionally dependent on the provider account, device registration, and their recovery mechanisms. Incident response plans must consider this layer as well. [OWASP — Synced and Device-Bound Credentials](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#synced-and-device-bound-credentials).

There are two different handling scopes:

**Service-side where signing in:** suspend or revoke the credential recognized by the service. Thereafter, assertions from the invalidated credential must not create new sessions, even if the signature may still be cryptographically valid.

**Platform or sync-account side:** protect the provider account, remove or restrict the lost device as supported, and review recovery methods and newly added devices.

If synced copies are jointly recognized by the service as one credential, revoking the credential at the service may also stop copies on safe devices from signing in. Explain this impact and prepare an independent method.

Do not assume the service knows the exact physical devices holding a synced credential. Backup eligibility or backup state indicators are not a device list, nor do they prove a specific copy has been deleted.

A passkey still usable on another device helps availability, but does not by itself resolve the risk of the copy on the lost device. Once a credential is suspended due to an incident, a safe copy of that same credential must also not be used to bypass the suspended state.

### 6.3. Passwords, recovery codes, and root accounts

Changing the password is useful when the password may have been exposed or saved on the lost device. However, verify the product's actual effect on sessions, refresh tokens, app passwords, and other grants; do not assume changing the password revokes all of them.

If recovery codes were stored on the lost device or there are grounds to believe they were copied, invalidate the old code set and issue a replacement set through an authorized path. A code used for recovery must be consumed exactly once and must not be reusable due to retries or restoring old data.

If the primary mailbox or sync account was accessed, protect them before or in parallel with recovering dependent services. Otherwise, the attacker may continue receiving links and re-granting privileges after each time the legitimate owner tries to revoke.

Do not mechanically require users to change every secret across every service. Scope should be based on accessible data, secret types, anomalous activity, and remaining trust level of each root account.

## 7. Lifecycle of a loss-report case

A case helps track evidence, scope, and outcomes, avoiding conflating "report received" with "protection completed."

```mermaid
flowchart TD
    A[Receive loss report] --> B[Verify evidence and permitted handling scope]
    B --> C{Sufficient authority for protective measures?}
    C -- No --> D[Guide alternative method or recovery; anti-abuse]
    C -- Yes --> E[Record case; suspend or revoke related privileges]
    E --> F[Verify enforcement at privilege usage points]
    F --> G{User has suitable remaining authenticator?}
    G -- Yes --> H[Re-authenticate to set up replacement method]
    G -- No --> I[Recovery with accepted independent evidence]
    H --> J[Register and verify new method]
    I --> J
    J --> K[Review changes; notify via appropriate channel]
    K --> L[Monitor and close case when criteria met]
```

The model may use states such as `REPORTED`, `CONTAINMENT_PENDING`, `CONTAINMENT_EFFECTIVE`, `RECOVERY_REQUIRED`, `RESTORED`, and `CLOSED`. These are illustrative labels; not every system needs a single enum for the entire process.

At least two tracks should be separated:

- **Containment progress:** whether the decision has been recorded, distributed, and where it has been enforced.
- **Recovery progress:** whether the user has sufficient evidence, has bound a new method, and has successfully tested signing in.

The lost device may already be blocked while the legitimate owner still cannot sign in. Or the legitimate owner may already have a new device while an API still accepts an old token. These two states require different handling.

### Notifications via still-appropriate channels

Notifications should go to established channels that are still assessed as appropriate, avoiding sending only push messages to the lost device itself. Content should distinguish between "report received," "some privileges revoked," and "recovery completed."

Do not send new credentials, recovery codes, or broadly privileged URLs to a channel reported compromised. If an alert channel is no longer usable, the case needs an explicit handling branch rather than assuming the user already knows.

A dispute path can put the case into review if the loss report was fraudulent. Dispute privilege does not automatically restore revoked authenticators or grant sessions to whoever holds the lost device.

## 8. Restoring access without lowering authentication standards

### 8.1. When a sufficiently trusted independent method remains

The user authenticates with a remaining valid authenticator that meets requirements for binding a new method. The evidence must belong to the right account, remain valid, and be verified server-side.

If policy requires re-authentication, a pre-existing session state does not automatically replace that step. A new credential bound while a case is open must be cross-checked against the authorization scope and new security events.

After registration, verify the user can actually authenticate with the new method. Do not merely record `enrolled=true` and conclude sign-in capability is restored.

### 8.2. When account recovery must be used

Recovery may rely on recovery codes, established channels, recovery contacts, or a re-verification workflow suited to the account design. There is no single set of evidence safe for every system.

If the product has never verified real-world identity, do not treat newly submitted documents as a reliable link to the account. A workflow designed and evaluated for the type of data actually established is required.

A recovery grant should have a narrow scope, for example only allowing completion of binding a replacement authenticator for a specific case. It has an expiration, prevents reuse, and does not automatically open access to view all data or perform transactions.

Do not use possession of a new phone number, knowledge of public information, matching IP address, or waiting long enough as sole evidence to reclaim an account.

### 8.3. Preventing the attacker from keeping a path back after recovery

Review changes during the at-risk window: new recovery emails, new phone numbers, unfamiliar passkeys, API keys, authorized apps, and pending security change requests.

Not every change during that period is necessarily made by an attacker. Evidence and an appropriate decision are needed to keep, cancel, or require re-authentication for each change.

After high-risk recovery, the product may temporarily restrict sensitive operations or require additional evidence. Policy must state which actions are restricted, conditions to lift restrictions, and how to avoid leaving the user in an indefinite waiting state.

## 9. Implementation boundaries: revocation decisions must take effect

### 9.1. Data must be linkable to the handling scope

A minimal model may include:

```text
DeviceLossCase
  caseId, accountId, reportedAt
  reportEvidenceRef, authorizationScope
  affectedObjectRefs, riskAssessmentVersion
  containmentDecisionAt, containmentStatus
  recoveryStatus, closedAt

SecurityObject
  objectId, accountId, objectType
  deviceAssociationRef
  status, securityVersion
  suspendedAt, revokedAt

ContainmentAction
  actionId, caseId, targetObjectId
  intendedState, appliedVersion
  enforcementStatus, lastCheckedAt
```

A single shared `SecurityObject` table is not required in every architecture. What matters is being able to accurately identify the account, object, version, and enforcement result; do not use a display device name as the sole revocation key.

`affectedObjectRefs` must come from a sufficiently trusted source. The client may propose an item from an allowed list, but the server must verify that the item belongs to the account and the authorized scope.

Sensitive evidence should be referenced and protected as needed. Do not copy passwords, TOTP seeds, private keys, or raw tokens into incident records.

### 9.2. Local decision within a transaction

The following pseudocode illustrates the authorized revocation part. It assumes related state can be locked or updated consistently within a transaction; remote services are handled in a subsequent step.

```text
containLostDevice(accountId, targetRef, proof, idempotencyKey):
    verifyProofMaterialAndRequestShape()

    begin transaction
    account = lockAccount(accountId)
    existing = findIdempotentAction(account.id, idempotencyKey)

    if existing exists:
        requireSameActionPayload(existing, targetRef)
        return existing.result

    targets = resolveAuthorizedTargets(account, targetRef)
    requireProofForContainment(account, targets, proof)
    requireCurrentSecurityContext(account, proof)

    lossCase = createOrAttachCase(account, targets)
    suspendOrRevokeAffectedAuthenticators(targets)
    revokeSessionAndRefreshGrantsInScope(targets)
    removeRememberedDevicePrivilegesInScope(targets)
    invalidatePendingChallengesInScope(targets)
    invalidateDependentPendingChangesByPolicy(account, targets)

    advanceRelevantSecurityVersions(account, targets)
    recordContainmentActions(lossCase, targets)
    consumeOneTimeProofIfRequired(proof)
    appendOutboxEventsOnce(lossCase, targets)
    saveIdempotentResult(idempotencyKey, lossCase)

    commit
    return containmentDecisionRecorded(lossCase)
```

The returned result means the decision has been recorded, not by default that all remote systems have enforced it. Exit branches must release the transaction according to the program's transaction management mechanism.

Re-authentication scope may differ among revoking a session, suspending an authenticator, and locking the entire account. The `requireProofForContainment` function must reflect that policy, not merely check "is signed in."

Session issuance, refresh token issuance, and credential binding paths must coordinate with the state or version updated here. If only the loss-report workflow uses locks while other privilege-issuance paths ignore them, this transaction still cannot prevent races.

### 9.3. Distributed enforcement and degraded states

The outbox can emit jobs such as revoking grants at other services, canceling push enrollments, or sending alerts. Use stable action IDs so retries do not multiply side effects, while clearly storing the target and decision version.

When a region or service does not respond, the case must not automatically carry a "fully protected" status. It can represent `PENDING`, `PARTIALLY_ENFORCED`, or `ENFORCED` per committed scope.

Enforcement points need a policy for when revocation state cannot be read. For sensitive operations requiring current privilege data, continuing to accept a stale cached state must be treated as an explicit limitation or degraded decision, not instant protection.

Deadlines, bounded retries, and operational alerts are required when protective actions have not been enforced. Do not let a job get stuck and then close the case simply because the UI accepted a "Report lost" button click.

Idempotency must consider account, action type, and request payload together. A key used for "close session X" must not be reused to silently become "revoke all authenticators."

### 9.4. Security versions must not regress or be reset unintentionally

If `securityVersion` or epoch is used, old data replicas and backup-restore procedures must not accidentally make revoked credentials or tokens valid again.

A mechanism is needed to preserve revocation decisions across restarts, region failovers, and data restores. Completed actions still need sufficient audit trails to detect and handle an old record brought back into the system.

Do not allow a case-cancellation request to also erase revocation history. Case management state and effective state of security privileges must be handled separately.

## 10. Example: losing a phone while still having a laptop and backup key

Suppose Lan's phone holds an app session, TOTP, a push enrollment, and a recovery mailbox. Her laptop still has a session; Lan still has an independent security key.

| Relative time | Situation | Appropriate response |
| --- | --- | --- |
| Minute 0 | Lan discovers the phone is lost | Use the controlled laptop to access the official service |
| Minute 2 | Starts loss report | Use the backup key to satisfy verification for the protection scope |
| Minute 3 | Server identifies related objects | Revoke sessions and refresh grants in scope; suspend affected TOTP and push |
| Minute 4 | An API in another region has not confirmed enforcement | Case reflects pending actions; sensitive operations follow version-check policy |
| Minute 5 | A refresh attempt arrives from the lost phone | Rejected because the grant was revoked, no new family issued |
| Minute 8 | Lan sets up replacement methods from a safe environment | Bind new credentials with appropriate authority and test sign-in |
| Afterwards | Review history during the at-risk window | Check newly added emails, phone numbers, passkeys, and app permissions |
| When criteria met | Confirm protection and recovery results | Close case per verified scope, continue monitoring if risk remains |

This is an example of ordering and decision data, not a guaranteed timing target for every service. Urgent responses can run in parallel when policy permits.

### If there is no remaining backup key

The laptop session can help establish context, but does not automatically grant authority to bind a new authenticator if it does not meet policy. Lan needs to go through another valid remaining method or recovery.

If the recovery email is only accessible on the lost phone, sending a link to that email may not help Lan and may help whoever holds the device. Evaluate other established channels or an approved verification workflow.

Do not use a new number Lan just entered as the sole evidence. A new number is only a proposed target for post-recovery configuration, requiring verification and authorization in its proper role.

### If unauthorized activity occurred during handling

A session on the lost device may have changed the email or bound a passkey before being revoked. Revoking the session does not automatically undo that change.

Verify the validity of those changes and grants derived from them. If the compromise scope is broader than expected, expand protective measures based on an authoritative decision while maintaining an independent recovery path for Lan.

Do not look only for new sign-ins: actions using an old session, issuing a refresh token, or approving a challenge can occur without generating a new interactive sign-in event.

## 11. When the device is found

Finding the phone does not prove it was never unlocked, had data copied, or was modified. The user needs to assess the time out of control, signs of tampering, and remaining trust in the device.

Three decisions must be separated:

| Object | When the device is found |
| --- | --- |
| Revoked session or token | Remains invalid; user re-authenticates to receive new privileges |
| Temporarily suspended authenticator | May only be re-enabled via a separate policy and valid evidence independent of the suspension state |
| Revoked authenticator | Do not revive from old records; perform a new registration workflow if still appropriate |

If there is a risk that the TOTP seed or recovery codes were copied, getting the device back does not make someone else's copy disappear. If a credential was replaced, keep the old credential invalidated per the security decision.

Similarly, a passkey sync account that was accessed needs protection at the provider layer. Recovering hardware does not automatically remove unfamiliar devices, unfamiliar recovery methods, or credential copies an attacker may hold.

Do not use fingerprint, familiar IP, or the device reappearing alone to automatically mark it `TRUSTED`. These factors can assist assessment, but new privileges must be established through an appropriate workflow.

### Case closure criteria

A case can be closed when the loss-report scope has been accounted for and required actions have verified results, such as:

- Sessions, grants, and authenticators decided for revocation are no longer accepted at enforcement points within the committed scope.
- The account owner has a sign-in method meeting policy or has been clearly guided on the remaining branch.
- Suspicious security changes have been evaluated; requests depending on invalidated evidence have been handled.
- Notifications and support outcomes have clear statuses, without treating sending a message as proof the user read it.
- Remaining limitations, such as privileges at external services or already-downloaded data, are honestly documented.

Do not close a case simply because the user bought a new phone, changed the password, or the outbox ran out of jobs.

## 12. Observability and scenarios to test

### 12.1. Observability data must reflect real impact

Events may include `LOSS_REPORTED`, `REPORT_VERIFIED`, `CONTAINMENT_DECIDED`, `SESSION_REVOKED`, `AUTHENTICATOR_SUSPENDED`, `ENFORCEMENT_CONFIRMED`, `RECOVERY_COMPLETED`, and `CASE_CLOSED`.

Each event needs to identify which case, which object, which decision version, and which actor performed it. Do not log session tokens, refresh tokens, TOTP seeds, recovery codes, or full identity documents in routine logs.

Useful metrics include time from verified loss report to containment decision, enforcement time per service, number of pending containment actions, count of rejected old tokens, and rate of users completing valid recovery.

Do not measure "device blocked" solely by clicks on the loss-report button. Likewise, do not infer from one rejection that every credential on the device has been invalidated.

Also track false-block impacts: fraudulent loss reports, users left without backup methods, overly broad privilege revocations, and cases requiring manual handling. This data helps tune policy without lowering verification requirements.

### 12.2. Test scenario table

The following table lists implementation test criteria, not test results run on a specific product.

| Scenario | Outcome to guarantee |
| --- | --- |
| Outsider knowing only an email reports device loss | Must not view privilege lists or automatically revoke the entire account |
| Client sends a device ID belonging to another account | Server rejects due to wrong subject or scope |
| Evidence sufficient for loss report but insufficient for binding credential | Protective measure evaluated separately, no replacement privilege granted beyond scope |
| Loss-report flow attempts to send push to the lost device itself | Appropriate independent verification branch exists, no forced loop |
| Deleting cookies only on the device in use | Not falsely reported as remote session revocation |
| Session has rotated IDs and still has a grace period | IDs under the revoked privilege do not continue accessing outside policy |
| Refresh runs concurrently with revocation decision | No new token issued bypassing closed grant state |
| Valid-period JWT without revocation check | System reflects actual risk window accurately, does not claim instant revocation |
| API uses stale version cache or one region is disrupted | Enforcement policy and protection status reflect real limits |
| WebSocket connected before revocation | Access continues to be handled per long-lived connection policy |
| Pending push challenge on lost device | Cannot be approved successfully after enrollment is suspended per effective decision |
| TOTP seed backed up in multiple places | Invalidating binding handles the right scope, not just blocking one code |
| Revoked passkey still produces a valid signature | Service rejects because credential is no longer valid |
| Passkey with multiple copies recognized as the same credential | UI and recovery reflect impact on those copies |
| Recovery codes may reside on lost device | Affected code set handled per policy, not trusted merely for lack of proof of use |
| Password changed while API keys or refresh grants remain | Independent access paths are not missed |
| Pending email-change or authenticator-add request | Evidence dependencies and security version re-checked before completion |
| Worker retries the same action | Does not multiply side effects or revoke beyond authorized content |
| Provider or downstream service does not confirm revocation | Case is not marked fully enforced |
| Outbox resends notification | Does not send secrets or grant new privileges on retry |
| Found device appears from familiar IP | Revoked tokens or authenticators are not automatically restored |
| Restoring a data backup from before revocation | Does not accidentally revive invalidated privileges |
| Recovery creates a new credential | Verified for right account, right scope, and actual authentication capability |
| User restores login while suspicious changes remain | Case continues to be evaluated, not closed merely because login works |
| Device downloaded data before being lost | Does not claim remote revocation can retrieve all copied data |

A lost device response design must state clearly who may report a loss, what evidence suffices for each action, which privileges are affected, and how to confirm protective decisions have taken effect. The recovery path must be independent in proportion to the risk of the lost device itself.

The completion goal is that the account owner can authenticate safely again, while privileges decided for revocation cannot continue to be used. Recovering hardware, changing passwords, or registering a new device are only parts of that outcome.
