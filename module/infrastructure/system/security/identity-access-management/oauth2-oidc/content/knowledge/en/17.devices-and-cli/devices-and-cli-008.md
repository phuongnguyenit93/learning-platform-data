# Browser-Capable CLIs and Choosing Authorization Code with PKCE

A CLI (command-line interface) often needs to sign in to call APIs on behalf of a user or perform administrative tasks. Even though its interface is a terminal, a CLI is still an OAuth client application. If the machine has a browser, the appropriate approach is typically to open the system browser so the user authenticates at the authorization server, then use the Authorization Code Flow with PKCE to obtain tokens.

A CLI installed on a user's machine is usually a **public client**: the user can inspect executables, configuration files, or process memory, so the application cannot keep a shared client secret confidential. PKCE binds the authorization code to the transaction initiated by that specific CLI instance. The system browser handles password entry, MFA, and consent; the CLI receives only the result via a controlled local callback.

In module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, it is important to distinguish browser-capable CLI sign-in from flows built for devices that cannot receive callbacks. This lesson applies to cross-platform CLIs, independent of Java, Spring, or any specific framework.

## Why Should a CLI Use the System Browser?

A CLI can launch the operating system's default browser so the user interacts directly with the authorization server. The system browser already supports cookies, password managers, MFA, passkeys, and protections that an application should not reimplement.

Key benefits:

- Passwords, passkeys, and MFA steps are entered on the identity provider's page, not into a CLI-built prompt.
- Users can verify the authorization server's domain and review consent before approving.
- The CLI does not need to embed a browser engine or manage login forms itself.
- Existing login sessions and SSO policies can be reused per browser capabilities.
- Browser security updates are managed independently of the CLI's release lifecycle.

Avoid embedding login pages inside an application-controlled webview. An embedded user-agent hinders the user's ability to verify the destination, could allow the application to observe sign-in content, and is often incompatible with identity provider policies. For native apps—including CLIs—use an external user-agent such as the system browser.

## A CLI Is a Public Client

The Client ID identifies the CLI registered with the authorization server. The Client ID can be distributed with the program and is not a secret. Any client secret embedded in a binary, package, installer script, or configuration file on a user's machine can be extracted; therefore, it cannot serve as trustworthy client authentication.

A native CLI is typically registered as a public client using the Authorization Code Flow with PKCE. If a product has its own backend performing the entire OAuth exchange, that backend may be a confidential client, yet the CLI installed on the user's machine must still never hold the backend's secret.

Registration principles:

- Use a client registration dedicated to the CLI or native application.
- Allow only redirect URIs suited to native apps, such as loopback IP redirects.
- Enable PKCE and require the `S256` method.
- Limit scopes and resources/audiences to the CLI's functionality.
- Never embed a shared client secret or private key in public releases.
- Separate client registrations between test and production environments.

## Authorization Code Flow with PKCE

Typical sequence when a CLI can open a browser and listen for a local callback:

1. The CLI generates a random `code_verifier` for the current transaction and computes `code_challenge` using `S256`.
2. The CLI generates a random `state`; if the OIDC request requires ID token binding, it also generates `nonce`.
3. The CLI opens a loopback port on the user's machine and registers the callback URI in a format accepted by the authorization server.
4. The CLI opens the system browser to the authorization endpoint with `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, `code_challenge`, and `code_challenge_method=S256`.
5. The user authenticates and approves permissions on the authorization server's page.
6. The authorization server redirects the browser to the loopback callback with the authorization code and `state`.
7. The CLI verifies `state`, receives `code`, and sends `code` along with `code_verifier` to the token endpoint over TLS.
8. The authorization server validates `code`, `redirect_uri`, client, and PKCE; if valid, it returns the token response.
9. The CLI verifies the ID token if using OIDC, then stores tokens according to OS security policies.

~~~mermaid
sequenceDiagram
    actor U as User
    participant CLI as Local CLI
    participant B as System Browser
    participant AS as Authorization Server
    CLI->>CLI: Generate verifier, S256 challenge, and state
    CLI->>CLI: Open loopback callback
    CLI->>B: Open authorization request
    B->>AS: Authorization Code + PKCE
    AS->>U: Authenticate and consent
    AS-->>B: Redirect to loopback with code and state
    B-->>CLI: Local callback
    CLI->>CLI: Verify state
    CLI->>AS: Exchange code with verifier over TLS
    AS-->>CLI: Token response
~~~

PKCE proves that the party exchanging the code holds the transaction's verifier. `state` binds the callback to the pending transaction and mitigates CSRF or injected callbacks. `nonce` binds the ID token to the OIDC request. Each of the three values has a distinct role and cannot replace the others.

## Loopback Redirect URIs

A native CLI typically lacks a public domain to receive callbacks. One option is to start an HTTP listener bound strictly to the loopback interface on the user's machine and use a redirect URI pointing to a loopback address, such as:

~~~text
http://127.0.0.1:{port}/callback
http://[::1]:{port}/callback
~~~

The port can be chosen dynamically when the CLI starts. RFC 8252 permits authorization servers to apply special rules for loopback redirect URI ports in native apps; the client must still follow the OP's specific registration rules and policies. Never extend this rule to ordinary web redirect URIs.

Callback protections:

- Bind the listener strictly to loopback, never to all network interfaces like `0.0.0.0`.
- Use an appropriate random or ephemeral port and close the listener immediately after receiving the callback or timing out.
- Validate `state` before accepting the authorization response.
- Process only one valid callback for the pending transaction; reject duplicate or mismatched callbacks.
- Never log `code`, `state`, tokens, or the full callback URL.
- Never serve arbitrary web content from the local listener; return a brief completion page and close the listener.
- Reject callbacks from non-loopback hosts and never forward callbacks to user-supplied URLs.

Do not leave the listener open longer than necessary. Another process on the same machine could attempt to connect to the loopback port; random `state`, PKCE verifier, and callback validation help reduce response-injection risks. PKCE also protects the code if someone observes the callback without having the verifier.

## Sequence for Generating PKCE and Handling Callbacks

The CLI generates a fresh verifier for each sign-in. Verifiers must never be hard-coded or reused across sessions. The `S256` challenge travels on the front channel; the verifier is sent only to the token endpoint during code exchange.

~~~text
code_verifier = secure_random_string()
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

Illustrative authorization request:

~~~text
response_type=code
client_id=cli-client
redirect_uri=http://127.0.0.1:49152/callback
scope=openid profile api.read
state=<random-state>
nonce=<random-nonce>
code_challenge=<s256-challenge>
code_challenge_method=S256
~~~

Illustrative token request:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=cli-client&
code=<authorization-code>&
redirect_uri=http%3A%2F%2F127.0.0.1%3A49152%2Fcallback&
code_verifier=<original-verifier>
~~~

The example illustrates structure only; the CLI must use the endpoint, redirect URI, scopes, and parameters supported by its client registration. Public clients do not send a client secret. Communication with the token endpoint must use TLS.

## When a Loopback Callback Cannot Be Used

Some CLI environments cannot open a loopback port or receive callback connections, such as:

- Headless servers accessible only via an SSH terminal.
- Containers or build environments with no browser and no ability to open ports back to the user's machine.
- UI-constrained devices or network policies blocking loopback callbacks.
- Users working from a remote terminal while their browser runs on another machine.

In these cases, the **Device Authorization Grant** (Device Flow) can be used if supported by the authorization server and permitted for the client. The CLI requests a device code and user code, and displays the verification URI and code to the user. The user opens a browser on an interactive device, enters the code, and completes authentication/consent. The CLI polls the token endpoint per the returned interval until completion, expiration, or denial.

~~~mermaid
sequenceDiagram
    actor U as User
    participant CLI as Headless CLI
    participant AS as Authorization Server
    CLI->>AS: Device authorization request
    AS-->>CLI: device_code, user_code, verification_uri, expires_in
    CLI-->>U: Display URL and user_code
    U->>AS: Open URL on a browser-capable device
    U->>AS: Enter code and authenticate/consent
    CLI->>AS: Poll token endpoint per interval
    AS-->>CLI: Pending or token response
~~~

The Device Flow is a separate grant, not the Authorization Code Flow with PKCE. It is meant for when a device cannot receive redirect callbacks. Do not choose the Device Flow merely because a CLI has a terminal interface; if the CLI can open a browser and safely receive a loopback callback, Authorization Code + PKCE is usually the preferred choice.

The CLI must not auto-poll too fast. It must obey `interval` and handle `authorization_pending`, `slow_down`, `access_denied`, and `expired_token` per RFC 8628/provider rules. The user code should be short enough to type, yet never logged or needlessly redisplayed.

## Choosing a Flow by CLI Environment

| Environment | Typical suitable choice | Reason |
|---|---|---|
| User workstation with browser and loopback | Authorization Code + PKCE S256 | User authenticates in system browser; CLI receives local callback |
| Headless machine or SSH | Device Authorization Grant if OP supports | No callback required to the machine running the CLI |
| Container in a pipeline without a user | Workload identity or Client Credentials | Should not force interactive user sign-in to authorize automated workloads |
| Task acting on behalf of a user in automation | Delegation/token exchange or org-approved mechanism | Must preserve proper user identity, consent, and authorization scope |

Never use the Resource Owner Password Credentials Grant as a substitute for a browser flow or the Device Flow. The CLI must not prompt users for their OP password and forward that password to the token endpoint. Doing so exposes user credentials to the app and is incompatible with MFA, passkeys, and modern sign-in policies.

## How Are Tokens Used and Stored?

After receiving the token response:

- Access tokens are sent to the appropriate resource server in the `Authorization` header over TLS.
- ID tokens serve solely as OIDC authentication proof for the client; never send an ID token to an API instead of an access token.
- Refresh tokens are used solely at the token endpoint if issued by the OP and permitted by policy.
- Tokens must be stored in an OS-appropriate location, such as a credential store/keychain or a user-controlled secret vault.
- Never store tokens in URLs, shell history, source control, log files, or error messages.

A CLI can support re-authentication and logout. On logout, distinguish clearing local tokens, ending the OP session, and revoking grants/refresh tokens. Deleting a token file does not invalidate a stolen copy. If the OP supports a revocation endpoint, the CLI can call it following proper procedures and authentication before deleting local credentials.

For token caches, bind tokens to the matching issuer, client ID, audience/resource, scope, and account/subject. Never share tokens across different accounts or APIs. When an access token expires, the CLI uses the refresh token if issued; if no refresh token exists, the CLI asks the user to run the authorization flow again.

## Protecting the Terminal and Execution Environment

CLIs run in environments that may record command history, CI logs, process lists, shell traces, and configuration files. These measures reduce leakage:

- Never accept access tokens, refresh tokens, or client secrets as command-line arguments, as they can appear in process lists or shell history.
- Never print tokens to stdout/stderr; mask sensitive values by default in debug output.
- Disable shell tracing or HTTP wire logging in production where `Authorization` headers could leak.
- Restrict credential file permissions to the required OS user account; prefer keychain/credential manager when available.
- Avoid placing tokens in environment variables if the environment may record them or leak them to child processes unintentionally.
- Never write tokens into pipeline artifacts, build caches, container images, or centralized logs.
- Provide a login status command that shows only issuer, truncated/redacted subject, scopes, and remaining lifetime; never print raw tokens.
- Support deleting local credentials and revoking tokens when a device is lost or a user stops using the CLI.

In CI/CD environments, prefer platform-supported workload identity or federation over storing personal refresh tokens in long-lived secret variables. Workload credentials should be scoped by repository, environment, job, audience, and short lifetimes.

## Practical Example: Calendar Management CLI

A CLI lets users view their personal calendar from a Calendar API:

1. The CLI registers as a public client and requests OIDC scopes plus minimal calendar-read scope.
2. The CLI generates a PKCE verifier/challenge and `state`, and opens a loopback listener on a loopback address.
3. The CLI launches the system browser; the user authenticates and reviews consent at the OP.
4. The callback returns `code` and `state`. The CLI verifies `state`, exchanges `code` with `verifier`, and validates the ID token.
5. The CLI stores the access token/refresh token (if issued) in the OS credential store.
6. When the user runs the view-calendar command, the CLI sends the access token to the Calendar API.
7. When the token nears expiration, the CLI uses the refresh token per policy or asks the user to sign in again.
8. When the user runs the logout command, the CLI clears local credentials and calls revocation if supported by the OP.

If the same CLI runs over SSH without a loopback callback, it can switch to the Device Flow if permitted by the OP. Flow selection must be clearly communicated to the user; never silently downgrade to a weaker grant.

## Implementation Checklist

- [ ] Register the CLI as a public/native client; do not embed a shared client secret.
- [ ] Prefer the system browser over an embedded webview.
- [ ] Use Authorization Code Flow with PKCE `S256` whenever a loopback callback is possible.
- [ ] Generate a fresh `verifier`, `state`, and `nonce` as appropriate per transaction.
- [ ] Bind the loopback listener only to `127.0.0.1` or `::1`; close the listener on callback or timeout.
- [ ] Verify `state` and accept only the pending callback.
- [ ] Send `verifier` only to the token endpoint over TLS.
- [ ] Fully verify ID tokens when using OIDC; use access tokens for APIs.
- [ ] Use the Device Authorization Grant in headless environments if supported by the OP, obeying polling intervals.
- [ ] Never use the password grant or prompt users to type their OP password into the CLI.
- [ ] Store tokens in an appropriate credential store; keep them out of logs, URLs, shell history, and process arguments.
- [ ] Provide logout, credential deletion, and token/grant revocation flows.
- [ ] Use workload identity/federation for automation when supported by the platform.

## Self-Check

1. Why is a CLI installed on a user's machine typically a public client?
2. What security advantages does the system browser offer over an embedded webview?
3. How do loopback redirect URIs work, and why should the listener bind only to loopback?
4. Which parts of the transaction do PKCE, `state`, and `nonce` each protect?
5. When should a CLI use the Device Authorization Grant instead of Authorization Code + PKCE?
6. Why are Client Credentials or workload identity better suited for pipelines without an interactive user?
7. Which places in a terminal/CI environment can leak tokens, and how can those leaks be prevented?

Learners master this lesson when they can design CLI sign-in using the system browser and Authorization Code + PKCE, secure loopback callbacks, choose the Device Flow for headless environments when appropriate, and manage tokens safely across terminals and automation.
