# Biometric Credential — Biometric Authentication Information

> **Chapter:** Credential  
> **Scope:** Identity authentication security fundamentals (`SECURITY_AUTHENTICATION_FUNDAMENTALS`), from credentials and MFA to passkeys, tokens/sessions, trust boundaries, and account recovery.

## Learning Objectives

After this lesson, you can:

1. Explain a **biometric credential** in an authentication context, distinguishing **biometric sample**, **biometric template**, **authenticator**, and **cryptographic credential**.
2. Analyze enrollment, 1:1 verification, match score evaluation, and accept/reject decisions.
3. Distinguish **local device unlocking via biometrics** from **remote server matching of biometric data**; describe the role of passkeys/WebAuthn.
4. Recognize risks including sample spoofing, presentation attacks, pipeline injection, replay, template exposure, accuracy bias, and recovery abuse.
5. Select safeguards aligned with trust boundaries, privacy, user experience, and assurance requirements.

## 1. What Is a Biometric Credential?

**Biometrics** uses biological or behavioral human characteristics to assist identification or verification. Examples include fingerprints, facial features, iris patterns, and in some systems voice or device-interaction patterns.

In product discussions, the phrase **biometric credential** is sometimes loosely used for "fingerprint/face login." In security design, however, at least four concepts must be separated:

| Concept | Nature | Example |
| --- | --- | --- |
| **Biometric sample** — input sample | Data captured at a point in time from a sensor | A facial photo or freshly scanned fingerprint |
| **Biometric template** — reference template | Feature representation created for matching against new samples | Fingerprint feature representation stored on a device |
| **Biometric matcher** | Algorithm/policy evaluating similarity between a sample and a template | Checking match score against an acceptance threshold |
| **Authenticator / login credential** | Means and evidence accepted by the trusted verifier | A passkey whose private key is unlocked by fingerprint; or a protocol-protected biometric outcome |

**A fingerprint sample is not equivalent to a password.** Passwords can be changed when exposed; a person's biological traits fundamentally cannot be "changed" that way. People also leave fingerprints or facial photos throughout everyday life, so biometric data **should not be treated as a revocable secret**.

Biometrics usually answers **"does the current sample sufficiently resemble the enrolled sample?"** It does not automatically answer other questions:

- Was the original enrollee truly the owner of the claimed legal identity?
- Are the sensor, execution environment, and matcher output trustworthy?
- Is the subject **authorized** to perform the action the application requests?
- Where is biometric data transmitted or stored, and who has permission to reuse it?

That is why biometric credentials must be placed inside the **end-to-end authentication flow**, alongside cryptographic credentials, sessions/tokens, authorization, account governance, and recovery.

## 2. Biometric Modalities and Limitations

| Modality | Typical Data | Strengths | Challenges / Limitations |
| --- | --- | --- | --- |
| **Fingerprint** | Finger surface ridge features | Fast, ubiquitous on personal devices | Wet, worn, or injured fingers; sensor and anti-spoofing quality vary |
| **Face** | Facial geometry / image features | Convenient interaction; can use dedicated depth/IR sensors | Lighting, angle, appearance changes; spoof photos/videos and deepfakes |
| **Iris** | Iris texture features | High discriminative potential with suitable sensors | Specialized hardware, distance/angle constraints, user experience |
| **Voice** | Acoustic and vocal characteristics | Suits certain voice-driven workflows | Background noise, illness, replay recordings, or synthetic speech |
| **Behavioral** | Typing cadence, grip, motion, interaction patterns | Can provide continuous signals | Context-sensitive, hard to interpret, privacy and bias risks |

No single modality is universally best. Accuracy depends on **sensors, enrollment quality, matching thresholds, operating environment, user populations, and anti-spoofing defenses**.

A modality convenient for unlocking a phone may be unsuitable as sole evidence for approving a wire transfer or reopening an account at risk of takeover.

## 3. Enrollment, Verification, and Identification

### 3.1. Enrollment

A typical enrollment flow:

1. Establish that the account/context is authorized to enroll biometrics.
2. Capture one or more samples using a trusted sensor and software stack.
3. Evaluate sample quality; where needed, apply **presentation attack detection (PAD)** to catch spoofed presentations.
4. Extract a reference template or configure an authenticator bound to the enrolled sample.
5. Protect the template, restrict access, and bind it to the right account or device.
6. Log the enrollment event, applied policy, and mechanisms for unlinking/replacing the enrollment.

**Enrollment is a sensitive moment.** If an attacker hijacks an active session and enrolls their own face or fingerprint, subsequent biometric checks will function completely "as designed" while authenticating the wrong person. Adding or replacing an authenticator should require appropriate authentication assurance and notifications per policy.

### 3.2. 1:1 Verification

The user claims an identity; the system compares the new sample against **that specific identity's template**:

```text
subject = claimed_account
probe = capture_from_trusted_sensor()
reference = load_protected_template(subject)
score = biometric_matcher(probe, reference)

if sensor_and_pad_checks_pass and score meets policy_threshold:
    biometric_verification = PASS
else:
    biometric_verification = FAIL
```

This is purely **workflow pseudocode**, not a directly usable biometric matching algorithm. A `PASS` outcome must be bound to a **trusted verification session, device, and context**; a raw boolean from a browser is never sufficient evidence.

### 3.3. 1:N Identification

In 1:N identification, the system searches for the closest matching template across **many identities** without knowing upfront who is at the sensor. This differs from 1:1 verification:

- Large template galleries increase opportunities for false matches.
- Searching centralized biometric repositories amplifies data-linkage and identity-tracking risks.
- 1:N decisions require distinct test criteria and privacy safeguards; performance must never be extrapolated from 1:1 metrics.

For routine account login, where the target account is already known, **1:1 verification or cryptographic keys bound to the account** are generally far better suited than searching across the entire database.

## 4. Two Very Different Architectures Under the Label "Biometric Login"

### 4.1. Biometrics Only Unlocks a Local Device Authenticator

On a device with passkeys/WebAuthn, the user touches a fingerprint sensor or completes face verification to **activate use of a private key**. The authenticator then produces cryptographic evidence for the website's challenge. The server checks the **signature and WebAuthn constraints**, rather than receiving and matching photos or fingerprints.

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant RP as Website / server
    participant Browser as Browser
    participant Auth as Device authenticator
    User->>RP: Request login
    RP-->>Browser: Fresh challenge + RP ID + policy
    Browser->>Auth: WebAuthn request
    Auth->>User: Local verification via biometrics or PIN
    User-->>Auth: Complete on-device verification
    Auth->>Auth: Use private key to sign challenge
    Auth-->>Browser: Assertion with signature and authenticator data
    Browser->>RP: Submit WebAuthn assertion
    RP->>RP: Verify signature, challenge, origin, RP ID, UV, account
    RP-->>User: Create session if all conditions pass
```

**Points to remember:**

- The signing private key **does not need to leave the authenticator**, and the server stores the public key associated with the registered credential.
- The website receives the WebAuthn verification outcome and confirmation that **user verification (UV)** passed; it **does not inherently know whether the user used a fingerprint, face scan, or PIN**. `UV=true` alone does not prove biometrics specifically were used.
- **Phishing resistance** comes primarily from cryptographic binding to the legitimate website (**RP ID/origin**) and challenge—**not** from fingerprint or facial traits.
- If a user cancels the biometric prompt and completes local verification with a valid PIN allowed by policy, WebAuthn can still succeed. Policies must define actual assurance requirements rather than relying on marketing claims like "face login."
- Passkeys may be device-bound or synced by a platform provider. Storage, recovery, and sync-account controls directly affect the risk model.

This is a very effective use of biometrics: **biometrics at the local boundary; cryptographic signatures at the server boundary**.

### 4.2. A Server or Remote Service Directly Inspects Biometric Samples

Some access-control, remote identity-proofing, or specialized hardware systems transmit biometric data or features to a backend service for matching. Here, **the receiving biometric system** must protect sample capture, transport channel, source authenticity, templates, match scoring, and business decisions.

The trust boundary becomes significantly more complex:

- Is there assurance that data came from a **trusted sensor/software** without client-side tampering?
- Do PAD and capture-integrity checks execute somewhere difficult to manipulate?
- Can samples be replayed or reused across different requests?
- Is storing raw photos/video genuinely required, or can data be minimized?
- Is the match result bound to the exact `request_id`, account, time window, and action?
- Can users request deletion, withdraw consent, or use an alternative method under applicable regulations?

**Never copy a passkey diagram and assume a remote biometric matching server shares equivalent phishing resistance.** The two architectures transmit and trust fundamentally different forms of evidence.

## 5. Are Biometrics MFA?

Three authentication factor categories are commonly cited:

| Factor Category | Meaning | Examples |
| --- | --- | --- |
| **Knowledge** | Something the user knows | Password, PIN |
| **Possession** | Something the user has/controls | Authenticator holding a private key, hardware security key |
| **Inherence** | Inherent user traits | Fingerprint, facial features |

**MFA** requires independent factors from at least two categories, verified through a trustworthy workflow. Biometrics **by itself** is not automatically MFA.

In a passkey with a **device-protected private key** requiring **user verification**, a biometric unlock flow can provide **possession + inherence** evidence; when the user falls back to a PIN, the flow may rely on **possession + knowledge**. Actual assurance and classification depend on authenticator properties, enrollment policy, key protection, factor independence, and applicable standards.

Examples not to equate:

1. **App scans a face and sends `faceMatched=true`:** the client can be modified; the outcome is untrustworthy without independent proof.
2. **Fingerprint unlocks a local password vault:** local check to retrieve data; the server does not necessarily receive MFA evidence.
3. **Passkey signs a challenge after local verification:** the server receives a cryptographic assertion and can enforce `UV` per policy.
4. **Password + SMS OTP:** may involve two factors, yet both OTP and password are vulnerable to real-time relay phishing; risk must be evaluated accordingly.

Never label a flow "high AAL," "phishing-resistant MFA," or "biometric verified" simply because the UI displays a fingerprint icon. Assurance levels must rest on **verified evidence**, authenticator lifecycle, device protections, and recovery workflows.

## 6. Biometric Matcher Accuracy: Understanding the Metrics

Biometrics relies on **probabilistic matching**. Two captures of the same person differ due to sensors, lighting, angles, movement, or environment. Systems typically compare a **match score** against a **threshold**:

```text
score = similarity(probe, reference_template)
if score >= threshold:
    result = MATCH
else:
    result = NO_MATCH
```

Names, comparison direction, and scales vary by algorithm; some systems use **distance** where lower is better. What matters is defining clear **acceptance criteria**.

| Metric | Interpretation | Operational Meaning |
| --- | --- | --- |
| **FMR — False Match Rate** | Proportion of sample pairs from **two different subjects** judged a match by the matcher in a test set | Reflects algorithmic false-match risk |
| **FNMR — False Non-Match Rate** | Proportion of sample pairs from **the same subject** judged a non-match by the matcher | Reflects friction for legitimate users |
| **FAR — False Acceptance Rate** | Proportion of invalid attempts accepted by the **entire verification system** in a defined test scenario | Depends not only on the matcher, but also workflow, PAD, and test conditions |
| **FRR — False Rejection Rate** | Proportion of legitimate attempts rejected by the **entire system** in a defined test scenario | Impacts support volume and fallback method selection |
| **FTE — Failure to Enroll** | Proportion of cases unable to complete sample enrollment | Can exclude users despite valid rights |
| **FTA — Failure to Acquire** | Proportion of attempts failing to capture an eligible sample | Causes retries and timeouts |

FMR/FNMR measure the **matcher under laboratory/controlled conditions**; FAR/FRR can apply to the **full system** and must specify target population, retry limits, environment, and test methodology. Do not use these terms interchangeably without specifying scope.

### Threshold Trade-offs

Suppose a matcher operates at two illustrative thresholds:

| Hypothetical Config | Measured FMR | Measured FNMR | Observable Consequence |
| --- | --- | --- | --- |
| Lower acceptance threshold | 0.5% | 1% | Less user friction, but higher false-match risk |
| Higher acceptance threshold | 0.05% | 5% | Fewer false matches, but more legitimate users rejected |

**These numbers are purely hypothetical to show trade-off direction**, not benchmark targets or an evaluation of any sensor. Choosing a threshold requires weighing false-match impact, allowed retries, PAD, user groups, device conditions, and safe recovery options.

Specifically:

- **Do not mechanically equate FMR with account compromise probability.** Attackers may choose other vectors such as session hijacking, enrollment takeover, or recovery abuse.
- **Do not evaluate solely via overall user averages.** Accuracy can vary across sensors, lighting/environment, age groups, physical traits, disabilities, or demographic groups.
- **Do not treat "failed login rate" as FRR.** Login logs include password typos, bots, disabled accounts, and network errors.

### PAD and Spoofing Resistance

**Presentation attack detection (PAD)** aims to detect spoofed presentations to a sensor, such as prosthetic artifacts, photos, videos, or signals not coming from a live subject as expected. PAD **does not equal** protection against all attacks. It does not block client tampering, post-sensor injection, OS compromise, session theft, or account recovery fraud.

In PAD evaluations, metrics such as **APCER** (rate of attack presentations misclassified as bona fide) and **BPCER** (rate of bona fide presentations misclassified as attacks) appear. Metrics must be reported **per attack instrument tested and test conditions**; they do not guarantee safety against untested spoofing artifacts.

## 7. Trust Boundaries and Security Threats

With biometrics, the core question is not just "is the matcher accurate?" but **"who can produce, alter, or reuse the evidence accepted by the verifier?"**

```mermaid
flowchart LR
    H["User / biometric trait"] --> S["Sensor"]
    S --> M["Local processor and matcher"]
    M -->|"Unlocks key usage"| K["Authenticator holding private key"]
    K -->|"Signature over challenge"| RP["Authentication server"]
    RP -->|"Scoped session / token"| API["Resource API"]
    API -->|"Check permissions and account status"| DB[("Business data")]
```

This is the **preferred flow for on-device passkeys**. With remote biometric verification architectures, data travels from the sensor to a server-side matcher, requiring additional controls over transport security, capture provenance, and template stores.

| Threat | Consequence | Controls to Consider |
| --- | --- | --- |
| **Presentation attack / spoofing** | Sensor accepts a photo, voice clip, or artifact as a legitimate person | Suitable PAD, trusted sensors, attempt limits, and MFA/cryptographic signatures |
| **Injection / client tampering** | Attacker alters data or sends `match=true` directly | Never trust client results; bind evidence to trusted environment and verified challenge |
| **Replay** | Reusing old samples, messages, or assertions | Fresh single-use challenges, time limits, session/context binding, reuse prevention |
| **Template compromise** | Feature data leaks and risks long-term misuse | Minimize collection, keep local when feasible, encrypt and restrict access, template protection techniques |
| **Cross-matching / tracking** | Linking the same individual across unrelated systems | Restrict sharing, isolate usage scopes, data minimization, privacy policies |
| **Enrollment takeover** | Another party adds their face/fingerprint to the account | Step-up auth at enrollment/change, notifications, audits, recovery checks |
| **Session/token theft** | Biometric login succeeds yet subsequent session is hijacked | Secure cookies, XSS/CSRF defenses, TLS, bounded TTL, revocation, and authorization checks |
| **Coercion** | Legitimate user is forced to verify | Risk-appropriate safeguards and support flows; biometrics cannot fully prevent coercion |
| **Bias / exclusion** | Users disproportionately rejected or unable to use sensors | Evaluate across demographics and conditions, provide safe alternatives, accessibility testing |
| **Recovery bypass** | Weak support/recovery path enables takeover despite strong biometrics | Vet requester, anti-spoofing, controls on changing authenticators, notifications |

**Phishing:** A fake site can trick users into entering passwords or OTPs. With valid WebAuthn, server verification of origin and RP ID prevents creating an assertion usable on the real site from a phishing domain. **A face or fingerprint itself carries no domain binding**; never call a site that uploads facial photos "phishing-resistant" merely because it scans a face.

**Replay:** If a system accepts an old photo or template as a "login ticket" without verifying fresh context, captured data can be replayed. With WebAuthn, the verifier issues a fresh challenge; the private key signs evidence specific to that challenge and website.

**Abuse:** Attempt limits, anomaly monitoring, and conditional lockouts/delays are also needed to deter brute-force sample submission or overloading biometric pipelines. Mechanisms must avoid creating **denial of service** for legitimate users and provide safe recovery paths.

## 8. Privacy and Biometric Template Protection

A biometric template is **sensitive data** because it relates to traits of an individual that are difficult to replace. While a template cannot always reconstruct the original photo directly, **that does not make it harmless**. Depending on the algorithm and context, it can enable recognition, cross-linking, or other attacks.

Design principles:

1. **Minimize collection:** do not request raw photos, video, audio, or templates if the system only needs a cryptographic signature from a local device authenticator.
2. **Keep data local when feasible:** with passkeys, let biometric verification stay inside the device's hardware/OS boundary and send only the cryptographic assertion to the server.
3. **Limit purpose:** do not repurpose authentication enrollment data for marketing, surveillance, or broad identification without a valid legal basis and clear notice.
4. **Protect storage:** when templates must be retained, apply strict access controls, proper encryption, tenant isolation, restricted admin access, and template-protection techniques as needed.
5. **Control lifecycle:** define retention periods, deletion/decommissioning rules, user data-deletion requests, and device transfer policies.
6. **Prevent log exposure:** never write samples, templates, face images, audio, secrets, or full assertions/tokens into routine logs.
7. **Evaluate applicable regulations:** biometrics may fall under sensitive personal data or special processing regimes depending on jurisdiction and purpose. Verify legal basis and compliance requirements.

**There is no "fingerprint reset" equivalent to a password reset.** When a system loses control over templates, it can revoke associated **credentials/keys/devices and enrollments**, switch verification methods, or stop accepting affected templates—none of which alters the user's biological traits. Designing protection upfront is therefore far superior to relying on post-incident rotation.

## 9. Designing Secure Login with Passkeys and Local Verification

When the goal is **web/mobile application login**, standard mechanisms such as **WebAuthn/FIDO2** or platform APIs with equivalent security properties should generally be preferred over building custom matchers and collecting biometric data on servers.

### Registration

1. The server verifies that the account is authorized to register a new authenticator; for sensitive actions, it may require **reauthentication/step-up**.
2. The server issues a strong, random, single-use challenge alongside RP ID, authenticator configuration, and user verification policy.
3. The browser/device performs the credential creation ceremony; biometric or PIN checks run locally per the authenticator.
4. The server verifies client data, challenge, RP ID, origin, ceremony outcome, and applicable policies; stores the **credential ID and public key** bound to the user ID.
5. Log the event and notify the user of the new authenticator; support managing multiple authenticators and revoking individual ones.

### Authentication

```text
beginPasskeyLogin(identifierOrDiscoverableFlow):
    challenge = createRandomSingleUseChallenge()
    storeChallengeForBoundLoginTransaction(challenge)
    return webauthnRequest(challenge, rpId, userVerification="required")

finishPasskeyLogin(assertion, loginTransaction):
    expected = takeUnexpiredChallengeExactlyOnce(loginTransaction)
    credential = resolveRegisteredCredential(assertion.credentialId)
    account = loadAccount(credential.accountId)

    if expected is absent or account.status != ACTIVE:
        return DENY

    verified = verifyWebAuthnAssertion(
        assertion,
        credential.publicKey,
        expected.challenge,
        expected.rpId,
        expected.allowedOrigins,
        requireUserPresence=true,
        requireUserVerification=true
    )
    if not verified:
        return DENY

    applyRiskAndSessionPolicy(account, verified)
    session = createServerSideSession(account.id)
    return secureSessionCookie(session)
```

**This is pseudocode**: use a vetted WebAuthn library rather than implementing signature verification, binary parsing, or attestation handling from scratch. Bind challenges to transactions, handle concurrency, prevent replay, check account IDs, configure exact origin/RP ID values, and check revoked credentials. Handling sign counters requires understanding synced authenticator behavior; never rely on a counter alone as absolute proof that a private key has not been copied.

Additional checks at the application layer:

- **Account status:** a `DISABLED` account must not receive a new session even if the assertion is valid.
- **Authorization:** a logged-in user is not automatically allowed to perform sensitive actions; APIs must verify permissions separately.
- **Sessions/tokens:** use secure cookies or bounded-lifetime/scoped tokens; post-auth session theft remains a risk.
- **Authentication freshness:** fund transfers, changing authenticators, or changing recovery methods may require recent user verification close to action time.
- **Notifications and audit:** log verified method/evidence without storing biometric data or secrets.

### What the Server **Cannot Conclude** from WebAuthn

| Signal | Can Conclude | Cannot Conclude Alone |
| --- | --- | --- |
| Valid signature over challenge | Authenticator holding the matching private key signed the evidence | Which legal person operated it beyond the registered account record |
| `UV=true` verified | Authenticator reported performing user verification via its mechanism | User definitely scanned a fingerprint rather than entering a PIN |
| Valid Origin and RP ID | Assertion matches the website for which the credential was created | Device is malware-free or the session cannot be hijacked |
| Account is active | Account is permitted to log in per app lifecycle | Account has permission to read all data or approve all transactions |

## 10. Biometric Lifecycle: Devices, Changes, and Recovery

Biometric enrollment does not end at the first scan. The entire lifecycle must be designed:

| Event | Questions to Address |
| --- | --- |
| **User adds a device** | Who verifies permission to add an authenticator? Are notifications and logs generated? |
| **Lost phone / security key** | Which credentials or sessions are revoked? Is there a backup key or synced passkey? |
| **Sensor unavailable** | Is there a sufficiently secure and usable PIN or alternative authenticator? |
| **OS enrollment changes** | When the OS adds new biometrics, is the credential affected? Behavior varies by mechanism and platform |
| **Password change, lost email access** | Can weak recovery bypass MFA/passkeys? |
| **Account disabling** | Does the server still accept passkeys of a disabled account? Are old sessions/tokens revoked? |
| **Suspected credential compromise** | Can keys be revoked, new evidence re-enrolled, and permission changes investigated? |
| **User opts out of biometrics** | Can enrollments be deleted/disabled while keeping appropriate service access? |

If account recovery requires only an easily spoofed email or phone call, passkey protection can be bypassed. Recovery workflows must evaluate the requester based on risk, resist enumeration, limit attempts, notify on changes, and never automatically reactivate disabled accounts.

**Special case: shared devices.** If multiple people enroll their fingerprints or faces on the same device, local verification proves **someone authorized on that device** unlocked the authenticator, not necessarily the exact individual the enterprise intends to identify. Device policies, key protection, and identity binding must be evaluated before relying on it for high-liability transactions.

## 11. Design Scenario: Admin Portal with Facial Verification

An order-management platform is weighing two options:

- **Option A:** The web page activates the webcam, sends a facial photo to an API for matching against a database template, and issues a JWT if the API returns `matched`.
- **Option B:** The web page uses passkeys/WebAuthn. The device requires local user verification (via face, fingerprint, or PIN), then returns a signed assertion for server verification.

Operations wants to protect **approving large refunds**, allow employees to use another device if a phone is lost, and immediately block accounts when abuse is detected.

### Comparing Architectural Decisions

| Criterion | Option A: Remote Photo Matching | Option B: Passkey/WebAuthn |
| --- | --- | --- |
| **Data crossing the server** | Biometric photo/features and match results | Signed assertion, credential ID, and protocol metadata |
| **Sensitive data store** | Must protect templates and potentially raw input samples | Stores public keys/credential metadata; biometric data stays on device |
| **Phishing resistance** | Not inherent merely from photo matching | Enforces RP ID/origin binding inside the protocol |
| **Replay/injection resistance** | Must custom-build capture protection, PAD, challenges, and client–server channel defenses | Standardized challenges and cryptographic signatures; still must verify properly |
| **Device loss** | Depends on re-capture and user verification flows | Can use backup/synced passkeys or appropriately assured recovery |
| **Operational impact** | Managing sensitive biometric data and matcher quality | Managing credentials, origins, sessions, and authenticator lifecycles |

In **typical web login problems**, Option B usually avoids centralized biometric storage and provides stronger anti-phishing foundations. Final selection must still account for supported devices, enterprise policies, fallbacks, and required assurance levels.

### Suggested Control Flow

1. Employees register passkeys after account provisioning and authorization to enroll authenticators.
2. At login, the server verifies signature, challenge, RP ID/origin, user verification, and account status, then creates a time-bounded session.
3. When a large refund is requested, the API verifies **the employee's permission on that specific transaction** and authentication freshness; if insufficient, it demands step-up with an eligible authenticator.
4. If session hijacking is suspected, the system blocks or requires re-verification outside the suspect session context while revoking tokens/sessions.
5. If a device is lost, the employee uses a backup authenticator or an authorized recovery flow; adding a new passkey generates audit logs and notifications.
6. If an account is disabled, **all access tokens, refresh tokens, and sessions** must be blocked per the designed revocation policy, regardless of whether device biometrics still work locally.

### Architectural Flaw Example to Spot

The frontend displays "Face verification successful" and sends:

```json
{
  "accountId": "employee-42",
  "faceMatched": true,
  "approveRefund": true
}
```

If the API trusts these fields directly, an attacker can tamper with the request. **Client-sent `faceMatched` proves zero biometric evidence.** The service must verify evidence generated inside a trusted workflow and separate **authentication** from the refund **authorization** decision.

## 12. Testing and Measuring Deployment Effectiveness

A system using biometric credentials should combine **verification quality measurement** with **policy enforcement testing**:

| Test Category | Example Verification Questions |
| --- | --- |
| **Enrollment** | Can an unauthorized party add a biometric or passkey to another account? |
| **Biometric matching** | What are FMR, FNMR, FTE, and FTA under relevant conditions and populations? |
| **PAD / sensor** | Which spoofing presentations were tested? How are errors and poor-quality samples handled? |
| **Client trust boundary** | Is a client-sent `matched=true` rejected? Does the server verify evidence? |
| **Replay/phishing** | Are stale challenges, wrong origins/RP IDs, and bad signatures rejected? |
| **Session/token** | Post-auth, are expired, revoked, wrong-audience tokens, or disabled accounts blocked? |
| **Recovery** | Can someone lacking an authenticator exploit a weak fallback to take over the account? |
| **Accessibility** | Do users unable to use fingerprints or face scans have a secure alternative? |
| **Privacy** | Does biometric data leak outside intended purposes into logs, analytics, backups, or storage? |

Operational metrics can track **enrollment success rate**, **legitimate verification rejection rate**, **fallback completion rate**, **authentication latency**, **authenticator add/remove events**, **abandoned step-up prompts**, **confirmed account takeovers**, and **policy compliance on sensitive operations**.

Note: UI-labeled "biometric login rates" can be inaccurate because **on-device UV can be satisfied via PIN**. Reporting must rely on trusted events from authenticators, verifiers, or policy engines and explicitly state **what the system can actually prove**.

## 13. Pre-Deployment Checklist

- **Purpose:** Does the system need local unlock, 1:1 verification, or 1:N identification? Is keeping biometric data on servers genuinely necessary?
- **Architecture:** Do biometrics unlock a cryptographic key locally, or does a remote matcher decide login? What evidence reaches the verifier?
- **Enrollment:** Who can add/replace biometrics or passkeys, and is binding to the account secured?
- **Trust boundary:** Are origin, challenge, signature, and context verified server-side instead of reading `match=true` from the client?
- **Assurance:** Are biometrics, MFA, passkeys, user verification, phishing resistance, and freshness distinguished?
- **Risks:** Have PAD, spoofing, replay, injection, template leaks, session hijacking, and recovery abuse been addressed?
- **Accuracy:** Are FMR/FNMR/FTE/FTA measured for relevant conditions and populations? Are non-sensor alternatives available?
- **Privacy:** Are collection minimized, templates protected, retention/deletion enforced, and sensitive logs avoided?
- **Sessions & permissions:** Do APIs verify sessions/tokens, account status, resource permissions, and step-up for sensitive actions?
- **Lifecycle:** Are authenticator revocation, device replacement, account lockouts, recovery flows, and controlled reactivation implemented?
- **Measurement:** Is reliable telemetry available to assess false accepts/rejects, bypass rates, recovery failures, and user experience?

### Review Questions

1. How do a biometric sample and a biometric template differ? Why should a template not be treated like a password that can simply be changed if leaked?
2. In a WebAuthn flow, does the server receive fingerprint data or what kind of evidence?
3. Why does `UV=true` not prove the user scanned a fingerprint rather than entering a PIN?
4. How does 1:1 biometric verification differ from 1:N biometric identification?
5. Raising the matching threshold typically moves FMR and FNMR in which directions, and why must legitimate users be evaluated?
6. Does PAD prevent a client app from sending `faceMatched=true` directly? Which trust boundary must be enforced?
7. Why is a passkey more phishing-resistant than a website that only asks users to submit a facial photo?
8. An employee logged in with a passkey, but their account was just disabled. Should APIs still accept requests with an unexpired old JWT?
9. How does allowing weak security questions for account recovery affect the assurance of passkeys?

## Conclusion

**Biometric credentials** encompass far more than "touching a fingerprint to log in." Biometrics helps verify human traits yet involves error margins, spoofing risks, hard-to-replace data exposure, and strict privacy requirements. When used to **unlock an authenticator holding a private key**, as in many passkey/WebAuthn flows, systems can keep biometric data on the device and send the server **cryptographic evidence bound to a challenge and website**. Practical security still depends on enrollment, trust boundaries, anti-phishing/replay defenses, sessions/tokens, authorization, account disablement, and recovery. Good design verifies **the right evidence in the right place**, minimizes biometric collection, and always provides safe alternatives for users.
