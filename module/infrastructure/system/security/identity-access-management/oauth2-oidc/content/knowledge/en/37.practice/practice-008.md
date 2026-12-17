# Trying Device Authorization for a Command-Line Application

## 1. Objectives and Context

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization code, PKCE, scope, access token, ID token, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson practices the **Device Authorization Grant** per RFC 8628 for a command-line application (CLI). The CLI initiates a request at the authorization server, displays a short code for the user to enter on a browser or another device, and then polls the token endpoint at a server-permitted interval. The user completes login and grants permission on the browser; the CLI receives tokens once the authorization server confirms the transaction.

This flow is suitable when a device or CLI environment struggles with credential entry or cannot easily open a full authentication UI. The CLI can launch the system browser if available, while the user can still use another device to visit the verification URI and enter the user code.

After this lesson, learners can:

- Explain the roles of `device_code`, `user_code`, `verification_uri`, and `verification_uri_complete`.
- Locate the Device Authorization endpoint from trusted authorization server metadata.
- Send a Device Authorization Request and parse the response.
- Safely display the user code, instruct opening a browser, and await authentication.
- Poll the token endpoint using the exact Device Authorization Grant URN.
- Handle `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- Respect the polling interval and stop at the right time.
- Protect the CLI against phishing, brute force, device code leakage, and polling abuse.
- Test success, denial, expiration, network errors, and concurrency scenarios.

The scope is general OAuth/OIDC protocols, independent of language or framework. Examples use HTTP and pseudocode so they apply to CLIs written in any technology. Do not rely on Java, Spring, or Spring Security-specific instructions.

## 2. What Problem Does the Device Authorization Grant Solve?

A CLI or input-constrained device generally should not ask users to type account passwords directly into the terminal. Doing so forces the application to handle user credentials, makes MFA/passkeys difficult to support, and encourages spoofed login prompts.

The Device Authorization Grant separates two roles:

- **Device/CLI:** requests authorization, displays the code, polls the token endpoint.
- **Browser or UI-capable device:** user logs in at the authorization server, enters the code, and reviews client info/permissions before approving.

The CLI never receives the user's password. The authorization server binds the browser approval action to the transaction initiated by the CLI.

Example: a deployment tool running in a terminal needs to access the user's cloud resources. The CLI displays a verification address and a short code. The user opens a browser already logged into their cloud account, confirms the right application and requested permissions, and approves. The CLI receives the token once the authorization server finishes.

The Device Authorization Grant is not a default replacement for the Authorization Code Flow. If an application can appropriately use a browser-based Authorization Code Flow with an external user-agent and PKCE, prefer that flow. The device flow is meant for constrained devices or limited input experiences.

## 3. Components and Terminology

| Component | Role |
|---|---|
| Device/client | CLI or device initiating the authorization request |
| Authorization Server (AS) | Generates codes, authenticates users, handles consent, and issues tokens |
| Verification URI | HTTPS address for the user to open in a browser and enter the code |
| User code | Short, easy-to-type code linking the device transaction with the browser action |
| Device code | Longer, unpredictable credential used to poll the token endpoint |
| Token endpoint | Receives Device Authorization Grant requests and returns tokens once approved |
| Resource Server | API receiving the access token and verifying permissions |

The two codes serve different purposes:

- `user_code` is displayed to the user and entered on the verification page. It is not an access token.
- `device_code` is kept secret by the CLI and sent to the token endpoint. Never display, log, or share this code.

Do not swap the two values. If the CLI sends the user code to the token endpoint or prints the device code in the terminal, the design is broken.

## 4. Overall Diagram

    CLI / Device                 Authorization Server
         |                                |
         | 1. Device Authorization Request
         |-------------------------------->
         |                                |
         | 2. device_code, user_code,     |
         |    verification_uri, expiry   |
         |<--------------------------------
         |
         | 3. Display URI + user_code
         |    (optionally open browser)
         v
       User ----------------------> Browser
                                      |
                                      | 4. Open verification_uri,
                                      |    enter user_code
                                      v
                              Authorization Server
                                      |
                                      | 5. Login, consent,
                                      |    approve/deny
                                      |
         CLI                              |
          |                               |
          | 6. Poll token endpoint        |
          |    with device_code           |
          |------------------------------>|
          |                               |
          | 7. authorization_pending       |
          |<------------------------------|
          |                               |
          | ... poll at proper interval ...|
          |                               |
          | 8. access_token (+ refresh)   |
          |<------------------------------|
          |
          | 9. Call Resource Server with access token
          v
     Resource Server

The CLI does not need to know the user's password, OTP, or passkey. The browser communicates directly with the authorization server.

## 5. Prerequisites Before Practicing

Prepare a test authorization server that supports the Device Authorization Grant and a client registration for the CLI.

Required information:

- Verified and trusted issuer configuration.
- Device Authorization endpoint.
- Token endpoint.
- Client ID.
- Scopes allowed to be requested.
- Client authentication method if the client is confidential.
- Resource/audience if required by the authorization server.
- Redirect/verification URI per provider configuration.

For a CLI distributed to end users, the client is typically a **public client** because a shared client secret cannot be kept secret inside a binary. Do not embed a client secret in executables, packages, images, or installation scripts.

If the CLI runs in a controlled server environment capable of protecting credentials securely, the authorization server may register it as a confidential client with an appropriate authentication method. Follow the actual registration; do not assume the client type.

### 5.1. Discovery and Endpoints

If the authorization server publishes OAuth Authorization Server or OpenID Provider Configuration metadata, inspect the `device_authorization_endpoint` and `token_endpoint` fields.

Before using:

1. Fetch metadata from a pre-configured, trusted issuer.
2. Verify `issuer` in the metadata matches the expected issuer.
3. Verify endpoints use HTTPS.
4. Verify metadata is retrieved over an authenticated connection and untampered.
5. Do not take issuers or endpoints from user input during verification.

Do not guess endpoints by concatenating URL strings or hard-coding a generic path across all providers.

## 6. Step 1 — Send the Device Authorization Request

The CLI sends an HTTP POST to `device_authorization_endpoint`. The request typically includes `client_id` and required `scope`. If the authorization server requires `resource` or extension parameters, send them according to provider documentation and policy.

Example:

    POST /oauth2/device_authorization HTTP/1.1
    Host: as.example.test
    Content-Type: application/x-www-form-urlencoded

    client_id=cli-example
    &scope=openid%20profile%20projects.read

This is an illustrative request. Exact endpoints, resource parameters, client authentication, and scopes depend on the authorization server.

### 6.1. Scope Selection Principles

Request only permissions needed for the action the user is performing:

- `openid` if the CLI needs OIDC user authentication.
- `profile` if provider-supported profile claims are needed.
- `projects.read` if the CLI needs to read projects.
- Do not request write or administrative permissions if the current operation only reads.
- Do not request `offline_access` if the CLI does not need continued access when the user is absent and the provider might issue a refresh token for that scope.

The device flow does not manufacture permissions. The user and authorization server policy still govern the actual scopes granted.

### 6.2. Client Authentication

A public client sends its client ID as required by the protocol and does not use an embedded client secret in the CLI. A confidential client authenticates using its registered method at the endpoint.

Do not try multiple client secrets or authentication methods sequentially when a request fails. Check the client configuration and issued metadata.

## 7. Step 2 — Read the Device Authorization Response

A successful response is typically JSON with the following fields:

| Field | Meaning |
|---|---|
| `device_code` | Secret, unpredictable code used in token requests |
| `user_code` | Short code for the user to enter on the verification page |
| `verification_uri` | URI the user needs to open |
| `verification_uri_complete` | Optional URI already containing verification code info to reduce typing |
| `expires_in` | Transaction validity period, in seconds |
| `interval` | Minimum interval between polls, in seconds |

Illustrative response example:

    {
      "device_code": "DEVICE_CODE_SECRET_VALUE",
      "user_code": "ABCD-EFGH",
      "verification_uri": "https://login.example.test/device",
      "verification_uri_complete": "https://login.example.test/device?user_code=ABCD-EFGH",
      "expires_in": 600,
      "interval": 5
    }

Do not use these illustrative values as real credentials. In practice, the client must parse the JSON response, validate data types, and handle errors before continuing.

### 7.1. Handling the Interval

If the response includes `interval`, the CLI must wait at least that duration before each poll per RFC 8628 rules. If the server does not return `interval`, the client defaults to 5 seconds.

Do not poll continuously without delay to "see if the user is done yet." Polling too fast loads the authorization server and may trigger `slow_down`.

### 7.2. Calculating Expiration

Calculate the expiration deadline based on response receipt time plus `expires_in`. Use a monotonic clock for in-process timers if supported by the platform, avoiding system clock adjustments that could extend the transaction unexpectedly.

When expired, the CLI must stop polling and prompt the user to start a new transaction. Never reuse an old device code.

## 8. Step 3 — Display Instructions to the User

The CLI should display at a minimum:

    Open browser at:
      https://login.example.test/device

    Enter code:
      ABCD-EFGH

    Waiting for your confirmation...

Information must be readable and easy to copy without sending codes to logs or telemetry. If possible, the CLI can open the default browser and navigate the user to the verification URI.

### 8.1. `verification_uri_complete`

If the server returns `verification_uri_complete`, the client may provide a button to open the browser or a QR code containing the complete URI. This reduces user code typing errors, though the URI may contain the sensitive verification code.

When displaying a QR code or opening the complete URI:

- Use only the exact HTTPS URI from the trusted authorization server.
- Do not send URIs containing user codes to analytics, telemetry, or URL shorteners.
- Do not write the full URI to logs.
- Still display the domain clearly so the user recognizes where they are logging in.
- Do not alter the domain or append query parameters not provided by the server.

If `verification_uri_complete` is absent, display `verification_uri` and `user_code` separately.

### 8.2. Never Display `device_code`

`device_code` is intended strictly for the client and token endpoint. If a user, log, or another process obtains it, they can attempt to complete the transaction on behalf of the CLI.

Keep the device code in memory or appropriately protected temporary storage. Erase it upon completion, denial, expiration, or cancellation of the transaction.

## 9. Step 4 — User Verifies and Approves in the Browser

The user opens the verification URI on a browser or device capable of secure login, enters the user code if prompted, and completes the steps at the authorization server:

1. Verify domain and HTTPS connection.
2. Log in using a method supported by the authorization server.
3. Complete MFA/passkey or step-up if required by policy.
4. Check the name of the application/client requesting permissions.
5. Read the scopes and permission descriptions.
6. Approve or deny.

The authorization server links the user code to the device authorization transaction. When the user approves, the server marks the transaction approved so the CLI can receive tokens on the next poll.

Users must never type passwords into a terminal or pass OTPs/passkeys to a CLI. If a CLI requests such information, stop and verify the application.

## 10. Step 5 — Poll the Token Endpoint

The CLI sends requests to the token endpoint using the Device Authorization Grant type:

`urn:ietf:params:oauth:grant-type:device_code`

Example:

    POST /oauth2/token HTTP/1.1
    Host: as.example.test
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code
    &device_code=DEVICE_CODE_SECRET_VALUE
    &client_id=cli-example

This is the token request. Do not send `user_code` here. For public clients, send the client ID per RFC/provider requirements. Confidential clients authenticate according to their registered method.

The CLI begins polling after the received interval (or 5 seconds if the response omitted `interval`). Every poll must obey the current interval and `expires_in` deadline.

### 10.1. Polling Loop

Pseudocode:

    response = request_device_authorization()
    device_code = response.device_code
    user_code = response.user_code
    interval = response.interval ?? 5 seconds
    deadline = monotonic_now() + response.expires_in

    display(response.verification_uri, user_code)
    optionally_open_browser(response.verification_uri_complete)

    while monotonic_now() < deadline:
        wait(interval)

        result = poll_token_endpoint(device_code)

        if result is success:
            store_tokens_securely(result)
            erase(device_code)
            break

        if result.error == "authorization_pending":
            continue

        if result.error == "slow_down":
            interval = interval + 5 seconds
            continue

        if result.error == "access_denied":
            stop_and_report_denied()
            erase(device_code)
            break

        if result.error == "expired_token":
            stop_and_request_new_device_flow()
            erase(device_code)
            break

        handle_other_error_with_bounded_retry()

Do not use an unbounded polling loop. Do not run multiple polling loops for the same device code.

## 11. Handling Mandatory Polling Errors

The Device Authorization Grant defines specific errors that the client must understand:

| Error | Meaning | CLI Behavior |
|---|---|---|
| `authorization_pending` | User has not yet completed authorization | Wait `interval` then poll again |
| `slow_down` | Client is polling too fast or needs to reduce frequency | Increase `interval` by at least 5 seconds for subsequent polls |
| `access_denied` | User or authorization server denied the request | Stop immediately, erase device code, and report denial |
| `expired_token` | Device code has expired | Stop, erase device code, and start a new flow if user requests |

### 11.1. `authorization_pending`

This is a normal waiting state, not a critical error. The user may still be typing the code, logging in, completing MFA, or reviewing consent.

The CLI should not display an error warning on every `authorization_pending`. It can display a "Waiting for confirmation" status and update remaining time.

### 11.2. `slow_down`

Upon receiving `slow_down`, increase the current interval by at least 5 seconds and apply the new interval to all subsequent polls in that transaction.

For example, if the initial interval is 5 seconds, after `slow_down` it becomes at least 10 seconds; if `slow_down` is received again, increase by at least another 5 seconds.

Do not reduce the interval back to the initial value within the same transaction. Do not spawn parallel polling requests to compensate for the wait time.

### 11.3. `access_denied`

Stop polling. Do not ask the user to re-enter the old user code, do not automatically loop starting new transactions, and do not interpret denial as a network error.

If the user wants to retry, initiate a fresh Device Authorization Request and display a new code.

### 11.4. `expired_token`

The transaction has expired. Stop polling even if the CLI process remains alive. Clear the device code and user code from temporary state; if the user still wishes to proceed, start a new transaction.

### 11.5. Other OAuth Errors and Network Errors

Errors such as `invalid_client`, `unauthorized_client`, `unsupported_grant_type`, `invalid_scope`, or `invalid_request` usually indicate invalid configuration or malformed requests. Do not treat them as `authorization_pending`.

For timeouts, dropped connections, or `5xx`, apply bounded retries with backoff for transient errors. You must still respect the polling interval, deadline, and avoid concurrent requests. If you do not know whether the server processed the request, do not increase polling frequency to compensate.

## 12. Step 6 — Handle the Token Response

When the user approves and the authorization server completes the transaction, the token endpoint returns an OAuth token response.

It may include:

- `access_token`: used to call resource servers.
- `token_type`: typically `Bearer` if the provider issues that token type.
- `expires_in`: access token lifetime.
- `refresh_token`: depending on client, scope, and policy.
- `scope`: actual granted scopes if returned.
- `id_token`: may appear when the client executes an OIDC request with `openid` and the flow/provider supports it.

Do not assume every response contains a refresh token or ID token. Inspect the response per actual profile and policy.

### 12.1. Storing Tokens Safely

The CLI should:

- Store tokens only if functionality requires use after the process exits.
- Prefer OS secure storage or an appropriate secret store.
- Restrict credential file permissions if file storage is unavoidable.
- Encrypt stored data with an appropriately protected key.
- Never store tokens in source code, shell history, command-line arguments, environment dumps, or logs.
- Delete credentials on logout or when the user disconnects.

If the CLI only executes a short task, keeping the access token in memory and letting the process exit after completion reduces long-lived persisted credentials.

### 12.2. Distinguishing Access Token and ID Token

The access token is for the resource server and sent in the `Authorization` header per token type.

The ID token is an OIDC authentication assertion for the client. If the CLI uses OIDC to authenticate the user, it must verify the ID token for issuer, audience, signature, time, and nonce when required by flow/profile. Never send an ID token to an API as an access token.

## 13. Calling the Resource Server After Receiving the Token

Example request:

    GET /api/projects HTTP/1.1
    Host: api.example.test
    Authorization: Bearer ACCESS_TOKEN

The resource server must verify the token according to its type and active profile:

- Signature/issuer/audience/expiration if a JWT access token.
- Introspection or state verification mechanism if an opaque token.
- Scope or permissions matching the operation.
- Business permissions of the subject for the specific resource.

Do not assume that entering a user code grants the CLI full access. Final permissions depend on the actual issued token and the API's authorization policy.

## 14. Defending Against Phishing and Application Spoofing

The device flow carries a specific phishing risk: an attacker can persuade a user to enter an attacker-generated user code into the genuine verification page. Once the user approves, the attacker can complete their own transaction.

Countermeasures:

- The CLI displays the exact domain of the verification URI.
- The browser logs in only on the trusted authorization server domain.
- The verification page displays the requesting client/publisher name and requested permissions.
- The user checks whether the application matches the CLI they just launched.
- Never ask users to read codes aloud to support staff over chat/phone.
- Never ask users to enter codes on websites not belonging to the authorization server.
- Warn users not to approve requests they did not initiate themselves.
- The authorization server enforces rate limits, sufficient code entropy, and short lifetimes.

If a user code arrives in a message or call from someone else, the user must not enter that code. Launch the CLI themselves and use only the code shown by their current CLI session.

## 15. Protecting User Code and Device Code

The two codes require different protections:

| Code | Who Needs to Know? | Protection |
|---|---|---|
| `user_code` | User and authorization server | Display only as long as needed; do not log; do not reuse after expiry |
| `device_code` | CLI and authorization server | Keep secret; do not display; do not log; erase upon completion |

The authorization server should protect the verification endpoint against brute force with rate limiting, short lifetimes, sufficiently unpredictable codes, attempt limits, and anomaly detection.

The client cannot replace these server-side controls, but must avoid sending the user code to unnecessary places and prevent the device code from leaking out of the process.

## 16. Polling Abuse and System Load

Polling generates repeated requests to the token endpoint. If thousands of CLIs poll too aggressively, the authorization server can be overwhelmed.

The client needs to:

- Obey `interval` or default to 5 seconds.
- Increase `interval` upon receiving `slow_down`.
- Have only one in-flight polling request per device code.
- Stop at the deadline.
- Stop immediately upon any terminal outcome.
- Use bounded backoff for transient network errors.
- Not infinitely restart the flow when the server rejects.

The authorization server needs to:

- Rate limit by client, device transaction, and appropriate source.
- Limit concurrent device authorization transactions.
- Expire codes and purge stale state.
- Monitor polling rates and error rates.
- Detect clients violating intervals.

Do not use short polling intervals as a way to reduce latency. User time spent completing login/consent is typically far longer than the polling period.

## 17. Cancellation and CLI Lifecycle

The user may press Ctrl+C, close the terminal, or cancel the operation before authentication finishes.

Upon cancellation:

1. Stop the polling loop.
2. Cancel any in-flight network request if supported by the HTTP library.
3. Erase `device_code` and `user_code` from temporary state.
4. Do not save tokens if no valid token response has arrived.
5. Indicate that the transaction was cancelled on the CLI side.

The authorization server may keep the device authorization transaction active until expiration if there is no separate cancellation endpoint. The CLI should not assume Ctrl+C revoked the server-side transaction.

If the provider offers a dedicated cancellation mechanism, use it only as documented. Otherwise, let the transaction expire and stop polling.

## 18. Testing the Happy Path

Scenario:

1. Launch the CLI with a test client ID and scope.
2. CLI calls the device authorization endpoint.
3. Verify the response contains valid device code, user code, verification URI, and expiry.
4. CLI displays URI and user code, not device code.
5. In the browser, open the exact verification URI.
6. Sign in with a test account.
7. Verify client name and scopes.
8. Approve the request.
9. CLI continues polling at the right interval.
10. Token endpoint returns a token response.
11. CLI stores tokens per secure storage policy.
12. Call the resource API with the access token and verify only granted operations succeed.

Expected outcome: the CLI completes without requiring the user's password in the terminal and without excessive polling.

## 19. Testing Denial and Expiration

### 19.1. User Denies

1. Start the device flow.
2. Open the verification URI and enter the user code.
3. Choose deny.
4. Token endpoint returns `access_denied` on the next poll.
5. CLI stops polling, erases the device code, and reports the request was denied.
6. No access token or refresh token is stored.

### 19.2. Expiration

1. Start the device flow with a short expiry in a test environment.
2. Do not complete browser authorization.
3. Wait for the test clock to pass the deadline.
4. Token endpoint returns `expired_token` or the client stops when its deadline arrives.
5. CLI stops using the old device code.
6. A new transaction must receive fresh codes.

### 19.3. `authorization_pending`

Leave the browser flow incomplete. The token endpoint returns `authorization_pending`. The CLI continues waiting according to the interval without reporting a fatal terminal error.

### 19.4. `slow_down`

Simulate the server returning `slow_down`. Verify the client increases the interval by at least 5 seconds for subsequent polls and never reduces it back within the same transaction.

## 20. Testing Network Errors and Concurrency

Cover:

- Token endpoint timeout.
- Authorization server returning `5xx`.
- Connection dropped after sending a polling request.
- CLI receiving a delayed response after the transaction has expired.
- Two threads polling the same device code simultaneously.
- CLI suspended and resumed after the deadline.
- System clock changing during the transaction.
- Browser completing consent right as the CLI handles a timeout.

Expected outcome:

- No concurrent polling for the same device code.
- No polling after the deadline.
- Transient errors have bounded retries.
- Late responses do not turn an expired transaction into success outside policy.
- Token responses are accepted only if the corresponding request/transaction is still valid and uncancelled.

## 21. Comprehensive Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| DA-01 | Valid device authorization request | Receives codes, URI, and expiry |
| DA-02 | Invalid Client ID | Server rejects request |
| DA-03 | Unsupported scope | Server returns appropriate error |
| DA-04 | Missing required response field | Client rejects invalid response |
| DA-05 | No `interval` provided | Client defaults to 5 seconds |
| DA-06 | User approves | Token endpoint returns tokens |
| DA-07 | User not yet finished | `authorization_pending`, keep waiting |
| DA-08 | Server returns `slow_down` | Interval increases by at least 5 seconds |
| DA-09 | User denies | `access_denied`, stop polling |
| DA-10 | Device code expires | `expired_token`, stop and start new transaction if needed |
| DA-11 | Network timeout | Bounded retry, respecting interval and deadline |
| DA-12 | Two polling loops run together | Client prevents concurrent requests |
| DA-13 | CLI receives Ctrl+C | Stop local flow and clear temporary state |
| DA-14 | Device code appears in logs | Security test fails |
| DA-15 | Verification URI not HTTPS / unfamiliar host | Client refuses to open or warns per policy |
| DA-16 | User code entered incorrectly repeatedly | Server rate limits / restricts attempts |
| DA-17 | Successful token response | Token stored in proper place and not leaked to output |
| DA-18 | Access token lacks scope | Resource server rejects operation |

## 22. Common Errors and Troubleshooting

| Error | Possible Cause | Resolution |
|---|---|---|
| CLI polls continuously | Not using interval or loop lacks wait | Enforce interval/5-second default |
| Repeatedly receives `slow_down` | Polling too fast or multiple processes sharing code | Increase interval, single poller only |
| `authorization_pending` treated as failure | Client does not understand waiting state | Continue waiting at interval |
| `expired_token` yet CLI keeps polling | Deadline not checked | Stop and create a new transaction |
| User enters code on unfamiliar domain | Verification URI unverified or substituted | Use only HTTPS URIs from trusted issuer |
| Token response not saved | Storage failure or process exit | Report error safely; do not print token to terminal |
| Access token API call gets `403` | Insufficient scope or business permission | Check actual permissions; do not request broader scope automatically |
| User sees no browser | CLI failed to launch browser or headless environment | Display URI and user code to open on another device |
| Codes leaked in logs | Debug log dumps entire response | Redact `device_code`, `user_code`, and complete URI |
| Flow restarts automatically after denial | Client retries every error | `access_denied` is a terminal state |

## 23. Complete Pseudocode Example

The pseudocode below illustrates the state machine, not a specific library:

    function startDeviceLogin(config):
        metadata = loadTrustedMetadata(config.issuer)
        verifyIssuerAndHttps(metadata)

        response = postForm(
            metadata.device_authorization_endpoint,
            {
                client_id: config.client_id,
                scope: config.minimum_scope
            }
        )

        validateDeviceAuthorizationResponse(response)

        secretDeviceCode = response.device_code
        displayVerificationInstructions(
            response.verification_uri,
            response.user_code
        )

        if response.verification_uri_complete exists:
            offerOpenBrowser(response.verification_uri_complete)

        interval = response.interval if present else 5 seconds
        deadline = monotonicNow() + response.expires_in

        while monotonicNow() < deadline:
            waitUntilNextPoll(interval)

            if cancelledByUser():
                erase(secretDeviceCode)
                return CANCELLED

            # Public-client example. A confidential client authenticates
            # with its registered token-endpoint authentication method.
            result = postForm(
                metadata.token_endpoint,
                {
                    grant_type:
                      "urn:ietf:params:oauth:grant-type:device_code",
                    device_code: secretDeviceCode,
                    client_id: config.client_id
                }
            )

            if result contains access_token:
                validateTokenResponseShape(result)
                storeCredentialSetSecurely(result)
                erase(secretDeviceCode)
                return AUTHENTICATED

            switch result.error:
                case "authorization_pending":
                    continue
                case "slow_down":
                    interval = interval + 5 seconds
                    continue
                case "access_denied":
                    erase(secretDeviceCode)
                    return DENIED
                case "expired_token":
                    erase(secretDeviceCode)
                    return EXPIRED
                default:
                    if isTransient(result):
                        retryWithBoundedBackoffWithoutViolatingInterval()
                    else:
                        erase(secretDeviceCode)
                        return FAILED

        erase(secretDeviceCode)
        return EXPIRED

In real implementations, handle timeouts, cancellation, response schema, client authentication, token validation, storage transactions, and log redaction. Do not let pseudocode replace protocol checks.

## 24. CLI Implementation Checklist

- [ ] Authorization server supports the Device Authorization Grant.
- [ ] Issuer and metadata come from trusted configuration.
- [ ] Device Authorization endpoint and token endpoint use HTTPS.
- [ ] Client registration matches public/confidential client type.
- [ ] No shared client secret embedded in distributed CLI.
- [ ] Scopes are minimal for functionality.
- [ ] Device Authorization Request includes `client_id` and needed parameters.
- [ ] Response is checked for schema, expiry, and interval.
- [ ] User code and device code are clearly separated.
- [ ] CLI displays only `user_code`.
- [ ] Device code does not appear in logs, telemetry, or terminal.
- [ ] Verification URI is displayed intact from the trusted server.
- [ ] Can launch browser while still supporting headless environments.
- [ ] User is reminded to verify the domain and client name.
- [ ] Polling respects `interval` or the 5-second default.
- [ ] `slow_down` increases interval by at least 5 seconds.
- [ ] `authorization_pending` continues waiting.
- [ ] `access_denied` and `expired_token` stop the flow.
- [ ] Deadline and cancellation exist.
- [ ] Only one polling loop per device code.
- [ ] Network retries are bounded and never violate the interval.
- [ ] Tokens are stored via appropriate secure storage.
- [ ] Access tokens are sent to the right resource server.
- [ ] ID tokens are verified if using OIDC; never used instead of access tokens.
- [ ] Tests cover success, denial, expiry, `slow_down`, network errors, and polling abuse.

## 25. Practice Exercises

1. Register a public CLI client with a test authorization server supporting the Device Authorization Grant. Record endpoints and permitted scopes.
2. Send a Device Authorization Request and explain each field in the response.
3. Write a CLI that prints the verification URI and user code, then opens the default browser if supported by the environment.
4. Implement a polling loop using the server's interval or a 5-second default.
5. Simulate `authorization_pending` multiple times before approving in the browser. Verify the CLI receives tokens only after user completion.
6. Simulate `slow_down` twice. Compute the new interval after each response and prove the client does not poll early.
7. Deny on the browser and verify the CLI stops with `access_denied`.
8. Let the transaction expire and verify the CLI stops using the old device code.
9. Have two threads try to poll the same device code simultaneously. Fix the design so only one poller runs.
10. Inspect logs, shell history, and telemetry to ensure `device_code` is never leaked.
11. Design an anti-phishing prompt explaining that users must verify the domain and app name before approving.
12. After receiving the access token, call an API requiring the matching scope and verify the API rejects insufficient scope.

## 26. Terms to Remember

| Term | Meaning |
|---|---|
| Device Authorization Grant | OAuth grant for input-constrained devices/applications |
| Device Authorization Request | Request initiating a transaction at the device authorization endpoint |
| `device_code` | Secret code used to poll the token endpoint |
| `user_code` | Short code users enter on the verification page |
| `verification_uri` | Address users open to verify |
| `verification_uri_complete` | Optional URI pre-populated with the user code |
| `expires_in` | Lifetime of the device authorization transaction |
| `interval` | Minimum wait duration between polls |
| `authorization_pending` | User has not finished authorization yet |
| `slow_down` | Client must increase its polling interval |
| `access_denied` | Transaction was denied |
| `expired_token` | Device code/transaction has expired |
| External user-agent | Browser external to the app used for login |
| Polling | Client periodically asking the token endpoint whether the transaction finished |

The Device Authorization Grant enables a CLI to obtain authorization without handling user passwords. The CLI initiates the transaction, keeps the device code secret, displays the user code and verification URI, and polls at the proper interval. The browser handles login and consent; the token endpoint issues tokens only once approved. A safe implementation must stop cleanly on denial or expiration, bound polling, protect codes, and help users verify the exact application and domain requesting access.
