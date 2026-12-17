# Implicit Flow in OIDC and the Risks to Understand

OpenID Connect (OIDC) defines multiple ways for a client to receive authentication results from an OpenID Provider (OP). **Implicit Flow** is a flow in which the OP returns the ID token directly in the authorization response to the user agent, typically placing the parameters in the URL fragment. If the client also requests an access token, that token is returned directly in that same response. The client does not receive an authorization code and does not exchange a code at the token endpoint.

This flow was once useful for applications running entirely in the browser when calling a token endpoint from a backend was inconvenient. However, tokens are transferred over the browser's front-channel, where JavaScript, extensions, browsing history, tracking scripts, or malicious code can observe them. Exposed bearer access tokens can be replayed. Because of these risks, the OAuth 2.0 Security Best Current Practice (RFC 9700) recommends against using the Implicit Grant for new applications; the modern choice is **Authorization Code Flow with PKCE**. OIDC Core still describes Implicit Flow for understanding and maintaining legacy systems, yet its presence in the specification does not mean it should be chosen.

## 1. What Is Implicit Flow?

Implicit Flow is an OIDC authentication flow where the authentication result is returned directly from the authorization endpoint to the client through the user agent. The response contains an ID token; depending on the response type, it may also contain an access token. Because there is no authorization code, the client performs no code exchange step at the token endpoint.

In OIDC, the characteristic response types of Implicit Flow are:

| `response_type` | Returned Result | Meaning |
|---|---|---|
| `id_token` | ID token | Client receives proof of user authentication. |
| `id_token token` | ID token and access token | Client receives an ID token to authenticate the user and an access token to call a resource server. |

`response_type=token` alone is typically the OAuth 2.0 Implicit Grant, not a complete OIDC response type because it does not request an ID token. OIDC can use other combined response types in Hybrid Flow, such as `code id_token` or `code id_token token`; those cases include an authorization code and are not pure Implicit Flow.

Implicit Flow typically uses `response_mode=fragment`: the OP redirects the browser to the redirect URI with parameters placed after `#`. Fragments are not sent in HTTP requests to the web server, yet they remain present in the browser environment and can be read by JavaScript on the callback page.

## 2. Participating Components

- **End User:** the person logging in who may approve access permissions.
- **Client / Relying Party (RP):** the application requesting authentication and receiving the ID token. In Implicit Flow, the client is usually an application running inside the user agent.
- **OpenID Provider (OP):** authenticates the user, enforces policy/consent, and issues the ID token; may issue an access token if requested by the response type.
- **Resource Server:** the API receiving the access token and validating the token/permissions if the client is granted an access token.
- **User Agent:** typically a browser that redirects to the OP and returns to the callback.

OIDC uses OAuth 2.0 as its authorization foundation while adding an identity authentication layer. In Implicit Flow, the ID token is the authentication result intended for the client; the access token, if returned, is intended for the resource server. The two tokens have different recipients and purposes. Never use an ID token instead of an access token to call an API.

## 3. Step-by-Step Operation

An application requesting `response_type=id_token token` may proceed as follows:

1. The client generates a random `state` to bind the response to the initiated transaction. Because this is OIDC Implicit Flow, the client must generate a random `nonce` for the authentication request.
2. The client redirects the browser to the OP's authorization endpoint with `client_id`, `redirect_uri`, `response_type=id_token token`, a scope containing `openid`, `state`, `nonce`, and other required parameters.
3. The OP authenticates the user per policy, potentially requiring a password, passkey, MFA, or federated authentication; the OP handles consent if needed.
4. If the request is valid, the OP redirects the browser to the redirect URI. The response typically contains the ID token, access token, token type, lifetime, and state in the URL fragment.
5. The browser-side application reads the fragment, verifies state, and verifies the ID token per OIDC. The client must match the nonce in the ID token against the nonce stored for the transaction.
6. If an access token is returned, the client sends it only to the intended resource server. The resource server validates the access token and permissions under its own contract.
7. The client strips sensitive data from the URL, does not log tokens, and creates an application session after verification succeeds.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Browser Client
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>C: Generate state and nonce
    C->>OP: Authorization request, response_type=id_token token
    OP->>U: Authenticate and consent
    U->>OP: Complete authentication
    OP-->>C: Redirect callback with ID token, access token, and state in fragment
    C->>C: Verify state, signature, issuer, audience, exp, and nonce
    C->>API: API request with access token (if issued)
    API->>API: Verify access token and permissions
    API-->>C: Permitted data
```

The core difference compared to Authorization Code Flow is that tokens are returned immediately in the authorization response. There is no authorization code, no `code_verifier`, and no code exchange at the token endpoint.

## 4. Authorization Request and Response Example

An OIDC Implicit Flow request might look like this (values are illustrative only):

```text
GET /authorize?
  response_type=id_token%20token&
  client_id=browser-app&
  redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback&
  scope=openid%20profile%20tasks.read&
  state=st_7f2a...&
  nonce=no_91bc...
```

After the user authenticates, the OP might redirect the browser back to:

```text
https://app.example.net/callback#
  id_token=eyJ...&
  access_token=eyJ...&
  token_type=Bearer&
  expires_in=3600&
  state=st_7f2a...
```

In practice, the URL is transmitted on a single line and values are properly URL-encoded. The exact response depends on the response type, response mode, and OP implementation. The client must check state, verify the ID token, and apply the proper rules to the access token before use.

With `response_type=id_token`, the response contains an ID token without an access token. The application can authenticate the user, yet it cannot obtain an access token from that response itself to call APIs. If API access is needed, the client must use an appropriate OAuth flow to obtain an access token.

## 5. Role of State and Nonce

Implicit Flow needs to protect both the redirect transaction and the authentication response:

| Value | Where Sent? | Where Checked by Client? | Purpose |
|---|---|---|---|
| `state` | Authorization request; OP echoes it back in the authorization response. | Callback before processing the response. | Binds the callback to the initiated transaction, mitigating CSRF and response injection. |
| `nonce` | Authentication request; OP puts the corresponding value into the ID token. | Inside the ID token after verifying the token. | Binds the ID token to the specific authentication request, reducing the risk of ID token replay or swapping. |

Clients should generate unique state and nonce values for each login using a CSPRNG, store them bound to the exact session/transaction, and use them once. The received state must match the pending value exactly. The nonce in the ID token must match the nonce sent in the authentication request. Either missing or mismatching is grounds to reject the response.

Nonce is a mandatory parameter in OIDC Implicit Flow per OIDC Core. State is a redirect transaction protection measure and must be used per OAuth/OIDC security guidance. The two values do not replace each other: state binds the callback; nonce binds the ID token to the authentication request.

State and nonce do not make an access token safe if the token is stolen after the client receives the response. Nor do they replace signature, issuer, audience, or expiration verification of the ID token.

## 6. Verifying the ID Token in Implicit Flow

Because the ID token is received directly from the authorization endpoint, the client must verify it thoroughly before creating a login session. Never merely decode the payload and trust the claims. Key steps include:

1. **Verify format and signature.** Use public keys from the trusted OP's JWKS URI; accept only configured and permitted signing algorithms.
2. **Verify issuer (`iss`).** The value must exactly match the issuer configured for the OP.
3. **Verify audience (`aud`).** The audience must contain the application's `client_id`. If multiple audiences exist, verify `azp` per OIDC rules.
4. **Verify time claims.** Verify `exp`, `iat`, and related time conditions; allow only a small clock skew within policy bounds.
5. **Verify nonce.** Match the nonce in the ID token against the value stored for that exact authorization request.
6. **Verify hash claim if an access token is present.** When an access token is returned with the ID token in Implicit Flow, verify `at_hash` per OIDC rules to bind the access token to the ID token.
7. **Identify the user.** Use the `iss` and `sub` pair as the stable identifier within the issuer's scope; do not rely solely on email or display name.

The ID token only confirms identity information and authentication context for the client. If the response includes an access token, the resource server must verify the access token independently, including issuer, audience, expiration, and scopes/permissions. A valid ID token signature does not prove the access token is valid, nor does it grant API access permissions.

## 7. Why Does Implicit Flow Carry High Risk?

### Tokens Traverse the Front-Channel

In Implicit Flow, the ID token and potentially the access token are placed in a redirect response via the user agent. This sends tokens through an environment where many components can observe or manipulate them: the browser, JavaScript, extensions, analytics scripts, error trackers, and pages loaded in the same context.

With fragments, the browser does not send the part after `#` in HTTP requests to the web server. However, JavaScript on the callback page can still read the fragment. XSS, third-party scripts, or malicious code on the device can extract tokens. Therefore, the fact that fragments do not appear in server URL access logs does not mean tokens are kept secret.

### Bearer Access Tokens Can Be Replayed

If an access token is exposed, an attacker can send the token to the API within the token's lifetime and permission scope. `state` and `nonce` cannot prevent reuse of an access token once it has been captured. The token can be replayed from another device or process unless a sender-constrained mechanism is used.

### No PKCE Binding for an Authorization Code

Implicit Flow issues no authorization code, so there is no code exchange step and no PKCE in the standard model. `nonce` protects the ID token response, yet it provides no mechanism binding an access token to a client holding a secret. This is a critical distinction: PKCE protects the code exchange in Authorization Code Flow; nonce protects the relationship between an OIDC request and the ID token.

### No Client Authentication at the Token Endpoint

Because it does not call the token endpoint to exchange a code, Implicit Flow lacks a confidential client authentication step at the token endpoint. For applications that need to hold tokens on a backend and authenticate the client with a secret, private key, or certificate, Authorization Code Flow is a better fit.

### Harder Token Lifecycle Management

Implicit Flow typically does not issue refresh tokens in common usage patterns. When an access token expires, the application may have to re-initiate the flow or rely on legacy silent authentication mechanisms. Mechanisms running inside hidden iframes can break when browsers block third-party cookies or tighten cross-site tracking policies. Keeping long-lived tokens in the browser also amplifies the impact of XSS.

## 8. Specific Risks and Mitigations

| Risk | Impact | Required Controls |
|---|---|---|
| XSS on callback | Malicious scripts read ID token/access token from the fragment. | XSS defenses, strict CSP, minimal callback page, load no third-party scripts. |
| Tokens stored or sent to telemetry | Tokens may appear in history, error reports, or analytics systems. | Never log tokens, clean URL after processing, scrub sensitive data across observability layers. |
| Bearer token theft | Attackers can call APIs on behalf of the client within token scope. | Avoid front-channel tokens; if supported by architecture, use sender-constrained tokens; restrict scopes and lifetimes. |
| Response injection/CSRF | Response from another transaction could be attached to the current session. | Random state bound to session, single-use check, and reject mismatched state. |
| ID token replay | Old token could be used in a different transaction. | Per-request nonce and verify nonce inside the ID token. |
| Open redirect or broad redirect URI | Responses could be redirected to untrusted destinations. | Register and match redirect URIs exactly; disallow arbitrary redirects. |
| Issuer mix-up | Client could accept a response from a different OP. | Bind expected issuer to transaction; verify `iss` and trusted OP configuration. |
| Wrong audience | Client or API accepts a token intended for a different recipient. | Client checks `aud`/`azp` in ID token; API checks audience of access token. |
| Silent authentication depending on third-party cookies | Background login fails or login state becomes inconsistent. | Do not rely on hidden iframes as the default solution; use code flow and well-designed app sessions. |

These measures mitigate risk, yet they do not turn Implicit Flow into an equivalent of Authorization Code + PKCE. The architectural weakness remains that tokens are returned over the front-channel.

## 9. Comparing Implicit Flow with Authorization Code Flow + PKCE

| Criterion | OIDC Implicit Flow | Authorization Code + PKCE |
|---|---|---|
| Authorization response | Returns ID token and possibly access token directly. | Returns authorization code. |
| Token endpoint | No code exchange at token endpoint. | Client sends code and verifier to token endpoint to obtain tokens. |
| Token location | Tokens may appear in the front-channel/fragment. | Tokens are returned in the token request step after code exchange. |
| PKCE | Not applicable in implicit model since there is no code. | Binds authorization code to verifier; uses S256. |
| Client authentication | No client authentication step at token endpoint. | Confidential clients can authenticate at token endpoint; public clients use PKCE without embedded secrets. |
| Token exposure risk | Higher because tokens pass through the user agent. | Avoids placing tokens directly in the callback URL; still requires protecting tokens at client and API. |
| Operational capability | Often harder to manage refresh and modern silent authentication. | Better suited for refresh token management, rotation, and BFF. |
| Recommendation | Maintain legacy compatibility only until replacement is possible. | Preferred choice for new applications. |

Authorization Code Flow is not automatically secure if misimplemented. Clients still need exact redirect URIs, state, PKCE S256, ID token verification, token protection, and session management. However, passing only an authorization code across the front-channel and exchanging tokens at the token endpoint avoids putting access tokens directly into callback URLs.

## 10. Selection by Application Type

- **Backend web app:** use OIDC Authorization Code Flow. The backend handles the callback, exchanges the code at the token endpoint, verifies the ID token, and keeps access/refresh tokens server-side. The browser receives a secure session cookie.
- **SPA:** use Authorization Code Flow with PKCE S256. Where possible, consider Backend for Frontend (BFF) so tokens never have to live in JavaScript; if the SPA holds tokens itself, enforce XSS defenses and limit lifetimes/storage.
- **Mobile:** use the system browser with Authorization Code + PKCE S256 and protected callback URIs. Never embed a client secret in the app package.
- **Desktop:** use Authorization Code + PKCE, loopback or registered URI callbacks, and per-transaction state verification.
- **Service-to-service:** when there is no interactive user, use Client Credentials or workload identity; never use Implicit Flow.

If a legacy system still uses Implicit Flow, build a migration plan: identify the clients and OPs involved, verify support for Authorization Code + PKCE, update the response type, move token handling to the token endpoint, update callbacks, and test state/nonce. Never just swap `response_type` without fixing verifier storage, callback handling, and token verification.

## 11. When Must Implicit Flow Be Understood and Maintained?

Implicit Flow can still appear in legacy documentation, older SPA applications, or integrations with OPs that only support older response types. Operators need to understand the flow to recognize tokens in fragments, investigate logs, verify ID tokens, and plan replacements.

When it cannot be removed immediately, restrict clients and scopes, keep access token lifetimes short, use state and nonce properly, verify signature/issuer/audience/exp/at_hash, minimize third-party JavaScript, defend against XSS, never log tokens, and monitor for anomalous usage. These are transitional mitigations, not a reason to choose implicit for new applications.

## 12. Scenario Example

A legacy SPA redirects the user to the OP with `response_type=id_token token`. After login, the OP returns an ID token and an access token in the fragment. The SPA reads the fragment, verifies the ID token, and uses the access token to call an API. Meanwhile, the callback page loads a third-party analytics library. If that library or an XSS vulnerability is compromised, a script can read the fragment before the application cleans the URL and exfiltrate the access token.

An attacker can use the stolen access token to call the API until the token expires or a revocation mechanism detects it. Valid state and valid nonce during the initial login do not prevent subsequent replay of the access token. This shows that state/nonce protect transaction and ID token binding, while protecting bearer access tokens requires other controls.

When migrating to Authorization Code + PKCE, the OP returns only a code via the callback. The SPA retains the verifier for the transaction, checks state, and then sends the code and verifier to the token endpoint. Tokens are returned at the code exchange step; the client verifies the ID token and uses the access token. With a BFF, the backend can retain tokens and issue only a session cookie to the browser, reducing the tokens accessible to JavaScript.

## 13. Principles to Remember

1. OIDC Implicit Flow returns the ID token directly in the authorization response; it may also return an access token if requested by the response type.
2. Characteristic response types are `id_token` and `id_token token`; `token` alone is the OAuth Implicit Grant, not a complete OIDC authentication response.
3. Responses typically use fragments; fragments are not sent in HTTP requests, yet JavaScript on the page can still read them.
4. Nonce is mandatory in OIDC Implicit Flow per OIDC Core; state binds the callback to the transaction and helps defend against CSRF/response injection.
5. The client must verify the ID token's signature, issuer, audience, expiration, and nonce; verify `at_hash` when an access token is returned with the ID token per OIDC rules.
6. The ID token is for the client; the access token is for the resource server and must be validated separately by the API.
7. Front-channel tokens risk exposure via XSS, third-party scripts, extensions, logs, or telemetry; leaked bearer tokens can be replayed.
8. Implicit Flow has no authorization code exchange step and no PKCE; state/nonce do not replace PKCE's code-binding protection.
9. For new applications, prefer Authorization Code Flow with PKCE S256; use a BFF when keeping tokens out of the JavaScript environment.

Understanding Implicit Flow helps identify and protect legacy systems, while new implementations should target Authorization Code + PKCE. Keep tokens off the front-channel whenever possible, verify every response per OIDC, and design session/token lifecycles suited to the web, mobile, or service model in use.
