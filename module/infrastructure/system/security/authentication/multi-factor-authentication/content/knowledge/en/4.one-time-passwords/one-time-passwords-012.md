# Phishing Resistance Limitations of User-Entered OTPs

**One-Time Passwords (OTPs)** reduce the risk of attackers logging in with only a leaked password. However, if a user must **read a code and type it into an input box**, that code can be captured via a fake page, text message, or phone call and **relayed immediately to the real service** before it expires. Thus, user-entered OTPs are generally **not considered phishing-resistant authentication**, even when codes are short-lived, unpredictable, and accepted only once.

This lesson belongs to the **One-Time Passwords** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. It covers **general information security**, independent of any programming language or specific application technology.

After this lesson, you can:

1. Explain what OTP protects against and **what it fails to protect against** regarding phishing.
2. Distinguish **TOTP, HOTP, SMS OTP, and email codes**, particularly secret source and factor independence.
3. Analyze **code harvesting, real-time relay, support impersonation, and session hijacking** without confusing them with code guessing or replay.
4. Understand differences between **single-use codes, session/action-bound codes, and origin-bound authentication**.
5. Evaluate risk mitigations for users, service providers, and operations teams while recognizing when **FIDO2/WebAuthn/passkeys** are required.
6. Define testing, monitoring, and incident response criteria when an OTP is disclosed.

## 1. What Is OTP and Why Is It Used?

An OTP is a code with a limited validity period or usage condition. A service verifies the code to confirm an additional proof during login, account recovery, or action approval.

Common example:

- User enters password.
- Service prompts for a multi-digit code.
- User retrieves code from an authenticator app or text message on a registered device.
- Service verifies the code, enforces attempt limits, and completes verification.

If an attacker obtains only the password, they likely **lack the current OTP code**, making login harder. That is the practical value of OTP in multi-factor authentication.

Yet two different questions must be answered:

| Question | Does OTP usually help? |
| --- | --- |
| Is a leaked old password enough to log in? | **No**, if OTP is a properly implemented independent factor |
| Can an already-used OTP be reused endlessly? | **Should not**, if verifier blocks reuse and limits expiry |
| Is a current code phished on a fake site still usable? | **Possibly yes**, if not yet consumed or expired |
| Did the user type the code into the real site or a fake one? | **OTP itself cannot prove this** |
| Post-login, are session cookies completely safe? | **No**; session management is a separate layer |

**Single-use** is a property of the code toward the verifier, not proof that the user entered it in the right place.

## 2. Common OTP Methods

| Method | How Is the Code Formed or Sent? | Characteristic Risks |
| --- | --- | --- |
| **TOTP** (*Time-based OTP*) | App/token computes code from shared secret and time | Seed exposure, clock skew, phished/relayed codes |
| **HOTP** (*HMAC-based OTP*) | App/token computes code from shared secret and counter | Counter sync, seed exposure, phished/relayed codes |
| **SMS OTP** | Service sends code over telecom network to registered number | SIM swap, number porting, unauthorized SMS reading, phishing |
| **Email OTP** | Service sends code to mailbox | Reliance on email/mailbox session security, phishing |
| **Display hardware token** | Device generates code for user to read and type | Code can still be relayed, even if key/seed is better protected |

How a code is **generated** and the **channel where the user enters it** are separate dimensions. A hardware token may guard its secret extremely well, yet if **the displayed code is typed into a fake page**, an attacker still gets an opportunity to relay it.

### How Do TOTP and HOTP Differ?

- **HOTP** uses a shared secret and a counter; the verifier must manage counter synchronization.
- **TOTP** builds on HOTP using a counter derived from time; both sides need reasonably synced clocks.
- Many TOTP systems use roughly a **30-second** step, though not every implementation uses the same duration, digit count, or validation window.
- Whether HOTP or TOTP, short codes must never be verified with unlimited guesses.

You do not need to memorize cryptographic formulas to grasp phishing risk: **a person seeing a valid code can still type it into an untrusted place**.

### Is Email OTP Automatically a Second Factor?

**You cannot conclude that solely from having a second email step.** If the mailbox is open in the same compromised session, guarded by the same leaked password, or reachable via the same breach, independence collapses. MFA assessment must rest on **actual evidence, authenticators, and recovery paths**, not step count.

## 3. Threat Model: Assets, Actors, and Conditions

To evaluate OTP limitations, identify protected assets and what the attacker already holds.

**Assets:**

- User accounts and identities.
- Passwords, registered OTP secrets, and live OTP codes.
- Login sessions, cookies, and tokens.
- Access to sensitive data and privileged actions.
- MFA enrollment/change channels and recovery flows.

**Attack Scenarios to Distinguish:**

| Scenario | What the Attacker Holds | Core Issue |
| --- | --- | --- |
| Password leaked, no OTP | Valid password | Independent OTP can block login |
| Direct OTP guessing | Ability to submit many guesses | Rate limiting and anti-guessing |
| Replaying spent OTP | Formerly valid code | Verifier must reject already-used codes |
| **Phishing current OTP** | User voluntarily discloses code | Code may still be valid |
| **Real-time login relay** | Ability to trick user into interacting with spoofed surface | Valid OTP can be forwarded immediately to real service |
| Compromised OTP device/seed | Access to authenticator or generation secret | Can mint new codes, not just one code |
| Post-MFA session hijack | Session cookie/token | May not need fresh OTPs absent extra session protections |

**Key assumption:** in real-time relay scenarios, the attacker needs a way to trick the user into providing the code or interacting with a fake page, plus an auth flow able to accept that code. Not every exposed OTP leads to a successful login; it still depends on expiration, session binding, code state, and service policy.

## 4. Why Can a Correct Code Still Be Phished?

When users type an OTP, they enter a **copyable value**. The real service verifies the code matches what it expects; in typical OTP designs, that check **does not automatically verify whether the browser the user is looking at matches the real service's origin**.

Conceptual attack model:

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Fake Page or Phishing Channel
    participant S as Real Service
    U->>P: Believes this is the legitimate login site
    P->>S: Initiates a login flow
    S-->>P: Prompts for OTP for that flow
    P-->>U: Displays OTP prompt
    U->>P: Enters still-valid OTP
    P->>S: Relays code within validity window
    S->>S: Verifies code and policy
    S-->>P: May complete the flow P initiated
~~~

The diagram illustrates **risk**, not a penetration-testing procedure. Systems with strong challenge/session binding and anti-fraud layers may block certain variants; that still does not make **user-typed codes** protocol-level phishing-resistant.

### Same Code, Two Different Intents

- **User's intent:** sign in to the site they think is legitimate.
- **What the verifier sees:** a valid code submitted inside an account-related flow.
- **What may be missing:** cryptographic proof binding **the user's verification to the exact website/origin they intended**.

The core gap lies between a **valid code** and the **context in which the valid code is used**.

## 5. Replay Differs from Real-Time Relay

Two terms are easily confused:

**Replay:** reusing an authentication proof after it has already been accepted by the verifier or expired under policy. A sound OTP system must block reuse.

**Real-time relay:** a freshly generated/received **unused** code is forwarded to the real service while still valid. The verifier may see it as the **first use**.

Hypothetical timeline, with system-dependent validity windows:

| Timestamp | Event | Meaning |
| --- | --- | --- |
| 10:00:00 | OTP generated or sent | Code validity begins |
| 10:00:08 | User enters code on spoofed surface | Code exposed |
| 10:00:10 | Code presented to real verifier | May still be first use |
| 10:00:12 | Verifier accepts and marks code used | Code should no longer be reusable |
| 10:00:20 | Someone resubmits same code | Must be rejected as already used |

Timestamps **illustrate principles only**, not operational rules or standard durations for all OTPs.

**Takeaway:** shortening lifetimes, blocking spent codes, and limiting guesses are **critical**, yet **do not completely solve** codes being relayed immediately while live.

## 6. Benefits and Limits of Binding OTPs to Sessions

Some OTP designs tie a code to a **specific login challenge or action**, rather than a time-windowed shared TOTP. This brings notable improvements:

- Request A's code cannot work for unrelated request B.
- The code expires when the request cancels or the session becomes invalid.
- Accepting the code transitions that challenge to used.
- One response cannot simultaneously satisfy multiple sessions.

Still, distinguish **two binding types**:

| Binding Type | What Problem Does It Stop? | Inherently Phishing-Resistant? |
| --- | --- | --- |
| **OTP bound to request/session ID** | Using code outside request or across flows | **Not by default**; attacker can trick user into supplying code for attacker-initiated flow |
| **OTP bound to an action/transaction** | Using code to approve a different action than intended | **Not by default**; user must genuinely see and verify details |
| **Cryptographic auth bound to origin/service** | Relaying responses across fake sites with different origin/RP ID | Can meet **phishing-resistant** requirements depending on protocol and deployment |

Some systems prompt users to enter an OTP **for the exact challenge displayed**. This curbs cross-flow reuse, yet if the user views a **fake page displaying data from the attacker's flow**, typing the right code can still be a tricked decision.

### Do Not Dismiss All OTP Types as Equally Weak

A code used with **independently verified transaction context**, transport protections, and sound authentication workflows reduces far more risk than a generic code. Still, **never advertise that method as protocol-level phishing-resistant** if a user can read, copy, and hand the proof to another verifier's session.

## 7. Phishing Does Not Happen Only on Fake Websites

Users can be tricked into typing or disclosing OTPs across multiple channels:

| Context | Confusing Prompt or Situation | Safe Behavior |
| --- | --- | --- |
| Fake login page | Looks identical to real service | Open known app/bookmark directly; never enter codes via unverified links |
| Impersonated support call | “Read the code to verify/cancel transaction” | Never share OTPs; call back on independently verified official numbers |
| Phishing text message | “Account locking soon, enter code at link” | Never follow links in suspicious messages |
| Workplace chat | Contact asks for code to fix an access issue | Never send OTPs in chat, even to self-proclaimed admins |
| SMS-delivered code | Texts can be forwarded or screenshotted | Read warnings, never share; suspect foul play if uninitiated |
| Recovery prompt | User pressured to “confirm ownership” via incoming code | Perform recovery strictly inside official UI |
| Transaction approval prompt | User thinks code is merely for login | Verify **exact action, amount, and recipient** |

### Received a Login Prompt You Didn't Start?

Upon receiving an unexpected OTP, do not immediately assume the account is breached, yet do:

1. **Never enter and never disclose the code.**
2. Independently open the official app/site to inspect security activity.
3. If codes keep arriving repeatedly, suspect someone knows the password or is triggering requests.
4. Report to support/security through an **independently verified channel**.
5. Follow official account-protection steps rather than instructions from unexpected callers.

**Never share an OTP or recovery code just because the requester claims to be support staff.**

## 8. How SMS OTP, Email OTP, and TOTP Apps Differ in Additional Risks

The **phishing-resistance limit of manually entered codes** is shared across all three. Each channel adds distinct weaknesses:

### SMS OTP

- Travels through telecom infrastructure and **phone numbers**, exposing **SIM swap/port-out**, redirection, or unauthorized SMS access risks.
- Devices may sync/show notifications on lock screens.
- Users may lack coverage or face roaming disruptions.
- An SMS code can be phished into a fake site just like TOTP.

**SMS OTP is not useless**: it reduces risk compared to passwords alone in many contexts, yet **does not deliver the phishing resistance** of properly deployed FIDO/WebAuthn.

### Email OTP

- Depends on **mailbox protection**, email login methods, persistent mailbox sessions, and mailbox recovery workflows.
- If attackers already access the mailbox or email stays logged in on a compromised device, OTPs can be read without an independent factor.
- Attackers can trick users into **forwarding emails containing codes**.

Hence, emailed codes **do not automatically establish an independent MFA factor**. Specific flows, environments, and target assurance levels must be evaluated.

### TOTP from Authenticator Apps

- Codes generate **offline** after initial secret setup.
- Does not rely on timely SMS delivery.
- Yet **secret seeds** may be extracted, backed up, or synced depending on design and settings.
- Displayed codes **can still be phished**, even if the secret seed never leaked.

**Quality of code-generator secret protection** and **resistance to tricking users into typing codes** are separate properties. A system can excel at the first while remaining vulnerable to the second.

## 9. Does OTP Autofill Make It Phishing-Resistant?

Some devices/browsers automatically detect and autofill OTPs from SMS or other sources. Depending on the mechanism, they may display the **service name** or scope code suggestions by **domain** to cut down wrong-site entry.

Potential benefits:

- Reduces manual copying effort.
- Alerts users when the domain mismatches the service.
- Lowers shoulder-surfing or mis-pasting in certain scenarios.
- Enables cleaner UI binding around code reception.

Still, **never infer** that every OTP autofill automatically delivers phishing resistance. Phishing resistance requires **protocol-level authentication bound to the exact verifier/origin**; smoother UI typing does not guarantee that property.

### Questions When Evaluating Autofill

- Does the mechanism bind codes to the exact domain or suggest broadly?
- Where is the domain sourced from—could subdomains spoof or mislead?
- Can users still copy and manually type the code into another page?
- Could codes appear on lock screens, notifications, or synced devices?
- If the real website is framed inside an attack flow, do origin/session defenses hold?

**Never use UI conveniences as a substitute for protocol-level authentication assurance evaluation.**

## 10. Why Do FIDO/WebAuthn Keys and Passkeys Behave Differently?

**FIDO2/WebAuthn** uses public-key cryptography. The service registers a public key; the authenticator guards the private key. At login, the service sends a challenge and the authenticator signs a response bound to the **Relying Party ID (RP ID)** alongside website **origin** checks.

Fundamental differences:

| Property | User-Entered OTP | Properly Deployed FIDO2/WebAuthn |
| --- | --- | --- |
| Proof | Readable and re-typeable code | Cryptographic signature using private key |
| Can user read and copy a shared secret output? | Yes | No generic login code for users to read and hand to fake sites |
| Website/origin binding | Not inherent | Protocol verifies RP ID/origin |
| Resisting code relay from fake sites | Limited | Designed to defeat cross-origin phishing/relay |
| Server-stored secret | TOTP typically requires server knowing shared secret | Service stores public key, never needing private key |
| Local user verification | Not an inherent OTP property | Can require PIN/biometric (user verification) |
| Residual risks | Phishing, seed/channel leak, session hijack | Compromised endpoint, weak recovery, session hijack, post-login action spoofing |

~~~mermaid
flowchart TD
    A[User visits website] --> B{Auth method}
    B --> C[Manual OTP]
    B --> D[FIDO/WebAuthn]
    C --> E[User reads and transfers a code]
    E --> F[Fake site can harvest and relay while valid]
    D --> G[Authenticator signs challenge for matching RP ID]
    G --> H[Verifier checks signature, origin & policy]
~~~

**Passkeys do not automatically satisfy every MFA policy.** Distinguish user presence from user verification, as well as key storage/sync models, enrollment, and recovery. A passkey with proper user verification can support multi-factor authentication in a single authenticator; some policies impose further requirements.

### What FIDO/WebAuthn Does Not Automatically Solve

- Malware able to tamper with **actions after the user authenticates**.
- Attackers stealing issued **sessions/tokens** lacking adequate session protections.
- Tricking users into **granting OAuth consent** to untrusted apps.
- Tricking users into approving **real transactions with unintended details**.
- **Resetting or enrolling new authenticators** more weakly than login itself.

Phishing-resistant login is a vital property, **not a guarantee that the entire account lifecycle is invulnerable**.

## 11. When Is OTP Still a Reasonable Choice?

In practice, not every user can adopt hardware security keys or passkeys overnight. OTP can continue serving a **risk-reduction role** when placed properly:

- An added defense over passwords alone.
- A transitional method on a roadmap toward phishing-resistant authentication.
- Support for users lacking hardware/devices compatible with the preferred solution.
- A risk-bounded verification step where applicable protocols/standards permit.
- A controlled backup factor that does not turn into an **easily exploited bypass** for privileged accounts.

### Assessment by Account Sensitivity

| Scope | Approach |
| --- | --- |
| Regular low-risk accounts | OTP improves upon passwords alone; guide users gradually toward stronger methods |
| Accounts with personal/sensitive data | Consider phishing-resistant MFA, session protections, and anomaly alerts |
| Privileged admin accounts | Prioritize **phishing-resistant MFA**; restrict fallbacks to phishable OTPs |
| Financial / high-impact privilege changes | Require verifying transaction/action details, fraud controls, and suitable step-up |
| Users without smartphones or needing accessibility | Provide policy-compliant equivalent alternatives without forcing unsuitable channels |

**Never downgrade mandatory MFA requirements just because an IP/location or device looks familiar.** Those are risk signals, not attributes that make OTP codes phishing-resistant.

## 12. Minimum Service-Side Controls When Using OTP

Even though OTP does not inherently stop phishing, systems must still implement foundational safeguards.

| Control | Purpose | Key Detail |
| --- | --- | --- |
| **Clear expiration** | Shrink code usability window | Never extend indefinitely for convenience |
| **Reuse prevention** | Reject spent codes/challenges | For TOTP, block repeated codes inside the same window |
| **Attempt limits** | Curb short-code brute force | Key by account, challenge, and behavior; guard against DoS lockouts |
| **Bind to account/challenge/session** | Stop misapplied codes or sessions | Do not mistake this for absolute phishing defense |
| **Protect OTP seeds** | Stop attackers minting long-term codes | Lifecycle management, encryption, access controls, revocation |
| **Transport security** | Prevent intercepting codes in transit | HTTPS/TLS and sound endpoint hygiene |
| **No code logging** | Prevent operational exposure | Never log OTPs, seeds, recovery codes, or tokens |
| **Anomaly monitoring** | Spot bursts of sends, failures, odd logins | Do not assume every new IP is fraud |
| **Session management** | Limit post-login hijack damage | Token lifetimes, session revocation, step-up for sensitive actions |
| **Secure enrollment/swaps** | Stop attackers swapping factors to persist | Reauthentication, alerts, auditing, recovery governance |

### Specifically for TOTP

- Bound accepted clock skew to reflect real clocks without opening wide windows.
- Block **reusing the same code after one successful verification** inside the same time step when replay protection is required.
- Synchronize concurrent requests arriving together so race conditions never accept one code twice.
- When users re-enroll authenticators, evaluate revoking old seeds and sending change alerts.
- Keep provisioning secrets/QRs out of logs, shared screenshots, and uncontrolled backups.

**Exact handling depends on the OTP verifier and applicable standard.** Never guard against reuse merely by naively comparing the last code across multiple users, sessions, or rolling updates; track state per identifier and verification context.

### Specifically for SMS and Email

Protect **adding or changing phone numbers/mailboxes**, cap code sends, and watch for SIM swap or mailbox-recovery signals. Factor-change flows must never be weak enough for an attacker with only a password to redirect codes to their own number/email.

## 13. Binding OTP to Transaction Details: Helpful, Not Magic

A login verification code does not mean the user confirmed the **exact payee, amount, or permission change**.

For example, a service texts an OTP for a transfer. If the message simply says “Your verification code is …”, the user might hand over the code unaware someone initiated a **different transaction**.

A stronger context-aware design can:

1. Show the **action type** (login, add device, transfer funds, grant role).
2. Show **core transaction data** from a protected source (e.g., payee and amount), not attacker-injected text.
3. Bind confirmation to the **exact transaction/challenge**.
4. Prevent one code from approving a different transaction or session.
5. Demand fresh verification if transaction details change.

**Residual limit:** if attackers deceive the user into misreading details, or compromise the display channel, unwanted actions can still be approved. **Transaction binding** narrows proof scope and curbs accidental approvals, yet does not make manual OTPs phishing-resistant.

### Separating Three Goals

- **Authentication:** proving control of an identity/authenticator.
- **Authorization:** deciding what an identity is allowed to do.
- **Transaction authorization:** confirming consent to **one action with specific details**.

A code may participate in multiple flows, yet **never conflate these three goals** in design or risk assessments.

## 14. UX Design to Reduce OTP Disclosure

Security warnings must be brief, clear, and timely—never buried in long terms users ignore.

### What to Include When Sending OTPs

- **Purpose:** whether the code is for login, factor change, or a specific action.
- **Warning:** never share the code with anyone, including someone claiming to be support.
- **If uninitiated:** do not enter the code and provide safe reporting instructions.
- **Expiry/conditions:** never imply unlimited validity.
- **Support path:** tell users to navigate to the official app/site themselves rather than clicking suspicious links.

### What to Avoid

- A **“Send OTP to IT”** button or asking users to read codes on phone calls.
- Vague texts making users think a code is “just to cancel an error”.
- Putting codes in URLs or fields saved to browser history/logs.
- Re-displaying raw seeds/QRs after enrollment finishes.
- Reusing identical OTP UIs for disparate actions without stating the purpose.
- Auto-accepting codes without giving users a chance to inspect context on high-risk operations.

### Simple Rule for Users

> **Enter OTP codes only into flows you initiated on a verified service. Never read, send, or forward codes to anyone. If a code arrives unexpectedly, do not use it and check account activity through official channels.**

User education lowers risk, yet **never replaces verifier controls or phishing-resistant authentication**.

## 15. When an OTP Is Exposed: How to Respond

Responses must match **risk**, rather than assuming an exposed code was definitely used successfully.

### Users

1. Stop interacting with the suspicious page or caller.
2. From a trusted device, **navigate directly to the real app or website** using a known address.
3. Inspect login history, active sessions, and security alerts if supported.
4. If login access may have been granted, **sign out/revoke unknown sessions** and change the compromised password.
5. Check MFA factors, recovery phones/emails, or newly added devices.
6. Report via official support without pasting OTPs or recovery codes into tickets/chats.

### Operations Teams

- Correlate **code issuance time, verification outcomes, request/session IDs, and login signals**.
- Check whether the code was accepted; if so, identify minted sessions/tokens and exercised permissions.
- Where needed, **revoke sessions, refresh tokens, OAuth grants, and rogue authenticators**—do not stop at password resets.
- Audit recent changes: MFA swaps, phone/email edits, new devices, API keys, role grants, data access.
- Throttle OTP requests and investigate campaigns sharing attack patterns.
- Retain logs under proper retention/access policies; **never log OTPs, seeds, passwords, or recovery codes**.
- Restore access via strongly verified, audited workflows.

**If an attacker captures a TOTP secret seed**, waiting for the current code to expire is useless: **revoke/re-enroll the exposed authenticator or secret** securely.

## 16. OTP Security Testing: What Needs Proof?

Tests must run on **authorized test accounts and environments**, never sending live codes or staging unapproved phishing campaigns.

| Test Case | Expected Outcome |
| --- | --- |
| Valid, unexpired code for right challenge | Accepted when other checks pass |
| Wrong code | Rejected, counts toward attempt limit |
| Expired code | Rejected |
| Already-accepted code | Rejected on reuse |
| Two concurrent requests with same valid code | No duplicate use via race condition |
| Account A's code | Does not authenticate account B |
| Request A's code | Does not authenticate request B when request-bound |
| Canceled challenge | Rejects codes for that challenge |
| Rapid repeated send requests | Throttled and anomaly-detected, no endless spam |
| User just changed delivery factor | Demands strong verification, alerts, and audits |
| Verifier or delivery source fails | Never bypasses minimum authentication checks |
| Code appears in logs/URLs | Security test FAIL; eliminate leakage |
| User receives unsolicited code | Reporting, investigation, and controls exist |
| OTP entered on simulated fake page | Confirms scope/limitation of manual OTP; never claim phishing-resistant |
| WebAuthn with mismatched origin | Does not authenticate wrong RP/origin |
| Authenticated then session revoked | Revoked session stops working immediately |

Passing tests on **expiration, attempt limits, and reuse prevention** proves baseline OTP hygiene. They are **insufficient** to claim manual OTP achieves phishing resistance.

### Operational Metrics to Monitor

- OTP success/failure rates and abnormal failure clusters.
- Codes issued yet unused, expired codes, and repeated requests.
- Logins from new sessions/devices immediately following OTP verification.
- Phone number changes, added authenticators, and recovery usage counts.
- Reported OTP-disclosure incidents and session revocation turnaround time.
- Adoption rate of users migrating to phishing-resistant methods.
- False lockout rates, SMS delivery issues, and accessibility support cases.

Rising wrong OTP entries do not automatically prove more attacks: they can signal clock skew, confusing UI, or SMS delivery problems. Evaluate full context.

## 17. Applied Scenarios and Analysis

### Scenario A — Right Password, No OTP

An attacker knows only the password. The service requires TOTP from a registered authenticator.

**Assessment:** An independent OTP can stop login from a leaked password. That is why OTP-based MFA remains valuable.

### Scenario B — TOTP Entered on a Fake Page

A user sees a lookalike page and types the code from their authenticator app. An attacker can relay the live code to the real service.

**Assessment:** single-use codes **do not prove origin**. Short lifetimes and reuse checks mitigate some threats yet cannot eliminate real-time relay.

### Scenario C — Unexpected SMS Code

A user receives an SMS OTP without logging in. Someone calling as support asks for the code to “lock the account”.

**Assessment:** never read the code; visit official channels directly to inspect the account. This is likely a fraudulent login or recovery attempt.

### Scenario D — TOTP App Uncompromised Yet OTP Phished

The seed remains safe; only one live code was disclosed by the user.

**Assessment:** no need to assume the secret seed leaked. Still inspect **any session minted from that code** and post-login changes. The risk was **code relay**, not necessarily **authenticator cloning**.

### Scenario E — Already-Used One-Time Code Accepted

After one successful OTP, another request resubmits the exact code.

**Assessment:** must be rejected once consumed per policy. If accepted twice concurrently, it is a **replay/race condition bug**, distinct from phishing.

### Scenario F — Approving a Payee Change

Someone gets an OTP to “verify transaction”, yet the code is not clearly bound to payee and amount.

**Assessment:** transaction details require explicit verification; never treat “valid code entered” as consent to arbitrary modifications. Transaction authorization is its own layer.

### Scenario G — Email OTP in an Already Open Mailbox

A user gets an email code inside the same browser containing a compromised mailbox session.

**Assessment:** evaluate independence between email and target account. Having an extra code does not guarantee an **independent possession factor**.

### Scenario H — Admin Account with TOTP Fallback

A system deploys FIDO keys yet still permits password + TOTP login as an unrestricted equal fallback.

**Assessment:** attackers will target the **weaker path**. High-privilege policies must govern fallbacks, enrollment, and recovery to the same assurance target rather than deploying strong factors in name only.

## 18. Checklist for Reviewing an OTP Solution

- [ ] Distinguished **password-leak mitigation** from **phishing resistance**?
- [ ] Avoided marketing manually entered OTPs as completely phishing-proof?
- [ ] Does the verifier check code accuracy, validity window, and exact account/challenge?
- [ ] Are accepted codes or challenges blocked against reuse?
- [ ] Are rate limiting, anti-guessing, and concurrency controls enforced?
- [ ] Are shared secrets, enrollment QRs, SMS/email paths, and logs role-protected?
- [ ] Do detection and reporting mechanisms exist for unexpected OTPs or repeated requests?
- [ ] Do phone/email swaps or adding authenticators demand strong verification?
- [ ] Do fallbacks/recovery avoid lowering assurance targets for high-risk accounts?
- [ ] Are codes excluded from URLs, logs, support chats, and analytics?
- [ ] Are **login authentication codes** separated from **transaction/privilege approvals**?
- [ ] Are sessions, tokens, and permissions protected post-authentication?
- [ ] Are phishing-resistant options available for high-privilege roles or sensitive data?
- [ ] Does UI warn against sharing codes, state exact actions, and enable safe reporting?
- [ ] Were wrong, expired, used, concurrent, wrong-session, and delivery-failure cases tested?
- [ ] Do accessible and secure recovery paths exist for users unable to use SMS/smartphones?
- [ ] Have regulatory, industry standard, and user-scope requirements been evaluated?

## 19. Self-Assessment Exercises

**Exercise 1 — Nature of OTP.** Explain why an independent OTP stops someone holding only a password yet fails to stop tricking a user into typing the code on a fake page.

**Exercise 2 — Replay vs. Relay.** A code is submitted first at 10 seconds after creation and second at 15 seconds. When is this real-time relay and when is it replay? How must the verifier respond?

**Exercise 3 — TOTP and SMS.** Identify method-specific risks for each alongside the shared phishing risk when both require typing a code.

**Exercise 4 — Email OTP.** A user opens email on the same device/session controlled by an attacker. Why can't this be affirmed as an independent factor?

**Exercise 5 — Session/Challenge.** A service uses per-request OTPs. Propose conditions keeping request A's code unusable for request B, and explain why phishing defense is still needed.

**Exercise 6 — Autofill.** A browser suggests SMS OTP only when the domain matches. Is that proof the OTP method meets phishing-resistant standards? What condition is missing?

**Exercise 7 — Transaction Binding.** Design a transfer-confirmation prompt specifying transaction type, recipient, and amount. How do you prevent accidentally approving a different transaction?

**Exercise 8 — High-Privilege Account Policy.** Admin accounts use FIDO yet have an unrestricted “Use SMS instead” button. Evaluate the fallback attack path and propose controls.

**Exercise 9 — Exposed Seed.** If a root TOTP secret is copied, does waiting 30 seconds fix it? What must be revoked/changed?

**Exercise 10 — Incident Response.** Someone enters a code on a fake site and immediately closes the tab. Which sessions, tokens, and account changes must security check before declaring the account safe?

**Exercise 11 — Testing.** Build a 6-case matrix: valid code, wrong code, expired code, used code, two concurrent requests with same code, and another account's code. State expected outcomes.

**Exercise 12 — Protocol Comparison.** Contrast manual TOTP and WebAuthn along two axes: **proof received by the verifier** and **origin/RP ID binding**.

### Correct Conclusion Hints

- **Single-use OTP** does not mean **phishing-resistant OTP**.
- **Replay protection** and **real-time relay resistance** are two separate problems.
- **App TOTP** can be safer than SMS against certain threats, yet **both can still be phished**.
- **FIDO/WebAuthn private keys** are never read by users as a generic code to type into fake sites.
- **One successful login** does not unconditionally protect post-login sessions and actions.
- **Weak recovery and fallbacks** can negate strong authentication methods.

## 20. Summary

User-entered OTPs are **very useful for adding an authentication step** when passwords leak; code expiration, attempt limits, and single-use acceptance curb many attacks. Yet an OTP remains **a copyable value**, and users can be deceived into handing the current code to an untrusted surface.

Therefore, separate cleanly:

- **Valid code:** verifier can verify a correct OTP.
- **Unused code:** verifier can block replay.
- **Right session or action:** verifier can bind challenges appropriately.
- **Intended website:** requires phishing-resistant mechanisms tied to service origin, never inferred from ordinary manually entered OTPs.

When high assurance is required—especially for **admin accounts and sensitive data**—prioritize **phishing-resistant cryptographic authentication** such as properly deployed and governed FIDO2/WebAuthn/passkeys. In all cases, protect **factor enrollment, recovery workflows, sessions, privileges, and sensitive actions**.

**Key message:** *OTP makes leaked passwords harder to abuse, yet does not by itself prove the user is typing the code in the right place. That boundary must be confronted honestly when designing and evaluating MFA.*

### Guiding References

- **RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm.** Counter-based OTP mechanism.
- **RFC 6238 — TOTP: Time-Based One-Time Password Algorithm.** Time-based OTP.
- **NIST Digital Identity Guidelines, SP 800-63B.** Authenticators, OTP, replay resistance, and phishing resistance.
- **OWASP Multifactor Authentication Cheat Sheet.** Factor choice, limits, recovery, and MFA defenses.
- **FIDO Alliance and W3C WebAuthn.** Public-key cryptography, origin/RP ID binding, and user verification.

In real deployments, check against **current versions** of relevant standards and industry policies; this lesson explains security principles and does not replace assessing a specific system.
