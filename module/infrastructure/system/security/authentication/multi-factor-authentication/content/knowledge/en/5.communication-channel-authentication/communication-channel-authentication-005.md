# Out-of-Band Authentication and Practical Channel Independence

A service asks the user to enter a password in a browser, then sends a code to a phone or requests approval in an authenticator app. This design is commonly called **out-of-band authentication (OOB)**. The idea is that an attacker controlling the primary sign-in flow does not necessarily control the **second channel**. Yet if a code sent via email is open in the same browser, text messages sync to a compromised computer, or support easily changes the receiving phone number, independence may exist only on paper.

This lesson belongs to the **Communication Channel Authentication** chapter on **general multi-factor authentication (MFA) security**, not tied to any programming language or specific product. The focus is distinguishing a **separate transmission channel** from a **separate physical device**, assessing practical independence, and designing a verifiable OOB flow.

> **Key idea:** Two screens, two apps, or two messages do not automatically create two secure channels. You must examine who controls each channel, how the second device is authenticated, user participation requirements, session binding, and replacement/recovery paths.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain **primary channel**, **secondary channel**, **out-of-band authenticator**, and **verifier**.
- Distinguish OOB from MFA, TOTP, two-step verification, and passwordless.
- Identify **secondary → primary** and **primary → secondary** code-transfer flows.
- Understand why two channels can reside on **the same phone** while still remaining separated in protocol and control.
- Evaluate SMS, voice calls, email, push, and authenticator apps on their ability to prove device control.
- Analyze threats including **SIM swap, mailbox takeover, phishing relay, push fatigue, session hijacking, and recovery bypass**.
- Identify verifier controls that must be enforced: **session binding, random code generation, expiration, anti-replay, attempt limits, and push rate limits**.
- Design enrollment, change, and revocation workflows for the secondary channel without creating a "backdoor."
- Write test cases and checklists to measure **practical independence**, not just whether an OTP was delivered.

## 2. What is out-of-band authentication really?

In an OOB model, the user has a **primary authentication flow** and an **authenticator with a separate communication channel to the verifier**:

- **Primary channel:** where the user initiates sign-in, such as a browser talking to the service.
- **Secondary/out-of-band channel:** a distinct communication path used by the verifier to reach the authenticator linked to the account.
- **Out-of-band authenticator:** a device/app controlled by the user that can be identified by the verifier via a registered mechanism.
- **Short-lived OOB secret:** a random value bound to a specific authentication turn, proving user participation across the two channels.

**Under NIST SP 800-63B-4 (2025)**, an OOB authenticator must communicate with the verifier over a **separate channel** and have a mechanism to authenticate itself to the verifier. That channel **may terminate on the same physical device** as the primary channel provided the device does not automatically leak information between the two channels without user participation.

An SMS sent to a registered number generally falls under OOB authentication over telephone networks, though with security restrictions. **Email is not permitted as an OOB authentication channel under NIST SP 800-63B-4**; email for address verification or account recovery serves different purposes and does not carry the same assurance. Source: [NIST SP 800-63B-4, Section 3.1.3](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-devices).

### OOB does not equal MFA

An OOB authenticator typically provides evidence of **device possession/control**. Combined with a password—a *something you know* factor—it can form MFA. However, **a single OOB authenticator alone** does not become multi-factor simply because two transmission paths exist. Conversely, **offline-generated TOTP** is a different possession OTP mechanism; it does not necessarily establish a **second channel between verifier and authenticator** during each authentication turn, so it is not automatically termed OOB under the definition above.

## 3. Two ways to transfer secrets between channels

An OOB flow can be designed according to the direction a short-lived secret travels.

### Type A: Secondary channel → primary channel

1. The user starts sign-in in the browser.
2. The verifier generates a fresh random secret bound to the pending session.
3. The secret is sent to the **registered authenticator** over the secondary channel.
4. The user **reads the code on the authenticator** and enters it into the browser.
5. The verifier validates the code, session, expiration, attempt count, and unused status.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Browser (primary)
    participant V as Verifier
    participant A as Authenticator (secondary)
    U->>P: Start sign-in
    P->>V: Request authentication
    V-->>A: Short-lived code on secondary channel
    A-->>U: Display code
    U->>P: Enter received code
    P->>V: Code + pending session
    V-->>P: Authentication result
```

**Example:** password on a computer + SMS code to a registered phone number. This mechanism is stronger than a password alone, yet an attacker can still trick the user into entering the code on a fake site.

### Type B: Primary channel → secondary channel

1. The verifier generates a fresh secret and displays it on the sign-in screen.
2. The user **transfers the secret from the primary screen to the authenticator**, such as typing a number or scanning a QR containing a short-lived challenge.
3. The authenticator sends the secret back to the verifier **over the authenticated secondary channel**, along with session context.
4. The verifier matches and accepts only the exact transaction.

This is **transferring a challenge to an account-linked app**; it is not a QR used to **provision a long-term TOTP seed**. Both may be QR codes, yet their contents, purpose, and secret lifecycles differ.

> Under NIST SP 800-63B-4, merely **displaying the same number on two screens and tapping "Agree"** is no longer an accepted OOB method under this specification. The workflow must involve **actual transfer of a secret between channels** to bind the action to the session. This is a crucial distinction between number matching with code transfer and a simple compare-and-approve screen. See [NIST, Out-of-Band Authenticators/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-authenticators).

## 4. "Independence" has multiple layers, not just two devices

At least six dimensions must be assessed:

| Independence dimension | Question to ask | Example of missing independence |
|---|---|---|
| **Transmission channel** | Does the verifier have a genuinely separate, protected secondary path? | Website displays the "MFA code" inside the same session without an authenticator |
| **Authenticator identity** | Does the secondary channel authenticate the registered device/credential? | Trusting an email/ID sent up by the client |
| **Control** | Can someone holding the password/primary session automatically reach the secondary channel? | OTP email is already signed in inside the compromised browser |
| **Device and runtime environment** | Can one flaw on a device compromise both channels? | Malware on the phone both reads SMS and controls the browser |
| **Administration and recovery** | Can the secondary channel be changed via a path weaker than MFA policy? | Help desk changes phone number using only date of birth |
| **Transaction binding** | Is the code or approval bound to the current sign-in request? | Generic Approve prompt with no matching challenge |

**Channel independence is a technical property; risk independence is a conclusion from the threat model.** Two physically separate devices may still share dependence on the same cloud account, recovery mailbox, or IdP administrator. Conversely, two apps on the same phone **can** use two separately authenticated channels, though resilience if the entire phone is compromised will be lower than having a truly independent device.

## 5. Same device: when is it still considered out-of-band?

**Scenario:** a user opens a website on their phone and receives an authentication prompt in an app on that very same phone.

You cannot conclude "not OOB" solely because a second device is absent. Verify that:

- The secondary app **is properly registered/bound to the account** and authenticates to the verifier using a standard-accepted credential or mechanism.
- Communication with the verifier uses a separate, protected channel; it does not just take data from the webpage and return an "approved" flag.
- Secret transfer requires **user action** per an approved flow; data does not silently pass from the secondary channel to the primary channel.
- App/OS policies prevent one process from freely reading all data of the other.
- The verifier binds the result to the **right session, account, and challenge**.

**Residual risk:** a phone infected with malware or compromised at a high privilege level can affect both the browser and authenticator, or abuse the authenticated session. **Two logical channels are not equivalent to two independent hardware environments.**

### Does OTP autofill break independence?

You cannot judge solely from the feature name "autofill." Check **whether user participation/consent is required**, through what permissions data is exchanged, and whether the mechanism complies with current OOB policy. An app flow that could leak codes to another page without user interaction is a sign requiring close investigation. For high assurance, prioritize cryptographic binding like WebAuthn rather than relying on automatic code transfer.

## 6. SMS and voice: conditional out-of-band channels, not inherently strong

SMS or calls over the public switched telephone network (PSTN) can deliver short-lived secrets to a registered number. However, NIST classifies PSTN use for OOB as a **restricted authenticator**, requiring specific controls and alternatives under the applicable standard.

### Primary attack surface

- **SIM swap**: the phone number is transferred to a SIM/eSIM controlled by someone else.
- **Number porting or subscriber transfer**: the same number is not guaranteed to stay with the same person.
- **Lost or compromised phone, or lock screen displaying codes**.
- **Messages synced or forwarded** to another device/account.
- Real-time phishing: user types the OTP into a fake page, attacker uses it immediately.
- Telecom service quality: signal loss, roaming, message filtering, and delays.

### Operational requirements to note

- Numbers must be **pre-registered**, and changing a number must be treated as **enrolling a new authenticator**, not a simple profile update.
- Evaluate signals of **SIM change, number porting, device change, and anomalous behavior** when lawful data is available.
- Provide **alternative authentication options** for users who cannot receive SMS/voice.
- Keep message content to what is necessary; never include passwords, session tokens, or sensitive personal data.
- Codes must expire, be single-use, attempt-limited, and transaction-bound.
- For privileged accounts or high requirements, prioritize **phishing-resistant** methods instead of relying solely on SMS.

**An SMS merely reaching the right number does not prove the person holding that number is the registered account owner.** This is the difference between **delivery capability** and **assurance of identity control**.

## 7. Email and messaging apps: classify by proper purpose

A website sending a code to email might call it "a code on another channel," yet under **NIST SP 800-63B-4**, **email must not be used as an OOB authenticator**. Reasons include: a mailbox may be protected only by a password, mail can be intercepted/redirected, and email does not prove control of a distinct authenticator identified per OOB requirements.

This **does not mean email is banned for all functions**. Address verification codes or notifications/codes for a **separate recovery workflow** serve distinct purposes and must be evaluated under that workflow's rules. Do not call them "NIST-compliant OOB MFA" simply because a code was sent via email.

For messaging apps or VoIP, the app's name is **not enough** to decide OOB compliance. Check:

- Is the channel **protected and is the authenticator identified** via standard-required mechanisms?
- Do messages sync across multiple devices or web sessions that an attacker may have compromised?
- How is the messaging account recovered/changed?
- Is the provider a **trusted intermediary that both sides authenticate** or merely a passive inbox receiving codes?
- Are secrets bound to transactions, replay-protected, and attempt-limited?

**Do not automatically classify all end-to-end encrypted messaging as valid OOB.** Transport/message encryption solves part of the risk, not whether the receiving device belongs to the person signing in.

## 8. Push authentication: separating notification from authenticated decision

Push is convenient because an app can display a prompt right as the user signs in. However, a bare "Do you want to sign in? [Allow]" prompt is prone to **MFA fatigue/push bombing**: an attacker triggers repeated requests until the user mis-taps or is tricked into approving.

A good OOB push flow needs to:

1. Send the request to a **bound** authenticator with a cryptographic identity or accepted mechanism.
2. Require the user to **transfer a secret from the primary channel to the secondary channel** per current OOB protocol, instead of tapping Yes/No without linkage.
3. Display enough context for the user to tell **whether they initiated the sign-in**.
4. Rate-limit push count and frequency, and allow denying/reporting.
5. Bind the approval to a **specific pending request**, rejecting late or reused results.

**Number matching** has multiple implementations. **Typing a number shown on the primary channel into the secondary app** is a form of secret transfer. **Merely looking at two screens with the same number and tapping Approve** does not meet NIST SP 800-63B-4's secret-transfer requirement. Do not equate a product label "number matching" with detailed compliance proof.

### Why is it still not phishing-resistant?

Even when push uses code transfer and two independent channels, an attacker running a phishing site **can lure the user into transferring the exact challenge for a session the attacker opened on the real service**. Therefore, **OOB in general is not phishing-resistant authentication**. Where phishing resistance is required, consider **FIDO2/WebAuthn/passkeys** where the verifier properly validates origin/RP ID, keys, and user verification when policy requires.

## 9. Risk map: formal independence vs. substantive independence

| Scenario | Looks like two channels? | Practical assessment |
|---|---|---|
| Login on laptop, SMS to registered phone | Yes | Has secondary PSTN channel, but exposed to SIM swap and phishing; restricted under NIST |
| Login on laptop, code in email also open on laptop | Two interfaces | **Not OOB authentication under NIST** |
| Login and authenticator app on same phone, two separate connections, app bound individually | Yes | **Can be OOB** if channel and participation conditions hold; same device is a shared risk |
| Browser on computer, push app on phone, tap "Approve" only | Yes | Channel separation alone is insufficient; lacks secret transfer and prone to push fatigue |
| Browser shows challenge, user types into bound app and app responds | Yes | Can satisfy OOB flow with verifier and enrollment controls |
| Login and SMS both auto-displayed on a compromised machine | Superficially yes | **Practical independence undermined** by a single point of compromise |
| Read TOTP code from offline app and type into website | Two apps | This is an **OTP authenticator**, not automatically OOB with a secondary channel to the verifier |
| Passkey signs challenge for the right RP | No "code over second channel" needed | Different cryptographic authentication, capable of phishing resistance under WebAuthn |

**Assessment note:** "Can be OOB" means you must verify how the authenticator is bound, channel protection, secret transfer, and server verification; you cannot conclude from UI screenshots alone.

## 10. Binding results to the right session and right person

A valid OOB code must not become a master ticket for any pending sign-in. The verifier must bind the challenge to:

- The **account** being authenticated.
- The **registered authenticator** and allowed method.
- A **specific session/authentication request**, not all open sessions.
- **Purpose**: sign-in, adding a device, or re-authenticating before a sensitive action.
- **Short expiration and used/unused state**.

```text
REQUEST_CREATED
   |
   | Verifier generates challenge and sends/displays on right channel
   v
WAITING_FOR_OOB
   | \
   |  \-- expired / cancelled / attempt limit --> REJECTED
   |
   | Code returned from right channel + right transaction
   v
VERIFIED_ONCE
   |
   | Complete authentication policy
   v
SESSION_ISSUED
```

**Never accept a code from transaction A to approve transaction B.** For multi-server systems, marking "used" must be **atomic** so two concurrent requests cannot exploit the same secret.

### Timing and attempt-limit requirements

Under NIST SP 800-63B-4 for OOB:

- An OOB transaction must become **invalid if not completed within 10 minutes**; implementations may choose a shorter timeout suited to context.
- Authentication secrets must be generated by an approved random generator with **at least six decimal digits or equivalent strength**.
- Secrets must be **accepted only once** within the validity period.
- If the secret has **under 64 bits of entropy**, the verifier must **limit consecutive failed authentication attempts** per policy.
- **Requesting a new code must not reset the failed-attempt counter** for the account.
- For push, there must be rate or total notification controls to limit user harassment.

These are requirements **for the OOB flow referenced in the standard**, not rules applying verbatim to every OTP type or other authentication protocol. Direct reference: [NIST SP 800-63B-4, Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-verifiers).

## 11. Secondary channel enrollment: the step that decides long-term independence

Even a well-protected push app is useless if someone else can **change the phone number, add a device, or swap authenticators** using only a compromised password.

Enrollment/binding workflows should:

1. **Verify the requester's current identity** and require appropriate step-up.
2. Create a **device-identifying credential/key** or record the OOB method per standard.
3. Establish the communication channel and **prove control** of the new authenticator.
4. Bind the authenticator record to the exact **account ID**, method type, timestamp, and status.
5. Verify a test challenge before activation.
6. Send notifications over an **already-trusted channel**, not solely the newly registered channel.
7. Let the user view the list and revoke untrusted devices/channels.

**Changing an SMS OTP phone number is not just updating contact info.** Under a policy using phone numbers as authenticators, it is **changing an authentication method** with consequences similar to adding a new key.

### Post-enrollment risks

- An app allowed to sync credentials across a personal account may open an extra recovery path.
- Lost devices may retain notifications, sessions, or credentials if unrevoked.
- Customer support holding reset privileges exceeding standard enrollment policy.
- Users unknowingly leaving **two numbers/devices** active.

**Practical independence must be evaluated across the entire lifecycle**, not only when sending a sign-in code.

## 12. Recovery, support, and MFA bypasses

The paths that most easily undermine OOB usually lie outside the login screen:

- **Help desk** changes phone numbers when callers provide public personal info.
- **Email recovery** suffices to turn off the OOB channel even when the mailbox is only password-protected.
- Legacy APIs allow login or changing authenticators without extra authentication.
- An old active session is allowed to add a new device without re-authentication.
- Employees leave the organization while old push channels/devices remain authorized.
- Keys are lost and support must choose between **locking out legitimate users** or **excessively lowering assurance**.

Controls typically needed: pre-registered backup methods, appropriate step-up, strict permissions for support staff, separate approvals for privileged accounts, change notifications, and auditable logs.

**Do not solve losing a secondary channel by silently dropping MFA.** Account recovery is a separate security process that must be modeled and tested.

## 13. OOB is still bounded by the login session

An attacker holding a **valid session cookie/token** can gain access without passing OOB again if the service does not require re-authentication.

Additional protective layers:

- Session/token management, lifetimes, and post-incident revocation capability.
- Protecting cookies and apps from XSS, CSRF, and authorization flaws.
- Re-authentication/step-up when adding factors, changing recovery channels, or performing sensitive actions.
- Monitoring anomalous activity without treating IP location as sole proof.
- Evaluating device/key token-binding mechanisms where appropriate.

**Having an independent OOB channel at sign-in does not automatically protect all post-sign-in activity.** These are two stages needing separate controls.

## 14. Process for evaluating an OOB implementation

Teams authorized to test a system can follow this sequence:

**Step 1 — Draw boundaries.** Explicitly list the primary browser/app, verifier, secondary authenticator, push/SMS intermediaries, IdP, and recovery system.

**Step 2 — Identify secondary channel identity.** By what key/credential is the device recognized, and how is it bound to the account? If it is only an email address, do not call it OOB under NIST.

**Step 3 — Trace secret transfer.** Which direction does the secret travel? Is user participation explicit? Are there unauthorized automatic transfers between the two channels?

**Step 4 — Cross-check shared risks.** Do both channels share the same device, cloud session, message-reading permissions, recovery account, help desk, or provider?

**Step 5 — Test the verifier.** Exact session/account/device binding, expiration, single-use, rate limiting, and concurrent request handling.

**Step 6 — Check bypass paths.** Adding devices, changing numbers, resetting MFA, trusted devices, legacy logins, IdP/SSO, and persistent sessions.

**Step 7 — Record evidence.** Test results, scope, owners, residual risk, and remediation plan.

### Short evaluation matrix template

| Component | Key decision question | Evidence to record |
|---|---|---|
| Secondary channel | Is it authenticated and separated from primary per standard? | Device authentication mechanism and connection protection |
| Independence | Can one compromise control both? | Common failure modes and residual risk |
| Session binding | Does it enforce the exact pending request? | Anti-cross-session-replay evidence |
| Human participation | Is a challenge genuinely transferred across both channels? | Flow diagram and UX test |
| OTP/PSTN | Are attempt/expiry limits enforced and SIM swap assessed? | Config + tests + alternative options |
| Lifecycle | How is the channel added/changed/removed/recovered? | Step-up workflow, alerts, audit |
| Phishing | Is it phishing-resistant or only password-theft resistant? | Accurate classification; FIDO roadmap if needed |

## 15. Safe test cases

Test only on **authorized test accounts/devices under your control**; do not send codes to others' numbers or mailboxes, and do not social-engineer real support staff.

| Test case | Expected result |
|---|---|
| Attacker has right password but lacks secondary authenticator | Sign-in policy does not complete |
| Expired OOB code | Rejected |
| Reuse an already accepted code | Rejected |
| Use Session A's code in Session B | Rejected |
| Submit multiple wrong codes, then request a new code | Failed-attempt counter is not improperly reset |
| Rapid push requests | Rate-limited; user can deny/report |
| Secondary app not bound to account | Cannot confirm transaction |
| Attempt silent secret transfer between two channels | Blocked or assessed as non-compliant with OOB model |
| Code sent via email labeled "NIST-compliant OOB" | Misclassified; design/claim must be corrected |
| SMS to recently SIM-swapped number | System considers risk signals and restriction policies where feasible |
| Change OTP phone number using weak session | Requires re-verification/enrollment protection |
| Only old session present when trying to add authenticator | Requires appropriate step-up |
| Revoke secondary device | Old device can no longer accept new requests |
| Revoke MFA while old session remains alive | Handled per session and authorization policy |
| Recover after losing device | Valid recovery path exists without arbitrary auth bypass |

Do not conclude "secure" just because one correct OTP was accepted. That only tests the **happy path**, not whether the secondary channel is independent or abusable.

## 16. Practical scenario: employee signs into internal system

**Context:** an employee enters a password on a laptop; a request is sent to an authenticator app on a phone. The laptop UI displays a short number to enter into the app. Once entered, the app sends the result over its registered channel back to the verifier.

**Analysis:**

1. **Positives:** two distinct channels, app has an account-bound credential, and the user transfers the challenge from primary to secondary.
2. **Residual risks:** compromised phone; phishing attacker luring the user into entering the number; stolen session post-login.
3. **Bypass paths:** support might reset devices using email or guessable HR data.
4. **Tests needed:** using another session's number, repeated requests, cancelling sessions, revoking device access, and changing numbers/devices without step-up.
5. **Viable upgrade:** for admin accounts, prioritize **phishing-resistant WebAuthn/passkeys** and lifecycle/session controls, rather than only changing the number-matching UI.

**Conclusion:** the flow can technically satisfy OOB when configured properly, yet **should not be marketed as immune to phishing or account takeover**.

## 17. Self-check exercises

**Q1.** A user opens the login page and mailbox in the same browser. The service sends an OTP via email. Is this NIST SP 800-63B-4 compliant OOB authentication?

**Answer:** No. Email must not be used as an OOB authenticator under that standard; additionally, having the mailbox in the same browser weakens practical independence.

**Q2.** Can a browser and a security app on **the same phone** participate in an OOB flow?

**Answer:** Potentially yes if the two channels are separated, the authenticator authenticates to the verifier, secrets are transferred only with user participation, and all other requirements are met. However, sharing the same device creates a single point of failure that must be risk-assessed.

**Q3.** A user sees 42 on a laptop, 42 on a phone, and taps Approve. Why is this insufficient under NIST 63B-4?

**Answer:** Simply seeing/comparing two numbers and tapping Yes/No does not meet the **secret transfer between channels** requirement in this NIST edition. A protocol genuinely binding the challenge to the OOB response is required.

**Q4.** With six-digit SMS OTP, an attacker takes over the phone number via SIM swap. Does the system still have two independent factors?

**Answer:** Control over the phone factor has been broken; two UI steps do not mean two factors remain independent against this attacker. Revoke/change methods per policy and review the incident.

**Q5.** OOB authentication succeeded, but the cookie is stolen. Does MFA prevent all subsequent access?

**Answer:** No. The OOB channel protects the authentication step; session cookies/tokens need protection, revocation, and step-up for sensitive actions.

## 18. Out-of-band channel design checklist

- [ ] Clearly defined **primary channel, secondary channel, verifier, and authenticator**.
- [ ] Mechanism exists to authenticate the **secondary authenticator to the verifier**, not just knowing a delivery address.
- [ ] Secondary channel is protected per protocol/policy, accounting for PSTN exceptions.
- [ ] Distinguished **same device** from **same channel** and evaluated single points of failure.
- [ ] Authentication outcome does not rely merely on vague Yes/No; implements **secret transfer between channels** per applicable standard edition.
- [ ] Codes/challenges are securely generated and bound to the right **account, authenticator, session, and purpose**.
- [ ] Enforces expiration, anti-replay, attempt limits, and atomic state updates.
- [ ] Generating a new code does not improperly clear failed-attempt history.
- [ ] Push is rate-limited; provides ways to deny and report unrequested prompts.
- [ ] Does not market email OTP as a NIST-compliant OOB authenticator.
- [ ] If using SMS/voice, recognizes **restricted** status, SIM swap/porting signals, and alternative methods.
- [ ] Changing numbers, replacing apps, and adding devices are treated as **binding a new authenticator** with step-up.
- [ ] Recovery/help-desk policies do not easily bypass MFA.
- [ ] Post-authentication session/token protection and revocation exist.
- [ ] Logging provides sufficient traceability without storing OTPs, keys, session tokens, or secret contents.
- [ ] Classifies OOB as **not inherently phishing-resistant**; prioritizes FIDO/WebAuthn when phishing resistance is needed.
- [ ] Tested happy path, replay, cross-session, wrong device, recovery, and revocation.
- [ ] Verified against the actually applicable **standard version** and retained test evidence.

## Takeaways

- **Out-of-band means a secondary communication channel with an authenticated authenticator**, not just adding a code-entry step.
- **Two channels may reside on one device**, but must be separated and must not leak data without user participation; sharing a device remains a shared risk.
- **SMS/voice have restrictions, and email must not be used for OOB authentication under NIST SP 800-63B-4.**
- **OOB requires binding challenges to transactions and transferring secrets between primary/secondary channels**; generic Approve taps or compare-and-Yes/No screens are insufficient under NIST 2025.
- **One-time codes must expire, have attempt limits, prevent replay**, and never be reused across sessions.
- **Enrollment, modification, recovery, and revocation of the secondary channel determine long-term independence.**
- **OOB does not inherently prevent phishing or session hijacking.** For high risk, consider WebAuthn, session protection, and access controls.

### References

- [NIST SP 800-63B-4 (07/2025) – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): sections **3.1.3 Out-of-Band Devices**, **3.1.3.1 Out-of-Band Authenticators**, **3.1.3.2 Out-of-Band Verifiers**, **3.1.3.3 Authentication Using the Public Switched Telephone Network**. This update supersedes earlier SP 800-63B versions.
- [NIST – Publication record for SP 800-63B-4](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): publication date and official version status.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, phishing, factor changes, and recovery.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): re-authentication controls and login risks.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): protecting sessions and tokens after authentication.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): comparing phishing-resistant cryptographic methods bound to RP/origin.

**Scope of application:** This lesson describes security principles and selected technical requirements from NIST SP 800-63B-4. When assessing actual compliance, verify **scope, assurance level, standard edition, and industry/organizational policies**; do not infer that any system using SMS or push meets OOB merely by having two screens.
