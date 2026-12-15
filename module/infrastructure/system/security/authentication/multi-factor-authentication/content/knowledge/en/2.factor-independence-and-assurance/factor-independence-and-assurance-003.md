# Password Plus PIN Does Not Create Two Independent Factors

## 1. Goal: Count Real Authentication Factors, Not Input Boxes

A login page asks the user to enter a **password** in the first step, then a **six-digit PIN** in the second step. The interface has two screens, two checks, and two different secret values. Is this Multi-Factor Authentication (MFA)?

**No, if both the password and the PIN are secrets the user must remember and send to the system for verification.** Both belong to the **"something you know"** category. The system is using **two credentials of the same factor type**, not two independent factors.

Notice that **the label "PIN" alone is not enough to judge an authentication design**. A static PIN typed into a website differs from a PIN checked locally on a security key to unlock cryptographic key usage. In the second case, the system can verify both **control of a key-holding device** and **an activation factor** through a secure protocol. This lesson analyzes that distinction clearly.

This is a lesson in the **Factor Independence and Assurance** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aimed at **understanding the nature of multi-factor authentication and related factors**. The scope is **general authentication security**, applicable to accounts, services, devices, and identity management workflows; **it is not tied to any programming language or framework**.

After this lesson, you can:

1. Classify passwords, PINs, OTP codes, security keys, devices, and biometrics by their **actual authentication evidence**.
2. Explain why two secrets of the same type do not satisfy multi-factor principles.
3. Distinguish a **server-verified login PIN** from a **locally verified authenticator activation PIN**.
4. Recognize the difference between the number of **login steps**, number of **secrets**, and number of **independent factors**.
5. Evaluate common attack scenarios, shared failure points, and account takeover risks.
6. Understand the relationship between MFA and **Authentication Assurance Level (AAL)** under NIST SP 800-63B-4.
7. Establish criteria to inspect a login flow before calling it MFA.

> **Core conclusion:** Password + memorized PIN = **knowledge + knowledge**. The system may add an extra verification layer, yet **does not become MFA simply by having two fields or two screens**.

## 2. Foundational Concepts: Factor, Authenticator, and Evidence

### 2.1. Three Authentication Factor Categories

In NIST's standard classification, the three factor categories are:

| Factor Category | English Name | Examples | What Must Be Proven? |
| --- | --- | --- | --- |
| **Knowledge** | Something you know | Password, passphrase, memorized PIN | The claimant knows a registered secret or information |
| **Possession/Control** | Something you have | Device holding a cryptographic key, hardware security key, smart card, bound OTP-generating device | The claimant controls a registered authenticator |
| **Inherence (Biometrics)** | Something you are | Fingerprint, face, iris used to activate an authenticator | Matching biometric traits within a protected verification flow |

An **authenticator** is the means used to prove control of one or more factors through an authentication protocol. For instance, a security key may hold a private key and require a local PIN before signing a challenge.

Not every "different" piece of information is a different factor type. Examples like **security questions**, pet names, a second password, or a static PIN all fall under knowledge. Details such as **login location, IP address, time of day, or passive browser device fingerprints** are typically *risk/contextual signals*; they do not automatically become independent authentication factors.

**Note on biometrics:** In NIST's assurance model, biometrics are not viewed as a standalone authenticator capable of replacing possession evidence. They are used alongside a **physical authenticator** and an appropriate matching mechanism. A "sign in with face" button is insufficient to determine AAL or MFA without knowing the underlying mechanism and evidence.

### 2.2. Distinguishing Four Easily Confused Concepts

| Concept | Key Question | Examples |
| --- | --- | --- |
| **Secret** | Which value must be kept confidential? | Account password, static PIN |
| **Factor** | What type of evidence about the claimant is it? | Knowledge, possession, inherence |
| **Authenticator** | Which medium produces evidence for the verifier? | FIDO2 key, seeded OTP app, password |
| **Authentication step** | How many times does the UI or system check? | Password screen followed by PIN screen |

Number of secrets ≠ number of factors. Number of screens ≠ number of factors. Even **a single authentication action** with a multi-factor authenticator can prove two factors if the protocol genuinely enforces both.

### 2.3. The Concept of "Independence" in MFA

Two factors are independent in **evidence type** when they test **two different layers of control**. For example:

- A password proves the user knows a secret.
- A security key proves the user controls a private key bound to the account.

An attacker who only knows the password does not automatically possess the private key. Conversely, obtaining the device without the activation factor may be insufficient to use the key.

However, **distinct factor types do not guarantee complete independence against all attack scenarios**. If both a password and an OTP seed are stored on the same malware-infected machine, they can be stolen together. Thus, you must evaluate both **factor classification** and **shared compromise exposure**.

## 3. Proof: Password + Static PIN Remains One Factor Category

Suppose a system requires:

1. User enters password `RiverStone!47`.
2. System checks the password on the server.
3. User enters static PIN `583214`.
4. Server compares the PIN with a registered value.
5. If both match, the system creates a login session.

Both values above are **illustrative dummy data**, not secrets to be used for real accounts.

Classification:

```text
Account password
    └── User knows -> KNOWLEDGE FACTOR

Static account PIN
    └── User knows -> KNOWLEDGE FACTOR

Two inputs / checks
    └── Two pieces of evidence of the same type -> NOT MFA
```

Diagram:

```mermaid
flowchart TD
    A["User"] --> B["Step 1: enter password"]
    A --> C["Step 2: enter static PIN"]
    B --> D["Server checks knowledge secret #1"]
    C --> E["Server checks knowledge secret #2"]
    D --> F{"Both correct?"}
    E --> F
    F -->|Yes| G["Issue login session"]
    F -->|No| H["Reject"]
    G --> I["Conclusion: 2 secrets, 1 factor category"]
```

According to [NIST SP 800-63-4, Authenticators section](https://pages.nist.gov/800-63-4/sp800-63.html), multiple mechanisms of the same factor type remain **single-factor authentication** by classification; NIST explicitly cites a **user-chosen PIN alongside a password** as an example that does not form two factors. The [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) underscores the same conclusion.

### 3.1. Are Two Different Secrets Completely Useless?

Not necessarily. If two secrets are independently generated, properly stored, and checked with rate limiting, an attacker knowing only one secret may not yet log in. **This is an additional control layer within the same knowledge group**.

Still, this benefit differs fundamentally from MFA:

- A phishing site can ask for and capture **both password and PIN** in the same session.
- Users often write down or store both near each other, creating a **common point of failure**.
- Malware or keyloggers can observe both when typed.
- Users may pick guessable PINs, creating a weak verification gate.
- A forgot-PIN flow may rely on that same password or a compromised email, leaving the second layer with negligible value.

Therefore, do not label this "2FA" in compliance reports, do not treat it as satisfying MFA mandates, and do not use it as a reason to omit an independent authenticator.

### 3.2. Are "Two Passwords on Two Different Systems" Two Factors?

Still **no**, if both merely check a secret the user knows. Even if the first password is verified by service A and the second by service B, the flow still uses **knowledge + knowledge**. Separating storage and administration can reduce shared exposure, yet does not change the **factor category**.

### 3.3. Does a Long, Randomly Generated PIN Become a Possession Factor?

No. **Length, randomness, and storage location** affect secret strength without automatically altering classification. A 20-digit PIN that a user must memorize and type directly into the verifier remains a knowledge factor. Conversely, a 6-digit OTP code from a registered device can provide possession evidence—because of its **origin and verification mechanism**, not because it has six digits.

## 4. Important Exception: PIN to Activate a Key-Holding Authenticator

Now examine a different scenario:

1. The user has a FIDO2 security key or smart card registered with the service.
2. The device holds a **cryptographic key** associated with the account; the server never needs the private key.
3. The device requires the user to enter a **local PIN** or pass a biometric check before use.
4. Once activated, the device signs or generates cryptographic proof for the service's challenge.
5. The server verifies the proof against the registered public key/identifier and request context.

Here there are two layers:

- **Possession/Control:** the device holding the cryptographic key (something you have).
- **Knowledge or inherence:** PIN/biometric evidence to activate use of the authenticator (something you know/are).

If the protocol and device **genuinely enforce activation**, the flow can constitute **multi-factor cryptographic authentication** even though the user interacts with only one authenticator.

```mermaid
sequenceDiagram
    participant U as User
    participant V as Authentication Service
    participant A as Key / Authenticator
    V->>A: Challenge bound to authentication request
    A->>U: Request local PIN or biometrics
    U->>A: Provide activation factor
    A->>A: Verify activation and use private key
    A-->>V: Cryptographic proof bound to challenge
    V->>V: Verify signature, challenge, origin/RP ID, and policy
    V-->>U: Accept or reject
```

**The distinguishing point:** the PIN in this example **is not merely a second secret sent to the website**. It is used **at the authenticator or associated device** to unlock use of a registered key. Possession evidence comes from **control of the key and the verification protocol**, not from the PIN digits themselves.

In [NIST SP 800-63B-4, Activation Secrets](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/), such a local PIN is called an **activation secret**. It must remain within the authenticator and associated device rather than being transmitted to the central verifier like a regular account password.

### 4.1. "Entering a PIN to Unlock a Phone" Does Not Mean the Website Uses MFA

A common misconception:

1. User enters a PIN to unlock the phone screen.
2. Opens the browser.
3. Signs into a website using only an account password.

The website **does not automatically receive cryptographic proof** of authenticator control simply because the phone was unlocked. You must inspect the **actual login protocol**: does the website request and verify an assertion from a registered authenticator; does it require user verification?

A screen-unlock PIN can count toward a service's MFA only if it acts as a **genuine activation factor inside a cryptographic authentication flow accepted and verified by that service**. Do not infer from UI experience.

### 4.2. "Device PIN" vs. "Account PIN" Differ

| Aspect | Server-Compared Account PIN | Local PIN Activating a Security Key |
| --- | --- | --- |
| Role | Knowledge-based login secret | Authenticator activation factor |
| Where verified | Verifier/server per password protocol | Authenticator or associated device |
| Is the PIN sent to the service? | Usually sent over a protected channel for server checking | **No**, per NIST's activation secret model |
| Adds possession proof? | No, if only a PIN | **Can**, via key/device producing cryptographic proof |
| Classification | Same category as password | Combined with possession in a multi-factor authenticator |
| What must be checked | Secret storage/comparison and guessing protection | Bound key, local activation, challenge, protocol, policy |

**Do not equate with a plastic card printing a PIN**: a slip of paper or card bearing a static PIN that a user reads and types is merely **secret storage**. To establish possession of an authenticator, the system needs a device-controlled secret/key and a verifiable authentication ceremony.

## 5. Comparing Common Login Flows

| Flow | Actual Evidence | Is It MFA? | Key Points to Note |
| --- | --- | --- | --- |
| Password + server-checked static PIN | Knowledge + knowledge | **No** | Two secrets of the same type |
| Password + second password | Knowledge + knowledge | **No** | Two checks do not change category |
| Password + security questions | Knowledge + knowledge | **No** | Answers can also be easy to look up |
| Static PIN + secret question | Knowledge + knowledge | **No** | Both rely on knowing information |
| Password + **fixed** 6-digit code memorized by user | Knowledge + knowledge | **No** | Digit count does not determine factor |
| Password + TOTP from registered authenticator app | Knowledge + control of OTP authenticator | **Can be MFA** | Seed must be protected; OTP is vulnerable to phishing/relay |
| Password + OTP from registered hardware token | Knowledge + token control | **Can be MFA** | Must verify code, window, and replay protection |
| Password + SMS OTP sent to bound number | Knowledge + out-of-band device/channel | **Can be MFA, though weaker** | SIM swap, hijacking, and phishing; PSTN is restricted in NIST |
| Password + email OTP to mailbox sharing the same password | Potential shared failure mode, weak independence | **Should not assume MFA** | Must examine mailbox controls and assurance policy |
| Security key **not requiring PIN/biometrics** + account password | Possession + knowledge | **Can be MFA** | Verify key assertion and password |
| Security key requiring local PIN, producing valid assertion | Possession + knowledge | **Can be MFA via one authenticator** | Must enforce required user verification |
| Security key requiring local biometrics, valid assertion | Possession + inherence | **Can be MFA via one authenticator** | Biometrics bound to authenticator and checked securely |
| Passkey with user verification required/verified by service | Cryptographic key + suitable activation factor | **Can be MFA** | Review policy, UV, credential type, and assurance scope |
| Password + office IP address | Knowledge + network signal | **Does not make MFA** | IP can be used in risk policy |
| Password + device with "trusted" cookie | Knowledge + session/browser marker | **Does not make MFA** | Cookies are not automatically qualifying possession authenticators |

The word **"can"** in the table is intentional: a technology name alone does not prove the entire implementation meets policy. You must check **account binding of the authenticator, issuance source, secret/key protection, protocol, replay controls, and recovery process**.

## 6. Six-Digit Code: PIN or OTP?

Users often see six digits and call all of them a "PIN." Yet the generation and verification method changes the meaning:

### Case A — Static PIN

An account has PIN `583214`. The user enters that same value at every sign-in; the server compares it to a stored secret. That is a **knowledge factor**.

### Case B — TOTP

A registered authenticator holds a secret seed and uses time to generate changing codes. The verifier also has a corresponding verification mechanism. When the mechanism and seed are properly protected, the code serves to **prove control of the OTP authenticator**. It is **read and typed**, yet does not thereby become a knowledge factor.

OTP codes can still be **phished via fake login pages, relayed while valid**, or exposed if the seed is copied. TOTP is not inherently phishing-resistant.

### Case C — SMS Code

A bound phone number receives a one-time code. Evidence is designed around **the ability to receive a message at a device/communication endpoint**, rather than remembering a static secret. However, phone numbers can be SIM-swapped, hijacked, or socially engineered. Do not assume SMS is strong enough for all risk levels.

### Case D — "OTP" Yet Server Accepts Reused Codes

If a system issues a "one-time code" without expiring it and blocking reuse, or allows backup codes to be reused, the design may fail required replay-protection properties. **The name "OTP" does not guarantee one-time behavior; test actual behavior.**

## 7. Two Layers of Risk: Factor Classification vs. Common Failure Points

### 7.1. Common Failure Point When Both Secrets Are Knowledge

```mermaid
flowchart LR
    A["Phishing page or keylogger"] --> B["Captures password"]
    A --> C["Captures static PIN"]
    B --> D["Signs in with both secrets"]
    C --> D
    D --> E["Account takeover if no other evidence exists"]
```

A user tricked into entering both secrets can lose their account. Putting the PIN on a second screen creates no fundamentally different phishing barrier; an attacker simply mimics both screens.

### 7.2. Two Factors of Different Categories Can Still Be Stolen Together

For instance, a user saves their password in a browser and stores their TOTP seed in the same unprotected environment. Malware on that machine can read both. This **does not change TOTP's theoretical classification**, yet reduces independence against device compromise.

Similarly, if an attacker controls both the recovery email account and the phone number, they can bypass primary MFA. Evaluating factors while ignoring **enrollment, replacement, recovery, and login sessions** misses major attack paths.

### 7.3. Threat Model Table

| Threat | Password + Static PIN | Password + On-Device OTP | Service-Bound Cryptographic Key with UV |
| --- | --- | --- | --- |
| One secret guessed | Other secret remains if independent | OTP still required | Requires key control and activation condition |
| Phishing asking for both codes | Both can be captured | OTP can be relayed | WebAuthn/FIDO bound to RP/origin provides phishing resistance when verified properly |
| Keylogger on input machine | Can capture both | Can capture password/current code | Hard to extract private key from keystrokes alone; endpoint compromise remains a risk |
| Server password/PIN store leak | Can expose both verification secrets | Depends on verifier seed storage | Verifier does not need to store user's private key |
| Loss of physical device alone | Not applicable to two memorized secrets | OTP authenticator may be lost | Key must be protected by appropriate activation/revocation |
| Recovery channel compromise | Both secrets can be reset | OTP factor can be replaced | Another authenticator can be enrolled if recovery is weak |

This table compares **principled control capabilities**, not a claim that any MFA type is invulnerable. WebAuthn phishing resistance depends on the verifier properly checking challenge, origin, RP ID, signature, and policy. Hijacked sessions or compromised endpoints still require dedicated defenses.

## 8. Local PIN and Cryptographic Signature Architecture: What the System Must Check

An implementation using a PIN to activate a cryptographic authenticator is meaningful only when **the service genuinely receives evidence from the authenticator**.

Logical architecture:

```text
User
  | enters PIN or verifies biometrics locally
  v
Registered Authenticator
  | verifies activation factor; uses key without revealing secret
  | signs challenge or generates cryptographic assertion
  v
Verifier
  | verifies signature/key bound to account
  | checks challenge, service context, and UV policy
  v
Authentication Result
```

**Design conditions to inspect:**

1. **Bound key:** the verifier knows the public key or authenticator identifier linked to the right account.
2. **Fresh challenge:** each authentication uses a suitable challenge to mitigate replay risk.
3. **Service origin:** in WebAuthn, the verifier checks origin and RP ID for the right context; reject assertions intended for a spoofed site.
4. **User Verification (UV):** if policy requires local PIN/biometric verification, the relying party must request and verify the proper UV status.
5. **User Presence (UP):** a touch gesture or presence signal can indicate intent; **UP does not equal UV**, nor does it add a knowledge/inherence factor by itself.
6. **PIN retry limits:** the authenticator needs local guessing protection and key protection matching the assurance level.
7. **Enrollment, replacement, revocation:** adding new keys or resetting the PIN must be protected commensurately, avoiding turning recovery into a weak backdoor.

**Counter-example:** A website prompts the user to enter their device PIN directly into a form and claims "device verified." If the website receives no cryptographic proof from the authenticator, collecting the PIN does not prove device possession—and creates PIN-exposure risk.

### 8.1. User Presence Differs from User Verification

In WebAuthn:

- **UP (User Present):** the authenticator confirmed a presence interaction such as a touch.
- **UV (User Verified):** the authenticator performed a local user verification check via a supported mechanism, such as PIN or biometrics.

A website requiring **UV** that only checks **UP** skips a critical condition of its multi-factor policy. Conversely, seeing a valid UV flag is only one piece of evidence: you must still verify the full cryptographic assertion, challenge/origin/RP ID, and account binding.

Refer to [W3C Web Authentication](https://www.w3.org/TR/webauthn/) and NIST SP 800-63B-4 on authenticators.

## 9. Authentication Assurance Level: You Cannot Self-Declare AAL2 with Two Secrets

NIST SP 800-63B-4 (**July 2025** edition) distinguishes three **Authenticator Assurance Levels (AAL)**. AAL addresses confidence in the authentication process, not merely the number of login fields.

| Level | Overview | Key Takeaways for This Topic |
| --- | --- | --- |
| **AAL1** | Basic assurance; single factor permitted | Password + static PIN does not automatically elevate to AAL2 |
| **AAL2** | Requires proving **two distinct factors** through qualifying methods/protocols | Can be two complementary single-factor authenticators, or one multi-factor authenticator |
| **AAL3** | Higher level; requires non-exportable cryptographic keys, phishing resistance, and related requirements | Not every MFA or passkey qualifies for AAL3 |

Under [NIST SP 800-63B-4, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/), AAL2 requires **two distinct factors**. An AAL2 option may use:

- Two complementary single-factor authenticators, e.g., **password + possession evidence from a single-factor cryptographic authenticator**, or
- One **multi-factor authenticator**, e.g., a cryptographic authenticator requiring local activation by PIN or biometrics.

**Do not infer backward:** having two distinct factor types **is not enough** to claim full AAL2 compliance. You must also inspect allowed authenticator types, channel protection, cryptography, account binding, replay resistance, session policy, and other requirements. For AAL2, NIST now requires verifiers **to offer a phishing-resistant authentication option**, even though not every AAL2 use must select that option. AAL3 requires a cryptographic authenticator with **non-exportable** private keys, mandatory phishing resistance, and stricter rules.

### 9.1. MFA Does Not Mean Phishing-Resistant

Password + TOTP can be MFA, yet an attacker can still operate a fake login site and relay the valid TOTP code to the real service the moment the user types it. By contrast, WebAuthn/FIDO is designed to bind evidence to the **service identity (RP ID)/origin**, reducing the ability to replay assertions on spoofed websites. That is why organizations often prioritize **phishing-resistant MFA** for sensitive accounts.

### 9.2. Synced Passkeys vs. Hardware Keys

A passkey with user verification can provide multi-factor authentication for an account, yet does not automatically equal **AAL3**. For instance, **syncable passkeys** can back up/sync private keys under a managed model; NIST does not accept such exportable/syncable keys for AAL3. Evaluate authenticator type, key protection, and applicable requirements against the target assurance level.

## 10. How to Audit a System Claiming "2FA"

When evaluating a login, do not start with "How many steps are there?" Use six questions in order:

1. **What evidence is the system checking at each step?** Password, static PIN, authenticator-generated code, key signature, biometrics, or a contextual signal?
2. **Which factor category does that evidence belong to?** Knowledge, possession, or inherence? If only knowledge + knowledge, stop and conclude: **not MFA**.
3. **Does the verifier genuinely receive and verify evidence of a distinct category?** For WebAuthn, it must verify the cryptographic assertion; for OTP, authenticator binding is required.
4. **Do the two factors share significant points of failure?** Same unprotected device, same secret store, same weak reset flow, or same phishable input channel?
5. **Does the protocol appropriately resist replay, phishing, and guessing?** Do not rely on UI observation alone.
6. **How are factor enrollment, recovery, and replacement protected?** A weak email reset link can undermine the entire assurance level.

### Sample Evaluation Sheet

| Field | What to Record |
| --- | --- |
| Function | Login, transaction step-up, recovery, PIN reset |
| Step 1 evidence | Type, where entered, where verified, whether reused |
| Step 2 evidence | Type, issuing source, where verified, whether bound to account |
| Factor categories | One or from two different categories |
| Protocol / device | Password verifier, OTP verifier, WebAuthn/FIDO, smart card... |
| Phishing / replay | Mitigations or residual risks |
| Recovery | Who can add/replace an authenticator and based on what |
| Conclusion | Multi-step SFA, MFA, or insufficient info to conclude |

For a "password + server-checked PIN" system, you can conclude **multi-step SFA / two knowledge secrets** right at the classification step. For "device PIN + cryptographic signature," examine **protocol evidence** and policy before making a specific conclusion.

## 11. Thought Experiment: Same PIN, Two Different Architectures

Suppose a company has an employee named Minh using PIN `583214` (a hypothetical value) in two models below.

### Model A — Two-Step Login Form

Minh enters their password on the login page and then enters PIN `583214` on the next page. The server stores and checks both secrets. When an attacker builds a phishing page, they can capture and replay both secrets. **There is no separate possession proof.**

**Conclusion:** two knowledge secrets, **not MFA**. It may create an extra hurdle for an attacker knowing only one secret, yet shared phishing risk remains high.

### Model B — Security Key Requiring a Local PIN

Minh inserts a registered security key into the device, enters PIN `583214` when prompted locally by the authenticator, and the device signs a challenge bound to the service. The website receives only a **cryptographic assertion**, never the PIN. Exposing the PIN alone is insufficient to produce an assertion without controlling the key.

**Conclusion:** can be **MFA via a single multi-factor authenticator** if the activation check is enforced and the verifier properly validates the assertion.

### Why Does the Same Numeric String Yield Different Conclusions?

```text
Model A:
    password -> verifier
    static PIN -> verifier
    Evidence: user knows two secrets

Model B:
    PIN -> authenticator (verified locally)
    key-holding authenticator -> creates cryptographic assertion
    assertion -> verifier
    Evidence: key control + PIN activation
```

**The PIN digits do not change the nature**; rather, **the PIN's role in the protocol and the final evidence the verifier actually validates** determine the difference.

## 12. Policy Design: Replacing "Password + Static PIN" with Real MFA

If an organization currently deploys two memorized secrets and wants to raise protection, it can build a roadmap:

### Step 1 — Define Risk and Assurance Requirements

Classify regular accounts, accounts with sensitive permissions, administrators, financial operations, or recovery-detail changes. Establish policy goals instead of just asking to "add another number box."

### Step 2 — Choose a Bound Possession Factor

Prioritize authenticators with cryptographic proof bound to the service and an appropriate activation mechanism, such as **FIDO2/WebAuthn** where supported. For legacy systems, TOTP/hardware OTP can be an improvement, though phishing risk must be assessed. SMS OTP can be a transitional option in some contexts and should not be treated as strongest by default.

### Step 3 — Design Enrollment and Recovery

Do not allow someone who knows only password + static PIN to self-enroll a new possession factor **without passing additional checks** commensurate with risk. Lost-device, phone-change, backup-authenticator issuance, old-key revocation, and recovery flows must be controlled.

### Step 4 — Bind Properly to Login Context

The challenge, login session, and authenticating identity must be linked. Do not accept replayed OTPs or recovery codes. For WebAuthn, verify challenge, origin, RP ID, signature, and UV/UP per policy. Never send local activation PINs to the server as a third password.

### Step 5 — Protect Against Guessing and Manage Sessions

Apply rate limiting for passwords, PINs, OTPs, and recovery; monitor anomalous behavior; restrict privileges and session lifetimes; require step-up when risk or sensitive actions demand it. Do not let an older single-factor session automatically perform MFA-gated operations when policy requires re-authentication.

### Step 6 — Support Usability and Responsible Recovery

Provide suitable fallback options for lost devices, accessibility needs, or unsupported devices. Avoid creating weak bypass paths merely because MFA flows feel cumbersome.

### Implementation Checklist

- [ ] Classified evidence by **factor**, not by step count.
- [ ] Not labeling password + static PIN (same knowledge category) as "MFA."
- [ ] Additional authenticator is bound to the exact account.
- [ ] Verifier validates full evidence, expiration, and context.
- [ ] Local activation PIN is never collected by the website as a central secret.
- [ ] Enrollment, reset, recovery, and device-replacement channels are protected.
- [ ] Guessing limits and anomalous-activity alerts are in place.
- [ ] Session and sensitive-action protection policies are established.
- [ ] Checked phishing exposure and same-device co-compromise risks.
- [ ] Have test evidence, design documentation, and accountable owners.

## 13. What to Check in Security Testing

Factor classification is a **design exercise**; implementation review requires testing in an authorized environment. A code-free test matrix can be built:

| Test Case | Expected in Password + Static PIN | Expected in Protected Cryptographic Authenticator |
| --- | --- | --- |
| Password correct only | Cannot log in if PIN is still required | Cannot use key if possession factor is needed |
| PIN correct only | Cannot log in if password is needed | PIN cannot produce an assertion without the key |
| Both password and PIN correct | Logs in; still **not MFA** | Not an equivalent comparison flow |
| Phishing page prompts for both secrets | Can capture both | Cannot reuse valid signature for another RP if WebAuthn verifies properly |
| Repeated wrong PIN attempts | Must be throttled against guessing | Authenticator must throttle activation-secret attempts |
| Replaying an old assertion | Not applicable in this form | Must be rejected when challenge is no longer valid |
| Skipping UV check when policy requires it | No UV to check | Must reject assertions lacking UV |
| Enrolling a new device via recovery | Must have additional controls | Must protect authenticator-replacement workflow |
| Losing key-holding device | Not applicable | Needs protected revocation/recovery mechanism |

Testing aims to confirm **behavior and evidence**, not just whether the UI displays an "MFA enabled" badge. Test on lab accounts or authorized environments; never harvest real passwords, PINs, or biometrics from others.

### Which Evidence Should Be Retained?

- Approved authentication architecture and flow diagrams.
- Authenticator type, enrollment/account-binding method.
- Where the PIN is verified and what evidence the verifier receives.
- Failure/retry/lockout conditions, challenges, and replay protection.
- How RP ID/origin/UV are verified if WebAuthn is used.
- Testing of authenticator replacement, revocation, and recovery.
- Mapping results against the organization's target AAL.

You do not need to store **plaintext passwords, PINs, private keys, or OTP seeds** to prove a flow is MFA.

## 14. Misconceptions to Correct

| Misconception | Accurate Correction |
| --- | --- |
| "Two login screens mean 2FA." | Two screens can verify the same factor. |
| "Password and PIN are two factors because one has letters and one has numbers." | Both are secrets the user knows. |
| "A 12-digit PIN is strong enough to become a second factor." | Secret strength does not change **factor category**. |
| "A PIN printed on a plastic card means possession." | Reading a static code from a card does not prove control of a cryptographic authenticator. |
| "Any six-digit code is a knowledge PIN." | Six-digit OTPs can prove control of an authenticator; examine source and protocol. |
| "Unlocking a phone with a PIN means the website uses MFA." | The website must actually receive and verify cryptographic authenticator evidence to count a possession factor. |
| "A security key requiring a PIN equals two passwords." | The PIN is an activation secret; possession evidence comes from the key/device and cryptographic assertion. |
| "MFA equals phishing-resistant." | Many MFA methods remain phishable; distinguish **phishing-resistant MFA**. |
| "More factors automatically achieve AAL3." | AAL3 also requires approved crypto, non-exportable keys, phishing resistance, and other properties. |
| "Biometrics replace every authentication method." | Biometrics must be used within an appropriate authenticator architecture; not automatically a standalone authenticator. |
| "With a second factor, recovery does not matter." | Weak recovery can become a bypass path for account takeover. |
| "Trusted-device cookies are always a possession factor." | Browser cookies/markers do not automatically satisfy possession authenticator requirements. |

## 15. Case Exercises

### Exercise 1 — Classify by Factor

An app asks the user to enter a password, then a memorized six-digit PIN that stays unchanged for months. Answer: how many secrets, how many factor types, is it MFA, and how should it be accurately described to users?

### Exercise 2 — Same PIN, Different Conclusions

Scenario A: the PIN is compared by the server against a registered value. Scenario B: the PIN is checked inside a security key and never sent to the website; the website receives a signed assertion bound to its challenge. Point out where possession evidence appears and why the two conclusions differ.

### Exercise 3 — Distinguishing TOTP and Static PIN

Both fields in the UI say "Enter 6-digit code." In flow A the code is the same every time; in flow B the code comes from an OTP app, changes over time, and is generated from a seed on a registered device. Explain why **looking at the UI is insufficient** to classify.

### Exercise 4 — Checking Common Failure Points

A user stores their password and TOTP seed in the same unprotected sync app. Even though the two factor types differ in theory, analyze the shared compromise scenario and propose ways to lower the risk.

### Exercise 5 — Checking WebAuthn

A service states every login must involve a local PIN on the authenticator. In the design, the verifier checks the signature and challenge yet **skips UV**. Identify which policy requirement remains unproven and how to fix the verification flow.

### Exercise 6 — Designing an Alternative

A current system uses password + static PIN and markets it as "2FA." Write a short proposal: how to correct product messaging, an appropriate possession authenticator to add, device binding, guessing throttling, and account recovery.

### Exercise 7 — Evaluating AAL

Compare: (a) password + static PIN; (b) password + registered OTP authenticator; (c) WebAuthn with account-bound key and UV; (d) synced authenticator using exportable keys. Indicate which case **fails the two-factor condition**, and why AAL3 cannot be self-declared from a technology name alone.

### Self-Assessment Questions

1. What is an *authentication factor*?
2. Why are two secrets independent in **value** not necessarily independent in **factor category**?
3. Which two different roles can a PIN play in authentication?
4. Why can an OTP code typed into an input box still prove a possession factor?
5. Under what condition is a PIN activating a cryptographic key meaningful in MFA?
6. How do UP and UV differ in WebAuthn?
7. Is MFA always phishing-resistant?
8. Does password + static PIN satisfy AAL2 just by having two verification steps?
9. Why must device enrollment and account recovery be treated as part of MFA design?
10. What evidence should be collected to audit factor independence without exposing secrets?

## 16. Sample Answers and Reasoning

### 16.1. Short Answers for Three Typical Questions

**Exercise 1:** There are **two secrets**, yet only **one factor category—knowledge**. Therefore it is not MFA. It can be described as "signing in with a password and an additional PIN," **not** advertised as "two-factor authentication."

**Exercise 2:** In A, the server compares two secret values, so it remains knowledge only. In B, the registered authenticator holds a cryptographic key and the PIN only activates it; the verifier checks the assertion, so **possession + knowledge** can exist.

**Exercise 5:** The verifier has not confirmed that mandatory user verification occurred. It must request UV per policy and check UV inside the assertion **alongside** signature, challenge, RP ID/origin, and account binding—not rely solely on a touch (UP).

### 16.2. Self-Grading Rubric

An adequate answer must:

- Explicitly identify the **factor category** of each piece of evidence without inferring from step count.
- Explain **where secrets/keys reside** and where verification is enforced.
- Distinguish **architectural MFA** from **proven AAL**.
- Examine phishing, replay, common failure points, and recovery.
- Propose verification grounded in observable protocol behavior and state, not marketing labels.

## 17. Conclusion

**A password plus a memorized static PIN does not form two independent factors**, because both belong to **something you know**. Two steps can slow down an attacker knowing only one secret, yet do not meet the definition of MFA and do not qualify as AAL2 merely by secret count.

The difference emerges when **the PIN is a local activation factor for an authenticator holding a cryptographic key**: the user must control the device/key and complete an activation step, while the service validates bound cryptographic proof. That can achieve MFA depending on the protocol, UV policy, and other assurance requirements.

When assessing any sign-in flow, ask **"Which types of evidence am I verifying?"** rather than **"How many input boxes do I see?"** That is the foundation for building genuine MFA, avoiding design pitfalls, and accurately rating authentication assurance.

### References

- [NIST SP 800-63-4 — Digital Identity Guidelines, Authenticators section](https://pages.nist.gov/800-63-4/sp800-63.html): definitions of the three factor categories and the example showing PIN + password does not form two factors.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): rules for authentication and authenticator types.
- [NIST SP 800-63B-4 — Authenticators, Passwords, Multi-Factor Cryptographic Authentication, and Activation Secrets](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): distinguishing centrally checked PINs from local key-activation PINs.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): conditions for AAL1, AAL2, AAL3, and phishing resistance.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor classification, threats, enrollment, and recovery.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): distinguishing standard MFA from phishing-resistant solutions.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn/): credentials, challenges, RP ID, origin, user presence, and user verification.
