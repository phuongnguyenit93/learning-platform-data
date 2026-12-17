# State and Request-Callback Correlation

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **PKCE, State, and Nonce** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; understand authorization codes, PKCE, scopes, access tokens and ID tokens; verify tokens, manage sessions, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security knowledge applicable across many platforms. The content does not depend on Java, Spring, or Spring Security.

In the Authorization Code flow, the client redirects the user to the authorization server and then receives a response via the redirect URI. The response may carry an authorization code or error information. The client needs to determine that the response belongs to the exact request it initiated, the right browser/session, and the right authorization server. The **`state`** parameter solves this correlation problem: the client generates a random value for each request, stores it in the transaction context, sends it in the authorization request, and validates it again when the callback returns.

`state` is typically an opaque string with no business meaning and is not an authorization credential. It acts as a lookup key matching an outgoing request to an incoming response. When generated randomly, bound to the initiating session, and accepted only once, `state` also helps protect the redirect flow against login CSRF and misbound responses.

After this lesson, learners can:

- Explain the role of `state` in correlating an authorization request with its callback.
- Design `state` values that are unpredictable, per-transaction, time-bounded, and bound to a browser/session.
- Validate `state` on both success callbacks and error callbacks.
- Handle multiple concurrent sign-in attempts without swapping transactions.
- Distinguish `state` from `nonce` and PKCE, while understanding the limits of self-contained `state` or navigation data.

## What Is State and What Problem Does It Solve?

The client sends the `state` parameter in the authorization request. The authorization server returns the matching value in the authorization response when `state` was provided. The client compares the received value strictly against a pending transaction created by the client itself prior to redirecting.

Simple example:

```text
Client generates state:  7f2...random-string...a91

Authorization request:
  response_type=code
  client_id=project-app
  redirect_uri=https://app.example/callback
  state=7f2...random-string...a91

Authorization response:
  code=authorization-code-value
  state=7f2...random-string...a91
```

The client processes the code only when `state` in the callback matches a pending transaction and that transaction belongs to the right session. If `state` is absent, mismatched, expired, or already used, the client rejects the callback and does not exchange the code.

`state` answers the question: **"Does this response belong to a sign-in request initiated by this browser session?"** It does not answer who the user is, whether the code is valid, or what permissions a token carries. Those questions are handled at other steps of the protocol.

## Why Is Request-Callback Correlation Needed?

Redirects create an interval during which the client does not directly control the interaction flow. The user may sign in, switch accounts, cancel consent, open another tab, or return to the application after some delay. Meanwhile, the browser can receive various callbacks.

If a client checks only whether the callback contains `code`, without matching it against an initiated request, the application may accept a response unrelated to the current session. Common risks include:

- **Login CSRF:** an attacker initiates a login using their own account, then causes the victim's browser to submit that transaction's callback to the application. The application may log the victim into an account controlled by the attacker.
- **Authorization response injection:** a callback crafted by another party or taken from another transaction is injected into an active session.
- **Client-side transaction mix-up:** multiple concurrent logins cause the `state`/verifier/`nonce` of one transaction to be used for another.
- **Spoofed error responses:** an error callback not belonging to a pending transaction may cause the application to alter state or display misleading information.
- **Open redirect:** the application uses unvalidated callback or `state` data to redirect the user to an arbitrary URL.

An unpredictable `state` prevents outsiders from easily forging a callback that matches a pending transaction. Binding `state` to the browser session lets the client confirm the response belongs to the right initiating context. Single-use checks and short expirations limit replay.

## Generating Secure State

`state` must be generated using a cryptographically secure random number generator (CSPRNG); do not use sequential numbers, timestamps, user IDs, emails, usernames, or fixed strings. Predictable values allow attackers to guess or forge a matching callback.

Key principles:

1. **Random and unpredictable:** use the platform's CSPRNG. A common practical target is at least 128 bits of entropy; longer random values can be used depending on format and policy.
2. **Per-request uniqueness:** every authorization attempt gets a new `state`. Never reuse `state` across users, tabs, devices, or sign-in attempts.
3. **No embedded secrets:** `state` should not contain access tokens, refresh tokens, client secrets, code verifiers, or personal data. Use an opaque `state` to look up the transaction on the client/server.
4. **Time-bounded:** attach `created_at` and `expires_at`; reject callbacks arriving after expiration.
5. **Session binding:** store `state` inside a transaction bound to the browser/session that created the request. Merely comparing strings without checking session binding is insufficient in login CSRF scenarios.
6. **Single-use:** after handling a callback, mark the transaction as consumed and delete temporary data where possible.
7. **Exact comparison:** do not normalize arbitrarily, match prefixes, or accept partial `state` values.

For example, the client generates a 256-bit random value and encodes it with Base64url for URL transport. Encoding only formats the data; security comes from a strong random source and proper transaction storage/validation.

## Storing State and Binding to the Browser/Session

`state` must be saved before the client redirects. A common design stores a transaction record on the backend or in temporary app storage, then sends `state` as a reference key to that record.

Example transaction record:

```json
{
  "state": "7f2...random-value...a91",
  "session_ref": "server-side-session-reference",
  "issuer": "https://identity.example",
  "client_id": "project-app",
  "redirect_uri": "https://app.example/callback",
  "nonce": "n-82...random...",
  "code_verifier": "v-91...high-entropy...",
  "created_at": 1893452400,
  "expires_at": 1893453000,
  "status": "PENDING",
  "return_path": "/projects"
}
```

This is an illustrative structure, not an OAuth standard format. `session_ref` is solely an internal reference to the session and should not be the raw cookie value. `nonce` and `code_verifier` belong to the same transaction but serve distinct purposes. Do not write records containing verifiers to logs or telemetry.

### Binding to the Browser Session

When creating a transaction, the client must record the current session or browser context. When the callback returns, the client looks up the transaction by `state` and verifies that it belongs to the same session that initiated the request.

For web apps with a backend or BFF, the backend can store `state` and transaction data in a server-side session store. Session cookies should set `Secure`, `HttpOnly`, and `SameSite` matched to the response mode. With top-level GET callbacks, `SameSite=Lax` generally allows the cookie to be sent on safe top-level navigation; with cross-site POST callbacks such as `response_mode=form_post`, cookies may need a different configuration like `SameSite=None; Secure` depending on the flow and browser policies. Test the actual configuration rather than loosening cookies overly broadly.

For SPAs, transactions can be stored per tab in `sessionStorage` or per-transaction memory. However, same-origin JavaScript can read `sessionStorage` if XSS occurs. Reduce XSS surface, avoid storing long-lived tokens in the browser, and consider a BFF if credentials need to remain server-side.

For native/mobile and desktop apps, `state` must be bound to the pending sign-in attempt in the app. Use the system browser, registered redirect URIs, and PKCE to protect the code. Accept callbacks only when `state` matches a transaction held by the app. Do not rely on IP address or User-Agent as sole session proof because they can change or be spoofed.

## Validating State When the Callback Returns

A callback may carry `code` and `state`, or `error`, `error_description`, and `state`. Both success responses and error responses must be matched against the transaction.

Validation sequence:

1. Receive the callback at the registered redirect endpoint.
2. Read `state` and locate the pending transaction within the right browser/session context.
3. Reject if `state` is missing, mismatched, or the transaction is nonexistent, expired, or already consumed.
4. Verify that the transaction is bound to the issuer and authorization server chosen when the request was initiated; do not pick the token endpoint from untrusted callback data.
5. If the response contains `error`, handle the error after validating `state`, then consume the transaction.
6. If the response contains `code`, consume the transaction atomically, retrieve the corresponding verifier/nonce, and send the code to the right token endpoint.
7. For OIDC, verify the ID token's signature and claims, including issuer, audience, expiration, and `nonce`.
8. Delete `state` and temporary data after the transaction finishes; redirect only to a validated internal path.

Illustrative pseudocode:

```text
function handleCallback(response, browserSession):
    state = response.state
    if state is missing:
        rejectCallback()

    transaction = findPendingTransaction(state, browserSession)
    if transaction is missing:
        rejectCallback()

    if transaction.expired or transaction.consumed:
        rejectCallback()

    if transaction.issuer is not trustedConfiguration:
        rejectCallback()

    consumeTransactionAtomically(transaction)

    if response contains error:
        handleAuthorizationError(response.error)
        return

    exchangeCode(response.code, transaction.code_verifier,
                 transaction.redirect_uri)
    validateIdTokenIfOidc(transaction.nonce)
    createApplicationSession()
```

This pseudocode illustrates only logical order. Fetching and consuming the transaction must be implemented so two concurrent callbacks cannot both succeed. Never fetch a transaction by `state` and leave its status as `PENDING` while another request could also use it.

If `state` is invalid, the client must not bypass the check to "just let login proceed." Reject the callback, log a secret-free event, and ask the user to start a new authorization request.

## Handling Multiple Concurrent Requests and Callbacks

A user may open multiple tabs or click sign-in multiple times. Each request must have its own `state` and its own transaction. Never store a single `current_state` variable shared across the entire application because a newer request can overwrite an older one.

| Transaction | State | Linked session | Outcome |
|---|---|---|---|
| Tab A | `state-A` | Session A | Callback A finds only transaction A |
| Tab B | `state-B` | Session A or B per design | Callback B finds only transaction B |
| Another device | `state-C` | Session on that device | Cannot use another device's transaction |

In multi-instance systems, the transaction store must support compare-and-set, locking, or an equivalent atomic update. Status can transition from `PENDING` to `CONSUMED` exactly once. If two instances receive a callback simultaneously, only one instance may retrieve the verifier and proceed with the token exchange.

Once a transaction has been consumed, repeated callbacks with the same `state` must be rejected. If a token response is lost after the authorization server has already consumed the code, the client must not assume the transaction is still fresh and retry endlessly; handle network errors within bounds and initiate a new transaction when the outcome cannot be determined.

## State, Nonce, and PKCE Have Distinct Roles

These three mechanisms are often used together but enforce different bindings:

| Mechanism | Where sent | Where checked | Goal |
|---|---|---|---|
| `state` | Authorization request; returned in the authorization response | Client validates callback against stored transaction and session | Request-callback correlation, CSRF defense, and preventing misbound responses |
| `nonce` | OIDC authorization request; appears in the ID token | RP checks `nonce` claim in the ID token | Binds the ID token to the authentication request, preventing token replay/swapping |
| PKCE | Client sends `code_challenge`; sends `code_verifier` at token endpoint | Authorization server checks verifier during code exchange | Prevents a party who intercepted only the authorization code from exchanging it for tokens |

`state` does not verify the ID token signature. `nonce` does not replace checking the callback against the session. PKCE does not replace checking audience, issuer, or access token permissions. Each mechanism must be applied at its proper step.

In some deployments, PKCE can provide CSRF protection for the Authorization Code flow when the client ensures the authorization server supports and enforces PKCE properly. OIDC `nonce` also establishes authentication response binding. Nevertheless, `state` remains valuable for correlating callbacks with transactions and sessions, especially when an application handles multiple requests or multiple issuers. Do not omit `state` solely because PKCE is enabled without thoroughly evaluating the model and libraries in use.

## State and Authorization Server Mix-Up

An application may support multiple OpenID Providers or authorization servers. If the client does not remember which issuer was selected for each transaction, an attacker may attempt to make a callback or code from one server be processed as a response from another. This belongs to the authorization server mix-up risk class.

The client must store the trusted issuer and endpoints in the transaction before redirecting. When the callback returns, it must continue using the exact authorization server bound to that transaction, never reading the token endpoint from an arbitrary callback parameter. If the provider supports issuer identification in the authorization response (the `iss` parameter under RFC 9207), the client must verify that it matches the stored issuer. Designs may also use distinct redirect URIs per issuer when appropriate.

A random `state` alone does not completely solve mix-up if the client fails to check the issuer and route the token request properly. Transaction correlation and issuer verification are complementary steps.

## Should Data Be Embedded in State?

Some applications place a return path or transaction data inside `state`. This easily leads to trusting unverified data, leaking information, or creating an open redirect.

A preferred design generally:

- Uses a random opaque `state` as a lookup key to a transaction stored on the server or in controlled temporary storage.
- Stores `return_path` separately and accepts only internal paths or destinations on an allowlist.
- Excludes code verifiers, access tokens, refresh tokens, client secrets, or personal data from `state`.
- If `state` is self-contained, ensures integrity, confidentiality where needed, expiration, replay resistance, and session binding. Signatures alone protect integrity, not secrecy.

An insecure example is taking `return_url` from a query string, embedding it directly in `state`, and redirecting there after callback. An attacker can alter the URL to send the user to a phishing site. Instead, the client stores a validated internal path in the transaction and uses it only after `state` is confirmed valid.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Omitting `state` or ignoring `state` at callback | Callback is not bound to an initiated request; increases login CSRF risk | Generate random `state`, store, and validate before handling code/error. |
| Fixed or predictable `state` | Attackers can guess the required callback value | Use a CSPRNG, strong entropy, and unique per-transaction values. |
| Checking `state` without checking session binding | A callback from an attacker-initiated transaction can attach to the victim's session | Bind the transaction to the browser/session that initiated the request. |
| Sharing one `state` across multiple tabs | Callbacks can swap or overwrite transactions | Store transactions per individual `state`; support multiple concurrent requests. |
| Not consuming `state` after callback | Callbacks can be replayed | Atomically transition the transaction to a used state. |
| Handling error callbacks without checking `state` | Others can trigger spoofed errors or corrupt transaction state | Check `state` for both success responses and error responses. |
| Putting an arbitrary URL into `state` and redirecting to it | Open redirect or sending users to phishing pages | Store `return_path` separately, validating internal paths/allowlists. |
| Taking issuer/token endpoint from the callback | Code may be sent to the wrong authorization server | Store issuer and endpoints from trusted config inside the transaction; verify response `iss` when supported. |
| Logging `state`/verifiers/tokens | Data leakage that can assist replay or session hijacking | Redact sensitive query params, avoid logging secrets, limit telemetry and retention. |

## End-to-End Example

A project-management application supports sign-in via an OpenID Provider. The user is on `/projects` and clicks the sign-in button.

1. The client generates random `state` `S1`, `nonce` `N1`, and PKCE verifier `V1`, then computes challenge `C1`.
2. The client saves transaction `{S1, N1, V1, issuer, redirect_uri, session_ref, expires_at, return_path}` bound to the current session. Only after saving succeeds does it redirect.
3. The client sends an authorization request containing `state=S1`, `nonce=N1`, and `code_challenge=C1`.
4. After the user authenticates, the provider returns a callback with an authorization code and `state=S1`.
5. The client finds transaction `S1` within the right session, checks expiration and `PENDING` status, and consumes the transaction once.
6. The client sends the code along with `V1` to the stored issuer's token endpoint. The provider validates PKCE and code bindings and returns tokens.
7. The RP verifies the ID token—including signature, issuer, audience, expiration, and `nonce` `N1`—then creates the application session and redirects the user back to the validated `/projects` path.

If an attacker injects a callback carrying `state=S2` from another transaction into this browser, the client finds no transaction `S2` bound to the session and rejects it. If callback `S1` is replayed, the transaction is already consumed, so the next processing attempt fails. If the user opens two tabs, `S1` and `S2` continue to be handled independently without sharing verifiers or nonces.

## Principles to Remember

- `state` is a correlation value generated by the client before redirecting and returned by the authorization server in the callback. The client must match it strictly against a pending transaction.
- `state` must be random, per-request, time-bounded, bound to the browser/session, and consumed only once.
- Check `state` for both callbacks carrying `code` and callbacks carrying `error`. Missing, incorrect, expired, or already-used `state` must result in rejection.
- `state`, `nonce`, and PKCE serve distinct roles: callback correlation, ID token binding, and authorization code exchange protection.
- With multiple issuers, store the trusted issuer in the transaction and verify the response issuer when supported by the provider; `state` alone does not prevent every form of mix-up.
- Prefer an opaque `state` pointing to a controlled stored transaction. Never place tokens, verifiers, client secrets, personal data, or arbitrary URLs inside `state`.
