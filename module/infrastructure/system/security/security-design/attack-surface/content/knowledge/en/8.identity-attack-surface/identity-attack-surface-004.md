# Account recovery

Account recovery is the set of processes that help users regain access when they forget a password, lose an authentication device, lose recovery codes, change phone numbers, or suspect credential compromise. These workflows may involve resetting a password, re-enrolling a multi-factor authentication (MFA) method, restoring a passkey, verifying identity, or escalating a request to support.

Within the identity attack surface, account recovery is a high-privilege entry point. Requesters typically cannot use their primary authentication factor, so the system must decide what evidence suffices to confirm they own the account. If recovery is significantly weaker than normal login, attackers can bypass MFA or passwords by targeting email, phone numbers, recovery codes, or support staff.

Good design balances legitimate recoverability against identity assurance. Every method must have a defined scope, risk level, required evidence, limits, and monitoring workflow. Account recovery must be treated as part of the identity lifecycle that can alter access rights and must leave an audit trail.

## 1. Account recovery in the identity attack surface

An account often has multiple recovery paths:

- Password reset via a verified email.
- Verification via phone number or OTP code.
- Using pre-generated recovery codes.
- Using a backup passkey or security key.
- Verifying via an already-trusted device or active session.
- Help desk or administrator verification per procedure.
- Recovery via the Identity Provider (IdP) in an SSO environment.
- Rotating credentials or restoring access for service accounts per operational procedures.

Each recovery path can become a distinct weak point. For example, an account using phishing-resistant passkeys that allows MFA resets via a single phone call to the help desk can be taken over through the support process. Similarly, a recovery email becomes an entry vector if that mailbox lacks strong protection.

Inventory recovery methods alongside login methods. For each method, record:

- Applicable account types and user groups.
- Accepted factors or evidence.
- Execution channel and responsible systems.
- Required identity assurance level.
- Eligibility conditions and escalation triggers.
- Expiration, attempt limits, and anti-abuse controls.
- Post-recovery actions such as session revocation, notifications, and review.
- Business owner, technical owner, and audit evidence sources.

## 2. Common recovery scenarios

| Scenario | Need | Risks to consider |
|---|---|---|
| Forgotten password | Set a new password after verifying account control | Account enumeration, exposed or reused reset tokens |
| Lost MFA phone | Enroll a new MFA method | Attackers abusing device-replacement workflows |
| Lost passkey or security key | Use backup method or elevated verification | Downgrading from phishing-resistant auth to a weak channel |
| Lost recovery codes | Prove identity via another method and generate a new set | Old codes remaining valid or exposed |
| Lost access to email/phone | Update verified contact channel | Attackers swapping channels to control subsequent recoveries |
| Suspected account compromise | Lock or restrict account, verify, and recover safely | Attacker retaining old sessions, tokens, or factors |
| Employee departure or role change | Transfer or revoke access | Recovery flows used to retain access after employment ends |
| Admin account lost factor | Controlled restoration of admin access | High impact on tenants, systems, and data |
| SSO account | Recover at the authoritative IdP | Desynchronized local resets or bypassing IdP policies |
| Service account | Rotate secrets/certificates and update workloads | Old credentials staying active or breaking automated dependencies |

Do not apply a single workflow to every account class. Standard user accounts, admin accounts, financial accounts, and service accounts carry different impact levels. Recovery methods must match the privileges and data accessible to the account.

## 3. Verifying identity before recovery

Recovery aims to verify that the requester controls the account or is authorized to represent the account owner. A single email address, phone number, or piece of personal info is not always sufficient proof.

Multiple types of evidence can be used:

- **Pre-registered backup factors:** recovery codes, a second security key, or a passkey on another device.
- **Trusted active session:** a previously authenticated session capable of step-up authentication to update factors.
- **Verified contact channel:** previously registered email or phone number, with appropriate assurance.
- **Enhanced identity verification:** supervised workflows or evidence per organizational policy for high-impact accounts.
- **Organizational confirmation:** for enterprise accounts, confirmation from an administrator or designated manager via an independent workflow.
- **Identity Provider evidence:** verification status and events provided by an authoritative IdP.

Evaluate the reliability of each piece of evidence. Knowing a name, date of birth, job title, address, or public details generally does not prove the requester controls the account. Security questions based on guessable or publicly discoverable personal information should not be considered strong verification factors.

For high-privilege accounts, require independent evidence or additional approval steps. Never let the very channel being modified serve as the sole proof for modifying it. For example, if a user lost access to their email, do not simply send a code to a newly supplied email address.

## 4. Secure password recovery

The password reset flow usually starts when a user enters a username or email address. The system must avoid disclosing whether the account exists while protecting the reset credential.

A reference workflow:

1. User submits a request via the official interface.
2. System returns a generic response without revealing account existence or status.
3. If the account is valid and eligible, the system sends instructions to the previously verified channel.
4. User opens the link or enters the recovery code.
5. Server validates token, expiration, target account, purpose, and usage state.
6. User sets a new password per policy.
7. Token is invalidated immediately upon successful use.
8. System sends a change notification and enforces session revocation policy.
9. Event is recorded in audit logs and linked to the account record.

Reset tokens must be generated via a cryptographically secure random number generator, have strong entropy, bind to the exact account and purpose, be short-lived, and be single-use. Servers should store a hash of the token rather than a directly usable value. When issuing a new token, invalidate older tokens per policy to avoid leaving multiple valid links active.

If tokens pass through URLs, minimize exposure via access logs, browser history, analytics, and Referer headers. Reset pages must not load unneeded third-party scripts or content; set an appropriate Referrer-Policy, avoid logging sensitive query strings, and never forward tokens to other domains. Once validated, exchange the token for scoped reset state and remove the token from the visible URL.

Never send new passwords via email or SMS. Users should set their own password on the official page after completing verification.

## 5. Preventing account enumeration and recovery abuse

Attackers can use forgot-password features to find valid usernames or emails. Differences in response body, status codes, or processing times can leak account existence.

Controls to apply:

- Return generic messages for both valid and invalid accounts.
- Avoid noticeable processing time disparities between the two cases.
- Rate limit by IP, account, device, or suitable signals.
- Apply cooldowns after consecutive requests.
- Prevent mass email or SMS flooding that harasses users.
- Monitor request distribution, verification failures, and automated behavior.
- Use CAPTCHA or anti-bot mechanisms as an additional layer when needed, never as proof of identity.
- Never lock accounts solely due to high reset request volume, as this enables DoS.

Design limits so they are not easily bypassed via IP rotation and do not lock legitimate users out for prolonged periods. For high-risk accounts, increase verification requirements or pause sensitive modifications while maintaining an official support channel.

## 6. Recovering MFA, passkeys, and security keys

MFA reset is typically more sensitive than password reset because it can strip away a major protective layer. If a user loses a device, verify identity via a backup factor or a workflow with commensurate assurance.

Principles:

- Allow pre-registering multiple backup factors where the risk model permits.
- Encourage users to store recovery codes securely away from their primary device.
- When a trusted session exists, require step-up with an existing factor before modifying MFA.
- For lost devices, disable the old factor after verification and enroll the new one.
- Notify via previously verified channels before or immediately after changes.
- Apply cooling-off periods or extra approvals for high-privilege accounts.
- Revoke sessions and tokens proportionate to suspected compromise.
- Log which factor was removed, which was added, and who acted.

Never allow silent downgrades from phishing-resistant passkeys or security keys to SMS simply because the user selected "no longer have device." If a weaker fallback is unavoidable, restrict privileges during recovery, increase monitoring, and enforce a plan to restore the account to its original assurance level.

With passkeys, users may have synced or device-bound credentials. Workflows must identify which credential was lost, which remain usable, and how to revoke suspected compromised credentials. Avoid wiping all passkeys by default when only one device is lost if doing so locks out legitimate access.

## 7. Recovery codes and backup factors

Recovery codes are pre-generated fallback codes enabling users to recover access when losing primary authentication methods. Because these codes can substitute for a factor, manage them as sensitive credentials.

Secure design requires:

- Generating codes via a cryptographic RNG with high unpredictability.
- Making each code single-use.
- Storing hashes or equivalent protected verifiers server-side.
- Never redisplaying old codes once the user leaves the generation screen.
- Instructing users to store codes separately and securely.
- Never sending the full set of codes over email or support channels.
- Alerting when codes are regenerated and invalidating the old set.
- Limiting attempts and monitoring anomalous usage.
- Allowing generation of a fresh set after verifying via an appropriate method.

When a recovery code is used, notify the user and consider prompting enrollment of a new backup factor. Never leave a used code valid or allow unlimited guesses.

## 8. Changing email, phone number, and recovery channels

Emails and phone numbers are frequently used for alerts or recovery. Modifying these channels can grant long-term control over an account, so treat them as sensitive operations.

A secure update flow generally involves:

1. Requiring the user to re-authenticate with an existing factor or step-up method.
2. Sending confirmation to the current verified channel.
3. Verifying the new channel via a separate challenge.
4. Notifying both old and new channels of the change where appropriate.
5. Applying a cooling-off period or restricting sensitive actions if risk is high.
6. Updating inventory and audit logs.
7. Revoking tokens or sessions if signs of compromise exist.

Never allow changing a recovery email and immediately using that new email to reset the password without an independent verification step. If the old channel is inaccessible, route the request to an enhanced recovery workflow rather than skipping verification.

SMS is vulnerable to SIM swaps, message rerouting, and phone number hijacking. Email is vulnerable to takeover or auto-forwarding. Neither channel should serve as the sole factor for sensitive accounts. Prefer passkeys, security keys, or higher-assurance backup factors where suitable.

## 9. Help desk and human-assisted recovery

Help desks frequently handle cases where users lose all factors or cannot complete self-service flows. This is a prime social engineering target because support staff can be asked to change MFA, email, phone numbers, or account privileges.

Support procedures should include:

- Standardized, testable, and trainable identity verification scripts.
- Approved internal data sources for cross-checking, avoiding reliance on public information.
- Callbacks to pre-registered numbers or channels if still trustworthy.
- Dual-person approval or independent escalation for privileged accounts.
- Cooling-off periods and notifications to old channels for high-risk changes.
- Recording the handling agent, reviewed evidence, decision, and exception rationale.
- Rules to reject high-pressure requests, policy bypasses, or requests for secrecy from the owner.
- Training on impersonation, deepfakes, social engineering, and urgency abuse.

Never use manager names, birthdates, addresses, or easily searchable info as strong proof. Never allow support staff to set passwords directly or ask users to read passwords or OTPs aloud. Support tools should issue scoped, time-bound, auditable recovery flows.

## 10. Recovering administrative and high-privilege accounts

Admin accounts can alter policies, create identities, access broad data, or control infrastructure. Therefore, recovery demands higher assurance than standard accounts.

Typical controls needed:

- Use dedicated admin accounts separate from daily-use accounts.
- Maintain multiple designated admins and controlled backup procedures.
- Prefer phishing-resistant factors such as security keys or appropriate passkeys.
- Require independent verification and two-person approval for MFA resets or restoring privileged access.
- Send notifications to multiple verified admin channels.
- Apply cooling-off periods for sensitive changes when emergency response is not impacted.
- Write immutable or properly protected audit logs.
- Review post-recovery activity and confirm privileges are accurately scoped.
- Maintain a dedicated, periodically tested, and tightly monitored break-glass procedure.

Break-glass accounts must be secured, access-inventoried, and tested for usability. Emergency account use must trigger immediate alerts, require justification and approver records, and force credential rotation afterward. Never turn break-glass into a routine recovery path.

## 11. SSO, federated accounts, and service accounts

In SSO environments, the central identity provider is usually the authority for verifying and recovering accounts. Relying applications should redirect users to the IdP's workflow and avoid local reset mechanisms that bypass centralized authentication policies.

Check:

- Does the application trust the exact IdP issuer and tenant?
- Are account disablement or credential reset events propagated to the application?
- Are app sessions and refresh tokens revoked when an account is locked or recovered?
- Do linked social or third-party accounts have clear recovery rules?
- Are any unexpected local fallback accounts still active?

Service accounts should not go through human forgot-password flows. When workload credentials are lost or suspected exposed, owners must rotate secrets, certificates, or keys via secret managers and approved pipelines. Update consumers, revoke old credentials after verification, and audit usage logs. Avoid sending new secrets via chat, email, or tickets.

## 12. Sessions, tokens, and post-recovery verification

Changing a password or MFA does not automatically strip an attacker of access. They may still hold session cookies, refresh tokens, API tokens, trusted devices, or previously issued app credentials.

Post-recovery policy should consider:

- Revoking existing login sessions.
- Revoking or rotating refresh tokens and applicable long-lived tokens.
- Removing or flagging lost trusted devices.
- Disabling suspected compromised MFA factors or passkeys.
- Reviewing authorized OAuth apps and user-created API keys.
- Forcing re-authentication prior to sensitive actions.
- Inspecting recent activity for anomalies.
- Notifying the user of results and account protection guidance.

For simple forgotten passwords without signs of compromise, apply risk-based session revocation policies and inform the user clearly. If account takeover is suspected, revoke all potentially affected sessions and credentials, force re-authentication, and inspect anomalous activity.

## 13. Monitoring and responding to recovery abuse

Recovery events must be logged as security events. Notable signals:

- Multiple reset requests for a single account or account range.
- Recovery requests from unusual devices, locations, or networks.
- Email or phone changes immediately preceding a password reset.
- MFA resets followed by new device logins or privileged actions.
- Multiple help desk requests targeting admin accounts.
- Recovery codes used after a series of failed logins.
- Reused, expired, or anomalous-source reset tokens.
- A support agent executing recovery counts exceeding normal baselines.
- Multiple accounts requesting factor changes within a short window.

Audit logs should capture account ID, recovery type, timestamp, channel, outcome, added/removed factors, handler, request source, and correlation ID. Avoid logging raw tokens, OTPs, passwords, recovery codes, or sensitive verification artifacts.

When abuse is detected, pause recovery operations, require elevated verification, revoke sessions, or escalate to incident response depending on severity. Ensure defensive restrictions do not let attackers lock legitimate users out of their accounts.

## 14. Example: user loses MFA phone

An employee loses their phone containing an authenticator app and loses access to synced passkeys on that device. They still hold a pre-registered backup security key.

A secure handling flow could be:

1. User visits the official recovery page and selects lost device.
2. System does not disclose account information via public messages.
3. User verifies using the backup security key.
4. System requires step-up before modifying MFA factors.
5. User confirms the lost device and requests removing the factor tied to it.
6. System disables the old factor, writes an audit event, and notifies via a verified channel.
7. User enrolls a new authenticator app or passkey and generates a fresh set of recovery codes.
8. Potentially affected sessions or tokens are revoked per policy.
9. Owners or support intervene only if anomalies appear or the user cannot use backup factors.

If the user has no backup factors remaining, route the request to an elevated verification workflow. Never allow bypassing MFA simply because a caller claims they lost their device.

## 15. Metrics for tracking account recovery effectiveness

Metrics should reflect both legitimate recoverability and takeover resistance:

- **Recovery success rate:** valid completed requests over total valid requests.
- **Median recovery time:** elapsed time from request to regaining access.
- **Help desk escalation rate:** indicates self-service effectiveness and friction points.
- **Rejected or risk-flagged request rate:** analyze root causes to prevent false rejections.
- **Detected account enumeration rate:** account probing attempts via recovery endpoints.
- **Anomalous MFA reset count:** especially for privileged accounts.
- **Fully notified and audited recovery rate:** measures traceability.
- **Policy-compliant session/token revocation rate:** reflects post-recovery hygiene.
- **Takeover incidents originating from recovery:** key metric for reviewing design and workflows.
- **Accounts with valid backup factors:** helps reduce reliance on the help desk.

Do not optimize solely for recovery speed or completion rate. An overly easy workflow increases takeovers; an overly difficult one drives users to unofficial support channels. Analyze user experience, identity assurance, and real incidents together.

## 16. Account recovery review checklist

When designing or auditing a recovery workflow, check:

- [ ] Are supported recovery scenarios and account types clearly defined?
- [ ] Does each method have clear identity assurance levels and accepted evidence?
- [ ] Are recovery channels pre-verified and unchangeable within the same flow?
- [ ] Are generic messages used to limit account enumeration?
- [ ] Are reset tokens cryptographically random, short-lived, purpose-bound, and single-use?
- [ ] Are tokens and recovery codes protected in storage, transit, and logging?
- [ ] Do MFA resets require independent evidence or appropriate step-up?
- [ ] Do email, phone, and recovery channel changes verify both old and new channels where feasible?
- [ ] Does the help desk have clear verification, approval, callback, and audit procedures?
- [ ] Do admin accounts have stronger controls and separate break-glass workflows?
- [ ] Are SSO accounts recovered at the authoritative IdP?
- [ ] Do service accounts have dedicated credential rotation workflows?
- [ ] Are sessions, refresh tokens, API keys, and trusted devices handled post-recovery?
- [ ] Are users notified about recoveries and factor modifications?
- [ ] Are logs sufficient for investigation without containing passwords, OTPs, or tokens?
- [ ] Are alerts and response playbooks in place for anomalous recovery behavior?
- [ ] Are recovery metrics reviewed alongside takeovers and false rejections?

Account recovery is a core component of the identity attack surface because it decides who can regain account control when primary authentication factors are unavailable. When workflows require evidence proportionate to privilege, protect tokens and recovery channels, govern the help desk, revoke sessions, and monitor changes, organizations can support legitimate users while curbing account takeover paths.
