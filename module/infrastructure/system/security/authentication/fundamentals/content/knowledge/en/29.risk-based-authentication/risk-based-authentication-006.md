# Device Anomaly

> **Chapter:** Risk-based authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Identify devices exhibiting unusual behavior or attributes in authentication flows, evaluate the trustworthiness of device signals, and choose proportional responses without confusing a device with a user's identity.

## 1. What is a device anomaly?

A **device anomaly** is an indicator that the device or client environment of an authentication request differs significantly from known context, expected policy, or comparable devices. Systems may detect a new device, abrupt changes in browser, operating system, security posture, device keys, or how an account typically accesses resources.

For example, an employee normally signs in using a company-managed laptop with an updated browser and a hardware security key. A new request arrives from an unfamiliar browser, an unmanaged environment, and shows signs of automation. This is context requiring further evaluation. It is not enough to conclude the account is compromised, since the employee may have just switched machines or be using an approved personal device.

Device anomaly is a signal group in risk-based authentication. It helps the system decide whether to step-up, restrict actions, verify device posture, or revoke sessions. A familiar device does not prove the person holding the device is the account owner; a new device does not prove the user is an attacker.

### Learning Outcomes

After this lesson, learners can:

- Distinguish device recognition, user authentication, and device risk assessment.
- Classify signals across device, browser, operating system, posture, and cryptographic keys.
- Evaluate the confidence, freshness, provenance, and spoofability of device signals.
- Design device recognition and device binding with clear boundaries.
- Understand the role and limitations of fingerprints, device cookies, attestation, and MDM.
- Choose appropriate responses when a device is new or shows signs of compromise.
- Protect privacy, handle false positives, and test against evasion.

## 2. A device is not an identity

A device is part of access context, not standalone proof of human identity.

| Concept | Question | Example |
|---|---|---|
| **Device recognition** | Does the system recognize this device or environment? | Browser holds a registered device cookie |
| **Device authentication/binding** | Did the client prove control of a linked key or device? | Device signs a challenge using a registered private key |
| **User authentication** | Does the actor control the account's credentials? | Passkey, password, and MFA |
| **Device posture** | Does the device satisfy security policy? | MDM reports the device is managed and disk-encrypted |
| **Risk assessment** | Does the device context elevate the request's risk? | New device combined with a recent recovery change |

A browser may be recognized via a cookie, yet cookies can be copied. A laptop may belong to the company's managed inventory, yet the current operator might not be the assigned employee. A passkey may reside on a device authenticator, yet WebAuthn evidence primarily verifies key control and RP/origin binding per protocol—it does not by itself prove the user's legal identity.

Therefore, a secure design separates:

- Who is the authenticated subject?
- Which device or client is sending the request?
- Is there evidence that the client controls a key or satisfies posture?
- Does the requested action require a managed device?
- Which signals are purely probabilistic?

## 3. Categories of device anomaly signals

### Previously unseen device or browser

- No existing device identifier or device cookie.
- New browser, application, or operating system for the account.
- Device appearing for the first time after an account recovery or password change event.
- Multiple distinct accounts sharing one device identifier within an unusual timeframe.

A new device is a common signal with low specificity. Users switching phones, reinstalling operating systems, clearing cookies, using new browser profiles, or switching apps all trigger this signal.

### Changes in client characteristics

- Unusual changes in browser or OS version.
- Sudden changes in user-agent, language, timezone, or display characteristics.
- Inconsistent browser attributes.
- Client claims one platform while behavior or protocol traits mismatch.
- Missing APIs or features normally present in the known environment.

Client attributes are easy to spoof and change across updates. Do not use user-agent or browser fingerprints as strong proof of device identity.

### Posture and integrity signals

- Device is no longer enrolled in enterprise management.
- MDM/endpoint management reports policy non-compliance.
- Operating system is overly outdated or missing mandatory patches.
- Device is rooted/jailbroken if the platform provides a reliable signal.
- Secure boot, disk encryption, or screen lock fails policy requirements.
- Attestation result is invalid, expired, or from an untrusted source.

Posture signals depend on the platform and measurement mechanism. A regular web application cannot reliably verify disk encryption or secure boot solely via JavaScript.

### Signals related to device-bound keys and credentials

- Registered device key is no longer usable.
- Proof-of-possession fails verification.
- A new key appears immediately before a sensitive action.
- A credential shows signs of being synced or restored on another device.
- Multiple sessions use the same key in a manner inconsistent with design.
- Passkey backup state or authenticator properties change.

With passkeys/WebAuthn, attributes like backup eligibility and backup state help indicate whether a credential is sync-capable or backed up. They are not absolute risk scores. Sign counters may not increment monotonically for synced authenticators or certain platforms; do not conclude cloning solely from a non-incrementing counter without checking authenticator type and deployment profile.

### Device behavioral signals

- Requests originating from the device at automated speeds or patterns.
- One device generating many login or recovery attempts.
- Device signing in and immediately executing unusually high-value actions.
- A session jumping abruptly across clients or environments.
- Indicators of malware, remote control, or malicious browser extensions from trustworthy detection sources.

Automated behavior is not always malicious. Background syncing, accessibility tooling, kiosks, and enterprise apps can generate repetitive requests. Understand functionality and context before blocking.

## 4. Signal sources and trust levels

Device signals can come from browsers, native apps, endpoint management systems, platform attestation, device keys, or backend infrastructure. Different sources provide different levels of assurance.

| Source | Example data | Key limitations |
|---|---|---|
| Self-reported browser/client | User-agent, screen size, locale | Easy to change or spoof |
| Cookie/device marker | Server-issued random ID | Can be deleted, copied, or replayed |
| Device fingerprint | Set of browser/hardware attributes | Unstable; can enable tracking and cause false positives |
| App attestation | Platform-specific app/platform proof | Depends on trust root, version, and vendor policy |
| MDM/endpoint management | Corporate device compliance status | Covers only managed devices; data may lag |
| Device-bound key | Challenge signature using registered key | Key may be compromised along with the device; requires lifecycle management |
| WebAuthn authenticator | Assertion signing challenge, RP ID, and origin | Proves credential control, not legal identity or full device posture |

### Evaluating each signal

Before using a signal, ask:

1. Who generated the signal and is that source trusted?
2. Is the data protected from tampering in transit?
3. When was the signal observed and is it still fresh?
4. Can an attacker spoof, copy, or replay it?
5. Does the signal cover all device types and user groups?
6. How does it relate to the requested action?
7. Can it be independently verified or is it purely client-self-reported?

Do not assign equal weight to a user-agent string and a challenge signature verified against a registered public key. Nor should attestation be assumed high value if the trust chain is unverified or the certificate is revoked.

## 5. Device fingerprints and limitations

A **device fingerprint** combines multiple browser or device attributes to produce a probabilistic recognition marker. Attributes may include browser version, OS, language, timezone, screen size, fonts, supported APIs, and rendering quirks.

Fingerprints can help recognize a previously seen environment, but are not cryptographic identifiers.

### Why do fingerprints change?

- Browsers update and alter exposed attributes.
- Users install extensions or modify privacy settings.
- Devices connect to new monitors, keyboards, or networks.
- Anti-fingerprinting browsers reduce granularity or return standardized values.
- OS reinstallation, profile resets, or private browsing mode.
- Many devices share identical configurations.

### Why can fingerprints be spoofed?

Attackers can alter user-agents, use automation frameworks, emulate environments, or copy a subset of attributes. Some attributes are collected via website scripts, meaning tampering possibilities must be considered.

### Proper usage

- Use fingerprints as secondary signals to detect changes.
- Combine with account history, credential events, and higher-trust sources.
- Never treat matching fingerprints as proof of the same physical device.
- Never lock an account solely because a fingerprint changed.
- Limit collected data, retention periods, and usage purposes.

Fingerprints can enable cross-session or cross-service user tracking. Do not build persistent cross-site identifiers without a valid purpose, basis, and controls.

## 6. Device recognition cookies

A system may issue a random device marker after a user authenticates successfully and chooses to remember the device. The marker is typically stored in a cookie or app storage.

### Conceptual flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser / Client
    participant A as Authentication service
    participant D as Device registry
    U->>A: Sign in and complete MFA
    A->>D: Create device record and random marker
    D-->>A: Device ID + verifier
    A-->>C: Set device cookie
    C->>A: Subsequent request + device cookie
    A->>D: Look up marker and device status
    D-->>A: Known device / status / expiry
    A->>A: Combine with other signals to assess risk
~~~

### Markers are not primary credentials

Device recognition cookies can be copied or stolen. They must never automatically bypass passwords, passkeys, or MFA. If a cookie is exposed, an attacker can make requests appear to come from a familiar device.

Design requirements:

- Generate markers randomly using a CSPRNG; never encode account IDs or predictable data.
- Store server-side verifiers/digests if lookup and revocation are needed.
- Use `Secure`, `HttpOnly`, `SameSite` cookies with appropriate domain/path scope.
- Set expiration, cap device counts, and let users view/revoke devices.
- Never use a marker as the sole factor for account recovery.
- Rotate markers when copying is suspected and record audit logs.

### A remembered device is not unconditionally trusted

"Remember this device" can reduce step-up frequency in low-risk contexts. However, when the device exhibits anomalies, changes recovery methods, or performs privileged actions, the system can still require re-authentication.

## 7. Device binding and cryptographic evidence

**Device binding** links a device or application to a registered cryptographic key. On access, the client proves key control by signing a challenge or generating a protocol proof.

Unlike fingerprints, cryptographic proof can be verified using a server-stored public key. Still, it proves key control—not absolute assurance that the device is malware-free or operated by the account owner.

### Challenge-response flow

1. The server generates a short-lived random nonce bound to the session/request.
2. The client uses its registered private key to sign the challenge along with bound context.
3. The client sends the proof and key ID.
4. The server looks up the registered public key and verifies the signature, nonce, expiration, and context.
5. The server marks the nonce used to prevent replay.
6. The result is used strictly within defined device-binding and policy boundaries.

~~~mermaid
sequenceDiagram
    participant C as Client device
    participant S as Server
    C->>S: Request challenge
    S->>S: Generate nonce + request context + expiry
    S-->>C: Challenge
    C->>C: Sign challenge with private key
    C->>S: key_id + signature + challenge_id
    S->>S: Lookup public key, verify signature and expiry
    S->>S: Check nonce unused and mark consumed
    S-->>C: Valid proof or reject
~~~

### Challenge binding

Challenges should bind to:

- The authenticating account or subject.
- The specific session or request.
- The action to be protected if performing transaction signing.
- A short lifetime and single-use nonce.
- Configured protocol type and algorithm version.

If the signature covers only a generic string without a nonce, attackers can replay old proofs. Without account/session binding, one device's proof could be misused out of context.

### Protecting private keys

Private keys should be generated and kept in appropriate protected storage such as secure hardware or platform keystores where possible. Never output private keys to logs or transmit them to servers. Establish workflows for enrollment, device replacement, backup, revocation, and lost-device handling.

If malware can prompt the device to sign challenges while the user is signed in, device binding alone may not stop every attacker action. User verification, transaction confirmation, or independent step-up may be required.

## 8. Attestation and device posture

**Attestation** is a mechanism allowing a party to prove attributes or state of an app/device using evidence generated under the platform's trust model. Attestation can help servers evaluate whether an app is an authentic release, whether a device satisfies certain conditions, or whether a key was generated in a protected environment.

Attestation is not a uniform concept. Each platform has different formats, trust roots, assurance levels, privacy policies, and limitations.

### Evaluation steps

1. Identify the platform and required attestation type.
2. Verify signatures/certificates against configured trust roots.
3. Check expiration, revocation status, and protocol version.
4. Verify challenge/nonce to prevent replay.
5. Verify app identity, package/bundle, and attested properties.
6. Map results into device policy; do not infer properties not guaranteed by the attestation.
7. Store minimal results and timestamps without retaining excess data.

### MDM and endpoint management

In enterprise environments, MDM or endpoint management can supply device state:

- Device still belongs to the organization and is managed.
- Disk encryption is enabled.
- Screen lock and patch policies meet requirements.
- Device is not marked lost or retired.
- Endpoint security agent is active per latest report.

MDM data can lag or be unavailable when a device is offline. A compliant status from days ago does not prove the device is currently compliant. Check freshness and define policies for when management systems do not respond.

### Do not turn attestation into an absolute gate

Attestation may be unavailable on some legitimate devices, restricted by platforms, or change across OS versions. Avoid locking out all users simply because a device lacks support for a mechanism when a safe alternative exists.

## 9. WebAuthn and authenticator-related signals

Passkeys/WebAuthn can provide several authenticator-related details:

- Registered credential ID and public key.
- RP ID and origin verified per WebAuthn.
- User presence and user verification flags.
- Backup eligibility (BE) and backup state (BS).
- Sign counter if provided by the authenticator.
- Attestation information during registration if requested and accepted.

These details must be interpreted accurately.

### User verification is not device posture

UV indicates the authenticator verified the user via its own mechanism, such as a PIN or local biometrics. UV does not indicate that the OS is patched, disk encryption is on, or the device is free of malware.

### Backup eligibility and backup state

Credentials may be designed to back up/sync across a provider's ecosystem. BE/BS help the RP understand a credential's backup characteristics under WebAuthn. Do not assume synced credentials are inherently weak or non-synced credentials are always safer; consider the threat model, recoverability, and assurance requirements.

### Sign counter

Some authenticators provide a signature counter to help detect certain cloning scenarios. However, synced passkeys and many modern authenticators may not maintain a monotonically incrementing counter. A zero or non-incrementing counter does not automatically prove a credential is cloned. Follow WebAuthn guidance, consider authenticator type and deployment profile.

### Attestation in WebAuthn

Attestation can provide authenticator details during registration, though some passkey ecosystems intentionally minimize or omit device-identifying details to protect privacy. RPs should request and use attestation only when there is a clear purpose, appropriate support, and disclosed policy.

## 10. Contextual anomaly assessment

Device anomalies should not be scored solely on whether a device is new. Combine signals with account, credential, action, and source quality.

### Example contexts

| Context | Appropriate interpretation |
|---|---|
| New device, valid passkey, no other risk events | Likely legitimate device switch; proceed per policy and record |
| Familiar device cookie, but recovery method recently changed | Cookie is insufficient to lower risk; step-up or review |
| MDM-managed device, fresh compliant posture | Positive signal within the bounds of what MDM data proves |
| Browser fingerprint changes after update | Weak signal; do not auto-block |
| Invalid device-bound proof or reused nonce | Binding proof failed; reject proof and evaluate request |
| Device marked lost in MDM | Strong basis to block or revoke device per policy |
| Attestation unavailable | Unknown; use approved fallback |
| New device concurrent with credential stuffing | Combine signals to raise control level |

### Beware of correlated signals

A new browser can simultaneously produce a different fingerprint, a new cookie, and a different user-agent. These may be three manifestations of one environment change, not three independent pieces of evidence.

Similarly, a new IP and new location may both stem from one mobile network. Scoring every symptom independently without accounting for correlation artificially inflates risk scores.

## 11. Adaptive responses

Responses must be proportional to signal confidence and action consequences.

| Signal level/type | Possible response |
|---|---|
| New device, low risk | Allow after normal authentication; record new device |
| New device and sensitive action | Step-up with passkey/MFA or re-authentication |
| Unusual fingerprint from weak source | Observe; do not automatically lock account |
| Posture fails mandatory policy | Restrict enterprise resources or require compliant device |
| Invalid device-bound proof | Reject proof; do not treat device as verified |
| Attestation error or expired | Bounded retry or policy fallback |
| Device reported lost/revoked in MDM | Block device and revoke related sessions |
| Evidence of device compromise | Revoke sessions/tokens, step-up, or incident response |

### Match step-up to the risk type

If the risk is a copied device cookie, requiring only a password may fail if the password is also exposed. If the risk is a non-compliant device, requesting an OTP does not fix posture. Choose controls addressing the root cause:

- Credential theft: passkeys or phishing-resistant authentication, session revocation.
- Device posture: MDM/attestation check or requiring a compliant device.
- Session replay: cookie/token revocation, nonces, and sender-constraining.
- High-value actions: re-authentication and separate permission checks.

### Never let risk signals bypass minimum requirements

A familiar device or passing posture must never bypass mandatory MFA, user verification, or permission checks. Risk-based authentication only adjusts additional steps; it never lowers policy-mandated minimum assurance.

## 12. Device lifecycle

A device registry requires a clear lifecycle, much like a credential registry.

### Enrollment

- Enroll devices only after the account is sufficiently authenticated.
- Display device name/description for user inspection.
- Store signal type, source, and enrollment timestamp.
- If using cryptographic keys, store the public key and necessary metadata; keep the private key on the client.
- Never grant permanent trusted status.

### Updates

- Refresh posture periodically and upon events.
- Record browser/OS changes without assuming a different device.
- Re-verify attestation when needed.
- Update status after device repair, OS reinstall, or ownership transfer.

### Revocation

Revoke when:

- The user reports the device lost or sold.
- The device is removed from MDM or the organization.
- Device keys are suspected compromised.
- Session theft or anomalous activity is detected.
- The device no longer meets mandatory policy.

Revoking a device marker does not necessarily revoke copied session cookies unless a mapping exists. Identify and revoke related sessions/tokens per policy.

### Shared devices

Kiosks, counter terminals, lab machines, and shared family computers should not be marked "trusted" for an individual in a way that exposes the next user's session. Requirements:

- Separate user sessions from device identity.
- Explicit logout, clearing local data and browser profiles as needed.
- Do not persist remember-device cookies on shared devices when inappropriate.
- Short timeouts and restricted actions.
- Require individual user authentication per session.

## 13. Privacy and accessibility risks

Fingerprints and device tracking can build long-term profiles of a person's devices and activities. Collection must be strictly scoped to account protection.

### Data minimization

- Collect only attributes needed for specific risk assessments.
- Avoid persistent cross-site fingerprinting.
- Set retention periods and purge inactive device data.
- Restrict who can view device history and posture.
- Do not put raw fingerprints, attestation tokens, or private data into general logs.
- Clearly notify users which devices are remembered and how to revoke them.

### Avoiding discrimination

Users may legitimately:

- Use older devices or devices without attestation support.
- Clear cookies frequently for privacy.
- Use anti-fingerprinting browsers.
- Use assistive technology or specialized configurations.
- Sign in from shared machines or temporary organization-issued hardware.

Do not turn such traits into automatic denial grounds when safe alternative verification exists. Measure step-up and denial rates across device types/user groups within legal limits and investigate disparities.

## 14. Practice scenario: new device accessing an admin system

**Context:** An administrator usually signs in with an MDM-managed company laptop. Today they use a personal laptop to view the dashboard. Browser fingerprint is new, there is no device cookie, yet the enrolled passkey authenticates successfully with user verification.

### Assessment

1. New fingerprint and cookie only indicate the client is unrecognized.
2. Valid passkey verifies credential control and RP/origin binding per WebAuthn.
3. The passkey does not prove the personal laptop satisfies company posture.
4. Because the account has admin privileges, policy may require a managed, compliant device.
5. MDM has no record of the personal laptop; this is an `unknown` state, not proof of a malicious device.

### Response

- Allow viewing public information or low-sensitivity resources if policy permits.
- Block or restrict administrative actions requiring a managed device.
- Ask the user to switch to a compliant laptop or follow an approved exception workflow.
- Record the new device with bounded lifetime and minimal privileges if the user chooses to remember it.
- Do not grant trusted status to the personal laptop simply because passkey verification succeeded.

### Lost device scenario

If MDM flags the company laptop as lost, the system should:

1. Revoke related device bindings and markers.
2. Revoke sessions/tokens linked to the device where identifiable.
3. Require re-authentication on another device.
4. Audit recently added credentials or recovery methods.
5. Investigate requests occurring after the time the device was lost.

## 15. Testing device anomalies

Test in authorized environments using test accounts and test devices:

| Case | Expected result |
|---|---|
| Sign-in from new browser | Record new-device signal; do not auto-conclude account takeover |
| Device cookie cleared | Device may be seen as new; authentication remains mandatory |
| Copied device marker | Never treat marker as sufficient proof; detect via binding/other risk where present |
| Spoofed user-agent | Do not use user-agent as strong device proof |
| Browser update changes fingerprint | Do not auto-lock account |
| Invalid device-bound signature | Reject proof |
| Expired challenge or reused nonce | Reject replay |
| Revoked public key | Reject proofs using that key |
| Invalid attestation signature | Reject attestation result |
| Expired attestation or invalid trust chain | Mark invalid/unknown per policy |
| Stale MDM posture | Do not treat stale data as current state |
| Device flagged lost | Block or revoke per policy |
| Passkey backup state changes | Evaluate per profile; do not auto-conclude cloning |
| Non-incrementing sign counter on synced passkey | Do not conclude cloning from counter alone |
| Shared device | Never persist personal session for the next user |
| Risk engine misses device signal | Safe fallback; never skip mandatory authentication |
| Legitimate user in browser privacy mode | Alternative method available; no default lockout |
| New device requests admin action | Step-up/posture check per policy |

### Monitoring metrics

- New-device sign-in rate by application and client type.
- False positive rate caused by fingerprint or cookie changes.
- Step-up success rate and abandonment rate.
- Ratio of compliant/unknown/non-compliant devices.
- Posture data age and MDM source unavailability rate.
- Count of revoked device markers or keys.
- Session theft incidents involving devices.
- Denial disparities across device types, browsers, and assistive technologies.

Do not optimize solely for how many devices are recognized. The goal is reducing risk with reasonable data collection and friction.

## 16. Device anomaly design checklist

- [ ] Distinguish device recognition, device binding, user authentication, and device posture.
- [ ] Treat new devices as signals, not proof of attack.
- [ ] Every signal has provenance, timestamp, confidence, integrity, and TTL.
- [ ] User-agent/fingerprints are never treated as cryptographic identifiers.
- [ ] Device cookies are randomly generated with expiry, verifiers, and revocation support.
- [ ] Device cookies do not replace passwords/passkeys/MFA.
- [ ] Device binding uses random, expiring challenges bound to session/request with replay protection.
- [ ] Private keys are protected on the client; the server stores only public keys and necessary metadata.
- [ ] Attestation is verified against trust root, nonce, expiration, and revocation status.
- [ ] MDM posture tracks freshness; `unknown` is never mistaken for `compliant`.
- [ ] WebAuthn UV, BE/BS, and sign counter are interpreted accurately per authenticator characteristics.
- [ ] Never use sign counter alone to conclude a passkey was cloned.
- [ ] Risk-based responses match root causes: step-up, posture check, restrict, or revoke.
- [ ] Familiar devices never bypass minimum assurance or authorization.
- [ ] Lifecycles cover enrollment, updates, revocation, lost devices, and shared devices.
- [ ] Fingerprint/posture data is minimized, retention-limited, and access-controlled.
- [ ] Fair fallbacks exist for devices lacking attestation support or using browser privacy mode.
- [ ] Test spoofing, replay, cookie theft, stale posture, and false positives.

## Key Takeaways

Device anomaly is a signal indicating a device or client environment differs from known context. It can originate from fingerprints, cookies, posture, attestation, MDM, or key-control proofs. These sources provide differing assurance levels: fingerprints and cookies are easy to alter or copy; device-bound proofs offer stronger evidence of key control; attestation/MDM only prove attributes guaranteed by their specific trust models.

A familiar device does not prove the user is the account owner, and a new device does not prove an attack. Combine signals with credentials, account history, and actions; apply risk-based step-up or restrictions; manage the device lifecycle; and protect privacy while offering fair alternatives.
