# Authorization Code

## 1. What Is an Authorization Code?

An **authorization code** is a temporary code issued by the Authorization Server to a client after a valid authorization transaction. The client brings this code to the token endpoint to exchange it for tokens, rather than using the code to call an API.

For example, a planning application wants to read a user's company calendar. The user is redirected to the company's authorization system to authenticate and grant access per policy. Afterward, the application receives a short-lived code at its registered callback address and performs the exchange step.

An authorization code is neither a user password nor an access token. An application must not infer that "having a code string in the URL" means a trustworthy sign-in session has been established.

In the OAuth 2.0 Authorization Code Grant, the code is bound to the client and redirect URI, is short-lived, and is single-use. This property limits the code's value if leaked, but does not eliminate the need to protect the entire transaction. [RFC 6749, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1.2).

## 2. Participating Parties and Authorization Goal

In the calendar-reading example, there are four main roles:

| Role | Illustrative component | Responsibility |
|---|---|---|
| Resource Owner | Calendar owner | Participates in deciding to allow the application access per policy |
| Client | Planning application | Initiates transaction, receives code, exchanges code, and uses tokens properly |
| Authorization Server — AS | Company authorization system | Handles authentication, authorization decision, code issuance, and token issuance |
| Resource Server — RS | Calendar API | Checks access token and permissions on the requested resource |

The browser carries redirects between the client and the AS. It does not become the Authorization Server merely by passing through the authentication screen.

The AS and API may belong to the same deployment system, yet the two responsibilities remain distinct. The AS decides whether to issue authorization evidence; the API decides whether to accept that evidence for a specific request.

The OAuth goal in the example is for the application to read the calendar under granted permissions. If the application also wants to use the identity provider to sign in the user, it must handle the corresponding OpenID Connect layer, presented later.

## 3. Distinguishing Code and Token Types

| Artifact | Primary place of use | Meaning | Used directly to call business APIs? |
|---|---|---|---|
| Authorization code | AS token endpoint | Short-lived input for the token exchange step in a transaction | No |
| Access token | Appropriate Resource Server | Evidence for accessing resources under token conditions and API policy | Yes, if the API accepts that token |
| Refresh token | AS token endpoint | Requests subsequent access tokens within permitted permissions and policy | No |
| ID Token in OIDC | Designated Client/Relying Party | Authentication result and identity claims | Not in place of an API access token |

Do not determine a value's role merely because it has dots, is decodable, or looks like a JWT. Clients should treat the code as an opaque value not meant for decoding; do not parse its internal structure to infer the user, scopes, or administrative rights.

A client issued an access token also does not automatically receive a refresh token. Issuing a refresh token depends on client type, request, and AS policy.

## 4. Authorization Code Flow with PKCE

**PKCE**, short for Proof Key for Code Exchange, adds a per-transaction secret for the code exchange step. The diagram below uses a client with a backend to make the boundary between browser redirects and token endpoint calls clear.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Client backend
    participant A as Authorization Server
    participant R as Calendar API

    U->>B: Choose to connect calendar
    B->>C: Start transaction
    C->>C: Generate state, verifier, and challenge
    C-->>B: Redirect to authorization endpoint
    B->>A: response_type=code, challenge, state
    A->>U: Authenticate and process authorization
    A-->>B: Redirect to callback with code and state
    B->>C: Deliver callback
    C->>C: Validate transaction and response
    C->>A: Exchange code with verifier and client authentication
    A-->>C: Token response
    C->>R: Call API with access token
    R-->>C: Permitted data
```

In this model, the code passes through the browser; tokens are returned to the backend over a direct connection to the AS. Access tokens do not need to appear in the callback URL or be passed down to JavaScript.

"Direct token exchange" should not be interpreted as "every client type must have a backend". Native apps and SPAs have different client models; they can still use Authorization Code with PKCE when the platform and AS properly support it.

The AS can reuse an existing authentication session or pre-established authorization policy. Therefore, every successful transaction does not necessarily re-display a password screen or consent dialog.

## 5. Preparing the Transaction Before Redirecting

The client must know beforehand which AS it is communicating with, which client registration it uses, and at which redirect URI it receives responses. These values come from trusted configuration, not arbitrarily from callback data.

For each connection attempt, the client creates a time-bounded transaction record. A backend design might hold:

```text
Calendar connection transaction:
  state: random value unique to transaction
  browserBinding: binding to the initiating browser
  codeVerifier: PKCE secret for the transaction
  expectedAuthorizationServer: selected AS
  redirectUri: registered callback
  requestedScopes: calendar.read
  safeReturnPath: internal path after completion
  expiresAt: transaction expiration timestamp
  consumed: false
```

This is an illustrative data model, not a mandatory protocol schema. What matters is that the client finds the exact context and prevents mixing a response from one transaction into another transaction.

If the user opens two tabs simultaneously, each tab needs to be bound to its corresponding transaction. A global variable holding only the "latest verifier" can cause the first tab's response to mistakenly use the second tab's verifier.

Do not place client secrets, verifiers, or sensitive personal data into `state`. In a server-side storage model, `state` can be an unpredictable lookup key; the server must still verify the browser binding and expiration, not merely check that the record exists.

The return path after completion must also be controlled. Do not allow a URL parameter to turn the callback into an open redirect to any arbitrary website.

## 6. Request at the Authorization Endpoint

An illustrative OAuth request:

```http
GET /authorize?response_type=code&client_id=calendar-web&redirect_uri=https%3A%2F%2Fplanner.example%2Foauth%2Fcallback&scope=calendar.read&state=STATE_OF_THIS_TRANSACTION&code_challenge=CHALLENGE_OF_THIS_TRANSACTION&code_challenge_method=S256 HTTP/1.1
Host: login.company.example
```

Uppercase strings are placeholders to explain the flow, not real values for deployment. `calendar.read` is a hypothetical scope defined by the example's API and AS.

Parameters to understand:

- `response_type=code`: client requests a response containing an authorization code.
- `client_id`: registered application identifier; not itself a secret.
- `redirect_uri`: address receiving the transaction response.
- `scope`: extent the client requests, not a guarantee of full grant.
- `state`: value serving transaction binding and the designed CSRF protection mechanism.
- `code_challenge`: value derived from the verifier.
- `code_challenge_method=S256`: challenge generation method using SHA-256.

Do not send the client secret or `code_verifier` in this redirect request. The user and components along the browser path can observe the URL.

In the example, the full redirect URI is registered and sent identically on both relevant legs. Do not arbitrarily change the host, append a trailing slash, change the scheme, or alter the path when exchanging the code.

## 7. Receiving the Callback and Checking the Transaction

An illustrative success response:

```http
HTTP/1.1 302 Found
Location: https://planner.example/oauth/callback?code=CODE_RECEIVED&state=STATE_OF_THIS_TRANSACTION
```

The callback is not a command to "create a session immediately". In the example's design, the backend sequentially:

1. Finds the matching non-expired transaction bound to the initiating browser.
2. Verifies that the returned `state` exactly matches the stored value.
3. Handles cases where the AS returns an error or the user denies.
4. Confirms the response belongs to the selected AS, applying issuer mix-up protections when multiple issuers are supported.
5. Sends the code only to the trusted token endpoint of the corresponding AS.
6. Controls transaction processing so repeated or concurrent callbacks do not produce multiple outcomes.

Do not take a token endpoint URL supplied by the callback and send the code and client credentials there. The fact that the browser delivered data to the callback does not mean that data source is trustworthy.

`state` is only useful when it is unpredictable, transaction-specific, and properly bound to the browser context. Comparing two static strings like `state=login` provides no meaningful protection.

The callback may contain an error code such as `access_denied`. The client must terminate or cancel the transaction appropriately, rather than ignoring the error and continuing as if granted.

## 8. Exchanging the Code at the Token Endpoint

The example's backend is a confidential client, capable of keeping client credentials on the server side. A skeleton code exchange request:

```http
POST /token HTTP/1.1
Host: login.company.example
Authorization: Basic CLIENT_AUTH_VALUE
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fplanner.example%2Foauth%2Fcallback&code_verifier=VERIFIER_OF_THIS_TRANSACTION
```

`CLIENT_AUTH_VALUE` is a placeholder for credentials per the registered method, not a valid literal string. In deployments using HTTP Basic, the library must properly handle formatting and encoding of client credentials. A registration may use another method; do not attach multiple client authentication methods to the same request.

Public clients must not pretend to keep secrets by embedding a client secret in JavaScript or application binaries. For a public client that does not authenticate at the token endpoint, the exchange request includes `client_id` per protocol, along with the code, associated redirect URI, and verifier.

The token endpoint checks conditions such as:

- Is the code valid and unexpired?
- Has the code already been used?
- Is the client exchanging the code the exact client the code was issued to?
- Does the redirect URI match the initial request when verification is required?
- Does the verifier match the challenge bound to the code?
- Is client authentication valid if registration requires it?

The AS must ensure a code cannot be exchanged successfully twice, even when two requests arrive nearly simultaneously or are processed on two different nodes.

An illustrative token response:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "calendar.read"
}
```

The 600-second lifetime is for illustration only; it is not a mandatory lifetime for all tokens. This response has no refresh token and no ID Token.

The client must process the result based on the permissions actually granted. Do not use the initially requested scope list as proof that all those permissions were approved.

## 9. How Does PKCE Protect the Code Exchange Step?

Each transaction has a cryptographically random `code_verifier`. With the S256 method:

```text
code_challenge = BASE64URL_NO_PADDING(
    SHA256(ASCII(code_verifier))
)
```

The client sends the challenge on the authorization leg and the verifier on the token leg. The AS retains the association between the code and the challenge, then recomputes it to verify. The verifier has a length of 43–128 characters from the specified character set; use an appropriate security library to generate and encode it. [RFC 7636, Section 4](https://www.rfc-editor.org/rfc/rfc7636.html#section-4).

Picture a transaction with verifier V and challenge H(V). If an attacker only intercepts the code, they still lack V to complete the properly protected exchange step. Submitting a different verifier must be rejected.

PKCE does not encrypt the code and does not replace TLS. It also does not prove a public client possesses a confidential client secret. If malicious code obtains both the code and the verifier within the same execution environment, the protection PKCE provides for isolated code interception is no longer sufficient.

Per the OAuth Security BCP, public clients must use PKCE and confidential clients are recommended to use PKCE. Designs using S256 must be enforced at the AS; do not silently skip verifier checks when encountering compatibility issues. [RFC 9700, Section 2.1.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

### Where Do State, PKCE, and Nonce Differ?

| Component | Question addressed |
|---|---|
| `state` in the example design | Does this callback belong to the transaction initiated in this browser context? |
| PKCE | Does the party exchanging the code possess the verifier matching the transaction's challenge? |
| `nonce` in OIDC | Is the ID Token bound to the value the client sent for the corresponding authentication transaction? |

These components have overlapping protection scopes in some designs. The BCP permits relying on PKCE for CSRF protection when related conditions are ensured; OIDC also has a nonce mechanism. Therefore, one should not teach an absolute rule that every integration always has the exact same set of parameters. The lesson's example intentionally keeps both a dedicated `state` and PKCE, while requiring proper transaction binding. [RFC 9700, Section 2.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

## 10. Authorization Code in OIDC

OIDC has an Authorization Code Flow, building on OAuth to deliver authentication results to the client. An OIDC request includes the `openid` scope; the client may additionally send `nonce` per design. After exchanging the code successfully, the OIDC flow's token response contains an ID Token alongside the access token. [OpenID Connect Core, Section 3.1](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth).

The client must verify the ID Token per protocol, including issuer, audience, time conditions, cryptographic protections, and nonce when sent. Only then is the identity used to link an internal account and establish an appropriate session. The code on the callback does not replace this step. [OpenID Connect Core, Section 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

In an enterprise IAM model, one can visualize the processing chain:

```text
Receive code
  → validate transaction
  → exchange code
  → verify OIDC result
  → link identity to internal account
  → check account and permissions
  → establish application session
```

Calendar read permission and application admin permission are two different decisions. One successful authentication at an identity provider does not automatically grant all business permissions to the account inside the application.

## 11. Design by Client Type

| Client type | Typical place of code exchange | What to keep clear |
|---|---|---|
| Web with backend or BFF | Backend | Backend holds credentials and tokens; browser may only hold a session cookie |
| SPA running directly in browser | Application code in browser if architecture allows | Public client; PKCE, XSS defense, and token storage are separate concerns |
| Native application | Native app component | Typically public client; needs platform- and registration-appropriate redirect back to the app |

Adding a code exchange does not automatically make token storage safe. If an SPA stores tokens in a location readable by same-origin malicious script, PKCE does not eliminate that risk.

With a backend holding tokens, session cookies must also be protected. The client should create or rotate the session identifier after successful authentication, set appropriate cookie attributes, and have CSRF protection for business operations. OAuth flow `state` does not automatically protect every POST in the application.

Do not share one static verifier across all users, all tabs, or all application launches. Per-transaction secrets and long-lived client secrets have different lifecycles.

## 12. Code Leakage, Error Handling, and Operations

### 12.1. Short-Lived Codes Still Need Protection

Callback URLs can enter access logs, browser history, analytics systems, or observability tools. A callback page loading third-party resources can also leak information through unintended channels.

The callback should process the response early and move the user to a clean URL after finishing the transaction. When configuring logging, strip or mask codes, verifiers, tokens, and client secrets; keep only correlation IDs along with necessary error details.

Do not use the "single-use code" property as an excuse to allow logging raw codes everywhere. An attacker can read the code before the legitimate client redeems it.

### 12.2. Errors Do Not Identify Only One Cause

| Symptom | Possibilities to check | Client handling |
|---|---|---|
| `access_denied` at callback | User or policy denied | End transaction and display appropriate result |
| `invalid_grant` during exchange | Expired code, already used, mismatched binding, or verifier mismatch | Look up correlation ID, check configuration, and start a new transaction when needed |
| `invalid_client` | Wrong client authentication method or credential | Check registration, environment, and secret configuration |
| State mismatch or missing transaction | Unmatched callback, expired transaction, or lost browser binding | Reject response; do not skip checks to proceed |
| Token request times out | Unsure whether AS succeeded in exchanging code | Avoid unbounded retries with same code; handle per library and restart safely if needed |

One cannot conclude "user entered the wrong password" solely from `invalid_grant` during the authorization code exchange step. This is the code processing step, not a step where the client sends a user's password.

Retrying an already-consumed code is not a way to obtain another access token. If a valid refresh token exists, use the corresponding grant; otherwise, a new authorization transaction must be initiated under application conditions.

### 12.3. Environment and Tenant Boundaries

Staging Client ID, redirect URI, AS, and token endpoint must be clearly separated from production. An integration with multiple tenants also needs to preserve the right tenant in the transaction context and in the result-acceptance decision.

Do not pick a tenant or AS solely based on an email submitted by the user on the callback. Use permitted configuration and verified protocol evidence.

### 12.4. Codes Do Not Manage the Entire Access Lifecycle

After a code has been exchanged, access tokens, refresh tokens, and application sessions have their own lifecycles. Deleting the code or deleting `state` does not automatically revoke already-issued access tokens.

When an employee loses access or leaves the organization, the IAM system still needs to handle accounts, permissions, tokens, and sessions per policy. Authorization Code helps complete an authorization transaction; it does not replace deprovisioning or auditing.

## 13. Self-Check Through a Scenario

The planning application initiates two transactions:

```text
Tab A: state_A, verifier_A, challenge_A
Tab B: state_B, verifier_B, challenge_B
```

The AS returns `code_A` with `state_A`. The client locates transaction A, yet sends `verifier_B` due to using a shared "current verifier" variable.

The expected outcome is that the token endpoint rejects the exchange request because the verifier does not match code A's challenge. The fix lies in storing and retrieving the exact transaction context; not skipping PKCE or trying every available verifier.

If an attacker submits `code_A` along with a state not belonging to the current browser, the client must also reject it under the designed transaction check before treating the response as successful.

A complete integration must preserve three links: response to the right transaction, code to the right client and verifier, and token to the right intended usage. Receiving the code at the callback completes only part of that chain.
