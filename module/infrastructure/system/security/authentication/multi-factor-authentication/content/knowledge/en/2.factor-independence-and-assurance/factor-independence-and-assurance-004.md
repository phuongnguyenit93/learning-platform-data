# Proving Device Possession and the Risk of Shared Secret Cloning

An application requires users to enter a password and a six-digit code on their phone. Operators often interpret a valid code as proof that the person signing in **is holding the exact registered phone**. That conclusion can be wrong: if the secret generating the code was copied, another device can generate valid codes too. Conversely, a cryptographic key held inside a well-protected authenticator can prove control of the key without sending the private key to the server.

In multi-factor authentication (MFA), a **possession factor** is not simply "the user has a phone." You must examine **what evidence is generated**, **what the verifier checks**, **to what extent the secret or key can be copied**, and **whether enrollment, sync, or recovery paths weaken independence between factors**.

This lesson belongs to the **Factor Independence and Assurance** chapter. It presents general security principles independent of any specific programming language, operating system, or vendor.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **physical possession of a device**, **control of an authenticator**, **control of a secret**, and **proving control of a cryptographic key**.
2. Explain the **shared secret** mechanism of HOTP/TOTP and why copies of the seed can generate codes identical to the original.
3. Read the differences among **OTP codes**, **HMAC challenge–response**, and **asymmetric signatures** in terms of clonability, replay resistance, and service binding.
4. Carefully evaluate **security keys, device-bound passkeys, syncable passkeys**, **user verification**, and push-notification authentication.
5. Identify shared dependencies across passwords, devices, secret vaults, sync accounts, and recovery mechanisms.
6. Design enrollment, storage, replacement, revocation, and testing requirements for authenticators aligned with account risk.

## 2. What Is Actually Proven?

In an authentication session, distinguish the following four statements:

| Statement | Evidence Required | What Is **Not** Yet Proven |
| --- | --- | --- |
| "This person has a phone" | Physical observation or corresponding check | That the phone holds the genuine registered key |
| "This person received SMS at number X" | Code sent to number X is submitted back | Possession of the exact original physical phone |
| "This party knows OTP seed K" | Valid OTP code computed from K | That only one copy of K exists; that K was never copied |
| "This party can use the private key matching the registered public key" | Valid signature over a fresh challenge | That the key lives on a single device or that the legitimate owner just acted |

**Cryptographic evidence proves the ability to use a secret or key at authentication time; by itself, it does not prove physical uniqueness of a device.** If a key was cloned, synced, or used without authorization by malware, the verifier may see a valid response without knowing how many copies of the key exist.

### 2.1. Concepts to Keep Separate

- **Device:** phone, computer, smart card, security key, or other hardware.
- **Authenticator:** mechanism that stores and uses a secret/key to produce authentication evidence.
- **Secret/Key:** data requiring protection; may be a symmetric seed or a private key.
- **Verifier:** service that checks evidence and makes the authentication decision.
- **Registered user:** subject linked to the authenticator during enrollment/binding.
- **Activation step:** PIN, biometrics, or interaction permitting the authenticator to use the key.

One phone can hold multiple authenticators; one authenticator may be recoverable on multiple devices depending on design. Therefore, **"each device is one factor"** and **"each code is one device"** are both unfounded inferences.

## 3. Four Common Proof Mechanisms

| Mechanism | Client-Side Secret/Key | What Verifier Needs | Session Evidence | Watch-Outs |
| --- | --- | --- | --- | --- |
| **HOTP/TOTP** | Symmetric seed K | K or verification capability derived from K | Short code matching counter/time | Copying seed creates an equivalent code generator |
| **HMAC challenge–response** | Symmetric key K | Usually must protect K or equivalent verification capability | MAC over challenge | Key cloning; server-side key exposure |
| **Asymmetric signature** | Private key | Registered public key | Signature over challenge/context | Private key may be exportable, synced, or misused depending on authenticator |
| **SMS / push notification** | Message-reception rights or app credential | Messaging/push infrastructure and registration state | Submitted code or approval | SIM swap, session takeover, push fatigue, target factor unbound |

Not all "push" implementations are identical possession-proof protocols: some systems use a signed app response, while others rely mainly on session state and APIs. Inspect the specific design rather than relying on the feature name.

### 3.1. Three Questions When Reading a Protocol

1. **Freshness:** is the response bound to a new challenge, timestamp, or counter to prevent replay?
2. **Binding:** is the response tied to the right account, service, session, or transaction being authenticated?
3. **Key protection:** what must be stolen or controlled to forge a valid response?

These three questions separate a short OTP code from an authentication signature tightly bound to the service and a fresh challenge.

## 4. TOTP/HOTP: A Valid Code Does Not Prove a Unique Device

**HOTP** is an HMAC- and counter-based one-time code mechanism; **TOTP** builds on the same principle using stepped time intervals. Conceptually:

\[
\operatorname{HOTP}(K,C)=\operatorname{Truncate}(\operatorname{HMAC}(K,C))
\]

\[
\operatorname{TOTP}(K,t)=\operatorname{HOTP}\left(K,\left\lfloor\frac{t-T_0}{X}\right\rfloor\right)
\]

Here, \(K\) is the **shared secret seed**, \(C\) is the counter, \(X\) is the time-step duration, and \(T_0\) is the epoch start. Before displaying a short code, the algorithm also performs formatting/digit-truncation steps per specification. These formulas explain the model, **not complete implementation code**.

Diagram:

~~~text
           Enrollment: provision seed K
                       |
            +----------+----------+
            |                     |
            v                     v
      Authenticator            Verifier
         holds K               holds K
            |                     |
            v                     v
    Compute TOTP(K,t)     Compute/verify by K,t
            |                     |
            +----- OTP code ----->|
                                  |
                         Match + rate limit
~~~

Normally, someone holding the registered authenticator presents a matching code. However, if seed \(K\) was ever copied during enrollment, backup, or afterward, **every copy with the same seed and matching time can generate valid codes**.

### 4.1. Example: Two Phones Generating the Same Code

~~~text
Phone A: seed K ──> TOTP = 482731
                       ^
                       |  same seed, same time step
                       v
Phone B: seed K ──> TOTP = 482731

Verifier: knows K, checks code 482731
          -> cannot tell A from B using the code alone
~~~

**482731** is merely an illustrative number, not an active code.

Thus, an app showing a valid code does not prove **"the exact registered Phone A"** is in the user's hand. It primarily proves the party submitting the code has **the ability to generate or obtain a valid code**; the seed may still reside solely on A, or may have been copied.

### 4.2. Where TOTP Seeds Can Be Copied

- **QR codes and setup strings** during enrollment are screenshotted, logged, or unintentionally shared.
- **Authenticator backups/syncs** are inadequately protected.
- **Compromised devices** expose the seed if storage software allows reading or exporting it.
- **Verifier storage** is breached or staff/services hold unnecessary access.
- **Device-transfer workflows** reuse the old seed instead of managing new device enrollment per policy.
- **Support tickets/docs** accidentally retain readable QR codes, enrollment URIs, or seeds.

Cloning a seed **does not require stealing the original physical phone**. This is the key difference between *physically taking a device* and *acquiring the ability to produce evidence*.

### 4.3. Is HOTP Immune to Cloning Risk?

No. HOTP uses a counter instead of time, yet still relies on the same seed \(K\). Copying the seed allows another party to generate matching codes; counter drift may cause some codes to be rejected or require resynchronization, **without guaranteeing the seed cannot be cloned**.

## 5. Shared Secrets: Risk on Both Sides

In a symmetric model, **both the authenticator and the verifier** (or authorized verification service) typically must hold sufficient secret material to produce or validate responses. This creates two protection domains.

| Secret Storage Location | Risk Scenario | Consequence |
| --- | --- | --- |
| User device | Lost device, malware, insecure backup/sync | Another party can generate codes if K is obtained |
| Verifier server | Seed database breach, overly broad admin privileges | Can impact many accounts simultaneously |
| Enrollment flow | QR/URI captured or transmitted insecurely | Secret exposed before the first authentication |
| Support/recovery system | Seed disclosed or reused in tickets | Confidentiality lost even if normal login is secure |

**The displayed OTP is not the root secret**, yet remains sensitive evidence while valid and must not be logged or exposed publicly. More importantly, protecting the OTP code does not replace protecting the seed: an exposed seed enables computing many future codes.

### 5.1. Appropriate Verifier Controls

- Encrypt sensitive data in transit and at rest, segregate access privileges, and monitor seed retrieval.
- Use key management / HSM or dedicated services appropriate to the architecture and assurance level.
- Never write seeds into **logs, telemetry, crash reports, tickets, analytics**, or poorly protected test environments.
- Limit code guess attempts, enforce reasonable clock-skew windows, and handle code reuse per policy.
- When seed compromise is suspected, **revoke the old enrollment and issue a new seed** after strong user verification; changing the password alone does not fix a copied seed.
- Isolate environments and operator privileges to contain blast radius.

Do not assume "the seed is encrypted in the database" is sufficient: if the application or operator accounts can bulk-decrypt seeds, that remains an attack vector to protect.

## 6. Symmetric Challenge–Response

Not every shared-secret possession proof is a time-based OTP. An authenticator can receive a **fresh challenge** and return a **message authentication code** (*MAC*) using a symmetric key.

~~~text
Verifier                               Authenticator
   |                                        |
   |--------- random challenge ------------>|
   |                                        |
   |                               R = MAC(K, challenge,
   |                                      bound context)
   |                                        |
   |<---------------- R --------------------|
   |                                        |
   |-- Verify K, challenge, context ------->|
~~~

When designed properly, a fresh challenge defends against **replaying an old response**. Yet if key \(K\) is copied, the copy can still produce valid responses to new challenges. A random challenge **does not automatically make a secret non-clonable**.

To provide meaningful protection, you need:

1. Unpredictable challenges, valid within an appropriate window, and **never reused**.
2. Responses bound to the right account, purpose, and session/transaction context where needed.
3. Verifier checks for algorithm, key, challenge, freshness, and replay prevention.
4. Secret protection on both the response-generating and verifying sides.

If only a challenge string is signed/MACed while omitting transaction type or service identity, a response might be misused out of context in an insecure design. Always evaluate the **complete protocol**, not only the cryptographic primitive.

## 7. Asymmetric Signatures: Verifier Needs No Private Key

In an asymmetric model, the authenticator generates a key pair:

- **Private key:** used for signing, must be protected on the authenticator side.
- **Public key:** registered at the verifier, used to check signatures and needs no secrecy.

~~~text
          At Enrollment
Authenticator                               Verifier
 Generates private/public -- public key --> Stores public key
 Keeps private key

         At Authentication
Verifier --- fresh challenge, context ----> Authenticator
Verifier <---------- signature ------------ Authenticator
          Checks public key, challenge,
          account, context, and policy
~~~

**Crucial advantage:** a database breach containing only **public keys** does not directly hand attackers private keys the way a TOTP seed breach does. This is a major architectural benefit, though the verifier must still guard against tampering with account bindings, session hijacking, and unauthorized credential issuance.

**Limitation:** a valid signature proves the signer could use the matching private key. If the private key is exportable, synced, copied, or a compromised process on the device can invoke signing, a valid signature **does not automatically prove** the legitimate user acted intentionally or that only one device holds the key.

### 7.1. How Does Hardware Key Storage Help?

An authenticator with **non-exportable keys**, brute-force PIN throttling, and local activation requirements makes key cloning substantially harder.

However:

- "Hardware-backed" is a property that must be **proven or ensured through design/attestation and proper policy**, not trusted from a product name alone.
- Non-exportable keys do not mean unauthorized key use is impossible: malware or an unlocked device may abuse signing APIs depending on protections.
- Being **non-exportable** differs from **impervious to all compromise**.
- Attestation can help identify authenticator model or characteristics where appropriate, but does not by itself guarantee each session was initiated by the account owner; privacy and trust policies must also be weighed.

## 8. FIDO2/WebAuthn: Proving Key Control and Service Binding

WebAuthn/FIDO2 is a prime example of cryptographic authentication with a **fresh challenge** and binding to the **relying party (RP)**. Conceptually, when verifying a login assertion, the verifier checks:

~~~text
Registered account / credential?
             |
             v
Does challenge match active request and remain unexpired?
             |
             v
Is signature valid under credential's public key?
             |
             v
Are RP ID hash, origin, and protocol bindings correct?
             |
             v
Do User Presence / User Verification satisfy policy?
             |
             v
Accept or reject per session policy
~~~

This is a **conceptual verification flow**, not a complete substitute for specification-compliant WebAuthn validation. Production deployments must use vetted protocol libraries and corresponding policies.

### 8.1. Why Does This Help Resist Phishing?

In a proper WebAuthn deployment, signature evidence is bound to the genuine service's **RP ID/origin and challenge**. A phishing site on a different origin generally cannot trick the authenticator into producing a valid assertion for the genuine service the way typed TOTP codes can be relayed.

Yet **phishing resistance does not mean immunity to all attacks**:

- The device/session can be compromised after sign-in.
- The verifier may have weak origin or recovery configurations.
- The user may be steered toward a non-phishing-resistant **fallback method**.
- A malicious app can abuse permissions or user-approved operations.

Therefore, assess **both the primary login method and any still-permitted bypass paths**.

### 8.2. User Presence and User Verification

Two properties to keep distinct:

| Property | Meaning | What It Does Not Prove |
| --- | --- | --- |
| **UP – User Presence** | Indicates presence/interaction per authenticator mechanism, e.g., touching the key | That PIN or biometrics were checked |
| **UV – User Verification** | Authenticator checked the user locally via a supported mechanism | That the key is non-clonable, the user cannot be tricked, or the device is uncompromised |

A key with **UP but no UV** can provide well-protected possession; this **does not automatically make** it a multi-factor authenticator. When policy requires local user verification, the verifier must request and check UV properly. Device PIN or biometrics serve as an **activation/check mechanism at the authenticator**, not a secret string that must be sent to the application.

## 9. Device-Bound Passkeys vs. Synced Passkeys

Not all passkeys share the same properties regarding clonability or recoverability.

| Property | Device-Bound Credential | Syncable Credential |
| --- | --- | --- |
| Storage goal | Private key bound/protected within a specific authenticator | Credential has an ecosystem sync/recovery mechanism |
| Use on another device | Typically requires enrolling an additional authenticator | Copies may be usable after syncing |
| Recoverability on device loss | Depends on backup authenticators and recovery | Can be more convenient when switching devices |
| Risks to evaluate | Device loss, unauthorized activation, compromised device | Protection of sync account, participating devices, recovery, and key access |
| What **must not be inferred** | "Impossible to attack" | "Not MFA anymore" or "all synced copies are weak" |

**A synced passkey can still provide phishing-resistant authentication and require UV.** However, proving use of a **registered credential** is not the same as proving **exactly one unique physical phone** exists. If an organization requires a key kept on a managed device/hardware type, it must enforce matching policies, authenticator types, and attribute verification.

WebAuthn exposes signals regarding backup eligibility/backup state for credentials where supported; these **do not replace full device configuration checks or attestation**, and interpreting them depends on the specification, verifier software, and governing policy.

### 9.1. "Syncable" Differs from "Exposed"

Cryptographically protected sync does not automatically mean private keys are readable by attackers. A proper assessment asks:

- Who can add a device to the sync account?
- How are keys encrypted and how is recovery managed?
- Is user verification required each time the credential is used?
- If the sync account is compromised, what still prevents creating another usable copy?
- Can untrusted credentials/devices be detected, managed, and revoked?

That is a **threat model assessment**, not a device count.

## 10. What Role Do Biometrics and PIN Play in Proving Possession?

A device may require a PIN, fingerprint, or facial recognition **before using a private key**. Distinguish:

1. **Device UI unlock:** grants home-screen access, yet may not be re-prompted when using the authenticator.
2. **Authenticator activation:** a specific step permitting use of a key or seed.
3. **Reported and verified user verification:** the protocol informs the verifier that the authenticator performed local checking per policy.

An app displaying "Face verified" is not cryptographic proof for the server if that check occurs only in the app UI without binding to an assertion.

**Backup PIN and biometrics** can be **two alternative ways** to activate the same key. Do not add both together into three factors in a single session when only one option is executed.

## 11. SMS and Push Notifications: What Do They Prove?

### 11.1. Codes via SMS

An SMS code is delivered to a **phone number**. Someone submitting the right code proves the ability to receive or access that code at verification time; it **does not prove exclusive possession of the original phone**.

Loss-of-control paths to review:

- SIM swapping / number hijacking (port-out).
- SMS forwarding, messages appearing on other devices, or ecosystem sync.
- Tricking users into reading/typing the code on a fake site.
- Changing phone numbers via weak support or recovery flows.

SMS can add value in certain contexts, yet is generally not ranked equal to phishing-resistant cryptographic methods, and many standards treat the telecom network as a restricted channel.

### 11.2. Push Approval

An "Approve / Deny" prompt can be stronger or weaker depending on design:

- What key or credential registered the device/app?
- Is the response cryptographically bound to the **challenge, account, and specific request**?
- Is appropriate user verification / screen lock required?
- Are **service name, approximate location, and action being approved** shown to the user?
- Are **push fatigue**, accidental taps, and repeated prompt floods mitigated?

Number matching or displaying transaction details reduces **accidental approvals**, yet **does not automatically turn** every push into a strong phishing-resistant protocol like WebAuthn. Tapping "Yes" multiple times does not create multiple factors.

## 12. Independence: Different Factor Categories Are Not Enough

Suppose an account requires a password and TOTP:

~~~text
                        Login Account
                              |
                  +-----------+-----------+
                  |                       |
              Password                TOTP seed
                  |                       |
                  +-----------+-----------+
                              |
                 Same secret vault / same
                 sync account / same
                    compromised device?
                              |
                              v
                 Simultaneous compromise risk
~~~

The password is **knowledge**; the TOTP authenticator typically represents **possession/control of an authenticator**. Belonging to two different categories can satisfy the definition of MFA, **yet does not mean the two attack paths are statistically or organizationally independent**.

Dependencies to analyze:

| Shared Dependency | Inspection Question | Risk |
| --- | --- | --- |
| Password manager also stores OTP seeds | Who can unlock/sync the vault? | A single vault breach can yield both |
| One cloud account syncs multiple credentials | How strong is adding a new device? | Abuse of sync-account privileges |
| Unlocked phone | Is re-verification required before sensitive actions? | Exploitation of active device/session |
| Recovery email | Can both password and MFA be reset via email? | Bypassing both login factors |
| Helpdesk | Can MFA be removed using easily looked-up details? | Escalation through support workflows |
| Verifier stores many symmetric seeds | Who can perform bulk decryption? | Mass account exposure from a single point |

### 12.1. Difference Between Classification and Assurance

A responsible assessment records separately:

- **Classification:** how many factor categories are genuinely verified?
- **Clonability:** where can the seed/key be copied?
- **Context binding:** is evidence bound to challenge, RP/origin, or transaction?
- **Recovery:** can a new authenticator be created more easily than using the old one?
- **Overall assurance:** does it meet the target policy/standard requirements?

No universal rule says "two devices are always safer than one" or "any OTP equals a security key."

## 13. Enrollment: Where the First Copy Is Easily Created

When a system registers a new authenticator, a **secret or key is bound to the account**. This is a sensitive moment because a user might photograph a QR code, save setup images, or transfer details to another device.

### 13.1. TOTP Enrollment

Principled flow:

~~~text
Sufficiently strong user verification
            |
            v
Generate new, random seed unique to this enrollment
            |
            v
Deliver seed over a protected channel
            |
            v
User configures authenticator
            |
            v
Verify code proving successful setup
            |
            v
Activate binding + log audit/alert
~~~

**Do not treat a QR code left visible after enrollment as harmless**: if it contains the seed, anyone with a copy can generate the same codes. Limit display duration, avoid saving to photo history/logs, and control device-transfer workflows.

### 13.2. Asymmetric Authenticator Enrollment

The core pattern is generating/storing the private key in the authenticator and sending the **public key and valid credential metadata** to the verifier, bound to the right account and registration context.

Checks needed at this stage:

- Who is permitted to **add an authenticator**?
- Has the account been verified and is step-up required?
- Is **attestation** or device-property checking enforced if policy requires it?
- Are anomalies detected when multiple authenticators are added?
- Is enough metadata stored to **revoke credentials** suspected of compromise?

The benefit that "the verifier holds no private keys" only matters if permissions to **enroll new public keys** and modify account bindings are also protected.

## 14. Backup, Device Switching, and Recovery: Independence Does Not Stop at Login

A system with two strong factor categories at sign-in can still be defeated via **"I lost my phone."**

### 14.1. Common Bypass Paths

- Resetting the authenticator via an inadequately verified email.
- Re-issuing a seed or allowing new token enrollment using only a leaked password.
- Support agents stripping MFA based on a few easily gathered personal questions.
- Backup recovery codes stored alongside the password.
- An older login session permitting new device enrollment without re-authentication.

### 14.2. Minimum Requirements for Recovery Workflows

1. Define **account sensitivity** and the evidence threshold required for recovery.
2. Provide **pre-registered backup methods** where possible, rather than creating emergency support loopholes.
3. When adding or replacing an authenticator, require commensurate **re-authentication/step-up**.
4. Notify registered channels, write audit logs, and provide mechanisms to respond to unauthorized changes.
5. Revoke suspected-compromised seeds/credentials and issue fresh keys/seeds appropriately.
6. For privileged accounts, consider **independent approval and multi-party controls** for high-risk recovery.
7. Never expose seeds, private keys, or recovery codes directly in tickets/logs.

Recovery may need dedicated solutions for accessibility and device loss. The goal is **not to turn recovery into the easiest path for an attacker**.

## 15. Designing Against Replay and Phishing

**Replay** is reusing existing evidence; **phishing** can capture evidence or manipulate the user into providing evidence for an attacker's session. The two issues are related but distinct.

| Control | Helps Counter | Limitations |
| --- | --- | --- |
| Fresh random challenge per session | Replaying old signatures/MACs | Does not stop an attacker holding the private key/seed from signing new ones |
| Short TOTP time steps | Reduces code validity window | Does not stop real-time code relay |
| Rate limiting and OTP reuse prevention | Code guessing and reusing the same OTP | Does not solve a copied seed |
| Proper RP/origin binding in WebAuthn | Many cross-service phishing/replay attacks | Does not stop post-auth session hijacking |
| Transaction binding / contextual approval | Mistakenly approving a different transaction | Effective only if verified details are bound and protected |
| Requiring UV or activation PIN at authenticator | Unauthorized key use when activation is missing | Depends on authenticator quality and policy |

**Do not confuse "single-use code" with "unphishable code."** An unused code can still be entered on a fake site and relayed immediately by an attacker.

## 16. Evaluating Assurance: Do Not Infer from a Phone Icon

Authentication systems can be evaluated under an **Authentication Assurance Level (AAL)** framework or other enterprise policies. Merely seeing "there is a device" or "there are two steps" is not enough to assign an assurance level.

Assess at least:

| Dimension | Question |
| --- | --- |
| **Secret/key origin** | Where is the key generated and who has access? |
| **Clonability** | Can the seed/private key be exported, backed up, or synced? |
| **Authenticator protection** | Are there key locks, secure hardware, PIN guessing limits, and signing controls? |
| **Phishing resistance** | Is evidence bound to the service/origin? |
| **User verification** | Is UV required and does the verifier check the result? |
| **Enrollment/recovery** | Who can add or replace authenticators and what evidence is required? |
| **Verifier protection** | Does it hold symmetric seeds? How are they protected and monitored? |
| **Session management** | Can sessions be hijacked or extended without re-authentication? |
| **Independence against attack** | Does compromising one vault/account/device expose every factor? |

When claiming compliance with a specific AAL or standard, cross-check against the **exact version of the normative document and the actual authenticator type**. This lesson does not replace formal testing or certification.

## 17. Scenario-Based Risk Matrix

| Scenario | What Happens | What Does "Possession" Evidence Still Tell Us? | Priority Action |
| --- | --- | --- | --- |
| Phone misplaced; seed only inside protected app | Someone else holds the device | Unknown whether they can generate OTPs | Lock/revoke authenticator per policy, protect account |
| TOTP seed copied from QR photo | Copy can generate codes | Cannot identify the original device | Revoke seed and re-enroll via strong verification |
| Verifier's seed store breached | Many accounts can have OTPs cloned | Valid code does not prove control of original device | Breach response, re-enrollment, and server hardening |
| Device-bound FIDO key lost | Someone else physically holds it | Must evaluate UV/PIN step and lock state | Revoke credential, check for anomalous activity |
| Passkey sync account compromised | Risk of adding/restoring credential copies | Device count may differ from expectation | Protect sync account, revoke, check binding and policy |
| User tricked into typing OTP on fake site | Valid code is relayed | OTP proves code matched, not correct origin | Prioritize phishing-resistant methods, monitor sessions |
| Helpdesk resets MFA too easily | Attacker enrolls a new device | Never needed to bypass original authenticator | Tighten recovery, audit, and notify |

This matrix is for designing controls, not a guide to compromising or testing unauthorized accounts.

## 18. Three Practical Cases to Analyze

### 18.1. One TOTP QR Code, Two Code Generators

An employee enrolls TOTP for a work account. During setup, they accidentally save the QR screenshot into a shared synced photo folder. Later, the system receives a valid code. The verifier **cannot tell from that code alone** whether it came from the employee's phone or another device that read the QR image.

**Lesson:** protect QR/seeds from issuance; if unintended access to the image is suspected, **revoke the old seed and re-enroll**. Changing the user's password does not erase existing copies of the seed.

### 18.2. Same Device, Yet Private Key with UV

A user authenticates with a passkey on their phone. The authenticator holds the private key and requires a local PIN or biometrics to generate an assertion. The service checks the signature, challenge, RP/origin, and UV requirement per policy.

In an appropriate architecture, this can be a **multi-factor cryptographic authenticator** despite using a single physical device and interaction flow. Nevertheless, evaluators must still verify whether the credential can be synced, how the key is protected, and whether recovery lets strangers easily re-issue credentials.

**Lesson:** device count does not directly dictate factor count; protocol evidence and policy are the basis.

### 18.3. Strong Login MFA, Weak Recovery

An organization requires security keys for admin login, yet lets support agents remove the key upon an email request lacking independent verification. An attacker never needs the original key if they can trigger the weak device-replacement path.

**Lesson:** possession controls must span **enrollment, revocation, and recovery**, not just one successful challenge signature.

## 19. Secure Design and Testing Checklist

### 19.1. For System Designers

- [ ] Specify **the exact evidence the verifier checks** and authenticator type, rather than just writing "OTP" or "phone."
- [ ] Identify everywhere seeds/keys can be copied, backed up, synced, or exported.
- [ ] Issue unique seeds/keys per enrollment as appropriate; protect enrollment QR/URIs.
- [ ] Verify challenge/freshness, replay protection, rate limits, and proper context binding.
- [ ] If using WebAuthn, verify challenge, signature, RP ID/origin, and UP/UV flags as required.
- [ ] Protect verifier-side secrets; restrict bulk access and log audit events.
- [ ] Control adding/removing authenticators, number changes, device transfers, and recovery.
- [ ] Provide secure backup methods and revocation capabilities upon device loss.
- [ ] Never let weak fallbacks silently downgrade assurance for sensitive accounts.
- [ ] Establish monitoring, alerts, and incident response when secret exposure is suspected.

### 19.2. Authorized Lab Tests

| ID | Test | Outcome to Confirm |
| --- | --- | --- |
| **T1** | Configure same TOTP seed on two lab emulators | Both generate matching codes at the same time; cannot conclude unique device |
| **T2** | Reuse an already accepted OTP | Verifier handles per replay-prevention and rate-limit policy |
| **T3** | Submit wrong codes beyond allowed threshold on test account | Appropriate rate limit / guessing protection enforced |
| **T4** | Replace device via approved workflow | Requires additional verification, logs audit, and alerts |
| **T5** | Revoke test authenticator | Old credential/seed is no longer accepted |
| **T6** | WebAuthn assertion with invalid challenge or origin in test environment | Verifier rejects |
| **T7** | Policy requires UV yet assertion lacks UV | Verifier rejects |
| **T8** | Use lab-defined recovery path | Cannot bypass risk-commensurate controls |

Tests must use **authorized lab accounts, devices, and systems**, never attempting to read others' secrets or compromise real accounts. For WebAuthn, use trusted protocol test suites and verification libraries rather than rolling custom cryptography for "quick tests."

## 20. Applied Exercises

**Exercise 1 – Assessing a Possession Claim.** A vendor writes: "Entering a valid TOTP proves the user is holding the registered phone." Rewrite the statement accurately and list two conditions that can make it false.

**Hint:** a valid code only proves ability to generate/receive a code; the seed could be copied or the user tricked into relaying the code.

**Exercise 2 – Designing a Threat Model.** Consider an account using password and TOTP, where both password and seed are synced in one secret vault. Draw the assets, shared compromise path, and at least three risk-mitigation measures.

**Exercise 3 – Comparing Protocols.** Fill in the table:

| Criterion | TOTP | HMAC Challenge–Response | WebAuthn |
| --- | --- | --- | --- |
| What data must the verifier retain? | ? | ? | ? |
| Is response bound to a fresh challenge? | ? | ? | ? |
| Risk when secret is copied | ? | ? | ? |
| Bound to genuine RP/origin by default? | ? | ? | ? |

**Exercise 4 – Reading UP/UV Signals.** A touch-only security key versus an on-device passkey requiring UV. Explain why factor count cannot be inferred solely from touch count or screen count, and what the verifier must check.

**Exercise 5 – Reviewing Recovery.** A privileged account uses a hardware key yet allows adding a new key via confirmation email. Propose re-authentication, approval, alerting, and revocation steps to avoid lowering assurance.

## 21. Self-Check Questions

**Q:** Does entering a valid TOTP code prove the user is holding the original phone?

**A:** Not necessarily. It proves the ability to supply a valid code; if the seed was copied or the code relayed, the original device need not be present.

**Q:** Why does using HMAC with a fresh challenge still not prove a unique device?

**A:** Because a fresh challenge prevents replaying old responses, yet a copy of the same key \(K\) can still generate valid responses to new challenges.

**Q:** What advantage do asymmetric signatures have over verifiers storing OTP seeds?

**A:** The verifier can verify signatures using a **public key** without storing private keys. Leaking a public-key store does not directly give attackers signing keys, though account bindings and servers must still be protected.

**Q:** Is a synced passkey automatically non-MFA or non-phishing-resistant?

**A:** No. Evaluate the protocol, UV, key protection/sync, and recovery. Syncing affects the threat model and assurance level, without automatically erasing WebAuthn's origin-binding capability.

**Q:** Are User Presence and User Verification the same?

**A:** No. UP reflects interaction/presence; UV reflects the authenticator locally verifying the user. The verifier must check the signal matching its policy.

**Q:** Why can storing password and TOTP seed in the same vault weaken independence?

**A:** One vault compromise can yield both the knowledge secret and the secret used to generate possession codes. Two factors from different categories can still be broken via one attack path.

**Q:** Does changing the password remediate an exposed TOTP seed?

**A:** No. You must **revoke the old seed/enrollment** and issue a new seed via a secure binding workflow while investigating the leak source.

**Q:** Why must recovery workflows be audited before claiming strong MFA?

**A:** If an attacker can enroll a new authenticator through a weak recovery path, they never need to compromise the original authenticator. Account assurance depends on the entire authentication lifecycle.

## 22. Summary

To evaluate **proving device possession**, do not start by asking "How many phones does the user have?" Determine:

1. **What evidence?** OTP code, MAC, signature, confirmed push notification, or SMS reception?
2. **What does it prove?** Control of a seed/key, ability to receive a code, or use of a registered authenticator?
3. **Can it be copied?** Where could seeds, private keys, or sync/recovery privileges exist?
4. **How is it bound and protected?** Fresh challenge, RP/origin, UV, guessing limits, replay resistance, and key storage?
5. **Are there bypass paths?** Do enrollment, device replacement, recovery, fallback, or sessions lower assurance?

**Remember:** **A valid code proves the capability to produce or receive valid evidence, not by itself a unique physical device.** Shared TOTP/HOTP secrets can be cloned; asymmetric signatures reduce the need for verifiers to hold private keys yet still depend on key protection and binding workflows. Reliable MFA simultaneously requires **appropriate factors, independence against shared compromise paths, sound verification protocols, and a secure authenticator lifecycle**.
