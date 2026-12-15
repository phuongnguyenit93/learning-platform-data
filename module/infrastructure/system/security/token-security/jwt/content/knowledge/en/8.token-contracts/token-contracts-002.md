# Allowlists of Valid Issuers, Audiences, and Token Types

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** General JWT security knowledge at the system and protocol level, independent of Java, Spring, or any specific framework.

A service may successfully verify the signature of a JSON Web Token (JWT) and still **not be allowed to accept** that token. For example, the same identity system may issue both an ID token for a login application and an access token for an API. Both tokens can carry valid signatures and identify the same user, yet they are meant for **different recipients and purposes**. Allowing them to be substituted for one another leads to authentication or authorization flaws.

Therefore, every token-validating party needs an **explicit allowlist** specifying:

1. **Issuer:** Who is allowed to sign/issue tokens that the service trusts?
2. **Audience (intended recipient):** Which exact application or resource must the token be issued for?
3. **Token type / token profile:** Which type of JWT does the service accept for that specific function?

**Foundational rule:** A token is valid at a receiving endpoint only when the **combination of issuer + audience + token type** is allowed by that endpoint's contract, while also satisfying cryptographic, temporal, permission, and other business constraints. Never check each field in isolation and assume all combinations of them are valid.

## 1. Distinguishing the Three Lists

| List | Representation in JWT | Question to answer | Example |
|---|---|---|---|
| Allowed issuers | Standard **iss** claim | Which trusted source issued the token? | https://id.example.com |
| Allowed audiences | Standard **aud** claim | Which application/API was the token issued for? | https://api.orders.example.com |
| Allowed token types | **typ** in JOSE header; standard profile or custom claim per contract | Does the token serve login, API invocation, or another workflow? | **at+jwt**, **token_use: access** |

**iss** and **aud** are two claims defined in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). **typ** is a JOSE/JWT header parameter describing the object type. Certain standard profiles, such as [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) for OAuth 2.0 JWT access tokens, define specific rules for **typ** and claims. Fields like **token_use**, **purpose**, or **token_kind** are **system-specific conventions**, not mandatory claims across all JWTs.

### 1.1. Issuer Is Not Audience

- **iss** is the identifier of the issuing entity, such as the identity server **https://id.example.com**.
- **aud** is the identifier of the party the token is intended for, such as the orders API **https://api.orders.example.com**.
- **sub** indicates which user/entity the token is about and does not replace **aud**.

One issuer can mint tokens for multiple APIs. The orders API should accept only tokens whose **aud** matches itself, even when the inventory API also trusts that same issuer.

### 1.2. Token Type Is Not Permissions

- **Token type** answers: is this an access token, ID token, recovery token, or another contract-permitted type?
- **scope / permissions** answer: within that permitted purpose, which actions may the user or application perform?
- **Object-level authorization** answers: is reading order #123 belonging to customer A allowed?

Scope **orders:read** is insufficient if the token has the wrong audience or wrong type. Conversely, the right audience and token type are still insufficient if the required scope or target resource permission is missing.

## 2. Designing the Trusted Issuer List

### 2.1. Identifiers and Key Sources Must Be Coupled

The recipient should store an environment-specific list of issuers, for example:

| Environment | Expected issuer | Trusted configured public key source |
|---|---|---|
| Production | https://id.example.com | https://id.example.com/.well-known/jwks.json |
| Staging | https://id.staging.example.com | https://id.staging.example.com/.well-known/jwks.json |

URLs in this lesson are illustrative examples, not real service addresses. Key source information must come from **trusted configuration or an established trusted discovery mechanism**; never arbitrarily fetch keys from any address declared by an unverified token.

An issuer record should specify at a minimum:

| Attribute | Meaning |
|---|---|
| **issuer_id** | Exact accepted **iss** string |
| **key_source** | Authorized key source or key set for the issuer |
| **accepted_algorithms** | Allowed signature algorithms for the issuer/key |
| **supported_profiles** | Token types the issuer may mint and the recipient expects to process |
| **environment** | Environment boundary, such as production or staging |
| **rotation_policy** | How keys are updated and how unexpired tokens are handled during rotation |

Security notes:

- Compare **iss** using the agreed exact-match rule, not substring search or prefix matching. Two identifiers differing in path, trailing slash, or subdomain are not implicitly equivalent.
- The key used to verify the signature must belong to the **exact issuer**. If multiple issuers use the same **kid** value, never treat **kid** as a globally unique key identifier across the system.
- Restrict algorithms via configuration; do not accept an algorithm merely because **alg** in the header requests it. Avoid accepting **alg: none** at endpoints requiring signed tokens or confusing symmetric and asymmetric algorithms.
- If multiple issuers exist, using an unverified **iss** or **kid** as a *hint to pick a candidate from the allowlist* is acceptable, but treat values as trustworthy only after signature verification and contract matching.
- Never automatically trust parameters such as **jku**, **x5u**, or similar URLs supplied by a token to decide where to fetch keys.

### 2.2. Multiple Issuers Do Not Mean Trusting All of Their Tokens

A service may accept tokens from two identity providers, yet not necessarily allow every token type or every audience from both. The contract should explicitly describe **each allowed combination**:

| Receiving endpoint | Allowed issuer | Required audience | Allowed type |
|---|---|---|---|
| Orders API | https://id.example.com | https://api.orders.example.com | JWT access token per API profile |
| Partner API | https://partner-id.example.org | https://api.partner.example.com | JWT access token per partner integration profile |

Do not infer from the partner API trusting **partner-id.example.org** that the orders API also automatically trusts that issuer. If multiple issuers can share the same **sub**, user identity must typically be scoped within the **issuer context**, such as the (**iss**, **sub**) pair, to avoid conflating two distinct principals.

## 3. Designing the Allowed Audience List

### 3.1. Audience Is the Recipient Identifier, Not a Username

Per RFC 7519, **aud** can be a string or an array of strings. Example payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com"
}
~~~

The orders API accepts this only if **aud** contains the exact identifier configured for that API. The inventory API must reject this JWT even though it shares the same issuer and public key set.

Multi-audience case:

~~~json
{
  "aud": [
    "https://api.orders.example.com",
    "https://api.reports.example.com"
  ]
}
~~~

Both APIs **can** be listed as recipients, but each API must independently verify its own **aud**, token type, and corresponding permissions. Minting tokens valid for multiple APIs widens the blast radius if exposed; prefer narrow audiences whenever feasible and appropriate.

### 3.2. Rules per Application and API

| Receiving endpoint | Expected audience | Tokens to accept | Tokens to reject |
|---|---|---|---|
| OIDC web application | Application's **client_id**, e.g., **storefront-web** | ID tokens issued for the client per OIDC | ID tokens issued for another client; access tokens used as ID tokens |
| Orders API | https://api.orders.example.com | Access tokens for the orders API | Web app ID tokens; access tokens for other APIs |
| Inventory API | https://api.inventory.example.com | Access tokens for the inventory API | Access tokens dedicated to the orders API |
| Email verification service | Contract-defined verification endpoint/service identifier | Purpose-matched email verification tokens | Misrouted access tokens or reset tokens |

For an **OIDC ID token**, the client typically must verify that **aud** matches its own **client_id** and perform other applicable OIDC checks such as **azp**, **nonce**, signature, and expiration. For a resource API, the audience is typically the identifier of the API/resource itself. These two contexts do not share the same audience list.

### 3.3. Incorrect Matching Patterns

Avoid rules such as:

~~~text
WRONG: aud contains substring "orders"            -> accept
WRONG: aud starts with "https://api."             -> accept
WRONG: issuer is valid so skip aud check          -> accept
WRONG: client_id is valid so skip aud check
~~~

Meaningfully correct rule:

~~~text
RIGHT: aud is a string matching the recipient's allowed identifier
OR:    aud is an array containing that exact identifier
AND:   the combination issuer + audience + token type is permitted by the contract
~~~

If the contract requires a single audience or prohibits multi-audience tokens, enforce that condition as well. **aud** being an array does not automatically authorize issuing one token for arbitrary cross-system reuse.

## 4. Designing the Allowed Token Type List

JWT is a **claim-carrying format**; not all JWTs serve the same purpose. Sharing JSON structure and the same signing algorithm does not make different token types equivalent.

| Type or profile | Appropriate recipient | Distinguishing criteria | Notes |
|---|---|---|---|
| **OAuth 2.0 JWT access token** | Target resource server/API | RFC 9068 profile uses **typ: at+jwt** or **application/at+jwt**, plus **aud**, **iss**, **client_id**, **scope**, and profile fields | API must verify the full profile, not just see **scope** |
| **OpenID Connect ID token** | OIDC relying party/client | OIDC claims, **aud** usually client ID; **nonce** and **azp** when rules require | Do not use as an API access token |
| **Password reset token as JWT** | Designated recovery service | Recovery service audience, custom purpose like **purpose: password_reset**, request state | Requires short lifetime and replay protection; custom design, not a mandatory standard JWT type |
| **Email verification token as JWT** | Email verification endpoint | Audience, purpose, email/transaction bound to verification attempt | Typically requires invalidation after use |
| **Service-to-service JWT access token** | Target API | API audience, access token type, client/service identity, and granted permissions | Does not automatically grant end-user permissions |

**Refresh tokens are not necessarily JWTs**: in OAuth, they may be opaque strings. Refresh tokens are sent to the authorization server per the protocol, never used directly to call resource APIs. If a system chooses JWT for refresh tokens, it must still define dedicated acceptance, replay-protection, and revocation contracts.

### 4.1. Meaning of the typ Header

JWT header:

~~~json
{
  "alg": "RS256",
  "kid": "key-2026-01",
  "typ": "at+jwt"
}
~~~

This example illustrates a JWT access token conforming to the **typ** portion of the RFC 9068 profile. In other profiles, **typ** may have different values, be optional, or follow custom naming rules. The generic value **typ: JWT** indicates only the general format and **does not sufficiently distinguish** access tokens from ID tokens or business JWTs.

Consequently, recipients must verify **typ** according to the token profile they support; if the profile includes a custom purpose claim like **token_use** or **purpose**, verify that claim **after the token is verified**. Never rely solely on an unverified header field to grant authorization.

### 4.2. Allowlists Should Derive from Endpoint Function

Example of a system with three receiving endpoints:

~~~text
orders-api:
    accept: JWT access token issued for orders-api
    reject: ID token, reset token, access token for inventory-api

oidc-web-client:
    accept: OIDC ID token issued for this client
    reject: ID token for another client; access token used in place of ID token

account-recovery:
    accept: recovery token defined by recovery contract
    reject: ID token, access token, email verification token
~~~

**Default deny** any type not on the list. Do not implement a single shared validator that only verifies signatures and broadcasts an “authenticated” flag to every type of endpoint: each endpoint must enforce its own profile.

## 5. Building a Contract Registry per Receiving Endpoint

A **token contract registry** documents the set of allowed combinations. It may be a design document or version-controlled configuration; it does not necessarily require a separate runtime registry service.

### 5.1. Sample Contract Table

| Contract ID | Receiving endpoint | Exact issuer | Exact audience | Token profile |
|---|---|---|---|---|
| **orders-access-v1** | Orders API | https://id.example.com | https://api.orders.example.com | RFC 9068 access token, **typ: at+jwt** |
| **inventory-access-v1** | Inventory API | https://id.example.com | https://api.inventory.example.com | RFC 9068 access token, **typ: at+jwt** |
| **web-id-v1** | Storefront OIDC client | https://id.example.com | **storefront-web** | OIDC ID token |
| **recovery-reset-v1** | Account recovery endpoint | https://id.example.com | https://account.example.com/recovery | JWT per **password_reset** contract |
| **partner-reports-v1** | Partner Reports API | https://partner-id.example.org | https://api.partner.example.com/reports | JWT access token per partner contract |

The table allows two contracts to share an issuer while having **different audiences or token types**. It also allows one endpoint to have multiple contracts when intentionally supporting multiple issuers/profiles; in that case, every condition of **a single contract** must be satisfied in full.

### 5.2. Illustrative Configuration Sample

~~~yaml
# CONCEPTUAL example; not the configuration format of a specific library.
contracts:
  orders-access-v1:
    receiver: orders-api
    issuer: "https://id.example.com"
    allowed_signature_algorithms: ["RS256"]
    trusted_jwks: "https://id.example.com/.well-known/jwks.json"
    audience: "https://api.orders.example.com"
    token_profile: "oauth2-jwt-access-rfc9068"
    accepted_typ: ["at+jwt", "application/at+jwt"]
    authorization:
      required_scope_for_read: "orders:read"
      resource_policy: "caller_can_read_requested_order"

  recovery-reset-v1:
    receiver: account-recovery
    issuer: "https://id.example.com"
    allowed_signature_algorithms: ["RS256"]
    trusted_jwks: "https://id.example.com/.well-known/jwks.json"
    audience: "https://account.example.com/recovery"
    token_profile: "application-password-reset-jwt"
    required_purpose: "password_reset"
    replay_policy: "single_use"
~~~

For the RFC 9068 access token contract, the **accepted_typ** list illustrates both forms accepted by the profile. The recovery contract is an **application convention**: it must clearly define how to distinguish the token, mandatory claims, **jti** handling, and recovery request state; do not derive it from RFC 9068.

**Avoid confusing independent lists with combination lists:** Storing 3 issuers, 5 audiences, and 4 token types separately and checking whether each field belongs to a global list can accidentally allow \(3 \times 5 \times 4\) combinations, when only a few are valid. The registry must bind them by **contract ID/receiving endpoint**, not take an arbitrary Cartesian product.

### 5.3. Attributes to Include Beyond the Core Triad

| Attribute | Why it is needed |
|---|---|
| **Receiver and owner** | Clarifies which service performs validation and who owns the contract |
| **Algorithms/key source** | Prevents accidentally trusting signatures or keys from another issuer |
| **Validity window** | Enforces **exp**, **nbf**, **iat** per profile and policy; bounds clock skew |
| **Scopes and resource permissions** | Prevents a valid token type from being used beyond its authorization |
| **Tenant / environment** | Separates customers, organizations, and staging/production when needed |
| **Replay protection/revocation** | Crucial for single-use tokens, sensitive workflows, or tokens needing early invalidation |
| **Failure and monitoring rules** | Fail safely and log reasons in a controlled manner to detect misconfiguration/abuse |
| **Versioning/change process** | Enables controlled rollout when adding new issuers, audiences, or profiles |

## 6. Verification Flow Against a Specific Contract

~~~mermaid
flowchart TD
    A[Receive token at an endpoint] --> B[Select contract set configured for this endpoint]
    B --> C[Parse untrusted structure]
    C --> D[Select candidate issuer/key from trusted set]
    D --> E{Signature and algorithm valid?}
    E -->|No| R[Reject]
    E -->|Yes| F{iss matches contract issuer?}
    F -->|No| R
    F -->|Yes| G{aud matches same contract recipient?}
    G -->|No| R
    G -->|Yes| H{Correct token type and profile?}
    H -->|No| R
    H -->|Yes| I{Expiration, permissions, and other constraints valid?}
    I -->|No| R
    I -->|Yes| J[Allow corresponding operation]
~~~

The diagram depicts a conceptual verification order; implementations may order side-effect-free checks per library/protocol, but **must never use unverified claims to grant permissions**.

Contract-based verification pseudocode:

~~~text
validate(token, receiver, operation):
    contracts = trustedRegistry.forReceiver(receiver)
    reject if no contract exists for receiver

    header, claims = parseAsUntrusted(token)
    reject if format or size is invalid

    for contract in contracts:
        if header.alg not in contract.allowedAlgorithms:
            continue
        keys = trustedKeysFor(contract.issuer, header.kid)
        if signature cannot be verified with valid key/algorithm:
            continue
        if claims.iss != contract.issuer:
            continue
        if claims.aud does not contain exact contract.audience:
            continue
        if not matching contract.tokenProfile:
            continue
        if time claims and required claims are invalid:
            continue
        if scope, tenant, resource permissions, or workflow constraints fail:
            continue
        return ACCEPT

    return REJECT
~~~

Each iteration tests **one complete contract**; never mix a matching issuer from contract A with a matching audience from contract B and a matching token type from contract C.

### 6.1. Pitfalls to Avoid During Implementation

- **Do not use an unverified JWT payload** to establish identity, grant privileges, pick a tenant, or decide business actions.
- **Do not fetch keys from arbitrary URLs provided in the header.** Use only sources authorized for the expected issuer, controlling protocols and access to key sources.
- **Do not choose algorithms solely from the header.** Bind algorithms to keys and contracts; prohibit algorithm switching that bypasses verification.
- **Do not forward a token to another resource merely because the issuer matches.** If a service needs to call API B, use an appropriate token issuance/exchange mechanism for audience B.
- **Do not assume a signed JWT keeps its contents confidential.** Standard signed JWT payloads can be read after Base64url decoding. If confidentiality is required, use appropriate encryption/distribution protocols; if using JWE, the recipient must decrypt and authenticate per policy before evaluating claims.
- **Do not route refresh tokens or other business tokens through the access token validator** unless an explicitly designed new contract exists with independent verification conditions.

## 7. Real-World Scenarios and Test Cases

Suppose a system has:

- Production issuer **https://id.example.com**.
- Web client with **client_id = storefront-web**.
- Orders API with audience **https://api.orders.example.com**.
- Inventory API with audience **https://api.inventory.example.com**.
- Account recovery endpoint with audience **https://account.example.com/recovery**.

The system signs access tokens with the appropriate key and maintains distinct token types. Expected outcomes:

| Case | Presented token | Receiving party | Outcome | Deciding condition |
|---|---|---|---|---|
| A | Access token with valid **iss**, **aud**, **typ**, expiration, and scope | Orders API | **May accept** | Still requires permission check on the specific order |
| B | Access token for Inventory API | Orders API | **Reject** | Wrong audience |
| C | ID token for **storefront-web** | Orders API | **Reject** | Inappropriate type and audience |
| D | Access token for Orders API | OIDC web client at ID token check | **Reject** | Access token is not an ID token |
| E | Validly signed password reset token | Orders API | **Reject** | Wrong type and recipient |
| F | Access token with valid audience but **iss** is staging issuer | Production Orders API | **Reject** | Issuer outside production allowlist |
| G | Token with valid **iss/aud/typ**, but algorithm outside allowlist | Orders API | **Reject** | Signature verification policy |
| H | Token with valid **iss/aud/typ**, missing **orders:create** | Create order endpoint | **Reject** | Missing operation permission |
| I | Token with all required claims valid but expired | Orders API | **Reject** | **exp** |
| J | Token with **aud** array containing Orders API; profile permits multi-audience | Orders API | **May accept** | Must continue checking type/scope/permissions |
| K | Token with **aud** matching by prefix but not exact string | Orders API | **Reject** | Unsafe audience matching |
| L | Token matches issuer and audience from contract A, but token type is only allowed in contract B | Orders API | **Reject** | Do not mix conditions across contracts |

### 7.1. Multi-Issuer and Multi-Tenant Scenarios

A SaaS platform may allow enterprise customers to use different issuers. Each new issuer must be approved and bound to the right clients, audiences, organization, and validation policies. Never:

- Auto-register an issuer taken from the **iss** field of a user-submitted JWT.
- Use **sub** without an issuer to globally identify all users across all organizations.
- Treat “issuer belongs to a trusted partner” as sufficient to grant partner privileges across every tenant or every API.

If an API serves multiple tenants, add conditions identifying the request's tenant and resource access permissions. **aud** usually distinguishes the receiving service, whereas per-tenant data permissions require separate authorization policies.

### 7.2. Controlled Allowlist Changes

When adding an issuer, audience, or token type:

1. Identify the **business justification** and the **receiving endpoints** affected.
2. Finalize issuer identifier, key source, algorithms, audience, token profile, and environment boundaries.
3. Add or update **each specific contract**; assess whether the change unintentionally widens the trust boundary.
4. Write positive tests accepting valid tokens and **negative tests** for boundary-adjacent tokens.
5. Coordinate deployment between issuer and recipients; monitor audience/type/issuer errors post-release.
6. When retiring an issuer/key/token type, define a deprecation path along with a policy for unexpired legacy tokens.

Do not turn adding a new token type into “disabling **aud** checks” or “accepting any **typ**”. Any backward-compatibility exception must be documented as a separate, bounded contract with a retirement plan.

## 8. Token Contract Completion Checklist

Before putting a JWT-accepting endpoint into production, verify **yes** for each item:

- [ ] Have the exact **issuers** trusted in each environment been enumerated?
- [ ] Does each issuer have an appropriate **key source**, **algorithms**, and key rotation policy?
- [ ] Does each application/API know its exact **audience** and validate both string and array forms per the contract?
- [ ] Have valid **token profiles/types** been listed for each receiving endpoint?
- [ ] Do token types have distinct verification rules, with unsupported types rejected by default?
- [ ] Does each contract bind **issuer + audience + token type**, rather than checking three independent global allowlists?
- [ ] Are expiration, scopes, object permissions, tenant, and token state verified where required?
- [ ] Have at least wrong issuer, wrong audience, wrong type, wrong algorithm, expired token, and insufficient permission cases been tested?
- [ ] Are processes for contract changes, issuer onboarding, and environment retirement clearly assigned?
- [ ] Does validation avoid relying on unverified claims or sender-specified key sources?

**Key takeaway:** The issuer list states **which issuers are trusted**; the audience list states **which party may receive the token**; the token type list states **what purpose the token is accepted for**. A token clears the entry gate only when **all three conditions match together within a single concrete contract**. Only then should full validity windows and task-level permissions be evaluated.

### References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): The **iss**, **aud**, **sub**, **exp**, **nbf**, **iat**, and **jti** claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Algorithm restrictions, issuer/audience validation, explicit per-type JWT rules, and preventing token confusion.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and **typ: at+jwt**.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, audience/client rules, and OIDC checks.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): How clients indicate target resources to help issue access tokens with appropriate audiences.
