# Knowledge, Possession, and Biometric Factors

**Multi-Factor Authentication (MFA)** is a method of verifying user identity using **at least two factors from different categories**. The three commonly encountered foundational categories are **knowledge factors** (*something you know*), **possession factors** (*something you have*), and **inherence or biometric factors** (*something you are*).

Understanding these three categories properly matters more than counting login screens. Someone can enter two passwords in a row yet still use only **one factor category**. Conversely, a single device can combine a **cryptographic key protected on the device** with **PIN or biometric verification** to satisfy a multi-factor authentication approach, depending on system design and policy.

This lesson belongs to the **Multi-Factor Authentication Fundamentals** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, focusing on **the nature of multi-factor authentication and related factors**. This is **general information security** knowledge applicable to personal accounts, online services, devices, enterprises, and identity systems; **independent of any specific programming language, framework, or technology platform**.

After this lesson, learners can:

1. Correctly classify knowledge, possession, and biometric factors, including easily confused scenarios.
2. Explain why **two login steps** do not guarantee **two independent factors**.
3. Analyze benefits, weaknesses, and attack types for passwords, OTPs, security devices, and biometrics.
4. Understand how **passkeys/WebAuthn** can combine possession with local user verification and why they differ from OTP codes.
5. Propose ways to **enroll, replace, recover, and revoke** factors without creating bypasses weaker than MFA.
6. Evaluate an MFA approach by phishing resistance, device-loss risk, privacy, and accessibility.

## 1. Three Factors Are Three Different Categories of Evidence

The principle of MFA is combining **forms of evidence hard to compromise in the same way**, not merely adding interactions.

| Factor Category | Core Question | Examples | Typical Risks |
| --- | --- | --- | --- |
| **Knowledge** | What does the user **know**? | Password, passphrase, PIN, secret answer | Guessing, phishing exposure, reuse, recording |
| **Possession** | What object or medium does the user **control**? | FIDO security key, smart card, device holding private key, OTP generator app | Lost/stolen device, secret copying, SIM hijacking, session theft |
| **Biometrics / inherence** | What physical or biological trait does the user **have**? | Fingerprint, face, iris; some systems use voice | Sample spoofing, recognition errors, biometric exposure, coercion |

The three categories serve for **factor classification**. No single category is inherently stronger than another in all situations. For instance, an OTP app storing secrets on a phone is weaker against phishing than a security key verifying website origin, even though both belong to possession.

### Quick Distinction Examples

- **Password + security question:** two pieces of information to remember, yet **the same knowledge category**.
- **Password + OTP code from a phone app:** typically **knowledge + possession**, if the app and secret are properly bound and managed independently.
- **Password + SMS OTP:** often presented as two factors, yet possession via phone number carries **SIM swap** and message redirection risks.
- **Physical security key + unlock PIN:** can combine **possession + knowledge**, depending on the authenticator and protocol verification.
- **Device with passkey + on-device fingerprint verification:** can combine **possession + biometrics** in a multi-factor cryptographic process.
- **Facial recognition twice in a row:** still only **one factor category**.

A factor has value when the system **actually verifies the evidence** and knows that evidence is bound to a registered identity, rather than merely asking the user to perform an action.

## 2. Distinguishing Identification, Authentication, Factor, and Authenticator

Terms are often used interchangeably yet serve different purposes:

| Term | Question It Answers | Examples |
| --- | --- | --- |
| **Identification** | Who does the party requesting access claim to be? | Username, email, employee ID |
| **Authentication** | Is there reliable evidence that the person controls this identity? | Verifying password, OTP, or key signature |
| **Authentication factor** | Does the evidence belong to knowledge, possession, or biometrics? | Knowing PIN, holding security key, matching fingerprint |
| **Authenticator** | Specific device, software, or mechanism used to prove a factor | OTP app, FIDO key, device storing passkey |
| **Authorization** | What is the authenticated identity allowed to do? | Reading data, approving transactions, administering |
| **Login session** | How does the system maintain authentication across requests? | Session cookie or time-bounded token |

**A username is not an authentication factor.** Knowing someone's email does not prove you are that person. Nor is CAPTCHA an MFA factor: it can curb automation, yet does not prove account ownership.

**An authentication step** is an interaction in a workflow; **an authentication factor** is a category of evidence. One cannot conclude MFA exists simply because a user passed through two screens.

### Concept Diagram

~~~mermaid
flowchart TD
    A[User declares identity] --> B[System requests evidence]
    B --> C{Which category does evidence belong to?}
    C --> D[Knowledge]
    C --> E[Possession]
    C --> F[Biometrics]
    D --> G[Evaluate independence, reliability, and binding]
    E --> G
    F --> G
    G --> H{Meets MFA policy?}
    H -- Yes --> I[Create session with appropriate permissions]
    H -- No --> J[Prompt for another factor or deny]
~~~

The diagram only describes **evaluation logic**. Real systems also need risk policies, attempt limits, anomalous login monitoring, and post-authentication session protection.

## 3. Knowledge Factors: What the User Knows

A knowledge factor is a secret or piece of information the user must know to authenticate. Familiar examples:

- **Password:** a secret string registered with an account.
- **Passphrase:** a long phrase, often easier to remember than a random character string when created properly.
- **PIN:** a short code used to unlock a card, device, or authenticator.
- **Security question answers:** categorically knowledge, yet usually **not strong enough** due to being easy to guess, look up, or keep secret long-term.

### Advantages

- Requires little specialized hardware.
- Can be changed or reset via controlled workflows.
- Easy to deploy across many types of services.
- Can serve as an extra factor when paired with a trustworthy possession authenticator.

### Limitations

- Users may pick weak secrets or reuse them across places.
- Passwords can be harvested via fake websites, phishing emails, malware, or data breaches.
- When entered on untrusted devices, secrets can be recorded.
- Secrets can leak through sharing, screenshots, unprotected notes, or observation during entry.

**Two passwords do not create two factor categories.** Similarly, a password plus a user-memorized PIN remains in the knowledge category without independent possession evidence.

### Is a PIN Always a Second Password?

No. A **device or security key PIN** is often verified **locally only to unlock permission to use a cryptographic key**. An online service may receive only a **cryptographic assertion** signed by the registered key, never receiving the PIN. In a proper design, the PIN both proves knowledge to the authenticator and enables the device to prove key possession.

Conversely, if a website simply asks for a password and then asks for another static server-stored PIN, both remain primarily **knowledge information**.

## 4. Designing and Operating Knowledge Factors Securely

A password does not automatically become safe because another factor stands behind it. A sound MFA approach still protects knowledge factors:

1. **Encourage long, hard-to-guess secrets**, aligned with system policy.
2. **Block common or breached passwords** using protected check mechanisms.
3. **Allow password managers** and support secure autofill where suitable.
4. **Rate-limit attempts and defend against password guessing**, rather than relying solely on character complexity rules.
5. **Never send passwords over email, chat, or logs**; never display them back in support outputs.
6. **Do not force arbitrary periodic password rotations** absent signs of risk or an evaluated compliance mandate.
7. **Protect password reset steps** because attackers can bypass normal sign-in through a weak reset path.

**Questions like "pet's name" or "first school"** are generally unsuitable as strong protection: details may appear on social media, be known by acquaintances, or be guessed via target research. If used for account support, treat them as very weak signals, never replacing an independent factor.

### Illustrative Scenario

A user uses the same password on services A and B. Service A suffers a database breach, and attackers try the password on B. If B uses only passwords, the account is easily taken over. If B requires an additional independent possession factor, knowing the password **is not enough** to complete sign-in; that is the practical benefit of MFA.

However, if B's **"forgot password" workflow automatically bypasses MFA** via an easily compromised email, the benefit can be nullified. Thus, security depends on the **account and recovery lifecycle**, not just the login screen.

## 5. Possession Factors: What the User Controls

Possession factors rely on the user's ability to **hold and use a device, secret-bearing object, or cryptographic key** bound to the account. Examples:

| Medium | Evidence Typically Used | Important Notes |
| --- | --- | --- |
| **FIDO2/WebAuthn security key** | Signing a challenge with a registered private key | Strong phishing resistance when used with proper protocol and website origin |
| **Smart card / cryptographic card** | Accessing protected keys/certificates | Requires issuance, PIN, reader, and revocation management |
| **TOTP generator app** | Code based on registered secret and time | Codes can be entered on fake sites for relay |
| **HOTP device/token** | Code using counter and registered secret | Requires counter sync and attempt limits |
| **Push-receiving app** | Challenge response on registered device | Must prevent blind approval and push fatigue |
| **Phone receiving SMS OTP** | Ability to receive texts at registered number | Vulnerable to SIM hijacking, forwarding, and telecom infrastructure |
| **Device with hardware-protected cryptographic keys** | Performing signing / proving key control | Must understand device-bound, backup/sync, and unlock policies |

A phone is **not automatically** a possession factor merely because the user holds it. The system must have a way to **verify the device or the secret/key tied to the registered device**, while controlling risks of copying or transferring control.

### Does Possession Mean Uncopyable?

Not always. **TOTP secrets** can be backed up or imported onto multiple devices. If the secret is copied, an attacker can generate identical codes without holding the victim's phone. Meanwhile, a private key held in export-resistant hardware can be harder to copy, yet **stolen devices** or **weak account recovery workflows** remain risks.

Therefore, distinguish:

- **Possessing a physical object**.
- **Controlling a copyable secret**.
- **Controlling a cryptographic key designed to resist extraction**.

All are used to prove possession, yet **assurance levels are not equal**.

## 6. OTP: Same Possession Category, Different Mechanisms and Protection Levels

**One-Time Password (OTP)** is a code used for one verification attempt or a defined time/counter window, with expiration and reuse-prevention rules.

### TOTP — Time-Based

**Time-based One-Time Password (TOTP)** is typically derived from a **shared secret** and a clock. When a user registers an authenticator app, the service and app share an initial secret. Each side uses that secret with time to compute codes.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as OTP App
    participant S as Service
    U->>S: Enroll OTP factor
    S-->>A: Initial secret over protected enrollment channel
    Note over A,S: Both sides hold shared secret
    U->>A: Open app
    A-->>U: Display current TOTP code
    U->>S: Enter code
    S->>S: Verify secret, time, attempt limit
    S-->>U: Succeed or deny
~~~

**TOTP requires no network connection to generate codes** once enrolled, yet phone and service clocks must stay reasonably synced. If an enrollment QR code is scanned on a fake page or the seed leaks, attackers can generate codes themselves.

**Short-lived codes do not mean phishing-resistant.** Attackers can ask users to type the code on a fake page and relay it to the real service while still valid.

### HOTP — Counter-Based

**HMAC-based One-Time Password (HOTP)** relies on a shared secret and an event counter. The verifier must track, synchronize, or allow a bounded counter window. TOTP can be seen as an OTP approach deriving counters from time, yet **operational behavior and sync conditions differ**.

### SMS OTP — Convenient Yet with Distinct Risks

SMS OTP helps users lacking security keys or dedicated authenticator apps. However, SMS faces risks:

- **SIM swap / port-out:** attackers hijack SMS delivery for the phone number.
- **SMS redirection or reading:** via device/infrastructure weaknesses or unprotected notification syncing.
- **Phishing and relayed codes:** users enter codes into fake pages themselves.
- **Phone number changes:** numbers can be reclaimed, reassigned, or leave the user's control.
- **Accessibility:** users do not always have cellular coverage, roaming, or a stable phone number.

SMS can be **better than password-only in many cases**, yet should not be assumed to match the assurance of a FIDO key verifying website origin.

### Is Email OTP Guaranteed to Be an Independent Factor?

No. A code sent to email **does not inherently prove an independent possession factor**. If the user signs in to email with the same password, email is open in the same session, or attackers already compromised the mailbox, codes can be read without any new factor. One must evaluate **mailbox security, sessions, and independence**, rather than concluding strong MFA solely from having a "second code."

## 7. Push Approval and Authentication Fatigue Risk

Some services send a notification to a registered app: "Do you want to approve this sign-in?". Push can be convenient, yet brings issues:

- Attackers knowing the password can **send repeated requests** until the user taps mistakenly.
- Users may tap **approve** simply to silence alerts.
- Notifications showing only "Approve/Deny" without context leave users unaware where the request came from.
- Devices showing notifications on lock screens may be interacted with by the wrong person, depending on configuration.

Quality improvements:

1. **Number matching**: the user enters or picks a number displayed in the legitimate login session.
2. **Context display**: app, region, device, or time—and reminding users not to approve unless they initiated it.
3. **Rate limiting**, anti-spam, and detecting multiple denials.
4. **Reporting suspicious sign-ins** right from the prompt.
5. **Requiring device unlock** or local user verification when appropriate.
6. **Prioritizing phishing-resistant authentication** for high-risk accounts.

Number matching **reduces push fatigue risk**, yet does not equal WebAuthn-level phishing resistance. Attackers controlling a phishing session can try to display or trick users into confirming a real challenge.

## 8. Biometrics: Inherence Factors

Biometric factors use a **biological or behavioral trait tied to the body** to compare against an enrolled template. Common types:

| Type | General Recognition Approach | Limitations to Consider |
| --- | --- | --- |
| **Fingerprint** | Comparing fingerprint features captured by sensor | Wet hands, scratches, physical spoofing, false results |
| **Face** | Analyzing facial features via camera/sensor | Photos/videos/masks, lighting, appearance changes |
| **Iris** | Comparing iris patterns | Specialized hardware, capture conditions, accessibility |
| **Voice** | Analyzing vocal traits and pronunciation | Audio replay, synthetic voices, noise, illness |
| **Behavioral traits** | Keystroke dynamics, interaction, or movement | Varies by context; often better as risk signal than primary factor |

Not every "person recognition" technology achieves the same reliability. Sensor quality, data processing, anti-spoofing, and error policies determine assurance.

### Biometrics Are Not Secrets Like Passwords

Fingerprints can be left on objects; faces appear in public; voices can be recorded. Therefore, **biometric traits cannot be treated like easily changeable secret strings**.

The strength of biometrics is **being tied to the user and convenient**. The weakness is **difficulty revoking or changing** if template data leaks, vulnerability to spoofing, and privacy risks.

Many secure designs use biometrics **to unlock an authenticator or cryptographic key on the device**, rather than sending raw fingerprint/face images to a service as remote login proof.

## 9. Recognition Probabilities, Presentation Attacks, and Liveness

Biometrics perform **probabilistic matching**, not exact bit-for-bit checks like passwords. Two basic concepts:

- **False Acceptance Rate (FAR):** rate at which a system wrongly accepts an unauthorized person or sample under defined evaluation conditions.
- **False Rejection Rate (FRR):** rate at which a system wrongly rejects a valid person under defined evaluation conditions.

Adjusting matching thresholds can **increase strictness while reducing convenience**, or vice versa. One should not compare FAR/FRR figures across two different products if test conditions and measurement methodologies are not equivalent.

### Presentation Attack

A **presentation attack** is attempting to present a fake artifact or signal to a sensor to gain acceptance, for example:

- Using prints/photos/videos to fool a weak facial recognition system.
- Using materials mimicking fingerprint ridges.
- Replaying audio or using synthetic voices against voice systems.
- Using other means to deceive a sensor about a live human's presence.

**Presentation Attack Detection (PAD)** and *liveness detection* are measures to reduce this risk. However, **no technology is considered immune to all spoofing**. Anti-spoofing must be validated using test data suited to the deployment context.

### Biometrics and Diverse User Groups

Sensors may perform differently across lighting, image quality, age, health conditions, occupations, or demographic groups. MFA designs must offer **safe alternatives** for people unable or unwilling to use biometrics, rather than locking them out of the service.

## 10. Local Biometrics vs. Remote Authentication Are Not the Same

A common misconception is: "The user unlocked their phone with a fingerprint, so the server received their fingerprint." In many modern systems, this is **false**.

A typical flow:

1. The device already holds an **authenticator** or private key used to authenticate with the service.
2. The user scans a fingerprint/face or enters a PIN **on the device**.
3. The device verifies the user locally.
4. On success, the authenticator is allowed to use the private key to sign a service-bound challenge.
5. The service verifies the **signature and authenticator assertion data**, without receiving raw fingerprint images or facial data.

~~~mermaid
sequenceDiagram
    participant U as User
    participant D as Device / Authenticator
    participant S as Service
    S->>D: Challenge and service identity
    D->>U: Prompt for PIN or biometrics
    U->>D: Local verification
    D->>D: If valid, authorize private key usage
    D-->>S: Cryptographic response signing challenge
    S->>S: Verify signature, origin, and policy
    S-->>U: Issue or deny session
~~~

This model reduces the need to **centralize biometric data on servers** and can increase phishing resistance if the protocol supports proper origin binding. Even so, systems must protect devices, cryptographic keys, new-device enrollment, and revocation.

**Do not assume every system using facial recognition works this way.** A service might upload images/features to a server for matching. That is a different data-processing model requiring additional evaluation of privacy, templates, and anti-spoofing.

## 11. Two-Step, Two-Factor, and Multi-Factor: Don't Count Screens

**2FA (Two-Factor Authentication)** is the MFA case using two factor categories. **MFA** can use two or more categories, yet the focus is **sufficient independent evidence types**, not the highest step count.

| Workflow | Classification | Why |
| --- | --- | --- |
| Password + second password | **Not true 2FA** | Same knowledge category |
| Password + security question | **Not true 2FA** | Same knowledge category |
| Password + TOTP from registered authenticator | **Usually 2FA** | Knowledge + possession |
| Password + SMS OTP to registered number | **Often used as 2FA, with weaknesses** | Knowledge + number/device possession, telecom-dependent |
| Password + email OTP | **Insufficient to conclude** | Mailbox may not be independent; session/password-dependent |
| Smart card + card PIN | **Can be 2FA** | Card possession + PIN knowledge |
| Passkey with fingerprint user verification | **Can be multi-factor in one authenticator** | Cryptographic key + inherence verification |
| Fingerprint + facial recognition | **Two checks of same category** | Both are biometrics |
| GPS location + IP address | **Context signals, not MFA by themselves** | Do not directly prove one of the three independent categories |
| CAPTCHA + password | **Not MFA** | CAPTCHA resists automation, not an identity factor |

Step count **does not equal factor count**. Some **single-step MFA** designs occur in one authenticator interaction while binding multiple factors; conversely, two consecutive screens may still belong to one category.

### Are Two Devices Guaranteed to Be Two Factors?

No. If both devices only prove **possession** without another factor, it remains **one factor category**. Using two security keys increases redundancy, yet does not create knowledge or biometrics.

Conversely, a single device **can** combine evidence categories. What matters is the **verification and binding mechanism**, not the count of phones or USB sticks.

## 12. Independence Between Factors: The Essence of MFA

Suppose a user has a password and an OTP app. If an attacker only knows the password, they still need OTP control to sign in. That is the benefit of independence.

Yet independence can be eroded:

- The same malware-infected device can expose passwords, OTP codes, and session tokens.
- Email used to reset passwords and disable MFA may stay logged in on the compromised device.
- Support staff may bypass the second factor by trusting easily found personal info.
- OTP secrets may be backed up unprotected or exported to an uncontrolled device.
- A hijacked login session can be reused even if the attacker lacks all initial factors.

### Evaluating Independence with Questions

1. Can each factor be stolen via the **same single incident**, or are two distinct attack paths needed?
2. Can compromising one factor **reset the other** without extra protection?
3. Do both factors rely on the **same secret or the same session**?
4. Can users detect or reject authentication requests initiated by someone else?
5. Upon device loss, does recovery turn MFA into single-factor authentication?
6. Is factor nature **proved by the protocol and verifier**, or merely self-labeled by the UI?

**No MFA completely eliminates account takeover risk.** It aims to lower the probability that a single failure suffices for takeover and raise detection and prevention capability.

## 13. Where Do Passkeys and FIDO/WebAuthn Keys Sit in the Three Categories?

A **passkey** is a login credential based on **public-key cryptography**, typically used with FIDO2/WebAuthn. The service stores the **public key**, while the authenticator controls the **private key**. At login, the authenticator signs a service-bound challenge; the server verifies the signature and related metadata.

Points to distinguish:

- **Private key controlled by the authenticator** proves the **possession** or authenticator-control factor.
- **PIN, fingerprint, or face** can act as a local **user verification (UV)** step authorizing key use.
- **User presence (UP)** such as touching a key does not necessarily equal user verification via knowledge or biometrics.
- **WebAuthn/FIDO** binds authentication to the **service origin (origin/RP ID)**, reducing attackers' ability to relay credentials via fake pages.
- **Synced passkeys** across device ecosystems have different protection and recovery models than **device-bound keys**; both sync accounts and new-device enrollment must be assessed.

### Does a Passkey Automatically Mean Two Factors?

**Not every case is the same.** An authenticator requiring only a touch for presence does not necessarily prove additional knowledge or biometrics. Meanwhile, an authenticator with proper local user verification can combine **possession + PIN/biometrics** into multi-factor authentication.

One must rely on **system policy, user verification data, and authenticator assurance**, rather than assuming MFA simply upon seeing the word "passkey."

### Is a Fingerprint Sent to the Website?

In the common WebAuthn model, **no**. Websites receive cryptographic proof, not fingerprint templates. This is an important privacy benefit. However, that does not mean every biometric service on the internet is designed via WebAuthn.

## 14. Conventional MFA vs. Phishing-Resistant MFA

**Phishing** is tricking users into revealing secrets, verification codes, or approving an attacker-initiated action. Phishing resistance depends on the **protocol**, not just the factor count.

### Example of Relayable OTP

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Phishing Site
    participant S as Real Service
    U->>P: Enter username and password
    P->>S: Forward username and password
    S-->>P: Prompt for OTP
    P-->>U: Display OTP prompt
    U->>P: Enter TOTP code
    P->>S: Forward still-valid OTP
    S-->>P: Sign-in succeeds absent other defenses
~~~

The scenario depicts a **risk**: the user still uses two factors, yet can be tricked into feeding authentication outputs into a spoofed session. TOTP reduces long-term reuse, yet **does not automatically guarantee binding to the legitimate website**.

### Why Does WebAuthn Resist Phishing Better?

With WebAuthn, the cryptographic response is bound to the **website origin and challenge**. A phishing site on a different origin cannot easily use authentication as if it came from the real origin. This is the property of **phishing-resistant authentication**.

Still, systems must protect:

- Compromised devices or unauthorized physical operation.
- Enrollment workflows for adding authenticators.
- Account recovery workflows.
- Post-login session cookies/tokens and app permissions.
- Social engineering urging users to perform legitimate actions themselves, such as transferring funds.

**Phishing resistance does not mean immunity to all attacks.** MFA protects the authentication step, while session management and sensitive-action approvals remain separate layers.

## 15. Biometrics and Privacy: Particularly Sensitive Data

Biometric data can identify people and is hard to replace once exposed. Good design asks:

| Issue | Questions to Verify |
| --- | --- |
| **Purpose** | Why collect biometrics instead of using another factor? |
| **Minimization** | Can verification occur locally, sending only cryptographic proof? |
| **Storage** | Does the system store raw images or feature templates? Are encryption and access control enforced? |
| **Retention** | How long is data kept and when is it deleted? |
| **Consent and choice** | Are users clearly informed and offered alternatives? |
| **Access** | Who can view, extract, or use templates? |
| **Sharing** | Is data given to third parties or repurposed? |
| **Incidents** | If templates leak, how is harm limited when users cannot change their faces? |
| **Error rates** | Are false accept/reject rates and anti-spoofing validated? |

A **biometric template** is a feature representation for matching, not necessarily a raw photo; however, **templates remain sensitive data**, not automatically harmless just because they do not look like photos.

Prefer **on-device processing and protection** when design permits, yet also evaluate specific architectures. Do not claim "data never leaves the device" for a product without verifying actual operation.

### Right to Change and Delete

Users can change passwords, revoke security keys, and delete registered authenticators. With fingerprints/faces, replacement is not that simple. Therefore, on suspected biometric exposure, responses typically involve **changing authenticator usage or protection, revoking affected keys/devices, and tightening matcher controls**, rather than "changing fingerprints" like passwords.

## 16. Factor Lifecycle: Enrollment, Usage, Replacement, Revocation, Recovery

A system may authenticate strongly at sign-in yet still fall if someone can easily **enroll a new factor** or **disable MFA**.

~~~mermaid
flowchart LR
    A[Verify identity before enrollment] --> B[Bind authenticator to account]
    B --> C[Verify user controls factor]
    C --> D[Use at sign-in]
    D --> E[Monitor and manage devices]
    E --> F{Lost, changed, or suspected compromise?}
    F -- No --> D
    F -- Yes --> G[Secure revocation / replacement / recovery]
    G --> B
~~~

### Initial Enrollment

- Authenticate with sufficient assurance before adding factors.
- Ensure enrollment takes place on the **legitimate service** over a secure connection.
- Verify the user **truly controls the new authenticator**, rather than entering an unverified phone number/email.
- Send new-enrollment notifications via appropriate channels to help detect unauthorized additions.
- Allow users to manage their authenticator list with device names/types/dates without exposing secrets.

### Replacement or Revocation

- When a phone/security key is lost, **revoke the lost authenticator** as soon as possible.
- When changing phone numbers, do not treat receiving SMS at the new number as sufficient proof if the account shows risk signs.
- When biometrics change on a device, consider policies requiring keys/sessions to re-verify.
- If anomalous enrollment is detected, inspect both **active sessions and recovery mechanisms**.
- Consider invalidating sessions or elevating authentication requirements after major factor changes.

### Account Recovery Is a Critical Line of Defense

Common approaches include:

- Pre-registered **backup authenticators**.
- **One-time recovery codes** issued and stored separately and securely.
- **Recovery workflows with sufficiently strong identity proofing**, waiting periods, or extra approvals when risk is high.
- **Logged and audited support procedures**, not merely trusting easily found personal info.

Recovery codes are **sensitive recovery instruments**, not to be treated by default as independent MFA factors or replacements for all verification checks. If anyone holding a code can disable MFA, that code needs protection equivalent to a master key to the account.

**Core rule:** a weak recovery path can nullify the entire benefit of login MFA.

## 17. Risk-Based MFA and Step-Up Authentication

Not every account or action carries the same risk. Requirements can be tiered:

| Situation | Protection Goal | Selection Direction |
| --- | --- | --- |
| Everyday personal accounts | Reduce takeover from leaked passwords | Usable MFA; encourage phishing-resistant options where available |
| Staff accessing sensitive data | Protect information and sessions | Strong mechanisms, device management, and login monitoring |
| Privileged administrators | Mitigate high-impact phishing/takeover | Prioritize phishing-resistant auth and strict recovery controls |
| Funds transfer or security-setting changes | Block unauthorized post-login actions | **Step-up** and binding to action/transaction |
| Shared devices or kiosks | Limit session exposure and device takeover | Environment-appropriate login/logout and auth design |
| Users without smartphones | Ensure accessibility | Hardware keys and suitable safe backups |

**Step-up authentication** requires re-authentication or higher assurance before sensitive actions. For example, a signed-in user wants to change the phone number receiving OTPs; the system can require a previously registered authenticator or an appropriately trustworthy method.

Sending another OTP at transaction time **is insufficient** if codes can be relayed and users are not told **which action they are confirming**. For high-risk transactions, design **confirmation bound to transaction details** when technology permits.

### Context Signals Do Not Become New Factors by Themselves

IP, geolocation, browser, device address, time, typing speed, or activity history can help compute risk scores. They are typically **risk signals**, not automatically proving knowledge/possession/inherence.

**Adaptive authentication** can use signals to require extra factors when risk increases, yet an IP check should not be called a "second factor" without independent authentication evidence.

## 18. Comparing Combinations Against Real-World Threats

No single method is optimal for every organization. The table below is a **conditional qualitative assessment**, not product certification scores:

| Combination | Factor Categories | Phishing Resistance | Notable Characteristics |
| --- | --- | --- | --- |
| Password only | Knowledge | Low | Single secret can be leaked/reused |
| Password + security question | Knowledge + knowledge | Low | Adds no evidence category diversity |
| Password + SMS OTP | Knowledge + number/device possession | Limited | SIM swap, phishing, SMS delivery |
| Password + TOTP | Knowledge + authenticator possession | Limited | Codes can be relayed while valid |
| Password + push with number matching | Knowledge + device possession | Better than plain push, not phishing-resistant by default | Must protect app and prevent accidental taps |
| Password + FIDO key | Knowledge + key possession | Strong against fake-site attacks when properly configured | Manage key loss, enrollment, and recovery |
| FIDO key with PIN | Possession + local knowledge | Strong when WebAuthn/FIDO binds origin properly | PIN can be verified locally; UV policy matters |
| Passkey with local biometrics | Possession + biometrics | Strong when WebAuthn used properly | Website does not receive fingerprints; evaluate sync/recovery |
| Remote biometrics alone | Biometrics | Architecture-dependent; not inherently phishing-resistant | Data, error rates, spoofing, privacy |

A "strong" rating in the table **does not mean immunity**. For example, a FIDO key defends well against fake sites stealing passwords/OTPs, yet **cannot completely stop endpoint malware or hijacking of an authenticated session**.

## 19. Easily Confused Scenarios and How to Analyze Them

### Scenario A — Two Secrets, Still One Factor

A user enters a password then answers their elementary school name. Both are **knowledge**. Adding a question increases steps yet does not defend well against personal-info harvesting. Replace the second factor with a possession medium or cryptographic auth with appropriate user verification.

### Scenario B — Compromised Phone

Someone signs in with a password and TOTP stored on a phone. If malware on the device reads the password manager, OTPs, and sessions, the factors were breached through **the same single weak point**. MFA still helps in many scenarios, yet requires endpoint protection, session controls, and anomaly detection.

### Scenario C — SIM-Swapping Attacker

An attacker hijacks the phone number receiving SMS OTP and already has the password. Although the service displays "2FA enabled," both proofs can be satisfied. This does not negate all value of SMS; it highlights **varying assurance levels** among possession types.

### Scenario D — Face Recognition Unlocking a Passkey

A user taps "Sign in with passkey"; the device prompts for face recognition and signs the challenge. The website receives a **cryptographic response**, not necessarily facial templates. Analyze both **key control** and **user verification**, without labeling this method "biometrics-only."

### Scenario E — Lost Security Key

A user loses a FIDO key yet has a backup authenticator. The system lets them sign in via the bound backup and revoke the lost key. This is far better recovery than support **disabling MFA just because a caller knows a birth date**.

### Scenario F — Employee Tricked into Approving Push

An attacker has the password and sends repeated push prompts. The user taps approve out of annoyance. The system needs number matching, rate limiting, guidance to reject uninitiated prompts, and phishing-resistant methods for high-privilege groups.

### Scenario G — Biometrics Fails to Recognize Legitimate User

Someone injures a finger or facial recognition struggles under specific conditions. They need safe alternatives like a local PIN or another authenticator—**not bypassing MFA with weak personal data**.

### Scenario H — Password Changed, Old Session Still Active

A user changes their password and adds a FIDO key, yet a hijacked web session remains unrevoked. MFA protects **new authentications**, without automatically terminating old sessions. Session management, remote sign-out, lifetimes, and re-authentication on sensitive events are needed.

## 20. Common Mistakes When Designing MFA

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting two screens as two factors | False sense of security | Classify evidence by knowledge/possession/biometrics |
| Marketing password + security question as 2FA | Same knowledge category, easy to expose | Use a more independent factor |
| Treating SMS/TOTP as completely phishing-resistant | Codes can be relayed | Prefer origin-bound auth protocols when high assurance is needed |
| Allowing MFA disablement via email or guessable questions | Recovery weaker than login | Protect enrollment/recovery with strong verification |
| Centralizing raw biometrics unnecessarily | Leak and privacy risks | Prefer local verification when feasible |
| Treating fingerprints as rotatable passwords | Hard to revoke after template leak | Design template protection, key/device protections, and alternatives |
| Trusting contextless push approvals | Accidental user acceptance | Number matching, rate limits, fraud reporting |
| Uncontrolled addition of new devices | Attackers enroll own authenticators | Step-up, notifications, audit, risk limits |
| Lacking backup options | Users get locked out | Backup authenticators and protected recovery |
| Forcing everyone to use personal smartphones | Excludes users and raises privacy pressure | Provide device options and suitable support |
| Relying solely on MFA to protect the entire system | Ignores sessions, endpoints, and authorization | Apply defense in depth |
| Counting GPS/IP as a second factor | Confuses risk signals with auth evidence | Use risk signals to adapt requirements appropriately |
| Not testing denials and timeouts | Abnormal states fall into allow paths | Fail-closed per policy and test failure paths |

## 21. Checklist for Evaluating an MFA Approach

Before selecting or deploying MFA into operations, security teams and service owners should verify:

- [ ] Evidence belongs to **at least two different factor categories** when policy requires MFA?
- [ ] Each factor has **genuine verification** and is bound to the account?
- [ ] Can a single incident like password loss or mailbox takeover easily bypass the entire flow?
- [ ] Does the approach provide **phishing resistance** matched to the risk level?
- [ ] Where are credentials, private keys, OTP shared secrets, and biometric info protected?
- [ ] Are appropriate attempt limits, timeouts, replay defenses, and anomaly handling in place?
- [ ] Is local user verification (PIN/biometrics) tied to authorizing authenticator usage?
- [ ] Do workflows to **add, replace, and revoke** factors require sufficiently strong verification?
- [ ] Does **account recovery** risk creating a path weaker than normal MFA?
- [ ] Do users have backup authenticators and instructions for lost devices?
- [ ] Are alternatives available for users unable to use smartphones/biometrics?
- [ ] Is biometric data collection and storage necessary, minimized, and access-restricted?
- [ ] Are risky events like adding new devices, changing numbers, or disabling MFA notified and logged?
- [ ] Are anomalous login monitoring, session protection, and step-up for sensitive actions implemented?
- [ ] Are users trained **never to share OTPs, never approve unexpected pushes, and report incidents**?
- [ ] Has the approach been tested for **success, denial, timeout, lost device, and recovery**?

This checklist is a basis for discussion, not certification that a system meets every standard. Financial, healthcare, or critical infrastructure systems may require dedicated assessment against applicable laws and standards.

## 22. Self-Assessment Exercises

**Exercise 1 — Classification.** For each method, identify the primary factor category: password, security key PIN, smart card, TOTP app, face, fingerprint, SMS OTP, and security question.

**Exercise 2 — Two steps or two factors?** An app prompts for a password then the answer to a pet's name. Is this true MFA? What minimal change increases factor diversity?

**Exercise 3 — Independence.** Someone stores their password, TOTP secret, and recovery codes in the same unprotected note file on a computer. Analyze how a single incident defeats the factors.

**Exercise 4 — SMS and TOTP.** State two typical risks of SMS OTP and one common phishing risk shared by both SMS OTP and TOTP.

**Exercise 5 — WebAuthn.** Explain the difference between "a website receives a fingerprint template" and "a device verifies a fingerprint and signs a challenge." Why should not every passkey login be called MFA without knowing the user verification policy?

**Exercise 6 — Biometrics.** Define FAR and FRR; why does a facial recognition device need presentation attack detection and alternatives for people unable to use it?

**Exercise 7 — Push fatigue.** Someone receives 15 uninitiated login prompts. How should they respond? What measures should the security team add to curb repeated attacks?

**Exercise 8 — Recovery.** A service requires a FIDO key at login yet support disables MFA after a caller reads a birth date. Analyze the factor-lifecycle flaw and propose a replacement workflow.

**Exercise 9 — Context signals.** Why should IP, GPS, and new browser not be counted on their own as a "second authentication factor," even though they help adaptive authentication?

**Exercise 10 — Risk-based selection.** Propose login methods for regular staff and system administrators, noting trade-offs among phishing resistance, cost, usability, and recovery.

**Exercise 11 — Privacy.** A service wants to store raw facial photos of all users even though their devices already support local biometric verification. List questions on necessity, storage, sharing, revocation, and alternatives.

**Exercise 12 — Sessions.** A user enables MFA after an account compromise yet fails to revoke old sessions. Explain why risk persists and what additional steps to take.

### Hints to Check Key Conclusions

- Password + security question: **not two factor categories**.
- Password + independent TOTP: **usually MFA**, yet **not fully phishing-resistant**.
- Security key + device PIN: **can combine possession + knowledge** under a proper authentication protocol.
- Passkey with local fingerprint: websites typically receive **cryptographic proof**, not raw fingerprints.
- GPS/IP: **risk signals**, not one of the three authentication factors by themselves.
- Weak recovery design: **can collapse the entire value of MFA**.

## 23. Summary: Pick the Right Factors, Not Just More Steps

Three authentication factor categories address three distinct questions:

- **Knowledge:** What secret does the user know?
- **Possession:** Which authenticator or key does the user control?
- **Biometrics:** Which physical trait of the user is matched under an appropriate verification mechanism?

**Effective MFA** is not simply two screens, two passwords, or two codes. It combines **independent evidence**, binds each authenticator to an identity, defends against phishing at a suitable level, and governs the entire lifecycle of enrollment – usage – replacement – recovery – revocation.

A strong choice for high-risk environments typically prioritizes **phishing-resistant cryptographic mechanisms**, proper **user verification**, **device management**, and **secure recovery**. For diverse user bases, solutions must also ensure **accessibility** and minimize biometric data collection.

Most importantly: **security does not lie in the number of login actions, but in the quality, independence, attack resistance, and lifecycle management of authentication factors throughout the account's life.**

### Further Reading

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator concepts, assurance levels, multi-factor, phishing resistance, and authentication lifecycles.
- **OWASP Multifactor Authentication Cheat Sheet:** risks and operational practices for MFA, backups, recovery, resets, and raising assurance.
- **FIDO Alliance / WebAuthn:** public-key cryptography, origin-bound authentication, user presence, and user verification.
- **Applicable organizational/national data protection and privacy guidelines:** handling biometric data, storage, retention, and user rights.

Standards guidance can be updated; when designing a real system, always consult the **current effective document versions and specific legal requirements**, rather than treating every example in this lesson as a mandatory rule for all systems.
