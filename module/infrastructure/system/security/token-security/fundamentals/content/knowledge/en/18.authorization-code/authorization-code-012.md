# Error response from authorization endpoint

When an application uses the **OAuth 2.0 Authorization Code Flow**, the browser is redirected to the **authorization endpoint** of the authorization server (AS). If the user approves and conditions pass, the AS returns an **authorization code** to the application so the client can exchange it for tokens at the token endpoint. Yet not every request succeeds: the user may deny consent, the client may request an invalid scope, a login session may not exist, or the AS may experience a temporary outage. In those cases, the AS must return a protocol-compliant **authorization error response**—and even more critically, know **when it is allowed to redirect back to the client and when it must never redirect**.

For example, suppose a client sends `redirect_uri=https://attacker.example.net/receive` instead of the registered callback. If the AS "returns the error to the client" by redirecting the browser to that malicious URI, it creates an **open redirect/phishing** vector and can facilitate leaking authorization flow data. Therefore, **verifying the client and redirect URI before creating an error redirect** is a trust boundary, not a UI detail.

This lesson belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It clarifies how errors are generated and handled at the authorization endpoint in OAuth 2.0/OIDC, and how they relate to `state`, PKCE, issuer, consent, scope, audience, access/refresh tokens, JWT/opaque tokens, storage, revocation, and preventing token theft, substitution, or replay.

**Key message:** an authorization endpoint error is **not** a token endpoint error; errors may be returned via **front-channel redirect** only when the **redirect URI has been verified as trusted**. The client must check `state` and request context **even when receiving only an error**, never letting browser-supplied parameters change login status or grant permissions.

## 1. Placing error responses in the Authorization Code Flow

The Authorization Code Flow has two communication channels:

1. **Front-channel:** the browser moves from the client to the AS's `/authorize` endpoint, then receives a redirect back to the client's callback. The browser can inspect parameters in URLs/HTML forms.
2. **Back-channel:** the client sends the authorization code and `code_verifier` to the **token endpoint** over HTTPS to obtain an access token, and optionally an ID token/refresh token depending on flow and policy.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server

    U->>C: Click "Connect account"
    C->>C: Generate state and PKCE code_verifier/challenge
    C-->>B: Redirect to AS /authorize
    B->>AS: response_type=code, client_id, redirect_uri, scope, state, PKCE
    AS->>AS: Verify client and redirect_uri
    alt Client or redirect_uri untrusted
        AS-->>B: Direct error page at AS (never redirect to supplied URI)
    else Valid Redirect URI
        AS->>AS: Check request, login, consent, policy
        alt Authorization granted
            AS-->>B: Redirect callback?code=...&state=...
            B->>C: Success callback
            C->>AS: POST /token with code and code_verifier
            AS-->>C: Token response per grant
        else Authorization error
            AS-->>B: Redirect callback?error=...&state=...
            B->>C: Error callback; no code present
            C->>C: Check state then handle error
        end
    end
```

**Note:** a callback receiving `error` from the authorization endpoint **has no valid authorization code** to exchange for tokens. Do not attempt to call the token endpoint with the error string or a stale code from the session. Conversely, errors at `/token` are returned directly to the HTTP client calling the token endpoint, usually as JSON, **not as a redirect to the callback**.

## 2. Standard structure of an authorization endpoint error response

In the Authorization Code Flow, **RFC 6749 (Section 4.1.2.1)** defines the error parameters:

| Parameter | Meaning | Required? | Safe usage |
| --- | --- | --- | --- |
| `error` | Machine-readable error code, such as `access_denied` or `invalid_scope` | **Yes**, when returning a standard error response | Client matches against an allowlist of supported error codes |
| `error_description` | Additional text helping the client understand the error | **No** | Never include secrets/PII; UI must not render raw HTML |
| `error_uri` | URI pointing to documentation explaining the error | **No** | Point to trusted docs; never take URLs from attackers |
| `state` | Value sent by the client in the authorization request | **Required in response if initial request had `state`** | Client exact-matches saved `state` and session binding |

Field values have RFC syntax constraints; parameters must be **properly URL-encoded**. `error_description` is *diagnostic* information, not trusted input for authorization decisions. Clients should show user-friendly messages mapped **internally by the application from the error code**, rather than trusting verbatim text from the URL.

Example where the user denies access:

```http
HTTP/1.1 302 Found
Location: https://client.example.test/oauth/callback?error=access_denied&state=qB91L7EXAMPLE
Cache-Control: no-store
```

`https://client.example.test/oauth/callback` must be a **redirect URI verified by the AS from client registration**, not an arbitrary URL. `state=qB91L7EXAMPLE` is only a readable placeholder; real values need proper entropy, binding to the authorization request, and **must never be used as an API credential**.

Another example with an optional description:

```http
HTTP/1.1 302 Found
Location: https://client.example.test/oauth/callback?error=invalid_scope&error_description=Requested%20scope%20is%20not%20allowed&state=qB91L7EXAMPLE
Cache-Control: no-store
```

Do not disclose "user A lacks role X" or internal AS details to every client via `error_description`. Record technical reasons in a separate audit log; public responses only need enough for the client to pick its next action.

### 2.1. Using query, fragment, or form POST?

- **Standard Authorization Code Flow:** parameters on the redirect back to the client sit in the **query** of the redirect URI, e.g., `?error=access_denied&state=...`.
- **Legacy Implicit Flow** in OAuth 2.0 used **fragments** per profile rules; do not copy that into the code flow. For new systems, prefer Authorization Code + PKCE over implicit flow.
- **OIDC `response_mode=form_post`** and other AS/client-supported response modes can deliver data **via an auto-submitted HTML form POST** to the redirect URI. That is a distinct profile/extension requiring proper handlers and cookie/CSRF policies.

**Never select a mode based solely on an attacker-supplied `response_mode`.** The AS must confirm that the mode is supported and matches `response_type`/client registration. The client must know whether callbacks arrive via GET or POST, and reject responses outside an initiated flow session.

## 3. Which errors are redirected, and which must be displayed directly at the AS?

This is the most critical distinction in this lesson.

### 3.1. Mandatory precondition before redirecting an error

The AS must be able to confirm a **valid client and valid redirect URI** per client registration and policy. Situations failing this requirement include:

- `client_id` missing, invalid, or failing to map to a registered client.
- `redirect_uri` required yet missing, or syntactically malformed.
- `redirect_uri` mismatches registered URIs/policy.
- `redirect_uri` contains a fragment, wildcard, or disallowed path/host per profile.
- Unable to determine a safe redirect URI from registration when the request lacks sufficient info.

Whenever a **trusted redirect URI cannot be confirmed**, the AS **must not redirect the browser to the invalid URI**. Instead, the AS returns an **error page directly on the AS origin** or another safe direct response, never forwarding the browser to an untrusted request-supplied target.

```mermaid
flowchart TD
    A["AS receives /authorize"] --> B{"client_id identifies a registered client?"}
    B -->|No| LOCAL["Display error directly at AS; never redirect"]
    B -->|Yes| C{"redirect_uri verified against registration?"}
    C -->|No| LOCAL
    C -->|Yes| D{"Request/response_type/scope/PKCE valid?"}
    D -->|No| ERROR["Redirect error + state to verified URI"]
    D -->|Yes| E{"Login, consent, and policy pass?"}
    E -->|No| ERROR
    E -->|Yes| OK["Redirect code + state to verified URI"]
```

**Dangerous mistake:**

```java
// WRONG: Client supplies any URI and AS redirects errors there.
String redirect = request.getParameter("redirect_uri");
return redirect302(redirect + "?error=invalid_request");
```

If an attacker sets `redirect_uri=https://evil.example.net/collect`, the code above turns the AS into an **open redirector**. An error does not make an invalid redirect URI a safe destination.

### 3.2. When may `error=invalid_request` be redirected?

`invalid_request` does not automatically mean "render error page at AS." For instance, if `scope` is malformedly duplicated, `response_type` is missing, or the PKCE challenge is invalid, **yet the client and redirect URI have been verified**: the AS can return an **authorization error redirect** to that exact registered URI.

Conversely, if `redirect_uri` itself is untrusted or `client_id` is unresolved, **never redirect even though the logical error code is also `invalid_request`**. How the response is delivered depends on **whether the redirect target is trusted**, not merely the error code name.

| Case | Does the AS have a trusted redirect URI? | Response behavior |
| --- | --- | --- |
| `client_id` does not exist | No | Direct error page at AS |
| `redirect_uri` points to unknown host | No | Direct error page at AS |
| `redirect_uri` malformed or mismatched | No | Direct error page at AS |
| Unsupported `response_type` | Yes | Redirect `error=unsupported_response_type` |
| Client not permitted to use code flow | Yes | Redirect `error=unauthorized_client` |
| Invalid requested scope | Yes | Redirect `error=invalid_scope` |
| User clicks "Deny" | Yes | Redirect `error=access_denied` |
| User not logged in with OIDC `prompt=none` | Yes | Redirect OIDC error `login_required` |
| Temporary AS error while processing authorization | Yes | Redirect `error=temporarily_unavailable` or appropriate code |

The "Yes" rows assume **both client and redirect URI were verified from registration**, not merely that a URL string parsed cleanly.

### 3.3. Exact matching of redirect URIs and profile exceptions

In modern secure OAuth designs, the AS should/must perform **exact redirect URI matching against registration and profile**. Never open wildcards, substring checks, or "auto-normalize" hosts/paths for convenience:

```text
Registered:
  https://client.example.test/oauth/callback

Allowed:
  https://client.example.test/oauth/callback

Not equivalent by assumption:
  https://client.example.test.evil.net/oauth/callback
  https://evil.example.net/oauth/callback
  https://client.example.test/oauth/callback/another
  http://client.example.test/oauth/callback
  https://client.example.test/oauth/callback#fragment
```

**Native apps** may use **loopback IP** redirect URIs with a dynamic port exception per RFC 8252; this is a conditional exception for a specific profile, **not a broad rule waiving URI matching** for web clients. The AS must verify URIs against client registration and transport policies.

If the request **omits `redirect_uri`**, the AS may resolve the URI from registration when spec/profile and client registration allow. If it cannot pick one safely, the AS must never guess a callback target from `Referer`, `Host`, or arbitrary browser queries.

## 4. OAuth 2.0 error codes at the authorization endpoint

RFC 6749 (Section 4.1.2.1) defines these core codes for the code flow:

| `error` code | When does it occur? | What should the client do? |
| --- | --- | --- |
| `invalid_request` | Request misses/malforms required parameter, unsupported/bad syntax, duplicate params, or improper multiple mechanisms | Stop flow; fix request config/construction; never blindly retry as-is |
| `unauthorized_client` | Client is identified yet **not permitted to use this authorization method** | Block, inspect registration/grant policy; never force another disallowed flow |
| `access_denied` | Resource owner or AS **denies** the request | Respect decision; UI explains and lets user explicitly retry when suitable |
| `unsupported_response_type` | AS does not support obtaining authorization codes via requested response type | Check response type/profile; never arbitrarily fall back to implicit |
| `invalid_scope` | Requested scope is invalid, unknown, malformed, or exceeds allowed bounds | Adjust scope per registration/least privilege |
| `server_error` | AS hit an unexpected error preventing authorization completion | Report temporary failure; bounded user-initiated retry without looping |
| `temporarily_unavailable` | AS temporarily unable to handle requests due to overload/maintenance | Present appropriate notice; back off per policy |

#### `invalid_request`

For example, an authorization request contains two `redirect_uri` values or an ambiguous `response_type`. If the issue directly prevents verifying the redirect, the AS **never redirects to the bad URI**; if the redirect is valid and another parameter failed, it can send `error=invalid_request` to the callback.

#### `unauthorized_client` differs from `invalid_client`

`unauthorized_client` at the **authorization endpoint** states that the client **is not permitted to use the requested authorization flow**. `invalid_client` typically appears at the **token endpoint** when client authentication fails. An `/authorize` request with a nonexistent `client_id` also has the problem of **failing to establish a trusted redirect URI**, so an error redirect must never be abused.

#### `access_denied`

This is not necessarily a technical fault. A user may decide **not to grant permissions** to a third-party client, or the AS may deny per policy. The client must treat it as a **valid end of an ungranted flow**, never automatically relaunching authorization until the user clicks allow.

#### `invalid_scope`

Client requests:

```text
scope=orders:read orders:refund
```

yet registration allows only `orders:read` and policy rejects `orders:refund`. The AS may return `invalid_scope` when the request is invalid. Another AS might grant a **subset of scopes** under specific terms and policies, yet the client must use the **actually granted scope set**, never assuming all requested scopes were approved.

#### `server_error` and `temporarily_unavailable`

These codes exist because errors traverse an **HTTP redirect**: the AS cannot surface HTTP `500`/`503` as the final status at the client callback solely via a redirect (the browser sees `302` and the callback returns `200`). The **`error` parameter in the redirect** is the protocol signal. The client must inspect the `error` parameter after checking correlation.

### 4.1. Error codes from OIDC and extensions

When a request includes `scope=openid` and uses OIDC, the OpenID Provider may also return **Authentication Error Responses** per OIDC Core:

| OIDC code | Typical context | Proper handling |
| --- | --- | --- |
| `interaction_required` | User interaction required yet forbidden by request | Switch to interactive flow when user/policy allows |
| `login_required` | User needs to sign in / re-authenticate, e.g., `prompt=none` cannot be satisfied | Never loop silent login endlessly; trigger appropriate interactive flow |
| `account_selection_required` | User must choose an account | Allow interaction when appropriate |
| `consent_required` | Consent needed yet cannot complete silently | Show appropriate consent flow, respecting user's choice |
| `invalid_request_uri` or `invalid_request_object` | URI/request object fails matching OIDC profile | Fix integration/registration, never skip validation |
| `request_not_supported` or `request_uri_not_supported` | OP does not support that request delivery method | Switch to OP's published capabilities |

These codes **are not part of the seven core codes in OAuth 2.0 §4.1.2.1**. Clients must know whether they are using **plain OAuth**, **OIDC**, **PAR/JAR**, or another profile to map errors accurately. Never assume every AS emits every code in this table.

## 5. Common error scenarios in a real flow

### 5.1. User denies consent

1. Client generates `state` and PKCE, redirects user to AS.
2. AS validates client and redirect URI.
3. AS displays consent screen.
4. User clicks "Deny."
5. AS redirects to registered URI with `error=access_denied` and the original `state`.
6. Client verifies `state`, marks the flow finished, exchanges no code, and creates no API session.

**Do not treat `access_denied` as a critical system outage requiring automatic retries.** Denial is an intentional choice that must be respected.

### 5.2. Client requests scope outside registration

For example, third-party client `budget-app` is allowed only `accounts:read` yet sends `accounts:write`. If the redirect is verified, the AS may return:

```http
HTTP/1.1 302 Found
Location: https://budget.example.net/callback?error=invalid_scope&state=s93FEXAMPLE
```

The client must not disable scope checks or silently request broader scopes in a retry. Developers must inspect registration, grants, consent, and policies. If a sensitive scope requires review or step-up, the flow must go through the proper controls.

### 5.3. `prompt=none` in OIDC when not logged in

A client attempts a silent login check:

```text
response_type=code
scope=openid
prompt=none
state=<correlation>
```

If the OP cannot complete without user interaction, it may return `login_required` or a suitable OIDC code. The client should stop silent attempts and **transition to interactive login upon a valid user action/request**, avoiding redirect loops that render the page unusable.

### 5.4. Invalid PKCE challenge

PKCE (RFC 7636) protects authorization codes from being exchanged by someone lacking the matching `code_verifier`. At the authorization endpoint, the AS must verify:

- `code_challenge` has valid format for the method.
- `code_challenge_method` is supported/allowed; new designs prefer `S256`.
- Client/flow meets **mandatory PKCE policy** requirements.

If the challenge is malformed or missing when required and the redirect is verified, the AS may return `invalid_request` or a profile-compliant error code.

**Do not confuse where the error occurs:** `code_verifier` is presented at the **token endpoint**, not the authorization endpoint. If an authorization code carries a valid challenge yet the `code_verifier` sent during token exchange mismatches, that is a **token endpoint error**, usually `invalid_grant`—not an authorization error redirect.

### 5.5. Invalid Redirect URI

Client sends `redirect_uri=https://attacker.example.net/callback`. The AS must:

- Never redirect the browser to that address, **not even to report an error**.
- Never put an authorization code, access token, ID token, or secret state into that URI.
- Display a safe error at the AS with a generic message.
- Audit the request/registered client ID and mismatch reason per policy without logging credentials.

**Never fix this with wildcard redirect URIs** or matching like `contains("example.test")`.

## 6. Protecting `state` on both success and error paths

`state` is a value generated by the **client** and sent in the authorization request to correlate the response with the initiated session/context, commonly defending against **login CSRF, response injection, and cross-session binding errors**.

```text
Client creates:
  state_random = secureRandom(...)
  saved = {state_random, client_id, AS_issuer, redirect_uri,
           response_mode, PKCE verifier reference, created_at, expires_at}

AS response:
  ...?error=access_denied&state=state_random

Client callback:
  require session correlation exists
  and response state matches saved state
  and unexpired / unused
  only then process error or code
```

**The AS must echo the exact `state` value when `state` was sent in the authorization request** on valid error redirects, per RFC 6749. The client should enforce `state` or an equivalent profile defense, check **exact match**, bind to the user agent/session, and consume once.

### 6.1. Verify `state` before trusting the error

A callback such as:

```text
/oauth/callback?error=access_denied&state=made-up-by-attacker
```

does not prove it came from a flow the user just started. If the client accepts any `access_denied` and clears sessions or alters account links, an attacker can trigger **login/logout CSRF or session disruption**. **Check correlation first**; update flow state or display the outcome only when the response belongs to a real pending flow.

### 6.2. Do not treat `state` as a long-lived credential

- Generate `state` with a CSPRNG, high entropy, never sequential or predictable.
- Never put access tokens, refresh tokens, passwords, or PII in plaintext `state`/URLs.
- Store `state`/PKCE verifier per session or transaction with a short expiry.
- Process once and clean up `state` after valid success or error; prevent callback replay.
- Keep `state` out of logs, analytics, third-party scripts, and referrers; apply appropriate `Referrer-Policy` and avoid rendering secrets unnecessarily in responses.
- When a callback omits `state` even though the flow required `state`, **reject correlation** rather than "skipping for convenience."

If the AS renders an error directly on its own page due to an invalid redirect URI, **no callback reaches the client**, so the client may only see a timeout or abandoned flow. Clients should handle timeouts and let users restart without assuming permissions were granted.

## 7. Issuer identification and preventing OAuth mix-up

When a client integrates with **multiple AS/OPs**, receiving a callback with a matching `state` is not enough unless the system ties the response to the **AS that initiated the flow**. OAuth mix-up can trick a client into sending authorization codes or credentials to the wrong AS/token endpoint.

Countermeasures:

1. Client stores the **issuer/AS identity** in the authorization transaction.
2. Client uses distinct redirect URIs per AS when the model requires, or verifies the **authorization response issuer**.
3. When **RFC 9207** is supported, the AS includes `iss` in the authorization response (including error responses per profile), and the client must confirm `iss` matches the saved issuer.
4. Client sends authorization codes only to the **configured token endpoint of the trusted AS** for that transaction.
5. Client never reads token endpoints or JWKS URLs from arbitrary callback query parameters.

Example error callback with extension issuer identification:

```text
https://client.example.test/oauth/callback
  ?error=access_denied
  &state=qB91L7EXAMPLE
  &iss=https%3A%2F%2Fauth.example.test
```

**`iss` here is an RFC 9207 extension parameter**, not one of RFC 6749's four core error parameters. If the client enforces issuer identification, missing or mismatched `iss` must be rejected per profile and policy rather than accepting the callback solely because `state` matched.

In OIDC, checking the issuer inside the ID token is also crucial **after tokens are issued**, yet an error callback **has no valid ID token to substitute for authorization response issuer verification**.

## 8. Authorization endpoint errors vs. token endpoint errors: two different protocols

### 8.1. Direct comparison

| Criterion | Authorization endpoint (`/authorize`) | Token endpoint (`/token`) |
| --- | --- | --- |
| Channel | Browser / front-channel | HTTP client / back-channel |
| Typical code flow error format | Redirect to callback with `error`/`state` if URI is valid | JSON HTTP error response per RFC 6749 §5.2 |
| When redirect URI is invalid | **Never redirect** to that URI; render error at AS | Not involved in creating error redirects |
| Common errors | `access_denied`, `invalid_scope`, `unauthorized_client`, `temporarily_unavailable` | `invalid_grant`, `invalid_client`, `invalid_request`, `unsupported_grant_type` |
| `state` | Echoed in authorization response if request included `state` | Not a standard part of token endpoint errors |
| `code` | Present only on successful authorization response | Input to code flow token request |
| `access_token`/`refresh_token` | Never placed in authorization **error redirects** | May be present in successful token responses per grant |

An authorization endpoint error:

```http
HTTP/1.1 302 Found
Location: https://client.example.test/oauth/callback?error=access_denied&state=qB91L7EXAMPLE
```

A token endpoint error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

**Never handle `invalid_grant` as an authorization endpoint error redirect.** Cases such as a reused code, expired code, mismatched `code_verifier`, or wrong `redirect_uri` in the token request are handled at the **token endpoint** after the browser has already returned to the callback with a code.

### 8.2. HTTP status is not the OAuth error code

If the AS redirects `302` with `error=server_error`, the browser sees `302` and the callback server may return `200`. That **does not mean the flow succeeded**. The client must inspect the **protocol parameters** after verifying correlation.

Conversely, when a redirect URI is invalid, the AS may return HTTP `400` with a safe HTML page on the AS origin. The client may receive no callback notification; never force the AS to redirect to an invalid callback just to "help the client see the error."

## 9. OAuth 2.0 and OIDC never issue tokens in authorization error responses

In the code flow:

```text
Authorization success:
  code + state
  |
  v
Token request:
  code + client authentication if needed + PKCE verifier
  |
  v
Access token (+ OIDC ID token / refresh token if issued)
```

When authorization is denied or the request is invalid, the flow halts before code exchange; **no new access tokens are issued from an error authorization response**.

Points to remember:

- **Access tokens** target an RS with matching `aud`, verified via signature/JWKS or opaque introspection, issuer, timestamps, scope, and resource permissions.
- **ID tokens** in OIDC target the client/RP (`aud=client_id`) and cannot replace access tokens for calling APIs.
- **Refresh tokens** are issued by the AS per grant and policy, sent to the token endpoint to renew tokens; never present in error callback URLs.
- **JWT and opaque tokens** are credential representations, not authorization endpoint error codes.
- User denial of consent does not let the client keep exercising stale rights outside policy; whether existing grants/tokens get revoked is a **separate lifecycle decision**, not inferred from a new `access_denied`.

### 9.1. Does an authorization error automatically revoke old sessions/tokens?

**Not by default.** A user denying a new authorization request does not mean the AS revoked every access/refresh token from older grants. When "disconnecting an app" is required, use proper revocation/consent withdrawal mechanisms and policies (e.g., RFC 7009) and manage RS caches/state.

Clients should not wipe all user sessions merely upon receiving one valid error callback, unless that is **intentional product behavior** protected against callback CSRF.

## 10. Java example: emitting safe error responses at the authorization server

The following is **Java-like pseudocode**, not the complete Spring Authorization Server API. Interfaces like `RegisteredClientRepository`, `RedirectUriPolicy`, `AuthorizationRequest`, and `AuthResponse` illustrate the **validation order**.

```java
AuthResponse handleAuthorize(AuthorizationRequest request) {
    // 1. Client ID must map to a trusted registration.
    RegisteredClient client =
        registeredClients.findByClientId(request.clientId());

    if (client == null || !client.isEnabled()) {
        // Never use an unverified redirect_uri to return errors.
        return localErrorPage(
            400, "Authorization request cannot be processed"
        );
    }

    // 2. Resolve redirect per registration and profile.
    // With multi-URI clients, use the request-specified URI only
    // after verification. No wildcards, no open redirects.
    VerifiedRedirectUri redirect = redirectPolicy.verify(
        client, request.redirectUriOrAbsent()
    );
    if (redirect == null) {
        return localErrorPage(
            400, "Authorization request cannot be processed"
        );
    }

    // 3. Only after obtaining a verified redirect URI may we emit error redirects.
    ResponseMode mode = responseModePolicy.requireAllowedOrError(
        client, request.responseMode(), request.responseType()
    );
    if (mode == null) {
        return authorizationError(
            redirect, ResponseMode.QUERY,
            "invalid_request", request.stateOrAbsent()
        );
    }

    if (!requestSyntax.isValidWithoutAmbiguity(request)) {
        return authorizationError(
            redirect, mode, "invalid_request", request.stateOrAbsent()
        );
    }
    if (!client.allowedResponseTypes().contains(request.responseType())) {
        return authorizationError(
            redirect, mode, "unauthorized_client", request.stateOrAbsent()
        );
    }
    if (!asCapabilities.supports(request.responseType())) {
        return authorizationError(
            redirect, mode, "unsupported_response_type",
            request.stateOrAbsent()
        );
    }
    if (!pkcePolicy.isValidForAuthorizationRequest(client, request)) {
        return authorizationError(
            redirect, mode, "invalid_request", request.stateOrAbsent()
        );
    }
    if (!scopePolicy.isAcceptable(client, request.requestedScope())) {
        return authorizationError(
            redirect, mode, "invalid_scope", request.stateOrAbsent()
        );
    }

    AuthorizationDecision decision =
        authorizationPolicy.evaluate(client, request);
    if (!decision.allowed()) {
        return authorizationError(
            redirect, mode, "access_denied", request.stateOrAbsent()
        );
    }

    // 4. Only on the success path issue a code bound to
    // client, redirect URI, PKCE challenge, subject/grant, and TTL.
    String code = authorizationCodes.issueSingleUse(
        client, redirect, request, decision
    );
    return authorizationSuccess(
        redirect, mode, code, request.stateOrAbsent()
    );
}
```

**Points that must be understood accurately:**

1. `redirectPolicy.verify` **does not just parse a URL**; it validates the URI against **client registration, scheme, redirect profile, and matching rules**. Untrusted URIs **cannot be used for error redirects**.
2. `authorizationError` must take **error codes from an allowlist**, encode parameters cleanly, echo `state` if the request carried `state`, and **never** include `code` or tokens in error responses.
3. `ResponseMode.QUERY` in the invalid-mode branch illustrates a **standard code flow with a verified redirect**; real systems must reject unsupported response modes/profiles explicitly and avoid returning forbidden modes.
4. `AuthorizationRequest` must be parsed safely: duplicate parameters, control characters, length caps, and proxy/AS parser differentials all need explicit policies.
5. Success codes must be **short-lived, single-use, bound to client, redirect URI, and PKCE challenge**. An error redirect must never issue a code "for the client to retry."
6. `authorizationPolicy` covers login, consent, user/account status, requested scopes, client grants, redirects, and resource policies. `access_denied` is an illustrative branch; when OIDC `prompt=none` fails, select the right OIDC code like `login_required`/`consent_required` per condition.
7. The check ordering between `allowedResponseTypes` and `asCapabilities.supports` is an implementation choice; ensure **semantically accurate codes** per spec rather than accidental ordering artifacts.

**Production deployments** should use a tested AS library/product rather than building an authorization endpoint manually from this pseudocode alone.

### 10.1. Building `Location` safely without bugs

Never concatenate strings manually:

```java
// WRONG: can break query/encoding and invite open redirect bugs.
String location = request.redirectUri()
    + "?error=" + request.error()
    + "&state=" + request.state();
```

Instead, use a trusted **URI builder** accepting **`VerifiedRedirectUri`** (a type created only after registration checks), append URL-encoded query parameters, prevent header splitting/CRLF, and forbid fragments outside profile. If the registered redirect URI already contains a valid query, the builder must append parameters properly rather than producing two `?` characters.

```java
// Pseudocode: accepts only verified redirects, never arbitrary URLs.
URI buildErrorRedirect(
    VerifiedRedirectUri target,
    String fixedErrorCode,
    Optional<String> originalState
) {
    if (!KNOWN_AUTH_ERRORS.contains(fixedErrorCode)) {
        throw new IllegalArgumentException("Unknown authorization error");
    }
    UriBuilder builder = uriBuilders.fromVerifiedTarget(target);
    builder.queryParam("error", fixedErrorCode);
    originalState.ifPresent(state ->
        builder.queryParam("state", boundedState(state))
    );
    return builder.buildEncoded();
}
```

Never take `error_uri` from unverified queries or payloads; if used, point strictly to an **AS-configured trusted documentation page**. Keep stack traces, tokens, and sensitive user values out of `error_description`.

## 11. Java example: client handling error callbacks

The client should persist an **authorization transaction** before redirecting the browser:

```text
AuthTransaction {
  transaction_id,
  session_binding,
  state_digest,
  expected_issuer,
  client_id,
  registered_redirect_uri,
  expected_response_mode,
  pkce_verifier_reference,
  created_at,
  expires_at,
  consumed_at
}
```

Pseudocode illustrating callback handling:

```java
CallbackResult handleOAuthCallback(CallbackRequest callback) {
    // 1. Accept only registered mode/method for the callback.
    callbackPolicy.requireSupportedModeAndMethod(callback);
    callbackPolicy.rejectDuplicateOrAmbiguousParameters(callback);

    String returnedState = callback.requireSingle("state");
    AuthTransaction tx = transactions.findBySessionAndState(
        callback.browserSessionBinding(), returnedState
    );
    if (tx == null || tx.isExpired(clock.instant())
            || tx.isConsumed()) {
        throw invalidCallback("No matching authorization request");
    }

    // 2. Prevent AS mix-up if required by profile/config.
    issuerResponseValidator.requireExpectedIssuerIfConfigured(
        callback.optionalSingle("iss"), tx.expectedIssuer()
    );

    boolean hasError = callback.hasSingle("error");
    boolean hasCode = callback.hasSingle("code");
    if (hasError == hasCode) {
        // Must have exactly one of error or code for this flow.
        throw invalidCallback("Ambiguous callback");
    }

    // 3. Mark transaction consumed atomically.
    transactions.consumeOnce(tx.id());

    if (hasError) {
        String error = callback.requireSingle("error");
        // Never treat error_description as HTML or security input.
        return userFacingError(errorMapper.toSafeMessage(error));
    }

    // 4. Only the success path calls /token at the saved issuer.
    String code = callback.requireSingle("code");
    TokenResponse tokens = tokenClient.exchangeAuthorizationCode(
        tx.expectedIssuer(),
        code,
        tx.registeredRedirectUri(),
        tx.pkceVerifier()
    );
    tokenValidator.validateExpectedResponse(tokens, tx);
    return finishLoginOrAuthorization(tokens);
}
```

These classes/methods are **illustrative abstractions**. To be safe in practice:

- `state` needs high entropy, bound to the exact session and one authorization transaction; exact match, short expiry, and anti-reuse.
- `consumeOnce` must be genuinely atomic across multiple nodes or duplicate browser callbacks.
- `tx.expectedIssuer()` comes from the **trusted config selected at flow start**, never from callback query parameters.
- `errorMapper.toSafeMessage` maps error codes to internal application messages, never rendering raw untrusted `error_description`/`error_uri`.
- On errors, the client **never sends an authorization code exchange request** or keeps a `code` alongside an `error`.
- Upon successful token exchange, the client proceeds to verify OIDC ID tokens when present, check `aud=client_id`, ensure access tokens match target resources, and protect refresh tokens per policy.

### 11.1. UX: avoid creating error loops

| Verified error | Recommended UI / app behavior |
| --- | --- |
| `access_denied` | "You did not grant permission to the app." Let user return; never auto-retry infinitely |
| `invalid_scope` | "App requested an unsupported scope." Alert developers / fix configuration |
| `unauthorized_client` | "App is not permitted to use this sign-in method." Block and check registration |
| `login_required` (OIDC) | Offer interactive login; never loop `prompt=none` |
| `consent_required` (OIDC) | Open interactive flow for user decision when appropriate |
| `temporarily_unavailable` | Show temporary busy notice, bounded retry |
| `server_error` | Show generic error with correlation ID; never display stack traces |
| Unknown code | Refuse to treat as success; safe message, log config issue |

**Never let error query strings directly set "logged in," "logged out," or "authorized" state.** That is front-channel data meaningful only after verifying correlation and policy.

## 12. Security controls around error responses

### 12.1. Open redirect, phishing, and redirect URI injection

An attacker may try:

```text
redirect_uri=https://client.example.test.evil.net/callback
redirect_uri=https://client.example.test/redirect?next=https://evil.net
redirect_uri=https://client.example.test@evil.net/callback
redirect_uri=https://client.example.test/callback#fragment
```

The issue is not just lookalike hosts. The URI must match **registration**; if the registered redirect URI itself is an **open redirect endpoint**, the client can still leak authorization codes and `state` in a second redirect. Thus **the client must also harden its callback and internal redirects**.

The AS should never use a client-supplied URL to render an error page with a "Back to application" link if that URL was not verified; a button pointing to a malicious URL also assists phishing.

### 12.2. Login CSRF and spoofed error responses

Another website can send the user to:

```text
https://client.example.test/oauth/callback?error=access_denied&state=guess
```

If the client skips `state`/session binding, it may mistake this for the result of a valid flow and alter the UI or user session. **`state`/correlation is enforced on the error path too**; distinguish AS responses from arbitrary URLs opened in the browser.

### 12.3. Clickjacking and user consent

If the AS login/consent page can be framed inside an untrusted iframe, an attacker can manipulate permission clicks. The AS needs proper frame-embedding policies (e.g., `Content-Security-Policy: frame-ancestors`) and clear UI displaying client, scope, and operator; never treat "user clicked Allow" as valid if UI redressing occurred.

### 12.4. SameSite and callback modes

With Authorization Code flows using **top-level GET callbacks**, RP correlation cookies with `SameSite=Lax` are normally sent by browsers when redirecting cross-site from AS back to RP. When using `response_mode=form_post`, the callback is a **cross-site POST**, so `Lax` cookies are typically omitted.

Never **drop `state` checks** to work around cookie issues; design cookies/correlation to fit the flow (such as dedicated `SameSite=None; Secure` cookies only when genuinely required, paired with CSRF and `state` defenses) and test across target browsers. Browsers may block third-party cookies or impose other limits.

### 12.5. Protocol and logging hygiene

AS and client must:

- Use HTTPS, except native/loopback redirect exceptions allowed by profile.
- Never place access tokens, refresh tokens, ID tokens, client secrets, PKCE verifiers, or session cookies in error redirects.
- Set `Cache-Control: no-store` and proper cache/privacy policies on error pages/responses carrying transaction data.
- Restrict `Referer`; avoid loading third-party assets on callback pages whose query carries `code` or `state` before processing and cleaning the URL.
- Log error codes, safe request/correlation IDs, client registration IDs, timestamps, and validation failure types; **never log raw credentials**.
- Enforce parameter/header size caps and rate limits to prevent error floods causing DoS or log storms.

### 12.6. Do PAR/JAR change these principles?

**Pushed Authorization Requests (PAR, RFC 9126)** and **JWT-Secured Authorization Request (JAR, RFC 9101)** protect or reference authorization requests per profile, reducing front-channel parameter tampering. They can shift some validation errors to the **PAR endpoint** or request-object validation with **endpoint-specific error formats**.

However, **using PAR/JAR never makes an unverified redirect URI trusted**. The authorization endpoint must still validate request/response modes and guarantee **never error-redirecting to invalid URIs**. Distinguish errors returned over the **PAR back-channel** from errors at `/authorize` on the front-channel.

## 13. Practical application: connecting a partner financial app

Suppose a bank operates:

```text
Authorization Server:
  https://login.bank.example.test

Registered third-party client:
  client_id=budget-partner
  redirect_uri=https://budget.example.net/oauth/callback
  allowed scopes=accounts:read

Resource Server:
  accounts-api, audience=accounts-api
```

### 13.1. When the user denies

`budget-partner` generates `state`/PKCE and sends a valid request matching registration. The AS displays scopes; the user chooses "Deny." The AS returns:

```text
https://budget.example.net/oauth/callback
  ?error=access_denied
  &state=<original-state>
```

The partner app checks `state`, stops the flow, and holds no token to read `accounts-api`. **Never assume the user granted access** merely because the browser returned to the right callback.

### 13.2. When the redirect URI is altered

An attacker sends an identical request with `redirect_uri=https://evil.example.net/collect`. The AS sees the URI does not belong to the client registration and **does not redirect** to `evil.example.net`. The AS error page reports an invalid request and logs an audit event.

This is the distinction between **an error that should be reported to a valid client** and **an unauthorized input specifying where the browser goes next**.

### 13.3. When the partner requests `accounts:write`

The AS confirms client and redirect URI are valid, yet the scope exceeds registered permissions. The AS redirects:

```text
https://budget.example.net/oauth/callback
  ?error=invalid_scope
  &state=<original-state>
```

The client must handle the rejected scope. Never forge access tokens, widen `aud`, or alter `scope` by re-signing a JWT.

### 13.4. Success path

The AS returns an authorization code to the callback. The client checks `state` and exchanges the code at `/token` with PKCE and client authentication if required. The access token carries `aud=accounts-api` and `scope=accounts:read`; the RS verifies signature/issuer/audience/expiry or opaque introspection and checks account ownership. If a refresh token is issued, the client manages storage, rotation, expiry, and revocation per policy.

**An error response at `/authorize` occurs prior to RS token validation.** Having error handling at the start of the flow never waives the boundaries of JWTs, opaque access tokens, or refresh tokens later on.

## 14. Authorization endpoint error response test matrix

| Case | Input / situation | Expected outcome |
| --- | --- | --- |
| Unknown Client ID | `client_id=unknown` | No error redirect to supplied URI; render error at AS |
| Missing Client ID | Omitted `client_id` | Never redirect to unverified URI |
| Foreign redirect host | `redirect_uri=https://evil.example.net` | Never redirect to that URI |
| Lookalike prefix redirect | `client.example.test.evil.net` | Rejected |
| Wrong redirect scheme | Registered HTTPS, HTTP requested | Rejected per policy; never redirect to bad URI |
| Disallowed fragment in redirect | `#fragment` in requested URI | Never redirect to invalid URI |
| Multi-URI client without safe selection | Missing `redirect_uri` when required | Never guess callback from Host/Referer |
| Valid Redirect URI, missing `response_type` | Incomplete request | Error redirect `invalid_request` + state if present |
| Duplicate sensitive parameters | Two `response_type`/`redirect_uri` values | Reject ambiguity; no parser bypass |
| Unsupported response type | `response_type=unsupported_value` | `unsupported_response_type` if redirect valid and policy permits redirect |
| Client disallowed code flow | Registration excludes `authorization_code` | `unauthorized_client` |
| Scope outside registration | Request disallowed `payments:refund` | `invalid_scope` or defined policy handling |
| User denies consent | Signed in yet chooses Deny | `access_denied`, no code |
| AS policy denies | User/client fails policy | `access_denied` or matching profile error |
| Internal AS error | Unexpected failure after redirect check | `server_error`; minimal message |
| AS under maintenance | Valid redirect yet temporarily unavailable | `temporarily_unavailable` |
| OIDC `prompt=none` not logged in | Cannot interact | `login_required` per OIDC |
| OIDC needs consent in silent mode | `prompt=none` yet consent required | `consent_required` or suitable OIDC code |
| Invalid PKCE challenge at `/authorize` | Malformed `code_challenge` | `invalid_request` or matching profile code |
| Wrong PKCE verifier at `/token` | Code has challenge, verifier mismatches | **Token endpoint** returns error, typically `invalid_grant` |
| AS returns both `error` and `code` | Callback carries both | Client rejects ambiguous callback |
| AS returns error without `state` | Client had sent `state` | Client rejects correlation |
| Attacker-chosen `state` | No transaction in client session | Client rejects |
| Old `state` replayed | Flow already consumed | Client rejects replay |
| `state` from another session | Callback in browser/user session B | Client rejects cross-session |
| Wrong `iss` when RFC 9207 required | Callback issuer differs from saved issuer | Client rejects mix-up |
| Error description contains HTML | `error_description=<script>...` | Client never renders raw HTML; safe message only |
| Untrusted external `error_uri` | `error_uri` points to attacker URL | Client never auto-navigates or leaks data |
| Mismatched callback mode | Expects GET query yet gets form POST against policy | Client rejects / does not parse arbitrarily |
| Form POST when `Lax` cookie omitted | Session correlation missing at callback | Never skip `state`; fix flow design |
| Success exchange after auth error | No valid code yet client calls `/token` | Test catches client bug; no token exchange |
| Registered redirect URI is an open redirect | Callback forwards to another host | Client/AS policy detects and blocks code/state leak |
| OAuth error logged with tokens | Full query/body logging | Redact tokens, codes, secrets, sensitive state |
| Unexpired refresh token when new request denied | Old grant/tokens still exist | Never assume revocation without explicit policy |
| RS receives ID token instead of access token | `aud=client_id` | RS rejects wrong type/audience |
| API receives revoked opaque token | Introspection `active=false` | RS rejects, independent of auth error handling |
| Token endpoint `invalid_client` error | Wrong confidential client auth on exchange | **JSON/HTTP error at `/token`**, not auth redirect |
| Authorization endpoint overloaded | High volume of error requests | Rate/log limits; no sensitive data leaks |

Tests should run against **real AS and client callback endpoints or an equivalent integration setup**, not only URL-building unit tests. Exercise GET callbacks, form POSTs if using OIDC, browsers with varying `SameSite` behaviors, reverse proxies, and caches/CDNs to confirm no unexpected headers or redirects occur.

## 15. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Redirecting errors to request-supplied `redirect_uri` without validation | Open redirect/phishing, code/state leakage in related flows | Validate registration first; bad URI renders error directly at AS |
| "Redirect every error" | Breaches client/URI trust boundaries | Separate errors before vs. after verified redirect |
| Rendering AS `error_description` as HTML | XSS/HTML injection if input untrusted | Map error codes to internal messages and escape |
| Client trusts `error=access_denied` without checking `state` | CSRF/session disruption | Check `state`, session, transaction, and issuer |
| Exchanging a code when callback has `error` | Redeems stale code or ambiguous flow | Error path must never perform token exchange |
| Failing to echo `state` when received in request | Client cannot correlate; weakens CSRF defense | Echo exact `state` on valid error redirects |
| Predictable, unbounded-lifetime `state` | Callback injection/replay | CSPRNG, session-bound, short TTL, single-use |
| Relying on JWT ID token to check authorization error | Errors carry no new ID token | Check callback `state` and issuer identification per profile |
| PKCE verifier mismatch returned as auth redirect error | Wrong protocol step, hard to handle | Handle verifier checks at the token endpoint |
| Returning `invalid_grant` directly via `/authorize` callback | Violates spec / confuses endpoints | Use context-appropriate authorization endpoint codes |
| Checking only HTTP `302` and treating redirect as success | Misses `error=server_error` | Inspect protocol payload after correlation |
| Retrying every `server_error` infinitely | Redirect loops, AS DoS, poor UX | Backoff, retry caps, and user-driven actions |
| Falling back to implicit/password flow on code errors | Security downgrade | Fix client registration, PKCE, and consent per BCP |
| Client reads token endpoint from callback URL | OAuth mix-up and credential leaks | Pin issuer/token endpoint per transaction/config |
| Putting access/refresh tokens in error redirects | Exposes bearer credentials on front channel | Include only allowed error/`state` and extension params |
| Callback is an open redirect URL | Code/`state` leak despite AS checking registration | Harden callback; never forward secrets off-host |
| Bypassing consent after user chose deny | Violates subject authority | Respect `access_denied` and grant policy |
| Deleting all old tokens because one new `access_denied` occurred | Mutates state contrary to protocol semantics | Revocation is an independent lifecycle mechanism |

## 16. Pre-production checklist for the authorization endpoint

1. **Client/redirect registration:** Does the AS identify clients from valid `client_id`, select redirect URIs from registration, and refuse to redirect when unverified?
2. **Error structure:** Do error responses include required `error`, echo `state` when requested, keep `error_description`/`error_uri` optional, and leak zero secrets?
3. **Flow separation:** Query mode for code flow, controlled `form_post`/OIDC support, never confusing implicit fragments or token-endpoint JSON errors?
4. **Error codes:** Does the AS emit semantic RFC 6749 codes and profile OIDC/extension codes without mixing `invalid_grant` into authorization callbacks?
5. **`state`:** Does the client generate unpredictable values, store session/issuer/redirect/PKCE context, exact-match, expire, and consume once on both success and error?
6. **Mix-up:** Does the client verify response issuers per RFC 9207/profile and never take token endpoints from callback queries?
7. **PKCE:** Does the authorization request enforce `code_challenge` per policy and the token endpoint enforce `code_verifier` and code binding without dropping PKCE on errors?
8. **Redirect safety:** Profile-compliant URI matching, no wildcards/open redirects, never inferring callbacks from `Host`/`Referer`; native loopback strictly bounded to permitted exception?
9. **Consent/login:** Does `access_denied` respect denial; does OIDC `prompt=none` return proper codes without client silent-login loops?
10. **CSRF/XSS:** Callbacks reject arbitrary URLs, UI never renders raw error descriptions, `SameSite` cookies suit GET/`form_post`, and AS pages prevent clickjacking?
11. **Token separation:** Auth errors issue zero codes/access/refresh/ID tokens; success tokens and RS validation still enforce type, issuer, audience, scope, lifetime, and rights?
12. **Observability:** Log error codes, client registration IDs, safe request IDs, and error rates; never log raw codes/tokens/session secrets or leak account details?
13. **Failure mode:** AS overload/failures never default-grant client access; retries bounded; callbacks missing correlation fail closed?
14. **End-to-end testing:** Tested invalid redirects, unknown clients, user denial, invalid scopes, response types, OIDC `prompt=none`, bad PKCE, `state` replay/mismatch, issuer mix-up, and token endpoint errors?

## Summary

**Error response from authorization endpoint** is the response concluding an unsuccessful **authorization request**. In the Authorization Code Flow, once the **client and redirect URI are verified**, the AS may redirect to the registered callback with `error`, `state` (if requested), and optional descriptive fields. When `client_id` or `redirect_uri` is untrusted, the AS **must never redirect to the request-supplied URI**; the error must be rendered safely at the AS.

The client must enforce **`state`, session correlation, and issuer per profile** on the error path too; never exchange an authorization code or grant privileges when `error` is present. Codes like `access_denied`, `invalid_scope`, `unauthorized_client`, and `server_error` belong to the authorization endpoint context, whereas `invalid_grant`/`invalid_client` belong primarily to the token endpoint. PKCE, redirect matching, `SameSite`/CSRF, OIDC response modes, scope bounds, and token storage/revocation continue protecting the full OAuth 2.0 journey—**no error message ever replaces token verification and authorization at the resource server**.

**References:** RFC 6749 (Section 4.1.2.1: Authorization Code Error Response; Section 4.2.2.1: Implicit Error Response; Section 5.2: Token Endpoint Error Response); RFC 7636 (PKCE); RFC 9700 (OAuth 2.0 Security Best Current Practice); RFC 9207 (Authorization Server Issuer Identification); RFC 8252 (OAuth 2.0 for Native Apps); RFC 9126 (Pushed Authorization Requests); RFC 9101 (JWT-Secured Authorization Request); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 9068 (JWT Access Token Profile); OpenID Connect Core 1.0 (Authentication Error Response, Response Modes).
