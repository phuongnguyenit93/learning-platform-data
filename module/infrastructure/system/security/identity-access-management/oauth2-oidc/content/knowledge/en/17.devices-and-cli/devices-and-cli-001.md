# Device Authorization Grant and Input-Constrained Device Scenarios

The Device Authorization Grant is an OAuth 2.0 flow for devices that can display information but have difficulty accepting input or cannot conveniently open a browser, such as TVs, IoT devices, gaming consoles, and certain command-line interface (CLI) tools. The device initiates an authorization request and displays a verification URI along with a short user code; the user uses a phone or another computer to sign in, enter the code, and approve permissions. Meanwhile, the device waits by polling the token endpoint at a specified interval.

This flow is defined in RFC 8628. It solves the user experience challenge on input-constrained devices without requiring users to type passwords directly into a TV or small device. It is essential to distinguish `device_code`—held by the device for polling—from `user_code`—displayed for the user to enter on a secondary device. These two codes serve different roles and have different sensitivity levels; the client must protect them, enforce a timeout, and handle approval or denial states properly.

## 1. When to Use the Device Authorization Grant?

This flow is suitable when a device needs access to protected resources but lacks a good experience for entering credentials. Examples:

- **Smart TVs:** the user wants to sign in to a video streaming app, but entering an email and password with a remote control is cumbersome.
- **Streaming devices or gaming consoles:** the device displays a code; the user uses a phone to confirm.
- **CLIs:** a command-line tool running on a server or terminal without a convenient interactive browser; the user authenticates on another device.
- **IoT devices:** small screens or limited keypads, yet requiring user authorization to access a service.

Do not choose this flow simply because it seems easy to implement. If an application can securely and conveniently use the Authorization Code Flow with PKCE via a system browser, consider that flow instead. The Device Authorization Grant is intended for situations where the device cannot conveniently or feasibly complete direct interactive authentication.

This is an OAuth 2.0 flow for obtaining access authorization. If the client requests the `openid` scope and the OP supports the OIDC Device Authorization Flow, the token response may include an ID token; the client must verify the ID token according to OIDC rules before using it. An access token is used to call APIs, whereas an ID token is used by the client to verify authentication results; do not use an ID token in place of an access token.

## 2. Components and Codes in the Flow

| Component | Who creates or holds it? | Role | Required level of protection |
|---|---|---|---|
| `device_code` | Issued by the authorization server; held by the device. | Represents the pending authorization request; the device sends this code when polling the token endpoint. | Sensitive secret. Do not display to the user, write to logs, or include in URLs. |
| `user_code` | Issued by the authorization server; displayed by the device and entered by the user. | Matches the confirmation action in the browser with the device's request. | Must be protected against leakage and guessing; short lifetime, rate-limited retries. |
| `verification_uri` | Returned by the authorization server. | Official page where the user signs in and enters the user code. | Display accurately, use HTTPS, and never replace with an arbitrary URL. |
| `verification_uri_complete` | Optionally returned by the authorization server. | Verification URI that already includes the user code, convenient for opening via QR code or link. | Treat as containing the user code; do not send to unexpected domains or write to logs. |
| `interval` | Optionally returned by the authorization server. | Minimum interval between token endpoint polling requests, in seconds. | The client must obey it; if omitted, the RFC default is 5 seconds. |
| `expires_in` | Returned by the authorization server. | Lifetime of the device request, in seconds. | The client must stop upon expiration; never poll indefinitely. |

`device_code` and `user_code` are not interchangeable. `device_code` is the value the device sends to the token endpoint; `user_code` is the short code the user enters on the verification page. Never ask the user to enter `device_code`, and never send `user_code` as a credential to the token endpoint.

## 3. Sequence of the Device Authorization Grant

The flow consists of two concurrent branches: the user authenticates and consents on a secondary device, while the original device polls to learn when the request completes.

```mermaid
sequenceDiagram
    participant D as TV / CLI / Device
    participant AS as Authorization Server
    participant U as Phone / Browser
    D->>AS: Device authorization request (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>D: Display URL and user_code / QR
    U->>AS: Open verification_uri, sign in
    U->>AS: Enter user_code and review request
    AS-->>U: Display client, scope, and consent
    U->>AS: Approve or deny
    loop Poll per interval until completed/expired
        D->>AS: Poll token endpoint with device_code
        alt Decision pending
            AS-->>D: authorization_pending
        else Polling too fast
            AS-->>D: slow_down
        else Approved
            AS-->>D: access_token (and other tokens if issued)
        else Denied or expired
            AS-->>D: access_denied or expired_token
        end
    end
```

The initiating device does not need to open a browser or receive a redirect callback. The user performs sign-in in the user-agent of the secondary device; the initiating device merely waits for the result via the token endpoint.

## 4. Sending the Device Authorization Request

The client calls the device authorization endpoint published by the authorization server. The exact endpoint is specified by provider metadata or configuration; do not infer the URL from a domain entered by the user.

Example request:

```http
POST /device_authorization HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

client_id=tv-app&
scope=openid%20profile%20video.read
```

A confidential client must also authenticate using its registered method. A public client such as a widely distributed TV app must not embed a shared client secret; it uses `client_id` and relies on binding `device_code` to the client's request. The Device Authorization Grant does not turn a public client into a confidential client.

Example response:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://id.example.com/activate",
  "verification_uri_complete": "https://id.example.com/activate?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

These values are illustrative. The client must validate the response structure and data types, use the exact URI returned by the authorization server, start the expiration timer, and schedule polling according to the interval. If `verification_uri_complete` is not returned, display `verification_uri` alongside `user_code` for manual entry.

### Displaying Information to the User

The device screen should display:

- The official verification URL, readable and using HTTPS.
- The user code formatted for easy entry, avoiding ambiguous characters.
- The expiration time or a notice that the code will expire after a period.
- Instructions telling the user to enter the code only if they just initiated sign-in on this device.
- A way to cancel or restart if the code expires.

Do not ask the user to enter a password directly into the TV/CLI/IoT device. Do not replace `verification_uri` with a shortened URL or a domain not belonging to the OP without a clear trust and verification process.

## 5. Polling the Token Endpoint and Handling States

The device sends requests to the token endpoint using the Device Authorization Grant's dedicated grant type:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=DEVICE_CODE_SECRET_VALUE&
client_id=tv-app
```

Confidential clients must authenticate at the token endpoint using their registered authentication method. Public clients must not send dummy secrets or secrets embedded in the application. All requests must go over TLS.

The client must obey the polling interval:

- If the authorization server returns `interval`, do not poll faster than that interval.
- If `interval` is not returned, RFC 8628 specifies that the client defaults to waiting at least 5 seconds between polls.
- When receiving `authorization_pending`, continue waiting for the interval and poll again.
- When receiving `slow_down`, increase the wait interval by at least 5 seconds for subsequent polls; do not decrease it again within the same transaction.
- When receiving `access_denied`, stop polling and notify that the user denied the request.
- When receiving `expired_token`, stop polling; require the device to initiate a new transaction if the user still wants to proceed.

Do not poll continuously in a tight loop, do not spawn multiple polling workers for the same device code, and do not continue after the transaction has ended. Transient network errors should be handled with bounded backoff while still respecting `expires_in` and the interval. Once expired, the client must stop even if no decision has been received.

Logic example:

```text
interval = response.interval if present else 5 seconds
deadline = now + response.expires_in

while now < deadline:
    wait(interval)
    result = poll_token_endpoint(device_code)

    if result is success:
        store_tokens_securely(result)
        stop
    if result.error == "authorization_pending":
        continue
    if result.error == "slow_down":
        interval = interval + 5 seconds
        continue
    if result.error in ["access_denied", "expired_token"]:
        show_terminal_result(result.error)
        stop
    handle_other_error_with_bounded_backoff()

show_expired_message()
```

This is illustrative pseudocode. The client should compute the deadline using a monotonic clock if supported by the platform so system clock changes do not skew the timer. Never include `device_code` in logs when recording polling errors.

## 6. Consent and Confirming the Right Device

Users may enter a user code without realizing which device originated the request. This is a critical risk area in the Device Authorization Grant. An attacker can initiate a transaction on their own device and trick a victim into entering the user code on the verification page; if the victim approves, the attacker's device can receive tokens.

The authorization server should help the user identify the request before approving:

- Display the registered client name, icon, or verified publisher information.
- Describe requested permissions/scopes in plain language.
- Inform the user that this is a request to link a device or application session.
- Require explicit confirmation before granting permissions, especially for sensitive scopes.
- Enforce consent according to policy, record the decision, and allow grant revocation when appropriate.

The client should display an application name consistent with its client registration and avoid misleading the user into thinking the user code is a standard OP sign-in step. Users should only enter a code when they have just initiated sign-in on the device they are holding/using and recognize the requesting application.

Consent should not be bundled into a single blanket approval button for unnecessary permissions. Request minimal scopes; if the user denies, stop the transaction and do not repeatedly prompt to pressure the user.

## 7. Security Risks and Mitigations

| Risk | Exploitation or consequence | Mitigation |
|---|---|---|
| User code phishing | Attacker tricks user into entering a code for the attacker's device. | Display client and scopes clearly on the consent page; instruct users to enter only codes they just requested. |
| User code guessing | Attacker tries multiple codes on the verification page. | Sufficiently random user codes, short lifetime, rate limiting, lockout/throttling on failed attempts, and anomaly monitoring. |
| `device_code` leakage | Another party obtains the polling code and may try to exchange it for tokens on the pending transaction. | Keep code in secure memory/storage, TLS, no logging, time-limited, and bound to the client. |
| `user_code` leakage | Someone else may enter the code before the device owner or trick a user into misapproving. | Do not share codes publicly, short lifetime, rate limiting, and verify client/scope info. |
| Polling too fast | Generates heavy load or causes denial of service on the token endpoint. | Obey `interval`, handle `slow_down`, apply backoff, and run only one poller per transaction. |
| Fake QR code or fake URI | User is directed to a spoofed verification page. | Use exact `verification_uri` from a trusted OP, display domain clearly, use HTTPS, and avoid uncontrolled URL shorteners. |
| Insecure token storage | Tokens are extracted from logs, config files, or device storage. | Secure storage, least-privilege access, appropriate encryption, rotation/revocation, and deletion on logout. |
| Overly long transaction lifetime | Code is used after the user no longer intends to sign in. | Short `expires_in` per policy, stop polling on expiration, and never reuse codes. |

The authorization server must rate-limit device code creation, cap pending requests per client/IP or appropriate identity, prevent user code enumeration/guessing, and ensure each request only transitions through valid states. Do not use an overly short or predictable user code, and do not allow unlimited invalid attempts.

## 8. Applying to TV, CLI, and IoT Devices

### Smart TVs and Entertainment Devices

The device displays a large, readable URL and user code; it may display a QR code opening `verification_uri_complete`. The screen should clearly state the application name and remaining time. After authorization is granted, the TV stores tokens using the platform's protected storage mechanism if available; do not write tokens to diagnostic logs or world-readable configuration files.

### CLI

A CLI can print the URL and user code in the terminal and instruct the user to open a browser on the same machine or another device. Do not pass `device_code` via command-line arguments, shell history, or terminal output. The CLI should provide a cancel command/flow, display the expiration time, stop polling on time, and store tokens in the OS credential store if available. On shared servers, do not store tokens in a home directory with broad read permissions.

### IoT and Resource-Constrained Devices

IoT devices may have a small screen or no screen at all. If they cannot display a user code, the design needs another secure interaction channel, such as an authenticated management app that can display device requests and support confirmation. Do not transmit user codes over unauthenticated channels or auto-approve simply because a device is connected to the network.

Devices should store tokens in a secure element, TPM, or protected storage when hardware supports it. If protective hardware is absent, reduce privileges, shorten token lifetimes, limit stored data, and provide device revocation from the administration account.

## 9. Token Response and Post-Grant Lifecycle

When the user approves, the token endpoint may return an access token, lifetime, scope, and optionally a refresh token. If the request included the `openid` scope and the OP supports OIDC, the response may also contain an ID token.

Example:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_VALUE",
  "scope": "openid profile video.read",
  "id_token": "ID_TOKEN_VALUE"
}
```

The actual response depends on the grant, client registration, and OP policy. The client must only use the scopes actually granted; do not assume all requested scopes were approved. If an ID token is present, the client verifies its signature, issuer, audience, expiration, and nonce if applicable before using claims to establish a session or display identity.

The access token is sent to the resource server matching the granted audience and permissions. Refresh tokens must be protected as high-value credentials; comply with rotation, expiration, and reuse detection if supported by the OP. When the user signs out or unlinks the device, the application must end the local session, delete tokens from the device, and call the revocation endpoint when required by policy. Do not treat deleting tokens on the device as revoking tokens at the authorization server.

## 10. Implementation Checklist

Before deploying the Device Authorization Grant, verify:

1. The device genuinely has input constraints or lacks a convenient user-agent; the chosen flow fits both the UX and threat model.
2. The client calls the correct device authorization endpoint from trusted metadata/configuration over TLS.
3. `device_code` and `user_code` are kept distinct; device code is never displayed or logged, and user code has an expiration and retry limits.
4. `verification_uri` is displayed accurately; QR codes only use the complete URI returned by a trusted OP.
5. The verification screen clearly displays the client and scopes, requiring meaningful consent/confirmation.
6. The client polls per `interval` or the 5-second default; handles `authorization_pending`, `slow_down`, `access_denied`, `expired_token`, and bounded network errors.
7. Polling stops upon success, denial, or expiration; no tight loops or duplicate pollers exist.
8. Public clients do not embed client secrets; confidential clients authenticate via their registered method.
9. Tokens are stored securely according to platform capabilities; never exposed in terminal history, logs, URLs, or unprotected files.
10. Scopes follow least privilege; the client checks actually granted scopes and verifies the ID token if using OIDC.
11. Mechanisms exist to cancel requests, sign out, delete tokens, and revoke grants/devices when needed.
12. Tests cover user code phishing, repeated incorrect entries, overly fast polling, expired codes, user denial, token rotation, and lost devices.

The Device Authorization Grant enables input-constrained devices to obtain access authorization without directly collecting passwords. The device holds `device_code` for polling, the user uses `user_code` on a trusted user-agent to confirm, and the authorization server controls consent, expiration, and polling rate. When codes are protected, users correctly identify the client, and tokens follow proper lifecycle management, this flow can securely support TVs, CLIs, and IoT devices.
