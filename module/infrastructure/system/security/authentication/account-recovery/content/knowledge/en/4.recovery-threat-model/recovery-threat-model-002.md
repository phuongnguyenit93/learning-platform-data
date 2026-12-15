# Compromised mailbox attacker

In the **Recovery Threat Model** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this scenario examines an adversary who can read or manipulate the user's recovery email. The scope covers regaining access when a user loses a password, MFA, passkey, or authentication device; the goal is to prevent mailbox access from turning into service account takeover.

The key point: **a valid email token proves the presenter has access to that message; it does not by itself prove that person is the legitimate account owner**. Once the mailbox is compromised, cryptographically random tokens, short lifetimes, and single-use enforcement remain necessary, but they do not solve the fact that the token is delivered directly into a channel controlled by the adversary.

After this lesson, learners should be able to:

- Identify assets, adversary capabilities, and trust boundaries associated with recovery email.
- Explain the path from a compromised mailbox to changing passwords, disabling MFA, and enrolling an adversary-controlled device.
- Distinguish independent evidence from multiple verification steps that all depend on the same mailbox.
- Design a recovery flow with controls over tokens, sessions, authentication factor changes, and handling when strong evidence is no longer available.
- State the residual risks of a system where email is the sole recovery evidence.

## 1. Opening scenario: Strong MFA, weak recovery

Lan has an account containing sensitive data. Normal login requires a password and a passkey. Lan's email address is used to receive notifications and password reset links.

An adversary has read access to the mailbox, but does not have the passkey. If the service allows the following sequence, the passkey no longer protects the recovery path:

1. Request a password reset using the email address.
2. Open the link in the mailbox and set a new password.
3. Select "I lost my authentication device."
4. Receive another code via the same mailbox to remove the old passkey.
5. Enroll the adversary's passkey and receive a full session.

Every step may use a valid token. The flaw lies in the authorization policy: the system uses the same compromised channel to replace both the password and an authentication factor that was expected to be independent of email.

Not every "reset password via email" feature carries the same level of risk. If, after changing the password, the system still requires the enrolled passkey to log in, the adversary has not completed account takeover. The threat model must trace through to actual access rights rather than stopping at whether a form was confirmed.

## 2. Assets to protect and defining adversary success

The asset is not merely the password. The recovery flow can alter the entire binding between a person and an account.

| Asset or property | Why it needs protection |
|---|---|
| Account owner binding | Prevent someone with temporary mailbox access from becoming the permanent account owner |
| Passkeys, MFA, and backup codes | Prevent removal of old factors or enrollment of adversary factors |
| Registered email and recovery channels | Prevent changing the address that receives evidence, alerts, and support requests |
| Sessions, refresh tokens, and trusted devices | Prevent the adversary from retaining access after the victim recovers the password |
| Sensitive data and actions | Prevent reading data, exporting data, or altering critical information |
| Legitimate user's ability to recover | Avoid designs that make it easy for an adversary to lock the victim out of the account |
| History and forensic evidence | Preserve an audit trail even if alert emails are deleted |

The adversary's success criteria must be stated clearly. Several distinct objectives include:

- **Takeover:** obtaining a session with sufficient permissions to use the account as the owner.
- **Establishing persistence:** adding a passkey, authorizing an application, or changing recovery channels to ones controlled by the adversary.
- **Locking out the legitimate user:** invalidating the victim's factors or abusing waiting and cancellation workflows.
- **Concealment:** deleting alert emails to delay user detection.
- **Short-term access:** extracting data before recovery is reversed.

A design that blocks adding a new passkey yet issues a session allowing full data download still fails to protect the data asset.

## 3. Capability model: What does the adversary actually control?

Do not collapse all email incidents into a single privilege level. Distinguish the exposure of one message from ongoing mailbox control.

| Variant | Assumed capability | Consequence for recovery |
|---|---|---|
| Single recovery email exposed | Can read one specific token, may not read subsequent emails | That token must be treated as compromised; do not automatically infer long-term full mailbox control |
| Active mailbox read access | Reads new emails, searches history, and retrieves subsequent codes | Resending an OTP via email does not create independent evidence |
| Read, send, and delete access | Receives tokens, impersonates email correspondence, and hides alerts | An email reply or "I confirm" message is insufficient to prove account ownership |
| Persistent access | May persist via email sessions, app permissions, or forwarding rules | Changing the email password alone may not terminate all access paths |
| Multi-channel read access | For example, both mailbox and backup code storage are compromised | Evidence is only independent when the adversary in the model does not control it |

In the primary scenario of this lesson, assume the adversary reads new recovery emails and can monitor the mailbox long enough to participate throughout the workflow. Send, delete, and forwarding capabilities are variants that require additional checks.

**Do not assume** the adversary holds the passkey on the victim's device, separately stored backup codes, or a strongly authenticated session on the service. However, also do not assume those assets are safe if they are synced, stored, or recovered through the very email account that was compromised.

A passkey can resist phishing at login, but the question here is whether passkey recovery or sync account recovery depends on the same mailbox. The entire dependency chain must be examined, not just the technology's name.

### The adversary may know plenty of real information

Email history often contains names, transactions, invoices, service join dates, and support threads. Consequently, questions like "what was your most recent transaction?" or "what date did you sign up?" can be answered accurately by someone reading the mailbox.

Accurate facts help locate and cross-check records, but they do not automatically become secrets proving ownership. The adversary can also use that data to craft a convincing customer support story.

## 4. Trust boundaries: Reading mail does not equal being re-granted full authority

A recovery flow crosses at least four boundaries:

1. From requester to service: it is unknown whether the requester is the account owner.
2. From service to email infrastructure: the token leaves the service's direct control domain.
3. From presented token back to recovery case: must verify the correct account, request instance, purpose, and state.
4. From recovery to authorization: this is where decisions are made on whether factors can be changed, sessions created, and data accessed.

~~~mermaid
flowchart TD
    A["Unverified requester"] --> B["Service creates recovery case"]
    B --> C["Mailbox receives link"]
    X["Adversary controls mailbox"] --> C
    C --> D["Requester presents email token"]
    D --> E["Only confirms email accessibility"]
    E --> F{"Sufficiently strong independent evidence?"}
    F -->|Yes| G["Evaluate policy and complete recovery"]
    F -->|No| H["Enhanced handling or withhold authorization"]
    G --> I["Set up factors and handle sessions"]
~~~

The easiest step to get wrong is relabeling the evidence: turning "token sent to registered email" into "account owner verified."

A security invariant can be stated as follows:

> Mailbox read access alone must never be used to bypass the independent evidence requirements mandated by the account's recovery policy.

This invariant must apply to self-service UIs, APIs, support workflows, and administrative actions. A support process that can bypass it becomes the de facto recovery path of the system.

## 5. Attack paths that must be modeled

### 5.1. Change password then bypass MFA

The adversary uses an email token to change the password. If the completion endpoint automatically issues a full session, the MFA requirement on the login screen has been bypassed.

Two decisions must be made separately: permitting the password change and permitting session creation. If the account still requires enrolled factors, resetting the password must not silently clear that requirement.

### 5.2. "Lost all devices" becomes a shortcut

The fallback flow for lost MFA or passkey sends another email code. Two codes arriving at the same mailbox still sit inside one compromised domain. The adversary did not have to break the second factor; the service allowed replacing that factor with email.

### 5.3. Change email first, recover later

If a low-privilege recovery session is allowed to change the code-receiving email, the adversary can redirect subsequent steps to their own address. Confirming the new address only proves the adversary reads the new address, not that they are authorized to transfer ownership of the old account.

The evidence-receiving channel must be drawn from trusted configuration established prior to the recovery request. Changing a channel is a separate sensitive action that must satisfy corresponding policy.

### 5.4. Consolidating control after initial access

The adversary may add a passkey, generate backup codes, authorize applications, or retain refresh tokens. Afterwards, having the victim change the password back may not be enough to evict the adversary.

The threat model must include credential re-establishment steps and post-recovery persistent access, not just the email receipt step.

### 5.5. Hiding alerts or abusing cancellation mechanisms

An adversary with delete permissions can conceal "your account is being recovered" notifications. If an email link can unconditionally cancel any recovery, someone controlling the mailbox can also continuously obstruct the legitimate user.

Alerting and cancellation are distinct mechanisms: alerting aids detection; cancellation authority changes security state. The evidence threshold for cancellation authority must be decided, alongside a handling path when parties dispute ownership.

### 5.6. Exploiting customer support

The adversary presents accurate details from email history to ask staff to remove MFA or change the recovery address. If support is permitted to change factors based solely on email and profile information, a strict self-service UI is not enough.

Staff permissions, accepted evidence, escalation cases, and approval trails must all belong to the same threat model.

## 6. What evidence remains valuable when email is compromised?

The crucial question is not "how many steps were there?" but "must the adversary cross an additional independent control domain?"

| Evidence | Value in this scenario | Conditions and limitations |
|---|---|---|
| Link or OTP via compromised mailbox | Proves access to the message | Cannot distinguish the victim from the adversary |
| Second email to same mailbox, alias, or shared forwarder | Adds no independence | Different display address does not imply a different control domain |
| Old password | May supplement in some scenarios | May have been exposed in the same incident; unsuitable when recovery goal is a lost password |
| Passkey enrolled prior to incident | Can be strong evidence | Verify the service's ceremony, challenge, RP ID, origin, and user verification per policy; assess sync and recovery dependencies |
| Backup codes generated earlier and kept separately | Can be proof of possession | Must be hard to guess, single-use, and not stored in the compromised mailbox |
| Existing app session | May support verification or objection | A cookie alone does not equal strong authentication; evaluate age, auth level, theft risk, and step-up |
| Another previously registered channel | May supplement evidence | Evaluate actual control; SMS still carries distinct risks such as SIM swap and phishing |
| Device, IP, location, or behavior history | Risk assessment signals | Can be spoofed or change legitimately; not proof of ownership by themselves |
| Identity or records matched via dedicated process | Usable on suitable services | Meaningful only when linked to an established owner; requires verification, anti-spoofing, and data protection controls |

Not every service already knows the user's legal identity. Collecting identity documents at recovery time for a previously anonymous account does not automatically create a reliable link to the original account owner.

Nor should every recovery failure turn into a demand for sensitive documents. Evidence must be commensurate with the asset and the service's identity model.

### Independence must be checked along the entire chain

Suppose backup codes were emailed upon account creation and the user left them sitting in the inbox. When the mailbox is compromised, those codes are no longer independent.

Similarly, two channels may look different yet depend on the same underlying account. How each channel is provisioned and how each channel itself is recovered must be documented.

## 7. Choosing policy based on actual verification capability

### Case A: Sufficiently strong independent evidence remains

For instance, the user lost their password but still has an enrolled passkey. The recovery flow can require that evidence before re-granting appropriate authority.

Policy must define exact evidence per action: changing password, removing old factors, changing email, adding a passkey, and receiving a session. Do not infer all permissions merely from passing one valid step.

### Case B: Supporting signals exist, but are insufficient to conclude

For example, the request originates from a familiar device, yet no authentication factors remain. Signals can help triage for further review, request appropriate evidence, or apply a waiting period.

A waiting period creates an opportunity for detection and response; it **does not by itself turn a mailbox holder into the account owner**. An adversary can be patient and block notifications. For high-risk actions, a waiting period expiring without objection is not necessarily sufficient to grant authority.

### Case C: Email is the only remaining evidence

If the service never established independent evidence, the system cannot reliably distinguish the real user from the adversary using that email data alone.

Two design consequences must be faced directly:

- For assets requiring high assurance, re-granting access may have to be withheld until verification policy is satisfied; some accounts may be unrecoverable.
- If the product intentionally accepts email as the root of trust to prioritize recoverability, it must document that mailbox compromise can lead to account compromise. Good tokens only mitigate other risks on the email path.

This decision must be established in product policy. Support staff should not improvise a bypass around requirements when a requester applies pressure.

Clear policy also reduces situations where users are asked to attempt unmeetable evidence checks or bounced between support channels.

## 8. Designing recovery state so authority is not granted prematurely

One way to structure this is to use a server-side recovery case and separate states by security meaning:

| State | Meaning | Permitted authority |
|---|---|---|
| `REQUESTED` | Request received | No authority over the account |
| `EMAIL_PROVEN` | Valid email token presented | Only continue the recovery case; not yet treated as account owner |
| `EVIDENCE_VERIFIED` | Policy-required evidence satisfied | Transition to wait period or prepare completion per policy |
| `WAITING` | Inside waiting period, if any | No permissions beyond defined limits |
| `READY_TO_COMMIT` | Current completion conditions met | Only permitted to execute approved changes |
| `COMPLETED` | Changes and session decisions applied | Post-recovery access granted per policy |
| `EXPIRED`, `CANCELLED`, `REJECTED` | Case ended without completion | Must not be reused to alter factors or create sessions |

Not every system needs these exact names. What matters is that **each state's permissions are explicit and enforced server-side**.

### Email tokens and recovery cases have different lifecycles

For example, an email token might expire in 15 minutes, while a recovery case may need a longer waiting window. These are illustrative numbers, not universal defaults for every service.

Once the token is accepted, the server records the evidence on the correct case. Do not keep an active email bearer token valid across the entire waiting period. Continuing the case uses a low-privilege context with its own expiration that cannot be switched to another account or purpose.

Recorded evidence also needs freshness limits. If a case waits too long or account state changes, re-evaluation may be required. Do not let a verification from weeks ago become perpetual authority to swap factors.

### Do not allow changing the request after verification

A case approved for password reset must not silently turn into a case removing all MFA. Sensitive actions must be bound to evidence and policy decisions.

Before completing, re-verify at minimum:

- The case is still active and has not been completed, cancelled, or rejected.
- Evidence is sufficient, still aligns with policy, and matches the requested action.
- Any policy-required waiting period has elapsed.
- No changes to authentication factors or recovery channels have invalidated the prior decision.
- Intended changes are still the approved changes.
- A plan for handling post-recovery sessions and persistent access has been determined.

An account security configuration version can be used to detect decisions based on stale state. For example, if the real user just changed the recovery channel, an earlier case should be re-evaluated per policy rather than automatically completed.

## 9. Secure tokens remain necessary, even though they cannot fix a compromised mailbox

Limitations of email must not be taken as a reason to omit token protections. They address different threats: token guessing, unintended token leakage, misuse across purposes, and replay.

### Fundamental properties

- Generate tokens using a cryptographic random source; for example, 32 random bytes for an unguessable bearer token.
- Store a hash or HMAC for lookup rather than the raw token; if using HMAC, manage the key separately from token data.
- Bind the token to the account, recovery case, purpose, issuance timestamp, expiration timestamp, and usage state.
- Use short lifetimes suited to UX and the risk model.
- Accept only once via an atomic operation, preventing two concurrent requests from both succeeding.
- Never allow an email-confirmation token to be used to remove MFA, change recovery channels, or issue a full session.

Hashing is only appropriate when tokens already have high entropy; it does not make a short, guessable code hard to brute-force. For short OTPs, attempt limits, lifetimes, and case scoping must be strictly enforced.

Storing hashes protects better when stored data is exposed; it does not stop someone reading the mailbox from taking the raw token out of the email.

### Avoid consuming tokens merely by visiting a link

Email security scanners or link previewers may open links without intentional user action. Never use a GET request to change passwords, remove factors, or complete recovery.

GET may display a continuation page, while state-changing actions require an appropriate confirmation via POST along with session-context anti-forgery protection. Presenting a token does not constitute consent to arbitrary security changes.

The token-handling page must limit secret leakage via logs, analytics, referrers, and third-party resources. The token can be exchanged for a temporary server-side context followed by redirecting to a clean URL. Never log full URLs containing tokens into monitoring systems.

### Single-use and re-issuance

When multiple recovery requests exist, a clear policy for old and new tokens is needed. One option is for a new token to supersede older tokens within the same case; another permits a bounded count with distinct scopes.

Do not allow an unverified party to endlessly issue new tokens, repeatedly invalidating the victim's legitimate progress. Rate limiting and case stabilization rules should be combined.

Not invalidating old tokens does not mean allowing multiple completions: the final decision must still guarantee each case is applied at most once and competing cases are handled consistently.

## 10. Example server-side authorization logic

The following snippet is pseudocode to illustrate permission boundaries. It is not a production-ready implementation.

~~~text
function proveEmail(rawToken, recoveryContext):
    digest = digestRecoveryToken(rawToken)

    transaction:
        token = lockTokenByDigest(digest)
        require token exists
        require token.expiresAt > now
        require token.usedAt is null
        require token.purpose == "RECOVERY_EMAIL_PROOF"

        attempt = lockRecoveryAttempt(token.attemptId)
        require attempt.accountId == token.accountId
        require recoveryContext is bound to attempt
        require attempt is active

        token.usedAt = now
        attempt.emailProvenAt = now
        recordEvent("RECOVERY_EMAIL_PROVEN", attempt.id)

    return limitedRecoveryContext(attempt.id)
    // Do not create a full account session here.


function completeRecovery(attemptId, limitedContext, proposedChanges):
    require limitedContext is bound to attemptId
    require validSubmissionContext(limitedContext)

    transaction:
        attempt = lockRecoveryAttempt(attemptId)
        account = lockAccount(attempt.accountId)

        require attempt is active and not completed
        require attempt.overallDeadline > now
        require account.securityVersion == attempt.approvedSecurityVersion
        require proposedChanges match attempt.approvedChanges

        decision = evaluateRecoveryPolicy(
            account,
            attempt.evidence,
            attempt.evidenceFreshness,
            attempt.riskSignals,
            proposedChanges
        )

        require decision.allows(proposedChanges)
        require decision.requiredWaitHasElapsed
        require decision.requiredIndependentEvidenceSatisfied

        applyApprovedCredentialChanges(account, proposedChanges)
        applyRevocationBoundary(account, decision.sessionPlan)
        account.securityVersion += 1
        attempt.state = "COMPLETED"
        markCompetingAttemptsAccordingToPolicy(account, attempt)
        enqueueSecurityNotification(account, attempt)
        recordEvent("RECOVERY_COMPLETED", attempt.id)

    return nextAuthenticationStep(decision)
~~~

In a policy allowing email-only recovery, the independent evidence condition might not be required. In that case, the system must record the lower assurance level and accept the corresponding risk; it must not label that decision as resistant to a compromised mailbox attacker.

Several important implementation details:

- Lock ordering and transactions must be consistent to handle concurrency, preventing two cases from both passing checks and applying conflicting changes.
- `approvedChanges` describes the purpose and scope of modifications without storing raw secrets in audit logs.
- Cryptographic evidence must be properly verified before being attached to the case; the policy evaluation function cannot fix evidence that was erroneously recorded.
- If sessions and credentials span multiple services, revocation must take real effect. Merely enqueueing an async revocation job and immediately granting access may leave an access window for the adversary.
- Notifications may use an outbox pattern for retries on failure; enqueueing delivery does not prove the user read the alert.

## 11. Handling sessions and authentication factors after recovery

Recovery completion is a potential ownership-change event. Session policy should depend on the incident type and evidence level, not solely on the fact that the password just changed.

### Do not issue a full session immediately after email proof

A recovery context should have minimal scope, such as only viewing progress and submitting evidence to the specific case. It must not have permission to read data, export data, add a passkey, or authorize applications.

UI restrictions are insufficient. APIs must also reject out-of-scope operations. An adversary can call endpoints directly even when the corresponding button is absent from the page.

### Deciding revocation across existing permissions

Depending on verification results and incident type, the plan may include:

- Revoking sessions and refresh tokens determined to be no longer trustworthy.
- Removing or invalidating device trust markers and associated MFA bypass mechanisms.
- Reviewing authorized applications, API tokens, and long-lived grants; never assume they automatically expire on password change.
- Rotating backup codes if exposure is suspected or if they were used.
- Terminating the completed recovery context and resolving competing recovery cases.

Do not perform sweeping revocations solely upon receiving an unverified email request. If every initiated request logs out all devices, an adversary can cause denial of service without even reading the mailbox.

Conversely, do not always preserve old sessions merely to avoid inconvenience. When evidence indicates sessions or devices were compromised, keeping them can undermine the entire recovery.

### Adding new factors and reopening sensitive permissions

Enrolling a new passkey or MFA must sit behind appropriate recovery conditions. A factor created by someone holding a weak recovery context does not retroactively become strong proof of prior ownership.

For certain high-risk actions, the service may keep restrictions in place for a post-recovery period. However, restrictions must align with actual assets: blocking email changes while still allowing full download of sensitive data may fail data protection goals.

If the mailbox is suspected of still being under adversary control, continuing to send all evidence and alerts there preserves the weakness. An appropriate verification path is required to transition to a trusted channel; access to the new address alone is insufficient to allow the switch.

## 12. Anti-abuse, alerting, and user support

### Multi-dimensional rate limiting

Protect initiation, email resends, token attempts, evidence submissions, and support contacts. Limits can be combined across accounts, cases, request sources, and abuse signals.

IP-only limits can impact users sharing a network and fall short when adversaries rotate sources. Account-only limits can be abused to block a victim from recovering. There must be a way to handle rate-limited legitimate users without creating a verification bypass.

Initiation responses should avoid arbitrarily revealing whether an email address has an account. Still, anti-enumeration does not stop an adversary who already knows the address and has mailbox read access.

### Alerts via pre-established channels

If independent channels or registered trusted devices exist, notifications can be sent for recovery requests, factor changes, and new sessions. Alerts should help users understand:

- Which event occurred and when.
- Which changes are pending or were applied.
- A safe response path if they did not initiate the request.

Never include recovery secrets in notifications. Never treat successful delivery or lack of response as proof the user consented.

If only email exists, alerts remain useful while the real user still accesses the mailbox, though limitations must be noted: the adversary can read or delete them.

### Support must not become a bypass

Staff need rules for email changes, MFA removal, and recovery cancellation. Do not accept "sent an email from that address" as sufficient evidence in the very scenario where the mailbox is compromised.

For sensitive accounts, escalation or appropriate approval may be required. Every permitted exception must carry a reason and an audit trail, not an unbounded policy override.

Legitimate users also need guidance on securing their email channel before continuing to receive new secrets: reviewing email sessions, app permissions, recovery configurations, and forwarding rules. The service should not assume a mailbox is clean solely because the user reports changing their password.

## 13. Observability and investigation without exposing secrets

Useful events include recovery request created, email proof accepted, independent evidence verified, waiting decisions, rejected changes, recovery completed, and session revocation results.

A log record may include:

- Recovery case ID and internal account identifier.
- Event type, timestamp, and policy version.
- Category of evidence used, not the secret content itself.
- Reason codes for approval or denial.
- Appropriately pseudonymized session identifiers and revocation outcomes.

Never write tokens, OTPs, backup codes, cookies, full recovery URLs, or raw verification documents into standard logs. Network, device, and identity records also require appropriate access controls and retention periods.

Patterns worth watching include recovery from a new environment followed by removing factors and adding others, multiple competing cases, or support requests immediately after repeated verification failures. These are signals for investigation or heightened checks, not automatic conclusions that the user is an adversary.

## 14. Self-testing the design with adversarial scenarios

The following table lists design review questions, not test results from a specific system.

| Scenario | Expected outcome |
|---|---|
| Adversary reads email token but lacks enrolled passkey | Cannot bypass independent passkey requirement if policy mandates it |
| Password changed successfully without mandatory MFA | No full session or sensitive permissions granted |
| Adversary receives two codes via the same mailbox | Assurance level is not elevated merely because two confirmations occurred |
| Email proof token used against MFA removal endpoint | Rejected due to wrong purpose or missing authority |
| Two requests present the same token concurrently | Only one succeeds |
| Email scanner opens link via GET | Does not change password, remove factors, or complete recovery |
| Unverified requester changes evidence-receiving email during wait | Rejected or routed to channel-change workflow with separate policy |
| Adversary enrolls new passkey using only weak recovery context | Rejected; new factor cannot be used to legitimize that recovery |
| Nobody objects during waiting period while required evidence is missing | Evidence requirement is not automatically waived |
| Real user changes factors while an old case is waiting | Prior decision is re-evaluated according to security version |
| Adversary repeatedly creates new requests or clicks cancel via email | Cannot easily lock out real user indefinitely; dispute handling exists |
| Password changed but adversary's refresh token persists | Revocation policy detects and handles the incident scope properly |
| Mailbox still has unwanted app permissions or forwarding | Changing email password is not treated as proof the channel is clean |
| Staff receives accurate invoice details from email sender | Does not automatically conclude account owner is verified |
| System lacks any independent evidence | Clearly states assurance limits; does not claim to exclude mailbox-controlling adversaries |

A decisive check for each endpoint is: **what can someone who can only read the mailbox do here?** Answering that question from start through data access reveals implicit privilege escalation steps.

## 15. Reapplying to Lan's scenario

A better design for Lan's passkey-protected account could operate as follows:

1. Email only helps initiate and continue a low-privilege recovery case.
2. If Lan only lost her password, the enrolled passkey is used per policy to authorize the corresponding action.
3. If Lan lost both passkey and device, the service transitions to backup codes or an established verification workflow; it does not default to replacing it with another email OTP.
4. When evidence is insufficient, the case is handled under heightened policy or re-granting access is withheld. Waiting periods do not substitute for required evidence.
5. Upon completion, the service applies only approved changes, handles sessions and persistent grants, and then requires the appropriate next authentication step.
6. New recovery channels are established only after the requester holds sufficient authority. Significant events are logged and notified via existing channels when available.

If Lan has no independent evidence left and the service only has email, no token trick resolves that ambiguity. The system must choose either a risk-acceptance policy or disallow recovery, while helping users set up backup methods in advance.

What to remember is the difference between **secure secret transport** and **verifying the rightful account owner**. A secure recovery flow needs both; under the compromised mailbox attacker model, the second part must be designed assuming the adversary also receives the email.
