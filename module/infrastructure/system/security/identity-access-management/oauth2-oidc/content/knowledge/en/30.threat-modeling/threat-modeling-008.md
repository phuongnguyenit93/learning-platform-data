# Phishing via Consent or Device Authorization

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, OAuth 2.0 allows a client to obtain permission to access resources based on user consent and authorization server policy. Attackers can abuse this very legitimate workflow to trick users into granting permissions to malicious applications or approving a login session on an attacker-initiated device. Two common scenarios are **consent phishing** and **device authorization phishing**.

Consent phishing targets the authorization grant decision: the user is directed to a legitimate authorization page, sees an application requesting data access, and clicks approve without understanding who that client is or what the scopes allow. Device authorization phishing targets flows built for input-constrained devices: the attacker initiates a device authorization request and then convinces the victim to enter the attacker's user code on the official verification page. If the victim approves, the attacker receives tokens for the device session they control.

Both scenarios can utilize completely legitimate endpoints, TLS, and token signatures. Consequently, signature verification, PKCE, and password protection are insufficient. You must model client identity, consent content, device context, scopes/resources, user behavior, resource server enforcement, and post-abuse revocation capabilities.

This lesson places phishing within the broader context of OAuth 2.0 for authorization and OpenID Connect for authentication: from authorization codes, PKCE, scopes, access tokens, and ID tokens to token validation, session management, consent, refresh, and revocation. The principles apply across web, mobile, and service applications, independent of language or framework; no Java, Spring, or Spring Security is required.

## 1. Distinguishing Consent Phishing and Device Authorization Phishing

| Characteristic | Consent Phishing | Device Authorization Phishing |
|---|---|---|
| Immediate goal | Trick the user into granting permissions to a malicious client | Trick the user into approving an attacker-initiated device session |
| Commonly abused flow | Authorization Code or an authorization flow with consent | Device Authorization Grant per RFC 8628 |
| Victim action | Clicks Allow/Authorize for the client | Enters or confirms `user_code` on the verification page |
| Asset attacker seeks | Grant, access token, refresh token, or API access | Tokens issued to the attacker-controlled device session |
| Warning signs | Unfamiliar client, unverified publisher, broad scopes, or illogical permission rationale | User did not initiate login on a device yet receives a request to enter a code |
| Core controls | Client/publisher verification, clear consent, minimal scopes, and revocation | Confirm exact device/client, short-lived `user_code`, rate limits, and anti-phishing UX |

Both attack types can be combined. A malicious client might both trick the user into granting consent and use the device flow to capture authorization from the user on another device.

## 2. What Is OAuth Consent and Why Can It Be Abused?

Consent is the user's decision permitting an OAuth client to access a set of resources or perform certain actions. The authorization server typically displays the client, publisher, scopes, and related details before recording the grant.

Consent does not mean the user is logging into that client with a shared password. Rather, the user authenticates at the authorization server and grants a client permission to access APIs on their behalf.

Attackers exploit confusion between:

- Logging into a website.
- Allowing an application to access data.
- Granting long-lived permissions to a client.
- Approving an operation the user never initiated.

A deceptive page might say "Sign in to view document" while actually sending the user to the real authorization server to authorize an app whose name mimics a familiar service. Because the authorization page is genuine and TLS is valid, users may assume the request is safe.

## 3. Consent Phishing Scenario

A generalized scenario:

1. The attacker registers or controls an OAuth client with a misleading name, icon, or description.
2. The attacker sends a link luring the user to open a "view document," "check calendar," or "verify account" page.
3. The link initiates an authorization request for the attacker's client.
4. The user is redirected to the real authorization server and signs in normally.
5. The authorization server displays the consent prompt for the client and requested scopes.
6. The user fails to recognize the unfamiliar client or understand the scopes, and clicks approve.
7. The client receives the authorization response and exchanges the code for tokens via the valid flow.
8. The attacker uses the tokens within the granted privileges until the tokens/grant expire or are revoked.

This does not necessarily involve stealing passwords. The victim keeps their password and MFA intact while still granting API access to the attacker.

## 4. Why Doesn't PKCE Stop Consent Phishing?

PKCE protects the authorization code from being stolen or injected into a callback without the matching `code_verifier`. It binds the code to the client that initiated the transaction.

Consent phishing occurs at a different layer: the user themselves is approving the malicious client's request. That client can generate its own `code_verifier`, receive the code, and exchange it for tokens cleanly according to protocol. PKCE cannot determine whether the user understood which client or scopes were requesting access.

Therefore, combine:

- Client identity and publisher verification.
- Clear display of the client and requested permissions.
- Narrowing scopes and resources.
- Reviewing clients and redirect URIs.
- Detecting anomalous consent behavior.
- Allowing users to view and revoke active grants.

PKCE remains essential for the authorization code flow; simply recognize that it does not stop all forms of phishing.

## 5. What Use Cases Is the Device Authorization Grant Designed For?

The Device Authorization Grant (RFC 8628) suits devices with limited input or browser capabilities, such as TVs, conference room hardware, simple-screen IoT devices, or CLIs running on machines where opening a browser is inconvenient.

The device requests a set of values from the authorization server:

- `device_code`: secret credential used by the device to poll the token endpoint.
- `user_code`: short code for the user to enter or confirm.
- `verification_uri`: address of the official verification page.
- `verification_uri_complete`: URI potentially pre-populating the user code, if supported by the server.
- `expires_in`: transaction lifetime.
- `interval`: minimum polling interval.

The device displays the verification URI and user code. The user opens the verification page on a phone or another computer, signs in, and confirms the request. Meanwhile, the original device polls the token endpoint at the specified interval. Once the user approves, the authorization server can issue tokens to the device.

`device_code` is a client secret and must never be shown to the user. `user_code` is a short-lived transaction identifier; never treat it like a reusable password or share it over chat/email.

## 6. Device Authorization Phishing Scenario

In device authorization phishing, the attacker initiates a transaction on a device or client under their control. The attacker obtains a valid `user_code` for that transaction and persuades the victim to enter it on the official verification page.

Once the victim signs in and approves, the authorization server links the approval to the attacker's transaction. The attacker's device continues polling and receives the tokens. The victim may believe they are authenticating their own TV, conferencing app, or device.

A critical risk indicator is that the user did not initiate a login on a device displaying a code. If someone unexpectedly sends a code and asks the user to enter it on a login page, the user should refuse.

## 7. Device Authorization Flow and Trust Boundaries

~~~mermaid
sequenceDiagram
    participant D as Device / CLI
    participant AS as Authorization Server
    participant U as User
    participant B as Browser on another device
    D->>AS: Device authorization request
    AS-->>D: device_code, user_code, verification_uri, expiry
    D->>D: Display client and user_code
    U->>B: Open official verification_uri
    B->>AS: Enter or confirm user_code
    AS->>U: Display client, resource, and requested permissions
    U->>AS: Approve or deny
    D->>AS: Poll token endpoint per interval
    AS-->>D: authorization_pending or access token
~~~

The critical trust boundary sits at the user's decision in the browser: the authorization server must clearly show the user which client/device and which permissions they are approving. Entering a valid `user_code` merely links the user to the transaction; it does not prove the user initiated that transaction themselves.

## 8. Assets Requiring Protection

A threat model should explicitly enumerate affected assets:

| Asset | Impact if Abused |
|---|---|
| Authorization grant/consent record | Malicious client maintains data access |
| Access token | Attacker calls APIs within scope/audience limits |
| Refresh token / token family | Attacker sustains long-term access |
| Device authorization transaction | Attacker binds the user's decision to their own device |
| User session at the OP | Attacker leverages an existing login session to request consent |
| Client registration and metadata | Attacker spoofs names, logos, or publishers |
| Data at the resource server | Exposure of emails, files, calendars, profiles, or enterprise data |
| Audit and consent history | Inability to investigate or accurately revoke abused grants |

Protect more than just tokens. Client identity, grant metadata, user codes, devices, and audit records are all part of the chain of trust.

## 9. Actors and Trust Boundaries in the Threat Model

Common actors:

- Legitimate user.
- Legitimate OAuth client.
- Malicious or compromised OAuth client.
- Phishing site, email, or spoofed message.
- Authorization server / OpenID Provider.
- Resource server / API.
- Device initiating the Device Authorization Grant.
- Browser on the secondary device.
- Administrators or support staff.

Trust boundaries to evaluate:

1. User ↔ external websites/emails/messages.
2. Client ↔ browser/system browser.
3. Browser ↔ authorization server.
4. Device ↔ authorization server via the device endpoint.
5. Authorization server ↔ resource server.
6. Resource server ↔ tenant data.
7. Client ↔ logging, analytics, and telemetry systems.

Attacks often arise when one party trusts data controlled by another—for example, trusting a self-asserted app name, trusting URLs in chat messages, or assuming an entered `user_code` proves the user started the device flow.

## 10. Controlling Client Identity and Publishers

The authorization server needs a governed client registration process:

- Verify organizations or publishers before granting verified status.
- Display names, publishers, and icons sourced from vetted metadata.
- Visually distinguish verified clients from unverified clients.
- Prevent clients from registering lookalike names mimicking other brands without review.
- Restrict dynamic client registration and govern redirect URI modifications.
- Audit inactive, reported, or anomalously requesting clients.
- Maintain procedures to suspend clients and revoke grants when a client is compromised.

Display name alone is not sufficient proof of identity. The authorization server should surface verified publisher/domain details clearly enough for users to recognize which app is actually requesting access.

## 11. Anti-Phishing Consent Screen Design

Consent screens should answer questions users can readily understand:

- Which application is requesting access?
- Who publishes or operates the application?
- What types of data will the application access?
- Can it read, create, edit, delete, or share data?
- Does access persist after the user closes the app?
- Is offline/refresh access being requested?
- Where can the user revoke access?

Avoid vague descriptions like "access your account" or "improve your experience." Use concrete descriptions like "read your calendar," "view file listings," or "send email on your behalf."

Sensitive scopes should have separate consent steps or stepped-up confirmation per risk policy. Do not bundle read and write/delete rights under confusing labels. Do not pre-consent or auto-approve broad scopes just to reduce clicks.

## 12. Least Privilege and Grant Scoping

Safe consent grants only the permissions needed for the active use case:

- Request minimal scopes.
- Restrict resources/audiences to specific APIs.
- Avoid requesting `offline_access` unless background tasks are truly required.
- Use appropriate access token TTLs.
- Separate read, write, delete, export, and administrative scopes.
- Do not silently expand an existing grant when a client adds sensitive scopes.
- Require re-consent or additional approval when permissions increase significantly.

Consent does not replace authorization. The resource server must still check scopes, audience, tenant, ownership, and per-object permissions. Having `invoices.read` does not automatically authorize reading invoices across all tenants.

## 13. Controlling `user_code` in the Device Authorization Grant

The authorization server must curb guessing, replay, or abuse of `user_code`:

- Generate `user_code` using a cryptographic random source with sufficient entropy per profile.
- Limit transaction lifetime.
- Rate-limit failed entry attempts by `user_code`, IP, session, and relevant signals.
- Lock or invalidate transactions when retry thresholds are exceeded.
- Avoid disclosing excessive detail when a `user_code` does not exist.
- Limit concurrent transactions per client and account where appropriate.
- Ensure `user_code` is single-transaction only and never reused.
- Enforce `interval` and rate limiting on `device_code` polling.
- Never display `device_code` on screens, public QR codes, or logs.

Limits must balance security with usability. Avoid locking out a user account solely due to repeated bad attempts from a shared IP; apply multi-dimensional rate limiting and anti-DoS controls.

## 14. Confirming Client and Device Before Approval

The verification page should display information helping the user recognize the request:

- Client name and verified publisher.
- Device type or client description from trusted sources if available.
- Target resources/APIs to be accessed.
- Specific scopes and actions.
- Session duration or characteristics where applicable.
- Warnings if the client is unverified or requests sensitive privileges.

The native device screen should also display a clear reminder: "Only enter this code if you just started signing in on this device." If the device has a display, show the client name and request context for cross-checking.

Do not display only a prominent Approve button. Provide an easy-to-find Deny option without pressuring the user. For sensitive privileges, consider step-up authentication or additional confirmation per policy.

## 15. Verification URIs, QR Codes, and Spoofed Links

Users should visit the official `verification_uri` displayed on the device or trusted documentation. Attackers may send lookalike domains, fake QR codes, or deceptive provider links.

Mitigations:

- Display the official domain legibly on the device.
- Use the system browser or a trusted browser.
- Never instruct users to sign into links sent over chat if they did not initiate a device flow.
- If using `verification_uri_complete` or QR codes, generate them from the URI returned by the authorization server and display them only inside trusted apps/devices.
- Never embed access tokens, refresh tokens, or `device_code` inside QR codes.
- Never shorten or rewrite the verification URI's host.
- Verify domains in support documentation and warn when a URI falls outside the expected issuer.

QR codes are convenient yet do not make links inherently safe. Users still need to verify which domain they are opening and which client is requesting permissions.

## 16. Preventing Polling Abuse and Transaction Exhaustion

Device clients poll the token endpoint on an interval. If many clients or attackers poll too aggressively, the authorization server can suffer heavy load or transaction store exhaustion.

Controls:

- Require clients to respect the returned `interval`.
- Return `slow_down` per RFC 8628 when clients poll too fast.
- Cap active transactions per client/user/IP and system-wide.
- Clean up expired transactions safely.
- Implement backoff and jitter in clients.
- Limit request bodies/headers and processing timeouts.
- Do not let unknown `device_code` values trigger heavy work or unbounded queries.
- Monitor rates of `authorization_pending`, `slow_down`, `expired_token`, and `access_denied`.

Polling responses must not leak user identity or account status to unauthorized callers. Device codes require high entropy and must be handled as secret credentials.

## 17. Detecting Consent and Device Phishing Indicators

No single indicator suffices to conclude phishing. Combine multiple signals under a risk-based approach:

| Signal | Investigation Meaning |
|---|---|
| New client requesting sensitive scopes or offline access | Could be a legitimate new app or consent phishing |
| One client accumulating grants across unrelated users | Possible consent-phishing campaign |
| User approves device flow right after suspicious support message | Possible device-code phishing |
| Many `user_code` values created with few completions | Possible code probing or transaction abuse |
| Repeated invalid `user_code` entries from one source | Possible brute force or automation |
| An account shows unusual bursts of device transactions | Verify whether the user initiated them |
| Issued tokens immediately used from anomalous IP/ASN/device | Possible attacker-captured or stolen tokens |
| Client alters redirect URI or metadata near consent spike | Review client registration |

Risk scoring should weigh history, client reputation, scopes, device context, and behavior. Do not automatically block solely on country IP changes; users may travel or switch mobile networks.

## 18. Resource Servers Must Still Enforce Authorization

After tokens are issued, resource servers must not assume requests are valid merely because the user consented.

Resource servers must:

- Verify signatures or run introspection.
- Verify issuer and audience.
- Check `exp`, `nbf`, and token profile.
- Check required scopes/actions.
- Verify tenant, ownership, and object-level authorization.
- Minimize returned data fields.
- Reflect revocation or short token expiry appropriately.

If consent phishing granted `files.read`, the API must still return only files the principal is authorized to read. Consent never allows clients to cross tenant boundaries or bypass internal policies.

## 19. Revoking Grants and Responding to Compromised Users

When a user is discovered to have authorized a malicious client:

1. Identify `client_id`, issuer, subject, grant, and consent timestamp.
2. Surface the granted client and scopes to the user.
3. Revoke the grant/consent at the authorization server.
4. Revoke refresh token families and related tokens if supported by the provider.
5. Terminate active device sessions or transactions.
6. Disable the client if evidence shows it is malicious or compromised.
7. Assess already-issued access tokens and whether resource servers may still accept them.
8. Inspect audit/API logs to determine which data was accessed.
9. Notify the user and organization per incident procedures.
10. Require reauthentication or step-up when account compromise is suspected.

Token revocation does not always invalidate JWT access tokens immediately across every resource server. Account for introspection, denylists, event propagation, or short TTLs commensurate with risk.

## 20. User UX: Short Messages, Clear Actions

Messages should tie directly to checks the user can perform:

**Device code entry warning**

> Only enter this code if you just started signing in on the TV, device, or app right in front of you. Never enter a code sent by someone over phone, email, or chat.

**Consent warning**

> This app will be allowed to read your calendar. If you did not intentionally connect this app, choose Deny.

**Unverified client warning**

> This app's publisher is unverified. Carefully verify the app name and requested permissions before continuing.

Avoid alarmist or user-blaming language. Keep the Deny button prominent; permission management pages should let users review clients, scopes, grant timestamps, and revoke access.

## 21. Security Testing for Consent and Device Flows

Test groups should include:

| Group | Test Case | Expected Result |
|---|---|---|
| Client identity | Client with name mimicking a trusted app | UI differentiates publisher and verification status |
| Consent | Client requests unnecessary sensitive scopes | Details displayed clearly and appropriate confirmation required |
| Consent replay | User revokes grant, then client retries old refresh token | Token rejected per revocation/reuse policy |
| Device code | Expired `user_code` | Cannot approve or exchange for tokens |
| Device code | Repeated wrong guesses | Rate limited without leaking account details |
| Device flow | User did not initiate device yet receives code via chat | Warning UX shown and user can deny |
| Device flow | Client polls faster than `interval` | AS returns `slow_down` and client backs off |
| Device flow | Two transactions share or collide on `user_code` | AS rejects ambiguous state |
| Resource server | Token holds scope but targets wrong tenant/object | API denies |
| Revocation | Grant revoked while JWT access token remains unexpired | System behaves per documented revocation architecture |
| Telemetry | Token/code appears in logs | Redaction test detects and blocks it |

Test across browsers, native mobile, TV/CLI, authorization servers, resource servers, gateways, and support workflows. Never test consent pages solely via screenshots or happy-path flows.

## 22. Sample Enterprise Threat Model

Example: an organization uses OIDC for login and OAuth to connect external calendar apps:

- **Assets:** emails, calendars, files, refresh tokens, grants, and device sessions.
- **Actors:** employees, partner apps, malicious clients, phishing sites, and helpdesk.
- **Entry points:** email links, consent screens, verification URIs, QR codes, and device codes.
- **Trust boundaries:** browser, OP, OAuth client, API gateway, and resource server.
- **Abuse case 1:** a client spoofing a partner's name requests `files.read` and `offline_access`.
- **Abuse case 2:** an attacker starts a device flow and convinces an employee to enter the code.
- **Abuse case 3:** a refresh token is reused after its grant was revoked.
- **Abuse case 4:** an API accepts a valid scope while skipping tenant/object authorization.

Map controls to each abuse case: verified publishers, explicit permission descriptions in consent, anti-phishing device UX, `user_code` rate limits, refresh token rotation, grant management, auditing, and resource-server enforcement. Every control needs an owner, metric, test, and failure handling procedure.

## 23. Incident Response Procedure

When phishing is reported:

- Preserve request ID, client ID, issuer, grant reference, timestamp, and scopes; never paste tokens into tickets.
- Determine whether the attack was consent phishing or device authorization phishing.
- Locate associated grants, refresh token families, and device transactions.
- Revoke grants/tokens, terminate sessions, and disable the client when warranted.
- Check API audit logs to see what data was read or altered.
- If account or credential changes occurred, execute account recovery procedures.
- Notify users of the client and granted permissions, along with required follow-up steps.
- Adjust consent UX, publisher verification, device-code warnings, or detection rules based on root cause.

Never merely reset passwords when users granted OAuth access. A password reset does not necessarily revoke consents or refresh tokens already issued to a malicious client.

## 24. Implementation Checklist Against Consent and Device Authorization Phishing

- [ ] Client registration includes publisher and metadata verification processes.
- [ ] Consent screens display client name, publisher, resources, and scopes in plain language.
- [ ] Sensitive scopes and offline access are governed separately.
- [ ] Clients cannot self-declare misleading metadata unchecked.
- [ ] A grant management page exists to inspect clients/scopes and revoke access.
- [ ] Device flow is enabled only for necessary use cases; browser-capable apps prefer Authorization Code + PKCE.
- [ ] Device UI warns users to enter codes only for devices they initiated themselves.
- [ ] Verification pages show client/publisher, resources, and permissions prior to approval.
- [ ] `user_code` enforces appropriate entropy, TTL, attempt limits, and rate limits.
- [ ] `device_code` is kept secret and never displayed or logged.
- [ ] Polling honors `interval` and handles `slow_down`.
- [ ] Verification URIs/QRs use official domains without host substitution.
- [ ] Resource servers verify tokens and enforce scope, audience, tenant, and object-level authorization.
- [ ] Refresh tokens employ rotation or sender constraints with reuse detection.
- [ ] Telemetry monitors anomalous consent/device transactions.
- [ ] Procedures exist to revoke grants, token families, device sessions, and clients.
- [ ] Tests cover phishing scenarios, revocation, log redaction, and post-consent API access.

## 25. Reference Standards

- **RFC 8628:** OAuth 2.0 Device Authorization Grant.
- **RFC 9700:** Best Current Practice for OAuth 2.0 Security.
- **RFC 6749:** The OAuth 2.0 Authorization Framework.
- **RFC 7636:** Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- **RFC 7009:** OAuth 2.0 Token Revocation.
- **RFC 7662:** OAuth 2.0 Token Introspection.
- **OpenID Connect Core 1.0:** Authentication, ID Token, and RP validation.

Read RFCs alongside your authorization server's deployment profile. Polished consent or device verification interfaces never replace token verification, scope minimization, and resource server enforcement.

## 26. Key Takeaways

- Consent phishing tricks users into granting access to a client; device authorization phishing tricks users into approving an attacker-initiated transaction.
- Authorization or verification pages may belong to the genuine provider while the request itself still comes from a malicious client/device.
- PKCE protects authorization codes; it does not prove consent was intentional.
- Device Authorization Grant suits input-constrained devices; do not use it in place of Authorization Code + PKCE when a client can open a browser.
- `user_code` is a short-lived transaction code, not a password; `device_code` must remain secret.
- Verification pages must display client, publisher, resources, and scopes so users recognize the request.
- Least privilege, client verification, rate limits, auditing, and grant management mitigate abuse.
- Consent does not replace resource server authorization; APIs still verify audience, scope, tenant, and objects.
- Revoking grants/refresh tokens does not always immediately invalidate JWT access tokens across every API.
- Password resets do not automatically revoke OAuth grants; grants must be explicitly revoked and audited.

When users are asked for OAuth approval, the crucial question is not just "Is this page genuinely the provider's?" but also "Which client is requesting access, what does that access allow, and did I intentionally start this action?" Effective protection makes those facts unmistakable prior to approval, bounds granted permissions afterward, and supports rapid revocation when abuse is detected.
