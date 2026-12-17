# Loopback Redirects and the Exception for Native Apps

Native applications such as desktop apps sometimes need to receive authorization responses directly on the device after the user signs in with the system browser. One approach is opening an HTTP listener listening strictly on the device's loopback interface and using an address like `http://127.0.0.1:49152/oauth/callback` as the `redirect_uri`. The browser redirects the authorization response to this local listener; the application reads the code, validates the transaction, and exchanges the code at the token endpoint.

OAuth 2.0 normally requires exact matching against registered redirect URIs. For native app loopback redirects, RFC 8252 introduces a narrow exception: **the port may vary at runtime**, while the scheme, loopback IP address, and path must still be strictly controlled. This exception allows applications to use ephemeral OS-assigned ports without having to pre-register a fixed port.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, learners need to understand how to choose a loopback URI, how the AS applies the dynamic port exception, and how clients safely open and close listeners. The content applies to OAuth 2.0/OIDC in general, independent of Java, Spring, or any specific framework.

## 1. What Is a Loopback Redirect?

Loopback is a special network interface allowing a process to communicate with a service running on the same device. Standard loopback IP addresses commonly used are:

| IP Protocol | Loopback Address | Redirect URI Example |
| --- | --- | --- |
| IPv4 | `127.0.0.1` | `http://127.0.0.1:49152/oauth/callback` |
| IPv6 | `[::1]` | `http://[::1]:49152/oauth/callback` |

A native app can temporarily open a listener on a loopback port, then launch the system browser to the authorization endpoint. After the user authenticates and consents, the authorization server (AS) redirects the browser back to the redirect URI. The listener receives the HTTP request and passes the code/state to the waiting application.

Loopback redirects best suit desktop apps capable of opening local HTTP ports. For mobile apps, platforms generally offer HTTPS app-linking mechanisms such as Universal Links or Android App Links; these are usually preferable when domain ownership can be verified. Private-use URI schemes are another native app option, though they carry the risk of another app registering the same scheme. Loopback is not mandatory for every type of native app.

## 2. Dynamic Port Exception in RFC 8252

In desktop environments, clients usually cannot know an available port reliably in advance. If every run had to use a fixed port, the application would encounter conflicts when the port is already occupied by another program or when multiple instances run concurrently.

RFC 8252 allows native apps to use an OS-assigned ephemeral port on the loopback interface. The authorization server must allow varying ports for loopback IP redirect URIs. For example, a client may register a URI per loopback configuration and at runtime send:

```text
http://127.0.0.1:49152/oauth/callback
```

On another run, the OS might allocate port `53281`:

```text
http://127.0.0.1:53281/oauth/callback
```

The AS may accept port differences under the loopback exception. The scope of the exception covers only the port; it **does not permit** the client to arbitrarily change host, scheme, or path. For example, if the callback is configured for IPv4 loopback and path `/oauth/callback`, the following URIs must not be treated as equivalent merely because they also point to the local machine:

```text
http://localhost:49152/oauth/callback
http://192.168.1.20:49152/oauth/callback
https://127.0.0.1:49152/oauth/callback
http://127.0.0.1:49152/other-path
```

Clients should use IP literals `127.0.0.1` or `[::1]`, not the `localhost` hostname. Hostname resolution can vary across environments and machine configurations; an IP literal explicitly shows the listener is loopback-only and aligns with the exception described in the standard.

### Matching Rules to Enforce

| URI Component | Rule for Loopback Redirect |
| --- | --- |
| Scheme | Use `http` for the loopback listener per the RFC 8252 model. |
| Host | Must be a loopback IP literal `127.0.0.1` or `[::1]`. |
| Port | May vary per run; AS must support the port exception for loopback IP redirect URIs. |
| Path | Must match the URI registered/configured for the client. |
| Query and other components | Do not use to expand into arbitrary URLs; handle per agreed redirect URI and protocol rules. |

Never expand this exception into a wildcard for all hosts or all paths. Web app redirect URIs still require exact matching under general rules; the dynamic port exception is strictly reserved for native app loopback IP redirects.

## 3. Why Is HTTP Accepted on Loopback?

Production web redirect URIs normally must use HTTPS to protect data in transit. Loopback redirects are a special case: HTTP traffic traverses the loopback interface and terminates on the same device without crossing a LAN or the Internet. RFC 8252 permits HTTP with loopback IP literals for native apps.

This does not mean the application may open a listener on all network interfaces. The client must:

- Bind the listener strictly to `127.0.0.1` or `[::1]`, matching the chosen URI.
- Never bind to `0.0.0.0`, `::`, or public LAN addresses.
- Keep the listener open only as long as needed to receive the authorization response.
- Verify the callback path and state before processing the code.
- Close the listener immediately after receiving a valid callback or when the transaction expires.

If a listener binds on all interfaces, other devices on the same network can reach the local endpoint. At that point, the “only this device can access it” assumption no longer holds.

## 4. Listener Lifecycle and Authorization Request

The application must open the listener before sending the user to the browser, ensuring the port is reserved by the application itself and ready to receive the callback. A typical sequence:

```mermaid
sequenceDiagram
    autonumber
    participant App as Native app
    participant OS as Operating system
    participant Browser as System browser
    participant AS as Authorization server
    App->>OS: Bind listener to 127.0.0.1 with port 0
    OS-->>App: Assign free port, e.g. 49152
    App->>App: Generate state and PKCE verifier/challenge
    App->>Browser: Open authorize URL with loopback redirect URI
    Browser->>AS: Authorization request
    AS-->>Browser: Redirect to http://127.0.0.1:49152/oauth/callback
    Browser->>OS: HTTP callback on loopback
    OS->>App: Deliver request to listener
    App->>App: Validate path, state, and pending transaction
    App->>AS: Exchange code at token endpoint with code_verifier
    AS-->>App: Token response
    App->>OS: Close listener and clear transaction data
```

### Selecting a Port

The client can ask the OS to allocate an ephemeral port by binding port `0` on the loopback interface. The OS picks an available port and returns the actual bound port. The client uses that exact port to build the `redirect_uri` sent in the authorization request.

Order matters greatly: **bind the listener first, obtain the actual port, and only then open the browser**. If you merely probe for a free port without binding, another process could claim the port between checking and starting the listener. Binding upfront reserves the port for the application throughout the transaction.

If a platform does not support port `0` or imposes specific constraints, the client must use the platform's equivalent safe port-allocation mechanism. Never pick a random port number and assume it is definitely free.

### Selecting Address and IP Family

The listener and redirect URI must use the same address family. If the application binds `127.0.0.1`, the URI must use `127.0.0.1`; if it binds `[::1]`, the URI must use `[::1]`. Never assume `localhost` always resolves in the same IPv4/IPv6 order across all devices.

## 5. Safe Callback Handling

A loopback listener is an endpoint receiving browser traffic and can be targeted by requests from other local processes. The client should not treat every HTTP request arriving at the listener as a valid authorization response.

Upon receiving a request, the application must:

1. Verify the method and path match the defined callback; reject non-matching requests.
2. Read protocol response parameters, including `state` and `code` or error details.
3. Locate the pending authorize transaction and compare the returned state against the generated state; state must be random, bound to the exact transaction, and unconsumed.
4. Verify the transaction has not expired and has not already processed a prior callback.
5. If the AS returns an error like `access_denied`, close the transaction and show a safe message.
6. If a code is present, send the code to the token endpoint along with `code_verifier` and required parameters.
7. After processing a valid callback, close the listener and delete temporary state/verifier/nonce.

Do not establish a login session solely because the callback carries a `code` parameter. The client must verify state and complete the token exchange. If using OIDC, the client continues by validating the ID Token, including issuer, audience, signature, expiration, and nonce when nonce was sent.

### Response to the Browser

After receiving the callback, the listener can return a simple HTML page informing the user they may return to the application. This page should:

- Never display authorization codes, access tokens, refresh tokens, or ID Tokens.
- Load no unnecessary third-party scripts, images, fonts, or content.
- Never forward redirects to arbitrary URLs taken from the query string.
- Use minimal static content and appropriate protective headers.

The callback URL may linger in browser history or OS logs. Therefore, the application should never put tokens in URLs and should minimize logging query strings containing codes.

## 6. PKCE Protects Codes in Native Environments

Native applications are public clients: users can inspect installation packages and extract embedded data. Thus, you cannot rely on a static `client_secret` packaged with the app.

The Authorization Code Flow for native apps must incorporate PKCE:

- The application generates a random `code_verifier` for each authorization attempt.
- Computes `code_challenge` using `S256` and sends it in the authorization request.
- The AS binds the challenge to the authorization code.
- When exchanging the code at the token endpoint, the app sends the original verifier.
- The AS issues tokens only if the verifier matches the stored challenge.

PKCE is especially important with loopback redirects because another local process on the device might attempt to observe or intercept the callback. If an attacker captures the authorization code without the verifier, the AS rejects the code exchange. PKCE does not replace state: state lets the client confirm the callback belongs to the initiated transaction, while PKCE protects the code exchange step.

Each transaction needs its own state and verifier. Never put the verifier in URLs, never log it, and never reuse it across logins. Clients should use `S256` and avoid `plain` whenever possible.

## 7. Comparing Loopback Redirects with Other Native Options

| Mechanism | How Callbacks Are Received | Advantages | Risks/Considerations |
| --- | --- | --- | --- |
| Loopback IP redirect | HTTP listener on `127.0.0.1` or `[::1]` | OS allocates dynamic port; well suited to desktop apps able to open listeners. | Must bind strictly to loopback, manage listener lifecycle, and handle local processes; requires PKCE. |
| Claimed HTTPS URI | OS routes URL on a verified domain to the app | Binds callback to domain/app ownership; well suited to mobile. | Requires platform domain configuration and verification; must handle web fallback safely. |
| Private-use URI scheme | OS routes custom-scheme URI to the app | Easy integration in native apps where platform supports it. | Other apps can register the same scheme; use a unique scheme and always combine with PKCE. |

RFC 8252 recommends native apps use an external user-agent, typically the system browser. App-controlled embedded web views can expose login credentials or let the app observe authentication content; they should not replace the system browser in OAuth flows.

The loopback port exception does not apply to custom URI schemes or claimed HTTPS URIs. Each redirect type has its own registration and matching rules.

## 8. Common Misconfigurations

- **Binding `0.0.0.0` or `::`:** makes the listener reachable from external networks off the device. Bind strictly to a specific loopback address.
- **Using `localhost` instead of IP literals:** name resolution can vary between IPv4 and IPv6 or across environments; use `127.0.0.1` or `[::1]`.
- **Using a fixed port unnecessarily:** prone to conflicts with other processes and misses the dynamic port exception. Let the OS allocate an ephemeral port when supported.
- **Checking only port while ignoring host/path:** the exception permits only port variation. The AS must still enforce loopback IP and the rest of the URI.
- **Opening listener after launching the browser:** the callback can arrive before the listener is ready. Bind first, then redirect the user.
- **Leaving the listener running indefinitely:** increases risk of receiving out-of-transaction requests. Enforce timeouts and close after a valid callback.
- **Accepting requests merely because a code is present:** forged callbacks can establish sessions or trigger wrong code exchanges. Always validate state, transaction, and PKCE.
- **Skipping PKCE because the callback is local:** other processes on the same device can compete for or observe the callback. Public clients require PKCE.
- **Displaying codes/tokens in callback pages or logs:** data can leak into history, logs, or monitoring tools. Return minimal notices and mask secrets.
- **Using embedded web views:** allows apps to observe user credentials. Use an external user-agent per native app guidelines.

## 9. Example: Desktop App Signing In via Loopback

A desktop document management app needs to sign users in via OIDC and call a documents API.

1. The app binds a listener on `127.0.0.1` with port `0`; the OS allocates port `49152`.
2. The app generates state, nonce, and PKCE verifier; computes challenge using `S256`.
3. The app builds redirect URI `http://127.0.0.1:49152/oauth/callback` and sends an authorization request with `response_type=code`, scope `openid documents.read`, state, nonce, and PKCE challenge.
4. The app opens the system browser. The user authenticates at the OP and grants consent.
5. The OP redirects the browser to the loopback URI. The listener receives the callback and validates path, state, and deadline.
6. The app sends the authorization code with redirect URI and verifier to the token endpoint. The AS verifies client, code, redirect URI, and PKCE and returns the token response.
7. The app verifies the ID Token, creates an application session, and uses the access token to call the documents API.
8. The listener closes immediately after the valid callback; temporary state, nonce, and verifier are purged.

If the app does not receive a callback before timeout, it closes the listener, deletes transaction data, and notifies the user they can retry signing in. If the callback has wrong state or wrong path, the app rejects the request and does not exchange the code.

## 10. Loopback Redirect Implementation Checklist

- [ ] Use loopback redirects only for native apps capable of receiving local HTTP callbacks.
- [ ] Use IP literals `127.0.0.1` or `[::1]`; avoid the `localhost` hostname.
- [ ] Use `http` for the loopback listener and bind strictly to the loopback address, never all interfaces.
- [ ] Let the OS assign a dynamic port; bind the listener before launching the browser.
- [ ] Ensure the AS applies the port exception solely to loopback IP redirect URIs; scheme, host, and path remain enforced.
- [ ] Never use wildcards to permit arbitrary hosts or paths.
- [ ] Use an external user-agent, never an embedded web view, for OAuth sign-in.
- [ ] Generate unique state and PKCE verifier per transaction; use PKCE `S256`.
- [ ] Validate method, path, state, deadline, and transaction status in the callback before exchanging the code.
- [ ] Accept a valid callback strictly once and close the listener after handling or timeout.
- [ ] Ensure the browser response page displays no codes/tokens and loads no third-party resources.
- [ ] Never write codes, verifiers, access tokens, refresh tokens, or ID Tokens to logs.
- [ ] For mobile apps, consider claimed HTTPS URIs; use loopback when suited to platform capabilities.

Loopback redirects provide a practical local callback mechanism for native apps, especially desktop apps. The dynamic port exception helps apps avoid port conflicts, yet applies exclusively to the port of a loopback IP URI. When clients bind the right interface, use the system browser, validate state and PKCE, bound listener lifetimes, and clean up transactions after completion, local callbacks can be handled securely in the Authorization Code Flow.
