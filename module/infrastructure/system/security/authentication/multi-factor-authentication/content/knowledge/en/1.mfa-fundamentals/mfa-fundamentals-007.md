# Distinguishing Authentication Factor, Authenticator, and Credential

## 1. Why Are These Three Concepts Easily Confused?

When signing in to an account, you may type a password, open a code-generator app, tap a security key, scan a fingerprint, or confirm on a phone. All appear in the authentication workflow, yet **do not serve the same role**:

- **Authentication factor** indicates *which category of evidence* is relied upon to prove someone is authenticating.
- **Authenticator** is *the specific mechanism, device, or software* the person uses to produce/provide evidence.
- **Credential** is *the data binding an account to an authentication mechanism, verifying it, or proving control over that mechanism*; in practice, this term has broad and narrow meanings that must be distinguished.

For example, someone unlocks their phone with a fingerprint and uses a **passkey** to sign in. The fingerprint is a biometric trait; the phone with key-management hardware/software acts as the authenticator; the private key and public-key registration record relate to the credential; the digital signature sent to the service is the **output/evidence of a single authentication**, not a fingerprint sent to the website.

Calling all five of those "factors" easily leads learners to falsely conclude that using two PINs is MFA, having an OTP app gives two factors, or possessing a public digital certificate suffices to prove identity.

This lesson belongs to the **Multi-Factor Authentication Fundamentals** chapter, focusing on **general security**: concepts apply to websites, email, banking, personal devices, enterprise systems, cloud accounts, and physical doors. The content is **independent of any specific programming language or technology platform**.

After this lesson, you can identify factors, authenticators, credentials, and authentication outputs in any scenario; distinguish two verification steps from two independent factors; evaluate whether an MFA method is phishing-resistant; and design secure enrollment, recovery, and revocation workflows.

## 2. Big Picture: "Who?", "Based on What?", "Using What?", "Checked Against What?"

Consider a scenario: user Mai signs in to her work account using a password and a FIDO2 security key. The system must answer distinct questions:

| Question | Concept | Example in Mai's Scenario |
|---|---|---|
| **Who is being identified?** | Identity/account | Account `mai@example.test` |
| **Based on what category of evidence?** | Authentication factor | Something Mai knows; something Mai possesses/controls |
| **Which mechanism is used to prove it?** | Authenticator | Memorized password; hardware FIDO2 key |
| **What data binds the mechanism to the account?** | Credential / credential record | Securely stored password verifier; registered public key and credential ID |
| **What evidence is sent during sign-in?** | Authenticator output / authentication proof | Password Mai types; digital signature for a challenge |
| **Who verifies the evidence?** | Verifier | Login service or identity provider |
| **After auth, what maintains the session?** | Session credential/token | Login session cookie issued by the system |

**Critical distinction:** An account/email only tells the system *who is authenticating*, without proving the sender is truly the account owner. A session cookie allows continuing an already-authenticated session; it **does not create an extra MFA factor**.

```mermaid
flowchart TD
    U[User bound to an account] --> A[Authenticator]
    F[Factor: know / have / are] --> A
    A --> O[Evidence for this authentication]
    C[Registration info / credential record] --> V[Verifier]
    O --> V
    V --> D{Verification succeeds?}
    D -- No --> X[Deny / rate-limit retries]
    D -- Yes --> S[Issue login session per policy]
```

The diagram is a **conceptual model**. Some systems check shared secrets, some verify public-key signatures, and some delegate authentication to another identity provider. The core requirement is knowing which data is **secret**, which is **public**, and which applies **only to the current authentication attempt**.

## 3. Exact Definitions, While Recognizing Everyday Usage

### 3.1. Authentication Factor

This is the **category of property/evidence** on which identity verification relies. The common model divides into:

1. **Something you know**: password, passphrase, PIN.
2. **Something you have or control**: security key, device holding cryptographic keys, app holding an OTP secret, device receiving codes over a registered channel.
3. **Something you are**: fingerprint, face, iris, or measured biometric trait.

A factor is a **classification of evidence nature**, not a device name. Thus "phone" is not a fourth factor category, and "six-digit code" is a form of output/proof, not a new factor type.

### 3.2. Authenticator

In standardized digital identity terminology, an authenticator is **something the user possesses/controls or a secret the user holds, used to prove identity**. It can be physical or logical:

- A memorized secret, such as a password/passphrase (*memorized secret authenticator*).
- An app or hardware token generating OTP codes from an enrolled secret.
- A FIDO2 security key or platform authenticator on a phone/computer holding cryptographic keys.
- An out-of-band device/channel registered with the system with an appropriate control-proof mechanism.

In everyday Vietnamese/technical speech, **"authenticator"** ("phương tiện xác thực") is sometimes used more broadly for *how it is carried out*, e.g., SMS, app, security key, browser, fingerprint scanner. That wording helps explain things, yet always follow up by asking: **which factor is actually being proved and where is the evidence generated?**

One phone can hold multiple authenticators: a passkey manager, a TOTP app, an SMS-receiving SIM, or a push-approval method. **One physical device does not automatically equal a single factor**, nor do multiple apps on the same phone automatically create multiple independent factors.

### 3.3. Credential

**Everyday meaning:** "Credentials" often refers to username/password, access keys, secret codes, certificates, key pairs, or data used at sign-in. On forms, "enter credentials" may simply mean typing a password.

**Strict meaning in identity systems:** A credential is typically **data/a record or structure binding an identity/account to one or more authenticators**, sometimes with extra attributes. Examples include the public-key registration record of a passkey in a service, or an X.509 digital certificate binding a public key to a subject under proper issuance and verification rules.

Distinguishing both senses prevents a terminology pitfall: **a password can be called a "login credential" casually, while serving as a "memorized secret" acting as an authenticator in formal modeling**. The three labels "factor – authenticator – credential" are not mutually exclusive boxes; they describe **three perspectives** on one process.

### 3.4. Authentication Proof / Output — *authenticator output*

This is the value generated, retrieved, or presented during a **single authentication event**:

- Password typed by the user into a form.
- Six-digit TOTP code from an app.
- Code sent via a secondary verification channel.
- Cryptographic signature generated by a private key for a challenge and service context.

**Do not call every OTP code a separate "factor."** OTP is an output form; the factor lies in controlling the medium/secret that generates or receives the OTP. Likewise, a WebAuthn signature is an output; the private key stays inside the authenticator, while the registered public key lets the server verify.

### 3.5. Verifier

The verifier receives or checks evidence from the authenticator, applying verification rules, replay prevention, and retry limits. The verifier may be the accessed service itself, a central login service, or a properly integrated identity provider.

**Authentication** answers "has this person proved control over the bound authenticator?". **Authorization** answers "which resources/actions is the authenticated account allowed to access?". Strong authentication does not automatically grant all permissions.

## 4. Three Fundamental Factor Categories

| Category | Common Examples | Core Evidence | Risks to Watch |
|---|---|---|---|
| **Knowledge** — something you know | Password, passphrase, PIN | Proving knowledge of a secret | Phishing, password guessing, password reuse, accidental exposure |
| **Possession/control** — something you have | Security key, passkey device, TOTP token, smart card | Proving control of a registered secret/key or device | Theft, copying/device compromise, SIM swap, channel hijack |
| **Biometrics** — something you are | Fingerprint, facial recognition, iris | Matching biological trait against reference template via suitable sensor/mechanism | Spoofing, recognition errors, coercion, privacy risks |

### 4.1. Knowledge: Password and PIN Remain One Factor

Passwords and PINs both belong to **something you know**. If a system prompts for both a password and a self-chosen PIN without an independent device/key/biometric check, that remains **two secrets of the same factor type**. Two input screens do not turn them into multi-factor authentication.

The same generally holds for security questions ("your high school?", "pet's name?"): they are still knowledge, and often easy to guess or find on social media. Security questions should not be treated as strong MFA.

### 4.2. Possession: Control Must Be Proved

A phone number recorded in a profile does not prove who possesses the device; an email address is merely an identifier/contact channel until a step proves the user controls that channel. With an OTP app, the system relies on the authenticator holding a registered secret; with a FIDO2 key, it relies on generating signatures from a registered private key.

**"Possession" must be verified**, not merely treated as a profile attribute. Furthermore, assurance varies drastically among SMS, TOTP, hardware resistant to key extraction, and synced key solutions.

### 4.3. Biometrics: Biological Data Is Not a Password

A fingerprint or face is a **relatively persistent trait of a person**. You cannot rotate a fingerprint as easily as changing a password. Hence biometric solutions must consider matching error rates, sensor anti-spoofing (*presentation attack detection*), template protection, privacy, and fallback procedures when users cannot authenticate biometrically.

In many modern systems, biometrics are used to **unlock a local authenticator**, such as unlocking a passkey private key on a phone; the website does not receive the user's fingerprint image. Under digital identity assurance guidelines, remote biometric scans without supplemental protections should not be treated as equivalent to a strong cryptographic authenticator.

### 4.4. Are "Somewhere You Are," IP Address, and Behavior a Fourth Factor?

IP address, GPS location, access time, previously used device, typing cadence, and anomaly signals are typically **context/risk data**. They help decide when extra checks are needed, yet **do not automatically create an independent authentication factor** under the classic MFA model.

Some designs evaluate behavioral traits as behavioral biometrics; to qualify as a factor under a specific assurance standard, clear recognition, anti-spoofing, and evaluation mechanisms are required. Merely labeling something "behavioral factor" in a UI does not prove the system meets security MFA requirements.

## 5. Authenticators: Same Factor, Different Strengths

Two authenticators can both prove **possession**, yet differ enormously in resistance to theft, copying, relay, and phishing:

| Authenticator | Mechanism | Primary Factor | Characteristics / Limits |
|---|---|---|---|
| Password/passphrase | User memorizes secret | Knowledge | Can be phished into fake websites |
| TOTP app | Holds shared secret, generates time-based codes | Possession/authenticator control | Codes can be relayed in real time; seed must be protected |
| Hardware OTP token | Generates codes from registered secret/algorithm | Possession | Can be lost; codes can still be phished |
| SMS OTP | Code sent to registered phone number | Control of receiving channel/device | Risks of SIM swap, number porting, interception, phishing |
| Push approval | Registered app confirms challenge | Control of app/device | Push fatigue, accidental approval, risk if device compromised |
| FIDO2 security key | Signs website-bound challenge with private key | Key/device possession; may add local user verification | Strong phishing resistance when origin/RP ID properly verified |
| Passkey on phone/computer | Uses private key, WebAuthn; may sync within ecosystem | Control of authenticator; may add local PIN/biometrics | Must distinguish with/without UV and sync/recovery policies |
| Smart card + PIN | Private key on card; PIN unlocks signing | Possession + knowledge when properly controlled | Depends on reader, PKI, and certificate validation |
| Face/fingerprint scan | Biometric matching via sensor | Biometrics | Depends on anti-spoofing, sensor quality, template storage |

**No authenticator inherently carries the "MFA" label in every configuration.** The same security key can be used with touch only (user presence), or require a PIN/biometric for user verification. A system requiring a password before using a key can have two factors; a standalone authentication device can also achieve two factors if it genuinely combines possession with local user verification per validated protocol and policy.

**Touching a confirmation button on a key does not mean a biometric factor.** That usually evidences someone interacted with the device (*user presence*), not identifying specifically who that person is. Distinguish `user presence` from `user verification`.

## 6. Credentials: Always Ask "Where Is It Stored and What Does It Verify?"

In a login flow, **not all related data is a credential in the same sense**. There is account-identifying data, data binding an authenticator to an account, secrets held by the authenticator, one-time outputs for a login attempt, and session-maintaining tokens.

### 6.1. Identifying the Data Layers

| Data | More Accurate Role | Should It Be Public? | How Long Does It Live? |
|---|---|---|---|
| Username, employee ID, login email | **Account identifier**, used to look up records | Typically not secret; still personal data | Account lifecycle |
| Password/passphrase | Memorized secret, commonly called login credential | **No** | Until changed/revoked |
| Password verifier stored on server | Password verification data, typically a salted password hash | **No**; must resist offline guessing on DB leak | Current password's lifetime |
| TOTP shared secret/seed | Underlying secret of OTP authenticator | **No**; both client and verifier must protect it | Until authenticator changed/removed |
| Six-digit TOTP code | **Authenticator output** for an auth attempt | Not public; short-lived | Short time window |
| Public key and credential ID registered for passkey | **Credential binding record** for verifying signatures | Public key is not secret; credential ID needs contextual privacy protection | Until credential removed/revoked |
| Private key of passkey/security key | Cryptographic secret inside authenticator or protected keystore | **No** | Key/device lifecycle |
| WebAuthn signature for a challenge | **Evidence for a single authentication** | Not a password; must prevent replay and check context | Specific auth attempt |
| X.509 digital certificate | Credential binding identity/attributes to public key under PKI trust | Certificates can be public; privacy depends on metadata | Validity period and revocation status |
| Session cookie/bearer token | **Proof of authorization for a session or API call** once issued | **No**; typically lets holder exercise permissions | Session/token lifetime, revocation |
| Recovery code | Backup secret used for recovery | **No**; typically single-use per code | Until used/rotated/revoked |

**Especially important example: digital certificates and private keys.** An X.509 certificate file holds only the public key and assertions signed by an issuer; anyone can copy the public portion. To authenticate cryptographically with a certificate, the signer must typically **prove control of the corresponding private key**. **Sending a copy of a public certificate alone does not prove possession of the private key.**

### 6.2. How Are Passwords Stored and Checked?

In a properly designed system, the server does not need to store plaintext passwords for comparison. It can store a **password verifier** produced by a dedicated salted password hashing function with appropriate cost parameters, then check against it when the user enters a password.

Principle:

```text
User holds password (secret)
           |
           v
Sent over protected channel to verifier
           |
           v
Verifier computes/checks entered password
against securely stored password verifier
```

The password itself is the memorized secret; the server record is verification support data. Do not call **salt**, **password hash**, and **password** three different factors: all three belong to **the same knowledge-factor verification process**.

### 6.3. With TOTP, the Six-Digit Code Differs from the Secret Seed

The TOTP app and verifier are initialized with a **shared secret**. The app uses an algorithm and time step to produce short-lived codes; the verifier checks codes against the account's secret and permitted time window.

```text
Enrollment:
  Service generates secret seed --> TOTP app is linked
  Service stores seed using appropriate protection

Authentication:
  App: seed + time --> TOTP code
  User enters code --> verifier checks using registered seed
```

The TOTP code is temporary output, while the seed is a long-term secret requiring protection. Screenshotting a **TOTP enrollment QR code** can be far more dangerous than seeing an expired TOTP code, because enrollment QRs typically contain the seed. Do not share QR images or keep them in uncontrolled synced photo albums.

### 6.4. Credentials Can Change Without Changing the Factor

You replace an old password with a new password: the factor category remains **knowledge**. You replace a TOTP app with a security key: the factor category may still include **possession**, yet the authenticator, protocol, phishing resistance, and registered data changed. You revoke a certificate and issue a new one for the same private key (if policy allows): credential data changed, not necessarily the factor.

With this distinction, we avoid judging security by credential count alone: **three passwords for one account still do not become three factors**.

## 7. Authentication Lifecycle: Enrollment, Binding, Usage, Session Maintenance, and Revocation

To see how the three concepts relate, examine the **entire lifecycle**, not just the OTP input screen.

### 7.1. Enrollment and Binding

A user whose identity was checked per service policy adds a new authenticator, e.g., a FIDO2 security key:

1. The service requires the user to sign in via a sufficiently trusted mechanism before adding an authenticator.
2. The key creates or uses a key pair appropriate for the service, keeping the private key inside the authenticator.
3. The service receives the public key, credential ID, and needed info to bind them to the account.
4. The service stores the binding record, displays the registered authenticator list, and alerts when a new one is added.
5. The user prepares a protected recovery plan in case the device is lost or broken.

Core point: **having a key is insufficient to prove it belongs to a specific account**. There must be a trustworthy binding step between the authenticator and the identity/account. For TOTP, binding means registering the seed and typically requiring the user to enter a first confirmation code.

### 7.2. Authentication

On subsequent logins, the verifier does not care "what color the phone is," but checks **evidence matching the registered authenticator**:

- For passwords: verify entered password matches stored verifier.
- For TOTP: verify time-derived code from seed, window bounds, and retry limits.
- For WebAuthn: verify challenge, signature, RP ID/origin, and protocol attributes per policy.
- For local biometric auth: the authenticator matches locally and performs the permitted action, such as releasing private-key usage.

A successful authentication proves only **within its exact scope**: the verifier received valid evidence under the configured mechanism. It does not prove where the real-world user physically is, guarantee a malware-free device, or grant administrative rights.

### 7.3. Session Maintenance

After authentication, apps usually issue a session cookie or access token. On subsequent requests, the system checks the token instead of prompting the user for MFA every time.

This creates a new security boundary: **someone stealing a session token can hijack the session without knowing the password or OTP**. Hence cookie/token protection, TTLs, contextual binding where suitable, CSRF/session fixation controls, and session revocation are required. A session token **is not an extra MFA factor**.

### 7.4. Recovery, Replacement, Revocation

Users can lose phones, reset devices, change numbers, forget passwords, or get locked out. Systems must have workflows to:

- Verify identity proportionally to risk before adding replacement authenticators.
- Allow removing old authenticators and deleting corresponding credentials/binding records.
- Re-issue recovery codes when needed; alert via an independent channel on sensitive changes.
- Revoke active sessions if compromise is suspected or per policy.
- Verify that the recovery workflow is **not significantly weaker** than the primary MFA mechanism.

A system advertising "mandatory MFA" yet allowing MFA disablement via an easily compromised email can be attacked via the **recovery path**, without breaking the strong initial authenticator.

## 8. Analysis Table of Common Scenarios

Read the table across four columns: *action*, *factor*, *authenticator*, *data/evidence*. The final column shows whether to conclude MFA immediately.

| Scenario | Factors Involved | Authenticator | Notable Credential / Output | Definitely MFA? |
|---|---|---|---|---|
| Enter username and password | Knowledge | Memorized secret | Account ID + entered password | **No**: username is not a factor |
| Enter password then separate PIN | Knowledge + knowledge | Two memorized secrets | Password, PIN | **No**: same factor category |
| Enter password and answer security question | Knowledge + knowledge | Memorized secret / answer | Password, answer | **No** |
| Password + TOTP code from registered app | Knowledge + possession/control | Password and OTP authenticator | Password; temp code generated from seed | **Usually yes**, if properly designed and bound |
| Password + SMS OTP to registered number | Knowledge + receiving-channel control | Password and SMS device/channel | Password; temp OTP | **Often used as two factors**, yet limited security |
| Enter TOTP code only, nothing else | Possession/control of an authenticator | OTP app/token | TOTP code | **Does not automatically** become MFA |
| Password + link in email on same account | May share common dependency | Password and mailbox access | Password; temp link/token | **Cannot assume by default** two independent factors |
| Two TOTP apps on the same phone | Two authenticators in same possession category | Two apps/seeds | Two TOTP codes | **Does not automatically** create two factor categories |
| Touch security key to sign, no PIN/biometrics | Key possession/control | FIDO2 key | Challenge signature | May be **one factor**, even though strongly phishing-resistant |
| Security key + local PIN per policy | Possession + knowledge | Cryptographic key with user verification | Signature; PIN not sent to site | Can be an **MFA authenticator** |
| Passkey with local biometrics | Key possession + biometrics per UV policy | Platform/FIDO2 authenticator | Signature; fingerprint template not sent to server | Can satisfy **MFA**, depending on UV, mechanism, and assurance |
| Unlock phone by face to read text message | Local biometrics, SMS delivery by channel | Phone sensor + SMS app | Biometric match; SMS | **Not by default** two independent factors for the website |
| Smart card + PIN | Possession + knowledge | Smart card + reader | Private key signs challenge; cert | **Possibly**, if PIN genuinely activates the card |
| Sign in from familiar IP | Proves no new factor | Risk engine / device recognition | IP, geolocation, cookie | **No** |
| Use session cookie issued after MFA | No new factor check on that request | Session mechanism | Session token/cookie | **Not a new MFA event** |

**How to read "possibly":** Concluding MFA requires a design that genuinely verifies the needed factors and meets assurance policies. A product mentioning "passkey," "push," "Face ID," or "certificate" in ads **is not enough** to establish the overall system's authentication strength.

## 9. When Do Two Steps Truly Form Two Factors?

### 9.1. Step Count Differs from Factor Count

```text
Password + PIN:
  2 input steps --> 2 known secrets --> 1 FACTOR CATEGORY (knowledge)

Password + TOTP app:
  2 steps --> knowledge + control of possession authenticator
          --> 2 FACTOR CATEGORIES, if properly bound/verified
```

This is the fundamental test of **multi-factor authentication (MFA)**: the system must rely on **at least two different factor categories**, or a multi-factor authenticator designed to verify them under protocol and policy.

### 9.2. Two Factors Must Also Resist Common-Point Failure

Password and TOTP may belong to two factor categories, yet if both password and OTP seed sit in an inadequately protected vault, compromising one storage point lets an attacker grab both. Hence **different factor categories** are the classification condition, while **independence under compromise** is a practical security property needing further evaluation.

Other examples:

- If a phone is compromised and an app can access both password and OTP seed, the protective boundary weakens.
- If a user receives SMS OTP and email on the same device, compromising the device/account can read both channels.
- If the same administrator can unilaterally strip all MFA factors without independent verification, policy has a flaw in admin privileges or recovery.

This **does not mean** using password and TOTP on the same phone is "not MFA" under all standards. Distinguish **categorical factor classification** from **resilience under a device-compromise scenario**.

### 9.3. Multi-Step Authentication Differs from MFA

**Multi-step**: multiple screens or sequential checks, possibly still using one factor. **MFA**: verifying at least two appropriate factor categories. **2FA**: the two-factor case of MFA. **Step-up authentication**: requiring additional proof at a sensitive moment (changing passwords, transferring funds, granting high privileges).

Do not treat "passed multiple steps" as proof of MFA. A round of CAPTCHA, email OTP, and terms confirmation raises step count, yet CAPTCHA primarily blocks bots and accepting terms proves no new authentication factor.

### 9.4. Passwordless Does Not Mean "No Authentication"

**Passwordless** means the user does not enter an account password for that sign-in. It can still use cryptographic authenticators, challenges, local user verification, and assurance policies. Some passwordless systems check only one factor; others use multi-factor authenticators.

Do not declare passwordless weaker or stronger than MFA from the name alone. Examine **authenticator**, **protocol**, **user verification**, **phishing resistance**, and **recovery workflows**.

## 10. Deep-Dive Example: Passkey, FIDO2, and WebAuthn

**FIDO2/WebAuthn** illustrates most clearly the distinction between authenticator and credential. A website registers a key pair bound to a specific service; the authenticator uses the private key to sign a challenge, while the website uses the account-linked public key to verify.

```mermaid
sequenceDiagram
    actor User as User
    participant Site as Service
    participant Browser as Browser
    participant Auth as Authenticator
    User->>Site: Request sign-in
    Site-->>Browser: Challenge + service metadata
    Browser->>Auth: Request signature for RP ID/origin
    Auth->>User: Prompt for touch / PIN / biometrics per policy
    User-->>Auth: Complete local verification
    Auth-->>Browser: Assertion + digital signature
    Browser-->>Site: Submit evidence
    Site->>Site: Verify challenge, origin, RP ID, signature, and policy
    Site-->>User: Allow or deny sign-in
```

In this model:

| Concept | Corresponding Entity |
|---|---|
| Possession/control factor | Right to use authenticator holding cryptographic key |
| Knowledge or biometric factor (if required) | PIN or biometric match **at the authenticator** |
| Authenticator | Hardware security key, phone, or platform authenticator |
| Credential in service record | Public key, credential ID, and related registration data |
| Cryptographic secret | Private key managed by the authenticator |
| Authenticator output | Signature and assertion data for the challenge |
| Authentication outcome | Verifier validates and decides login session |

### 10.1. Why Can WebAuthn Resist Phishing?

In proper implementations, proof is bound to the **service identifier (RP ID) and valid origin**. A spoofed website on another domain cannot simply ask the authenticator to sign as the real site and replay the result to log in to the real site. Unlike a six-digit OTP, the signature is bound to a specific challenge and recipient context.

Phishing resistance **does not mean all risks vanish**. Compromised devices, abused new-key enrollment flows, stolen session cookies, or accounts recovered via weak channels can still cause account loss.

### 10.2. User Presence Differs from User Verification

- **User presence (UP):** the device knows someone just interacted, typically touching a button on a security key. Does not necessarily verify it is the owner.
- **User verification (UV):** the authenticator verifies the user locally, e.g., PIN/biometrics, per policy. With WebAuthn, the service can require UV and verify the result.
- **Multi-factor cryptographic authenticator:** can combine key/device control with a genuine knowledge/biometric activation step. Inspect how authenticator and service enforce policy, rather than inferring from a screen icon.

Therefore, "FIDO2 key" **is not two factors by default**, yet can be a strong phishing-resistant authenticator even when proving possession only. If the key properly requires PIN/biometrics by design, using it can satisfy a service's MFA requirements.

### 10.3. Synced Passkeys vs. Device-Bound Passkeys

Some passkeys sync across a vendor's ecosystem, while others are protected against ordinary export from a device. Both can use phishing-resistant WebAuthn, yet **key-control, account-recovery, and copy/sync models differ**.

For services requiring high assurance, check policies on authenticator provenance, sync-service trustworthiness, private-key exportability, ecosystem recovery, and user verification requirements. Do not equate "synced passkey" with "password sent to server": the verification protocol still differs, yet key-management and recovery systems play a major role in the threat model.

## 11. OTP, SMS, and Push: Three Methods Without Equal Assurance

Many systems adopt one-time codes for usability on everyday devices. However, *one-time codes* only partly address **reuse of old codes**, without inherently stopping spoofed sites or attackers relaying codes the moment a user types them.

### 11.1. TOTP and HOTP

- **HOTP**: one-time code computed from shared secret and **counter**.
- **TOTP**: code computed from shared secret and **time**, usually rotating on a short cycle.
- Both require verifier and authenticator to hold an appropriate shared secret, protect enrollment/seeds, and limit code guessing.
- TOTP must handle clock skew, reasonable verification windows, and restrict **replaying the same code within its valid interval** per design.

In both cases, users usually **see a numeric string**. That number string **is not the authenticator itself**; the authenticator is the app or token holding the secret that generates it. Nor is the number string a "fourth factor" called *something you type*.

### 11.2. SMS OTP: Checking Communication-Channel Control

SMS OTP is typically sent to a registered number. It is a convenient **secondary channel** yet carries risks:

- **SIM swap/port-out**: attackers hijack text reception for the phone number.
- Code exposure on lock screens, backups, forwarded messages, or stolen devices.
- Fake websites asking users to enter codes and **relaying immediately** to the real site.
- Reliance on cellular coverage, roaming, message routing, and carriers.

SMS OTP can add protection over passwords alone, yet **is not a phishing-resistant method**. Under high-assurance policies, phone/SMS channels face restrictions and extra evaluation requirements; do not choose SMS merely out of user familiarity.

### 11.3. Push Approval: "Approve" Is Not Necessarily an Informed Decision

An app can send "Are you signing in?". Under repeated prompts, users may approve accidentally (*MFA fatigue/push bombing*). Better designs can use number matching, service details and approximate location, prompt rate limits, anomalous transaction alerts, and denial reporting.

However, **number matching does not turn push into phishing-resistant MFA**. If an attacker persuades a victim to read/select a number in a spoofed session, risk persists. Phishing resistance requires binding evidence to the legitimate service and context, such as origin-bound cryptographic auth in WebAuthn.

### 11.4. Never Log OTP Codes Yourself

Verifiers must enforce retry limits, reject replays, enforce expirations, and protect OTP generation secrets. Operators should never store OTP codes, seeds, recovery links, or raw Authorization headers in customer support logs. If a user reports a lost phone, trigger the authenticator replacement workflow—**never ask them to read out their current OTP code to support staff**.

## 12. Biometrics: Inherence Factor, Sensors and Matchers Are Authenticators

A common confusion is calling the "fingerprint sensor" an *authentication factor*. In reality:

| Object | Proper Classification |
|---|---|
| User's fingerprint trait | **Biometric factor** |
| Fingerprint sensor on phone | Biometric capture hardware, part of the mechanism |
| Biometric matching software/processor | Local user verification component |
| Protected reference template | Sensitive reference data, not a "new factor" |
| "User verified" outcome inside authenticator | Local decision enabling key usage |
| Digital signature from private key after unlock | Cryptographic evidence sent to remote verifier |

**Why distinguish?** When a phone verifies a face and uses a passkey, the website can receive just a WebAuthn assertion with a user-verification signal, without holding facial images or biometric reference templates. Separating roles avoids unnecessary biometric data sharing.

### 12.1. Biometrics Is Matching with Error Rates

Unlike passwords compared discretely, biometric recognition typically has **matching thresholds**:

- **False accept**: accepting an unauthorized person.
- **False reject**: rejecting a legitimate person.
- **Presentation attack**: presenting photos, prints, fake molds, or spoofed signals to a sensor.
- **Presentation attack detection (PAD)**: mechanisms reducing acceptance of spoofed inputs.

Thresholds, sensor quality, lighting, finger injuries, and environmental factors affect usability and safety. No biometric solution guarantees zero errors.

### 12.2. Biometric Data Is Hard to Replace

If a password leaks, you change the password. If a biometric template leaks, users cannot simply "change fingerprints" like changing a password. Thus one must minimize data, protect templates, limit processing purposes, apply sound retention/deletion policies, and avoid replicating biometric data across services unnecessarily.

For many applications, the right approach is **on-device biometric verification**, keeping reference templates on the device and only releasing key usage after successful verification. Policy must still offer **alternatives** for users unable or unwilling to use biometrics.

### 12.3. Biometrics and Fallback PINs

On a device, a user may unlock a passkey with a fingerprint **or** a PIN. These are typically **two alternative paths for local user verification**, meaning a single sign-in does not verify both PIN and fingerprint. To know which factors a session used, inspect the actual path taken and the verifier's requirements.

Therefore, saying "the phone has Face ID and a PIN so it's three factors by default" is wrong. Counting available features differs from counting **actually verified** factors.

## 13. Different Threats Target Different Layers

A model may mandate two factors yet still fall through credential handling, devices, channels, or sessions. Understanding the three layers pinpoints the **actual attack vector**.

| Scenario | Targeted Component | Why MFA May Fall Short | Priority Control |
|---|---|---|---|
| Fake login page stealing password | Knowledge secret | Password can be phished | Phishing-resistant authenticator, URL warnings, and password hygiene |
| Fake page relaying TOTP code | Authenticator output | OTP can be used while valid | Origin-bound WebAuthn/FIDO2 |
| SIM swap | SMS receiving channel | Someone else receives texts sent to number | Reduce SMS reliance; protect number porting |
| Attacker flooding push prompts | Push authenticator and user behavior | User may tap approve by mistake | Rate-limit pushes, number matching, clear alerts, stronger methods |
| Malware controlling device | Device holding authenticator or session | Can drive actions, read data, or steal session | Endpoint protection, updates, key isolation, anomaly monitoring |
| Leak of password-verifier database | Server verification data | Weak passwords can be cracked offline | Proper password hashing, unique salts, password policy |
| Leak of TOTP seed | Underlying OTP secret | Attacker can generate codes themselves | Protect seeds at enrollment/storage; revoke and re-enroll |
| Session cookie theft | Post-authentication session | No MFA needed again to abuse hijacked session | Session security, TTL, session detection/revocation |
| Account recovery takeover | Enrollment/recovery | Attacker can enroll own authenticator | Re-verification, alerts, waiting periods/risk review |
| Abuse of support staff privileges | Credential admin workflow | Can remove or swap authenticators unchecked | Authorization, dual approval when needed, audits |

### 13.1. Phishing-Resistant Does Not Mean "Account Cannot Be Stolen"

Phishing-resistant MFA is designed to stop users from unwittingly presenting evidence **usable on the real website** to a spoofed website. This is a property of **authentication protocols and context checks**, not merely short-lived codes or a phone app.

Systems still must stop session hijacking, protect enrollment/recovery, enforce least privilege, and detect anomalous transactions. Strong MFA is just **one layer** in access security.

### 13.2. Two Independent Codes Do Not Fix a Single Point of Failure

If an attacker controls the mailbox used for recovery, they may not need the TOTP seed to take over the account. If a single IdP admin account can disable MFA for every user, adding MFA per user fails to address the compromise risk of that admin account itself.

Hence MFA evaluation must look at **the full authentication and recovery journey**, not only the current login screen.

## 14. Choosing Authenticators by Risk Level, Not Just Layer Count

MFA selection should start from the **protected asset**, **threat scenarios**, and **practical usability**. A personal social media account and a financial-system admin account may need different policies.

| Context | Requirements to Consider | Reference Authenticators | Rationale |
|---|---|---|---|
| Everyday personal account | Easy deployment, mitigate password leaks, recoverable | TOTP app; passkey if supported | Stronger than password alone; passkeys resist phishing well |
| Primary email used to recover other accounts | Protect against phishing and session hijacking | Passkey/FIDO2 with UV per policy | Mailbox is the recovery hub for many services |
| Enterprise admin account | Phishing resistance, managed devices/keys, auditing | Security key, smart card, passkey per assurance policy | Cuts credential phishing risk on privileged accounts |
| High-value financial transactions | Strong auth bound to action/transaction | Cryptographic methods and transaction confirmation per standards | Successful login does not imply approving every transaction |
| Staff in weak-connectivity areas | Can authenticate without SMS roaming | Offline TOTP, security key, or suitable passkey | Reduces reliance on SMS |
| Users with accessibility needs | Alternatives for specific biometrics/devices | More than one approved authenticator, safe recovery | Avoids locking legitimate users out |

### 14.1. Authentication Assurance Is Not Simple Addition

In frameworks like **NIST SP 800-63B**, authentication assurance depends on more than factor count. One must evaluate authenticator properties, account binding, replay defense, verifier, secret protection, session behavior, and requirements of the target assurance level.

Do not self-certify a solution as "highest assurance" simply because it uses biometrics and a phone. Evaluate against the **specific standard document and version** adopted by the organization, backed by technical and operational evidence.

### 14.2. Enrolling Two Backup Authenticators

Where supported, register **two separate security keys** or one key plus a trusted passkey, storing the backup securely. This boosts recoverability if the primary device breaks.

However, **two registered authenticators do not mean every login uses two factors**. They may simply be **interchangeable alternatives**. When policy requires two factors in a single authentication, the verifier must enforce that exact condition.

### 14.3. Privacy and Usability Are Security Requirements

If MFA is too cumbersome, users stick backup codes on monitors, share devices, or seek shortcuts through support. An effective system offers clear guidance, accommodates users unable to use a biometric modality, provides valid backups, and sends alerts when authenticators change.

The goal is protecting accounts **and** keeping rightful owners productive—not maximizing confirmation screens.

## 15. Authentication, Identity Proofing, SSO, and Authorization Are Different Steps

### 15.1. Identity Proofing at Registration Differs from Authentication at Login

**Identity proofing** may verify documents, records, or identity checks to establish an initial account. **Authentication** checks that the current signer controls the authenticator bound to that account. Someone can pass MFA even if the initial account was created with fake details; MFA does not verify registration data is genuine.

### 15.2. SSO/Federation Does Not Automatically Tell How Many Factors Were Checked

In **Single Sign-On (SSO)**, an Identity Provider (IdP) can authenticate a user and send assertions/tokens to relying applications. The receiving application does not necessarily see passwords or TOTP codes directly.

To know whether that session meets MFA requirements, systems need trust policies and **authentication context/method info** conveyed via proper protocols (e.g., `amr`/`acr` claims when properly defined and used). Never infer "SSO = MFA" or "social login = two-factor authenticated."

### 15.3. Strong Authentication Does Not Replace Authorization

Signing in with a high-assurance passkey only shows the account proved authenticator control per rules. Permission to read records, transfer money, delete data, or administer systems still requires separate **authorization**.

Sensitive actions may also need **step-up authentication**, transaction confirmation, or a second approver. That is an action-level policy, not a reason to force full MFA for every routine operation.

### 15.4. Continuing via an Old Cookie Is Not a Fresh Authentication

If a user signs in with MFA in the morning and holds a session cookie into the afternoon, an afternoon request may be accepted **without a new factor step at that moment**. The system may treat the session as meeting assurance within time/re-authentication policy; yet it should not describe that request as "biometrics scanned again."

Security reviews must know when the session was authenticated, by which method, how soon re-authentication is required, and how stolen tokens or revoked authenticators are handled.

## 16. Four Practical Scenarios: One Analytical Language for Every System

### Scenario A — Email Account Login

A user enters an email address and password, then opens a TOTP app on a phone for a six-digit code.

| Component | Identification |
|---|---|
| Identity/account | Email address and account record |
| Factor 1 | Knowledge: password |
| Authenticator 1 | Memorized secret |
| Factor 2 | Control of registered TOTP app/token |
| Authenticator 2 | TOTP app on device |
| Credential / underlying secret | Corresponding password/verifier; TOTP seed |
| Current output | Entered password and current TOTP code |
| Outcome | Verifier validates both proofs, issues session if valid |

This is a classic two-factor MFA example, **provided** both mechanisms bind properly to the account and policies block skipping TOTP. An attacker soliciting both password and six-digit code simultaneously can still take over the account; hence two factors **do not mean complete phishing immunity**.

### Scenario B — Opening a Restricted Door

An employee badges an access card (individually issued, with a trusted verification mechanism), then enters a personal PIN:

- **Identity:** employee profile bound to issued card.
- **Possession factor:** verified physical card/key, not merely an ID number printed on the card.
- **Knowledge factor:** secret PIN.
- **Authenticators:** card reader and keypad; card is the possession authenticator, PIN is the memorized secret.
- **Credential / binding data:** card/key record linked to employee; PIN verification data.
- **Output:** card cryptographic proof/response and PIN value presented to verifier.

If the reader accepts **easily cloned card IDs** or an uncontrolled exit override exists, real security falls below expectations. This shows **verification mechanisms and clone resistance** matter more than a screen saying "2FA."

### Scenario C — Enterprise System Login with Passkey

An employee picks an account, places a finger on the computer's sensor, and uses an enrolled passkey. The browser sends a WebAuthn assertion for the IdP to verify.

- **Factors:** control of the key-holding authenticator, plus local biometrics when user verification is required and performed.
- **Authenticator:** device platform authenticator, sensor, and protected keystore.
- **Credential:** registered public key / credential ID info and corresponding key pair.
- **Output:** cryptographic signature for the challenge and protocol attributes.
- **Do not say:** "Website stores the fingerprint," "email is the second factor," or "the signature is the new password."

If the IdP then issues login tokens to three internal apps via SSO, each app did not directly check the fingerprint. They rely on **trust relationships and IdP assertions** paired with suitable authentication policies.

### Scenario D — Funds Transfer on a Financial App

A user has signed in with a password and an OTP. Next, the app requests confirmation to transfer 50 million VND to a new recipient.

Distinguish **account authentication** from **specific transaction approval**. An "Approve" button hiding amount/recipient can be abused to approve a different action than intended. Transaction security policies may require an extra verification step **bound to transaction contents**, clearly displaying recipient, amount, and action type.

Performing step-up or transaction signing per applicable standards does not create a new factor category if it merely repeats the same secret. It raises assurance for the **action** via context binding and explicit transaction confirmation. Never equate "MFA login" with "all transfers were approved by the user."

## 17. A Five-Question Process to Classify Any Authentication Solution

When encountering a product labeled "MFA," "2-step verification," "biometric login," "passkey," or "secure token," do not jump to conclusions. Ask in order:

### Question 1 — Who Is Bound to the Authenticator?

How was the account/identity established and bound to the device, seed, key, or secret? Can new authenticators be added via a weak recovery path alone?

### Question 2 — Which Factor Category Does the Evidence Belong To?

Are you proving **knowledge of a secret**, **control of an authenticator/key/device**, **biometric traits**, or merely supplying **risk context** like IP/location? If there are two steps, do they truly belong to two different categories?

### Question 3 — Which Authenticator Generates or Receives the Evidence?

Where is the password remembered? Which app holds the OTP seed? Is the private key in hardware or a synced vault? Where are the sensor and user verification step? Answering this reveals single storage points that could expose multiple mechanisms together.

### Question 4 — Which Data Does the Verifier Check?

A temporary OTP code? A signature bound to challenge and origin? Password verification data? Just an "approved" flag in an app? Does the system enforce retry limits, reject replays, check exact domains, and evaluate results?

### Question 5 — What Happens If the Authenticator Is Lost or Compromised?

Who has authority to reset MFA? Are admins, support agents, or recovery mailboxes acting as shortcuts? Are open sessions revoked? Is there a backup plan for rightful users without lowering overall assurance?

A solid answer describes **all five layers**. Answering only "there's a six-digit code" describes part of the output without understanding the MFA system.

### Quick Decision Flowchart

```mermaid
flowchart TD
    A[Does system have two or more steps?] --> B{What does each step verify?}
    B -->|Multiple knowledge secrets only| C[Not MFA merely for having multiple steps]
    B -->|Knowledge + possession/biometrics| D[MFA candidate: check binding and independence]
    B -->|IP/location/CAPTCHA only| E[No new authentication factor]
    B -->|Cryptographic authenticator with UV| F[Check policy and MFA authenticator properties]
    D --> G{Does verifier genuinely enforce and verify properly?}
    F --> G
    G -- No --> H[Insufficient basis to conclude MFA]
    G -- Yes --> I[Further evaluate phishing resistance, recovery, sessions]
```

## 18. Common False Statements

| Statement | Where Is It Wrong? | Accurate Phrasing |
|---|---|---|
| "Username and password are two factors" | Username is usually an identifier, not evidence | A password typically proves only a knowledge factor |
| "Password + PIN is definitely 2FA" | Both are memorized secrets | Two steps, yet same knowledge category |
| "Having an OTP code means MFA" | OTP is just an output; other factors are unknown | Identify authenticators and full-session requirements |
| "Two security apps are two factors" | Two apps can both prove possession | Count by factor categories and actual evidence |
| "Having a phone means possession is verified" | Registering a number or device name proves no control | Requires challenge/response or proof of linked channel |
| "Fingerprints are sent to every website" | Many passkeys use biometrics for local unlock only | Websites receive assertions/signatures, no fingerprint photos |
| "Sending a public certificate logs you in" | Public certs can be copied | Must prove private-key control per protocol |
| "OTP resists phishing because it lasts 30 seconds" | Phishers can relay immediately | Phishing resistance needs evidence bound to service/context |
| "Touching a security key scans biometrics" | User presence is not user verification | Distinguish button touch, PIN, and biometrics |
| "Passkey login is always MFA" | Depends on UV policy and authenticator design | Determine which factors were actually checked |
| "Strong MFA prevents losing accounts" | Sessions, recovery, and endpoints can still be hijacked | MFA is one part of access protection |
| "Familiar IP is a possession factor" | IP is context; shareable/spoofable/changeable | Use for risk scoring, do not treat as factor by default |
| "Cookie issued after MFA is a third factor" | Cookies maintain sessions, proving no new factor | Protect cookies as session credentials |
| "Owning two backup keys means always using two factors" | Two keys may be interchangeable alternatives | Check which authenticator is actually used in the session |
| "SSO defaults to MFA" | SSO describes federated login, not factor count | Check IdP policy and proper assertions |

**Recognition tip:** When hearing "second authenticator," ask *what different category does it prove compared to the first?* When hearing "credentials," ask *is it a secret, binding record, one-time output, or session token?*

## 19. Self-Check Exercises with Guided Solutions

### Exercise 1 — Password and Security Question

**Scenario:** A website asks for a password and the user's elementary school name.

**Question:** Are there two factors?

**Answer:** No. Both are things the user **knows**. Moreover, answers can be guessed or gathered from social media. This is a classic "two questions" example that does not create MFA.

### Exercise 2 — Distinguishing OTP Seed and OTP Code

**Scenario:** During TOTP enrollment, a website displays a QR code; afterward the app shows a six-digit code each cycle.

**Question:** Which data needs long-term protection? Which code is output?

**Answer:** The enrollment QR typically holds the **secret seed**—long-term data needing tight protection. The six-digit code is short-lived **authenticator output**. Leaking the seed allows generating future codes; leaking an expired code does not carry the same impact.

### Exercise 3 — Security Key and PIN

**Scenario:** Someone touches a FIDO2 key to sign in; another session requires entering an on-device PIN before touching.

**Question:** Do both sessions necessarily have the same number of factors?

**Answer:** No. Touching typically indicates **user presence**; a PIN can provide knowledge-based **user verification** to activate the key. Inspect the authenticator, verifier policy, and attributes actually checked in each session.

### Exercise 4 — Digital Certificate

**Scenario:** An employee submits their public certificate file to a system and claims identity is proved.

**Question:** Is that sufficient?

**Answer:** Not yet. A public certificate confirms binding between identity and public key under PKI, yet does not prove the sender **controls the private key**. The authentication protocol needs a challenge/signature or proof of possessing the matching key.

### Exercise 5 — Password, SMS, and SIM Swap

**Scenario:** An account uses password + SMS OTP; the phone number is SIM-swapped to an attacker.

**Question:** Which factor was compromised?

**Answer:** The channel proving **control of the SMS-receiving number/device** was hijacked. Password remains a knowledge factor, yet if the password also leaks, the additional mechanism can be bypassed. Protect number porting, recovery, and consider stronger phishing-resistant methods.

### Exercise 6 — Passkey on Phone

**Scenario:** A user scans a fingerprint on a phone, and the browser sends a WebAuthn signature.

**Question:** Does the website receive the fingerprint or signature? Which device is the authenticator?

**Answer:** The website normally receives a **WebAuthn assertion/signature**, without needing fingerprint templates. The phone's platform authenticator holds the key and can verify the fingerprint locally. The website's credential record holds registration data like public key/credential ID.

### Exercise 7 — Two Backup Email Addresses

**Scenario:** A service sends two links to two mailboxes both accessed through the same unified account.

**Question:** Can this definitively be called two-factor MFA?

**Answer:** No. Two email delivery paths do not prove two **independent factor categories**; both may depend on the same sign-in or same device. Check how mailboxes are authenticated and the real control boundaries.

### Exercise 8 — MFA Followed by Stolen Session Cookie

**Scenario:** A user just completed password + TOTP. Malware steals the session cookie.

**Question:** Does the attacker necessarily need the password and OTP to send further requests?

**Answer:** Not necessarily. A bearer session cookie may allow using the **authenticated session** until expiration/revocation or policy-triggered re-authentication. This is a session security risk, not "adding a third factor."

### Exercise 9 — Recognizing Risk Signals

**Scenario:** A system claims "signing in from the right city and right Wi-Fi adds two factors."

**Question:** Is that accurate?

**Answer:** No. City and Wi-Fi/IP are **context** helpful for risk assessment, yet are not counted by default as two MFA factors under the three fundamental categories.

### Exercise 10 — Enrollment and Recovery

**Scenario:** An account is protected by a security key, yet support can bypass every step after receiving a reset request email.

**Question:** Where is the weakness?

**Answer:** The **recovery and credential/authenticator change workflow** is weaker than primary authentication. Appropriate identity verification, audits, alerts, approval rules, and restrictions against unauthorized authenticator re-issuance are needed.

### Exercise 11 — Interchangeable vs. Simultaneous

**Scenario:** An account has two enrolled passkeys, and the user uses only one of the two each time.

**Question:** Did the user use two factors because there are two passkeys?

**Answer:** No. Two enrolled passkeys are two **interchangeable authenticators**. Whether a sign-in achieves MFA depends on the **specific passkey used**, user verification, and verification policies—not the count of passkeys in the list.

### Exercise 12 — Authentication vs. Authorization

**Scenario:** An employee signs in successfully with smart card + PIN yet lacks permission to approve payments.

**Question:** Is this an MFA failure or an authorization failure?

**Answer:** Not necessarily a failure at all. Authentication verifies control over a registered identity; **authorization** decides whether payment approval is allowed. A valid sign-in does not grant all permissions.

## 20. Checklist for Reviewing an MFA Solution

Use this list when studying, evaluating a product, or reviewing an organization's sign-in policy:

- [ ] Clearly distinguished **account/identity** from authentication proof; never counted username as a factor.
- [ ] For each step, identified whether it belongs to **knowledge, possession/control, or biometrics**.
- [ ] Listed **actual authenticators** (password, TOTP app, SMS, security key, passkey, smart card, sensor) instead of just writing "verification code."
- [ ] Identified where **credentials/binding records** and **underlying secrets** reside, who controls them, and how they are protected.
- [ ] Distinguished **temporary authenticator outputs** (OTP, signatures) from long-term seeds/private keys or credential records.
- [ ] Avoided claiming MFA solely due to two screens, two PINs, or two authenticators proving the same factor type.
- [ ] Checked for **shared dependencies**: can both mechanisms be compromised from one vault, device, mailbox, or support agent?
- [ ] Verified whether methods are **phishing-resistant** or rely on enterable/relayable codes.
- [ ] For passkeys/security keys, distinguished **user presence** from **user verification**.
- [ ] For biometrics, evaluated PAD, matching errors, privacy, template storage, and alternatives.
- [ ] For SMS/push, assessed SIM swap, push fatigue, phishing, and recovery paths.
- [ ] Workflows to **enroll, add, remove, swap, and revoke authenticators** have suitable verification and audits.
- [ ] Backup/recovery options do not undermine the primary MFA policy.
- [ ] Session cookies/access tokens are protected; lifetimes and re-authentication triggers are defined.
- [ ] SSO/IdP passes and verifies proper **authentication context** as required; never assumed SSO means MFA.
- [ ] High-risk actions are authorized and may require dedicated step-up/transaction confirmation.
- [ ] Workable options exist for users who lose devices, have disabilities, or cannot use biometrics.
- [ ] Assurance levels are judged against **standards, threat models, and real versions**, not product slogans.

## 21. Brief Glossary to Remember

| Term | One-Sentence Explanation | What Not to Confuse With |
|---|---|---|
| **Identity/account** | Subject or account record processed by the system | Username does not prove identity |
| **Identification/identifier** | Specifying the account/identifier, such as email or user ID | Not synonymous with authentication |
| **Authentication factor** | Evidence category: know, have/control, are | Not device names or screen counts |
| **Authenticator** | Mechanism/secret/device used to prove control during auth | One device does not necessarily equal one factor |
| **Credential** | Record binding identity to authenticator strictly; login info broadly | Not all related data is a credential in the same sense |
| **Secret / private key** | Secret material requiring protection from unauthorized parties | Not public like public keys/certificates |
| **Authenticator output** | Code/signature/proof presented in an auth attempt | Not the same as root seed/key |
| **Verifier** | Component checking evidence and authentication rules | Does not grant all permissions by default |
| **Enrollment/binding** | Registering and linking an authenticator to an account | Owning a device is insufficient without proper registration |
| **MFA / 2FA** | Multi-factor authentication; 2FA is the two-factor case | Differs from multi-step |
| **User presence (UP)** | Physical interaction/presence signal with authenticator | Does not verify the specific person |
| **User verification (UV)** | Authenticator verifying user locally, e.g., PIN/biometrics | Does not mean websites receive PINs/biometric templates |
| **Phishing resistance** | Evidence hard to reuse on spoofed sites in different contexts | Not automatically created by short-lived TOTP/SMS |
| **Session credential/token** | Value maintaining session usage or API calling rights | Not a new factor |
| **Step-up authentication** | Extra verification when context or action raises risk | Not necessarily a new factor category |
| **Authorization** | Deciding which actions/resources an account may access | Differs from authentication |
| **Recovery** | Process to regain access and replace/remove authenticators | Should not act as a security bypass |

### Memory Formula

```text
FACTOR         = category of evidence required
AUTHENTICATOR  = mechanism generating/providing evidence
CREDENTIAL     = data linked, stored, or used to verify
                 (broad/narrow meaning depending on context)
OUTPUT         = evidence for a specific login attempt
VERIFIER       = component checking output against registered credential
SESSION        = right to continue using a session after successful auth
```

Shortest example: **possession** is the factor; **FIDO2 key** is the authenticator; **registered public key/credential ID** is the binding record; **private key** is the secret controlled by the authenticator; **challenge signature** is the output; **cookie** is the session-maintenance instrument, not a new factor.

## 22. References and Further Study Directions

The following sources are helpful for checking official definitions or implementing concrete systems. This lesson presents platform-independent principles; specific standards may use detailed terminology and assurance criteria that vary.

- [NIST — Digital Identity Guidelines, SP 800-63](https://pages.nist.gov/800-63-4/): framework for digital identity, identity proofing, authentication, and federation; refer to the exact version applied by your organization.
- [NIST — SP 800-63B, Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): concepts of factors, authenticators, credentials, lifecycle, phishing resistance, and sessions.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key credential protocol, challenges, RP ID, origin, user presence, and user verification. Working Draft/Recommendation status can vary over time; follow the version adopted by your system.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): introduction to passkeys, cryptographic-key authentication, and usage models.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA choices, threats, enrollment, and recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication workflows, re-authentication, and related protections.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): post-login session protection, cookies/tokens, and logout/revocation.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based OTP algorithm.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based OTP algorithm.

When studying standards, watch terms like **authenticator**, **credential**, **authenticator output**, **phishing-resistant**, **authentication assurance**, and **session**, as everyday speech around "credentials" often conflates several concepts. Never infer a product's assurance level from a single marketing term.

**Conclusion:** To understand MFA at its core, separate three questions: **which factor it relies on**, **which authenticator it uses**, and **which data/evidence is registered, kept secret, or presented**. Then verify whether the system genuinely checks distinct factors, resists phishing, and avoids creating bypasses through recovery or login sessions. Separating these layers lets you evaluate authentication solutions by real mechanisms rather than counting codes, devices, or UI steps.
