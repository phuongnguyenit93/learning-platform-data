# Independent Notifications When Adding a New Authenticator or Unauthorized Changes Occur

An account can use very strong MFA at sign-in yet still be hijacked if an attacker **attaches their own authentication device**, changes the recovery email, and deletes the old factor. In those situations, a security notification is a critical opportunity for the account owner to detect an uninitiated change and respond in time.

However, sending a "New authenticator added" email to **the very email address that was just changed** may fail to let the real account owner know what happened. That is why **independent notifications** are needed: messages delivered over a channel **previously verified and trusted**, rather than relying solely on details altered by the action or the session just used.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of general **Multi-Factor Authentication (MFA)** security knowledge. Its content applies to security keys, passkeys, TOTP, push apps, phone numbers, recovery channels, and online services, independent of programming languages or vendors.

> **Design principle:** The actor performing a sensitive change must never be able to control the entire evidence and notification channel about that change itself. **Notifications are a detection and response layer**, not a substitute for identity verification, step-up MFA, or authorization controls over the change.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **independent notifications**, out-of-band (OOB) verification, approval requests, and MFA factors.
- Identify changes requiring alerts: adding, replacing, or removing authenticators; changing recovery channels; MFA resets; changing privileges and trusted devices.
- Determine **notification channels verified prior to the change**, including cases where the old channel is lost or compromised.
- Design notification content that is useful yet **never discloses OTPs, keys, recovery codes, or unnecessary personal data**.
- Define delivery timing, anti-loss policies, delivery failure handling, and spoofed-notification controls.
- Build a response workflow when the user selects **"I did not make this change."**
- Test edge cases: sequential email and passkey changes, attackers holding valid sessions, session revocation, and recovery upon device loss.
- Establish audit evidence, monitoring metrics, and a practical implementation checklist.

## 2. What Is an Independent Notification and What Is It Not?

An **independent notification** in the MFA lifecycle is an alert message about a security action sent via **a mechanism that does not depend entirely on the session or new details used to execute that action**.

Examples:

- A new passkey is enrolled. The service sends an alert to **a previously verified email** and/or a previously linked security app, rather than displaying a notice solely inside the session that just added the passkey.
- A recovery phone number is changed. The system notifies **the still-trusted old number or contact channel**, rather than messaging only the new number.
- Support staff reset MFA. The system sends a notification to the account holder's registered channel and writes an audit event, rather than notifying only the agent who handled it.

**An independent notification is NOT:**

- **A second MFA factor:** receiving an alert email does not prove the person signing in owns the account.
- **Out-of-band (OOB) authentication:** a one-way notification does not execute a protocol proving control of an OOB authenticator.
- **Proof of an approved transaction:** a user failing to reply to an alert **does not mean they consented**.
- **A guarantee the change is valid:** notifications can arrive after an event already completed; **pre-change** controls are still required.
- **The sole recovery mechanism:** notification channels can become unavailable or compromised.

**Independence here means independence of risk and control source**, not merely sending two copies of the same email to two mailboxes that can be compromised with the same credentials.

## 3. Why Does the MFA Lifecycle Need a Dedicated Alert Channel?

Most factor-change operations can grant access **outlasting the current session**.

| Operation | Consequence If Unauthorized | Why an Independent Notification Is Needed |
| --- | --- | --- |
| Add passkey or FIDO2 key | Attacker gains a credential to authenticate later | Account owner must know a new key they did not enroll exists |
| Add TOTP/push app | Outsider gains an additional authentication method | May go unnoticed if shown only inside the hijacked session |
| Change OTP phone number | Codes can route to someone else | New number is not a trusted channel to confirm changing the number itself |
| Change recovery email | Stranger can control account resets | New mailbox is not guaranteed to belong to the original owner |
| Remove final factor / downgrade MFA | Account becomes weaker | Account owner must be alerted immediately |
| MFA reset via helpdesk | Support workflow can become a bypass | Must detect social engineering, insider abuse, or misidentification |
| Add trusted device | Future sessions may skip certain steps | This change expands access surface |
| Change recovery method | Impacts ability to regain the account | Old channel may be the final way to detect it |
| Revoke authenticator | May cut off legitimate users | Account owner needs to know why and how to recover safely |

Notifications **need not share identical content and urgency** across every event. Adding a first device, revoking a lost device, and disabling all MFA carry different risk levels.

## 4. Threat Model: What Might the Attacker Control?

Consider a service using passwords, passkeys, and recovery email. Key threat assumptions:

1. **Session hijacking:** attacker holds a valid cookie/token and tries to add a new authenticator.
2. **Contact channel compromise:** attacker can read the victim's email or receive their SMS.
3. **Changing channel before changing factor:** attacker switches email/phone to their own address to intercept alerts.
4. **Support abuse:** an impersonated call convinces helpdesk to remove existing factors.
5. **Device malware:** the same device holds both the active login session and the notification channel.
6. **Suppressing/disrupting alerts:** attacker tweaks notification preferences, marks read, deletes history, or filters email to spam.
7. **Alert fatigue:** repeated fake changes/requests exhaust the user into ignoring real alerts.

**The security objective** is not merely "email sent," but giving the account owner **a reasonable chance to notice the change and a trustworthy path to report/revoke it**.

An old channel **could also already be compromised**. Never claim independent notifications are absolute protection; assess trust levels and favor multiple detection mechanisms when risk is high.

## 5. Trust Boundaries in the MFA Change Flow

```mermaid
flowchart LR
    U["User / current session"] -->|"Request to add factor"| ID["Identity service"]
    ID -->|"Step-up + authz check"| C{"Allow change?"}
    C -->|"No"| X["Deny + log"]
    C -->|"Yes"| A["Update authenticator"]
    A -->|"Security event"| E["Alerting system"]
    E -->|"Pre-verified channel"| OLD["Old trusted email / device"]
    E -->|"Additional notice"| NEW["Newly enrolled channel"]
    OLD --> R["Report 'Not me'"]
    R --> IR["Respond, investigate, revoke"]
```

In this diagram, **the new channel** may receive notifications for normal operation, yet **must never be the sole source** the service relies on to alert about its own creation.

Distinguish:

- **Channel executing the change:** web session, app, or helpdesk UI.
- **Pre-change notification channel:** previously verified address/number/device.
- **Incident response support channel:** where users can safely reach out when suspecting account compromise.

If all three rely on the exact same attacker-controlled cloud account, **effective independence is very low** even if the system counts three "channels."

## 6. Choosing Alert Channels: Prioritize Pre-Change Trusted State

When a factor-change request begins, the system should have a **record of contact channels valid prior to the change** and use that record to determine where to send alerts.

| Channel | Advantages | Limitations to Evaluate |
| --- | --- | --- |
| Previously verified email | Broad reach, easy history tracking | Mailbox can be compromised, filtered, or synced elsewhere |
| Previously bound security device/app | Can tie to specific device credentials | Device may be lost, broken, compromised, or wiped |
| SMS to previously verified number | Reaches users without dedicated apps | SIM swap, porting, telecom quality; does not guarantee subscriber |
| Security alert portal on another trusted session | Lets users review alert history | If all sessions are compromised, independence is lost |
| Direct notification via controlled internal mechanism | Fits high-risk admin accounts | Costly, procedural, and not always available |

**An email notification can serve as an independent alert channel** for an MFA binding action, yet that **does not turn email into a NIST SP 800-63B-4-compliant out-of-band authenticator**. *Event alerting* and *proving an authentication factor* are two different functions.

### The "Pre-Registered" Principle

If a user changes email from `old@example.test` to `new@example.test`:

- Send notice of the change to **the previously verified old address**, if still permitted and appropriate.
- An additional verification/onboarding message may go to the new address.
- Never treat the new email receiving a message as proof that the original account owner approved the change.
- If the old email no longer works, transition to a **pre-defined recovery/risk-evaluation workflow**, never silently dropping the alert.

Previously verified channels **are not infinitely trustworthy**. When compromise signs exist, use additional independent verification matching risk.

## 7. Notification Timing: Before, During, and After Changes

Depending on risk, an operation may trigger notifications at multiple points:

| Timing | Message | Value | What to Avoid |
| --- | --- | --- | --- |
| **Before sensitive change** | "Request to add/reset authenticator initiated" | Early detection; may allow cancellation per policy | Treating non-response as consent |
| **When state changes** | "An authenticator was added/removed at..." | Confirms what **actually happened** | Announcing "success" before real state commits |
| **Post-change** | "Review recent activity and how to report" | Increases chance offline users spot it later | Sending excessive duplicates causing alert fatigue |

For certain high-privilege actions, an organization may enforce a **waiting period / extra review before the new factor can perform sensitive tasks**, if policy and availability allow. This is an **additional control**, not a replacement for step-up at enrollment.

### Consistency Between State and Events

The system should send **"successfully added"** alerts **only once the change is genuinely persisted**. If the action is denied or cancelled, notifications must use a different status, such as "a request occurred but did not complete."

In distributed systems, design so change events and notification events **are not lost or reordered**. Techniques such as durable queues, event replay, processing markers, and state reconciliation help achieve this; there is no need to force learners into one specific technology.

## 8. Notification Content: Actionable Without Leaking Secrets

A helpful alert should answer:

- **What happened?** Passkey added, recovery number changed, MFA reset, or factor revoked.
- **Which account was affected?** Service name and masked account identifier where appropriate.
- **When?** Timestamp with an explicit time zone, avoiding vague phrasing like "just now."
- **How many / which method?** Safe display name of device or method type without publishing sensitive hardware identifiers.
- **What if the user did not do it?** A clear incident reporting path, verifiable directly from the official app.
- **Is action needed if legitimate?** Usually only review—no need to enter an OTP to "acknowledge the alert."

**Never include in notifications:**

- TOTP seeds, `otpauth://` URIs, enrollment QR images.
- OTPs, PINs, recovery codes, private keys, session tokens.
- Links containing tokens capable of signing in or disabling MFA.
- Unnecessary personal data, device IDs, or full IP addresses.

### Clear Notification Example

> **Security Alert: Authentication Method Added**
>
> A new passkey was added to account **a•••@example.test** on Example Portal at **09:42 on 2030-04-15 (UTC+7)**.
>
> If you performed this action, no further steps are needed. If **this was not you**, open the official Example Portal app or website at the address you know, go to **Security -> Account Activity**, select **Report Unauthorized Change**, or contact support via the number listed on the official page.
>
> We **never ask** you to send your password, OTP, recovery codes, or PIN to verify an alert.

*Names and timestamps above are illustrative examples only.* Notifications must not force users to click an unfamiliar link just to view account status.

## 9. Anti-Spoofing and Link Phishing Defenses

Attackers can send **fake MFA alerts** to lure users to phishing sites: "Unfamiliar device detected, click immediately to lock account." Real alerts must avoid fostering dangerous habits.

### UX and Content Principles

- Never ask users to enter **passwords/OTPs/PINs** into forms opened from unusual emails or messages.
- Prioritize instructing users to **open the app themselves or type the known service address** to view activity.
- If including links, use official managed domains without secret credentials; never use hard-to-verify URL shorteners.
- Provide a **"Security Notification History"** section inside the account to cross-check received alerts, while avoiding complete reliance on a suspected-hijacked session.
- For corporate email, authenticate sending domains and configure anti-spoofing appropriately; **SPF/DKIM/DMARC reduce only certain email risks**, never guaranteeing every brand-displaying email is genuine.
- Communicate upfront **what support will never ask for**: passwords, seeds, recovery codes, or live OTPs.

**Never put a "Confirm this was me" button in an email and treat one click as sufficient proof to keep an authenticator.** If policy requires approval, perform an **authentication ceremony suited** to the account and risk; an alert alone is insufficient.

## 10. When the Old Channel Is Lost or Unable to Receive Alerts

Old channels do not always remain available: users may lose phones, have phone numbers reassigned, lose email access, or lack any previously verified contact channel.

**The right decision depends on risk**, not "just send to the new channel and done."

| Scenario | Approach |
| --- | --- |
| Lost phone yet old email remains trusted | Alert via email and use a dedicated recovery flow to bind new device |
| Old email inaccessible, backup security key remains | Authenticate with backup key and use another pre-registered old channel if available |
| Changed email simultaneously with device loss | Recovery flow with heightened verification, logging, and alerts to all remaining valid old channels |
| No old channel exists | Use approved support/identity verification mechanisms; consider restricting high-risk changes |
| Old channel suspected compromised | Do not trust that channel alone to confirm valid changes; consider independent channels and response |
| New account enrolling first factor | Verify initial identity/channel per policy; notify via available trusted channels |

**You cannot demand an "absolutely independent" old channel in every case.** What matters is clearly recognizing trust levels, having recovery plans when old channels vanish, and **never claiming full notification** when all delivery attempts fail.

## 11. Simultaneous Changes to Email, Phone, and Passkey

This is a critical case in the threat model.

**Scenario:** an attacker hijacks a session. They change the recovery email to their own address, bind a new passkey, and then delete the old key.

If the system reads **current contact channels** each time to send alerts, the passkey alert may go only to **the attacker's address**.

### Risk-Reducing Design

1. Prior to sensitive changes, snapshot/identify alert channels **verified before the chain of changes**, subject to appropriate retention policy.
2. Never let a low-assurance session **change a recovery channel and immediately use that new channel to approve adding another authenticator**.
3. Require **reauthentication/step-up** before modifying trust anchors.
4. Consider throttling consecutive changes, running risk checks, or temporarily holding sensitive privileges during a protection window when appropriate.
5. Send alerts to **the old channel** while logging the channel-change event—never send solely to the new channel.
6. If the user reports unauthorized activity, prioritize blocking further changes and starting response, never handing full control to the suspected-hijacked session.

**This is why someone who just changed contact channels must never immediately hold total control over where alerts go.**

## 12. When the User Selects "Not Me"

An alert is useful only if the recipient has a way to report and the organization **genuinely acts on it**.

### Minimum Response Flow

```mermaid
flowchart TD
    A["User receives alert"] --> B{"Did they perform it?"}
    B -->|"Yes"| C["Verify activity; no need to send secrets"]
    B -->|"No"| D["Report via official channel"]
    D --> E["Create suspected account takeover incident"]
    E --> F["Verify reporter via trusted channel"]
    F --> G["Evaluate access limits / session revocation"]
    G --> H["Audit authenticators and recovery"]
    H --> I["Revoke unauthorized factors + recover safely"]
    I --> J["Notify outcome, audit, post-check"]
```

During this process, the organization should:

- Evaluate **temporarily locking sensitive actions**, requiring reauthentication, and revoking at-risk sessions/tokens.
- Inspect recently changed **new authenticators, recovery channels, trusted devices, and admin rights**.
- Never trust the suspected-hijacked session as sole verification when the user requests recovery.
- Revoke suspected unauthorized credentials **after determining scope and valid protection options**, avoiding needless lockout.
- Log events, handler, timestamp, and outcome without storing login secrets.
- Alert the account owner via remaining trusted channels about the resolution outcome.

**A single click on "Not me" should not automatically wipe all authenticators without checks**, as attackers could abuse the reporting link itself for denial of service. It is a **high-priority incident signal** triggering appropriate protective checks.

## 13. Delivery Failures: Never Silently Treat Them as Success

Common failures:

- Email bounced, blocked, or filtered to spam.
- Phone number no longer belongs to user, or device is offline.
- Push token invalid after device swap.
- Notification service/queue interrupted.
- Outbound system hit rate limits.
- Notification generated in UI yet never actually sent.

An implementation needs **explicit delivery states**:

| State | True Meaning |
| --- | --- |
| `EVENT_RECORDED` | System recorded a change requiring an alert |
| `QUEUED` | Notification entered the delivery pipeline |
| `SENT` | Sender handed message to provider/channel |
| `DELIVERY_FAILED` | Known delivery error occurred |
| `DELIVERED` if provider supports | Delivery signal exists; **does not prove account owner read it** |
| `ACKNOWLEDGED` if verification flow exists | User responded via designed mechanism; **not automatically equivalent to MFA** |

These state names are **conceptual examples**, not a mandatory protocol.

### When Delivery Fails

- Retry per policy with **backoff** and protection against infinite duplicate sends.
- Try **pre-registered** backup channels when appropriate.
- Alert operations for high-risk accounts/groups if critical notifications fail to deliver.
- Maintain backlog handling and reconciliation between change events and notification events.
- Record failures; never mark the user as alerted when delivery failed.

Not every failed notification requires **immediately rolling back the change**: a legitimate user might simply have lost their old channel and need recovery. Decide based on **risk level and change policy**, never arbitrarily.

## 14. Preventing Duplicates, Dropped Events, and Alert Fatigue

An MFA change transaction may be retried or updated across multiple systems. Manage the relationship between **source events** and **notifications**.

Helpful controls:

- Each event has a **unique ID**, account ID, change type, timestamp, and outcome.
- Retries must not spawn infinite identical alerts; use **idempotency** for event emission where appropriate.
- Do not merge away **distinct dangerous events** just to reduce alert counts. For example, "email changed" and "passkey added" need independent tracking.
- Cap notification floods during spam bursts without **dropping genuine security alerts**.
- Reconcile events when queues fail, apps crash, or events arrive out of order.
- For privileged accounts, route alerts to appropriate monitoring channels and ensure an owner responds.

**Timeliness must be measured**, yet no single time threshold fits every system. Organizations should set SLA targets aligned with risk and each channel's delivery capacity.

## 15. Auditing: Record Facts, Not Secrets

A factor-change event typically needs at minimum:

| Information Group | Non-Sensitive Example |
| --- | --- |
| **Who was affected?** | Account ID / subject ID |
| **Who or which flow acted?** | User session, helpdesk agent, admin action |
| **What changed?** | `PASSKEY_ADDED`, `TOTP_REMOVED`, `RECOVERY_EMAIL_CHANGED` |
| **When?** | Timestamp with standard time zone |
| **Which factor?** | Internal credential ID / safe label, never private key |
| **Controls applied?** | Step-up required/met, approval decision |
| **Outcome?** | Success, failure, blocked |
| **Notification?** | Pre-selected channel, delivery status, linked event ID |
| **User response?** | Reported, under investigation, resolved |
| **Revocation?** | Decision ID and revocation timestamp when needed |

**Never log:** OTP codes, TOTP seeds, PINs, recovery codes, private keys, session tokens, or QR contents. Logs may hold emails/phone numbers that constitute personal data; **restrict access, retention, and mask details** per policy.

Additionally:

- Protect logs against unauthorized tampering/deletion.
- Separate **log-viewing** permissions from **MFA-reset** permissions when appropriate.
- Ensure helpdesk actions also generate audit events.
- Correlate change events with notifications and incident tickets.

**A log entry `email_sent = true` alone does not prove the account owner knows about the event.** Keep assertions accurate for each delivery state.

## 16. Privacy and Accessibility Risks

Independent notifications **must not become security or privacy leaks**:

- Lock-screen previews can be read by bystanders.
- Email or SMS may sit on shared family devices.
- Alerts exposing IP addresses/locations can be inaccurate and create privacy risks.
- Users may lack smartphones, lose SMS reception while roaming, or be unable to view alerts immediately.
- Users may struggle to distinguish color-only alerts or rely on difficult response steps.

**Good practice:** clear, accessible language, minimal content, alternative reporting paths, and never forcing access to the single channel the user just lost. For privileged accounts, deeper investigation details belong inside authenticated admin consoles rather than crammed into external emails.

## 17. Tiering by Risk Level and Account Type

| Event Group | Suggested Alert Priority / Cadence | Additional Controls |
| --- | --- | --- |
| Enrolling first authenticator | Alert after valid enrollment | Initial identity and contact channel checks |
| Adding new factor on general account | Prompt alert via old channel | Step-up, security history |
| Adding new factor on admin account | High-priority alert, independent channel, monitoring | Session/privilege limits and approval per policy |
| Changing recovery email/number | Alert to **pre-change** channel | Re-verification and throttling sequential changes |
| Disabling all MFA / deleting final factor | Very high-priority alert; may disallow | Step-up, no assurance-downgrade policy |
| MFA reset via helpdesk | Alert and log with actor | Verification workflow, separation of duties, approval |
| Factor revoked due to user loss report | Status and outcome alert | Evaluate sessions/tokens, replacement method |

This is a **tiering model**, not universal deadlines or legal mandates. Very high-risk events should be considered for **pre-execution prevention**, not merely increasing post-event alerts.

## 18. Real-World Scenario: Changing Email Then Adding an Unfamiliar Passkey

**Assumption:** a service sends security alerts to the email currently in the profile. An attacker steals a valid session, switches email from address A to their address B, and adds a new passkey.

### Weak Design

1. Updated email immediately switches to B.
2. "Email changed" alert goes to B.
3. "Passkey added" alert also goes to B.
4. Account owner at address A receives nothing.

**Outcome:** logs show "email sent," yet **no useful warning reaches the real account owner**.

### Improved Design

1. Prior to action, the service requires appropriate **reauthentication/step-up**.
2. When email changes, the service records **pre-change verified channel A** in alerting records with proper access/retention controls.
3. The email-change event goes to A; email B is used only for verifying the new channel.
4. If a passkey-addition request immediately follows, the service evaluates **the chain of sensitive changes** and does not rely solely on B for alerts.
5. The user receiving notice at A can access the app via the official path and choose **"Not me."**
6. Service/support verifies, revokes unauthorized credentials, audits sessions, and restores trusted channels per workflow.

**Limitation:** if A was also compromised by the attacker, alerts still might not reach the real user. Thus additional detection mechanisms and policies blocking high-risk changes are necessary.

## 19. Essential Test Cases

Test only on **authorized accounts and environments**. Never alter MFA on someone else's account.

| Test Case | Expected Result |
| --- | --- |
| Valid passkey added | Correct event alert sent to channel trusted prior to change |
| Email changed A -> B | Change alert sent to A, not solely B |
| Email changed then immediately adds TOTP/passkey | New channel B does not become sole alert channel |
| Deleting final factor or downgrading MFA against policy | Blocked; appropriate log/alert recorded |
| Helpdesk resets MFA | Actor audited; account owner notified via independent channel |
| Hijacked session adds factor | Blocked by step-up or triggers detection and response event |
| Old email channel bounces | Error logged, fallback applied, never marked "read" |
| Push token expired | Error status recorded with appropriate fallback |
| Notification provider disconnected | Event not lost; retry/reconciliation occurs |
| Duplicate event emitted | Does not spawn infinite alerts or drop key details |
| Two rapid consecutive actions | Both events recorded in proper order/context |
| User reports "Not me" | Triggers incident workflow without asking for password/OTP |
| Stranger abuses report button | Does not auto-delete all MFA without checks |
| Unfamiliar passkey revoked | Credential rejected; sessions handled per policy |
| Spoofed alert email | User has a way to verify via official app/address |
| New account lacking old channel | Initial enrollment/identity workflow sufficiently secure |
| Admin account experiences MFA change | Alert routed to monitoring team with assigned owner |

**Pass criteria go beyond "notification created."** Verify **right recipient, right timing, right event type, no leaked secrets in content, and working incident response**.

## 20. Operational Metrics and Ownership

Metrics to track:

- Percentage of authenticator changes producing a notification event.
- Rate of alerts delivered successfully vs. known delivery failures, **distinguishing sent from read**.
- Latency from change to alert emission.
- Rate of events involving **a recently changed recovery channel** alerted via the prior channel.
- Count of "Not me" reports and resolution time.
- Attacks detected from alerts, with investigation outcomes.
- Rate of events lacking any remaining trusted contact channel.
- Percentage of helpdesk MFA resets with complete audit/approval.
- Incidents of spam or excessive duplicate alerts.

**Clear operational ownership:** identity team owns bind/revoke logic; messaging team ensures event delivery; incident response handles unauthorized reports; system owners decide impact and temporary controls; security team audits risk policy.

Never use metrics like "100% emails sent" to claim accounts are completely safe.

## 21. Self-Assessment Exercises

### Exercise A — Alerting the New Channel

A user changes recovery email from A to B. The service sends "Email changed" only to B.

**Question:** Where is the weakness?

**Answer:** The service lets the **newly changed** detail decide where alerts go for that very change. Pre-change verified channel A should serve as the primary alert path; B may receive a separate verification request.

### Exercise B — User Does Not Read Alert

The service sends an email, receives no reply within 24 hours, and concludes "the user approved the new passkey."

**Question:** Is this conclusion valid?

**Answer:** **No.** Non-response is not proof of consent, and sending an email does not prove it was read. If policy demands approval, **appropriate authentication proof** is required prior to permitting changes or sensitive actions.

### Exercise C — Both Email and Session Compromised

An attacker entered the user's email and browser. The service sends an alert email when a new passkey is added.

**Question:** Is the alert guaranteed to reach the real account owner?

**Answer:** No. **Effective independence degraded** because both channels are controlled. Alternative detection methods, step-up, change restrictions, and incident response workflows are needed.

### Exercise D — One-Click "Not Me"

The service lets anyone clicking a link in the alert email instantly wipe all passkeys from the account.

**Question:** What is the problem?

**Answer:** It can be abused for denial of service or assurance downgrade. Report buttons should trigger **safe incident handling** with verification and risk-limiting controls per policy, not unconditional MFA deletion.

### Exercise E — Notification After Helpdesk Reset

Support staff reset MFA; the system only saves a ticket and sends no alert to the account owner.

**Question:** Which defense layer is missing?

**Answer:** Missing **independent alerts and detection of unauthorized resets**. Notify remaining trusted channels, audit actor and approver, and provide a dispute workflow for the account owner.

### Exercise F — New Account Without Old Channels

Someone registers an account for the first time with no previously verified email/phone.

**Question:** Can the "send to old channel" rule apply verbatim?

**Answer:** No. This is an **initial identity proofing and enrollment** problem. Establish trusted channels per policy rather than assuming an independent channel already exists.

## 22. Design Completion Checklist

- [ ] Maintain a list of MFA lifecycle events **mandating alerts**.
- [ ] Distinguish **notifications** from **out-of-band authentication**, **step-up**, and **change approval**.
- [ ] Mechanism exists to identify **channels verified prior to the change**.
- [ ] New channels do not immediately replace old alert channels during sensitive change sequences.
- [ ] Evaluated risks of old channels being lost, expired, or compromised.
- [ ] Require reauthentication/step-up for adding/removing/replacing factors per policy.
- [ ] Notifications reflect **true status**: requested, completed, or failed.
- [ ] Content includes **event type, account, timestamp, reporting guide**.
- [ ] Notifications omit OTPs, seeds, QRs, PINs, recovery codes, or tokens.
- [ ] Never force clicking hard-to-verify links; provide an independent official access path.
- [ ] Domain/sender anti-spoofing and phishing recognition guidance exist.
- [ ] **"Not me"** reporting workflow and assigned response team exist.
- [ ] Reporting workflow does not auto-wipe all factors without checks.
- [ ] Delivery failure handling, retries, backup channels, and event reconciliation exist.
- [ ] Never confuse **SENT/DELIVERED** with **user read/approved**.
- [ ] Event IDs, correlation, actor auditing, and revocation evidence exist.
- [ ] Policies cover consecutive email/phone/device changes and privileged accounts.
- [ ] Session/token inspection occurs after unauthorized changes are detected.
- [ ] Alert content protects privacy and supports users without smartphones.
- [ ] Tested legitimate, unauthorized, broken-channel, spoofed-alert, and revocation cases.

## Key Takeaways

- **Independent notifications are a detection and response layer** for MFA lifecycle changes; they do not prove authentication factors or approvals by themselves.
- **A newly created or changed channel must never be the sole recipient of alerts about that change itself.**
- **Pre-change verified channels** are an essential starting point, yet risks of old-channel loss or compromise must still be addressed.
- **Adding authenticators, changing recovery channels, and helpdesk resets** are sensitive events requiring detection.
- **Alerts must carry clear context and actionable steps**, without OTPs, seeds, or phishing-prone links.
- **"Not me" must trigger controlled incident response**, not automatic MFA downgrades.
- **Sent does not mean read; read does not mean approved.**
- Secure designs combine **pre-change prevention, independent alerts, session protection, recovery, and auditing**.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle management, binding, replacement, revocation, notifications, and protecting account recovery.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): adding/changing factors, event alerting, recovery, phishing, and account management.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, sensitive changes, logging, and risk detection.
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): protecting recovery workflows, single-use tokens, and change notifications.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, revocation, lifetimes, and post-login boundaries.
- [CISA – Implementing Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): protecting identities and reducing phishing risks when deploying MFA.

**Scope of use:** Examples and alert templates in this lesson are for educational purposes. Real implementations must cross-check standards, organizational policies, data classification, privacy rules, and authorized incident response procedures; notifications never replace authentication evidence and other technical controls.
