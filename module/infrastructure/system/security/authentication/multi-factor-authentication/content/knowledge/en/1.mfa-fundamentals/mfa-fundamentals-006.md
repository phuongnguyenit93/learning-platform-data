# Why Exposed, Reused, and Guessed Passwords Make MFA Necessary

> **Chapter:** Multi-Factor Authentication Fundamentals  
> **Scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of Multi-Factor Authentication (MFA) and related factors. This is **general security** knowledge applicable to personal accounts, online services, enterprise systems, and digital operations; **not tied to any specific programming language or technology platform**.

## 1. The Core Problem: A Correct Password Does Not Prove the Right Person

Consider this scenario: An uses one email address to sign in to an online store, a forum, and a work application. The password is the same across all three. The forum is breached; authentication data is stolen. Sometime later, an attacker obtains An's email–password pair and tries signing in to the work application.

In a **password-only** system, if that credential pair remains valid and no other control intervenes, the attacker can sign in despite **not being An**. The server only verifies that the sender knows a secret; it does not know whether that secret has leaked or is being used by someone else.

If the system additionally requires an **independent** authentication factor—for example, using a security key or passkey bound to the user—knowing the password **is no longer enough** to complete sign-in. This is a primary motivation for MFA.

However, MFA is not an absolute shield: the chosen MFA type, enrollment/recovery workflows, session management, and user behavior determine actual protection levels.

### Learning Objectives

After this lesson, you can:

1. Explain the pathways through which passwords are exposed without the account owner necessarily disclosing them intentionally.
2. Distinguish **password exposure**, **password reuse**, **password guessing/cracking**, **credential stuffing**, and **password spraying**.
3. Understand why a "something you know" factor is insufficient once an attacker knows it too.
4. Distinguish authentication factor categories and recognize multi-step flows that are **not truly multi-factor**.
5. Describe the effect of MFA against exposed passwords and the limits of each method.
6. Explain why FIDO2/WebAuthn security keys/passkeys provide stronger phishing resistance than manually entered OTPs.
7. Propose layered defenses: unique passwords, password managers, rate limiting, MFA, session management, and secure account recovery.
8. Analyze attack scenarios and establish incident response steps when credential compromise is suspected.

## 2. Concepts That Must Be Kept Separate

| Concept | Core Question | Example |
|---|---|---|
| **Identification** | Who does the user claim to be? | Entering email/username |
| **Authentication** | Is there reliable evidence they are the claimed subject? | Password, authenticator, passkey |
| **Authorization** | After authentication, what is the subject allowed to do? | Allowed only to view records, not change admin rights |
| **Session** | After authentication, how does the system remember access? | Time-bounded session cookie/token |
| **Authentication factor** | Which category does the evidence belong to? | Knowledge, possession, biometric traits |
| **MFA** | Does it combine at least two **different factor types**? | Password + OTP from authenticator app |

An account can have a **very strong password** yet still be compromised if that password is stolen. An account can have **MFA** yet remain at risk if the recovery flow lets someone bypass the second factor too easily, or if an attacker hijacks an already-valid session.

### 2.1. What Is Evidence vs. Merely Identifying Information?

Email addresses, usernames, employee IDs, and phone numbers are typically **identifiers**, not secrets capable of protecting an account. Knowing a user's email address should not be treated as an authentication factor.

Security questions such as "What was the name of your elementary school?" are likewise just **something the user knows**; many answers can be guessed or found on social media. They do not become possession or biometric factors simply by being asked in a second step.

### 2.2. "Two Steps" Are Not Necessarily "Two Factors"

- Entering **password + another PIN**: both belong to *something you know*; not true MFA simply for having two input boxes.
- Entering **password then answering a security question**: still two secrets in the same category.
- Entering **password + TOTP code from a separate authenticator app**: usually two different factor categories, if the system deploys and protects the authenticator properly.
- Using a **FIDO2 security key with touch/PIN or local biometric verification**: can be a multi-factor authenticator by design; does not require showing two entry pages.
- **Passkeys** can deliver a passwordless experience while still providing strong authentication via cryptographic keys and on-device user verification.

Counting screens or entered codes **is not** how MFA is determined. One must evaluate **the category of evidence and its independence**.

## 3. First Pathway: Exposed Passwords

Passwords are **copyable** secrets. Once a password appears where it should not, anyone else can type that exact string into the login system without possessing the real device or identity.

### 3.1. Phishing

Attackers build login pages mimicking the legitimate service or send messages impersonating support. Users believe they are authenticating to a familiar service and enter their passwords. The credentials are sent to the attacker.

Common signs:

- Emails warning "your account will be locked in 10 minutes" and pressuring urgent action.
- Websites with domain names **very similar** to the official domain.
- Messages asking to "verify your account" via links not originating from the official app.
- Callers claiming to be support staff asking users to read out passwords or verification codes.

There is no simple rule that a site with HTTPS is real: attackers can enable TLS on fake domains too. Use bookmarked addresses, official apps, or independently verified support channels.

### 3.2. Breached Credential-Storing Services

A service can be exploited and leak its account database. Leaked data may include email addresses, usernames, and:

- **Plaintext passwords** if the service's handling is extraordinarily weak.
- Passwords encrypted improperly or whose decryption key also leaked.
- **Password hashes**: not plaintext passwords, yet attackers can guess offline to find matching strings.

**A hash does not mean the password has been decrypted.** Properly designed services use dedicated password-hashing functions with unique salts and high enough cost parameters. This slows offline guessing. Still, weak or reused passwords create risk when authentication data is stolen.

### 3.3. Malware and Compromised Devices

An *infostealer* program can harvest browser data, clipboards, session info, or typed credentials. A remotely controlled machine can also nullify advantages of many MFA methods, especially when attackers hijack an authenticated session.

Hence, device protection, software patching, and anti-malware **complement** MFA rather than being replaced by it.

### 3.4. Internal Leaks and Operational Workflows

Passwords can inadvertently appear in:

- Broadly shared documents, spreadsheets, or notes.
- Screenshots, chat histories/support tickets.
- Backups, application logs, diagnostic messages.
- Emails containing initial passwords or insecure password-change links.
- Shared devices, untrusted browsers/extensions.

Proper practice is **never collecting or logging passwords unnecessarily**, using appropriate secrets management, and restricting access to authentication data.

### 3.5. Shoulder Surfing, Writing Down, and Social Engineering

Passwords can be observed while typed, captured on camera, or solicited via phone calls. Attackers do not need to defeat encryption if they can get users themselves to share the secret.

**Conclusion for this risk group:** telling users to "pick a strong password" is necessary yet insufficient; strong passwords can still be **stolen intact**.

## 4. Second Pathway: Password Reuse Creates Domino Effects

### 4.1. What Is Password Reuse?

Users may use the **same password string** across multiple accounts. When a less-secure service suffers a breach, that same string can open an account on a far more critical service.

Close variations such as `Company2025!`, `Company2026!` are also risky because patterns are easy to deduce, especially once an attacker already knows one variant.

Example:

| Service | Criticality | Password Chosen by User |
|---|---|---|
| Old forum | Low | `MauXanh-Example-01` |
| Primary email | High | `MauXanh-Example-01` |
| Payment service | Very high | `MauXanh-Example-01` |

The string above is a **dummy illustrative value**, not a password suggestion. If one place leaks, both email and payment accounts are placed at risk. Email is particularly critical because it often receives alerts and resets other accounts.

### 4.2. Credential Stuffing: Replaying Leaked Credential Pairs

**Credential stuffing** is automated testing of **existing leaked username/email + password pairs** from one breach against other services.

~~~mermaid
flowchart TD
    A["Service A leaks email–password pairs"] --> B["Attacker obtains valid credentials from A"]
    B --> C["Tries same pair on service B"]
    C --> D{"Is password reused?"}
    D -->|No| E["Cannot sign in with this pair"]
    D -->|Yes| F{"Does B have extra controls?"}
    F -->|Insufficient| G["Risk of account takeover"]
    F -->|Appropriate MFA| H["Must pass additional authentication factor"]
~~~

MFA can stop attackers from **using leaked credential pairs alone** to finish signing in, though it cannot stop them from attempting passwords. Takeovers can still occur if MFA is phished, reset, or sessions are hijacked.

### 4.3. Why Resetting One Password Does Not Solve Everything

If the same password was used in five places, changing the password **at only one service** leaves the other four exposed. When compromise is suspected, audit all accounts reusing the old password or close variants.

Typical priority order:

1. Email and identity accounts used to recover other accounts.
2. Work accounts or accounts with administrative privileges.
3. Banking, payment, or sensitive-data accounts.
4. Remaining services sharing the password or variants.

Do not reuse an old password to "test whether it leaked." Change to a **long, unique** password and enable appropriate MFA.

## 5. Third Pathway: Guessed or Brute-Forced Passwords

Not every unauthorized login starts from a data breach. Attackers can **guess** using common passwords, public information, or trying many candidates.

### 5.1. Online Password Guessing and Brute Force

When testing logins directly against a service, attackers are constrained by:

- Number of attempts allowed and delay per attempt.
- Rate limiting, progressive delays, and anomalous behavior detection.
- System identity verification controls.
- MFA at the next step if the password is guessed correctly.

**Brute force** broadly means trying many candidates. In practice, attackers prioritize common-password lists, organization-name variants, or known personal details rather than enumerating all possible strings.

A long, random, unique password makes guessing harder. MFA adds a control layer if the password is still guessed.

### 5.2. Password Spraying: A Few Passwords Across Many Accounts

**Password spraying** differs from trying thousands of passwords against **one** account: attackers try **a few common passwords across many accounts** to evade per-account lockout thresholds.

Conceptual example: an organization has many users, and a few still pick weak passwords. An attacker need not hammer one account until lockout; they find the weakest account across the entire population.

Defenses include:

- Disallowing common or breached passwords.
- Multi-dimensional rate limiting and behavioral detection, not just per-username.
- MFA for all accounts, especially critical ones.
- Monitoring distributed failed-login patterns across multiple users.
- Protecting reset or recovery flows so attackers cannot pivot to a weaker route.

### 5.3. Offline Password Cracking After Hash Leaks

Once password hashes are obtained, attackers can test candidates **outside the login service**. Website rate limiting cannot stop that offline process.

Thus, services must store passwords using **salted, dedicated functions with suitable computational cost**, paired with database, backup, and access protections. Users still need strong, unique passwords. Online login MFA reduces the impact of a cracked password, yet does not erase the consequences of a database breach.

### 5.4. Attacking Recovery Workflows Instead of Guessing Passwords

When an account's password is hard to guess, attackers may pivot to:

- Tricking support staff into resetting the password.
- Taking over the phone number or email receiving recovery codes.
- Abusing leaked recovery links or recovery codes.
- Enrolling an extra authentication factor on a partially compromised account.

Hence a system's protection **cannot exceed its weakest recovery path**. MFA must go hand in hand with authenticator lifecycle management and secure recovery workflows.

## 6. Three Attack Pathways: Different Inputs, Same Password Bottleneck

| Pathway | What Does the Attacker Have? | Why Does Password-Only Easily Fail? | Effective Controls |
|---|---|---|---|
| **Secret exposure** | Password captured via phishing, malware, or logs | Secret can be copied and replayed | MFA, phishing resistance, device and secret protection |
| **Reuse** | Email–password pair from another service | New system shares password with breached service | Unique passwords, compromised password checks, MFA |
| **Online guessing** | Common password lists, account details | System may accept a lucky guess | Strong passwords, throttling/rate limiting, MFA |
| **Password spraying** | A few weak passwords, list of many accounts | Just one weak account can suffice for compromise | Password blocklists, cross-account detection, MFA |
| **Offline cracking** | Stolen hash data | Attacker tests candidates bypassing login endpoint | Salt + secure password-hash KDF, strong passwords, login MFA |
| **Abused recovery** | Ability to persuade helpdesk or control recovery channel | System restores access without sufficient verification | Equivalent-assurance recovery, monitoring, and alerts |

MFA is especially valuable when **passwords are no longer secret**. Yet the choice of MFA method determines resilience against phishing, phone-number hijacking, and session attacks.

## 7. How Does MFA Work?

### 7.1. Three Common Factor Categories

| Category | Meaning | Examples |
|---|---|---|
| **Something you know** | Required secret or knowledge | Password, PIN |
| **Something you have** | Authenticator/device or cryptographic key you control | FIDO2 security key, TOTP-generating device, certain OTP hardware |
| **Something you are** | Biometric trait used during verification | Fingerprint, face via appropriate verification mechanism |

**Biometrics are not rotatable passwords.** A biometric sensor should not be viewed as sufficient on its own in all models; in common passkey systems, fingerprint/face typically **unlocks a local authenticator**, while the server verifies a cryptographic key signature rather than receiving raw fingerprint or face photos.

### 7.2. Independence Matters More Than Step Count

For example, a password and the question "Pet's name?" both belong to *knowledge*. If an attacker gathers all info from the same phishing attack or public profile, those two steps fail to create expected independence.

Conversely, password + separate possession authenticator forces attackers over an extra hurdle. Even independence is **not absolute**: a compromised device can expose passwords, OTPs, and sessions if the user handles all of them on that same device.

### 7.3. A Typical Authentication Flow

~~~mermaid
flowchart TD
    A["User opens real service"] --> B["Enter identifier and password"]
    B --> C{"Password valid?"}
    C -->|No| X["Deny, log, and rate-limit"]
    C -->|Yes| D["Prompt for additional factor"]
    D --> E{"Does authenticator prove control?"}
    E -->|No| X
    E -->|Yes| F["Evaluate additional policy/risk checks"]
    F --> G["Create session with proper permissions and lifetime"]
~~~

In some **passwordless** models, the password step is replaced by proving possession of a cryptographic key paired with local user verification. **MFA does not automatically require a password followed by an OTP code.**

### 7.4. Effect in an Exposed-Password Scenario

An attacker may know the correct password, yet the server still refuses to complete login without an additional factor satisfying policy. This is why MFA sharply reduces risks from credential stuffing or password guessing.

Do not apply naive probability math like "probability of leaked password × probability of compromised device" when **events are not independent** or bypass paths exist. Risk assessment must also consider phishing, session hijacking, MFA resets, and enrolling new authenticators.

## 8. Not All MFA Methods Protect Equally

| Method | How the User Performs It | Strengths | Notable Limitations |
|---|---|---|---|
| **SMS OTP** | Receives code via SMS and enters it | Widespread, easy to start | SIM swap, number forwarding, phishing and typing codes into fake sites |
| **Email OTP** | Receives code via email | Easy to implement for some cases | Depends on email security; if email is compromised, independence may be lost |
| **TOTP app** | Enters time-rotating code from app | Independent of SMS and mobile signal | Codes can still be phished/relayed while valid |
| **Push approval** | Approves prompt on device | Convenient, fast | MFA fatigue/push bombing and accidental approval |
| **Push with number matching/context** | Matches number and login details | Reduces mindless approvals | Not inherently phishing-resistant; users can still be tricked |
| **Hardware OTP token** | Enters code from hardware device | No smartphone needed | Manually typed codes can still be relayed/phished |
| **FIDO2/WebAuthn security key** | Uses cryptographic key registered with service | Strong phishing resistance via origin binding | Requires service support, backup/recovery workflows |
| **Passkey** | Uses device/authenticator and local verification | Strong, convenient, and phishing-resistant login | Depends on device or sync-ecosystem protection, recovery, and policy |
| **On-device biometrics** | Fingerprint/face unlocks authenticator | Convenient, hard to share directly | Sensor/device quality and fallbacks; not a rotatable secret |

**Good selection depends not just on "MFA on or off" but on method type, risk level, and recovery channels.** Admin accounts and high-value systems should prioritize **phishing-resistant** methods, such as FIDO2/WebAuthn, where supported.

### 8.1. Why Are OTPs Not Necessarily Phishing-Resistant?

When a user enters a TOTP or SMS code into a fake site, the attacker can relay the code immediately to the real service while it remains valid. OTP-based MFA still outperforms **password-only** against many risks, yet cannot stop all phishing attacks capable of relaying codes.

Do not apply the term "phishing-resistant" to all MFA methods. **TOTP, SMS OTP, and standard push approvals are not inherently phishing-resistant.**

### 8.2. Why Is FIDO2/WebAuthn Harder to Relay Like OTPs?

In public-key authentication:

1. The authenticator creates/holds a private key and registers the public key with the service.
2. At sign-in, the service sends a challenge.
3. The authenticator signs the challenge within the registered application/domain context.
4. The service verifies the signature using the public key and protocol constraints.

Checking the domain/origin helps prevent a fake page on another domain from using credentials as if belonging to the real service. The private key **is never sent to the service** like a password. This is the core difference from "typing a code the other side can copy."

That **does not** guarantee the entire account is invulnerable. Endpoint malware, stolen session tokens, weak recovery procedures, and mismanaged authenticators can still create risk.

### 8.3. Synced Passkeys vs. Device-Bound Passkeys

Passkeys can be **synced** across a vendor-managed ecosystem or **bound to a device/hardware key**. Both can provide protocol-standard phishing resistance, yet threat models differ:

- Syncing supports multi-device use and more convenient recovery; requires protecting the sync account, devices, and recovery channels.
- Device-bound restricts credential portability; may fit environments needing tighter control, yet requires backup authenticators or recovery workflows.

Do not conclude a method satisfies a specific assurance level merely because it is named "passkey." Check implementation, user verification, device management, and applicable assurance standards.

## 9. Which Risks Does MFA Mitigate, and Which Does It Not Solve?

### 9.1. Assessment by Attack Vector

| Situation | How MFA Typically Helps | Residual Risk |
|---|---|---|
| Password leaked from another forum | Blocks signing in with password alone | Attackers may try phishing codes / changing factors |
| Attacker guesses password | Requires extra evidence | Rate limiting and recovery protection remain mandatory |
| User visits a fake site | Phishing-resistant methods can reject wrong origin | OTPs can be relayed; users can be tricked via other workflows |
| Attacker controls phone number | SMS OTP may no longer be trustworthy | Needs stronger methods and number-porting protections |
| User receives continuous push prompts | Requests stay blocked unless approved | MFA fatigue if user taps approve to stop alerts |
| Browser session cookie stolen | MFA already happened earlier | Attackers can abuse still-valid sessions |
| Helpdesk resets MFA without verification | No guarantee | Attackers exploit weak recovery path |
| Device holding passkey stolen | Local user verification adds barrier | Depends on device lock/PIN, session state, and recovery capability |
| User grants OAuth/fake app permissions | Login MFA may not block dangerous consent | Must govern consent, scopes, and revoke access |

### 9.2. Session Hijacking Is a Separate Risk Layer

Once a valid session is created, systems may use cookies or tokens to recognize the user. If a session token is stolen, an attacker can try using it without re-entering a password or OTP on every request.

Controls needed alongside MFA:

- Unpredictable session tokens transmitted over HTTPS and securely configured cookies.
- Reasonable session lifetimes, idle timeouts, or absolute timeouts matched to risk.
- Ability to view and revoke sessions across devices.
- Requiring **step-up authentication** for sensitive actions like changing MFA, transferring funds, or altering recovery methods.
- Detecting and evaluating anomalous logins; never rely solely on IP address.
- Protecting devices and curbing untrusted scripts/extensions.

### 9.3. MFA Fatigue and Unexpected Prompts

Attackers knowing a password can trigger repeated push prompts. Users grow exhausted and tap "Approve" to silence alerts, or get phoned and tricked into confirming.

Rules for users:

- **Never approve any notification you did not just actively initiate.**
- On unexpected prompts, deny and report via official channels.
- Review access history, change passwords if compromise is suspected, and revoke suspicious sessions.
- For organizations, prioritize number matching/context or phishing-resistant MFA over one-tap push when risk is high.

An unexpected MFA notification can signal that a password has leaked, yet **does not by itself prove** a login succeeded.

## 10. Enrollment and Recovery Workflows Determine MFA Quality

### 10.1. Factor Enrollment: A Sensitive Stage

When adding an authenticator, services need mechanisms ensuring the requester is genuinely the account owner. If an attacker hijacks a temporary session and can add a new authenticator without strong verification, MFA turns from protection into a persistence tool.

Helpful controls:

1. Require re-authentication or step-up when adding, removing, or replacing factors.
2. Send alerts via an independent channel about factor changes.
3. Limit change frequency, log audit events, and detect anomalous risks.
4. Protect or conditionally delay dangerous changes per policy.
5. Manage backup factors right from initial enrollment to avoid weak recovery later.

### 10.2. What If a Phone or Security Key Is Lost?

A safe system **should not turn losing a device into permanently losing an account**, yet must not let anyone knowing an email address call support to strip MFA.

Recovery workflows can combine:

- Pre-registered backup authenticators.
- Random, one-time recovery codes stored offline/securely.
- Identity/recovery verification at an assurance level matched to the account.
- Change alerts sent to verified contact channels.
- Waiting periods / manual review for high-risk accounts.

Never send recovery codes to callers claiming to be "tech support." Never store screenshots of recovery codes in publicly shared folders.

### 10.3. Dangerous Bypass Paths

- "Forgot OTP? Just answer your pet's name" — weaker than MFA.
- Helpdesk allowed to disable MFA based solely on an unverified call.
- Changing an authentication phone number without re-verification.
- Automatically trusting devices forever without assessing context shifts.
- Letting admin accounts use weak methods while regular users use strong keys.
- Failing to revoke old sessions after factor changes in risky situations.

**Account security depends on both the primary login path and alternative/recovery paths.**

## 11. Defense Layers to Deploy Alongside MFA

MFA does not replace foundational password and account controls.

### 11.1. For Users

- Use **long, hard-to-guess, unique passwords for each service**; password managers help generate and store them.
- Prioritize **phishing-resistant passkeys or security keys** where supported, especially for email and privileged accounts.
- Where strong methods are unavailable, use a **TOTP authenticator app** or the best option offered; SMS still adds protection over password-only in many cases yet should not be the strongest choice for high-risk accounts.
- Protect primary email and authenticator-sync accounts since they are critical recovery points.
- Enroll backup methods and store recovery codes securely.
- Never approve pushes or give OTPs/recovery codes to others.
- Patch devices, OS, and browsers; lock screens and report lost devices promptly.

### 11.2. For Organizations / Service Providers

| Defense Layer | Implementation Direction | Why Still Needed Despite MFA? |
|---|---|---|
| **Password intake** | Check common/breached password lists; encourage length | Reduces guessing and reuse |
| **Password storage** | Salted password hashing functions with suitable cost | Reduces risk if database is stolen |
| **Rate limiting** | Multi-dimensional throttling, anomalous attempt detection | Curbs online guessing/spraying |
| **MFA/Passkeys** | Default for critical groups; prioritize phishing-resistant | Adds evidence not relying solely on passwords |
| **Enrollment & reset** | Step-up, audits, strong verification on factor changes | Prevents MFA bypass via helpdesk/recovery |
| **Session security** | Session lifetimes, revocation, anomaly detection | Addresses post-login session hijacking |
| **Authorization** | Least privilege, separate admin accounts | Limits damage when one account is compromised |
| **Monitoring** | Track login failures, MFA denials, resets, token/session changes | Detects credential stuffing and targeted attacks early |
| **Security alerts** | Notify anomalous activity without exposing secrets | Helps users respond |
| **User guidance** | Phishing drills and handling unexpected MFA prompts | Reduces accidental approvals |
| **Device protection** | Patching, anti-malware, device locking | Lowers risk of session and authenticator theft |

### 11.3. Should Periodic Password Changes Be Forced?

Do not rely on forcing users to rotate passwords on frequent schedules as a primary solution: it encourages predictable variations. Modern guidance prioritizes **long, unique passwords**, breached-password checks, and **requiring changes when compromise or risk is evidenced**.

Organizational policies may have specific compliance mandates; adapt to target assurance levels, current standards, and actual risk.

### 11.4. Rate Limiting Must Not Become a Mass Lockout Tool

Attempt limits are necessary, yet hard-locking accounts after just a few failures can be abused for denial of service. Design should balance: progressive delays, risk checks, distributed detection, bot mitigation, and error messages that do not leak whether an account exists.

CAPTCHA can assist in certain scenarios, yet **does not replace rate limiting or MFA**.

## 12. Comparing Three Scenarios via a Risk Matrix

### Scenario A — Forum Password Leaked and Reused

**Observation:** an entertainment site was breached; the user used the same password on personal email.

**Without MFA:** the email–password pair may suffice to log into email if unchanged, adding risk of resetting other accounts.

**If email has TOTP:** attackers need codes or other bypasses; credential stuffing alone is insufficient, yet code phishing remains a risk.

**If email has phishing-resistant passkey and secure recovery:** password reuse is less useful against passkey login flows, yet other login paths, sync accounts, and sessions still need protection.

**Action:** change reused passwords everywhere, prioritizing email; enable strong MFA; inspect sessions and recovery channels.

### Scenario B — One Common Password Tried Across Many Accounts

**Observation:** the system sees distributed failed logins across many users from diverse network sources.

**Signs:** consistent with password spraying, without necessarily exceeding thresholds on any single account.

**Controls:** password blocklists, cross-account login-pattern detection, throttling/risk controls, MFA, and login alert protection. Do not rely solely on per-user lockouts at low failure thresholds.

**Action if an account is suspected used:** inspect audit logs, sessions, registered factors, sensitive operations, and rotate credentials per assessment.

### Scenario C — User Receives Repeated Push Prompts After Hours

**Observation:** no legitimate login was initiated by the user, yet the device receives authentication prompts.

**Risk:** password may have leaked or an attacker is triggering login sequences; user might tap Approve mistakenly.

**Action:** deny, report, check device and account via official URLs, change password if needed; organization evaluates enabling number matching or migrating to phishing-resistant MFA.

**Do not conclude:** "A prompt arrived so the account is definitely compromised." Verify actual login results and active sessions.

## 13. What Should Users Do When Password Compromise Is Suspected?

### 13.1. Priority Response Workflow

1. **Stop interacting with suspicious links or requesters.** Open the service via the official app or verified URL.
2. **Change the password on a trusted device.** Use a long, unique new password; if malware on the device is suspected, clean the device first or use a clean one.
3. **Enable/strengthen MFA**; prefer passkeys/security keys where supported.
4. **Inspect and revoke suspicious sessions**, if the service offers that feature.
5. **Audit registered factors and recovery methods**: phone numbers, backup emails, passkeys, security keys.
6. **Check post-login activity**: email forwarding rules, transactions, granted app permissions, profile edits, or API tokens.
7. **Change passwords on any services with reuse/similar variants**.
8. **Report to your organization or provider** if work-related, financial, or signs of takeover appear.

If a prompt asking for an MFA code appears **outside a sign-in flow you actively started**, never share that code via phone/chat and never confirm it.

### 13.2. If a Work Account Is Suspected Compromised

Operations teams should coordinate with incident response to:

- Restrict permissions or temporarily lock the account per impact severity.
- Revoke tokens/sessions, reset or disable at-risk credentials.
- Audit login history, MFA/recovery changes, resource access, and permission modifications.
- Preserve evidence per procedure; never post logs containing secrets to broad channels.
- Identify the initial entry vector: phish, reuse, guessing, recovery, or session hijack.
- Restore service and monitor anomalous logins post-remediation.

Do not merely change the password and close the incident if the attacker already obtained sessions/tokens or enrolled an extra authenticator.

## 14. Guide to Choosing MFA by Risk Level

| Account Type | Impact If Compromised | Preferred Choice | Extra Points to Control |
|---|---|---|---|
| Forums/entertainment | Usually low, still holds personal data | Unique password + available MFA | Never reuse passwords |
| Primary email | High as reset channel | Passkey/security key if supported | Recovery, forwarding rules, backup authenticator |
| Regular enterprise accounts | Medium to high | Broad MFA, prioritizing phishing-resistant | Conditional access, device management, sessions |
| Admin accounts | Very high | Phishing-resistant authenticator, strong policy | Account separation, least privilege, step-up, audits |
| Financial/payment accounts | High | Strongest method service supports | Separate transaction approval, alerts, and limits |
| Passkey/password manager sync accounts | Very high | Strong MFA, device protection, and recovery | Device loss/transfer, backups, and sync provider |

Organizations can roll out in phases: protect admin and recovery accounts first, deploy MFA to remaining users, progressively upgrade to phishing resistance, then track enrollment/recovery and real usage.

### 14.1. Meaningful Tracking Metrics

- Share of accounts **enrolled** in MFA and share actually **required to use MFA** at login.
- Share using phishing-resistant methods vs. OTP/SMS.
- Count of critical accounts with only one authenticator and no backup.
- Count of MFA changes/reset requests and risk-check outcomes.
- Count of unexpected push denials and phishing reports.
- Count of successful unauthorized logins after MFA adoption.
- Session ages and share of sessions/tokens properly revoked during incidents.

**Do not measure only "100% of accounts enabled MFA."** That figure says nothing about weak vs. strong methods, bypass paths, or accounts keeping long-lived sessions without re-authentication.

## 15. Hands-On Exercise: Analyzing and Designing Controls Without Special Software

Exercises use hypothetical scenarios. **Never attempt to sign in to others' real accounts, never collect passwords, and never ask learners to share OTPs/recovery codes.**

### Exercise 1 — Classify Password Incidents

Classify each scenario as *exposure*, *reuse*, *online guessing*, *spraying*, *offline cracking*, or *abused recovery*. A scenario may fit multiple categories.

| Scenario | Learner's Answer |
|---|---|
| Someone enters a password into a fake website | … |
| A password from service A is tried on service B | … |
| Many users receive wrong-password alerts from a few common candidates | … |
| Password hash database is stolen; attackers test guesses outside the system | … |
| Helpdesk removes MFA after an unverified call | … |
| Password appears in a ticket screenshot | … |

**Guided answers:** phishing = exposure; trying password from A on B = reuse + credential stuffing; trying few passwords across many accounts = password spraying; testing stolen hashes = offline cracking; uncontrolled helpdesk reset = recovery bypass; ticket screenshot = operational secret exposure.

### Exercise 2 — Two Steps or Multi-Factor?

Identify factors and protection level for each option:

1. Password + question "Where were you born?".
2. Password + TOTP code from authenticator app.
3. Password + OTP code received via email where email uses the same password.
4. Passkey with private key and on-device PIN/biometric verification.
5. An SMS code used to recover an admin account without further checks.

**Hints:** (1) two steps of the same "knowledge" category; (2) usually MFA; (3) weak independence if email is also compromised; (4) can be a strong passwordless mechanism—verify standards and user verification; (5) weak recovery path—presence of an SMS code cannot serve as sufficient proof for protecting admin accounts.

### Exercise 3 — Layered Threat Model

Diagram a hypothetical email account. Mark:

- Where the user enters or creates a password.
- Where the service verifies the password.
- Where the second authenticator is enrolled and proved.
- When the system issues a session.
- Paths to change authenticators, reset passwords, and recover the account.
- Logs and alerts emitted on risky events.

Then point out **at least three paths** an attacker might try to bypass MFA, along with mitigations for each risk: OTP phishing, session hijacking, helpdesk social engineering, SIM swap, or malware.

### Exercise 4 — Designing Protection Policy for a Small Organization

Suppose an organization has 60 staff, 4 admins, corporate email, storage services, and work apps:

1. Identify high-impact systems and admin accounts.
2. Propose preferred MFA methods for admins, general staff, and a phased upgrade path.
3. Design workflows for adding authenticators, lost devices, and recovery not relying solely on phone calls.
4. Define three effectiveness metrics and two events requiring alerts.
5. Draft a one-page guide for staff receiving unexpected pushes or emails requesting OTPs.
6. Analyze the risk of permitting indefinite "Remember this device."
7. Outline how to review login sessions and third-party apps when a password leaks.

### Exercise 5 — Situational Control Decisions

| Signal | Decision to Consider | Why? |
|---|---|---|
| Password exposed in a breach | Change reused passwords; review sessions; enable MFA | Cuts off reuse and password-only login |
| Many login failures across multiple accounts | Monitor spraying; escalate risk-based throttling | Per-account lockouts may not suffice |
| User receives unwanted push prompts | Deny, report, inspect sessions/credentials | Prevents MFA fatigue |
| Primary email uses only SMS OTP | Upgrade to passkey/security key if supported | Reduces SIM swap and phishing risk |
| Helpdesk can disable MFA over phone alone | Redesign recovery verification and audits | Bypass paths can negate MFA |
| Session hijacked | Revoke sessions/tokens, investigate device and rights | Changing password/MFA alone may not suffice |

**Pass criteria:** accurately explain all three causes of password insecurity; distinguish two steps from multi-factor; demonstrate that MFA mitigates login risks yet does not stop every attack; propose phishing-resistant methods, secure recovery, and risk-appropriate session protection.

## 16. Summary and Reliable References

Passwords have three major weaknesses: **copyable when leaked**, **cascading impact when reused**, and **guessable when weak or systematically probed**. All three threat groups show that a user-known secret string **is not strong enough evidence in all circumstances**.

**MFA adds authentication proof from a different category or a multi-factor authenticator**, ensuring knowing the password alone is insufficient to take over an account. Yet not all MFA is equal: traditional OTP and push can still be phished, whereas FIDO2/WebAuthn/passkeys are designed to resist phishing via domain binding and public-key cryptography.

To genuinely protect accounts, combine **unique passwords, appropriate MFA methods, device protection, guessing limits, session security, safe recovery, and event monitoring**. That layered approach applies across all digital environments, regardless of programming language or specific system.

### Reliable References

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication principles, authenticators, assurance levels, and lifecycle management.
- [CISA — More than a Password / Turn On MFA](https://www.cisa.gov/secure-our-world/turn-mfa): MFA benefits, method selection, and user protection.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): guidance prioritizing phishing-resistant authentication.
- [OWASP Cheat Sheet — Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor choices, threat models, resets, and recovery.
- [OWASP Cheat Sheet — Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): passwords, credential attacks, login throttling, and login controls.
- [OWASP Cheat Sheet — Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): distinguishing credential stuffing, spraying, and defenses.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey principles, UX, and the FIDO ecosystem.
