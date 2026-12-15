# Exchange Authorization Code at the Token Endpoint

In the Authorization Code Flow, Keycloak does not return all tokens to the application immediately in a typical login callback. The callback carries a short-lived authorization code. The application uses that code along with the required proofs to request tokens at the token endpoint.

This exchange step links the browser login result to the client that started the transaction. It must bind the right **issuer, client, redirect URI, authorization code, and PKCE verifier if the flow uses PKCE**, while authenticating a confidential client per its registered method.

This lesson guides building the right request, checking the response, handling single-use codes, and diagnosing errors without switching to less appropriate flows just to work around configuration bugs.

## 1. What Does an Authorization Code Represent?

An authorization code is a value issued by the authorization server after the conditions of the corresponding authorization step are satisfied. It is not an access token, ID token, or user password.

The application must treat the code as an opaque value: receive it, protect it, and send it to the right token endpoint per the protocol. Do not parse the internal structure of the code to infer identity, permissions, or session state.

Key properties:

- Short-lived per server configuration.
- Bound to the client and authorization context.
- Carries constraints such as redirect URI and PKCE per transaction.
- Can only be used successfully once under the authorization code mechanism.
- Must not appear in logs, tickets, screenshots, or requests sent to third parties.

A leaked code is still sensitive evidence even though it is short-lived. PKCE and client authentication help protect specific bindings; they do not make leaking the code harmless.

## 2. Position of the Exchange Step in the Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Application Client
    participant K as Keycloak
    participant A as API
    C->>C: Create transaction, state, nonce, and PKCE per profile
    B->>K: Authorization request
    K->>K: Authenticate user, MFA/consent when applicable
    K-->>B: Redirect back to callback with code and state
    B->>C: Call callback
    C->>C: Verify transaction and expected issuer
    C->>K: POST token endpoint with code and required proofs
    K->>K: Verify client, code, and bindings
    K-->>C: Token response or error
    C->>C: Verify OIDC result and create application session
    C->>A: Call API with appropriate access token
```

For an SPA, the client part performing the token request may run in the browser. For a backend/BFF, the token request runs on the server. The two architectures differ in how credentials and tokens are kept, but the protocol bindings still must be right.

The token endpoint is not a login page displayed to the user. It accepts protocol requests and returns corresponding data, typically JSON.

## 3. Preparation Before Receiving the Callback

When initiating login, the client should store a time-limited transaction bound to the appropriate browser context:

```text
expected issuer
client ID
redirect URI used
state value
nonce if the flow uses it
PKCE verifier if the flow uses it
creation time and transaction expiration
status: pending / processing / completed / failed
```

Random values must be generated using a source suitable for security purposes. Do not use a fixed verifier for all users or a state containing only a predictable username.

The expected issuer and token endpoint must come from trusted configuration/discovery. Do not accept an arbitrary token endpoint URL from the callback to decide where to send the code, secret, or assertion.

### Checking the callback before exchanging the code

Before calling the token endpoint:

1. Locate the transaction via the designed mechanism.
2. Check state and its binding to the corresponding transaction/browser.
3. Verify the transaction is still active and not already completed or unlawfully processed again.
4. Handle an error response if Keycloak returned an authorization error instead of a code.
5. Confirm the issuer in the response when the protocol/profile uses that mechanism.
6. Retrieve the code and stored data to construct the token request.

Do not proceed to exchange the code when state is missing, wrong, or the transaction is unknown just to "see if the token endpoint accepts it." This is a boundary of the login flow, not merely a UI check.

## 4. Identifying the Right Token Endpoint and Client

For the example realm `workforce`, the token endpoint may be:

```text
https://identity.example.test/realms/workforce/protocol/openid-connect/token
```

The application should obtain the endpoint from OIDC metadata of the confirmed issuer rather than assembling URLs from untrusted input.

Items to match:

| Value | Meaning |
|---|---|
| Issuer | Realm/issuing party that started the transaction |
| Client ID | Client participating in the authorization request |
| Internal client ID | Administrative identifier; do not use instead of protocol `client_id` |
| Redirect URI | Callback bound to the transaction |
| Authenticator | Registered client authentication method |

A code from realm A cannot be exchanged arbitrarily at realm B. A code issued for client A does not become client B's code just because both are operated by the same team.

## 5. Request from a Public Client Using PKCE

A public client has no static shared secret that it can reliably protect. With Authorization Code and PKCE, the token request carries `client_id`, the code, and the transaction's verifier.

```http
POST /realms/workforce/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=portal-spa&code=<form-encoded-authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.test%2Foidc%2Fcallback&code_verifier=<form-encoded-pkce-verifier>
```

This example uses placeholders, not a ready-to-run request. A form-encoding library must encode each value properly; avoid manual string concatenation that causes characters like `+`, `&`, or `%` to be misinterpreted or double-encoded.

Parameters have distinct responsibilities:

| Parameter | Purpose |
|---|---|
| `grant_type=authorization_code` | Selects the authorization code exchange step |
| `client_id` | Identifies the public client performing the exchange |
| `code` | Value received from a valid callback |
| `redirect_uri` | Callback binding per transaction and protocol requirement |
| `code_verifier` | Proves possession of the verifier matching the previously sent challenge |

Do not embed a client secret into an SPA to make this request look like a confidential client.

## 6. How Is PKCE Verified?

With the S256 method:

```text
code_challenge = BASE64URL_WITHOUT_PADDING(SHA256(ASCII(code_verifier)))
```

The challenge is sent in the authorization request. The verifier is retained and sent in the token request.

The verifier must meet PKCE format and entropy requirements. A common approach is taking enough cryptographically strong random bytes and encoding them in unpadded base64url to form a valid string; do not use an overly short arbitrary string or predictable data.

Common mistakes:

- Resending the challenge instead of the verifier.
- Generating a new verifier at the callback instead of using the stored one.
- Losing the transaction due to reload, cookies, or host changes.
- Using the wrong verifier from another tab/transaction.
- Using standard base64 or a transformation other than the declared S256.
- Sharing one fixed verifier across multiple logins.

PKCE does not require sending a private key or client secret. Nor does it replace client authentication when a confidential client must authenticate per configuration.

Do not downgrade to `plain` or drop PKCE when verification fails. Fix the generation, storage, and use of the proper verifier.

## 7. Request from a Confidential Client

A backend capable of holding credentials must authenticate the client using its registered method. PKCE, if required or used, is still verified in parallel.

Example using a client secret over HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <value-built-by-OAuth-library-from-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<form-encoded-authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.test%2Foidc%2Fcallback&code_verifier=<form-encoded-pkce-verifier>
```

The library must handle the encoding rules of the OAuth method. Base64 in Basic does not confidentially encrypt data; HTTPS is still required.

If the client registers a different method, the request must match that method:

| Method | Corresponding proof |
|---|---|
| Client secret via an allowed method | Shared secret per contract |
| `private_key_jwt` | Client assertion signed with the registered private key |
| X.509/mTLS per profile | Certificate/key proof via TLS mechanism and trust mapping |

Do not simultaneously try multiple authentication methods in the same request as a fallback. Do not automatically switch from a private key to a secret if policy requires a private key and the request is failing.

A valid secret does not make a wrong code valid. A valid client assertion also does not bypass redirect URI or PKCE checks.

## 8. The Redirect URI Binding Must Stay Exact

The token request must send the redirect URI matching the transaction's requirement, especially matching the exact value used when the authorization request included that parameter.

The following differences can constitute distinct values:

```text
https://portal.example.test/oidc/callback
https://portal.example.test/oidc/callback/
http://portal.example.test/oidc/callback
https://portal.example.test:8443/oidc/callback
```

Do not change the callback at the token step to route the result to a more convenient URL. If you need to return the user to a business page after login, manage that navigation target separately with safe application mechanisms.

Valid Redirect URIs in Keycloak determines the set of callbacks accepted at the appropriate step. It does not allow the token request to arbitrarily pick a callback different from the transaction just because both are on the list.

Reuse the stored value instead of reconstructing it from an uncontrolled Host header or callback request. Behind a reverse proxy, inferring the wrong scheme/host often causes mismatches; fix public URL configuration and appropriate proxy trust.

## 9. The Code's Scope Was Established at Authorization Time

The authorization code is bound to the scope requested and approved during the authorization flow. Do not arbitrarily add `scope=admin` or a role name in the token request to self-elevate permissions.

If a new feature needs an optional client scope not granted to the flow, the application must use the appropriate authorization mechanism and verify per design. The token endpoint is not a screen for re-selecting arbitrary permissions after a code has been issued.

Even when a token contains roles/scopes, the final outcome still depends on:

- Effective roles of the subject.
- Role scope mappings and applicable client scopes.
- Protocol mappers.
- Related audience and Client Policies.
- Decisions at the API receiving the token.

Client authentication only proves the client. It does not automatically grant extra roles to the user or service account.

## 10. Handling the Token Response

A successful response may look like:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "<refresh-token>",
  "refresh_expires_in": 1800,
  "id_token": "<id-token>",
  "scope": "openid profile billing-read"
}
```

Lifetimes are examples, not Keycloak defaults. The actual fields depend on the flow, configuration, scopes, and whether refresh tokens/ID tokens are issued.

### Distinguishing token purposes

| Value | Purpose |
|---|---|
| Access token | Call APIs per granted audience and permissions |
| ID token | OIDC client verifies login result |
| Refresh token | Request new tokens per flow/session conditions |
| `expires_in` | Relative lifetime information of the access token per response |
| `scope` | Scopes reflected in the response per configuration/protocol |

Do not treat every token as a JWT decodable under the same schema. Do not use an ID token to call APIs instead of an access token. Do not send refresh tokens to business APIs.

### Do not create a login session solely on HTTP success

The OIDC client must verify the ID token using the appropriate library and profile:

- Issuer matches the transaction's expected issuer.
- Signature/algorithm per trusted key source.
- Audience intended for the right client and authorized party when applicable.
- Expiration and corresponding time checks.
- Nonce matches the transaction when used.
- Additional flow/profile requirements.

If there are claim hashes or related OIDC conditions, handle them per the appropriate protocol and library. Do not write a custom step that merely decodes the payload and trusts `sub`.

Only after successful verification should you establish the identity and application session. Rotating the application session identifier and storing cookies/tokens must follow the system's session protection model.

## 11. The API Still Needs to Verify the Access Token Itself

A successful token endpoint response is not proof that any given API should accept that token.

The API must verify per contract:

```text
allowed issuer
right signature/verification source for the token type
expiration and profile conditions
audience intended for the API
correctly namespaced roles/scopes
tenant and resource scope
business conditions
```

`azp` can identify the client in the issuance context, but it does not replace audience. A role belonging to another client is also not automatically a permission of the current API.

A user who completed MFA and received a token may still be unauthorized to approve an invoice from another tenant or one they created themselves. Code exchange does not replace resource authorization.

## 12. Single-Use Codes and Retry Issues

The browser may reload the callback, the user may hit Back, or two closely timed requests may process the same transaction. If both send the code to the token endpoint, the reuse attempt will not be a valid independent exchange.

The client should control transaction state to prevent concurrent processing:

```text
pending -> processing -> completed
                     -> failed
```

Locking/marking `processing` must fit a multi-replica architecture. A single in-memory variable in one process may not suffice if callbacks hit multiple instances.

### When the response is lost

A difficult case occurs when Keycloak has consumed the code and issued a response, but the connection drops before the client receives it.

You cannot assume the code is unused. Blindly retrying the same code may receive a reuse error; server mechanisms may also trigger additional security reactions depending on deployment.

Handling should distinguish:

- Failures known to have occurred before the request was sent.
- Failures with an indeterminate processing state.
- Clear protocol errors such as expired code, wrong verifier, or already used.

Use a library with proper retry behavior, cap retry attempts, and do not loop endlessly on an `invalid_grant`. When the transaction cannot be safely recovered, initiate a new authorization transaction per designed UX.

Do not store codes long-term to retry later or use them as credentials to call APIs.

## 13. Classifying Errors by Layer

| Error/symptom | Cause group to check |
|---|---|
| `invalid_request` | Missing/duplicate parameter, form encoding, or invalid request |
| `invalid_client` | Wrong Client ID/realm, mismatched method, wrong or unaccepted credential |
| `unauthorized_client` | Client not permitted to use the corresponding grant/flow |
| `unsupported_grant_type` | Wrong or unsupported grant value |
| `invalid_grant` | Expired/used code, mismatched client/redirect/PKCE binding, or other grant conditions |
| HTML response or login redirect | Possibly calling wrong endpoint or proxy interference |
| Backend succeeds, browser fails | Possibly CORS or browser policy on direct call path |

Exact error codes and statuses must be read from the version/context response; do not treat the table as an exhaustive list of causes.

### Sequence for diagnosing `invalid_grant`

1. Did the code come from a transaction with the right issuer/client?
2. Is the code still within its lifetime and not yet successfully used?
3. Are two callbacks processing concurrently?
4. Is the redirect URI the exact value used?
5. Is the PKCE verifier the transaction's original value?
6. Were form values improperly encoded or double-encoded?
7. Did the session/grant context change per server conditions?

Do not regenerate the client secret to fix every `invalid_grant`. If the secret is right but the verifier is wrong, rotating the secret both fails to fix the cause and disrupts other consumers.

### When PKCE or policy rejects

Fix the request and transaction storage. Do not enable Direct Access Grants, disable PKCE, or widen redirect URIs just to evade Authorization Code Flow checks.

## 14. Keycloak Settings to Cross-Check

For an OIDC client using the code flow, check:

- Right realm and protocol.
- Standard Flow or corresponding code flow setting enabled.
- Client authentication enabled/disabled per public/confidential client and chosen method.
- Valid Redirect URIs matching callbacks.
- PKCE requirement per appropriate client/profile/Client Policies.
- Client scopes and mappers matching the token contract.
- API roles/scopes/audiences designed separately.
- Consistent public URL, discovery, and proxy configuration.

Field names may vary by version. Enabling the code flow does not require enabling every other grant type.

If the client uses a secret/private key/certificate, check the credential version across all replicas. Errors after rotation may only occur on instances that have not reloaded the new configuration.

## 15. Browser Boundaries, CORS, and Token Storage

### SPA calling directly

Cross-origin token requests from a browser are subject to CORS. Web Origins configuration must match the client and endpoints. Normal form requests may not trigger preflight if nothing introduces a preflight condition; not seeing OPTIONS does not prove CORS does not apply.

CORS does not replace codes, PKCE, or XSS token protection. Do not put secrets into the frontend to fix CORS or `invalid_client` errors.

### Backend/BFF exchanging the code

Server-side requests to the token endpoint are not subject to browser CORS. The frontend can use an application session while tokens/credentials remain on the backend per architecture.

Session cookies need appropriate protections such as Secure, HttpOnly, SameSite, and CSRF mechanisms for relevant actions. These flags do not replace verifying the token response.

### Callbacks should not leak codes

Limit third-party content and resources on the callback while the URL still carries the code. Clean the URL or navigate to an application page after processing per design.

Check whether access logs, tracing, and error trackers record full query strings or bodies. Authorization codes and verifiers should not appear in widely shared diagnostic data.

## 16. Audit and Observable Data

Useful information includes:

```text
application-managed transaction/correlation ID
issuer and client ID
current processing step
timestamp and latency of the token request
filtered outcome and error code
credential version if relevant
```

Do not log:

- Raw authorization codes.
- PKCE verifiers.
- Client secrets, private keys, or client assertions.
- Access tokens, ID tokens, or refresh tokens.
- Full Authorization headers or token request forms.

External `error_description` values must be handled safely before display or logging. Do not reflect raw content into HTML or user messages.

For incidents, correlate application logs with Keycloak user/admin events and logs based on what is actually emitted. Do not assume a correlation ID automatically appears across all sources if propagation/linking has not been implemented.

## 17. Code Exchange Verification Matrix

| Case | Expected outcome |
|---|---|
| Right code, right transaction, valid proof | Receives response and verifies successfully |
| Code from another client | Cannot be exchanged as current client's code |
| Token endpoint belonging to another realm | Rejected for wrong context |
| Wrong redirect URI | Rejected per transaction binding |
| Missing or wrong verifier when PKCE is required | Rejected |
| Right secret but wrong verifier | PKCE is not bypassed |
| Right verifier but wrong confidential client auth | Client authentication is not bypassed |
| Used or expired code | Cannot be reused as a fresh transaction |
| Two callbacks processing simultaneously | Client prevents duplicate exchange and conflicting login state |
| Lost response after sending | Safe recovery behavior, no infinite retries |
| HTTP success but ID token has wrong issuer/audience/nonce | No valid login session created |
| Right access token but wrong API audience/tenant | API rejects per scope |
| Token response missing application-required field | Does not silently substitute other data |
| Callbacks and errors observed | No code, verifier, or token leaked |

Exchanging an authorization code is the step that validates the bindings of the started transaction. A complete integration must send the right request, verify the right response, and preserve the boundaries between login, client credentials, tokens, and API permissions.