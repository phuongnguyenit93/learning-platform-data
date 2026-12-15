# Known Devices — Device Signals in Authentication Context

> **Chapter:** Authentication context  
> **Topic:** Known devices  
> **Scope:** A lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson explains how systems recognize previously used or enrolled devices, distinguishes device signals from authentication factors, and uses device context to support risk evaluation without turning device recognition into default access.

## 1. What Is a Known Device?

A **known device** is a device or client environment for which the system has enough signals to correlate it with a prior use, enrollment, or verification. When the user logs in again from this device, the system may observe attributes matching stored records, such as a remembered-device cookie, an enrolled device key, a device certificate, or an enterprise device-management signal.

For example, Mai regularly logs in to the learning portal from her personal laptop. After a successful login and additional verification, the application can record a registered device. Next time, the browser sends the remembered cookie or proves possession of the enrolled key. The system uses that information as a contextual signal to decide whether additional MFA is needed.

**A known device does not automatically mean the person currently using the device is the rightful account owner.** A laptop can be lent out, stolen, shared, infected with malware, or have its session hijacked. A familiar device can reduce some environmental uncertainty, but it does not replace credentials, user authentication, session checks, or authorization.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the meaning and limits of the known device state.
2. Distinguish known devices, trusted devices, managed devices, and authenticators.
3. Identify ways to remember devices: cookies, cryptographic keys, certificates, and device-management signals.
4. Design workflows for device registration, verification, renaming, revocation, and expiration.
5. Use device signals in risk-based authentication without bypassing authentication policy.
6. Understand risks of fingerprinting, tracking, cookie theft, device spoofing, and shared devices.
7. Integrate known devices with MFA, passkeys, sessions, tenants, and recovery.
8. Build tests for new devices, lost devices, spoofed signals, and revoked device states.

## 2. Known Device, Trusted Device, and Managed Device

These labels should not be used interchangeably:

| Concept | Meaning | Typical Evidence | Limits |
| --- | --- | --- | --- |
| **Known device** | System recognizes a device or environment seen before | Cookie, enrolled key, similarity signals | Can be copied, spoofed, or shared. |
| **Trusted device** | Device granted trusted status under policy | Verified enrollment, bound key, approval | Trust status is time-limited and revocable. |
| **Managed device** | Device under organizational management | MDM/UEM, compliance state, device certificate | Management does not prove which specific user is acting. |
| **Authenticator** | Component holding credentials and performing authentication | Passkey, security key, authenticator app, certificate key | Must verify proper ceremony and policy. |
| **Device fingerprint** | Set of attributes used to estimate client/device | Browser, OS, screen, network, and other signals | Unstable, spoofable, and potentially privacy-invasive. |

A device can be known without being managed. A managed device can be new to an application. A device can hold a passkey without the application having enough evidence to label the entire device trusted.

**State names must reflect actual evidence.** If the system only has a cookie seen previously, call it a remembered browser or recognized browser; do not promote it as a hardware-verified device.

## 3. A Known Device Is a Contextual Signal, Not an Independent Authentication Factor

Authentication context describes the circumstances and properties of an authentication event: time, method, device, approximate location, risk level, and policy conditions. A known device is one signal that can contribute to that context.

A device signal typically answers: **"Does this client resemble an environment seen previously?"** It does not by itself answer:
- Who is holding the device?
- Does that person legitimately control the account?
- Is the device infected with malware or under remote control?
- Has the current session been stolen?
- Has the user completed mandatory MFA factors?

Do not count a known device as an independent MFA factor merely because a cookie exists. If both the cookie and session are stolen from the same browser profile, they can be compromised together. Factor independence must be evaluated based on how credentials are created, stored, and used.

| Signal | What Can It Support? | What Does It Not Prove on Its Own? |
| --- | --- | --- |
| Valid remembered-device cookie | Browser previously completed the remember flow | Current user is the account owner. |
| Similar device fingerprint | Client environment resembles a prior session | Device is unique or unspoofed. |
| Valid device certificate | Client holds the private key matching the certificate | Person using the device is a specific individual. |
| Valid passkey assertion | Authenticator signed the challenge for the RP per WebAuthn | All data on the device is clean or managed. |
| MDM compliance signal | Device meets reported management state | Every application and session on the device is safe. |

## 4. Ways to Recognize a Device

No single technique fits every application. Common approaches each carry distinct assurance, deployability, and risk profiles.

### 4.1. Remembered-Device Cookie

After the user logs in and completes policy-required verification, the server generates a long-lived random value with an expiration, sends it via cookie, and stores a digest or reference on the server. Next time the cookie is sent, the server can correlate the browser with the remembered device record.

The advantage is easy web deployment. The limitation is that the cookie is a bearer secret: if stolen, an attacker can copy it to another environment. Cookies can be cleared, browser profiles can switch, or browser updates can alter signals.

### 4.2. Device Key or Public-Key Binding

In an enrollment flow, the client generates a key pair or uses an existing authenticator. The server stores the public key and a credential identifier. When device verification is needed, the server issues a fresh challenge; the client signs the challenge with the private key. The server checks the signature, challenge, audience, expiry, and credential state.

This approach can provide stronger proof of key possession than a cookie. However, you must determine where the private key is protected, whether it can be exported/synced, who can activate it, and how revocation works. A valid signature proves control over the key during the ceremony, not who is physically operating the device.

### 4.3. Device Certificate

In enterprise environments, devices may be issued X.509 client certificates. The server checks the certificate chain, EKU, subject/SAN, validity period, and revocation status. Certificates can support mTLS or verify organization-owned devices.

Device certificates require inventory, CA governance, private key protection, rotation, and revocation. A valid certificate does not automatically grant application permissions; the server must still map the device to a principal/device record and verify the user account, tenant, and role.

### 4.4. MDM/UEM and Device Posture

Device management systems can supply statuses such as enrolled, compliant, encrypted, OS version, or jailbreak/root detection. Applications should only trust signals from a verified connector/service with explicit timestamps and scope. Never accept a browser-asserted field such as `deviceCompliant=true`.

Device posture can be stale or unavailable. Policy must check freshness, source, tenant, device ID, and outage handling. A device that was compliant in the morning may have changed state by the afternoon.

### 4.5. Fingerprinting

Fingerprinting aggregates browser, OS, timezone, fonts, screen, network, or other signals to produce a continuity estimate for a client. It is useful as an auxiliary risk signal but is not a cryptographic identifier. Attributes can change after updates, privacy settings, browser resets, or VPN use; attackers can also mimic parts of it.

Do not use fingerprinting alone to bypass MFA, lock accounts, or grant sensitive permissions. Consider cross-service tracking, transparency, legal basis for data processing, and data minimization.

## 5. Known Device Enrollment Flow

A device should only be remembered after the system verifies that the requester is authorized to bind that device to the account. If an attacker hijacks a weak session and can enroll a trusted device themselves, all future logins may become easier for the attacker.

A typical flow:

1. User logs in using a policy-accepted method.
2. If needed, require MFA or step-up before remembering the device.
3. Clearly display the "Remember this device" option and explain its impact/duration.
4. Create a device record with a random internal ID.
5. Issue a remembered-device cookie or complete public-key/device-key enrollment.
6. Bind the device record to the account, tenant scope, evidence type, and timestamp.
7. Log an audit event and notify via a verified contact channel.
8. Allow users to view, rename, and revoke devices on the security settings page.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Device
    participant A as Authentication Service
    participant D as Device Registry
    U->>B: Log in and choose to remember device
    B->>A: Authentication result + enrollment request
    A->>A: Check account, MFA/step-up, and policy
    A->>B: Challenge or device enrollment instruction
    B->>A: Proof / cookie registration response
    A->>A: Verify transaction and evidence
    A->>D: Create device record bound to account
    A-->>U: Confirm device has been remembered
~~~

### Do Not Remember a Device from an Unauthenticated Request

Do not create a trusted-device record just because the client sends a UUID or fingerprint. Enrollment must be bound to an authenticated session and a time-limited transaction. If policy requires step-up, record the device only after step-up succeeds.

### Scoped Remembering

A device can be remembered for a single account, tenant, or application. Do not automatically share trusted status across tenants or independent services. The same browser may be used by multiple accounts; device records must express scope clearly.

## 6. Device Registry: Data to Store

The server should maintain a device record with clear state and provenance. Conceptual schema example:

~~~json
{
  "deviceId": "dev-opaque-4821",
  "accountId": "account-1742",
  "tenantId": "tenant-campus",
  "label": "Personal Laptop",
  "recognitionMethod": "PUBLIC_KEY",
  "credentialReference": "device-key-93",
  "firstSeenAt": "2026-11-22T09:00:00Z",
  "lastSeenAt": "2026-11-22T10:15:00Z",
  "enrolledAt": "2026-11-22T09:05:00Z",
  "expiresAt": "2027-02-22T09:05:00Z",
  "lastVerifiedAt": "2026-11-22T10:15:00Z",
  "status": "ACTIVE",
  "riskState": "NORMAL"
}
~~~

This is an illustrative example. Depending on the mechanism, the record may store a cookie digest, public key, certificate fingerprint, or reference to an MDM device ID. Never store raw private keys, raw cookie secrets, or detailed fingerprint data unnecessarily.

Meaningful fields:
- **`deviceId`:** opaque internal identifier, not an authentication secret.
- **`accountId`:** account verified during enrollment.
- **`tenantId`:** scope if status is meaningful only within a tenant.
- **`recognitionMethod`:** actual evidence type; avoid labeling every type as hardware-bound.
- **`credentialReference`:** reference to the key/certificate/cookie record; not a private key.
- **`firstSeenAt`/`lastSeenAt`:** observation history, not trust evidence.
- **`enrolledAt`/`lastVerifiedAt`:** enrollment and most recent verification timestamps.
- **`expiresAt`:** when the status expires per policy.
- **`status`:** `active`, `revoked`, `expired`, or `pending`.
- **`riskState`:** risk assessment signal; does not replace credential status.

## 7. Secure Remembered-Device Cookies

If using a cookie to remember a browser, treat the cookie as a time-limited bearer credential.

Principles:
- Generate random values using a CSPRNG with sufficient entropy.
- Store a digest/HMAC or token reference on the server instead of the raw cookie value.
- Bind the cookie to the account/device record and its specific purpose.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` attributes.
- Set a finite expiration and support server-side revocation.
- Do not include account ID, email, or permissions in the cookie.
- Do not reuse the session cookie as the remembered-device cookie.
- Do not log raw cookies or URLs containing cookies.
- At login, verify the device record is active, unexpired, and unrevoked.

Example:

~~~http
Set-Cookie: __Host-remembered_device=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=7776000
~~~

The 90-day lifetime in this example is illustrative only. Actual lifetime must be based on risk, application type, user revocation capability, and policy. A cookie existing in the browser does not mean the server must continue trusting it; the server can revoke it early.

### Separating Device Cookies from Session Cookies

A session cookie maintains the current session. A remembered-device cookie remembers a browser/device to support evaluating future logins. The two cookies have different lifecycles, scopes, and permissions. Reusing one value can cause logout or session theft to inadvertently destroy or abuse the remembered state.

## 8. Challenge-Response with Device Keys

A public-key design avoids treating a cookie as the sole evidence:

1. Device enrollment creates a key pair.
2. The private key is stored in secure storage or an authenticator per platform capabilities.
3. The server stores the public key and binds it to the account/device record.
4. When verification is needed, the server generates a short-lived random challenge bound to the transaction, device ID, audience, and purpose.
5. The client signs the challenge with the private key.
6. The server checks the signature, challenge, expiration, credential status, and binding.
7. The server marks the challenge as consumed to prevent replay.

~~~text
Server -> Device:
  challenge = random(256 bits)
  transaction = login-transaction-882
  purpose = KNOWN_DEVICE_PROOF
  expiresAt = short-lived

Device:
  signature = Sign(privateKey, canonical(challenge, transaction, purpose))

Server:
  Verify(publicKey, signature)
  Check transaction + expiry + one-time use
  Check device record ACTIVE
~~~

Do not sign an arbitrary client-chosen string and treat it as device proof. The protocol must define canonical bytes, algorithm, key type, challenge binding, and replay behavior. Never accept old signatures or reused challenges.

### Are Keys Synced?

Some credentials can sync across devices through platform ecosystems; some keys are hardware/device-bound. Policy must know what kind of evidence it receives. If a private key can sync, proof of credential control may come from another device in the same ecosystem; you should not claim it proves the original laptop itself is physically present.

## 9. Fingerprinting and Device Identification Limits

Fingerprinting typically builds a similarity score from multiple attributes. It is neither a hardware identity nor a proof of possession.

Risks:
- browser updates alter user agents or rendering behavior;
- privacy protections reduce or spoof certain attributes;
- VPNs, proxies, and mobile networks change IPs;
- multiple users sharing one machine produce identical fingerprints;
- attackers can copy or mimic partial signals;
- collecting too many attributes can enable cross-site tracking;
- fingerprint data may inadvertently become personal or sensitive data under applicable laws.

Use fingerprints as a weighted component of a risk score, not as a credential. Avoid locking out legitimate users because a single attribute changed. If persistent recognition is needed, consider managed device keys or certificates instead of expanding fingerprint collection.

## 10. Risk-Based Authentication with Known Devices

A system can combine multiple signals to decide on authentication actions:

- active and recently verified device record;
- valid device certificate or public-key proof;
- fresh MDM/compliance status;
- matching account login history;
- IP/network risk and approximate location;
- browser/session integrity;
- anomalous behavior;
- sensitivity of the resource and action.

Illustrative policy examples:

| Scenario | Decision to Consider |
| --- | --- |
| Registered device, valid fresh proof, normal account | Allow continuation under baseline authentication policy. |
| Valid remembered cookie without strong proof | Use as supporting signal; still require mandatory factors. |
| New device, low-risk login | Require verification per policy and optionally remember after success. |
| New device, anomalous behavior or network | Step-up, delay, or review. |
| Revoked device or revoked certificate | Reject device proof; require another method. |
| Missing or stale device posture | Do not infer compliance; apply risk-based fallback. |
| Administrative/financial action | Require strong assurance, even on a known device. |

Do not use a risk score as a substitute for signature verification or mandatory MFA checks. A risk engine can require additional evidence or deny; it cannot turn an invalid proof into a valid one.

## 11. Known Devices and MFA

A known device may reduce MFA prompts if policy allows, but you must understand which evidence is used and what residual risk remains.

Examples:
- Plain remembered cookie: can reduce friction at low risk, but is easily copied.
- Device key with challenge-response: provides better proof of possession than a cookie, though it does not necessarily verify the user is present.
- Passkey with User Verification: can verify the user locally per WebAuthn semantics and RP ID/origin binding.
- Device certificate + user authentication: can combine device proof and user proof when policy requires both conditions separately.

**Do not treat a "familiar device" as a default second factor.** A remembered cookie and a session cookie can both be extracted from the same browser profile. If an attacker compromises the device or session, both signals can be captured at once.

### Action-Based Step-Up

Even on a known device, fresh authentication may be required when:
- adding or removing a passkey;
- changing recovery email/phone number;
- modifying MFA settings;
- viewing or exporting sensitive data;
- granting administrative privileges;
- changing payment information;
- performing irreversible operations.

## 12. Shared Devices and Multiple Accounts

A family computer, kiosk, or lab machine may be used by multiple people. If an application remembers devices at the browser level without account scoping, a subsequent user may inherit the previous user's state.

Requirements:
- scope device records by account and tenant where appropriate;
- do not treat a shared browser as a trusted personal device;
- avoid storing long-lived remembered-device cookies on kiosks/public computers;
- provide an option to "not remember this device";
- clear cookies/local state on logout on public devices per policy;
- allow accounts to view and revoke registered devices;
- do not use fingerprints to assume the same device implies the same user.

If multiple accounts use the same device, each account needs its own relationship and policy. Never share device trust across accounts merely because browser fingerprints match.

## 13. Lost Devices, Theft, and Revocation

Known/trusted status needs a lifecycle. When a user reports a lost laptop or phone:
1. Verify the revocation request under account recovery procedures.
2. Mark the device record as `revoked` or `lost`.
3. Invalidate the remembered-device cookie and associated credentials/device keys.
4. Revoke the device certificate at the CA if applicable.
5. Revoke potentially affected sessions and refresh tokens.
6. Remove or flag the device in MDM/UEM if organization-managed.
7. Notify via verified channels.
8. Log an audit event and monitor subsequent proofs from that device.

Do not merely hide the device from the UI list. The server must reject all subsequent proofs using the revoked credential. If a device is lost while sessions remain valid, handle the active sessions in parallel.

### Revocation Does Not Necessarily Delete the Audit Record

Minimal metadata about a revoked device can be retained for investigation and to prevent reuse, subject to retention policy. Never keep cookie secrets or private keys solely for auditing. The record needs status, timestamp, reason, and the revoking actor.

## 14. Expiry, Revalidation, and Device Changes

A known device should not be trusted indefinitely. Policies may require:
- expiry after a period of inactivity;
- periodic revalidation;
- step-up when device proof is stale;
- re-enrollment after OS reinstall, browser reset, or hardware change;
- revocation when the account changes credentials or compromise is detected;
- fresh MDM posture checks near access time;
- capping the number of active devices per account as needed.

Renaming a device does not require creating a new credential, whereas replacing keys, certificates, or browser cookies may require re-enrollment. Do not automatically transfer trusted status to another device solely because user agent or IP matches.

## 15. Tenants and Device Trust

In multi-tenant systems, the same device may be allowed access to tenant A while disallowed from tenant B. Device trust status must be clearly scoped.

Options:
- **Account-scoped:** device binds to an account; every request still verifies tenant membership.
- **Tenant-scoped:** device is registered for an account within a specific tenant.
- **Organization-managed:** MDM/certificate proves the device belongs to the organization; tenant mapping is configured and verified independently.

Never accept a tenant ID from a cookie or header and automatically treat the device as trusted in that tenant. The server must determine the tenant via a verified flow and check membership. An organization-managed device also does not imply every user on that device has access to every tenant.

## 16. API Design and Server-Side Verification

Example API to remember a device after login:

~~~http
POST /account/security/devices
Authorization: Bearer <authenticated-session>
Content-Type: application/json

{
  "label": "Personal Laptop",
  "recognitionMethod": "PUBLIC_KEY"
}
~~~

The server must identify the account from the verified session, check re-authentication/step-up, generate a challenge or cookie credential, and create the record only after the proof is verified.

Example response:

~~~json
{
  "deviceId": "dev-opaque-4821",
  "status": "ACTIVE",
  "recognitionMethod": "PUBLIC_KEY",
  "enrolledAt": "2026-11-22T10:15:00Z",
  "expiresAt": "2027-02-22T10:15:00Z"
}
~~~

Never return credential secrets or private keys. If using a cookie, issue it via `Set-Cookie` with proper attributes; do not return the raw cookie value in JSON for JavaScript to store manually.

Device verification pseudocode:

~~~java
DeviceDecision evaluateKnownDevice(
        DeviceProof proof,
        AuthenticatedPrincipal principal,
        LoginTransaction transaction) {

    DeviceRecord device =
        deviceRepository.findActive(proof.deviceId(), principal.accountId())
            .orElseThrow(UnknownDeviceException::new);

    transactionPolicy.requireActive(transaction);
    transactionPolicy.requirePurpose(transaction, "KNOWN_DEVICE_PROOF");

    if (device.isExpired(clock.instant()) || device.isRevoked()) {
        throw new UntrustedDeviceException();
    }

    proofVerifier.verifySignature(
        device.publicKey(),
        proof.signature(),
        transaction.challenge(),
        transaction.canonicalContext());

    transactionStore.consumeOnce(transaction.id());

    deviceRepository.updateLastVerifiedAt(
        device.id(), clock.instant());

    return riskPolicy.evaluateDeviceContext(
        principal, device, proof, transaction);
}
~~~

This is illustrative pseudocode, not a complete protocol. Production implementations must specify canonical bytes, algorithm allowlists, challenge entropy, transaction binding, replay caches, key storage, clock policies, and concurrency. Do not rely solely on a client-sent `deviceId`; verify the proof against the credential bound to the server record.

## 17. Logging, Telemetry, and Privacy

What may be logged:
- internal account ID;
- opaque device ID;
- recognition method;
- enrollment/verification/revocation timestamps;
- credential status and policy outcome;
- reason codes and correlation ID;
- verified tenant scope;
- MDM posture source and timestamp when genuinely needed.

Do not log:
- raw remembered-device cookies;
- private keys or secrets;
- session cookies/access/refresh tokens;
- raw fingerprint vectors or photos/videos/biometric templates;
- detailed device data beyond what is necessary for the purpose.

Fingerprinting can track users across websites or devices. Maintain transparency, data minimization, retention limits, and legal/privacy reviews. If you only need new-device detection, consider using a dedicated cookie or purposeful credential rather than collecting dozens of browser attributes.

## 18. Common Implementation Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Treating fingerprint as a unique identifier | Attackers can spoof; legitimate users misidentified | Use as a risk signal, not a credential. |
| Remembering device before MFA | Attackers can enroll a device with only a weak factor | Require policy/step-up before enrollment. |
| Using session cookie as remembered cookie | Stealing the session also captures device status | Separate credentials, scopes, and lifecycles. |
| Cookie without expiry or revocation | Stolen cookie remains valid indefinitely | Finite TTL and server-side revocation. |
| Trusting client-asserted `deviceId` | Client can impersonate another device record | Verify proof bound to public key/cookie record. |
| Treating known device as an MFA factor | Weakens MFA contrary to policy | Evaluate true factor independence and assurance. |
| Global trusted state | Permission leakage across accounts/tenants | Clear scoping and membership checks. |
| Failing to revoke on lost device | Stolen device remains recognized | Revoke record, keys, certificates, sessions, and related tokens. |
| Ignoring MDM signal freshness | Relies on stale compliance status | Timestamp, max age, and stale-signal policy. |
| Ignoring shared browsers | Next user inherits remembered state | Account scoping, kiosk policy, and clear flow. |
| Trusting client-sent `deviceCompliant=true` | Posture can be forged | Trust only authenticated connectors/device services. |
| Excessive fingerprint tracking | Tracking and privacy risk | Data minimization, purpose limitation, and retention. |

## 19. Testing the Known-Device Lifecycle

| Test Case | Expected Result |
| --- | --- |
| Valid login, step-up passed, user chooses remember | Device record created and bound to the right account. |
| Client sends unregistered device ID | Not treated as a known device. |
| Client self-asserts `deviceCompliant=true` | Unverified claim is ignored. |
| Valid remembered cookie but invalid session | Login session is not created solely from remembered cookie. |
| Expired cookie | Device proof rejected or re-verification required. |
| Server-revoked cookie | Rejected even if the browser still holds the cookie. |
| Valid device-key challenge | Proof verified and challenge consumed once. |
| Invalid challenge signature | Rejected; `lastVerifiedAt` is not updated. |
| Old or replayed challenge | Rejected. |
| Two concurrent requests with the same challenge | Only one request is accepted. |
| Expired or revoked device certificate | Device proof rejected. |
| Stale MDM posture | Device not considered compliant; fallback policy applied. |
| Device reported lost | Device credentials and related sessions/tokens revoked. |
| User changes password/passkey | Appropriate revalidation/revocation policy applied. |
| Two accounts on the same browser | Device trust is not shared across accounts. |
| Shared/kiosk device | Not remembered long-term or kiosk policy applied. |
| Fingerprint changes after browser update | Account is not locked solely on a single attribute change. |
| IP changes due to VPN/mobile network | IP change alone is not treated as proof of new device/attacker. |
| Tenant A revokes device | Does not automatically alter tenant B outside account-wide policy. |
| Local logout | Session revoked; remembered-device record handled independently per policy. |
| Known device performs administrative action | Mandatory assurance/step-up still enforced. |
| Device registry unavailable | Do not fail open for sensitive operations. |

## 20. Case Study Exercise

An enterprise application has a "Trust this device for 90 days" button. After the user enters a password, the application sets a remembered cookie and skips MFA for 90 days. The cookie has no server-side state; logout only clears the session cookie. Users can alter their browser fingerprint with an extension, and public lab machines are shared by many people.

**Analysis Prompts:**

1. Why is a remembered cookie insufficient to prove the current user is the account owner?
2. What happens if an attacker copies the cookie to another machine?
3. Why does remembering after password but before MFA create a bypass?
4. How should server-side device records and revocation be designed?
5. Should fingerprinting be used to maintain a 90-day trusted state?
6. How should policy differ for public devices versus personal devices?
7. When is MFA or step-up still required even on a known device?

**Analysis Guidance:** A cookie is a bearer secret requiring CSPRNG generation, `Secure`/`HttpOnly`/`SameSite`, TTL, and a server-side digest/record. Remember only after authentication policy passes, potentially requiring step-up. Scope device records by account with status and revocation; session logout need not delete the device record, but there must be an option to revoke devices. Fingerprints are risk signals only, not proof. Kiosks should not retain long-lived remembered cookies. Sensitive actions must still require appropriate assurance.

## 21. Review Checklist

- [ ] Known device is documented as a contextual signal, not an identity or default MFA factor.
- [ ] Known, trusted, managed devices, and authenticators are clearly distinguished.
- [ ] Recognition method is explicit: cookie, public key, certificate, MDM, or fingerprint.
- [ ] Enrollment occurs only after sufficiently trusted authentication/step-up.
- [ ] Device records are bound to verified account and tenant scope.
- [ ] Remembered cookies are dedicated, random, opaque bearer secrets with TTL and server-side revocation.
- [ ] Session cookies and remembered-device cookies are separated.
- [ ] Device-key proofs use fresh challenges, transaction binding, and replay protection.
- [ ] Certificate/MDM signals have verified source, status, and freshness.
- [ ] Fingerprinting only supports risk assessment; never used alone to skip MFA or lock accounts.
- [ ] Shared/kiosk devices have a no-remember or short-lived policy.
- [ ] UI allows viewing, renaming, and revoking devices.
- [ ] Lost device handling revokes device credentials, certificates, sessions, and related tokens.
- [ ] Tenant/account switching does not leak trusted state.
- [ ] Fallbacks and recovery are no weaker than the security target.
- [ ] Tests cover cookie theft, device spoofing, challenge replay, multi-account, and multi-instance behavior.
- [ ] Logs do not contain cookies, private keys, session tokens, or unnecessary fingerprints/raw biometrics.
- [ ] Data minimization, transparency, retention, and vendor governance are defined.

## 22. Key Takeaways

**A known device is a signal of client-environment continuity, not conclusive proof of the current user or access rights.** Remembered cookies are convenient but copyable; fingerprints are unstable and spoofable; device keys or certificates provide stronger proof yet still require checking scope, status, freshness, and the user.

A secure design requires enrollment after trusted authentication, lifecycle-managed and revocable device records, transparent risk policies, privacy protection, and sound fallbacks. During review, ask: **By what evidence does the system recognize the device? Can that evidence be copied or synced? Who is allowed to remember a device? Can cookies/keys be revoked across all instances? How are shared devices handled? Which actions still mandate MFA even on a known device?**
