# Recovery usability — Designing usable and secure account recovery experiences

> **Chapter:** User Experience  
> **Topic:** Recovery usability

**Recovery usability** is the ability to help users restore access to their account in an understandable, completable, accessible, and secure way when they lose a device, forget a password, can no longer use an authenticator, or lose access to a recovery channel. A good recovery flow helps users understand what they must do, know what happens next, and complete the process properly without guessing, contacting support repeatedly, or accidentally weakening account security.

Account recovery is one of the most sensitive experiences in a product. Users typically go through it while stressed, after losing a device, changing phone numbers, switching jobs, or losing access to an old email. If the interface is confusing, they may pick the wrong account, submit duplicate requests, share recovery codes with someone impersonating support, or enroll a new authenticator on an attacker’s device. If the flow is too permissive, recovery becomes a weaker backdoor than normal login. Therefore, usability and security must be designed together.

This lesson belongs to **SECURITY_AUTHENTICATION_FUNDAMENTALS**, connecting credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will design recovery experiences based on state and risk level, explain verification steps clearly, support multiple devices and methods, protect users from phishing/social engineering, meet accessibility standards, and measure both completion rates and security outcomes.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain recovery usability and distinguish usability from lowering authentication assurance.
2. Model the user journey from losing access to having the account restored.
3. Design copy, states, navigation, and notifications for each recovery type.
4. Help users choose the right account and registered method without leaking sensitive information.
5. Design experiences for password reset, MFA recovery, passkey replacement, and certificate renewal.
6. Explain TTL, one-time codes, cooldowns, approvals, and session revocation in plain language.
7. Support multi-device users, multi-tenant users, users with disabilities, and users with limited network connectivity.
8. Prevent recovery flows from being abused via enumeration, phishing, social engineering, and helpdesk abuse.
9. Build notifications, self-service guidance, and safe escalation to support.
10. Measure completion, abandonment, recovery time, false rejection, support contacts, and security outcomes.

## 2. What is recovery usability?

Recovery usability is the extent to which users can complete the recovery process as intended with reasonable effort, understand the requirements, and avoid preventable errors. It comprises several factors:

- **Discoverability:** users can find the recovery path when login fails;
- **Comprehension:** they understand what they are verifying and why;
- **Learnability:** they can follow instructions without knowing security jargon;
- **Efficiency:** they do not have to repeat steps or enter unnecessary information;
- **Accessibility:** usable with assistive technologies and diverse abilities;
- **Error recovery:** they understand how to handle wrong codes, expired codes, or unavailable devices;
- **Trust:** they recognize pages and notifications as official;
- **Security:** they are not led down shortcuts that compromise account protection.

### 2.1. Usability does not mean skipping verification steps

A flow with fewer steps that allows anyone knowing an email address to change the password is not a good experience. It shifts risk onto users and the organization. The goal is to make required steps clear, straightforward, and commensurate with risk.

### 2.2. Recovery is a journey, not just a form

Users need to know:
1. Where to start recovery;
2. What the system needs to verify;
3. Which methods can be used;
4. What to do if those methods are no longer available;
5. When results will arrive;
6. What changes after recovery;
7. How to report if they did not request recovery.

## 3. Scenarios where users need recovery

Do not assume every user encounters the same problem.

| Scenario | User need | UX support required |
| --- | --- | --- |
| Forgotten password | Reset password | Brief guidance, secure verification |
| Lost phone | Cannot use TOTP/push/passkey on device | Select backup authenticator |
| Lost security key | Primary hardware key gone | Use backup key or recovery flow |
| Changed phone number | Cannot receive SMS | Verify with another factor before changing number |
| Lost old email | No access to recovery inbox | Recovery with proofing and support |
| Broken device | Lost platform authenticator | Use another device or key |
| Passkey not synced | Credential missing on new device | Explain other passkey options |
| Locked account | Cannot sign in due to policy | Explain remediation steps and support path |
| Suspected compromise | User needs to regain control | Safe recovery, revoke sessions/credentials |
| Switched organization/tenant | No longer has access in old tenant | Distinguish account identity and membership |
| Expired certificate | Workload/device cannot authenticate | Renewal/rotation workflow |
| IdP/SSO outage | Cannot sign in via federation | Outage notice and approved options |

### 3.1. Distinguish user problems from outages

If an identity provider is down, do not funnel users through password reset as if they forgot their password. Notifications should state clearly that the service is experiencing an interruption, account state has not changed, and when to retry if reliable estimates exist.

### 3.2. Do not force users to self-diagnose

Avoid messages like “authentication context invalid” or “credential binding failure”. Describe what users can do next: try a registered device, use a backup security key, or contact official support.

## 4. Principles for designing recovery experiences

### 4.1. Be clear before requesting action

Briefly state the purpose of a verification step, what data will be used, and what happens afterward. Never ask users to enter codes or scan identity documents without explaining why.

### 4.2. One step, one purpose

Each screen should have one primary task: identify the account, choose a method, enter a code, verify identity, create a new credential, or finish. Avoid mixing multiple sensitive decisions on a single screen.

### 4.3. Preserve context

Show which type of account the user is recovering at a safe level of detail, the chosen method, and current progress. Never display full email addresses, phone numbers, or account details before verification.

### 4.4. Provide a safe way back

Users need to fix wrong choices or pick another method. However, going back must never allow old tokens to be reused, bypass cooldowns, or switch the subject of an open transaction.

### 4.5. Avoid coercion and false urgency

Do not use panic-inducing countdowns or threatening language. If a waiting period exists for security reasons, explain its purpose, expected duration, and how updates will arrive.

### 4.6. Do not promise what the system cannot guarantee

Do not claim “your account is now secure” simply because a password was reset. Describe accurately: the password was changed, old sessions are being revoked, or certain devices may need to sign in again.

## 5. Recovery journey and state model

A recovery flow can use a state machine so every displayed state corresponds to server state.

~~~mermaid
stateDiagram-v2
    [*] --> Start
    Start --> IdentifierSubmitted
    IdentifierSubmitted --> MethodSelection
    MethodSelection --> ProofPending
    ProofPending --> ProofVerified
    ProofPending --> RetryOrHelp
    ProofVerified --> ApprovalOrCooldown
    ApprovalOrCooldown --> CredentialReplacement
    CredentialReplacement --> SessionReview
    SessionReview --> Completed
    RetryOrHelp --> ProofPending
    RetryOrHelp --> SupportReview
    SupportReview --> CredentialReplacement
    Completed --> [*]
~~~

Possible states include:
- Start;
- Identifier submitted;
- Request accepted;
- Method selected;
- Proof pending;
- Proof verified;
- Approval pending;
- Cooldown;
- Credential replacement;
- Session review;
- Completed;
- Expired/cancelled;
- Support review;
- Denied.

### 5.1. UI must reflect server state

Never let the frontend mark a flow completed merely upon sending a request. Every step must receive server confirmation and handle retries/idempotency. When reloading or switching devices, users should resume progress via a safe transaction handle rather than a secret token exposed in the URL.

### 5.2. States must not leak account existence

Public responses for existing and nonexistent accounts may need to be identical. The UI can say: “If these details match an account, we will send instructions to the registered channel.” Detailed states should appear only after sufficient verification.

## 6. Starting recovery and selecting the right account

### 6.1. Identifier input

Clarify whether users can enter an email, username, or organization ID. Normalize whitespace and formatting on the server. Support paste and password managers; never alter input in ways that change its meaning.

### 6.2. Multi-account

One person may hold personal and work accounts or belong to multiple tenants. UX should help them pick the right context using permitted public info, such as a public organization name or tenant logo, without exposing private memberships.

### 6.3. Masked destination

After appropriate verification, hints such as a partially masked email or the last few digits of a phone number can be shown. Never expose detailed hints to unauthenticated callers because that enables account enumeration.

### 6.4. Account not found

Use neutral copy and offer helpful guidance:
- Check for typos;
- Try another identifier used during registration;
- Check organization domain if using SSO;
- Contact support via the official website/app.

Never confirm that an account does not exist if privacy policy requires hiding status.

## 7. Choosing a recovery method

Display only methods the user actually registered and policy permits. Never suggest an unverified factor as if it belonged to the account.

### 7.1. Selection order

You can prioritize:
1. Another registered passkey/security key;
2. An independent backup authenticator;
3. Recovery codes;
4. Other factors aligned with assurance policy;
5. Identity proofing or controlled support.

The exact order depends on risk and account class. Administrators may be restricted to backup phishing-resistant authenticators or approved break-glass procedures.

### 7.2. Explaining trade-offs

Do not require users to understand factor jargon. You can say:
- “Use a registered backup security key”;
- “Use an authenticator app on another device”;
- “Enter a recovery code you saved earlier”.

Avoid describing SMS/email OTP as phishing-resistant. Do not lead users to think all methods are equally secure.

### 7.3. No available method

Provide clear next steps: identity proofing process, expected processing time, any required documents, and official support channels. Never ask users to send passwords, OTPs, or recovery codes to staff.

## 8. Password reset usability

### 8.1. New password form

- Display password requirements clearly before input;
- Allow paste and password managers;
- Provide a show/hide password button;
- Use appropriate autocomplete attributes;
- Report specific unmet requirements without disclosing secret policies;
- Do not force pointless repeated password changes;
- Do not wipe entered content on unrelated errors;
- Never log passwords in analytics or telemetry.

### 8.2. Understandable password policy

If a minimum length exists, display it before submission. Avoid hard-to-remember character-composition rules unless policy requires them. Apply breached-password screening and server-side checks; do not rely solely on a client-side “strength meter” indicator.

### 8.3. After the reset

Clearly state:
- The password has been changed;
- Whether other devices must sign in again;
- That old sessions may be terminated;
- Whether MFA/passkeys remain active or need review;
- How to report if the user did not request the reset.

Never automatically sign the user into a session carrying higher assurance than the proof just completed.

## 9. Passkey and security key recovery usability

Passkeys may sync across devices or remain bound to a specific device/security key. UX must help users understand the distinction well enough to choose properly.

### 9.1. Losing one device

If the user still has another device with a passkey, guide them to try that device. If using a backup security key, explain how to connect via USB/NFC/Bluetooth per platform without requiring unnecessary software installs.

### 9.2. Passkey not found

Messages should avoid asserting the passkey was deleted. The credential might reside in another browser profile, a different sync account, or another device. Provide checklist steps:
- Correct browser/profile;
- Correct sync account;
- Device supports passkeys;
- Bluetooth/nearby device if cross-device flow requires it;
- Backup security key.

### 9.3. Adding a new passkey

Only after recovery proof satisfies policy. The screen should:
- Explain the passkey will be used to sign in;
- Ask for a recognizable device name;
- Show where credentials can be managed/removed;
- Confirm when enrollment finishes;
- Prompt saving backup methods.

### 9.4. Revoking a lost passkey

Explain that the system can disable the credential server-side, though it cannot necessarily erase the private key from a lost device. Users need to know the credential will no longer be accepted by the account and should review security on their sync account if the passkey was synced.

## 10. MFA recovery usability

### 10.1. TOTP

Guide users to check the right account in their authenticator app, device clock accuracy, and current code. Never ask users to send QR/secret screenshots to support. If a code expires, instruct them to use a fresh code and avoid counting multiple rapid clicks as repeated failures.

### 10.2. Push MFA

Clearly state which challenge is pending and encourage denying if the user did not initiate login. If number matching is used, display the number on the sign-in screen and require selecting the matching number on the device. Never send unlimited repeated prompts.

### 10.3. Recovery codes

- Explain these are one-time-use codes;
- Allow pasting and entering with or without formatting separators;
- Never auto-copy codes to the clipboard or telemetry;
- Warn against sharing with support;
- State that used codes cannot be reused;
- After recovery, prompt generating a fresh set if policy requires.

### 10.4. Replacing factors

Before removing an old factor, users must see that the new factor was verified and which access methods remain on the account. Never allow removing the last factor before a valid replacement is verified, except under controlled recovery procedures.

## 11. Recovery for certificates and smart cards

Certificates are typically managed by an organization or PKI, so the experience differs from password resets.

Users need to know:
- Which certificate expired or is no longer accepted;
- Which device/card requires action;
- Whether they must contact an IT/PKI administrator;
- Which work can continue while waiting;
- Where the new certificate is issued and installed;
- When the old certificate is revoked.

Never instruct users to bypass certificate warnings or install untrusted CAs. For smart cards, guidance must help users check readers, middleware, and PIN lockouts without exposing PINs.

## 12. Recovery for SSO and linked accounts

SSO users may have no local password in the application. UX must route them to the right IdP and distinguish application errors from organizational identity issues.

### 12.1. SSO discovery

If a domain uses SSO, state clearly that users must sign in via their organization’s identity provider. Do not expose private issuers or tenants to unauthorized viewers.

### 12.2. Account linking

If an external identity is already linked to another account, never tell users to create a new account and auto-merge. Require verifying control of both identities and route conflicting mappings to a support workflow.

### 12.3. During an IdP outage

Report service status once confirmed. Avoid prompting for a local password reset when the account is fully managed by the IdP. Reassure users that their data and account have not been deleted just because the IdP is temporarily unavailable.

## 13. Recovery for multiple tenants and multiple roles

A principal may be a student in tenant A and an instructor in tenant B. Recovery must restore the root identity while preserving exact memberships/roles.

### 13.1. Separate account identity from tenant membership

Do not force users to create separate accounts per tenant if architecture supports one principal with multiple memberships. After recovery, tenant memberships must still be checked against current state.

### 13.2. Guidance for selecting an organization

If users select a tenant, show only options allowed by policy. Never use a tenant selector as identity proof. When a tenant is not found, guide users to verify the organization slug or contact an official admin.

### 13.3. Scoped support

Support for tenant A must not view recovery details for tenant B without authorization. Support UIs must show explicit tenant context, purpose, and approval state to prevent resetting the wrong person.

## 14. Error handling and continuation guidance

A helpful error message answers three questions: what happened, what the user can do next, and whether the account was affected.

| Situation | Suggested UX copy |
| --- | --- |
| Wrong code | “That code is incorrect. Check and try again with the latest code.” |
| Expired code | “The code has expired. Request a new code to continue.” |
| Already used code | “This code has already been used. If you did not perform that action, contact official support.” |
| Requests too fast | “You have submitted multiple requests. Wait a moment and try again.” |
| Provider outage | “The verification service is temporarily unavailable. Try again later or check service status.” |
| No suitable factor | “Unable to use your existing methods? Start assisted verification.” |
| Recovery pending | “Your request is under review. We will notify you when there is an update.” |
| Suspended account | “Unable to complete self-service request. Contact your organization’s support channel.” |

These phrases are examples; public responses must obey the account enumeration policy. Never leak account existence, recovery channels, or suspension reasons to unauthenticated callers.

### 14.1. Preserve progress

If a code expires, do not force users to re-enter their identifier and restart from the beginning while the transaction remains valid. If the transaction expires, explain that a new request must be started.

### 14.2. Do not blame the user

Avoid “You did it wrong”. Describe status and next steps. Minimize internal jargon like `nonce`, `RP ID`, `assertion`, or `token audience` in standard interfaces.

## 15. Notifications and building trust

Recovery notifications help users recognize legitimate actions and spot unauthorized requests.

### 15.1. Notification contents

Notifications should state:
- Type of change: password reset, passkey added, MFA removed;
- Timestamp;
- Approximate device or location if policy allows;
- Action the user can take if they did not request it;
- Link to the verified official website/app;
- Warning never to share OTPs/recovery codes.

### 15.2. Never send secrets in notifications

Never send passwords, OTPs, or recovery codes in support emails or chats. Recovery links require TTL, one-time use, purpose binding, and protection against leakage via analytics/referrers.

### 15.3. Notification channels

If the primary email is lost or suspected compromised, do not send notifications solely to that address. Use other verified channels per policy, such as active sessions, registered authenticators, or alerts to admins/owners.

### 15.4. Phishing defense in notifications

Use consistent senders/domains, never ask users to reply to emails with secrets, and never instruct them to call unpublished phone numbers. Links should point to the official domain; encourage users to open the app/site themselves if uncertain.

## 16. Helpdesk and assisted recovery usability

Self-service is not always enough. Some users lose all factors or encounter accessibility barriers and need support. Assisted recovery must be usable for legitimate users and resistant to social engineering.

### 16.1. Support guidance

- State official support channels;
- List info to prepare without asking for secrets;
- Explain processing time and case status;
- Allow tracking cases via references that do not leak data;
- Instruct how to report unrequested actions.

### 16.2. What support must never request

- Current password;
- OTP/TOTP;
- Recovery codes;
- Private keys;
- Full session cookies or tokens;
- Enrollment QR screenshots containing secrets.

### 16.3. Support workflow

Support must see the exact principal, tenant, case, and granted permissions. High-risk recovery may require approval/dual control, cooldowns, and notifications. UI must separate requester, verifier, and approver; never allow agents to accidentally self-approve their own requests.

### 16.4. Never promise bypassing controls

If recovery requires review or cooldown, explain why and the expected timeline. Never promise “support can unlock it right away” when policy prohibits it.

## 17. Accessibility and inclusive recovery

Recovery often happens under adverse conditions: lost devices, weak connectivity, difficulty hearing or seeing, or reliance on assistive technology.

### 17.1. Keyboard and screen reader

- All controls have labels;
- Logical focus order;
- Errors bound to fields;
- Async states announced to assistive technology;
- Never rely solely on color to signal success/failure;
- Focus moves appropriately to the first error;
- Flow completable via keyboard.

### 17.2. CAPTCHA and challenges

If using CAPTCHA, provide accessible alternatives. Never make CAPTCHA an impassable barrier for people with disabilities. Risk challenges must have supported fallbacks and must not create an account-existence oracle.

### 17.3. Verification codes

- Support paste and autofill;
- Allow codes to be read by screen readers;
- Do not force digit-by-digit entry if it harms accessibility;
- Do not use color or animations as the sole cue;
- State remaining time in text;
- Allow requesting new codes subject to rate limits.

### 17.4. Plain language

Use short sentences, avoid jargon, and explain acronyms when needed. Translations must preserve security meaning—never translate “recovery code” as password or “passkey” as OTP code.

## 18. Mobile, cross-device, and offline considerations

### 18.1. Mobile

- Support secure deep links and verified app links;
- Never leak recovery tokens in analytics or crash reports;
- Preserve state when the app moves to background;
- Avoid forcing users to copy secrets between apps if safer paths exist;
- Handle app termination or network timeouts via transaction state.

### 18.2. Cross-device passkeys

When using a phone to authenticate for a laptop, clearly state which device is requesting and which website the user is confirming. Do not display a bare QR code without stating its purpose. Cross-device flows must validate RP/origin and challenges server-side.

### 18.3. Offline

Some recovery steps require server connectivity to consume tokens or revoke credentials. When offline, the UI should state clearly that the action is incomplete and never claim the account was recovered. Never cache recovery tokens or secrets long-term for “offline support”.

### 18.4. Weak connections

Indicate when requests are in flight, prevent duplicate submissions, and enforce idempotency on the server. On timeout, instruct checking status before creating a new recovery request.

## 19. Waiting periods, cooldowns, and pending states

Some recoveries apply cooldowns to reduce takeover risk. UX must explain this clearly so users do not think the system is frozen.

### 19.1. Presenting cooldowns

- Security rationale at an appropriate level;
- When the flow can continue;
- Channel for receiving updates;
- What users should and should not do;
- How to report if the request is not theirs.

Do not display countdowns that reveal account status to unauthenticated callers.

### 19.2. Avoid leaving users feeling abandoned

If a request requires manual review, provide a case reference, status, and expected SLA. Send updates if the SLA changes. Avoid making users repeatedly re-upload documents or open duplicate cases.

### 19.3. Cancelling recovery

Allow users to cancel incomplete requests when appropriate. Cancellation must revoke transactions/tokens and create an audit record. Never leave a cancelled link usable.

## 20. Privacy and account enumeration in UX

Good UX never exposes account existence to unverified callers.

### 20.1. Generic responses

Example: “If these details match an account, we will send instructions to the registered channel.” Messaging should remain consistent across existing and nonexistent accounts if the threat model requires it.

### 20.2. Timely masking

Display masked email/phone only after the user passes an appropriate verification step. Never reveal enough digits or characters to guess the identity.

### 20.3. Side channels

UX must be tested alongside APIs: status codes, timing, redirects, response shapes, CAPTCHAs, rate limits, and notification side effects. Generic UI copy backed by an API returning `account_exists` is still enumeration.

### 20.4. Privacy by design

Never place identifiers, recovery statuses, device details, or proofing artifacts inside raw analytics events. Use minimized event codes and references; restrict retention and access permissions.

## 21. Content design and microcopy

Microcopy is part of security control because it shapes user behavior.

### 21.1. Message structure

A good message usually contains:
1. Current state;
2. Next action;
3. Consequences or timing to know;
4. Official help channel.

Example:

**Status:** “Your recovery request is under review.”

**Next:** “You do not need to submit another request. We will send updates via your verified contact channel.”

**Safety:** “If you did not initiate this request, open the official app and report suspicious activity. Never share verification codes with anyone.”

### 21.2. Avoid alarming language

Never say “Your account has been hacked” before confirmation. Say “We detected activity requiring additional verification” and provide the next step.

### 21.3. Consistency

Method names, states, and action buttons must match across web, mobile, email, and helpdesk. If web says “security key” while support says “USB token” without explanation, users may pick the wrong option.

## 22. Measuring recovery usability

Do not optimize a single metric like completion rate, as weakening flows can artificially boost completions.

| Metric | Meaning | Interpret alongside |
| --- | --- | --- |
| Recovery completion rate | Percentage of valid flows completed | Assurance and abuse rate |
| Time to recover | Time from request to restored access | Proof type and cooldown |
| Abandonment rate | Drop-off rate per step | Accessibility and UX errors |
| Retry rate | How often users must retry | Error clarity, provider health |
| Support contact rate | Rate needing helpdesk | Self-service quality and risk |
| False rejection rate | Legitimate users denied | Abuse prevention and proofing |
| Recovery abuse rate | Requests showing abuse signals | False positives and population |
| Notification delivery | Confirmed send/receive rate | Provider reliability |
| Session revocation latency | Time to revoke old sessions | Security propagation |
| Accessibility task success | Completion rate with assistive tech | Tech type and task |
| Comprehension score | Users understand steps and consequences | Language, content |
| Repeat recovery | Users needing repeated recovery | Credential lifecycle and UX |

### 22.1. Step-by-step funnel

Track:
- Recovery started;
- Identifier submitted;
- Method selected;
- Proof started;
- Proof succeeded;
- Approval/cooldown;
- Credential replacement;
- Session review;
- Completed.

Funnels require minimized, pseudonymous events; never log secrets or raw identifiers in analytics.

### 22.2. Controlled segmentation

Segment by platform, locale, accessibility mode, recovery method, and tenant tier. Avoid unnecessary sensitive segmentation or tiny cohorts that could identify individuals.

### 22.3. Guardrail metrics

Monitor recovery takeovers, account lockouts, support overrides, sessions remaining valid post-recovery, and anomalous factor enrollments. Higher completion alongside higher takeover is a failure.

## 23. User research and usability testing

### 23.1. Test tasks

Have participants perform simulated tasks:
- Forgotten password;
- Lost phone with TOTP;
- Using a backup security key;
- Email not received;
- Passkey missing on a new device;
- Cancelling a recovery request;
- Receiving an unrequested recovery alert;
- Contacting support through official channels.

### 23.2. Observations

Record whether users:
- Can locate the entry point;
- Understand the difference between password reset and account recovery;
- Pick the right account/tenant;
- Understand that codes expire and are single-use;
- Spot phishing attempts;
- Understand how old sessions will be handled;
- Can complete flows using keyboard/screen reader;
- Submit duplicate requests due to lack of feedback.

### 23.3. Never collect real credentials

Use mock accounts and worthless dummy codes. Never ask participants to enter real passwords, OTPs, recovery codes, or identity documents. Obtain consent and follow research data deletion procedures.

### 23.4. Moderated and unmoderated

Moderated testing works well for multi-step or support-assisted flows. Unmoderated tests measure completion and comprehension at scale, but never substitute for security testing or accessibility audits.

## 24. Pseudocode for policy-driven recovery journey selection

~~~text
start_recovery(identifier, requested_problem, context):
    public_response = generic_recovery_response()

    account = resolve_account_privately(identifier)
    if account is absent:
        record_minimized_nonmatch_event(identifier)
        return public_response

    if not recovery_is_allowed(account, requested_problem):
        record_policy_denial(account)
        return public_response

    policy = load_recovery_policy(
        account_class = account.class,
        action = requested_problem,
        tenant = verified_tenant_context(context)
    )

    methods = registered_methods(account)
    eligible = filter_by_assurance_and_status(methods, policy)

    transaction = create_recovery_transaction(
        subject = account.id,
        purpose = requested_problem,
        allowed_methods = eligible,
        ttl = policy.transaction_ttl
    )

    return render_safe_next_step(
        transaction_reference = transaction.public_reference,
        methods = safe_method_descriptions(eligible),
        help_path = policy.support_path
    )
~~~

This pseudocode illustrates decoupling public responses from internal account lookups. Expose methods only after reaching the verification level permitted by policy. Never pass account IDs, raw recovery tokens, or secrets inside insecure UI state.

## 25. Design example: user loses phone

A student uses a passkey on their phone and TOTP inside the same authenticator app. The phone is lost.

### 25.1. Poor experience

- Screen shows only “Unable to authenticate”;
- Only offers sending SMS to the old number;
- User does not realize they have a backup security key;
- Support asks them to send an OTP via chat;
- After reset, the session on the lost phone remains active.

### 25.2. Better experience

1. At sign-in, select “I no longer have this device”.
2. The system lists registered backup methods after appropriate verification.
3. The user picks their backup security key.
4. The system verifies the challenge, RP ID/origin, and user verification.
5. The user reviews the sessions/devices list at an authorized detail level.
6. The user revokes the lost device and registers a new passkey on their current device.
7. The system sends change notifications over verified channels.
8. The user is prompted to set up an independent backup method.
9. Audit logs record credential references, actor, time, and policy outcome; no private keys or OTPs are stored.

### 25.3. Safety condition

If the user lacks a security key or valid factor, transition to recovery proofing. Never automatically grant passkey-equivalent access based solely on email or public personal information.

## 26. Common UX and security mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Single recovery path | Users easily locked out | Multiple independent backup methods |
| Not distinguishing reset vs. recovery | Users pick wrong flow | Clear naming and descriptions |
| Revealing recovery channel too early | Account enumeration | Mask after suitable proof |
| Describing OTP as phishing-resistant | Users misjudge risk | Clearly state method limitations |
| Support asking users to send codes | Social engineering | Ban secret sharing, verify via portal |
| Expired code with no next step | Users send repeated requests | Guide getting a new code and keep progress |
| UI claims completion before backend | False status | Report strictly from server state |
| Unexplained cooldown | Users think system is broken | Show timing/status and send updates |
| Removing last factor before replacement | Account lockout | Verify new factor prior to removal |
| Recovery fails to revoke sessions | Attackers retain access | Session/token review and revocation |
| Recovery link leaked via analytics | Token theft | Redaction, no-referrer, and TTL |
| No screen reader support | Users cannot complete flow | Accessible labels, focus, and status |
| No paste/autofill support | Error-prone code entry | Allow safe paste and autofill |
| Retries spawn multiple transactions | Spam and state conflicts | Idempotency and rate limits |
| Unclear tenant context | Recovery on wrong organization | Show verified context |
| Overly specific messages | Leaks account state | Generic responses and private alerts |
| Panic-inducing copy | Users fall for attackers | Neutral language, clear next steps |

## 27. Production checklist

1. **Entry point:** Can users locate recovery from sign-in and official support?
2. **Journey:** Are states and next steps explained clearly?
3. **Account selection:** Are different accounts/tenants supported without leaking memberships?
4. **Method choice:** Are only registered, policy-approved factors shown?
5. **Assurance:** Do fallbacks/recovery avoid lowering assurance for sensitive actions?
6. **Password reset:** Do password managers, paste, show/hide, and error handling work?
7. **Passkeys:** Is there guidance for multi-device, synced/device-bound passkeys, and security keys?
8. **MFA:** Do TOTP, push, recovery codes, and factor replacement have tailored UX?
9. **Certificates/SSO:** Is there proper routing to owner/IdP/PKI without bypassing validation?
10. **Tokens:** Are TTL, purpose, one-time use, and transaction state reflected accurately?
11. **Sessions:** Do users understand old sessions are revoked/re-sign-in required?
12. **Notifications:** Are change alerts sent with a way to report unauthorized requests?
13. **Support:** Are official channels, case states, proofing, and approvals clear?
14. **Accessibility:** Are keyboard, screen reader, contrast, focus, and CAPTCHA alternatives handled?
15. **Mobile:** Are deep links, background/resume, offline, and safe network retries handled?
16. **Privacy:** Are generic responses, timely masking, and minimal analytics enforced?
17. **Abuse:** Are rate limiting, replay, enumeration, and helpdesk social engineering controlled?
18. **Comprehension:** Do users understand one-time codes, expiration, and not sharing secrets?
19. **Metrics:** Are completion, abandonment, false rejection, abuse, and session revocation latency measured?
20. **Research:** Is usability testing performed with mock accounts and assistive technology?
21. **Recovery state:** Does UI avoid reporting completion before backend commit?
22. **Governance:** Are copy, support scripts, and policies reviewed upon changes?

## 28. Case study exercise

A learning platform requires passkeys for instructors. When an instructor switches phones, login only shows “Credential not found”. The recovery page offers sending an email OTP without noting it is a weaker method. If the OTP succeeds, the system immediately adds a new passkey and keeps all old sessions active. Helpdesk asks users to read the OTP over the phone for verification. The interface lacks screen reader support and shows no status for pending recovery approvals.

**Requirements:**

1. Identify at least **eight issues** across usability, accessibility, and security.
2. Redesign the recovery journey for someone switching phones who still has a backup security key.
3. Design the branch when the user loses all authenticators and needs assisted recovery.
4. Write microcopy for wrong codes, expired codes, cooldowns, and uninitiated requests.
5. Determine when a masked recovery destination may be shown.
6. Propose how to handle old sessions and credentials on the lost device.
7. Design tests with keyboards, screen readers, mobile apps, and weak network connections.
8. Select usability metrics and security guardrails for post-launch evaluation.

**Reference hints:** Show clear next steps; prioritize registered security keys; email OTP is not equivalent to a passkey; helpdesk must never ask users to read codes; proofing/approval for recovery; revoke old sessions/credentials; support accessibility; UI reports completion strictly per server state.

## 29. Key Takeaways

- **Recovery usability** helps users restore access in an understandable, accessible, and secure way.
- Recovery is a multi-state journey; the UI must mirror server state and never report completion prematurely.
- Multiple independent backup methods reduce lockouts, but should be offered only when registered and policy-compliant.
- Password reset, MFA recovery, passkey replacement, certificate renewal, and SSO outages require distinct guidance.
- Never turn email/SMS OTP or helpdesk into a weaker bypass for sensitive accounts.
- Explain TTL, one-time codes, cooldowns, approvals, and session revocation in plain language.
- Never ask users to share passwords, OTPs, recovery codes, private keys, or session tokens with support.
- Account enumeration, notification phishing, and recovery link leakage must be controlled across both UI and API.
- Accessibility, mobile, cross-device, offline, and network retries are integral parts of recovery design.
- Measure completion alongside abandonment, false rejection, abuse, support contact, and session revocation; never optimize usability by reducing assurance.

Recovery usability matures when **users always know the next step, understand why verification is needed, and can finish via an appropriate method, while the system preserves accurate identity, assurance, session state, and revocation capability**.
