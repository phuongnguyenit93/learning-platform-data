# SIM Swap, Number Porting, and Communication Channel Hijacking

## 1. Why Is a Phone Number a Critical Weak Point in MFA?

A person can set a strong password, turn on multi-factor authentication (MFA), guard their phone carefully, and still face compromise if **the phone number used to receive verification codes is transferred to another SIM/eSIM**. In that scenario, the attacker does not necessarily need to hold the victim's phone: they seek to make telecom infrastructure route calls and SMS messages for that number to a different device.

Typical scenario: a person suddenly loses cellular signal even in an area with reliable coverage; shortly afterward, a service sends notifications requesting a password reset or phone-number change. This is an **urgent warning sign**, not definitive proof of a SIM swap: carrier outages, SIM failure, or device faults can cause similar symptoms.

This lesson belongs to the **Threat Modeling** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aiming to **understand the nature of multi-factor authentication and its related factors**. This is **general system security** material, independent of any programming language or vendor.

> **Core takeaway:** A phone number is a **communication channel whose controlling party can change**. An OTP sent via SMS or voice call only proves who can receive messages over that channel at that moment; **it does not by itself prove the original verified identity**. Protecting MFA requires considering the phone-number lifecycle, porting workflows, account recovery, login sessions, and support staff privileges.

## 2. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **SIM swap**, **port-out / number porting**, **eSIM reissue**, **call forwarding**, **device theft**, and **recycled number reassignment**.
2. Explain why hijacking SMS/voice reception can weaken MFA or account recovery workflows.
3. Identify assets to protect, actors, attack surfaces, and **trust boundaries** in phone-based authentication flows.
4. Describe the conceptual risk chain without conflating losing a phone number with automatic compromise of every account.
5. Evaluate controls available to **users, telecom carriers, online services, and identity-managing organizations**.
6. Select MFA methods based on risk and understand the limits of TOTP, push, passkeys, and security keys.
7. Design **phone-number change / authenticator recovery** workflows that do not create a weaker path than normal login.
8. Recognize warning signs, prioritize incident response, and check post-incident blast radius.
9. Use threat tables, control matrices, and scenarios to self-assess an MFA design.
10. Separate evidence-backed conclusions from assumptions when investigating an anomalous event.

## 3. Accurately Distinguishing Forms of Channel Hijacking

Do not call every phone incident a "SIM swap." Attack paths differ in root cause and remediation.

| Phenomenon | What Happens? | Does Victim Still Hold the Phone? | Direct Risk |
|---|---|---|---|
| **Unauthorized SIM swap** | Mobile service binds the subscriber number to another SIM without the owner's authorization | Usually yes | SMS/calls may go to the new SIM |
| **Unauthorized eSIM reissue** | The number's eSIM profile is activated/transferred to another device without authorization | Usually yes | Similar risk to SIM swap, without a physical SIM |
| **Port-out fraud** | The number is transferred to another carrier/provider without the subscriber's consent | Usually yes | The new provider can receive SMS/calls for that number |
| **Abused call forwarding** | Certain calls are forwarded to another number/destination | Possibly yes | Eavesdropping on calls or capturing voice OTPs; does not automatically capture SMS |
| **Carrier account takeover** | Someone else controls the mobile service management account | Yes | Can request SIM swaps, port-outs, or recovery edits depending on policy |
| **Lost/stolen phone** | The physical device is no longer in the owner's hands | No | Access to device, notifications, apps, or open sessions if weakly locked |
| **Number recycling** | An abandoned number is reclaimed and issued to someone else after inactivity | Not necessarily | Accounts still linked to the old number may send OTPs/alerts to the new holder |
| **Email/messaging account compromise** | Another channel is accessed without authorization | Possibly yes | Password resets, reading alerts, or steering recovery flows |

**SIM swap** and **port-out** are two distinct mechanisms for transferring message reception: the first can occur within the same carrier, whereas the second moves the number to a different provider. Both can be **legitimate actions** when requested by the subscriber. Only when performed without authorization or via identity impersonation do they become fraudulent.

### Three Easily Confused "PIN" Concepts

- **SIM PIN:** locks use of the physical SIM on device boot or when inserted into another phone; helpful when a physical SIM is lost.
- **Carrier account PIN/passcode:** protects subscriber-management actions or customer verification per carrier policy.
- **Port-out PIN / transfer lock (when offered by the carrier):** adds a condition or blocks port-out requests.

**A SIM PIN does not by itself stop** someone from abusing support workflows to get a new SIM/eSIM issued. Protecting carrier transactions requires a separate control layer. Feature names and availability vary by country and carrier; users must verify what their actual provider supports.

## 4. Where Does SMS/Voice Stand in Multi-Factor Authentication?

MFA combines factors from distinct categories such as **something you know**, **something you have**, and **biometrics**. When using **password + SMS OTP**, the password is a knowledge factor; receiving a code on the registered channel serves as evidence of device/channel control.

However, this proof has **limits**: the subscriber number is managed by a carrier and can be transferred or recycled. The recipient of a code is not necessarily the legitimate owner of the service account being accessed.

Example: a service sends a code to `09xx xxx xxx`. What the service knows is that **a code was sent to the registered number** and someone entered the right code. From that alone, the service cannot conclude that the current SIM still belongs to the original enrollee, or that a recent number transfer was legitimately verified.

### How Does NIST Classify It?

NIST SP 800-63B-4 classifies using the **Public Switched Telephone Network (PSTN), including SMS/voice, for out-of-band authentication** as a **restricted authenticator**—a method allowed under specific conditions/constraints after risk evaluation; it is **not** a blanket ban on SMS MFA across every service and country. The guidance requires treating **setting/changing a registered phone number** as **binding a new authenticator**, while accounting for anomaly signals like SIM swaps, porting, or device changes.

Risk-based handling: provide non-PSTN alternatives, prefer phishing-resistant methods for sensitive accounts, and avoid using SMS as a default recovery path weaker than primary login.

Source: [NIST SP 800-63B-4 – Authentication Using the PSTN](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 5. Threat Model: Assets, Actors, and Goals

Threat modeling is a structured way to ask: **what needs protecting, who can influence it, across which boundaries, with what impact, where controls sit, and what risk remains**.

### 5.1. Assets to Protect

| Asset | Why It Matters | Consequence of Compromise |
|---|---|---|
| Control of phone number management | Determines who receives calls/SMS | OTP channel hijacking, communication disruption |
| Carrier account | Allows SIM, eSIM, and porting actions | Unauthorized subscriber changes |
| Passwords and MFA factors | Controls online account authentication | Unauthorized login or recovery |
| Primary email | Receives alerts, reset links, personal data | Cascading compromise across many accounts |
| Bank / financial accounts | Access to funds, transfers, sensitive data | Fraud, altering payout recipients |
| Digital identity / SSO | Opens access to multiple applications | Expands incident blast radius |
| Sessions and tokens | Preserves access post-authentication | MFA may not be prompted again |
| Independent logs and alerts | Detection, verification, incident handling | Delayed detection and difficult forensics |

### 5.2. Actors

- **Legitimate subscriber:** needs to switch phones, replace a SIM, change carriers, or recover after losing a phone.
- **External impersonator:** tries to pass as the subscriber or gain access to service accounts.
- **Abused insider access:** support staff or partner accounts/privileges that may be misused.
- **Attacker controlling a linked account:** e.g., email, carrier account, active session, or leaked identity data.
- **Carriers, IdPs, apps, financial institutions:** **defensive parties** with distinct responsibilities, not a single unified system.

**Do not assume** every incident involves "a bribed carrier employee." Failures can stem from weak verification procedures, self-service account takeover, privilege abuse, or operational mistakes. The model must distinguish **hypotheses** from **investigative evidence**.

## 6. Data Flows and Trust Boundaries

~~~mermaid
flowchart LR
    U["Subscriber"] -->|"Registers number, requests service"| TEL["Telecom carrier<br/>manages subscriber, SIM/eSIM, porting"]
    TEL -->|"Routes SMS/voice"| P["Device currently holding number"]
    U -->|"Opens account"| SVC["Online service<br/>banking, email, IdP..."]
    SVC -->|"Sends OTP/alerts over PSTN"| TEL
    P -->|"Recipient enters code"| SVC
    SVC -->|"Issues session/token when satisfied"| ACC["Account and resources"]
    A["Impersonator / compromised account"] -.->|"Attempts to subvert number control"| TEL
    A -.->|"Attempts to abuse reset and sessions"| SVC
~~~

This is a **conceptual diagram**, not a detailed depiction of carrier protocols or internal procedures.

Handoff points to watch:

1. **Subscriber → carrier:** the carrier must verify who is authorized to swap SIMs or port numbers.
2. **Carrier → receiving device:** the network routes to the currently provisioned SIM/eSIM/target; this is not definitive proof of the physical holder's identity.
3. **Service → carrier:** the service uses the phone number as a delivery channel but usually has no direct control over SIM issuance or porting.
4. **Service → OTP submitter:** a valid OTP signals control of the **receiving channel at that moment**, insufficient to replace full identity verification.
5. **Service → sessions/tokens:** issued sessions can outlive number revocation or return to the original owner.
6. **Customer support → recovery workflow:** if resetting an authenticator relies solely on receiving SMS, someone holding the number can attempt to exploit this loop.

The gravest danger occurs when one system **trusts another system's output beyond what that output actually proves**.

## 7. Conceptual Risk Event Chain

~~~mermaid
flowchart TD
    A["Subscriber/account info leaked<br/>or weak number-management process"] --> B["Unauthorized request to transfer number"]
    B --> C{"Can carrier block it?"}
    C -- Yes --> D["Deny, notify, and log"]
    C -- No --> E["SMS/voice may route to another channel"]
    E --> F{"Does service rely on SMS/voice?"}
    F -- No --> G["Standalone SIM swap path is constrained"]
    F -- Yes --> H["Risk of OTP or recovery abuse"]
    H --> I{"Independent authentication<br/>and risk checks required?"}
    I -- Yes --> J["Account takeover risk reduced"]
    I -- No --> K["Account/session compromise may occur"]
    K --> L["Data, financial, privilege,<br/>and linked identity risks"]
~~~

**Do not infer "successful SIM swap = every account compromised."** To move from SMS reception to a specific account, an attacker typically needs extra conditions: knowing the password, qualifying for recovery, hijacking a linked session, or a service allowing resets overly reliant on the phone number. Impact depends on each service's design.

### Mechanisms That Amplify Blast Radius

- One phone number receives OTPs for **many accounts**.
- Primary email allows resetting passwords on other services.
- An SSO/IdP account grants access across many applications.
- Services still allow **changing MFA methods or passwords** via SMS.
- The user has **only one recovery channel**, which is the compromised number.
- Already-issued sessions/tokens **do not automatically expire** when a phone-channel incident occurs.

Thus, severity stems not only from the transferred number, but also from **dependencies between the phone number and the wider account ecosystem**.

## 8. Threat Classification Using STRIDE

STRIDE is a checklist of security questions. Not every category occurs in every incident, but the framework prevents blind spots:

| STRIDE Category | Scenario for SIM/Port-Out | Impact | Control Direction |
|---|---|---|---|
| **Spoofing** | Unauthorized person mistaken for the subscriber | Fraudulent porting / SIM reissue | Independent customer verification, staff identity and privilege controls |
| **Tampering** | Subscriber record or contact method altered without permission | Diverting code/alert reception channel | Transaction approvals, protecting sensitive edits, auditing |
| **Repudiation** | No proof of who approved a SIM swap | Hard to investigate and resolve disputes | Relatively immutable logs, transaction IDs, actor attribution |
| **Information Disclosure** | SMS OTPs, account data, call/message history exposed | Account takeover or privacy loss | Reduce SMS reliance, classify/minimize data |
| **Denial of Service** | Legitimate owner's SIM loses service after unauthorized transfer | Cannot call, receive codes, or contact support | Port locks, anomaly detection, independent recovery paths |
| **Elevation of Privilege** | Number control used to reset privileged accounts | Unauthorized high-privilege access | Phishing-resistant MFA, step-up, protecting authenticator changes/recovery |

### Diagnostic Rule

Never write merely "high risk." For each case, answer:

- **Manipulable input:** which info, session, or request?
- **Current controls:** how do the carrier and application verify?
- **Preconditions:** must the attacker know a password, hold a session, or use SMS fallback?
- **Impact:** communication disruption only, or potential financial/data loss?
- **Detection signals:** which party can observe them and how reliable are they?
- **Remediation owner:** carrier, IdP, application, bank, or user?
- **Residual risk:** which secondary paths remain uncontrolled?

## 9. Worked Example 1 — Phone Number Transferred, Email Account at Risk

**Hypothetical context:** User A logs into email with password + SMS code, and that email is the recovery channel for many accounts. One afternoon, A's SIM suddenly loses service; soon after, an unfamiliar-login alert email arrives on a device still connected to Wi-Fi.

**Avoid premature conclusions:** signal loss could be a network outage, and the email alert could reflect a failed login attempt. We must confirm whether a SIM change/port-out actually occurred and whether the email service issued a new session.

### Analysis

| Layer | Questions |
|---|---|
| Subscription | Was a SIM/eSIM reissue or port-out requested that A did not initiate? |
| Authentication | Does email use SMS for login, reset, or both? |
| Password | Is there evidence the password was leaked or reset? |
| Account | Are there new factors, new devices, new sessions/tokens, or edited recovery info? |
| Propagation | Can this email reset passwords on other critical accounts? |
| Response | Can an authentication method **independent of the suspected number** lock down the account? |

**Lesson:** a phone number is one link in the chain. When a central email account depends on that number, risk spreads through **password-reset workflows of other systems**.

## 10. Worked Example 2 — Bank with SMS OTP and Sensitive Transactions

**Hypothetical context:** User B has SMS OTP enabled for banking. A high-value transfer is requested around the time the carrier records a SIM change. The bank cannot assume every transaction at that moment is fraud, yet must evaluate risk.

### Layered Defenses

1. Check account state and previously enrolled authentication methods.
2. When recent SIM-change/porting signals exist, **do not rely solely on SMS OTP** to approve beneficiary changes or high-risk transfers.
3. Require another factor independent of the phone number per policy (e.g., cryptographic authentication bound to a trusted device).
4. Separate **login requirements** from **transaction approval**: sensitive transactions may require fresh reauthentication or contextual confirmation.
5. Alert via a verified channel **other than** the suspected SMS number.
6. Support temporary holds or manual review when risk exceeds approved thresholds, with a resolution path for legitimate transactions.

Not every bank has near-real-time SIM-change data; if using a provider for such signals, evaluate **accuracy, latency, privacy, and false-positive potential**.

## 11. Worked Example 3 — Legitimate User Porting Carriers

**Context:** User C legitimately requests number porting while switching from a physical SIM to an eSIM. Anti-fraud systems may observe signals resembling an incident.

### Separating Signal from Conclusion

- **Signal:** the number recently changed SIM, eSIM, or carrier.
- **Not a conclusion:** the subscriber was hijacked or the account was attacked.
- **Verification steps:** carrier notifications, user request records, account history, independent authentication proof, and post-change activity.

Good design must **stop fraud while supporting legitimate transactions**. For example, apply enhanced verification on number changes rather than locking every account indefinitely whenever a customer switches carriers. Always offer support channels and dispute handling.

## 12. Defenses for Individuals and Subscribers

### 12.1. Reducing the Chance of Unauthorized Number Transfer

- Set a **unique, strong password** for the carrier account; never reuse it on email or financial accounts.
- Enable MFA on the carrier's online portal if offered.
- Configure a **subscriber account PIN/passcode** or enhanced verification for SIM swaps/port-outs if supported by the carrier.
- Enable **port lock / SIM change lock** where offered; verify the legitimate unlock procedure.
- Never share verification codes, carrier account PINs, identity documents, or sensitive verification info with unsolicited callers claiming to be support.
- Minimize public exposure of personal details that could be used to impersonate support requests.
- Watch for alerts about SIM changes, contact updates, porting, or carrier account logins.

**Important:** Not every carrier offers these exact features. A **device-level SIM PIN** and a **carrier-side port/transfer PIN/lock** are not interchangeable.

### 12.2. Reducing Reliance on SMS MFA

- Prefer **FIDO2/WebAuthn security keys** or **passkeys with appropriate user verification** for email, IdP, and critical accounts.
- Where phishing-resistant methods are unavailable, a **TOTP authenticator app** generally avoids direct dependence on a phone number receiving SMS; still defend against phishing and secure app recovery.
- Enroll **independent backup methods** before an incident happens, per service policy.
- Store recovery codes privately and securely, avoiding keeping them solely on the same easily lost phone.
- Review and **disable SMS fallback** when a service allows doing so without risking total lockout.
- Prioritize securing primary email, as email often serves as the recovery channel for many other accounts.

**TOTP is not automatically foolproof:** TOTP codes can still be phished on fake login sites and replayed in real time. TOTP secret sync/backup and account-reset workflows also create separate trust boundaries. Passkeys/security keys likewise require protecting sessions, devices, and recovery.

### 12.3. Recognizing Warning Signs

| Sign | What It Could Be | Defensive Action |
|---|---|---|
| Sudden unexplained loss of signal | Infrastructure outage, faulty SIM, SIM swap/port-out | Verify directly with the carrier via an official channel |
| Unrequested SIM/eSIM/carrier-change alert | Unauthorized transaction or mistake | Contact the carrier and request immediate subscriber protection |
| Verification SMS/calls stop arriving, mobile data drops | Lost reception channel, network outage | Check accounts and number; do not enter codes via unfamiliar links |
| Unexpected password-reset or MFA-change alert | Someone attempting account access | Visit the service via a known address and inspect history |
| Unfamiliar sessions/devices in email or financial accounts | Possible unauthorized access | Revoke sessions, rotate credentials from a trusted device |
| Unfamiliar financial transaction alert | Fraud risk | Contact the bank immediately via official channels, apply appropriate holds/locks |

These signs **do not prove a SIM swap individually**. When they appear together, treat them as high priority because incidents can escalate rapidly.

## 13. Defenses for Telecom Carriers and Support Centers

This section outlines **general governance principles**, not technical implementation steps for any specific carrier.

### Controls Before SIM-Swap / Port-Out Transactions

1. **Treat SIM/eSIM replacement and number porting as high-risk transactions**, not routine service requests.
2. Verify customers appropriately; **never rely solely on an OTP sent to the number being transferred** or questions easily answered from public data.
3. Provide **account lock / port lock / SIM change lock** mechanisms per carrier capability, with protected legitimate unlock workflows.
4. Apply least privilege for support employees and contractors; audit exception-handling paths.
5. Log **who requested, who approved, via which channel, when, and with what outcome**, while minimizing sensitive data in logs.
6. Notify change requests via **pre-verified contact channels** and mechanisms not solely reliant on the changing number.
7. Offer rapid fraud reporting, investigation, temporary freezes, and legitimate number restoration.

### Recovery Workflows Must Not Be Weaker Than Change Workflows

If a carrier requires multiple steps for initial SIM reissue yet support staff can bypass checks through an unmonitored "emergency" channel, primary controls are nullified. Govern exceptions, avoid broad privileges, train against social engineering, and run periodic audits.

**Regulatory note:** Specific legal requirements vary by jurisdiction. For instance, in the United States the FCC has rules protecting consumers from SIM-swap and port-out fraud, covering customer authentication, notifications, and account-lock options within scope. Do not assume FCC regulations apply automatically to every country or carrier. See [FCC – Protecting Consumers from SIM-Swap and Port-Out Fraud](https://www.federalregister.gov/documents/2023/12/08/2023-26338/protecting-consumers-from-sim-swap-and-port-out-fraud).

## 14. Defenses for Services Using Phone Numbers for Authentication

This side usually **does not control subscriber numbers**, yet decides what those numbers authorize.

| Control | Purpose | Mistakes to Avoid |
|---|---|---|
| Offer **non-PSTN** MFA methods | Reduce SIM-swap/port-out exposure | Enabling passkeys while leaving weak SMS reset intact |
| Treat number changes as **binding a new authenticator** | Protect authenticator lifecycle | Allowing number change via a code sent only to the new number |
| Step-up via an independently enrolled factor | Stop number hijacking from becoming account takeover | Treating a newly received SMS OTP as an independent factor |
| Separate login from sensitive transactions | Limit impact on funds/high privileges | Assuming login-time MFA suffices forever for every action |
| Monitor SIM-change/porting signals where lawfully available | Contextual risk assessment | Treating a single signal as absolute proof of fraud |
| Rate-limit retries and detect anomalies | Curb abuse and OTP brute-forcing | Resetting failure counters whenever a new code is requested |
| Notify via old/independent channels | Help owners spot unauthorized changes | Alerting only the newly changed phone number |
| Manage sessions/tokens | Limit access after account compromise | Resetting passwords while leaving active sessions alive |
| Secure logging and auditing | Enable investigation of events and exceptions | Logging OTPs, recovery codes, or tokens |

### Treating Registered Number Changes as Factor Replacement

Suppose a service lets users change their OTP phone number:

**Weak design:** requiring only a code sent to the **new number**. Receiving a code at the new number proves reception at that number, **not** that the requester is the current account owner.

**Stronger design:** before accepting the change, require a previously bound factor independent of the changing channel, or a controlled identity-recovery workflow if old factors are unavailable. Also write audit logs, notify pre-verified channels, and evaluate high-risk sessions/tokens.

### Never Rely on a Single Signal

**SIM-change age** or porting frequency data can help, yet:

- It may arrive delayed or be unavailable in some carriers/regions.
- Legitimate SIM/eSIM switches create false positives.
- Not every account takeover requires a SIM swap.
- Data usage must have proper privacy and purpose basis.
- Must be combined with login behavior, device reputation, auth evidence, and transaction value.

A blanket rule like "permanently lock any subscriber who recently ported" creates unreasonable operational fallout. Use **risk evaluation and alternative verification**.

## 15. Comparing MFA Methods Against Phone-Number Threats

| Method | Relies on Number Reception? | Directly Impacted by SIM Swap? | Remaining Limits |
|---|---|---|---|
| **SMS OTP** | Yes | **Yes** | Phishing, network routing, SIM swap/port-out, weak resets |
| **Voice call OTP** | Yes | **Yes** | Call interception/forwarding, network, and recovery |
| **TOTP authenticator app** | Not required | **Not directly** | OTP phishing, weak backups/sync, and weak resets |
| **App-based push** | Usually tied to app/device, not necessarily phone number | Not directly in standard design | MFA fatigue, spoofed approvals, recovery, device compromise |
| **Properly configured Passkey/WebAuthn** | Does not rely on PSTN for primary auth | Not directly | Device management, key sync, recovery, and sessions |
| **FIDO2 security key** | No | Not directly | Lost key, backup factors, account recovery security |
| **Recovery codes** | No number needed once issued and stored properly | Not directly | Exposure/loss, must be single-use with revocation workflow |

This table evaluates **the SIM-swap attack path**, not an absolute security ranking. A service might require FIDO2 keys for login while allowing **account recovery solely via SMS**; SMS then remains the weak link to fix. Likewise, TOTP or push can be compromised through other vectors.

### Which Method Should Be Prioritized When?

- **Primary email, SSO, finance, admin accounts:** prioritize **phishing-resistant** authentication with comparably protected backups.
- **Services lacking FIDO2/passkey support:** TOTP generally reduces number reliance compared to SMS, paired with phishing awareness and strong recovery controls.
- **Users with device or accessibility constraints:** provide suitable alternatives rather than forcing one model that locks out legitimate users.
- **Temporary, guest, or non-smartphone accounts:** manage risk with alternative methods and safe support rather than treating SMS as the sole answer.

**SMS MFA is still generally better than passwords alone**, but high-value accounts should not stop there when stronger options exist.

## 16. Response Workflow for Suspected SIM Swap / Port-Out

Response aims to **recover the number, block account takeover, curb unauthorized transactions, preserve evidence, and prevent recurrence**. Do not merely change one service's password and assume the risk has ended.

### 16.1. Priority Steps for Users

1. **Use an official, independent channel** to contact the carrier immediately (known app/website, verified support number, physical store). Report lost number access and request checks for **SIM change, eSIM reissue, and port-out**.
2. Ask the carrier to **block or further restrict subscriber edits**, restore the number through legitimate verification, and record the case ID and timestamps.
3. From a **trusted device and network**, inspect primary email, IdP, bank accounts, and services tied to the number; change passwords if leakage or resets are suspected.
4. **Revoke unfamiliar sessions, refresh tokens, and unknown devices**; check whether rogue MFA or recovery methods were added.
5. For financial accounts, **contact the fraud department immediately via official channels**, apply account/transaction freezes, and inspect transaction history.
6. Replace SMS with an independent MFA method once access is restored, while securing recovery channels and carrier account controls.
7. Preserve evidence: time of signal loss, alerts, account edits, case IDs, and suspicious transactions; never share OTPs or secrets in public tickets.
8. Report to relevant authorities per local regulations when fraud or financial loss is involved.

**Never click links in unexpected SMS/emails to "re-verify your number"** during an incident. Attackers can exploit the confusion to send additional phishing lures.

### 16.2. If the Number Cannot Be Restored Immediately

- Use a backup factor or recovery channel **independent of the suspected number**, if supported by the service.
- Ask services to lock or pause access and high-risk transactions.
- Work with the help desk to verify identity through strong procedures, avoiding easily guessed details.
- Flag critical accounts for heightened monitoring during investigation and post-recovery.

### 16.3. For Organizational Security / IAM Teams

| Phase | Questions / Activities |
|---|---|
| **Triage** | Is there actual evidence the number transferred? Which accounts use this number? |
| **Containment** | Can SMS recovery be paused, sessions/tokens revoked, and step-up forced via an independent factor? |
| **Scope** | Were passwords, factors, recovery numbers, emails, sessions/devices, or privileges altered? |
| **Coordination** | Who are the contacts at the carrier, bank, IdP, and relying apps? |
| **Evidence** | Are timestamps, request IDs, and audit logs preserved without exposing OTPs/secrets? |
| **Recovery** | Verify the legitimate owner before binding new authenticators; restore privileges to approved levels |
| **Lessons learned** | Were there SMS bypasses, weak support checks, alerts missing independent channels, or unrevoked tokens? |

**Distinguish investigative findings:** "lost number," "SIM change requested," "SIM change approved," "OTP used," "account signed in," and "financial transaction completed" are **separate events**. Conclude each step only with matching evidence.

## 17. Designing Signal-Based Detection and Response

You do not need to collect all user data to detect risk. Define **security-meaningful events** with minimal data collection.

### Signals at the Carrier

- New SIM/eSIM reissue or port-out requests.
- Multiple failed verifications or unusual support requests.
- Sensitive transactions executed through exception paths.
- Changes to contact info, account PIN, or subscriber admin permissions.
- Subscriber complaints of sudden service loss.

### Signals at the IdP / Application

- Password resets, new factor enrollments, or recovery-number edits.
- Logins from unfamiliar environments right after a number change, if lawfully shared data is available.
- Bursts of failed OTP attempts or attempts to force fallback paths.
- New sessions/unknown devices; old accounts showing sudden privilege revocation followed by abnormal re-enrollment.
- Edits to payout details, beneficiaries, or high privileges right after account recovery.

### Signals and Responses Must Stay Balanced

| Observation | Mistake to Avoid | Appropriate Response |
|---|---|---|
| Number recently had a SIM change | Immediately conclude an attack | Verify context; raise assurance for sensitive transactions |
| Many SMS codes requested | Sending unlimited additional codes | Rate-limit, prevent abuse, trace request source |
| Signal loss + email reset alerts | Waiting for financial loss before acting | Urgent triage, check carrier and account sessions |
| Locking primary account | Assuming all sessions/tokens died | Inspect RP sessions, tokens, and recovery |
| User legitimately ported number | Blocking all actions long-term | Independent verification and controlled access recovery |

## 18. Risk Assessment: Likelihood, Impact, and Dependencies

A threat model should evaluate risk by **specific target and conditions**, not merely by MFA method name.

| Account | If Number Is Hijacked | Potential Impact | What to Inspect |
|---|---|---|---|
| Low-data forum | SMS OTP may be intercepted | Typically lower, yet data can still leak | Is SMS reset enabled, does account link elsewhere? |
| Primary email | Can affect many linked services | High | Independent factor, strong recovery, session revocation? |
| Bank / e-wallet | Can involve monetary transactions | High | Do transaction approvals and payee edits rely only on SMS? |
| Enterprise IdP / SSO | Can open broad internal access | Very high | Phishing-resistant MFA, recovery, privileges, sessions? |
| Admin account | Can lead to privilege escalation | Very high | Hardware/passkeys, step-up, PAM, helpdesk controls? |
| Customer/partner service number | Can disrupt communications | Business-dependent | Number transfer workflow and ownership verification |

These impact ratings are **qualitative examples**, not quantitative metrics for every organization. Risk also depends on likelihood, secondary paths, threat landscape, recovery policy, and deployed controls.

### Useful "Risk Statement" Template

> **If** a registered phone number is transferred without authorization **and** the service permits recovery solely via SMS, **then** the holder of the number can attempt to reset credentials and take over the account, resulting in data exposure or unauthorized actions. **Recommended controls:** independent verification during recovery, number-change detection, out-of-band alerts, and session/token management.

This template states specific conditions and testable claims. It is more actionable than "SMS is dangerous, ban it immediately," because it identifies **mechanism, scope, and risk mitigation**.

## 19. Controls Across Three Lines of Responsibility

| Line | Preventive Controls | Detective Controls | Response / Recovery |
|---|---|---|---|
| **Subscriber** | Carrier account PIN, port lock, independent MFA, unique password | SIM-change alerts, service loss, unfamiliar accounts | Contact carrier, lock sensitive accounts, revoke sessions |
| **Carrier** | Strong transaction verification, staff RBAC, port/SIM lock | Request logs, anomalies, failed verifications | Block operations, investigate, restore number control |
| **Service / IdP** | No SMS-only resets, independent step-up, phishing resistance, session controls | Factor edits, new logins, transaction risk | Revoke tokens/sessions, secure recovery, notify |
| **Using Organization** | Least privilege, recovery governance, strong MFA methods | IAM audits, privileged accounts, number edits | Execute incident playbooks, coordinate users and partners |

**No single party can eliminate all risk alone.** A carrier can protect porting without controlling how a bank accepts OTPs. A bank can upgrade authentication without controlling SIM reissuance. A user can enable a security key yet still face risk if a service allows SMS-only recovery.

## 20. Common Misconceptions

| Misconception | Reality to Understand |
|---|---|
| "SIM swap means the phone was hacked." | It may simply be a telecom-side change of number routing; the old device itself remains untouched. |
| "eSIM is completely safe because it can't be removed." | eSIM is not physical, yet profile reissuance/transfer still needs protection. |
| "Setting a SIM PIN blocks every SIM swap." | A SIM PIN mainly protects physical SIM usage, not carrier-side SIM-replacement workflows. |
| "Porting a number is always fraud." | It can be a legitimate customer transaction; verify authorization. |
| "Hijacking a number compromises every account." | Still depends on passwords, reset rules, factors, and sessions at each service. |
| "Enabling TOTP means SIM swap can no longer affect anything." | TOTP does not depend on SMS directly, yet recovery/fallback paths can still be weak. |
| "A FIDO2 key protects backup SMS codes too." | A strong primary method does not automatically protect an SMS reset path. |
| "SMS OTP has zero value in any situation." | It can still improve defense over passwords alone, though limited compared to stronger options. |
| "Just change the password after an incident." | Must also check factors, sessions, tokens, recovery settings, and transactions. |
| "No alert means no incident." | Alerts may go to the wrong channel, be missed, or detection may be absent. |
| "Only respond if money is taken." | Channel or account hijacking is already an incident needing early action before confirmed loss. |

## 21. Practice Scenarios

### Scenario A — Signal Loss and Password-Reset Alerts

**Facts:** An account owner sees their phone lose service; an email client on Wi-Fi receives password-reset alerts from an important platform.

**Questions:** What are three initial hypotheses? Which events must be verified with the carrier? Which accounts, sessions, and recovery methods need checking? When should fraud teams be contacted?

**Hint:** Do not conclude an attack from signal loss alone; however, verify SIM/eSIM/port-out status and critical accounts immediately because combined signals raise priority.

### Scenario B — Legitimate Carrier Switch

**Facts:** A user initiates a legitimate port-out. A financial service detects the recent SIM/carrier change and requires extra verification.

**Questions:** Why is this not automatically fraud? What proof independent of SMS should be used? How should legitimate users be informed and supported?

**Hint:** A number-change signal is a **risk indicator**, not a verdict. Offer strong verification paths, support, auditing, and avoid unnecessary prolonged lockouts.

### Scenario C — Lost Phone Without SIM Change

**Facts:** Someone loses a weakly locked phone. There is no evidence of a carrier-side number transfer.

**Questions:** Is this a SIM swap? What other risks involving apps, sessions, notifications, and the device must be handled?

**Hint:** Distinguish **device theft** from **number redirection**. Protect accounts, sessions, and the device rather than checking only port-out logs.

### Scenario D — Primary MFA Is Security Key, Recovery Is SMS

**Facts:** An admin uses FIDO2 to sign in, yet can reset the key via SMS after answering one security question.

**Questions:** Where is the weakest path? Why is a strong FIDO2 key insufficient? Propose a factor-replacement workflow with independent verification and approval.

**Hint:** Account recovery is **an alternate login path** and must carry protection commensurate with high privileges.

### Scenario E — One Phone Number Used Across Many Accounts

**Facts:** A personal number serves as the SMS factor for email, social media, an e-wallet, and corporate accounts.

**Questions:** Which accounts should be migrated to phishing-resistant methods first? Why are email and IdP typically high-impact links? Should any backup method be kept?

**Hint:** Rank by cascading impact and privilege, not merely by usage frequency.

### Scenario F — IdP Locked, App Session Still Alive

**Facts:** An employee reports number hijacking. The organization blocks new IdP logins; one application still holds an unexpired session.

**Questions:** What actions must be evaluated beyond locking the number and password? Can we assert all sessions stopped immediately?

**Hint:** Inspect RP sessions, refresh/access tokens, newly enrolled factors, and each application's specific revocation behavior.

### Scenario G — Recycled Phone Number

**Facts:** A user stops using an old number for months. Someone else is legitimately assigned that number, yet a service still keeps the old number for OTP/recovery.

**Questions:** Is this necessarily SIM-swap crime? Where does the risk lie? How should organizations manage number re-verification and recovery updates?

**Hint:** **Number recycling** is a number-lifecycle issue. Services must not treat receiving messages on a number today as permanent proof it belongs to the original account owner.

## 22. Self-Test Questions

1. How does SIM swap differ from port-out fraud?
2. Can unauthorized eSIM reissuance pose risks similar to a physical SIM swap?
3. Why is losing cellular signal not complete proof of a SIM swap?
4. How does a SIM PIN differ from a carrier account PIN?
5. Does entering a valid SMS OTP prove the legitimate account owner is logging in?
6. Does "restricted authenticator" in NIST mean an absolute ban on SMS MFA?
7. Why is sending a code to the **new number** insufficient to verify someone requesting a number change?
8. Why is TOTP usually not **directly** affected by number transfers?
9. What risks does TOTP still carry aside from SIM swap?
10. Why are phishing-resistant methods generally better suited for privileged accounts?
11. What extra conditions does an attacker usually need to turn a hijacked number into takeover of a specific account?
12. How does primary email relate to an incident's blast radius?
13. Which distinct parts do carriers and online applications control?
14. Why can legitimate port-outs cause false-positive alerts?
15. Which channels should users contact support through when suspicious?
16. Why should users avoid clicking unexpected reset links during incident handling?
17. Why is changing a password alone insufficient after a suspected incident?
18. When must sessions and refresh tokens be reviewed?
19. How does a recycled phone number differ from an unauthorized SIM swap?
20. If a system does not use SMS for login but uses SMS for **recovery**, does risk remain?
21. Which STRIDE category covers impersonating someone authorized to change a subscription?
22. What can cause a SIM-change detection signal to be inaccurate?

**Hints:** (1) replacing SIM on the number vs. moving number to another provider; (2) yes; (3) could be device/network failure; (4) locking SIM usage vs. protecting subscription management; (5) no; (6) no, but constraints must be evaluated; (7) only proves reception at the new number; (8) codes derive from app secrets, not necessarily PSTN; (9) phishing, backup/recovery; (10) limits credential relay; (11) depends on passwords, reset flows, or sessions; (12) email is the recovery channel for many services; (13) carrier manages number, apps manage MFA/recovery/sessions; (14) signals mimic abnormal changes; (15) known official channels; (16) could be phishing; (17) factors/sessions/tokens remain; (18) whenever account compromise is suspected or after sensitive edits; (19) a new subscriber legitimately receives the number; (20) yes; (21) Spoofing; (22) missing/delayed data, legitimate porting.

## 23. Implementation and Drill Checklist

| Question | Desired Verification |
|---|---|
| Do we know which accounts use SMS/voice for login and recovery? | Inventory by owner, risk tier, and channel type |
| Did we separate SMS MFA, SMS alerts, and SMS recovery? | Flow diagrams per action |
| Are non-PSTN methods offered to eligible users? | Policy and enrollment evidence |
| Is changing a phone number treated as binding a new authenticator? | Approved step-up / identity-recovery workflow |
| Does weak SMS fallback remain after enabling strong methods? | Negative tests for resets / factor replacement |
| Does the carrier support port locks or subscriber PINs? | Confirmed features and legitimate procedures with carrier |
| Are alerts sent over an independent channel when numbers/factors change? | Tests confirming alerts do not go solely to the changed channel |
| Can sessions/tokens be revoked on suspected compromise? | Drills on test accounts |
| Are legitimate porting and recycled numbers handled? | Processes avoiding false lockouts and wrong identity binding |
| Is there an owner when a user loses mobile service? | Contacts for carrier/IdP/bank and on-call workflow |
| Are detection and revocation times measured? | Audit timelines and test results per system |
| Are PII and OTPs protected in logs? | Retention policy, access control, no logged secrets |

During drills, use only **test accounts, approved scenarios, and non-sensitive data**. Never attempt fraudulent porting on someone else's subscription or use social engineering to "test" carrier staff.

## 24. Conclusion

- **SIM swap, eSIM reissuance, and port-out fraud** can redirect SMS/voice reception **without stealing the physical phone**.
- **SMS/voice OTPs prove control of the receiving channel at delivery time**, not long-term owner identity; NIST treats PSTN-based methods as **restricted**.
- Account risk depends on **passwords, reset flows, backup factors, sessions/tokens, and the phone number's role across services**. A transferred number does not automatically mean every account is lost.
- **Prevention must be layered:** protect carrier accounts, control porting, adopt phishing-resistant MFA where appropriate, remove weak SMS fallbacks, and tightly govern authenticator edits/recovery.
- **Response requires dual action:** regain control of the number while securing email/IdP/financial accounts by checking factors, sessions, tokens, and transactions. Changing only a password or calling only the carrier is insufficient.
- A good threat model clearly states **assets, trust boundaries, preconditions, impacts, controls, signals, and residual risks**, avoiding leaps from a single indicator.

This frames SIM swap as part of **identity security and the MFA lifecycle**, rather than merely a SIM-card issue.

## Trustworthy References

1. [NIST SP 800-63B-4 – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — rules on PSTN out-of-band authentication, restricted authenticators, SIM-change/porting risks, and authenticator binding.
2. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — SIM swap risks, factor replacement, recovery, phishing-resistant methods, and MFA downgrades.
3. [CISA – Mobile Communications Best Practice Guidance](https://www.cisa.gov/sites/default/files/2024-12/guidance-mobile-communications-best-practices.pdf) — guidance on reducing SMS MFA, FIDO, protecting carrier accounts, and PINs.
4. [CISA – Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/2023-01/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf) — comparing MFA weaknesses and prioritizing phishing resistance.
5. [US FTC – SIM Swap Scams: How to Protect Yourself](https://consumer.ftc.gov/consumer-alerts/2019/10/sim-swap-scams-how-protect-yourself) — signs, subscriber protections, and actions if victimized.
6. [FCC – Protecting Consumers from SIM-Swap and Port-Out Fraud](https://www.govinfo.gov/app/details/FR-2023-12-08/2023-26338) — example of regulatory governance for service providers in the US; applicability depends on jurisdiction.
