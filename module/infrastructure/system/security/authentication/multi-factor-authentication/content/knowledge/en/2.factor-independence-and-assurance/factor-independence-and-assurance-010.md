# Multi-Factor Authenticators and Combining Multiple Independent Authenticators

## 1. Problem: Multiple Authentication Steps Do Not Guarantee Multiple Independent Layers

Consider two ways to sign into a critical system:

- **Approach A:** enter a password on a computer, then enter a code from an authenticator app on a phone.
- **Approach B:** use a registered security key, unlock it locally on the device with a PIN or biometrics, and cryptographically confirm the login request.

Approach A uses **two authenticators**: a memorized secret and a code-generating authenticator. Approach B can use **one multi-factor authenticator**: a cryptographic key controlled by an activation factor, such as a PIN or biometrics. Both can satisfy multi-factor authentication requirements in an appropriate design; having two apps or two screens is not automatically stronger than a well-designed single authentication device.

Now consider another scenario: a user stores both their password and their TOTP generation secret in the same data vault, unlocked by the same weak method. The system still *looks like* it asks for a password and then an OTP code, yet an attacker compromising that vault can obtain both. **Two factor categories by definition do not guarantee two independent failure points in practice.**

This lesson belongs to the **Factor Independence and Assurance** chapter of the multi-factor authentication (MFA) topic in general security. The content does not depend on any specific operating system, application, identity service, or programming language.

**After this lesson, you can:**

1. Distinguish **authentication factor**, **authenticator**, **device**, **channel**, and **verifier**.
2. Explain the difference between **combining multiple single-factor authenticators** and **one multi-factor authenticator**.
3. Analyze independence across factor type, secrets/keys, compromise domains, and recovery paths.
4. Identify weak security combinations despite having two or more steps, and avoid counting two authenticators of the same type as MFA.
5. Select suitable combinations for general accounts, sensitive data, and privileged accounts.
6. Explain the relationship among authenticators, phishing resistance, and **authentication assurance levels**.
7. Audit policies for enrollment, usage, backups, replacement, and revocation of authenticators.

## 2. Core Terminology: One Factor Does Not Equal One Authenticator

In identity security, keep these layers distinct:

| Concept | Question to Answer | Examples |
| --- | --- | --- |
| **Authentication factor** | Which category of trait does the evidence rely on? | Something you know, something you have/control, biometric characteristic. |
| **Authenticator** | Which tool/secret produces or supplies authentication evidence? | Password, registered TOTP app, security key, passkey. |
| **Device** | Which hardware/environment houses or runs the authenticator? | Phone, laptop, USB/NFC key, smart card. |
| **Authentication channel** | Through which path are info/challenges transmitted? | Browser, cellular network, authenticator app, cryptographic protocol. |
| **Verifier** | Which component validates evidence and decides acceptance? | Identity service or authentication server. |
| **Relying party (RP)** | Which app/service relies on authentication outcomes to grant access? | Work portal, email, financial service. |
| **Activation factor** | What authorizes use of an already-controlled authenticator? | PIN or biometrics unlocking private-key usage. |
| **Authentication assurance** | What confidence level is reached per specific criteria and controls? | AAL levels under NIST and corresponding requirements. |

The three common factor groups are:

- **Knowledge – something you know:** password, passphrase, PIN.
- **Possession – something you have/control:** an authenticator holding a key/secret, hardware security key, device with a registered authenticator.
- **Inherence – biometric traits:** fingerprint, face, biological trait checked under a sound design.

A single **phone** can contain many things: saved passwords, a TOTP-generating app, passkey cryptographic keys, and biometric sensors. Yet you must never deduce that simply having three capabilities on one phone gives the system three independent factors. Examine **the evidence the verifier actually checks** and **how it is protected**.

### Why Call It an "Authenticator"?

An authenticator is the actual mechanism producing evidence. For example, a **six-digit TOTP code** seen on a screen is the *output* of an authenticator holding the TOTP secret. It is not a standalone device or a new factor simply because the user reads and types the digits.

Likewise, a **backup code** issued by a system does not become a "second security key" just because the user keeps it in a different pocket. Factor classification must rest on the authentication mechanism, not physical storage location or UI naming.

## 3. Single-Factor Authenticators vs. Multi-Factor Authenticators

### 3.1. Single-Factor Authenticator

A single-factor authenticator generates evidence relying primarily on **one factor category**:

- **Password:** proves knowledge of a secret.
- **Cryptographic key requiring presence/touch only, no user verification:** proves control of the authenticator; can be a possession factor.
- **TOTP app:** demonstrates ability to use a secret linked to an authenticator; not an extra knowledge factor merely because the user types the code.
- **SMS code:** can count as a form of control over a registered channel/device, yet faces significant limitations regarding phone-number control and telecom network security.

When authentication uses only one single-factor authenticator, the system generally lacks MFA.

### 3.2. Combining Two Single-Factor Authenticators of Different Categories

Example:

```text
Password (knowledge)
       +
Registered TOTP app (possession)
       ↓
Verifier checks both
       ↓
An MFA mechanism combining two single-factor authenticators
```

Two authenticators **do not have to** reside on two different physical devices to count as combining two factor categories. However, if both reside on one device or depend on one sync account, they may face **simultaneous compromise risk**; see Sections 5 and 7.

### 3.3. One Multi-Factor Authenticator

An authenticator can authenticate based on **control of a key/secret** combined with an **activation factor** before allowing key usage.

Example cryptographic authenticator designed to require:

1. The user holds the device containing the private key or controls the credential.
2. The user enters a PIN or passes on-device biometric verification to activate the key.
3. The device generates cryptographic proof for the matching challenge.
4. The verifier validates the proof and user-verification signal per policy.

An authenticator can combine **possession + knowledge** (key + PIN) or **possession + inherence** (key + biometric verification). This can be MFA within **one experience and one device**, provided the mechanism and verifier checks genuinely meet multi-factor criteria.

**Note:** seeing a security key, passkey, or fingerprint sensor on screen does not automatically achieve MFA. Distinguish authenticators requiring **user presence (UP)**—e.g., a touch gesture—from **user verification (UV)**—e.g., valid PIN/biometrics. Touching a button to indicate presence **does not mean** a knowledge or inherence factor was verified.

## 4. Independence Must Be Evaluated Across Multiple Layers

"Factor independence" is not a binary "yes/no" variable. At least four critical questions apply:

| Independence Layer | Question | Better Example | Example with Dependency Risk |
| --- | --- | --- | --- |
| **Distinct factor categories** | Do proofs belong to two different factor categories? | Password + cryptographic key. | Password + PIN; two security questions. |
| **Secret/key independence** | Does exposing one secret expose the other? | Memorized password and FIDO key with non-exportable private key. | Password and TOTP seed stored in the same weakly protected vault. |
| **Compromise-domain independence** | Can a single incident on a device/account/provider compromise both? | Authentication device managed separately from high-risk computer. | Password, OTP, and recovery email all reside on one compromised phone. |
| **Recovery-path independence** | Can all factors be bypassed via a weaker operation? | Reset flow with risk-appropriate verification, auditing, and approval. | Controlling email or calling support alone strips MFA. |

A system may **meet two factor categories in theory** yet still harbor a common point of failure through storage or syncing. Conversely, a multi-factor authenticator on a single device protected by hardware, user verification, and site-bound cryptography can deliver high assurance without two devices.

Therefore, avoid rigid rules like "two devices are always safer than one" or "one device can never be MFA." Authenticator quality, phishing resistance, key-access restrictions, recovery policy, and endpoint protection matter just as much as device count.

### Two Easily Confused Types of Independence

- **Independence to meet MFA definition:** two pieces of evidence belong to distinct factor categories, or one multi-factor authenticator has an appropriate verification mechanism.
- **Independence against correlated failure:** one attack type, one vulnerability, or one operational failure cannot easily defeat every defensive layer simultaneously.

The second layer heavily drives **real-world risk**, beyond merely counting factors in a standard.

## 5. "Common Failure Domain" — Why Two Factors Can Fall Together

A *common failure domain* is a component whose failure or compromise degrades multiple authentication layers at once.

```mermaid
flowchart TD
    A["Account and session to protect"] --> B["Password"]
    A --> C["TOTP / passkey / key"]
    A --> D["Recovery workflow"]
    E["User device"] -. "May contain" .-> B
    E -. "May contain" .-> C
    F["Password vault / sync account"] -. "May contain" .-> B
    F -. "May contain" .-> C
    G["Recovery email and phone number"] -. "Can alter" .-> D
    H["Attacker compromises a shared domain"] --> E
    H --> F
    H --> G
```

Common dependency domains:

1. **Same password manager / vault:** if both password and OTP seed live in one vault and an attacker obtains decryption access, both proofs can be exposed together. This **does not mean all password managers are insecure**; risk depends on vault protection, device, sync, and unlock method.
2. **Same deeply compromised device:** malware can observe user actions, steal session tokens, or prompt authenticators to sign while the user authenticates. Hardware key protection mitigates key extraction without solving all malware threats.
3. **Same phone number:** SMS OTP and voice-call OTP to the same number do not form two independent possession factors; SIM swap or call forwarding can affect both.
4. **Same sync account:** multiple passkeys across devices may rely on one sync ecosystem. Assess sync-account protection and recovery, especially for privileged accounts.
5. **Same email address:** email serving as both OTP channel and "forgot MFA" channel becomes a bypass if the mailbox is compromised.
6. **Same support agent or weak reset flow:** attackers never need to defeat each authenticator individually if they can ask to remove them.

**Practical step:** map where keys/secrets reside, where activation happens, where the verifier checks, and recovery routes—never stop at recording "MFA=ON."

## 6. Classification Table for Common Combinations

This table assesses **mechanisms**, not compliance certification for any specific product.

| Combination | Two Factor Categories? | Notes on Independence and Protection |
| --- | --- | --- |
| **Password + another memorized PIN** | **No** | Both knowledge; two strings do not make MFA. |
| **Password + security question** | **No** | Both knowledge; answers are often easily looked up or guessed. |
| **Password + TOTP app on separate phone** | **Yes, if properly designed** | Knowledge + possession; OTP remains vulnerable to phishing/relay. |
| **Password + TOTP on the same phone used to log in** | **Can be** | Two devices are not mandatory, yet same endpoint raises simultaneous-compromise risk. |
| **Password + TOTP stored in the same password vault** | **Can classify as two categories**, yet strongly dependent | One vault compromise can expose both; not ideal for high risk. |
| **Password + SMS OTP to registered number** | **Usually yes**, with limited assurance | Combines knowledge + possession channel; SIM swap and phishing are risks. |
| **SMS code + voice call code to the same number** | **Should not count as two independent factors** | Same number and same compromise domain. |
| **Two TOTP apps sharing one seed** | **Does not create two independent factors** | Essentially the same clonable credential, just two copies of one authenticator. |
| **Two FIDO keys enrolled as backups, one used per login** | **Does not automatically create two factors** | Two interchangeable possession authenticators; boosts availability, not factor count per event. |
| **FIDO key without UV, used alone** | **Not automatically MFA** | Can be single-factor possession proof; inspect policy and protocol. |
| **FIDO key + PIN/UV genuinely enforced by verifier** | **Can be a multi-factor authenticator** | Possession + activation factor; site-bound crypto resists phishing. |
| **Passkey with user verification via PIN/biometrics** | **Can be cryptographic MFA** | Must verify UV and actual configuration; do not assume all passkeys match. |
| **Fingerprint + facial scan** | **Not automatically** | Same biometric class; lacks possession/knowledge under standard counting. |
| **Password + code emailed to same account** | **Should not be viewed as strong MFA** | Low independence; email may be compromised or be the very account being accessed; audit policy carefully. |
| **Password + "login from familiar IP"** | **No** | IP/location is a risk signal, not an authenticator. |
| **Password + independent security key** | **Yes** | Knowledge + possession; properly used FIDO/WebAuthn offers strong phishing resistance. |

### Four Takeaways from the Table

- **Two apps are not necessarily two factors.** Two UIs producing the same evidence type—even from one seed—do not increase factor categories.
- **Two devices do not automatically make MFA.** Two possession keys used individually are backups, not two factor categories verified together.
- **One device can perform MFA.** A multi-factor cryptographic authenticator combining key custody and PIN/biometrics can suffice in an appropriate setup.
- **Meeting the definition is insufficient to claim protection against phishing or session theft.** Inspect protocol quality and dependency domains.

## 7. Combining Two Authenticators or Using One Multi-Factor Authenticator?

Both models are valid when designed well; they differ in deployment and risk trade-offs.

**Two single-factor authenticators:** password and TOTP/private-key authenticator; the verifier must validate both. **Strengths:** incremental deployment on password-based systems, broad options for users. **Limitations:** extra login steps, lost devices or OTP phishing, reliance on storage and recovery paths.

**One multi-factor authenticator:** one cryptographic device holding a key and requiring PIN/biometrics to generate proof. **Strengths:** can combine factors in one action, uses cryptographic signatures bound to the service. **Limitations:** requires clear UV rules, cross-device usability, standards support, and replacement workflows on loss.

| Criterion | Two Single-Factor Authenticators | One Multi-Factor Authenticator |
| --- | --- | --- |
| Number of authenticators | Two or more. | One authenticator with multi-factor mechanism. |
| Examples | Password + TOTP; password + possession-only key. | Cryptographic key requiring PIN; passkey with user verification. |
| Physical location | Same or separate devices. | Usually integrated in one device/key. |
| Phishing resistance | Depends on second authenticator and protocol; classic OTP does not stop relay. | Proper WebAuthn/FIDO2 resists phishing well. |
| Device-related risk | Can separate compromise domains or share one endpoint. | Depends on authenticator key protection and activation factor. |
| Recovery and backup | Must manage each authenticator and related secrets. | Needs backup authenticator, plus sync/recovery protection if applicable. |
| Assurance level | Must evaluate against policy/standard criteria. | Also must evaluate against policy/standard criteria; not automatically higher. |

The right question is not "Which model has more steps?" but **"Which evidence does the verifier receive, how is it bound to the service, and how many protective layers can a single incident break?"**

## 8. Same Device vs. Different Devices: Evaluating by Attack Scenario

An overly simplistic view says "keeping TOTP on a phone separate from the laptop is safe, while keeping it on the same phone breaks MFA." In reality, **MFA classification** and **simultaneous compromise risk** are distinct questions.

### 8.1. Computer Logs In, Phone Generates TOTP

User types password on a laptop and reads TOTP from a phone.

- When **only the password leaks**, attackers usually still lack login capability.
- When **only the laptop is lost** while the phone stays safe, the TOTP authenticator remains separate from the login device.
- When **the phone is stolen**, attackers may still need the password, device PIN, or app access.
- During **real-time phishing**, users may type both password and TOTP into a fake page; attackers can relay them within the validity window.

Conclusion: separating devices lowers **certain risks**, without turning TOTP into a phishing-resistant mechanism.

### 8.2. Same Phone Holds Both Password and TOTP App

A user can sign into a site directly from the phone containing both their password manager and TOTP app. Mechanistically, the factors can still span two categories, yet independence against **full device compromise** may be lower.

Ask: where are passwords stored, is the TOTP seed separately protected, is the OS patched, does the device have a reliable screen lock, can malware read or control apps, and which backup/sync accounts have access?

Do not declare "MFA is invalid" merely because two authenticators share a device. **Assess concrete threat risks** and consider stronger cryptographic methods when account impact is high.

### 8.3. Security Key Connected to Laptop, Activated by PIN

Here, the laptop communicates with the website while the security key acts as the authenticator. If the key requires a PIN or proper user verification, possession + activation factor can exist.

A malware-controlled laptop can still spoof prompts, manipulate UI, or steal post-login sessions. Yet private keys inside dedicated hardware are far harder to extract than copyable secrets; WebAuthn also binds proof to the genuine site.

**Lesson:** counting devices never replaces evaluating keys and protocols.

### 8.4. Two Authenticators Sharing One Sync Account

Two separate phones may receive passkeys or TOTP seeds via one sync account. This improves availability when losing one device, yet introduces a **shared recovery/sync domain**. If the sync account uses weak recovery, device-separation gains shrink.

Do not assume all synced credentials are insecure. Assess encryption, login protections on the sync ecosystem, new-device enrollment rules, revocation options, and policy-mandated assurance.

## 9. Authentication Assurance: More Than Adding Factor Counts

**Authentication Assurance Level (AAL)** is a concept in NIST SP 800-63 digital identity guidelines. AAL expresses confidence in the **authentication process** based on technical and operational requirements for authenticators, channels, verifiers, and lifecycle management.

At a high level:

| AAL Level | Learning Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **AAL1** | Basic authentication mechanism; single factor or more permitted per applicable requirements. | Having a strong password does not mean high protection for every risk. |
| **AAL2** | Requires proving **multiple factors** per standard's technical requirements, via combined authenticators or one suitable multi-factor authenticator. | "Two steps" or "SMS OTP" alone does not prove full AAL2 compliance. |
| **AAL3** | Higher assurance requiring phishing-resistant cryptography and matching key/hardware protection and processes. | A FIDO-labeled key or any passkey **does not automatically** make the entire system AAL3. |

To evaluate real compliance, read the **exact edition of NIST SP 800-63B adopted by the organization**, checking normative rules for authenticator types, verifiers, user verification, replay resistance, protected channels, key protection, and lifecycle. This table builds conceptual understanding, **not an AAL certification checklist**.

### 9.1. Why Don't Two Authenticators Automatically Elevate to AAL3?

For example, password + SMS OTP uses two evidence categories in many setups, yet SMS remains exposed to SIM swapping, forwarding, and phishing. It lacks the key protections and verifier bindings of phishing-resistant cryptography.

Conversely, a hardware authenticator with PIN/UV and WebAuthn can satisfy stronger protections, **yet** still requires evaluating hardware, key design, verification policies, enrollment, revocation, and operations. There is no formula saying "one hardware device = AAL3."

### 9.2. Assurance Differs from Access Permissions

Someone can sign in at high assurance yet still hold overly broad privileges. Conversely, a system with sound least-privilege RBAC that lets admin accounts sign in with a leaked password still faces severe risk.

Access decisions should combine: **authentication assurance**, resource sensitivity, least privilege, device/context, session management, and re-authentication timing.

## 10. Phishing Resistance Is Distinct from Factor Count

**Phishing resistance** measures how well an authentication mechanism prevents a spoofed site from using user-supplied evidence to authenticate to the genuine service.

### 10.1. Password + TOTP: Partially Independent Yet Relayable

```mermaid
flowchart LR
    A["User"] -->|"Password + OTP"| B["Fake login page"]
    B -->|"Relayed while code is valid"| C["Genuine service"]
    C -->|"If verification succeeds"| D["Attacker's session"]
```

This diagram illustrates *adversary-in-the-middle / real-time phishing* risk, not an attack procedure to practice. Users can unwittingly supply both proofs to a fake website within seconds.

### 10.2. WebAuthn/FIDO2: Keys Bound to Website Identity

In a proper WebAuthn ceremony, the authenticator signs a challenge scoped to **Relying Party ID** and **origin**, checked by browser/client and verifier. A fake site on a different domain cannot simply take a signature intended for one RP and replay it as valid proof for the genuine RP.

Phishing resistance comes from **protocol design and verifier binding**, not simply because "the user owns a USB stick."

### 10.3. Issued Sessions Still Require Protection

Even after strong authentication, apps issue cookies or access tokens. If a session is stolen, an attacker may reuse it without passing the authenticator again in some systems.

Therefore enforce session management, session lifetimes, token protection, risky-action checks, device revocation, and re-authentication (*step-up*). **Phishing-resistant MFA does not unconditionally protect all post-login activities.**

## 11. Combining Authenticators for Backup Differs from Combining Them at Login

There are two very different ways to use multiple authenticators:

**Simultaneous combination per policy:** the user must prove distinct factor categories within **the same authentication event** or through a suitable multi-factor authenticator.

**Enrolling multiple alternative authenticators:** the user only needs **one of the registered authenticators** to sign in; the others act as backups if a device is lost.

For instance, a user holds Key A for daily use and keeps Key B in a safe as backup. Enrolling two keys **raises availability**, yet when using Key A alone, the verifier does not verify Key B. Backup keys **do not turn one possession factor into two factor categories**.

Similarly, an account offering a choice among any of:

```text
Sign in with:
  [1] WebAuthn key with user verification
  [2] SMS code
  [3] Recovery code
```

The system may support a very strong method alongside weaker paths [2] or [3]. Attackers routinely seek the **easiest permitted path**, not necessarily the option the organization recommends.

### Separating Three Goals

| Goal | Evaluation Question | Example Design |
| --- | --- | --- |
| **Raise login assurance** | Which proofs does a single authentication event require? | Password + FIDO or multi-factor authenticator with UV. |
| **Raise availability** | Does losing one authenticator lock out the account? | Enrolling two controlled keys or backup credentials. |
| **Reduce common failure domains** | Can one incident destroy/steal every authenticator? | Backup key kept off primary device; independently protected recovery. |

An organization may need **all three** goals. Yet designing for these three mechanisms differs and must not be collapsed into a single "factor count" metric.

## 12. Enrollment and Recovery: Where Independence Is Frequently Broken

Even a strong password + security key pairing loses much of its value if anyone controlling a weak email can add a new key or strip the old one.

A trustworthy lifecycle includes:

1. **Binding authenticators to the right account:** require sufficiently strong existing authentication; verify the new authenticator genuinely works.
2. **Managing keys/secrets:** prevent exposure of OTP seeds, private keys, and enrollment QR codes; log issued authenticators without collecting unnecessary secrets.
3. **Adding backup authenticators:** verify the requester, test the authenticator, and alert a trusted channel of changes.
4. **Replacing/revoking:** when a device is lost or compromised, revoke affected authenticators and review issued sessions and tokens.
5. **Full recovery:** enforce identity verification commensurate with risk, log events, and require approvals where needed.
6. **Auditing bypass paths:** ensure legacy apps, alternate login flows, support staff, or reset mechanisms do not silently lower assurance.

### Illustrative Scenario

An enterprise requires admins to sign in with cryptographic key + PIN. Yet when a key is "lost," support staff are permitted to strip all MFA based on personal details and an unverified phone call.

Attackers never need to break the key; they target **the recovery workflow**. That is why the independence of **recovery paths** matters as much as factor independence at login.

### Sync Accounts and Recovery Mediums

With synced passkeys, restoring on a new device may require logging into an ecosystem account. Evaluate:

- Login strength protecting the sync account.
- Mechanisms for adding a new device and verification requirements.
- Access to credential copies, export/recovery capabilities, and key protection.
- How compromised devices are detected, revoked, and responded to.
- Organizational policy on synced passkeys versus device-bound keys.

Availability rises with syncing, yet new dependency domains must be governed. Never treat syncing as automatically "insecure," nor as wholly independent proof.

## 13. Selecting Combinations by Risk Model

Sound selection balances **compromise impact**, **likely threats**, **usability**, **recoverability**, and **standard mandates**.

| Context | Combinations / Authenticators to Consider | Primary Purpose | Additional Checks Needed |
| --- | --- | --- | --- |
| **Typical personal accounts** | Passkey with UV; or unique password + TOTP app where stronger options lack. | Reduce leaked-password and phishing risk per platform capability. | Recovery, lost devices, active sessions. |
| **Primary email / central identity account** | Prioritize phishing-resistant methods with secure backup authenticators. | Protect the account used to recover many other services. | MFA-removal channels, sync account security, tokens/sessions. |
| **System admin accounts** | Suitable phishing-resistant cryptographic authenticators, hardware controls, and UV per policy. | Prevent broad-impact privilege hijacking. | Device binding, provisioning, revocation, privileged recovery. |
| **Users on shared devices** | Separate personal authenticators; never store secrets on shared endpoints. | Shrink common failure domains and data leaks. | Workstation access rights, session logout, authenticator storage. |
| **Users without smartphones** | Organization-issued security keys or devices if platform supports them. | Ensure accessibility and privacy. | Compatibility, backup devices, and support. |
| **Offline systems / specialized gear** | Methods suited to connectivity constraints, e.g., TOTP or cryptographic keys per infrastructure. | Maintain operations without SMS dependence. | Clock sync, provisioning lifecycle, verification, and recovery. |
| **Automated service accounts** | Workload identities, certificates/keys, or short-lived protected tokens by design. | Machine-to-machine auth avoiding long-lived credentials. | Never apply manual OTP; govern issuance, permissions, revocation, rotation. |

For instance, **password + SMS** can beat password alone when no alternative exists, yet should not be claimed to meet high assurance where phishing resistance is required. Instead, place it on an **upgrade roadmap** matching real support capabilities.

### Principle Against Misguided Optimization

Do not pile on endless steps to "increase security." Confusing flows drive users to abandon security, store codes unsafely, blindly tap push approvals, or seek workarounds. Design for **minimal unnecessary friction paired with strong, clear, tamper-resistant evidence**.

## 14. Evaluation Framework for an Authentication Combination

Use a short table for every proposed policy or method:

| Question | Evidence to Record | Red Flags to Re-Examine |
| --- | --- | --- |
| Which two factor categories are genuinely verified? | Knowledge/possession/inherence or multi-factor authenticator with activation. | Counting only two screens, two PINs, or two apps. |
| Which authenticator holds the key/secret? | Password, TOTP secret, hardware/private key, credential store. | Unclear where the second factor is stored. |
| Is **user verification** enforced? | PIN/biometrics used by device per protocol and policy. | Presence-only UP labeled "strong MFA." |
| Is evidence bound to verifier/origin? | Challenge mechanism and origin/RP ID checks where applicable. | Plain OTP typeable into any website. |
| Does compromising one endpoint affect both? | Device diagram and trust boundaries. | Password and OTP/seed leak together from one store. |
| Do backup authenticators share a source? | Secrets/keys, sync, issuance source, and recovery method. | Two TOTP copies sharing a seed counted as two factors. |
| Is the reset/bypass path weaker? | Enrollment/recovery workflow, approvals, audits. | Unprotected email/SMS alone removes MFA. |
| Are brute-force / replay limits in place? | Rate limits, validity windows, reuse blocking, logs. | OTPs guessable indefinitely or reusable. |
| How are post-login sessions protected? | Lifetimes, revocation, step-up, cookie/token security. | Infinite sessions despite strong MFA. |
| Does it meet target policy/assurance level? | Versioned standard docs, tests, security review. | Inferring AAL solely from product name or factor count. |

**How to use:** mark each item *Verified*, *Unclear*, or *Fails*. For high-risk accounts, an uncontrolled recovery path can be a **deployment blocker**, even when regular login steps are strong.

## 15. Testing Independence and Assurance Before Go-Live

An MFA combination may look sound on diagrams yet fail in operations. Test **valid logins, rejections, authenticator changes, and recovery** in test environments or on authorized accounts.

| Test Scenario | Safe Test | Expected Result |
| --- | --- | --- |
| **Missing a required factor** | Try logging in with valid password without supplying second authenticator. | Authentication fails to complete when MFA is required. |
| **Two knowledge factors mistaken for MFA** | Review design containing only password + PIN. | Not recorded as two distinct factor categories. |
| **Authenticator lacking user verification** | Inspect device configuration/specs and UV requirement. | Assurance not elevated merely due to UP touch. |
| **Wrong / expired / reused OTP** | Submit invalid test codes within permitted test limits. | Rejected, throttled against retries, without over-disclosing details. |
| **WebAuthn website binding** | Verify browser/RP ID mechanics in controlled test environment. | Rejects authentication proof generated for another origin/RP. |
| **Primary authenticator lost** | Test sign-in workflow using pre-registered backup authenticator. | Restores authorized access without dropping security rules. |
| **Request to add new authenticator** | Logged-in user without stronger re-verification attempts adding a key. | System requires appropriate verification and triggers alerts/audits. |
| **Revoking old authenticator** | Revoke an authenticator on test account and retry using it. | Authentication rejected for revoked authenticator. |
| **Support-desk recovery** | Attempt support flow with incomplete proof (never use fake info to deceive real staff). | MFA not reset without meeting identity-verification policy. |
| **Legacy login paths / side apps** | Inventory permitted protocols and clients. | No single-factor endpoint bypasses MFA policy. |
| **Sessions after revocation** | In lab, check related sessions/tokens per policy. | At-risk sessions revoked or forced to re-authenticate as needed. |
| **Device / accessibility options** | Test workflow with approved alternative method. | Legitimate users are not forced to own a single specific personal device. |

Never attempt to hijack others' accounts, harvest real users' OTPs, or build unauthorized phishing sites. Properties like phishing resistance and trust-domain isolation can be assessed via protocol docs, configurations, approved integration tests, and vendor evidence.

### Three Results to Record Separately

**MFA classification:** does the combination genuinely use two factor categories or an appropriate multi-factor authenticator?

**Security assurance:** do key protection, protocol, verifier, phishing resistance, replay protection, recovery, and standard rules meet the target?

**Operational resilience:** are backup authenticators, availability, and re-issuance flows robust without causing mass lockouts?

Answering "meets MFA" **does not substitute** for the other two answers.

## 16. Three Decision-Making Analysis Cases

### Case 1 – Password and OTP in One Vault

An employee uses a password manager holding the admin portal password. They also save the portal's TOTP seed inside the same vault and can unlock the vault across devices.

**Analysis:**

- By **factor category**, the verifier checks password and code from the TOTP secret: this can be knowledge + possession.
- By **storage independence**, both depend on one vault and sync account. If the vault is decrypted unlawfully, an attacker can obtain both.
- By **usability**, this setup is convenient and prevents losing codes; never equate convenience with high assurance.
- For **admin account assurance**, evaluate migrating to phishing-resistant cryptographic authenticators with managed issuance/backups.

**Sound decision:** neither claim "same vault means definitely not MFA" nor "two input boxes mean complete independence." Document both **factor combination** and **simultaneous compromise risk**, then check account policy.

### Case 2 – Two Hardware Security Keys

An administrator holds Key A and Key B. They use Key A daily and store Key B in a safe as a backup.

**Analysis:**

- Two keys reduce the risk of **lockout** if one key breaks or is lost.
- When using Key A alone, the verifier **does not** receive two independent possession proofs simply because Key B exists.
- If Key A enforces PIN/UV and meets multi-factor authenticator criteria, **Key A alone** can deliver multiple factors by design—not because Key B exists.
- Key B also needs separate safeguarding, proper owner enrollment, and revocation if lost.

**Sound decision:** record Key B as a **managed backup option**, without adding "one extra factor" to logins performed with Key A.

### Case 3 – Strong Key Yet Reset via Phone Call

A bank or enterprise system mandates a cryptographic authenticator with user verification for login. However, support agents can strip MFA if a caller supplies name, date of birth, and phone number.

**Analysis:**

- Primary login may use a strong authenticator.
- A reset workflow asking only easily searched personal knowledge becomes the **easiest account-takeover path**.
- Assurance reviews must include identity-verification policies, alerts, support RBAC, auditing, and session revocation.
- Alternative methods must meet commensurate protection rather than undermining the entire design.

**Sound decision:** withhold sign-off on system assurance while **recovery/bypass** fails to match risk, regardless of strong cryptographic keys on the login screen.

## 17. Authenticator Selection Checklist for Individuals and Organizations

A short pre-deployment checklist:

- [ ] Accurately identified the two factor categories or multi-factor authenticator accepted by the verifier.
- [ ] Did not count two passwords/PINs, two apps sharing one seed, or two channels sharing one phone number as two independent factors.
- [ ] Documented devices, secret/key storage locations, and linked sync accounts.
- [ ] Checked **user verification** rules without confusing them with **user presence**.
- [ ] Verified whether the method is **phishing-resistant** or relies on relayable manual codes.
- [ ] Identified risks of device compromise, SIM swap, malware, lost keys, and vendor outages.
- [ ] Prepared sufficiently trustworthy backup authenticators avoiding single shared failure points.
- [ ] Audited how authenticators are added, replaced, revoked, and recovered when all devices are lost.
- [ ] Confirmed no legacy login paths, tokens/sessions, or support workflows bypass required assurance.
- [ ] Assessed accessibility to ensure legitimate users can continue working.
- [ ] Selected target assurance by risk against the exact applicable standard/version.
- [ ] Established tests, evidence, and monitoring/revocation accountability during incidents.

If any item is unclear, mark **"unverified"** instead of assuming "safe." For high-privilege accounts especially, phishing resistance, recovery, and session items are often decisive.

## 18. Practical Exercises and Self-Assessment Questions

### Exercise A – Factor Classification or Merely Two Steps?

For each pair, analyze **factor categories**, **authenticator count**, **common failure points**, and **phishing risk**:

1. Password + another PIN.
2. Password + TOTP on a separate phone.
3. Password + TOTP in the same password vault.
4. WebAuthn key with PIN/UV, no account password.
5. Two enrolled security keys, using only one per sign-in.
6. SMS + voice call over the same phone number.
7. Synced passkey across laptop and phone.

Never answer merely "MFA: yes/no." Where details are missing, **state your assumptions**: e.g., is UV verified, where is the OTP seed stored, what does the verifier check?

### Exercise B – Drawing Failure-Domain Diagrams

Pick a test account or hypothetical setup. Draw connections among: website/service, password, second authenticator, devices, sync storage, email/phone number, and recovery workflow.

Highlight which components, if compromised, can invalidate **two or more protection layers simultaneously**. Propose one priority improvement, such as a phishing-resistant authenticator, separating backup storage, or hardening recovery.

**Never include real account passwords, TOTP seeds, enrollment QR codes, OTPs, private keys, or recovery codes** in exercises.

### Exercise C – Designing Policies for Three User Groups

Given a hypothetical system with: (a) general users, (b) staff handling sensitive data, (c) system administrators.

For each group, document:

- Impact level upon account takeover.
- Recommended primary and backup methods.
- Phishing resistance and user verification requirements.
- Shared-device / sync risks.
- Recovery and approval workflow when all authenticators are lost.
- One test proving no weak bypass exists.

### Review Questions

1. What is the difference among *factor*, *authenticator*, *device*, and *channel*?
2. When does **one** authenticator qualify as a multi-factor authenticator?
3. Why isn't user presence automatically equivalent to user verification?
4. Do two authenticators on the same phone automatically fail to be MFA?
5. Do two backup hardware keys create two independent factors during one sign-in?
6. Why do password and TOTP in the same vault risk simultaneous compromise?
7. Does TOTP on a phone separate from the laptop prevent real-time phishing? Why or why not?
8. Where does WebAuthn's phishing resistance originate?
9. Why isn't a FIDO key labeled "security key" enough to prove AAL3?
10. How does AAL2 differ from simply "entering two things"?
11. Why are backup authenticator availability and login assurance separate goals?
12. How can a weak MFA reset workflow undermine a strong authenticator?
13. What dependencies arise when using synced passkeys?
14. Does strong MFA automatically protect login sessions and tokens from all hijacking?
15. When an organization requires high assurance, what else must be checked besides factor count?

## 19. References

The following resources help verify terminology and technical requirements in real assessments. To determine an **AAL**, always consult the official standard and profile adopted by the agency/organization rather than relying solely on summary tables here.

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): definitions of single-factor/multi-factor authenticators, activation factors, lifecycle management, and authentication assurance levels.
- [NIST SP 800-63 – Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): overall scope covering identity proofing, authentication, binding, and federation.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method risks, enrollment/recovery design, phishing limits, and MFA evaluation.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): knowledge on cryptographic keys, passkeys, and cryptographic authenticator UX.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): RP ID, origin, user presence, user verification, and public-key authentication.
- [IETF RFC 6238 – TOTP](https://datatracker.ietf.org/doc/html/rfc6238): time-based one-time password algorithm, illustrating limits of user-typed codes.
- [IETF RFC 4226 – HOTP](https://datatracker.ietf.org/doc/html/rfc4226): counter-based one-time password algorithm.
- [CISA – Multifactor Authentication](https://www.cisa.gov/mfa): account protection guidance encouraging phishing-resistant MFA where feasible.

### Conclusion

**Combining multiple independent authenticators does not mean using more apps, more devices, or more steps.** What matters is whether the verifier validates evidence from **appropriate factor categories**, whether key/secret custody lowers simultaneous compromise risk, and whether the protocol resists phishing as required.

MFA can be achieved through **two single-factor authenticators of different categories** or **one multi-factor authenticator** properly designed and verified. Yet real assurance also rests on authenticator quality, user verification, device/key protection, login sessions, enrollment, revocation, and especially **recovery workflows**.

When evaluating a design, ask: **"How many protective layers can a single incident bypass or disable, and what authentication requirements does the system still satisfy when that happens?"**
