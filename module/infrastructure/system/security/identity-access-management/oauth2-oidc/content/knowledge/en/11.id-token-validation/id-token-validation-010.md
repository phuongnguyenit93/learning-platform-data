# Wrong Token Types and the Risk of JWT Misuse

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then explores authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson focuses on a dangerous design flaw: **a JWT with a valid signature can still be the wrong token type for the component receiving it**. ID tokens, access tokens, and JWTs used for other purposes may be issued by the same issuer, signed with the same key, and share many identical claims. If a system checks only "does the JWT have a valid signature?" and accepts it, it can mistake proof of login for API access authorization or mistake a token meant for another API for a valid credential.

The scope is protocol-level security and general architecture, independent of Java, Spring Security, or any specific framework. After completing this lesson, learners can:

- Explain that JWT is a token representation format and does not by itself define what the token is used for.
- Distinguish ID tokens, access tokens, and refresh tokens by purpose, audience, and where they are used.
- Identify token substitution, cross-JWT confusion, and algorithm/key confusion.
- Validate ID tokens per OIDC and access tokens per the resource server's contract.
- Understand the role and limitations of JOSE `typ`, `aud`, `iss`, `token_use`, and `at+jwt`.
- Design separate validation rules for each token type and reject out-of-context tokens.

## 2. JWT Is a Format, Not a Purpose

JWT (JSON Web Token) is a compact format for representing a set of claims. A JWT can be signed (JWS), encrypted (JWE), or signed and then encrypted in a nested structure. A JWT can serve as an ID token, an access token under a specific profile, a client assertion, a logout token, or another type of assertion.

Therefore, seeing three dot-separated segments or being able to decode a JSON payload is insufficient to determine a token's purpose. Nor is it sufficient to prove the token is valid. The recipient must know in advance which token type it expects, which issuers are trusted, what audience is valid, which algorithms and keys are permitted, and the corresponding claim validation rules.

Components to distinguish:

| Component | Meaning |
|---|---|
| JWT | Format for representing claims; may be signed or encrypted |
| JWS | Structure protecting content integrity/signature |
| JWE | Structure encrypting content for a recipient |
| JOSE header | Metadata describing how content is protected, e.g., alg, kid, typ, enc |
| Claims set | Claims inside the payload, e.g., iss, sub, aud, exp |
| Token profile | Rule set defining what a specific JWT means and how it must be validated |

A JWT with a valid signature only establishes that the contents are protected by the corresponding key and unaltered since signing, assuming secure keys and algorithms. A signature does not prove the token was delivered to the right place, the right client, the right API, or for the right purpose.

## 3. Distinguishing ID Tokens, Access Tokens, and Refresh Tokens

These three token types commonly appear in OAuth 2.0/OIDC systems, yet they serve different recipients and purposes.

| Property | ID token | Access token | Refresh token |
|---|---|---|---|
| Protocol | OIDC | OAuth 2.0 | OAuth 2.0 |
| Purpose | Proves authentication result to an OIDC client/Relying Party | Grants access to a protected resource/API | Obtains a new access token at the token endpoint |
| Recipient | Client whose client_id is in the audience | Designated resource server/API | Authorization server/token endpoint |
| Typical audience | Client ID | API/resource identifier | Not used as an API audience |
| Format | JWT per OIDC; may be signed and/or encrypted per configuration | May be JWT or opaque | Typically opaque; format depends on authorization server |
| Typical claims/rules | iss, sub, aud, exp, iat, optionally nonce, auth_time, acr | Per access token profile; may have iss, aud, exp, client_id, sub, scope | Credential subject to lifecycle policy and client binding |
| Where used | Client validates and establishes login session | Sent to API matching audience | Sent to token endpoint to refresh |

### 3.1. ID Tokens Are for Clients

An ID token is a JWT defined by OIDC. It carries authentication information and subject identity within the issuer's context. The `aud` claim must include the Relying Party's (RP) client ID. The client validates the ID token before establishing a login session.

An ID token is not an access token. Never send an ID token to an API instead of an access token, even if the payload contains `sub`, `email`, `role`, or claims that resemble authorization data. An API must never treat a valid ID token signature as authorization to access resources.

### 3.2. Access Tokens Are for Resource Servers

An access token is a credential presented by the client to a resource server. It may be a JWT or an opaque string. If the access token is a JWT following the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068), it must comply with that profile, including the JOSE header `typ` of `at+jwt` and associated claims and validation rules.

The access token's audience must match the receiving API. A token issued for the Orders API is not automatically valid for the Payments API merely because both APIs trust the same issuer.

### 3.3. Refresh Tokens Are for the Token Endpoint

A refresh token is sent by the client to the token endpoint to obtain new access tokens per authorization server policy. It is not an access token and must never be sent to resource servers. Refresh tokens are usually opaque strings; even if a provider uses a JWT structure for refresh tokens, that does not turn them into access tokens.

Never put refresh tokens in logs, URLs, or send them to APIs. Clients must protect refresh token storage, bind refresh tokens to the client, and utilize rotation/reuse detection or protections supported by the authorization server.

## 4. Why Does Token Confusion Occur?

Token confusion happens when a component accepts a cryptographically valid token that has the wrong purpose or wrong context. Common scenarios:

- An API accepts an ID token in place of an access token.
- An application uses an access token as proof that a user logged in.
- An API accepts an access token carrying another API's audience.
- A client accepts a JWT assertion or logout token as an ID token.
- A system checks only the signature without validating issuer, audience, token profile, and mandatory claims.
- A shared validator handles all JWTs without separating rules by token type.

Risk increases when multiple tokens:

- Are signed by the same issuer with the same key.
- Share overlapping claims such as `iss`, `sub`, `aud`, `exp`, and `iat`.
- Use the same signing algorithm or a generic validation library.
- Pass across components without preserving original context.

For example, a user's ID token has a valid signature, correct `iss`, and a `sub` claim. If the Orders API checks only those three items without requiring the access token profile and Orders API audience, the API can mistakenly accept a token meant for client login. That is a context validation failure, not a signature algorithm failure.

## 5. Token Substitution and Cross-JWT Confusion

### 5.1. Token Substitution

Token substitution is placing a valid token from one context into a slot meant for a token from a different context.

Example:

1. A user logs into a web application and receives an ID token with `aud=web-client`.
2. The application mistakenly sends the ID token in an `Authorization: Bearer` header to the Orders API.
3. The Orders API validates only signature and issuer, omitting audience or access token profile checks.
4. The API accepts the token and executes operations using the subject data.

The API confused authentication proof meant for a client with an authorization credential meant for a resource server. The fix is requiring an access token matching the API profile, verifying the API's audience, and checking scopes/permissions for the action.

### 5.2. Cross-JWT Confusion

Cross-JWT confusion occurs when the same system validates multiple JWT types without adequately separating validation rules. An attacker can take a valid JWT issued for purpose A and submit it where only a JWT for purpose B should be accepted.

RFC 8725 recommends measures such as:

- Explicitly defining the JWT type and validation rule set for each purpose.
- Using explicit typing when supported by the profile.
- Using distinct audiences for different contexts.
- Avoiding sharing keys or validation configurations in ways that allow a token meant for one purpose to be accepted for another.
- Validating mandatory claims and rejecting tokens with missing or mismatched claims.

Adding a claim named `token_type` is not sufficient on its own. Boundaries must be enforced in the validator: which endpoint accepts which token type, which issuers are trusted, which audiences are valid, which algorithms/keys are permitted, and which profile must be satisfied.

### 5.3. JWT with a Valid Signature but Wrong Audience

Suppose the same issuer signs:

    ID token:
      iss = https://login.example.com
      aud = web-client
      sub = user-123

    Access token:
      iss = https://login.example.com
      aud = https://api.example.com/orders
      sub = user-123
      scope = orders.read

Both tokens may have valid signatures and the same subject. However:

- The web client uses only the ID token after validating it per OIDC.
- The Orders API accepts only access tokens meant for the Orders API per the profile supported by the API.

Never share a generic rule such as "valid issuer + valid signature + has sub" across both.

## 6. Role of JOSE `typ` and the `at+jwt` Profile

### 6.1. JOSE Header `typ`

The `typ` field in the JOSE header can help recipients identify the content type. For instance, RFC 9068 specifies that JWT access tokens use `at+jwt` in the header to distinguish access tokens under this profile.

However, `typ` is not a standalone check:

- Some legacy JWTs or other profiles use a generic `typ=JWT`.
- Tokens can be forged if signature and key source are not verified.
- A system may have multiple JWT profiles sharing the same `typ` value.
- A provider may use a custom format; clients must follow the published, trusted contract.

Therefore, checking `typ` must accompany issuer, audience, signature, expiration, and profile claim rules. Never accept a token merely because its header asserts `typ=at+jwt`.

### 6.2. JWT Access Tokens Under RFC 9068

RFC 9068 defines a JWT profile for OAuth 2.0 access tokens. This profile specifies rules for headers, claims, and validation at the resource server. The `typ` header uses `at+jwt`; the token contains claims such as issuer, expiration, audience, subject, client ID, issuance time, and JWT ID as required by the profile.

A resource server using this profile must:

- Verify the signature using trusted keys from the authorization server.
- Verify the algorithm is permitted.
- Verify `typ` per the profile.
- Verify `iss`, `aud`, `exp`, and time conditions.
- Verify `client_id`, `sub`, `jti`, `scope`, and other claims per profile requirements and API policy.
- Enforce authorization policy on the actual resource/action.

Not every JWT access token in the wild conforms to RFC 9068. If an issuer uses a custom profile, the resource server must enforce that exact contract; never impose or skip checks based purely on JWT appearance.

### 6.3. Do Not Rely Solely on `typ` to Identify an ID Token

OIDC defines an ID token as a JWT and specifies its claims and validation workflow. The `typ` header may be insufficient to distinguish it from another JWT if the system uses a generic value. The reliable way to distinguish it is validating against the OIDC profile: preselected issuer, audience containing client ID, nonce, and corresponding authentication conditions.

If a system issues multiple JWT types, use separate profiles and audiences along with dedicated validation rules. Never try to infer token purpose from custom claim names or headers alone.

## 7. Validating ID Tokens Properly Under OIDC

An OIDC client/RP must know that it is validating an ID token. The validator must retrieve the issuer and JWKS from trusted configuration or verified discovery metadata.

### 7.1. Validation Steps

1. **Determine the expected issuer.** Obtain it from trusted configuration or verified discovery; never use `iss` in an unverified token to select an issuer.
2. **Select a trusted key.** Use the selected issuer's JWKS URI. `kid` only selects a key inside the trusted JWKS; never automatically fetch `jku` or `x5u` specified by the token.
3. **Check structure and signature.** Reject malformed tokens, invalid signatures, or algorithms outside the allowlist.
4. **Verify `iss`.** The value must match the expected issuer exactly.
5. **Verify `aud`.** Audience must contain the RP's `client_id`.
6. **Verify `azp`.** Apply OIDC rules when multiple audiences exist; if `azp` is present, verify the authorized party matches the client.
7. **Verify `exp` and `iat`.** The ID token must not be expired and issuance time must be reasonable; allow only small clock skew per policy.
8. **Verify `nonce`.** If the request sent a nonce, the `nonce` claim must match the value stored for that exact transaction.
9. **Verify additional authentication conditions.** If `max_age` was used, validate `auth_time`; if an authentication level was requested, check `acr`/`amr` per the OP contract.
10. **Establish a session only after all mandatory checks pass.**

Never treat `sub`, `email`, `email_verified`, or role claims as substitutes for signature, issuer, audience, and OIDC checks.

### 7.2. ID Token Audience

The ID token's audience identifies the client permitted to receive and use the token. In OIDC, `aud` must contain the RP's client ID. If an ID token was issued for client A, client B must not accept it simply because both trust the same issuer.

Example:

    aud = "web-client-A"

Web client B with `client_id=web-client-B` must reject this ID token. Having the same user subject or the same issuer provider does not make the audience valid.

### 7.3. Subject Is Not API Access Authorization

The `sub` claim identifies the subject within the issuer's scope. It does not grant permission to read, modify, or delete data. Applications use the `(issuer, subject)` pair to link identities, whereas APIs require an access token with the right audience and scope/permission checks.

Never infer administrative privileges merely because an ID token has a `sub` or email belonging to a specific domain. Business permissions must be determined by trusted application/API policies.

## 8. Validating Access Tokens Properly at the Resource Server

A resource server does not validate access tokens using ID token rules. It must know which issuers are permitted to issue tokens for the API and the API's own audience identifier.

### 8.1. JWT Access Tokens

If the issuer emits access tokens per RFC 9068, the resource server should validate against that profile. Core checks:

- Signature verified using public keys from a trusted issuer.
- Algorithm in the allowlist, not self-selected by the token.
- Header `typ` matches the profile, e.g., `at+jwt` under RFC 9068.
- `iss` matches an authorization server trusted by the API.
- `aud` contains the identifier of the receiving resource server/API.
- `exp` is still valid; check `nbf` if present and handle bounded clock skew.
- `client_id`, `sub`, `jti`, `scope`, and other claims checked per profile and API policy.
- Sufficient permissions for the specific endpoint, resource, tenant, and action.

If the JWT access token uses a provider-specific profile, the resource server must enforce that exact profile. Never accept a JWT merely because it has `iss`, `sub`, and a valid signature.

### 8.2. Opaque Access Tokens

OAuth 2.0 does not require access tokens to be JWTs. For opaque tokens, the resource server typically uses a trusted configured introspection endpoint or status-checking mechanism provided by the authorization server.

The resource server must verify that the introspection response shows `active` status along with required API attributes: issuer/authorization server, audience/resource, scope, client, subject, and expiration if provided. Never attempt to decode or guess the structure of an opaque string.

### 8.3. Do Not Accept ID Tokens at APIs

An API expects an access token. If it receives a JWT that looks like an ID token, the API must not try "checking whether there is a sub claim" and deciding to proceed. The API must enforce its defined access token validation pipeline and reject tokens that fail profile/audience requirements.

If access tokens are issued per RFC 9068, `typ=at+jwt` provides an additional profile signal. Even so, the API must verify signature, issuer, audience, expiration, scope, and permissions. An ID token does not become an access token simply by copying headers or claims.

## 9. Algorithm Confusion and Key Sources

### 9.1. Do Not Let the Token Dictate the Algorithm

A JWT header has an `alg` field, yet the recipient must enforce an allowlist of permitted algorithms per issuer/profile. Never accept `alg=none` or out-of-policy algorithms. Never switch arbitrarily between asymmetric and symmetric algorithms, because the same key material can be misinterpreted.

For instance, if the system expects RS256, never take an RSA public key and mistakenly use it as an HS256 shared secret simply because the token declares HS256. Algorithm configuration must be bound to the issuer and token type, never derived from unverified data.

### 9.2. Selecting Keys from a Trusted Source

- Obtain the JWKS URI from verified issuer metadata.
- Use `kid` to select a key within that JWKS; never treat `kid` as proof of origin.
- Never automatically fetch keys from arbitrary `jku`/`x5u` headers.
- Verify key type, `use`/`key_ops`, and compatible algorithm per policy.
- Support key rotation via controlled JWKS refreshes.
- Do not share a single key set across issuers or profiles lacking a clear trust relationship.

### 9.3. Encrypted JWTs (JWE)

An ID token may be encrypted for the RP per OIDC configuration. When receiving a JWE, the client must decrypt with the appropriate private key and continue verifying the signature/contents per the configured protection structure. Successful decryption does not by itself prove the token came from a trusted issuer.

Never skip signature verification simply because the token was encrypted. Encryption protects confidentiality; signing or the corresponding authentication mechanism protects origin and integrity per the profile.

## 10. Validation Rules Must Not Be Mechanically Shared

| Token Type | Verifier | Primary Checks | Must Not Do |
|---|---|---|---|
| ID token | OIDC client/RP | Issuer, signature, audience=client_id, expiration, nonce, auth_time when needed | Send ID token to an API as an access token |
| JWT access token | Resource server | Issuer, signature, audience=API, profile/typ, expiration, scope, and permissions | Accept an ID token merely due to shared issuer/signature |
| Opaque access token | Resource server | Introspection/status, audience/resource, scope, expiration, and permissions | Self-decode or assume an opaque token is a JWT |
| Refresh token | Client at token endpoint | Client binding, status, rotation/reuse, and re-issuance policy | Send refresh token to a resource server |
| Client assertion JWT | Authorization server at client authentication endpoint | Issuer/subject/client, token endpoint audience, expiration, signature, and anti-replay | Accept assertion as an ID token or access token |
| Logout token | RP per OIDC Back-Channel Logout | Issuer, audience, logout event, jti, expiration, and mandatory claims | Use logout token to log in or call APIs |

Each token type needs a dedicated entry point and dedicated validator. You may share a cryptographic library for signature checks, but never share a generic "verify JWT" function returning a trusted result across all contexts without enforcing distinct profiles.

## 11. Examples of Wrong Token Types

### 11.1. Sending an ID Token to an API

A client receives an ID token with `aud=web-client`. The client sends that token to:

    GET /v1/orders
    Authorization: Bearer <ID_TOKEN>

The Orders API has audience `https://api.example.com/orders`. The API must reject it because the audience and token profile are wrong. A valid signature on the ID token does not turn it into an access token.

### 11.2. Using an Access Token to Create a Login Session

An application receives an access token and merely decodes the `sub` claim to issue a login cookie. This is flawed because access tokens target resource servers and their audience may be another API. The client lacks OIDC proof that the token is an ID token intended for the client itself.

The application must execute OIDC, obtain an ID token, and validate it per OIDC before establishing a login session.

### 11.3. Using API A's Token at API B

The Orders API issues or accepts an access token with `aud=orders-api`. A client sends the token to the Payments API. The Payments API must reject it because the audience is not intended for it. Never skip audience validation merely because two APIs share an authorization server.

### 11.4. Confusing a JWT Assertion with an ID Token

A confidential client sends a JWT assertion to the token endpoint for client authentication. The assertion may carry `iss`, `sub`, `aud`, `iat`, `exp`, and `jti`, resembling claims in an ID token. However, it was signed for the token endpoint and client authentication. An RP must never treat that assertion as proof of user login.

## 12. Designing Context-Specific Validators

Instead of a single generic validator returning only "valid JWT," define token ingestion points by purpose:

1. **ID token validator:** invoked only in OIDC callback/token responses; requires the selected OP issuer, audience containing client ID, valid signature, expiration, nonce, and required OIDC claims.
2. **Access token validator:** invoked only at resource servers; requires an issuer trusted by the API, API audience, access token profile, expiration, and permissions.
3. **Client assertion validator:** invoked only at the client authentication endpoint; requires client identity, token endpoint audience, short lifetime, signature, and replay protection.
4. **Logout token validator:** invoked only at the corresponding logout endpoint; checks claims/events per OIDC Back-Channel Logout.

Each validator should specify:

- Allowed issuers list.
- Permitted algorithms and keys.
- Expected audience.
- Accepted token profile and type.
- Mandatory claims and time conditions.
- Error handling and non-credential-exposing logging policy.

Never allow callers to pass expected audience or expected issuer arbitrarily from an unverified request. Verification context must be determined from route configuration, client registration, or service trust policy.

## 13. Error Handling and Logging

When a token is the wrong type or out of context:

- Reject the token and do not create a session or execute API operations.
- Do not try multiple validators sequentially until one accepts the token.
- Do not fall back from access token validation to ID token validation or vice versa.
- Return protocol-appropriate errors without leaking internal details that help attackers probe keys, issuers, or tokens.
- Log events at an appropriate level: endpoint category, expected issuer profile, general error class, and correlation ID.
- Never log full tokens, refresh tokens, authorization codes, client assertions, or private keys.

You may record causes such as invalid signature, wrong issuer, wrong audience, expired token, unsupported token type, or insufficient scope in internal monitoring, while restricting log access and keeping credentials out of log fields.

## 14. Risks and Mitigations

| Risk | How It Happens | Mitigation |
|---|---|---|
| ID token substitution | API accepts an ID token instead of an access token | API enforces an access token validator and dedicated audience |
| Access token used as login proof | Client decodes access token to create a session | Require an OIDC ID token and validate per OIDC |
| Cross-JWT confusion | Shared validator accepts multiple profiles | Dedicated validators, explicit typing, and separate audiences |
| Wrong audience | Token meant for another client/API gets accepted | Enforce `aud` matching the exact recipient |
| Wrong issuer | Token from an untrusted issuer gets accepted | Issuer allowlist; exact `iss` check |
| Algorithm confusion | Token dictates algorithm or shifts key interpretation | Algorithm allowlist bound to issuer/profile |
| Key source injection | `jku`/`x5u` steers validator to attacker-controlled keys | Use JWKS exclusively from verified issuers |
| Refresh token misuse | Refresh token is sent to an API or leaked | Send only to token endpoint; secure storage, rotation, and revocation |
| Client assertion confusion | JWT assertion is used as a login token | Dedicated audience and validator for token endpoint |
| Logout token confusion | Logout token is accepted as an ID token | Dedicated validator per Back-Channel Logout |

## 15. Token Type Validation Checklist

- [ ] The receiving component explicitly defines whether it expects an ID token, access token, or another JWT type.
- [ ] JWT is treated as a format; token purpose is established via profile and protocol context.
- [ ] Expected issuer comes from verified configuration/trust metadata.
- [ ] Keys are fetched from trusted JWKS; `kid` only selects a key within that set.
- [ ] Algorithms are allowlisted per issuer and profile.
- [ ] ID tokens are validated per OIDC: `iss`, `aud`, signature, `exp`, `iat`, `nonce`, and `auth_time` when needed.
- [ ] Access tokens are validated per API profile: `iss`, resource server `aud`, expiration, `typ` if required by profile, scopes, and permissions.
- [ ] If using RFC 9068, JWT access tokens are validated against the `at+jwt` profile.
- [ ] Opaque access tokens are validated via introspection or a trusted status mechanism.
- [ ] Refresh tokens are sent only to the token endpoint and managed as distinct credentials.
- [ ] Client assertions and logout tokens have dedicated validators, audiences, and appropriate claims.
- [ ] `sub`, `email`, or a valid signature is never used as an excuse to skip audience/profile checks.
- [ ] Multiple validators are never tried in fallback chains when validation fails.
- [ ] Wrong-type/wrong-audience tokens are rejected without mutating sessions or data.
- [ ] Logs exclude tokens, codes, refresh tokens, assertions, and private keys.

## 16. Practice Exercises

1. An ID token has a valid signature, correct `iss`, and valid `sub`, yet `aud=web-client`. May the Orders API accept this token? Explain.
2. A JWT access token with `aud=orders-api` is sent to the Payments API. Identify the checks that cause the Payments API to reject it.
3. A system uses the same signing key for ID tokens and access tokens. Propose additional rules to prevent cross-JWT confusion.
4. A JWT header has `typ=at+jwt`, yet the signature is invalid and `iss` is not in the allowlist. Should it be accepted? Why or why not?
5. An opaque access token is sent to a resource server. Describe how to validate it via introspection without assuming the token is a JWT.
6. A JWT assertion with `iss`, `sub`, `aud`, `exp`, and `jti` is sent to the token endpoint. Explain why it cannot be used as an ID token.
7. An RP receives an ID token with multiple audiences. State how to check `aud` and `azp` per OIDC rules.
8. An application uses an access token to create a session because its payload includes email and role. Redesign the flow using the OIDC Authorization Code Flow.

## 17. Key Terms

| Term | Meaning |
|---|---|
| JWT | Token format carrying claims; does not define purpose on its own |
| JWS | Signing/integrity verification structure |
| JWE | Content encryption structure |
| ID token | Authentication JWT intended for an OIDC client |
| Access token | Credential for accessing a resource server |
| Refresh token | Credential for obtaining new access tokens at the token endpoint |
| Audience (aud) | Recipient permitted to use the token |
| Issuer (iss) | Party issuing the token |
| JOSE typ | Content/token type hint per profile |
| at+jwt | JWT access token type under RFC 9068 |
| Token substitution | Placing a valid token from another context into an inappropriate slot |
| Cross-JWT confusion | Confusion across JWT profiles caused by unseparated validation rules |
| Algorithm confusion | Error caused by accepting wrong algorithms or misinterpreting key material |
| JWKS | Issuer's public key set used for signature verification |
| Introspection | Mechanism to query the authorization server about a token's state |

The most important principle is to **validate tokens according to their exact purpose and exact recipient**. A valid signature is only one part of the process. OIDC clients must validate ID tokens per OIDC; resource servers must validate access tokens per the API profile; refresh tokens, client assertions, and logout tokens must be handled at their designated endpoints under separate rules.
