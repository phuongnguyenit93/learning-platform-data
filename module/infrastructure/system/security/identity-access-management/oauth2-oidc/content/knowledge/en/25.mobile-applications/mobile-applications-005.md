# Risk of Another App Hijacking Callbacks

Mobile applications often use the system browser so users can sign in via OAuth 2.0 or OpenID Connect (OIDC). After the user authenticates and grants permission, the authorization server returns the result to the app via a redirect URI. The operating system receives this URI and launches the app registered to handle the callback.

If a malicious app registers the same custom URI scheme or manages to receive the callback instead of the legitimate app, it can intercept the authorization code. When the app does not use PKCE properly, an attacker can exchange the code for tokens. This lesson explains how callbacks are hijacked, types of redirect URIs, the role of PKCE, and the checks required to protect mobile login flows.

## 1. Callbacks in the Mobile Authorization Code Flow

Mobile apps are public clients: app code is distributed to user devices and cannot hold a shared client secret as a long-lived secret. Following native app best practices, the app initiates the authorization request via an external user-agent, typically the system browser, and then receives the response via a registered redirect URI.

The Authorization Code Flow with PKCE can be summarized as follows:

```text
Mobile App               System Browser            Authorization Server
      |                         |                           |
      |-- create verifier/challenge                         |
      |-- open authorization request ---------------------->|
      |                         |<-- login page ------------|
      |                         |--- user authenticates --->|
      |                         |<-- redirect URI + code ---|
      |<-- OS delivers callback ----------------------------|
      |-- POST code + verifier ---------------------------->|
      |<---------------- access token / ID token -----------|
      |                         |                           |
```

The app generates a random `code_verifier`, stores it in the login transaction's state, and computes `code_challenge` to send in the authorization request. The authorization server associates the challenge with the authorization code. Upon receiving the callback, the app sends the code and verifier to the token endpoint. The authorization server issues tokens only if the verifier matches the stored challenge.

Callbacks typically contain `code` and `state`, or error parameters such as `error`. A callback is external input entering the app; the OS delivering the URI to the legitimate app does not by itself prove the response is valid. The app must validate the transaction and tokens before creating a login session.

## 2. How Do Other Apps Hijack Callbacks?

A custom URI scheme is an app-defined scheme, such as `com.example.store:/oauth2redirect`. The app registers this scheme with the OS so it opens when a matching URI appears. On some platforms and configurations, another app can register the exact same scheme. When the callback is triggered, the OS may show an app chooser, route to the app registered first, or apply platform-specific resolution rules.

An attacker can install an app with the same scheme to receive the callback before the legitimate app does. If the callback contains an authorization code, the malicious app can read the code and attempt to send it to the token endpoint. If the flow lacks PKCE or the verifier is exposed, the code can be exchanged for an access token and potentially an ID token.

Example of an interceptable callback:

```text
com.example.store:/oauth2redirect?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

The malicious app does not need to know the user's password. It only needs to receive the response containing the code while the user finishes signing in. Depending on the implementation, callback hijacking can lead to:

- **Authorization code theft:** the attacker obtains the code before the legitimate app.
- **Session takeover:** if the code is exchanged for tokens, the attacker can access APIs within the granted permissions.
- **Forged or corrupted responses:** the malicious app can send a fake callback to trick the real app into misprocessing a transaction.
- **Denial of service:** the legitimate app fails to receive the callback or receives an unusable callback.
- **Information leakage:** callback parameters may be logged or forwarded to untrusted components if the app handles URIs carelessly.

A reverse-domain scheme like `com.example.store` reduces accidental developer naming collisions, but does not prove scheme ownership at the OS level. Other apps can still attempt to register the same scheme. Therefore, custom schemes must be paired with PKCE and additional transaction checks.

## 3. Common Types of Redirect URIs

Native apps can use several redirect URI types, each with different app-identification properties:

| Redirect URI type | Example | Characteristics and risks |
|---|---|---|
| Private-use/custom scheme | `com.example.store:/oauth2redirect` | Easy to integrate, but another app can register the same scheme on some platforms |
| Claimed HTTPS URI | `https://login.example.com/mobile/callback` | Bound to a verified domain and domain-to-app link; reduces the risk of another app receiving the callback |
| Loopback interface | `http://127.0.0.1:51004/callback` | Typically used for desktop native apps; the app temporarily opens a loopback listener, not standard for mobile |

**Custom schemes.** The app registers a custom scheme with the OS. Use an organization-namespaced scheme name and a clear callback path. Good naming reduces confusion but does not create strong ownership verification. Never transmit tokens directly inside the URI.

**Claimed HTTPS URIs.** The app declares an association between a domain and its package/bundle identity through platform verification mechanisms. On iOS, Universal Links rely on a domain association file; on Android, verified App Links rely on domain association and app verification. When properly verified, the OS has grounds to route URLs to the domain-authorized app. Misconfiguration or unverified associations can cause links to open in the browser or fall back to other behavior.

**Loopback redirects.** Common for desktop native apps. The app opens a listener strictly on the loopback interface using a dynamic port; the authorization server allows variable ports per the native app profile rules. Never open listeners on all network interfaces and do not treat loopback as the standard callback approach for iOS/Android apps.

When a claimed HTTPS redirect URI with verified domain association can be deployed, it helps reduce callback contention. With custom schemes, PKCE remains a mandatory defense in the native app Authorization Code Flow.

## 4. How PKCE Prevents Code Theft

PKCE (Proof Key for Code Exchange, RFC 7636) binds an authorization code to a random secret known only to the app that initiated the transaction. This secret is `code_verifier`; the app sends the derived value `code_challenge` in the authorization request.

With the `S256` method, the app computes:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Illustrative authorization request:

```text
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.store%3A%2Foauth2redirect&
  scope=openid%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256
```

When the token request is sent, the app supplies the original verifier:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-client&
code=AUTHORIZATION_CODE&
redirect_uri=com.example.store%3A%2Foauth2redirect&
code_verifier=ORIGINAL_RANDOM_VERIFIER
```

The authorization server recomputes the challenge from the verifier and matches it against the challenge bound to the code. A malicious app may receive the code via a custom scheme, but without obtaining the verifier, it cannot complete the code exchange.

For PKCE to protect effectively:

- Generate the verifier with a cryptographic random number generator of sufficient length and entropy per RFC 7636.
- Use `S256`; do not use `plain` when `S256` is available.
- Generate a fresh verifier for every authorization request; never reuse it across logins.
- Keep the verifier in storage appropriate for the transaction lifecycle—never place it in redirect URIs, logs, analytics, or the clipboard.
- Send the verifier only to the token endpoint over HTTPS when exchanging the matching authorization code.
- The authorization server must require PKCE for public native clients and reject mismatched verifiers.

PKCE protects the code exchange. It does not stop a malicious app from causing the legitimate app to miss the callback, does not authenticate the response issuer on its own, and does not replace `state`, `nonce`, or ID Token signature checks. If the verifier leaks alongside the code, its protection is lost.

## 5. Roles of `state`, `nonce`, and Issuer

These three controls address distinct concerns within an OIDC transaction:

| Value | Where it is used | Purpose |
|---|---|---|
| `state` | Authorization request and callback | Binds the response to the app-initiated transaction, preventing CSRF and unsolicited responses |
| `nonce` | Authorization request and ID Token | Binds the ID Token to a specific authentication request, mitigating ID Token replay |
| Issuer (`iss`) | Authorization server config and response/token | Confirms the response came from the selected authorization server, mitigating authorization server mix-up |

The app generates a random `state`, stores it with the pending transaction, and performs an exact comparison when the callback arrives. Each `state` is single-use; responses missing `state`, having a wrong `state`, or already processed must be rejected. Never use a static value across transactions.

In OIDC, the app generates a random `nonce` and matches it against the `nonce` claim inside the verified ID Token. `nonce` binds the ID Token to the login request. Do not accept an ID Token simply because the callback carried a valid authorization code.

For clients capable of working with multiple authorization servers, the app must defend against authorization server mix-up. The issuer configuration must be bound to the initial transaction. When the authorization response includes the `iss` parameter per RFC 9207, verify it matches the chosen issuer. Separate redirect URIs per authorization server can serve as an additional isolation measure. Never choose a token endpoint based on untrusted data in the callback.

PKCE, `state`, `nonce`, and issuer validation should be viewed as complementary layers. PKCE binds the code to the verifier; `state` binds the callback to the transaction; `nonce` binds the ID Token to the OIDC request; issuer validation identifies the right authorization server.

## 6. Secure Callback Handling on the Device

Callbacks are untrusted input even when the URI is delivered by the OS to the legitimate app. Another app, web page, or device component could craft a callback-like URI. The app must parse the URI under a strict contract before using any parameter.

Callback processing can follow this order:

1. **Confirm the route.** Process only the registered scheme/host/path for the right client. Reject URIs with different routes or anomalous structures.
2. **Parse parameters strictly.** Require the expected response format, such as `code` and `state`, or `error` and `state`. Reject duplicate parameters, missing values, malformed encoding, or invalid combinations of `code` and `error`.
3. **Match the pending transaction.** Look up the transaction by `state`, ensuring the `state` is unexpired and unused. Never create a new transaction simply because a callback arrived.
4. **Confirm the selected issuer.** Check the response issuer if provided by the profile and retrieve the token endpoint from trusted configuration stored in the transaction.
5. **Exchange the code with PKCE.** Send the code, redirect URI, and corresponding verifier to the token endpoint. Never send the code to an endpoint specified by the callback itself.
6. **Verify tokens.** For OIDC, verify the ID Token signature, issuer, audience, expiration, and `nonce` per OIDC rules. Validate the access token as appropriate for the resource server and its profile.
7. **Complete the transaction once.** Mark the `state`/code used and delete the verifier and temporary data once the transaction concludes; create local login state only after verification succeeds.

Never automatically open an arbitrary URL taken from callback parameters. Avoid turning the callback into an open redirect, and never put codes or tokens into error messages, telemetry, or app logs. If the callback carries an OAuth error, handle it in the context of the verified transaction and show an appropriate message without disclosing sensitive details.

## 7. Redirect URIs Must Match Registration

The authorization server must match the redirect URI against the registered value per exact profile rules and security policies. The app should never construct redirect URIs from external input or accept every path on a domain.

Common mistakes include:

- Allowing overly broad wildcards in redirect URIs, enabling callbacks to route to attacker-controlled paths.
- Using a generic custom scheme such as `myapp` without a dedicated namespace.
- Allowing callback URLs with arbitrary hosts or paths because only the scheme is checked.
- Using different redirect URIs in the authorization request and token request.
- Accepting URIs with duplicate parameters or differing encodings that cause parser discrepancies.
- Using a callback URL capable of forwarding the authorization code to another domain.

In the Authorization Code Flow, the token request must send the exact same `redirect_uri` used in the authorization request when required by authorization server rules. Never change the callback between the two steps. Matching must be consistent between the authorization server and the app, avoiding cases where one side interprets a URL differently from the other.

## 8. Why Use the System Browser?

Native apps should use an external user-agent for authentication. The system browser isolates login sessions and browser protections from the app. The app does not need to read the user's password and cannot arbitrarily observe login content.

An app-controlled embedded WebView can let the app observe credentials, page content, cookies, or sign-in actions. It also makes it harder for users to distinguish a legitimate OP interface from a spoofed one. Therefore, native app best practices recommend using the system browser or an appropriate external user-agent.

Callback hijacking and WebView risks are distinct threats. Using the system browser protects the authentication step, while PKCE and secure redirect URIs protect the delivery of the authorization code back to the app. An implementation needs both layers.

## 9. Example Scenario and Defenses

Suppose app `Store` registers the custom scheme `com.example.store`. The user installs a malicious app `Coupon Helper`, which registers the exact same scheme. When the user signs in to Store, the authorization server redirects the authorization code to the callback. The OS may route the URI to Coupon Helper or ask the user to choose an app.

If Store does not use PKCE, Coupon Helper can attempt to exchange the code at the token endpoint. If Store uses PKCE `S256` and keeps the verifier secure, Coupon Helper receives only the code and lacks the verifier, so it cannot exchange the code. Store must still check `state` to ensure the callback belongs to a Store-initiated transaction and verify the ID Token/`nonce` before creating a session.

If Store uses a claimed HTTPS redirect URI with verified domain association, the OS has grounds to route the callback to the domain-authorized app. This reduces the risk of another app registering the same custom scheme. Still, Store must use PKCE, `state`, and token validation because redirect URIs do not replace protocol checks.

## 10. Implementation Mistakes to Avoid

- **Relying on a custom scheme to authenticate the receiving app:** a scheme name is not proof of ownership. Combine with claimed HTTPS where appropriate and always use PKCE.
- **Skipping PKCE for native public clients:** codes can be stolen and exchanged for tokens. Enforce PKCE `S256` for the Authorization Code Flow.
- **Putting the verifier in callbacks or insecure storage:** an attacker obtaining both code and verifier bypasses PKCE protection.
- **Ignoring `state`:** the app might process responses not tied to an initiated transaction. Generate a random `state`, match it, and enforce single use.
- **Ignoring `nonce` in OIDC:** the ID Token may not belong to the current authentication request. Verify `nonce` after validating the ID Token.
- **Trusting issuer or token endpoint from the callback:** can cause authorization server mix-up or send the code to an attacker's endpoint. Use issuer configuration bound to the transaction.
- **Accepting broad redirect URIs:** callbacks may redirect to another app or website. Register exact URIs and enforce strict matching.
- **Using an embedded WebView to collect login credentials:** increases the app's ability to observe credentials. Use an external user-agent.
- **Signing in immediately upon receiving a code:** the code has not been exchanged with the verifier and tokens have not been verified. Create a session only after all checks finish.
- **Logging codes or tokens:** logs can become a credential leakage channel. Mask or strip sensitive data in logs and telemetry.

## 11. Callback Protection Checklist

Before releasing a mobile app using OAuth/OIDC, the development team should confirm:

- [ ] The app uses the Authorization Code Flow with PKCE `S256`.
- [ ] The verifier has sufficient entropy, is freshly generated per transaction, and is never exposed.
- [ ] Redirect URIs are registered accurately; claimed HTTPS URIs with verified domain association are prioritized when supported by the platform.
- [ ] If using a custom scheme, the scheme has a dedicated namespace and the team understands it does not prove ownership.
- [ ] The app launches an external user-agent instead of collecting credentials in an embedded WebView.
- [ ] Callbacks accept only routes and parameters matching the contract; duplicate, missing, or malformed parameters are handled safely.
- [ ] `state` is randomly generated, matched against the pending transaction, and used only once.
- [ ] OIDC `nonce` is matched inside the verified ID Token.
- [ ] Issuer and token endpoint come from trusted configuration; responses are checked to prevent authorization server mix-up.
- [ ] Token requests use the exact redirect URI and verifier of the corresponding transaction.
- [ ] ID Tokens are verified for signature, issuer, audience, expiration, and `nonce` before creating a session.
- [ ] Authorization codes, verifiers, access tokens, and ID tokens do not appear in logs, analytics URLs, or error messages.
- [ ] Tested on a device with another app registering the same custom scheme, as well as forged callbacks, replay, invalid `state`, and invalid issuer cases.

Callback interception is a risk stemming from the OS routing URIs among multiple apps that may claim the same scheme. PKCE `S256` ensures an intercepted authorization code alone is insufficient to obtain tokens; verified redirect URIs, `state`, `nonce`, and issuer validation ensure the response belongs to the right transaction and the right authorization server. The app should create a session only after all of these checks succeed.
