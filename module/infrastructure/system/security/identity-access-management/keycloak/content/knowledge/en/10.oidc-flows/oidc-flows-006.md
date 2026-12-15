# Device Authorization Grant and Input-Constrained Device Contexts

A conference room display, TV, or command-line tool may require user login without being able to conveniently display a form and accept credentials. The Device Authorization Grant solves this by letting the user confirm on another device that has a browser, while the initial device waits for the result.

This flow does not require the user to type a password into the input-constrained device. In return, the system must properly bind both sides of the transaction, poll under control, and help the user recognize which device they are authorizing.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Identify scenarios suited to the Device Authorization Grant.
- Distinguish `device_code`, `user_code`, and verification URIs.
- Describe the initiation request, user confirmation step, and token retrieval step.
- Design proper polling with `authorization_pending`, `slow_down`, expiration, and denial.
- Configure client capability, scopes, and least privilege in Keycloak.
- Recognize risks of confirming the wrong device, phishing via codes or QR, and verification endpoint abuse.
- Manage tokens, logout, and user switching on shared devices.

This lesson focuses on Keycloak as an authorization server and general identity platform. Examples are independent of application language or framework. Check the deployed version and active features before using specific endpoints and options.

## 2. When Should It Be Used?

Suitable examples may include:

- A conference room display needing to show calendars authorized by an entitled person.
- A TV or media appliance needing account linking.
- A command-line tool without a convenient browser callback where the user can open a browser elsewhere.
- A device with a very limited keyboard that still has the necessary network connectivity.

It should not be chosen merely to avoid configuring a callback for a web app that supports Authorization Code with PKCE well.

### Does not replace machine identity in every situation

A device operating entirely autonomously under its own identity may need client credentials or an appropriate device identity model. The Device Authorization Grant is a user-involved flow to authorize per transaction.

If a display uses a departed employee's identity to run indefinitely, the identity lifecycle issue is not solved just because the initial login used device flow.

## 3. Two Devices, One Transaction

There are three main components:

```text
Initial device
  -> initiates and waits for token

User browser on another device
  -> logs in and confirms

Keycloak
  -> binds transaction, authenticates, and issues result
```

Example:

```mermaid
sequenceDiagram
    participant D as Conference room display
    participant K as Keycloak
    participant B as User browser
    D->>K: Device authorization request
    K-->>D: device_code, user_code, URI, expiration, interval
    D-->>B: Display URI and user_code or suitable QR
    loop Not finished, wait full polling interval
        D->>K: Exchange device_code at token endpoint
        K-->>D: authorization_pending
    end
    B->>K: Open URI, enter or verify code
    B->>K: Authenticate and confirm transaction
    D->>K: Next poll on schedule
    K-->>D: Tokens if transaction approved
```

The message from the display to the browser in the diagram represents the user reading, entering the code, or scanning the QR; it does not imply the device must have a direct network channel to the phone.

Tokens are returned to the initial device via the token endpoint after conditions complete. They are not delivered back to the device by having the user copy tokens from the browser.

## 4. How Do Device Code and User Code Differ?

| Data | Using party | Purpose and protection |
|---|---|---|
| `device_code` | Client on initial device | Used to poll and retrieve result; keep private within transaction |
| `user_code` | User and verification endpoint | Convenient code to bind transaction; time-limited and needs brute-force protection |
| `verification_uri` | User browser | Where the user opens to confirm |
| `verification_uri_complete` | User browser when provided | URI containing info to select transaction, often convenient for QR or link opening |
| `expires_in` | Client | Remaining validity duration of transaction per response |
| `interval` | Client | Minimum interval to throttle polling per protocol |

`device_code` is not a code to display in large letters on screen for the user to type. Do not put it in QR codes or logs when the protocol only calls for displaying the user code and verification URI.

`user_code` is also not a long-lived password or API-calling token. It has meaning only within the pending transaction on the server.

### Do not invent verification URLs

Use the URI returned by the trusted server, within the configured issuer scope. Do not append `device_code` to an application-guessed URL.

If `verification_uri_complete` is present, use it only per the server contract. Scanning a QR code should not cause the user to skip recognizing and confirming the transaction.

## 5. Client Configuration in Keycloak

Suppose client `meeting-room-screen` uses only device flow.

Determine:

- OIDC protocol.
- OAuth 2.0 Device Authorization Grant capability enabled per version.
- Whether the client can securely hold credentials or is a public client.
- Scopes, audiences, and API permissions actually required.
- Related authentication, consent, or confirmation policies.
- Whether other capabilities are needed.

If the client only uses device flow, do not automatically enable Standard Flow, Implicit Flow, Direct Access Grants, or service account "just in case" without a need.

### Public and confidential

Widely distributed devices or software generally cannot keep a shared secret confidential. Do not embed the same client secret in every installation and treat it as strong proof of individual device identity.

If a component can genuinely protect credentials and is designed as a confidential client, it must authenticate per its registered mechanism at required endpoints. Public examples in this lesson use a public client's `client_id` and do not fully depict confidential client calls.

Unique per-device identities, hardware key management, or device enrollment workflows are needs that may require a separate architectural layer.

## 6. Initiating the Transaction

On a Keycloak deployment supporting the corresponding endpoint, the device authorization path typically looks like:

```text
https://sso.example.internal/realms/company/protocol/openid-connect/auth/device
```

Prefer retrieving the endpoint from discovery of a trusted issuer when advertised and supported by the library. The base URL must reflect the actual public hostname and context path.

Illustrative request for a public client:

```http
POST /realms/company/protocol/openid-connect/auth/device
Content-Type: application/x-www-form-urlencoded

client_id=meeting-room-screen&scope=openid%20room-calendar
```

`room-calendar` is an example scope already linked and configured per need. A scope name does not grant calendar read permission on its own.

Illustrative response:

```json
{
  "device_code": "<random-value-for-client>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://sso.example.internal/realms/company/device",
  "verification_uri_complete": "https://sso.example.internal/realms/company/device?user_code=ABCD-EFGH",
  "expires_in": 600,
  "interval": 5
}
```

Codes, URIs, and durations in the example only illustrate structure. The client must use the actual values returned by the server, without assuming codes always share the same format or transactions always last 600 seconds.

### Device-side data

The device must hold `device_code`, start time, expiration, and polling schedule in memory or storage appropriate for the transaction lifecycle. Pending transactions need not be retained forever after cancellation or expiration.

If operational support info must be displayed, use an internal correlation ID instead of printing the full device code.

## 7. User Confirmation Experience

The device should display:

```text
Sign in to link this display

Open the organization's verification address on your phone or computer.
Enter code: ABCD-EFGH

The transaction will expire after the displayed time.
Confirm only if you are performing this action on this display.
```

You may add a QR code for the complete URI provided by the server. Still help the user identify the authentication source and corresponding code, especially when they might receive QR codes via other channels.

In the browser, the user authenticates with Keycloak per policy and confirms the relevant transaction. Already having an SSO session does not eliminate the need to recognize the right transaction.

### A valid code does not prove a trustworthy device

Another party can also initiate a valid transaction and persuade a user to enter that party's code. Therefore, "the code was accepted by Keycloak" does not prove the user intended to authorize the device physically in front of them.

Display text and the confirmation step must help reduce confusion. A device name self-declared by the client should not be treated as verified hardware identity proof.

## 8. Polling the Token Endpoint

While waiting for the user, the client calls the token endpoint with the device grant type:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

client_id=meeting-room-screen&grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<form-encoded-device-code>
```

For a confidential client, add client authentication per the registered mechanism. Do not move a client secret onto a device unable to keep secrets just to make this example work.

Points to distinguish:

- Token requests use `device_code`.
- Users use `user_code` on the verification page.
- This is not a standard Authorization Code request with `code` and a redirect URI.

### Polling interval

Respect `interval` from the response; if omitted, use the protocol-rule default implemented by the library. Do not send dozens of requests per second just so the screen updates faster.

Throttle both the initial poll and subsequent ones. The client should run a single polling loop per transaction with a cancellation mechanism, not spawn multiple workers concurrently polling the same device code.

## 9. Handling Polling Responses

| Response | Client behavior |
|---|---|
| `authorization_pending` | No final decision yet; continue after a valid wait interval |
| `slow_down` | Increase wait interval per protocol and keep the new throttle for subsequent polls |
| `access_denied` | Stop transaction; do not automatically turn into a new consent request |
| `expired_token` | Stop using the device code; create a new transaction via appropriate action |
| Client authentication error | Stop and check configuration or credentials; do not keep polling with the same error |
| Invalid code/grant error | Stop treating this as a normal pending transaction |
| Connection timeout | Reduce frequency per suitable backoff strategy while respecting expiration |
| Token issued | Stop polling immediately and proceed to token handling |

With `slow_down` in the Device Authorization Grant protocol, the polling interval must increase by 5 seconds over the interval currently used for that request and subsequent requests. Do not wait longer only once and then revert to the old speed.

If infrastructure returns rate limits or extra retry guidance, the client must honor them too. Do not let outer retry layers push the actual rate above the polling loop's wait interval.

### Schedule illustration

```text
Initial interval: 5 seconds
  -> authorization_pending: still wait at least this interval
  -> slow_down: increase to 10 seconds
  -> authorization_pending: continue with 10 seconds
  -> slow_down: increase further to 15 seconds
```

Numbers start from the example response. Do not hardcode 5 seconds for all servers and ignore the real `interval`.

## 10. Transaction Lifecycle Pseudocode

```text
transaction = startDeviceAuthorization()
nextInterval = transaction.protocolInterval

while transaction not expired and not canceled:
    wait nextInterval on safe schedule
    if expired or canceled:
        stop

    result = pollTokenEndpoint(transaction.deviceCode)

    if result is token:
        stop polling
        handle token per contract
        finish successfully

    if result is authorization_pending:
        continue

    if result is slow_down:
        nextInterval = nextInterval + 5 seconds
        continue

    if result is timeout:
        increase wait interval per suitable backoff
        continue if time remains

    if result is terminal error:
        end transaction and clean up temporary data

end due to expiration or cancellation
```

Pseudocode does not depict every HTTP, client authentication, and retry detail. Use a supported protocol library whenever possible.

Measure elapsed time using an appropriate mechanism so clock adjustments do not cause the client to poll forever. Client-side expiration stops the transaction cleanly for UX; the server remains authoritative on whether the device code is still valid.

## 11. An Issued Token Does Not Permit Every Operation

A successful response may include an access token and other fields per scope, flow, and policy. Do not assume every transaction issues a refresh token, ID token, or offline access.

If using OIDC with `openid` and the deployment supports ID tokens in this flow, verify the result per the corresponding protocol profile and library. Do not copy browser code flow `state`/`nonce` callback logic verbatim and treat it as standard device flow implementation.

The API receiving the access token still needs to check:

```text
Token source and validity
API audience
Required roles/scopes/permissions
Granted tenant, room, or specific resource
Related time and state conditions
```

For example, a conference room display should not read an employee's entire personal calendar just because that person linked the device. Scope data to the function—such as the approved room's calendar.

### Scope is not a permission assignment on its own

`room-calendar` only has meaning per scope configuration, mappers, and policy. A client requesting this scope does not thereby grant a new role to the user.

An authoritative source is needed to confirm who may link which display and which resources the device may access.

## 12. Risk of Tricking Users into Confirming Another Party's Code

An abuse pattern can be:

```text
Attacker initiates device flow on a client or device they control.
  -> receives that transaction's user_code
  -> sends the code or QR to the victim with plausible-looking instructions
  -> victim logs in and confirms
  -> attacker's device receives tokens per approved permissions
```

The attacker does not necessarily need the password. They can exploit a user mistakenly confirming a valid transaction.

Mitigations include:

- Only display and use codes from actions the user actively initiated on the expected device.
- Help the user match the code or transaction details across both screens.
- Use clear application names and minimal scopes.
- Provide clear confirmation messages about the authorization action.
- Restrict device flow capability to clients that genuinely need it.
- Monitor anomalies and provide a way to revoke device links.

Do not instruct users to enter any code received via email or message just because the confirmation page is the real Keycloak page.

## 13. QR Codes and Verification URIs

QR codes reduce typing but can be swapped or delivered over phishing channels. Users must recognize the right login source, and the system should not skip the confirmation step just because the URI already carries the user code.

The device must use URIs from the trusted configured issuer. Do not let a spoofed response from an untrusted server lead users to a password-harvesting page.

### Do not put the device code in QR codes

QR codes for this flow typically use `verification_uri_complete` when provided. `device_code` is data for the client to fetch the result, not public data for anyone to scan.

Restrict read access to logs, screenshots, and support data. Short-lived verification codes should not be retained long-term merely to count linking attempts.

## 14. Preventing Code Guessing and Resource Abuse

User codes need to be easy to type, so they cannot be treated as long secrets that skip brute-force controls. Verification endpoints need rate limiting and detection suited to the deployment.

Evaluate:

- Failed-attempt limits per transaction and appropriate source.
- Code lifetime.
- Behavior when many transactions are created in bulk.
- Polling from many devices or workers simultaneously.
- Traffic behind proxies and ability to detect a distributed source.
- Error UX that does not leak user data or create unnecessary probing vectors.

Do not apply naive rate limits so broadly that someone can easily lock out all transactions for an entire organization with a few requests. Test both abuse protection and availability.

Applications must clean up expired transactions and stop polling when users leave or cancel. Do not let an abandoned screen generate requests indefinitely.

## 15. Tokens and Shared Devices

A TV or conference room display may be used by multiple people. You need to define who owns the token, where it is stored, and when it must become invalid.

Common requirements include:

- Store tokens using device-appropriate protection or suitable backend architecture.
- Never display tokens, refresh tokens, or device codes in support UIs.
- Provide an unlink action that wipes local credentials.
- Prevent subsequent users from unintentionally accessing the previous user's private data.
- Handle cases where the authorizing user changes roles, loses membership, or deactivates their account.
- Maintain a device and owner inventory when business operations require centralized governance.

### Refresh and offline access

If refresh tokens or offline access are issued, the device may operate longer than the initial confirmation transaction. That capability must be chosen explicitly, not treated as a mandatory default of device flow.

Do not allow long-term access just to avoid re-linking a device if you lack a way to revoke access when the device is lost or ownership changes.

Logging out on the device, Keycloak sessions, and whether APIs accept old access tokens are related but distinct issues. Test actual revocation behavior per architecture.

## 16. Comparison with Other Flows

| Flow | Subject and experience | When to consider |
|---|---|---|
| Authorization Code with PKCE | User interacts via browser and suitable callback | Web, SPA, native apps capable of running the flow |
| Device Authorization Grant | User confirms on another device, client polls | Input-constrained devices or suitable environments |
| Client credentials | Service acts under its own identity | Machine-to-machine work requiring no user transaction confirmation |
| CIBA | Authentication via decoupled channel per supported mechanism | Architectures with matching authenticator systems and policies |
| Direct user credential collection | Client handles password per corresponding mechanism | Legacy integrations needing migration evaluation, not a default for devices |

Device flow is not an authorization code flow with renamed parameters. It has its own initiation step, user code, polling, and error conditions.

Nor does every "no keyboard" scenario require keeping a long-lived user identity on the device. Choose based on the subject and the data scope genuinely needed.

## 17. Observability and Operational Troubleshooting

Useful data may include:

```text
Client and environment
Internal transaction correlation ID
Time from initiation to completion
Poll count and actual interval
Outcome: success, denied, expired, canceled, or config error
Protocol error type handled
```

Do not log device codes, access tokens, refresh tokens, or client credentials. Also limit logging user codes and complete URIs while they could still be used in a live transaction.

### Some symptoms

| Symptom | What to check |
|---|---|
| Cannot initiate | Capability, client ID, client authentication, endpoint, and policy |
| User confirmed but device keeps waiting | Whether transaction/code matches, whether polling is running, network errors, or mishandled responses |
| Repeated `slow_down` | Actual wait interval, multiple workers, or overlapping retries |
| Codes expire frequently | Experience timing, user guidance, and how transactions are stopped/created |
| Has token but API rejects | Audience, roles, scopes, tenant, and token expiration |
| Device receives overly broad data | Scopes, mappers, permission sources, and API policy |
| User linked the wrong device | Confirmation UX, code/QR source, and potential transaction mix-up |

Do not arbitrarily extend code lifetimes and slash polling intervals to mask UX bugs. Find the root cause and preserve protocol constraints.

## 18. Pre-Deployment Verification Matrix

| Case | Outcome to confirm |
|---|---|
| Valid transaction, permitted user | Device receives rightly scoped token |
| Capability disabled | Device grant cannot be used outside contract |
| User has not confirmed yet | `authorization_pending`, client waits on schedule |
| Server returns `slow_down` | Wait interval increases and persists for subsequent polls |
| User denies | Stops transaction, stops attempting token retrieval |
| Code expires | Stops, does not reuse old code |
| Wrong user code | Does not bind to an unexpected transaction |
| Device sends user code instead of device code | Not treated as a valid token request |
| Confidential client wrong credential | Cannot obtain result under that client identity |
| Network timeout | Backoff and expiration respected, no stacked polling |
| Canceled on device | Polling stops and temporary data cleaned up |
| Two transactions displayed nearby | Users and clients do not mix up codes |
| QR from unexpected channel | Guidance flow helps catch non-user-initiated attempts |
| Valid token but wrong room/tenant | API rejects out-of-scope data |
| Device lost or unlinked | Process exists for remaining tokens, sessions, and credentials |

Test Keycloak, the device client, and the target API. A successful authentication event in Keycloak does not prove the device stored tokens properly or can only read approved data.

## 19. Common Mistakes

| Mistake | Correction |
|---|---|
| Showing device code to the user | Show user code and URI per response |
| Treating every device with an embedded secret as confidential | Evaluate secret-keeping ability and per-device identity |
| Polling as fast as possible | Respect interval, `slow_down`, and backoff |
| Treating every error as pending | Distinguish terminal errors, config errors, and network errors |
| Confirming a real Keycloak page is always safe | User must confirm the exact transaction they initiated |
| QR replaces all identity checks | Keep trusted sources and proper confirmation steps |
| Having a scope automatically grants permissions | Check role sources, mappers, audience, and API |
| Device flow always issues long-lived tokens | Decide refresh/offline access separately |
| Unplugging the display revokes all access | Handle tokens, sessions, and local data via actual mechanisms |
| Using device flow for all background services | Choose machine or user identity per business need |

## 20. Self-Assessment Questions

1. Why must `device_code` and `user_code` have different purposes and protections?
2. Which device receives the token and via which endpoint?
3. When receiving `authorization_pending`, may the client shorten its wait interval?
4. How does `slow_down` change subsequent polling attempts?
5. Why can a valid verification URL still appear in a user-tricking scenario?
6. What secret usage pattern must a device public client avoid?
7. What mechanisms does a shared display need when switching users or when lost?
8. When a token is issued but the API reports insufficient permissions, what should be checked besides the device grant?
9. When should client credentials be considered instead of device flow?
10. Why should offline access not be treated as a mandatory part of the device linking experience?

The Device Authorization Grant moves credential entry to a more suitable browser while maintaining a transaction for the initial device to receive the result. For the flow to be sound, restrict clients and scopes, help users recognize the right transaction, poll per protocol, and manage tokens across the device lifecycle. Those conditions matter just as much as obtaining the token.