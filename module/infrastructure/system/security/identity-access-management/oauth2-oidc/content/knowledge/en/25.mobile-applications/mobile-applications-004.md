# App-Claimed HTTPS Redirects, Custom URI Schemes, and Loopback

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and then apply authorization codes, PKCE, scopes, access tokens, and ID tokens to web, mobile, and service applications. This lesson focuses on how the authorization server returns the browser to a native app after the user authenticates or grants consent.

Native apps are typically **public clients**: application code and configuration can be extracted from the device, so a client secret embedded in the app cannot be protected. Common redirect types include app-claimed HTTPS links, private-use custom URI schemes, and loopback redirects. Each type differs in how the operating system routes callbacks and in the level of assurance provided regarding ownership of the callback address.

The principles in this lesson apply across all platforms and languages. Android App Links and iOS Universal Links are merely examples of how operating systems verify the association between an HTTPS domain and a registered app.

## Role of the Redirect URI in Native OAuth/OIDC

In the Authorization Code Flow, the application directs the user to the authorization endpoint using an external browser. After completing login and consent, the authorization server redirects the browser to the registered `redirect_uri`, usually carrying an authorization code and `state`. The app receives the callback, validates the transaction, and sends the code along with `code_verifier` to the token endpoint to exchange for tokens.

The redirect URI is part of the security boundary. If the code is delivered to another app or an untrusted endpoint, the recipient might attempt to exchange the code. For native public clients, always use Authorization Code with PKCE, preferring the `S256` method. PKCE binds the authorization code to a verifier held solely by the app that initiated the transaction; a party that intercepts the code without the verifier cannot exchange it for tokens.

PKCE does not replace choosing a secure redirect URI. An incorrect callback can still cause disruptions, leak transaction metadata, or create attack opportunities if the app skips `state` checks, reuses verifiers, or mishandles tokens. Combine PKCE, `state`, exact redirect URIs, and ID token validation when using OIDC.

## Three Common Redirect Types

| Redirect type | How the OS routes it | Strengths | Key risks/considerations |
|---|---|---|---|
| App-claimed HTTPS link | The OS verifies the domain associated with the app and can launch the app when the matching URL is invoked. | Uses an HTTPS namespace on an organization-controlled domain; reduces the risk of another app hijacking the callback. | Requires accurate domain-app association setup and verification; must handle cases where the app is uninstalled or the link opens in the browser. |
| Private-use custom URI scheme | The OS looks up the app registered for a custom scheme, e.g., `com.example.app`. | Easy to integrate; does not require a separate web domain for callbacks. | Other apps can register the same scheme and compete for callbacks; app selection behavior varies by platform. |
| Loopback IP redirect | The app opens an HTTP listener on the device's loopback interface; the browser redirects to the loopback IP address and listener port. | Suited for desktop native apps that can temporarily open a local port. | Requires managing listeners, dynamic ports, timeouts, and callback validation; usually unsuitable for typical mobile apps. |

No single redirect type fits every application. Choose based on the platform, domain control, OS app-linking mechanisms, and ability to run a local listener.

## 1. App-Claimed HTTPS Redirect

An app-claimed HTTPS redirect uses an HTTPS URL on a domain controlled by the developer, while declaring to the operating system that a specific application is allowed to handle a set of URLs on that domain. The OS verifies the association based on evidence published by the domain and configuration inside the app.

Example callback URI:

```text
https://login.example.com/mobile/oauth2/callback
```

The domain `login.example.com` must be configured to attest to the legitimate app. On common platforms, this typically involves two sides:

- The app declares the domain and URL scope it intends to handle in platform configuration/entitlements.
- The domain publishes an app-association file in the format required by the platform. That file lists the app identifier and conditions permitting link opening.

Conceptual example:

```text
Authorization server
       |
       | redirect: https://login.example.com/mobile/oauth2/callback?code=...&state=...
       v
Operating system checks the verified domain-to-app association
       |
       +---- App installed and URL is covered ----> Open the registered app
       |
       +---- No matching app / association fails -> Open the HTTPS URL in browser
```

### Setup and Operations

1. Choose an HTTPS domain continuously owned or controlled by the organization. Do not use a third-party domain where the organization cannot maintain the association file.
2. Register the exact domain and callback path in the app configuration per OS guidelines.
3. Publish the association file on the domain at the platform-required location and format; restrict it to the exact application identifier, package/signing identity, and necessary paths.
4. Verify the link after release across production, staging, and any domain variants actually used.
5. Register the matching redirect URI with the authorization server. The URI sent in the authorization request must match the server's registration policy.
6. Test scenarios where the app is installed, uninstalled, association fails, the user chooses to open in browser, and multiple related apps exist.

When the association is valid, the OS can route the callback directly to the verified app. If the app is not installed, the URL can open as a web page. Fallback pages should not display or store authorization codes longer than necessary; if continuing the flow is needed, explicitly design safe handling for both browser and app.

### Risks and Considerations

- If the domain expires, is hijacked, or the association file is modified without authorization, attackers can affect link routing. Protect DNS, hosting, update permissions, and the association file release pipeline.
- Associate only necessary paths. An overly broad association can cause the app to receive many URLs outside the callback scope.
- Validate scheme, host, port, path, and callback parameters inside the app. Do not trust a URL simply because the OS launched the app.
- Use HTTPS and verify certificates at every network hop. Domain-app association does not replace TLS security.
- When the app receives a URL from the OS, treat the data as untrusted input: bound lengths, parse with a standard URI library, and reject malformed structures.

App-claimed HTTPS links are generally the preferred choice for mobile apps when the organization controls the domain and can deploy platform-verified associations.

## 2. Private-Use Custom URI Scheme

A custom URI scheme is a scheme defined by the app or developer rather than `https`. Example:

```text
com.example.mobile:/oauth2redirect
```

The app registers this scheme with the operating system. When the browser navigates to a URL with that scheme, the OS looks up an app with a matching handler and delivers the URI to it. Scheme names typically use reverse-domain format to reduce collision likelihood, though this is a naming convention rather than globally verified proof of ownership.

### Why Is Scheme Hijacking a Risk?

On many platforms, another application can register the same custom scheme. When two apps handle the same scheme, the OS may show an app chooser dialog, pick a default, or apply platform-specific behavior. A malicious app can attempt to receive the callback ahead of the legitimate app and read the authorization code and other parameters.

PKCE mitigates the impact of code interception: the malicious app obtains the code but lacks `code_verifier`, so the authorization server must reject its token request. The legitimate app can still exchange the code if it holds the verifier. However, scheme collision can still cause denial of service, trick users into choosing the wrong app, or expose transaction details. Never use a custom scheme without PKCE.

### Mitigating the Risk

- Choose a reverse-domain scheme tied to an organization-controlled namespace, e.g., `com.example.product`; avoid generic names like `myapp` or `oauth`.
- Register the scheme on the OS following platform guidelines and test behavior when another app registers the same scheme.
- Use Authorization Code with PKCE `S256`; generate a new verifier per transaction and keep the verifier exclusively within the initiating app.
- Use a random `state`, match it exactly against the pending transaction, and reject stale callbacks or callbacks missing `state`.
- Register the exact redirect URI with the authorization server and disallow arbitrary user-controlled redirects.
- Do not place access tokens or refresh tokens in the redirect URI. Receive only the authorization code and required protocol parameters.
- Parse URIs with a standard library; check scheme, host if present, path, query, parameter count, and length. Reject duplicate parameters or anomalous structures per app policy.
- Do not open callback URLs in a WebView or render callback content as HTML. Pass data to the defined authentication handler.

Custom schemes may be necessary when app-claimed HTTPS links are unavailable or when required by an authorization server provider. Document the scheme collision risk clearly and ensure PKCE is enforced at the authorization server.

## 3. Loopback IP Redirect

Loopback redirects are commonly used by desktop native apps, such as command-line tools with a system browser or installed desktop applications. The app opens an HTTP listener bound strictly to the device's own loopback interface, then opens the browser to the authorization endpoint. After the user authenticates, the authorization server redirects the browser back to that listener.

Example callbacks:

```text
http://127.0.0.1:49152/oauth2/callback
http://[::1]:49152/oauth2/callback
```

`127.0.0.1` is the IPv4 loopback address; `::1` is the IPv6 loopback address. Ports in examples are illustrative. Apps typically ask the OS for an ephemeral free port at runtime rather than hardcoding a port that another process might occupy.

### How It Works

1. The app generates `code_verifier`, `code_challenge` using `S256`, `state`, and `nonce` if using OIDC.
2. The app starts a loopback listener bound to a loopback IP address and an ephemeral port.
3. The app constructs the redirect URI using the loopback IP and assigned port, then includes that URI in the authorization request.
4. The app opens the system browser to the authorization endpoint. The user authenticates and grants consent at the authorization server.
5. The authorization server redirects the browser to the loopback address. The listener receives the code, `state`, or error information.
6. The app verifies `state`, shuts down the listener according to its defined lifecycle, and sends a token request with the code and verifier.
7. The authorization server validates PKCE and code constraints before issuing tokens.

### Listener Protection Requirements

- Bind only to a specific loopback address such as `127.0.0.1` or `::1`; never bind `0.0.0.0`, `::`, or LAN interfaces.
- Use an OS-assigned dynamic port and pass the exact redirect URI in the authorization request. The authorization server must support loopback redirect rules for native apps, including port handling per its specification/policy.
- Do not use `localhost` instead of a literal loopback IP when following the RFC 8252 loopback redirect model; name resolution can differ across configurations and environments.
- Keep the listener active only as long as needed, enforce a timeout, and shut it down immediately upon completion or failure.
- Accept only the defined callback path, expected HTTP method, and expected parameters; reject unrelated requests or duplicate callbacks.
- Verify `state` before exchanging the code. PKCE remains mandatory to defend against other parties observing/intercepting the code.
- Do not serve arbitrary content from the listener or treat it as a general web server. Return a minimal completion page without placing tokens in HTML or subsequent URLs.
- Account for other local processes on the same machine: loopback does not defend against malware with access to the same host or processes that preempt the listener before the app binds.

Authorization servers may permit dynamic ports for native app loopback redirects while still requiring the registered IP address and path to match. Do not loosen redirect URI rules for web clients in this manner. Confirm the authorization server's policy instead of assuming every endpoint allows arbitrary ports.

Loopback redirects are usually unsuitable for mobile apps because mobile OSes are not designed for apps to maintain a local HTTP listener like desktop models, and listeners can be disrupted by app lifecycles, sandboxing, or network states.

## Using an External Browser for Native Sign-In

Native apps should perform OAuth/OIDC through an external user-agent, usually the system browser or a platform-managed system authentication session. An external browser separates the login page from app-controlled display areas, enabling existing login sessions and browser protections.

Do not embed the authorization server's login page in an app-controlled WebView. An embedded user-agent makes it hard for users to tell which party they are entering passwords into, can allow the app to observe login content and cookies, and breaks SSO and browser security controls. Use an external user-agent paired with an appropriate redirect URI and PKCE.

For all three redirect types:

- The native app is a public client; do not embed a client secret.
- Use the Authorization Code Flow with PKCE `S256`.
- Generate and verify `state`; when using OIDC, generate and verify `nonce` in the ID token.
- Do not use an access token or ID token as a callback parameter in place of an authorization code.
- Validate issuer, audience, expiration, scopes, and token signatures according to the client/resource server role.
- Do not write codes, tokens, verifiers, or session identifiers to logs, analytics, or crash reports.

## Comparison of Redirect Choices

| Criterion | App-claimed HTTPS | Custom URI scheme | Loopback IP |
|---|---|---|---|
| Common platforms | Mobile | Mobile, or native when needed for compatibility | Desktop/native apps with local listeners |
| Requires org-controlled domain | Yes | Not necessarily | No |
| OS verifies app-domain link | Yes, via association | No equivalent guarantee from scheme name alone | No; callback hits loopback listener |
| Risk of another app receiving callback | Lower when association is properly verified | Risk of scheme collision | Risk of local process occupying listener or port if poorly designed |
| Requires local listener | No | No | Yes |
| Requires PKCE | Yes | Yes | Yes |
| Handling when app is uninstalled | Can open a fallback HTTPS page | Usually no corresponding handler | Not applicable in the mobile link sense |

When stable domain-app association can be verified, app-claimed HTTPS is usually the right choice for mobile. Custom schemes are a compatibility option that requires PKCE and scheme-collision handling. Loopback IP fits native desktop apps capable of safely opening a loopback listener.

## Example of a Native Transaction with PKCE

Suppose app `com.example.mobile` signs in via an authorization server using an app-claimed HTTPS callback:

```text
redirect_uri = https://login.example.com/mobile/oauth2/callback
code_verifier = random_value_for_this_transaction
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
state = random_state_for_this_transaction
nonce = random_nonce_for_this_oidc_request
```

Illustrative authorization request:

```text
response_type=code
client_id=com.example.mobile
redirect_uri=https://login.example.com/mobile/oauth2/callback
scope=openid profile orders.read
state=<random-state>
nonce=<random-nonce>
code_challenge=<derived-challenge>
code_challenge_method=S256
```

When the OS opens the app via the verified link, the app parses the callback, matches `state` against the pending transaction, and extracts the code. The app sends a token request over HTTPS with `grant_type=authorization_code`, `client_id`, `redirect_uri`, `code`, and `code_verifier`. No client secret is sent. After receiving tokens, the client verifies the ID token per OIDC; the resource server validates the access token and API permissions.

If the callback is received by another app due to a duplicate custom scheme configuration, that app lacks the verifier and cannot exchange the code if the authorization server properly enforces PKCE. If the legitimate app fails to receive the callback, the transaction must fail safely so the user can restart; never remove PKCE or `state` to work around routing errors.

## Common Implementation Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Embedding a client secret in a native app | Secret can be extracted from the install package or memory. | Register the native app as a public client; do not rely on embedded secrets. |
| Using an embedded WebView to sign in | App can control or observe the auth page; SSO and browser protections are weakened. | Use an external user-agent or system browser. |
| Using a generic custom scheme like `myapp` | Other apps can register the same scheme and receive callbacks. | Use a reverse-domain scheme, PKCE `S256`, and `state`. Prefer app-claimed HTTPS when possible. |
| Skipping PKCE because an HTTPS redirect is used | Codes can still be intercepted or misrouted; HTTPS does not bind the code to the app. | Require Authorization Code with PKCE for public native clients. |
| Treating link association as proof of callback validity | URLs and query strings remain untrusted input; association configs can be wrong or altered. | Check `state`, parse URIs strictly, and verify tokens. |
| Using wildcard redirect URIs | Codes can be redirected to unintended endpoints. | Register specific URIs and enforce exact matching per server policy. |
| Loopback listener binding all interfaces | Other devices on the network can reach the listener. | Bind only to literal loopback IPs, use dynamic ports, and set short timeouts. |
| Keeping the loopback listener open after completion | An open listener creates an unnecessary attack surface. | Close immediately after a valid callback or timeout. |
| Not checking `state` or accepting duplicate callbacks | Forged responses may be accepted or transactions processed multiple times. | Bind `state` to the transaction, mark it single-use, and reject duplicate callbacks. |
| Logging codes or verifiers | Logs can leak transaction credentials. | Redact sensitive data across app, browser, and backend. |

## Pre-Release Checklist

- [ ] Native app is registered as a public client; no embedded client secret.
- [ ] External user-agent is used for OAuth/OIDC sign-in.
- [ ] Authorization Code Flow requires PKCE and uses `S256`.
- [ ] `code_verifier`, `state`, and OIDC `nonce` are freshly generated for each transaction.
- [ ] Redirect URIs are registered accurately; no open redirects or broad wildcards.
- [ ] App-claimed HTTPS associations are verified on the domain and in app configuration.
- [ ] Custom schemes use a reverse-domain namespace and scheme collision has been assessed.
- [ ] Loopback listeners bind only `127.0.0.1` or `::1`, use dynamic ports, enforce timeouts, and close after callback.
- [ ] Callbacks validate scheme/host/path, `state`, protocol errors, and duplicate callbacks.
- [ ] Token requests send the original verifier, matching client ID, and redirect URI; no client secret is sent.
- [ ] ID tokens are verified per OIDC; access tokens are used and verified by audience/API.
- [ ] Authorization codes, tokens, verifiers, and session identifiers are never logged.
- [ ] Test cases cover app uninstalled, broken association, duplicate scheme, invalid callbacks, and user login cancellation.

App-claimed HTTPS, custom URI schemes, and loopback are all mechanisms to bring the browser back to a native app, but trust comes from different guarantees. Choose the redirect type based on platform, control callback ownership, use an external user-agent and PKCE for every native public client, and then validate `state`, tokens, and sessions as part of the complete OIDC/OAuth workflow.
