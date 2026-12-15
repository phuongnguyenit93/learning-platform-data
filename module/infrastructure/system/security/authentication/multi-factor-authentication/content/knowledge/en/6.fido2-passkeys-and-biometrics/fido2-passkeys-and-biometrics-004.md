# Hardware Security Keys and Platform Authenticators

## 1. Objectives and Opening Scenario

An employee has two ways to sign in to a work account: plug in a **USB security key** and touch the button, or choose a **passkey on a laptop** and verify with a fingerprint. Both can use public-key cryptography under FIDO2/WebAuthn, yet they differ in where keys are stored, portability across devices, unlocking mechanisms, backups, and procedures when a device is lost.

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter in the field of multi-factor authentication (MFA). The content explains **general security**, requiring no knowledge of specific programming languages or operating systems.

After this lesson, you will be able to:

1. Distinguish a **hardware security key** (typically a roaming authenticator) from a **platform authenticator**.
2. Describe the roles of WebAuthn, CTAP, private key, public key, and *challenge*.
3. Explain why **user presence** differs from **user verification**, and why touching a button is not equivalent to a biometric scan or sufficient for MFA.
4. Distinguish **synced passkeys** and **device-bound credentials**, selecting appropriate backup and revocation approaches.
5. Evaluate phishing resistance, session hijacking risks, device loss, and organizational requirements.

**Core principle:** A website does not need to receive passwords, OTP codes, or fingerprint templates from a FIDO2 authenticator; it verifies **cryptographic evidence** generated for the right service. However, local user verification methods and private key protections must still be evaluated against the specific design.

## 2. How Do FIDO2, WebAuthn, CTAP, and Passkeys Relate?

| Concept | Role | Do Not Confuse With |
|---|---|---|
| **FIDO2** | Public-key cryptographic authentication standards ecosystem | A single device, app, or biometric type |
| **WebAuthn** | Interface and protocol between websites, browsers/clients, and authenticators for registering/signing in with public-key credentials | An OTP code that can be entered on any website |
| **CTAP** (*Client to Authenticator Protocol*) | Protocol for clients to communicate with compatible authenticators, especially external devices | A protocol replacing HTTPS between browser and website |
| **Authenticator** | Component holding/using cryptographic keys and performing authentication operations | A username or session cookie |
| **Passkey** | FIDO/WebAuthn-based cryptographic login credential, generally aimed at passwordless experiences | Mandatory equivalence to fingerprints or to a key locked to one device |
| **Relying party (RP)** | Service relying on authentication and verifying signatures with registered public keys | The user's authenticator |

In WebAuthn, a service typically registers a **key pair scoped to the relying party**. The authenticator holds or manages the **private key**, while the service stores the **public key**, credential ID, and related data. At sign-in, the service sends a fresh challenge and verifies the signature along with contextual info such as **origin** and **RP ID**.

Two communication paths must be distinguished:

```mermaid
flowchart LR
    U[User] --> C[Browser or operating system]
    C <-->|WebAuthn request / response| R[Service / Relying Party]
    C <-->|CTAP or internal interface| A[Authenticator]
    A --> K[Protected private key]
    R --> P[Public key + credential record]
```

For **external security keys**, the browser/client can communicate over USB, NFC, or another supported protocol. With a **platform authenticator**, the OS can use an internal interface instead of a physical CTAP path. The website uses WebAuthn and does not need to know all underlying hardware details.

## 3. Hardware Security Keys: Portable Authenticatable Media

A **hardware security key** is a dedicated device, such as USB-A/USB-C or NFC form factors, capable of holding and using cryptographic keys for sign-in. When used under FIDO2, it typically acts as a **roaming/cross-platform authenticator**: the same key can be used across multiple compatible machines.

Example: an employee uses one key registered with the work portal to sign in sequentially from an office laptop and an authorized workstation at home. Neither machine **needs to possess the credential's private key**; they simply relay requests/confirmations with the security key.

### 3.1. Touch, PIN, and On-Key Biometrics

- **Touching a button (user presence, UP):** proves physical interaction at the time of the request; does not necessarily verify *who* is touching it.
- **Entering the authenticator's PIN (user verification, UV):** a local user verification mechanism prior to using the key per policy.
- **Scanning biometrics directly on the key (if supported):** another UV mechanism, depending on hardware design and biometric template protection.

Not all keys support biometrics, and **a touch-only key does not automatically constitute two-factor authentication**. A key can provide possession and strong phishing resistance, but if a policy requires *multi-factor authentication*, you must check the UV method, authenticator flags/responses, or combine it with another factor under the applicable standard.

### 3.2. Strengths and Limitations

**Strengths:** easily separated from the client device, usable across multiple authorized machines, no need to sync private keys to every machine; some models offer hardware protection and strong PIN rules. Well suited for administrators, high-value accounts, and environments prohibiting key copying by policy.

**Limitations:** can be lost/damaged, requires compatible ports or connectivity, needs backup keys managed; supported protocols/credential types vary across models. A key that supported U2F or had OTP features **does not automatically prove** all FIDO2 features, discoverable credentials, or user verification are supported.

## 4. Platform Authenticators: Integrated into the User's Device

A **platform authenticator** is an authenticator built into a laptop, phone, or tablet. The OS, key-management mechanism, and hardware/software components of the device work together to create and use credentials.

Example: a user chooses "Sign in with a passkey on this device," verifies using fingerprint, face, or PIN/screen lock, and the system generates a signature for the website. The website typically **does not receive facial images, fingerprint templates, or local PINs**: it receives cryptographic evidence and protocol-provided authentication attributes.

### 4.1. "Built-In" Does Not Mean Every Key Is Non-Exportable

A platform authenticator may use a TPM, Secure Enclave, TEE, or another protected keystore, depending on the device. **Do not assume every platform passkey keeps its private key permanently on a single chip**: some credentials can be **securely synced** across devices within a provider's ecosystem.

Distinguish between:

- **Device-bound credentials:** the private key is kept tied to the device/authenticator per policy, generally not exported for syncing like multi-device passkeys.
- **Syncable/multi-device passkeys:** the credential can be recovered or synced to multiple devices after the account owner passes the sync ecosystem's controls.

Both can use **WebAuthn with phishing resistance**. The main difference is the **copying, recovery, and key-protection model**, not whether the website receives a password.

### 4.2. Using a Phone to Sign In on Another Computer

Some ecosystems support cross-device authentication: a browser on a computer requests a passkey from a nearby phone, the user scans a QR/confirms on the phone, and the devices establish a protocol-protected connection. Bluetooth or appropriate proximity checks may be used.

**Important:** the QR code in this flow typically facilitates pairing or initiating **cross-device authentication**, and does not normally contain a private key/passkey being transferred. Do not confuse it with TOTP enrollment QR codes (which typically contain a shared secret). Implementation details and connection conditions vary by platform; always verify the screen, website, and device requesting authentication.

## 5. Comparing the Two Authenticator Types

| Criterion | External Hardware Security Key | Platform Authenticator |
|---|---|---|
| **Location** | Separate, portable device | Integrated or managed on computer/phone |
| **Usage** | Plug USB, tap NFC, or compatible method | Select passkey, device unlock/PIN/biometrics |
| **Private key** | Usually managed inside the key hardware | Can be device-bound or synced depending on credential and provider |
| **Use across machines** | Carry the same key to another machine | Possible via syncing or cross-device authentication |
| **UP/UV** | Touch; PIN/biometrics if model and policy support | Local PIN/biometrics/unlock per policy |
| **Device loss** | Needs backup key or approved recovery | Can recover synced passkey; device-bound credentials may need re-registration |
| **Specific risks** | Key loss/theft, forgotten PIN, reader incompatibility | Device compromise, sync account takeover, weak recovery |
| **Best fit** | Admins, controlled shared machines, non-exportable key policies | Daily sign-in, multiple personal devices, passwordless experience |

**There is no universally "best" choice.** Evaluate account type, assurance requirements, user accessibility, backup policies, and trust in device-management systems. A service can also allow **both options** on the same account.

## 6. How Do Credential Registration and Authentication Work?

### 6.1. Registration

When adding a security key or passkey to an account, a typical WebAuthn flow involves:

1. User initiates registration from a **sufficiently trusted login session**; for critical accounts, the service requires re-authentication before adding a new authenticator.
2. Service creates a **fresh challenge**, specifying relying party info, authenticator selection policy, and appropriate UV requirements.
3. Browser/client verifies website context and requests the authenticator to create a credential. The authenticator generates/registers the key pair in its storage mechanism.
4. User performs touch, PIN, or biometrics according to requirements and device capabilities.
5. Service verifies the registration response, **challenge**, **origin**, **RP ID**, and required attributes, then stores the **public key, credential ID**, and related metadata for the account.

**The private key is not sent to the website in a WebAuthn flow.** With synced passkeys, an encrypted copy of the credential may be handled by the sync ecosystem per provider policy; this differs from sending the private key to the relying party for verification.

### 6.2. Authentication

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser/client
    participant RP as Website/IdP
    participant A as Authenticator
    U->>B: Choose sign in with passkey or security key
    B->>RP: Request authentication
    RP-->>B: Fresh challenge + RP ID
    B->>A: Request assertion
    A->>U: Touch / PIN / biometric per policy
    U-->>A: Complete interaction
    A-->>B: Signature + authenticator data
    B-->>RP: Assertion + client data
    RP->>RP: Verify challenge, origin, RP ID, signature, UV/UP
    RP-->>B: Authentication decision, issue session if valid
```

In this model:

- **Challenge** prevents reusing old evidence as if it were a new request.
- **RP ID and origin** bind the authentication process to the permitted service/web origin.
- The registered **public key** lets the verifier check the signature without holding the user's private key.
- **User presence (UP)/user verification (UV) flags** are protocol signals that the verifier must check against policy.
- After authentication, the service typically issues a **session cookie/token**; that is a session access right, **not a new FIDO2 factor**.

If an attacker lures a user to a fake site on a different domain, compliant WebAuthn browsers/authenticators **will not simply generate a signature for the real website's RP ID from the fake site**. This is the basis of **phishing resistance** compared to typing an OTP into any form.

## 7. User Presence, User Verification, and MFA Concepts

**User presence (UP)** only indicates interaction with the authenticator, such as touching a button. It does not by itself confirm the person touching it is the owner.

**User verification (UV)** is the step where the authenticator locally verifies the user, such as via PIN, biometrics, or an equivalently designed mechanism. With WebAuthn, the service side can request UV and **must verify the result**; a device simply *having fingerprint capability* does not prove the current session used UV.

| Flow | What Is Proved | What **Must Not** Be Inferred |
|---|---|---|
| Touch-only FIDO2 key, UV not required | Control of device holding private key; UP present | Locally verified identity via PIN/biometrics |
| Security key with PIN, verifier requests and checks UV | Key control and completed local verification per policy | That the PIN was sent to the website for comparison |
| Laptop passkey unlocked by fingerprint | Authenticator permitted key use after UV step | That the website stored the user's fingerprint image/template |
| Passkey unlockable by fingerprint **or** PIN | One corresponding UV path was performed | That both PIN **and** fingerprint were checked in one turn |

### 7.1. One Authenticator Can Satisfy Multiple Factors

In certain designs, using a **cryptographic key controlled on the device** combined with a **PIN or biometrics for activation** can satisfy multi-factor authenticator requirements. That differs from entering a website password followed by an OTP code.

However, **do not conclude "FIDO2 = MFA" in every case**. You must identify the authenticator type, key protection method, actual UV, RP policy, and assurance standard applied by the organization. Using UP alone does not mean two factors, and "Face ID/Touch ID" are user interface names, not automatic assurance levels.

### 7.2. Where Are Biometrics Processed?

In common passkey usage, biometric data is matched **locally** by the device or an authorized verification component. The result authorizes the authenticator to use the private key to generate a signature; the website receives cryptographic evidence, **without needing biometric templates**.

This reduces unnecessary sharing of biometric data. Still, devices must control **sensor spoofing, recognition errors, privacy, and fallback mechanisms**. Biometrics are not secrets that can easily be changed like passwords.

## 8. Device-Bound Passkeys, Synced Passkeys, and Discoverable Credentials

Three concepts are frequently mixed up:

1. **Device-bound:** requires the private key not to be synced/exported by authenticator design. Often suitable when an organization wants strict control over the physical token holding the key, though backup paths must be prepared if the device is lost.
2. **Syncable passkey:** credentials can be used across multiple devices after completing the provider's sync and recovery controls. Convenient for users, yet the **sync account, newly added devices, and recovery** become part of the threat model.
3. **Discoverable credential:** the authenticator can locate the matching credential from RP information without necessarily receiving a credential ID list supplied by the website; this supports **usernameless** sign-in experiences. Being *discoverable* **is not synonymous** with *syncable* or *device-bound*.

Example: a security key can store a discoverable credential right on the device without **syncing** it; conversely, a passkey on a phone can be both discoverable and synced depending on the platform.

**Read specific device/product documentation.** Credential storage capacity, sync mechanisms, key export, cross-device usage, and PIN/UV vary across authenticators. Avoid inferring technical properties solely from labels like "passkey" or "hardware key."

## 9. Threat Model and Protection Limits

| Scenario | How Do Security Keys / Platform Authenticators Help? | Remaining Limitations |
|---|---|---|
| Fake website asking for OTP/password | WebAuthn signatures are bound to the right RP/origin, **resisting common phishing relays** | Users can still be tricked into disclosing other data or granting permissions to malicious apps |
| Website's public key database leaked | Private keys are not directly exposed just from copied public keys | Account metadata and other data still need protection; attackers can attack the service |
| Security key lost/stolen | PIN/UV, retry-limit policies, and credential revocation can reduce risk | If only UP is required, whoever holds the key can use it within registered scope per configuration |
| Laptop/phone compromised | Key/UV protection may block some unauthorized operations | Malware, open login sessions, or hijacked actions remain concerning |
| Passkey sync account compromised | Encryption and device verification can reduce risk depending on provider | Device-addition and recovery flows can become an intrusion vector |
| Session cookie stolen | WebAuthn protects the **initial authentication step** | Session tokens can be abused via other paths if unprotected/unbound |
| Recovery email compromised | FIDO2 keys may still protect the primary sign-in flow | Weak recovery flows can allow unauthorized credential replacement/removal |

### 9.1. Phishing Resistance Does Not Mean "Can Never Lose an Account"

WebAuthn is designed to prevent capturing a signature usable on a real website via a fake website on a different domain. It **does not automatically prevent** all account takeover paths, such as session abuse, OAuth consent phishing, endpoint malware, application flaws, or insecure authenticator addition workflows.

Systems must therefore combine **session policies**, privilege limits, factor-change monitoring, device protection, and trustworthy recovery procedures.

## 10. Registration, Backup, Device Loss, and Revocation

### 10.1. Secure Initial Registration

Suppose Mai wants to use a USB key to protect her work account:

1. Mai opens the **correct sign-in portal** from a bookmark or organization-provided app.
2. The portal requires re-authentication using a sufficiently trusted existing factor before adding a key.
3. Mai chooses "Add security key," connects the device, performs the interaction and **PIN/UV if required by the system**.
4. The service completes WebAuthn registration, stores the public key and credential ID bound to the account, and displays a recognizable name such as "Work USB Key."
5. Mai verifies the key can sign in, and also registers an **independent backup key** or an approved recovery option.

Merely ordering a key does not protect an account. It **must be registered with the service**, and users need to recognize **legitimate registration portals** to avoid adding an attacker's credential via a hijacked flow.

### 10.2. Two Backup Keys Are Not Two Simultaneous Factors

If an account registers **key A and key B**, the service stores **two separate credentials**. A single sign-in may use only **one** of the two keys; the other serves as a backup. This improves **availability**, and does not mean the service requires both keys simultaneously to sign in.

Label each key/device clearly, store backup keys in a separate secure location, periodically verify usability, and review the **list of registered credentials**. Do not share PINs or physical keys with others.

### 10.3. When a Security Key or Passkey-Holding Device Is Lost

- **External key lost:** sign in using a registered backup factor; remove/revoke the **credential corresponding to the lost key** on every affected service. Do not assume removing a device name from one app automatically revokes it on all other services.
- **Device holding device-bound passkey lost:** verify sign-in capability with a backup credential, then revoke the old credential at the service. If no factors remain, use the official recovery process.
- **Device holding syncable passkey lost:** lock/revoke sessions and access for the lost device in the sync ecosystem per policy, while also reviewing credentials and sessions at each service. Having a synced passkey can help **restore sign-in ability**, but does not automatically guarantee the lost device no longer holds a usable copy.

**Recovery is not just sending an email and disabling MFA.** A system with strong FIDO2 controls that lets support staff remove all keys based solely on public info can be compromised via recovery. For critical accounts, risk-based verification, change alerts, auditing, and approved recovery procedures are needed.

### 10.4. Replacement and Revocation Must Target Credentials

A key-replacement workflow is: **register new credential → verify login with it → revoke old credential**. When compromise is suspected, handle urgently and **revoke the old credential immediately** depending on risk. Avoid deleting the only access method before establishing a recovery path for the legitimate user, unless isolating an account under an incident response process.

Revoking a credential at a relying party makes that service **stop accepting signatures from the removed credential**; it does not globally disable the hardware itself. After an incident, review **session cookies, recovery codes, granted app permissions**, and any unauthorized newly added credentials.

## 11. Selecting Authenticator Types for Individuals and Organizations

| Situation | Suggested Option | Mandatory Checks |
|---|---|---|
| Individual user with personal phone/laptop | Supported platform passkey, secure backup option | Sync account controls, screen lock, recovery |
| Administrator accessing sensitive systems | Organization-approved security key or device-bound credential per policy | UV/PIN, device lifecycle management, backup credentials |
| Employee using multiple managed workstations | Portable external key or cross-device authentication | Usage rights on authorized machines, ports/NFC, browser protection |
| Environment prohibiting credential copying | Authenticator/credential with appropriate **device-bound** guarantees | Technical evidence, attestation if policy requires, recovery |
| User having difficulty with USB/NFC or unable to use biometrics | Platform authenticator, PIN, or accessible alternatives | Compatibility, accessibility support, avoid locking out legitimate users |
| User prone to losing devices or switching machines often | Protected synced passkey and/or backup key | Sync account protection, adding devices, recovery, and revocation |

### 11.1. Technical Policy Matters More Than Product Labels

When defining system requirements:

- Specify whether **sign-in must have UV or only UP**, and the verifier must verify actual compliance.
- Select the required assurance level per the **applicable standard** and regulations; do not infer from a FIDO logo or having biometrics that every assurance level is met.
- Specify whether **synced passkeys** are permitted or **device-bound credentials** are required; clarify backup/recovery policies.
- Control **adding/removing credentials, changing recovery, and granting admin roles**, not just the sign-in flow.
- Provide options for incompatible devices, loss/damage, and accessibility needs.

### 11.2. What Role Does Attestation Play?

**Attestation** can provide information for the service to evaluate **authenticator type/provenance** during registration. An organization managing devices can use attestation policies and metadata to check approved key types, if supported by client/authenticator/service.

However, **attestation does not prove the identity of the human holding the key**, does not replace user verification, and may carry **privacy/availability** limitations. Many consumer services do not need strict attestation. Request this data only when risk models and policies support it; do not treat the absence of attestation as automatic proof that a passkey is insecure.

## 12. Safe Practice: Two No-Code Scenarios

### Scenario A — Registering a Backup Security Key

**Purpose:** Understand credential binding and recovery capability if the primary device is lost.

**Preconditions:** Use only **a lab account or personal account you own**, a service supporting WebAuthn/FIDO2, and a compatible security key. Never test on someone else's account or unauthorized production accounts.

1. Verify the official address and open the **Security / Passkeys / Security keys** page.
2. Record the list of registered authenticators **by label/type**, without taking screenshots containing recovery codes or sensitive tokens.
3. Register the backup key; follow touch/PIN prompts from **the service and device**, without bypassing checks.
4. Verify the new key can sign in during a **separate test session**; do not sign out of all devices simultaneously before confirming recovery.
5. Confirm the management page shows **two distinct credentials** and understand how to remove the right credential if one key is lost.

**Result to explain:** Why does adding key B not turn a single sign-in with key A into "two factors," and which credential should be removed if key A is lost?

### Scenario B — Comparing Platform Passkeys and External Keys

**Purpose:** Clearly see differences in **where keys are managed** and **how users are verified**.

In an authorized lab environment, try signing in to the same service using a laptop passkey and an external security key. Observe:

| Observation Question | Platform Passkey | External Security Key |
|---|---|---|
| Steps user performs | PIN/fingerprint/face or other mechanism? | Touch, PIN, or on-key biometrics? |
| Needs connection to another device? | Maybe not | Usually plugged/tapped or compatible connection |
| Can be used on another machine? | Sync, cross-device auth, or not? | Carry the key over if supported |
| What does the service store? | Public key/credential ID | Separate public key/credential ID |
| What if the device is lost? | Recovery or synced passkey per policy | Backup key or re-enrollment |

**Do not attempt to export private keys**, install credential-extraction tools, or ask others for their PINs/biometrics. Observing via the UI and credential management page is sufficient for the lab.

## 13. Misconceptions and Common Issues

| Claim / Symptom | Correct Explanation or Resolution |
|---|---|
| "Touching a security key is a biometric scan" | Touch is usually only UP; biometrics/PIN are separate UV mechanisms |
| "With passkeys, every login automatically achieves MFA" | Must check actual UV, policy, and authenticator properties |
| "Websites keep fingerprints for comparison" | In common WebAuthn, biometric verification is local; websites verify assertions |
| "Synced passkeys and device-bound keys are identical" | Differ in storage, export/sync, recovery, and device-loss models |
| "Discoverable credential means syncable passkey" | Discoverable describes **how a credential is located**, not syncing |
| "Registering two keys means both must be used every sign-in" | Two credentials can be alternatives, using just one per turn |
| External key not detected | Check browser/OS, USB/NFC, FIDO2 protocol supported by device, and service policy |
| Device asks for PIN but user forgot it | Use official recovery; do not repeatedly guess or reset the key without understanding impact |
| Passkey is on phone but missing on laptop | Check sync account, access permissions, cross-device support, and credential status at service |
| WebAuthn sign-in succeeded yet account shows strange activity | Check sessions, devices, recovery, and app permissions; do not assume protocol was broken |
| Changed devices and passkey is missing | May be a non-synced device-bound credential; need backup device or re-enrollment |

## 14. Self-Check Questions with Answers

**1. Where do external keys and platform authenticators primarily differ?**  
External keys are dedicated authenticators typically carried across multiple machines; platform authenticators are built into or managed on the device. Both can generate WebAuthn signatures under the same principles.

**2. Is a touch-only key definitely MFA?**  
No. Touch is usually **user presence**, and does not by itself prove **user verification** via knowledge/biometrics; policy and actual verified methods must be checked.

**3. Does the service store the passkey's private key to verify signatures?**  
No. The service stores the **public key and credential ID**; the private key is protected by the authenticator or key-management ecosystem and is not sent to the relying party in WebAuthn flows.

**4. Do synced passkeys automatically lose phishing resistance?**  
No. They can still use WebAuthn with RP ID/origin binding. The risk shifts to **syncing, recovery, and device management**, rather than turning into relayable OTP codes.

**5. Why are two keys/backup paths needed?**  
So the user retains a valid login path if the primary device is lost/damaged. Registering two keys does not mean both are used in the same authentication attempt.

**6. What if a session cookie is stolen after a FIDO2 sign-in?**  
Phishing-resistant authentication **does not automatically protect all session tokens**. Services still need session revocation, endpoint protection, token controls, and re-authentication for sensitive operations.

## 15. Assessment Checklist and References

### Checklist

- [ ] Can distinguish **external/roaming authenticators** from **platform authenticators**.
- [ ] Understand the roles of **WebAuthn, CTAP, RP ID/origin, challenge, and public/private keys**.
- [ ] Do not confuse **UP** with **UV** or assume every key has biometrics.
- [ ] Identify whether a credential is **device-bound**, **syncable**, and/or **discoverable** from technical attributes, not marketing names.
- [ ] Service requests and properly checks **UV/MFA policy** per required assurance level.
- [ ] At least one approved **recovery path or backup credential** exists.
- [ ] Able to remove/revoke the **exact credential** on device loss, while reviewing sessions/recovery.
- [ ] Process for adding a new authenticator includes appropriate re-authentication, alerts, and auditing.
- [ ] Do not equate **phishing resistance** with immunity to malware, session hijacking, or weak recovery.
- [ ] Ensure devices and sign-in methods **meet user accessibility needs**.

### Reference Materials

- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): registration, authentication, origin, RP ID, UP/UV, and public-key credentials.
- [FIDO Alliance — FIDO2](https://fidoalliance.org/fido2/): roles of WebAuthn and CTAP, devices, and applications of the FIDO2 standard.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys, passwordless experience, devices, and recovery.
- [NIST — Digital Identity Guidelines / SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator management, assurance levels, phishing resistance, and sessions.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method selection, lifecycle management, recovery, and MFA risks.

**Conclusion:** Hardware security keys and platform authenticators can both use **phishing-resistant WebAuthn cryptography**, yet differ in **where keys are managed, portability, UP/UV mechanisms, and recovery**. Choosing the right option requires evaluating authentication policy, device protection, backup credentials, and login sessions—rather than merely counting devices or relying on labels like "passkey" or "biometrics."
