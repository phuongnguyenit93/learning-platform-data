# MFA Fatigue, Number Matching, and Approval Request Context

## 1. One accidental Approve tap can defeat MFA

An employee receives repeated notifications on their phone: *Sign-in request. Approve or Deny?* They are not signing in at all, yet alerts keep popping up during work and at midnight. After rejecting several times, they tap **Approve** just to stop the harassment. An account with MFA can still be compromised.

That is **MFA fatigue**, also called **push bombing** or **push notification spam**. An attacker deliberately generates repeated secondary authentication requests until the user accidentally approves, assumes it is legitimate, or follows instructions from someone impersonating support staff.

In the **Communication Channel Authentication** chapter, this lesson explains three directly related defensive layers:

1. **Countering MFA fatigue:** rate-limiting and detecting abnormal push requests so an attacker cannot harass indefinitely.
2. **Number matching:** forcing the user to actively transfer a number/challenge from the sign-in session into the authenticator app, instead of blindly tapping Approve.
3. **Approval request context:** clearly displaying the account, service, action, device, and session details so the user knows *whether they initiated the request*.

The goal is not merely reducing notification counts. The system must ensure **the approved request corresponds to an action initiated by the user themselves**, while not confusing risk-reduction measures with cryptographically **phishing-resistant MFA**.

**Scope:** This lesson applies to general authentication security, independent of programming language, application, or any specific MFA vendor.

## 2. How does Push MFA work?

In the common model, after the user enters a password or completes the initial sign-in step, the **verifier/identity provider (IdP)** sends a notification to the registered authenticator app. The app contacts the verifier over a protected channel to submit the decision. The two devices may be a computer and a phone, or both channels may reside on one phone depending on design.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/Sign-in Session
    participant V as Verifier/IdP
    participant A as Authenticator App
    U->>B: Initiate sign-in
    B->>V: Request authentication
    V-->>A: Send verification notification
    A-->>U: Display request and context
    U->>A: Review then approve/deny
    A->>V: Respond over authenticated channel
    V-->>B: Complete or reject session
```

The **second channel (out-of-band)** must be bound to the right authenticator and protected; a notification appearing on a phone does not automatically prove the person using the browser is the account owner. If the app only sends **Approve/Deny** buttons without requiring the user to prove association with the sign-in session, the mechanism is vulnerable to mindless approval.

| Component | What the system needs to know | What must not be assumed |
|---|---|---|
| Sign-in session | Account, service, challenge, creation time | The account owner is directly making the request |
| Push-receiving device | Registered authenticator, device auth channel | Device has not been lost or remotely controlled |
| Approve action | Someone on the device confirmed a request | That person checked the right session and right purpose |
| Location/IP context | Hints to identify request origin | Exact physical location or absolute identity proof |

## 3. How do attackers create MFA fatigue?

A typical sequence is:

1. The attacker knows or guesses the **username and password**, e.g., from leaked data or phishing. In many implementations, this suffices to trigger the MFA step; exact conditions depend on the system.
2. The verifier sends a push request to the real user's device.
3. The user denies or ignores it, so the attacker repeats the process, possibly across multiple login sessions.
4. Repeated notifications exhaust or confuse the user, or cause an accidental approval tap.
5. Someone impersonating helpdesk may call or message asking the user to *tap Approve to confirm the system fix*.
6. If the user approves, the verifier may complete the sign-in session **initiated by the attacker**.

```mermaid
flowchart TD
    A[Attacker meets MFA-trigger conditions] --> B[Initiates multiple sign-ins]
    B --> C[Verifier sends many pushes to user]
    C --> D{How does user respond?}
    D -->|Deny/report| E[Access denied and alert signal emitted]
    D -->|Accidental approval| F[Attacker's session may be opened]
    D -->|Persuaded by fake support| F
    E --> G[Rate-limit, monitor, and remediate account]
```

Not every consecutive notification is an attack: there can be network glitches, a user signing in on multiple devices, or an app requesting re-authentication. **Abnormal frequency is a signal to investigate**, not sole proof of compromise. However, a push **not initiated by the user** must be treated as suspicious even if it happens only once.

### 3.1. Why is user training alone not enough?

Users can be distracted, asleep, or tricked by fake support messages. If a system permits sending hundreds of consecutive pushes, it places too heavy a defensive burden on the user. Combine **verifier controls, stronger authentication methods, and clear guidance**.

## 4. Number matching: from blind tapping to deliberate action

**Number matching** is a verification method where the sign-in session on the primary channel displays a number/challenge, and the authenticator app requires the user to **enter or transfer that information to the secondary channel** before approving.

Example **solely to illustrate the flow, not a valid authentication code**:

```text
SIGN-IN SCREEN (primary channel)
  Service: Workplace Portal
  Number to enter in authenticator app: [fresh challenge secret]

AUTHENTICATOR APP (secondary channel)
  Sign-in request for Workplace Portal
  Enter the number shown on the screen where you are signing in: [      ]
  [Confirm]     [I didn't request this]
```

If a user receives an unexpected notification on their phone with **no open sign-in session they initiated**, they have no corresponding number to enter and should not confirm. This mechanism eliminates the common *accidental Approve tap* of simple push.

### 4.1. Must transfer the challenge, not merely compare two numbers and tap Approve

Under **NIST SP 800-63B-4 (2025)**, approval-based out-of-band methods must require the user to **transfer a random secret from the primary channel to the secondary channel**, which the app sends back to the verifier. **Merely showing the same number on both screens and asking whether they match** is no longer accepted by NIST for this model, because users can tap confirm without actually checking.

NIST also requires the out-of-band secret to be randomly generated with **at least six decimal digits or equivalent strength**, never accepted again after use, and the authentication turn to complete within **no more than ten minutes**. These are requirements of that specific model in the standard; a vendor feature called *number matching*—even a screen requesting a short digit entry—**does not automatically prove the entire solution meets NIST AAL2**. You must verify the protocol, evidence, and applicable system requirements.

| Interface | User action | Assessment |
|---|---|---|
| Push with plain **Approve/Deny** | Can tap without looking at the sign-in screen | Vulnerable to push bombing; lacks active binding |
| Displays two numbers and asks **Do they match?** | Only needs to tap Yes | Still risks mindless confirmation; fails NIST 2025 secret transfer |
| Sign-in screen shows number; app requires **entering/transferring that number** | Must obtain info from primary session | Reduces blind approval; other security requirements still need verification |
| WebAuthn/FIDO2 with verifier binding | Authenticator signs challenge for the exact service | A **phishing-resistant** direction when properly implemented, fundamentally different from number-entry push |

### 4.2. Even number matching can be tricked

An attacker controlling a fake site can open a sign-in session at the real service, see the number the verifier displays, and **read that number to the victim** or prompt the victim to type it into the app. The user is tricked into joining the attacker's session; entering the right number only proves they received the challenge info, not that they are visiting **the legitimate website**.

Therefore, **number matching is an MFA fatigue mitigation, not phishing-resistant MFA**. For high-risk groups, prioritize cryptographic methods bound to the service, such as **WebAuthn/FIDO2**, alongside session protection and account recovery controls.

## 5. Approval context: users need to know what they are permitting

A push request is far more useful when it displays **enough information for the user to match against the action they just performed**:

| Context | Value to the user | Limitations to know |
|---|---|---|
| **Service/application** | Distinguishes workplace portal, payment system, or other service | Name must come from a trusted source, not arbitrary caller input to spoof |
| **Account** | Distinguishes multiple accounts on the same phone | Do not expose excessive sensitive info on the lock screen |
| **Action type** | Sign-in, adding an authenticator, recovery, privilege elevation | Do not lump operations with different impacts under one generic label |
| **Time** | Match against the action just performed | Display in the right time zone and avoid confusion from delays |
| **Device/browser** | Spot unusual sign-in platforms | User-agent and device names can be untrusted or spoofed |
| **Approximate location/IP** | Extra signal when session comes from an unfamiliar region | VPNs, proxies, mobile networks, and IP databases skew location |
| **Matching challenge** | Ties confirmation to the session the user actively opened | Requires proper number transfer and verifier validation |

Example of a clear prompt:

> **Sign-in request** for *HR Portal*, account ***@example.invalid*. Time 09:15, desktop browser, estimated location City X. **Only enter the number if you are signing in yourself.** If this isn't you, choose **I didn't request this**.

The values above are fictional examples. Do not print full email addresses, exact IPs, or sensitive activity details into notifications appearing on the **lock screen** where bystanders might see them.

### 5.1. Unfamiliar location is a hint, not absolute proof

IP geolocation can show a different country or city due to **corporate VPNs, mobile carriers, proxies, CDNs, or IP databases**. Conversely, an attacker in the same area can still sign in without authorization. Users should assess holistically: **Am I signing in? Right account and service? Does the action make sense?**

### 5.2. Context cannot make a fake push safe

A familiar app name and plausible location do not prove a request is legitimate. An attacker can strike while the user is working while impersonating support staff to make the request feel routine. **The most important rule remains never approving a request you did not actively initiate.**

## 6. Technical limits at the verifier: prevent uncontrolled spam

A well-designed system does not just add a matching number to the app; it also **prevents attackers from pressuring the user**.

| Control | Purpose | Design notes |
|---|---|---|
| **Push rate limiting** per account/authenticator | Prevents dozens of requests in a short span | Limit by time windows and detect multiple sources; avoid permanent account locks easily abused |
| **Anti-brute-force** and repeated-login detection | Stops password guessing, challenge guessing, or API abuse | Limits must hold even when new sessions/challenges are created |
| **Challenge expiration** | Prevents stale requests from being approved late | Synchronize state across components; prevent reuse |
| **Bind challenge to exact session and authenticator** | Prevents Session A's response from completing Session B | Prevent race conditions, replay, and wrong account/device |
| **Invalidate old request when creating new one**, per design | Reduces confusion from multiple pending requests | Do not let resend become a way to bypass attempt limits |
| **Deny/Report button** | Gives users a safe action on unfamiliar requests | Do not place right next to Approve where mis-taps happen; response must emit investigation signal |
| **Anomaly detection** | Spots multiple sources, repeated denials, odd login hours | Use signals as evaluation input; avoid automated verdicts lacking evidence |
| **Protect enrollment/recovery** | Stops attackers from swapping phones to bypass push | Risk-appropriate re-verification, notifications, and audit logs |

NIST SP 800-63B-4 states that verifiers sending pushes **should place reasonable limits on the rate or total number of notifications** since the last successful authentication. The standard does not prescribe one universal number for every service. **Actual thresholds must be based on threat model, usage frequency, and testing**, rather than claiming an arbitrary team example is a mandatory NIST figure.

### 6.1. Preventing duplicates and state races

If two requests receive the same response or are verified concurrently on two different verifiers, only **the exact pending session and unused challenge** may complete. Checking `approved = false` and updating later non-atomically creates race bugs. In distributed deployments, challenge state and marking **consumed** must be sufficiently consistent across processing nodes.

### 6.2. Illustrative detection rule

```text
IF an account has multiple denied/expired pushes in a short window
AND pushes continue to the same device or from multiple unfamiliar sessions
THEN throttle/stop sending pushes per policy, require additional checks,
     notify account owner via trusted channel, and emit monitoring alert.

Thresholds, windows, and responses are values the organization must test itself.
```

Do not configure *two denials lock the account permanently*: attackers can exploit that to cause **denial of service** for legitimate users. Combine rate reduction, source-level anti-repeat controls, safe recovery support, and continuous monitoring.

## 7. Safe user workflow when receiving notifications

### 7.1. When you are signing in yourself

1. Verify you are on the **exact website/app** you actively opened, not starting from an unexpected link.
2. Check the exact **account, service, and request type** in the authenticator app; location/device are only supplementary hints.
3. If number matching is present, **take the number from your own sign-in session** and enter it into the app—never a number sent by someone calling or texting you.
4. Approve only if **you just initiated the corresponding action**. If anything looks off, deny and inspect your sign-in path.

### 7.2. When you are not signing in at all

1. **Do not Approve, do not enter numbers**, even if notifications repeat or someone claiming to be helpdesk asks.
2. Choose **Deny/I didn't request this/Report** if supported, following organizational guidance.
3. Sign into your account page **using a trusted bookmark/address you navigate to yourself** to review sign-in history and open sessions, if safe.
4. Report to security/support via a **previously known channel**; do not call numbers or open links in suspicious messages.
5. If password exposure is suspected, change your password from a trusted device, check open sessions and registered authenticators; if account compromise is evidenced, request session revocation per procedure.

**An unexpected push does not automatically prove the password leaked**, because push-trigger conditions depend on service implementation. Still, it is serious enough for the user to **deny and report**; operations should investigate the concrete evidence.

### 7.3. When support staff ask to read a number or tap Approve

Do not comply. Legitimate support staff **never need** you to approve an unfamiliar sign-in or read an MFA challenge to "stop spam," "apply a security update," or "verify identity over the phone." Proactively contact official support channels to verify; if an organization has a special support procedure, it must be documented and separately protected, never relying on the user surrendering authentication authority.

## 8. Why does number matching not replace phishing-resistant methods?

| Method | Reduces mindless approval? | Protocol-level phishing/relay resistance? | Assessment |
|---|---|---|---|
| Push **Approve/Deny** | Low | No | Vulnerable to MFA fatigue |
| Push + **number entry matching** | Better | **No** | Reduces push bombing, but attacker can guide victim to transfer number |
| Push + app/location context | Better if user reads carefully | **No** | Context helps spot anomalies, does not bind origin |
| Manual TOTP entry | No push to spam, but still manual code transfer | **No** | Avoids push fatigue, still vulnerable to real-time phishing |
| **WebAuthn/FIDO2** properly configured | Does not use typical Approve push flow | **Yes** | Challenge verified against exact verifier/RP ID, mitigating AiTM phishing |

Under NIST SP 800-63B-4, **AAL2 must offer a phishing-resistant option**, though whether users must use it in every AAL2 session depends on standard requirements for each group and organizational policy. **AAL3 mandates a phishing-resistant method** alongside non-exportable key and authenticator requirements. Therefore, number matching should not be promoted as automatically achieving AAL3 or replacing FIDO2 where policy mandates phishing resistance.

To reduce cookie theft after MFA completes, you also need session protection, unknown-device detection, and re-authentication/step-up for sensitive actions. **MFA at login does not automatically neutralize a stolen session.**

## 9. Operational scenarios and handling

### Scenario A — Ten push notifications at midnight

An employee is not signing in, yet their phone buzzes continuously. They deny several times, then wonder if approving once will make the alerts stop.

**Right approach:** do not approve; use the report button or contact official security channels. The verifier must rate-limit requests, track source/sessions, and verify whether the primary credential shows signs of exposure. Never solve this by letting the user turn off account-wide protection.

### Scenario B — Caller reads a number matching the notification

Someone claiming to be IT says: *Enter 123456 to confirm your account has been fixed.* The user has no primary sign-in session open.

**Right approach:** do not enter it. **Knowing a challenge number does not prove the caller has authority**; that number can come from a session the attacker initiated. Only transfer numbers from a session you started yourself on a trusted service.

### Scenario C — Push location shows another city

A user signs in over corporate VPN, and the notification shows a different city. No other suspicious signals appear.

**Right approach:** check the app name, account, action, timestamp, and open sign-in session together. Approximate location **does not decide alone**. If things still do not match or you are unsure, deny and retry through a trusted path.

### Scenario D — Approval tapped before realizing it was unfamiliar

A user tapped Approve before realizing they were not signing in.

**Right approach:** report the incident immediately via official channels, prioritize revoking suspicious sessions, rotate exposed credentials, and inspect authenticator and permission changes. Do not just change the password and assume all compromised sessions automatically terminate.

## 10. User experience and accessibility

Good security measures must make it **easy for users to recognize and reject requests**, without introducing new mis-tap errors.

- **Approve** and **Deny/Report** buttons must be distinguished by text, layout, and state—not color alone; avoid making Approve overly prominent in a way that invites accidental taps.
- Matching numbers and context must be readable by **screen readers**, clear at appropriate font sizes/zoom, and operable via keyboard or assistive tools on supported devices.
- Do not make the number-entry timeout so short that users rush or guess. **Security timeouts remain necessary**, so UX must support cleanly restarting upon expiration.
- If the same phone is both the login channel and push receiver, design a smooth path back to check the number without forcing users to memorize unnecessary information.
- When offline, missing pushes, or unable to use a phone, provide a **registered backup authenticator of sufficient assurance** or a controlled recovery process. Never offer instant "turn off MFA" shortcuts.
- Reduce *notification fatigue* with service-side rate limiting rather than putting all responsibility on users carefully reading every alert.

In real deployments, some **same-device login-and-approval** flows replace number display with another UI. That **does not mean every Approve/Deny flow equals number matching or meets NIST**; verify each vendor's/version's protocol and exceptions before making compliance claims.

## 11. Deployment checklist for operations teams

| Item to verify | Evidence to retain |
|---|---|
| App authenticates over protected secondary channel bound to device/account | Authenticator config, tested enrollment flow |
| Number matching is **challenge transfer from primary session**, not just confirming two numbers match | Flow docs, tests with pushes lacking a primary session |
| Challenges are random, sufficiently strong, time-limited, and single-use | Verifier design, replay/race tests, and session controls |
| Push spam limits and multi-denial detection | Rate-limit policy, event logs, and justified alert thresholds |
| Trusted context with controlled display | App, timestamp, location/IP tests, and lock-screen data protection |
| Deny and anomaly-reporting buttons | User guidance, response runbook, audit |
| **Phishing-resistant** option available where required | WebAuthn/FIDO2 tests, AAL/key conditions per applicable standard |
| Recovery and adding new devices do not bypass MFA | Verification/revocation workflows, authenticator-change alerts |
| Plan for lost phone, push gateway outage, or IdP disruption | Drills, sufficiently strong backup authenticators, support runbook |
| Accessibility compliance | Keyboard, screen reader, timeout, and error-message testing |

### 11.1. Metrics to detect MFA fatigue

Track **pushes per account per time window**, denial/expiration rates, parallel requests, transitions from repeated denials to a single approval, sessions from unfamiliar devices/networks, and authenticator changes right after abnormal logins. Keep logs within privacy limits, enabling investigation without printing challenge numbers, secrets, or unnecessary personal data.

Do not treat a single metric as a verdict: multiple denials can happen when a user tries signing in on poor connectivity. Combine observation, investigation, and risk-proportional response.

## 12. Exercises and self-assessment questions

### Exercise 1 — Identifying MFA fatigue

An account receives 25 pushes in a few minutes while the owner is asleep. The user taps Approve on the 24th attempt. Describe flaws on both the user **and** system sides; list at least three controls that must be enforced at the verifier.

**Suggested answer:** the user approved a request they did not initiate; the verifier failed to adequately rate-limit frequency and failed to enforce active linkage with the sign-in session. Need rate limiting, number-transfer challenges, anomaly monitoring, and deny/report paths.

### Exercise 2 — Comparing two matching styles

Design A shows two identical numbers and asks the user to tap *Yes*. Design B shows a challenge on the sign-in session and requires typing it into the authenticator app. Which meets NIST 2025's **secret transfer between channels**? Why?

**Answer:** B. Design A still permits mindless confirmation; B requires the user to hold info from the active session they are operating. Design B must still satisfy other requirements like sufficient secret strength, authenticated channel, timeouts, and anti-replay.

### Exercise 3 — How trustworthy is location context?

A user logs in over VPN; the MFA app displays a location in another region. Should the user deny **solely because the location differs**? List at least three details to check.

**Suggested answer:** do not decide solely on IP geolocation. Check whether you initiated the session, whether service/account/time match, and whether the matching number came from a trusted screen; when unsure, deny.

### Exercise 4 — Attacker reads number to victim

A caller claiming to be support asks the user to type the number they read aloud into the app. Why can number matching still be abused? What control fits better when the goal is **phishing/relay resistance**?

**Answer:** the attacker can read the challenge from their own session and trick the user into entering it. Number matching prevents blind taps, not cryptographic origin binding. Use properly implemented WebAuthn/FIDO2 for phishing resistance, alongside user education on spotting unexpected requests.

### Exercise 5 — How to respond after accidental Approve

An employee just approved an unfamiliar request and realized they were not signing in. Order the response steps: reporting, blocking sessions, checking credentials and authenticators, investigating permission changes, and notifying affected parties when needed. Why is changing the password alone insufficient?

**Answer:** an already-opened session may remain active even after a password change, depending on the system. Perform IdP session/revocation handling, assess impact, and preserve evidence to prevent recurrence.

## 13. Decision summary

**MFA fatigue** exploits overwhelming a user with approval prompts for a session **they did not initiate**. **Number matching** increases deliberate participation by transferring a challenge from the primary channel to the app; **context** helps users evaluate which service and action the request belongs to. Both must be combined with **push rate limits, anti-replay, enrollment/recovery protection, and incident response**.

Do not equate these improvements with **phishing-resistant MFA**. When threat models or policies require phishing resistance, choose cryptographic methods bound to the exact verifier, such as compliant WebAuthn/FIDO2, instead of merely upgrading from an Approve button to digit entry.

## Official references

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): out-of-band authenticators/verifiers, secret transfer between channels, push limits, timeouts, and anti-replay; AAL requirements.
- [CISA — Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf): explains MFA fatigue/push bombing, positioning number matching as risk reduction while migrating to phishing-resistant MFA.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/2023-01/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): distinguishes push, OTP, and phishing-resistant methods.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): challenge-response push, rate limits, anomaly monitoring, and preventing MFA bypass.
- [Microsoft Learn — How number matching works in Authenticator](https://learn.microsoft.com/en-us/entra/identity/authentication/how-to-mfa-number-match): product example of number matching, including same-device behavioral differences.
- [Microsoft Learn — Additional context in Authenticator notifications](https://learn.microsoft.com/en-us/entra/identity/authentication/how-to-mfa-additional-context): app names, approximate locations, and combining with number matching.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility, operability, and authentication principles.
