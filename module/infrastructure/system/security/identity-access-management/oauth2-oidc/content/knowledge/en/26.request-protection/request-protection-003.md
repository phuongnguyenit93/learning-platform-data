# JWT-Secured Authorization Response Mode

In the OAuth 2.0 Authorization Code Flow, the authorization server (AS) typically returns the authorization response through the browser to the client's redirect URI. The response may contain an authorization code or error information, along with `state` if the client sent that parameter. Because the response passes through the user-agent, it can be subject to parameter injection, data tampering, issuer confusion, or response replay if the client and AS do not perform thorough validation.

**JWT-Secured Authorization Response Mode (JARM)** protects the authorization response by encapsulating the response in a JWT issued and signed by the AS. Depending on configuration, the AS may also encrypt the JWT for the client to protect payload confidentiality. The client receives the `response` parameter, verifies the JWT against the metadata and keys of the right AS, validates the claims along with `state`, and only then processes the authorization code or error.

JARM adds integrity and origin authenticity to the authorization response. It does not replace PKCE, redirect URI validation, client authentication at the token endpoint, OIDC nonce, or authorization policy. These mechanisms address different risks and must be properly combined in web, mobile, and service applications.

## 1. Problems with Traditional Authorization Responses

In a standard flow, the AS may redirect the browser back to the client with individual parameters:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

The client must process parameters arriving from the front-channel. If validation is weak, the system can encounter:

- **Parameter injection/tampering:** `code`, `state`, `error`, or issuer parameters are injected, modified, or mixed across responses.
- **Authorization response mix-up:** the client confuses a response from one AS with a response from another issuer, especially when supporting multiple issuers.
- **Response replay:** an old response is re-submitted in an inappropriate context.
- **Inconsistent handling bugs:** success responses and error responses follow different code paths, leading to missed checks.
- **Front-channel data leakage:** parameters may appear in URLs, browser history, referrers, or logs if not carefully configured.

`state`, PKCE, exact redirect URI matching, and issuer checks already reduce many risks. JARM adds a response-level layer of protection: instead of trusting individual loose parameters, the client verifies a JWT signed by the AS containing the response content.

## 2. What Is JARM?

JARM is a response mode for OAuth 2.0 in which the AS returns the authorization response as a JWT. The JWT can be signed with JSON Web Signature (JWS); some profiles also allow encryption with JSON Web Encryption (JWE) using registered and agreed algorithms.

Instead of receiving `code`, `state`, or `error` directly as separate parameters, the client receives a single `response` parameter containing the JWT:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?response=<signed-jwt-authorization-response>
```

The client must verify the response JWT before using the claims inside. A JWT that merely parses or has valid structure is not enough to trust; signature, issuer, audience, expiration, and transaction bindings must all be checked.

JARM can protect both authorization success responses and error responses. This allows the client to apply the same integrity verification procedure before deciding to exchange a code or display an error.

## 3. What Does a JARM Response Contain?

An authorization response JWT typically carries claims identifying the issuer, the receiving client, the expiration, and the OAuth response content.

| Claim | Role | Client Validation |
| --- | --- | --- |
| `iss` | Issuer that issued the response JWT. | Must exactly match the AS/OP being used in the transaction. |
| `aud` | Client or recipient of the response. | Must include the current client's `client_id` per the registered profile. |
| `exp` | Expiration time of the response JWT. | Reject expired responses; apply a small, bounded clock skew. |
| `iat` | Time the response JWT was issued. | Verify a reasonable timestamp and ensure the response is not too old. |
| `jti` | Unique identifier of the JWT. | Can be stored in a replay cache to reject already-processed responses. |
| `state` | Correlation value sent by the client in the authorization request. | Match exactly against the pending state and consume once. |
| `code` | Authorization code in a success response. | Exchange the code only after all JARM validation succeeds. |
| `error` | Error code in an error response. | Handle as an error only after the response JWT is verified. |
| `error_description`, `error_uri` | Additional error information if present. | Treat as untrusted data for display; do not render arbitrary HTML or auto-open URLs. |

A success response typically has `code`; an error response typically has `error`. The client should not accept a JWT containing both success and error fields in an ambiguous manner. Valid structure must conform to the JARM profile agreed upon by the AS and client.

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "response-unique-91c2",
  "state": "random-state-from-client",
  "code": "authorization-code-value"
}
```

The values above are sample data only. The authorization code remains a temporary credential and must be protected just as in a normal Authorization Code flow.

## 4. Signing and Encrypting Authorization Responses

### Signing with JWS

A JWS signature allows the client to verify that the response JWT was issued by the holder of the corresponding signing key and was not modified after signing. The client fetches public keys from the trusted issuer's JWKS, selects the key by `kid`, and verifies the signature with an allowed algorithm.

The signature provides:

- **Integrity:** detects tampering with response content.
- **Authenticity:** verifies the response was signed by the AS holding the trusted private key.
- **Issuer binding:** combines `iss` and `aud` to bind the response to the correct AS and client.

Signing does not hide the JWT contents. If the response is sent in the query string, anyone observing the URL can still read the compact JWS. Therefore, URLs, logs, browser history, and referrers must still be protected according to the response mode.

### Encrypting with JWE

If supported by configuration, the AS can encrypt the response for the client using the client's registered public key. The client uses its corresponding private key to decrypt. Encryption protects confidentiality of the response content on the front-channel; it does not replace a signature proving origin authenticity.

When using nested JWTs, the profile and configuration must explicitly define signing/encryption order, JWE/JWS algorithms, keys, and verification procedure. The client must strictly follow the registered configuration and not arbitrarily try multiple algorithms until one succeeds.

### Algorithm Selection Rules

- Only accept signing algorithms configured and permitted by metadata/registration.
- Reject `alg: none` and algorithms outside the allowlist.
- Do not confuse the OP's signing key with the client's public encryption key.
- Do not trust `jku`, `x5u`, or key URLs supplied inside an unverified JWT; only fetch keys from metadata/JWKS tied to the trusted issuer.
- Check whether `kid`, `kty`, `use`, `key_ops`, and algorithm match the intended purpose.
- Maintain a key rotation and JWKS refresh process so clients receive new keys without accepting arbitrary key sources.

## 5. JARM Response Modes

JARM uses `response_mode` to specify how the JWT response is delivered back to the client. Common variants use the `.jwt` suffix:

| Response mode | How the response is delivered | Notes |
| --- | --- | --- |
| `query.jwt` | The JWT is placed in the `response` query parameter of the redirect URI. | The URL may appear in browser history and logs; avoid logging queries and control referrers. |
| `fragment.jwt` | The JWT is placed in the URL fragment. | Fragments are not sent in HTTP requests to the callback server; browser apps must handle carefully client-side. |
| `form_post.jwt` | The browser sends a form POST to the redirect URI with `response` in the body. | Reduces placing the response in the URL; requires handling POST callbacks and cookies/CSRF per architecture. |
| `jwt` | General JWT response mode if supported by the AS/profile. | Specific transport depends on AS metadata and agreement. |

Not every AS supports every response mode. The client needs to check support in documentation/metadata and register the proper configuration. Do not arbitrarily send a response mode simply because the name looks plausible.

The response mode does not change the purpose of the authorization code flow. The client still receives the response, verifies JARM, and exchanges the code at the token endpoint. Choosing `form_post.jwt` can reduce sensitive data appearing in URLs, but it does not eliminate the need to protect bodies, logs, browsers, and callback endpoints.

## 6. Authorization Code Flow Combining JARM and PKCE

JARM is commonly combined with the Authorization Code Flow and PKCE. The client generates unique values for each transaction:

- `state`: links the response to the authorization request and helps prevent CSRF.
- `nonce`: binds the ID Token to the OIDC authentication request if OIDC is requested.
- `code_verifier`: temporary secret used in PKCE.
- `code_challenge`: value derived from the verifier, typically using `S256`.

Overview flow:

```mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    U->>C: Initiate login/authorization
    C->>C: Generate state, nonce, and PKCE verifier/challenge
    C->>AS: Authorization request + response_mode=...jwt + challenge
    AS->>U: Authentication and consent per policy
    U->>AS: Complete authentication/authorization
    AS->>AS: Build and sign authorization response JWT
    AS-->>C: Redirect with response=<JARM JWT>
    C->>C: Verify JWS/JWE, iss, aud, exp, iat, jti, state
    C->>AS: Token request + code + code_verifier
    AS->>AS: Verify code, client, redirect_uri, and PKCE
    AS-->>C: Token response
    C->>C: Verify ID Token if using OIDC
```

Client steps:

1. Generate random state, nonce if using OIDC, and a PKCE verifier with sufficient entropy.
2. Store the pending transaction in the browser/session or a secure transaction handle.
3. Send the authorization request with the registered JARM `response_mode`.
4. Receive the `response` JWT at the callback according to the chosen mode.
5. If the response is encrypted, decrypt using the client's private key per configuration; then verify the signature per profile.
6. Validate issuer, audience, timestamps, `jti`, state, and success/error structure.
7. If `code` is present, exchange the code at the token endpoint along with `code_verifier` and the right redirect URI.
8. If using OIDC, verify the ID Token separately, including signature, issuer, audience, expiration, and nonce.

If any JARM validation step fails, the client must abort the transaction and must not send the code to the token endpoint.

## 7. JARM Does Not Replace `state`, PKCE, or `nonce`

JARM protects the integrity of the authorization response, while each mechanism retains its own responsibility:

| Mechanism | Primary Protection | Does Not Replace |
| --- | --- | --- |
| JARM | Integrity, origin, and audience binding of the authorization response. | PKCE, redirect URI validation, client authentication, OIDC ID Token checks. |
| `state` | Links the response to the client-initiated request and mitigates CSRF/mix-up by design. | JARM signature or PKCE. |
| PKCE | Binds the authorization code to the client holding `code_verifier`, reducing code interception risk. | Response issuer/audience verification. |
| OIDC `nonce` | Binds the ID Token to the authentication request and prevents ID Token replay/mix-up per flow. | State or PKCE. |
| Redirect URI validation | Ensures the AS only returns the response to a registered endpoint. | JARM signature or token validation. |

Even when JARM signs `state` inside the JWT, the client must still match that value against the pending state in the local transaction. Otherwise, a response with a valid signature could be attached to the wrong browser transaction.

Similarly, `nonce` belongs inside the OIDC ID Token and does not replace state in the authorization response. The client must verify nonce in the ID Token after exchanging the code.

## 8. Ordered JARM Response Verification

A verification procedure can be implemented in the following order:

1. **Select expected issuer:** identify the AS from the stored transaction; do not take the issuer from an unverified response as the sole source of trust.
2. **Select metadata and JWKS:** use metadata/JWKS tied to that issuer; do not fetch keys from arbitrary URLs in the JWT.
3. **Check format:** the response must match the expected JWT/JWE type and profile-supported structure.
4. **Decrypt JWE if applicable:** use only the registered private key and algorithm; verify nested JWT structure per profile.
5. **Verify signature:** check JWS using the algorithm allowlist and appropriate public key.
6. **Check `iss`:** issuer exactly matches the transaction's issuer.
7. **Check `aud`:** audience contains the current application's client ID.
8. **Check time:** `exp` is still valid; `iat` is not unreasonably in the future and the response is not too old.
9. **Prevent replay:** verify `jti` has not already been processed; record the identifier once the response is valid and the transaction is consumed.
10. **Check `state`:** value must match the pending transaction, be unexpired, and be unused.
11. **Check content:** success response has a valid code; error response has a valid error; reject ambiguous structures.
12. **Continue flow:** only after all checks pass, exchange the code or display the error.

The `jti` cache should be scoped by issuer/client and an appropriate TTL. Storing `jti` globally without scoping by issuer can cause collisions across AS instances; failing to store it or lacking one-time transaction semantics allows replayed responses to be reprocessed.

## 9. Handling Error Responses

JARM can also encapsulate errors such as `access_denied`, `login_required`, or `temporarily_unavailable` in the JWT. The client should only display or handle the error after verifying the response JWT.

Illustrative error payload:

```json
{
  "iss": "https://identity.example.com",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "error-response-7c2a",
  "state": "random-state-from-client",
  "error": "access_denied",
  "error_description": "The user did not approve the request"
}
```

The client needs to:

- Verify signature, issuer, audience, expiration, jti, and state just like a success response.
- Not process an external `error` parameter outside the JWT if the profile requires JARM-protected responses.
- Not treat `error_description` as safe HTML; escape it before rendering.
- Not automatically open `error_uri` without a domain and safe-navigation policy.
- Clear the transaction and PKCE/nonce/state values after handling completes.

An error response that fails signature or state validation must be treated as an untrusted response, not a valid login error.

## 10. Protecting the Callback and Preventing Response Mixing

JARM responses still traverse the browser or user-agent. The callback endpoint needs tight configuration:

- Accept only registered response modes and HTTP methods.
- For `form_post.jwt`, validate content type, body size, and appropriate cookie/CSRF policies.
- For query mode, avoid recording query strings in access logs, proxy logs, or analytics.
- Do not simultaneously accept JARM `response` alongside loose parameters `code`, `error`, `state` if the profile requires processing only the JWT response; reject ambiguous requests.
- Bind the transaction to the proper browser/session or correlation handle.
- Delete the transaction after processing; do not allow callbacks to be reused.
- Control post-callback redirects and do not forward queries/bodies containing the response to other pages.

For clients supporting multiple issuers, each transaction must store the expected issuer and corresponding client configuration. JARM `iss` must match that transaction's issuer. Never select an issuer merely by reading `iss` from an unverified JWT and fetching keys from an arbitrary address.

## 11. JARM and Authorization Response Mix-Up

In an application supporting multiple AS instances, a response from AS A could be mixed into a pending transaction for AS B if the client does not bind the transaction to the issuer. JARM helps by carrying a signature plus `iss` and `aud`, allowing the client to verify origin and recipient.

The client still needs to:

- Store the expected issuer, authorization endpoint, and key configuration with the transaction.
- Verify the signature using the expected issuer's keys.
- Match `iss` in the JWT against the stored issuer.
- Match `aud` against the exact client ID.
- Verify that state and PKCE verifier belong to the same transaction.
- Never exchange the code at a token endpoint belonging to an issuer different from the one that initiated the authorization request.

JARM cannot save a client if the client picks the wrong issuer/JWKS up front or skips checking the issuer after signature verification. Trust boundaries begin with governed issuer configuration and metadata.

## 12. JARM and Other OAuth/OIDC Protections

JARM is typically used in architectures requiring strong authorization response protection, such as financial systems or advanced OpenID Connect profiles. It works alongside several other mechanisms:

| Mechanism | Part of Flow Protected |
| --- | --- |
| PAR (Pushed Authorization Requests) | Sends authorization parameters directly from client to AS over the back-channel, reducing sensitive data in browser requests and binding the request. |
| JAR (JWT-Secured Authorization Request) | Encapsulates the authorization request in a signed and/or encrypted JWT. |
| JARM | Encapsulates the authorization response in a signed and optionally encrypted JWT. |
| PKCE | Binds the authorization code to the client holding the verifier. |
| mTLS/DPoP | Binds tokens to the client/key to mitigate bearer token replay. |
| OIDC nonce | Binds the ID Token to the authentication request. |

JAR protects the request direction from client to AS; JARM protects the response direction from AS to client. PAR is a method of delivering the request over a direct channel. These mechanisms can be used together in supporting profiles, but one mechanism must never be assumed to automatically enable or replace another.

## 13. Key Operations and Metadata

JARM depends on the client and AS managing keys, algorithms, and metadata consistently.

The AS typically advertises authorization response signing/encryption capabilities in metadata or configuration docs. The client registers algorithms and encryption keys per mechanisms the AS supports. Specific metadata/client registration field names must come from the JARM profile and the provider being implemented; do not guess field names or force an algorithm not supported by both parties.

Key management practices:

- Keep the AS private signing key in a KMS/HSM or equivalent protected system.
- Clients must only use public keys from the trusted JWKS of the right issuer to verify signatures.
- If the AS encrypts responses for the client, the client protects its private decryption key in secure storage.
- Use `kid` for key selection and plan rotation with an overlap period.
- Never allow a response to be verified using another issuer's key.
- When a key is compromised, update trust/JWKS, revoke related configuration, and evaluate any responses still within lifetime.
- Monitor signature errors, missing `kid`, expired responses, and issuer/audience mismatches.

Never disable signature verification merely to work around temporary JWKS errors. When a response cannot be verified, the transaction must fail securely and can be re-initiated once the system recovers.

## 14. Protecting Response Data on the Front-Channel

JARM protects integrity and can protect confidentiality if JWE is used, yet how the response is transported still needs secure design.

- Use HTTPS for redirect URIs and related endpoints.
- Do not log the `response` JWT, authorization code, or ID Token in logs, traces, analytics, and crash reports.
- Configure an appropriate `Referrer-Policy` on the callback and pages containing sensitive data.
- Avoid loading third-party resources before processing and remove the response from the URL/navigation history where the application permits.
- Choose a response mode suitable for the threat model; `form_post.jwt` can avoid placing the response in the query string.
- If using JWE, signatures must still be verified per profile; encryption alone does not prove origin.
- Keep response JWT and authorization code lifetimes short.

Do not treat JARM as protection against all forms of leakage. If query URLs are logged, signing does not make JWS contents secret. If a response is JWE-encrypted, metadata and timing can still reveal some information about the transaction.

## 15. Example: Web Application Using JARM

A web application `web-client-42` uses the OIDC Authorization Code Flow with AS `https://identity.example.com` and requires JARM.

1. The client generates `state`, `nonce`, and PKCE verifier and challenge.
2. The client sends the authorization request with `response_type=code`, `scope=openid profile`, `code_challenge`, and the registered JARM response mode.
3. The OP authenticates the user and handles consent.
4. The OP builds a JWT response with `iss`, `aud`, `iat`, `exp`, `jti`, `state`, and `code`, then signs it with the OP's private key.
5. The OP redirects the browser to the callback with `response=<JWT>`.
6. The client uses the trusted metadata/JWKS of the issuer stored in the transaction to verify the signature and claims.
7. The client matches state, checks that jti is unused, and confirms the response has a valid code.
8. The client sends the code along with the PKCE verifier to the token endpoint of the exact same issuer.
9. The OP verifies the code, redirect URI, client, and PKCE, then returns the token response.
10. The client verifies the ID Token, including nonce, and establishes the application session.

If an attacker alters the code or state in the response JWT, the signature is no longer valid. If an attacker replays a used JWT, the client rejects it based on the consumed transaction/state and `jti` replay cache. If the response has a valid signature but `aud` is another client, the current client must also reject it.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Decoding the JWT only, without verifying the signature | Attackers can forge responses. | Verify JWS/JWE against trusted metadata and keys. |
| Not checking `iss` | A response from another AS can be accepted. | Bind the issuer to the transaction and verify exact match. |
| Not checking `aud` | A response intended for another client can be used. | Match against the current client ID. |
| Ignoring `exp`/`iat` | Old or replayed responses can be processed. | Validate timestamps and limit response age. |
| Not matching state | A response can be attached to a different transaction/browser. | Match a random, single-use state. |
| Thinking JARM replaces PKCE | Stolen authorization codes can still be exploited in some scenarios. | Continue using PKCE `S256`. |
| Using ID Token instead of JARM response | Confuses the purpose and audience of the two JWTs. | Handle JARM response and ID Token according to two separate profiles. |
| Trusting key URLs from an unverified JWT | Can fetch attacker-controlled keys. | Only use JWKS tied to the configured issuer. |
| Accepting both `response` and loose parameters | Creates ambiguity and parameter injection. | Accept only the registered response mode format. |
| Logging response JWTs or codes | Credentials and session data can leak. | Redact queries/bodies/headers and never log tokens. |
| Skipping signature check when JWKS fails | Creates a fail-open path. | Reject the transaction and restore trust/key distribution. |

## 17. JARM Deployment Checklist

- [ ] Confirm the AS supports JARM and the chosen response mode.
- [ ] Register signing and encryption algorithms per AS-supported profile.
- [ ] Retrieve metadata/JWKS from the trusted issuer and verify issuer metadata.
- [ ] Accept only `response` JWTs per the registered mode.
- [ ] Decrypt JWE if present and verify the signature per agreed configuration.
- [ ] Allowlist algorithms; reject `none` and out-of-policy algorithms.
- [ ] Verify `iss`, `aud`, `exp`, `iat`, `jti`, and success/error structure.
- [ ] Match `state` with the pending transaction and consume it once.
- [ ] Prevent response replay via transaction lifecycle and `jti` tracking.
- [ ] Exchange the authorization code only after JARM validation succeeds.
- [ ] Continue using PKCE and verifying redirect URI at token exchange.
- [ ] For OIDC, verify the ID Token and nonce separately after token exchange.
- [ ] Do not mix JARM responses with loose authorization response parameters.
- [ ] Do not log JWT responses, codes, tokens, or URLs containing sensitive data.
- [ ] Have processes for JWKS rotation, key compromise, and fail-closed behavior when verification fails.
- [ ] Test invalid signatures, wrong issuer/audience, expiration, replay, state mismatch, and error responses.

JARM protects the authorization response with a JWT signed and optionally encrypted by the AS for the client. This mechanism helps the client verify origin, integrity, audience, and lifetime of the response before using the authorization code or handling an error. When combining JARM with state, PKCE, redirect URI validation, and OIDC nonce, applications reduce the risk of response injection, mix-up, and replay in OAuth/OIDC flows.
