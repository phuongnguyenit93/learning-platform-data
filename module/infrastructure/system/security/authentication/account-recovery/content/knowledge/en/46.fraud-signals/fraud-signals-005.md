# Mailbox compromise signal: signs of a compromised mailbox in account recovery

## 1. Why is a mailbox a sensitive trust point?

Many systems use email to send password reset links, verification codes, MFA change notices, and sign-in alerts. When a mailbox is compromised, an attacker can access these messages and exploit the recovery flow itself to gain access to other services.

**Mailbox compromise signal** is a signal indicating that a mailbox associated with an account may be read, used, or controlled by an unauthorized party. This signal changes the level of trust placed in the email channel during recovery decisions.

For example, Mai can still log in to her email, yet an unauthorized application holds mail-reading permissions. An attacker can read an educational platform's recovery link without Mai knowing. Mai's continued normal use of her mailbox does not rule out concurrent access by someone else.

Three conclusions must be separated:

- **Mailbox shows anomalous signs:** requires further evaluation before trusting the email channel.
- **Evidence exists that the mailbox is compromised:** stop relying solely on that channel to approve sensitive changes.
- **The account on this service is compromised:** a separate conclusion requiring evidence about this service itself.

A compromised mailbox can lead to account takeover, but all states should not be lumped into a single "fraudulent user" flag.

## 2. What can be lost when email is no longer trustworthy?

An attacker does not necessarily have to change the mailbox password. A stolen sign-in session, app mail-read permission, delegated access, or forwarding rule can also expose recovery messages.

In a password reset flow, the following sequence can occur:

1. The attacker gains access to the victim's incoming mail.
2. The attacker requests the service to send a recovery link.
3. The link is read from the mailbox or a forwarded copy.
4. The attacker uses the link before the account owner does.
5. The attacker changes the password, then attempts to replace MFA or recovery addresses.
6. Security notifications are read, moved, or deleted to reduce the chance the owner notices.

Random tokens, short lifetimes, and single-use behavior remain necessary, yet those properties do not prove the token recipient is the account owner when the delivery channel is compromised. A single-use token can be used for the first time by an unauthorized party.

According to OWASP, when compromise is suspected, recovery needs to consider independent evidence established beforehand and not rely solely on recently changed recovery details. This supports the principle of not using a suspected channel to self-confirm that the channel is safe. [OWASP, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

## 3. Signal categories and limits of each category

### 3.1. Changes inside the mailbox

Microsoft lists suspicious mailbox rules, missing or deleted mail, unfamiliar messages in Sent Items, and newly added external forwarding as symptoms potentially linked to a compromised mailbox. These are signs warranting investigation; not every forwarding rule is malicious. [Microsoft Learn, Common symptoms of a compromised email account](https://learn.microsoft.com/en-us/defender-office-365/responding-to-a-compromised-email-account#common-symptoms-of-a-compromised-microsoft-365-email-account)

These observations are especially meaningful when backed by a trusted administrative source that knows who made the change and can compare it against legitimate usage.

For instance, a rule moving mail from a service's security address into an obscure folder can hinder detection of unauthorized recovery. However, a user might also organize mail that way intentionally. The system needs context and additional evidence.

### 3.2. Access or security changes

An alert may involve:

- A new authentication method the account owner does not recognize.
- Changes to the email account's own recovery information.
- Unexpected applications or delegates holding mailbox access.
- Access activity identified as suspicious by the email provider.
- A report from a security team that an enterprise identity is under active compromise response.

Each data type has different coverage. An unremarkable sign-in list does not rule out mail being read via an app granted access earlier.

### 3.3. Signs observed at the service undergoing recovery

An external service typically sees only email-send requests, token presentations, and changes on its own account. It may notice an anomalous pattern such as resetting a password and then requesting MFA removal from a new environment.

These observations suggest risk to the recovery transaction; they are not sufficient to conclude the mailbox is compromised. Internal signal names should reflect the actual inference level, such as RECOVERY_PATTERN_ANOMALY rather than CONFIRMED_MAILBOX_COMPROMISE.

| Observation | What may it suggest? | What has it not proven? |
| --- | --- | --- |
| Unexplained new forwarding rule | Mail may be forwarded to another party | The rule creator is definitely an attacker |
| Account owner reports not sending an email | Possible unauthorized access or spoofing | Mailbox was accessed if sender spoofing has not been ruled out |
| Token used very rapidly | Possible automation or mailbox monitoring | Definite compromise; link scanners can also fetch URLs |
| Alert emails not received | Possible filtering, delivery failure, or hiding behavior | Emails were definitely deleted by an attacker |
| Password changed followed by MFA replacement request | Possible takeover chain or user lost device | Mailbox was the initial entry point |
| Provider confirms incident on that exact mailbox | Strong evidence of affected channel | Every account using that address has been taken over |

## 4. What does the service actually see?

Observability is a critical constraint when designing signals.

### 4.1. Mailboxes in an integrated enterprise environment

An organization may have data from an identity provider, email platform, or incident response team. Integration requires appropriate permissions, tenant binding, and clear identity mapping.

Never assume an event for a user in tenant A applies to the same email string in tenant B. If an email address is renamed or reassigned to someone else, the system must check provider identity and binding history, not merely match address strings.

### 4.2. External personal mailboxes

A typical website does not automatically know forwarding rules, session lists, or apps authorized to read a user's Gmail. Without an authorized integration, that state is **unobservable**, not "checked and safe".

Do not ask users to hand over mailbox passwords or send email login codes to support staff for inspection. Do not collect full email contents solely to build a risk signal when there is no corresponding need and authorization.

In many cases, the practical choice is to accept the report, guide the user to secure their email with the provider, and require independent recovery evidence for the service's account.

### 4.3. Previously verified email

The email_verified=true status records a condition verified under the system's mechanism at a point in time. It does not prove the mailbox has never been compromised or is currently accessed only by the account owner.

Similarly:

- SMTP acceptance does not prove the legitimate recipient read the message.
- Email open events are not identity authentication evidence.
- SPF, DKIM, and DMARC do not confirm the recipient mailbox is safe.
- Two email addresses forwarding into the same mailbox are not two independent channels.
- Changing the address to a newly declared mailbox does not by itself solve proving account ownership.

## 5. Representing signals with provenance and timestamps

A mailboxCompromised=true flag lacks data for explainability, correction, and late-event handling. A signal record can be designed as follows:

~~~text
MailboxRiskSignal
  signalId
  issuer
  tenantId
  providerSubjectId
  accountId
  recoveryChannelId
  recoveryChannelVersion
  kind
  confidence
  sourceEventId
  eventTime
  receivedTime
  validUntil
  evidenceReference
  status
~~~

Fields in the example serve distinct purposes:

- **eventTime:** when the event occurred according to the provider source.
- **receivedTime:** when the system received the event.
- **validUntil:** freshness limit of the information used in a decision.
- **recoveryChannelVersion:** channel binding version, preventing an event from being applied to the wrong address after a channel change.
- **evidenceReference:** reference to protected evidence without embedding tokens or mail contents in operational logs.
- **confidence:** confidence level of the conclusion based on source and verification process.

Severity and confidence are two separate dimensions. A claim that "my email was hacked" describes a severe consequence, yet an unverified claim has different confidence than an event confirmed by the provider and incident response team.

The record must also indicate whether data is available. Observation availability can be separated into AVAILABLE, UNAVAILABLE, and NOT_INTEGRATED. Never map UNAVAILABLE to "no risk".

## 6. Authenticating events before affecting accounts

A signal source can become an attack vector if anyone can send spoofed alerts to lock other people's accounts.

For event integrations, controls can include:

1. Verify the issuer per the integration protocol, including signatures, connection authentication, or equivalent mechanisms.
2. Check the exact recipient, tenant, and source permission scope.
3. Map the event to the right identity and recovery channel version.
4. Prevent duplicate processing using the source's event identifier.
5. Evaluate timestamps, lag, and event ordering before updating state.
6. Record the processing decision for traceability without exposing secrets.

Not every source signs events the same way. Mechanisms must match the actual integration contract; a self-asserted issuer field in JSON from the sender does not replace source authentication.

For example, if a compromise alert occurred at 09:00 but arrived at 09:10, the system should review grants issued during that window. If a remediation event occurred at 09:30 and has already been processed, an older alert arriving at 09:40 must not blindly overwrite the entire history while ignoring incident order.

Conversely, an old remediation event must not clear a newer compromise alert. This can be managed via incidentId, versioning, or the source's own ordering comparison mechanism.

## 7. Turning signals into recovery policy

An illustrative policy can distinguish the following situations:

| Email channel status | Decision for email-only recovery | Next handling path |
| --- | --- | --- |
| Provider data not integrated | Apply baseline policy; do not auto-add trust due to lack of alerts | Evaluate evidence and operation risk |
| Unverified report | Record and limit report-abuse risk | Request appropriate additional evidence |
| Corroborated suspicious signs | Pause fast path for sensitive actions | Verify via an independent method |
| Confirmed mailbox compromise | Do not approve using only a token sent to that mailbox | Handle incident and use another recovery flow |
| Appropriate remediation evidence exists | Re-evaluate channel eligibility conditions | Do not auto-restore previously revoked old tokens |

This table is a design example, not a threshold standard for every product.

A strong signal of channel compromise should block relying solely on that channel for sensitive actions. Multiple weak signals like a familiar IP, familiar usage hour, or old cookie should not sum points to override that block.

For unverified reports, avoid turning a "report hacked email" endpoint into an arbitrary account-lockout tool. Additional verification can be required or a specific risky transaction halted instead of disabling all legitimate sign-in access.

Decisions should be tied to the action. Stopping MFA removal via email does not mean rejecting all access via a still-valid security key.

## 8. Alternative evidence must be independent

When email is suspect, the system can consider previously established methods suited to the account and operation assurance level:

- Another still-controlled security key or passkey.
- Unused recovery codes issued prior to the incident.
- Administrative or support process with identity verification per policy.
- Another securely bound recovery channel that does not share dependency on the affected mailbox.

Do not treat two codes sent to the same mailbox as two independent pieces of evidence. Reading an email and entering an email OTP still rely on the same mail access.

Indirect dependencies must also be checked. A backup address that auto-forwards to the compromised mailbox may not be independent. A method registered after an attacker gained control should not automatically count as historical evidence of the account owner.

If a passkey is chosen as alternative evidence, evaluate its storage model, sync behavior, and actual bindings. Do not assert it lies outside the same compromise scope merely from the method's category name.

## 9. Handling pending grants and races with new events

A signal can arrive after a reset email has already been sent. In that case, blocking only new token issuance is insufficient.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery service
    participant S as Security state
    participant E as Email signal source
    U->>R: Start password reset
    R->>S: Read version and channel policy
    R-->>U: Issue scoped grant
    E->>S: Verified compromise event
    S->>S: Update state and version
    U->>R: Present token to complete
    R->>S: Recheck grant and current state
    S-->>R: Channel no longer sufficiently trusted
    R-->>U: Require another verification method
~~~

One design approach is binding grants to the security state version of the account and channel. Upon receiving an impactful event, the system increments the version or revokes related grants.

Pseudocode for the completion step:

~~~text
completeRecovery(rawToken, requestedAction):
    grant = lookupGrantByDigest(rawToken)
    require grant is issued, unexpired and not consumed
    require grant.action == requestedAction

    begin transaction
        lock grant and account security state
        recheck grant state and expiry
        require grant.securityVersion == currentSecurityVersion

        channel = loadCurrentRecoveryChannel(grant.channelId)
        require channel.version == grant.channelVersion

        decision = evaluateCurrentPolicy(
            action = requestedAction,
            verifiedEvidence = grant.evidence,
            channelState = channel.securityState
        )
        require decision permits this exact action

        apply authorized change
        consume grant
        record durable audit event
    commit transaction
~~~

An initial read can support lookup, but decision conditions must be rechecked inside the concurrency mechanism guarding the mutation. Checking once and reusing that result indefinitely leaves a gap between evaluation and execution.

In distributed architectures, signal sources, recovery databases, and sessions may not update simultaneously. Define lag windows, staleness markers, and appropriate version or revocation checks. Diagrams do not guarantee all external events are known instantaneously.

## 10. Mailbox remediation and account recovery are two separate scopes

The account owner must address the mailbox with the email provider or authorized mail administration team. Google advises reviewing security events, devices, and Gmail settings such as filters or forwarding rules not created by the user. [Google Account Help, Secure a hacked or compromised Google Account](https://support.google.com/accounts/answer/6294825)

The service undergoing recovery should not declare the mailbox safe merely because the user clicks "I changed my email password". That statement is an input to evaluate; re-trust conditions must fit assurance levels and actual observability.

Microsoft includes revoking access, reviewing MFA methods, and checking authorized apps in its compromised email response workflow. This shows password rotation is only one part of remediation. [Microsoft Learn, Secure and restore email functionality](https://learn.microsoft.com/en-us/defender-office-365/responding-to-a-compromised-email-account#secure-and-restore-email-functionality-for-a-compromised-microsoft-365-mail-enabled-account)

On the service itself, after verifying the account owner via an appropriate process, it may be necessary to:

- Revoke sessions and refresh tokens within the incident scope.
- Invalidate outstanding recovery links or grants.
- Review authentication methods and recovery channels altered without authorization.
- Re-register channels through a flow with re-authentication and appropriate notifications.
- Record the rationale for re-enabling channel usage and the decision scope.

Do not automatically restore an old address just because it previously existed. That address may have been abandoned, reassigned, or changed due to a prior incident. Do not send new recovery secrets to a suspected channel as the sole verification step.

Waiting periods can aid operations, but elapsed time alone does not prove the compromise has ended.

## 11. Notifications, privacy, and operations

Notifications sent to a suspected mailbox may still be useful per policy, but non-response must not be treated as consent. An attacker can read or hide notifications.

If another registered and eligible notification channel exists, the system can use it to guide the account owner on next steps. Notification content should avoid exposing tokens, full addresses of other channels, or details helping unauthorized parties expand access.

Public interfaces should express outcomes in scoped terms:

> This request requires an additional registered verification method. Please continue with an available security option or the support recovery process.

Do not tell unverified parties specifics such as which mail-reading app the provider detected, which tenant the mailbox belongs to, or whether the account exists.

Operational data should focus on event IDs, source, timestamps, channel scope, and decision reasons. Store email contents or sensitive data only when there is a clear purpose, proper access control, and retention policy.

Useful metrics include:

- Latency from receiving a signal to stopping acceptance of related grants.
- Number of completions blocked due to channel state changes.
- Rate of verified reports and rate of misrouted cases.
- Number of accounts affected by events that could not be mapped to the right identity.
- Time taken by legitimate users to complete recovery via alternative methods.

A system that blocks many requests is not necessarily detecting well. Monitor both legitimate users' ability to finish recovery and attackers' ability to cause disruption via false alerts.

## 12. Practice scenario

An's account uses a verified email address. At 08:00, the service issues a password reset link. At 08:03, the administration system receives a corroborated event indicating unauthorized mailbox access; the recovery service receives the event at 08:05. At 08:06, a party presents the valid reset token and requests MFA removal.

Analyze:

1. What does the valid token prove in this scenario?
2. Does password reset authority permit removing MFA?
3. How should the grant issued at 08:00 be handled when the event arrives at 08:05?
4. If An still has a previously registered security key, what conditions are required to use that method?
5. Is a backup email that auto-forwards to the affected mailbox independent?
6. If An reports having changed the email password, what else must the system decide before reusing the channel?
7. If the alert arrived late after account changes occurred, which sessions and changes need review?

Designs must clearly state signal sources, confidence levels, restricted actions, alternative evidence, and pending-transaction handling. Adding an alert flag without changing authorization decisions will not prevent account takeover through a mailbox.
