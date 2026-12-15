# Limitations of Security Questions, Email, and SMS in MFA Recovery

## 1. When a Recovery Path Becomes an MFA Bypass

Lan uses a FIDO2 security key to sign into an administrative account. When the key is lost, the support system allows resetting MFA simply by answering **“What was the name of your elementary school?”** and receiving a code via **SMS**. Someone else who knows Lan's personal information, or hijacks Lan's phone number, can exploit this workflow to enroll a new authenticator. Although the primary login flow has strong phishing resistance, **a weak recovery path can nullify that protection**.

This lesson belongs to the **Access Recovery** chapter in the multi-factor authentication (MFA) domain. The content explains **general security**, independent of programming languages or service providers.

After this lesson, you will know how to:

1. Distinguish account recovery, password reset, and authenticator replacement/enrollment.
2. Explain why **security questions (KBA)**, **email**, and **SMS** do not automatically prove the recovery requester is the account owner.
3. Evaluate **common points of failure** between recovery channels and primary sign-in paths.
4. Prioritize **backup authenticators, pre-issued recovery codes**, and risk-commensurate verification workflows.
5. Design a recovery flow with attempt limits, anti-replay, alerts, audit trails, and old credential revocation.

**Core message:** MFA recovery is not merely “resending a login code.” It can **change who is allowed to prove identity in the future**, so it must be treated as an operation as sensitive as adding, replacing, or removing an authenticator.

## 2. Identifying the Exact Operation Requiring Recovery

| Situation | Nature | Why do they differ? |
|---|---|---|
| **Forgot password** while retaining valid passkey/security key | Resetting a knowledge credential | The remaining valid authenticator can verify authority to change the password |
| **Lost TOTP phone** while retaining backup security key | Replacing a lost authenticator | Can authenticate with the registered backup method and then issue a new method |
| **Lost all authenticators** and no recovery codes remain | Full account recovery | No normal auth evidence left; requires a separate recovery workflow |
| **Changing contact phone/email** | Changing communication/recovery channel | Controlling the new channel does not make someone the account owner |
| **Browser session still open** after device loss | Previously issued session remains active | Cookies do not automatically prove the current operator is the owner or just completed MFA |
| **Method suspected copied/compromised** | Credential incident response | Requires revoking old rights, assessing sessions/tokens, and protecting account before issuing new |

**Adding another authenticator while a valid method remains** should require appropriate authentication strength and recency; that is a *normal binding* flow. **Recovery** is used only when the account owner cannot complete the normal flow, or under special organization-approved procedures. Never turn “Forgot MFA” into a security-edit path with fewer checks without assessing risk.

### 2.1. Ability to Receive Messages Does Not Equal Identity Assurance

Three conclusions must remain separate:

- **Email address/phone number exists and receives messages:** information about the delivery channel.
- **Someone currently reads email/SMS:** evidence of channel control at that moment.
- **That person is authorized to remove current auth factors and add new ones:** a highly sensitive authorization decision demanding evidence and policy **stronger than reading a single message** in many situations.

A valid recovery token can prove the sender **holds the token**, not that the token wasn't forwarded, the channel wasn't hijacked, or the sender is the original account owner.

## 3. Threat Model for the Recovery Path

```mermaid
flowchart TD
    A[User requests recovery] --> B{Registered backup authenticator or code remains?}
    B -- Yes --> C[Verify backup method]
    B -- No --> D[Risk-tiered recovery workflow]
    D --> E[Security questions / Email / SMS]
    E --> F{Independent and sufficient proof?}
    F -- No --> G[Disallow MFA change from a single weak signal]
    F -- Sufficient per policy --> H[Verify identity and authority to change]
    C --> H
    H --> I[Enroll + verify new authenticator]
    I --> J[Revoke old methods needing revocation]
    J --> K[Notify, audit, monitor sessions]
```

The diagram highlights **control gates**; it does not claim email, SMS, or security questions can independently achieve high recovery assurance. In many high-assurance systems, these signals should only **assist, notify, or initiate requests**, never serving as sole justification.

| Attack vector | What the attacker exploits | Consequence if recovery is weak |
|---|---|---|
| **Public personal info** | KBA answers can be looked up or guessed | Resets MFA using non-secret knowledge |
| **Old data breaches** | Questions, answers, emails, phone numbers previously leaked | Bypasses multiple steps drawn from the same data source |
| **Email takeover** | Leaked password/mail session, forwarding, delegation | Receives reset links or confirmation codes |
| **Phone number takeover** | SIM swap, number port-out, device access | Receives SMS OTPs instead of the owner |
| **Phishing/relay** | User tricked into sharing valid link or OTP | Uses token before owner can react |
| **Reusing same device/session** | Malware or holder of a device with mail left open | Reads both recovery request and confirmation code |
| **Customer support abuse** | Impersonation, pressuring exceptions, privilege abuse | Staff removes MFA or adds unauthorized devices |
| **Pre-recovery channel swap** | Receiving email/number altered in a weak session | Codes sent straight to the account hijacker |

When analyzing, ask: **if an adversary compromises just one thing (email, SIM, session, device, or personal data), can they complete the entire recovery?** If yes, the recovery path has a **common point of failure** requiring mitigation.

## 4. Limitations of Security Questions and KBA

**Knowledge-Based Authentication (KBA)** asks things presumed known only to the account owner, like first pet's name, hometown, birth date, or old address. In practice, many answers:

- Already appear on social media, public records, transactions, leaked databases, or conversations.
- Are easy to guess or come from a small possibility space; acquaintances may know them.
- Are hard to remember consistently if answered long ago or formatted differently.
- Can be exposed once and reused; unlike cryptographic keys, they cannot easily be “rotated.”

**Example:** “Elementary school name” is biographical trivia, not a user-bound authenticator protected by cryptography. Answering correctly does not prove the responder possesses a device or just completed an independent factor.

### 4.1. Are “User-Defined Questions” Safer?

If a user creates a **random, long, secret, non-reused string** as an answer, that value acts closer to an **extra password** than biographical trivia. It remains a **knowledge factor**; asking two memorized strings does not create MFA. If the string can be pulled from the same password manager or compromised device, independence drops even further.

Therefore, do not try to “rescue” KBA by multiplying question counts and claiming two-factor security. Raising three questions to five worsens UX without fixing the root flaw: **answers are not proof of possessing a registered authenticator**.

### 4.2. Where Can KBA Be Used If Legacy Systems Cannot Drop It Yet?

Ideally, **never use security questions as the sole condition** to strip MFA, reset strong factors, or recover privileged accounts. In legacy systems, KBA may serve as a **low-trust secondary signal** inside another verification workflow, with attempt limits, monitoring, and a deprecation plan.

Never write plaintext KBA answers into logs, tickets, or support transcripts. **Hashing answers** mitigates some storage risks, yet cannot cure guessable answers or ones known to others. Never reuse KBA as a **“second MFA factor.”**

## 5. Limitations of Using Email for MFA Recovery

Email is very useful for **alerting on account changes**, verifying a contact address, and delivering links that initiate support workflows. However, ability to read mail **does not prove original identity** or ensure the requester is authorized to replace authenticators.

### 5.1. Commonly Overlooked Dependencies

1. **Mailbox may be compromised:** leaked email password, stolen mail session, malware, or third-party apps with mail-read permissions.
2. **Shared or forwarded mailboxes:** multiple people can read messages sent to one address, even while the primary recipient retains control.
3. **Single point of failure:** if email and the app share a password, IdP, or compromised device, recovery is **not independent** of login.
4. **Pre-recovery address swap:** adversaries can change the recovery email in a hijacked session, then receive all subsequent links.
5. **Lost control of old email:** corporate mailboxes get revoked upon job departure, or domains/inboxes get reassigned to someone else.

**Illustrative case:** A financial account mandates passkeys, yet “Forgot passkey” just sends a link to the registered email. Someone compromising the mailbox can click the link to **remove existing passkeys** and add their own authenticator. That is a bypass degrading assurance across the whole account.

### 5.2. Email Links/Tokens Must Still Be Technically Protected

Even when email only plays a **secondary role** or serves low-risk accounts, tokens need to:

- Be generated from a secure random source, sufficiently unpredictable; **bound to the exact account, purpose, and request**.
- Have short lifetimes matching risk; **single-use only**, updating token consumption state atomically.
- Never substitute for stronger verification merely because the user opened a link.
- Be handled on the **official domain**, with no open redirects, and no leaks via referrers, analytics, logs, or tickets.
- Enforce send-rate limits, anti-account-enumeration, and retry controls; error messages must not reveal which users hold accounts.

**Magic link quirk:** Email scanners can auto-fetch URLs for inspection. Never let a scanner's `GET` request automatically **strip MFA or alter credentials**. Require active user confirmation inside a protected context, executing changes only after checking all conditions.

When using email recovery links, users should visit the **known website** directly to check progress, rather than being asked to forward tokens/links to support staff. A recovery token is a **temporary credential** requiring secret-grade protection.

### 5.3. Notification Emails Differ from Approval Emails

An alert to an **address registered before the change** helps detect unauthorized MFA removal. Yet an email asking “If this was you, click approve” does not become strong proof to **authorize swapping authenticators**. Detection capability and authority verification are **two separate functions**.

## 6. Limitations of Using SMS for MFA Recovery

SMS proves someone can read messages sent to **a phone number at that moment**; it does not ensure the recipient is the previously registered owner or authorized to alter MFA.

### 6.1. Key Risks

| Risk | Meaning for recovery |
|---|---|
| **SIM swap / SIM control transfer** | Attacker tricks or exploits carrier processes to receive SMS for the registered number |
| **Unauthorized number port-out** | Messages route to someone else's SIM |
| **Recycled phone numbers** | Previous user no longer owns the number while the account still points to it |
| **Lost, unlocked, or malware-infected phone** | Others can read notifications/SMS on the device |
| **Transport and receiving device** | SMS offers no end-to-end cryptographic assurance of the right recipient like phishing-resistant authenticators |
| **Real-time phishing** | User can be tricked into reading codes aloud; attacker relays them while valid |

**Example:** An employee loses control of their phone number due to a SIM swap. If the system permits “receive SMS → remove passkey → add new passkey,” access can be hijacked even though the original passkey was never broken.

### 6.2. Is a Short-Lived SMS OTP Enough?

No. Short lifetimes and single-use curb guessing/replay **later**, yet codes can still be used **immediately within the validity window**. Secure generation, attempt/resend limits, account/purpose binding, and anti-reuse are required. However, **good OTP engineering does not eliminate SIM swap or code-relay risks**.

NIST SP 800-63B sets specific requirements/restrictions on PSTN-based methods; check the **exact edition and assurance level** when applying standards. Never treat SMS as equivalent to phishing-resistant MFA, and especially never use SMS **alone** to replace high-assurance authenticators on privileged accounts.

### 6.3. When Changing Contact Numbers

Changing a phone number means **changing a recovery channel**, not just editing profile trivia. For important accounts, services must evaluate reauthentication, verify user control of the **new number**, warn the **old number if still feasible**, log audits, and consider time/risk limits when suspicious signs appear.

If the old number is compromised, do not require sending OTPs to the old number as the **sole path**, as that aids adversaries or locks out the real owner. Instead use **backup methods or recovery verified via an alternate path**.

## 7. Comparing Suitability of Recovery Options

| Option | What it proves | When more suitable? | Limitations |
|---|---|---|---|
| **Security questions / KBA** | Knowing a fact/answer | Only as a low-weight secondary signal in legacy systems, if permitted | Lookupable, guessable, previously leaked; not MFA |
| **Email link / OTP** | Access to message/token | Contact verification, alerts, supporting low-risk flows | Mailbox/session/forwarding takeover; not inherently independent |
| **SMS OTP** | Reading messages at active number | Notifications or channel checks when policy permits | SIM swap, recycled numbers, phishing; not phishing-resistant |
| **Registered backup authenticator** | Control of proof bound to the account | Priority choice when losing primary device | Must protect backup method and verify policy compliance |
| **Pre-issued single-use recovery code** | Holding backup secret issued while controlling account | Recovery per defined policy | Lost/leaked codes can be abused; assurance depends on design |
| **Controlled identity recovery workflow** | Verification proof via official risk-matched workflow | When no backup methods remain | Resource-intensive, prone to spoofing and human error |
| **Synced passkey recovery** | Control of account/device within sync ecosystem per policy | When provider supports and risk model accepts | Sync account's own recovery path must also be protected |

Never rank all options absolutely: e.g., a recovery code sitting on a malware-infected laptop may protect poorly; a touch-only backup authenticator lacking UV may fail certain assurance tiers. **Policies must assess the actual method, storage, account binding, and revocation path.**

### 7.1. Distinguish “Assistance Channel” from “Grounds to Issue Authenticators”

Email/SMS are useful to **send alerts, reach the account owner, open support requests, or deliver status updates**. Those roles do not require claiming they are **sufficient proof to drop all MFA**. Good designs keep two decisions separate:

1. **Who can start a support request?** Potentially anyone providing an account identifier, with anti-enumeration responses.
2. **Who is authorized to replace authenticators?** Only someone who passed recovery checks matching risk and policy.

## 8. Designing Risk-Tiered Recovery Policies

Systems must clearly state **assurance goals** before permitting a recovery path. Different account classes carry different value and blast radius.

| Account / action group | Sensible policy direction | What to avoid |
|---|---|---|
| Low-sensitivity accounts, no critical data | Simpler email flows may be considered if target assurance permits and risk is accepted | Claiming strong MFA assurance was maintained despite email-only verification |
| Accounts holding personal data, primary email, financial transactions | Prioritize backup methods / issued recovery codes, extra checks, and risk monitoring | Stripping all MFA from one email link or one SMS |
| Admins, privileged systems, identity policy changes | Prioritize approved backup authenticators; if gone, strict-vetting recovery with staff controls and audit | Letting support drop MFA based solely on KBA or a call |
| Accounts showing takeover signs | Isolate/revoke sessions, secure account before recovery; verify true authority | Issuing new credentials to whoever controls suspicious email/sessions |

**These are risk-based decision examples, not rigid standard mandates.** Organizations must cross-check NIST/industry standards, laws, vendor capabilities, and committed assurance levels. Without a strong enough recovery path, **temporary refusal or routing to dedicated vetting** can be safer than auto-stripping MFA.

### 8.1. Four Principles to Prevent Protection Downgrades

1. **Plan ahead:** invite users to bind backup authenticators and store recovery codes safely **before** losing devices.
2. **Never let a weak path defeat a strong path:** if primary login requires phishing-resistant keys, removing keys should not rely **solely** on an easily compromised email, SMS, or KBA signal.
3. **Assess full account state:** current permissions, recent method edits, anomalous events, issued sessions, and alert recipients.
4. **Keep valid support paths:** users losing all factors still need controlled recovery; workflows must never force disclosing passwords/OTPs/seeds to staff.

### 8.2. Waiting Periods and Notifications Are Supplementary Layers Only

For privileged accounts or unusual requests, services may apply **waiting periods**, temporary privilege limits, alerts to prior channels, or independent approvals. These layers aid detection and damage limitation; **they do not replace identity proof**.

Never declare a fixed wait like “24 hours is always safe”: needed rigor depends on risk and workflow. If an account is actively hijacked, extending a wait while **leaving the attacker's old session active** solves the wrong problem.

## 9. Secure Recovery Workflow: A Reference Model

```mermaid
flowchart TD
    A[Recovery request] --> B[Uniform response, create expiring case]
    B --> C[Assess account/risk, protect sessions]
    C --> D{Valid authenticator or recovery code remains?}
    D -- Yes --> E[Verify exact method/code and policy]
    D -- No --> F[Organization-approved identity recovery]
    F --> G{Sufficient evidence and approval authority?}
    E --> G
    G -- No --> H[Do not issue new method; explain handling]
    G -- Yes --> I[Create pending new-method enrollment request]
    I --> J[Verify new method]
    J --> K[Revoke old credentials needing revocation + inspect sessions]
    K --> L[Notify, audit, monitor, confirm completion]
```

### Phase 1 — Receive Request and Protect Information

- Receive requests via **official support paths** and create a tracking case ID, returning responses that do not reveal whether an email/phone has an account.
- Rate limit requests, resends, code entries, and support actions; avoid allowing brute force while preventing mass DoS.
- Never send **TOTP seeds, private keys, current passwords, or active OTPs** directly to requesters or support staff.
- Capture needed risk signals (recent email/phone change, unfamiliar login, lost-device report, repeat requests), not relying solely on IP.

### Phase 2 — Verify Recovery Authority

**Prioritize pre-registered paths:** remaining valid backup authenticator, unused recovery code, or policy-accepted method. When none remain, move to **identity/authorization verification** aligned with risk and required assurance.

For staff-assisted workflows, control **who can execute**, verification depth, factor-removal rights, second-approver triggers, and auditing. Staff must never **read secret codes on the user's behalf**, ask for cookies/seeds, or grant exceptions just because a caller presses hard.

### Phase 3 — Bind New Authenticator

Once recovery authority is approved:

1. Create a **new enrollment transaction** bound to exact account ID, method type, expiration, and approver/process.
2. Require the user to prove setup of the **new method**: e.g., protocol-level WebAuthn registration checks or first TOTP code from a pending seed.
3. Activate only upon verification completion; never let clients self-submit `confirmed=true` to decide.
4. Revoke old authenticators when lost/compromised or per replacement policy; update **recovery codes**, recovery channels, and device lists as needed.
5. Review/revoke **sessions, refresh tokens, or other credentials** if account intrusion is suspected.

In routine device upgrades, organizations may permit a controlled overlap window. When authenticator compromise is suspected, **never keep old methods active merely for login convenience**.

### Phase 4 — Notify, Audit, and Resume Operations

Alert **pre-change registered contact channels** where feasible, detailing added/removed method types, timestamp, and official incident reporting channel. Omit recovery codes or auto-MFA-removal URLs.

Audits must link **requester, verification method, approver/group, replaced authenticator, timestamp, revoked sessions, and outcome**. Avoid retaining ID photos or sensitive personal data longer than legally/policy required.

## 10. Recovery Codes and Backup Authenticators: Preparing Pre-Incident

### 10.1. Single-Use Recovery Codes

Recovery codes are **pre-issued backup secrets**, typically displayed once for safe storage. Systems need:

- Secure random generation with appropriate entropy; avoid simple, predictable codes.
- Binding to **exact account**, recovery purpose, and active status.
- Attempt limits; upon success, **mark used atomically** to block replay.
- Ability to revoke/re-issue new batches while invalidating old batches per policy.
- Protected storage via appropriate secret-verification mechanisms, such as **salted/keyed hashes** and server-side secret management matching code length properties.

Users should keep backup codes **separate** from the primary device, such as a secure vault or safely stored printout; avoid screenshots in public sync albums, self-sent emails, or sticky notes on monitors.

**Limitation:** Recovery codes remain **bearer secrets**. If copied, someone else can spend them before the owner. Recovery codes restore access per policy, **never proving legal identity or every AAL by themselves**.

### 10.2. Backup Authenticators

For example, an administrator enrolls **two different security keys** kept in two safe places. If the first key breaks, the second lets them authenticate and perform replacement via official workflows. That is usually far easier to govern than stripping all MFA via SMS.

However, **two registered keys do not mean both are used in one sign-in**. Backup keys improve recoverability; per-login MFA assurance still depends on the authenticator actually used and user verification policy. Periodically test that backup keys work and know how to revoke the **exact credential** when one key is lost.

## 11. Does Combining Security Questions + Email + SMS Create Strong MFA?

**Not by default.** All three checks may depend on one device, one mailbox, or leaked data. For instance, a user has email open on their phone, gets SMS on that same phone, and answers questions found on social media profiles. Whoever controls that device can pass all three steps.

**Counting steps does not equal counting independent factors.** A workflow with three email/SMS OTPs may still fail recovery policy for a phishing-resistant authenticator. Adding an SMS code to email fails to eliminate **common points of failure** if both email and phone number recover via the same compromised account or device.

Evaluate any combination using these questions:

1. What does each channel **actually prove**, and is it recognized under the required assurance level?
2. Can the channels be hijacked via a **single incident** (device, SIM, email, IdP, support agent)?
3. When the user claims one channel is lost, does the system **lower requirements** and allow skipping remaining channels?
4. Does the flow allow **replacing all authenticators** or swapping recovery contacts right after this chain of weak signals?
5. Is there a way to protect real owners needing recovery without **handing control to whoever hijacked the contact channel**?

**Good policies** specify whether each proof *accepts a request, sends an alert, assists verification, or approves swapping authenticators*. Never assemble weak signals and infer high assurance by default.

## 12. Human Support Channels: Preventing Social Engineering and Privilege Abuse

When users lose all methods and lack recovery codes, organizations may need verified human support. This is a **privileged path**, as support staff can alter someone's sign-in capability.

### 12.1. Essential Governance Measures

| Control | Objective |
|---|---|
| **Written, approved procedures** | Prevent individual staff from inventing “favors for familiar customers” |
| **Risk-matched verification** | Proof must suit account class, never solely personal questions or a phone call |
| **Role separation / extra approval when needed** | Reduce risk of one agent unilaterally stripping MFA on privileged accounts |
| **Least privilege for support** | Block viewing TOTP seeds, private keys, or active OTP/recovery codes |
| **Alert pre-existing channels** | Help owners detect unauthorized recovery initiation |
| **Audits and periodic reviews** | Distinguish who verified, who approved, and which credentials changed |
| **Private record handling** | Limit collected personal data, viewing access, and retention |

**Scenario:** A caller claims to be a director, demanding staff remove a security key immediately to “clear an urgent transaction.” Reputation, rank, or time pressure **is not authentication proof**. Staff must follow process and escalate under high risk, never asking callers to read OTPs or recovery codes for “quick verification.”

### 12.2. Never Treat Out-of-Band Calls/Messages as Sole Grounds

Caller ID numbers can be spoofed; sender email addresses can be compromised. Hence phone/email requests should only **open a support case**, not authorize credential swaps. When feasible, call back via a **pre-established trusted channel** combined with policy-aligned checks. Answering **profile records** correctly does not prove possession of an authenticator.

## 13. Real-World Scenarios and Decision Making

### Scenario A — Admin Loses Security Key

**Context:** Admin owns two FIDO2 keys; their daily key is lost. They still have the backup key.

**Handling:** Use backup key to authenticate per policy and run the **replace/remove credential** flow with appropriate reauthentication. Enroll the new key, test usage, revoke the **exact lost key's credential**, then review sessions if device/key misuse is suspected.

**Lesson:** No need to drop to KBA/SMS just because one key is lost; a trusted backup exists.

### Scenario B — Email Compromised, “Forgot MFA” Requested

**Context:** An adversary accesses the owner's mailbox and initiates an MFA reset via email link.

**Handling:** If the account mandates strong MFA, an email link is **insufficient** to activate new authenticators. Demand backup proofs or controlled recovery, rate limit requests, audit, and send alerts via appropriate channels. Once mailbox takeover is confirmed, secure the email and audit all dependent sessions/accounts.

**Lesson:** Email verification does not equal authority to alter the account's root of trust.

### Scenario C — User Changes Phone Number

**Context:** Old number was recycled by the carrier; owner wants recovery codes on a new number.

**Handling:** Never send SMS to the old number and treat replies as identity proof; someone else may now own that number. Pivot to backup authenticators or approved recovery to **update contact channels**, then verify the new number and notify per policy.

**Lesson:** Phone number control is a **mutable state**, not an immutable identifier.

### Scenario D — Lost Phone While Browser Stays Signed In

**Context:** User retains an old session on a laptop without any MFA methods left. App offers removing TOTP immediately since the cookie is unexpired.

**Handling:** Assess session auth level and recency, session-hijack risk, registered backup methods, and recovery policy. For important accounts, **never allow stripping MFA solely on an old session**; when unable to re-authenticate, route to formal recovery.

**Lesson:** A session can sustain routine access yet **is insufficient grounds to swap authentication methods**.

## 14. Scenario Exercises with Solutions

### Exercise 1 — Three Security Questions

**Prompt:** A service strips all MFA factors after correctly answering three questions on school name, birthplace, and pet.

**Answer:** Unacceptable. Answers can be looked up/guessed and remain knowledge-only. Pivot to backup authenticators, recovery codes, or risk-matched recovery; never equate three questions with three factors.

### Exercise 2 — Email and SMS on One Device

**Prompt:** User reads email and SMS on the same lost phone. Service asks for both email OTP and SMS OTP and declares it secure.

**Answer:** Same device is a **common point of failure**. Two codes do not prove two independent factors, and both are phishable. Evaluate the real recovery path, not merely code counts.

### Exercise 3 — Email Link Expired Yet Session Survived

**Prompt:** Recovery email token expires after 10 minutes, yet prior usage stripped MFA and granted a long-lived session.

**Answer:** Token expiration **does not revoke granted sessions or new authenticators**. When abuse is suspected, revoke sessions/tokens, unauthorized credentials, and investigate recovery flows.

### Exercise 4 — Recovery Code Used Twice

**Prompt:** Two concurrent requests present the same recovery code and both succeed.

**Answer:** Consume codes **once, atomically** in a trusted state store with attempt limits and exact account binding. Used codes must never regain validity via race conditions.

### Exercise 5 — Support Receives “Urgent” Call

**Prompt:** Caller recites DOB and address, wanting staff to remove a security key on an admin account.

**Answer:** Insufficient. That info may be public or leaked. Support must follow commensurate verification, obtain independent approval per policy, log audits, and refuse waiving conditions under time pressure.

### Exercise 6 — Switching to a New Authenticator

**Prompt:** Post-recovery, the app displays a new TOTP QR and immediately marks it `active` without checking the first code.

**Answer:** Must use a `pending` state, verify the first TOTP code and transaction conditions prior to activation. Displaying a QR does not prove the user bound the right app; safeguard seeds and destroy compromised pending seeds.

### Exercise 7 — Recovery Workflow with Waiting Period

**Prompt:** System sets a 24-hour waiting period yet lets a suspected stolen session grant admin roles during that wait.

**Answer:** Waiting periods **do not replace session isolation and permission controls**. If session hijack is suspected, enforce timely abuse-mitigation measures alongside recovery investigation and verification.

## 15. Negative Test Matrix for Recovery Workflows

Test in **authorized lab/account environments** using simulated data and contacts. Never hijack real phone numbers, email accounts, or OTPs belonging to others.

| Test case | Input conditions | Expected result |
|---|---|---|
| 1. Valid KBA, no other proof | Correctly answers discoverable personal info | Refuses removing MFA on strong-assurance accounts |
| 2. Valid email link yet method too weak | Correct email token, lacks policy recovery proof | Blocks swapping authenticator; preserves protection level |
| 3. SMS from changed old number | Message sent to number no longer owned by account holder | Not used to auto-approve recovery |
| 4. Already used link | Resubmitting token post-consumption | Rejects replay |
| 5. Two requests using same recovery code | Concurrently sending one valid code | Accepted at most once |
| 6. Token wrong account/purpose | Using email-verify token as MFA-removal token | Rejected for binding mismatch |
| 7. Scanner auto-opens link | GET request from mail scanner | Does not auto-swap credentials or improperly consume sensitive tokens |
| 8. Privileged account showing hijack signs | Unfamiliar session + MFA reset request | Blocks unverified changes; triggers policy checks/isolation |
| 9. Verified recovery yet failed enrollment | New authenticator fails control verification | New credential not activated |
| 10. Remove credential with no replacement | User requests deleting sole method | Warn/constrain workflow to avoid lockout unless emergency isolation needed |
| 11. Out-of-scope support agent | Unauthorized support attempts changing MFA | Rejected, audited, and alerted as appropriate |
| 12. Swap email/phone then reset immediately | New recovery channel altered in risky session | Enforces re-verification, alerts, and appropriate limits |

**Acceptance criteria:** No recovery path grants **new authenticators or higher-privilege sessions** solely from weak data when policy mandates strong evidence. Every change must be traceable, revocable, and avoid permanent exceptions.

## 16. Design and Operations Checklist

**For development/security teams**

- [ ] Distinguish **forgotten password**, **swapping authenticators while holding a method**, and **recovery upon losing all factors**.
- [ ] Recovery policies tier by **risk, privileges, and assurance level**, not just visible account labels.
- [ ] **Never use KBA/personal questions as sole grounds** to strip MFA, especially on sensitive accounts.
- [ ] Email/SMS treated as **communication channels or supplementary signals** unless policy explicitly proves a specific usage meets requirements.
- [ ] Check common points of failure across email, SMS, passwords, IdP, devices, and recovery channels.
- [ ] Prioritize **backup authenticators / pre-issued recovery codes**; maintain support mechanisms when these proofs are gone.
- [ ] Identity-verifying support paths enforce procedures, RBAC, approvals when needed, and full audits.
- [ ] Recovery tokens are random, account/purpose-bound, expiring, single-use, and attempt-limited.
- [ ] Reset links leak via no logs/referrers/open redirects; never trigger security edits via a single GET.
- [ ] Protections block account enumeration, OTP spam, bulk recovery-channel swaps, and CSRF on state changes.
- [ ] New authenticators must **prove control** prior to activation.
- [ ] Lost/compromised old credentials are revoked; related **sessions/tokens** handled per incident scope.
- [ ] Notifications route to channels **existing before the change** where feasible, omitting secrets.
- [ ] Capable of detecting and handling unauthorized support MFA removals, repeat resets, or abnormal channel swaps.
- [ ] Tested negative cases in Section 15 table, including concurrent requests.

**For users**

- [ ] Register backup methods while controlling the account; periodically verify backups work.
- [ ] Store recovery codes **separately and safely**, never sending via chat/email or sharing with support.
- [ ] Protect mailboxes, phone numbers, and passkey sync accounts, as they affect recovery.
- [ ] Never supply OTPs, reset links, recovery codes, or passwords to anyone claiming to be support.
- [ ] On device loss or suspected compromise, report via **official channels** and check active sessions and registered methods.
- [ ] Post-recovery, review authenticator lists, recovery channels, open sessions, and security alerts.

## 17. References and Summary

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, binding, recovery, session management, and authentication assurance levels. Check the **exact applicable standard edition** when enforcing specific requirements.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA methods, factor changes, recovery, and preventing account takeover.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, expiration, attempt limits, anti-enumeration, and flow consistency.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication, re-verification, and handling sensitive actions.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session bounds, cookies, and incident revocation.
- [CISA — Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/phishing-resistant-mfa): rationale for prioritizing phishing-resistant auth on high-value accounts.

**Conclusion:** **Security questions** are easily discoverable or guessable; **email** proves only mailbox access; **SMS** reflects reading messages at a current number and faces SIM-swap/recycled-number risks. They can support communication and risk-assessed workflows, yet **are not inherently strong enough evidence to remove or replace all MFA authenticators**. Making recovery both usable and secure requires preparing **backup methods**, checking recovery authority per policy, binding and verifying new authenticators, revoking old credentials/sessions when needed, and maintaining trustworthy notifications and audits.
