# Scope and state

A web application wants users to sign in and allow viewing orders. It redirects the browser to the authorization server using an **Authorization Code request** with two critical parameters:

```http
GET /authorize?response_type=code
    &client_id=orders-web
    &redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback
    &scope=openid%20orders.read
    &state=sTg7Yq...random-correlation-value
    &code_challenge=base64url-sha256-of-verifier
    &code_challenge_method=S256 HTTP/1.1
Host: login.example.com
```

The request above is wrapped across lines for readability; in actual HTTP, query parameters must be on **a single properly URL-encoded request-target/URL**, not sent as `&...` lines as independent headers.

**`scope`** describes **the permissions the client requests**. **`state`** is a value created by the client to **bind the authorization response to the exact transaction started in the user's browser/session** and help defend against CSRF, login CSRF, or cross-request confusion. Both parameters appear in the same authorization request, yet **must never be used interchangeably**.

This lesson belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The goal is to understand trust boundaries and secure token lifecycles in OAuth 2.0/OIDC: how access tokens and refresh tokens are issued; how to interpret scope, audience, and JWT/opaque tokens; claim verification; storage, revocation, and mitigating token theft or replay. **The focus of this lesson is strictly Scope and state in the Authorization Code flow**, situated alongside related defenses such as PKCE, redirect URI validation, and OIDC nonce.

**Learning outcomes:**

- Distinguish **requested scope**, **granted scope**, and **effective scope accepted by the API**, avoiding treating a request as granted permission.
- Generate and handle a high-entropy **`state`** parameter bound to the **browser session and a single authorization transaction**.
- Trace the authorization request, callback, `state` verification, **PKCE** code exchange, token response handling, and resource server calls.
- Understand the boundaries between **`state`, `code_verifier`/`code_challenge`, `nonce`, `iss`, and `aud`**.
- Handle multiple tabs, error callbacks, duplicate callbacks, scope changes, re-consent, incremental authorization, and multiple authorization servers.
- Design tests for CSRF protection, authorization response injection, mix-up, state replay, wrong scope, and object-level authorization.

## 1. Reviewing the four roles in the Authorization Code flow

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity capable of granting access to resources, typically the end user | Sales account owner |
| **OAuth client** | Initiates authorization request, manages `state`/PKCE, exchanges code for tokens | Web backend/BFF `orders-web` |
| **Authorization server (AS)** | Authenticates/evaluates consent and policy, issues authorization codes then tokens | `https://login.example.com` |
| **Resource server (RS)** | Receives access tokens, verifies audience/scope and data permissions | `https://api.example.com/orders` |

In OIDC, an **OpenID Provider (OP)** adds identity authentication and issues an **ID token** to the OIDC client/Relying Party. **Core OAuth 2.0 is authorization**, not an automatic substitute for OIDC identity authentication. When a request includes `scope=openid` and the OP supports OIDC, the client must process the login result per the corresponding OIDC rules.

**An Authorization Code is not an access token.** A code is a short-lived, single-use credential used at the token endpoint with protective bindings; APIs do not accept codes to return data.

## 2. Authorization request and callback lifecycle

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as OIDC/OAuth Client - BFF
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Choose sign in / grant view-orders permission
    C->>C: Generate state + PKCE verifier/challenge
    C->>C: Save transaction bound to browser session
    C-->>U: Redirect authorization request (scope, state, PKCE)
    U->>AS: GET /authorize
    AS->>U: Authenticate and evaluate consent/policy
    U->>AS: Approve or deny
    AS-->>U: Redirect code + state or error + state
    U->>C: Callback from browser
    C->>C: Verify state matches transaction + issuer/redirect context
    C->>AS: POST /token: code + code_verifier + client authentication if needed
    AS-->>C: Access token (+ ID/refresh token if issued)
    C->>C: Verify token response, OIDC ID token if present, granted scope
    C-->>U: Application session cookie per policy
    U->>C: Request to view orders under session
    C->>RS: Bearer access token with matching audience
    RS->>RS: Verify token, scope, owner/tenant policy
    RS-->>C: Permitted data
```

**`scope` is interpreted by the AS during the permission request step; `state` is verified by the client when receiving the callback.** `state` verification must happen **before** the client trusts or exchanges the authorization code. Once an access token is obtained, the **resource server** enforces operation and data permissions—this step cannot be skipped just because login completed.

## 3. What is `scope`?

In OAuth 2.0, **scope** is how a client expresses the **extent of access permissions it is requesting**. Per RFC 6749 Section 3.3, a scope value is typically a **space-delimited list of scope tokens**; each scope name's semantics are agreed upon by the AS and resource servers.

Example:

```text
scope=orders.read orders.create
```

When converted into a URL-encoded query:

```text
scope=orders.read%20orders.create
```

The AS may prompt the user to approve these permissions, but **the client requesting `orders.create` does not automatically grant it permission to create orders**. The AS may grant, narrow, or deny scopes based on policy, consent, client registration, and user status.

### 3.1. Scope is not a role, audience, or subject

| Attribute | Question answered | Example |
| --- | --- | --- |
| `scope` | What **operation scope** was the token granted? | `orders.read` |
| `aud` | Which **resource server/API** is the access token intended for? | `https://api.example.com/orders` |
| `sub` | Which **subject** is the token about? | `user-42` |
| `client_id` | Which OAuth client requested/received the grant? | `orders-web` |
| `roles` or custom permissions | Business role/permissions per profile/policy | `sales_viewer` |
| `state` in request/response | Which **client transaction** does this callback belong to? | One-time random value |

A token with `scope=orders.read` but `aud=billing-api` **is not intended for the Orders API**. A token with matching audience/scope still **cannot** read another tenant's orders if object policy forbids it.

### 3.2. Scope names are system-defined

Examples like `orders.read`, `orders.update`, and `payments.refund` are custom-defined names. OAuth 2.0 **does not standardize** these business scopes. The client, AS, and RS need a shared contract:

- Which scope is valid at which API?
- What operations does a scope permit, and what role/owner/tenant policies still apply?
- Are scopes case-sensitive? **Scope tokens are case-sensitive.**
- When a scope is revoked or its semantics change, how are existing tokens handled?
- Which endpoints require multiple scopes; do they require **all** or **any one** of the scopes?

The RS should parse scope into **individual tokens** and perform exact matching per contract; never use substring checks like `scope.contains("read")` to infer permissions.

## 4. Requested, granted, and effective scopes

Three sets must be distinguished:

1. **Requested scopes**: the scopes sent by the client in the authorization request. These are a proposal, **not granted rights**.
2. **Granted scopes**: the scopes actually issued by the AS for the token after evaluating client, grant, consent, and policy. May be **fewer** than requested.
3. **Effective permissions**: whether the RS allows executing an operation on specific data, combining granted scopes, audience, user/workload identity, and current policy.

Example:

| Stage | Value | Interpretation |
| --- | --- | --- |
| Client requests | `orders.read orders.create orders.cancel` | Wants to read, create, and cancel orders |
| AS approves | `orders.read orders.create` | Does not grant cancel permission |
| Access token | `scope=orders.read orders.create` per profile | Holds only the two granted scopes |
| Client calls `GET /orders/42` | Has `orders.read` | RS still checks owner/tenant |
| Client calls `POST /orders/42/cancel` | Missing `orders.cancel` | RS rejects |
| Client calls `GET /orders/9001` of another tenant | Has `orders.read` | RS still rejects due to object policy |

**Never read requested scopes from the browser session and treat them as granted scopes.** Permissions must rely on the token/metadata issued by the AS or trusted grant state, and always combine with resource server policies.

### 4.1. Does the token response contain a `scope` field?

Per RFC 6749 Section 5.1, the `scope` field in the **token response** is:

- **Optional** if the granted scope is **identical to the requested scope**.
- **Required** if the granted scope **differs from the requested scope**.

Example when the AS grants only read permission:

```json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

The client must reflect **granted** scopes and stop displaying `orders.cancel` as an available capability. If the AS does not provide `scope` in a manner aligned with the profile/contract, the client should handle it **explicitly**, never using missing information as a reason to escalate permissions. Ultimately, the RS enforces permissions.

### 4.2. A response without `scope` is not automatically an error

On an RFC 6749-compliant server, if granted scopes equal requested scopes, the token response may omit the `scope` field. Applications must understand this rule **in the context of the token response** rather than applying rules like "missing scope => admin" or "missing scope => all permissions."

If you use a custom SDK/AS with non-standard metadata, follow the **verified contract** rather than guessing from UI scope names. The resource server should not rely on an unverified copy of scopes sent by the client.

## 5. Omitted scope or AS-applied default scopes

`scope` is an **optional** parameter in an OAuth 2.0 authorization request. Per RFC 6749 Section 3.3, if the client **omits `scope`**, the authorization server must either **process the request using pre-defined default scopes** or **reject the request**.

A missing `scope` cannot be assumed to mean:

- Zero permissions on every AS.
- All user permissions or all client scopes.
- Read-only permissions.
- Whatever permissions the application currently displays.

**Default scopes are an AS policy** and must be audited, especially when an application registration includes sensitive scopes.

Example of a good policy:

```text
client=orders-web
default_scopes=orders.read
allowed_scopes=orders.read orders.create
forbidden_scopes=payments.refund
```

This is only illustrative configuration, not standard syntax for any AS. If the client requests `payments.refund`, the AS must not grant it merely because the user has a logged-in account; registration, grant, and consent policies must be enforced.

### 5.1. OIDC `openid` scope

In an **OpenID Connect authentication request**, `openid` is the special scope requesting OIDC. A request without `openid` should not be **assumed by the client to be an OIDC login** with an ID token, even if the OAuth Authorization Code is accepted.

Scopes like `profile` and `email` allow requesting identity claims under OIDC. They **do not turn an ID token into an access token authorized to call the Orders API**. Never assume `email` is verified; when needed, verify `email_verified` per OP semantics and account-linking policy.

## 6. Scope, consent, and least privilege

**Least privilege** means requesting/receiving **only the permissions needed for the current task**, for an appropriate duration and resource.

Comparison of two designs:

| Design | Initial request | Risks/advantages |
| --- | --- | --- |
| Request every permission upfront | `openid orders.read orders.create orders.cancel payments.refund` | Confusing consent screen, large blast radius if token leaks |
| Request minimal permissions | `openid orders.read` | Minimizes initial privileges; requests additional scopes only when actually needed |

The AS may display a consent screen, skip consent due to a prior grant or organizational policy, or deny scopes. The client **must not assume the user consented** merely because an authorization code exists. Rights are represented by a valid grant/token after the AS finishes evaluation.

### 6.1. Incremental authorization

If the user later selects "Cancel order":

1. The client detects that `orders.cancel` is missing.
2. The client initiates a **new authorization request** with the additional scope per AS policy.
3. The AS decides whether consent/step-up is required.
4. The client receives a new token/metadata reflecting granted scopes.
5. The Orders API still checks `orders.cancel` **and** cancellation permission on that specific order.

Do not modify an old JWT payload yourself or append scope strings to the session and call the API. Each new authorization request requires a **new `state`** and a new PKCE verifier/challenge.

### 6.2. Scope is not equivalent to a strong authentication event

If a refund workflow requires recently completed MFA, `scope=payments.refund` **is not sufficient** to prove fresh MFA. OIDC `auth_time`, `acr`, and reauthentication/step-up policies must be handled per contract. A fresh `iat` on an access token does not mean the user just completed MFA.

## 7. What is `state`?

In the OAuth 2.0 Authorization Code flow, `state` is an **opaque value generated by the client**, sent in the authorization request, and **returned verbatim by the authorization server** in the authorization response if the initial request included that value.

The client uses `state` to:

- **Bind the callback to the initiated authorization request**.
- Defend against **cross-site request forgery (CSRF)** and certain forms of **login CSRF/authorization response injection**.
- Distinguish **multiple pending transactions** across tabs or actions.
- Restore the **intended UI destination** after login/consent, though the destination should be stored client/server-side—**never trust an arbitrary redirect URL inside `state`**.

`state` **is not**:

- A token scope or permission.
- An authorization code, access token, refresh token, or ID token.
- A PKCE `code_verifier` or `code_challenge`.
- An OIDC `nonce` used to bind an ID token.
- Proof that the user authenticated or the AS approved scopes.

### 7.1. Who creates and who checks `state`?

**The client creates** `state`, saves the corresponding record before redirecting, and **the client itself checks** the callback value. The AS typically only needs to **echo the exact value** in the authorization response. Never rely on the AS to "verify CSRF" on the client's behalf.

`state` can be a random string; if it carries application data, that data must have **integrity** protection, **session binding**, expiration, and anti-replay checks. The easiest approach to audit is using a **random opaque identifier** looked up in a server-side transaction store.

## 8. Why does the client need `state`? A login CSRF example

Suppose a client exposes `/oauth/callback` to accept `code`. If the endpoint does not verify that the callback belongs to a browser-initiated transaction, an attacker can obtain an authorization code for the **attacker's account** and trick the victim into opening a callback URL containing that code. Depending on the flow and PKCE/client conditions, the victim's session could be bound to the attacker's account (**login CSRF/account confusion**).

```mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim browser
    participant C as OAuth client
    participant AS as Authorization server
    A->>AS: Initiate flow using attacker's account
    AS-->>A: Code/response for attacker's transaction
    A->>V: Trick victim into opening attacker-crafted callback URL
    V->>C: Callback not belonging to any transaction initiated by V
    C->>C: Check state against browser-bound pending transaction
    C-->>V: Reject if state is missing/wrong/used/expired
```

**Key defense:** the client only accepts callbacks whose **`state` matches an exact pending transaction of that same browser/session**, not just any value found in the URL.

PKCE also helps prevent authorization code injection in the flow: the code must match the right `code_verifier`. However, **`state` and PKCE address different security goals**, and implementation must follow the security BCP/profile in use. Never drop `state` just because "PKCE is already there" without thoroughly evaluating CSRF, login context, multi-provider setups, nonce, and SDK/AS guidance.

## 9. Generating `state` securely and binding it to a session

A common approach is generating a **cryptographically secure random (CSPRNG)** string with high entropy, such as **32 random bytes** encoded as Base64URL without padding. This is a good illustrative implementation choice, **not the sole mandatory length in RFC 6749**.

```text
randomBytes = CSPRNG(32 bytes)
state = base64urlWithoutPadding(randomBytes)

serverSidePendingTransactions[state] = {
    browserSessionBinding,
    expectedIssuer,
    redirectUri,
    requestedScopes,
    codeVerifier,
    nonceIfOidcUsed,
    safeReturnPath,
    createdAt,
    expiresAt,
    consumed: false
}
```

Never use:

- A plain timestamp, `userId`, email, or predictable session ID as `state`.
- `Math.random()` or a sequential counter to generate security tokens.
- A single fixed `state` across the entire login/logout lifecycle or across all tabs.
- A `state` string sent by the client without **binding to a browser transaction**.
- Sensitive data, user PII, access tokens, or refresh tokens stuffed into `state`.

### 9.1. Server-side state for BFF/confidential clients

The backend can store pending transaction records in a session store, protected Redis/DB, or equivalent short-lived transaction store. The browser only holds a protected **session cookie**, and `state` appears in the authorization/callback URLs. Keep in mind:

1. The transaction must be bound to the **browser session before redirecting**, not merely to a user ID.
2. When the callback arrives, safely identify the session/browser-bound context.
3. Look up the transaction by `state`, perform an **exact match**, and verify the session binding.
4. Check that the transaction is unexpired and unconsumed, and that issuer/redirect context match.
5. Mark it consumed **atomically** or enforce single-use handling, even across duplicate callbacks.
6. After successful login, consider **rotating the session ID** to prevent session fixation.

Never let an attacker submit an arbitrary `state` that causes the client to create a session "simply because that state existed in a global cache." **Binding to the specific browser transaction is the most crucial part.**

### 9.2. SPA or native clients

For an SPA, redirecting away from the page clears JS memory; the SDK may keep transient transaction metadata in `sessionStorage` or another designed mechanism. That **does not make Web Storage safe against XSS**, so you must protect scripts, callback UI, scopes, PKCE verifiers, and lifetimes.

For native clients, use an OAuth SDK and the system browser + Authorization Code with PKCE; transient `state`/`code_verifier` should reside in app-managed storage for a single transaction, bound to the redirect URI/app instance, with safe handling of deep links/claimed HTTPS redirects. Do not trust every OS-opened callback URL simply because it contains `code`.

## 10. Callback must check `state` before trusting the authorization code

A successful authorization response typically looks like:

```http
HTTP/1.1 302 Found
Location: https://shop.example.com/oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=sTg7Yq...random-correlation-value
```

When the browser follows the redirect, the client receives `code` and `state` at the callback. A secure pipeline:

1. Verify the callback arrived at the client's **valid redirect URI** and expected endpoint.
2. Parse parameters via the HTTP/OAuth framework; reject **duplicate/ambiguous `state`** or malformed callbacks per policy.
3. Verify `state` exists, belongs to a **pending transaction**, is **unexpired**, **unused**, and **matches the browser session**.
4. Bind to the right **authorization server/issuer** for the transaction, especially if the client supports multiple ASs.
5. On error callbacks, handle `error` **only after checking `state`**, so an unrelated request cannot fake a session error or disrupt another transaction.
6. On success callbacks, use the **authorization code belonging to that transaction** and its corresponding `code_verifier` to exchange for tokens.
7. Verify the token response, ID token if using OIDC, and granted scopes; establish the session/navigate to an allowlisted path.
8. Consume the state/transaction and delete transient secrets.

**If `state` does not match, reject immediately**; never "try the nearest transaction," exchange the code first and check `state` later, or synthesize a new transaction from callback parameters.

### 10.1. Check `state` on error callbacks too

The AS may redirect:

```http
HTTP/1.1 302 Found
Location: https://shop.example.com/oauth/callback?error=access_denied&state=sTg7Yq...random-correlation-value
```

RFC 6749 requires the AS to **include `state` in the authorization response if the client sent `state`** (for responses delivered via redirect URI per protocol conditions). The client should verify `state` on **both success and error responses** so spoofed requests cannot inject errors into the session or break another transaction.

If `state` is missing in a response for a request that included `state`, the client should not accept the callback as valid. If the AS cannot determine a valid redirect URI, it **must not redirect with codes/errors to an arbitrary URI**; the flow must follow redirect validation rules.

### 10.2. Callback submitted twice

The authorization code and state are for **one transaction**. A browser refreshing the callback page or an attacker replaying an old URL must not create two sessions or duplicate access:

- The state transaction is **consumed once**, with atomicity if the backend has multiple instances.
- Reused authorization codes are rejected by the AS per OAuth.
- The client does not retry token exchange indefinitely when it is uncertain whether the code was consumed.
- Logs/audits record only safe correlation IDs, never raw codes/states/tokens in exposed places.

## 11. Distinguishing `state` from PKCE

PKCE (*Proof Key for Code Exchange*, RFC 7636) lets the client **bind an authorization code to the party that initiated the authorization request**, reducing the risk of an intercepted/stolen code being exchanged for tokens by someone lacking `code_verifier`.

| Element | Created by? | Sent where? | Purpose |
| --- | --- | --- | --- |
| `state` | Client | Authorization request and callback response | Binds browser/transaction, prevents CSRF/callback injection, and supports app state |
| `code_verifier` | Client | **Token request**, never exposed in authorization URL | Proves client possesses the original flow verifier |
| `code_challenge` | Client, derived from verifier | Authorization request | AS stores binding with the authorization code |
| `code_challenge_method=S256` | Client | Authorization request | Declares SHA-256 hash for the challenge |
| Authorization `code` | AS | Redirect back to client | Short-lived single-use credential exchanged at token endpoint |

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Browser
    participant AS as Authorization server
    C->>C: Generate separate state and code_verifier
    C->>C: code_challenge = BASE64URL(SHA256(code_verifier))
    C-->>B: Redirect with state + code_challenge
    B->>AS: Authorization request
    AS-->>B: Redirect code + state
    B->>C: Callback
    C->>C: Verify state belongs to browser transaction
    C->>AS: POST /token: code + code_verifier
    AS->>AS: Verify code binding, verifier/challenge, client, redirect URI
    AS-->>C: Access token if all valid
```

**Never use `state` as `code_verifier`**, never reuse verifiers across flows, and never place `code_verifier` in the authorization URL. Both values are usually generated with a CSPRNG, yet they have different purposes and lifecycles.

### 11.1. PKCE can mitigate CSRF, so is `state` still needed?

The Security BCP (RFC 9700) analyzes CSRF countermeasures and notes that **PKCE can provide CSRF protection under appropriate conditions**, particularly when the AS properly supports and enforces PKCE. However:

- Systems with **multiple ASs**, multiple tabs, consent actions, and UI workflows still need a mechanism to correlate callbacks to a **specific browser transaction**.
- Frameworks/SDKs may rely on `state`, OIDC `nonce`, or another transaction-binding mechanism per profile. Never arbitrarily strip values expected by your framework.
- **PKCE is not an automatic replacement for checking issuer, audience, redirect URI, OIDC ID token nonce, or business permissions.**

For the pattern in this lesson, **using both transactional `state` and PKCE S256** is an easily testable, explainable practice that prevents many implementation bugs.

## 12. Distinguishing `state` from OIDC `nonce`

**OIDC nonce** is a string sent by the client to the OP to bind the **ID token** to the authentication request and mitigate replay/token injection. Per OIDC flow/profile, when a client sends `nonce`, that value must be verified inside the **validated ID token**.

| Field | Appears where? | What does the client check? |
| --- | --- | --- |
| OAuth `state` | Authorization request; authorization success/error response | Does the callback belong to the right **pending transaction/browser session**? |
| OIDC `nonce` | Authentication request; **ID token claim** | Is the ID token bound to the right **authentication request**? |
| `aud` in ID token | ID token | Is the token intended for this **OIDC `client_id`**? |
| `aud` in access token | JWT access token or trusted metadata per profile | Is the token intended for the target **resource server**? |
| `iss` | ID/access token, sometimes authorization response per RFC 9207 | Is it the exact **issuer** trusted by the client/RS? |

An example OIDC code-flow request includes:

```text
scope=openid orders.read
state=<random-browser-transaction>
nonce=<random-oidc-request-nonce>
```

In the **OIDC Authorization Code Flow**, `nonce` is not always mandatory in the same way as in other OIDC flows, but **if `nonce` was sent, the corresponding ID token claim must be verified** per OIDC. Never replace `state` checks arbitrarily with `nonce`, and never check `nonce` in an access token as if it were a generic OAuth requirement.

An ID token with a valid `nonce` but another client's `aud` **must still be rejected**. A callback with a valid `state` does not allow the client to skip ID token verification.

## 13. Should `state` contain a return URL, tenant, or user ID?

Suppose the app wants to return the user to `/orders/42` after login. A safe, easily auditable pattern:

1. The client accepts only internal destinations matching an **allowlist/path policy**.
2. Store `safeReturnPath="/orders/42"` in the client/server transaction store.
3. Send a random `state` carrying no sensitive information.
4. After callback, verify `state` and consume the transaction.
5. Navigate to the **stored path** once session and application permissions are checked.

Do not take a query parameter like:

```text
?return_to=https://attacker.example/collect
```

and copy it straight into `state`/post-login redirect. If `state` or a target URL dictates where the client redirects after code exchange, **open redirect**, leakage, or login flow abuse can occur.

### 13.1. If self-contained `state` must be used

Some systems use signed (e.g., HMAC) or encrypted `state` to store metadata without a lookup. Even then, you must still guarantee:

- **Unpredictability/unforgeability** and **integrity** of the data.
- **Browser session and transaction binding**, not just "valid signature."
- **Short expiry** and single-use replay control; a signature alone does not make `state` single-use.
- No access tokens, refresh tokens, `code_verifier`, or sensitive data prone to URL leakage.
- Redirect destinations must be **allowlisted** and validated before use.

**Signed `state` does not prevent CSRF if it is not bound to the browser that started the flow.** A validly signed `state` obtained by an attacker can still be injected into a victim's browser if the client does not verify transaction binding.

## 14. A user opens two tabs: how is `state` stored?

Suppose a user:

1. Clicks "Sign in" in Tab A.
2. Clicks "Connect more permissions" in Tab B.
3. The AS responds to Tab B before Tab A.

If the backend only stores a single variable `session.latestState`, the second request **overwrites Tab A's state**. As a result, Tab A's legitimate callback is rejected, or the client mixes up PKCE verifiers, scopes, or redirect destinations.

**Proper design:** store **multiple pending transactions**, each with its own state:

| Transaction | State | Requested scopes | PKCE verifier | Return path |
| --- | --- | --- | --- | --- |
| A | `state-A-random` | `openid orders.read` | `verifier-A` | `/orders` |
| B | `state-B-random` | `openid orders.cancel` | `verifier-B` | `/orders/42` |

At callback:

- Use `state` to select the **exact transaction** of the browser/session.
- Use only the **PKCE verifier/nonce/issuer/scopes of that exact transaction**.
- Consume the transaction upon completion without **accidentally deleting** other transactions.
- Limit pending flow count, TTL, and rate; prevent attackers from initiating thousands of transactions to cause DoS.

**Do not rely on callback ordering.** Network timing and user behavior do not guarantee requests finish in the order they were created.

## 15. Multi-issuer, OAuth mix-up, and callback context

A client supporting sign-in across **AS A** and **AS B** can confuse the two issuers if it does not bind requests and callbacks to the right AS (authorization server mix-up). Random `state` alone **is not enough** if the client stores faulty mappings or picks a token endpoint from untrusted input.

Each pending transaction must attach:

- **Expected issuer / authorization server identifier**.
- Trusted authorization/token endpoints and valid redirect URI.
- Client ID/registration corresponding to that issuer.
- Requested scope/resource and the transaction's PKCE verifier.

### 15.1. RFC 9207 `iss` in the authorization response

RFC 9207 defines **authorization server issuer identification** in authorization responses. When supported by the AS/client, the AS returns the `iss` parameter; the client verifies that it **matches the expected issuer** of the transaction.

Example:

```http
HTTP/1.1 302 Found
Location: https://shop.example.com/oauth/callback?code=code-value&state=state-value&iss=https%3A%2F%2Flogin.example.com
```

Verify **issuer before exchanging the code**, per profile. Never use an unverified `iss` from the request to dynamically select an arbitrary **token endpoint**, especially when controlled by an attacker. If the system does not use RFC 9207, use equivalent standard/profile-accepted mix-up defenses, such as distinct redirect URIs per issuer when appropriate.

After token exchange, the client must also check the ID token issuer (OIDC) and relevant token profile. **`state` identifies the transaction; `issuer` identifies the AS**—both are needed when the trust model spans multiple ASs.

## 16. Redirect URI, authorization code, and token exchange

`state` and PKCE are effective only when the **redirect URI and token endpoint** are also protected:

1. **Redirect URI** is pre-registered and matched by the AS per rules/profile, preventing open redirects.
2. The authorization code is bound by the AS to the **client**, redirect URI (when applicable), and **PKCE challenge**.
3. Confidential clients must authenticate at the token endpoint using their registered mechanism; public clients use PKCE and do not pretend to protect a shared secret inside an SPA/mobile app.
4. The token request sends `code`, `redirect_uri` when required by the flow/contract, and `code_verifier`.
5. The AS verifies the code is valid, unused, belongs to the right client/redirect context, and matches PKCE; upon success, it **consumes the code**.

Illustrative public client token request:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-authorization-code>&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&client_id=orders-web&code_verifier=<original-high-entropy-code-verifier>
```

For a **confidential backend client**, the token endpoint must also authenticate the client, e.g., private-key JWT, mTLS, or client secret via the registered method. **Never send `state` in place of client authentication or PKCE proof**; `state` is verified by the client at callback.

### 16.1. Authorization code leaked via URL

Codes travel through browser redirects and may appear in URL history, proxy logs, analytics, referrers, or compromised scripts. PKCE, redirect URI binding, and one-time/short-lived codes reduce the risk of unauthorized exchange. The client should:

- Never log raw `code`, `state`, `nonce`, tokens, or `code_verifier`.
- Configure `Referrer-Policy`, caching policies, and avoid third-party resources/JS on the callback page before processing completes.
- Strip the query string from the URL after processing via a clean redirect or equivalent mechanism.
- Never reuse old codes and never send codes to resource APIs.

## 17. Resource indicators and audience do not replace `scope`

When a system has multiple APIs, **scope** describes operations, while **resource/audience** identifies the target API. RFC 8707 lets clients use the `resource` parameter in suitable OAuth requests if supported by the AS.

Example:

```http
GET /authorize?response_type=code
  &client_id=orders-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback
  &scope=orders.read
  &resource=https%3A%2F%2Fapi.example.com%2Forders
  &state=<new-random-state>
  &code_challenge=<pkce-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: login.example.com
```

`resource` here is **not mandatory** on every AS. The AS decides which resource is granted. If a JWT access token is issued per RFC 9068, `aud` must represent the intended resource server per profile; for opaque tokens, the RS needs trusted introspection/resource binding.

| Case | Scope | Actual Audience | RS handling |
| --- | --- | --- | --- |
| Read Orders | `orders.read` | Orders API | Evaluate owner/tenant policy next |
| Read Orders using Billing token | `orders.read` | Billing API | Orders API **rejects** |
| Cancel Orders with read-only token | `orders.read` | Orders API | **403** because `orders.cancel` is missing |
| Read Tenant B's order with Tenant A token | `orders.read` | Orders API | **403/404** per object policy |

**The right scope cannot cure the wrong audience**, and matching audience/scope does not replace owner/tenant validation.

## 18. How do JWT and opaque access tokens carry granted scopes?

After the Authorization Code exchange, the access token may be a **JWT** or **opaque**; the client should not guess permissions by base64-decoding arbitrary strings.

### 18.1. Profile-compliant JWT access token

Illustrative payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600,
  "jti": "example-token-001"
}
```

This is an **illustrative payload**, not a valid JWT until signature and claims are verified. The resource server verifies issuer, signature/algorithm/JWKS, audience, expiry, token profile, scopes, and data permissions. `jti` does not by itself prevent bearer token replay.

### 18.2. Opaque access token and introspection

Illustrative introspection response from an authoritative AS:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1795000600
}
```

This response is an **illustrative contract**: RFC 7662 does not require every AS to return `aud` in every case. If `aud` is absent, the RS must have **trusted resource binding** via AS/introspection policy; `active=true` alone is insufficient.

In both models, **actually granted scopes** must come from the AS/trusted source. Never take requested scopes stored on the client and send them in an `X-Scopes` header for the API to trust blindly.

## 19. State and token storage: where to keep which secrets?

Different credentials and transient values have different storage locations:

| Value | Primary holder | Lifetime / role | Risk if exposed |
| --- | --- | --- | --- |
| `state` | Client/browser transaction + callback URL | Ephemeral, single authorization request | CSRF/correlation leakage, callback manipulation if binding is flawed |
| `code_verifier` | Client, kept out of authorization URL | Ephemeral until token exchange | Attacker holding code + verifier can attempt token exchange |
| OIDC `nonce` | Client transaction; verified in ID token | Ephemeral for authentication request | Weakened ID-token request binding |
| Authorization `code` | Browser redirect → client | Short-lived, single-use | Code interception; PKCE/redirect binding critical |
| Access token | Client calling RS | Usually short-lived | Bearer token theft/replay at matching-audience API |
| Refresh token | Client at AS/token endpoint | Potentially longer-lived; per grant/expiry | Continued access if stolen |
| Session cookie | Browser ↔ web backend/BFF | Per application session | Session hijacking/session riding |

### 19.1. BFF to keep OAuth tokens out of the browser

With a **Backend-for-Frontend**, the backend/confidential client manages `state`, PKCE verifiers, and OAuth tokens server-side; the browser holds only a properly configured `HttpOnly`/`Secure`/`SameSite` session cookie. The backend must protect the token store, defend against CSRF/XSS, prevent session fixation, protect KMS/DB permissions, and never misuse access tokens across audiences.

An `HttpOnly` cookie prevents JavaScript from reading the session ID directly, **but does not stop an XSS script from sending requests within the active session**. If a cookie is not sent on callback due to `SameSite`/response mode, design proper callback/session correlation rather than **disabling `state` checks** as a workaround.

### 19.2. SPA/public clients

An SPA may need transient transaction metadata to survive a full-page redirect, but should avoid keeping persistent access/refresh tokens in the browser unnecessarily. `sessionStorage`, memory, Web Workers, and token storage each carry XSS trade-offs. **PKCE does not protect issued tokens from XSS**; refresh tokens for public clients require rotation or sender constraints per OAuth Security BCP when issued.

## 20. Common scope and state design mistakes

| Anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating requested scopes as granted scopes | AS may narrow or deny | Read token response/AS metadata; RS enforces actual scope |
| Treating empty `scope` as admin rights | Default policy is decided by AS | Define explicit default scopes or reject per RFC |
| Matching scopes with substring checks | Easily confuses `orders.read.all` with `orders.read` | Parse and perform exact scope-token matching |
| Using `scope` instead of `aud` | Token has right permission for wrong resource | Check audience separately |
| Treating `openid`/`email` as Orders API permissions | OIDC scopes differ from business permissions | Separate authentication scopes from API scopes |
| Omitting `state` without another evaluated CSRF defense | Callback vulnerable to injection/login CSRF | Random transaction state and PKCE per profile |
| Using `state="user-42"` or timestamp | Predictable, insufficient binding | CSPRNG state, browser-session binding |
| Reading `state` from callback and auto-creating pending transaction | Attacker can supply arbitrary callback | Look up existing pending transaction, fail closed |
| Global `latestState` across multiple tabs | Overwrites verifier/context, breaks flows | Multiple transaction IDs, atomic consume |
| Checking `state` after token exchange | Already processed untrusted code | Check `state` before exchanging code |
| Accepting used or expired `state` | Callback replay | Short TTL and one-time consume |
| Putting arbitrary redirect URL into `state` | Open redirect, token/code leakage | Server-side safe path allowlist |
| Using `state` as PKCE verifier | Mixes security responsibilities | Generate/verify state and PKCE separately |
| Skipping `nonce` check because `state` exists | ID token replay/injection per OIDC | Verify `nonce` if sent per OIDC |
| Choosing token endpoint from unverified `iss` | OAuth mix-up, exfiltration | Bind expected issuer to transaction, RFC 9207/equivalent defense |
| Obtaining a new granted scope and editing old JWT | Forged/inconsistent token | Request new tokens through AS; RS verifies properly |
| Infinitely refreshing on 403 due to missing scope | Refresh cannot escalate grant | Incremental authorization/consent when supported |
| Logging callbacks containing code/state | Leaks correlation secret/code | Redact, referrer policy, URL cleanup |

## 21. Case study 1: callback from a nonexistent transaction

The application receives:

```http
GET /oauth/callback?code=attacker-code&state=unknown-state HTTP/1.1
Host: shop.example.com
```

**Wrong:** the application immediately exchanges the code at the token endpoint and creates a session from user claims, ignoring `state` because "the AS will validate the code anyway."

**Right:** reject the callback because `unknown-state` does not match any pending browser transaction. Do not create a new transaction, do not guess a verifier, and do not use the response to establish a session. Log audit metadata without raw code/state.

### 21.1. If the code cannot be exchanged due to PKCE, does `state` still matter?

Yes. PKCE protects the code exchange step; `state` ensures the callback belongs to the right transaction and handles context, error responses, and multi-tab/multi-issuer cases. **One control does not make all remaining controls redundant.**

## 22. Case study 2: AS grants fewer scopes than requested

The client requests `openid orders.read orders.create`. The user allows only reading, so the AS issues an access token with `orders.read` scope (along with OIDC context per contract).

Correct behavior:

1. Client verifies `state`/PKCE and the token response.
2. Client records **granted scopes** per AS output; does not treat `orders.create` as granted.
3. UI does not enable "Create order" based on requested scopes.
4. If the user wants to create orders, the client starts a new authorization request asking for the corresponding scope, with a new `state` and new PKCE verifier.
5. The Orders API verifies the granted scope and owner/tenant policy even if the UI mistakenly shows the button.

**Note:** lacking create permission is not necessarily an authentication failure. Do not force the user to log in again if only an incremental grant/consent is needed per AS-supported flow.

## 23. Case study 3: two tabs and two authorization servers

Tab A starts a flow via AS A to read Orders; Tab B starts a flow via AS B for an enterprise account. If the client stores only a single `lastIssuer` and `lastVerifier`, Tab A's callback could be processed using AS B's token endpoint.

To prevent this:

- Each transaction stores its own `state`, `codeVerifier`, `expectedIssuer`, `clientId`, `redirectUri`, `requestedScopes`, and expiry.
- Callback selects the exact transaction using `state` **and session binding**.
- Verify `iss` in the authorization response per RFC 9207 when used, or apply an equivalent mix-up defense profile.
- Token exchange calls the **exact configured token endpoint** for that transaction's issuer.
- Never overwrite state/verifier globally with "the newest flow" across the whole session.

**Lesson:** `state` is useful only when it **locks onto a single transaction with full trusted context**, not merely when a random string exists in the URL.

## 24. Test matrix: Scope and state

| # | Input / condition | Expected result |
| --- | --- | --- |
| 1 | Request scope `orders.read`, AS grants as requested | Client records read permission; RS still checks data |
| 2 | Request `orders.read orders.cancel`, AS grants only `orders.read` | Client does not treat `orders.cancel` as granted |
| 3 | Authorization request omits `scope` | AS applies default policy or rejects per RFC |
| 4 | Unregistered/disallowed scope | AS rejects/narrows per policy |
| 5 | Scope string contains similar token like `orders.read.all` | RS does not substring-match as `orders.read` |
| 6 | Token has `scope=orders.read` but `aud=Billing API` | Orders API rejects |
| 7 | Valid audience/scope token, order belongs to another tenant | RS rejects |
| 8 | OIDC request omits `openid` | Client does not assume ID token/OIDC login |
| 9 | Authorization response returns exact `state` of browser transaction | Client proceeds if other checks pass |
| 10 | Callback omits `state` even though request included `state` | Client rejects |
| 11 | Callback has random `state` absent from pending store | Client rejects |
| 12 | Callback has `state` from another session/browser | Client rejects |
| 13 | Callback `state` already consumed | Client rejects replay |
| 14 | Callback `state` expired | Client rejects |
| 15 | Callback contains duplicate/ambiguous `state` fields | Client rejects per parser policy |
| 16 | AS returns `error=access_denied` with valid `state` | Client handles error for that transaction, does not exchange code |
| 17 | Attacker crafts callback with code+state from another session | Does not create session under victim |
| 18 | Wrong PKCE verifier even though `state` matches | Token exchange rejected by AS |
| 19 | Matching `state` but wrong ID token `nonce` | OIDC client rejects ID token |
| 20 | Matching `state` but ID token `aud` belongs to another client | OIDC client rejects |
| 21 | Two tabs authorize concurrently, callbacks return out of order | Each flow uses its own verifier/scopes/destination |
| 22 | Two ASs share a callback, response issuer mismatches | Client rejects before token exchange |
| 23 | `state` contains `return_to` URL outside allowlist | Does not redirect to attacker host |
| 24 | Callback URL captured in analytics/tracing | Log redaction and URL cleanup prevent code/state leaks |
| 25 | User requests extra scope after login | Client generates new `state` and PKCE; AS evaluates new grant |
| 26 | Access token expired while refresh token is valid | Client refreshes per grant, does not reuse old `state` |
| 27 | JWT access token's grant revoked before `exp` | RS behaves per revocation latency policy |
| 28 | Opaque introspection `active=true` without trusted resource binding | RS does not automatically allow |
| 29 | Authorization code used a second time | AS rejects code reuse |
| 30 | Token endpoint times out after valid callback | Client has recovery/re-auth policy, no infinite blind retries |

**Test layering:** unit tests for generator/transaction store, integration tests for AS + PKCE + scope, browser/E2E tests for multi-tab/error callbacks, security tests for CSRF/mix-up/open redirects, and resource server authorization tests. Do not check only `HTTP 200` on the callback.

## 25. Production checklist

1. **Clear scope policy?** Every endpoint/API has specific scope names/meanings, and requested vs. granted scopes are distinguished?
2. **Default scopes verified?** When a request omits `scope`, does the AS apply an explicit policy or reject rather than silently escalating privileges?
3. **Minimal scopes requested?** Have incremental authorization, sensitive scopes, consent, and token lifetimes been evaluated?
4. **Correct authorization request?** `response_type=code`, `client_id`, registered `redirect_uri`, `scope`, `state`, PKCE S256, and `resource` when supported by the AS?
5. **High-entropy single-use `state`?** Generated with CSPRNG, short TTL, never reused across flows/tabs?
6. **Browser-bound `state`?** Pending transaction created **before redirect**, bound to the right session, and never synthesized from callback?
7. **Callback checks `state` before code exchange?** Missing/wrong/expired/used/duplicate state all rejected?
8. **Multi-tab handled properly?** Each `state` maps to its own PKCE verifier, issuer, scopes, nonce, redirect URI, and safe return path?
9. **Multi-issuer protected?** Bound expected issuer, checked RFC 9207 `iss` or equivalent mix-up defense?
10. **PKCE enforced?** Client generates per-flow verifier, sends S256 challenge, and token endpoint verifies matching verifier?
11. **OIDC `nonce` handled properly?** If `nonce` was sent, verified claim in ID token; `aud`/`iss`/signature/exp still checked?
12. **Token response validated?** `token_type`, actually granted scope, expiry, and audience/resource per contract; never treat requested scope as granted?
13. **Resource server enforces policy?** JWT signature or opaque introspection, issuer, audience, scope, and owner/tenant policies enforced?
14. **No secret leakage?** Never log `code`/`state`/`code_verifier`/tokens, minimize referrer, and clean up callback URLs?
15. **Sessions and refresh protected?** BFF session cookies, CSRF/XSS defenses, rotation/revocation, and suitable access-token TTLs?
16. **Negative tests executed?** Callback CSRF, mismatched state, multi-tab, mix-up, wrong nonce, narrowed scope, open redirect, and code reuse?

**Summary:** **`scope` answers "which permissions is the client requesting and granted?"**, while **`state` answers "does this authorization response belong to the exact transaction the client initiated in the current browser/session?"**. Scope is decided/granted by the AS and enforced by the RS alongside audience/object policies; `state` is created by the client, bound to a pending transaction, and verified before code exchange. Combine **`state` + PKCE + issuer/redirect URI binding**, check OIDC `nonce` when applicable, honor granted scopes, and maintain post-login token protections so the Authorization Code flow does not become a source of CSRF, token substitution, or privilege escalation.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 3.3 Scope, Section 4.1 Authorization Code Grant, Section 5.1 Token Response, and Section 10.12 CSRF.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, and S256.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): CSRF, PKCE, OAuth mix-up, redirect URIs, token leakage, scope, and authorization security.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): `iss` in authorization responses for mix-up defense.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` and audience restriction.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending access tokens to resource servers, 401/403, and bearer token protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims `iss`, `aud`, `exp`, `iat`, and `sub`.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT issuer/audience/type validation and preventing token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access-token JWT profile and `scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token status and granted metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking refresh/access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, `nonce`, ID token, `auth_time`, and client validation.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth client/redirect/PKCE and token security practices.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defenses and transaction/session binding.
