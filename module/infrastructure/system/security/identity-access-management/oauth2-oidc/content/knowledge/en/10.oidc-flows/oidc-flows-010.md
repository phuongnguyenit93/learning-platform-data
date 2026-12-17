# ID Token Verification Sequence Before Creating a Session

In OpenID Connect (OIDC), an **ID token** is proof issued by an OpenID Provider (OP) allowing a client to confirm that a subject was authenticated within a specific context. The client must create a login session only after verifying the ID token per OIDC rules. Successfully decoding a JWT, receiving an HTTP 200 response, or seeing a `sub` claim in the payload is not enough to trust the token.

The verification sequence must check the signature or agreed cryptographic protection, issuer, audience, expiration, nonce, and conditions tied to the original request. Only then does the client link the identity, create a new session ID, and apply session policies. If any mandatory check fails, the client must reject the authentication result and not create a session.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this step bridges OIDC authentication and OAuth 2.0 authorization: the ID token lets the client confirm login; the access token is used to call APIs; the refresh token helps obtain new tokens. Tokens serve different purposes and recipients. This lesson presents general principles for web apps, SPAs, mobile apps, and services, independent of Java, Spring, or any specific framework.

## 1. What Is an ID Token Used For?

An ID token is an OIDC security token, usually represented as a JSON Web Token (JWT). It contains claims about the issuer, subject, receiving client, and authentication event. The OIDC client uses the ID token to confirm the login outcome and establish identity within the application.

Common claims:

| Claim | Meaning | Validation or Usage |
|---|---|---|
| `iss` | Issuer that issued the ID token | Must exactly match the issuer trusted by the client and used in the transaction |
| `sub` | Subject identifier within the issuer's scope | Non-empty; used together with `iss` as the account-linking identifier key |
| `aud` | Recipients of the token | Must contain the OIDC client's `client_id` |
| `azp` | Authorized party, typically the client the token is intended for | If present, must be verified; pay special attention when `aud` has multiple values |
| `exp` | Token expiration time | Current time must be before `exp`, optionally allowing small clock skew per policy |
| `iat` | Time when the token was issued | Check for a reasonable value, not too far in the future or outside accepted bounds |
| `nonce` | Value binding the ID token to the authentication request | If the request sent a nonce, the claim must exist and match exactly |
| `auth_time` | Time when the user was authenticated | Must be checked when the client requests `max_age` or under step-up policies |
| `acr` | Authentication context/level | Use for decisions only when semantics are agreed upon with the OP |
| `amr` | Authentication methods used | Interpret per provider contract; do not infer assurance levels on your own |
| `at_hash` | Hash binding an access token to the ID token in specified cases | If present, verify per OIDC rules and the corresponding signing algorithm |

Not every ID token contains all optional claims. Clients must identify mandatory claims based on OIDC Core, the flow in use, request parameters, and application security policy.

## 2. Distinguishing ID Tokens and Access Tokens Before Verification

Both an ID token and an access token may be JWTs, yet they cannot be used interchangeably.

| Criterion | ID token | Access token |
|---|---|---|
| Purpose | Confirms authentication outcome for the OIDC client | Grants access to a resource server |
| Recipient | The client listed in `aud` | The API/resource server the token was issued for |
| Typical claims | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce` | Format-dependent; may include `iss`, `aud`, `scope`, `client_id`, `sub`, `exp` |
| Where verified | OIDC client before creating a login session | Resource server before processing an API request |
| Creates user session? | Can serve as input for client session creation after verification | Does not automatically establish a client login session |
| Calls APIs? | Never use as a bearer token to call APIs | Sent to APIs with matching audience and permissions |

A client must never take an access token and treat it as an ID token. Likewise, an API must never accept an ID token simply because its signature is valid. The token's audience and purpose must match the receiving component.

## 3. Overall Sequence: From Authorization Request to Session

In the Authorization Code Flow, the client typically receives the ID token at the token endpoint after exchanging the authorization code. Prior to that, the client generated `state`, `nonce`, and a PKCE verifier/challenge for the transaction. The client must bind the token response to the right transaction and verify the ID token before creating a session.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>C: Generate state, nonce, PKCE verifier/challenge
    C->>U: Redirect authorization request
    U->>OP: Login / consent
    OP->>U: Redirect to callback with code + state
    U->>C: Callback
    C->>C: Verify state and transaction
    C->>OP: Token request: code + code_verifier
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Verify ID token completely
    alt All checks valid
        C->>C: Link (iss, sub), generate new session ID
        C-->>U: Set session cookie / complete login
        C->>API: Call API with access token when needed
        API->>API: Verify access token and permissions
        API-->>C: API result
    else Any check fails
        C->>C: Reject token, do not create session, write sanitized log
        C-->>U: Return safe login error
    end
```

The crucial point is that the client does not create a session first and verify the token afterward. If an application creates a session based on an unverified payload, an attacker can exploit forged tokens, wrong-issuer tokens, or tokens issued for another client.

## 4. Step 1: Bind the Token Response to the Initiated Transaction

Before verifying the ID token, the client must determine which transaction the token response belongs to. In the Authorization Code Flow, the callback must be validated first:

1. Locate the pending transaction using the returned `state`.
2. Compare `state` exactly against the stored value; reject if missing or mismatched.
3. Verify the transaction is unexpired, unconsumed, and belongs to the right client/issuer.
4. Check that the callback does not contain an OAuth error; if an error is present, terminate the transaction via the error flow.
5. Use the authorization code along with the exact transaction's `code_verifier` to call the token endpoint.
6. Mark the transaction as consumed safely before allowing duplicate callbacks to process.

The AS validates the code, client, redirect URI, and PKCE. The client should not treat the code itself as final proof of authentication; the code is merely an intermediate credential to exchange for tokens.

### Inspecting the Token Response

The token endpoint may return `access_token`, `token_type`, `expires_in`, `id_token`, `refresh_token`, and `scope` depending on the flow and policy. An OIDC client must request and receive a valid ID token per the chosen flow. The client must also verify that the response is properly formatted, contains required fields, and has no unexpected data types.

If `token_type` is returned, the client handles it per the agreed value and profile; do not assume every token is bearer if the response or contract specifies otherwise. `expires_in` describes the access token's lifetime and does not replace the ID token's `exp` claim. If the token response lacks an ID token in a flow requiring one, the client must reject the login.

## 5. Step 2: Verify Signature and Key Source

An ID token is typically a JWT signed with the OP's private key. The client must verify the signature using a trusted public key, normally fetched from the JWKS URI published in verified Discovery metadata.

### Fetching Keys for the Right Issuer

- The client starts from an issuer configured or selected through a trusted process.
- Discovery metadata must have an `issuer` matching the configured issuer exactly.
- `jwks_uri` must come from verified metadata, never from an arbitrary URL in an unverified token.
- JWKS are cached per issuer; never mix keys across different providers or tenants.
- When the JWT header includes `kid`, pick the matching key from the right issuer's JWKS.
- If `kid` is missing from cache, refresh JWKS once under rate-limited/single-flight control; if no matching key is found, reject the token.

### Checking Algorithm and Key

Clients must enforce a signing algorithm allowlist matching OP configuration. Never accept an algorithm solely because the JWT header declares it. Reject the `none` algorithm and disallowed algorithm/key combinations; check key type, `use`, `key_ops`, `alg`, and key size per the profile in use.

Never use a client's HMAC secret to verify an asymmetric token or vice versa. Guard against algorithm confusion, key confusion, and fetching keys from token-supplied URLs. Vetted JWT/OIDC libraries help enforce these rules, yet trust, issuer, and algorithm configuration must still be controlled by the application.

### Handling Encrypted Tokens

OIDC may use ID tokens that are signed and/or encrypted per configuration. If the OP and client have agreed on ID token encryption, the client must decrypt with the client's private key first, and then verify the signature per registered rules. Do not treat successful decryption as proof the token came from the OP; never enable unconfigured encryption algorithms either.

## 6. Step 3: Verify Issuer (`iss`)

The `iss` claim identifies the OP that issued the ID token. The client must compare `iss` exactly against the trusted issuer bound to the authorization request. Never check only the hostname or subdomain.

For example, the following values are distinct issuers:

```text
https://id.example.org
https://id.example.org/tenant-a
https://login.example.org
```

Never strip paths, change schemes, remove trailing slashes, or normalize strings using custom rules to make two issuers look alike. If a system supports multiple OPs, each transaction must be bound to a pre-selected issuer; metadata, JWKS, token endpoints, and client registration must all correspond to that issuer.

A wrong issuer must cause the ID token to be rejected. This is a critical defense against token substitution and OAuth mix-up.

## 7. Step 4: Verify Audience (`aud`) and Authorized Party (`azp`)

`aud` identifies the intended recipients of the ID token. The client must confirm that `aud` contains its own `client_id`. An ID token issued for another application must not be accepted, even if its signature and expiration are valid.

If `aud` has multiple values, OIDC requires processing `azp` per its rules; clients should inspect `azp` if present and require it to match their `client_id` when needed. Whenever `azp` appears in any case, its value must be validated—never ignore it simply because `aud` looks valid.

Example:

```json
{
  "aud": ["learning-portal", "another-client"],
  "azp": "learning-portal"
}
```

Client `learning-portal` can proceed if other OIDC rules pass and `azp` is correct. Other clients must not use the same ID token to log in. Never accept wildcard audiences or substring matches.

## 8. Step 5: Verify Time Claims (`exp`, `iat`, `nbf`, `auth_time`)

### `exp`: Expiration

The current time must be before `exp`. If the token has expired, the client rejects it. A small clock skew may be permitted to handle clock drift across machines, yet the limit must be explicitly configured and must not overly extend token validity.

### `iat`: Issued-At Time

`iat` indicates when the token was issued. Clients should check that the claim has a reasonable value, not too far in the future and within policy-allowed token age bounds. `iat` does not replace `exp`; a token with a valid `iat` can still be expired.

### `nbf`: Not Before

If the token includes `nbf`, the client must ensure the current time has reached the validity start time, accounting for small clock skew per policy. Not all ID tokens contain this claim.

### `auth_time` and `max_age`

If the client sent `max_age` in the authentication request, the client must inspect `auth_time` in the ID token and confirm the authentication timestamp is recent enough. If not satisfied, the client must not treat an old session as fresh authentication. This is crucial for step-up or sensitive operations.

Servers must synchronize clocks using a trusted time source. Large clock drift can cause valid tokens to be rejected or expired tokens to be accepted longer than intended.

## 9. Step 6: Verify Nonce and Authentication Claims

If the client sent `nonce` in the OIDC authorization request, the ID token must contain the corresponding nonce. The client compares the claim exactly with the value stored for that exact transaction. A missing nonce or mismatch is a verification failure; the client must not bypass it to proceed with login.

Nonce binds the ID token to the initial request and reduces replay/token-swap risk. It does not replace state, PKCE, signature, issuer, audience, or expiration checks.

Other claims must be interpreted per policy:

- `sub`: subject identifier; non-empty and scoped with issuer.
- `auth_time`: authentication time, required to check when the request specifies `max_age`.
- `acr`: authentication level/context; use only when client and OP agree on semantics.
- `amr`: authentication methods; do not infer MFA or assurance level solely from element names without an agreed convention.
- `at_hash`: if present, verify per OIDC rules and related algorithm to bind the access token to the ID token in applicable flows.

Do not use `email`, `name`, or profile pictures as sole proof for identifying an account. Email can change or be recycled; accounts should be linked by the `(iss, sub)` pair and identity management policy.

## 10. Complete Verification Sequence

The implementation order can be represented as follows. Some steps may be handled internally by a protocol library, yet the application must ensure all conditions are enforced.

```mermaid
flowchart TD
    A[Receive ID token from token response] --> B[Bind response to state-verified transaction]
    B --> C{Right issuer and trusted config?}
    C -- No --> X[Reject, do not create session]
    C -- Yes --> D[Parse JWT safely and select JWKS key]
    D --> E{Signature/decryption and algorithm valid?}
    E -- No --> X
    E -- Yes --> F{iss and aud/azp valid?}
    F -- No --> X
    F -- Yes --> G{exp, iat, nbf, and auth_time valid?}
    G -- No --> X
    G -- Yes --> H{nonce and mandatory claims match?}
    H -- No --> X
    H -- Yes --> I[Link identity by iss + sub]
    I --> J[Consume transaction and generate new session ID]
    J --> K[Set cookie/session and timeout policy]
    X --> L[Discard transaction data, write sanitized log, return error]
```

Do not invert this order by trusting claims before verifying the signature. A JWT parser can read a payload without verification; data read at that stage is merely self-asserted by the sender.

## 11. Creating a Session After Successful Verification

Only after every mandatory check passes does the client create a login session. A session is application state, not the ID token itself. The application may store `iss`, `sub`, login timestamp, verified authentication level, and minimal business attributes.

### Regenerating the Session ID

If the application already had a pre-login session, a new session ID must be generated after successful authentication to mitigate session fixation. Never retain a session ID supplied by the user or browser prior to authentication.

### Session Cookies for Web Apps

Session cookies should generally carry:

- `Secure`: transmitted only over HTTPS.
- `HttpOnly`: inaccessible directly to JavaScript.
- `SameSite`: select `Lax`, `Strict`, or `None` per navigation flows and cross-site needs; if `None`, `Secure` is required.
- `Path` and `Domain`: scope the cookie as narrowly as needed; avoid broad domains unless sharing across subdomains is required.

Because cookies are automatically sent by the browser, CSRF protection is still required. `HttpOnly` does not prevent XSS from performing actions on behalf of the user within an active session. Applications need CSP, output encoding, CSRF defenses, and script controls.

### Session Lifetimes and State

Enforce idle timeouts and absolute timeouts. Sessions must be revocable server-side upon user logout, account lock, assurance invalidation, or security risk events. For sensitive operations, require re-authentication or step-up rather than relying solely on an old session.

The application session does not necessarily expire at the same time as the ID token or access token. Clients must define explicit policies: the ID token establishes the session at login time; the access token governs API access lifecycles; the session cookie governs the application lifecycle. Never extend sessions indefinitely just because a refresh token remains valid.

## 12. Account Linking and Handling User Claims

After the ID token is verified, the application typically looks up or creates a local account. The stable identifier key should be the pair:

```text
(issuer, subject) = (iss, sub)
```

`sub` has meaning only within the issuer's scope. Two different issuers may assign the same `sub` string to two different people. With pairwise subjects, the same person can receive different subjects across different clients or sectors per OP configuration; applications must not assume subjects match across all clients.

Never automatically merge accounts solely because email addresses match. If a new federated identity needs to be linked to an existing account, require the user to prove control over both accounts and follow a secure linking workflow. Profile claims like email, name, and locale should be stored only when needed, with clear update and privacy policies.

If the client uses the UserInfo endpoint for additional claims, send an appropriate access token and verify that the `sub` claim in the UserInfo response matches the ID token's `sub`. Never use UserInfo as a substitute for verifying the ID token.

## 13. Handling Verification Failures

When a check fails, the client must not create a partial session or accept the remaining claims. Stop the authentication flow, discard the transaction, and return an appropriate error.

| Error | Possible Cause | Action |
|---|---|---|
| Invalid signature | Tampered token, wrong key, disallowed algorithm | Reject token; check issuer/JWKS/algorithm and log safely |
| `kid` not found | New key not yet cached or forged token using unknown `kid` | Rate-limited JWKS refresh; if still no matching key, reject |
| `iss` mismatch | Token from another provider or misconfigured issuer | Reject; never auto-add issuer to allowlist |
| `aud` missing client ID | Token issued for another application | Reject token |
| Wrong `azp` | Authorized party is not the current client | Reject and investigate flow/provider |
| Expired token or time anomaly | Stale token, clock drift, or provider issue | Reject; check clocks and lifetimes |
| Nonce missing/mismatch | Replay, swapped transaction, or misconfiguration | Reject; discard transaction and require re-login |
| `auth_time` too old | Fails `max_age`/step-up requirement | Require re-authentication via interactive flow |
| Missing ID token | Token response does not satisfy OIDC flow | Do not create session; check `openid` scope and provider config |
| UserInfo `sub` mismatch | Response does not belong to the same subject | Reject UserInfo data and investigate |

Never log full ID tokens, access tokens, refresh tokens, authorization codes, cookies, or client secrets. Log the configured issuer, client ID, error code, `kid`, correlation ID, and timestamp after scrubbing sensitive data.

## 14. Attack Scenarios and Defenses

### Token Substitution

An attacker attempts to inject a valid ID token issued for another client or issuer. Checking `iss`, `aud`, `azp`, signature, and the initiating transaction prevents tokens from being used out of context.

### ID Token Replay

An attacker replays an old ID token in a new transaction. Per-request nonces, expiration checks, state validation, and single-use transaction consumption detect or limit injecting old tokens into new requests. Once created, session cookies still need independent protection.

### Algorithm Confusion

An attacker alters the algorithm header or exploits library key-selection logic to make a forged token pass. Clients must configure an algorithm allowlist, enforce matching key types and issuers, and reject `none` and disallowed combinations.

### OAuth/OIDC Mix-up

A client supporting multiple OPs sends a code to the wrong token endpoint or verifies a token with the wrong keys. Bind the issuer to each transaction, verify the authorization response issuer when supported, and use metadata/JWKS for that exact issuer.

### Session Fixation and Session Theft

An attacker attempts to fix a pre-login session ID or steal cookies post-login. Generating a new session ID after verification, secure cookies, timeouts, CSRF/XSS protections, and server-side session revocation mitigate these risks.

## 15. Testing the Verification Sequence

Test both valid cases and tampered cases. Every test must assert clear expectations: accept the token and create a session, or reject the token and create no session.

| Test Case | Expected Result |
|---|---|
| Valid signature, issuer/audience/expiration/nonce all valid | Accept ID token and create a new session |
| Payload tampered so signature is invalid | Reject, do not create session |
| Token has `iss` from another provider | Reject |
| `aud` does not contain client ID | Reject |
| `azp` present but does not match client ID | Reject |
| `exp` has passed | Reject |
| `iat` is too far in the future | Reject per time policy |
| Request sent nonce but token lacks nonce | Reject |
| Nonce does not match pending transaction | Reject and consume/discard transaction |
| `max_age` requires fresh auth but `auth_time` is too old | Require re-authentication or reject current result |
| JWKS has valid new `kid` | Controlled cache refresh then verify |
| Unknown `kid` still absent from JWKS after refresh | Reject |
| Callback state invalid or already used | Do not call token endpoint, do not create session |
| UserInfo `sub` differs from ID token | Reject UserInfo response |
| Verification succeeds yet old session ID is retained | Test fails; must generate new session ID |

Beyond unit cases, test multiple tabs, duplicate callbacks, concurrent refreshes, provider timeouts, key rotation, and logout. Never assert only HTTP 200; verify no session or token is persisted when any mandatory step fails.

## 16. Pre-Session Verification Checklist

- Does the token response belong to a state- and PKCE-verified transaction?
- Did the client receive an ID token in an OIDC flow with the `openid` scope?
- Was the token parsed with a proper library and signature/decryption verified with a trusted key?
- Is the signing algorithm in the allowlist; does the key match issuer, `kid`, type, and usage?
- Does `iss` exactly match the issuer selected for the transaction?
- Does `aud` contain the client ID; is `azp` valid if present?
- Are `exp`, `iat`, `nbf`, and clock skew verified?
- Does nonce match exactly if sent by the client?
- Does `auth_time` satisfy `max_age`/step-up when requested?
- Is `sub` valid and the account linked by `(iss, sub)`?
- Are optional claims like `acr`, `amr`, and `at_hash` verified per the agreed profile?
- If calling UserInfo, does `sub` match the ID token?
- Has the transaction been consumed and temporary state/nonce/verifier data cleared?
- Was a new session ID generated after verification; do cookies have secure attributes and timeouts?
- Are logs sufficient for investigation while stripping tokens, codes, cookies, and credentials?

## 17. Reference Standards

- **OpenID Connect Core 1.0:** rules for ID token verification, issuer, audience, nonce, time claims, and UserInfo.
- **JSON Web Token (JWT) – RFC 7519:** token structure and standard claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `nbf`.
- **JSON Web Signature (JWS) – RFC 7515:** signature format and verification of signed messages.
- **JSON Web Key (JWK) – RFC 7517:** key representation and JWKS.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for securing authorization flows and tokens.
- **Proof Key for Code Exchange – RFC 7636:** PKCE protection for authorization codes.

An ID token becomes valid grounds for login only when the client verifies the issuing source, recipient, signature, expiration, and transaction bindings. Only then should the application link the subject by `(iss, sub)` and generate a new session ID. Keeping this strict order prevents turning an unverified token into an authenticated session with system access.
