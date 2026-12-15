# Factor Independence and Factor-Counting Pitfalls in Multi-Factor Authentication

A system requires users to enter a password, enter a PIN, and then answer a security question. The interface has three steps, yet an attacker who knows the information the user memorized can bypass all three. On another system, a user enters a password and confirms on a registered device; although there are only two actions, the two pieces of evidence can belong to **two different authentication factor categories**. The number of input fields, screens, or prompts is **not** a measure of the number of factors.

This lesson focuses on **factor independence** and common ways people **miscount factors** when designing, implementing, or evaluating multi-factor authentication (MFA). The content applies to general information security and does not depend on any specific programming language, operating system, service provider, or product.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish **authentication factor**, **authentication evidence**, **authenticator**, **authentication step**, and **communication channel**.
2. Identify the three common factor categories: **something you know**, **something you have or control** (a physical device or cryptographic material), and **something you are** (biometric characteristics of the user).
3. Explain why two pieces of evidence from the same category generally **do not constitute MFA**, even with two passwords, two codes, or two devices.
4. Evaluate independence based on **compromise paths**, **secret management sources**, **recovery mechanisms**, and **how the verifier validates the evidence**.
5. Correctly analyze combinations such as password plus TOTP, SMS OTP, email OTP, push notifications, biometrics, and passkeys.
6. Explain why **MFA with two factor categories** does not automatically imply a **high authentication assurance level** or phishing resistance.
7. Design checklists and test cases to detect **superficial MFA**, weaknesses in factor enrollment, device replacement, and account recovery.

## 2. What Is an Authentication Factor?

An **authentication factor** is a category of evidence that allows a system to verify whether the party making a login request controls a secret, an authenticator, or a characteristic bound to a registered subject.

The common three-category model:

| Category | English Name | Nature | Examples |
| --- | --- | --- | --- |
| **Knowledge** | *Something you know* | Information the user knows | Password, PIN verified as a secret, memorized passphrase |
| **Possession/Control** | *Something you have* | Control of a registered device or key/authenticator | Security key, OTP-generating device, authenticator app with a distinct seed, smart card |
| **Inherence (Biometrics)** | *Something you are* | Physical or behavioral characteristics verified by a biometric mechanism | Fingerprint, face, iris |

The three categories help frame discussions about MFA, but **category names alone are not enough** to conclude a mechanism is secure. For example, a manually entered OTP code is a *numeric string*; to classify it accurately, you must examine **which authenticator** generated or received the code, who can access that authenticator, and how the verifier checks it.

### 2.1. Things Commonly Mistaken for Factors

- **Username, email address, or phone number:** typically identifiers used to locate an account; on their own, they do not prove control.
- **CAPTCHA:** primarily helps rate-limit bots; it does not verify that the user possesses a registered factor.
- **IP address, location, browser type, or passive device fingerprint:** risk/contextual signals; they should not automatically count as an independent factor.
- **"I agree" buttons or warning confirmation steps:** interactions, not evidence that creates new authentication proof.
- **Transaction codes or backup codes:** you must inspect the issuing source and access control; do not assume by default that they represent another factor category.
- **Prompting for the password again:** still proves only the same knowledge secret if no new evidence is introduced.

**Rule of thumb:** ask *"What did the system just verify control over?"* instead of *"What else did the user just type?"*

## 3. Distinguishing Five Commonly Confused Concepts

| Concept | Question It Answers | Examples |
| --- | --- | --- |
| **Factor** | Which category does the evidence belong to? | Knowledge, possession, inherence |
| **Authenticator** | Which tool or secret generates/provides the evidence? | FIDO key, OTP app, password |
| **Step** | How many interactions take place? | Entering a password, opening an app, tapping confirm |
| **Channel** | Which path does the evidence travel through? | Browser, app, SMS, API |
| **Assurance** | What is the confidence level of the entire authentication process? | Depends on mechanism, anti-spoofing, enrollment, and recovery |

For example, a user enters two independent passwords on two separate pages:

~~~text
Step 1: enter password A  --> knowledge
Step 2: enter password B  --> knowledge
                                |
                                v
               Two steps, two secrets,
               but still the same factor category
~~~

Conversely, a cryptographic authenticator that requires the user to unlock it locally with a PIN or biometrics and then signs a challenge from the server can provide **multi-factor evidence within a single authentication ceremony**, provided the policy and verification mechanism prove the required properties. Therefore, **a single tap** is also not enough to declare an authentication flow single-factor.

## 4. "Independence" Has Two Meanings to Evaluate Separately

When saying "two independent factors," you should separate **distinctness of category** from **independence against compromise**.

### 4.1. Distinctness of Category: Not in the Same Group

Examples:

- Password + PIN verified independently on the server: **knowledge + knowledge**.
- Fingerprint + facial recognition: **inherence + inherence**.
- Two codes taken from two TOTP devices: normally **possession + possession**.
- Password + TOTP code from a registered authenticator: can be **knowledge + possession**.

Having two different categories is a key part of MFA. However, **having two category names on a diagram does not mean the implementation actually verifies both**.

### 4.2. Independence Against Attack: Not Broken by a Single Simple Path

Suppose a user has a password and an OTP app, but both the password and the OTP generation secret are synced to a cloud vault whose account an attacker has compromised. On paper, those are still two factor types; **under a specific threat model**, a single compromise path can expose both.

Common forms of dependency:

- Both secrets are stored together in the same inadequately protected store.
- Both steps can be bypassed through a compromised recovery email.
- The device holding the OTP is simultaneously unlocked and controlled by malware.
- An attacker controls a browser session and guides the user through a phishing flow that relays both the password and the OTP.
- A new authenticator can be enrolled solely by holding an active logged-in session, without additional verification.

**Category distinctness** is a classification attribute; **practical independence** is a security assessment along attack paths. Both must be checked.

### 4.3. Probabilistic Illustration, Not for Guessing Security Percentages

Let:

- \(K\): the event that an attacker bypasses the knowledge factor.
- \(P\): the event that an attacker bypasses the possession factor.

If both are genuinely required and there is no bypass path, an account takeover path may require both \(K\) and \(P\) simultaneously. In that case:

\[
\Pr(K\cap P)=\Pr(K)\Pr(P\mid K)
\]

Only under a statistical independence model can \(\Pr(P\mid K)\) be replaced by \(\Pr(P)\). When a password and an OTP are both stolen via a single phishing page, or both reside on a single compromised device, that assumption may **not hold**.

This is a thinking tool to detect **correlated risk**, not a formula for scoring MFA on a live service. Do not multiply two guessed percentages and claim account compromise risk dropped by that exact figure.

## 5. Process for Identifying Factors Before Counting

For **each step**, the evaluator should record:

1. What evidence does the user present?
2. Which secret, device, or characteristic does the evidence originate from?
3. Who creates, enrolls, and retains control over the secret or authenticator?
4. **Which property** does the system verify through cryptographic or appropriate checks?
5. Does this step use the same factor or the same compromise path as the previous step?
6. Is there any fallback, recovery, "remember this device," or support-agent branch that allows bypassing it?

Decision diagram:

~~~text
Does the login request have multiple steps?
                 |
                 v
What does each step verify?
                 |
        +--------+--------+
        |                 |
   UI/context only   Authentication evidence
        |                 |
        v                 v
  Do not count      Classify factor
                          |
                          v
             Are there distinct categories?
                    /           \
                  No            Yes
                  |              |
                  v              v
           Should not be    Check independence,
            called MFA      binding, replay,
                            recovery, bypass
                                 |
                                 v
                      Evaluate assurance level
~~~

A system may use a mechanism outside the traditional three-category model; in that case, map against standard definitions and the actual authenticator type rather than forcing labels just to "meet the count."

## 6. Table of Common Factor-Counting Errors

| Claimed Mechanism | Common Counting Error | More Accurate Assessment |
| --- | --- | --- |
| Password + server-checked PIN | "Two secret codes = 2FA" | Two **knowledge** pieces of evidence; no second category |
| Password + security question | "Two answers = MFA" | Same **knowledge** category; answers are also easily guessed or leaked |
| Fingerprint + face | "Two biometric methods = two distinct factors" | Two **inherence** modalities, not two categories |
| Two OTP generator apps on two phones | "Two phones = 2FA" | Normally the same **possession** category; another factor is needed if MFA is required |
| Password + TOTP in an independent app | "Guaranteed completely secure" | Can be **knowledge + possession**, but must check seed protection, phishing, and recovery |
| Password + SMS OTP | "Phishing-resistant because it uses SMS" | Two categories in typical deployments, but SMS is vulnerable to SIM swap/code relay |
| Password + emailed code | "Email adds another device" | Email proves mailbox access; usually **does not guarantee** an independent possession category |
| Email OTP + SMS OTP | "Two channels mean two factors" | Different channels do not prove different categories or different compromise paths |
| Password + CAPTCHA | "CAPTCHA is the second factor" | CAPTCHA is **not** an authentication factor |
| Password + IP recognition | "Familiar IP is possession" | IP is usually only a **contextual signal** |
| Password + anonymous "Approve" tap | "Tapping a button verifies the device" | Only a factor if there is evidence bound to a registered authenticator |
| Security card with local PIN | "PIN is always an independent factor seen by the server" | Can be a **multi-factor authenticator** if the mechanism proves local activation |
| Passkey + user verification | "Every passkey automatically equals the highest assurance level" | Must evaluate key protection, UV, sync, recovery, device, and verifier policy |

Two points to remember: **count by evidence category, not by device count**, and **assurance requires examining how categories can be bypassed**.

## 7. Password and PIN: Why Are They Not Two Factors?

Example of an internal banking flow requiring:

~~~text
Step 1: enter password
Step 2: enter memorized transaction PIN
=> System verifies two secrets known by the user
~~~

Forcing an attacker to know two secrets **can increase difficulty** compared to a single password, provided both are strong and separately protected. However, in **MFA** classification, both remain in the knowledge category. Naming the PIN a "token" in the database does not turn it into a possession factor.

A PIN used to **unlock security hardware** is a different situation: the PIN can serve as an *activation secret* within a multi-factor cryptographic authenticator. In that case, you must evaluate the locking mechanism, retry throttling, cryptographic proof, and verification information sent back to the verifier—not just see the word "PIN."

**Distinguishing question:** Is the PIN compared by the server against a secret the user remembers, or is the PIN used only to activate a device holding a private key that the server verifies with a signature?

## 8. Passwords, TOTP, and the Risk of Shared Secret Sources

**TOTP** (*time-based one-time password*) is typically generated from a registered secret and the current time. In a familiar deployment, the user:

1. Logs in with a known password.
2. Opens a registered authenticator app.
3. Enters the current TOTP code.

The system can verify **knowledge + control of the authenticator holding the TOTP seed**. However, note that:

- **The TOTP seed** is the root secret. If the seed is copied, multiple devices can generate valid codes without needing the original phone.
- **Short, time-limited TOTP codes** must be verified with a reasonable time window, rate limiting, and reuse prevention per policy.
- **Manually entered TOTP codes are not bound to the verifier's domain.** A phishing site can capture the code and use it within its validity window.
- **Seed backup/sync** can improve recoverability but also opens additional access paths; sync keys and accounts must be protected.
- **Storing passwords and seeds in the same place** can sharply increase the risk of simultaneous compromise.

### 8.1. Does "Same Phone" Automatically Break MFA?

**Not necessarily.** A phone can store a private key in hardware/key-protection storage, require a distinct activation method, and provide cryptographic proof to the verifier. Two factors residing on the same physical device **do not automatically** collapse into a single factor.

However, **full device compromise**, a cloud account that recovers both, or a phishing flow can sharply raise correlated risk. Therefore, you must examine:

- Where are secrets stored and used?
- Can codes/keys be exported or copied?
- Is an unlock or biometric check enforced at the time of use?
- Does the verifier receive evidence that the activation step occurred?
- If the phone is unlocked or malware controls the app, what still prevents login?

Assurance cannot be rated solely by saying "the user uses one phone" or "uses two phones."

## 9. SMS OTP: Possession Factor with Limited Protection

A password combined with an OTP sent via SMS is commonly viewed as combining **knowledge** with access to the phone number/receiving device. In many security standards and policies, the public switched telephone network is treated as a **restricted channel**, not an ideal option for high-risk accounts.

Notable weaknesses:

- **SIM swap / phone number hijacking:** an attacker transfers SMS reception rights to another device.
- **Telecom network attacks or vulnerabilities, message forwarding:** codes may not reach only the intended person.
- **Phishing:** users are tricked into entering the code on a fake site; SMS does not automatically bind the code to the service domain.
- **Messages appearing on lock screens, synced devices, or forwarding systems:** increases the number of places where codes can be read.
- **Account recovery and number changes:** weak support procedures can grant OTP reception to the wrong party.

Thus: **having two factor categories does not equal phishing resistance**. Do not conclude that "enabling SMS MFA eliminates account takeover risk." When supporting users who lack alternatives, apply risk-limiting controls, rate limiting, number-change monitoring, anomaly alerts, and an appropriate migration policy.

## 10. Email OTP: Different Channel Does Not Guarantee Different Factor

A code sent by email can help confirm access to a **mailbox**. But you must ask **what protects that mailbox**, and whether the system intends to verify **possession of an independent authenticator** or merely asks the user to open another app.

Example:

~~~text
Application A:
  Logs in with password X
  Receives OTP at email B

Email B:
  Also uses password X
  Already signed in on the same device
  Also serves as the password-reset channel for A
~~~

An attacker who knows password X or compromises the email session can pass both steps. Therefore, **email OTP should not by default be classified as a high-assurance independent possession factor**. Under strict standards frameworks, email is typically treated as a recovery/communication channel or email-confirmation step rather than an out-of-band authenticator equivalent to a registered security device.

Points to evaluate:

- Is email used to **reset the first factor**?
- Does the mailbox share the same password or can it be reset via the same phone number?
- Is email access authenticated separately and strongly enough?
- Does the verifier receive proof of a **possession authenticator**, or merely observe a code routed through email infrastructure?

An appropriate conclusion is usually: "this is an **email confirmation step**," and then evaluate its supplemental value under the threat model rather than claiming strong MFA.

## 11. Two Biometric Modalities Do Not Automatically Make MFA

For example, an application requires facial recognition followed by a fingerprint scan. The two checks may use different traits, yet both belong to the **inherence (biometric) category**.

Biometrics have distinct properties:

- Biometric data is **not a secret** in the way a password is a secret.
- Matching relies on error thresholds; you must account for **false accept**, **false reject**, anti-spoofing, and *presentation attack detection*.
- If a biometric template is exposed, a user cannot easily "change their fingerprint" like changing a password.
- Devices may have a **PIN/passcode fallback path**; assurance depends on how that fallback is controlled.
- **On-device** biometric verification differs from sending face photos or fingerprint templates directly to an application server.

In modern systems, biometrics often **unlock a cryptographic key stored on the device**. In that case, the protocol can provide evidence that the authenticator required and performed local user verification. You should not interpret this as the server directly receiving a "biometric factor" merely because the user touched a sensor.

## 12. Analyzing Passkeys, FIDO2, and Multi-Factor Cryptographic Authenticators

**Passkeys** are commonly based on WebAuthn/FIDO2, using a public–private key pair. The verifier holds the public key; the private key is managed by the authenticator and signs a challenge bound to the service.

~~~text
Relying party (service)              Authenticator
         |                                |
         |--- challenge + RP identity --->|
         |                                |
         |     Check user presence?       |
         |     Require PIN/biometrics?    |
         |                                |
         |<--- signed assertion ----------|
         |                                |
  Verify signature, challenge,
  RP identity, origin, flags,
  policy, and credential binding
~~~

### 12.1. Two Important Properties: UP and UV

In WebAuthn, it is usually necessary to distinguish:

- **User Presence (UP):** there was interaction/confirmation that a user is present, such as touching a key; **it does not mean the user's identity was checked via PIN or biometrics**.
- **User Verification (UV):** the authenticator verified the user locally using an appropriate method, such as a PIN or biometrics, and reflects that property in the verified evidence.

A **touch-only security key** can provide strong possession evidence, but does not by itself create two factor categories without an additional verification mechanism. A **multi-factor cryptographic authenticator** can combine control of a private key with an activation/UV step and provide evidence to the verifier through an appropriate ceremony.

### 12.2. Do Not Miscount PIN, Biometrics, and Passkey as Infinite Independent Layers

A login using a passkey with UV should not be reported naively as:

~~~text
1. Has device
2. Has face
3. Has fallback PIN
=> always three independent factors
~~~

PIN and biometrics in this case may be **two alternative ways** to unlock the same authenticator—not two factors that must both be used in every session. The verifier must confirm **which policy was enforced during that authentication event**, rather than summing every option listed in a settings menu.

### 12.3. Synced Passkeys vs. Device-Bound Passkeys

For passkeys:

- **Device-bound credentials** and **synced credentials** can differ in private-key export/sync capability, device management, and recovery paths.
- Syncing can improve usability and recovery, but brings the sync account, other devices, and recovery process into the threat model.
- **Phishing resistance** from origin/RP binding and signatures does not mean all passkeys share the **exact same** assurance level regarding key protection, attestation, or device policy.
- You must verify the **challenge, signature, RP ID, origin, and required flags such as UV**, rather than checking only a "login succeeded" SDK response.

Independence or assurance must never be judged solely by a "passkey" icon in the UI.

## 13. Device Independence Is Not Factor Independence

Common scenarios:

| Scenario | Two Separate Devices? | Two Factor Categories? | Assessment |
| --- | --- | --- | --- |
| Two separate TOTP tokens | Yes | Usually no | Same possession category |
| Password on laptop + separate FIDO touch key | Yes | Can be | Knowledge + possession; review configuration and policy |
| Password and TOTP app on one phone | No | Can be | Different categories, but must assess same-device compromise risk |
| Passkey with UV on one phone | No | Can satisfy MFA by design | Must inspect UV signal, key protection, and verification flow |
| Two PINs on two devices | Yes | No | Both belong to knowledge if only PINs are compared |
| Biometrics on phone and biometrics on laptop | Yes | Not automatically | Same inherence category |

**Conclusion:** the number of devices is an architectural detail, **not a factor count**. A system using two devices can still lack MFA; a hardware or platform authenticator with proper protections can provide multiple properties within one device.

## 14. Common Compromise Paths and Correlated Dependencies

When assessing MFA, map out paths by which an attacker can bypass both steps:

~~~text
                        Target Account
                              |
               +--------------+--------------+
               |                             |
           Password                    OTP / Passkey
               |                             |
        Password Vault                 Authenticator
               |                             |
               +--------------+--------------+
                              |
               One compromised cloud account?
               One unlocked device?
               One phishing/relay flow?
               One helpdesk recovery path?
                              |
                              v
                       Dependency Risk
~~~

### 14.1. Attacking an Unlocked Device

If a device holds both the password manager and the authenticator, an attacker who gains full control of an active session can:

- Read or autofill passwords from the unlocked vault.
- Retrieve OTP codes if the app/seed is accessible.
- Control a browser that holds a valid session.

This **does not prove all same-device MFA models are worthless**. Measures such as non-exportable keys, secure hardware, user verification for sensitive operations, and app isolation can substantially alter the risk. Still, it shows you must evaluate **device posture and when verification is required**, not just a "two-category" checklist.

### 14.2. Real-Time Phishing and Code Relay

Time-limited OTPs can still be phished and used immediately on the real site. An attacker does not necessarily need the long-term TOTP seed; they can capture a code for a specific session. Cryptographic authentication **bound to the genuine service/origin** defends against many traditional relay phishing attacks far better than manually entered OTPs.

However, **phishing-resistant authentication does not automatically prevent all attacks**: endpoint malware, post-authentication session hijacking, granting permissions to malicious apps, or weak recovery processes can still provide access paths.

### 14.3. Compromising the Recovery Provider

Two factors may belong to different categories yet both be reset via:

- A recovery email.
- A phone number vulnerable to SIM swap.
- A support workflow that only asks public personal details.
- An old logged-in session that does not require re-authentication.

An attacker may **never need to defeat both factors at the login screen** if they can enroll a new authenticator through a weak recovery path.

## 15. Factor Enrollment and Device Replacement Are Also Part of Assurance

A system with strong MFA at login that lets a new device be added via an insufficiently protected email link can have a severe vulnerability.

**Authenticator lifecycle:**

~~~text
      Initial identity proofing / registration
                         |
                         v
               Bind authenticator
                         |
                         v
                 Use at sign-in
                         |
                         v
        Re-verify for sensitive actions
                         |
                 +-------+-------+
                 |               |
                 v               v
          Replace device     Lose device
                 |               |
                 +-------+-------+
                         |
                         v
           Revoke / recover / re-enroll
                         |
                         v
               Audit trail and alerts
~~~

Checks required:

1. **Enrollment:** based on what evidence is a device/secret registered to the right account?
2. **Binding:** is the authenticator properly bound to the account and service?
3. **Activation:** is user verification required at the time of key use?
4. **Replacement:** how strong is re-authentication when replacing a phone/token?
5. **Recovery:** if all factors are lost, what evidence does recovery rely on?
6. **Revocation:** can a lost or suspected-compromised factor be revoked promptly?
7. **Notification:** who is alerted when an authenticator is added/removed, a number changes, or a backup code is used?
8. **Audit:** are events and actors logged without leaking secrets?

**The assurance of an entire account is often capped by the weakest remaining access or recovery path.**

## 16. Are Backup Codes a "Second Factor"?

A **recovery code / backup code** is typically issued so users can restore access when an authenticator is lost. It may be a one-time secret, but a backup code paired with a password should not automatically be treated as an **independent possession factor**, especially if:

- Codes are stored together with the password in the same vault.
- The verifier does not check a separate possession authenticator.
- The backup code allows **bypassing** the MFA step in recovery situations.

Backup codes must be generated with sufficient randomness, stored securely, usage-limited, revoked after use, and logged. Policy may treat them as a **controlled recovery mechanism**, not as grounds to claim every login uses two independent factor categories.

## 17. "Remember This Device" and Passwordless-Prompted Skips

Some systems allow remembering a device/browser after a user completes MFA. Subsequent visits may then rely on a **session cookie** or **trusted-device token**.

You must distinguish:

- Which factors were checked during the earlier sign-in?
- What does the current cookie/token prove: a previously authenticated session, a recognized browser/device, or an independent signed authenticator?
- When must the system require **step-up authentication** for sensitive actions?
- If the cookie is stolen, are session binding, lifetimes, revocation, and anomaly detection sufficient?

**Do not conclude every request uses MFA** just because an account "has 2FA enabled." Session policy and the **recency of verification** are part of assurance.

## 18. Authentication Assurance Is Not Simple Factor Addition

The concept of **Authentication Assurance Level (AAL)** is used in guidance frameworks such as NIST Digital Identity Guidelines to classify the trustworthiness of an authentication process. MFA is a vital component, yet **not sufficient** to assign an AAL merely by counting factor categories.

Assurance depends on:

| Component | Evaluation Question |
| --- | --- |
| **Authenticator type** | Is it a memorized secret, OTP, single-factor cryptographic authenticator, or multi-factor authenticator? |
| **Phishing resistance** | Is there cryptographic binding to the service/origin, or can codes be relayed? |
| **Key/secret protection** | Can keys be exported? Is there secure hardware or appropriate activation controls? |
| **User verification** | Is the user verified when using the authenticator, and is that verification evidenced? |
| **Binding & enrollment** | Is the authenticator registered and bound properly to the account? |
| **Replay/rate limiting** | Are code reuse, OTP guessing, bulk PIN brute-forcing, and automated attacks blocked? |
| **Recovery & fallback** | Is there an easier way to regain the account than normal login? |
| **Session management** | How are cookies/tokens, re-authentication, timeouts, and revocation protected? |
| **Threat model** | Is the organization defending against phishing, SIM swap, lost devices, malware, or insider threats? |

**Additional distinction:** **authentication** assurance does not by itself answer how real-world identity was vetted. Identity proofing, authentication, and federation are separate dimensions; an account using very strong MFA can still be registered under fake details if initial identity proofing failed to meet requirements.

For compliance requirements, use the definitions and criteria from the **exact standard version adopted by the organization** rather than inferring an AAL solely from example tables in this lesson.

## 19. Phishing Resistance Differs from Having Two Factors

| Method | Can Satisfy MFA? | Phishing-Resistant by Authentication Mechanism? | Key Considerations |
| --- | --- | --- | --- |
| Password + TOTP | Yes, if properly designed | **Not inherently** | Codes can be relayed |
| Password + SMS OTP | Yes in many models, with limitations | **Not inherently** | SIM swap, phishing, message forwarding |
| Password + push from registered device | Possible | Not by default | Push fatigue, accidental approval, binding |
| Passkey/WebAuthn with proper RP/origin | Can be a multi-factor authenticator if appropriate UV is required | **Phishing-resistant** when protocol is properly verified | UV, key protection, sync/recovery, origin |
| FIDO key with UP but no UV | Possession evidence | **Phishing-resistant** when protocol is properly verified | Needs another factor if policy requires MFA |
| Password + email OTP | Should not be assumed as independent MFA | Not inherently | Mailbox, recovery, shared access sources |

A **phishing-resistant** authentication protocol can still be weakened in configuration if the verifier skips checking origin/challenge/required flags, permits fallback to poorly protected OTP, or re-issues authenticators through a weak recovery process.

## 20. Designing Risk-Based Authentication Policies

No single combination fits every account. Policy should be based on the **impact of compromise**, user population, and recoverability.

| Impact Level | Reference Design Direction |
| --- | --- |
| General accounts, low-sensitivity data | Encourage strong authenticator enrollment, restrict weak passwords, support safe recovery |
| Accounts with personal/financial data | Require genuine MFA, rate limiting, factor-change alerts, and step-up for sensitive transactions |
| Employees accessing internal systems | Manage devices, accounts, and lifecycle; prioritize phishing-resistant authentication |
| High-privilege/admin accounts | Prioritize strong cryptographic authenticators, binding/UV policies, restrict weak fallbacks, monitor, and audit compliance |
| Break-glass / recovery accounts | Separation of duties, tested emergency procedures, audit logging, and appropriate physical/organizational controls |

This table offers methodological guidance rather than legal classification or security certification. Organizations must identify applicable standards, user environments, and specific risks.

### 20.1. Balancing Usability and Security

If MFA is too hard to use or easily locks users out of their accounts, users may look for workarounds, share codes, or rely on support agents to disable MFA. Therefore:

- Allow enrolling **multiple strong authenticators** as backups.
- Design understandable device-replacement flows without bypassing verification.
- Support accessibility and appropriate alternative options.
- Send notifications when factors are added/removed or risky activity occurs.
- Do not use "email codes for convenience" as an unconditional fallback for accounts needing high assurance.

## 21. Process for Evaluating a System Advertising "2FA"

Examine **actual paths** instead of reading only feature descriptions.

### Step 1 — Map Authentication Flows

Document every option:

- First login on a new device.
- Login on a remembered device.
- Re-authentication for sensitive actions.
- Login via linked/SSO accounts.
- Lost phone, lost key, or lost backup codes.
- Adding, replacing, removing, or disabling an authenticator.
- Changing email, phone number, password, and access permissions.

### Step 2 — Count by Actual Evidence

For each flow, build a table:

| Step | Evidence | Category | What Does the Verifier Check? | Can It Be Bypassed? |
| --- | --- | --- | --- | --- |
| 1 | Password | Knowledge | Checks memorized secret | By design |
| 2 | TOTP from registered seed | Possession/authenticator control | Seed + time-based code, guessing protection | By policy |
| 3 | CAPTCHA | Not a factor | Anti-bot challenge | Unrelated to factor count |

### Step 3 — Find Shared Compromise Paths

Ask the falsification question: **"If an attacker controls only X, can they pass both steps?"**

Test values of X at the design level:

- Recovery email.
- Phone number.
- Browser with an active session.
- Unlocked machine.
- Synced secrets vault.
- Helpdesk/account recovery.
- Account administration privileges or permission to enroll a new authenticator.

### Step 4 — Verify Protection Properties

- Does OTP have a time window, replay/rate limiting, and seed protection?
- Does the method provide **phishing resistance**?
- Are cryptographic credentials bound to the relying party and challenge?
- Does the authenticator require UV, and does the verifier actually verify the result?
- Can keys/seeds be exported/synced or reset via a weak channel?
- Are sessions reused for too long, and is step-up enforced for sensitive operations?

### Step 5 — Record Conditional Conclusions

Do not just write "2FA: Yes." A better conclusion is structured:

~~~text
Flow: login with password + TOTP
Factor categories: knowledge + possession (per registered mechanism)
Shared path: seed and password synced in the same vault
Phishing-resistant: no (manually entered OTP)
Recovery: email can replace factor; needs additional review
Conclusion: MFA by factor category, but assurance is
            reduced by shared storage and weak recovery
~~~

Do not include real secrets or active OTP codes in assessment records.

## 22. Case Study: "Two Steps, One Compromise"

A service requires a password and a code sent to email. That email also receives password-reset links. Users store the application password and the email password inside the same unlocked password manager.

The operations team claims "we already have 2FA, we just added a code-entry screen." Re-evaluation shows:

1. The application password is **knowledge**.
2. The email code proves **mailbox access**, not inherently control of a separate registered device.
3. The same session/machine or password vault can unlock both the app and the mailbox.
4. Email is also the app's **password recovery path**.
5. Once email is compromised, an attacker can reset the first factor and use the same email channel for the second step.

**Conclusion:** two screens are insufficient to rate this as independent MFA. The team must redefine requirements, select an appropriate possession or cryptographic authenticator, design controlled recovery, and check all bypass paths.

### 22.1. Improved Design

- Use an authenticator bound to the account, prioritizing phishing-resistant cryptographic mechanisms when risk is high.
- Enforce sufficiently strong re-authentication when enrolling/modifying authenticators.
- Do not let an insufficiently protected email automatically remove a second factor.
- Protect login sessions, alert on factor changes, and log audit events.
- Limit support-agent privileges; establish a recovery workflow with verification commensurate with the risk.

The key is **eliminating the shared attack path**, not merely adding another code box.

## 23. Pitfalls to Avoid

1. **"Two passwords are two factors."** Wrong category; both are knowledge.
2. **"Two devices are two factors."** Devices are not the unit of factor counting; two OTPs typically share the possession category.
3. **"Having biometrics and PIN on enrollment means every session uses both."** They may be alternatives; inspect the evidence of the specific session.
4. **"Every OTP is phishing-resistant."** Manually entered OTPs can be relayed immediately while still valid.
5. **"Email codes are always a possession factor."** You must assess mailbox protection, enrollment, and recovery paths.
6. **"Two factors must live on two physical devices."** Not strictly required; what matters is how evidence is protected and verified.
7. **"Two distinct categories are enough for the highest assurance."** Not enough; spoofing, phishing, binding, recovery, sessions, and policy still matter.
8. **"Touching a FIDO key means PIN/biometrics were checked."** UP does not equal UV.
9. **"Allowing MFA bypass via email recovery has no security impact."** Weak recovery can invalidate the entire design.
10. **"With MFA enabled, stolen session cookies are no longer dangerous."** Post-authentication session hijacking is a separate attack vector.
11. **"No need to examine the device once two factors are in different categories."** A shared device or sync vault can introduce high correlated risk.
12. **"Just count the number of questions or codes."** You must classify the **authentication evidence verified by the verifier**.

## 24. Paper Exercises

### Exercise 1 — Factor Classification

For each combination, state the evidence category, number of distinct categories, and whether it should by default be called MFA:

1. Password + security question about elementary school name.
2. Password + TOTP code from a registered app.
3. Fingerprint + face scan.
4. Two OTP codes from two different possession tokens.
5. Password + CAPTCHA + emailed code.
6. Password + FIDO key requiring touch only.
7. Passkey requiring UV via on-device PIN or biometrics.
8. Password + SMS code auto-forwarded to an email inbox.

**Hint:** do not add CAPTCHA or device count to the factor total. For email, SMS, and passkeys, state the **conditions or limitations that must be verified** instead of giving a flat yes/no solely from the product name.

### Exercise 2 — Mapping Shared Compromise Paths

A user stores their password and TOTP seed in the same sync account. Draw:

- The normal login path.
- The attacker's path when compromising the sync account.
- The recovery path when the phone is lost.
- Measures that reduce the risk of both factors breaking together.

**Completion criteria:** identify at least two shared dependencies and one testable protective or architectural change.

### Exercise 3 — Evaluating a WebAuthn Flow

A service uses FIDO/WebAuthn keys. Answer:

- How does the **UP**-only case differ from requiring **UV**?
- When can this authenticator count as a multi-factor authenticator?
- What checks must the verifier perform on the challenge, RP identity, origin, and signature?
- What changes in the threat model if credentials are synced across devices?

Do not assume a fingerprint icon in the UI means the verifier received UV evidence.

### Exercise 4 — Auditing Recovery

An organization uses password + security key for administrators, yet the helpdesk can disable the security key after the caller answers three personal questions. Determine:

- Why is this a bypass path?
- How much protection do the two login-screen factors still provide?
- What controls should be added for requester verification, approvals, alerts, and auditing?

### Exercise 5 — Writing an Assessment Conclusion

Choose any MFA mechanism and create a table containing:

| Required Field | Content to Document |
| --- | --- |
| Evidence 1 and factor category | Do not list only the input field name |
| Evidence 2 and factor category | Identify what the verifier checks |
| Authenticator and binding | Enrollment method, where secrets/keys are stored |
| Phishing resistance | Yes or no, and under what conditions |
| Correlated compromise paths | Device, sync vault, email, session |
| Recovery/bypass | Device replacement, backup codes, support agents |
| Conclusion | MFA by which categories; assurance limitations |

## 25. Self-Check Questions

**Q:** A user goes through three screens: password, PIN, and security question. Does the system have three factors?

**A:** No. All three steps rely on knowledge; screen count does not change the factor category.

**Q:** Must two factors reside on two different devices?

**A:** No. A multi-factor cryptographic authenticator can exist on a single device; what matters is the verified evidence, key protection, and shared compromise paths.

**Q:** Is password + TOTP always phishing-resistant?

**A:** No. Manually entered OTP codes can be captured and relayed in real time. Cryptographic binding to the service/origin is needed to defend more effectively against this type of phishing.

**Q:** Why isn't an emailed code automatically counted as an independent possession factor?

**A:** Mailbox access may depend on the same password, the same session, or also serve as the account recovery path. You must check what the verifier validates and what compromise paths exist.

**Q:** Are UP and UV in WebAuthn the same?

**A:** No. UP reflects user presence/interaction; UV reflects the authenticator locally verifying the user via a supported method. UP alone does not prove PIN or biometrics were required.

**Q:** Are two factors from different categories guaranteed to be independent if a device is fully compromised?

**A:** No. Two categories can still share a dependency on one device, sync vault, or recovery path. Correlated risk must be assessed beyond category classification.

**Q:** What is the issue if login MFA is strong but recovery only requires email?

**A:** An attacker can take the recovery path to reset or replace the authenticator, avoiding having to defeat both factors at the login screen.

**Q:** Why isn't "2FA enabled" enough to confirm an authentication assurance level?

**A:** You still need to assess authenticator type, secret/key protection, phishing resistance, binding, replay/rate limiting, user verification, recovery, and session management against the applicable standard.

**Q:** Should CAPTCHA, a familiar IP, and a "Did you try to sign in?" prompt be counted as separate factors?

**A:** Not automatically. Those are usually anti-bot controls, contextual signals, or interactions. Only when a mechanism provides and verifies evidence from a genuine authenticator should the corresponding authentication factor be considered.

## 26. Summary

**Factor independence** does not mean merely "two questions," "two codes," or "two devices." To evaluate MFA properly, answer three layers of questions:

1. **Classification:** which **categories of authentication evidence** does the system actually verify?
2. **Independence against threats:** can the pieces of evidence be compromised together via one device, one secret vault, one phishing session, or one weak recovery path?
3. **Assurance level:** does the mechanism provide key protection, phishing resistance, proper user verification, replay protection, secure enrollment/replacement, and sound session management?

**Remember:** **Do not count steps, codes, or devices in place of counting factors.** Two distinct categories are an important requirement of MFA, yet **insufficient to claim high assurance**. Evaluate the real evidence the verifier receives, shared compromise paths, and the entire authenticator lifecycle—especially enrollment, recovery, and bypass mechanisms.
