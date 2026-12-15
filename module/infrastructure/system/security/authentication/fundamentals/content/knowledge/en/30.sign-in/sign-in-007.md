# Remember device

> **Chapter:** Sign-in  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Remembering a verified device or browser to reduce repeated MFA prompts while maintaining authentication controls, expiration, revocation, and privacy.

## 1. What is remember device?

**Remember device** is a feature allowing an application to store a time-limited token/marker to recognize a browser, application, or device previously verified by the user. During sign-in, the system can use this marker as a contextual signal to reduce extra MFA prompts when risk is low and policy permits.

For example, an employee signs in with a password and passkey/MFA on a personal laptop. After successful authentication, the user selects “Remember this device”. Next time, the application can recognize the registered browser and skip an extra MFA step for routine operations. If the user signs in from a new browser, changes recovery methods, or performs administrative actions, the system can still require additional verification.

Crucial point: **remember device is not an independent authentication method and does not prove the current browser user is the account owner**. Remembered cookies can be deleted, copied, or stolen. It merely signals that a marker issued after an earlier authentication is reappearing.

### Learning outcomes

After this lesson, learners can:

- Distinguish remember device from remember me, session persistence, and device authentication.
- Design high-entropy device markers with expiration and revocation capabilities.
- Know when MFA prompts can be reduced and when step-up must be enforced.
- Protect device markers in browsers and native apps.
- Manage enrollment, renewal, revocation, shared devices, and lost devices.
- Identify risks of cookie theft, replay, CSRF, XSS, device transfer, and user tracking.
- Test remember device behavior alongside authentication and recovery policies.

## 2. How does remember device differ from related concepts?

| Concept | Purpose | Stored state | Replaces authentication? |
|---|---|---|---|
| **Remember device** | Recognizes a verified browser/device to adjust challenges | Device marker, device record, or key proof | No |
| **Remember me** | Keeps users signed in longer to avoid frequent re-login | Session cookie or refresh/session token | No; it persists an authenticated session |
| **Session persistence** | Maintains a session across browser/app restarts | Session identifier and session state | No; the server still validates the session |
| **Device authentication/binding** | Proves client controls a bound key or device | Public key and signature proof | Can be part of protocol authentication |
| **Trusted device in MDM** | Identifies devices meeting enterprise security posture | Management state and posture | No; user authentication is still required |

Remember me and remember device sometimes appear side by side on sign-in screens, yet they mean different things. Remember me extends the session. Remember device records that a browser/device completed verification so subsequent challenges can be tuned.

An application may offer both, but must explain clearly which option persists login state and which merely remembers the device.

## 3. Trust model of remember device

When a user opts to remember a device, the system typically generates a random device marker and associates it with the account server-side. On subsequent logins, the browser sends the marker; the server checks its status and decides whether to use it as a challenge-reduction signal.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authentication service
    participant D as Device registry
    U->>B: Sign in and complete MFA
    B->>A: Request to remember device
    A->>A: Verify recent authentication and policy
    A->>D: Create device record + marker verifier
    D-->>A: Device record saved
    A-->>B: Set device marker cookie
    Note over B,D: Subsequent sign-in
    B->>A: Login request + device cookie
    A->>D: Look up marker and status
    D-->>A: Active / expired / revoked
    A->>A: Evaluate risk context and MFA policy
    A-->>B: Proceed, step-up, or deny
~~~

This flow does not mean the marker authenticates the user on its own. The user must still complete the required login method. The marker only helps decide whether an extra challenge is needed within policy bounds.

### Three components

1. **Client-side device marker:** a random value held and resubmitted by the browser/app.
2. **Server-side device record:** associates the marker with the account, creation time, expiry, status, and minimal metadata.
3. **Policy engine:** decides whether to reduce challenges or enforce MFA/step-up based on the marker and other signals.

Never store a `trusted=true` flag in `localStorage` and trust it on the server. Clients can modify local data. Trust state must be verified against server-side data or valid cryptographic proof.

## 4. Registering a device after authentication

Issue a remember-device marker only after the user completes authentication at an appropriate strength. Never grant a marker merely for opening the login page, entering an email, or passing a weak step.

Enrollment steps may include:

1. User signs in with accepted credentials.
2. Completes MFA or step-up per policy.
3. Application explains which device/browser will be remembered and for how long.
4. User actively opts in, unless an organization has an explicit published policy for managed devices.
5. Server generates the marker using a cryptographically secure random number generator.
6. Server stores a verifier or digest of the marker alongside the device record.
7. Server returns the marker via cookie or appropriate protected storage.
8. System records audit logs and notifies if policy requires.

### Never enroll within an unverified flow

If an attacker hijacks a weak session and marks their own device as trusted, they can reduce future challenges. Therefore, device enrollment or addition requires authentication freshness and may require a previously registered factor.

### Clear device visibility

Users should see understandable details such as:

- User-assigned device name or minimal browser/OS description.
- Time remembered and last seen time.
- Remaining lifetime or expiration policy.
- Device revocation button.

Avoid displaying detailed fingerprints, full IP addresses, or unnecessary internal data. Since device names can be user-supplied, never treat them as authentication proof.

## 5. Designing the device marker

A device marker is generally a bearer-like secret: anyone obtaining it can make a browser look like the remembered device. Thus, markers must be unpredictable, protected, and revocable.

### Generating the marker

- Use the platform CSPRNG.
- Use sufficiently high entropy, e.g., 256 random bits.
- Never embed account IDs, emails, timestamps, or predictable data in the marker.
- Never derive markers by hashing user-agent, IP, or fingerprints.
- Never share one marker across multiple accounts.

Illustrative example:

~~~typescript
import { randomBytes, createHash } from "node:crypto";

function createDeviceMarker() {
  const raw = randomBytes(32).toString("base64url");
  const verifier = createHash("sha256").update(raw).digest("hex");
  return { raw, verifier };
}
~~~

This example uses server-side crypto APIs. Never roll your own random generator. Only send the raw marker to the client over a secure channel; store the verifier/digest on the server for comparison upon return.

### Server-side storage

A record can contain:

| Field | Purpose |
|---|---|
| device_record_id | Internal record ID |
| account_id | Associated account |
| marker_verifier | Digest/HMAC of the marker, never raw marker |
| created_at | Enrollment timestamp |
| last_seen_at | Last appearance of the marker |
| idle_expires_at | Inactivity expiration, if used |
| absolute_expires_at | Fixed maximum expiration |
| revoked_at | Revocation timestamp |
| label | Optional display name |
| device_metadata | Minimal metadata, not authoritative identity |

If using HMAC instead of a plain digest, protect the HMAC key in a secret manager/KMS and maintain a key rotation plan. Design record lookup and marker verification without leaking secrets into logs.

### Never place markers in URLs

Never place markers in query strings, synced fragments, or email links. URLs appear in browser history, proxy logs, analytics, referers, and screenshots. Properly configured cookies are typically a better choice for browsers.

## 6. Remember device cookies in browsers

Marker cookies need appropriate attributes:

~~~http
Set-Cookie: __Host-device_marker=<random-value>; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax
~~~

This is an example host-only cookie using the `__Host-` prefix, `Secure`, `HttpOnly`, `SameSite`, and a 30-day lifetime. Exact values, lifetimes, `SameSite`, and paths must align with your architecture. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute.

### Attribute meanings

- **Secure:** browser sends the cookie only over HTTPS.
- **HttpOnly:** JavaScript cannot directly read the marker.
- **SameSite:** restricts cookie transmission in some cross-site contexts; choosing `Lax`/`Strict`/`None` depends on app flows.
- **Path/Domain:** scopes where the cookie is sent; `__Host-` cookies omit `Domain` and use `Path=/`.
- **Max-Age/Expires:** caps browser retention; the server must still enforce device record expiration.

`HttpOnly` limits script reading of cookies but does not stop XSS from sending same-origin requests. `SameSite` mitigates some CSRF risks without replacing CSRF protection on state-changing operations.

### New browser profiles or private browsing

Cookies are lost when users:

- Clear site data.
- Use private/incognito windows.
- Create new browser profiles.
- Reinstall browsers or operating systems.
- Switch to another device or browser.

In those cases, treat the browser as unremembered and follow the standard authentication flow. Do not resort to invasive fingerprinting just to skip one MFA prompt.

## 7. Storage in native applications

Mobile or desktop apps can store markers in platform-protected storage such as Keychain or Keystore. Avoid storing long-lived markers in config files, logs, clipboards, or uncontrolled backups.

Considerations:

- Use platform-recommended secure storage.
- Bind markers to the app/account and lifetime.
- Account for backup, restore, and device sync behaviors.
- Clear markers on logout, account removal, or policy revocation.
- Never hardcode markers or shared keys in binaries.
- Protect deep links/callbacks and keep markers out of URLs.

Secure storage improves protection during normal device operation, yet does not protect against rooted, jailbroken, malware-infected, or compromised devices. Markers must still be server-checked and revocable.

## 8. Remember device and MFA policy

A common goal of remember device is reducing repeated MFA prompts. However, skipping a challenge must be strictly bounded.

### When can challenges be reduced?

A policy may permit reducing additional MFA when:

- The user recently completed MFA or sufficiently strong authentication.
- The device marker is valid, unexpired, and unrevoked.
- No suspicious credential/recovery events have occurred.
- The request is not a privileged action or mandatory step-up operation.
- All other baseline authentication requirements are met.

### When must MFA not be skipped?

- Administrative accounts or privileged actions requiring phishing-resistant MFA.
- Changing passwords, recovery email/phone, or MFA factors.
- Adding a new passkey, API key, or high-privilege device.
- High-value transactions or sensitive data access.
- Signals of session theft, credential stuffing, or device compromise.
- Marker is expired, revoked, unverifiable, or seen in an anomalous context.

Remember device must never lower mandatory organizational or compliance assurance levels. If policy requires MFA per access or per transaction, markers cannot bypass that requirement.

### Illustrative decision matrix

| Scenario | Device marker | Action |
|---|---|---|
| Routine login, remembered device, no anomalies | Valid | Verify credentials; may reduce additional MFA per policy |
| New browser or cleared cookies | Absent | Enforce MFA/step-up per standard flow |
| Expired or revoked marker | Invalid | Do not reduce challenge; authenticate per policy |
| Valid marker but recovery recently changed | Present | Step-up with previously registered factor or review |
| Sensitive administrative action | Present or absent | Require strong/fresh authentication per policy |
| Device reported lost or compromised | Present | Revoke marker and related sessions |
| Risk engine unavailable | Unknown | Fail to safe fallback; do not bypass mandatory MFA |

## 9. Expiration, renewal, and revocation

Device markers must not last indefinitely. Policies commonly combine:

- **Absolute expiry:** caps total lifetime from enrollment.
- **Idle expiry:** revokes or expires if the marker does not appear within a timeframe.
- **Rotation:** replaces markers after certain events or intervals, if safely supported.
- **Revocation:** invalidates immediately on incidents or user request.

### Conditional renewal

Do not automatically extend absolute expiry every time the cookie appears. If using sliding idle expiry, enforce an absolute cap and update only on qualifying requests. Background requests or polling do not necessarily prove the user is actively using the device.

Require re-authentication before long-term renewal. Renewal must verify that the record is active, the account is active, and no revocation events exist.

### When to revoke?

- User selects “Stop trusting this device”.
- Device is lost, sold, transferred, or shared.
- Marker copying or anomalous usage is detected.
- User changes credentials or recovery methods after an incident.
- Account is locked, suspended, or offboarded.
- Administrator revokes per organizational policy.
- System rotates marker keys/formats and must invalidate older versions.

### Revoking one device vs. all devices

UIs should support revoking individual device records and “sign out/revoke all devices” when needed. Revoking a marker does not automatically destroy issued session cookies or refresh tokens; maintain explicit mappings and revocation policies for those assets too.

## 10. Risks and mitigations

| Risk | How it happens | Controls |
|---|---|---|
| Marker theft | Malware, backups, or logs extract the cookie | Secure, HttpOnly, redaction, expiry, and revocation |
| Marker replay | Attacker replays a copied marker | Marker is only a signal; risk checks, rotation, or device binding |
| Cookie fixation | Attacker injects a known marker into victim's session | Generate marker server-side after strong auth; reject client-chosen markers |
| XSS | Malicious scripts issue requests under same origin | CSP, output encoding, dependency hygiene; HttpOnly mitigates cookie reading |
| CSRF | Browser auto-sends cookies on cross-site requests | SameSite and CSRF token/origin checks for state changes |
| Device transfer | User sells or lends device | Revocation, logout, timeouts, and reminders to remove devices |
| Shared device | Next user inherits previous user's marker/session | Never remember by default, isolated profiles, logout, and cleanup |
| Recovery abuse | Attacker uses recovery to enroll a new marker | Step-up with old factor, alerts, and appropriate cooling-off |
| False trust | System treats marker as proof of identity | Separate marker from authentication and authorization |
| Tracking | Persistent markers used for cross-time tracking | First-party scope, short retention, and clear purpose |

### Stolen markers

If a marker acts as a bearer cookie, attackers can make requests appear from the remembered browser. Hence markers must never grant login by themselves. When marker exposure is detected:

1. Revoke the server-side device record.
2. Revoke associated sessions/tokens if identifiable.
3. Require re-authentication per policy.
4. Audit usage history and sensitive actions.
5. Notify the user via verified channels.

### Remember device does not stop XSS

`HttpOnly` stops JavaScript from reading cookies directly, yet XSS scripts can still send same-origin requests within the user's context. If an application uses a marker to skip MFA, XSS can exploit that state to issue requests. Prevent XSS and enforce authorization/step-up for critical actions.

## 11. How device binding is stronger than markers

Standard device markers prove the browser presents a previously issued value. **Device binding** can require the client to prove possession of a private key corresponding to a registered public key.

Challenge-response flow:

1. Server sends a random, single-use, time-limited nonce.
2. Client signs the nonce plus request context with its private key.
3. Server verifies the signature using the stored public key.
4. Server checks nonce, expiry, account/session, and purpose.
5. If valid, the result increases confidence that the client controls the registered key.

Device binding defends better against simple marker copying, yet still has limits: malware can invoke device signing, keys can be extracted, devices can be compromised, and users switch devices. Choose platform-appropriate mechanisms and never invent cryptographic protocols.

### Do not equate device binding with passkeys

Passkeys are public-key authentication credentials used in WebAuthn/FIDO protocols. A passkey may sync across devices within an ecosystem; it is not necessarily bound to a single physical device. Remember device is an application state used to recognize a remembered context. Both mechanisms can work together, yet have distinct purposes and lifecycles.

## 12. Shared and public devices

Never enable “Remember this device” on:

- Library or lab computers.
- Kiosks or service terminals.
- Borrowed colleague machines.
- Shared family devices without separate user profiles.
- Public or unmanaged devices.

Applications should clarify that remembering is appropriate only for personal devices under user control. On shared devices:

- Never pre-check the remember checkbox.
- Use short sessions and explicit logout.
- Clear cookies/device markers upon task completion per policy.
- Avoid storing refresh tokens or unnecessary sensitive data.
- Consider requiring fresh authentication per session.

Deleting browser cookies does not immediately clear server-side records; the server needs expiry/cleanup and revocation mechanisms.

## 13. Privacy and user experience

Device markers can become persistent browser identifiers. If used beyond security purposes, they can enable behavioral tracking. Therefore:

- Use markers strictly for published authentication/risk policies.
- Never share markers across unrelated websites or organizations.
- Avoid combining detailed fingerprinting when a random marker suffices.
- Enforce expiration and purge unneeded records.
- Restrict access to the device registry and audits.
- Let users view, name, and revoke devices.
- Notify when a new device is remembered or a marker is revoked, where appropriate.

### Balancing convenience and security

Excessive MFA prompts cause user fatigue and habitual approvals. Remember device reduces friction, yet overly broad scopes give attackers more value from stolen markers.

A good user experience should:

- Clearly state which device is being remembered.
- Indicate the duration or expiration policy.
- Require explicit opt-in on personal devices.
- Provide an easy-to-find revocation control.
- Never promise “no more MFA”; clarify that high-risk actions may still prompt verification.

## 14. Practical scenario: reducing MFA prompts for employees

**Context:** A company requires strong employee authentication at sign-in. Many employees use personal laptops, while routine tasks like viewing calendars or reading non-sensitive docs are low risk. Administrative actions and data exports still require phishing-resistant MFA.

### Policy

1. After a strong login, users can opt to remember their personal browser for 30 days.
2. Server issues a random marker and stores the verifier and device record.
3. Browser receives a Secure, HttpOnly, appropriately SameSite cookie.
4. On subsequent sign-ins, the server verifies the marker and evaluates risk context.
5. For routine actions, extra challenges can be reduced if baseline requirements pass.
6. For administration, changing recovery methods, or exporting data, the system still requires step-up.
7. Users can view their device list and revoke devices anytime.

### When a laptop is lost

- User reports the loss via a verified support channel.
- Administrator revokes the device record and related sessions.
- System invalidates the marker server-side.
- Related refresh tokens and token grants are handled per policy.
- User signs in on another device and re-authenticates.
- System audits events occurring after the time of loss.

### Expected outcome

Remember device reduces prompts in low-risk contexts while keeping strong authentication intact for critical actions. If a marker is stolen, it cannot log in or grant permissions on its own; the system can revoke it and enforce step-up.

## 15. Example marker verification logic

Server-side pseudocode:

~~~typescript
async function evaluateRememberedDevice(accountId, rawMarker, now) {
  if (!rawMarker) {
    return { recognized: false, reason: "missing" };
  }

  const verifier = hashDeviceMarker(rawMarker);
  const record = await deviceRegistry.findByVerifier(accountId, verifier);

  if (!record) {
    return { recognized: false, reason: "unknown" };
  }
  if (record.revokedAt) {
    return { recognized: false, reason: "revoked" };
  }
  if (now >= record.absoluteExpiresAt) {
    return { recognized: false, reason: "expired" };
  }
  if (record.idleExpiresAt && now >= record.idleExpiresAt) {
    return { recognized: false, reason: "idle_expired" };
  }

  return {
    recognized: true,
    deviceRecordId: record.id,
    reason: "active_marker",
  };
}
~~~

This is illustrative pseudocode. `hashDeviceMarker` must use appropriate secret handling; record lookup must be scoped to the account; updating `last_seen` must safely verify active status. A result of `recognized=true` is solely a policy engine signal, never an authentication outcome or access permission.

### Final decision

~~~typescript
function decideAdditionalChallenge(deviceResult, risk, actionPolicy) {
  if (actionPolicy.requiresPhishingResistantMfa) {
    return "require_phishing_resistant_mfa";
  }
  if (!deviceResult.recognized) {
    return "follow_standard_authentication_policy";
  }
  if (risk.requiresStepUp || risk.confirmedCompromise) {
    return "step_up_or_deny";
  }
  return "may_skip_additional_mfa_if_policy_allows";
}
~~~

Never interpret the final branch as skipping all authentication. It simply means policy may omit an extra MFA challenge in the defined context; login credentials, session validation, and authorization remain mandatory.

## 16. Testing remember device

Test in authorized environments using test accounts and browsers:

| Case | Expected outcome |
|---|---|
| Enroll after successful MFA | Marker created and bound to the right account |
| Enroll before completing authentication | Rejected |
| Random non-existent marker | Device not recognized |
| Marker altered by one character | Verifier mismatch |
| Marker past absolute expiry | Challenge not reduced |
| Marker past idle timeout | Challenge not reduced per policy |
| Revoked marker | Rejected even if browser still sends cookie |
| Cookie deleted | Device treated as unremembered |
| Cookie copied to another browser | Does not grant access; risk/binding policy applied |
| Marker presented with another account | No cross-account recognition |
| Device reported lost | Marker and related sessions revoked per policy |
| Recovery method recently changed | Step-up or restrictions per policy |
| Admin action requiring MFA | Remember device does not bypass mandatory requirement |
| XSS running same-origin | HttpOnly blocks direct cookie read, yet app still prevents unauthorized requests |
| Cross-site CSRF | SameSite and CSRF/origin protections work properly |
| Private browsing mode | Does not rely on unpersisted markers |
| Shared device | Not remembered by default; logout and cleanup work |
| Two concurrent renewal requests | Does not resurrect revoked or expired records |
| Logout | Session destroyed; marker handled per explicit choice/policy |
| Account suspended | Marker does not bypass account status |
| Risk engine unavailable | Fallback does not bypass mandatory MFA |

### Operational metrics

- Share of logins presenting valid markers.
- Rate of MFA prompts reduced without increasing incidents.
- Rate of expired, revoked, and reported-compromised markers.
- False recognition rate and legitimate devices misclassified as new.
- Number of remembered devices per account.
- Step-up rate on remembered devices.
- Time from lost-device report to marker/session revocation.
- User device revocation rate and common support reasons.

Never optimize solely for reduced MFA prompts. Monitor account takeover incidents, session theft, recovery abuse, and user experience.

## 17. Remember device design checklist

- [ ] Remember device is documented as a recognition signal, not a standalone authentication method.
- [ ] Remember device is distinguished from remember me and session persistence.
- [ ] Enrollment occurs only after sufficiently strong authentication and proper consent.
- [ ] Markers are generated via CSPRNG with high entropy and no predictable data.
- [ ] Server stores verifier/digest or HMAC, never raw markers.
- [ ] Browser cookies use Secure, HttpOnly, SameSite, and proper scoping.
- [ ] Markers never appear in URLs, logs, or analytics.
- [ ] Idle expiry, absolute expiry, rotation where appropriate, and revocation are enforced.
- [ ] Device markers cannot log in alone, replace credentials, or grant authorization.
- [ ] Mandatory MFA for admin/sensitive actions cannot be bypassed.
- [ ] Credential/recovery changes, session theft, and lost devices trigger re-evaluation.
- [ ] Device list and ability to revoke individual or all devices are provided.
- [ ] Native apps use secure storage and handle backup/restore properly.
- [ ] Public/shared devices are never remembered by default.
- [ ] CSRF/XSS defenses and marker replay/cookie theft tests are in place.
- [ ] Device data is minimized with bounded retention and privacy protections.
- [ ] Fallbacks handle deleted cookies, unsupported browsers, or risk service outages.

## Key takeaways

Remember device helps recognize a browser or device that completed prior authentication to reduce repeated challenges in low-risk contexts. Markers are usually random values stored in cookies or secure storage alongside server-side records.

Markers can be deleted, copied, or stolen; they do not prove the current user owns the account and must never replace passwords, passkeys, MFA, session validation, or authorization. Enroll only after strong authentication, enforce lifetimes, support revocation, require step-up for critical actions, and protect device data as a sensitive signal.
