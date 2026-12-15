# PKCE, state, nonce, and authorization code errors

## 1. Objectives and scope

The user entered the right password and even completed MFA, yet the application still reports "state mismatch," "invalid nonce," or "invalid_grant." This is not necessarily a user authentication failure. The login flow must also prove the response belongs to the right transaction, the authorization code is exchanged by the right party, and the ID token matches the initial request.

In systems using Keycloak as the centralized identity platform, these checks span the browser, application, transaction store, and Keycloak. This lesson focuses on Authorization Code with PKCE in OAuth 2.0/OpenID Connect, applicable to websites, SPAs, desktop, and mobile apps independent of language or framework.

After this lesson, learners can:

- Distinguish the roles and lifecycles of `state`, `nonce`, `code_verifier`, `code_challenge`, and the authorization code.
- Identify whether an error occurs at the authorization endpoint, callback, token endpoint, or ID token verification step.
- Diagnose lost cookies, overwritten transactions, repeated callbacks, wrong PKCE, and expired codes.
- Design transaction storage suitable for multiple tabs or multiple replicas.
- Test rejection cases without disabling protections just to make login work.

Examples use realm `workforce`, client `employee-portal`, and callback `https://portal.example.com/oidc/callback`. These are illustrative identifiers. In deployment, always verify against the documentation and policies of the exact Keycloak version, browser, and OIDC library in use.

## 2. What do these values protect?

| Value | Where created in sample flow | Where does it travel? | Primary verifier | What it binds |
| --- | --- | --- | --- | --- |
| `state` | Application when starting login | Authorization request and callback response | Application/OAuth library | Response to the initiated transaction and browser context |
| `nonce` | Application for OIDC request | Authorization request then claim in ID token | Application/OIDC library | ID token to the corresponding login request |
| `code_verifier` | Application when creating PKCE transaction | Held at client, sent in token request | Keycloak | Party exchanging code to the transaction that had the challenge |
| `code_challenge` | Derived from verifier | Authorization request | Keycloak stores link and checks on exchange | Code issued with challenge must be proven later |
| Authorization code | Keycloak after completing authorization flow | Callback then token request | Keycloak | Client, redirect, and constraints of the code issuance |

These values are not arbitrarily interchangeable. `nonce` is not an MFA OTP; an authorization code is not an access token; `state` is not an SSO session ID. A claim or parameter named `session_state` or `sid` also does not replace OAuth transaction `state`.

Under modern OAuth security best practices, public clients using Authorization Code require PKCE; confidential clients are also recommended to use PKCE. PKCE, OIDC nonce, and state have roles in CSRF defense, though relying on any mechanism requires satisfying specific conditions. The lesson's sample flow uses library-managed state, nonce, and PKCE to keep transaction binding explicit. [OAuth Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)

Do not infer that dropping `state` is always safe merely because a request carries `code_challenge`, or that dropping nonce affects no OIDC configurations. Before changing anything, know which protections the library uses and whether they are fully enforced.

## 3. Tracing a complete transaction

### 3.1. Storing the transaction before redirecting

An application with a backend may store a temporary record like this:

```text
transaction_id: internal identifier for observability
browser_binding: bound to the initiating browser context
state: random transaction value
nonce: random OIDC transaction value
code_verifier: PKCE secret for the transaction
issuer: https://sso.example.com/realms/workforce
client_id: employee-portal
redirect_uri: https://portal.example.com/oidc/callback
created_at: start timestamp
expires_at: expiration timestamp of transaction record
status: pending
return_path: validated internal path
```

This is an illustrative data model, not a mandatory Keycloak schema. A library may store state server-side, in protected cookies, or via another mechanism. The core requirement is retrieving the exact transaction data, protecting integrity, binding to the initiating context, and preventing reuse beyond the allowed lifecycle.

### 3.2. Authorization request

Illustrative parameters before URL-encoding:

```text
response_type=code
client_id=employee-portal
redirect_uri=https://portal.example.com/oidc/callback
scope=openid profile
state=<STATE_OF_TRANSACTION_A>
nonce=<NONCE_OF_TRANSACTION_A>
code_challenge=<CHALLENGE_OF_TRANSACTION_A>
code_challenge_method=S256
```

The application must persist required data before the browser leaves the page. If an asynchronous save has not finished before redirecting, the callback may return before the record is ready.

### 3.3. Callback and code exchange

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as OIDC Application
    participant S as Transaction Store
    participant K as Keycloak
    A->>S: Save state, nonce, verifier, and browser binding
    A-->>B: Redirect to authorization endpoint
    B->>K: Code request + state + nonce + S256 challenge
    K->>K: Login and authorization policy
    K-->>B: Callback with code + state
    B->>A: Invoke callback
    A->>S: Fetch exact transaction, verify state and binding
    A->>K: Code + verifier + redirect_uri
    K->>K: Validate code and PKCE
    K-->>A: Access token and ID token
    A->>A: Validate ID token, including transaction nonce
    A->>S: Finalize and clean up transaction
    A-->>B: Establish application session per design
```

For a confidential client, the token request must also authenticate the client via the registered mechanism. PKCE does not replace the client secret, private key, or that client authentication mechanism.

In the sample Code flow, `nonce` is typically checked after receiving the ID token from the token endpoint. Therefore, "received token" does not equal "login complete"; the application can still reject an ID token that does not match the transaction.

## 4. Diagnosing PKCE errors

### 4.1. Checking the exact transformation

For `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Per RFC 7636, a verifier is 43 to 128 characters long, uses the allowed unreserved character set, and is generated with sufficient entropy. A common approach is 32 cryptographically random bytes encoded as unpadded Base64url, yielding a 43-character verifier. [PKCE, RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)

Common transformation mistakes:

| Mistake | Consequence |
| --- | --- |
| Taking hex string of SHA-256 then Base64 | Challenge differs from transforming raw digest bytes |
| Using standard Base64 with `+`, `/`, `=` | Wrong format compared to expected Base64url |
| Hashing extra quotes or newlines | Challenge computed from different input |
| Sending `code_verifier` equal to the challenge itself | Keycloak receives a value not matching original verifier |
| Generating a new verifier at callback | Code-issued transaction does not bind to the new verifier |
| Reading verifier from another tab | Well-formed value that does not match the code |
| Sending `plain` when client requires `S256` | Fails required method policy |

Do not switch to `plain` to hide an `S256` implementation bug. Having the user sign in again also cannot fix a broken hash function or verifier storage bug.

### 4.2. Example data generation with Web Crypto

The following JavaScript example only illustrates generating transaction material in a browser with Web Crypto. It is not a complete OAuth client and does not dictate storage mechanisms:

```javascript
function base64url(bytes) {
  const binary = Array.from(bytes, byte => String.fromCharCode(byte)).join("");
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function randomValue() {
  return base64url(crypto.getRandomValues(new Uint8Array(32)));
}

async function challengeFor(verifier) {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(verifier)
  );
  return base64url(new Uint8Array(digest));
}

async function createLoginMaterial() {
  const verifier = randomValue();
  return {
    state: randomValue(),
    nonce: randomValue(),
    verifier,
    challenge: await challengeFor(verifier),
    method: "S256"
  };
}
```

Do not use `Math.random()`, timestamps, or user IDs in place of a cryptographic randomness source. Do not log the returned object to the console, analytics, or logs; it contains the verifier and transaction-binding data.

To test the challenge calculation function in isolation, RFC 7636 provides a public test vector:

```text
verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

S256 challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

This is fixed test data and must never be used for real transactions. Passing the vector only proves the transformation; it does not prove the verifier is stored and retrieved properly in the application.

### 4.3. Checking client configuration in Keycloak

Select the right realm and right OIDC client. Confirm Authorization Code is enabled and the PKCE policy actually requires `S256` as intended. Setting locations or labels may differ across Admin Console versions.

Keycloak documentation distinguishes between allowing a client to send PKCE and enforcing a specific PKCE method. Server support for PKCE does not automatically prove every client is forced to use PKCE. [OIDC client PKCE configuration](https://www.keycloak.org/docs/latest/server_admin/index.html)

Inspect both actual requests:

```text
Authorization endpoint:
code_challenge present
code_challenge_method = S256

Token endpoint:
code_verifier present
verifier belongs to the exact transaction that created the challenge
```

A missing parameter error at the authorization endpoint differs from failing to prove the verifier at the token endpoint. Specific error codes depend on validation location and version; check sanitized `error`, `error_description`, and Keycloak server events together.

## 5. Diagnosing state errors

### 5.1. Who detects state mismatch?

Keycloak receives `state` from the client and echoes it back in the corresponding protocol response. Only the application knows the expected value and initiating browser context. Thus "state mismatch" is typically detected by the application's OAuth/OIDC library or callback handler.

If Keycloak returned a code yet the application never sent a token request, check the callback and transaction store before investigating PKCE at Keycloak. Missing token request logs can signal that state validation blocked the flow early.

### 5.2. Distinguishing three failure modes

| Failure mode | Diagnostic question |
| --- | --- |
| Callback missing state | Did the app send state initially? Did a proxy or parser strip the parameter? |
| State present, transaction not found | Did the record expire, cookie drop, wrong host used, callback hit another replica, or store get cleared? |
| Transaction found, state/binding mismatch | Transaction overwritten, wrong tab, stale cookie, or response not from this initiation? |

A syntactically valid state is not enough. If a callback can supply any arbitrary state and be accepted without binding to the initiating browser context, the transaction-binding protection is weakened.

### 5.3. Multiple tabs and a single storage slot

A common design bug:

```text
Tab A starts login -> saves current_state = A
Tab B starts login -> overwrites current_state = B
Tab A receives callback state = A
App reads current_state = B -> mismatch
```

The same situation can mix up `nonce` and `verifier`. The solution is managing concurrent transactions separately, bound to appropriate state/binding and expiration, rather than a single global set of variables for all login attempts.

Do not overwrite the expected state with the state received from the callback. That makes comparison always succeed and removes the very check protecting the flow.

### 5.4. Cookies, storage, and domains

Fields to check when transaction records depend on cookies:

- Was the cookie set before leaving the application?
- Do Domain and Path cover the actual callback?
- Does the callback use a different public host than the initiation?
- Does the cookie have Secure and is it returning over HTTPS properly?
- Is SameSite compatible with the callback method and browser context?
- Are cookies blocked or storage data lost when switching tabs, WebViews, or browsers?

With `response_mode=form_post`, the response is sent via HTTP POST with a form body, differing from a GET callback with query parameters. The callback handler and cookie settings must be verified for the exact response mode. [OAuth Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html)

Do not set `SameSite=None` or an overly broad Domain as a default fix. First identify which request lacks the cookie and why the browser blocked it. Cookie settings must also go hand in hand with Secure, host/path scoping, and the application's CSRF protections.

For browser-side storage, `sessionStorage`, in-tab memory, and `localStorage` have different lifecycles and sharing scopes. Choose based on application and library model; do not move all verifiers into a shared store just to survive page refreshes. XSS can still impact data readable by JavaScript.

### 5.5. Multiple replicas

```text
Login initiated on replica A
    -> transaction stored in A's memory
Callback lands on replica B
    -> B cannot find state or verifier
```

If the application runs multiple replicas, the design must ensure the callback can read the corresponding transaction—such as a controlled shared store or library-supported protected cookies. When using encrypted/signed cookies, all participating replicas also need compatible key configurations aligned with rotation policy.

Sticky sessions can reduce one symptom but do not inherently solve node loss, restarts, or mismatched cookie signing keys. Analyze both storage mechanics and deployment lifecycle.

## 6. Diagnosing nonce errors

### 6.1. Nonce lives in the ID token

In a standard OIDC flow, the application sends `nonce` in the authorization request and expects the matching nonce in the ID token. If the request sent a nonce, the ID token must contain that value and the client must validate it. In Authorization Code, nonce is not mandatory for every OIDC setup, but once used, validation must never be bypassed on error. [Nonce and ID token validation in OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)

Illustrative payload after token validation:

```json
{
  "iss": "https://sso.example.com/realms/workforce",
  "sub": "user-42",
  "aud": "employee-portal",
  "nonce": "<NONCE_OF_TRANSACTION_A>"
}
```

Real tokens also have signatures, expirations, and relevant claims. Do not use payload decoding to replace OIDC library validation. Comparing nonce does not replace checking issuer, audience, signature, and expiration.

Do not look for nonce in the access token and conclude Keycloak failed to return nonce. Access tokens and ID tokens serve different roles; whether an access token has a nonce claim is not the application's ID token verification contract.

### 6.2. Common causes

| Symptom | Hypothesis to check |
| --- | --- |
| Request had nonce, ID token reported missing nonce | Reading the right ID token and the right transaction response? |
| Nonce in ID token differs from stored value | Overwritten transaction, reading cached token, or mixing tab data |
| Token endpoint succeeds, app fails to create session | Downstream ID token, nonce, issuer, or audience validation failure |
| Error only after refresh/repeated callback | Transaction already cleaned up or handler re-processing stale response |
| Only one replica fails | Inconsistent transaction store or cookie protection keys |

Keep the expected nonce scoped per transaction. Do not reuse one long-lived nonce across all logins for a user. Nor generate a new nonce at callback and compare it with the token; the nonce to verify is the value sent at initiation.

If the ID token genuinely does not match a known transaction, halt application session creation and start a fresh flow per design. Do not "accept once" by disabling nonce checks in production.

### 6.3. Nonce is not an authorization tool

Nonce binds an authentication response; it does not prove the user completed MFA, holds an admin role, or belongs to a given tenant. Those decisions require corresponding claims, data sources, and policies.

A valid nonce also does not permit an application to trust an ID token from an arbitrary realm. Issuer and client audience must belong to known configurations; with multiple tenants/realms, bind the expected issuer to the transaction upfront.

## 7. Diagnosing authorization code errors

### 7.1. Key properties to remember

An authorization code is a short-lived value exchanged for tokens, not a long-term user credential. It is bound to the client and transaction constraints, single-use, and must be protected along the callback leg. [Authorization Code in RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749#section-4.1.2)

Applications should treat the code as opaque. Do not parse internal structures, alter characters, or depend on how Keycloak encodes codes for business logic.

### 7.2. One `invalid_grant` has many causes

| Cause | Evidence to inspect |
| --- | --- |
| Code already exchanged | Are there two token requests for the same transaction? Did the first succeed? |
| Code expired | Callback and exchange timestamps; any queue, breakpoint, or long processing delay? |
| Wrong client | Do authorization request and token request Client IDs match? |
| Wrong realm/endpoint | Which issuer issued the code, which issuer received the exchange request? |
| Redirect mismatch | Is `redirect_uri` in both steps the exact value of the same transaction? |
| Wrong PKCE | Does the token request carry the original verifier and matching method? |
| Code truncated or altered | Did a proxy/parser preserve the exact value and encode/decode properly? |

If the token endpoint returns `invalid_client`, investigate client authentication as a separate branch. Not every error at the token endpoint is caused by the authorization code or PKCE.

### 7.3. Repeated callbacks and retries

Causes of duplicate code exchange requests:

- User refreshes the callback URL or clicks Back/Forward.
- Both frontend and backend process the same code.
- Handler registered twice or two instances race to process the same transaction.
- HTTP client automatically retries POST on connection loss.
- A proxy or background job replays the request.

A code exchange may have succeeded at Keycloak while the response was lost in transit. Retrying is not guaranteed to return the same tokens; the single-use code may already be consumed. Distinguish pre-send errors from post-send indeterminate outcomes, avoiding blind retries of transactions carrying single-use credentials.

The design should ensure a single owner performs the code exchange with coordinated transaction locking. Once complete, redirect the user to a clean application URL instead of leaving the code in the callback URL prone to refreshes.

### 7.4. Code expiration vs. user login time

Time spent entering passwords or MFA mostly occurs before the code is issued. When diagnosing expired codes, measure the interval from code issuance/callback receipt to token exchange, rather than only measuring total time the user spent on the login page.

Application transaction lifetime, Keycloak login session time, and authorization code lifespan are separate clocks. Do not increase all timeouts to silence an unclassified error. A long queue or breakpoint at the callback should be fixed in the processing flow, not by turning codes into long-lived credentials.

## 8. Confusing transactions with identity brokering

If Keycloak brokers an external identity provider, there are at least two distinct relationships to separate:

```text
Application <-> Keycloak
Keycloak <-> External Identity Provider
```

Each relationship has its own client, callback, state, and potentially PKCE/nonce. An authorization code issued by the external provider to Keycloak is not the code the application uses to exchange for tokens at Keycloak's realm.

When seeing state or PKCE errors, identify which party raised the error and which relationship's endpoint failed. Editing the application's client in Keycloak does not fix the client configuration Keycloak uses at the external provider.

MFA and brokering can expose pre-existing timeout or cookie problems because the user traverses more steps. However, that does not mean the fix is dropping nonce or dropping transaction binding.

## 9. Timeline-based diagnostic workflow

### Step 1: Identify where the error is detected

| Location | Priority branch |
| --- | --- |
| Authorization endpoint rejects request | Parameters, client policy, PKCE challenge, and method |
| App callback rejects before calling token endpoint | State, cookies, transaction store, response mode, or issuer |
| Token endpoint rejects | Client authentication, code, redirect, verifier, and code lifecycle |
| Token endpoint succeeds, login still fails | ID token verification, nonce, issuer, audience, and app session |

Read the error from the right component. An "invalid nonce" message thrown by an OIDC library does not mean Keycloak returned an OAuth error of the same name.

### Step 2: Trace a fresh transaction

Record an internal correlation ID that is not state, nonce, verifier, or code. Build milestones:

```text
T0: transaction created
T1: transaction persisted successfully
T2: redirected to authorization request
T3: callback arrived at application
T4: transaction and state validated
T5: token request started
T6: token request response received
T7: ID token and nonce validated
T8: transaction finalized, application session created
```

Missing milestones isolate the failure. Absence of T5 means the failure likely occurred before token exchange. Seeing T6 succeed followed by T7 failing means you should not keep rotating secrets to fix a nonce issue.

### Step 3: Check relationships, not just isolated values

```text
callback state <-> transaction <-> browser context
token request verifier <-> authorization request challenge
token request code <-> transaction client + issuer + redirect
nonce in ID token <-> sent nonce of exact transaction
```

When values must be inspected, do so in a controlled test environment keeping minimal data. Never put real verifiers, codes, or tokens into production logs, online JWT decoders, or support tickets.

### Step 4: Verify effective configuration

Confirm the actually running issuer, Client ID, redirect URI, response mode, PKCE policy, and library version. Keycloak's per-realm metadata publishes endpoints and OIDC capabilities; use it for verification rather than constructing URLs from memory. [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

With multiple replicas, log instance ID and deployment version in internal events. Observe transaction stores, cookie keys, and issuer settings per replica without exposing transaction secrets.

### Step 5: Gather Keycloak and application evidence

Keycloak helps observe authorization/token errors and corresponding events; the application helps observe saving, reading, and consuming transactions. Logging can be configured by level and category; widen scope only briefly as needed. [Keycloak logging configuration](https://www.keycloak.org/server/logging)

A useful log:

```json
{
  "event": "oidc_callback_rejected",
  "transaction_ref": "login-debug-7f2",
  "stage": "transaction_lookup",
  "reason": "transaction_not_found",
  "instance": "portal-b",
  "issuer_alias": "workforce"
}
```

This is a log schema designed by the sample application, not Keycloak's default log format. It indicates the failing stage without containing code, state, nonce, verifier, or tokens.

## 10. Safe callback structure for reference

Use a maintained OAuth/OIDC library to execute the protocol. The following pseudocode helps evaluate handler structure, not as instructions to hand-roll token verification:

```text
handle_callback(request):
    parse response per chosen response_mode
    reject conflicting parameters or malformed response
    lookup valid transaction from protected binding data
    verify state and binding to initiating browser
    validate issuer per protocol/library mechanism

    if response is a valid OAuth error:
        finalize transaction per policy
        return sanitized application error

    claim exclusive processing of transaction to prevent concurrent code exchange
    retrieve client, redirect_uri, and verifier from stored transaction
    send code to trusted issuer's token endpoint
    authenticate client if required by confidential model

    if token exchange succeeds:
        verify ID token using OIDC library
        check nonce against value sent for the transaction
        establish application session only after all checks pass

    finalize or invalidate transaction based on outcome
    clean temporary data and redirect user to a clean URL
```

Do not take an arbitrary token endpoint from the callback; do not trust a `redirect_uri` supplied by the callback; do not let the callback alter the expected verifier. Those values were established when the transaction began.

Concurrency coordination must fit the transaction store and library. An in-memory flag on one replica will not stop two replicas from exchanging the same code. For network errors with unknown outcome, recovery UX may need to start a fresh login rather than replaying an old code.

## 11. Required test matrix

Execute against test clients and test accounts. Tests intentionally tampering with parameters must not use production credentials or data.

| Test | Expected result |
| --- | --- |
| Valid state, nonce, and PKCE | Flow completes and creates application session |
| Callback missing or wrong state when design requires state | Application rejects before creating session |
| Valid state but not bound to browser context | Not accepted as a valid transaction |
| Wrong verifier with valid format | Cannot exchange code for tokens |
| Missing challenge on client enforcing PKCE | Authorization request rejected per policy |
| Missing verifier when code is bound to PKCE | Token request fails |
| Replacing `S256` with unaccepted method | Fails client policy |
| ID token with wrong transaction nonce | Application does not create session |
| Resubmitting already used code | Does not issue tokens as a fresh grant |
| Redirect in token request differs from initial transaction | Does not complete token exchange |
| Two tabs signing in concurrently | No cross-reading of state, nonce, or verifier |
| Callback hitting a different replica | Reads transaction properly or rejects gracefully per design |
| Node restart during login | Behavior matches storage model, never accepts unbound callbacks |
| GET and form_post callbacks as configured | Parsers and cookies work properly in each mode |
| Reload after login completed | Does not inadvertently re-exchange code or cause login loop |

Successful testing is not merely the user seeing the home page. You must prove invalid cases are blocked at the right layer and sensitive data is not logged during error handling.

## 12. Real-world scenarios

### Scenario A: Two tabs cause alternating state and PKCE errors

The application stores one set of `state`, `nonce`, `verifier` under key `current_login`. Tab B overwrites Tab A's data. Depending on callback order, the application reports state mismatch or retrieves the state in a flawed way and gets rejected by PKCE.

Evidence: timeline shows two initiations before callbacks, yet storage holds only one transaction. Fix: manage separate transactions per library mechanism, verify browser binding and lifecycle; do not skip state validation to proceed.

### Scenario B: Keycloak returns tokens, application reports nonce mismatch

Token exchange succeeded. The application reads the nonce from a cookie recently updated by another login attempt instead of the corresponding transaction's nonce.

Evidence: successful token receipt timestamp precedes ID token validation error; transaction data was shared. Fix: bind nonce to the exact transaction and clean up data on completion; do not adjust authorization code lifespan because the error happens after code exchange.

### Scenario C: Error only appears when load balancing is enabled

Login starts on A, callback arrives at B. Transaction data is stored only in A's memory. Keycloak cannot recover a state or verifier that the application failed to store in a shared location.

Evidence: initiation and callback requests hit two different replicas; record lookup fails at B. Fix: choose a transaction storage mechanism and cookie keys suited for multi-node environments, then test failover. Do not assume this is a Keycloak cluster bug.

### Scenario D: Refreshing callback page triggers `invalid_grant`

The first code exchange succeeded, yet the callback URL remains in history and the handler can execute again. The second request using the old code is rejected.

Evidence: two token requests belong to the same transaction, the first succeeded. Fix: ensure single ownership of code exchange, consume transactions properly, and redirect users to a clean URL. Do not raise code TTL because the failure is reuse.

## 13. Practice exercise and completion criteria

Design a test setup with one realm, one client, two tabs, and two application replicas. Document the transaction storage model before running, including cookies/binding, expiration, store, and concurrency prevention.

Execute sequentially:

1. Successful Code + PKCE flow with library-managed state and nonce.
2. A code exchange request using a different verifier.
3. Two login initiations before the first callback returns.
4. Callback landing on a different replica than the one that initiated it.
5. Re-processing the callback after the transaction has completed.

For each test, record the blocked stage, detecting component, error type, and internal correlation ID. Use only synthetic or credential-redacted data.

The exercise passes when the learner can explain the difference between "transaction not found," "verifier cannot prove challenge," "code is no longer usable," and "ID token does not match nonce." From there, they can fix the right storage or transaction handling spot instead of disabling the checks protecting the login flow.
