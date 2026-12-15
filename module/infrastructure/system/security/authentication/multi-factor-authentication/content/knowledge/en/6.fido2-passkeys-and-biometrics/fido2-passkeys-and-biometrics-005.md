# Synced Passkeys and Device-Bound Passkeys

A **passkey** is an authentication credential based on **public-key cryptography** used via WebAuthn/FIDO2. Instead of sending a password or one-time code to a website, an **authenticator** holds the private key and creates a signature for the service's *challenge*. The service verifies the signature using the stored public key, while checking **RP ID, origin, challenge**, and user verification policy.

Two passkey types must be distinguished:

- **Synced/syncable passkey (typically corresponding to a *multi-device credential*):** the authentication key can be backed up or transferred to another authenticator through a protected sync/recovery mechanism.
- **Device-bound passkey (typically corresponding to a *single-device credential*):** the private key is designed to be used only within the authenticator that created it and **is not copied** to other authenticators via supported mechanisms.

Both can provide **phishing resistance** via WebAuthn when properly implemented. The core difference is not "which one uses a face and which one uses USB," but rather **key exportability/copyability, trust model, recovery, and assurance level**.

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter in the **multi-factor authentication (MFA) security** track. The content is independent of programming languages, browsers, or device manufacturers. Learners will be able to identify both credential types, explain WebAuthn `BE`/`BS` flags, understand why synced passkeys may fit AAL2 yet fail NIST SP 800-63B-4 AAL3's **non-exportable key** requirement, and design appropriate device/recovery policies.

## 1. First: What Does a Passkey Actually Contain?

Each passkey is a **credential** registered with a specific **Relying Party (RP)**, such as a web service. During registration, the authenticator generates or manages a key pair for the RP:

- **Private key:** protected and used for signing by the authenticator; not sent in the WebAuthn response to the RP.
- **Public key:** stored by the RP alongside the **credential ID** and metadata needed for verification.
- **RP ID:** binds the credential to the RP domain/scope under WebAuthn. A fake service on another domain cannot arbitrarily request a valid signature for the real RP ID.
- **Challenge:** a random, time-limited value used by the RP to prevent *replay*.
- **UP/UV:** indicators that the user is present (*User Presence*) and verified locally (*User Verification*), depending on mechanism and policy.
- **BE/BS:** flags describing whether the credential is eligible for backup and whether it is currently backed up.

A **passkey is not a fingerprint image or facial template**. PINs, device passcodes, or biometrics can be used **locally** by the authenticator to unlock permission to use the private key; the RP receives cryptographic evidence and status flags, without receiving raw biometric data in standard WebAuthn protocols.

### Passkeys and MFA

An authenticator using a **private key (possession)** combined with a **local PIN or biometric verification (activation factor)** can operate as a **multi-factor authenticator**. However, one cannot conclude "every passkey use is MFA" without checking authenticator type, `userVerification` requirement, and `UV` result.

Passkeys can also be used as a second factor alongside a password, or as a **passwordless sign-in** method. These are two different integration patterns; do not equate "passwordless" with "no need to check authentication level."

## 2. Comparing the Two Passkey Types

| Criterion | Synced Passkey | Device-Bound Passkey |
| --- | --- | --- |
| **Nature** | Credential that can be backed up/copied to another authenticator via supported mechanisms. | Credential designed not to copy the private key to another authenticator. |
| **Key exportability** | **Exportable/copyable** within sync service boundaries; does not mean the key is displayed to users. | **Non-exportability** is a protection goal; hardware/policy mechanisms must be evaluated for high assurance. |
| **Multi-device usage** | Can appear on multiple devices authorized to access the sync vault. | One authenticator can serve logins across multiple machines, while the key stays on that authenticator; separate keys can be registered on other devices. |
| **Recovery after device loss** | Keys can be recovered from the sync vault if access rights and recovery mechanisms remain intact. | Requires a registered backup authenticator or account recovery workflow; lost keys cannot regenerate themselves. |
| **Additional trusted parties** | Sync provider, cloud account security, encryption, sync, and recovery policies. | Authenticator manufacturer, on-device key protection, enrollment/replacement workflows. |
| **Phishing protection** | Present when WebAuthn and RP ID/origin/challenge checks are properly enforced. | Similar; not inherently stronger at phishing resistance merely because it is not synced. |
| **WebAuthn `BE`** | Typically `1` — credential is backup eligible (*multi-device*). | `0` — credential is *single-device*. |
| **WebAuthn `BS`** | `0` or `1` depending on backup state reported by authenticator. | `0`; the combination `BE=0, BS=1` is invalid. |
| **Key risks** | Sync account, recovery, and synced devices become attack surfaces. | Device loss/damage, recovery flaws, user having only a single authenticator. |
| **Best fit** | Consumer services, multiple personal devices, prioritizing reduced lockout on device loss. | Administrative environments, org-managed devices, or policies requiring non-exportable keys. |

**Note on terminology:** *Syncable* describes the **capability** to sync, not confirmation that the credential **currently** resides in the cloud. In WebAuthn, a more accurate reading of credential properties is *multi-device* (backup eligible) and *single-device* (not backup eligible). A passkey with `BE=1, BS=0` is still multi-device even if not yet reported as backed up.

## 3. Three Things Commonly Confused with "Device-Bound"

**1. A built-in authenticator (*platform authenticator*)** is not synonymous with a **device-bound passkey**. A phone or laptop can create a passkey usable via syncing. Conversely, a platform authenticator can also create non-exportable credentials if supported by the platform and required by policy.

**2. A portable security key (*roaming/cross-platform authenticator*)** is not synonymous with a synced passkey. A physical FIDO key can be plugged into multiple laptops to sign in, yet **the private key itself remains on the same physical key**. That can be a device-bound credential.

**3. Signing in on a laptop using a phone's passkey via QR/cross-device authentication** is not necessarily syncing the passkey to the laptop. The phone can hold the key and sign the challenge while the laptop merely relays the request over a protected protocol. Without evidence that the key was copied, you must not conclude the laptop now stores the passkey.

```mermaid
flowchart LR
    subgraph SYNC["Synced Passkey"]
      D1["Phone A<br/>credential copy"] --> VAULT["Sync vault / sync fabric<br/>protected key material"]
      VAULT --> D2["Laptop B<br/>credential copy"]
      VAULT --> D3["Phone C<br/>credential copy"]
    end
    subgraph BOUND["Device-Bound Passkey"]
      K["FIDO key / hardware holding private key"]
      PC1["Computer 1"] --> K
      PC2["Computer 2"] --> K
      PC3["Computer 3"] --> K
    end
    RP["Relying Party<br/>stores public key"]
    D1 -. "WebAuthn assertion" .-> RP
    D2 -. "WebAuthn assertion" .-> RP
    K -. "WebAuthn assertion" .-> RP
```

In both models, the RP **does not need to know or hold the private key**. The difference lies in how many authenticators are allowed to use **the same credential** and the paths through which the private key can travel.

## 4. Why Does WebAuthn Provide the `BE` and `BS` Flags?

WebAuthn Level 3 defines two bits in `authenticatorData.flags`:

- **`BE` (*Backup Eligibility*):** whether the credential **is eligible** to be backed up/copied to another authenticator. Determined at credential creation and **must not change** over the credential's lifetime.
- **`BS` (*Backup State*):** whether the credential **is currently reported as backed up**. Value may change with backup state and must be consistent with `BE`.

| `BE` | `BS` | Interpretation |
| :---: | :---: | --- |
| `0` | `0` | **Single-device credential:** not backed up under this credential model. |
| `0` | `1` | **Invalid** per WebAuthn; verifier must detect and treat as a verification error. |
| `1` | `0` | **Multi-device credential**, not currently **reported as backed up**. |
| `1` | `1` | **Multi-device credential**, currently **reported as backed up**. |

### Using the Flags Correctly

1. **At registration:** RP validates flag combinations and records `BE`, `BS` alongside the credential record.
2. **At sign-in:** RP re-verifies flags in the **signature-protected authenticator data** per WebAuthn requirements.
3. **`BE` must remain consistent:** for the same credential, do not accept a change from `0` to `1` or vice versa without a specific specification-compliant process.
4. **`BS` may change:** used to update recovery information and user experience, but never replaces signature or policy verification.
5. **If `BS` flips `1 → 0`:** may indicate a sync-vault issue or backup disabled by the user; consider prompting to add a backup authenticator.
6. **If `BE=0`:** the user risks losing access if their only device fails; design backup methods.

**Do not over-infer:** `BS=1` does not prove how many key copies exist, which country copies reside in, how the provider implemented encryption, or whether target devices have adequate security controls. These flags are **authenticator-reported protocol state**, not an audit certification of the cloud provider.

### What About `UP`, `UV`, and `signCount`?

- **`UP` (*User Presence*):** indicates a user presence check; does not by itself prove a second factor.
- **`UV` (*User Verification*):** indicates the authenticator verified the user. If policy requires local verification to meet MFA, the verifier must **request and check `UV`**, rather than just looking for a face icon on the login screen.
- **`signCount`:** a signature counter that can assist in clone detection on some authenticators. For synced passkeys, a credential may reside on multiple devices and the counter may be 0 or fail to increment simply. **Do not treat a non-incrementing `signCount` as definitive proof of attack**; WebAuthn treats this as a signal to assess based on risk and authenticator type.

## 5. Passkey Registration Flow and Choosing Credential Type

For an RP, the passkey creation flow typically relies on **WebAuthn registration**.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser / Client
    participant RP as Relying Party
    participant A as Authenticator
    U->>C: Request to add passkey
    C->>RP: Start registration in valid session
    RP->>RP: Re-authenticate/step-up if needed
    RP-->>C: Challenge, RP ID, user, policy
    C->>A: WebAuthn create()
    A->>A: Create credential and protect private key
    A-->>C: Public key, credential ID, authData, attestation data
    C->>RP: Send registration response
    RP->>RP: Check challenge/origin/RP ID, flags, policy, attestation as needed
    RP->>RP: Store public key + credential ID + BE/BS
    RP-->>C: Registration successful
```

### Can an RP Mandate "Device-Bound Only"?

WebAuthn lets RPs specify authenticator preferences and requirements such as `userVerification`, `residentKey`, or `authenticatorAttachment`, yet **these hints are not switches guaranteeing a passkey will not be synced**.

If enterprise policy requires non-exportable devices/keys, the RP needs to:

- Clearly define accepted credentials and required assurance levels.
- Check `BE=0` along with appropriate supplemental evidence and policies.
- When trust in authenticator models is required, verify **attestation** and trust chains per policy; do not treat any `AAGUID` or device name as sufficient proof.
- Manage device lifecycles and authenticator provisioning under organizational authority.
- Verify **non-exportability and hardware protection** requirements against applicable products/standards.

**`BE=0` does not by itself certify all AAL3 requirements** or guarantee hardware cannot be exploited. One must examine cryptographic assurance, user verification, phishing resistance, attestation/validation, and operational procedures.

### Avoiding Enrollment Bypass

If someone knowing only a password can add their own passkey to an account without step-up or recovery controls, then however strong the new passkey may be, **the enrollment process has become an account-takeover path**.

Adding, removing, or replacing passkeys must undergo risk-appropriate re-authentication, reliable alerts, rate limiting, and auditing. Never grant administrative privileges solely because a user successfully registered a passkey.

## 6. Sign-In Flow: Both Passkey Types Work the Same at the RP

Whether a passkey is synced or device-bound, the **WebAuthn verification flow** at the RP shares the same core steps:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client / Browser
    participant RP as Relying Party
    participant A as Authenticator
    U->>C: Choose sign in with passkey
    C->>RP: Request authentication options
    RP-->>C: Challenge and verification policy
    C->>A: WebAuthn get() for RP ID
    A->>A: Check UP/UV and use private key
    A-->>C: Signed assertion
    C->>RP: Send assertion + credential ID
    RP->>RP: Verify challenge, origin, RP ID hash, signature, UP/UV
    RP->>RP: Check BE/BS, policy, credential state, replay
    RP-->>C: Create session per accepted privileges and assurance level
```

The verifier **does not ask** "is the private key on the laptop or phone?" to verify the signature. It uses the **credential's public key** and WebAuthn bindings. If a passkey has been synced across multiple devices, multiple valid key copies can produce assertions matching the **same credential ID**.

### Illustrative Examples

- **Scenario A — Synced:** a user registers a passkey on their phone, then another device accesses the synced passkey vault; the user can sign in from the second device with the **same credential**, if allowed by the provider and policy.
- **Scenario B — Device-bound:** a user creates a passkey on a physical security key. Using that key on office or home computers does not sync the private key onto those computers.
- **Scenario C — Cross-device:** a user opens a website on a laptop and uses a phone to complete WebAuthn via a protected handoff connection. The phone signs the challenge; the laptop **does not necessarily** receive a copy of the key.

In all three scenarios, account identity, signature, RP ID/origin, challenge, credential state, and MFA policy must still be verified properly.

## 7. Sync Fabric and Trust Model

A synced passkey can be replicated to other devices through a service authorized by the user. Conceptual flow example:

```mermaid
flowchart TD
    A["Device A creates passkey"] --> B["Key protected in authenticator ecosystem"]
    B --> C["Encrypt/protect key material for sync"]
    C --> D["Sync fabric or backup service"]
    D --> E["Device B authenticates vault access"]
    E --> F["Device B recovers passkey per policy"]
    F --> G["Use local key to sign WebAuthn challenge"]
    G --> H["RP verifies signature via stored public key"]
```

**Syncing does not mean the RP server receives the private key.** When a provider implements protection properly, the private key is backed up/synced within the authenticator ecosystem and still used on the user's device to generate signatures. **However**, protection levels depend on the sync fabric's design, not merely the label "passkey."

### What Should Be Evaluated in a Sync Provider?

| Layer | Governance Questions |
| --- | --- |
| **Backup key encryption** | How is key material encrypted before/during storage? Who can decrypt it? |
| **Sync vault account** | Does signing in to the sync account require commensurate MFA? |
| **Adding new devices** | How are new devices approved/trusted? Is proof from an already-trusted device required? |
| **Cloud account recovery** | Can someone reset and recover passkeys using an overly weak process? |
| **Device/subject management** | Can the user or organization view and revoke devices holding key copies? |
| **Key protection on receiving device** | Are keys protected by secure storage, PIN/biometrics, and anti-extraction mechanisms? |
| **Cross-ecosystem transfer/backup** | Are there sharing, export/import, or credential transfer features? If so, what are the policies? |
| **Observability** | What can the RP actually observe via WebAuthn, and what other trust sources must it rely on? |

**Do not assume all sync fabrics provide identical end-to-end encryption.** NIST standards mandate specific protections for **syncable authenticators** when used within scope. When evaluating products, examine the specific provider's technical commitments and recovery model rather than inferring from branding or a "Sync enabled" toggle.

### Concentration Risk

Syncing brings convenience, yet **the sync-vault management account** becomes a high-value security asset: if an attacker gains permission to add devices or bypasses vault recovery, they can access passkeys within the scope allowed by the sync mechanism. Thus, **protecting cloud accounts and recovery workflows** is part of the passkey threat model, not an afterthought.

## 8. AAL2 and AAL3 Under NIST SP 800-63B-4

**Authenticator Assurance Level (AAL)** describes the assurance level of the entire authentication process per standard requirements, not an automatic badge attached to the word "passkey."

| Topic | AAL2 | AAL3 |
| --- | --- | --- |
| **Assurance level** | Higher assurance than AAL1, requiring multi-factor authentication via permitted options. | Very high assurance requirements, with additional authenticator and session controls. |
| **Exportable auth keys** | May be acceptable if all related requirements are met. | **Not permitted**; requires non-exportable private keys in an appropriate cryptographic authenticator. |
| **Synced passkey** | **May** satisfy AAL2 when meeting authenticator, UV/MFA, and sync fabric protection requirements. | **Does not qualify** because syncing inherently requires key export/copy capability. |
| **Device-bound passkey** | May qualify if AAL2 conditions are satisfied. | **Can be a suitable component**, provided AAL3 conditions for hardware key protection, phishing resistance, and other rules are also met. |
| **Phishing resistance** | Recommended, and an option must be available per NIST requirements. | **Mandatory**. |

Per NIST, keys managed by **syncable authenticators are inherently exportable**; hence NIST permits considering them at AAL2 if conditions are met, and **they cannot be used to achieve AAL3**. For AAL3, **non-exportable keys** must reside in an appropriate protected environment, combined with requirements on intent, cryptography, sessions, validation, and operational processes.

**A device-bound passkey is not automatically AAL3.** For instance, a key running only in software without corresponding hardware key protection, or an RP failing to check `UV`/challenge properly, cannot claim AAL3. For enterprise policies, assurance must be evaluated across the **entire design and specific product**.

## 9. Device Loss, Recovery, and Passkey Revocation

### Synced Passkeys: Convenient Recovery, Yet the Sync Vault Must Be Protected

When phone A is lost, the user can use synced device B or recover passkeys through the provider. That is only safe when:

1. Accessing the sync vault and adding new devices are **strongly authenticated**.
2. Recovery does not rely solely on an easily hijacked factor like a single phone number/email for high-risk accounts.
3. The new device enforces appropriate **screen lock/PIN/biometrics and passkey protection policies**.
4. Identity verification, alerting, and auditing occur when **adding or changing devices**.
5. Users know how to **revoke access for lost devices** within the sync ecosystem.

**Revoking a device from a sync account does not necessarily invalidate every key copy that previously existed on that device immediately**, depending on provider architecture. If a credential is suspected of compromise or unauthorized use, the RP must **revoke the passkey credential on the RP account** and guide registering a new credential per policy.

### Device-Bound Passkeys: Requires Advance Backup Planning

A broken hardware key or a lost phone holding a non-exportable credential can leave the user with no way to sign for that credential. Therefore:

- Register **at least one backup authenticator** when policy and user capability permit.
- Store backup keys in a secure location separate from daily-use devices.
- Provide **recovery codes/recovery paths** with controls commensurate with risk.
- Maintain credential replacement/revocation processes without opening an "ignore MFA" shortcut based solely on an exposed password.
- For organizational accounts, provide device re-issuance, owner verification, support approval, and auditing.

### Revoking at the RP vs. Deleting on the Device

If a user deletes a passkey in their passkey manager, that credential may no longer work on that device, yet **the RP may still store the public key and credential record**. Conversely, when the RP disables a credential, the server stops accepting new assertions, **even if key copies remain in the sync fabric**.

For end users, these two actions should be clearly explained in the UI: **"Delete from device/vault"** and **"Remove sign-in method from account"** can differ.

## 10. Risks to Assess by Passkey Type

| Threat | Synced Passkey | Device-Bound Passkey | Mitigation |
| --- | --- | --- | --- |
| **Phishing website on another domain** | WebAuthn reduces risk when RP ID/origin verified properly. | Similar. | Verify challenge, RP ID, origin, signature, TLS, and policy. |
| **Sync vault compromised** | Can impact keys stored/recovered via vault. | Lacks the same key-export surface if truly non-exportable. | Strong MFA on sync account, recovery protection, trusted devices, and encryption. |
| **Single device lost/damaged** | Opportunity to recover from valid copy. | Risk of losing credential if no backup exists. | Backup authenticators, secure recovery, alerts, and revocation. |
| **Malware or device takeover** | Can exploit passkeys usable on that device or authenticated sessions. | Similar within scope of compromised device/key. | Endpoint protection, requiring local verification, session controls. |
| **Session/token theft** | Passkeys do not automatically protect post-login sessions. | Similar. | Secure cookies/tokens, re-authentication, detection, and revocation. |
| **Recovery social engineering** | May lead to passkey vault access. | May lead to registering a new authenticator at RP. | Appropriate identity proofing, step-up, support restrictions, and audit. |
| **Abuse of device attestation/metadata** | May impact privacy or falsely reject devices. | Similar. | Minimal collection, policy justification, and user privacy respect. |
| **Overly rigid policy** | Blocks users with multi-device needs. | Locks out accounts when a single key is lost. | Risk tiering, backups, accessibility support, and recovery. |

**Neither passkey type cures all attack paths.** A misimplemented passkey verifier at the RP, weak authenticator-change procedures, or stolen session cookies can still lead to account takeover.

## 11. Choosing Passkey Types Based on Need, Not Slogans

### Consumer Services

Often prioritize **synced passkeys** so users can sign in across devices and avoid lockouts when replacing phones. Accompanying conditions include guiding users to **protect sync accounts**, enable local PIN/biometrics, configure recovery, and manage devices.

### Operations Personnel and Privileged Accounts

May require **device-bound credentials**, hardware keys, or enterprise-issued authenticators, along with attestation and administrative controls if high assurance is needed. Organizations must prepare **backup keys**, replacement workflows, and lifecycle management.

### Organizations Using Both Corporate Devices and BYOD

Can apply **group-based policies**: general users may use compliant synced passkeys, while administrative actions or highly sensitive data require stronger authenticator properties. **Do not ban all synced passkeys merely because one account tier requires AAL3** if the system can enforce granular, consistent policies.

### Practical Decision Table

| Need | Option to Consider | Non-Negotiable Conditions |
| --- | --- | --- |
| Ease of use, recovery on phone loss | Synced passkey | Sync account/recovery protected, UV enforced, proper RP policy. |
| Prevent authentication keys from being exportable | Device-bound credential | Verify credential type and key protection properties, not just device name. |
| Achieve NIST AAL3 | Authenticator with **non-exportable** keys meeting all AAL3 rules | Hardware protection, validation, UV/factors, phishing resistance, session/intent, and policy. |
| Sign in across machines with one physical key | Device-bound roaming authenticator | Do not confuse using one key on many machines with key syncing. |
| Sign in with phone from another laptop | Cross-device WebAuthn | Protocol bindings and user verification; do not infer the laptop stored the passkey. |

## 12. Testing Matrix for RP/Verifier

| Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| **New synced credential** | `BE=1, BS=0` | Correctly read as *multi-device not yet reported backed up*, not labeled single-device. |
| **Backed-up credential** | `BE=1, BS=1` | Record backup state per policy without skipping signature/origin checks. |
| **Single-device credential** | `BE=0, BS=0` | Correctly read credential type and guide backup method setup if needed. |
| **Invalid flag pair** | `BE=0, BS=1` | Reject/flag error per WebAuthn checks. |
| **`BE` flag changes** | Previous credential `BE=0`, later assertion reports `BE=1` | Do not silently update; handle as inconsistent data. |
| **`BS` changes** | `BE=1` unchanged, `BS=1 → 0` | Permit valid state change; consider prompting to add backup method. |
| **Wrong origin/RP ID** | Assertion from wrong website/domain | Reject even if signature otherwise appears valid. |
| **Reused challenge** | Submitting assertion for consumed challenge | Reject replay. |
| **Wrong credential/account binding** | Credential belongs to another account | Must not sign in to target account. |
| **Missing UV** | Policy requires user verification, `UV=0` | Reject or prompt for another factor satisfying policy. |
| **`signCount` equals 0** | Synced authenticator does not maintain a meaningful counter | Do not automatically treat as cloning evidence; apply standard handling. |
| **Sign-in on synced device** | Same valid credential from another device | Accept when signature/challenge/policy pass; do not match purely on device name. |
| **Physical key used on another laptop** | Same roaming authenticator, same credential | Works via WebAuthn; do not reclassify credential as synced. |
| **Credential revoked at RP** | Valid assertion from old key | Reject because credential state is inactive. |
| **Insufficiently privileged enrollment** | Attacker knowing only password tries adding new authenticator | Block per step-up/recovery policy. |
| **Device lost without backup** | User cannot use device-bound credential | Secure recovery; do not open a shortcut weaker than policy. |
| **Anomalous cloud recovery** | New device recovers synced credential via sync fabric | Requires risk evaluation and appropriate logging/alerting where observable; RP cannot automatically know all cloud events. |

Tests must use **authorized lab accounts and authenticators**. If simulating flags or malformed assertions is necessary, use legitimate WebAuthn testing tools in a lab; never use real users' data.

## 13. Common Misconceptions

**"Synced passkeys are insecure because they aren't phishing-resistant."** False. When WebAuthn is implemented properly, **both synced and device-bound** credentials are bound to RP ID/origin and resist phishing; the major difference lies in **key copyability and the sync fabric's attack surface**.

**"A passkey on a phone is definitely device-bound."** False. A platform authenticator can provide synced passkeys. Look at actual credential attributes rather than inferring from device form factor.

**"A USB key is used on multiple laptops, so it's a synced passkey."** False. The same physical key can be plugged into many places while the private key remains on that key.

**"`BE=1` means the passkey has definitely been synced."** False. `BE=1, BS=0` indicates the credential is backup-eligible, not yet reported as currently backed up.

**"`BS=1` proves the cloud stores keys insecurely."** False. It does not describe how keys are encrypted or controlled inside the vault.

**"`BE=0` is enough to claim AAL3."** False. AAL3 also entails hardware requirements, non-exportability, assurance controls, and the full authentication process.

**"Having Face ID means the server receives facial images."** False under standard WebAuthn. Biometrics are used locally as an activation mechanism; the server checks signatures and the UV flag.

**"Deleting a passkey on the phone revokes login rights on the website."** Not necessarily. The RP and sync provider keep separate state; the credential must be revoked on the RP account when preventing further use is required.

**"Using passkeys makes account takeover impossible."** False. Session hijacking, endpoint malware, weak recovery, or unprotected enrollment remain viable attack paths.

## 14. Assessment and Implementation Checklist

- [ ] Can distinguish **backup-eligible multi-device credentials** from **non-backup single-device credentials**.
- [ ] Understand synced passkeys require evaluating **sync fabric, cloud account, and recovery**, not just RP verification.
- [ ] Understand **platform vs. roaming authenticator** differs from **synced vs. device-bound credential**.
- [ ] Do not confuse **cross-device authentication** via phone with cloning keys onto a laptop.
- [ ] At registration, RP verifies challenge, origin, RP ID, credential public key, policy, and attestation when applicable.
- [ ] At sign-in, RP verifies signature, challenge, RP ID hash, origin, `UP`/`UV`, and credential/account binding.
- [ ] Check `BE/BS` across all four combinations; know `BE` is immutable and `BS` can change.
- [ ] Do not treat `BS` as proof of copy count, provider, or cloud encryption quality.
- [ ] Do not use `signCount` alone to conclude a device was cloned.
- [ ] Protect **adding, removing, and recovering passkeys** with appropriate step-up and notifications.
- [ ] Provide secure backup authenticators/recovery, especially for device-bound credentials.
- [ ] When **AAL3** is required, verify all NIST conditions; do not use exportable synced credentials.
- [ ] Do not collect raw biometric data at the RP solely to use WebAuthn.
- [ ] Provide credential revocation at the RP and device management at the sync provider.
- [ ] Apply policies based on **account risk level**, not a single default for everyone.
- [ ] Tested device loss, device change, challenge replay, wrong origin, missing UV, invalid BE/BS, and recovery bypass.
- [ ] Maintain minimal audit logs without storing private keys, session tokens, biometric data, or sensitive payloads.

**Conclusion:** Synced passkeys and device-bound passkeys both rely on **public-key cryptography and WebAuthn**, yet have **different key-lifecycle models**. Synced passkeys prioritize multi-device usability and recovery; in return, the sync account and service become a trust boundary to protect. Device-bound passkeys prioritize **keys that cannot be copied off the authenticator**; in return, they require serious backup and device re-issuance workflows. The right decision must be based on **actual credential properties**, UV/BE/BS requirements, AAL level, recovery strength, and the actions being protected—not on phone imagery, vendor names, or "passwordless" slogans.

### Standard References

- [W3C WebAuthn Level 3 — Credential Backup State (BE/BS)](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup)
- [W3C WebAuthn Level 3 — Registration and Authentication Ceremony](https://www.w3.org/TR/webauthn-3/)
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
