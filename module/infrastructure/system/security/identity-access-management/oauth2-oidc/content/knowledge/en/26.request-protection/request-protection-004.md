# Authorization Response Issuer and Mix-Up Prevention

An OAuth 2.0 or OpenID Connect application may connect to multiple authorization servers (AS), such as logging in with corporate accounts or partner accounts. When multiple AS instances return authorization responses to a single callback URL, the client must know with certainty which AS produced the response before sending the authorization code to a token endpoint.

If a client mistakes the AS, it can send the code or credentials to the wrong token endpoint. This is the *authorization server mix-up* attack class. An attacker can exploit the confusion to obtain authorization codes, access tokens, or subvert the login flow. OAuth 2.0 Authorization Server Issuer Identification (RFC 9207) adds the `iss` parameter to the authorization response so the client can verify the response issuer. Another defense is using a distinct redirect URI per AS, so that the callback URL itself identifies the response origin.

## 1. Context: One Client, Multiple Authorization Servers

A client may support multiple identity providers or authorization systems. For example, an HR management application allows employees to log in via the company's AS and customers to log in via a partner's AS. Both AS instances might use the same application callback URL.

At the time the authorization request starts, the client knows which AS it intends to use. The client has selected the issuer, authorization endpoint, token endpoint, and corresponding trusted keys from configuration or verified metadata. After the browser returns, the client must preserve this association.

An authorization transaction should store client-side context:

- Selected issuer and AS configuration identifier.
- Corresponding authorization endpoint and token endpoint.
- Redirect URI sent in the request.
- `state` value used to link the response to the transaction.
- PKCE code verifier and code challenge.
- OIDC `nonce` if the request involves authentication.
- Creation time, expiration, and used status of the transaction.

Never select a token endpoint based on an arbitrary URL returned by the response, browser, or user. The client must match the response against the previously created transaction.

## 2. What Is Authorization Server Mix-Up?

Mix-up occurs when a client supports multiple AS instances but cannot reliably determine which AS produced an authorization response. The client may receive a code from one AS and send it to the token endpoint of a different AS.

An illustrative scenario:

1. The client supports a trusted AS A and a malicious AS B. The client shares a single callback URI for both.
2. An attacker causes the login transaction to go through B, or controls how the client selects the AS.
3. B forwards or arranges an authorization flow so the user actually authenticates at A.
4. The authorization code issued by A is returned to the shared callback URI.
5. The client lacks trustworthy information to distinguish A's response from a response it assumes came from B.
6. The client selects B's token endpoint based on the wrong context and sends the code there.

If B receives the code or information needed to exchange the code, it can attempt to obtain tokens or forward the code to another endpoint. The impact depends on client and AS implementation, but the root cause is that the client lost trust boundaries between AS instances.

Simplified diagram:

```mermaid
sequenceDiagram
    participant U as User browser
    participant C as OAuth client
    participant B as Malicious AS B
    participant A as Trusted AS A

    C->>U: Redirect authorization request
    U->>B: Authorization request
    B->>A: Forward or arrange authorization flow
    A->>U: Return authorization response with code
    U->>C: Callback to shared redirect URI
    Note over C: Client cannot identify the actual issuer
    C->>B: Send code to wrong token endpoint
    Note over B: Code or token may be exposed
```

The weakness is not whether the code is signed. An authorization code is a short-lived credential used at a token endpoint; the client must know which AS is authorized to exchange that code. If the code is routed wrongly, later JWT signature checks cannot undo sending the credential to the wrong destination.

## 3. The Issuer `iss` Parameter in the Authorization Response

RFC 9207 defines the `iss` parameter for an authorization server to identify the issuer of an authorization response. An AS supporting this mechanism adds `iss` to the authorization response sent back to the client, including both success responses and error responses per protocol format.

Success response example:

```http
HTTP/1.1 302 Found
Location: https://client.example/callback?
  code=SplxlOBeZQQYbYS6WxSbIA
  &state=af0ifjsldkj
  &iss=https%3A%2F%2Fas.example
```

Error response example:

```text
https://client.example/callback?
  error=access_denied
  &state=af0ifjsldkj
  &iss=https%3A%2F%2Fas.example
```

The `iss` value is the AS's issuer identifier, usually matching the `issuer` field in the AS metadata. The client must compare the received value against the issuer selected when creating the authorization request. The comparison must be exact against the configured issuer identifier; do not use substring checks, display names, similar-looking domains, or loose matching.

Example:

- Selected issuer: `https://login.example.com/tenant-a`
- Response issuer: `https://login.example.com/tenant-a` → match.
- Response issuer: `https://login.example.com/tenant-b` → mismatch.
- Response issuer: `https://login.example.com.attacker.invalid/tenant-a` → mismatch.

Do not arbitrarily normalize URIs in a way that alters the issuer identifier. Use exact protocol comparison rules and issuer values from trusted metadata.

### 3.1. The Client Must Validate Before Exchanging the Code

When the callback receives `iss`, the client compares it with the issuer stored in the authorization transaction. If it mismatches, is missing when the client requires issuer identification, or the response does not belong to a pending transaction, the client must abort the transaction and not send the code to any token endpoint.

Never take a newly received `iss` as an instruction to automatically fetch metadata or exchange tokens at an untrusted issuer. The response parameter confirms an earlier choice, not a mechanism to register a new AS.

### 3.2. The AS Must Advertise Support

An authorization server supporting issuer identification needs to advertise the capability in metadata using the `authorization_response_iss_parameter_supported` property set to boolean `true`. Clients can use metadata to determine whether the AS supports this parameter.

Metadata and issuer information must be fetched over a trusted channel, typically HTTPS, and bound to the expected issuer. If metadata does not indicate support, the client should not assume the AS will always return `iss`.

## 4. Using Separate Redirect URIs per Issuer

Another defense is to register a distinct callback URI for each AS. The callback is chosen before sending the authorization request and mapped fixedly to the corresponding issuer.

Example:

| Authorization server | Registered Redirect URI |
|---|---|
| AS A | `https://client.example/callback/as-a` |
| AS B | `https://client.example/callback/as-b` |

When a request is sent to A, the client uses the `/callback/as-a` callback. When a response returns to this path, the client knows the transaction belongs to A and uses only the token endpoint stored for A. Responses returning to `/callback/as-b` are processed with B's configuration.

This approach works when an AS does not yet support RFC 9207. Separate redirect URIs are only effective when the callback-to-issuer mapping is statically configured and strictly verified. Do not allow query parameters, arbitrary headers, or user data to determine which AS a callback belongs to.

The client must register full redirect URIs with the AS and perform exact matching upon receiving the response. Do not use broad wildcards or open redirects to forward responses between callbacks. If multiple callback paths route to a single handler, the handler must still maintain the issuer associated with each path and transaction.

RFC 9700 (OAuth 2.0 Security Best Current Practice) recommends that multi-AS clients use issuer identification or distinct redirect URIs per issuer to prevent mix-up. Both mechanisms can be combined to improve detection of misconfigurations.

## 5. Roles of `state`, PKCE, and OIDC `nonce`

Authorization request protections are often used together, but they solve different problems.

| Mechanism | Primary Purpose | Does It Identify the Right AS by Itself? |
|---|---|---|
| `state` | Links response to client-initiated transaction; prevents CSRF when generated and verified properly | No, unless the client binds state to the issuer and verifies that context |
| PKCE | Binds authorization code to the code verifier held by the client; reduces code interception risk | No |
| OIDC `nonce` | Links ID token to authentication request and prevents ID token replay | Does not replace issuer identification in the authorization response |
| Authorization response `iss` | Confirms which AS generated the authorization response | Yes |
| Distinct redirect URI | Distinguishes AS instances via pre-selected callback URI | Yes, if the mapping is fixed and strictly verified |

### 5.1. Binding `state` to the Issuer

The client should generate an unpredictable, random `state` and store it server-side alongside transaction details. When the callback arrives, the client looks up the transaction by state, checks that state is unused and unexpired, and retrieves the expected issuer from that record.

Do not encode the issuer into state and immediately trust the decoded value without integrity protection and transaction binding. Storing an opaque state pointing to a server-side record is usually easier to control. If state is signed or encrypted, you still must verify it and check expiration, client, redirect URI, and usage status.

### 5.2. PKCE Does Not Solve Issuer Confusion

PKCE creates a random secret code verifier and sends a code challenge in the authorization request. When exchanging the code, the client sends the verifier for the AS to verify. This protects the code against certain interception and replay attacks.

However, PKCE does not tell the client which AS a response came from. If the client selects the wrong token endpoint, it can still send both the code and the verifier to the wrong endpoint. Therefore, the client must verify the issuer or use distinct redirect URIs before exchanging the code; PKCE continues to protect the code during the token exchange flow.

### 5.3. OIDC `nonce` Does Not Replace Response `iss`

In OIDC, the client sends `nonce` and checks that value inside the ID token. This binds the ID token to the authentication request and helps prevent replay. However, if the client sends the authorization code to the wrong token endpoint, nonce cannot stop the code from being sent to the wrong place beforehand.

After exchanging the code, the client still must verify the ID token, including `iss`, `aud`, signature, `exp`, `nonce` if sent in the request, and other OIDC conditions. This is post-exchange token verification; it does not replace checking the issuer in the authorization response before exchange.

## 6. Safe Response Processing Workflow

A multi-AS client should manage each authorization request as a stateful transaction. Processing pattern:

1. Select an AS from a list of trusted issuers, based on configuration or controlled selection.
2. Obtain metadata and endpoints for that AS; verify the issuer matches configuration.
3. Generate `state`, PKCE verifier/challenge, and OIDC `nonce` if using OIDC.
4. Save a transaction record containing expected issuer, endpoints, redirect URI, state, verifier, nonce, and expiration.
5. Send the authorization request to the right authorization endpoint.
6. When the callback arrives, identify the transaction via state or distinct callback URI.
7. Check that response issuer `iss` matches the expected issuer; if mismatched or missing when required, abort the transaction.
8. Check whether the response is a success or error; do not exchange the code if the response is invalid.
9. Send the code only to the token endpoint saved in the transaction record.
10. Verify the token response and ID token per the OAuth/OIDC profile.
11. Mark state and transaction as used, clearing temporary data upon completion.

Processing flow diagram:

```mermaid
flowchart TD
    A[Select trusted issuer] --> B[Save transaction: issuer, state, PKCE, nonce]
    B --> C[Redirect to authorization endpoint]
    C --> D[Receive callback]
    D --> E[Match state or distinct callback URI]
    E --> F{Response issuer matches?}
    F -- No --> X[Abort transaction, do not exchange code]
    F -- Yes --> G{Response has valid code?}
    G -- No --> H[Handle authorization error]
    G -- Yes --> I[Exchange code at stored token endpoint]
    I --> J[Verify tokens and ID token]
    J --> K[Mark transaction as consumed]
```

Storing the token endpoint inside the transaction record is crucial. If a client stores only state and then reads a global endpoint after callback that could be altered by the response, it could still route the code wrongly.

## 7. Callback Pseudocode Example

The following pseudocode illustrates the verification order. Storage and verification functions are conceptual; implementations must use vetted OAuth/OIDC libraries.

```text
handleAuthorizationCallback(params):
    transaction = transactionStore.findByState(params.state)

    if transaction is missing:
        reject("unknown or expired authorization transaction")

    if transaction.used or transaction.expired:
        reject("authorization transaction already consumed")

    if transaction.issuerIdentificationRequired:
        if params.iss is missing:
            reject("missing authorization response issuer")

    if params.iss exists and params.iss != transaction.expectedIssuer:
        transactionStore.markFailed(transaction.id)
        reject("authorization response issuer mismatch")

    if callbackUri != transaction.expectedRedirectUri:
        reject("unexpected redirect URI")

    if params.error exists:
        transactionStore.markCompletedWithError(transaction.id)
        handleAuthorizationError(params.error)
        return

    if params.code is missing:
        reject("missing authorization code")

    tokens = tokenClient.exchange(
        endpoint = transaction.tokenEndpoint,
        code = params.code,
        redirectUri = transaction.expectedRedirectUri,
        codeVerifier = transaction.pkceVerifier
    )

    validateTokenResponse(tokens, transaction)
    transactionStore.markConsumed(transaction.id)
    return tokens
```

Key points to note:

- State must be single-use. Two concurrent callbacks must not exchange the same code or create two sessions.
- If a callback fails the issuer check, the client must not try another token endpoint to "see which endpoint accepts the code".
- If the response is an error like `access_denied`, the client must still verify state and issuer before closing out the transaction.
- If the token endpoint times out after receiving the code, do not automatically send the code to another AS. Retries must follow token endpoint rules and code state; authorization codes are usually single-use.
- Never log raw authorization codes, PKCE verifiers, access tokens, or ID tokens.

## 8. Common Implementation Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Sharing a callback for multiple AS instances without verifying issuer | Client does not know which AS issued the response | Use RFC 9207 or distinct redirect URIs |
| Selecting token endpoint from returned `iss` without cross-checking | Attackers can make the client use an unintended endpoint | Compare against the issuer stored in the transaction |
| Checking only random `state` | State prevents CSRF but does not inherently confirm issuer | Bind state to the transaction record and issuer |
| Thinking PKCE prevents all mix-up types | PKCE protects against code interception, not AS identification | Combine PKCE with issuer identification or distinct redirect URIs |
| Checking `iss` only in the ID token after code exchange | The code may already have been sent to the wrong token endpoint | Check response issuer before exchanging the code |
| Accepting similar issuers or substring matching | Can confuse domains or tenants | Perform exact comparison of issuer identifiers |
| Auto-discovering metadata from an untrusted issuer in the response | Can cause SSRF or trusting a fake AS | Use only issuers from a trusted list and verified metadata |
| Skipping issuer check in authorization error responses | Errors can also come from the wrong AS | Verify state and issuer before handling the error |
| Using wildcard callbacks or open redirects | Responses can be redirected elsewhere | Register specific redirect URIs and match strictly |

## 9. Testing Mix-Up Prevention

Testing must confirm the client rejects mismatched-issuer responses before sending codes or credentials to any token endpoint.

Scenarios to include:

- Configure two trusted issuers sharing one redirect URI; responses with the matching `iss` must be accepted.
- Send a response with `iss` of another AS; verify the client aborts the transaction and does not call the token endpoint.
- Send a response missing `iss` when configuration requires issuer identification; verify the client rejects it.
- Send an issuer with a similar domain but different host, path, or tenant; verify exact comparison.
- Send an authorization error response with the wrong issuer; verify issuer checks are not skipped simply because there is no code.
- Send invalid state, expired state, or already-used state; verify no code exchange occurs.
- Configure an AS without RFC 9207 support; verify distinct callbacks properly identify the issuer.
- Send a callback to another AS's path; verify the handler rejects the transaction.
- Modify metadata or token endpoint after the request begins; verify the callback still uses the trusted endpoint saved for the transaction.
- Simulate a token endpoint timeout; verify the client does not send the code or verifier to another AS.
- Check logs, traces, and errors to verify no codes, verifiers, or tokens are leaked.

Metrics can be recorded for issuer mismatches, missing issuers, invalid states, wrong callback URIs, and token exchange errors. Logs should include correlation IDs and configured issuer identifiers, never authorization codes or tokens. Mismatch events should be treated as security signals requiring investigation, especially when repeated from the same client or source.

## 10. Key Principles to Remember

- Mix-up is a bug where a client supporting multiple AS instances mistakes which AS issued a response; the consequence can be sending codes or tokens to the wrong endpoint.
- RFC 9207 adds `iss` to the authorization response so the client can confirm which issuer created the response.
- The client must compare `iss` against the issuer selected and stored in the transaction before exchanging the code.
- If an AS does not support issuer identification, use distinct redirect URIs per issuer with fixed mapping.
- `state`, PKCE, and OIDC `nonce` solve other goals; none of them replace response issuer verification on their own.
- Authorization error responses must also be bound to the transaction and issuer.
- The token endpoint must come from trusted configuration/metadata bound to the transaction, not from an unverified response.
- When issuer mismatches, is missing when required, or the callback is wrong, abort the transaction and do not try other endpoints.
- Test both success responses, error responses, timeouts, and callbacks to wrong paths.

A secure client must maintain the link from the selected issuer, through the authorization request and callback, all the way to the exact token endpoint used to exchange the code.
