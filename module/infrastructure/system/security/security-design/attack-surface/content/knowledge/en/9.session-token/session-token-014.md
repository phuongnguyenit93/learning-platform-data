# Cross-Device Sessions

## Learning Objectives

After this lesson, you will be able to explain how to manage sessions when a user logs in across multiple devices, distinguish account sessions from per-device sessions, design bounded device registration and recognition mechanisms, and manage tokens, lifetimes, rotation, and revocation independently. You will also learn how to build an active-sessions list, support logging out one device or all devices, protect cross-device authentication flows, synchronize revocation state, and test safely.

## 1. What is a Cross-Device Session?

A **cross-device session** refers to how an application manages concurrent access sessions for the same account across multiple devices or clients—such as a laptop, phone, tablet, different browsers, or desktop applications. Users can stay logged in across multiple devices simultaneously, resume work between devices, and manage active sessions.

An account can have multiple concurrent sessions. Each session represents a specific login event or client context, with its own identifier, creation timestamp, lifetime, status, and management metadata. When a phone is lost, the user can revoke the phone's session while keeping the laptop session active. When an account is compromised, the user or an administrator can terminate all sessions.

Example of a user logged in on three clients:

```mermaid
flowchart TD
    U[Account: user-123]
    U --> S1[Session A: laptop browser]
    U --> S2[Session B: mobile app]
    U --> S3[Session C: tablet browser]
    S1 --> V1[Cookie / session record A]
    S2 --> V2[Refresh token family B]
    S3 --> V3[Cookie / session record C]
```

Sessions belonging to the same account may use different authentication and storage mechanisms. A browser's session cookie should not be copied to a mobile app; a mobile app's refresh token should not be used as a browser credential. Each client needs credentials and policies suited to its platform.

## 2. Distinguishing Account, Device, and Session

These three concepts must be modeled separately:

| Concept | Meaning | Example |
|---|---|---|
| Account | User identity in the system | A customer or employee |
| Device/client | Hardware or application used by the user | iPhone, laptop, browser profile, desktop app |
| Session | An authentication event and access state granted to a client | Chrome login session on a laptop |

A device can have multiple sessions over time, such as after logging out and back in. A device can also host multiple accounts. An account can have multiple sessions on the same device, such as two browser profiles or two distinct apps.

Therefore, never use a single `device_id` in place of a session identifier. A session ID is a credential used to access a session; a device identifier is metadata or a device record managed for a separate purpose. Knowing a device ID must never create a login session or prove the user currently controls the device.

### 2.1. Client-Independent Sessions

Each login should create an independent session record capable of independent revocation. This limits impact when a single device is lost or a credential is exposed. The session record should link to the account ID, client/device record if present, authentication state, lifetimes, and needed metadata.

### 2.2. Do Not Equate Device Recognition with Authentication

Applications may recognize devices based on registered data, device cookies, public keys, or environmental signals. These signals aid risk evaluation and displaying session lists, yet do not by themselves prove the person using the device is the account owner.

Browser fingerprints, IP addresses, User-Agents, device models, and estimated locations can change or be spoofed. Never rely solely on them to bypass MFA or grant privileges. If using cryptographic device binding, define how keys are generated, protected, rotated, and revoked.

## 3. Multi-Device Session Management Architecture

An architecture typically comprises an identity service issuing sessions, a session store managing state, an API gateway or backend validating requests, and clients storing credentials according to their platforms.

```mermaid
flowchart TD
    A[Account / Identity service] --> B[Session manager]
    B --> C[(Session store)]
    B --> D[Device registry]
    W[Web browser] -->|Cookie A| G[API gateway / backend]
    M[Mobile app] -->|Access token + refresh token B| G
    T[Tablet browser] -->|Cookie C| G
    G -->|Validate session/token| C
    U[Session management UI] -->|Revoke one / revoke all| B
    B --> E[Revocation event]
    E --> G
```

Design principles:

- Each login creates distinct credentials for that client or session.
- The session store can link sessions to accounts and device metadata without treating device metadata as authentication proof.
- Credentials are stored using platform-appropriate mechanisms.
- Refresh tokens enforce limits, rotation, and reuse detection if used by the architecture.
- Users can view and revoke sessions within permitted rights.
- Revocation takes effect across all involved backends, caches, and regions.
- Changes to passwords, MFA, roles, or account status can trigger revocation per policy.

A standalone device registry service is unnecessary for every application. For smaller systems, device metadata can live inside the session record. What matters is clearly defined data and responsibilities, and ensuring session revocation never relies on easily spoofed device attributes.

## 4. Logging In on a New Device

When a user logs in on a new device, the system must authenticate the user per policy, assess risk, and create a new session. Never copy an active session ID from an old device to a new device merely to create a seamless login experience.

Reference flow:

1. New client sends a login request over a protected channel.
2. Identity service verifies credentials and prompts for MFA or step-up authentication based on risk.
3. Server creates a new session identifier or token dedicated to that client.
4. Session record is saved with account, timestamp, client type, authentication status, and lifetimes.
5. User receives a new-login notification if required by policy.
6. Client saves credentials in platform-appropriate storage.
7. Backend validates the session/token on every subsequent request.

If a user selects "trust this device," clarify its effect: that choice may reduce MFA frequency for a bounded period, yet should not skip authentication for sensitive actions. Trusted device status requires an expiration, revocability, and registration evidence; it must not be inferred solely from an existing cookie.

## 5. Platform-Specific Credential Storage

Session credentials must be stored where appropriate for the client type. The objective is reducing readability by other apps, malware, or untrusted scripts.

| Client | Typical Storage | Security Notes |
|---|---|---|
| Web browser | `Secure`, `HttpOnly`, `SameSite` cookies for sessions | Avoid storing long-lived session credentials in `localStorage`; assess CSRF and XSS |
| iOS app | Keychain or OS credential protection mechanisms | Choose suitable accessibility class; address backups, migration, and jailbroken devices per policy |
| Android app | Android Keystore paired with protected storage | Protect keys and tokens; treat backups, rooted devices, and app integrity as risk signals |
| Desktop app | OS credential store | Avoid config files or plaintext; restrict process permissions and backups |
| CLI/service client | Secret manager, credential helper, or workload identity | Prefer short-lived credentials; keep tokens out of command history and logs |

No client storage completely eliminates risk when a device is compromised. Combine lifetimes, scopes, rotation, revocation, and device protection. For mobile apps, never hardcode shared client secrets or private keys in binaries; application code can be reverse-engineered.

## 6. Refresh Token Rotation and Reuse Detection

Native apps typically use short-lived access tokens and refresh tokens to obtain new access tokens. Refresh tokens hold high value because they maintain access longer than access tokens.

With refresh token rotation, each valid exchange issues the next refresh token and invalidates the previous one. If an old token is used again after rotation, it may indicate the token was copied.

Reference model:

```mermaid
flowchart TD
    A[Refresh token R1] --> B[Token endpoint]
    B --> C{R1 valid and unused?}
    C -->|Yes| D[Revoke R1]
    D --> E[Issue access token + R2]
    C -->|No / reuse| F[Flag token family as risky]
    F --> G[Revoke family or require re-authentication]
```

Refresh token rotation must handle concurrent requests from the same client. If two valid requests use the same refresh token nearly simultaneously, one request could be mistaken for reuse. Client and server need carefully designed synchronization, idempotency, or grace policies while ensuring old tokens cannot be reused arbitrarily.

Refresh tokens should be bound to clients/sessions or token families, have appropriate scopes and lifetimes, be stored securely, and be revocable. Never record tokens in logs, analytics, or URLs. For multi-device apps, each device's token family should be independent so revoking one device does not invalidate all other clients, unless a security event mandates revoke-all.

## 7. Active Devices and Sessions List

A session management page helps users see where their account is active and proactively end unneeded sessions.

Displayed information may include:

- Client name or device type, e.g., desktop browser or mobile app.
- Login timestamp and most recent activity.
- Approximate location or truncated IP if clearly needed.
- Session state: current, active, expired, or revoked.
- Registered device signal or most recent authentication method.
- Actions to terminate this session or all other sessions.

Display only the metadata necessary for users to recognize sessions. Never display session IDs, access tokens, refresh tokens, device keys, or sensitive info. IP-based locations are estimates and can be inaccurate; the UI should clarify this to prevent false compromise conclusions.

### 7.1. Current Session

The UI may highlight the active session so users avoid accidentally logging out of their current device. If a user chooses to revoke the current session, define clear behavior: invalidate server-side, clear credentials, and transition to an unauthenticated state.

### 7.2. Terminating One Session

When a user revokes one device, the backend must verify account ownership, locate the corresponding session record or token family, mark it revoked, and emit events for other nodes to update caches. Never rely on client-sent device labels to choose which session to revoke.

### 7.3. Terminating All Sessions

Revoke-all is typically used upon suspected account compromise, password changes, or when a user wants to close every session. The action must be explicitly confirmed, audited, and executed consistently across all devices. The current session may be preserved if policy allows, provided the UI accurately describes the outcome.

## 8. Synchronizing Revocation Across Servers and Regions

In distributed systems, revoking a session on one node is insufficient if other nodes continue using stale caches. Mechanisms are needed so every verifying component learns about revoked sessions within a risk-appropriate timeframe.

Models to use:

- **Shared session store:** all nodes read state from a common session store.
- **Revocation events:** session service emits events for gateways and services to evict caches or update state.
- **Session/account version:** each account carries a version or revocation timestamp; sessions are valid only if matching current state.
- **Token introspection:** resource servers query the authorization server about token status when needed.
- **Short-lived access tokens:** shrink the remaining validity window of tokens issued before refresh token revocation.

Each model trades off latency, availability, and system load. For sensitive operations, consider checking the latest state rather than trusting long-lived caches. If events are lost or a region partitions, provide reconciliation mechanisms and limit fail-open behavior.

Never declare revoke-all complete merely because an API accepted the request. The system needs ways to confirm critical validators applied the revocation state or document the maximum time for state to take effect system-wide.

## 9. Cross-Device Authentication via QR or Pairing Codes

Some applications allow users to log in on a new device by scanning a QR code or entering a code from an already logged-in device. This is convenient yet creates a cross-device authorization flow that must be designed as its own authentication protocol.

Reference pairing flow:

```mermaid
sequenceDiagram
    participant N as New device
    participant S as Auth service
    participant O as Logged-in device
    N->>S: Create pairing request
    S-->>N: Short-lived pairing code/QR
    O->>S: Scan QR and authenticate current session
    S-->>O: Display new device, app, and request
    O->>S: User explicitly confirms
    S-->>N: Complete pairing and issue new credentials
```

Required controls:

- Pairing codes must have sufficient randomness, short lifetimes, single-use enforcement, and cancellation support.
- Pairing requests must be bound to the proper client, transaction, and purpose.
- The logged-in device must clearly display the new device, application, timestamp, and permissions to be granted.
- Users must confirm explicitly; never auto-approve merely upon scanning a QR code.
- The server verifies the approving device's session status and account permissions.
- New credentials are issued specifically for the new device; never send over the old device's session cookie or refresh token.
- Rate-limit pairing requests, code attempts, and polling.
- Support canceling pairing from either device and record audit events.

A QR or pairing code carries authorization within a short-lived transaction. If photographed or forwarded, another person could attempt to complete pairing. The approving device must verify request details, and users should never scan login QR codes from untrusted pages or messages.

### 9.1. Preventing Login Phishing and Approval Fatigue

Attackers can display a QR code from a login session they initiated and trick victims into scanning it with a logged-in device. If victims confirm without understanding the request, the account can become paired to the attacker's device.

Mitigate risk by displaying clear context, requiring explicit confirmation, showing device type and approximate location, avoiding vague prompts with only an "Approve" button, limiting pending requests, and alerting on consecutive requests. Users need a way to deny and report requests they did not initiate.

### 9.2. Linking Passkeys Across Devices

Some passkey flows allow using a phone to authenticate on a laptop via QR codes and proximity channels like Bluetooth. This is a cross-device authentication ceremony; it does not mean the phone's session is copied to the laptop. After authentication, the application or relying party creates a separate session for the new client per protocol and policy.

## 10. Device Binding and Trust Signals

Device binding can tie sessions or credentials to a key generated and stored inside a device's protected area. On requests, the client proves control of the key rather than sending only a copyable bearer token.

Mechanisms encountered:

- Hardware-backed keys or keys inside secure enclaves/keystores.
- Proof-of-possession tokens or key-bound token mechanisms.
- Mutual TLS for appropriate clients or workloads.
- Organization-issued and managed device certificates.
- Platform attestation or integrity signals.

Device binding lowers the value of a token copied to another device, yet does not eliminate all risk. Malware can operate on the registered device itself; keys can be lost, reset, or become inaccessible; attestation may be unavailable on all platforms. Recovery and device revocation workflows are required.

Never use browser fingerprints as secrets. Fingerprints change with updates, extensions, privacy settings, or network configs, and can be spoofed. Use fingerprints as lightweight risk signals, never as sole credentials.

## 11. Permission Management and Account Status Changes

Multi-device sessions can remain open while account permissions change—for example, a user is removed from a tenant, loses an admin role, or has their account suspended. The system must decide which changes take effect immediately, which require reauthentication, and which revoke all sessions.

Events to evaluate:

- Password change or reset.
- MFA or authentication method changes.
- Adding or removing roles, groups, or tenant memberships.
- Account suspension, disablement, or deletion.
- Administrator privilege revocation or detected compromise.
- Device reported lost or removed from trusted list.
- Refresh token reuse or signs of session theft.

For multi-tenant applications, every request must check permissions against current membership status or reliably invalidated caches. Never retain stale roles indefinitely in session records. If permissions are snapshotted for optimization, use versioning or revocation events when permissions change.

## 12. Protecting Privacy in Device Management

Device and session lists can contain IPs, approximate locations, device types, browser names, activity timestamps, and security signals. This data correlates with users and usage habits.

Handling principles:

- Collect only metadata necessary for security and session management.
- Explain collection purposes and retention periods.
- Avoid overly granular fingerprinting without clear necessity.
- Restrict session history access to the user and appropriate operational roles.
- Truncate or mask IPs/locations when full values are unnecessary.
- Purge or anonymize old metadata per retention policies.
- Never display credentials or device keys in session management UIs.

If displaying locations, state clearly that they are network estimates and may be inaccurate. Never use estimated location as sole proof to conclude an account was compromised.

## 13. Inventorying Cross-Device Sessions

The inventory should represent session mechanisms per client and relationships among account, device, and session.

Fields may include:

| Field | Purpose |
|---|---|
| Session ID/reference | Internal identifier; never store or display raw bearer credentials |
| Account ID | Account owning the session |
| Client type | Browser, iOS, Android, desktop, CLI, or service |
| Device reference | Reference to registered device, if any |
| Authentication method | Password, MFA, passkey, SSO, or device credential |
| Created / last active | Creation and most recent activity timestamps |
| Idle / absolute expiry | Expiration policies |
| Token family reference | Links refresh token rotation if present, without storing real tokens |
| Device trust state | Trusted, untrusted, unknown, or revoked per policy |
| Scope / tenant context | Applicable permission scopes and tenant |
| Revocation state | Active, revoked, expired, or compromised |
| Validator / region | Responsible validating component and region |
| Owner / last verified | Responsible team and verification timestamp |

Illustrative record example:

```yaml
session_reference: SESS-REF-9021
account_id: USER-123
client_type: mobile_app
device_reference: DEVICE-77
authentication_method:
  - password
  - mfa
created_at: "2026-11-20T09:15:00Z"
last_active_at: "2026-11-28T08:30:00Z"
idle_expiry: policy_defined
absolute_expiry: policy_defined
token_family_reference: TF-77
device_trust_state: registered
tenant_context: TENANT-42
revocation_state: active
validator: identity-session-service
owner: identity-platform-team
last_verified: "2026-11-28"
```

This is a structural example. Never store real session IDs, access tokens, refresh tokens, private keys, or cookies in the inventory. Use internal reference IDs unusable as credentials.

## 14. Controlled Cross-Device Session Testing

Testing requires a clear scope: applications, environments, device types, test accounts, session counts, pairing actions, and revocation permissions. Never use real users' sessions or devices without explicit authorization.

Reference workflow:

1. **Multi-client login:** create separate test sessions on browser, mobile, or desktop and verify each session gets its own record/credential.
2. **Inspect session list:** verify metadata displays accurately without leaking tokens or sensitive info.
3. **Revoke one session:** end test device A's session and verify sessions B/C remain functional per policy.
4. **Revoke all:** execute revoke-all and verify all validators, regions, and related refresh token families reject old credentials.
5. **Check rotation:** verify old refresh tokens are invalidated after exchange and reuse is detected per design.
6. **Check permission changes:** remove a role or tenant membership and verify existing sessions do not retain stale permissions beyond allowed windows.
7. **Check trusted devices:** verify registration, renaming, lost device handling, and device binding revocation.
8. **Check QR pairing:** verify codes expire, are single-use, bind to the right client, and require explicit confirmation from the logged-in device.
9. **Check synchronization:** verify caches, replicas, and regions receive revocation state within defined bounds.
10. **Check logs and alerts:** ensure no credentials are logged, while new logins, revocations, and refresh reuse trigger detection.

Prefer test accounts, staging environments, test devices, and provider sandboxes. Never attempt to steal tokens, scan someone else's QR code, generate heavy concurrent refresh loads, or send floods of push approvals. For race conditions, use a bounded test harness and monitor resources per an approved plan.

## 15. Monitoring and Incident Response

Signals to monitor:

- New logins on previously unseen devices or clients.
- Multiple sessions created within a short window for the same account.
- Old refresh tokens reused after rotation.
- A single session appearing from incompatible contexts within a short timeframe.
- Repeated failed pairing or QR confirmation attempts.
- Revoke-one or revoke-all executions, especially from admin accounts.
- Sessions continuing to operate after account suspension or permission revocation.
- Out-of-process changes to trusted device state.
- A region or node failing to receive revocation events.

When indicators of compromise appear:

1. Identify involved accounts, clients, session references, token families, and timeframes.
2. Revoke suspected exposed sessions or token families; use revoke-all if scope is unclear or risk is high.
3. Require re-authentication and MFA per policy.
4. Revoke device bindings or registered devices if needed.
5. Verify revocation state propagated to all validators and regions.
6. Preserve credential-scrubbed audit logs and related evidence.
7. Investigate root causes such as malware, phishing, QR pairing abuse, token storage, or sync bugs.
8. Notify users and service owners per procedure.
9. Update inventory, fix controls, and retest.

Never store raw session IDs or refresh tokens in logs for investigation. Use session references, token family IDs, or hashes/HMACs designed for correlation without creating extra bearer credential stores.

## 16. Example: Session Management for a SaaS Platform

A user of a SaaS platform logs in via a laptop browser and a mobile app. Later, they use their phone to authenticate a passkey for a new laptop via QR pairing.

The system creates three independent sessions: laptop browser, mobile app, and new laptop browser. Web sessions use host-only cookies with `Secure`, `HttpOnly`, and `SameSite`; the mobile app stores refresh tokens in OS-protected storage; the new browser receives its own cookie after pairing is confirmed.

The "Devices and Sessions" page displays client type, login time, last activity, and approximate location. The user can terminate only the lost phone's session. The backend revokes the mobile session record and token family, emits events to the gateway, and confirms old credentials no longer work. Laptop sessions remain usable.

If an administrator detects account takeover, they can execute revoke-all. The identity service marks all sessions and refresh token families revoked, increments the account session version, and emits events. Nodes verify the new version; previously issued short-lived access tokens are bounded by lifetime or introspected for sensitive operations.

## 17. Common Misconceptions

- **"An account should have only one session ID."** Multiple devices require independent sessions for separate management and revocation.
- **"A Device ID is a login credential."** Device references are merely identifiers or metadata; they do not replace authentication.
- **"Copying cookies to a new device is how sessions continue."** Each client needs its own credentials issued after authentication.
- **"Browser fingerprints prove a trusted device."** Fingerprints change and can be spoofed; use them only as risk signals.
- **"Revoking on one node is enough."** Caches, replicas, and other regions may keep accepting sessions without synchronization.
- **"Refresh token rotation doesn't need concurrent-request handling."** Retries and concurrency can cause false positives or reuse gaps if poorly designed.
- **"Scanning a QR code automatically logs in."** Transaction binding and explicit confirmation on the authenticated device are required.
- **"Trusted devices never need MFA again."** Trust status has an expiration and does not eliminate step-up for sensitive actions.
- **"A different IP proves account compromise."** IPs and locations change naturally; multiple signals and context are required.
- **"Revoke-all is done as soon as the API returns success."** Confirm state took effect across relevant validators.

## 18. Cross-Device Session Review Checklist

- [ ] Does every login on a client/device receive a separate session or token family?
- [ ] Are account, device, and session modeled separately?
- [ ] Is device metadata treated as a signal rather than sole authentication proof?
- [ ] Are credentials stored using secure mechanisms suited to browser, mobile, desktop, and CLI?
- [ ] Do refresh tokens support rotation, expiry, reuse detection, and per-device revocation?
- [ ] Can users view and recognize sessions without exposing credentials?
- [ ] Do revoke-one and revoke-all update server-side state and all validators?
- [ ] Do caches, replicas, and multi-region setups synchronize revocation within defined bounds?
- [ ] Do password, MFA, role, tenant, or account status changes trigger appropriate session handling?
- [ ] Does QR pairing use random, short-lived, single-use codes and explicit confirmation?
- [ ] Does device binding have workflows for registration, lost devices, recovery, and revocation?
- [ ] Are device and location metadata minimized, protected, and retained per policy?
- [ ] Do logs provide correlation without containing raw session IDs or tokens?
- [ ] Did testing verify revoke-one, revoke-all, token reuse, and multi-device permissions within scope?
- [ ] Are alerts configured for new logins, anomalous pairing, and revocation sync failures?

## Conclusion

Cross-device sessions let one account access services from multiple devices, yet require managing each session independently, issuing separate credentials, and enforcing system-wide effective revocation. By separating account, device, and session; protecting tokens by platform; supporting session management, rotation, and revocation; designing confirmed QR pairing; synchronizing state across nodes; and monitoring anomalies, teams can maintain a multi-device experience while limiting impact if a single device or credential is compromised.
