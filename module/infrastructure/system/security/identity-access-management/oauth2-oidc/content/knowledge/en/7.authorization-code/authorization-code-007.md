# Binding the Code to the Client, Redirect URI, and PKCE

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, then covers authorization codes, PKCE, scope, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson focuses on a core requirement of the authorization code flow: **an authorization code may only be exchanged by the right client, within the right transaction, and with the exact redirect URI used when requesting the code**. PKCE adds proof that the party exchanging the code holds the code_verifier from the initial transaction. These bindings reduce the risk of codes being stolen, injected into another session, or exchanged at the wrong client.

The scope covers general protocol and security architecture, independent of Java or Spring Security. After this lesson, learners can:

- Explain why an authorization code must be short-lived, single-use, and bound to a client.
- Describe how the authorization server binds a code to client_id and redirect_uri.
- Compute and verify a PKCE code_challenge from a code_verifier, preferring S256.
- Distinguish the roles of PKCE, state, nonce, and client authentication.
- Recognize code interception, code injection, redirect URI manipulation, and authorization server mix-up.
- Design secure callbacks and token exchanges for web, SPA, and native applications.

## 2. What Is an Authorization Code?

An authorization code is a short-lived code issued by an authorization server after processing an authorization request. The client receives the code via the redirect URI and sends it to the token endpoint to exchange for an access token and, for OIDC requests, an ID token. Depending on policy, the token response may also include a refresh token.

A code is not an access token and should never be used directly to call APIs. It is a temporary credential dedicated solely to the token exchange step. A secure code has these properties:

- **Short-lived:** expires quickly to limit the window of exploitation if leaked.
- **Single-use:** once successfully exchanged, the code cannot be exchanged a second time.
- **Bound to the client:** only the client to which the authorization server issued the code may exchange it.
- **Bound to the redirect URI:** code exchange must match the redirect URI of the initial request per OAuth rules.
- **Bound to PKCE when used:** the token endpoint accepts the code only if the verifier matches the challenge stored alongside the code.
- **Protected in transit:** the authorization request, callback, and token request must travel over TLS in production environments.

Authorization codes typically travel through the browser's front-channel. Therefore, they can appear in URLs, browser history, proxy logs, or analytics systems if callbacks are not carefully designed. Being single-use and short-lived reduces risk, but does not replace PKCE and callback protection.

## 3. Three Core Bindings of an Authorization Code

In an authorization code flow, the authorization server must store transaction details alongside the code so it can verify them when the client exchanges the code.

| Binding | Meaning | What It Prevents |
|---|---|---|
| Client binding | The code is issued to a specific client_id | Another client redeeming a stolen or guessed code |
| Redirect URI binding | The code is tied to the redirect URI used in the authorization request | Exchanging a code using a different callback URI or sending a code to an unintended client callback |
| PKCE binding | The code is tied to a challenge; the token endpoint requires the matching verifier | An attacker who only intercepts the code cannot exchange it without the verifier |

These bindings complement one another. A client ID is a public identifier, not a secret. For public clients, attackers may know both client_id and the redirect URI; hence binding the code to client and redirect URI alone is insufficient against code interception. PKCE adds per-transaction proof of possession.

### 3.1. Binding to client_id

When a client sends an authorization request, it supplies client_id. The authorization server resolves the client configuration and checks allowed redirect URIs and grant/response types. If the user approves, the authorization server issues a code and records that the code belongs to the requesting client.

When exchanging the code:

- For a confidential client, the authorization server authenticates the client via its registered method, such as client_secret_basic, private_key_jwt, or mutual TLS. The authenticated client must match the client bound to the code.
- For a public client, there is no trustworthy long-lived client secret to prove identity. The client sends client_id and must supply a code_verifier matching the code challenge bound to the code.

The authorization server must reject if a code issued to client A is submitted for exchange by client B. Never treat client_id as a secret or use it in place of client authentication for confidential clients.

### 3.2. Binding to redirect_uri

The redirect URI is the callback to which the authorization server is allowed to return the user agent after processing the authorization request. When registering, a client declares a list of allowed redirect URIs. The authorization server must validate the requested URI against that list.

For web clients, redirect URI matching must be exact per OAuth rules and registration configuration. Avoid wildcards, callbacks derived from user-supplied URLs, open redirects, or loose prefix matching. For example, if the valid callback is:

    https://app.example.com/oauth/callback

then addresses like the following must never be assumed equivalent:

    https://app.example.com.evil.example/oauth/callback
    https://app.example.com/redirect?to=https://attacker.example
    https://app.example.com/oauth/other

If redirect_uri was sent in the authorization request, the client must send the identical value when exchanging the code at the token endpoint; the authorization server verifies this value matches the URI initially used. If the client omitted redirect URI in the authorization request, it must not arbitrarily add a different URI during exchange. For certain native apps using loopback callbacks, there is a specific dynamic-port exception in the specification; that exception is no reason to relax web callback checks.

The authorization server must also bind the code to the transaction's redirect URI. Validating the URI only at the start of the authorization request is insufficient if the token endpoint does not check consistency upon exchange.

### 3.3. Binding to PKCE

PKCE (Proof Key for Code Exchange, RFC 7636) adds a pair of values per transaction:

- code_verifier: a random string generated by the client and kept secret during the transaction.
- code_challenge: a value derived from the verifier that the client sends in the authorization request.

The authorization server saves the challenge with the authorization code. When exchanging the code, the client sends the verifier; the token endpoint recomputes the challenge and compares. Only the party holding the matching verifier can exchange the code.

PKCE is especially critical for public clients such as SPAs and native apps. It should also be used with confidential clients to strengthen defense against code interception and code injection.

## 4. How Does PKCE Work?

### 4.1. Generating code_verifier

The client creates a fresh code_verifier for each authorization request using a cryptographic pseudorandom number generator (CSPRNG). Per RFC 7636, the verifier has a length between 43 and 128 characters using alphanumeric characters and `- . _ ~` from the specified unreserved set.

Never use timestamps, incrementing numbers, emails, user IDs, session IDs, passwords, or static strings as a verifier. Never reuse verifiers across transactions. The verifier must be stored client-side bound to the right session/transaction and never included in the authorization URL.

### 4.2. Creating code_challenge with S256

The recommended method is S256. Formula:

    code_challenge =
      BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))

Base64URL output omits trailing `=` padding. The client sends the challenge and method name in the authorization request:

    code_challenge=BASE64URL_CHALLENGE
    code_challenge_method=S256

Never send code_verifier during the authorization step. Sending the verifier over the front-channel allows an attacker intercepting the request to capture both code and verifier, defeating PKCE.

### 4.3. Verification at the Token Endpoint

After receiving the code, the client sends code_verifier with the token request. The authorization server retrieves the challenge stored with the code, recomputes S256 from the verifier, and compares per the rules. If they mismatch, the verifier is missing in a PKCE-required transaction, or the method is invalid, the server rejects the code exchange.

Abbreviated request example:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &client_id=mobile-client
    &code=AUTHORIZATION_CODE
    &redirect_uri=com.example.app:/oauth2redirect
    &code_verifier=ORIGINAL_CODE_VERIFIER

For confidential clients, the request must also include configured client authentication. For public clients, client_id identifies the client while the verifier proves the code belongs to the initial transaction.

### 4.4. Why Prefer S256?

RFC 7636 defines plain and S256. With plain, the challenge is the verifier itself; an observer of the authorization request captures the value needed to exchange the code. S256 places only a hash in the front-channel while keeping the original verifier on the client.

In new implementations, use S256. Never downgrade automatically to plain if a server lacks S256 support; reject or require configuring the authorization server to support the secure method. Clients and servers must advertise and check supported PKCE methods.

## 5. Full Authorization Code Flow with PKCE

Example of a mobile app signing in with OIDC. The app is a public client using the system browser and an app-bound redirect URI.

**Step 1 — Initialize the transaction.** The client generates state, nonce, and code_verifier from a secure random source; computes code_challenge with S256. The client stores state, nonce, and verifier together for the transaction.

**Step 2 — Send the authorization request.** The client directs the system browser to the authorization endpoint:

    GET /authorize?
      response_type=code
      &client_id=mobile-client
      &redirect_uri=com.example.app%3A%2Foauth2redirect
      &scope=openid%20profile%20orders.read
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

**Step 3 — Authentication and consent.** The authorization server validates the client, redirect URI, response type, PKCE parameters, and policies. The user logs in if needed and approves permissions per consent policy.

**Step 4 — Return authorization response.** If approved, the authorization server redirects the browser back to the redirect URI with code and state. The client locates the corresponding transaction and compares the received state with the stored state. If mismatched, missing, or the transaction is expired, the client halts processing.

**Step 5 — Exchange the code.** The client sends the code, used redirect URI, and verifier to the token endpoint. Public clients send client_id; confidential clients also authenticate per their registered method.

**Step 6 — Verify and issue tokens.** The authorization server checks that the code is valid, unused, matches the client and redirect URI, the verifier matches the challenge, and grant/consent conditions hold. If valid, the server marks the code used and returns tokens.

**Step 7 — Verify OIDC outcome.** The OIDC client verifies the ID token: signature, issuer, audience, expiration, and nonce. The access token is used to call APIs with the right audience; the resource server independently verifies the access token and permissions.

Diagram:

    Client                 Browser                 Authorization server
       |                       |                               |
       |-- generate verifier ->|                               |
       |   challenge, state, nonce                             |
       |                       |                               |
       |-- authorize + challenge ----------------------------->|
       |                       |<-- login / consent ---------->|
       |<-- code + state -------|<------------------------------|
       |                       |                               |
       |-- code + verifier ------------------------------------>|
       |   + redirect_uri + client authentication (if needed)  |
       |<-- access token, ID token (OIDC), refresh (if any) ---|
       |                       |                               |
       |-- access token to API with matching audience ---------> Resource server

## 6. How Do state, nonce, PKCE, and Client Authentication Differ?

These values often appear together in a transaction yet protect different boundaries.

| Mechanism | Generated By | Verified Where? | Purpose |
|---|---|---|---|
| state | Client | Client callback | Binds the authorization response to the initiated transaction/browser; reduces CSRF and login CSRF |
| nonce | OIDC client | Claim in ID token | Binds the ID token to a specific authentication request; mitigates replay or ID token substitution |
| code_verifier / code_challenge | Client | Token endpoint | Proves the exchanging party holds the verifier of the transaction that created the challenge |
| Client authentication | Confidential client | Token endpoint | Proves application identity using registered credentials |
| redirect_uri | Client, pre-registered | Authorization endpoint and token endpoint | Restricts callbacks and binds the code to the transaction's URI |

### 6.1. State Does Not Replace PKCE

The client generates an unpredictable state and stores it per session/transaction. When the callback arrives, the client proceeds only if state matches the stored transaction. This prevents responses outside the current session from being attached to the user's session.

PKCE protects the code exchange step. If an attacker intercepts the code without the verifier, the token endpoint rejects it. State is not a secret used to exchange the code and does not prove the party calling the token endpoint owns the PKCE transaction.

PKCE can also contribute to CSRF defense when properly implemented and when the verifier is bound to the user session; however, the client still needs state/transaction management to correlate callbacks and avoid confusion across concurrent logins. Never use a static state or verifier across sessions.

### 6.2. Nonce Is for OIDC

Nonce is an OIDC authentication request parameter. The client stores nonce per transaction and checks the nonce claim in the ID token. Nonce does not replace state, does not replace PKCE, and is never sent as a credential to the token endpoint.

Pure OAuth does not issue ID tokens and thus does not require OIDC nonce. When the openid scope is present, the client must follow OIDC rules and verify nonce if sent in the request.

### 6.3. Client Authentication Does Not Replace PKCE

Confidential clients can authenticate using a secret, private key, or mutual TLS. That mechanism proves the app calling the token endpoint is the registered client. PKCE proves the client exchanging the code holds the verifier for that specific transaction.

The two checks serve different purposes. Having a client secret is no reason to omit PKCE. Public clients cannot hold secrets yet can still use authorization codes safely with PKCE and proper callback controls.

## 7. Attacks Targeting the Authorization Code

### 7.1. Authorization Code Interception

An attacker steals the code from a callback, logs, browser history, another app that hijacked a custom URI scheme, or a front-channel path. If the client does not use PKCE and is a public client, the attacker can try exchanging the code using the known client_id and redirect URI.

Countermeasures:

- Require PKCE with S256 for the authorization code flow.
- Use exact, registered redirect URIs.
- For native apps, prefer claimed HTTPS links (Universal Links/App Links) or suitable loopback redirects; if using a private-use URI scheme, choose a scheme tied to an organization-controlled domain and evaluate the risk of another app claiming the same scheme.
- Never write codes to logs, analytics, or crash reports.
- Exchange the code immediately after callback and remove sensitive parameters from the URL after processing.

### 7.2. Authorization Code Injection

An attacker can obtain an authorization code in their own session and attempt to inject that code into a victim's callback. If the client only checks that the callback has a code parameter without binding the response to an initiated transaction, the app could log the victim into the attacker's account or misbind data.

Countermeasures:

- Use randomly generated state and match it against the stored transaction.
- Use PKCE so the code can only be exchanged with the verifier from the client-initiated transaction.
- With OIDC, check nonce in the ID token.
- Reject callbacks without a pending transaction or with an expired transaction.

### 7.3. Redirect URI Manipulation and Open Redirects

If the authorization server accepts overly broad redirect URIs or the client callback forwards onward to a user-specified URL, the code can be routed to an attacker's host.

Countermeasures:

- Register specific redirect URIs and match per protocol rules.
- Avoid arbitrary wildcards or prefix matching.
- Never place a callback on an endpoint with an open redirect.
- Never forward codes in query strings to external URLs.
- Validate the callback's scheme, host, and path; isolate callbacks by environment.

### 7.4. Authorization Server Mix-Up

For clients supporting multiple issuers, a response from one authorization server could be mistaken for a transaction belonging to another issuer. The client risks sending the code to the wrong token endpoint.

Countermeasures:

- Store the selected issuer alongside state and transaction metadata.
- Check the issuer in the authorization response per RFC 9207 when supported.
- Optionally use dedicated redirect URIs per issuer to bind response origin.
- Exchange codes only at the token endpoint bound to the original issuer.
- Verify the issuer and audience of the ID token after code exchange.

### 7.5. Code Replay

An attacker or faulty component may resubmit an already-exchanged code. The authorization server must enforce single-use codes and reject subsequent exchange attempts. Clients should not retry the same code after an ambiguous failure because the server may have already consumed the code on the initial call.

If a token request hits a network error and the client does not know whether the server processed the code, the safer path is generally to initiate a fresh authorization request rather than continuing to replay the code. Recovery flows should avoid creating duplicate sessions or leaving token state ambiguous.

## 8. Mandatory Checks at the Token Endpoint

When receiving a `grant_type=authorization_code` request, the authorization server must thoroughly verify:

1. The code exists, is unexpired, has not been used, and was issued by this server.
2. The code belongs to the client requesting the exchange.
3. Confidential clients authenticated successfully per their registered method; public clients are identified by client_id and other bindings.
4. The redirect URI in the token request matches the URI used in the authorization request if a URI was sent there.
5. The PKCE verifier matches the challenge stored with the code; never skip the check when the transaction required PKCE.
6. The grant type, scopes, resource, consent, and grant conditions remain valid per policy.
7. Once all checks pass, mark the code used atomically before or concurrently with completing token issuance, preventing two concurrent requests from succeeding.

If any condition fails, the server rejects the request, typically with an OAuth error such as invalid_grant or invalid_client depending on the failure. Error responses should not reveal whether a code exists, which client owns it, or how close a verifier was.

### 8.1. Why Must Marking a Code Used Be Atomic?

Suppose two requests submit the same code nearly simultaneously. If the server checks the "unused" state and issues tokens before recording that the code was consumed, both requests could pass the check. Synchronization or an atomic update is required so only one request succeeds.

Authorization codes should be short-lived. RFC 6749 recommends a maximum lifetime of 10 minutes; many systems enforce shorter lifetimes as needed. Never extend code lifetimes to compensate for slow callbacks or slow clients.

## 9. Redirect URI Design by Application Type

| Client Type | Typical Redirect URI | Controls |
|---|---|---|
| Web app with backend | HTTPS callback on an organization-controlled domain | Exact matching, TLS, no open redirects, callback avoids logging codes |
| SPA | HTTPS callback on the app's own origin or registered callback | Public client, PKCE S256, state, XSS defense, and URL history cleanup |
| Mobile/native | Claimed HTTPS app link, Universal Links/App Links, or suitable loopback URI | Use system browser, PKCE, app-link binding; avoid schemes hijackable by other apps |
| Desktop native | Loopback IP redirect or claimed HTTPS link | Bind listener strictly to loopback, use dynamic ports per native app rules, PKCE |

### 9.1. Web App with Backend

The backend is typically a confidential client. It generates state, nonce, and verifier, stores them in the server-side transaction session, and redirects the browser to the authorization endpoint. The callback receives code and state; the backend matches state, then exchanges the code using the verifier alongside client authentication.

Never pass the verifier or client secret to the browser. Session cookies must be protected with appropriate flags such as Secure, HttpOnly, and SameSite; callback handling must be bound to the exact browser session.

### 9.2. SPA

An SPA is a public client because JavaScript is distributed to the browser. SPAs cannot keep a client secret. Use authorization code with PKCE; retain the verifier per transaction and protect the callback. XSS running within the application's origin can access data visible to JavaScript, so PKCE does not replace XSS defenses.

If the system uses a Backend for Frontend (BFF), the backend can hold the verifier and tokens while the browser uses a session cookie. A BFF still requires state, callback validation, CSRF protection, and secure session management.

### 9.3. Mobile/Native

Native apps should use an external user-agent (typically the system browser) for user authentication. Never use an app-controlled embedded webview to collect passwords. Use authorization code with PKCE, an app-bound redirect URI, and store the verifier in isolated per-transaction storage.

Claimed HTTPS links let the OS verify the association between domain and application. Custom URI schemes carry the risk of another app registering the same scheme; if forced to use one, pick a distinct reverse-domain scheme and still enforce PKCE.

### 9.4. Services and Workloads

The authorization code flow fits clients with user interaction. Background services without a user agent should generally not simulate callbacks just to use authorization code. For workloads, consider client credentials or workload identity; if user context must propagate across service-to-service calls, use appropriate delegation/token exchange mechanisms with the target service's audience.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not using PKCE for public clients | Intercepted codes can be exchanged using public client_id | Mandate PKCE S256 |
| Using static or predictable verifiers | Attackers can compute challenges or guess verifiers | Generate a fresh verifier with CSPRNG per transaction |
| Sending the verifier in the authorization request | Front-channel observers capture both code and verifier | Send only challenge in authorization request; send verifier only at token endpoint |
| Skipping redirect URI check during exchange | Codes can be redeemed under another callback context | Store and match the original URI |
| Wildcard redirect URIs | Codes can be routed to unintended hosts/paths | Register specific URIs; follow spec strictly for native exceptions |
| Skipping state checks | Forged callbacks or code injection can bind to another session | Random state, stored per session, checked once |
| Using nonce in place of state or PKCE | Confuses control purposes | Verify each value in its proper place |
| Assuming client secret replaces PKCE | Confidential clients remain exposed to code interception/injection | Use PKCE even for confidential clients |
| Allowing multiple code exchanges | Codes get replayed and can mint multiple tokens | Single-use, atomic state transition |
| Writing codes to logs or analytics | Temporary credentials are exposed | Scrub sensitive queries/bodies, minimize callback logging |
| Retrying codes after ambiguous failures | Replays consumed codes or causes inconsistent state | Initiate a new transaction when outcome cannot be determined |
| Processing any callback solely by query code | Accepts codes from other transactions/issuers | Bind callbacks to state, issuer, and pending transaction |

## 11. Authorization Code Flow Testing Checklist

- [ ] Authorization server issues codes only to registered clients and permitted response types.
- [ ] Redirect URIs not matching the registered list are rejected.
- [ ] Client generates a fresh, random verifier of sufficient length for every transaction.
- [ ] Authorization request sends an S256 challenge, never the verifier.
- [ ] Token request includes the right verifier; wrong or missing verifiers are rejected.
- [ ] A code issued to client A cannot be exchanged by client B.
- [ ] A code cannot be exchanged with a redirect URI different from the authorization request.
- [ ] Expired or already-used codes are rejected.
- [ ] Two concurrent requests using the same code allow at most one to succeed.
- [ ] Mismatched state, callbacks without a pending transaction, or already-used state are rejected.
- [ ] With OIDC, nonce in the ID token must match the transaction.
- [ ] Confidential clients must authenticate; public clients never rely on app-embedded secrets.
- [ ] No codes, verifiers, tokens, or client secrets appear in logs/analytics.
- [ ] Multi-issuer apps bind callbacks to the initial issuer and token endpoint.
- [ ] Issued tokens are verified for issuer, audience, expiration, and scopes by consuming components.

## 12. Practice Exercises

1. A public client receives an authorization code in a callback. An attacker knows client_id and redirect URI but not the verifier. Explain why PKCE stops the attacker from exchanging the code.
2. A client sends redirect_uri in the authorization request but omits or alters the URI in the token request. Identify which check must fail.
3. An SPA shares a single code_verifier across all logins. Analyze the risks and propose how to generate/store verifiers per transaction.
4. A callback receives a code, but state does not match. Determine how to handle this and explain why code exchange must not proceed.
5. A mobile app uses a custom URI scheme, and another app could register the same scheme. Propose a safer redirect URI and explain PKCE's role.
6. Two concurrent requests exchange the same code. Describe how the authorization server ensures only one request succeeds.
7. A confidential client uses private_key_jwt without enabling PKCE. Distinguish what client authentication proves versus what PKCE proves.

## 13. Key Terms to Remember

| Term | Meaning |
|---|---|
| Authorization code | Short-lived, single-use code exchanged for tokens |
| Client binding | Tying a code to the requesting client_id |
| Redirect URI binding | Tying a code to the transaction's callback URI |
| PKCE | Mechanism proving the exchanging party holds the original verifier |
| Code verifier | Random string retained exclusively by the client during the transaction |
| Code challenge | Derived value sent in the authorization request |
| S256 | Challenge derivation method using SHA-256 and Base64URL |
| State | Value correlating callbacks to the client's transaction |
| Nonce | OIDC value verified inside the ID token |
| Code interception | Attacker stealing an authorization code on the front-channel |
| Code injection | Attacker injecting a code from another transaction into a callback |
| Code replay | Resubmitting an already-used authorization code |
| Confidential client | Client with a protected environment capable of holding credentials |
| Public client | Client unable to keep long-lived secrets confidential |

A secure authorization code flow relies on multiple coordinated bindings: the code belongs to the right client, the callback matches the right redirect URI, the verifier matches the challenge, and the response matches the right transaction. When implementing, enforce each binding at its proper step; never rely on one mechanism to replace the others.
