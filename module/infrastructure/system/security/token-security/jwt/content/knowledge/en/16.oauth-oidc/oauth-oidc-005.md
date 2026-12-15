# JWT Access Token Profile and the Resource Server Contract

## 1. From an Arbitrary JWT to a JWT Access Token with a Clear Contract

OAuth 2.0 does not require access tokens to use the JWT format. An authorization server can issue an opaque string for the resource server to look up state, or issue a JWT for the resource server to verify claims using trusted keys. When parties choose JWT, merely saying "the token has a signature and contains `sub`, `aud`, and `exp`" is not enough to establish a secure, interoperable contract.

[RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) defines a **standard profile for JWT-formatted access tokens**. This profile specifies the header, claims, and validation steps so that the authorization server and resource server interpret the token the same way.

The profile answers critical questions:

- Is this JWT actually an access token?
- Which authorization server issued it?
- Which resource server was the token issued for?
- Which subject and client does the token represent?
- When was the token issued, when does it expire, and what identifier does it have?
- How must the resource server verify the signature, issuer, audience, and claims?
- How are scope and additional constraints used in access decisions?

**A JWT access token per RFC 9068 is a credential type with a specific validation contract.** It is not an OIDC ID token, not just any JWT in the system, and it does not alter the principle that OAuth 2.0 can use opaque access tokens.

This article falls within the general **Security - JSON Web Token (JWT)** scope, focusing on the contract between authorization servers and resource servers, independent of any programming language or framework.

## 2. Parties and Responsibilities in the Contract

| Party | Responsibility |
| --- | --- |
| **Authorization Server (AS)** | Decides authorization, builds access tokens matching the profile, signs tokens, publishes verification keys, and manages token lifecycle |
| **Client** | Receives and protects access tokens, sends tokens properly to resource servers; treats access tokens as credentials without depending on internal structure |
| **Resource Server (RS)** | Validates tokens per RFC 9068 and its own policy, checks operation/resource permissions, and only then processes the request |
| **Resource Owner / Subject** | Entity holding access rights or represented by the token, depending on grant and context |

Basic flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Request access token per OAuth 2.0
    AS->>AS: Evaluate grant, client, subject, scope, and resource
    AS->>AS: Create JWT access token per RFC 9068
    AS-->>C: Access token + token_type + expires_in
    C->>RS: API request + access token
    RS->>RS: Verify profile, signature, issuer, audience, claims
    RS->>RS: Check scope and resource-level permissions
    alt Token valid and authorized
        RS-->>C: Return permitted result
    else Token invalid or insufficient permissions
        RS-->>C: Reject
    end
```

The contract must be agreed upon between AS and RS before going into operation. The client does not need to know how the AS signs tokens or how the RS validates them; the client only needs to use the token per protocol and protect it.

## 3. RFC 9068 Is a Profile, Not a Requirement for All OAuth Access Tokens

RFC 6749 defines access tokens by their role in OAuth 2.0 without dictating an internal format. RFC 9068 adds rules for systems that **choose JWT as their access token format**.

| Concept | Meaning |
| --- | --- |
| OAuth 2.0 access token | Credential presented by a client to a resource server to access resources |
| JWT | Format carrying JSON claims |
| JWT access token | Access token represented as a JWT under a usage contract |
| RFC 9068 profile | Standardized rules for creating and validating JWT access tokens in OAuth 2.0 |

You cannot conclude a token complies with RFC 9068 merely because it:

- Has three dot-separated parts.
- Has an `alg` header.
- Has `iss`, `sub`, or `exp` claims.
- Is signed with a key that the API happens to be able to access.

If the AS and RS declare usage of RFC 9068, both parties must adhere to the profile's requirements, including token type, signature, mandatory claims, and validation procedure.

## 4. Structure of a JWT Access Token per RFC 9068

### 4.1. Protected Header

Profile-compliant JWT access tokens use JWS to protect the token with a digital signature. The header must clearly distinguish the token type:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-signing-key-2026-01"
}
```

Meaning:

- `typ`: identifies the content type as a profile-compliant JWT access token; RFC 9068 uses the value `at+jwt`.
- `alg`: signing algorithm used. The profile requires an asymmetric algorithm and rejects `none`.
- `kid`: key identifier allowing the RS to pick the corresponding key from the trusted key set; this is key-selection metadata, not self-proving evidence of trust.

Do not let the token dictate the algorithm policy. The RS must maintain a configured algorithm allowlist tied to trusted issuers/profiles.

### 4.2. Payload and Mandatory Claims

RFC 9068 specifies a core set of claims for JWT access tokens:

| Claim | Required by Profile | Meaning |
| --- | --- | --- |
| `iss` | Yes | Issuer — authorization server that issued the token |
| `exp` | Yes | Expiration time |
| `aud` | Yes | Resource server or resource permitted to accept the token |
| `sub` | Yes | Subject represented by the token per grant/context |
| `client_id` | Yes | OAuth client to which the token was issued |
| `iat` | Yes | Issued-at time |
| `jti` | Yes | Unique token identifier |

Illustrative payload example:

```json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "at-7f31-2026",
  "scope": "orders:read"
}
```

This is an illustrative Claims Set, not yet a signed JWT. `iat` and `exp` are `NumericDate` values representing seconds since the Unix epoch; the span in the example is 15 minutes. Actual lifetimes are set by the AS based on policy and security requirements.

### 4.3. Understanding Each Claim Properly

**`iss` — issuer**

The identifier of the authorization server that issued the token. The RS must match this value against the trusted configured issuer. Do not use `iss` inside a token as a reason to automatically trust a new issuer or fetch keys from an arbitrary source.

**`sub` — subject**

The subject represented by the token. Depending on the grant, the subject may be a user or another identity in the authorization context. Do not assume every access token represents a logged-in user.

**`aud` — audience**

Identifies the intended recipient. The value must match the identifier of the resource server processing the request. The claim can be a single string or an array of strings per JWT rules; the RS must confirm that it is itself in the permitted audience.

**`client_id` — client**

Identifier of the OAuth client to which the AS issued the token. This claim separates the client calling the API from the subject represented by the token. The two values may differ: an application may call on behalf of a user.

**`iat` and `exp` — timestamps**

`iat` records the issuance time; `exp` defines the expiration time. The RS must verify the token is within its valid window. A small leeway may be permitted to handle clock skew, but it must be bounded.

**`jti` — token identifier**

The AS generates a distinct identifier for each token. `jti` supports identification, event logging, or denylist lookup if the system maintains additional state. Having `jti` in the payload alone **does not automatically provide revocation or replay protection**.

### 4.4. Optional and Extension Claims

Several claims may appear depending on the profile and policy:

| Claim | Potential Purpose | Notes |
| --- | --- | --- |
| `scope` | Granted permission scope | When used per OAuth, typically a space-delimited string of scopes |
| `cnf` | Binds the token to a key/proof of the presenter | The RS must verify proof-of-possession per the corresponding mechanism |
| `act` | Actor information in certain delegation models | Interpret only when specified by the application contract/profile |
| Custom claims | Tenant, groups, business attributes, or extra permissions | Must clearly define namespace, data type, issuer, and semantics |

Avoid stuffing every piece of user information into the access token. Include only claims necessary for the resource server and specific purpose. Custom claims without a clear contract easily lead to inconsistent interpretations across APIs.

## 5. Authorization Server Issuance Contract

The AS is responsible for creating tokens that can be verified and interpreted consistently by the RS.

### 5.1. Determining Grant, Subject, Client, and Resource

Before creating a JWT, the AS needs to:

1. Authenticate/verify the client per the registered mechanism.
2. Process the authorization grant and resource owner consent/policy if applicable.
3. Determine the subject the token represents.
4. Determine the resource server/audience for which the token is issued.
5. Evaluate scopes and permitted authorizations.
6. Apply lifetime limits, client bindings, and additional conditions.

The AS must not blindly sign scopes or roles self-declared by the client. Permissions must originate from an authoritative authorization policy.

### 5.2. Creating Header and Claims per Profile

When issuing a JWT access token per RFC 9068, the AS needs to:

- Use header type `at+jwt`.
- Sign the token with an asymmetric algorithm permitted by the profile and policy.
- Never use algorithm `none`.
- Issue the mandatory claims: `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`.
- Ensure the audience corresponds to the requested and authorized resource server.
- Generate a unique `jti` for each token.
- Add scopes/claims only when justified and per the contract.
- Keep the payload minimal, avoiding secrets or unnecessary personal data.

### 5.3. Signing Tokens and Key Management

With asymmetric signatures:

- The AS keeps the private signing key in a tightly controlled environment.
- The RS obtains public keys from a trusted distribution source, typically via verified JWKS/metadata.
- The RS uses only keys appropriate for the issuer, algorithm, and verification purpose.
- `kid` assists in selecting a key within the trusted set; it must not be used to load keys arbitrarily.

The AS must have processes for key generation, storage, distribution, rotation, retirement, and compromised-key incident response. Never publish private keys in a public JWKS.

### 5.4. Returning the OAuth Token Response

Illustrative token response example:

```json
{
  "access_token": "<signed-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`token_type` and `typ` are two different fields:

- `token_type` resides in the OAuth token response and describes how the client uses the credential, e.g., `Bearer`.
- `typ` resides in the JOSE header and identifies the JWT type, e.g., `at+jwt` per RFC 9068.

Do not use these two fields interchangeably. A JWT access token can be presented in Bearer style, where Bearer is the usage method and JWT is the format.

### 5.5. Publishing Metadata and JWKS

The AS needs to provide information enabling the RS to identify the issuer and verification keys via configuration or trusted metadata. In the OAuth ecosystem, authorization server metadata can publish `issuer` and `jwks_uri` per RFC 8414.

The RS must authenticate the metadata source and secure the key-fetching process. Do not take URLs from `jku`, `x5u`, or other data inside the token and automatically trust fetched keys.

## 6. Resource Server Verification Contract

The RS is the party deciding whether to accept a JWT access token for the current request. Successfully parsing the token or matching a signature against an arbitrary key is not enough.

### 6.1. Verification Pipeline

```mermaid
flowchart TD
    A["Receive request + access token"] --> B["Check format / input bounds"]
    B --> C["Check typ = at+jwt"]
    C --> D["Select issuer and key from trusted config"]
    D --> E["Enforce algorithm allowlist"]
    E --> F["Verify JWS signature"]
    F --> G["Validate iss, aud, and mandatory claims"]
    G --> H["Validate exp, nbf, and timing policy"]
    H --> I["Check scope / cnf / additional state"]
    I --> J["Authorize operation and resource"]
    J --> K["Allow or deny"]
```

Steps may be performed in different internal orders, but all mandatory conditions must pass before the RS uses any claims for security decisions.

### 6.2. Step 1 — Validate Structure and Token Type

The RS enforces size and format limits, then verifies whether the token conforms to the access token profile supported by the API.

With RFC 9068, the `typ` header must identify the profile-compliant JWT access token type (`at+jwt`). This prevents mistakenly accepting an ID token, client assertion, or another JWT signed by the same issuer.

Do not use a single overly broad verifier to accept all JWTs. An OIDC ID token has a client audience; an access token has a resource server audience. Different token types must have separate validation rules.

### 6.3. Step 2 — Identify a Trusted Issuer

The RS matches `iss` against configured issuers. If a token declares an unapproved issuer, the RS rejects it. Do not trust an issuer merely because the token declares its name or URL.

Issuer details, metadata, and JWKS must be linked via configuration or verified discovery mechanisms. Do not allow token input data to expand the set of trusted sources.

### 6.4. Step 3 — Select Key and Algorithm

The RS:

1. Selects a key from a verified JWKS or key store.
2. Uses `kid` to locate the matching key when multiple keys exist.
3. Validates key type, intended use, and algorithm against policy.
4. Permits only configured asymmetric algorithms.
5. Rejects `alg: none`, unsupported algorithms, or invalid key/algorithm combinations.

Do not blindly use the algorithm proposed by the token. Do not treat keys embedded inside the token or fetched from arbitrary URLs as trusted keys.

### 6.5. Step 4 — Verify Signature

The RS verifies the JWS using the public key belonging to the trusted issuer. If the signature is invalid, the token is rejected. If no matching key is found or verification cannot proceed because the key source is unavailable, the RS must handle it safely (fail closed); never skip signature verification.

Signature verification proves the protected content matches the selected key. It does not yet prove the token is intended for this API or that the subject is authorized for the resource.

### 6.6. Step 5 — Validate Issuer, Audience, and Claims

The RS must:

- Match `iss` against the expected issuer.
- Confirm `aud` contains the identifier of the current resource server.
- Validate `sub`, `client_id`, `iat`, `exp`, and `jti` per profile and contract.
- Check `nbf` if the token includes this claim.
- Reject mistyped claims, missing mandatory claims, or claims failing profile constraints.

Audience must not be skipped merely because the signature is valid. If a token is intended for `orders-api`, another API such as `payments-api` must reject it unless it is itself listed in the audience and permitted by the contract.

### 6.7. Step 6 — Validate Timing

For `NumericDate` values:

- `exp` is a mandatory claim per the profile; at or after the expiration time, the token is no longer accepted.
- `iat` must be present and may be used to evaluate token age per policy.
- If `nbf` is present, the token must not be accepted before that timestamp.
- A small, bounded clock skew leeway agreed upon by the parties may be allowed.

Do not use a large leeway to mask time-synchronization bugs. Systems need synchronized clocks and clear skew-handling policies.

### 6.8. Step 7 — Validate Additional Claims and Constraints

The RS needs to check:

- Does `scope` match the API and operation?
- Is the client permitted to call this resource?
- Does the subject meet access conditions?
- Does `cnf` require sender-constrained proof?
- Is there revocation status or locked account status to check?
- Do extension claims have the proper data types and semantics per the contract?

Do not interpret custom claims such as `role`, `groups`, or `tenant` unless the AS and RS have agreed on meaning, issuing source, and mapping rules.

## 7. Audience: Binding the Token to the Right Resource Server

Audience is one of the most important boundaries of a JWT access token.

Example:

```json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "scope": "orders:read"
}
```

The token is issued for resource `https://api.example.org/orders`. When a payments API receives this token, it must not accept it simply because the issuer matches that of payment tokens.

### 7.1. Audience Is Not `client_id`

- `client_id` identifies the client to which the AS issued the token.
- `aud` identifies the resource server or resource permitted to receive the token.
- `sub` identifies the subject the token represents.

The three values may be distinct. Example:

| Claim | Value | Meaning |
| --- | --- | --- |
| `sub` | `account-42` | User/entity being represented |
| `client_id` | `shopping-client` | Application that requested the token |
| `aud` | `orders-api` | API permitted to accept the token |

The RS must not mistake the client for the resource server or the subject for the client.

### 7.2. Multi-Audience Tokens

A JWT can contain one or more audiences per the JWT specification. If a token has multiple audiences, each RS may accept it only if its own identifier appears in the permitted list and AS policy allows the token to be used across those resources.

Avoid issuing a single token with an overly broad audience just for the convenience of calling multiple APIs. Separating tokens by resource limits the blast radius if a token is leaked and clarifies each RS's responsibilities.

## 8. Scope and Authorization Decisions

### 8.1. Scope Is Granted Breadth, Not the Final Decision

The `scope` claim may contain a space-separated string of scopes, for example:

```json
{
  "scope": "orders:read orders:export"
}
```

Scopes must be defined in the contract between the AS and RS. Example:

| Scope | Meaning Under Hypothetical Contract |
| --- | --- |
| `orders:read` | Permitted to request reading order data |
| `orders:export` | Permitted to request exporting order data |
| `orders:write` | Permitted to request creating or updating orders |

Scope names carry no automatic universal meaning. The RS must map scopes to its own operations and business rules.

### 8.2. Scope Does Not Replace Resource-Level Checks

Suppose a token has `orders:read`. That does not mean the subject can read all orders. The RS may also need to check:

- Does the order belong to the subject or the subject's organization?
- Is the resource in a viewable state?
- Are there tenant or data-partitioning constraints?
- Are there additional security rules for sensitive data?

Example:

| Request | Token | Resource Policy | Result |
| --- | --- | --- | --- |
| Read an order belonging to the account | `orders:read` | Permitted | Allow |
| Read an order belonging to another account | `orders:read` | Not permitted | Deny |
| Update an order | `orders:read` | Insufficient operation permission | Deny |
| Read an order at the payments API | Wrong audience | Business permissions not evaluated | Deny |

### 8.3. Distinguishing Invalid Tokens from Insufficient Permissions

For bearer access tokens per RFC 6750, one can distinguish:

- **401 Unauthorized / `invalid_token`:** token missing, malformed, bad signature, expired, invalid issuer/audience, or unacceptable.
- **403 Forbidden / `insufficient_scope`:** token valid, but scope is insufficient for the operation.
- A token with a matching scope may still be denied by resource policy; the exact response depends on the API contract.

Do not leak sensitive details about keys, internal issuers, or validation mechanics to untrusted clients.

## 9. Sender-Constrained Access Tokens and the `cnf` Claim

Bearer tokens have a defining characteristic: anyone possessing the token string can attempt to present it. If copied, an attacker can use the token within its lifetime and granted scope.

Some profiles allow **sender-constrained tokens**, where the token is bound to a key or certificate of the presenting party. The `cnf` (confirmation) claim can carry binding key/proof details depending on the mechanism used.

Conceptual example:

```json
{
  "cnf": {
    "jkt": "<thumbprint-of-client-public-key>"
  }
}
```

This is an illustrative example of one key-binding style; proof generation and verification must follow the corresponding profile, such as DPoP. For mutual TLS, certificate binding is defined in the corresponding profile.

When a token contains `cnf`, the RS cannot merely verify the JWT signature and ignore the sender proof. The RS must verify that the current request demonstrates control over the corresponding key/certificate. Without valid proof, reject the request.

Sender constraints reduce the risk of stolen tokens being replayed elsewhere, though they do not eliminate all risks such as malware on the client, device compromise, or abuse while the key remains under an attacker's control.

## 10. Distinguishing JWT Access Tokens from OIDC ID Tokens

An authorization server/OpenID Provider may issue multiple types of JWTs. A resource server must not use a single shared validator relying solely on signatures.

| Criterion | JWT Access Token per RFC 9068 | OIDC ID Token |
| --- | --- | --- |
| Purpose | Accessing resources | Conveying authentication results to a client |
| Audience | Resource server/API | OIDC client |
| Header type | `at+jwt` per profile | Per OIDC ID token rules |
| Characteristic claims | `client_id`, scope, and access token claims | `nonce`, `auth_time`, `acr`, `amr` when applicable |
| Primary verifier | Resource server | OIDC client |
| Decision | Allow or deny resource access | Accept authentication result and manage client session |

An ID token with a valid signature is not an access token. The RS must reject an ID token if it does not satisfy the access token profile and audience required by the RS.

Explicit typing (`typ: at+jwt`), audience validation, and separate verification rules help prevent **cross-JWT confusion** — a scenario where a JWT valid in one context is misused in another.

## 11. Operational Key Management and Rotation

Profile-compliant JWT access tokens use asymmetric signatures. The AS holds the private key; the RS uses the corresponding public key.

### 11.1. Key Distribution Flow

1. The AS generates a key pair using an allowed algorithm.
2. The private key is protected in a secret vault or appropriately controlled environment.
3. The public key is published via JWKS/metadata from a trusted source.
4. The RS fetches and caches public keys per policy.
5. The AS signs JWTs with the private key; headers may carry `kid`.
6. The RS selects the public key by `kid` and verifies the signature.

### 11.2. Normal Key Rotation

A controlled key transition procedure:

1. Publish the new public key before using it for signing.
2. Ensure the RS has time to refresh its JWKS/cache.
3. Begin signing new tokens with the new private key.
4. Retain the old public key for the period needed to verify older still-valid tokens, accounting for cache/leeway.
5. Retire trust in the old key once no valid tokens remain to be verified.

### 11.3. Key Compromise

When a private key is compromised, an attacker can forge tokens with cryptographically valid signatures. The AS and RS must coordinate to:

- Stop using the compromised key for signing.
- Publish/deploy a new key via a trusted channel.
- Revoke trust in the compromised key at the RS with appropriate urgency.
- Assess tokens signed during the affected window.
- Revoke related sessions/credentials and require re-issuance if necessary.
- Monitor whether RS instances have updated their keys and caches.

Do not continue trusting a compromised key simply because tokens have remaining `exp` time.

## 12. Revocation, Expiration, and Token State

JWT access tokens are self-contained with claims, allowing the RS to verify them locally. However, that means tokens do not automatically reflect changes to permissions or account status.

### 12.1. Expiration

Once the current time reaches or passes `exp`, the RS must reject the token. Short lifetimes limit the exposure window of old tokens but increase re-issuance frequency.

### 12.2. Pre-Expiration Revocation

RFC 9068 does not turn JWTs into instantly self-revoking credentials. If revocation is needed, a system can use:

- A denylist keyed by issuer and `jti`.
- OAuth Token Introspection when supported by the AS.
- Session or account status checks.
- Revocation events to update RS caches.
- Revoking trust in the signing key during a key incident.

Each option has trade-offs. Caching introspection or denylists can introduce revocation visibility lag. If instant revocation is required, design the state-update path and fallback behavior when the status service is unavailable.

### 12.3. `jti` Does Not Automatically Prevent Replay

`jti` is a token identifier, not a replay-protection mechanism. Detecting token reuse in a given context requires storing usage state, checking nonces, or applying sender constraints per an appropriate profile.

## 13. Complete Contract Example Between AS and RS

Suppose an organization has:

- Authorization server: `https://authorization.example.org`.
- Client: `shopping-client`.
- Resource server: `https://api.example.org/orders`.
- Subject: `account-42`.
- Granted scope: `orders:read`.

### 13.1. Issued Token

```json
{
  "header": {
    "typ": "at+jwt",
    "alg": "RS256",
    "kid": "as-signing-key-2026-01"
  },
  "payload": {
    "iss": "https://authorization.example.org",
    "sub": "account-42",
    "aud": "https://api.example.org/orders",
    "client_id": "shopping-client",
    "iat": 1893456000,
    "exp": 1893456900,
    "jti": "at-7f31-2026",
    "scope": "orders:read"
  }
}
```

This is an illustrative structure to explain the contract, not a signed compact JWT.

### 13.2. Client Presents the Token

```http
GET /orders/987 HTTP/1.1
Host: api.example.org
Authorization: Bearer <jwt-access-token>
```

The client treats the access token as a credential string. It does not make authorization decisions by reading the payload.

### 13.3. Resource Server Evaluates

The RS verifies:

1. Header type is `at+jwt`.
2. Issuer is `https://authorization.example.org`.
3. Key is selected from the trusted JWKS and signature is valid.
4. Audience contains `https://api.example.org/orders`.
5. Mandatory claims are present and properly typed.
6. Token has not expired.
7. `client_id` and `sub` align with API policy.
8. Scope includes `orders:read`.
9. Subject has permission to view order `987` per current business data.

Only when all applicable conditions pass does the RS return data.

### 13.4. Rejection Scenarios

| Scenario | Rejection Reason |
| --- | --- |
| Token has `typ: JWT` rather than `at+jwt` | Fails required access token profile |
| Invalid signature | Content cannot be verified with a trusted key |
| `iss` differs from configured issuer | Untrusted issuing source |
| `aud` is `payments-api` | Token not intended for the current resource server |
| Missing `client_id` or `jti` | Missing mandatory claim per profile |
| `exp` has passed | Token expired |
| Missing `orders:read` | Valid token, but insufficient scope |
| Has scope, but order belongs to another tenant | Resource policy denies access |
| Has `cnf`, but proof is invalid | Failed to demonstrate control of bound key |

## 14. Common Implementation Mistakes

1. **Treating every JWT as an access token:** ignoring `typ`, audience, and profile.
2. **Verifying only the signature:** omitting checks for issuer, audience, lifetime, and mandatory claims.
3. **Using ID tokens for APIs:** confusing client audience with resource server audience.
4. **Ignoring `client_id`:** failing to distinguish the client calling the API from the subject represented.
5. **Treating scope as absolute permission:** skipping resource-level permissions and business rules.
6. **Trusting `kid` or key URLs from the token:** expanding trust anchors based on untrusted input.
7. **Failing to manage key lifecycle:** lacking key rollover, cache policies, or compromised-key response procedures.
8. **Assuming `jti` automatically prevents replay:** lacking corresponding state or verification mechanisms.
9. **Issuing overly broad audiences:** allowing one token to be used across unintended APIs.
10. **Stuffing too many claims into the payload:** increasing size and exposing unnecessary data.
11. **Clients parsing access tokens to make authorization decisions:** coupling to internal structure and misinterpreting claims.
12. **Using one validator for all JWTs:** increasing cross-JWT confusion risk.

## 15. Contract Checklist for Authorization Server and Resource Server

### Authorization Server

- [ ] Agreed with resource servers on using RFC 9068.
- [ ] Header includes `typ: at+jwt` and an allowed asymmetric algorithm.
- [ ] Token contains all mandatory claims: `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`.
- [ ] Audience is constrained to the appropriate resource server.
- [ ] Scope and extension claims are issued per policy, not client self-declarations.
- [ ] Private signing keys are protected and have rotation/incident-response procedures.
- [ ] Public keys are published via trusted metadata/JWKS.
- [ ] Token lifetime matches risk and operational needs.
- [ ] Policies exist for revocation, refresh, and permission changes.

### Resource Server

- [ ] Accepts only the proper access token type/profile.
- [ ] Validates `typ`, issuer, and audience.
- [ ] Uses only algorithms and keys within the trusted policy.
- [ ] Verifies signature before using claims.
- [ ] Checks mandatory claims, timing, and data types.
- [ ] Interprets scope per contract and checks resource-level permissions.
- [ ] Verifies proof if the token has a sender constraint via `cnf`.
- [ ] Has policies for revocation, caching, key rotation, and dependency failures.
- [ ] Returns appropriate errors: distinguishing invalid tokens from valid tokens with insufficient permissions.
- [ ] Does not log raw access tokens.

### Client

- [ ] Treats access tokens as credentials and does not depend on internal structure.
- [ ] Sends tokens only to the right resource server over secure channels.
- [ ] Does not send ID tokens or refresh tokens in place of access tokens.
- [ ] Protects tokens in storage and avoids logging or placing tokens in URLs.
- [ ] Handles expiration and re-issuance requests per protocol.

## 16. Conclusion

RFC 9068 turns "a JWT used as an access token" into a **verifiable contract** between the authorization server and resource server. The AS is responsible for issuing tokens of the right type, issuer, audience, claims, and signature. The RS is responsible for verifying profile, keys, algorithms, claims, timing, scope, and resource permissions.

The most important point is not stopping at signature verification. A valid access token must be **the right type, right issuer, right audience, within its valid lifetime, and compliant with API policy**. The client only needs to protect and present the credential properly; trust and authorization decisions reside at the resource server.

RFC 9068 is a profile for systems choosing JWT access tokens. OAuth 2.0 still permits opaque access tokens; format selection must be based on distributed verification, revocation, key management, and operational requirements.

## Standards and Further Reading

- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): primary profile for JWT access tokens.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of access token, client, authorization server, and resource server.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer access tokens and error handling.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing and integrity verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer metadata and JWKS URI.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security best practices and preventing token confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting token status.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to proof of key possession.
