# Defining Token Purpose and Authorized Recipients

> **Scope:** Security – JSON Web Token (JWT) · **Chapter:** Token Contracts. Content applies to systems using JWT in general, independent of programming language or framework.

A JWT with a valid signature **does not mean** that every system trusting the issuer is allowed to accept that JWT. A token may be issued to access an orders API, confirm a login at an application, recover an account, or verify an email address. If recipients only verify the signature while ignoring **what the token was created for** and **who is permitted to accept the token**, a token used properly in one context may be wrongly accepted in another.

A **token contract** specifies in advance the issuance conditions, valid recipients, purpose, permissions, and validation rules. It serves as the trust boundary that both the issuer and the recipients must follow.

## 1. Goals of a Token Contract

After this lesson, the reader should be able to:

- Distinguish between the **issuer**, **subject**, **audience**, **calling application**, and **permissions** of a token.
- Bind each token type to a specific purpose and authorized consumers.
- Design validation rules so that a JWT with a valid signature but the wrong purpose or wrong recipient is still rejected.
- Identify and prevent token misuse across APIs, applications, and business workflows.

### 1.1. Five Questions That Must Be Answered

| Question | Element in the contract | Example |
|---|---|---|
| Who issued the token? | **Issuer** – **iss** claim | Identity server at https://id.example.com |
| Who or what entity is the token about? | **Subject** – **sub** claim | User user-42 or a service account |
| Which party is allowed to receive the token? | **Audience** – **aud** claim | Orders API https://api.orders.example.com |
| What was the token issued for? | **Token type / purpose** – **typ** header, contract-defined purpose claim, or specific token profile | API access; password reset |
| What operations does the token allow? | **Scopes / permissions** and service-side policy | orders:read, orders:create |

**Purpose differs from permissions:** “This token is an access token for the orders API” is the purpose and usage context; “allowed to read orders” is a specific permission within that context. Permission checks do not replace purpose checks.

**Recipient differs from subject:** **sub** indicates who the token is about; **aud** indicates which service or application the token is intended for. A JWT with a valid **sub** does not mean every API is allowed to accept that token.

## 2. Fields Representing Usage Boundaries

### 2.1. Issuer: Trust Only Identified Issuers

The **iss** claim is the identifier of the issuer. Recipients must maintain a configured list of trusted issuers, verify the signature using keys appropriate for that issuer, and then check the actual **iss** value.

Do not automatically trust an issuer, key retrieval URL, or algorithm simply because it appears in an unverified JWT. The **iss**, **kid**, and header fields may be read beforehand to look up candidate keys **within the configured allowlist**, but they only become trustworthy data after the verification process completes.

### 2.2. Audience: Identify the Exact Allowed Recipient

The standard **aud** claim in a JWT describes the intended recipients. Per RFC 7519, the value can be a string or an array of strings.

For example, the orders service accepts a token only when **aud** contains the service's own identifier:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com"
}
~~~

An inventory API with identifier **https://api.inventory.example.com** must reject the token above, even if the token is signed by the same issuer that the inventory API trusts. Never skip audience validation just because two APIs belong to the same organization.

When designing audiences:

- Use **stable, explicit, and consistent** identifiers between the issuer and the verifier (URIs or resource identifiers by convention).
- Perform **exact** matching against the configured audience. Do not rely on substring checks, domain prefixes, or broad pattern matching.
- If **aud** has multiple values, a service may accept the token only when its own identifier is actually present; policy must still verify purpose and permissions. For high-sensitivity systems, consider issuing separate tokens per resource to limit exposure scope.
- Do not use **aud** to represent a list of users, roles, or individual allowed operations. Those are separate concepts.

### 2.3. Purpose / Token Type: Prevent Swapping Between JWT Types

JWT does not have a single standard claim named “purpose” mandatory for all systems. Purpose is usually determined by the **token profile**, **typ** in the JOSE header, and/or a custom claim with a consistent convention, such as **token_use: "access"** or **purpose: "password_reset"**.

- **typ** distinguishes the JWT object type. For example, the OAuth 2.0 JWT access token profile (RFC 9068) uses **at+jwt** or **application/at+jwt**. The generic string **JWT** is not sufficient to distinguish an access token from all other JWTs.
- **token_use** or **purpose** is a system-defined claim convention, **not a standardized purpose claim name in RFC 7519**. If used, the issuer and recipients must agree on the exact meaning, values, and validation locations.
- Each token type needs **distinct validation rules**. This does not mean every token type must share the same **typ** value or the same custom claim; each must follow the contract and applicable standard for its type.

Do not treat a self-asserted **purpose** string as sufficient security. It only holds value when inside a token whose signature, issuer, audience, lifetime, and other conditions have been verified.

### 2.4. Subject, Calling Application, and Permissions

The following fields provide additional context but do not replace **iss**, **aud**, and purpose:

| Field / concept | Purpose | What must not be inferred |
|---|---|---|
| **sub** | Identifies the user or entity the token represents | Not the identifier of the receiving API |
| **client_id** | Identifies the OAuth client in profiles/tokens that define this field | Does not by itself prove the client holding the token is a valid subject |
| **azp** | Authorized party in certain contexts, notably OpenID Connect ID tokens | Does not replace **aud** |
| **scope** | Granted permissions, typically a space-delimited string of scopes in OAuth | Does not determine which API the token belongs to when **aud** is missing |
| **roles / permissions** | Permissions under the application's model, if present | Not implicitly valid across all services |
| **tenant_id** (if used) | Organization/customer scope in multi-tenant systems | Does not replace resource or **aud** checks |
| **cnf** (if used) | Confirmation data binding a token to a key/device under supported profiles | Meaningless if the recipient does not verify proof of possession |

Business fields such as **roles**, **permissions**, **tenant_id**, and **purpose** must be clearly defined in the contract; field names and data types do not automatically establish a universal standard.

## 3. Classifying Tokens by Purpose and Consumer

| Token type | Primary purpose | Authorized recipient | Key conditions to check |
|---|---|---|---|
| **Access token** | Call APIs or access protected resources | Resource server/API with matching **aud** | Issuer, signature, audience, expiration, token type profile, scopes/permissions |
| **ID token** (OpenID Connect) | Convey user authentication information to a client application | Client application with **client_id** matching **aud**, per OIDC rules | Do not use directly in place of an access token at an API; validate **nonce**, **azp**, and other OIDC conditions when applicable |
| **Refresh token** | Request a new access token from the authorization server | Authorization server/token endpoint by design | May be an opaque string or JWT; must not be accepted by resource APIs as an access token |
| **Password reset token** | Prove authorization to execute a password reset workflow | Designated account recovery handler | Correct purpose, short lifetime, single-use, bound to recovery request |
| **Email verification token** | Confirm control over an email address | Designated email verification endpoint | Correct purpose, matching email/workflow, replay protection |
| **Service-to-service access token** | One service calling another service | Target API specified in **aud** | Caller identity, machine-oriented scopes, environment and resource controls |

**Note:** Not every token is a JWT. Choosing a JWT, an opaque token, or a single-use code depends on revocation, security, operational, and protocol requirements. The table describes **usage contracts**; it does not require turning every token type into a JWT.

### 3.1. Example Access Token Contract for an Orders API

Illustrative JOSE header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "issuer-key-2026-01"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "client_id": "storefront-web",
  "token_use": "access",
  "scope": "orders:read orders:create",
  "iat": 1794800000,
  "nbf": 1794800000,
  "exp": 1794803600,
  "jti": "token-7f19"
}
~~~

This is only an **illustrative JSON header and payload**, not a signed JWT. The timestamps merely demonstrate NumericDate format (seconds since Unix epoch), not a real token for use. The OAuth JWT access token profile has its own requirements; the **token_use** field here is an **additional system convention**, not a mandatory field in RFC 9068.

The orders API checks at least:

1. Signature, algorithm, and key are accepted per issuer configuration.
2. **iss** matches the trusted issuer.
3. **aud** contains the exact orders API identifier.
4. Token type matches the contract: in this example, **typ = at+jwt** and **token_use = access**.
5. **exp**, **nbf**, and time bounds are valid.
6. If the endpoint requires **orders:read** or **orders:create**, the token must carry the corresponding scope; at the same time, verify whether the user is allowed to access the **specific order**.

The last point is essential: a token with scope **orders:read** does not mean the user may read anyone's orders.

### 3.2. Example Password Recovery Contract

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://account.example.com/recovery",
  "purpose": "password_reset",
  "exp": 1794800900,
  "jti": "reset-request-912"
}
~~~

The account recovery endpoint accepts only a token issued for **recovery**, with **purpose = password_reset**, not expired, and with **jti** matching an active/unused request. After a successful password reset, the system invalidates the request to prevent reuse.

The orders API must reject this token even when the issuer and signature are valid, because neither **aud** nor **purpose** belongs to the access token contract. If a real system chooses an opaque token for recovery, the principles of purpose binding and single use still apply.

## 4. Designing the Contract on Both Issuer and Recipient Sides

The workflow must be consistent from issuance to verification:

~~~mermaid
flowchart LR
    R[Application requests token] --> I[Issuer validates request]
    I --> C[Select token type, audience, permission scope]
    C --> S[Sign token per contract]
    S --> U[Caller sends token to target]
    U --> V[Recipient verifies signature, issuer, audience, type, lifetime]
    V --> A{Matches contract?}
    A -->|No| X[Reject]
    A -->|Yes| P[Check scope and resource permissions]
    P --> D{Operation permitted?}
    D -->|Yes| O[Execute request]
    D -->|No| X
~~~

### 4.1. Decisions the Issuer Must Make Upfront

1. **Token type:** access, ID, recovery, email verification, or another type.
2. **Recipient:** exact audience identifier; do not default to an overly broad audience for “system-wide sharing”.
3. **Purpose:** token type/profile and custom claims if used; do not apply the same rule set to incompatible purposes.
4. **Identity and permissions:** subject, client, and minimum required scopes or permissions.
5. **Lifecycle:** start and expiration times, revocation/replay-protection requirements, and user or transaction binding when needed.
6. **Signing method:** algorithm and key per policy; key rotation plan.

In OAuth 2.0, a client may request a target resource using a **resource indicator**; the authorization server is responsible for deciding the actual audience placed into the access token. The resource server must check the **aud** of the received token, never treating the client's request parameter as a substitute proof.

### 4.2. Recipients Must Maintain an Independent Validation Policy

Illustrative logical contract for the orders API:

~~~yaml
token_contract: orders-api-access
trusted_issuers:
  - https://id.example.com
allowed_algorithms:
  - RS256
expected_audience: https://api.orders.example.com
accepted_token_types:
  - at+jwt
required_private_claim:
  token_use: access
required_for_get_order:
  scope: orders:read
additional_authorization:
  - user_can_access_requested_order
~~~

This is an **illustrative conceptual configuration**, not the syntax of a specific library or configuration standard. Values must come from the system's actual contract. If a token profile does not define **token_use**, do not add that condition unilaterally without updating the issuance contract.

A technology-agnostic verification flow looks like:

~~~text
verifyForOperation(token, operation, policy):
    parsed = parseUntrusted(token)
    reject if header algorithm/type is not in policy
    select candidate key ONLY from configured trusted issuer/key source
    verify signature and JWT structural standards
    require iss to match an allowed issuer exactly
    require aud to contain the exact recipient identifier
    require exp, nbf, and time constraints to be valid
    require token type and purpose to match the contract
    require scopes/permissions for the operation
    check permissions on the specific resource object
    if any condition fails: reject; otherwise: proceed
~~~

If there are multiple issuers, the verifier may use **untrusted** JWT data to select candidates **from a pre-approved set of issuers and keys**; it must never fetch keys from arbitrary URLs supplied by the token. Restrict algorithms by configuration and bind each key to the proper algorithm and issuer. Never accept **alg = none** or automatically switch from asymmetric signature verification to a symmetric key based on untrusted hints.

## 5. Why Signature Verification Alone Is Not Enough

### 5.1. Cross-Context Token Substitution (Cross-JWT Confusion)

Suppose an organization has three parties: a web application, an orders API, and an account recovery service. All three trust the same token-issuing server.

| Receiving party | Scenario | Correct outcome | Reason |
|---|---|---|---|
| Orders API | Access token with **aud = Orders API**, correct type, sufficient scope | May accept after resource permission check | Correct recipient, correct purpose |
| Inventory API | Access token with **aud = Orders API** | **Reject** | Wrong audience |
| Orders API | ID token with **aud = web app client** | **Reject** | ID token is for the client; wrong audience/token type |
| Orders API | Validly signed password reset token | **Reject** | Wrong purpose and recipient |
| Password recovery endpoint | Orders API access token | **Reject** | Not a recovery token |
| Orders API | Valid access token but missing **orders:create** when creating an order | **Reject** | Insufficient permission for operation |
| Orders API | Valid token and scope, but requesting someone else's order | **Reject** unless special permission applies | Specific resource access control |

The problem arises if the recipient only validates “this signature is from a trusted issuer” and omits **aud**, token type, purpose, and contextual permission checks. This is a form of confusion between JWT types; RFC 8725 recommends separate validation rules per type and explicit token typing where appropriate.

### 5.2. Broad Audiences and Cross-Service Token Reuse

Suppose all services accept **aud = company-api**. When an access token is leaked at a low-sensitivity service, the surface area where it can be replayed expands. Risk can be reduced by issuing tokens scoped to target resources, limiting scopes and lifetimes, and using multiple audiences only when justified alongside strict validation policies.

In a multi-tenant model, **aud** still identifies the API; access to data belonging to a specific tenant requires additional tenant and object-level permission checks. Never infer that “correct API” means “access to all tenants”.

### 5.3. Bearer Tokens Can Be Used by Whoever Holds Them

Audience only restricts **which service may accept the token**; it does not by itself prove **who is holding the token**. With a bearer token, anyone who obtains it can attempt to use it at the intended API until it expires or is revoked.

Therefore, protect token transport and storage, use TLS, avoid placing tokens in URLs/logs, and limit lifetimes and permission scopes. Where token theft risk is high, consider sender-constrained tokens using appropriate mechanisms such as mTLS or DPoP; in that case, the API must verify proof of possession per the protocol rather than merely reading the **cnf** claim.

## 6. Handling Common Misconceptions

**Can a token have multiple audiences?** Yes. RFC 7519 allows **aud** to be an array. However, each recipient must still verify that it appears in the list; permissions and purpose must still validly apply to that recipient. Allowing one token to serve too many APIs increases impact if exposed.

**Can scope replace audience?** No. **scope = orders:read** expresses permissions, whereas **aud = https://api.orders.example.com** identifies the target API. Checking only scope allows another service to mistakenly accept a token issued for an unrelated destination.

**Can an ID token be used as a Bearer access token for an API?** Not under standard OpenID Connect contracts. An ID token is for the client to verify login results; a resource server must receive an access token intended for it. If a system builds a custom protocol, it must define and protect a dedicated contract rather than reusing ID tokens by default.

**Is setting typ alone enough to establish purpose?** Not by itself. **typ** helps distinguish object types, but signature, issuer, audience, expiration, and relevant business claims are still required. In many legacy profiles, **typ = JWT** is too generic; a dedicated purpose claim and mutually exclusive validation rules may be needed.

**If two tokens share the same issuer and sub, are they interchangeable?** No. They may differ in audience, token type, scope, lifetime, and transaction bindings. Every JWT must be evaluated against its **entire contract**, not user identity alone.

**Can the payload be decoded beforehand to decide whether to trust the token?** Unverified headers/payloads may be read for routing or selecting verification candidates from a trusted allowlist. However, never grant permissions, establish a login session, or call arbitrary key sources based on those values prior to verification.

## 7. Design and Testing Checklist

A solid token contract should answer yes to the following questions:

- [ ] Does every token type have a clear name, purpose, issuer, and recipient?
- [ ] Does the recipient verify **iss**, **aud**, and token type per the contract, rather than checking only the signature?
- [ ] Are algorithms, key sources, and issuers restricted via trusted configuration, with a key rotation process in place?
- [ ] Are **exp**, **nbf**, and lifetime policies verified, with appropriate clock skew limits?
- [ ] Are scopes, resource permissions, tenant, and client identity checked for each required operation?
- [ ] Do single-use tokens or tokens bound to sensitive workflows have replay protection/revocation and transaction state checks?
- [ ] Are there negative tests for **wrong audience**, **wrong purpose**, **ID token used as access token**, **missing scope**, and **expired token**?
- [ ] Does the payload avoid unnecessary sensitive data? Standard signed JWTs only **encode via Base64url**, not conceal contents.
- [ ] Do issuers and recipients share a single contract document consistent across test and production environments?

You can use the following minimal test suite:

~~~text
ACCEPT: access token -> orders API, valid issuer/aud/type/lifetime/scope/resource permission
REJECT: token from same issuer but aud belongs to another API
REJECT: client ID token sent to orders API
REJECT: password reset token sent to orders API
REJECT: access token with valid aud but missing scope for the operation
REJECT: access token with valid scope but accessing a resource without authorization
REJECT: expired token, not-yet-valid token, invalid signature, or disallowed algorithm
REJECT: single-use token replayed at a sensitive confirmation endpoint
~~~

## 8. Key Takeaways

**The signature answers “was this token issued intact by a trusted source?”; the contract goes further to answer “who was this token issued for, what is it used for, and what actions does it permit?”.** Only when all conditions pass does the system have grounds to continue processing the request.

For JWTs shared across multiple components, keep distinct:

- **iss**: trusted issuing source.
- **aud**: intended recipient.
- **typ / token_use / purpose**: exact type and purpose per agreed profile.
- **sub / client_id / azp**: distinct identity roles depending on protocol.
- **scope / permissions / resource policy**: specific actions permitted.

**Standard references:** [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html). Additional fields like **token_use** or **purpose** in examples are system design choices that must be explicitly specified in the deployment contract.
