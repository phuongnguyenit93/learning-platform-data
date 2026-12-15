# Distinguishing Device Touch, User Presence, and User Verification

## 1. Three Actions That Look Similar Yet Prove Different Things

Someone signs into an account with a security key. The website asks to **touch the key**; the user touches it and logs in successfully. On another service, the device prompts to **enter a PIN** before touching the key. On a phone, the user **scans a fingerprint** to use a passkey. All three experiences involve interacting with a device, yet they do not prove the same thing.

The distinctions to make are:

- **Device touch (touch / user gesture):** a *physical action or UI interaction*. The action itself is insufficient to prove identity and does not always become cryptographic evidence.
- **User Presence (UP):** a property of an **authenticator operation** indicating the authenticator checked for presence/interaction via its supported mechanism. In WebAuthn, this is a flag included in the authenticator data.
- **User Verification (UV):** the authenticator performed a **local check of the user** using a supported method, such as a PIN or biometrics, for that authentication event.

**UP does not equal UV; UV does not equal "legal identity verified"; a physical touch does not automatically mean a valid UP flag exists.**

This lesson belongs to the **Factor Independence and Assurance** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module. Its goal is **understanding the nature of multi-factor authentication and related factors**. All concepts are presented at the level of **general authentication security**, independent of any programming language, operating system, framework, or vendor.

After this lesson, you can:

1. Distinguish a touch gesture, the UP flag, the UV flag, and cryptographic key-possession evidence.
2. Explain why a touch-only security key **is not automatically MFA** on its own.
3. Determine when a local PIN or biometrics produces **user verification** in a registered authenticator.
4. Read the meaning of UP/UV flags in WebAuthn accurately without skipping signature, challenge, and origin checks.
5. Distinguish `required`, `preferred`, and `discouraged` UV preferences from **verifier policy enforcement**.
6. Evaluate password + security key, passkeys, push approvals, and recovery in terms of factor independence and assurance.
7. Build test questions to catch systems that check UP while ignoring UV, or judge solely from the UI.

## 2. Core Definitions and Boundaries of Each Concept

| Concept | Where It Appears | What It Proves | What It Does **Not** Prove |
| --- | --- | --- | --- |
| **Physical touch** | Security key surface, sensor, screen, button | Interaction with hardware/UI occurred | Does not prove who touched it or whether the registered authenticator was used |
| **User Presence (UP)** | Authenticator execution result; flag in WebAuthn data | Authenticator confirmed presence/interaction via its mechanism for the operation | Does not prove identity of who touched or that PIN/biometrics occurred |
| **User Verification (UV)** | Authenticator's local user-check result | Authenticator verified the user via a method like PIN/biometrics | Does not prove the subject is authorized for a transaction; does not replace signature/origin checks |
| **Control of authenticator** | Security key, device holding private key, OTP authenticator | Ability to generate evidence using a bound secret/key | Does not automatically prove a knowledge or inherence factor |
| **Successful authentication at service** | Verifier / Relying Party (RP) | Evidence satisfies the service's policy | Does not mean the device is uncompromised or the login session is permanently safe |

An **authenticator** is the medium that generates evidence for authentication. In WebAuthn, an authenticator holds or controls a **credential private key**; the service stores the **public key** bound to the account. Verifying the signature/challenge proves credential control. The UP and UV flags add information about how the authenticator was used.

### 2.1. Three Authentication Factor Categories

To evaluate MFA, keep the three evidence types in mind:

| Factor | Common Name | Examples |
| --- | --- | --- |
| **Knowledge** | Something you know | Password, PIN verified per proper process |
| **Possession/Control** | Something you have | Security key or authenticator holding a registered cryptographic key |
| **Inherence (Biometrics)** | Something you are | Fingerprint/face used to activate an authenticator |

A **local PIN** used to unlock cryptographic key usage is an *activation secret*—a knowledge factor activating the authenticator. If a website merely asks for a static PIN and checks it on the server without receiving proof from a possession authenticator, the PIN remains only a **knowledge secret**. Likewise, touching a key does not turn the touch into a second independent factor.

### 2.2. Distinguishing "Someone Nearby" from Verifiable UP

Motion sensors, GPS, Bluetooth proximity, device fingerprints, or mouse movement may suggest a person/device is present. They **are not equivalent** to a UP flag produced by an authenticator and verified by a verifier during a valid cryptographic authentication event.

Within this lesson, **UP is a property of an authenticator operation**, not merely physical observation by a monitoring system.

## 3. Touching a Security Key: A Gesture, Not Identity Verification

With many FIDO security keys, users touch a capacitive pad or press a button when the browser prompts. The typical purpose is to confirm interaction with the authenticator at the time of the operation, rather than letting requests occur completely silently.

```text
Service requests authentication
          |
          v
Browser/client asks authenticator to produce evidence
          |
          v
Authenticator prompts for interaction -> user touches
          |
          v
Authenticator generates cryptographic proof including UP info
          |
          v
Service verifies proof and policy
```

**A touch carries security meaning** when used by the authenticator as part of the protocol, not simply because a user placed a finger on an object.

### 3.1. What Can a Touch Tell Us?

- Someone interacted physically with the key, or an interaction considered valid by the authenticator occurred.
- The authenticator can use that interaction to satisfy **user presence** when generating the assertion.
- Helps reduce the risk of certain signing operations happening silently in the background without user awareness.

### 3.2. What Does a Touch **Not** Tell Us?

- It does not tell whether the finger belongs to **the rightful account owner**.
- It does not prove a PIN was entered or biometrics passed.
- It does not prove the user read, understood, and approved the **purpose or contents of a transaction**.
- It does not tell whether the website properly verified signature, challenge, RP ID, and origin.
- It does not automatically make the method MFA when no second factor exists.

**Scenario:** Someone who picks up a touch-only security key can touch it. That touch can satisfy UP, yet is no proof that the person touching is the account owner. Whether sign-in succeeds still depends on registered credentials, service policy, and other authentication steps.

### 3.3. A "Continue" Button on a Website Does Not Equal UP

Clicking a `Continue` button, tapping a screen, or confirming a standard dialog **is not authenticator UP**. To count as UP in a WebAuthn login, the verifier must receive and verify a valid assertion containing authenticator-generated data—not rely on a "clicked" boolean sent by the UI.

On platform authenticators (phones, laptops), some interactions may not look like touching a separate key: the system might use a prompt, biometric check, or integrated presence mechanism. Therefore, **UP does not always mean pressing a physical button**.

## 4. User Presence (UP): Present to Perform the Operation

In Web Authentication (WebAuthn), **UP** is the state reflecting that the authenticator confirmed user presence/interaction for an authentication operation. When the authenticator generates a response, `authenticatorData` contains attribute flags, including UP.

UP commonly helps prevent a program from silently generating multiple proofs **with zero interaction**. Yet its protection scope is limited:

- Someone else can still touch a lost key.
- A user can be tricked into touching during login to an unintended site.
- UP **does not** verify a secret known only to the owner.
- UP does not prove biometrics or identity.

**UP is a property of the protocol and authenticator; it is not an assertion that "the owner was verified."**

### 4.1. Is UP a "Something You Are" Factor?

No. Touching with a finger to confirm presence **differs from matching a fingerprint**. A standard touch sensor only detects contact/interaction. If a device uses a fingerprint sensor as a **biometric check method**, that is a separate process—which can serve as UV if it satisfies authenticator/protocol requirements.

### 4.2. Does UP Mean "User Consent" for a Transaction?

No. A touch can indicate participation at a point in time, yet does not prove the user **explicitly approved the exact amount, recipient, permission, or security change**. Confirming sensitive transactions requires designing approval binding to the transaction payload and dedicated controls—not merely displaying "Touch your key."

## 5. User Verification (UV): Authenticator Checks Who May Use the Key

**UV** occurs when the authenticator performs a local user check before producing authentication evidence. Common methods include:

1. **PIN/activation secret:** the user enters a PIN verified by the authenticator or associated trusted environment.
2. **Biometrics:** a fingerprint or facial sensor checks against templates enrolled on the device per authenticator policy.
3. **Other local verification mechanisms:** depends on device, platform, and supported specifications; do not guess UV solely from a UI label.

Upon success, the authenticator can set **UV** in the WebAuthn response. This is a **cryptographic statement from the authenticator inside a valid assertion**, not a status field fabricated by the website.

```mermaid
flowchart TD
    A["RP sends challenge to authenticator"] --> B["Registered authenticator"]
    B --> C{"UV required and supported?"}
    C -- Yes --> D["Check local PIN/biometrics"]
    D --> E{"Check passed?"}
    E -- No --> X["Do not produce assertion satisfying UV"]
    E -- Yes --> F["Generate cryptographic proof, record UV"]
    C -- No --> G["May require UP only per policy"]
    G --> H["Generate proof, possibly without UV"]
    F --> I["RP verifies full assertion and required flags"]
    H --> I
    I --> J["Accept or reject per policy"]
```

### 5.1. Where the PIN Is Used Is the Decisive Factor

| PIN Type | Where Verified | Meaning |
| --- | --- | --- |
| Static account login PIN | Server/verifier checks as account secret | Knowledge factor; does not mean the device performed UV |
| Security key activation PIN | Authenticator/associated device checks locally | Can satisfy UV to use a bound cryptographic credential |
| Phone screen-unlock PIN | Operating system / device | Insufficient to claim the web service received UV during login |
| Account recovery PIN | Provider's recovery workflow | Not inherently UV of the active authenticator |

An authenticator activation PIN should never be requested inside a **website form** for the website to compare like a second password. In a proper WebAuthn/FIDO model, the service receives cryptographic proof and verification attributes **without needing to know the local PIN**.

### 5.2. Biometrics and UV: Two Concepts Not to Equate

Biometrics can **be used to achieve UV**, yet a UI showing "fingerprint succeeded" is not independent proof for a website. The website must verify the response from the registered authenticator. Furthermore:

- A device may allow a **fallback PIN** when the sensor fails; both may be supported UV mechanisms.
- UV says the user passed a **local verification process**, not that real-world legal identity was definitively established.
- If a device is shared or multiple people are allowed to unlock it, UV does not automatically guarantee a **single unique individual** acted.
- PIN management policies, retry limits, biometric protection, and trusted execution environments affect assurance.

Under NIST SP 800-63B-4, biometrics are used within an **appropriate authentication architecture paired with a physical authenticator**, not automatically as a standalone authenticator simply because a sensor exists.

## 6. How Are UP and UV Represented in WebAuthn Data?

In WebAuthn, the authenticator generates `authenticatorData` containing flag bits, including:

- **UP:** bit `0x01`.
- **UV:** bit `0x04`.

These are **two separate attributes**; UV must never be inferred from UP. Illustrative table **considering only these two bits**, ignoring other flags:

| UP Bit | UV Bit | Interpretation of the Two Attributes |
| --- | --- | --- |
| 1 | 0 | UP present; **no UV evidence** in the response |
| 1 | 1 | UP and UV present, provided the assertion verifies as valid |
| 0 | 1 | UV present without UP; check operation rules and RP policy rather than blindly accepting |
| 0 | 0 | Neither attribute present in the response |

Other bytes in `authenticatorData` hold data such as the **RP ID hash** and structures requiring validation; you cannot decide to allow login merely by inspecting one decoded flags byte.

### 6.1. Reading Flags Alone Is Insufficient

In a WebAuthn assertion, the signature is computed over the relevant authenticator data together with the hash of `clientDataJSON`. The verifier must verify at least:

1. Whether the Credential ID and public key belong to the **allowed account or login scope**.
2. That the **signature** verifies under the registered public key.
3. That the **challenge** is fresh, matches the pending authentication request, and is not reused.
4. That the **origin** in client data is an allowed web origin; that the **RP ID hash** matches the expected RP ID.
5. That the operation type and session/challenge security conditions are valid.
6. That **UP** is present when operation rules require it.
7. That **UV** is present if **authentication policy requires UV**.
8. Other verifier requirements, such as credential status, replay protection, session lifetime, and organizational policy.

**A `UV=true` field in client-submitted JSON has no evidentiary value** unless validated under the WebAuthn mechanism. You must verify the **signed assertion and associated fields**.

### 6.2. Flag Values Do Not Mean "Legal Identity Verified"

UV reflects verification status at the **authenticator**. The verifier knows the authenticator holds the private key matching the registered credential and reported UV per its mechanism; the verifier does not necessarily know **which specific person** used the device. Binding the device to the account and enrollment/recovery policies remain vital.

### 6.3. When Can a Response with UP but Without UV Be Valid?

For a service requiring only **key control and presence interaction**, an assertion with UP and no UV can satisfy a *single-factor cryptographic authenticator* requirement. Yet when a service requires **multi-factor cryptographic authentication** or its policy mandates UV, that same assertion **is insufficient**. Validity always depends on the **operation type and previously declared assurance requirements**, not "UP=1 means PASS for every service."

## 7. The `userVerification` Option: Service Request vs. Actual Outcome

In WebAuthn, during credential creation and assertion requests, the service can specify **`userVerification`**:

| Value | Request Meaning | What the Verifier Must Do |
| --- | --- | --- |
| `required` | Service requires user verification | **Reject results lacking valid UV**, even if the client reports success |
| `preferred` | Prefer UV when possible | Check actual UV and apply policy for both UV-present and UV-absent cases |
| `discouraged` | Do not actively request UV in this ceremony if avoidable | Do not assume the device definitely skipped UV; still check actual flags |

**Common design flaw:** the frontend sends `userVerification: "required"` yet the backend never checks the assertion's UV flag. In that case, policy is merely a **client-side wish**, not an enforced control. A modified client, another authenticator, or an integration bug can create an acceptance path violating policy.

### 7.1. Distinguishing "Requested" from "Proven"

```text
Service policy: UV mandatory
         |
         v
Send request to client: userVerification = required
         |
         v
Authenticator performs or skips UV
         |
         v
Verifier validates assertion + UV flag
         |
         +-- UV failed / missing -> REJECT
         |
         +-- UV satisfied -> continue remaining checks
```

Language-agnostic **pseudocode** verification model:

```text
assertion = receive_authentication_result()

verify_challenge_origin_rp_id_signature_and_credential(assertion)

if UP_required and not assertion.has_valid_UP():
    reject

if policy_requires_UV and not assertion.has_valid_UV():
    reject

verify_remaining_conditions
accept
```

Internal ordering in a real library may differ; what is mandatory is **completing all checks before creating a login session**, never treating unsigned client values as the source of truth.

### 7.2. `preferred` Is Not an MFA Guarantee

If a service sets `preferred` and accepts results without UV while requiring no other factor, it may be accepting **single-factor authentication** in those sessions. That can be a valid design choice for a given risk level, yet you cannot claim all logins achieve MFA simply because `preferred` was configured.

## 8. How Do Touch, UP, and UV Relate to MFA?

Multi-factor authentication requires **evidence from at least two different factor categories** used through an appropriate mechanism. UP is not an extra factor category alongside the device; it is an interaction property of the authenticator.

| Flow | Evidence by Principle | Typical Conclusion |
| --- | --- | --- |
| Cryptographic security key alone, **touch required, no UV** | Key control (possession), with UP | **Single factor** if no other factor exists |
| Password + touch-only security key | Knowledge + key control | **Can be MFA**; the touch is not a third factor |
| Security key requiring local PIN and producing assertion with UV | Key control + activation secret | **Can be a multi-factor authenticator** if enforced and properly verified by verifier |
| Passkey with local biometric/PIN verification and valid UV | Cryptographic key + activation factor | **Can be MFA** per policy; AAL still depends on authenticator properties |
| Passkey with UP but no UV, no extra factor | Credential control, no UV proven | Must not be self-labeled MFA |
| Password + tapping "Confirm" on screen | Knowledge + UI action | Does **not** become MFA on its own |
| Password + registered cryptographic push app | Knowledge + authenticator control, if genuinely verified | **Can be MFA**, must assess phishing/fatigue |
| Unlock phone with fingerprint then website checks password only | Biometrics used for device session; website receives no linked assertion | Does **not automatically** prove MFA for the website |

### 8.1. Is Touching a Key "Two Factors: Having a Device and Having a Finger"?

**No.** The security device is a **possession factor**; a capacitive touch usually checks only **UP**, not fingerprint matching. If you want an added knowledge or inherence factor to use the credential, you need **UV** via an authenticator-supported mechanism.

### 8.2. Can Password + Touch-Only Key (No UV) Be MFA?

**Yes**, because there are two factor categories: **password (knowledge)** and **registered cryptographic key (possession)**. The authenticator does not strictly need to perform UV itself if an independent knowledge factor was already verified by the verifier per policy.

However, to meet a **specific assurance level**, the system must still satisfy requirements for protocol, authenticator protection, sessions, and other conditions—not merely the two words "password" and "security key."

### 8.3. Can a Passkey with UV Provide Two Factors in One Action?

**Yes, it can.** The authenticator holds or controls the credential's private key while requiring a local PIN/biometrics; the resulting assertion confirms UV. The user may see only one biometric prompt, yet authentication uses **key control + activation factor**.

Do not assume every passkey always has UV: `userVerification` policies, devices, and configurations can vary. **Passkey syncing** also impacts key-protection properties and assurance assessment.

## 9. Relationship to Authentication Assurance Level (AAL)

NIST SP 800-63B-4 defines **Authentication Assurance Levels** to evaluate confidence in the authentication process. Within this lesson's scope:

| Level | General Meaning | Role of UP and UV |
| --- | --- | --- |
| **AAL1** | Can use single-factor authentication with corresponding safeguards | A UP-only key can fit an appropriate single-factor option |
| **AAL2** | Requires evidence of two distinct factor categories via accepted methods | Can combine password with possession authenticator; or use a multi-factor cryptographic authenticator with proper UV |
| **AAL3** | Higher assurance with strict cryptography, phishing resistance, and key-protection rules | UP/UV alone **is not enough**; also requires non-exportable keys and other requirements |

**The `UV=true` flag is not an AAL2/AAL3 certificate.** It is one required property in certain flows; the verifier must evaluate the entire authenticator, protocol, credential binding, key protection, policies, and account lifecycle.

### 9.1. The UP Flag Does Not Turn Single-Factor into Multi-Factor

A device holding a registered cryptographic key that requires touching to sign a challenge still primarily proves **key control**. UP does not add a factor category. For AAL2, the verifier must obtain another valid factor, or the authenticator must satisfy multi-factor cryptographic authentication requirements.

### 9.2. Local Biometrics Does Not Equal AAL3

Fingerprint or facial recognition can satisfy UV, yet **is insufficient to conclude AAL3**. For example, a credential whose private key can be synced or exported to other devices does not automatically meet AAL3's non-exportable key requirement. Choosing an AAL requires checking the standard version and actual implementation.

### 9.3. Phishing Resistance Differs from User Verification

UV reduces the chance that someone who obtains the device can use the credential without passing the local check. By contrast, WebAuthn's **phishing resistance** comes from binding evidence to the **RP ID/origin and challenge** when the verifier implements checks properly. These are **two distinct properties**.

An authenticator with UV where the verifier fails to check origin/RP ID properly cannot be considered secure just for having UV. A security key without UV used alongside a password in properly verified WebAuthn can still provide the phishing-resistant component for possession evidence.

## 10. Detailed Evaluation Scenarios

### Scenario A — Touching a Key at the Login Screen

**Observation:** browser displays "Touch your security key." User touches, key signs challenge; server verifies signature. No separate password/PIN/biometrics.

**Assessment:** this is authentication via a possession key with UP, **not automatically MFA**. Requiring a touch is neither biometric nor knowledge evidence.

**Follow-up questions:** did the site require another factor earlier, does policy require UV, and did the verifier verify RP ID/origin/challenge properly?

### Scenario B — Password, Then Touch Key

**Observation:** user enters password, then touches a PIN-less security key.

**Assessment:** knowledge + possession can form MFA. UP remains merely a property of the key. If someone picks up the key without knowing the password, the flow retains an extra protection layer—assuming other paths, especially recovery, do not allow bypassing it.

### Scenario C — Local PIN Before Using Key

**Observation:** system shows a device security prompt asking for a PIN, optionally followed by a touch; assertion has valid UV.

**Assessment:** the authenticator can produce multi-factor cryptographic authentication evidence (possession + knowledge). Even with one authenticator, two factors can be satisfied. **The verifier must still verify UV** if policy requires it.

### Scenario D — Scanning Fingerprint on Phone During Passkey Login

**Observation:** browser requests passkey, phone performs fingerprint matching, then generates assertion.

**Assessment:** this can authenticate via credential control and activation biometrics, provided cryptographic proof is valid and UV was verified. Do not assume the server collected or stored the fingerprint; WebAuthn does not require the RP to receive fingerprint templates.

### Scenario E — Tapping "Approve" in a Notification App

**Observation:** a push notification asks "Are you trying to sign in?" and the user taps Approve.

**Assessment:** tapping **is not automatically WebAuthn UP/UV**. If the app registered a device/key and produces a valid authentication response, it can help prove **control of an authenticator**. Simply seeing an "Approve" button does not tell you whether it is MFA, has user verification, or is phishing-resistant.

**Risk:** an attacker holding the password can flood requests hoping the user taps approve by mistake (MFA fatigue / push bombing). Consider number matching, clear context, request throttling, and stronger phishing-resistant methods for critical accounts.

### Scenario F — Scanning Fingerprint to Unlock Phone, Then Typing Web Password

**Observation:** the phone was unlocked via biometrics, yet the website neither requests nor receives an authenticator assertion.

**Assessment:** you cannot treat the website as using UV/multi-factor just because the phone had been unlocked. You must evaluate **that specific service's authentication event**.

## 11. Threats and Limits of Each Property

| Threat | How Does Touch/UP Help? | How Does UV Help? | Additional Controls |
| --- | --- | --- | --- |
| App silently asks authenticator to sign | Can force presence interaction | Can require user verification | Protect endpoint, display clear prompt, verify origin |
| Someone else picks up a PIN-less key | Touching the key may **not stop** a finder from using it | Local UV raises the barrier | Revoke credential, enroll backup key, detect anomalies |
| Phishing or fake site | UP is insufficient | UV does not inherently stop phishing | WebAuthn RP ID/origin/challenge, assertion verification |
| Hijacking an established login session | Does not protect an already-stolen session | Login-time UV does not guarantee the session stays safe | Secure cookies, timeouts, reauthentication/step-up |
| User tricked into tapping repeatedly | Does not verify transaction intent | Adds friction, yet user can still be social-engineered | Display context, rate-limit requests, transaction-bound signing |
| Compromised device | Device-reported UP/UV may be affected depending on compromise depth | Does not replace key/device protection | Hardware isolation, patching, threat monitoring |
| Weak recovery | Does not save the account | Does not save the account | Protect authenticator add/replace/recovery flows |

### 11.1. UP Is Not Transaction Confirmation

A WebAuthn signature generated for an **authentication challenge** does not automatically bind **transfer amounts** or **configuration-change targets** to the user's decision. If a system needs approval for a specific transaction, it must design a mechanism displaying and verifying approval bound to the transaction payload under an appropriate protocol.

### 11.2. UV Is Not Absolute Real-Person Identification

On a shared device, multiple people may know the unlock PIN; biometric settings may allow multiple enrolled templates. UV only proves **local verification satisfied the authenticator's policy**, not directly who is sitting at the screen by legal name. To meet identity management requirements, you must also ensure proper enrollment, account binding, device governance, and access controls.

## 12. Enrollment, Device Loss, and Recovery: Do Not Let Bypasses Break UV

A login flow enforcing strict UV can still be undermined if an attacker knowing only a password or accessing email can self-enroll a new authenticator.

Steps to control:

1. **Enrollment:** bind the credential public key to the right account after the subject passes appropriate authentication/approval.
2. **Adding an authenticator:** if re-authentication is required, ensure it is not weaker than the account's protection policy.
3. **Changing/resetting PIN or biometrics:** check how it affects credential/authenticator usability; do not assume all devices behave identically.
4. **Revocation:** lost keys must have a way to invalidate the corresponding credential and notify the user.
5. **Recovery:** use sufficiently strong backup methods, curb social engineering, and keep audit logs.
6. **Notifications:** alert when credentials are added/removed or UV policies change.
7. **Existing sessions:** after severe events like device loss, evaluate/revoke active sessions rather than merely deleting the key from a list.

**Key question:** If everyday login requires an authenticator with UV, **is adding a new key or removing MFA allowed using only a password?** If so, actual protection may be lower than what the login screen suggests.

## 13. Checklist When Designing or Auditing Authentication

A security team can inspect implementation evidence directly instead of relying on an "MFA enabled" message.

| Audit Question | Expected Evidence |
| --- | --- |
| Which authenticator type does the flow use? | Architecture docs, enrollment, and actual protocol |
| Where does "Touch" occur? | Device button, sensor, app UI, or authenticator step |
| Is there UP evidence? | UP flag in a **verified** assertion and handling policy |
| Is there UV evidence? | UV flag in a verified assertion; not just screenshots of PIN/fingerprint prompts |
| What `userVerification` mode is requested? | `required`/`preferred`/`discouraged` per operation type |
| Does the backend enforce mandatory UV? | Test rejecting cryptographically valid assertions lacking UV when policy requires it |
| Is the credential bound to the right account/RP? | Public key binding, RP ID, origin, challenge, and valid signature |
| Are there two independent factors? | Classification table across knowledge/possession/inherence, not just step count |
| Is there a target AAL? | Cross-check against standard and evidence of all relevant conditions |
| Is there push fatigue / replay risk? | Rate limits, freshness/challenge, and request controls |
| Are enrollment/recovery protected? | Device replacement, revocation, anomaly detection workflows |
| Is accessibility supported? | Appropriate alternatives for users unable to perform a specific interaction |

### Short Sample Audit Finding

```text
Method: Registered WebAuthn credential
User action: Touch security key
Cryptographic proof: Verified signature/challenge/RP ID/origin
UP: Yes
UV: No
Other factor in same flow: No
Conclusion: Proves possession of authenticator with UP,
            INSUFFICIENT to claim MFA for this flow.
Upgrade condition: Require authenticator to perform UV
                   or add another appropriate factor;
                   verifier must check/enforce policy.
```

This is a **hypothetical template**, not a finding for any specific vendor.

## 14. Behavior-Based Test Matrix, Not UI-Based

Testing must be conducted only on **authorized lab accounts and environments**. Never harvest others' PINs, fingerprints, or private keys.

| Test Case | Test Condition | Expected Result |
| --- | --- | --- |
| K1 — Normal UP | Registered authenticator requests presence interaction | Valid assertion has UP per policy |
| K2 — Website click only | Click "Confirm" button without a valid assertion | Rejected as WebAuthn evidence |
| K3 — UV required | Policy requires UV; authenticator does not perform UV | Verifier **rejects**, no session created |
| K4 — UV succeeds | Local PIN/biometrics pass, valid assertion with UV | Can accept if **all other checks** pass |
| K5 — Repeated wrong PIN | Wrong attempts within authorized test limits | Authenticator enforces appropriate throttling/protection |
| K6 — Invalid signature | Response lacks valid signature for public key | Verifier rejects, even if UP/UV flags are spoofed as 1 |
| K7 — Stale challenge | Reuse response from an earlier session | Verifier rejects replay |
| K8 — Wrong RP/origin | Evidence generated for a different RP | Verifier rejects |
| K9 — Preferred without UV | Requests `preferred` UV; device provides no UV | Handle per published policy; do not report session as MFA |
| K10 — Weak recovery | Attempt key-addition/recovery flow via side channel | Cannot bypass account protection requirements |
| K11 — Revoked key | Use credential removed from account | Verifier rejects |
| K12 — Two users share device | Another person can unlock with valid PIN | Identify sharing/delegation risk; do not treat UV as unique individual identity |

**A particularly severe flaw:** the backend accepts an assertion with a valid signature yet `UV=0` when policy states **UV is required**. Classify this as a policy-enforcement failure; the fact that the client originally sent `required` does not make backend behavior correct.

### Retaining Test Evidence

Record authenticator type, UV request configuration, **verified** flag outcomes, pass/fail status, system version, timestamp, and test case ID. Never record PINs, biometric data, private keys, or full sensitive assertions in public reports.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Touching a key with a finger = fingerprint scan." | Standard touch sensors are UP, not biometric matching. |
| "UP means the account owner was verified." | UP does not identify who touched the key. |
| "With UV, the website does not need to verify the signature." | UV only holds value inside a fully verified assertion. |
| "A touch security key is always MFA." | If it proves only key possession, it may be single-factor. |
| "Password + touch-only key cannot be MFA." | The two factors are knowledge and key control; key-level UV is not strictly required in that pairing. |
| "Typing a PIN into a website form equals a FIDO local PIN." | Server-verified PINs and authenticator activation secrets play different roles. |
| "A passkey always has UV and achieves AAL3." | Check actual UV flags, policy, key type, and assurance requirements. |
| "`preferred` means UV is mandatory." | `preferred` does not guarantee every response has UV; the verifier must inspect results. |
| "Phone fingerprint means every website uses biometrics." | Only authentication flows with evidence bound to the website count. |
| "UP means the user approved a transaction." | UP does not automatically bind transaction contents or authorized permissions. |
| "MFA is definitely phishing-resistant." | Authenticator type and protocol determine phishing resistance; UV alone does not create it. |
| "More interactions equal higher assurance." | Independent evidence, protocol quality, and recovery matter more than interaction count. |

## 16. Practical Exercises and Scenario Analysis

### Exercise 1 — Three Actions, Three Conclusions

Analyze: (A) clicking a button on a website; (B) touching the capacitive zone of a FIDO key when prompted; (C) verifying a local PIN before the key signs a challenge. For each, identify the **physical action**, **UP**, **UV**, and observable possession evidence. State any missing conditions before concluding the verifier authenticated successfully.

### Exercise 2 — Spotting an Erroneous MFA Claim

A website allows signing in solely with a touch security key, requiring no PIN or biometrics and no prior password. The product team claims "Two factors: security key and finger touch." Correct the description and propose how to add proper multi-factor authentication.

### Exercise 3 — Password + Key Touch

A system requires a valid password, then authenticates with a FIDO key requiring touch but no UV. Can this be MFA? Identify the two factors by **evidence category**, then list remaining checks needed to confirm assurance level.

### Exercise 4 — Backend Ignores UV

The frontend requests `userVerification: required`. In controlled testing, an assertion with a valid signature/challenge yet `UV=0` is still accepted by the backend. Describe the flaw, why UP cannot fix it, and what proper backend behavior must be.

### Exercise 5 — Biometrics on a Shared Machine

Two users share a device with multiple enrolled fingerprints. The service receives an assertion with valid UV. Question: does UV definitively prove the actor is the sole account owner? What extra policies does the organization need regarding shared devices, enrollment, and account controls?

### Exercise 6 — Push Approval

An app shows an "Approve login" prompt without source-verification details and is prone to repeated push floods. Distinguish tapping the button, device possession evidence, and UV; propose anti-push-fatigue controls and when to migrate to phishing-resistant authentication.

### Exercise 7 — Building an AAL Decision Table

Compare flows: (1) touch key without UV; (2) password + touch key; (3) key with local PIN and UV; (4) syncable passkey with UV. Identify the **number of provable factors** and why UP/UV alone cannot establish AAL3.

### Exercise 8 — Writing a Test Plan

Create a test case table for a service requiring WebAuthn authentication with mandatory UV, covering: missing UV, invalid signature, reused challenge, mismatched origin, lost device, and enrolling a replacement authenticator. Describe evidence to retain without exposing secrets.

### Self-Assessment Questions

1. How do device touch, UP, and UV differ?
2. Why isn't a capacitive touch automatically biometric?
3. Does UP prove the registered account owner touched the key?
4. If `UP=1` yet `UV=0`, what can the verifier conclude?
5. Why must signature, challenge, origin, and RP ID be verified before trusting flags?
6. How do `required`, `preferred`, and `discouraged` in `userVerification` differ?
7. Why can password + touch key be MFA, whereas touch key alone is not automatically MFA?
8. Where does an authenticator activation PIN differ from a server-checked login PIN?
9. Why doesn't UV automatically prove AAL3 or phishing resistance?
10. How can a weak recovery path degrade the assurance of a UV-enforced login flow?

## 17. Suggested Answers and Self-Grading Criteria

**Exercise 1:** A proves only a UI action, not verifiable UP/UV. B can satisfy UP inside a valid WebAuthn assertion, yet does not prove UV. C can provide UV if the PIN is verified locally properly; assertion and policy checks remain mandatory.

**Exercise 2:** A cryptographic key + ordinary touch demonstrates **one possession factor** with a UP check. Do not count the touch as biometrics. You can add an independent password or use an authenticator enforcing appropriate UV verified thoroughly by the verifier.

**Exercise 3:** Can be MFA via **knowledge + possession**. UP is not a third factor. Must still verify verifier, credential binding, replay, session, and authenticator-type requirements for the target assurance level.

**Exercise 4:** This is a **UV-requirement bypass flaw**. The verifier must reject assertions missing UV in a mandatory-UV flow, never inferring UV from UP or client promises.

**Exercise 5:** UV proves the authenticator's local check, **not unique individual identification** when multiple people can pass the check. Device governance, enrollment, sharing rules, and auditing are required.

**Exercise 7:** (1) typically one possession factor; (2) can be two factors knowledge + possession; (3) can be multi-factor cryptographic authentication via possession + activation secret; (4) can be multi-factor, though key-sync capability affects assurance properties. **AAL3 needs requirements beyond UV**, especially key protection and phishing resistance.

An adequate answer must distinguish **cryptographic evidence**, **attribute flags**, **factor categories**, **verifier policy**, and **full-lifecycle trustworthiness**—never merely saying "has touch so it's secure" or "has PIN so it's MFA."

## 18. Conclusion

**Device touch is an action; User Presence is an authenticator property confirming interaction; User Verification is the result of checking the user via a local mechanism.** The three concepts are related yet not equivalent. A touch can satisfy UP without UV, and UP **is not an extra biometric or knowledge factor**.

When evaluating MFA, inspect which **authenticator control**, **knowledge/inherence factor**, and **cryptographic evidence** the service verifies. With WebAuthn/FIDO, trust UP/UV only after verifying signature, challenge, credential binding, origin/RP ID, and verifier requirements. If UV is mandatory, the backend **must reject** responses lacking UV, even when the frontend requested it.

Strong authentication lies not in how many times a user taps a screen or device, but in **independent evidence categories, protocol integrity, policy enforcement, and account lifecycle protection**.

### References

- [W3C Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/) — definitions of UP/UV, `authenticatorData`, flags, and assertion verification.
- [W3C Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/) — newer WebAuthn updates and content; verify standard status and target version when applying.
- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — foundations of identity and authentication factors.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator requirements, activation factors, and authentication assurance.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/) — activation secrets, cryptographic authenticators, and protection requirements.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/) — AAL1, AAL2, and AAL3.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — factor independence, phishing, enrollment, and recovery.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/) — passkey concepts and modern authentication methods.
