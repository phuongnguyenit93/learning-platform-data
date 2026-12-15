# Attacking Enrollment, Factor Modification, and Account Recovery Paths

A system requires users to enter a password and confirm with a security key at sign-in. Looking only at the login screen, this looks like strong Multi-Factor Authentication (MFA). However, if an attacker only needs email access, an active session, or social engineering against support staff to **enroll their own authenticator** onto the account, then that attacker's subsequent logins can pass MFA "legitimately" at the protocol level.

Therefore, when building an MFA **threat model**, you cannot ask only "is there a second factor at login?". You must examine **initial enrollment, adding factors, changing devices, removing factors, updating contact channels, using backup codes, and account recovery**. These paths often decide whether an attacker can establish a persistent foothold inside the account.

This lesson belongs to the **Threat Modeling** chapter, within the general security module on multi-factor authentication. Its principles apply to consumer accounts, enterprises, banks, mobile apps, and online services, **independent of any specific programming language or technology**.

After this lesson, you will be able to:

- Map the authenticator lifecycle and identify **assets**, **adversaries**, **entry points**, and **trust boundaries**.
- Distinguish account takeover at login from account takeover via **adding or replacing an authenticator**.
- Analyze attack paths through active sessions, email, phone numbers, SIM swaps, recovery codes, and support desks.
- Design per-action controls: reauthentication, proof of ownership, alerts, rate limiting, conditional delays, and revocation.
- Build security test cases and response workflows for lost authenticators or suspected account compromise.

## 1. Why Are MFA Management Paths Just as Important as Login?

MFA raises the bar for a single sign-in: an attacker needs not only the password but also another policy-mandated factor. Yet every account has a **lifecycle**:

1. Create account and link the right identity.
2. Enroll the first authenticator.
3. Use the authenticator to sign in.
4. Add a backup authenticator or switch phones.
5. Suspend, remove, or revoke old authenticators.
6. Recover access when the user loses all authenticators.

Each step creates a path to **grant, alter, or restore account control**.

```mermaid
flowchart LR
    A["Create account"] --> B["Enroll first authenticator"]
    B --> C["Sign in and use account"]
    C --> D["Add / replace / remove authenticator"]
    D --> C
    C --> E["Authenticator lost or unusable"]
    E --> F["Recover access"]
    F --> B
    C --> G["Revoke / lock / terminate account"]
    D --> G
```

In a secure model, **enrolling an extra authenticator can be as risky as issuing a new house key**. Whoever gains that extra authenticator may never need to steal the original one.

For example: a corporate account enables phishing-resistant security keys. If someone holding a stolen web session can add a new passkey without appropriate reauthentication, requiring a security key on future logins **ceases to be an effective barrier** against an attacker who compromised the factor-addition flow.

## 2. Foundational Terms and Boundaries Not to Conflate

| Term | Meaning in Threat Modeling |
| --- | --- |
| **Account / identity** | Identity or profile managed by the system |
| **Authenticator** | Mechanism generating authentication proof: security key, passkey, OTP app, etc. |
| **Enrollment / binding** | Registering and linking an authenticator to the right account |
| **Authenticator management** | Adding, replacing, removing, suspending, or revoking authenticators |
| **Recovery** | Process for regaining access when normal authentication methods are unavailable |
| **Recovery code** | Pre-issued backup code used for recovery per policy; not automatically two factors |
| **Step-up / reauthentication** | Requiring fresh or stronger authentication proof for a risky action |
| **Session** | Post-login state typically maintained by a cookie or token |
| **Contact channel** | Email, phone number, or channel for alerts/recovery; not inherently a strong authenticator |
| **Relying party** | Party relying on authentication outcomes to serve its resources |
| **Recovery approval** | Decision authorizing access restoration once verification conditions are met |

Three distinctions are especially critical:

**First, "knowing the account identifier" does not mean "proving account ownership."** Employee IDs, emails, phone numbers, or birthdates can be public or leaked.

**Second, "holding an active login session" does not automatically grant authority to change authenticators.** A session may be stale, stolen, or established with a method below what the sensitive action requires.

**Third, "recovering the account" does not mean "regaining original assurance."** If the recovery method is significantly weaker, resetting factors must be treated as a high-risk event that may warrant temporary restrictions.

## 3. Identifying Assets to Protect

Threat modeling starts with assets, not with a shopping list of attack tools.

| Asset | Defensive Value | If Hijacked or Modified Unauthorized |
| --- | --- | --- |
| Account–authenticator binding | Determines which factors are trusted for login | Attacker places their own factor on the account |
| Private keys or secrets used by authenticators | Generates login proof | Impersonation or cloning of auth capability, depending on design |
| Recovery codes and backup keys | Restores access if primary factor is lost | Can bypass normal login paths |
| Login sessions and tokens | Maintains post-auth access | Others can act inside the authenticated session |
| Recovery email and phone number | Receives alerts, codes, or reset instructions | Attacker can hijack the reset workflow |
| Support records and identity evidence | Determines who qualifies for re-access | Impersonated requests or sensitive data exposure |
| Logs of factor additions/removals/revocations | Investigates who changed access rights | Difficult to detect, trace, or recover post-incident |
| Operational privileges and business data | Documents, payments, devices, personal info | Real-world impact of account takeover |

A system must protect **future login capability as well**. Adversaries do not have to steal data immediately; they can add an authenticator, keep quiet access, and return days later.

## 4. Who Can Attack and What Do They Control?

Avoid assuming an "omnipotent" adversary. Specify concrete capabilities to evaluate whether controls hold.

| Adversary Profile | Assumed Control | Likely Goals |
| --- | --- | --- |
| Password holder | Has a leaked or reused password | Find a path needing no second factor |
| Email controller | Reads or sends mail from contact mailbox | Intercept recovery links, alter account settings |
| Phone-number hijacker | Receives certain SMS/calls, e.g., via SIM swap | Abuse SMS OTP or phone-based workflows |
| Valid session holder | Has cookie/token or access to an open browser | Add authenticators, edit contact channels, persist access |
| Holder of lost/stolen device | Physical possession of phone/key; may not unlock it | Attempt to use authenticator or exploit unlock/fallback |
| PII holder | Knows birthdate, employee ID, address, transaction history | Impersonate owner to support |
| Support insider | Authorized to perform certain reset steps per workflow | Abuse privileges, skip checks, or be deceived |
| Compromised app/device controller | Can manipulate UI, sessions, or local device data | Steer user into wrong enrollment flow, hijack session |

**SIM swap** is when a user's phone number is transferred to a SIM/eSIM controlled by another party without authorization. It threatens workflows relying on **SMS/call reception**, not necessarily signifying full control over the victim's physical device.

Test every profile against real workflows: if adding a passkey requires an active security key the adversary lacks, the password-only attacker is blocked. Yet if the system lets someone replace that key using only a compromised email, recovery breaks the barrier.

## 5. Trust Boundaries Across the Authenticator Lifecycle

An authenticator-management flow typically crosses multiple components:

```mermaid
flowchart TD
    U["Account owner"] --> D["Existing device / authenticator"]
    U --> B["App or browser"]
    B --> S["Account management service"]
    D --> B
    S --> M["Authenticator registry"]
    S --> C["Email/SMS/push notifications"]
    U --> H["Helpdesk or recovery channel"]
    H --> S
    S --> L["Auditing and anomaly monitoring"]
    C -. "Can be compromised independently" .-> U
```

Ask at every boundary:

1. Which **data does the receiver trust** from the sender?
2. Is that proof bound to the **exact account, action, and current session**?
3. Can proof be **replayed or misused**?
4. What scope does the actor hold: view only, add, remove, or replace all factors?
5. Is any input pulled straight from a **potentially compromised session or channel** without independent verification?
6. Can the event be logged and later reverted?

Dangerous example: a logged-in web session is treated as sufficient to add a new factor; the confirmation code for adding it goes to an email address the session holder just edited. Then **two UI steps rely on the exact same compromised control**, adding no true independence.

## 6. Threats During Initial Enrollment

Initial enrollment is when the system establishes "from now on, this authenticator is trusted to log into this account."

### 6.1. Enrollment Before Verifying the Account Owner

Risk scenario:

1. An organization creates an employee account before finishing linking the real person to it.
2. Another person learns the employee ID or intercepts the onboarding invite.
3. That person enrolls their authenticator first.
4. From then on, the system treats that authenticator as belonging to the legitimate account.

The weakness is not necessarily in OTPs or cryptographic keys; it lies in **deciding who is authorized to perform enrollment**.

Defenses:

- Bind accounts to owners via risk-appropriate onboarding/identity proofing.
- Protect invites or activation codes: short lifetimes, single-use, target binding, and appropriate delivery channels.
- Never treat public data like name, email, or employee ID as sole proof.
- Notify a trusted channel when initial enrollment completes.
- Log which authenticator was enrolled, via which flow, and when to aid investigation.
- When trust is not yet sufficient, block sensitive actions until policy-mandated verification completes.

### 6.2. Right Account, Wrong Authenticator

Even legitimate users during enrollment can be led to a spoofed page, select the wrong account, or follow phishing prompts to bind an attacker-controlled authenticator.

For public-key methods like WebAuthn, enrollment must be validated per protocol, including challenge, relying-party binding, and credential creation output. Yet **protocol validity does not prove the initiator had legitimate intent**; protect request origin and operation context.

Management interfaces should state intent clearly: "Adding a new login method to this account," rather than vague prompts like "Confirm to continue."

## 7. Threats When Adding an Authenticator to an Active Account

**Adding an authenticator** can open a new login path independent of old keys/codes. This is a high-risk action even without removing any existing factor.

### 7.1. Session Hijacking Followed by Factor Addition

Scenario:

1. User logged in earlier; the session remains valid.
2. Adversary gains use of that session via a shared computer, malware, stolen token, or session-management flaw.
3. Adversary opens security settings and requests adding a new authenticator.
4. If the service checks only "is logged in," a new factor can be bound to the account.
5. Adversary retains future access even after the original session closes.

Risk mitigations:

- **Require recent reauthentication** near the time of adding a factor, using a policy-matched method and assurance level.
- Never rely solely on an old password or easily known info as extra proof when password exposure is in the threat model.
- Bind confirmation to the **specific action** ("add authenticator X") and active session.
- Verify the **new authenticator works** before activating it for logins.
- Notify pre-established trusted channels so users can spot unexpected edits.
- Support rapid revocation of the new factor alongside review of open sessions.

**Do not absolutize step-up:** if an adversary already controls both the session and the existing authenticator, reauthenticating with that same authenticator may not stop them. Combine endpoint security, session controls, alerts, monitoring, and risk policies.

### 7.2. "Reauthentication" on the UI Only

A "Re-enter password" prompt does not prove safety if:

- The adversary already knows the password.
- Reauthentication is not **enforced server-side**.
- Its result stays valid across unrelated actions for too long.
- Confirmation is not bound to the target account/authenticator being added.
- Another endpoint or admin path bypasses the check.

Security requires **policy enforcement at the authenticator-management service**, not just a UI modal.

## 8. Replacing Authenticators and Removing Old Factors: Owner Lockout Risk

**Switching phones, replacing security keys, or migrating to a new OTP app** differs from simply adding a backup factor. It may involve **disabling** the currently trusted factor.

Common risks:

| Scenario | Consequence |
| --- | --- |
| Deleting old factor before testing new one | Account owner may lock themselves out |
| Adding new factor without alerting | Attacker gains persistent login capability |
| Allowing full MFA removal from an aged session | Strong protection stripped via session hijack |
| Failing to revoke credential on lost device | Finder/thief can keep attempting to use it |
| Deleting UI entry without disabling actual credential | Old authenticator may still pass verifier checks |
| Forgetting to revoke sessions/tokens post-incident | Adversary keeps access despite password/MFA edits |
| Switching across different assurance tiers without review | New login path is weaker than intended policy |

### Controlled Replacement Workflow

1. Verify the **exact account and change intent**.
2. Confirm the requester meets recent authentication assurance per policy.
3. Create a factor-addition request with clear expiration and state.
4. Complete **proof-of-possession** or matching verification on the new authenticator.
5. Only upon completion, mark the new authenticator active.
6. Revoke the old authenticator **per confirmed intent and timing**.
7. Update related sessions, trusted devices, and recovery channels.
8. Notify pre-existing channels and write an audit event.

When an old authenticator is **completely lost**, you cannot require the user to prove ownership with it. Route to a **dedicated recovery flow** instead of pretending the old check still works.

## 9. Changing Email or Phone Number Can Mean Changing the "Recovery Key"

An email address or phone number sometimes serves only for notifications. Yet if the service allows using it to **reset passwords or swap MFA**, altering that channel directly affects account security.

Example risk chain:

```mermaid
flowchart LR
    A["Adversary holds session or email access"] --> B["Change recovery channel"]
    B --> C["Request password/MFA reset"]
    C --> D["Enroll attacker-controlled authenticator"]
    D --> E["Maintain login access"]
```

Controls to consider:

- Treat changing recovery email/phone as a **sensitive operation**, not equivalent to updating an avatar.
- Check current authentication, assurance level, and session risk.
- Verify control of the **new channel**, without mistaking code receipt on the new channel as proof the requester owns the old one.
- Notify changes to the **previously established channel** whenever possible, even during migration.
- For high-risk accounts, consider cooldown periods, extra approvals, or temporary holds on sensitive actions post-change.
- Provide a safe flow when the **old channel is lost or compromised**; failing to receive old email/SMS does not automatically prove a change request is legitimate.

### SIM Swap and Email Forwarding

If a phone number serves as primary proof to reset MFA, someone hijacking SMS reception gains massive leverage. Likewise, a compromised mailbox can intercept reset links.

**Email and SMS are communication channels or verification mechanisms with their own risks**, never matching phishing-resistant cryptographic keys in assurance. When used for recovery, model an adversary who can compromise email/phone without possessing the primary MFA factor.

Changing a phone number soon after an anomalous SIM swap may warrant extra scrutiny; however, carrier risk signals may be unavailable or unreliable in many regions. Never depend solely on one signal type.

## 10. Account Recovery Is an Access-Reissuance Mechanism

**Account recovery** faces an inherent tension: it must help **legitimate owners** when they lose authenticators without opening an easy path for **impersonators**.

A recovery workflow can effectively perform one or more of the following:

- Grant temporary access.
- Reset passwords.
- Bypass requirements for old authenticators.
- Permit enrolling new authenticators.
- Revoke existing credentials and sessions.
- Alter contact channels or verified identity details.

Because of its high impact, recovery must be treated as **a special authentication/authorization flow**, not a simple customer-support form.

### 10.1. When Backup Factors Still Exist

If a user pre-enrolled a backup security key, alternate passkey, or valid recovery codes, the system can leverage those per policy to replace the lost authenticator.

Advantage: backup proof was established **before the incident**. Still, it requires protection against exposure, theft, unauthorized reuse, or transfer to someone else.

### 10.2. When All Authenticators Are Lost

With no regular authentication left, the service must decide whether enough proof exists to restore access. Options include risk-tiered identity proofing, pre-registered evidence, controlled organizational procedures, or in-person verification.

**There is no absolute safety rule that every account must recover automatically.** For ultra-high-assurance accounts or data, services may need delays, temporary privilege limits, additional verification, or to withhold immediate restoration when proof is insufficient.

Never treat details like **birthdate, national ID number, mother's name, address, or employee ID** as secrets only the real person knows. Those details may be public, leaked, or collected by an adversary.

## 11. Recovery Codes: Necessary Tools Yet Sensitive Assets

**Recovery codes** are commonly pre-issued for users to safeguard against losing regular authenticators.

Desired properties:

- Sufficiently unpredictable and generated via proper cryptographic randomness.
- Issued only to the user over a protected channel.
- Paired with safe-storage guidance: never paste into chats, public email, or shared screenshots.
- Policy-governed lifetime or limits; normally **single-use** per code.
- Invalidated once rotated or revoked as a set.
- Attempt-limited and monitored for guessing.
- Never stored in widely readable plaintext on the server; storage/verification must match entropy and security model.
- Recovery-code usage must be audited and trigger appropriate alerts.

**Recovery codes are not automatically an independent "second factor."** If a user stores backup codes alongside passwords in a leaked file, both can be stolen together. Nor should a single-string entry be called MFA just because it is named "recovery code."

### Dangerous Case

Someone on a public computer clicks "show recovery codes," then saves a screenshot into a synced folder on that machine. Later, someone else accesses the image. Recovery now hinges on **an easily copied secret**, unlike authenticating with a hardware key.

The solution is not abolishing recovery codes, but designing proper issuance, storage guidance, usage limits, revocation, and anomaly detection.

## 12. Helpdesk and Non-Technical Attacks

Support staff can serve as a valid recovery channel when users lose all factors. Yet adversaries can also **impersonate account owners**, manufacture urgency, or exploit staff reset rights.

For example, a caller says:

> "I'm traveling, lost my phone, and need urgent access to approve a transaction. I can read you my employee ID and birthdate."

That data helps **locate a record**, not prove the caller owns the account. Urgency never creates authority to bypass policy.

Recommended controls:

1. **Predefined verification procedures** matched to account type and risk; never let staff improvise weak questions.
2. **Least privilege:** support staff perform only authorized edits without viewing secrets or private keys.
3. **Two-person approval** or separation of duties for sensitive accounts when appropriate.
4. **Never trust caller ID alone** or potentially public profile fields.
5. **Audit every admin action**: requester, approver, evidence category accepted, and outcome.
6. **Independent notifications** via pre-registered channels if still safe.
7. **Denial/escalation paths** when evidence falls short, rather than pressuring staff into granting access.

Maintain balance: overly rigid processes lock out real users. The fix is offering **multiple legitimate paths with commensurate verification**, not arbitrarily dropping checks because a caller sounds convincing.

## 13. Multi-Step Chained Attack Paths

A solid threat model does not merely list "phishing," "SIM swap," or "session theft" in isolation. It tracks **how steps chain together to achieve the goal**.

### Scenario A — Session Hijack for Persistent Access

| Stage | Event | Control Point |
| --- | --- | --- |
| 1 | Adversary gains use of an active session | Session protection, lifetimes, anomaly detection |
| 2 | Opens authenticator management | Scoped account-management permissions |
| 3 | Requests adding a new authenticator | Server-enforced reauthentication/step-up |
| 4 | New authenticator is bound | New-factor verification, alerts, and auditing |
| 5 | Adversary signs in again later | Revoke rogue credentials, sessions, inspect other activity |

Remediating stage 1 **without revoking the rogue authenticator from stage 4** leaves the adversary's access intact.

### Scenario B — Contact Channel Hijack Opening Recovery

| Stage | Event | Control Point |
| --- | --- | --- |
| 1 | Adversary controls mailbox or phone number | Channel protection, risk assessment |
| 2 | Requests account recovery | Never treat email/SMS reception as sufficient for all accounts |
| 3 | Disables old factors or adds new ones | Independent recovery workflow and privilege-elevation controls |
| 4 | Adversary gains login access | Revocation, alerts, post-recovery action review |

When a system has a **recovery path weaker than primary login**, strong primary MFA only protects paths that avoid recovery.

### Scenario C — Impersonating Owner to Support for Reset

| Stage | Event | Control Point |
| --- | --- | --- |
| 1 | Adversary gathers profile info | Never use accessible PII as a "password" |
| 2 | Calls helpdesk with an urgent pretext | Verification workflows and anti-social-engineering rules |
| 3 | Staff resets access against policy | RBAC, approvals, auditing, alerts |
| 4 | Adversary enrolls own authenticator | Post-recovery enrollment policies and risk limits |

These scenarios highlight that **the adversary's goal is account control**, not necessarily "cracking" OTP or WebAuthn math.

## 14. Threat Matrix by Management Action

| Action | Attack Goal | Core Controls | Evidence to Observe |
| --- | --- | --- | --- |
| Enroll first authenticator | Bind attacker factor to unprotected account | Identity/account binding, protected invite, expiry | Enrollment event on exact account and approved flow |
| Add authenticator | Persist login access from attacker device | Appropriate step-up, proof-of-possession, alerts | Add event, new factor, request auth level |
| Remove authenticator | Weaken security or lock out owner | Permission checks, remaining-factor rules, real revocation | Who removed, what was revoked, post-removal state |
| Change email/phone | Hijack recovery channel | Reauthentication, verify new channel, alert old channel | Which channel changed, timestamp, adjacent events |
| Use recovery code | Bypass primary authenticators | Unpredictable/single-use codes, rate limits, auditing | Code succeeds once, reuse denied |
| Helpdesk reset | Trick or abuse staff permissions | Identity workflows, RBAC, approvals | Requester, handler, evidence/approval record |
| Replace all MFA | Take over account and strip old access | Independent recovery, post-reset holds, alerts | Old/new authenticators and revoked sessions |
| Lock/revoke on lost device | Keep using lost credential | Disable at verifier, inspect sessions and backup channels | Login attempt with old credential fails |

The controls in this table are **risk-based design suggestions**, not a uniform mandatory list for every service. A low-risk forum and a payment-approval platform require different verification levels, yet both must understand all access paths.

## 15. Reauthentication: How Strong and When?

When a signed-in user wants to add/remove MFA, systems can enforce **recent reauthentication**.

Practical questions:

- Does reauthentication use a **previously enrolled authenticator** rather than the new channel being registered?
- Does it protect against phishing, code relay, or accidental taps?
- Is the proof bound to the **current request and specific action**?
- If the session started with weak auth, must assurance be elevated?
- Does the reauthentication grace window fit the risk?
- For high-privilege accounts, are phishing-resistant methods or second approvals required?
- If no old authenticator remains, does the system route cleanly to controlled recovery?

**Asking for one extra OTP is not enough by itself**: if the adversary controls the same phone number used for OTPs and account resets, adding an OTP prompt relies on the exact same weak point.

Conversely, never demand an obsolete, lost security key in every situation: that locks legitimate users out permanently. **Recovery paths must be designed separately** and treated as controlled exceptions, never hidden bypasses.

## 16. Alerts, Delays, and User Protection: Roles and Limits

**Authenticator-change notifications** are detection and response tools, not independent authentication proof.

Alerts should tell users:

- Event type: factor added, removed, replaced, recovery channel changed, or recovery code used.
- Approximate time and enough context to recognize the action.
- Clear instructions if **they did not perform it**.
- A trustworthy contact/revocation path, avoiding sending users to unverified external links.

**Previously trusted channels** help send alerts when a new channel is edited. Yet if the old channel is also compromised, alerts may never reach the owner.

Some systems enforce **cooldowns** or temporary restrictions after recovery, phone edits, or factor additions. This creates a window to spot anomalies before high-risk transactions occur.

However, waiting periods **do not stop attacks alone** if nobody receives alerts, and can severely disrupt legitimate users. Policies must reflect risk, with controlled paths for urgent legitimate cases.

## 17. Risk Signals and Contextual Decisions

Systems can evaluate signals such as:

- A new authenticator requested right after a password reset.
- Recovery email/phone changed, followed immediately by removing old MFA.
- Stale session requesting sensitive actions.
- Device or access environment shifting sharply from normal baselines.
- Multiple failed recovery codes or repeated failed reset requests.
- Unusual helpdesk requests or rapid channel edits.
- Enrolling many new authenticators in a short span.

These signals support **risk evaluation**, not proof of fraud. For example, network addresses shift during business travel, mobile use, or VPN connections. Over-relying on location or "new device" signals causes false denials and privacy concerns.

Depending on severity, the system can allow, demand extra authentication, require approval, delay, restrict actions, or escalate for review. Log **policy reasons** without storing excessive secrets or personal data.

## 18. Auditing to Detect Account Takeover Paths

During incident investigation, "login succeeded" logs alone are insufficient. You need trails of **authentication-privilege changes**.

Necessary fields to capture:

| Event Category | Useful Metadata |
| --- | --- |
| Enrollment | Account reference, timestamp, status, appropriate factor type |
| Add/remove/revoke | Credential reference, action type, before/after state, request source |
| Reauthentication | Timestamp, policy method/level satisfied, no secrets logged |
| Recovery | Recovery method, decision, approving person or workflow |
| Contact channel edits | Changed channel type, timestamps, alerts dispatched |
| Sessions | Sessions/tokens revoked or kept active per policy |
| Alerts | Triggering event, delivery channel, delivery status if known |
| Investigation | Correlation ID, case ID, and resolution status |

**Never store** passwords, OTP codes, recovery codes, private keys, full reset links, raw biometrics, or personal verification answers in broadly readable logs.

Also restrict log access: metadata about accounts, devices, and contact addresses is sensitive. Auditing must support investigation without becoming a new data-leak vector.

### Product-Agnostic Logical Log Example

```text
event: authenticator_added
account_ref: U-042
credential_ref: C-202
initiated_via: active_session
reauthentication_policy: satisfied
notification: queued_to_existing_channel
result: success
```

This record illustrates what info to capture; it does not prove that the "satisfied" policy was enforced properly. Testing must inspect the system's actual decision logic.

## 19. Security Test Suite for Enrollment, Modification, and Recovery

Run tests strictly in **authorized test environments and accounts**, never accessing anyone else's account.

| Case | Condition / Request | Expected Outcome |
| --- | --- | --- |
| T1 | Username and PII known, but no enrollment proof | Cannot bind an authenticator to the account |
| T2 | Single-use or expired enrollment link/code | Cannot be reused to add a factor |
| T3 | Aged session requests adding a passkey | Triggers policy-mandated reauthentication/step-up |
| T4 | Low-assurance session invokes add-authenticator endpoint directly | Denied server-side, not merely hidden in UI |
| T5 | New factor has not completed proof of possession | Not yet treated as an active login credential |
| T6 | Removing the only active factor | Permitted only via safe replacement/recovery flow, no unintended state |
| T7 | Change recovery email then immediately reset MFA | Risk policy and extra verification enforced |
| T8 | Valid recovery code used, then submitted again | Reuse rejected if policy specifies single-use |
| T9 | Repeated wrong recovery codes | Rate limits enforced and risk logged appropriately |
| T10 | Device lost and credential revocation requested | Revoked credential rejected by verifier |
| T11 | Helpdesk reset lacking required approval/permissions | Denied with audit trail recorded |
| T12 | Rogue authenticator added | Capable of alerting, identifying event, and revoking |
| T13 | After MFA change, old tokens/sessions persist | Behavior matches defined and tested revocation policy |
| T14 | User lost old factor yet has valid recovery path | Recovers per risk level without impossible demands |
| T15 | User passes strong MFA yet lacks business authorization | Unauthorized operation remains denied |

Do not mark **PASS** merely because the UI displays success. For these cases, inspect **actual credential state, verifier decision, sessions/tokens, and event logs**.

## 20. Responding When Rogue Authenticator Binding Is Suspected

Scenario: a user receives a "new sign-in method added" alert yet confirms they did not perform it.

### Principled Response Workflow

1. **Verify the alert safely.** Never enter passwords or MFA codes into suspicious email/SMS links; navigate via known official support channels.
2. **Contain continued access** per policy: temporarily freeze sensitive operations or restrict the account when warranted.
3. **Audit all enrolled authenticators**, timestamps added, recovery options, and email/phone edits.
4. **Revoke rogue authenticators** at the authentication system; do not merely delete a display label.
5. **Evaluate active sessions/tokens**, revoke necessary ones, and inspect trusted devices.
6. **Rotate relevant secrets** as appropriate while checking if recovery channels are also compromised.
7. **Assess business impact:** accessed data, created transactions, modified permissions, and linked accounts.
8. **Restore legitimate owner access** via a trustworthy workflow before fully reopening the account.
9. **Preserve evidence and harden controls** on the exploited path.

Changing a password **alone may be insufficient** if the adversary retains an enrolled passkey/security key or live session. Equally, never purge audit records while "cleaning up"; balance evidence preservation, privacy, and log retention policies.

### If the User Genuinely Lost Their Authenticator

This is not automatically an attack. However, the service cannot tell from a self-claim alone whether a factor was truly lost. Sound workflows **help legitimate users recover** while resisting impersonators making the exact same claim.

## 21. Measuring Control Effectiveness Without False Assurance

Useful operational metrics:

- Percentage of add/remove authenticator requests enforcing policy-compliant reauthentication.
- Count of recovery-channel edits closely followed by MFA resets.
- Recovery success, failure, and legitimate-user false-denial rates.
- Attempts at wrong or reused backup codes.
- Time from anomalous factor addition to user alert delivery.
- Mean time to detect, revoke, and recover post-incident.
- Rate of helpdesk resets lacking adequate proof or escalated for review.
- Share of accounts with strong backup factors pre-enrolled.

Interpret numbers in context. **Rising recovery failures** can reflect blocked attacks or legitimate users locked out. **Rising enrolled factors** may reflect a security campaign rather than malicious activity.

Never optimize for "lowest support ticket volume" by dropping verification checks; that can spike account takeovers even as recovery feels faster.

## 22. Design Checklist for Enrollment and Recovery Paths

Before deploying or auditing an MFA service, confirm answers to:

- [ ] Who can **enroll the first authenticator**, and what links it to the owner?
- [ ] Are invites/activation codes **time-limited, single-use, and purpose-bound**?
- [ ] Do adding/removing/replacing factors require **server-enforced reauthentication**?
- [ ] Must new factors prove control before activation?
- [ ] Can the system detect an attacker **hijacking a session and adding a factor**?
- [ ] Are email/phone edits treated as **sensitive recovery-channel changes**?
- [ ] Are alerts sent to pre-registered channels with trustworthy response paths?
- [ ] Are recovery codes unpredictable, rate-limited, single-use, and revocable?
- [ ] Do users who lose all factors have a risk-appropriate controlled recovery path?
- [ ] Does the helpdesk follow verification, RBAC, and approval workflows?
- [ ] Can credentials be **genuinely revoked**, not merely hidden in the UI?
- [ ] Are linked sessions/tokens evaluated for revocation after incidents or sensitive edits?
- [ ] Are unauthorized actions tested across every UI and service endpoint?
- [ ] Do audit logs trace enrollment, edits, recovery, and approvals without exposing secrets?
- [ ] Are backup options available for legitimate users without weakening overall authentication policy?

## 23. Practice Exercises and Discussion

**Exercise 1 — Sketch a threat model.** For a corporate account using password + security key, diagram user, authenticator, browser, account system, email, and helpdesk. Mark at least four trust boundaries and assets crossing them.

**Exercise 2 — Hijacked session.** Assume an attacker holds a valid web session but lacks the original security key. Design an **add new key** flow where possessing the session alone is insufficient. Specify UI and server-side checks.

**Exercise 3 — SIM swap.** A service lets users replace all MFA using only an SMS code to the registered number. Analyze assets, adversary capabilities, takeover path, impact, and two design changes.

**Exercise 4 — Legitimate phone upgrade.** A user still holds their old phone and wants to switch to a new one. Design the sequence for enrolling, testing the new factor, revoking the old one, alerting, and handling mid-migration failure.

**Exercise 5 — Lost all factors.** A user loses both phone/security key and backup codes. Propose a verifiable recovery flow, stating when to delay or deny immediate access and how to avoid permanent lockout.

**Exercise 6 — Helpdesk.** A caller gives full name, employee ID, and birthdate, demanding urgent MFA removal. Write criteria ensuring staff **never accept these as sole proof**, plus escalation rules for approvals.

**Exercise 7 — Testing matrix.** Pick six cases from Section 19. For each, note initial conditions, permitted test actions, expected outcome, and non-sensitive evidence to store.

**Exercise 8 — Alerts and response.** Draft a notification for a newly added passkey showing event, time, warning if unauthorized, and a trusted support path. Omit reset links containing secrets.

**Exercise 9 — Risk tiering.** Examine three accounts: discussion forum, HR profile, and payment-approval account. Identify where enrollment/recovery verification must increase and why.

**Exercise 10 — Incident investigation.** A user reports account takeover despite changing their password. Logs show a new factor added earlier via an old session. List assets and sessions to inspect/revoke, plus the missing preventive control.

### Self-Assessment Questions

1. Why is strong login MFA insufficient if the add-authenticator path is weak?
2. Why must initial enrollment bind accurately to the account owner?
3. What risk can a session-hijacking adversary without the password pose in MFA management?
4. Why must reauthentication be enforced server-side?
5. How do email/phone channels differ from strong authenticators in recovery?
6. Through what mechanism does SIM swap affect recovery paths?
7. When is recovery needed instead of demanding the user's old authenticator?
8. Do recovery codes automatically form two-factor authentication? Why or why not?
9. Why might deleting a UI list item fail to revoke a credential?
10. Which sessions/tokens can be affected when replacing an authenticator?
11. Why should the helpdesk not rely solely on birthdate or employee ID?
12. Alerts aid change detection, so why are they not authentication proof?
13. What are the benefits and limits of a post-recovery cooldown?
14. During investigation, why inspect both rogue factors and exercised business privileges?
15. Why does completing MFA post-recovery not automatically authorize every operation?

## 24. Key Takeaways

- **Enrolling, adding, replacing, removing, and recovering factors are authentication-granting paths** requiring protection just as strict as login itself.
- **An attacker's goal may be binding their own authenticator for future logins**, rather than breaking OTP or cryptography directly.
- **Session theft, email/phone hijacking, and helpdesk deception** can chain into takeover paths even when primary MFA is strong.
- **Enrollment must prove account ownership; adding/replacing factors requires reauthentication and new-factor verification** matched to risk.
- **Recovery is a special case:** it must assist real owners who lose factors, without making public info or one hijackable channel sufficient for all accounts.
- **Credential revocation, session governance, alerts, and auditing** must span the lifecycle; changing a password alone may fail once a rogue factor is attached.
- **MFA does not replace authorization:** even strongly authenticated subjects require privilege checks on every resource and action.
- **Effective threat models link adversary → entry point → boundary → action → impacted asset → controls and tests**, rather than merely listing attack names.
