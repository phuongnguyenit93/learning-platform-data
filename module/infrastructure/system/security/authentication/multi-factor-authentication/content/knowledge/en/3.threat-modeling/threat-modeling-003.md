# Phishing, Authentication Relay, and Adversary-in-the-Middle (AiTM) Attacks

## 1. Lesson Objectives and Real-World Problem

**Multi-Factor Authentication (MFA)** ensures an account no longer relies on a password alone. However, not every MFA method defends against an attacker who **tricks a user into authenticating on a fake page and relays the proof in real time**. Other attacks target the **already-authenticated session** rather than trying to break an OTP algorithm.

For example: an employee receives an email asking them to "re-verify your work account," opens a link resembling the real login portal, and enters their password and TOTP code. The page says login succeeded. Minutes later, an attacker accesses the mailbox even though the employee still holds the phone generating OTPs. Why? The fake link may have proxied the real login process and captured a **reusable session cookie**.

This lesson belongs to the **Threat Modeling** chapter of the multi-factor authentication domain. It covers **general security** knowledge applicable to personal accounts, banking, email, cloud services, enterprise logins, and web applications, independent of programming language.

After this lesson, learners will be able to:

1. Distinguish **phishing**, **real-time authentication relay**, and **Adversary-in-the-Middle (AiTM)**.
2. Describe trust boundaries between the user, fake website, legitimate service, and login session.
3. Explain why password + SMS/TOTP/push **can still be phished** even though it is genuine MFA.
4. Understand why **FIDO2/WebAuthn/passkeys with proper origin checks** are considered phishing-resistant.
5. Identify evidence, mitigate risks, and respond when a login session is suspected of compromise.

> **Safety scope:** Diagrams and scenarios describe behavior strictly from a defensive perspective. Never build fake websites, set up session-stealing proxies, relay real OTPs, or test against anyone else's account. All examples are simulated.

## 2. Three Terms to Distinguish

| Term | Nature | Observable Example | Attacker Goal |
|---|---|---|---|
| **Phishing** | Using deceptive messages or fake interfaces to trick users into revealing data or taking actions | Fake support emails, QR codes, texts, or phone calls | Steal passwords, OTP codes, trick approvals, or open malicious links |
| **Authentication relay** | Forwarding proof/challenges/responses between a victim and a legitimate service while still valid | An OTP the victim just entered is immediately used against the real service | Complete authentication without knowing the underlying OTP-generation secret |
| **AiTM — Adversary-in-the-Middle** | Attacker sits on the **authentication interaction path**, acting as intermediary between user and service | A login page looks real while operating as a proxy to the legitimate service | Observe/relay credentials and, in some flows, capture authenticated session proof |

**Relationship among the terms:** Phishing is how you **lure the user**. Relay is a **technique for abusing authentication proof**. AiTM is the **intermediary position/architecture** that can perform relay, capture data, or obtain session results. One campaign may combine all three, yet they are **not synonymous**.

A fake page that only logs passwords without connecting to the real system is **credential-harvesting phishing**, not necessarily AiTM. Conversely, an intermediary on the auth path can relay challenges/responses without a phishing email—such as when an untrusted intermediary component is inserted into the access path. Describe **technical evidence** rather than lumping everything together as "hacking MFA."

### 2.1. How Does This Differ from the Term MitM?

**Man-in-the-Middle (MitM)** or **Machine-in-the-Middle** is the traditional name for an actor positioned between two communicating parties. **Adversary-in-the-Middle (AiTM)** emphasizes the attacker's adversarial role rather than gender or device type. In modern account security, "AiTM phishing" typically refers to **intermediary proxies in login flows**.

**AiTM phishing does not have to break TLS.** A user can have a valid HTTPS connection to the **attacker's domain**, while the intermediary opens a separate HTTPS connection to the legitimate service. Both legs are encrypted, yet **the user trusted the wrong endpoint**. Therefore, the browser padlock icon only confirms encryption to the currently open hostname; **it does not prove that hostname is the site you intended to sign in to**.

## 3. Threat Model: Assets, Actors, and Trust Boundaries

Before choosing defenses, identify what needs protection:

| Asset | Why It Matters | Consequence if Exposed or Abused |
|---|---|---|
| Password / passphrase | Knowledge factor; may be reused elsewhere if users are careless | Unauthorized login, credential-stuffing attempts elsewhere |
| TOTP/SMS OTP or auth responses | Short-lived proof that can be relayed immediately | Bypassing the MFA step if the service accepts the still-valid code |
| Private key in authenticator | Cryptographic proof of possession | Abuse if the authenticator/key is compromised or used unauthorized |
| Session cookie / access token | Grants session/resource access after authentication | **Session hijacking** without repeating all MFA steps |
| MFA enrollment/recovery flows | Allows attaching, replacing, or removing authenticators | Persistent account takeover by removing/adding factors |
| Application access rights | Email, data, transactions, admin privileges | Data leaks, privilege abuse, further phishing propagation |

### 3.1. Actors

- **Legitimate user:** owns an account and one or more enrolled authenticators.
- **Legitimate service / Identity Provider (IdP):** validates proof and issues sessions.
- **Attacker:** may control phishing messages, lookalike domains, and intermediary components; does not necessarily possess the password or TOTP seed beforehand.
- **Supporting infrastructure:** browsers, devices, DNS, email, SMS, corporate proxies, anti-malware software, and monitoring systems.

### 3.2. Three Boundaries Not to Conflate

1. **Website identity:** is the user interacting with the right service/origin?
2. **Authentication proof:** did the verifier receive valid proof from the authenticator bound to the account?
3. **Session usage rights:** who holds the issued cookie/token and is that token bound to a device/channel?

An application can validate MFA flawlessly yet still fail at **boundary 1** if the user is tricked into relaying a code, or at **boundary 3** if cookies can be copied and replayed. That is why counting factors is an incomplete measure of login security.

### 3.3. Conceptual Attack Goal Tree

```mermaid
flowchart TD
    A[Gain account access] --> B[Steal credentials]
    A --> C[Relay authentication proof]
    A --> D[Hijack or abuse session]
    A --> E[Exploit recovery workflow]
    B --> F[Fake page / phishing message]
    C --> G[Relayable OTP, push, or flow]
    D --> H[Reusable session token]
    E --> I[Unauthorized authenticator add / reset]
```

These paths **differ in evidence and defenses**. Do not default to calling every account incident "leaked password" or "broken MFA."

## 4. Three Conceptual Attack Scenarios

### Scenario A — Password-Only Phishing

A user opens a fake page and enters username/password. The fake page may return an error or redirect to the real service, without **relaying the login in real time**. The attacker gets a password, but if the account requires independent MFA with no bypass, the password alone may be **insufficient** to sign in.

MFA reduces risk in this scenario. Still, the exposed password must be rotated and investigated because it may have been reused on other accounts.

### Scenario B — Real-Time OTP Relay

After entering their password on the fake page, the user is prompted for an OTP code. An intermediary flow passes the real service's challenge or OTP prompt to the user, then submits the returned code while it remains valid.

```mermaid
sequenceDiagram
    actor U as User
    participant P as Fake interface
    participant S as Real service
    U->>P: Enter login credentials
    P->>S: Relay authentication data
    S-->>P: Request OTP step
    P-->>U: Display OTP prompt
    U->>P: Enter currently valid code
    P->>S: Relay OTP proof
    S-->>P: Authentication result per policy
```

Key point: the attacker **never needs the long-term TOTP seed** if the victim supplies fresh output on cue. Short code lengths and 30-second lifetimes do not stop **immediate** relay. The real service may log "MFA succeeded," yet that log does not prove the user interacted directly with the authentic website.

### Scenario C — AiTM Phishing and Session Hijacking

A fake interface proxies the login process. When the flow and implementation permit, after the user completes password and MFA, the real service issues a **session cookie or token**. The intermediary can access that token, and the attacker can attempt to reuse it to continue the session.

```mermaid
sequenceDiagram
    actor U as User
    participant M as AiTM intermediary
    participant V as Real service / IdP
    U->>M: Open fake page and authenticate
    M->>V: Relay login flow
    V-->>M: Post-authentication response
    Note over M,V: Some flows issue copyable session credentials
    M-->>U: Return page content/response
    M-->>V: Attacker tries using captured session credential
```

**Important condition:** Not every protocol, cookie, or token can be captured and replayed this way. Success depends on how proof is bound to the website, session policies, token copy-resistance, and whether the intermediary actually sees a reusable session value. This example illustrates a **common risk**, not a claim that every MFA login suffers session hijacking.

### Quick Comparison

| Characteristic | Password Phishing | OTP Relay | Session-Hijacking AiTM |
|---|---|---|---|
| Real-time required? | Not necessarily | **Usually yes** | Usually yes during auth flow |
| Primary target | Password | Password and OTP/approval output | Auth response or session credential |
| Can TOTP MFA limit it? | Yes, when password isn't enough | Can be bypassed if code is relayed | Auth can succeed then session is lost |
| Investigation focus | Password leak/reuse | Anomalous login and MFA events | Session issuance, reuse, token revocation, device/IP |

## 5. Why Can HTTPS and MFA Both "Succeed" While an Account Is Still Compromised?

In a direct connection, the user's browser validates the HTTPS certificate against the **hostname in the address bar**. In AiTM via a fake site, the hostname may be a lookalike domain **different** from the legitimate hostname. An attacker can obtain a valid TLS certificate for **their own domain**.

Therefore:

- **Valid TLS** proves an encrypted connection to the accessed hostname, not that the hostname belongs to the real provider.
- **MFA success** proves the verifier accepted valid proof, not that the user identified the genuine login page.
- **An issued session** does not automatically resist token copying or replay.

A screen showing a padlock, accurate branding, and an OTP accepted by the real service **can still be a proxied experience**. Defenses must go beyond "add another code" or "just use HTTPS."

## 6. Which MFA Method Counteracts Which Threat?

| Authentication Method | Reduces Impact of Leaked Password? | Resists Real-Time Phishing? | What to Understand |
|---|---|---|---|
| Password only or password + PIN | No independent possession factor | **No** | Two knowledge secrets do not create MFA |
| Password + SMS OTP | **Yes**, if attacker has only password | **No** | SMS can be relayed, intercepted, or hijacked via SIM swap |
| Password + TOTP app | **Yes** | **No** | One-time codes can still be used immediately on the real service |
| Password + hardware HOTP/TOTP token | **Yes** | **No** if typed codes can be relayed | Keeping seed in hardware prevents seed theft, not website-context spoofing |
| Password + standard push approval | **Yes**, depending on confirmation | **Not by default** | Risks push fatigue and wrong approvals; number matching does not bind origin |
| FIDO2/WebAuthn security key or passkey | **Can**, per auth policy | **Yes** with proper WebAuthn origin/RP ID checks | Signature binds to real service, not an OTP typed on arbitrary pages |
| Smart card/PKI via proper mutual auth protocol | **Can** | **Can**, depending on protocol and channel binding | Not all "certificate logins" behave identically |

**Note:** This table evaluates a *specific phishing/relay threat class*, not an absolute ranking of every method. Even a phishing-resistant method can be affected by endpoint malware, identity-system admin compromise, weak recovery workflows, or session tokens stolen via **another path**.

### 6.1. "Strong MFA" Does Not Mean "Phishing-Resistant MFA"

Password + TOTP genuinely uses two different factors and **helps significantly** when a password alone leaks. Yet if a user enters both password and OTP into a spoofed site, both factors can be **relayed together**.

By contrast, a phishing-resistant mechanism must cryptographically bind authentication proof to the **specific destination service or authentication channel**. Knowing "the code was right" is not enough: the verifier must have evidence that the proof **was generated for the true recipient**.

### 6.2. Why Is FIDO2/WebAuthn Different from OTP?

With WebAuthn/passkeys, the authenticator uses a private key to sign a challenge. The browser and verifier check properties tied to **origin** and **relying party identifier (RP ID)**. When properly implemented, a page on an attacker's domain cannot simply obtain a signature valid for the real domain and relay it like an OTP.

```text
Standard OTP:
  User reads code -> types into form -> code can be relayed

Proper WebAuthn flow:
  Browser validates origin/RP ID
  Authenticator signs challenge scoped to service context
  Verifier validates origin, RP ID, challenge, and signature
```

**Two important notes:**

1. **User presence** (touching a key) differs from **user verification** (local PIN/biometric check). For one authenticator to satisfy MFA requirements, verify the actual policy and verified flags rather than assuming a "passkey" label suffices.
2. Phishing-resistant authentication does not turn **every session cookie** into a device-bound token. If an issued session is stolen via malware, a malicious extension, or another flaw, session protection and revocation are still needed.

### 6.3. Are Number Matching, CAPTCHA, and IP Checks Enough?

- **Number matching** reduces accidental push approvals or prompt fatigue, but does not create **origin binding**.
- **CAPTCHA** mainly distinguishes certain automated interactions; it is not an MFA factor.
- **Unfamiliar IP/geolocation** can raise risk scores and trigger checks, but does not prove the user owns an authenticator.
- **Simply enabling HTTPS** does not solve the case where a user visits an **encrypted fake domain**.

Additional measures remain useful when layered appropriately, but should never be marketed as equivalent to phishing-resistant WebAuthn.

## 7. Session Hijacking Is a Separate Post-MFA Threat

Login sessions are typically maintained using **session cookies** or **access tokens**. Many systems use bearer tokens: **anyone holding a valid token can make requests within the token's scope**. Since MFA already completed at login, the server does not ask the token holder for a TOTP code on every request.

### 7.1. Why Can Token Reuse Bypass OTP Prompts?

Normal workflow:

```text
User -> password/MFA -> verifier -> issue session -> send requests with session
```

Once an attacker obtains a reusable session token through an unauthorized path, subsequent checks evaluate **session validity**, not **initial MFA**. Suspected session hijacking must therefore be investigated separately from suspected password exposure.

**Not all tokens are replayable everywhere.** Some systems bind tokens to keys/devices/channels, enforce short lifetimes, detect replay, or require reauthentication for sensitive actions. Effectiveness depends on the exact system, not on calling something a "cookie" or "JWT."

### 7.2. Useful Session Controls That Are Not Silver Bullets

| Control | Risk Reduced | Limitation to Remember |
|---|---|---|
| `Secure` cookie flag | Prevents sending cookies over unencrypted HTTP where supported | Does not stop an intermediary on a fake domain from holding a valid session |
| `HttpOnly` cookie flag | Reduces page scripts' ability to read cookies | Does not prevent token exposure via proxies, malware, or other infrastructure |
| `SameSite` and CSRF protection | Reduces some unintended cross-site cookie submissions | Not a complete defense against AiTM or session hijacking |
| Session lifetime, idle timeout | Limits how long a token remains useful | Session can still be abused before expiration |
| Session/token revocation | Cuts off continued use of suspected compromised tokens | Must revoke the right session, all devices, and linked refresh tokens per design |
| Reauthentication for sensitive actions | Demands fresh proof before changing email, adding MFA, or transferring funds | Must avoid reauth methods that can be relayed like the initial login |
| Key/device-bound sessions where feasible | Reduces value of merely copied tokens | Requires protocol, client, and verifier support; not available everywhere |
| Contextual session/risk monitoring | Improves detection of anomalous reuse | IP/geolocation are uncertain signals and can produce false positives |

**Distinguish protecting cookies in the browser from protecting tokens in transit.** `HttpOnly` helps reduce certain JavaScript cookie-theft paths, but does not disable an intermediary proxy that already obtained a session. Identify the **exact token-exposure path** before choosing controls.

## 8. Hypothetical Scenario: Employee Receives an "Urgent Notice"

A company uses password + TOTP for email login. An employee gets a message: "Your account will be locked unless verified today," with a link visually resembling the corporate portal.

### Hypothetical Timeline

1. **09:10** — Employee receives an out-of-band email urging immediate action on a link.
2. **09:12** — Employee sees a familiar UI and logo; glances superficially at the address bar.
3. **09:13** — Employee enters password and TOTP; the legitimate service logs a successful MFA event.
4. **09:14** — Monitoring records a new session in an unusual access context; the employee did not open the app from there.
5. **09:17** — Unusual account activity occurs, such as bulk data reads or creating an email forwarding rule.

This is a **simulated scenario**, not a report on a specific real-world incident. One possibility is that AiTM relayed the auth flow and hijacked the session; other possibilities include endpoint malware, prior account compromise, or a misunderstood legitimate event. **Never conclude root cause from a strange IP address alone.**

### Threat-Model Analysis

| Question | Assessment to Verify |
|---|---|
| Which assets are at risk? | Password, login session, email data, and account settings control |
| Likely entry point? | Phishing link and login page with mismatched hostname |
| Did MFA work? | It may have **worked as designed**, yet output was relayed or session leaked post-auth |
| Notable indicators? | Visited URL, IdP sign-in logs, MFA events, session issuance, unusual sensitive actions |
| Immediate priority? | Report incident; per policy, revoke sessions/tokens, secure account and device, preserve evidence |
| Long-term solution? | Phishing-resistant MFA, recovery protection, session controls, reducing fake-email effectiveness |

### Lesson from the Scenario

**"The employee entered the right TOTP code" does not contradict "the account was compromised."** MFA and the user choosing the right website are two separate checks. Focus on **authentication trust paths**, **token reusability**, and **post-login actions**.

## 9. Detection and Investigation: Indicators Are Not Conclusions

### 9.1. User-Side Signals

- Urgent pressure messages: "account closing soon," "verify invoice," "sign in again to rejoin meeting."
- Links with a **different domain** from the normal service, lookalike characters, URL shorteners, or unknown QR codes.
- Browser prompting for password and OTP again under unusual circumstances despite an active session.
- MFA/push prompts appearing when the user **did not initiate login**.
- Odd redirects after entering a code, or login alerts from unrecognized devices/locations.

**Never conclude an attack from a single indicator.** For example, a company might update its SSO interface or a carrier might assign an IP in another region. Still, when suspicious, **stop interacting with that page**, open the service via a known path, and notify security.

### 9.2. Authentication System and Application Signals

| Observation Source | What to Correlate | Investigative Value |
|---|---|---|
| Email gateway & phishing reports | Sender, URL, send time, recipients, clickers | Determines campaign scope |
| IdP sign-in logs | Account, time, MFA result, method, device, IP, user agent | Correlates auth attempts and sessions |
| Session logs | Appropriately hashed/anonymized Session ID, issuance, refresh/revoke, post-auth actions | Detects unexpected session use |
| MFA events | Push prompts, denial counts, factor used, factor changes | Detects MFA fatigue or authenticator edits |
| App audit logs | Bulk downloads, forwarding rules, email edits, added credentials, new grants | Identifies actual post-compromise actions |
| EDR / endpoint | Malware, extensions, anomalous browsers/apps | Distinguishes web AiTM from endpoint session theft |

For example, an **MFA success** after a victim opened a suspicious URL, followed immediately by a new session and an unauthorized email forwarding rule, is a high-priority investigation chain. Yet **a different IP or "impossible travel" alone** is not conclusive proof: VPNs, cellular networks, corporate proxies, and IP geolocation errors can mimic it.

### 9.3. Structured Triage

When analyzing a suspected incident, keep a timeline: **phishing message → URL opened → login request → MFA method → session issuance → post-login activity → revocation time**. Cross-check evidence across sources without circulating plaintext passwords, session cookies, OTP seeds, or reset links inside reports.

**Never copy plaintext session cookies into chats or support tickets.** When preserving data for investigation, only authorized responders should handle it using proper forensics procedures and access controls.

## 10. Defense in Depth, from Users to Systems

### 10.1. For Users

1. Access services via **known bookmarks or official apps**, never via urgent email/SMS links.
2. Check the **full hostname**, not just logos, "https," or the padlock icon; watch for lookalike domains.
3. Upon receiving unexpected pushes/OTPs, **do not approve**, and never share codes or recovery codes over phone/chat.
4. Prefer **passkeys/security keys** where supported and properly deployed; enroll backup factors per policy.
5. If you entered credentials on a suspicious page, **do not wait for signs of harm**: report immediately through official channels and follow account-protection instructions.

Relying solely on users to "spot the URL" is a weak defense because domains can be crafted subtly. Combine it with **phishing-resistant authentication** to reduce reliance on human judgment.

### 10.2. For Organizations and Service Owners

| Control Layer | Priority Actions | Risks Mitigated |
|---|---|---|
| Authentication | Prefer FIDO2/WebAuthn/passkeys or compliant phishing-resistant methods | Real-time relay of OTP/push to genuine site |
| MFA policy | Enforce consistently across logins, factor changes, and privileged actions | Bypassing via weaker flows |
| Enrollment / recovery | Verify before adding/removing authenticators, notify on changes, audit | Account takeover via recovery |
| Sessions | Proper cookie flags, TTL, revocation, reauthentication, token binding if supported | Continued hijacked session usage |
| Access risk | Monitor devices, behavior, geography, MFA events, and post-login actions | Detection, shortening lifetime of rogue sessions |
| Email & web | Email domain authentication, URL filtering, spoofed-domain warnings, browser protections | Reduces user exposure to phishing |
| Devices | Software updates, endpoint protection, browser/extension/key management | Reduces malware stealing cookies/credentials |
| Incident response | Playbooks for session revocation, credential locking, investigation, and alerts | Limits post-compromise impact |

SPF, DKIM, and DMARC help authenticate email sources and reduce certain spoofing types, but **do not stop all phishing emails**, particularly when attackers send from legitimate separate domains or compromised accounts. Similarly, unfamiliar-IP policies cannot replace cryptographic phishing-resistant authentication.

### 10.3. Risk-Based Prioritization

For **admin accounts, primary email, finance, and sensitive data systems**, prioritize phishing-resistant methods alongside tight controls on recovery, privileges, and sessions. Where only SMS/TOTP is available, still enable MFA rather than leaving it off, while treating it as a **risk-reduction step** rather than complete protection against AiTM.

## 11. Responding When You Suspect MFA Was Entered on a Fake Page

This is a general defensive workflow; in organizational environments, follow official incident response policies and designated teams.

### Phase 1 — Immediately Upon Suspicion

1. **Stop interacting** with the suspicious page; enter no further passwords/OTPs/recovery codes and approve no new pushes.
2. **Report via a known channel**: official support app, verified hotline, or internal security team; never use phone numbers inside a suspicious email.
3. If authorized and per procedure, use a **trusted device/access path** to change the password and **sign out/revoke other sessions**. Changing a password **alone may not invalidate previously issued sessions**.
4. Review new login alerts, MFA method changes, recovery email/phone edits, and unusual account actions.

### Phase 2 — Containment and Recovery

- Responders identify affected accounts/apps, timestamps, and authentication methods.
- Revoke relevant sessions/refresh tokens; disable or rotate suspected exposed credentials, including app passwords/API tokens if affected.
- Inspect and revert unauthorized edits: forwarding rules, granted app permissions, recovery emails, new authenticators, transactions, or exported data.
- Check the endpoint for malicious software/extensions; if device compromise is suspected, inspect or rebuild the device per procedure before entering new credentials.
- Preserve evidence properly and notify stakeholders per policy.

### Phase 3 — Preventing Recurrence

Evaluate the exploited path: password exposure, OTP relay, session hijacking, rogue authenticator enrollment, or endpoint compromise. Prioritize fitting fixes: migrating to phishing-resistant MFA, improving session revocation, tightening recovery, monitoring sign-in risk, and user training.

**Never assume an incident is over just because an old TOTP code expired.** If a session remains active or the attacker added an authenticator or authorized app, unauthorized access can continue.

## 12. Worked Case Exercises

### Exercise 1 — Fake Page with HTTPS

**Scenario:** Someone sees an HTTPS padlock on a page requesting an OTP, but the domain looks slightly different from the company SSO portal.

**Question:** Does HTTPS prove the page is safe?

**Solution:** No. HTTPS authenticates the connection to the **currently open hostname**, which can legitimately belong to the phisher. Use known bookmarks/entry points and phishing-resistant methods.

### Exercise 2 — 30-Second OTP Lifetime

**Scenario:** A user believes TOTP cannot be phished because it expires quickly.

**Question:** What can still happen?

**Solution:** An actor can relay the code **while it is still valid**. Short lifetimes limit delayed replay, not binding a code to the right website.

### Exercise 3 — "MFA Success" and "Account Compromise"

**Scenario:** The IdP logs a successful MFA event; unauthorized activity follows.

**Question:** Is this a contradiction?

**Solution:** No. The verifier may have accepted valid proof through a relayed flow, or the session was hijacked after MFA completed. Inspect sign-in logs, issued sessions, and subsequent actions.

### Exercise 4 — `HttpOnly` Cookies

**Scenario:** An engineer claims `HttpOnly` eliminates all session-hijacking risk.

**Question:** Is that true?

**Solution:** No. `HttpOnly` reduces page scripts' ability to read cookies, but does not prevent every form of token exposure across proxies, malware, or other paths. Combine cookie configuration, session controls, and detection/revocation.

### Exercise 5 — Passkey Account Still Sees Unauthorized Login

**Scenario:** An account uses phishing-resistant WebAuthn yet shows unauthorized activity.

**Question:** Can every other cause be ruled out?

**Solution:** No. Causes may include session theft via malware/extensions, weak recovery, unauthorized authenticator enrollment, or authorization abuse. Investigate by evidence; **do not jump to concluding WebAuthn was relayed**.

### Exercise 6 — Quick Improvement for Admin Accounts

**Scenario:** A company uses password + SMS for admin accounts amid frequent phishing emails.

**Question:** What changes should be prioritized?

**Solution:** Prioritize **phishing-resistant methods** (such as policy-compliant FIDO2/WebAuthn), strengthen enrollment/recovery controls, session revocation, auditing, and device protection. SMS beats passwords alone, but should not be treated as complete defense against AiTM.

## 13. AiTM Detection and Defense Checklist

- [ ] Distinguish **phishing**, **OTP relay**, and **AiTM intermediary**; never treat them as identical.
- [ ] Identify assets at risk: passwords, OTPs, session tokens, factor-management rights, and data.
- [ ] Verify service hostname/origin, not merely the HTTPS padlock icon.
- [ ] Understand that standard TOTP/SMS/push can be relayed and are **not phishing-resistant by default**.
- [ ] Prefer WebAuthn/FIDO2/passkeys where appropriate; validate origin/RP ID binding and user verification requirements.
- [ ] Do not confuse **MFA success** with **zero session-hijacking risk**.
- [ ] Protect cookies/tokens with sound session policies, lifetimes, revocation, and reauthentication.
- [ ] Monitor sign-in/MFA/session events **together with post-login actions**, never concluding solely from IP.
- [ ] Protect MFA enrollment, modification, and recovery flows.
- [ ] Provide easy phishing reporting and rapid session revocation upon suspected incidents.
- [ ] Conduct tabletop or lab drills with approved test accounts, **never harvesting real users' OTPs or cookies**.
- [ ] Inspect endpoint, email, browser, authorization, and session security holistically.

## 14. Official References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator concepts, phishing resistance, replay resistance, and session management.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): origin, RP ID, challenge, signatures, user presence, and user verification.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA methods, threats, enrollment, and recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication, reauthentication, and risk monitoring.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies/sessions, security attributes, and session lifecycle.
- [CISA — Phishing-resistant MFA](https://www.cisa.gov/resources-tools/resources/phishing-resistant-mfa): guidance on deploying phishing-resistant MFA.
- [MITRE ATT&CK — Adversary-in-the-Middle (T1557)](https://attack.mitre.org/techniques/T1557/): taxonomy of intermediary actor behavior; review related techniques and specific context.

Cross-reference resources with your organization's active standard versions and policies. Sources serve different purposes—**authentication standards**, **application design guides**, **deployment recommendations**, and **attack behavior taxonomies**—so never infer a product's assurance level from a single generic label.

## 15. Summary

**Phishing** tricks users into interacting in the wrong place; **authentication relay** abuses still-valid proof; **AiTM** places an intermediary along the auth path, sometimes gaining access to issued session credentials. They can work together, but must be described and investigated separately.

Password + OTP MFA **remains valuable**, yet does not inherently resist real-time relay. **FIDO2/WebAuthn with proper origin/RP ID verification** strongly limits this phishing class; systems must still protect **sessions, devices, enrollment/recovery, and post-login authorization**. A sound threat model always asks not just *what the user authenticated with*, but also *who the user authenticated to, where the proof traveled, and who uses the session afterward*.
