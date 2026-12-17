# Code Interception, Code Injection, and Transaction Swapping

The Authorization Code Flow transfers an authorization code from the authorization server to the OAuth client via the redirect URI. The client then sends the code to the token endpoint to exchange it for an access token and, when using OpenID Connect (OIDC), may also receive an ID token. Although an authorization code is short-lived and typically single-use, it remains a sensitive credential throughout its lifetime.

Three attack categories must be distinguished:

- **Code interception:** an attacker obtains the authorization code during redirection or on the device before the legitimate client exchanges the code.
- **Code injection:** an attacker causes the client to process an authorization code belonging to another transaction, typically to log the user into the attacker's account or bind the wrong identity.
- **Transaction swapping:** the response of one transaction is paired with the context of another transaction—for example, cross-swapping `state`, `verifier`, `nonce`, `issuer`, or user session.

These attacks typically exploit a client's failure to tightly bind the authorization response to the initiated transaction. The Authorization Code Flow must protect the code, callback, transaction state, and issuer identity. PKCE is an important protection layer, but it must be combined with `state`, `nonce`, exact redirect URI matching, issuer verification, and independent transaction management.

This lesson places scenarios within the scope of OAuth 2.0 and OIDC, applicable to web applications, native mobile applications, and services. Mitigations are described at the protocol and architectural level, independent of Java, Spring, or any specific framework.

After this lesson, learners will be able to:

- Identify assets, actors, and trust boundaries in the Authorization Code Flow.
- Distinguish between code interception, code injection, and transaction swapping.
- Explain how PKCE binds the authorization code to the initial transaction.
- Use `state` and `nonce` properly to prevent response injection and OIDC session confusion.
- Validate the issuer, redirect URI, client, and token endpoint to reduce mix-up risk.
- Design secure callback handling for multiple concurrent transactions.
- Build test cases and monitoring controls for errors related to the authorization response.

## 1. Transaction Model and Assets to Protect

An authorization transaction begins when the client creates an authorization request and ends when the code is exchanged for tokens or the transaction is canceled. Each login or authorization request must have its own transaction context.

Key assets include:

- Authorization code: a single-use credential exchanged for tokens.
- PKCE `code_verifier`: a temporary secret proving that the client holds the exact context it initiated.
- `state`: a value linking the authorization response to the transaction and initiating session on the client.
- OIDC `nonce`: a value linking the ID token to the initial authentication request.
- Issuer identity: the identity of the authorization server that processed the request.
- Redirect URI: the registered destination receiving the authorization response.
- Client session: the user session or login context that the client creates upon completion.
- Access token and ID token: credentials or assertions issued after the code exchange.

Participating components:

| Component | Responsibilities and Trust Boundaries |
|---|---|
| User agent | Browser or external user-agent that performs login and receives redirects |
| OAuth client | Creates transactions, holds state/verifier/nonce, receives callbacks, and exchanges codes |
| Authorization server | Authenticates the user, handles consent, and issues codes and tokens |
| Resource server | Verifies access tokens, sender constraints if any, and resource access permissions |
| Operating system / deep link router | Routes callbacks to the registered native application |
| Proxy / gateway | May forward requests; only trusted when boundaries and headers are controlled |

A secure client must know which transaction, issuer, client, and redirect URI the current response belongs to. If any value is missing or mismatched, the client must abort the transaction rather than guessing.

### 1.1. Standard Flow

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant B as Browser
    participant AS as Authorization server
    participant T as Token endpoint

    C->>C: Generate state, nonce, and PKCE verifier
    C->>C: Store separate transaction context
    C->>B: Open authorization request
    B->>AS: Authorization request + challenge + state
    AS->>AS: User authentication and consent
    AS-->>B: Redirect URI + code + state
    B-->>C: Callback
    C->>C: Look up transaction by state and verify issuer
    C->>T: Code + exact redirect_uri + code_verifier
    T->>T: Verify code, client, redirect_uri, and PKCE
    T-->>C: Token response
    C->>C: Verify ID token, nonce, and create session
~~~

`state`, `nonce`, and `code_verifier` values must be generated fresh for each transaction. A client should not use a single global variable holding the "currently active login transaction" because two windows or two concurrent logins can overwrite each other's data.

## 2. Code Interception — Stealing the Authorization Code

Code interception occurs when an attacker captures the code in transit during redirection before the legitimate client exchanges it. This scenario is especially significant for native applications using custom URI schemes.

### 2.1. Scenario on Native Applications

Suppose application A registers a callback using a custom scheme:

~~~text
com.example.app:/oauth/callback
~~~

The operating system may allow application B to register the same scheme. When the authorization server redirects the browser to that URI, the operating system might route the callback to application B or display an app chooser. If B receives the authorization code, B can attempt to send the code to the token endpoint.

In an implementation without PKCE, the code can be exchanged for tokens if other authorization server conditions are met. The attacker can then use the tokens within the granted permissions.

### 2.2. PKCE Prevents Exchanging an Intercepted Code

PKCE is defined in RFC 7636. Before opening the browser, the client generates a random `code_verifier` and computes `code_challenge`:

~~~text
code_challenge =
  BASE64URL-ENCODE(SHA256(code_verifier))
~~~

The client sends `code_challenge` along with `code_challenge_method=S256` in the authorization request. The authorization server stores the challenge bound to the authorization code.

When exchanging the code, the client sends the `code_verifier`. The authorization server recomputes the challenge and only issues tokens if the values match.

If application B only intercepts the code but does not possess the verifier generated by A, B's token request will fail. An intercepted code alone is insufficient to obtain tokens.

### 2.3. Requirements for Proper PKCE Implementation

- Generate a random verifier with sufficient entropy, fresh for each authorization transaction.
- Use `S256`; do not use a fixed verifier or reuse it across multiple logins.
- Store the verifier in the appropriate transaction context and do not write it to logs.
- Send the challenge in the authorization request and the verifier in the token request.
- The authorization server must actually validate the verifier; merely accepting PKCE parameters without verifying them provides no protection.
- Do not fall back to a non-PKCE flow when the token endpoint returns an error.
- Maintain the binding between the code, client, and redirect URI according to authorization server rules.

PKCE primarily prevents an attacker from stealing a code and exchanging it using a client that does not hold the verifier. It does not protect the verifier if malware or XSS controls the client itself, and it does not replace `state` for binding the callback to the user session.

### 2.4. Redirect URIs and Deep Links

For native apps, prefer claimed HTTPS redirects linked to the application via platform mechanisms:

- iOS Universal Links.
- Android App Links.

This mechanism allows the operating system to verify the association between the domain and the application, reducing the risk of another app hijacking a custom scheme. If a private-use URI scheme must be used, choose a dedicated namespace and always use PKCE.

The authorization server must perform exact redirect URI matching according to the applicable rules. The client must verify that the callback matches the expected scheme, host, and path. Do not use overly broad wildcards or uncontrolled intermediate redirects.

## 3. Code Injection — Inserting a Code from Another Transaction

Code injection occurs when the client receives a valid authorization code, but that code does not belong to the transaction the client is expecting. Unlike code interception, the attacker may not need to steal the victim's code. They generate a code in their own transaction and find a way to deliver that code into the victim's callback.

### 3.1. Login CSRF Using an Authorization Code

Suppose a web application does not validate `state`:

1. The attacker opens the application and initiates login with the attacker's account.
2. The attacker completes authentication at the authorization server and receives a code for their own account.
3. The attacker constructs a callback URL containing that code.
4. The attacker sends the URL to the victim via a message or web page.
5. The victim opens the URL; the application receives the code and exchanges it for tokens.
6. The application creates a session in the victim's browser, but that session belongs to the attacker's account.

The victim may believe they are using their own account while all data they enter or link during the session is attached to the attacker's account. This is a form of login CSRF or account/session confusion.

Potential impacts include:

- The victim uploads personal data into the attacker's account.
- The victim links an external account to the attacker's profile.
- The victim creates or approves data inside an account that does not belong to them.
- Subsequent actions are misattributed and difficult to investigate.

### 3.2. `state` Links the Callback to the Initiated Transaction

The client generates a random `state` each time authorization begins. This value is stored in the session or transaction context. When the callback returns, the client must:

1. Read `state` from the response.
2. Look up the pending transaction with an exact `state` match.
3. Confirm the transaction belongs to the expected initiating session or context.
4. Atomically mark `state` as used.
5. Only then proceed with processing the code.

If the attacker sends a code from their transaction without a valid `state` for a pending transaction in the victim's session, the callback is rejected.

`state` must be unpredictable, fresh per transaction, and must not contain secrets or personal data. `state` can be a lookup key referencing a server-side transaction record, rather than encoding full session details into the URL.

### 3.3. PKCE and `state` Have Distinct Roles

PKCE and `state` complement each other:

| Mechanism | Question Answered | Threats Mitigated |
|---|---|---|
| PKCE | Does the party exchanging the code possess the verifier of the transaction that created the challenge? | Intercepted code or code handed to a client without the verifier |
| `state` | Does the callback belong to the transaction the client initiated in the current context? | Login CSRF, callback injection, and session confusion |
| OIDC `nonce` | Was the ID token issued for this specific authentication request? | ID token replay or token paired with another transaction |
| Issuer validation | Which authorization server did the response and token come from? | Authorization server mix-up and issuer confusion |
| Redirect URI binding | Was the code issued for the client's registered redirect URI? | Code diverted to an unauthorized endpoint |

Do not omit `state` just because PKCE is enabled. Nor should `state` be treated as a substitute for PKCE verification at the token endpoint.

## 4. Transaction Swapping

Transaction swapping is a class of flaws in which data from one authorization transaction is paired with another transaction. This flaw often occurs when a client allows multiple concurrent logins but only stores a single `state`, `verifier`, or `nonce`; or when the client fails to verify the issuer before sending the code to the token endpoint.

### 4.1. Overwriting the Transaction Context

Suppose a user opens two logins in two tabs:

- Transaction A generates `state-A`, `verifier-A`, and `nonce-A`.
- Transaction B generates `state-B`, `verifier-B`, and `nonce-B`.
- The client only stores one `currentVerifier` variable and one `currentState` variable.
- Transaction B overwrites A's data.
- Callback A returns, but the client uses `verifier-B` or `nonce-B`.

The result may be a rejected request, or more seriously, an improperly processed response if the client has fallbacks or loose data pairing.

Mitigation:

- Each transaction has its own transaction ID and record.
- `state` serves as the lookup key for the transaction record.
- The record contains `verifier`, `nonce`, expected `issuer`, `client ID`, `redirect URI`, creation timestamp, and status.
- The callback only consumes the record with a matching `state`.
- The record is atomically marked consumed before or during code exchange.
- Expired or already-used transactions cannot be reused.

Do not store a single application-wide verifier or nonce when multiple authorization transactions can exist.

### 4.2. Authorization Server Mix-Up

A client may support multiple authorization servers—for example, logging in with corporate accounts or partner accounts. If the client does not verify which issuer a response belongs to, an attacker can exploit the flow of one authorization server to make the client send the code to the token endpoint of a different authorization server.

The consequence can be sending the code to the wrong token endpoint, exposing credentials, or binding the wrong issuer identity to the user.

Mitigations:

- Use configured issuers and discovery metadata from trusted sources.
- Bind the expected issuer into the transaction record upon initiation.
- Verify the authorization response issuer before sending the code to the token endpoint.
- Use the `iss` authorization response parameter per RFC 9207 when supported by the authorization server.
- Optionally use dedicated redirect URIs per authorization server to isolate callbacks.
- Verify the `iss` claim in the ID token, signature, `aud`, and `nonce` before creating an OIDC session.
- Do not select the token endpoint based on arbitrary data supplied by the callback or client request.

Checking `iss` in the ID token after code exchange is necessary for OIDC, but if the code has already been sent to the wrong token endpoint beforehand, late verification may not prevent code leakage. Therefore, the issuer must be identified from the response or from the redirect boundary prior to token exchange.

### 4.3. Misbinding Responses Across Users or Sessions

A cryptographically valid response can still be attached to the wrong user session if the client fails to bind `state` to the initiating session. For example, user A's callback is processed under user B's session cookie because a proxy, tab, or callback handler uses the wrong session context.

The client must verify that the transaction record belongs to the exact initiating session. For web applications, `state` is typically bound to the browser session or a server-side transaction record. For native apps, `state` must be bound to the local transaction and the callback must be confirmed as pending within the app.

If the application supports account linking, it must require the logged-in user to explicitly confirm the linking action and verify the target account's identity. Never automatically treat an arbitrary authorization response as consent for account linking.

## 5. OIDC Verification to Prevent Identity Confusion

OAuth 2.0 focuses on authorization. When using OIDC, the client must also verify the ID token to know which identity was authenticated in the transaction.

After exchanging the code, the client must check at least:

- The ID token signature against the issuer's trusted keys.
- `iss` matches the expected issuer in the transaction context.
- `aud` contains the application's client ID.
- `exp` is still valid; other time claims are handled per OIDC.
- `nonce` matches the value created by that exact transaction.
- `azp` is verified when multiple audiences are present per OIDC rules.
- Additional conditions required by the application's profile and policy.

Do not merely decode the payload and extract `sub` or `email` to create a session. Do not use an ID token from transaction A to complete transaction B simply because the token signature is valid.

If the application uses multiple issuers, users must be identified by the appropriate combination of issuer and subject, avoiding treating identical subjects from two different issuers as the same identity. Email addresses can change or may not be unique; do not use email as the primary identifier unless the identity contract guarantees it.

## 6. Secure Callback Handling

The callback handler is the ingestion point for data crossing an external boundary. Every parameter in the callback must be treated as untrusted input until validated.

### 6.1. Validation Sequence

A general processing approach:

~~~text
handleAuthorizationCallback(callback, browserSession):

    params = parseStrictly(callback)

    if params contain duplicate security parameters:
        reject

    state = requireSingleValue(params.state)
    transaction = findPendingTransaction(browserSession, state)

    if transaction does not exist:
        reject

    if transaction is expired or already consumed:
        reject

    if response issuer does not match transaction.expectedIssuer:
        reject

    if response contains error:
        consume transaction
        handle authorization error
        return

    code = requireSingleValue(params.code)

    atomically mark transaction as consumed or exchanging

    tokenResponse = exchangeCode(
        code = code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.codeVerifier,
        tokenEndpoint = transaction.tokenEndpoint
    )

    validateTokenResponse(tokenResponse, transaction)

    if OIDC:
        validate ID token signature, issuer, audience, time and nonce

    create application session for the intended user
    erase temporary transaction secrets
~~~

This is pseudocode illustrating the validation order; function names and transaction storage depend on the architecture. Transaction marking must be designed so that two concurrent callbacks cannot simultaneously exchange the same code or consume the same `state`.

### 6.2. Rejecting Duplicate or Invalid Parameters

A callback may contain repeated parameters such as two `state`, `code`, or `iss` values. If a parser picks the first value at one layer and the last value at another layer, components may interpret the callback differently.

The client should:

- Reject security parameters that appear multiple times if the profile disallows it.
- Reject missing, malformed, or unmatched `state` values.
- Reject responses containing both `code` and `error` if inconsistent with the protocol.
- Limit URL size and parameter count.
- Parse URLs using a standard parser, not simple regex substring matching.
- Do not automatically follow subsequent redirects before verifying the destination.

### 6.3. Preventing Leakage of `code` and `state`

The authorization code is commonly transmitted in the callback URL. Therefore:

- Do not write the raw callback URL to access logs or analytics.
- Do not include the code in crash reports, telemetry, or notifications.
- Minimize third-party resources loaded on the callback page.
- Do not let the callback page forward the code via query string to another domain.
- Clear or replace the callback URL from the address bar after processing if the browser architecture permits.
- Do not store `state`, `verifier`, or `code` in unprotected shared storage.

PKCE reduces the value of a leaked code, but that is not a reason to allow logging credentials.

## 7. Controls by Client Type

### 7.1. Server-Side Web Applications

Web applications typically maintain a server-side session and receive callbacks via a backend endpoint. Key controls:

- `state` is generated and bound to the browser session before redirecting.
- `verifier` is stored in a server-side transaction record.
- Session cookies have appropriate protective attributes such as `Secure`, `HttpOnly`, and `SameSite` per architecture.
- The callback verifies `state` and `issuer` prior to token exchange.
- The token endpoint is retrieved from trusted issuer configuration, not from the callback.
- Create the login session only after the token response and ID token have been verified.
- Prevent open redirects at the callback and subsequent endpoints.

PKCE remains useful for confidential web clients. Client secrets or client authentication methods do not replace `state` and do not by themselves prevent code injection into the browser session.

### 7.2. Browser-Based JavaScript Applications

Browser-based applications must store transaction context within an appropriate scope and protect it against XSS. If an attacker executes JavaScript within the application's origin, they can manipulate the login flow or read in-memory data.

Controls:

- Use Authorization Code Flow with PKCE.
- Generate a fresh `state`, `verifier`, and `nonce` for every transaction.
- Do not share a single transaction object across multiple tabs without safe synchronization.
- Use Content Security Policy and XSS defenses.
- Do not store tokens or verifiers in URLs or logs.
- Consider a BFF to keep tokens server-side where appropriate.

### 7.3. Native Applications

Native applications should:

- Be registered as public clients.
- Use Authorization Code Flow with PKCE `S256`.
- Open an external user-agent instead of an embedded WebView.
- Prefer verified claimed HTTPS redirects.
- If using a custom scheme, assume another app could intercept the callback and rely on PKCE to protect the code.
- Store per-transaction verifiers in appropriate local storage.
- Validate `state` and `issuer` before exchanging the code.
- Delete the transaction context upon completion or expiration.

### 7.4. Backend or Service-to-Service Clients

For service-to-service calls, authorization code is usually not the primary flow for non-interactive workloads. However, if a service acts as an OAuth client in an Authorization Code Flow, it must still bind the code to the client, redirect URI, `state`, and PKCE according to the applicable profile.

Do not use an authorization code as a long-lived credential. Do not pass codes through queues or logs as business data. For workloads without user interaction, choose an appropriate grant according to the OAuth model and authorization server policy.

## 8. Attack Comparison Table

| Attack | What the Attacker Aims to Achieve | Commonly Exploited Weakness | Key Mitigations |
|---|---|---|---|
| Code interception | Obtain the code to exchange it for tokens | Hijacked custom scheme, missing PKCE | PKCE `S256`, secure redirect URI, single-use code |
| Code injection | Inject the attacker's code into the victim's callback | Missing `state` or `state` not bound to session | Per-transaction `state`, PKCE, session verification |
| Transaction swapping | Pair a response with another verifier/nonce/issuer/session | Shared or overwritten transaction context | Separate transaction record, `state` lookup, atomic consumption |
| Authorization server mix-up | Send code to the wrong issuer's token endpoint | Missing issuer check or untrusted dynamic endpoint | `iss` response parameter, per-issuer redirect URI, trusted metadata |
| OIDC response replay | Reuse an old ID token or response | Missing nonce/expiration check or unconsumed transaction | `nonce`, `exp`, `state`, replay protection |
| Callback parameter pollution | Cause different layers to parse different code/state/iss values | Duplicate parameters, inconsistent parsers | Strict parsing, reject duplicate security parameters |

Attack categories can be chained. For example, an attacker intercepts a code and injects it into another callback; or swaps a response between two issuers and subsequently causes identity confusion. Threat modeling must examine event chains and trust boundaries, not just isolated flaws.

## 9. Controls at the Authorization Server

The authorization server is also responsible for reducing code interception and injection risks:

- Require PKCE for public clients; prefer `S256`.
- Bind the code to the registered client ID and redirect URI.
- Use random, short-lived, single-use authorization codes.
- Reject codes that are already used, expired, or belong to the wrong client or redirect URI.
- Store the PKCE challenge bound to the code and verify `code_verifier` at the token endpoint.
- Do not redirect to a URI that does not match registration.
- Provide issuer identification in the authorization response when supporting multiple issuers per RFC 9207.
- Do not expose codes or tokens in error messages or unnecessary logs.
- Apply brute-force protection and rate limiting on appropriate endpoints.

The client and authorization server must work together. PKCE is ineffective if the authorization server accepts token requests without verifying the verifier. `state` is ineffective if the client fails to store or validate it.

## 10. Threat Modeling by Assets, Threats, and Controls

A threat model can be built by explicitly documenting assets, attack paths, impacts, and mitigations.

| Asset | Threat | Impact | Controls |
|---|---|---|---|
| Authorization code | Intercepted at redirect | Attacker exchanges code for tokens | PKCE, secure redirect URI, short-lived code |
| Transaction `state` | Forged or swapped | Callback attached to wrong session | Random `state`, session-bound storage, single-use check |
| PKCE `verifier` | Leaked or overwritten | Attacker exchanges code or transactions get crossed | Per-transaction storage, protect memory/storage |
| OIDC `nonce` | Ignored or reused | ID token bound to wrong request | Separate `nonce`, verify in ID token |
| Issuer identity | Confused across multiple ASes | Code sent to wrong token endpoint | `iss`, dedicated redirect, trusted metadata |
| Redirect URI | Hijacked or forwarded | Code sent to attacker | Exact redirect matching, claimed HTTPS link |
| Client session | Logged into wrong account | Account confusion, misbound data | State-session binding, verify identity before session creation |

Risk assessment should evaluate:

- Whether an attacker can control another app on the same device.
- Whether an attacker can send links or deep links to the victim.
- Whether the application supports multiple issuers or multiple concurrent transactions.
- Whether there are proxies, gateways, open redirects, or intermediate callback endpoints.
- Which APIs the issued tokens access and what sensitive permissions they carry.
- What financial, data, or administrative impact logging into the wrong account could cause.

## 11. Testing and Monitoring

Tests should cover both happy paths and intentional failure scenarios:

1. Callback missing `state`.
2. `state` does not match the current transaction.
3. Code generated from a different transaction.
4. Already-used or expired code.
5. Code exchanged with the wrong verifier.
6. Two concurrent logins completing in reverse order.
7. Callback A returns after transaction B has been created.
8. Callback from an issuer different from the selected issuer.
9. Code from issuer A sent to issuer B's token endpoint.
10. ID token with a mismatched `nonce`.
11. Callback containing multiple `code`, `state`, or `iss` parameters.
12. Redirect URI differs from the registered value.
13. Callback routed via another app registering the same custom scheme.
14. Proxy modifying `Host` or untrusted forwarded headers.
15. User reopens an old callback after the transaction has been consumed.

Monitoring should record security events without storing credentials:

- Non-sensitive internal transaction ID.
- Selected issuer and issuer verification result.
- `state`/`nonce`/PKCE validation results.
- Standardized error codes for callback rejection reasons.
- Counts of failed code exchanges or code reuse attempts.
- Counts of detected `state` replays or already-consumed transactions.
- Client ID, configured registered redirect URI, and timestamp.

Do not log authorization codes, `code_verifier`, access tokens, refresh tokens, full ID tokens, or callback URLs containing codes. When investigation is needed, use correlation IDs that carry no authentication capability and restrict access to logs.

## 12. Real-World Scenario

A mobile application supports login with corporate accounts and partner accounts. Initially, the application used a shared custom URI scheme, did not enable PKCE, and stored `state` in a single global variable. Users triggered two logins close together, causing the second transaction's `state` to overwrite the first. Another application also registered the same scheme and received callbacks.

During a security assessment, the team identified three issues. Another app could intercept the code due to missing PKCE; a callback could be injected from another transaction because `state` was not properly validated; and the client could send a code to the wrong issuer's token endpoint because it did not store the issuer in the transaction context.

The team fixed the flow as follows:

- Registered the native app as a public client and enabled Authorization Code Flow with PKCE `S256`.
- Used verified claimed HTTPS app links as redirect URIs.
- Generated a separate `state`, `nonce`, and `verifier` per transaction.
- Stored the issuer, token endpoint, redirect URI, and verifier in an independent transaction record.
- Validated `state` and issuer before exchanging the code.
- Verified the ID token signature, issuer, audience, expiration, and `nonce`.
- Consumed transactions once, handled concurrent callbacks safely, and erased temporary data.
- Added tests for intercepted codes, code injection, cross-swapped responses, and callback replay.

After the changes, even if another app receives a callback due to platform misconfiguration, the code cannot be exchanged without the verifier. An attacker-generated code is rejected in the victim's session because `state` does not match. Responses from a different issuer are also rejected prior to token exchange. Layered controls address distinct weaknesses within the same flow.

## 13. Self-Check

**Scenario 1:** A native app uses a custom URI scheme. Another app receives the authorization code. Can the attacker exchange the code for tokens?

The code alone is not sufficient if the client uses PKCE properly. The authorization server requires the `code_verifier` matching the initial transaction's challenge; an app that receives the code without the verifier cannot exchange it for tokens.

**Scenario 2:** A web app does not check `state`. The attacker sends the victim a callback containing a code from the attacker's account. What is the risk?

The client may establish a victim session under the attacker's account. The victim may enter or link data into the wrong account. This is login CSRF or code injection.

**Scenario 3:** The client has PKCE enabled. Can `state` validation be removed to simplify the callback?

No. PKCE proves the party exchanging the code holds the verifier; `state` binds the callback to the initiated transaction and session. The two mechanisms mitigate different risks.

**Scenario 4:** A client supports two authorization servers. The client only verifies `iss` in the ID token after sending the code to the token endpoint. Is this sufficient against mix-up?

No. The code may already have been sent to the wrong token endpoint before the ID token is verified. The client must verify the issuer in the authorization response or use separate redirect boundaries before token exchange.

**Scenario 5:** Two concurrent logins share a single verifier variable. The first login's callback returns after the second login starts. What can happen?

The verifier has been overwritten, causing the code to no longer match the PKCE transaction or the client to misprocess the response. Each transaction needs a separate record looked up by `state` and consumed only once.

**Scenario 6:** An ID token has a valid signature, but its `nonce` belongs to a different transaction. Should a session be created?

No. The client must verify that `nonce` matches the current transaction. A valid signature does not prove the token belongs to the active login request.

## 14. Key Principles to Remember

- Code interception is stealing a code; code injection is feeding another transaction's code into the client; transaction swapping is pairing a response with the wrong transaction context.
- PKCE `S256` binds the code to the verifier of the transaction that generated the challenge.
- `state` binds the callback to the initiated transaction and session.
- OIDC `nonce` binds the ID token to a specific authentication request.
- Issuer must be verified prior to token exchange when a client supports multiple authorization servers.
- Every transaction must have its own `state`, `verifier`, `nonce`, and `issuer` context; do not use global variables that can be overwritten.
- The authorization server must bind the code to the client and redirect URI, use short-lived codes, and permit single-use exchange only.
- Callbacks must be parsed strictly, duplicate parameters rejected, and credentials never logged.
- Create the application session only after code exchange, token validation, and all transaction bindings succeed.
