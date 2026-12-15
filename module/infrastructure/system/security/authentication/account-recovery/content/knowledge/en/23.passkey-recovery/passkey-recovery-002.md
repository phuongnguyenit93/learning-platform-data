# Platform Passkey Recovery

## Objectives and Scope

Platform passkey recovery is the problem of restoring the ability to sign in with a passkey used through a device platform, such as a phone or computer, when a user loses the device, loses unlock access, or loses access to where the passkey is stored. The outcome may be reusing an existing credential, or recovering the account at the service to register a replacement credential. These two outcomes require different evidence and controls.

In the **Passkey Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the goal is to design a path to regain account access without creating a shortcut for attackers. This lesson connects passkey recovery with risk assessment, single-use tokens, identity verification, abuse prevention, and session control when users lose authentication methods.

After this lesson, learners should be able to:

- Distinguish between restoring device usability, recovering a provider's passkey vault, and recovering an account at the service.
- Select a handling path based on where the credential is stored and what evidence remains usable.
- Design replacement passkey registration authority, waiting periods, and post-recovery restrictions.
- Revoke credentials and sessions with the right scope when a device or platform account is at risk of compromise.

The timeouts and limits below are policy examples for a hypothetical service, not mandatory WebAuthn values or guarantees from a platform provider.

## 1. Three Recovery Layers to Separate

A user saying “I lost my passkey” may be describing three different problems.

| Layer | Typical scenario | Controlling party | What has not yet been proven |
| --- | --- | --- | --- |
| Device and local unlock | Forgotten device PIN, broken sensor, device won't boot | Operating system, authenticator, and user | The person contacting support already holds authority over the service account |
| Credential vault or platform account | Cannot access sync account, forgotten vault unlock secret | Passkey provider or platform administrator | The specific credential was recovered and successfully used |
| Service account | No remaining sign-in method accepted by the service | Service using WebAuthn, called Relying Party or RP | The requester deserves to bind a new credential |

For example, regaining an Apple Account or Google Account does not by itself prove that the user has decrypted the passkey vault. Conversely, a phone not showing a passkey may simply have the wrong account or credential manager selected.

The RP holds the public key and the record binding the credential to the account. The RP has no copy of the private key to resend, nor can it reset an OS PIN. “Resetting a passkey” on the RP side typically means allowing registration of a new key pair after an appropriate authorization workflow.

**Boundary of responsibility:** the provider restores the usability of credentials within its ecosystem; the RP decides which credentials or evidence are accepted to regain authority over the service account.

## 2. Determining Which Credentials Are Actually Recoverable

### 2.1. Platform Does Not Mean Synced

A platform authenticator is bound to the device being used. Authenticator attachment and backup capability are two distinct properties; `authenticatorAttachment: "platform"` does not guarantee the passkey has a recoverable copy. [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/)

For recovery design, two cases must be distinguished:

- **Credential bound to a single device:** if the authenticator and key material are no longer usable, the RP needs another authentication method or an account recovery workflow to allow creating a replacement credential.
- **Credential usable across multiple devices:** a provider may make an existing credential available on another device. Access conditions depend on the account, vault protection mechanisms, and provider policy. Having a sync mechanism still does not eliminate the need to prepare for total access loss. [FIDO Alliance — Synced Passkey Deployment](https://fidoalliance.org/wp-content/uploads/2024/05/Synced-Passkey-Deployment_-Emerging-Practices-for-Consumer-Use-Cases_2024-Final.pdf)

Do not choose a handling branch solely from “the user uses an iPhone” or “the user uses Windows.” An operating system may provide multiple places to store passkeys, and a browser may invoke a different provider than the one the user expects.

### 2.2. Interpreting BE and BS Signals Within Their Limits

Authenticator data contains the following flags:

| BE | BS | Meaning |
| --- | --- | --- |
| 0 | 0 | Single-device credential |
| 0 | 1 | Invalid combination |
| 1 | 0 | Backup-eligible, currently not backed up |
| 1 | 1 | Backup-eligible, currently backed up |

BE is a fixed property of the credential; BS can change. These flags do not tell the RP the number of copies, device locations, or provider account recovery history. [W3C — Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup)

The design consequence is not to use `BS=1` to skip authentication steps, not to use `BS=0` to conclude with certainty that the user has lost their account, and not to call a BS change a “provider recovery event.” The server only updates signals from verified WebAuthn responses; it must not accept flags self-reported by the UI.

### 2.3. Do Not Equate a Credential with a Physical Machine

A synced credential can appear on multiple devices with the same credential ID. Conversely, a service account can register multiple independent credential IDs.

Therefore:

- The number of credentials is not the number of devices.
- User-defined names such as “primary phone” are merely recognition labels.
- An AAGUID can help identify authenticator type in appropriate contexts, but it is not a unique machine identifier or proof that the user recovered their identity.
- Revoking a credential ID at the RP affects all copies using that credential, not just the machine named in the label.

This is the basis for avoiding misleading UI: a “revoke passkey” button must explain its impact per credential, whereas removing a device from a platform account belongs to the provider's scope.

## 3. Diagnosing Before Moving to Account Recovery

Do not jump straight from a browser error to a workflow for issuing a new credential. First, triage the situation without asking the user for platform secrets.

| What the user encounters | Initial handling | Condition to move to RP recovery |
| --- | --- | --- |
| Passkey not seen in picker | Verify correct service account, browser profile, and credential provider | No usable method found after appropriate checks |
| Biometric sensor not working | Use an alternative local unlock method allowed by the platform | Unable to use the authenticator and no other authentication path remains |
| Switching devices, old device still available | Sign in with the usable credential; consider registering an independent method | Old device is also no longer accessible |
| Lost device, still has access to sync vault | Follow the provider's official procedure and retry WebAuthn sign-in | Vault cannot be recovered or credential is no longer accepted by RP |
| Lost device holding the only local credential | Try another passkey, security key, or prepared recovery method | No policy-accepted method remains |
| Suspected compromise of device or platform account | Treat as a security incident; evaluate related credentials and sessions | Need to re-establish access via evidence independent of the suspected domain |

An error like `NotAllowedError` may relate to cancellation, timeout, or no matching credential; it is not proof that the credential was deleted. Browser WebAuthn support also does not prove that a specific passkey exists.

### 3.1. Example with the Apple Ecosystem

Passkeys in iCloud Keychain are protected and have Apple's keychain recovery mechanisms. Recovery conditions belong to Apple policy, not an RP-controlled API. [Apple — About the security of passkeys](https://support.apple.com/en-ca/102195)

Support design should direct users to official instructions and return to the service sign-in step upon completion. RP staff must never ask users to read out device unlock codes, recovery keys, or Apple credentials. A screenshot of a successful Apple sign-in also does not replace an RP assertion.

### 3.2. Example with Google Password Manager

Google Password Manager uses a PIN to protect passkey access on new devices. Google's documentation describes changing the PIN on an eligible device that previously used the vault. If the PIN can no longer be recovered, resetting passkeys may delete all passkeys in the vault, forcing re-registration at each service. [Google — Manage your Google Password Manager PIN](https://support.google.com/chrome/answer/16608973?hl=en)

Therefore, RP guidance must distinguish “try recovering vault access” from “delete passkey data to start over.” Do not make wiping the vault the first troubleshooting step. Even when signed in to a Google Account, the RP still needs a valid assertion or a separate account recovery workflow.

### 3.3. Example with Windows

Microsoft distinguishes local storage on Windows via Windows Hello from synced storage in a credential manager. Therefore, do not write rules like “passkeys on Windows are always recoverable” or “passkeys on Windows always exist in only one copy.” [Microsoft — Create and save a passkey](https://support.microsoft.com/en-us/accounts-billing/security/create-save-passkey)

For passkeys stored locally in Windows Hello, Chrome documentation warns that losing the machine or reinstalling the OS can render the passkey unrecoverable. [Google — Manage passkeys in Chrome](https://support.google.com/chrome/answer/13168025?hl=en)

This situation must be resolved with another registered method or the RP's replacement credential issuance flow. Resetting an OS account password is not a guarantee of recovering a lost local private key.

## 4. Choosing a Handling Path Based on Remaining Evidence

For a hypothetical service, three paths can be used. This is an illustrative design policy that must be tuned to risk level and account type.

### Path A: A Credential Accepted by the RP Still Exists

The user uses a passkey from an active device, a security key, or a recovered vault. The RP receives the assertion and executes the normal authentication flow.

Cross-device authentication allows using an authenticator on another device to produce a WebAuthn response; it does not automatically copy the passkey onto the machine displaying the page. Once the user is sufficiently strongly authenticated, the service can suggest setting up a passkey in an appropriate place. [passkeys.dev — Bootstrapping](https://passkeys.dev/docs/use-cases/bootstrapping/)

If there are no signs of intrusion and the evidence satisfies policy, every device switch need not be treated as an account recovery case. If there is a lost-device report or risk signal, add credential and session management steps rather than ending at a successful sign-in.

### Path B: Passkey Unusable, Prepared Recovery Evidence Remains

For example: a separately stored recovery code, a still-usable independent authentication method, or an organizationally established recovery process.

The RP must check whether that evidence confers sufficient authority to **register a new authentication method** or only a narrower action. Proving control over email does not inherently permit replacing all credentials of a privileged account.

### Path C: No Sufficiently Strong Evidence Remains

Escalate to additional verification or policy-based support; only use workflows that can reliably re-link the requester to the account. For previously identity-proofed accounts, identity re-verification commensurate with risk and existing data can be applied.

Not every service has an identity baseline to check documents against. An anonymous account does not become verifiable simply because a requester submits an ID photo. If trustworthy grounds are lacking, a valid outcome may be that access cannot yet be recovered.

## 5. Risk Assessment and Evidence Independence

The danger of platform recovery is that multiple pieces of evidence may reside within the same compromised domain.

For example, an attacker who controls a sync account might access both the recovery email and a service's passkey. Requiring “email plus passkey” in this scenario does not necessarily yield two independent trust sources. Similarly, two copies of the same credential in the same vault improve availability but do not create two independent credentials.

When threat modeling, map dependency relationships:

~~~text
Platform account P
  ├─ Passkey vault for service R
  ├─ Mailbox receiving recovery emails for R
  └─ Device receiving confirmation notifications

If P is compromised, all three paths may lose trustworthiness together.
~~~

Questions that internal policy must resolve include:

- Does the evidence rely on a recently reported lost device or a vault suspected of exposure?
- Are recovery codes stored separately from that domain? Does the server have data to confirm this, or only user claims?
- Did the requester recently change email, phone number, or add another credential?
- Does the account hold administrative privileges, sensitive data, or authority to grant access to others?
- Are there anomalous sessions, multiple concurrent recovery requests, or repudiation reports from the account owner?

Familiar IP addresses, old cookies, and device names are supporting signals. They can adjust whether additional evidence is requested, but do not replace authorization checks when binding a new credential. A stolen session cookie also does not become strong evidence simply because it was used from a previously seen device.

One observability limit must be noted explicitly: standard WebAuthn does not give the RP a reliable notification that a provider account was just recovered. If additional integrations exist, source, authenticity, and authorization to use that data must be established; otherwise, do not infer recovery history from BE, BS, or manager name.

## 6. Recovery Flow at the RP

### 6.1. Decision Flowchart

~~~mermaid
flowchart TD
    A[User cannot sign in with passkey] --> B{Usable credential remains?}
    B -->|Yes| C[Verify assertion at RP]
    C --> D{Valid and meets policy?}
    D -->|Yes| E[Sign in and review credentials, sessions if needed]
    D -->|No| F[Try another allowed method]
    B -->|Unknown| G[Check account, storage location, and platform guidance]
    G --> H{Credential reusable?}
    H -->|Yes| C
    H -->|No| F
    B -->|No| F
    F --> I{Sufficient recovery evidence?}
    I -->|No| J[Additional verification or unable to recover]
    I -->|Yes| K[Issue limited recovery authority]
    K --> L[Register replacement credential in pending state]
    L --> M[Prove usability of new credential]
    M --> N{Activation conditions met per policy?}
    N -->|Not yet| O[Wait or route to additional review]
    O --> N
    N -->|Yes| P[Activate, revoke per scope, create new session]
    P --> Q[Apply post-recovery restrictions and notify]
~~~

The “pending” steps and waiting periods in the diagram are a proposed application model. WebAuthn does not manage this account recovery workflow itself.

### 6.2. Initiating Recovery Without Account Enumeration

The recovery initiation endpoint should return a neutral message such as: “If the information matches, you will receive further instructions.” Do not return a list of passkey names, platform accounts, or device counts to an unauthenticated caller.

Apply rate limits across multiple dimensions: target account in an appropriate internal identifier form, request origin, and overall service usage. Single-dimension IP rate limiting is easy to bypass and can inadvertently block multiple users behind the same network.

Do not invalidate active passkeys or sessions simply because someone entered an email address to request recovery. Attackers can abuse that behavior to cause denial of service against the account owner.

### 6.3. Creating Narrow, Short-Lived Recovery Authority

Once evidence meets requirements, the server creates a recovery grant bound to:

- The target account and specific recovery attempt.
- The purpose, for example `REGISTER_REPLACEMENT_PASSKEY`.
- The evidence evaluation result and applied policy version.
- Expiration timestamp, usage state, and account security version.
- A protected recovery session or client context to reduce flow swapping.

For example, an opaque token generated with a cryptographic random number generator with 32 bytes of entropy, a 10-minute TTL, storing only the digest or HMAC server-side. Do not place tokens in logs or URLs forwarded to third parties. If the token travels via an email link, the landing page must control referrer headers, avoid third-party resources, and exchange the token for a protected recovery state before subsequent actions.

Single-use tokens, recovery sessions, and WebAuthn challenges must be kept separate. They have different lifetimes and purposes. Consume the grant atomically at the step completing the action it authorizes; registration/authentication challenges must also only be used for their exact ceremony. Re-submitting an initiation request must not indefinitely extend the validity of evidence.

If a waiting period is longer than the registration grant TTL, consume that grant upon completing creation of the pending credential and persist the waiting state on the server. After the waiting period, re-check the evidence, recovery context, and policy before issuing a separate short-TTL activation grant, such as `ACTIVATE_REPLACEMENT_PASSKEY`. Do not keep a 10-minute registration token valid across a 24-hour waiting period. Stale evidence must be re-verified according to policy.

### 6.4. Limiting Privileges During Recovery

A recovery session must only access necessary recovery endpoints. It must not yet change the primary email, issue API keys, export sensitive data, delete all MFA, or perform administrative operations.

An existing open session can help guide the user, but adding a credential requires re-authentication or sufficiently strong substitute evidence. Reauthentication for sensitive actions must bind to the exact account and prevent users from silently switching accounts during the ceremony. [passkeys.dev — Reauthentication](https://passkeys.dev/docs/use-cases/reauth/)

Enforce server-side authorization checks, CSRF protection when using cookies, and origin verification appropriate to the deployment model. Do not merely hide buttons in the UI. Standard passkey registration APIs must also enforce the same policy; otherwise attackers can bypass the recovery endpoint.

### 6.5. Registering and Confirming the Replacement Credential

The account receiving the credential must come from the server-verified recovery context. Do not accept an arbitrary `userId` in the request body and use it to determine the public key owner.

In the registration ceremony, the server issues a fresh challenge bound to the target attempt and account, requiring user verification appropriate to policy. A maintained WebAuthn library must verify the response, including challenge, origin, RP ID, ceremony type, and required flags. The public key is stored only after successful verification.

The RP must also check that the credential ID does not already belong to another account. Do not automatically transfer credentials between accounts or create a new account simply because an email or `userHandle` differs from expected. Account-linking rules must be independent of passkey registration.

In the illustrative model, the new credential is stored as `PENDING_RECOVERY`. Next, the user performs a separate assertion using this credential to prove they can use it. A pending credential is only allowed to participate in the recovery confirmation ceremony; the normal login path must reject it or route back to the appropriate recovery context.

**Key takeaway:** an assertion with a newly created credential proves ability to use the new key, not account ownership prior to recovery. An attacker can also create a completely valid passkey themselves. The trustworthiness of recovery still originates from the evidence that authorized registration.

### 6.6. Activation According to Defined Policy

For paths using a remaining valid independent credential, the service may allow early completion if authentication assurance meets requirements. For paths relying on weaker evidence or showing risk signals, a waiting period, additional approval, or rejection of recovery may apply.

Application policy example: wait 24 hours before a replacement credential can be used for full privileges after a manual support workflow. This period only provides an opportunity for detection and response; it does not by itself make weak initial evidence more trustworthy.

As soon as replacement registration authority is granted or the credential is created, send notifications to channels established prior to the incident in accordance with policy. Do not notify only an address newly provided by the requester. Notifications should state the action, effective time, and how to report anomalies so the waiting window provides real detection value.

Activation conditions must be re-evaluated server-side: the grant is still valid, evidence has not been repudiated, the waiting period has elapsed, the account has not entered another incident state, and the new credential has been confirmed. Signing in with the pending credential itself must not automatically clear these conditions.

## 7. State Model and Atomicity

### 7.1. Minimum States

~~~text
RecoveryAttempt:
  INITIATED -> EVIDENCE_VERIFIED -> ENROLLMENT_AUTHORIZED
            -> CREDENTIAL_PENDING -> READY_TO_ACTIVATE -> COMPLETED

  Other terminal states: EXPIRED, CANCELLED, REJECTED

ReplacementCredential:
  PENDING_RECOVERY -> ACTIVE
                  -> REVOKED when attempt expires or is cancelled

Account:
  ACTIVE or RECOVERY_RESTRICTED or SECURITY_HOLD
~~~

A cancelled or expired attempt must render the associated pending credential unable to activate. Do not leave an “orphaned” public key around that the login path might accidentally treat as active.

It is not always necessary to switch the entire account to restricted immediately upon receiving a public request. Only place an account-level restriction when there is a sufficiently grounded security decision; before that, restricting the recovery session is more appropriate. This prevents anyone from disrupting an account with a single email request.

### 7.2. Data to Store

| Record | Key fields | Purpose |
| --- | --- | --- |
| Recovery attempt | Account ID, status, evidence reference, policy version, expiresAt, readyAt | Lock authority to a specific workflow |
| Recovery grant | Token digest/HMAC, purpose, account ID, attempt ID, security version, consumedAt | Prevent misuse, replay, and use after security changes |
| WebAuthn ceremony | Challenge, type, account ID, attempt ID, expiresAt, consumedAt | Prevent ceremony swapping and response replay |
| Credential | Credential ID, public key, status, recovery attempt ID, verified BE/BS, created and last-used timestamps | Control which credentials are allowed to authenticate |
| Account security state | Security version, restriction level, incident state | Force all authentication paths to obey the same policy |
| Audit/outbox | Event ID, revocation scope, timestamp, notification result | Track changes and dispatch post-commit tasks |

Do not store platform PINs, biometric templates, or private keys in these records. Identity proofing data, if any, requires appropriate purpose limits, retention periods, and access controls.

### 7.3. Pseudocode for Completing Recovery

The snippet below illustrates an application transaction boundary, not a WebAuthn library you can copy and run directly. The grant in this function has the purpose of activating the replacement credential, distinct from the registration grant consumed earlier. Ceremony verification and recording proof of new-credential usability occur in earlier steps using an appropriate library.

~~~java
RecoveryResult completeRecovery(RecoveryContext context) {
    return transaction.execute(() -> {
        // Lock ordering must be consistent across all security-changing paths.
        Account account = accounts.lock(context.accountId());
        RecoveryAttempt attempt = attempts.lock(context.attemptId());
        RecoveryGrant grant = grants.lock(context.grantId());
        Instant now = clock.instant();

        requireBoundToSameAccountAndAttempt(context, account, attempt, grant);
        requireExpectedSecurityVersion(account, grant);
        requireValidUnconsumedGrant(grant, now);
        requireActivationState(attempt);

        Credential replacement = credentials.lock(attempt.replacementId());
        requirePendingCredentialOwnedBy(replacement, account, attempt);
        requireValidatedPossessionProof(attempt, replacement);

        // Evaluate based on initial recovery evidence and current state.
        // Do not elevate trust because of the newly created passkey itself.
        Decision decision = policy.evaluateActivation(account, attempt, now);
        requireApprovedAndWaitingPeriodSatisfied(decision, attempt, now);

        grant.consume(now);
        replacement.activate(now);
        credentials.revokeAffected(decision.revocationScope(), now);
        account.advanceSecurityVersion();
        account.applyPostRecoveryRestrictions(decision.restrictions());
        sessions.invalidateAccordingTo(decision.sessionScope(), account);
        attempt.complete(now);

        outbox.appendRecoveryCompleted(account, attempt, decision);
        return RecoveryResult.committed(account.securityVersion(),
                                        decision.restrictions());
    });
}
~~~

Verification helpers must validate both values and state. For example, `requireValidatedPossessionProof` only accepts proof recorded by the server from the proper ceremony, not a client-sent `verified=true` flag.

The revocation scope must exclude the newly approved replacement credential and be determined by server policy. Consuming the grant, activating the credential, updating the security version, and completing the attempt must all succeed or roll back together. Two concurrent completion requests must not yield two independent activation grants.

If a request loses its response after commit, the server can return the completed status for the exact recovery context on retry, without reusing the grant to make a new security change. Only issue a new login session after the transaction commits; the session must carry the active restrictions.

Notifications or external-system tasks should go through a durable outbox so they can be retried. Do not report a rollback of a committed change simply because sending an email temporarily failed.

## 8. Revoking Credentials and Sessions After Recovery

### 8.1. Choosing the Right Revocation Scope

| Incident | Scope to consider at the RP | Actions required elsewhere |
| --- | --- | --- |
| Lost one machine, synced credential, no signs of exposure | Assess whether to keep or replace shared credential; inspect sessions from the lost machine | Lock or wipe the device using platform capabilities |
| Lost device holding the only local credential | Revoke old credential once a trustworthy replacement path exists; handle related sessions | Lost-device protection procedures |
| Sync vault or platform account suspected compromised | Identify and replace credentials that may reside in the vault; review all related sessions | Re-secure the provider account and trusted devices |
| Attacker-added credential discovered | Revoke unauthorized credential; evaluate concurrent security changes | Investigate intrusion vector and related access privileges |

The RP cannot delete a private key copy from the lost machine alone by updating its database. If a synced credential is revoked at the RP, all copies of that credential will stop being accepted by the RP. When the user still needs access via that vault, consider creating a replacement credential after the storage domain has been re-secured.

If the new storage location is still the compromised vault, creating a new credential ID may simply hand the new key back to the attacker. In that case, a clean environment or an independent method is required rather than merely rotating credentials in the same risky domain.

### 8.2. Revoking a Credential Does Not Revoke Sessions

An access token or cookie issued before credential revocation may continue working if the session verification layer is unaware of the change. Therefore, policy must cover web sessions, refresh tokens, mobile app sessions, and long-lived grants tied to the incident.

An account's `securityVersion` can be incremented to invalidate old sessions that no longer match the current version. However, this takes effect promptly only when APIs and token-consuming services actually check the version or an equivalent revocation state. A JWT checked only for signature and expiration will not automatically detect security changes.

After recovery, create a new session ID to prevent session fixation. If account restrictions are applied, every new session must also inherit those restrictions; do not attach flags only to the recovery session. Otherwise, a user or attacker could sign in again with the new credential and escape the restriction window.

### 8.3. Operations That May Need Temporary Blocking

Depending on the service, post-recovery restrictions may apply to full data exports, granting administrative roles, creating API keys, changing recovery channels, or deleting the last remaining authentication method. The server must explicitly define the conditions under which restrictions end.

Do not use a rule like “signing in with any passkey lifts restrictions” if that passkey was just created in that very recovery. Lifting restrictions must rely on pre-defined conditions: sufficiently strong independent evidence, a waiting period combined with risk assessment, or approval through an appropriate workflow.

## 9. Abuse Prevention and Experience Design

### 9.1. Threats to Address

| Abuse vector | Specific control |
| --- | --- |
| Brute-forcing recovery codes or tokens | Sufficient entropy, attempt limits, expiration, multi-source detection, and no secret logging |
| Using A's grant to bind a credential to B | Bind account, attempt, purpose, and ceremony server-side; ignore unauthorized client account IDs |
| Replaying old registration/authentication responses | Fresh challenges, TTL, ceremony verification, and atomic consumption |
| Using recovery session to call normal add-passkey APIs | Enforce the same authorization policy on all credential-creation endpoints |
| Hijacking an old session to self-enroll a credential | Re-authentication for sensitive actions, freshness bounds, and evidence trust checks |
| Locking out accounts via repeated recovery requests | Request rate limits and notifications; do not revoke credentials on an unverified request |
| Impersonating support to ask for PINs or vault secrets | Direct to official pages, consistent support messaging, never collect platform secrets |
| Using newly created passkey to bypass waiting periods | Server-side checks of credential state and account restrictions on every session |

A “this wasn't me” link in notifications must be designed with narrow privileges. If merely having email access can delete credentials or permanently control the account, the notification becomes a dangerous recovery path. Reports can be logged and routed to appropriate review instead of immediately granting account administration authority.

### 9.2. UI Copy Must Be Clear

Before recovery, display actionable choices: use another passkey, use a security key, check where the passkey was saved, or start account recovery. Do not push users into destructive reset steps before knowing where the credential resides.

After replacement registration, a message might state:

> You have set up a replacement passkey. Certain security changes are temporarily restricted until the time shown below. Please review your sign-in methods and active sessions.

If the user is about to revoke a synced credential, the prompt must warn that devices sharing that same passkey may all lose sign-in access. Do not promise “only sign out the lost phone” when the system only knows the credential ID.

If redirecting to a platform provider is necessary, explain the exact scope: the user is regaining access to where the passkey is stored, and must then return to sign in or complete recovery at the service. Support links should point to official domains and be maintained against the live product.

### 9.3. Preparing Before an Incident Occurs

Once a user is strongly authenticated, the service can suggest adding backup access methods. The goal is to reduce reliance on a single machine or vault, not merely to increase the number of copies inside the same vault.

For example, a backup credential on an independent authenticator and a separately stored recovery code provide different value than two phones sharing the same sync account. The service should explain this difference while avoiding claiming it knows where the user stored their recovery codes without evidence.

## 10. Three Illustrative Scenarios

### 10.1. Lost Phone, Computer Still Accesses the Vault

Lan loses a phone but can still use the service's passkey on a computer. Lan signs in with an RP-verified assertion, then re-authenticates when managing sign-in methods if policy requires it.

The RP does not create a new credential record merely because Lan switched devices. Lan inspects sessions associated with the lost phone and handles the device in the platform account. If Lan decides to revoke the current synced credential, Lan must prepare an appropriate replacement credential first because revocation affects every copy of that credential.

Lesson: losing a device does not always mean losing the credential; restoring access and handling the lost-device incident may both be required.

### 10.2. OS Reinstall, Local Passkey No Longer Usable

Minh previously created a passkey only in Windows Hello on one machine and can no longer use the credential after reinstalling. Minh still has a previously generated recovery code stored off-device.

The service verifies the recovery code per policy, issues a grant bound to the right account, allows creating a pending credential, and confirms usability. Activation, old credential revocation, and session control follow the account's risk level. If a backup code is insufficient for a privileged account, the system requires additional evidence before activation.

Lesson: this is issuing a replacement credential after account recovery. The RP does not recover the old private key from the public key or OS account password.

### 10.3. Sync Account Suspected Compromised

Ha reports that the platform email and passkey vault may have been accessed by someone else. An attacker submits a recovery request and can read links sent via email.

In this scenario, email and passkey within the same suspected exposed domain do not count as two independent pieces of evidence. The RP needs an alternative recovery path with grounded evidence appropriate to the account. After verification, creating the new credential must happen on a sufficiently trustworthy environment; merely creating a new key inside the still-unsecured vault fails to address the root cause.

The RP reviews unauthorized credentials, sessions, and privilege changes that occurred. Removing all restrictions immediately after the new passkey's first assertion would turn strong authentication into a persistence tool for whoever bypassed a weak recovery path.

Lesson: passkey protection also depends on how registration is authorized, the recovery process, and post-incident session control.

## 11. Principles to Maintain During Implementation

- Triage the problem across device, credential vault, and RP account layers before choosing an action.
- Verify usable credentials first; do not infer recovery status from OS, BS, or device labels.
- Authorize registering a new passkey from sufficiently strong recovery evidence, with account and purpose locked server-side.
- Keep replacement credentials pending and recovery privileges restricted until activation conditions are satisfied.
- Use the new credential's assertion to confirm usability; do not treat it as independent proof of prior ownership.
- Commit security changes atomically, consume grants once, and handle retries safely.
- Revoke credentials according to incident scope, while handling related sessions and long-lived grants.
- Enforce post-recovery restrictions at the account level so every sign-in path complies.
- Acknowledge cases with insufficient evidence for recovery; do not substitute verification with easily collected personal details or a waiting period alone.

Secure platform passkey recovery requires a consistent chain of authorization: what evidence permits reclaiming the account, which credential that authority allows registering, when the credential is activated, and which sessions remain valid after the change. This consistency determines whether recovery helps the rightful owner regain access or opens a path for someone else to take over the account.
