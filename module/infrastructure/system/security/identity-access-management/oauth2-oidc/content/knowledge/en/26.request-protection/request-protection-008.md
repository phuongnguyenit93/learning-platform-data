# Support Conditions and Combining Extensions

OAuth 2.0 and OpenID Connect have several extensions to protect different stages of a transaction: sending authorization requests, receiving authorization responses, expressing fine-grained permissions, and proving the client holds the key bound to a token. These extensions do not replace one another. A system is secure only when the Authorization Server, client, Resource Server, libraries, client registration, and operational infrastructure all support the exact agreed-upon profile.

When selecting an extension, clearly identify which part of the flow it protects. JWT-Secured Authorization Request (JAR) protects the integrity and origin of the authorization request; Pushed Authorization Requests (PAR) sends the request directly to the Authorization Server before the browser is redirected; JWT-Secured Authorization Response Mode (JARM) protects the authorization response; Rich Authorization Requests (RAR) expresses structured permissions; DPoP and mTLS bind tokens with proof of key possession when calling APIs. These mechanisms can be combined, provided every component supports and configures them properly.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 used for authorization from OpenID Connect used for authentication, understanding authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses for web, mobile, and service applications. The content applies at the general protocol and security architecture level; Java-, Spring-, or Spring Security-specific details are omitted.

## 1. Map of Extensions and Protection Goals

| Mechanism | Stage | Primary Goal | Does Not Replace |
|---|---|---|---|
| PKCE | Exchanging authorization code | Binds the code to the client that created `code_verifier`, reducing code interception risk. | Does not sign the entire authorization request or protect tokens from active XSS. |
| JAR (RFC 9101) | Authorization request | Wraps the request in a JWT that can be signed and/or encrypted; protects integrity, authenticity, and optionally confidentiality. | Does not automatically remove the request from the front-channel. |
| PAR (RFC 9126) | Authorization request | Sends request parameters directly to the PAR endpoint; browser carries only `request_uri` referencing the pushed request. | Does not sign the request by itself unless combined with JAR or appropriate authentication. |
| JARM | Authorization response | Wraps response parameters in a signed and optionally encrypted JWT. | Does not replace ID token verification or state/transaction checks. |
| Issuer identification (RFC 9207) | Authorization response | Informs the client which Authorization Server created the response, mitigating mix-up. | Does not replace signature/token verification and PKCE. |
| RAR (RFC 9396) | Permission request | Expresses fine-grained permissions using structured `authorization_details`. | Is not a request signing/encryption mechanism or key-binding mechanism for tokens. |
| DPoP (RFC 9449) | Token endpoint and Resource Server | Binds tokens to a client public key and requires per-request proof-of-possession. | Does not protect the authorization request or block active XSS running in the browser. |
| mTLS (RFC 8705) | Client authentication and Resource Server | Authenticates the client with a TLS client certificate; optionally binds access tokens to the certificate. | Does not automatically make every token obtained over mTLS a certificate-bound token. |

These layers can be arranged along the flow:

```mermaid
flowchart TD
    A[Client creates authorization request] --> B[PKCE: generate code challenge]
    B --> C{Protect request?}
    C -- Yes --> D[JAR: sign/encrypt request object]
    C -- No --> E[Request parameters]
    D --> F{Keep request out of front-channel?}
    E --> F
    F -- Yes --> G[PAR: push request to AS]
    F -- No --> H[Authorization endpoint]
    G --> H
    H --> I[User authenticates and consents]
    I --> J{Response protection?}
    J -- Yes --> K[JARM: JWT response]
    J -- No --> L[Standard authorization response]
    K --> M[Client verifies response and issuer/state]
    L --> M
    M --> N[Exchange code + PKCE at token endpoint]
    N --> O{Sender constraint?}
    O -- DPoP --> P[Token bound to DPoP key]
    O -- mTLS --> Q[Token bound to client certificate if configured]
    O -- No --> R[Bearer access token]
    P --> S[Resource Server verifies token + proof]
    Q --> S
    R --> T[Resource Server verifies token and permissions]
```

## 2. General Prerequisites Before Enabling an Extension

Never enable an extension simply because a client library provides a toggle for it. First confirm prerequisites on both sides.

### Authorization Server

- Supports the exact extension and required version/profile.
- Advertises endpoints, response modes, algorithms, and metadata as specified by the standard.
- Permits the extension in client registration or tenant policy.
- Properly validates signatures, encryption, audience, expiration, replay, and client binding.
- Has key/certificate/DPoP-nonce management and rotation procedures.
- Enforces request size limits, lifetimes, and storage policies for pushed requests.

### OAuth/OIDC Client

- Knows which extensions are mandatory and which are optional.
- Has suitable JOSE/TLS/DPoP libraries verifying algorithms against an allowlist.
- Manages private keys, certificates, `state`, `nonce`, PKCE verifiers, and `request_uri` across their lifecycle.
- Validates responses against issuer/client registration; never merely decodes JWTs.
- Fails closed when a mandatory extension cannot be satisfied.

### Resource Server

- Knows the issued access-token profile: bearer, DPoP-bound, or certificate-bound.
- Verifies issuer, audience, expiration, scope/permissions, and token type.
- If the token is key-bound, validates the DPoP proof or client certificate on API requests.
- Rejects bearer tokens on endpoints requiring sender-constrained tokens, and vice versa if disallowed by profile.

### Client Registration and Operations

- Redirect URI, client type, token endpoint authentication method, algorithms, keys/JWKS, and scopes must match.
- Has onboarding, rotation, key/certificate revocation, and configuration change processes.
- Logs exclude sensitive request objects, authorization codes, tokens, private keys, or replayable proofs.
- Tested against actual browsers, mobile user-agents, proxies, gateways, and production-like environments.

## 3. Capability Discovery and Metadata

The client must determine capabilities from standard metadata or provider docs/registration. Never infer an extension is supported merely because an endpoint returns HTTP 200 or a library can construct the payload.

Common metadata indicators:

| Extension | Metadata/Indicators to Check | Standard Source |
|---|---|---|
| PAR | `pushed_authorization_request_endpoint`, `require_pushed_authorization_requests` | RFC 9126; Authorization Server Metadata. |
| JAR | `request_parameter_supported`, `request_uri_parameter_supported`; accepted algorithms/keys and request object registration | RFC 9101, RFC 8414, and registration docs. |
| Issuer identification | `authorization_response_iss_parameter_supported` | RFC 9207. |
| DPoP | `dpop_signing_alg_values_supported` if advertised; token response may return `token_type=DPoP` | RFC 9449. |
| mTLS | `mtls_endpoint_aliases`, `tls_client_certificate_bound_access_tokens` if advertised | RFC 8705. |
| JARM | JWT response modes and signing/encryption algorithms supported by the OP | OpenID Foundation JARM spec and provider metadata. |
| RAR | Support for `authorization_details`, permission `type` values, and schemas published by provider/resource | RFC 9396 and API/provider documentation. |

Metadata is only part of the contract. You must confirm the client is registered to use the specific extension, algorithm, and key. An Authorization Server might support PAR globally while mandating PAR only for specific clients; it might support JAR while restricting algorithms; or it might support DPoP at the token endpoint while a specific Resource Server does not yet validate proofs.

When metadata does not advertise a capability, do not assume the provider supports it. Rely on official documentation, client registration, and integration testing. Never probe guessed endpoints or downgrade to a weaker flow when a mandatory extension is missing.

## 4. JAR: Protecting Authorization Requests with JWTs

JWT-Secured Authorization Request (JAR, RFC 9101) allows a client to wrap authorization parameters in a JWT Request Object. The Request Object can be signed to protect integrity and origin; it can be encrypted to protect confidentiality when requests contain data that should not be exposed to intermediaries.

The client can pass the Request Object via the `request` parameter, or reference it via `request_uri` as supported by the Authorization Server. Critical claims and parameters must remain consistent with client registration and the active authorization request.

JAR is useful when:

- You need to protect the integrity of authorization parameters against tampering in transit or by intermediaries.
- You need to prove the request object was created by the client holding a registered signing key.
- You need to encrypt sensitive authorization data for the Authorization Server.
- You need to standardize complex requests containing many parameters.

JAR does not automatically protect the entire browser session. The client still needs `state`, PKCE, `nonce` for OIDC, and registered redirect URIs. If sending the JWT in `request` via browser URL, the request object can still appear in the front-channel, browser history, proxy logs, or telemetry; use PAR when you need to minimize parameter transmission through the browser.

### JAR Deployment Prerequisites

- The client has an appropriate signing key and the Authorization Server has registered/trusted the right public key.
- Both sides agree on signing algorithms; never accept `alg=none` or off-allowlist algorithms.
- If encrypted, both sides agree on encryption/key management algorithms and key rotation.
- The Authorization Server verifies signature, `iss`, `aud`, `exp`, client binding, and request parameters per RFC 9101.
- Mitigate replay via short lifetimes and `jti`/request tracking per appropriate profile and policy.
- Do not bundle signing private keys into the browser bundle of a public SPA.

Conceptual Request Object example (abbreviated payload):

```json
{
  "iss": "client-portal",
  "aud": "https://login.example.test",
  "client_id": "client-portal",
  "response_type": "code",
  "redirect_uri": "https://app.example.test/callback",
  "scope": "openid profile invoices.read",
  "state": "<random-state>",
  "nonce": "<random-nonce>",
  "code_challenge": "<S256-challenge>",
  "code_challenge_method": "S256",
  "exp": 1796386200,
  "jti": "req-7f2a91"
}
```

This is an illustrative example only. Actual JWTs must be signed with a registered algorithm; never treat a payload as trusted merely because decoding succeeded.

## 5. PAR: Moving Authorization Requests Out of the Front-Channel

Pushed Authorization Requests (PAR, RFC 9126) allows a client to send the authorization request directly to the Authorization Server's PAR endpoint over HTTPS before redirecting the browser. The Authorization Server returns a short-lived `request_uri`. The browser is then directed to the authorization endpoint with `client_id` and `request_uri`, rather than carrying all request parameters.

Basic flow:

1. The client constructs the authorization request with redirect URI, scope, state, PKCE challenge, and required parameters.
2. The client sends the request to the PAR endpoint using its registered client authentication method if required.
3. The Authorization Server validates client, request parameters, and policy.
4. The Authorization Server returns `request_uri` along with `expires_in`.
5. The client directs the browser to the authorization endpoint with `client_id` and `request_uri`.
6. The Authorization Server retrieves the stored request, verifies validity, and continues authorization.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server
    participant B as Browser
    C->>AS: POST PAR endpoint (request parameters)
    AS->>AS: Authenticate client and validate request
    AS-->>C: request_uri + expires_in
    C->>B: Redirect to authorization endpoint
    B->>AS: client_id + request_uri
    AS->>AS: Load pushed request and process authorization
    AS-->>B: Redirect callback with authorization response
```

PAR reduces passing full authorization parameters through the browser and enables the AS to validate the request before displaying login/consent pages. However, PAR itself does not sign a request object: authenticity depends on client authentication and endpoint configuration. Combine PAR with JAR when you need both a request object with integrity/authenticity and parameters kept out of the front-channel.

### PAR Prerequisites and Notes

- The AS advertises `pushed_authorization_request_endpoint` and the client is permitted to use PAR.
- The client sends requests to the exact HTTPS endpoint retrieved from trusted metadata.
- Client authentication must match registration; public clients must never embed secrets to satisfy the endpoint.
- `request_uri` must be preserved verbatim, bound to the client/transaction, and used before expiration.
- Never log `request_uri` alongside sensitive data in public logs if it can reference a pending transaction.
- Never reuse `request_uri` after expiration or for another client/transaction.
- If the AS requires PAR (`require_pushed_authorization_requests=true`), the client must not send direct authorization requests as a silent fallback.

## 6. Combining JAR and PAR

JAR and PAR solve two complementary aspects:

- JAR protects the structure and integrity of the authorization request using a signable/encryptable Request Object.
- PAR pushes the request directly to the AS so the browser carries only a short-lived reference.

When combined, the client creates a Request Object, sends it inside the PAR request, and uses the AS-returned `request_uri` to initiate the browser redirect. The AS verifies the Request Object and processes the pushed request according to the agreed profile.

Example flow:

```text
Client
  1. Build Request Object JWT (signed, optionally encrypted)
  2. POST PAR endpoint: client_id + request=<signed-request-object>
Authorization Server
  3. Verify client and Request Object
  4. Store authorization request, return request_uri + expires_in
Browser
  5. GET authorization endpoint?client_id=...&request_uri=...
Authorization Server
  6. Load pushed request, verify, and display login/consent
```

Not every system mandates both. If an AS supports only PAR, use PAR per contract; if it supports JAR without PAR, Request Objects can be sent via the supported JAR method. If policy requires signed request objects, the client must never drop signatures on key or algorithm errors.

## 7. JARM: Protecting Authorization Responses

JWT-Secured Authorization Response Mode (JARM) is an OpenID Foundation specification, not an IETF RFC. JARM allows the Authorization Server to wrap authorization response parameters inside a signed and optionally encrypted JWT, rather than returning separate `code`/`state`/`error` parameters as ordinary query/form fields.

The client receives a response JWT parameter according to the response mode supported by the provider. The client must verify signature, issuer, audience, expiration, state, and JARM conditions before using the authorization code or error inside.

JARM is useful when:

- Stronger integrity and authenticity are needed for the authorization response.
- Multiple Authorization Servers exist and responses need verifiable origin.
- Front-channel tampering risks on response parameters must be reduced.
- Responses containing sensitive information need encryption per a supported profile.

JARM does not replace the ID token. A JARM response proves the authorization response was issued by the AS per the JARM profile; the ID token still must be verified per OIDC when the client performs user authentication.

### JARM Prerequisites

- The OP/AS supports JARM response modes and client registration enables the exact mode.
- Both sides agree on signing algorithms and, if used, response encryption.
- The client has the right public verification keys/metadata to verify the response JWT.
- The client validates `iss`, `aud`, `exp`, `state`, and response parameters per the JARM specification.
- Never accept expired JWT responses, wrong audience, wrong issuer, or responses not bound to a pending authorization transaction.
- Never decode the JWT and use the code before verifying signature and claims.

## 8. Issuer Identification and Preventing Authorization Server Mix-Up

When a client works with multiple Authorization Servers, a response can be misrouted to the wrong client or issuer context. RFC 9207 defines the `iss` parameter in the authorization response so the client can verify which Authorization Server produced the response.

The client should:

1. Bind the authorization transaction to the selected issuer before redirecting.
2. Store the expected issuer alongside `state`, PKCE verifier, redirect URI, and nonce.
3. Receive `iss` in the response if supported/configured per RFC 9207.
4. Perform an exact comparison of the returned issuer against the selected issuer; never use approximate hostname matching.
5. Reject the response if issuer mismatches or is missing when required by profile.
6. Exchange the code at the token endpoint belonging to that exact issuer.

If using JARM, the client must follow how issuer is represented and verified in the JARM profile, while avoiding conflicting checks between the issuer in the JWT and the stored transaction. Issuer identification complements state/PKCE; it does not replace those mechanisms.

## 9. RAR: Structured Fine-Grained Permissions

Rich Authorization Requests (RAR, RFC 9396) extends the authorization request with the `authorization_details` parameter, allowing the client to describe structured permissions tied more closely to business context than a string scope.

Example of a payment client requesting permission to execute a transaction with action type, account, and limit details:

```json
{
  "authorization_details": [
    {
      "type": "payment_initiation",
      "instructedAmount": {
        "currency": "VND",
        "amount": "2500000"
      },
      "creditorName": "Example Supplier",
      "creditorAccount": {
        "iban": "<account-reference>"
      }
    }
  ]
}
```

This is an illustrative example; exact `type` and schemas must be published by the resource/provider. RAR lets users and the AS review permissions in business terms, such as a specific payment, rather than just a coarse scope like `payments.write`.

RAR does not protect request integrity by itself. If request integrity is needed, combine with JAR; if keeping requests out of the front-channel is needed, add PAR. The Resource Server still must check access tokens and permissions on the actual transaction. Never treat a client-submitted `authorization_details` as proof of user approval without verifying the grant/response per profile.

## 10. DPoP and mTLS: Protecting Token Usage

JAR, PAR, and JARM primarily protect authorization request/response exchanges. DPoP and mTLS solve a different stage: reducing the risk of a bearer token being replayed by an actor that stole only the token string.

### DPoP

DPoP (RFC 9449) uses a client-managed public/private key pair. The client creates a DPoP proof JWT for requests to the token endpoint or Resource Server. The issued access token can be bound to the public key thumbprint (typically via the `cnf.jkt` confirmation claim). When calling an API, the client sends the access token alongside a DPoP proof; the Resource Server verifies proof, HTTP method, URI, timestamp, proof ID, and token binding per RFC.

DPoP requires:

- Both AS and Resource Server support DPoP per profile.
- The client generates/stores private keys securely and uses accepted algorithms.
- The client handles nonces if required by the server.
- The Resource Server validates `ath`, `htm`, `htu`, `iat`, `jti`, and key binding per RFC 9449.
- Never reuse an old DPoP proof for a different request or replay after expiration.

DPoP mitigates token replay when a token is stolen in isolation, but it does not stop XSS executing inside the browser from calling APIs through the application or using keys/proof operations provided by the app.

### mTLS

mTLS (RFC 8705) authenticates clients with TLS certificates and can bind access tokens to certificates. With certificate-bound tokens, the Resource Server matches the certificate thumbprint in the TLS connection against the token's confirmation claim. mTLS fits backends, workloads, or environments with PKI management; terminating TLS at a proxy requires explicit trust boundaries.

Do not confuse two cases:

- Client uses mTLS to authenticate at the token endpoint, yet the AS issues a standard bearer token.
- AS issues a certificate-bound token and the Resource Server enforces verification of the matching certificate.

Only the second case binds the token to the certificate at the API. DPoP and mTLS are distinct sender-constraining options; choose based on client, AS, Resource Server, and infrastructure capabilities.

## 11. Common Combination Patterns

| Scenario | Sensible Combination | Rationale |
|---|---|---|
| Public SPA client, typical API | Authorization Code + PKCE, state, nonce; PAR if AS requires/supports | PKCE protects code; PAR reduces browser parameters when needed. Never embed client secrets. |
| Web backend/BFF, requests with many sensitive parameters | JAR + PAR + Authorization Code + PKCE | JAR protects request object; PAR minimizes front-channel exposure; PKCE still binds code. |
| Client connecting to multiple Authorization Servers | State + PKCE + issuer identification; JARM if supported | Mitigates mix-up and protects authorization responses. |
| Payments requiring per-transaction consent | RAR + JAR/PAR; JARM if response protection needed | RAR describes fine-grained transactions/permissions; JAR/PAR protect request delivery. |
| Backend calling APIs with token replay risk | mTLS-bound access token or DPoP | Binds tokens to keys/certificates at the Resource Server. |
| Mobile/native app | Authorization Code + PKCE via external user-agent; PAR/JAR if provider supports | Protects code and request; never embed secrets in binaries. |
| System requiring both request and response integrity | JAR + PAR + JARM + state/PKCE/issuer checks | Protects different stages; requires verifying compatibility and key lifecycle. |

Do not enable every extension under the belief that "more is always safer". Each extension adds endpoints, keys, metadata, state, algorithms, and failure modes. Select based on threat model, regulatory/business requirements, provider capabilities, and operational cost.

## 12. End-to-End Example: BFF Using JAR + PAR + JARM

Suppose a BFF needs to initiate OIDC login and request permission to read financial data:

1. The BFF generates `state`, `nonce`, and PKCE verifier and challenge.
2. The BFF constructs a Request Object containing `client_id`, issuer/audience, redirect URI, response type, scope, state, nonce, PKCE challenge, and lifetime; signs it with its registered private key.
3. The BFF sends the Request Object to the PAR endpoint over HTTPS, authenticating the client per registration.
4. The AS verifies client and Request Object, stores the request, and returns `request_uri` and `expires_in`.
5. The BFF redirects the browser to the authorization endpoint using `client_id` and `request_uri`.
6. The AS loads the pushed request, checks policy, and presents login/consent.
7. The AS redirects the browser back to the callback with a JARM response JWT per the agreed response mode.
8. The BFF verifies signature, issuer, audience, expiration, state, and response parameters; if RFC 9207 issuer is present, matches issuer with the transaction.
9. The BFF exchanges the authorization code at the token endpoint with PKCE verifier and client authentication.
10. The BFF verifies the ID token per OIDC, stores tokens server-side, and establishes a new browser session.
11. The BFF calls APIs using the access token; if using DPoP or mTLS-bound tokens, the BFF applies corresponding proof/certificate binding.

```mermaid
sequenceDiagram
    participant BFF as BFF client
    participant AS as Authorization Server
    participant Browser as Browser
    participant API as Resource Server
    BFF->>BFF: state + nonce + PKCE verifier/challenge
    BFF->>BFF: Build and sign JAR Request Object
    BFF->>AS: PAR request + Request Object
    AS->>AS: Verify client/JAR, store request
    AS-->>BFF: request_uri + expires_in
    BFF->>Browser: Redirect authorization endpoint + request_uri
    Browser->>AS: Authorization request
    AS->>Browser: Login/consent
    AS-->>Browser: Redirect callback with JARM response
    Browser->>BFF: Callback
    BFF->>BFF: Verify JARM, state, and issuer
    BFF->>AS: Token request + code_verifier + client auth
    AS-->>BFF: Access token + ID token
    BFF->>BFF: Verify ID token and store tokens
    BFF->>API: API request + access token (+ DPoP/mTLS if configured)
    API-->>BFF: API response
```

This example holds only when the AS supports JAR, PAR, and JARM for the registered client; the token endpoint and Resource Server must support the sender-constraining method if the BFF uses DPoP/mTLS-bound tokens.

## 13. When Should an Extension Not Be Combined?

- Skip JAR if requests are simple, there is no requirement to sign/encrypt requests, and the provider does not support it; still use PKCE/state/nonce per flow.
- Skip PAR if requests are small, the provider does not support it, and there is no mandatory policy; never arbitrarily drop PAR when required by the AS.
- Skip JARM if response protection is outside the threat model and unsupported by the provider; still verify response/state per OAuth/OIDC.
- Skip RAR if scopes/API permissions sufficiently express permissions and per-transaction authorization details are unnecessary.
- Avoid DPoP if the client/AS/Resource Server cannot manage proofs/keys/nonces correctly; never send DPoP headers without actual token binding.
- Avoid mTLS-bound tokens if TLS termination and certificate propagation cannot guarantee the Resource Server sees the exact authenticated certificate.

Not using an extension does not mean skipping baseline security. Authorization Code + PKCE, exact redirect URIs, state, nonce when using OIDC, token verification, and API permission checks must still be performed per the corresponding flow/profile.

## 14. Do Not Downgrade When Mandatory Extensions Fail

A dangerous implementation bug is trying an extension first, then silently falling back to a weaker request/response when an endpoint or signature fails without policy approval. For example:

- PAR fails, so the client sends all authorization parameters in the query string.
- JAR signature is invalid, so the server ignores the Request Object and uses plain parameters.
- JARM validation fails, so the client reads `code` from an unprotected query parameter.
- DPoP proof is rejected, so the client resends the same access token as a bearer token.
- mTLS handshake fails, so the client switches to a client secret or bearer token outside registration.

If an extension is required by policy/registration, errors must cause the transaction to fail securely. Fallbacks are permitted only when explicitly defined in the profile, client registration, threat model, and testing; never decide them ad hoc at runtime.

### Distinguishing Transient Errors from Security Errors

| Scenario | Behavior |
|---|---|
| PAR endpoint temporarily unavailable | Abort transaction or perform bounded retry per policy; never send weaker requests if PAR is mandatory. |
| Invalid JAR signature/issuer/audience | Reject request; never fall back to unsigned request parameters. |
| `request_uri` expired | Create a new transaction and new PAR request; never reuse the old URI. |
| Wrong JARM signature/issuer/audience/state | Reject response; never use an authorization code inside an unverified JWT. |
| Invalid DPoP nonce/proof | Handle nonce/retry per RFC/provider; never drop the sender constraint. |
| Certificate mismatch/revoked | Reject authentication; never switch to another credential unless permitted by registration/policy. |

## 15. Key, Algorithm, and Replay Management

Extensions relying on JWTs or proof-of-possession increase key management responsibilities.

- Use algorithms supported by standards and the provider; configure allowlists instead of accepting token-chosen algorithms.
- Never allow `alg=none`; verify actual algorithms match client/issuer configuration.
- Separate signing keys from encryption keys when required by profile; restrict key usage per key.
- Publish/register public keys via JWKS or trusted certificate registration mechanisms.
- Rotate keys with a reasonable overlap window; never delete old keys before valid tokens/requests expire.
- Verify `iss`, `aud`, `exp`, `iat`, `jti`, and transaction binding per JWT type; never share one generic validator across JAR, JARM, ID tokens, and access tokens if semantics differ.
- Mitigate replay via short lifetimes, `jti`/nonce tracking, and one-time request URIs per profile.
- Synchronize system clocks; bound clock skew per policy without opening overly wide time windows.
- Never log sensitive JWT requests/responses, replayable DPoP proofs, or tokens.

A valid signature proves only that a JWT was signed by the corresponding key; it does not prove the right issuer, audience, token type, transaction, or lifetime. Each extension requires validating claims per its exact specification.

## 16. Compatibility Testing Matrix

Do not test extensions only in isolation. Test the exact combinations your product actually uses.

| Combination | What to Verify |
|---|---|
| JAR alone | AS verifies signature/encryption, client binding, audience, expiration, and replay. |
| PAR alone | PAR endpoint is advertised, client is allowed to push, request URI matches client and expires properly. |
| JAR + PAR | AS accepts Request Object at PAR endpoint, validates properly, and browser uses only request URI. |
| JARM + RFC 9207 issuer | Issuer/transaction match properly; client rejects responses from other AS instances. |
| PAR + JARM | Request is pushed and response JWT is verified; callback parser does not misread plain parameters. |
| RAR + JAR/PAR | Authorization details preserve structure, receive proper consent, and attach to grants/tokens per provider contract. |
| DPoP + refresh token rotation | Refresh proofs and token bindings work; concurrent refreshes/reuse are handled. |
| mTLS + certificate-bound token | Token `cnf` matches certificate at the Resource Server, including through proxies/TLS termination. |
| JAR + PAR + JARM + DPoP | Request, response, token issuance, and API proofs are verified independently; no key/issuer/audience confusion across JWTs. |
| Mandatory extension missing or failing | Client fails closed; no silent downgrades. |

Additionally test browser history, reverse proxies, load balancers, CDNs, mobile external user-agents, clock skew, key rotation, request replay, retries, and log redaction. Every staging/production environment must have its own matching metadata and client registration; never share keys or redirect URIs across environments.

## 17. Example Extension Decision Table

| Threat Model Question | Mechanism to Consider |
|---|---|
| Can authorization requests be tampered with or need client origin proof? | JAR. |
| Are request parameters sensitive or too large to pass through the browser? | PAR; combine with JAR if request integrity is needed. |
| Does the authorization response need signature/encryption protection? | JARM. |
| Does the client connect to multiple AS instances and need to identify response issuer accurately? | RFC 9207 issuer identification alongside state/PKCE. |
| Do permissions need to be bound to a specific transaction/resource rather than just scopes? | RAR. |
| Is an access token at risk of theft and replay from another client? | DPoP or mTLS certificate-bound tokens. |
| Does the workload have PKI and need TLS-layer client authentication? | mTLS client authentication; evaluate certificate-bound tokens separately. |
| Can a browser SPA not keep secrets? | Public client + Authorization Code + PKCE; consider BFF; never embed keys/secrets. |

## 18. Common Implementation Mistakes

- **Treating PAR and JAR as the same mechanism:** PAR pushes requests to the AS; JAR protects request objects with JWTs. They complement each other.
- **Thinking PAR signs requests automatically:** PAR does not create a Request Object signature; use JAR when request integrity/authenticity is required.
- **Thinking JAR eliminates front-channel exposure:** if the Request Object is sent in the URL, it still passes through the browser; combine with PAR when appropriate.
- **Treating JARM as an ID token:** JARM protects the authorization response; ID tokens have their own purpose and validation.
- **Treating RAR as a permission signature:** `authorization_details` describes permissions; request/response/token validation and API enforcement are still required.
- **Enabling DPoP without API proof verification:** token binding is ineffective if the Resource Server only checks the bearer string.
- **Using mTLS while issuing ordinary bearer tokens:** authenticating clients at the token endpoint does not automatically bind tokens.
- **Validating only the JWT signature:** omitting issuer, audience, expiration, token type, state, and transaction binding checks.
- **Using one JWT validator for all extensions:** JAR, JARM, ID tokens, DPoP proofs, and access tokens have different semantics.
- **Falling back when mandatory extensions fail:** creates a downgrade path attackers can exploit.
- **Not testing through proxies:** certificates, DPoP headers, or callback parameters can be stripped/altered by intermediary infrastructure.
- **Embedding private keys in SPAs:** users can extract keys; SPAs are public clients.

## 19. Implementation Checklist

- [ ] Threat model clearly identifies needed extensions and which stage each protects.
- [ ] AS metadata/registration confirms endpoints, response modes, algorithms, and client permissions.
- [ ] Client type and authentication method are appropriate; no secrets embedded in public clients.
- [ ] JAR Request Objects are signed/encrypted and verified for `iss`, `aud`, `exp`, `jti`, and client binding.
- [ ] PAR endpoint, `request_uri`, and `expires_in` are handled properly; expired URIs are never reused.
- [ ] JARM responses are verified for signature, issuer, audience, expiration, state, and transaction binding.
- [ ] RFC 9207 issuer is matched against the selected AS when supported/required by profile.
- [ ] RAR `authorization_details` are schema-validated, consented, and enforced at the API.
- [ ] DPoP proofs or mTLS certificate bindings are verified by the Resource Server, not just the token endpoint.
- [ ] PKCE, state, nonce, and redirect URI validation remain enforced per flow.
- [ ] Key rotation, revocation, replay detection, clock policies, and log redaction are in place.
- [ ] Failures in mandatory extensions fail closed; no silent downgrades.
- [ ] Individual extensions and real-world combinations are tested across browsers/proxies/mobile/APIs.

## 20. Takeaways

OAuth/OIDC extensions protect distinct parts of a transaction. JAR signs/encrypts authorization requests; PAR pushes requests to the Authorization Server to reduce data traversing the browser; combine JAR + PAR when both request integrity and reduced front-channel exposure are needed. JARM protects authorization responses; RFC 9207 identifies the response issuer. RAR expresses business-level fine-grained permissions. DPoP and mTLS bind access token usage to keys/certificates at the Resource Server. Before combining extensions, confirm that the AS, client, Resource Server, metadata, registration, algorithms, key lifecycle, and libraries all support them. PKCE, state, nonce, redirect URI validation, and token validation remain the baseline. Never treat extensions as interchangeable, never enable all of them mechanically, and never downgrade to weaker mechanisms when mandatory extensions fail.

## Standards References

- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9101 — *The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)*.
- RFC 9126 — *OAuth 2.0 Pushed Authorization Requests (PAR)*.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9396 — *OAuth 2.0 Rich Authorization Requests (RAR)*.
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Foundation — *JWT Secured Authorization Response Mode for OAuth 2.0 (JARM)*.
- OpenID Connect Core 1.0 — Authorization Request, ID Token, and Authentication Result Verification.
