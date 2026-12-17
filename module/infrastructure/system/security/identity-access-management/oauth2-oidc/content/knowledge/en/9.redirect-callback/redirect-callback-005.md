# Issuer Validation and Preventing Authorization Server Mix-Up

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, a client may connect to multiple authorization servers (AS) or OpenID Providers (OP). Each issuer represents a distinct trust domain with its own endpoints, signing keys, authentication policies, and users. When a client cannot accurately determine which issuer an authorization response came from, it may confuse servers, send an authorization code to the wrong token endpoint, or accept authentication results from an unintended provider.

**Authorization server mix-up** is a class of attacks that exploits such confusion. An attacker tries to cause the client to associate an authorization response with the wrong issuer or use an endpoint belonging to a different AS than the one that handled the request. The core defense is binding each transaction to the expected issuer, verifying the issuer in the response per supported mechanisms, and selecting the token endpoint from the corresponding trusted configuration.

OAuth 2.0 provides authorization mechanisms; OpenID Connect (OIDC) adds identity authentication. This lesson applies to web, SPA, mobile, and services in general, at the protocol and security architecture level; it does not cover Java- or Spring Security-specific implementation details.

## 1. The Issuer Is the Root of the Trust Domain

An **issuer** is the identifier of the authorization server or OpenID Provider that publishes metadata, tokens, and related claims. In OIDC, the issuer is typically an HTTPS URL published in discovery metadata and appearing in the **iss** claim of ID tokens.

Illustrative example of two independent issuers:

~~~text
https://login.corp.example
https://accounts.partner.example
~~~

Two issuers may both support OAuth 2.0/OIDC yet remain two separate trust domains. Each issuer may have:

- Its own authorization endpoint and token endpoint.
- Its own signing key set, typically published via a JWKS URI.
- Its own client registrations, redirect URIs, and consent policies.
- Its own user database, MFA flows, and session policies.
- Different rules for issuing scopes, audiences, and claims.

A client must never treat issuers as interchangeable merely because they use the same protocol. A token issued by issuer A is not automatically trusted by issuer B or by an API that accepts only B's tokens.

If an application connects to a single statically configured issuer, selecting the issuer is relatively straightforward. If the application supports multiple organizations, multiple tenants, or login with multiple providers, the client must explicitly track the expected issuer in every transaction.

## 2. What Is Authorization Server Mix-Up?

Mix-up occurs when a client initiates an authorization request with one AS but subsequently processes the response or sends the code in a way that erroneously associates it with another AS. Risk increases when a client shares a single callback across multiple issuers and lacks a reliable mechanism to identify the issuer of an authorization response.

A high-level scenario:

1. The client supports both trusted AS A and an attacker-controlled or untrusted AS M.
2. A user starts signing in via a transaction the client intends to send to A.
3. Due to issuer-selection design or a callback lacking binding, the client receives an authorization response without reliably determining whether the response belongs to A or M.
4. The client selects a token endpoint based on the confused issuer or uses an endpoint that does not match the initial transaction.
5. The authorization code or transaction data may be sent to the wrong server; the attacker gains an opportunity to capture the code, obtain tokens, or cause identity confusion depending on the flow and configuration.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Authorization Server A
    participant M as Authorization Server M
    Note over C,A: Transaction intended for issuer A
    C->>U: Redirect via authorization request
    U->>M: Directed to issuer M in manipulated scenario
    M->>U: Authorization response to shared callback
    U->>C: Callback containing code
    Note over C: If issuer is not properly identified
    C->>M: May send code to wrong token endpoint
    M->>C: Response controlled by unintended issuer
~~~

The diagram illustrates the risk conceptually, not a mandatory sequence for every attack variant. The shared weakness is that the client fails to maintain a trustworthy link between the selected issuer, authorization request, callback, and token endpoint.

Mix-up is not merely a login UI bug. It is a failure in trust-boundary management and endpoint selection. An application might validate token signatures properly and still send the code to the wrong token endpoint before any token exists to verify.

## 3. Why state and PKCE Alone Are Insufficient to Identify the Issuer

**state** binds the callback to the client-initiated transaction and helps prevent CSRF. **PKCE** binds the authorization code to the client's code_verifier. Both are essential, yet neither identifies which issuer produced the response.

- State can match a pending transaction while the response still originates from the wrong issuer if the client does not validate the issuer.
- PKCE can stop another party from exchanging the code if they lack the verifier, but it does not tell the client which authorization server issued the response.
- Nonce binds an ID token to an OIDC request and helps detect replayed or swapped tokens, but ID token validation happens after the client has already exchanged the code for tokens.
- Validating the ID token signature against an issuer's keys is necessary, but if the client already sent the code to the wrong token endpoint, the wrong endpoint selection occurred before that step.

Therefore, the client needs an issuer-binding mechanism verifiable right at the authorization response or a distinct redirect URI to distinguish issuers. PKCE, state, nonce, and issuer validation complement one another, each addressing a distinct risk.

## 4. Binding the Issuer in the Transaction Record

Before redirecting the user agent to the authorization endpoint, the client should create a transaction record containing the expected issuer and transaction metadata. Never infer the issuer from the callback or an untrusted parameter after the response arrives.

A transaction record may include:

| Field | Purpose |
|---|---|
| transaction_id | Internal identifier for the login attempt |
| state | Value binding the authorization response to the transaction |
| issuer | Issuer selected and trusted when the transaction started |
| authorization_endpoint | Endpoint obtained from the verified issuer's metadata |
| token_endpoint | Endpoint corresponding to the expected issuer |
| client_id | Client registration used for that issuer |
| redirect_uri | Callback sent in the authorization request |
| code_verifier | Transaction's PKCE verifier |
| nonce | OIDC nonce, if authentication is requested |
| created_at / expires_at | Transaction lifetime |
| browser/session binding | Links transaction to initiating session or context |
| status | pending, processing, completed, or failed |

Exact fields depend on the architecture, but the client must store enough information to accurately restore the issuer configuration and endpoints when the callback returns.

Example of two concurrent transactions:

~~~text
Transaction A
  state: state-A
  issuer: https://login.corp.example
  token_endpoint: https://login.corp.example/oauth2/token
  client_id: portal-corp
  redirect_uri: https://app.example.com/callback/corp

Transaction B
  state: state-B
  issuer: https://accounts.partner.example
  token_endpoint: https://accounts.partner.example/connect/token
  client_id: portal-partner
  redirect_uri: https://app.example.com/callback/partner
~~~

Callback A must be processed using transaction A and issuer A's token endpoint. Callback B must use transaction B. Never read the token endpoint from a global variable or from an issuer self-reported by the browser unless that value has been verified against the stored transaction.

## 5. Defense One: Dedicated Redirect URI per Issuer

A straightforward defense is registering a distinct redirect URI for each authorization server. Callbacks for issuer A and issuer B have separate paths or URIs; the client can determine the expected issuer from the registered callback route and the corresponding transaction record.

Example:

| Issuer | Redirect URI |
|---|---|
| Corp IdP | `https://app.example.com/oidc/callback/corp` |
| Partner IdP | `https://app.example.com/oidc/callback/partner` |

When a callback arrives at `/oidc/callback/corp`, the client looks up only transactions initiated with the Corp issuer. If state does not exist, the issuer mismatches, or the callback arrives at a route not belonging to the transaction, the client rejects the response.

Implementation principles:

- Register specific URIs with each issuer; do not use wildcards to consolidate callbacks.
- Bind the callback route to a configured issuer; never accept an arbitrary issuer from a query parameter to decide the token endpoint.
- Upon receiving the callback, still validate state, transaction status, redirect URI, and expected issuer.
- Disallow open redirects after the callback or forwarding codes to user-controlled URLs.
- If a callback route is shared across multiple tenants, an additional issuer-binding mechanism and secure transaction lookup are required.

Dedicated redirect URIs distinguish issuers prior to code exchange. They do not replace state validation, PKCE, or token verification. If the server configures redirect URIs loosely or the client shares routes in an untrusted proxy layer, the separation benefit can be lost.

## 6. Defense Two: Authorization Response Issuer Parameter (RFC 9207)

RFC 9207 defines the **iss** parameter in the authorization response so the authorization server indicates which issuer produced the response. When the client supports this mechanism, the authorization response may carry the issuer parameter alongside code and state.

Illustrative response example:

~~~text
https://app.example.com/oidc/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE&iss=https%3A%2F%2Flogin.corp.example
~~~

The client must:

1. Look up the transaction record by state.
2. Retrieve the expected issuer stored in the record.
3. Read the iss parameter in the authorization response.
4. Perform an exact comparison of the received iss against the expected issuer.
5. Reject the response if iss is missing when required by the client, invalid, or mismatched.
6. Only after the issuer is confirmed, use the token endpoint bound to that issuer to exchange the code.

The iss value must be compared against the configured issuer using exact protocol rules. Do not arbitrarily normalize, strip paths, change schemes, or compare hostnames alone, as doing so can make two different issuers appear identical. Use the issuer identifier verified from metadata.

RFC 9207 adds an issuer signal to the authorization response. Clients should rely on it only when both the authorization server and the client support it, and must enforce the check rather than merely logging it. If the response lacks iss in a deployment that requires it, the client must reject it or rely on another explicitly designed issuer-separation method.

## 7. Verifying the Issuer in the OIDC ID Token

In OIDC, the ID token contains the **iss** claim identifying the OP that issued the token. The client must verify the ID token signature using the corresponding issuer's trusted keys and verify that the iss claim matches the expected issuer exactly.

Standard ID token checks include:

- Valid signature using an allowed algorithm and key belonging to the trusted issuer's JWKS.
- iss matches the issuer stored in the transaction record.
- aud contains the application's client_id; if multiple audiences exist, check azp per OIDC rules.
- exp has not expired; iat and related timestamps are valid.
- nonce matches the stored nonce if the authorization request sent nonce.
- Additional claims such as auth_time or acr checked when required by policy.

However, the iss claim in the ID token appears only after the client exchanges the authorization code. It is an important verification layer for the OIDC result, yet it is not always sufficient to prevent sending the code to the wrong token endpoint. To prevent mix-up prior to token exchange, the client needs per-issuer redirect URIs or RFC 9207 authorization response iss checks combined with transaction binding.

Do not use an ID token as an access token to call APIs. APIs must validate access tokens according to the audience and profile intended for resource servers. Verifying the ID token lets the client confirm the authentication event; it does not replace resource access authorization checks.

## 8. Fetching Metadata and Endpoints from Trusted Issuers

Clients often use OpenID Connect Discovery or authorization server metadata to obtain the authorization endpoint, token endpoint, JWKS URI, and supported capabilities. Metadata is trustworthy only when bound to an issuer the client trusts and validates properly.

Safe procedure:

1. Determine the issuer from trusted configuration, an administrated provider list, or a validated tenant selection.
2. Fetch metadata from the discovery location determined by the issuer and relevant standard rules.
3. Verify the metadata's issuer field matches the selected issuer exactly.
4. Store the authorization endpoint, token endpoint, JWKS URI, and capabilities associated with that issuer.
5. When starting a transaction, save the issuer reference and corresponding endpoint configuration in the transaction record.
6. When the callback arrives, retrieve the endpoints from stored configuration or the issuer's trusted cache; never pick new endpoints based on arbitrary callback data.

Do not perform discovery from user-entered URLs without controls. If the application permits adding custom issuers, enforce an approval workflow or allowlist, HTTPS checks, SSRF protections, and restrictions on where the server may connect. Discovery metadata is not proof that an arbitrary issuer is trusted by the organization.

Example metadata content:

~~~json
{
  "issuer": "https://login.corp.example",
  "authorization_endpoint": "https://login.corp.example/oauth2/authorize",
  "token_endpoint": "https://login.corp.example/oauth2/token",
  "jwks_uri": "https://login.corp.example/.well-known/jwks.json"
}
~~~

This is illustrative metadata. The client must verify the issuer and metadata source before using any endpoint. Never pair issuer A's authorization endpoint with issuer B's token endpoint simply because both endpoints share the same format or software vendor.

## 9. Safe Callback Handling in Multi-Issuer Systems

A callback handler supporting multiple issuers must execute checks in order. Do not exchange the code before establishing which transaction and issuer the callback belongs to.

~~~mermaid
flowchart TD
    A[Receive authorization response] --> B{Valid state present?}
    B -- No --> X[Reject response]
    B -- Yes --> C[Look up transaction record]
    C --> D{Transaction exists, pending, and unexpired?}
    D -- No --> X
    D -- Yes --> E{Callback route matches stored redirect_uri?}
    E -- No --> X
    E -- Yes --> F{Response issuer matches expected issuer?}
    F -- No --> X
    F -- Yes --> G[Get token endpoint from stored issuer config]
    G --> H[Send code and PKCE verifier]
    H --> I{Valid token response?}
    I -- No --> J[Mark failed and handle error]
    I -- Yes --> K[Verify tokens and ID token if OIDC]
    K --> L[Mark completed and establish session]
~~~

A processing sequence should include:

1. Receive callback at the registered redirect URI.
2. Verify state and locate the matching transaction record.
3. Verify the transaction is unexpired, unconsumed, and belongs to the right browser/session.
4. Verify the callback route or redirect URI matches the transaction.
5. Validate the authorization response iss per RFC 9207 if used; if using dedicated redirect URIs, confirm the route is bound to the expected issuer.
6. Retrieve the token endpoint exclusively from the verified issuer configuration.
7. Send authorization code, redirect_uri, and code_verifier to the correct token endpoint.
8. Verify token response; for OIDC, verify ID token signature and claims, including iss, aud, exp, and nonce.
9. Create application session per policy and mark transaction completed.
10. Purge code, verifier, and sensitive transaction data from temporary storage.

If the response contains an error such as access_denied, the client must still verify state and issuer before associating the error with the transaction. Do not allow an error callback from issuer M to cancel a valid transaction for issuer A or alter the state of a signed-in account.

## 10. Combining Issuer Binding with state, PKCE, and nonce

Each mechanism has a distinct objective:

| Mechanism | What It Protects | What It Does Not Solve Alone |
|---|---|---|
| state | Binds callback to client-initiated transaction; mitigates CSRF | Does not identify issuer if response lacks issuer binding |
| PKCE | Binds code to client's verifier | Does not confirm which authorization server produced the response |
| OIDC nonce | Binds ID token to Authentication Request | Does not necessarily stop code from being sent to wrong token endpoint before ID token is received |
| Authorization response iss | Informs client of response issuer to match transaction | Effective only if client verifies it and provider conforms to spec |
| Per-issuer redirect URI | Separates callbacks by AS directly in the front channel | Does not replace state, PKCE, or ID token verification |
| ID token iss | Verifies OP that issued the ID token | Can only be checked after token exchange |

The client should generate independent state, code_verifier, and nonce per transaction. The transaction record must store the expected issuer, client_id, redirect_uri, trusted token endpoint, and related protective values. Do not use a single global variable for issuer or token endpoint if multiple logins can run concurrently.

## 11. Common Configuration Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Shared callback without issuer validation | Response from another AS can be mistaken for expected transaction | Use dedicated redirect URIs or RFC 9207 iss |
| Selecting token endpoint from arbitrary query | Code can be sent to an attacker-chosen endpoint | Obtain endpoint from transaction record and trusted metadata |
| Trusting issuer by hostname alone | Two issuers differing by path or tenant could be treated as identical | Compare exact issuer identifiers |
| Treating state as proof of issuer | Valid state does not prove response came from expected AS | Combine state with issuer binding |
| Checking ID token iss only after token exchange | Sending code to wrong endpoint may already have occurred | Check response iss or use dedicated redirect URI before exchanging code |
| Using metadata from untrusted URLs | Can connect to wrong AS or cause SSRF | Allowlist issuers, verify source, and enforce HTTPS |
| Sharing one client registration across all issuers | Hard to separate policies, redirects, and credentials | Separate registrations or configure clearly per issuer |
| Omitting issuer check in ID token | Can accept identity from unintended OP | Verify signature, iss, and OIDC claims |
| Sharing transaction state across multiple issuers | Callbacks can be cross-matched | Store issuer and state separately per transaction |

## 12. Example: Employee Portal Supporting Two Login Providers

An employee portal allows login via an internal IdP or a partner account. Both issuers are separately administrated and registered. When a user selects the internal IdP, the client creates a transaction with the internal issuer, client_id, and internal redirect URI. When a user selects the partner IdP, the client creates a separate transaction with the partner issuer and corresponding callback.

When the internal callback arrives, the client locates the transaction by state, checks the callback route, validates the response issuer if the provider supports RFC 9207, and pulls the internal token endpoint from the transaction record. After exchanging the code, the client verifies that the ID token has iss matching the internal issuer, aud matching the client, and matching nonce. Partner callbacks are handled independently under partner configuration.

If the internal callback instead carries the partner issuer or arrives on the partner route, the client rejects the response and logs a security event. The client never tries sending the code to the other token endpoint to see which one accepts it. Endpoint selection must be decided before redirect and remain fixed throughout the transaction.

After successful authentication, the application maps identity by the verified pair of issuer and subject. Never automatically merge two accounts simply because their email addresses match; two issuers may assign the same email to different subjects or enforce different email verification policies.

## 13. Deployment Checklist

Before enabling multi-issuer login, confirm:

- [ ] Issuers are selected from trusted configuration or an approved provider list.
- [ ] Discovery metadata is fetched from the proper source and the issuer field matches the configured issuer exactly.
- [ ] Authorization endpoint, token endpoint, and JWKS URI are bound to the same issuer.
- [ ] Transaction record stores expected issuer, client_id, redirect_uri, state, PKCE verifier, and nonce if using OIDC.
- [ ] Per-issuer redirect URIs or RFC 9207 authorization response iss checks are in place.
- [ ] Responses missing or mismatching issuer are rejected per policy; never guess the issuer.
- [ ] Token endpoint is chosen from verified transaction record/config, never from untrusted URLs or parameters.
- [ ] State is verified, transactions are consumed once, and TTL is enforced.
- [ ] PKCE S256 is applied for Authorization Code Flow.
- [ ] ID token signature, iss, aud, exp, and nonce are verified per OIDC.
- [ ] Authorization codes, tokens, verifiers, or sensitive data are not written to logs.
- [ ] Tests cover wrong issuer callbacks, missing issuer, bad state, wrong callback route, wrong token endpoint, and concurrent transactions.

## 14. Key Takeaways

- The issuer defines the trust domain of an authorization server or OpenID Provider.
- Authorization server mix-up happens when the client confuses issuers or uses responses/endpoints from the wrong AS.
- State, PKCE, and nonce mitigate different risks; none of them replaces issuer binding on its own.
- Per-issuer redirect URIs or RFC 9207 authorization response iss can distinguish issuers prior to token exchange.
- Discovery metadata must bind to a trusted issuer; authorization endpoint, token endpoint, and JWKS URI must belong to the same issuer configuration.
- The client should save the expected issuer and endpoints in the transaction record, then select the token endpoint from the verified record.
- For OIDC, ID token signatures and iss, aud, exp, and nonce claims must be verified; these checks complement issuer binding in the authorization response.
- Never automatically merge accounts across multiple issuers based solely on email.

When a client supports multiple authorization servers, always establish which issuer initiated the transaction, whether the response proves it came from that exact issuer, and which token endpoint is bound to the transaction. Keeping these three pieces consistent prevents authorization codes and authentication results from being processed in the wrong trust domain.
