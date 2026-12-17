# Checking Issuer, Audience, Expiration, and Token Type

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication; explore authorization code, PKCE, scope, access token, ID token; verify tokens; and handle session management, consent, refresh, revocation, and defense against attacks in web, mobile, and service applications.

This lesson focuses on how to validate a JWT before trusting the claims inside it. A JWT with a valid signature may still be unsuitable for the API receiving it: the token could be issued by a different issuer, intended for a different audience, expired, or of a token type not allowed at that location.

The verifier must know in advance which token type it expects and which issuer it trusts. Only then should it verify the signature using a public key obtained from a trusted source, and check issuer, audience, expiration, and token-type-specific constraints. There is no single generic "valid JWT" function suitable for every purpose.

After this lesson, learners can:

- Explain how issuer and audience bind a token to its issuing source and intended recipient.
- Identify the time claims `exp`, `nbf`, `iat`, and how to handle clock skew.
- Distinguish access tokens, ID tokens, client assertions, refresh tokens, and other JWT proofs.
- Design separate validators for resource servers and OIDC clients.
- Use JWKS, `kid`, allowed algorithms, and safe key rotation processes.
- Recognize token substitution, token confusion, issuer mix-up, and common verification bugs.
- Build a test suite for valid tokens, wrong-context tokens, and tampered tokens.

The scope is general protocol and security architecture, applicable to web apps, SPAs, BFFs, mobile/native apps, and services. It does not use instructions specific to Java, Spring, or Spring Security.

## 2. What Is a JWT and What Does a Signature Prove?

JWT (JSON Web Token) is a format for representing a set of claims. A JWT can be signed with JWS or encrypted with JWE. In OAuth 2.0/OIDC, digitally signed JWTs are commonly used for ID tokens, JWT access tokens, or client assertions.

A compact JWS typically has three parts:

    BASE64URL(header).BASE64URL(payload).BASE64URL(signature)

The header describes the algorithm and key information; the payload holds claims; the signature protects integrity and authenticates the issuing origin against a trusted key.

**Base64url is not secret encryption.** Recipients can decode the header and payload without needing a key. Do not put passwords, secrets, unnecessary personal data, or sensitive information into a JWT merely because the payload is Base64url-encoded.

A valid signature only indicates that the token contents have not changed since being signed by the holder of the corresponding private key. It does not itself prove:

- The token was issued by an issuer trusted by the application.
- The token is intended for the current API/client.
- The token is still within its validity period.
- The token is the right credential type for the endpoint.
- The subject has permission to perform a specific business operation.

Therefore, JWT verification always involves multiple steps. Signature verification is an essential step, but not sufficient on its own.

## 3. Starting from Trust Configuration

Before accepting tokens, the application needs to explicitly configure:

- The allowed issuer or set of issuers.
- The expected client ID or resource identifier/audience.
- The JWKS URI or public keys registered via a trusted channel.
- The allowlist of permitted signing algorithms.
- The token type and profile expected at the endpoint.
- Mandatory claims per profile, such as `iss`, `sub`, `aud`, `exp`, `iat`.
- Clock skew policy and maximum token age limits.

Do not let the token choose which party the application trusts. For example, do not read `iss` from an unverified JWT and automatically fetch that issuer's discovery document. Doing so can turn an attacker-crafted token into input that controls trust configuration.

With OIDC Discovery, issuer and `jwks_uri` must come from the metadata of an issuer already configured or trusted via an onboarding process. The `issuer` value in metadata must match the expected issuer and the `iss` claim in the token exactly.

If the application supports multiple issuers, a registry is needed to explicitly map allowed issuers to their corresponding clients, endpoints, key sets, and policies. Do not use a "trust all issuers" configuration across all tenants or APIs.

## 4. Checking the Issuer (`iss`)

`iss` identifies the party that issued the token. The resource server or OIDC client must check that this claim matches the issuer configured for the current transaction or API.

Example:

    Expected issuer:
      https://login.example.com

    Token claim:
      "iss": "https://login.example.com"

If the token carries a different issuer, it must be rejected even if the signature can be verified by a public key the application happens to know.

### 4.1. Exact Matching

Do not arbitrarily:

- Strip trailing `/` from URLs.
- Replace HTTP with HTTPS or vice versa.
- Change path casing.
- Normalize URLs using custom rules.
- Accept an issuer merely because it shares the same domain or organization.

An issuer is a protocol identifier; comparison must follow the rules of the profile and metadata. An issuer with a different path can still be a different issuer.

### 4.2. Multiple Issuers and Issuer Mix-Up

If a client supports multiple OpenID Providers, a transaction's callback must be bound to the issuer selected when the transaction began. Otherwise, an authorization response or code from OP A could be processed against OP B's token endpoint/JWKS.

Mitigations:

- Store the selected issuer in the server-side transaction.
- Use separate redirect URIs per issuer where appropriate.
- Check the authorization response issuer using supported mechanisms, such as the `iss` response parameter per RFC 9207.
- Exchange the code at the token endpoint bound to the transaction; do not accept endpoints supplied arbitrarily by callbacks.
- Verify that `iss` in the ID token matches the expected issuer.

Do not use email domains or unverified token contents to automatically select an issuer.

## 5. Checking the Audience (`aud`)

`aud` identifies the intended recipient of the token. A token may be properly signed and unexpired, yet still must not be accepted at the current API or client if the audience does not match.

### 5.1. Access Token Audience

For an access token, the audience typically identifies the resource server/API permitted to receive the token. Example:

    "aud": "https://api.example.com/orders"

The Orders API must check whether the audience includes the identifier configured by the API. A token intended for `billing-api` must not be accepted at `orders-api` merely because both trust the same issuer.

If `aud` is an array, the API must verify its own audience lies within the permitted audience set. Do not accept a token simply because the array contains some value valid for another system.

### 5.2. ID Token Audience

For an ID token, `aud` must include the `client_id` of the receiving OIDC client. An ID token issued for client A must not be used to log into client B.

If the ID token has multiple audiences, the OIDC client needs to apply the `azp` (authorized party) rule per OIDC Core. When `azp` is present, it must match the expected client ID; in multi-audience cases, the client needs to check `azp` per profile requirements.

### 5.3. Avoid Arbitrarily Broad Audiences

The authorization server should issue tokens with the narrowest possible audience. Resource servers should not accept tokens with generic or overly broad audiences if the token could be used across unrelated APIs beyond what is needed.

Audience does not replace authorization. Once a token is valid, the API must still check scopes, roles, tenants, object-level permissions, and business state.

## 6. Checking Expiration and Time Claims

A JWT can have multiple time claims with different meanings:

| Claim | Meaning | How to Check |
|---|---|---|
| `exp` | Expiration time | Reject if current time is at or after `exp`, applying a small policy-defined clock skew |
| `nbf` | Token is not valid before this time | Reject if current time is before `nbf` beyond allowed clock skew |
| `iat` | Time at which the token was issued | Verify value is reasonable, not too far in the future, and meets token age limits if policy defines them |
| `auth_time` | Time at which the OP authenticated the user | OIDC client checks when the request uses `max_age` or policy requires recent authentication |

### 6.1. `exp` Is Not the Issuance Time

`exp` is the time when the token is no longer accepted. A validly signed but expired token must be rejected. Never extend a token merely by modifying `exp` in the payload; doing so invalidates the signature.

### 6.2. `nbf`

`nbf` can be used to delay when a token becomes valid. If the server has not yet reached that time, the token is not yet accepted. Do not ignore `nbf` simply because the signature is valid.

### 6.3. `iat` and Token Age Limits

`iat` records the issuance time, but does not itself establish a maximum age limit. If a system wants to accept only tokens issued recently within a certain window, an explicit policy based on `iat` or an appropriate claim/profile is needed.

For an ID token, if the application requires recent authentication, use `max_age` in the authorization request and check `auth_time` per OIDC. Do not infer that the user just entered a password merely because the ID token was recently issued.

### 6.4. Clock Skew

The clocks of clients, authorization servers, and resource servers can drift apart. A small, explicitly configured clock skew allowance can be applied when checking `exp` and `nbf`.

This window should not be too wide, as it extends the time expired or not-yet-valid tokens remain accepted. Synchronize time using reliable operational mechanisms and monitor clock drift.

## 7. Checking Token Type and Preventing Token Confusion

A system may receive multiple types of JWTs: access tokens, ID tokens, client assertions, logout tokens, DPoP proofs, or JWTs used for an internal protocol. Do not accept all signed JWTs as the same credential type.

**Token confusion** occurs when a component accepts a cryptographically valid token that was issued for a different purpose. Examples:

- An API accepts an ID token in place of an access token.
- An OIDC client uses an access token to create a login session.
- A token endpoint accepts an access token as a client assertion.
- An API accepts a client assertion or logout token as an access token.
- A service accepts another API's token because it only verifies signature and issuer.

### 7.1. Use Context-Specific Validators

Design explicit entry points:

| Receiving Context | Expected Credential Type | Characteristic Checks |
|---|---|---|
| Resource server/API | Access token | Audience is the API; appropriate scope/authorization; access token profile |
| OIDC callback/client | ID token | Audience contains client ID; nonce and related OIDC claims |
| Token endpoint client authentication | Client assertion | Issuer/subject is client; audience is token endpoint; short lifetime; replay protection |
| OIDC back-channel logout endpoint | Logout token | Logout token profile, events claim, issuer/audience, sid/sub, and logout constraints |
| DPoP endpoint | DPoP proof | Proof-of-possession, htm, htu, iat, jti, ath, and matching key |

Do not pass a JWT through a generic validator merely because it has the same three-part structure. Each context must declare the expected token type and the profile's mandatory claims.

### 7.2. The `typ` Claim

The `typ` header can help identify the JWT type. For example, a JWT access token per the OAuth 2.0 JWT Access Token Profile (RFC 9068) uses media type `at+jwt` in the `typ` header.

However, not every JWT type across all profiles shares the same `typ` rule. OIDC ID tokens are typically handled per OIDC ID Token validation rules; do not enforce `at+jwt` on ID tokens. Some systems also have proprietary claims like `token_use`, but this is a vendor convention, not a universal standard claim across all issuers.

Rules:

- If the token profile requires `typ`, check that exact value.
- If the profile does not mandate `typ`, use a validator specific to the token type and the profile's required claims.
- Do not trust `typ` prior to signature verification; the header is also data supplied by the JWT creator.
- `typ` does not replace issuer, audience, expiration, or authorization checks.

### 7.3. Separating Audiences, Keys, and Claims

To reduce confusion across JWT types:

- Use distinct audiences for APIs, OIDC clients, and token endpoints.
- Use separate validators and policies for each token type.
- Where appropriate, separate key sets or algorithms by purpose.
- Require profile-specific claim sets.
- Do not have a single endpoint accept arbitrary JWTs for multiple sensitive functions.

This separation makes tokens from one context difficult to reuse in another, even when signed by the same issuer.

## 8. Checking Signatures and Algorithms

Before reading claims to make decisions, the verifier must verify the signature using a trusted public key and an allowed algorithm.

Principles:

- Use an algorithm allowlist configured per issuer/client/profile.
- Reject `alg=none` and unconfigured algorithms.
- Never let the JWT header pick an algorithm outside the allowlist.
- Verify that the algorithm is compatible with the key type.
- Do not confuse MAC algorithms using shared secrets with asymmetric signature algorithms.
- Check critical header parameters per profile; handle `crit` per specification.
- Bound token size and claim count to prevent abnormal resource consumption.

Do not implement signature verification algorithms yourself. Use a maintained JWT/OIDC library, explicitly configure algorithms and profiles, and update versions when security patches are released.

## 9. JWKS and Selecting Keys by `kid`

JWKS (JSON Web Key Set) is a set of public JWKs published by an issuer or client via a trusted source. In OIDC, `jwks_uri` is typically obtained from the discovery metadata of a configured issuer.

A JWT may contain `kid` in its header for the verifier to select the matching key in JWKS:

    Header:
      {
        "alg": "RS256",
        "kid": "signing-key-2026-02",
        "typ": "at+jwt"
      }

`kid` is only a key lookup hint. It is not proof of which issuer the key belongs to. The verifier must look up `kid` in the JWKS bound to the trusted issuer, then verify key type, `use`, `key_ops`, `alg`, and signature per configuration.

Do not:

- Arbitrarily fetch `jku` or `x5u` from the JWT header.
- Use `kid` for global key lookup without restricting by issuer/client.
- Accept a public key supplied by the token sender inside the token itself.
- Switch key interpretation between HMAC and RSA/ECDSA based on header data.

### 9.1. When `kid` Is Not Found

If `kid` is absent from the JWKS cache:

1. Refresh JWKS from the trusted `jwks_uri`.
2. Limit refresh count and rate-limit to prevent attackers from sending many random `kid`s to cause load.
3. Look up the key again after updating.
4. If no matching key is still found, reject the token.

Do not try every key from every issuer. Do not fetch a token-specified URL to find keys.

### 9.2. Key Rotation

The issuer may publish a new key before starting to sign with it. The verifier needs to cache JWKS with a reasonable lifetime, support refreshing when encountering a new `kid`, and accommodate overlap periods per policy.

When the issuer stops using an old key, the verifier needs to update JWKS and not retain the old public key indefinitely. Caching too long can prevent the verifier from picking up new keys or cause it to keep trusting revoked keys.

## 10. Access Token Validator

The resource server needs to know which profile the access token is issued under. If using JWT access tokens per RFC 9068, enforce all requirements of that profile; if using a custom profile, establish an explicit contract with the authorization server.

An access token validator typically checks:

1. The token is sent in the location and scheme supported by the API, usually `Authorization: Bearer`.
2. JWT structure is valid and size is within limits.
3. Signature is valid under a key belonging to the configured issuer.
4. Algorithm is in the allowlist.
5. `iss` matches the expected issuer.
6. `aud` includes the current resource server.
7. `exp` is not expired; `nbf` and `iat` are valid per profile and clock policy.
8. Token type matches the access token profile; if using RFC 9068, verify `typ` per profile.
9. Other profile-mandated claims are present and valid, such as `sub`, `client_id`, `jti`.
10. Scope/authorization claims are sufficient for the requested operation.
11. Tenant, resource ownership, and object-level policies are checked separately.

An illustrative profile-compliant access token may contain:

    {
      "iss": "https://as.example.com",
      "sub": "user-123",
      "aud": "https://api.example.com/orders",
      "client_id": "web-bff",
      "scope": "orders.read",
      "iat": 1796382000,
      "exp": 1796382300,
      "jti": "unique-token-id"
    }

This example only illustrates common claims. The exact claim set and rules must follow the agreed access token profile. Do not assume all JWT access tokens share the same format.

If the token is opaque, the resource server does not decode it as a JWT. It uses an introspection endpoint or status-checking mechanism supported by the authorization server, verifying `active`, audience, scope, client, and required attributes per contract.

## 11. ID Token Validator

An ID token is verified by the OIDC client/Relying Party to establish login identity. It must not be used as an access token for resource servers.

The OIDC client typically checks:

1. Signature is valid against the configured issuer's key set.
2. `iss` matches the issuer selected in the authorization transaction.
3. `aud` contains the RP's `client_id`.
4. If multiple audiences exist, check `azp` per OIDC Core.
5. `exp` is still valid and `iat` is reasonable.
6. `nonce` matches the value generated in the authorization request if the request included a nonce.
7. If the request included `max_age`, verify `auth_time` meets the maximum allowed age.
8. Check additional claims per flow and policy, such as `c_hash` or `at_hash` when applicable.
9. `sub` is present and used alongside `iss` as the subject identifier.

An ID token may contain `email`, `name`, or other profile claims if requested. These claims do not replace signature, issuer, audience, expiration, and nonce checks; nor do they alone determine resource access rights.

If the ID token is invalid, do not create a login session. If the ID token is valid but the user has not been granted permissions in the application, post-authentication authorization policies must still be enforced.

## 12. Other JWT Types Not to Be Confused

| Type | Purpose | Constraints to Watch |
|---|---|---|
| Client assertion | Client proves its identity at the token endpoint | `iss`/`sub` identify client; `aud` is token endpoint; short `exp`; `jti` anti-replay |
| OIDC ID token | Assertion of user authentication for the RP | `aud` contains client ID; `nonce` if sent; OIDC rules |
| JWT access token | Credential for the resource server | `aud` is API/resource; scope/authorization; access token profile |
| OIDC logout token | Logout notification from OP to RP | `events` claim, `iss`, `aud`, `iat`, `jti`, plus `sid` or `sub` per profile; never use as access token |
| DPoP proof | Proof of possession for an HTTP request | `typ`, `htm`, `htu`, `iat`, `jti`, `ath`, and matching public key |
| Refresh token | Credential used to obtain new access tokens | Typically opaque; never assume JWT and never send to resource APIs |

Each token type has its own recipient and semantics. Do not rely solely on a token having three parts or a signature to determine its purpose.

## 13. Verified Does Not Mean Authorized

Authentication and token validation answer whether a token is trustworthy in the current context. Authorization decides what the subject/client is permitted to do.

After an access token is valid, the API must still verify:

- Does the scope cover the required action?
- Is the client allowed to call this API?
- Does the user subject have permission on the specific object?
- Is the tenant context correct?
- Is the resource in a state allowing the operation?
- Have permissions been altered or revoked at the application layer?

For example, a token with scope `orders.read` and audience Orders API does not mean the user can read every order of every tenant. The API must verify ownership or policy per tenant and object.

Do not treat a `role=admin` claim as truth if issuer, audience, claim provenance, and role update rules are not trusted. Permissions need clearly defined issuing sources and policies.

## 14. Reference Token Validation Pipeline

An explicit pipeline prevents code from checking claims prior to signature verification:

    Request
      |
      v
    Determine endpoint and expected token type
      |
      v
    Extract token from permitted location
      |
      v
    Parse with size limits
      |
      v
    Select issuer from trust configuration
      |
      v
    Fetch public key from trusted JWKS by kid
      |
      v
    Verify algorithm and signature
      |
      v
    Check iss, aud, exp, nbf, iat
      |
      v
    Check token profile/type and specific claims
      |
      v
    Check scope, tenant, and object authorization
      |
      v
    Allow or deny request

Some steps may be executed internally in different orders by libraries, but unverified claims must never be used to make trust decisions. Unverified headers may only serve as bounded hints to select a key within an established trust set; every decision must be confirmed after the signature is valid.

## 15. Common Verification Mistakes

| Mistake | Why Is It Dangerous | Mitigation |
|---|---|---|
| Only decoding JWT, not verifying signature | Attacker can alter claims | Verify signature with trusted key |
| Not checking `iss` | Tokens from other issuers may be accepted | Match issuer strictly |
| Not checking `aud` | Tokens meant for other APIs/clients get reused | Check audience per endpoint |
| Ignoring `exp` or `nbf` | Out-of-validity tokens remain accepted | Check time claims and small clock skew |
| Accepting any `alg` | Can lead to weak algorithms or confusion | Allowlist algorithms per profile |
| Fetching JWKS from arbitrary `jku` | SSRF or attacker-supplied public key | Use only trusted JWKS URI |
| Using ID token as access token | RP assertion wrongly accepted by API | Separate validators and separate audiences |
| Using access token for OIDC login | Bypasses OIDC ID token validation | Validate ID token per OIDC |
| Checking only `typ` | Header is token-supplied; does not replace claim/profile validation | Verify signature and full profile |
| Accepting tokens with shared generic audience | Token can cross multiple unrelated APIs | Narrow audiences and separate policies |
| Trusting role/email claims of unclear origin | May grant improper permissions | Verify issuer/profile and authorization policies |
| Caching JWKS indefinitely | Fails to pick up new keys or keeps trusting old keys | Bounded cache with safe refresh |
| Logging full tokens on errors | Credentials can leak | Redact tokens, log only safe correlation/references |

## 16. Error Handling and Responses

Resource servers should distinguish token authentication errors from authorization errors:

- Missing token, invalid signature, issuer/audience mismatch, or expired: reject as invalid token per protocol.
- Valid token lacking scope/permission: reject as insufficient scope/authorization.
- Valid token where resource does not belong to user/tenant: deny per policy, avoiding unnecessary information disclosure.
- Authorization server/JWKS endpoint temporarily unreachable: apply a safe availability policy; do not accept unverified tokens just to keep service running.

Do not return internal details to callers such as specific public keys, cache state, signature internals, or issuer registry details unless necessary. Internal logs may record sanitized error codes, issuer references, kid, and correlation IDs; do not log full intact tokens.

If the JWKS endpoint temporarily errors, the verifier may use cached keys still within the policy's trust window. When no suitable key exists or the cache is expired, reject rather than bypassing verification.

## 17. Token Verification Checklist

- [ ] Endpoint determines the expected token type in advance.
- [ ] Issuer is selected from trust configuration, not dictated by unverified tokens.
- [ ] Signature is verified with a key belonging to a trusted JWKS/public key set.
- [ ] Algorithm is in the allowlist and compatible with the key.
- [ ] `iss` matches the expected issuer exactly.
- [ ] `aud` matches the current API/resource or OIDC client.
- [ ] `exp` is not expired; `nbf` and `iat` are valid.
- [ ] Clock skew is small, configured, and clocks are synchronized.
- [ ] `typ` is checked when required by profile; `typ` is not used as the sole check.
- [ ] Access tokens and ID tokens have separate validators.
- [ ] Client assertions, logout tokens, DPoP proofs, and refresh tokens are not mistakenly accepted.
- [ ] OIDC client checks `nonce`, `azp`, `auth_time`, and flow-related claims.
- [ ] Resource server checks scope, tenant, ownership, and object-level authorization.
- [ ] JWKS cache has a TTL, rate-limits unknown kid refreshes, and supports key rotation.
- [ ] Never fetches arbitrary `jku`/`x5u` from JWT headers.
- [ ] Tokens and credentials never appear in logs, traces, URLs, or metric labels.
- [ ] Invalid token errors and insufficient scope errors are handled separately.
- [ ] Tests cover wrong issuer, wrong audience, expired, wrong type, wrong signature, and key rotation.

## 18. Practice Exercises

1. A JWT has a valid signature and correct `iss`, but `aud` is `billing-api`; the request is sent to `orders-api`. Explain why it must be rejected.
2. An ID token with `aud` for client A is sent to client B. Identify which check detects the error.
3. An access token expired one minute ago, yet the verifier allows a ten-minute clock skew. Analyze the security impact and propose a policy.
4. A JWT has an unknown `kid` and a `jku` header pointing to an attacker-controlled server. Describe how a safe verifier handles this.
5. An API accepts every JWT with a valid signature from an internal issuer. Propose how to separate validators for access tokens, ID tokens, and client assertions.
6. An RFC 9068 JWT access token lacks `typ=at+jwt`. State how to handle this per the chosen profile and why the same `typ` rule cannot apply to every JWT.
7. An OIDC request included a `nonce`, but the returned ID token has a different nonce. How must the client handle this?
8. Design a test matrix covering issuer mismatch, audience mismatch, `exp`, `nbf`, `iat`, unknown `kid`, key rotation, and token substitution.

## 19. Key Terms to Remember

| Term | Meaning |
|---|---|
| JWT | Format for representing claims |
| JWS | JSON Web Signature, protecting integrity and issuing origin |
| JWE | JSON Web Encryption, encrypting JWT content |
| `iss` | Issuer that issued the token |
| `aud` | Audience / intended recipient |
| `exp` | Expiration time of the token |
| `nbf` | Time when the token starts being valid |
| `iat` | Time when the token was issued |
| `auth_time` | Time when the OP authenticated the user |
| `azp` | Authorized party in an ID token when applicable |
| `typ` | JWT content type in the JOSE header |
| JWKS | JSON Web Key Set |
| `kid` | Key ID helping select a key from a trusted set |
| Token confusion | Accepting a valid token for the wrong purpose/context |
| Issuer mix-up | Processing a response/token under the wrong issuer |
| Clock skew | Clock offset between components |
| Introspection | Mechanism to query the authorization server about token status |

A token is only accepted when both its signature and all constraints of the exact profile are valid. Issuer establishes the trusted source, audience identifies the recipient, time claims constrain when it can be used, and token type defines its purpose. Afterward, the API must still enforce authorization by scope, tenant, and specific resource. Separating validators by context and preconfiguring trust prevents tokens from other systems or purposes from being misused.
