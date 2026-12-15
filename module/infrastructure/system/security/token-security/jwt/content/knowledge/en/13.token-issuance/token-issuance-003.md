# Choosing Issuer, Audience, and Subject in Context

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This article applies to JWT security systems in general, independent of programming language, library, or framework.

## 1. Three Claims Defining Who Issues, Who Receives, and Who the Token Is About

A JWT can carry many kinds of information, but three claims—`iss`, `aud`, and `sub`—answer three foundational questions:

- **Issuer (`iss`):** Who issued the token and is accountable for the assertions inside it?
- **Audience (`aud`):** Which recipient or service is permitted to process the token?
- **Subject (`sub`):** Which principal is the token talking about?

These three roles are related but not interchangeable. The client initiates the request, the issuer signs the token, the resource server receives the access token, and the subject may be a user or a service itself. In a delegated flow, the client and subject are typically two distinct entities.

Example: a dashboard application (`dashboard`) requests the issuer to issue an access token for the orders API (`orders-api`) on behalf of user `user-84`.

| Component | Illustrative Value | Meaning |
| --- | --- | --- |
| Client | `dashboard` | Application requesting the token |
| Issuer | `https://auth.example.net` | Authentication/authorization system issuing the token |
| Audience | `https://api.example.net/orders` | Orders API permitted to receive the token |
| Subject | `user-84` | User represented by the token |

If `dashboard` is mistakenly set as the audience, the API may fail to recognize the token intended for it. If `sub` is set to the client name when the token represents a user, the system will confuse the acting human's identity with the application acting on their behalf.

**Standard note:** RFC 7519 defines `iss`, `sub`, and `aud` as registered claims but does not mandate that every JWT contain all three. Specific profiles or protocols may require them. When issuing and verifying, follow the profile of the token type in use rather than enforcing a single uniform rule across all JWTs.

## 2. Choosing Issuer (`iss`): Identifying the Right Issuing Party

`iss` identifies the principal that issued the JWT. This value is typically a URI identifying the issuer, though the exact format depends on the profile and agreement between issuer and recipient. Per JWT, `iss` has type StringOrURI and comparisons are case-sensitive.

### 2.1. Selecting Issuer from Trusted Configuration

The issuer must be determined from the security domain and issuance configuration controlled by the system:

- Each trusted authorization server, identity provider, or security realm needs a clear issuer identifier.
- Each environment (development, staging, production) must use its appropriate issuer configuration; never use test-environment tokens in production.
- If the system has multiple tenants or multiple IdPs, maintain a list of registered issuers and corresponding tenant/realm mapping rules.
- The issuer value placed into the token must be determined by server-side configuration, never taken directly from query parameters, request bodies, arbitrary headers, or client-supplied data.

Configuration example:

| Security Realm | Configured Issuer |
| --- | --- |
| Internal customers | `https://identity.example.net/internal` |
| Federated partners | `https://identity.example.net/partners` |
| Test environment | `https://identity-test.example.net` |

This table is only an example. A deployment may share a single issuer across multiple tenants or use separate issuers per security domain. This decision must reflect actual trust boundaries, key lifecycles, and authentication policies.

### 2.2. Do Not Let the Request Arbitrarily Choose the Issuer

Suppose a request contains:

~~~json
{
  "issuer": "https://unknown.example.org",
  "subject": "admin"
}
~~~

The issuer must not be copied as-is from the request to sign a token. Letting the client choose the issuer can cause the system to issue tokens on behalf of an unauthorized security domain, or create a path where recipients fetch keys from an untrusted server.

In multi-issuer systems, routing metadata may help select an issuer **from a pre-configured list**, yet client/tenant permissions must still be checked and the token verified against that issuer's configuration. Never use unverified values as arbitrary URLs to fetch metadata or JWKS.

### 2.3. Issuer Is Bound to Keys and Verification Policy

The issuer is responsible for managing signing keys, allowed algorithms, metadata, and token lifecycles. Recipients must bind the issuer to a trusted key source:

1. Configure issuers and metadata/JWKS endpoints through trusted administrative channels.
2. Permit only appropriate signature algorithms; never let an arbitrary JWT header dictate the algorithm.
3. During key rotation, support recognizing both the active key and the prior key within a policy-defined transition window.
4. Verify that `iss` in the signature-verified payload exactly matches the expected issuer.

The `kid` header is merely a hint identifier for selecting a key from a trusted key set. It is not proof of which issuer owns the key. Never turn `kid`, `jku`, or `x5u` supplied by an untrusted token into an arbitrary file path, URL, or resource-fetching command.

## 3. Choosing Audience (`aud`): Specifying the Right Token Recipient

`aud` identifies the recipients for which the JWT is intended. For access tokens, the audience is typically the resource server or API that validates the token. This is critical to prevent a token issued for one service from being used at another service.

### 3.1. Distinguishing Client and Resource Server

OAuth defines distinct roles:

- **Client:** the application requesting or using the token to access resources.
- **Authorization server / issuer:** authenticates or authorizes and issues tokens.
- **Resource server:** the API or service receiving the access token and protecting resources.

Therefore, an access token's `aud` typically identifies the target API; `client_id` identifies the client application. The two values may differ and must not be arbitrarily swapped.

Example:

~~~json
{
  "client_id": "dashboard",
  "aud": "https://api.example.net/orders"
}
~~~

Here `dashboard` is the client; `orders-api` is the audience. The API should not accept a token merely because `client_id` matches its application name.

In OpenID Connect, an ID token has an audience equal to the client receiving the authentication result (typically the client ID). This differs from an access token targeted at a resource server. **Do not use an ID token in place of an access token** merely because both share the JWT structure.

### 3.2. Selecting Audience by Target Resource

The audience must clearly identify the token-receiving service. It may use a URI, identifier name, or string under an agreed profile. What matters is that the value is unique, stable, and understood identically by both the issuer and the resource server.

| Request | How Audience Should Be Determined |
| --- | --- |
| Read orders | Select the Orders API identifier |
| Call payment service | Select the Payments API identifier |
| Call multiple APIs in one system | Use multiple audiences only if allowed by profile and architecture; each API must clearly understand its own permissions |
| Request sends an arbitrary audience | Match against permitted resource/client list; reject ungranted values |
| Token used for an app login | Follow ID token profile, where audience identifies the client receiving the ID token |

Do not choose audience based on arbitrary URLs in the request, untrusted host headers, or user-entered addresses. Map a registered resource identifier to a server-configured audience.

### 3.3. Single Audience or Multiple Audiences?

Per JWT, `aud` may be a single StringOrURI or an array of StringOrURI values. If a token is meant for multiple recipients, each listed recipient must be able to recognize itself in the audience.

However, an access token with too many audiences widens where the token is accepted. Best practice is typically to issue tokens for **one resource server or a clearly scoped group of recipients**, with scopes sufficient only for that target.

Recipients must verify their own audience using clear rules:

- Token lacks `aud` when required by profile → reject.
- Audience does not contain the expected resource server identifier → reject.
- Do not match by prefix, substring, or wildcard such as `https://api.example.net` matching every API on the same domain.
- If the profile specifies multiple audiences or an authorized party, validate those corresponding constraints as well; do not skip checks just because one audience matches.

## 4. Choosing Subject (`sub`): Identifying the Right Represented Principal

`sub` identifies the subject that the JWT refers to. In user tokens, the subject is typically a user identifier. In machine-to-machine tokens, the subject may be an application, service account, or workload. The subject is not necessarily the person who clicked a button or the client that sent the request.

### 4.1. Using a Stable Identifier Within the Issuer's Scope

`sub` should represent a verified principal with stable semantics per profile. Avoid defaulting to changeable attributes such as email, display name, phone number, or username as the subject.

For federated identities, the safe way to identify a principal is usually the pair:

`(iss, sub)`

Because two different issuers can emit the same `sub` string for two different principals. Even if a system currently happens to have globally unique subjects, recipients should still interpret the subject within the verified issuer's namespace.

Example:

| Issuer | Subject | Distinguished Identity |
| --- | --- | --- |
| `https://idp-a.example` | `482` | Subject 482 in IdP A's domain |
| `https://idp-b.example` | `482` | Subject 482 in IdP B's domain |

These two pairs are not the same person by default. Linking them requires a verified and controlled account-linking process.

### 4.2. Subject Across Different Token Models

| Model | What Subject May Represent | What Must Be Verified |
| --- | --- | --- |
| User login | Authenticated user | Identity mapped into issuer namespace; account still active |
| Client credentials | Client application or service identity | Client authenticated; access token profile sets subject to the client when acting on its own behalf |
| Workload / device | Workload or device | Valid certificate, workload identity, or device evidence; do not impersonate a user |
| Delegated access | Subject user/resource on whose behalf the client acts | Valid delegation permission; client/actor represented per appropriate profile |
| Token exchange | Subject per exchanged token or new delegation context | Verify delegation relationship, actor, and permission bounds of the new token |

For JWT access tokens under RFC 9068, `sub` is a required claim. When a client uses client credentials to act on its own behalf, the subject identifies the client application; when a client acts on behalf of a resource owner, the subject identifies the resource owner. `client_id` identifies the client in both cases.

### 4.3. Distinguishing Subject from Actor/Client

In a delegated flow, three entities may exist:

- **Subject:** the principal or resource to which permissions apply.
- **Client:** the application receiving the grant or requesting the token.
- **Actor:** the entity actually acting on behalf of the subject in a delegation chain.

For example, user `user-84` authorizes application `dashboard` to access the Orders API. `sub` may be `user-84`, and `client_id` is `dashboard`; if there is an actor/delegation chain, a specialized claim such as `act` may be used per the appropriate profile.

Do not set `sub` to the client simply because the client sent the request. Likewise, do not set subject to an end user if the evidence only authenticates a workload. Every claim must accurately reflect the authorization model.

## 5. Choosing Issuer, Audience, and Subject in a Unified Context

All three claims must be consistent with each other and with the token type. An issuance decision can be framed by a set of questions:

| Question | Related Claim / Config | Decision Source |
| --- | --- | --- |
| Who has authority to issue this token? | `iss` | Issuer / security realm configuration |
| Which service is permitted to receive the token? | `aud` | Resource registry, client grant, and policy |
| Which principal does the token represent? | `sub` | Authentication context and identity mapping |
| Which client requested the token? | `client_id` or profile claim | Client authentication / grant |
| What type is the token? | `typ` and profile validation | Token policy and protocol |
| What permissions does the token carry? | `scope` or custom permission claims | Policy engine / authorization decision |

A token with a valid signature can still be contextually wrong if:

- The issuer is valid but not trusted by the resource server.
- The audience points to a different API.
- The subject belongs to a different issuer or is not the authenticated principal.
- An ID token is presented to an API expecting an access token.
- Subject and tenant mismatch, or the client lacks a grant for that audience.

## 6. Issuance Decision Flow

~~~mermaid
flowchart TD
    A["Receive token request"] --> B["Determine token type and security realm"]
    B --> C["Select issuer from trusted configuration"]
    C --> D["Authenticate client / grant / subject evidence"]
    D --> E{"Valid principal?"}
    E -- "No" --> X["Reject issuance"]
    E -- "Yes" --> F["Map subject within issuer namespace"]
    F --> G["Select target resource server"]
    G --> H{"Client and grant permitted for audience?"}
    H -- "No" --> X
    H -- "Yes" --> I["Compute scopes and tenant bindings"]
    I --> J["Build iss, sub, aud, and profile claims"]
    J --> K["Verify type, lifetime, key, and claims"]
    K --> L{"Payload compliant?"}
    L -- "No" --> X
    L -- "Yes" --> M["Sign JWT and return via secure channel"]
~~~

The workflow should be applied per token type:

1. **Determine profile first:** access tokens, ID tokens, exchanged tokens, or internal JWTs each have distinct rules. Do not build a payload first and guess which token type it is afterward.
2. **Select issuer:** determine the security realm/authorization server from configuration and verified context.
3. **Verify principal:** validate authentication evidence, client, grant, and status; map the subject from an authoritative source.
4. **Select audience:** identify the resource server based on resources the client is permitted to access; minimize the audience list.
5. **Compute permissions:** determine scopes/permissions in the context of subject, client, audience, tenant, and grant.
6. **Build and check claims:** generate system claims from configuration and trusted clock; verify payload matches the profile and contains no client-overwritten data.
7. **Sign token:** sign only with an issuer-managed key and an allowed algorithm.

## 7. Verifying Issuer, Audience, and Subject at the Recipient

The recipient must independently validate the token against its own configuration. Never trust the three claims merely because they appear in the payload.

### 7.1. Verification Rules

For an API expecting an access token:

- **Token type:** verify the token belongs to an access token profile supported by the API; enforce type separation rules and avoid accepting ID tokens.
- **Signature:** verify signature with a key bound to a trusted issuer, using an allowlisted algorithm and appropriate key rules.
- **Issuer:** check that `iss` exactly matches an issuer accepted by the API.
- **Audience:** check that `aud` contains the exact API identifier; reject on mismatch.
- **Subject:** verify `sub` is present and matches profile format/namespace; when looking up the principal, use the combination of issuer and subject.
- **Timestamps:** verify `exp`, `nbf` if present, and handle clock skew within a small configured tolerance.
- **Permissions:** verify scopes/permissions and authorize access to the specific resource, including tenant/owner checks when needed.

Technical order may vary by library, but all steps must complete before trusting the token. If unverified `iss` is used to look up key configuration in a multi-issuer system, use it strictly as a **lookup index into a pre-registered issuer list**; afterward, verify the signature and re-verify `iss` for an exact match. Never fetch metadata/JWKS from arbitrary URLs inside a token.

### 7.2. Preventing Confusion Between JWT Types

A system may use JWTs for multiple purposes: ID tokens, access tokens, email verification, password reset, or internal tokens. If different token types share loose validation logic, a token issued for one purpose can be mistakenly accepted for another.

Mitigations:

- Use separate profiles, claims, and validation rules; accept only the right token type.
- Use profile-appropriate `typ` headers when specified by the profile (for example, RFC 9068 access tokens use `at+jwt`).
- Separate audiences, issuers, or keys when needed so token types can be clearly distinguished.
- Never treat every signed JWT as valid evidence for any API or operation.

## 8. Practical Examples

### 8.1. User Accessing the Orders API

A user logs in via the internal issuer, and the dashboard requests an access token for the Orders API:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "client_id": "dashboard",
  "scope": "orders:read",
  "iat": 1900000000,
  "exp": 1900000900
}
~~~

- Issuer is the configured identity/authorization server.
- Subject is the verified user within the issuer's namespace.
- Audience is the Orders API, not the dashboard.
- Client ID identifies the requesting application.
- Scope allows only reading orders; the API must still verify whether the user has permission to read the specific order.

### 8.2. Service-to-Service Call

A billing worker authenticated via workload identity requests a token for the Payments API:

~~~json
{
  "iss": "https://workload-auth.example.net",
  "sub": "billing-worker",
  "aud": "https://api.example.net/payments",
  "client_id": "billing-worker",
  "scope": "payments:charge",
  "iat": 1900000000,
  "exp": 1900000300
}
~~~

In this example, the subject is the service identity. Do not attach a dummy username to `sub` because no end user is involved in the flow. The Payments API must verify the issuer, audience, token type, timestamps, and workload permissions.

### 8.3. Token Intended for Another API

If an access token with `aud` set to `https://api.example.net/payments` is sent to the Orders API, the Orders API must reject the token even if its signature is valid and `sub` exists. The wrong audience means the token was not issued for that resource server.

### 8.4. Identical Subject String Under Different Issuers

Two IdPs may both use `sub` equal to `12345`. If the system looks up only `sub` while ignoring `iss`, an account may be mapped mistakenly to an account from another domain. Identity lookup keys must include both issuer and subject, or a securely mapped internal identifier.

## 9. Issuance and Verification Pseudocode

The following pseudocode illustrates technology-agnostic logic for access tokens:

~~~text
function issueAccessToken(request, verifiedContext):
    profile = tokenProfiles.require("access_token")
    client = clientRegistry.requireAuthenticatedClient(verifiedContext.client)

    issuer = trustedIssuerConfig.forSecurityRealm(
        verifiedContext.trustedRealm
    )

    subject = identityMapping.resolve(
        issuer.id,
        verifiedContext.authenticatedPrincipal
    )
    require subject.active

    audience = resourceRegistry.requireAllowedAudience(
        client,
        request.resource
    )

    scopes = policyEngine.authorize(
        subject,
        client,
        audience,
        verifiedContext.grant,
        request.requestedScopes
    )

    now = trustedClock.epochSeconds()
    claims = {
        "iss": issuer.identifier,
        "sub": subject.stableIdentifier,
        "aud": audience.identifier,
        "client_id": client.identifier,
        "iat": now,
        "exp": now + profile.allowedLifetime,
        "scope": scopes.allowedValues
    }

    profile.validateClaims(claims)
    return issuer.signer.sign(claims, profile.allowedAlgorithm)
~~~

Recipient side:

~~~text
function validateAccessToken(token, apiConfig):
    profile = tokenProfiles.require("access_token")
    header, untrustedClaims = parseWithoutTrusting(token)

    issuerConfig = trustedIssuerRegistry.findAllowed(
        untrustedClaims.iss
    )
    require issuerConfig exists

    verifySignature(
        token,
        issuerConfig.trustedKeys,
        profile.allowedAlgorithms
    )

    claims = readVerifiedClaims(token)
    require claims.iss == issuerConfig.identifier
    require claims.aud contains apiConfig.audience
    require profile.acceptsType(header.typ)
    require currentTime < claims.exp
    require claims.nbf is absent or currentTime >= claims.nbf
    require profile.acceptsSubject(claims.sub)

    return authorizationPolicy.check(
        subject = (claims.iss, claims.sub),
        client = claims.client_id,
        audience = apiConfig.audience,
        scopes = claims.scope
    )
~~~

This is a conceptual model. Real implementations must use vetted JWT libraries, adhere strictly to profiles, control clock skew, and handle errors safely. Never write custom cryptographic algorithms or decode and trust payloads without verification.

## 10. Common Design Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Taking `iss` from request or host header | Spoofing issuing domain, selecting wrong keys | Use configured issuer and trusted list |
| Not verifying `iss` after signature check | Accepting tokens from another issuer | Exact comparison against configured issuer |
| Ignoring `aud` | Token for API A used at API B | Every resource server verifies its own audience |
| Using client ID as access token audience | Confusing client with resource server | Separate `client_id` and `aud` by role |
| Using email as `sub` | Changing or colliding subjects, mislinked accounts | Use stable identifier within issuer namespace |
| Looking up `sub` alone without issuer | Mixing identities across IdPs | Use the `(iss, sub)` pair |
| Assigning service identity into delegated token as if it were a user | Wrong subject and wrong permission semantics | Specify subject, client, and actor per profile |
| Accepting any JWT with a valid signature | Password reset/ID token used as access token | Separate token type, audience, and validation rules |
| Using wildcards or substring matching for audience | Unintended APIs accept the token | Exact audience identifier matching |
| Giving a token too many audiences | Expanding the token's acceptance surface | Issue minimal audience per resource |

## 11. Checklist Before Issuing and Accepting JWTs

**At the issuer:**

- [ ] Issuer is taken from registered security configuration; realm/tenant is verified.
- [ ] Subject is mapped from an authenticated principal; clearly identified as user, client, or workload.
- [ ] Audience is a resource server permitted by the client/grant.
- [ ] Client ID, subject, and actor (if any) are not confused.
- [ ] Token type and profile are determined before constructing the payload.
- [ ] Claims cannot be overwritten by the request; lifetime and signing key comply with policy.
- [ ] Only the minimum necessary audience and permissions are placed in the token.

**At the resource server:**

- [ ] Trust only issuers on the configured allowlist.
- [ ] Verify signature, algorithm, key, and token type.
- [ ] Perform exact comparison on `iss` and verify `aud` contains the API identifier.
- [ ] Validate `sub` within the issuer namespace; never look up bare subjects when multiple issuers exist.
- [ ] Verify expiration and profile-required claims.
- [ ] Verify scopes/permissions and access rights on the specific resource.

## 12. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definitions of registered claims `iss`, `sub`, `aud`, and comparison rules.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer/audience validation, token type separation, and JWT confusion prevention.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, including semantics of `iss`, `sub`, `aud`, and `client_id`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token issuer and audience, subject identifier, authorized party, and ID token verification.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): semantics of subject token, actor token, and delegation in token exchange.

**Remember:** `iss` identifies the trusted issuing domain; `aud` limits where the token is accepted; `sub` identifies the principal the token represents within the issuer's namespace. Choosing all three correctly prevents identity confusion, resource server confusion, and token misuse.