# Binding a Device Session to an Authorization Request

In module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, devices such as TVs, printers, conferencing hardware, IoT devices, or CLIs running on servers may struggle to open a browser, enter a password, or complete an interactive sign-in flow. The **OAuth 2.0 Device Authorization Grant** (Device Flow, RFC 8628) solves this scenario by having the device initiate an authorization request, display a code to the user, and ask the user to complete authentication/consent on another device that has a browser.

The core security requirement is properly binding three components: **the pending authorization request**, **the device/process that initiated the request**, and **the authenticated user session on the verification page**. Without this binding, an attacker can lure a user into entering the code of an attacker-controlled device, causing the user to unintentionally authorize that device. This is known as device-code phishing or authorization phishing.

The Device Flow is an OAuth 2.0 grant; when the request includes the `openid` scope and the provider supports the OIDC Device Flow, the token response may contain an ID token for the client to verify the user. The access token still represents permission to access resources according to audience and scope. This lesson applies broadly to devices, CLIs, web, mobile, and services, independent of Java or Spring Security.

## 1. When to Use the Device Authorization Grant?

The Device Flow fits devices with constrained input interfaces or without a browser capable of handling direct sign-in. The device can display a URL and a short code; the user opens the URL on a phone or computer, signs in at the authorization server, and enters the code to confirm the request.

Examples:

- A TV displays a code for a user to link a streaming account.
- A CLI on a remote server asks the operator to authenticate via a browser on a laptop.
- A conference room device needs access to an organization's work calendar.
- An inventory device needs to be enrolled in a tenant and granted data-read permissions.
- An enterprise printer needs to connect to a device management service.

The Device Flow is not the default choice for every application. If a client has a browser and can run the Authorization Code Flow with PKCE, consider that flow instead. The Device Flow is intended for scenarios where direct interactive experience on the device is constrained.

## 2. Components and Codes in the Device Flow

The Device Authorization Grant uses two types of codes with distinct roles:

- **device_code:** a long, random, hard-to-guess code that the device uses to poll the token endpoint. This is a transaction secret; anyone who obtains it may attempt to complete the request on behalf of the device.
- **user_code:** a short, easy-to-enter code that the user enters at the verification URI to locate the pending request. Designed for manual entry, it has lower entropy and requires strong rate limiting.
- **verification_uri:** the official address where the user signs in and enters `user_code`.
- **verification_uri_complete:** a URI that may pre-include `user_code` to reduce typing. Must be protected because it carries information linking to the pending transaction.
- **expires_in:** how long the authorization request remains valid.
- **interval:** minimum time between polls to the token endpoint.

Never confuse `device_code` with `user_code`. The device holds `device_code`; the user enters `user_code`. `user_code` is neither an access token nor a user password, and it does not by itself grant API access.

## 3. Overview of the Device Authorization Flow

The device first sends a Device Authorization Request to the device authorization endpoint. The authorization server returns `device_code`, `user_code`, `verification_uri`, `expires_in`, and `interval`. The device displays instructions to the user and begins polling the token endpoint per `interval`.

The user opens the verification URI on a second device, authenticates with the authorization server, enters `user_code`, and reviews the pending request. Once the user approves, the authorization server marks the transaction as approved. The device continues polling and receives the token response once the request is complete.

~~~mermaid
sequenceDiagram
    participant D as Device / CLI
    participant AS as Authorization Server
    participant U as User
    participant B as Browser on another device
    participant API as Resource Server
    D->>AS: Device Authorization Request
    AS-->>D: device_code, user_code, verification_uri, interval, expires_in
    D->>U: Display URL and user_code
    U->>B: Open verification_uri
    B->>AS: Sign in and enter user_code
    AS->>AS: Authenticate user and display client/scope
    U->>AS: Approve or deny
    AS->>AS: Attach decision to device authorization transaction
    loop Poll per interval
        D->>AS: Token Request with device_code
        AS-->>D: authorization_pending or slow_down
    end
    AS-->>D: Access token (and ID token if OIDC)
    D->>API: Call API with access token
    API-->>D: Authorized resource
~~~

The user never sends their password to the device. Authentication happens directly at the authorization server in the user's browser. The device only receives the authorization result via the token endpoint after the authorization server records the decision.

## 4. Step 1: Device Requests Codes

The device sends a request to the device authorization endpoint with `client_id` and provider-supported parameters. Example:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

client_id=tv-client&
scope=openid%20profile%20media.play
~~~

The authorization server checks client registration, scopes, policy, and eligibility for the Device Flow. If valid, the server returns a response like:

~~~json
{
  "device_code": "LONG_RANDOM_DEVICE_CODE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
~~~

This is illustrative data. The client must adhere to the exact endpoint, format, code constraints, and policies published by the issuer. Never generate `user_code` or `device_code` client-side expecting the authorization server to accept them.

## 5. Step 2: Displaying Safe Verification Instructions

The device should display at minimum:

- The official verification domain, readable and verifiable.
- The user code to enter.
- Remaining validity time or a notice that the code will expire.
- Instructions not to share the code with others.
- The application/device name for the user to cross-check on the verification page.

Example display on a TV or CLI:

~~~text
To connect this device:
1. Open https://identity.example.com/device on your phone or computer.
2. Enter code WDJB-MJHT.
3. Verify the device name "4th Floor Conference Room" and requested permissions.
4. Only approve if you just initiated this request on this device.

Code expires in 10 minutes.
~~~

Never direct users to a lookalike domain or a URL supplied by an untrusted party. Never shorten URLs in ways that hide the domain. A CLI can print a clear URL and trigger the default browser, while still letting the user verify the exact domain.

## 6. Step 3: User Authenticates and Enters `user_code`

The user opens `verification_uri` in a trusted browser. The authorization server authenticates the user via its login method, potentially requiring MFA or step-up authentication per policy. The user then enters `user_code` or opens `verification_uri_complete`.

The verification page must verify that `user_code` exists, has not expired, has not been used, and belongs to an allowed client registration. If valid, the page displays request details before approval.

The verification page must not leak excessive details when a code is wrong. Apply rate limiting by network address, account, device, `user_code`, and relevant risk signals. If entered incorrectly too many times, the server can lock the transaction or require starting over.

## 7. User Confirmation Must Bind to the Right Device and Request

After looking up `user_code`, the authorization server must display enough information for the user to recognize the transaction being approved. Depending on provider and client type, this may include:

- Registered application or client name.
- Device name/type supplied by the client, if the provider has a verification/display mechanism.
- Relevant organization or tenant.
- Requested scopes and target resources.
- Request timestamp and expiration.
- Specific actions the client can perform.

The device name is an informational hint, not cryptographic proof of hardware. An attacker can set a device name matching a legitimate one. Therefore, guide users to approve only when they just initiated a request on their own device and the displayed info matches the context.

Avoid showing a generic "Approve" button without telling the user which client and scopes they are authorizing. If the provider supports consent, present permissions in understandable terms and request only minimal scope.

## 8. Binding `user_code` to the Device Authorization Transaction

`user_code` is a short lookup key for the user to find a pending request. The authorization server must map it to a single transaction record holding the transaction details. Never store `user_code` in isolation and process a decision without validating state and expiration.

A server-side transaction record may contain:

| Field | Purpose |
|---|---|
| transaction_id | Internal identifier of the request |
| device_code_hash | Protected hash/digest representing `device_code` |
| user_code_hash | Protected hash/digest for `user_code` if design permits |
| client_id | Client registration that initiated the request |
| scope | Requested permissions |
| resource/audience | Target resource if supported by provider |
| created_at / expires_at | Creation and expiration timestamps |
| polling_interval | Minimum polling interval |
| status | pending, approved, denied, expired, consumed |
| authenticated_user_id | User who authenticated and made the decision |
| approved_at | Approval timestamp |
| device_context | Validated and sanitized device metadata |

The server must guarantee that `user_code` maps to the exact transaction, `device_code` belongs to the same transaction, and a user's decision cannot be applied to another transaction. When tokens are issued, the transaction must be consumed atomically so tokens cannot be issued multiple times from the same device authorization request.

## 9. Binding the User Session to the Authorization Decision

The user may already have an active login session at the authorization server. When they enter `user_code`, the authorization server must bind the approval decision to the authenticated principal in the current session. Never accept a user ID submitted by the browser as proof of identity.

For sensitive requests, the provider may require re-authentication or MFA prior to approval. Policies can check authentication time, assurance level, or authentication method per the provider's OIDC contract. Never assume an old OP session is always sufficient for every new transaction.

Prevent scenarios where the user is signed into the wrong account in the browser. The verification page should show the currently signed-in account and allow switching accounts before approving. If a client needs to bind a device to an organization, resolve the tenant from verified identity and policy—never trust a tenant ID sent unilaterally by the device.

## 10. Device-Code Phishing and Authorization Phishing

Typical attack scenario:

1. The attacker initiates a Device Authorization Request for a client they control.
2. The authorization server returns `user_code` and `verification_uri`.
3. The attacker sends `user_code` to a victim via message, call, or spoofed page, claiming it is a code to view content, claim a reward, or fix an issue.
4. The victim opens the legitimate verification page and enters the attacker-supplied code.
5. The verification page may cause the victim to approve the attacker's client if insufficient information is shown or the user fails to recognize the transaction.
6. The attacker continues polling with their `device_code` and receives tokens.

This does not necessarily involve spoofing the login page. The user may be on the real domain yet still authorize the wrong device. Thus, defense is not just HTTPS and a valid domain; it must clarify who is requesting access and whether the user genuinely just initiated the request.

Risk mitigations:

- Clearly display client name, device, scopes, resource, and tenant.
- Instruct users never to enter codes sent by others or dictated over the phone.
- Require active transaction confirmation; never auto-approve.
- Rate-limit `user_code` guessing and cap pending transactions.
- Enforce short lifetimes on `user_code`/`device_code`.
- Send notifications after a device is authorized.
- Let users view and revoke linked devices.
- Monitor anomalous request creation patterns and repeated approvals from the same account.

## 11. Protecting `user_code` and `device_code`

Because `user_code` is short, it is vulnerable to guessing or scanning. The authorization server must generate codes with adequate randomness in the allowed code space, avoid ambiguous characters, and apply rate limiting. Do not reveal in responses or messages whether a specific code exists if that enables enumeration.

`device_code` typically has higher entropy and must be treated as a secret. Never write it to logs, analytics, crash reports, or user-visible URLs. Do not place `device_code` in the clipboard or unnecessary UI elements.

Controls:

- Long, unpredictable `device_code` bound to a single client and transaction.
- Short `user_code` with an adequate search space when paired with rate limiting.
- Short TTL on every code, usable for only one transaction.
- Limits on failed entries and pending transactions.
- Deletion or invalidation of codes upon approve, deny, expire, or cancel.
- Secure storage, keeping codes out of logs.
- HTTPS for the device authorization endpoint, verification URI, and token endpoint.

Never reuse the same `user_code` long-term to link devices. Each authorization request from a device requires a new transaction.

## 12. Polling the Token Endpoint at the Right Interval

The device does not receive a redirect callback like in the Authorization Code Flow. It periodically polls the token endpoint with `device_code`. The authorization server returns errors indicating transaction status.

Common states per RFC 8628:

| Error | Meaning | Client action |
|---|---|---|
| authorization_pending | User has not completed verification/consent | Wait and poll again at `interval` |
| slow_down | Client is polling too fast | Increase `interval` as instructed by server and proceed slower |
| access_denied | User denied | Stop polling and report failure |
| expired_token | Device code expired | Stop polling; initiate a new transaction if requested by user |
| invalid_request / invalid_grant depending on provider | Malformed request or transaction no longer valid | Stop or handle per server contract |

The client must honor the initial `interval` and `slow_down` responses. Do not poll continuously or fire parallel requests for the same `device_code`. Polling too fast causes load, degrades availability, and may lead the authorization server to temporarily block the client.

Example token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=LONG_RANDOM_DEVICE_CODE&
client_id=tv-client
~~~

This is a general example; client authentication methods and extra parameters depend on client type and provider configuration. Public clients have no static `client_secret`; confidential clients must use their registered authentication method.

## 13. Token Response and OIDC Identity

Once the user approves and the client polls properly, the authorization server returns an access token. If the request included the `openid` scope and the provider supports the OIDC Device Flow, the response may include an ID token.

Example:

~~~json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid profile media.play",
  "id_token": "SIGNED_ID_TOKEN"
}
~~~

The client uses the access token to call the resource server per audience and scope. If an ID token is received, the client must verify its signature and claims per OIDC before trusting user identity. Never substitute an access token for an ID token for authentication, and never send an ID token to an API as an access token.

The Device Flow does not automatically create a browser-like RP session. The device needs to persist login state or tokens according to the platform, protect tokens in appropriate storage, and offer sign-out/revocation mechanisms. On shared devices, clearly display the linked account and provide a sign-out control.

## 14. Minimize Scopes and Resources

The Device Flow usually authorizes a device to perform a specific set of functions. A TV device might need `media.play`; a deployment CLI might need `deployment.read` or `deployment.create`; a conference device might need `calendar.read`.

Do not request broad scopes like `admin` or wildcards if the feature only needs to read one resource type. If the authorization server supports resource indicators, specify the appropriate resource/audience so tokens cannot be arbitrarily used against other APIs.

The verification page should translate scopes into permissions users understand. For example, rather than displaying only `calendar.read`, it can read "Read your work calendar." Never hide sensitive access behind vague descriptions.

## 15. Expiration, Denial, Cancellation, and Re-issuance

Every device authorization transaction needs a clear lifecycle state machine:

~~~text
pending
  |---- user approves ----> approved
  |---- user denies ------> denied
  |---- expires ----------> expired
  |---- client cancels ---> cancelled
approved
  |---- token issued -----> consumed
~~~

When a transaction expires, `device_code` and `user_code` must not be reused. The device must stop polling, clear old codes from memory, and show instructions to start over. Never continuously auto-initiate new transactions unless the user requests it.

If the user denies, the device must stop polling and must not continue using the old codes. If the device cancels or closes mid-flow, the client should cancel the transaction if supported by the provider or let it expire quickly per TTL. The authorization server must ensure a denied/canceled/expired state cannot be overwritten to approved by a late request.

## 16. Binding Tokens and Device Sessions to the Right Device

After tokens are issued, the client must store device session state so tokens are not mixed across different devices or different accounts.

An application-side device record may include:

| Field | Purpose |
|---|---|
| device_record_id | Internal device record identifier |
| client_id | Client registration |
| internal_user_id | Verified internal user if applicable |
| issuer / subject | Verified OIDC identity when using OIDC |
| token reference | Reference to securely stored token/grant |
| granted_scope | Granted permissions |
| resource/audience | Target API |
| linked_at | Link timestamp |
| last_seen_at | Latest activity |
| status | active, revoked, expired |
| device_label | Device name permitted for display by policy |

Do not use `device_label` as proof of identity. Never store raw tokens in tables or logs. Store tokens in an appropriate secret store, encrypted and tied to the device record. If a token is a bearer token, protect it against unauthorized access and support revocation when a device is lost.

## 17. CLI: Guiding Operators Without Leaking Secrets

CLIs often run on remote servers or terminals without a browser. A good experience can:

1. Print the official verification URI.
2. Print `user_code` prominently and easy to copy.
3. Open the browser automatically if possible, while still showing manual instructions.
4. Poll per the server-returned interval.
5. Show pending/approved/denied/expired status.
6. Never print `device_code`, access token, refresh token, or ID token.
7. Save tokens in the OS credential store or an appropriate secret store if persistent login is needed.
8. Provide a logout/revoke command or local credential deletion.

Example CLI interface:

~~~text
$ cloudctl login
Open https://identity.example.com/device
Enter code: WDJB-MJHT
Waiting for authorization...
Authorization completed.
Signed in to tenant: example-org
~~~

A CLI should never print raw tokens on success. If tokens enter terminal history, shell transcripts, or session recording systems, others can steal and use them. Disable sensitive debug logging and display only minimal session details.

## 18. Shared Devices and User Switching

TVs, kiosks, conference hardware, and shared computers may be used by multiple people. After User A grants access, the device must not keep displaying User A's content or data to User B without an explicit policy.

Controls:

- Display the currently linked account.
- Provide easy-to-find sign-out and unlink controls.
- Delete tokens and local state upon sign-out.
- Never store tokens in unprotected storage.
- Enforce idle timeouts and require re-authentication for sensitive operations.
- Clear cached user data before switching principals.
- Support remote device revocation by administrators.
- Never treat resetting the UI as revoking tokens on the server.

If a device is reassigned, securely wipe local credentials and revoke grants/tokens at the authorization server if possible. The device should require a fresh Device Authorization for the next user.

## 19. Logout, Revocation, and Lost Devices

Local logout on the device must clear tokens and session state on the device. However, if the access token remains valid or the refresh token persists on the server, deleting the local copy does not necessarily revoke credentials that were already copied.

When a device is lost or suspected compromised:

1. The user or administrator identifies the device record to revoke.
2. Invalidate grants/refresh tokens or client sessions per provider capabilities.
3. Revoke tokens at the authorization server if endpoints and policy support it.
4. Mark the device record revoked and block new authorizations from related transactions.
5. Delete or invalidate local credentials if the device reconnects.
6. Inspect audit logs and anomalous API activity.
7. Consider rotating client credentials if shared secrets risk exposure.

Self-contained JWT access tokens may still be accepted by resource servers until expiration if resource servers do not check revocation or denylists. Therefore, combine short token lifetimes, introspection, or revocation mechanisms appropriate to the risk level.

## 20. Common Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| User enters a code sent by a stranger | Authorizes the attacker's device | Instruct users to confirm only requests they initiated themselves |
| Verification page omits client/scope | User does not know what permissions they are granting | Display client, device, tenant, permissions, and resource |
| Predictable `user_code`, no rate limit | Scanning/guessing pending transactions | Random codes, short TTL, rate limiting, and anti-enumeration |
| Logging `device_code` | Leaks transaction secret | Redact logs, protect storage and crash reports |
| Tight-loop polling | Increases load, triggers `slow_down` or blocks | Obey `interval` and backoff |
| Applying decision to another transaction | Misbinds permissions | Transaction binding and atomic state transitions |
| Using device name as proof | Names can be spoofed | Use name as display hint alongside confirmation and policy |
| Missing logout/revocation | Lost devices retain access | Device inventory, remote revoke, and token expiry |
| Using Device Flow for full-browser SPAs | Unnecessarily complex flow and increased risk | Use Authorization Code + PKCE when appropriate |

## 21. End-to-End Example: CLI Signing Into a Cloud Environment

An engineer runs a CLI on a server with no GUI. The CLI sends a Device Authorization Request with `client_id` and scope `deployment.read`. The authorization server returns `device_code`, `user_code`, `verification_uri`, and `interval`.

The CLI prints the URL and `user_code`. The engineer opens the URL on their personal laptop and signs into the right organizational account with MFA. The verification page displays the CLI app name, tenant, scope `deployment.read`, and asks for confirmation. The engineer verifies they just launched the CLI on their server and approves.

The CLI polls the token endpoint per `interval`. The authorization server returns an access token scoped to audience `deployment-api` and scope `deployment.read`. The CLI stores the token in the appropriate credential store without printing it to the terminal. When calling the API, the resource server validates the token and checks read permissions on deployments.

If the engineer notices a request they did not initiate, they deny it. If the server is compromised, an administrator revokes the grant/token, marks the device or workload revoked, and audits prior activity. Deleting the token file on the server does not replace server-side revocation at the authorization server.

## 22. Device Flow Implementation Checklist

Before enabling the Device Authorization Grant, verify:

- [ ] Use the Device Flow only for interaction-constrained devices/CLIs; consider Authorization Code + PKCE when the client has a suitable browser.
- [ ] Client registration is explicitly configured as public or confidential based on credential protection capability.
- [ ] Device Authorization Request uses `client_id` and minimal scopes.
- [ ] Authorization server generates separate, random `device_code` and `user_code` with TTLs.
- [ ] `verification_uri` uses the official domain; avoid URL shorteners or confusing domains.
- [ ] Device displays `user_code`, domain, expiration, and instructions not to share the code.
- [ ] Verification page authenticates the user and binds the decision to the exact transaction.
- [ ] Verification page displays client, device, tenant, scopes, and resources clearly for user evaluation.
- [ ] Rate limiting, anti-enumeration, and pending transaction caps are enforced.
- [ ] `device_code` is protected as a secret; never written to logs or URLs.
- [ ] Client polls at the right interval and handles `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- [ ] Transactions have single-use states and cannot be approved/consumed twice.
- [ ] OIDC ID token is fully verified if the client requests the `openid` scope.
- [ ] Tokens are stored in appropriate protected storage and linked to the right device record.
- [ ] Sign-out, remote revocation, inventory, and lost-device procedures exist.
- [ ] Tests cover phishing, wrong code entries, code guessing, rapid polling, transaction replay, and shared devices.

## 23. Key Takeaways

- The Device Authorization Grant lets UI-constrained devices request authorization via a browser on another device.
- `device_code` is the transaction secret the device uses to poll; `user_code` is the short code the user enters at the verification URI.
- Users must authenticate at the authorization server and clearly review the client, device, and scopes/resources before approving.
- Device-code phishing can occur right on the real verification domain if a victim enters an attacker-provided code.
- The authorization server must bind `user_code`, `device_code`, client, scopes, status, and user decision into a single transaction.
- Polling must obey `interval`; `slow_down` requires the client to increase the wait spacing.
- The Device Flow has no redirect callback like the Authorization Code Flow; never confuse `state`/PKCE of an authorization-code transaction with `device_code`.
- When using OIDC, the ID token must be verified; the access token is for the resource server.
- Shared devices require managing the active principal, sign-out, clearing local state, and remote revocation.
- Deleting local tokens does not automatically revoke stolen token copies; coordinate across the authorization server and resource server.

When implementing the Device Flow, ensure users are approving the exact request their device just created, on the right account, right client, and right permissions. Binding the transaction, authentication session, and device—combined with rate limits, TTLs, proper polling cadence, and revocation capabilities—keeps the sign-in experience convenient while preserving trust boundaries.
