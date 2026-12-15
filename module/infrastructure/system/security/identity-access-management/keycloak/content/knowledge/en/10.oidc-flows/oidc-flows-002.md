# Authorization Code Flow with PKCE

Authorization Code Flow allows an application to receive a short-lived authorization code through the browser and then exchange that code at the token endpoint. PKCE adds a binding: the code can only be exchanged when the caller proves knowledge of the `code_verifier` tied to the initial request.

In Keycloak, this is a core model for OIDC login across web apps, SPAs, and native apps. Public clients need a mechanism suited to not being able to hold a shared secret; confidential clients can combine client authentication with PKCE because the two mechanisms address different parts of the transaction.

This lesson belongs to the **OIDC Flows** chapter and covers the process from creating a transaction to verifying tokens and handling errors. The content applies across platforms and languages, independent of the application's security framework.

## 1. Participating Parties

| Component | Responsibility |
|---|---|
| User | Performs authentication and required interactions |
| User agent, usually a browser | Navigates between client and Keycloak |
| Client | Initiates transaction, receives code, exchanges code, and verifies result |
| Keycloak | Authenticates, issues code, checks exchange request, and issues tokens |
| Resource server/API | Verifies access token and enforces resource permissions |

The client may run in a backend, browser, or native application. Where the protocol is executed determines how state is kept and how client authentication works.

### 1.1. Public and confidential clients still use the same PKCE idea

- Public clients do not rely on a shared secret embedded in the distribution.
- Confidential clients authenticate to Keycloak using a configured method, such as a secret or signature.
- PKCE binds the authorization code to the transaction initiated by the client.

Having a client secret does not replace PKCE. Having PKCE does not replace client authentication for a confidential client.

## 2. Why Not Just Receive the Code and Exchange It for Tokens?

The authorization code travels through redirects handled by the browser or operating system. If another party obtains the code, the system needs to prevent them from exchanging the code for tokens merely by knowing the Client ID and callback.

PKCE solves this with two values:

```text
code_verifier: random secret specific to the transaction
code_challenge: value derived from the verifier, sent in the initiation step
```

Keycloak stores the relationship between the issued code and the received challenge. During code exchange, the client submits the verifier; Keycloak recomputes the challenge to compare.

For the `S256` method:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Base64URL here uses the format appropriate for PKCE, without keeping `=` padding. Hash the verifier, not the code or the client secret.

### 2.1. Requirements for the verifier

The verifier must be cryptographically random, unique per transaction, and satisfy PKCE character-set and length rules. The standard length is 43–128 characters from the allowed character set.

A common approach is generating 32 random bytes and encoding them with the appropriate Base64URL form. Do not use a timestamp, username, tenant ID, or fixed string as the verifier.

Let a quality OIDC library handle this part and manage the transaction, rather than hand-rolling the entire flow from a few HTTP snippets.

## 3. How Do state, nonce, and PKCE Differ?

| Value | Where sent? | Where checked? | Primary role |
|---|---|---|---|
| `state` | Authorization request and returned in response | Client at callback | Binds the result to the transaction and appropriate browser context |
| `nonce` | OIDC authorization request | Client matches in ID token when requested | Binds the ID token to the authentication request |
| `code_challenge` | Authorization request | Stored by Keycloak for the transaction | Commits to the verifier the client will prove later |
| `code_verifier` | Token request | Keycloak at code exchange | Proves right to use the code per PKCE binding |

Do not send the verifier in the authorization URL. Do not use `state` in place of the verifier or compare `nonce` against an arbitrary claim in an access token.

`state` must be tied to a transaction initiated by the client in the appropriate context. A random value accepted from the callback without comparing against stored state does not provide the required protection.

## 4. Client Configuration in Keycloak

Before running the flow:

1. Select the right realm and register an OIDC client.
2. Enable Standard flow for Authorization Code.
3. Set client authentication according to the public/confidential capability of the component running the protocol.
4. Configure PKCE S256 according to the version's supported options and policies.
5. Register specific callbacks in Valid redirect URIs.
6. Configure only necessary Web origins if the browser calls relevant endpoints directly.
7. Disable flows not used by the architecture instead of enabling everything out of habit.
8. Attach client scopes, mappers, and audiences matching target resources.

A configuration requiring PKCE must actually reject transactions missing it or failing the required method. Do not test only that a valid request can send `S256`.

### 4.1. Metadata and endpoints

Applications should use a trusted configured issuer and the library's discovery mechanism. For example, a realm's discovery address may be:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

The actual address depends on the real hostname and context path. From metadata, the client obtains the authorization endpoint, token endpoint, verification keys, and related capabilities via the library.

Do not take an arbitrary issuer from an unverified token to choose where to trust or fetch keys. The trust source must be established beforehand by architecture.

## 5. Step 1: Create and Store the Login Transaction

Before redirecting, the client creates:

```text
state
nonce
code_verifier
corresponding code_challenge
transaction redirect_uri
creation timestamp and needed orchestration data
```

Random values must have their own lifecycle and purpose as managed by the library. Do not reuse a single verifier across all logins.

### 5.1. Persisting state across redirects

Transaction data must remain available when the user returns to the callback:

- A backend can store it in a session or an appropriate shared transaction store.
- An SPA needs a library state storage mechanism that survives navigation and has proper scoping.
- A native app must manage transaction state alongside the platform callback.

If a page undergoes a full reload, in-memory variables from the previous page may be gone. The storage approach must fit the real flow, not just work in a test that never leaves the page.

Do not put the verifier into logs, URLs, or analytics tools. It is a short-lived secret of the transaction.

### 5.2. Multiple tabs and multiple transactions

Each transaction needs its own record. If every login overwrites a single `current_verifier` variable, a user opening two tabs can cause the first transaction's callback to use the second transaction's verifier.

Use transaction IDs and state managed by the library to match accurately, and clean up data after completion or expiration.

## 6. Step 2: Send the Authorization Request

Example of public client `learning-spa` using a fixed callback:

```http
GET /realms/learning/protocol/openid-connect/auth?response_type=code&client_id=learning-spa&redirect_uri=https%3A%2F%2Flearn.example.com%2Fauth%2Fcallback&scope=openid%20profile&state=<random-state>&nonce=<random-nonce>&code_challenge=<derived-challenge>&code_challenge_method=S256 HTTP/1.1
Host: sso.example.com
```

Values in angle brackets are placeholders; the request must be built and encoded properly by the library.

| Parameter | Meaning |
|---|---|
| `response_type=code` | Requests an authorization code |
| `client_id` | Registered client identifier |
| `redirect_uri` | Transaction callback, must be allowed |
| `scope=openid ...` | Requests OIDC and related scopes |
| `state` | Correlation data checked by client on return |
| `nonce` | Value matched in the ID token for the transaction |
| `code_challenge` | Transformed output of the verifier |
| `code_challenge_method=S256` | PKCE method in use |

Do not place a client secret in this URL. A backend's client secret must stay in the backend.

### 6.1. Callback is not an arbitrary return page

Use a stable registered callback. If you need to return to a specific course or screen, store the internal target in transaction state and validate it before redirecting after login.

Do not use an arbitrary user-supplied `returnTo` to create an open redirect, even when the callback with Keycloak is valid.

## 7. Step 3: Keycloak Authenticates and Issues the Code

Keycloak validates the client and request, executes the authentication flow along with required steps such as MFA or consent per configuration. On success, the browser is redirected back to the callback with the code and correlation data.

Illustrative shape:

```text
https://learn.example.com/auth/callback?code=<authorization-code>&state=<returned-state>
```

An authorization code is neither an access token nor an ID token. It is short-lived and bound to the transaction context. Do not send the code to business APIs.

### 7.1. When the user denies or cancels

The callback may carry a protocol error instead of a code. The client must still verify state correlation and handle the result safely.

Do not automatically redirect the user back into the same flow in an infinite loop when they have just denied consent or canceled login. There must be clear state and next actions in the product.

## 8. Step 4: Client Verifies the Callback

Before exchanging the code, the client should check via the library:

1. Is there a corresponding valid pending transaction?
2. Does `state` match the stored context?
3. Is the transaction still within its lifetime and not already completed?
4. Is there a protocol error to handle?
5. Does the received code have the expected shape of the result?

Do not exchange the code by generating a new verifier if no matching transaction is found. A new verifier will not match that code's challenge.

Likewise, do not treat the callback as an API accepting arbitrary codes from any caller while bypassing stored state.

### 8.1. Reducing unintended code exposure

After processing, the application should clean the callback URL using the appropriate library/architectural mechanism and navigate to a clean page. Keep codes, states, and sensitive error data from being collected by analytics and unnecessary logs.

Do not pass access tokens or ID tokens in business page URLs to transfer them between parts of the application.

## 9. Step 5: Exchange the Code at the Token Endpoint

### 9.1. Public client

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<authorization-code>&redirect_uri=https%3A%2F%2Flearn.example.com%2Fauth%2Fcallback&code_verifier=<original-verifier>
```

You must use the transaction's original verifier and the matching redirect URI. There is no embedded shared secret for a public client in this request.

### 9.2. Confidential client

The backend sends the exchange data and authenticates the client using the configured method. With `client_secret_basic`, the shape can be:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
```

The library must format the credentials properly. If using a private key to sign a client assertion, apply that method rather than adding an inappropriate secret.

### 9.3. What does Keycloak check?

Depending on the flow and configuration, Keycloak checks conditions such as:

- Whether the code is still valid and unused.
- Whether the client and redirect URI match the transaction.
- Client authentication when the client requires authentication.
- Whether the verifier matches the challenge bound to the code.
- Relevant session, user, and policy conditions.

This is not an exhaustive list of every internal check across all versions. The key point is not to treat PKCE as a replacement for the remaining constraints.

## 10. Step 6: Handle the Token Response

A successful response may contain components depending on scope, flow, and configuration:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "id_token": "<id-token>",
  "refresh_token": "<refresh-token-if-issued>",
  "scope": "openid profile"
}
```

The values and lifetimes above are illustrative only. Do not assume every deployment issues refresh tokens with the same conditions or lifetimes.

### 10.1. Verify the ID token

The client uses the OIDC library to verify signature, issuer, audience, expiration, and flow conditions. If a nonce was sent, match the nonce in the ID token against the corresponding transaction.

Do not simply decode the JWT and grab the email to establish a session. OIDC identity should be linked by the appropriate issuer/subject, not based on a mutable email address.

### 10.2. Use the access token for APIs

APIs receive the access token, verify it is intended for them, and enforce permissions. Do not send an ID token in place of an access token just because both are signed by Keycloak.

A valid token does not mean everything is permitted. Roles, scopes/permissions, and tenant/resource conditions still need to be checked.

### 10.3. Finalize and clean up the transaction

After processing succeeds or ends in a designed failure, mark the transaction used and clean up the verifier, nonce, and temporary data as appropriate. Do not allow a replayed callback to turn into an unchecked fresh login.

Store tokens and establish sessions according to application boundaries. A backend/BFF can keep tokens on the server; SPAs/native apps must use environment-appropriate mechanisms and protect against malicious code or data leakage.

## 11. Illustrating PKCE Generation with Server-Side Code

JavaScript example using the standard Node.js crypto API:

```javascript
import { randomBytes, createHash } from 'node:crypto';

const codeVerifier = randomBytes(32).toString('base64url');
const codeChallenge = createHash('sha256')
  .update(codeVerifier, 'ascii')
  .digest('base64url');
```

This snippet only illustrates generating a verifier/challenge. It is not a complete OIDC implementation: transaction management, state, nonce, callback handling, token verification, and sessions are still missing.

Do not use a cryptographic snippet to replace the full mechanics of a chosen OIDC library. Bugs usually arise in binding the right data to the right transaction, not just in the SHA-256 operation.

## 12. Multiple Instances, Concurrent Callbacks, and Retries

### 12.1. Callbacks may arrive at a different instance

If the backend has multiple instances, transaction data must remain accessible when the callback lands on a different instance. A shared session/transaction store or a topology-appropriate design can be used.

One instance creating a verifier and another failing to find it is not a Keycloak PKCE bug; it is a client state management bug.

### 12.2. Avoid exchanging the same code concurrently

Duplicate callbacks or page reloads by the user can cause multiple requests to exchange one code. A single-use processing mechanism per the library and application state store is needed.

Do not extend lifetimes or disable checks to work around this error. Codes are deliberately designed not to be reused like long-lived credentials.

### 12.3. Timeouts create an unknown result state

If a token request times out, Keycloak may have already processed the code while the client did not receive the response. Retrying may fail because the code has already been used.

Do not treat a retry failure as a reason to generate another verifier or keep reusing an old code indefinitely. Handle it per the library and application policy; if the transaction cannot be safely recovered, start a new login transaction.

Post-login business operations should also avoid running twice simply because the callback was reloaded.

## 13. What Does PKCE Protect, and What Does It Not Protect?

| Scenario | Role of PKCE |
|---|---|
| Another party has the code without the verifier | PKCE binding blocks code exchange under the corresponding conditions |
| Public client without a secret | Protects the code transaction without assuming a confidential shared secret |
| Confidential client with a secret | Adds transaction binding; does not replace client authentication |
| Malicious script running in the SPA origin | Does not automatically protect all data the script can read/manipulate |
| Access token leaked after issuance | Does not automatically revoke or re-bind the leaked token |
| API skips audience checks | Does not fix the API's token verification bug |
| Application has an open redirect | Does not replace application navigation target controls |
| Authorization claims read from self-editable data | Does not verify trust level of the claim source |

For native apps, PKCE is especially important when callbacks travel through operating system mechanisms. Even so, you must still choose redirects and browser agents appropriate for the platform.

## 14. Common Errors and How to Check Them

| Symptom | Points to compare |
|---|---|
| Redirect URI rejected | Scheme, host, port, path, and allowlist; public URL behind proxy |
| Code exchange fails | Expired/used code, client, redirect URI, verifier, and authentication method |
| Only fails when two tabs are open | Transaction data overwritten or mismatched state/verifier |
| Only fails with multiple instances | Session/transaction not shared across instances |
| Backend prompted for different credentials | Client configuration and library mismatch |
| Public client attempts to send secret | Wrong public/confidential boundary; do not fix by embedding secret |
| Valid token but ID token nonce is wrong | Mismatched transaction; do not skip nonce check to proceed |
| Callback has an error but app keeps redirecting | Cancel/deny or interaction error handling is flawed |
| API returns 403 after successful login | Check permissions, scope, audience, and resource; login does not grant all permissions |

Errors like `invalid_grant` or `invalid_client` have multiple causes. Inspect transaction state and secret-filtered logs rather than relying solely on a single error string.

Do not enable full token request logging just to inspect the verifier or secret. Metadata about the transaction, client, timestamp, and outcome is usually enough to narrow down the issue without leaking credentials.

## 15. Pre-Production Test Matrix

| Test | Outcome to confirm |
|---|---|
| Code flow with S256 and right verifier | Completes per configuration |
| Wrong verifier | Token endpoint rejects |
| Missing verifier when PKCE is required | Rejected |
| Missing challenge or disallowed method used | Rejected per enforcement policy |
| Mismatched state or missing transaction | Client does not proceed to exchange code as valid transaction |
| ID token nonce mismatch | Client does not accept authentication result |
| Code reused | Not treated as a valid fresh token issuance |
| Redirect URI outside allowlist | Rejected |
| Two tabs logging in concurrently | Each callback uses its own transaction and verifier |
| Callback reaches another instance | State is still found and verified correctly |
| User cancels or denies consent | No fake success session and no infinite loop |
| API receives ID token or wrong-audience access token | Rejected per contract |
| Lost or timed-out token response | Client handles unknown result safely |

Failure tests should be executed in test realms and clients. Do not weaken production configurations just to confirm a hypothesis.

## 16. Practice Exercise

Create a test client for an application you control, with a specific callback and PKCE S256. Use an OIDC library to:

1. Observe the authorization request containing the code challenge and not the verifier.
2. Observe the callback carrying only the code/protocol result, not an access token under this code flow.
3. Observe the token request containing the verifier and the authentication method matching the client type.
4. Confirm the ID token is verified and the API uses the access token.
5. Test a wrong verifier in a controlled environment.
6. Open two transactions in two tabs to verify state management.
7. Test logout/session separately by design, without equating it to completing PKCE.

The expected outcome is being able to explain which transaction a code belongs to, where the verifier is kept, and who verifies each value. Authorization Code with PKCE works well when the entire chain—from client registration, callback, and transaction state to token verification—maintains clear boundaries of responsibility.