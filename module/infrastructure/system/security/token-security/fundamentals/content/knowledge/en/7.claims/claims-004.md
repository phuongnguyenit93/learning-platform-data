# Issuer and Issuing Authority

## Learning Objectives

In the **Claims** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, one of the most important questions when processing a token is: **who has the authority to issue these assertions, and what evidence does the recipient rely on to trust them?** This lesson places the `iss` claim in context with the issuing authority, verification keys, OAuth 2.0/OIDC, and token lifecycle.

After this lesson, you will be able to:

- Explain the meaning of `iss` (issuer) and distinguish a **self-declared claim value** from a **verified issuing authority**.
- Distinguish the issuer from `sub` (subject), `aud` (token recipient), `client_id` (client), and `kid` (key identifier).
- Describe how a Resource Server identifies a trusted issuer, selects the right keys/JWKS, and verifies a JWT access token.
- Explain source verification mechanisms for **opaque access tokens**, **OIDC ID Tokens**, **refresh tokens**, and client assertions.
- Identify issuer confusion bugs, tenant confusion, trusting token-controlled JWKS, and accepting tokens meant for other APIs.
- Design issuer validation in single-issuer systems, multi-issuer systems, and during Authorization Server transitions.

## 1. The Issuing Authority Is a Trust Relationship

An **Issuer** is the entity responsible for issuing tokens and the assertions inside them under a protocol contract. In OAuth 2.0, the issuer is usually associated with the **Authorization Server (AS)**; in OpenID Connect (OIDC), the **OpenID Provider (OP)** issues ID Tokens. The **Resource Server (RS)** is the API receiving access tokens and deciding whether to accept a token to access its resources.

Suppose the Orders API receives a token containing:

```json
{
  "iss": "https://id.example.com/realms/store",
  "sub": "user-204",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

This is only an **illustrative JSON payload**. By reading `iss`, we only know **what the token claims** its issuer is: `https://id.example.com/realms/store`. We **do not yet know** whether the payload was tampered with, whether it was genuinely issued by that AS, or whether it is permitted for use at the Orders API.

Three questions must be answered in logical order:

1. **Do we trust this issuer?** Which AS/OP is configured for this application and API, in which environment and tenant?
2. **Is there cryptographic/trusted-source proof?** Does the JWT have a valid signature/MAC using a key bound to the issuer, or is an opaque token confirmed by a trusted introspection endpoint?
3. **Is the token being used for the right purpose?** Do `aud`, token type, lifetime, scope, permissions, and current state match the API/operation?

**The `iss` claim does not authenticate itself.** An attacker can construct a payload and fill in the name of a well-known issuer. A Resource Server must only trust the claim after verifying the token with a **key set or verification source bound to a trusted issuer** and enforcing the remaining conditions.

## 2. How Is the `iss` Claim Defined?

Per **RFC 7519 (JWT)**, `iss` is a *registered claim name* meaning **the principal that issued the JWT**. Its value is a `StringOrURI` string; in general JWTs, using this claim depends on the application contract. Therefore, not every arbitrary JWT is required to include `iss`.

When moving into specific protocol profiles, requirements become stricter:

| Context | Role of the Issuer | Notable Requirements |
| --- | --- | --- |
| **General JWT** (RFC 7519) | `iss` identifies the entity that issued the token. | The claim may be optional if the application profile does not require it; semantics must follow the contract. |
| **OAuth 2.0 JWT access token per RFC 9068** | `iss` identifies the Authorization Server issuing the access token. | `iss` is mandatory; RS must verify issuer, audience, token type, expiration, signature, and permissions per profile. |
| **OIDC ID Token** | `iss` identifies the OpenID Provider issuing the ID Token to the client. | `iss` is mandatory and compared strictly against the expected OP's issuer; the client verifies signature and `aud`, plus `nonce`/`azp` when applicable. |
| **OAuth Authorization Server Metadata** (RFC 8414) | The `issuer` field identifies the AS and anchors metadata. | In standard metadata profiles, the issuer is an HTTPS URL with no query/fragment; the value in metadata must match the requested issuer. |

In OIDC Discovery, `issuer` is an HTTPS URL serving as the OP identifier and must match `iss` in the ID Token. **An issuer URL is a protocol identifier**, not synonymous with a login page, display name, node IP address, container name, or token-issuing endpoint address. A multi-node cluster can share one stable issuer.

### 2.1. Exact Matching: Do Not "Fix" the Issuer Yourself

Per JWT/OIDC string comparison rules, the recipient must not arbitrarily normalize, strip trailing `/` characters, or merge issuers based on a shared domain name:

| Configured Trusted Issuer | `iss` in Token | Issuer Decision |
| --- | --- | --- |
| `https://id.example.com/realms/store` | `https://id.example.com/realms/store` | **Match**. Still must verify signature and other claims. |
| `https://id.example.com/realms/store` | `https://id.example.com/realms/store/` | **Mismatch** due to extra trailing `/`. |
| `https://id.example.com/realms/store` | `https://id.example.com/realms/partner` | **Mismatch** despite same domain. |
| `https://id.example.com/realms/store` | `http://id.example.com/realms/store` | **Mismatch** due to different scheme. |
| `https://id.example.com/realms/store` | `https://ID.example.com/realms/store` | **Mismatch** under case-sensitive string comparison. |

This is especially important when tenants or environments share identity infrastructure. If production and staging have different issuers, the production Resource Server must not trust staging tokens just because both issuers belong to the same provider.

## 3. Distinguishing Issuer from Neighboring Identifiers

| Value | Question Answered | Example | Common Mistake |
| --- | --- | --- | --- |
| `iss` | **Who issued it?** | `https://id.example.com/realms/store` | Trusting an unverified self-declared string. |
| `sub` | **Who is the token about?** | `user-204` | Treating the same `sub` across two issuers as one person. |
| `aud` | **Who is the token intended for?** | `api://orders` | Using an Orders API token to call the Billing API. |
| `client_id` | **Which client** participated in the token request? | `sales-portal` | Treating the client as the issuer or as the end user. |
| `kid` (JOSE header) | **Which key** in the key set applies? | `signing-2027-a` | Treating `kid` as an issuer identity or a key-fetch URL. |
| `jti` | **Which specific JWT** per the issuer's identifier? | `tok-8b17` | Thinking having `jti` automatically stops replay. |
| `scope` | **What operations** were granted? | `orders:read` | Treating scope as permission to read every record in every tenant. |

### The `(iss, sub)` Pair and User Identity

Two issuers can simultaneously issue:

```text
Issuer A: https://id.example.com/realms/store
Subject : 42

Issuer B: https://id.partner.example/oidc
Subject : 42
```

If an application merges profiles solely by `sub = "42"`, two different entities could be confused for one. Especially in OIDC, `sub` is defined within the **issuer's scope**; a provider may also use *pairwise subject identifiers*, causing the same person to have different `sub` values across different client groups. When constructing linked account identifiers, treat **`(iss, sub)`** as the baseline composite identity key per contract, with a dedicated verification workflow when linking multiple identities.

Email, phone number, username, and display name can change or lack uniqueness; they do not replace the issuer–subject pair for security decisions.

## 4. From Issuer to Proof of Issuance: Trust Anchor

A Resource Server does not discover trusted issuers by listening to what a token says. Operators must **establish the trust relationship** via trusted configuration or policy:

```text
Orders API configuration:
  expected issuer : https://id.example.com/realms/store
  expected aud    : api://orders
  allowed alg     : RS256
  trusted metadata/JWKS: via configured issuer
```

The AS/OP can publish metadata containing the `issuer` identifier, `jwks_uri`, and related endpoints. The Resource Server uses **verified metadata from a configured source**, secure HTTPS connections, and the appropriate key set. Keys may rotate over their lifecycle, while **the issuer does not necessarily change during key rotation**.

```mermaid
flowchart TD
    A["Configured trusted issuer<br/>+ audience/API"] --> B["Issuer-matching metadata<br/>+ allowed JWKS"]
    C["Receive JWT access token"] --> D["Read header/iss as hint<br/>(do not trust data yet)"]
    D --> E{"Is iss in allowlist<br/>and matches expected issuer?"}
    E -- No --> R["Reject"]
    E -- Yes --> F["Select verifier + key<br/>bound to issuer"]
    B --> F
    F --> G{"Valid signature, algorithm,<br/>and claims?"}
    G -- No --> R
    G -- Yes --> H{"Valid aud, token kind,<br/>scope, and policy?"}
    H -- No --> R
    H -- Yes --> I["Process request per permissions<br/>on specific resource"]
```

A subtle point: a multi-issuer system **may** read `iss` from an unverified JWT to **look up an existing configuration in an allowlist**. This preliminary read is a **routing hint**, not proof. Afterward, the verifier must use **the exact key set bound to the selected issuer** and re-check `iss` post-verification. If there is only a single issuer, a fixed configuration can be used directly without letting the token pick the issuer.

### 4.1. Is a Valid Signature Enough?

**No.** A signature only has meaning relative to a **trusted key and algorithm**:

- A JWT signed by the **trusted AS's private key** can be verified by the Resource Server using the AS's public key, yet `iss`, `aud`, expiration, token type, and permissions must still be checked.
- A JWT signed by an attacker with **their own key** can have a mathematically valid signature under their public key, yet that key **is not an approved key for the expected issuer of the Orders API**.
- A JWT from a different AS with a completely valid signature must still be rejected if the issuer differs or the token was meant for another resource.

Thus, the trust condition is closer to:

> **Verified issuing authority** = allowed issuer **AND** cryptographic/verification evidence bound to that exact issuer **AND** token usage conditions satisfied.

No single check like `iss == expected` or `signatureValid == true` replaces this entire contract.

### 4.2. Headers `kid`, `alg`, and Key Sources

A JWS Compact JWT may have a protected header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "store-key-2027-01"
}
```

- `alg` declares the JWS algorithm. The verifier must only accept algorithms **configured for the issuer/token profile**, never blindly trusting whatever algorithm the token requests; if the API requires signed tokens, `alg = "none"` must be rejected.
- `kid` is a key selection name **within the trusted key set**. Two issuers could both use `kid = "key-1"`; caching keys globally by `kid` alone could select the wrong key.
- Headers like `jku`, `jwk`, and `x5u` can be sender-supplied data. Never let them dictate key-fetch URLs or inject trusted keys outside policy—that can lead to trusting forged keys or SSRF.
- The Resource Server must enforce header algorithm/format rules per profile, including rejecting unsupported critical headers (`crit`).

If an AS signs with HMAC such as `HS256`, the verifier also holds the shared secret and is capable of generating MACs; key management boundaries differ from `RS256`/`ES256` using private/public keys. Algorithm and key type configurations must stay consistent to avoid *algorithm confusion*.

## 5. Example JWT Access Token Verification Flow

Suppose `sales-portal` obtains an access token from the `store` AS and sends:

```http
GET /orders/101 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <jwt-access-token>
```

A compact JWS token consists of three segments `header.payload.signature`, but **Base64url decoding only reads it**—it does not verify it.

A processing flow at the Orders API can include:

1. Extract the token from an allowed location, typically HTTP `Authorization: Bearer` over HTTPS; enforce length limits and reject malformed formats.
2. Identify the trusted issuer from configuration; if supporting multiple issuers, use unverified `iss` solely to select from an allowed issuer list.
3. Select the verifier, algorithm, and key from the metadata/JWKS source bound to that issuer. Never fetch JWKS from a self-declared URL in the token.
4. Verify the JWS signature and syntax/profile requirements. If invalid, reject.
5. Verify exact `iss` match, `aud` matching Orders API, `exp`/`nbf` and required time claims, and appropriate `typ`/token kind.
6. Check `scope = orders:read` (or equivalent contracted permission) and policies on **order 101**: tenant, owner, assigned group, current status.
7. If near-real-time revocation is required, enforce status checks/denylists/dynamic authorization sources rather than relying solely on an unexpired JWT.

### Java Pseudocode

The following snippet expresses **required verification conditions**, not copy-pasteable library APIs:

```java
VerifiedAccessToken authenticateOrdersRequest(String rawJwt) {
    // Configured on the server side, never taken from self-declared token URLs/issuers.
    TrustedIssuer issuer = securityConfig.ordersTrustedIssuer();

    // Vetted library handles key selection, alg/key-type, and JWS verification.
    VerifiedJwt verified = jwtVerifier.verify(
        rawJwt,
        issuer.jwks(),
        issuer.allowedAlgorithms()
    );

    requireExactEquals(verified.issuer(), issuer.issuerId());
    requireAudience(verified.audience(), "api://orders");
    requireValidTimes(verified.notBefore(), verified.expiresAt(), clock.now());
    requireAccessTokenProfile(verified, "at+jwt");
    requireScope(verified.scopes(), "orders:read");

    return toAuthenticatedAccessToken(verified);
}

Order readOrder(String rawJwt, String orderId) {
    VerifiedAccessToken token = authenticateOrdersRequest(rawJwt);
    Order order = ordersRepository.findById(orderId);
    authorization.requireCanReadOrder(token.subject(), token.clientId(), order);
    return order;
}
```

**Note:** a Spring Security Resource Server application may use `issuer-uri` configuration to route metadata/JWKS and validate the issuer according to framework capabilities. Audience, separating access tokens from ID Tokens, scope, and resource-level permissions must still be enforced per contract. Never assume every library automatically checks all properties simply because an issuer was configured.

## 6. Issuer in JWT, Opaque Tokens, and Other Tokens

**The issuing authority is not necessarily read from a claim inside the token string.** How source is proven depends on format and purpose:

| Token / Carrier | How Is the Issuing Authority Determined? | What Must Not Be Confused |
| --- | --- | --- |
| **JWT access token (JWS)** | Read `iss` per profile, verify signature with key bound to the issuer; additionally check `aud`, token kind, lifetime, and scope. | `iss` decoded prior to verification is untrusted data. |
| **Opaque access token** | Resource Server calls a **preconfigured trusted introspection endpoint**; AS confirms `active` and metadata per contract. | Cannot assume an opaque string has an `iss` payload; RFC 7662 does not require returning `iss` in every response. |
| **OIDC ID Token** | OIDC client/Relying Party checks `iss` and signature against the chosen OP; `aud` must target the client, alongside `nonce`/`azp` checks per flow. | ID Token authenticates the user to the client and **does not replace** an access token calling a Resource Server. |
| **Refresh token** | Usually opaque, bound to the **issuing AS, client/session, and policy**; the AS verifies it at the token endpoint when minting new tokens. | Do not send refresh tokens to APIs or expect to decode `iss` like a JWT. |
| **Client assertion** (e.g., `private_key_jwt`) | AS verifies the **OAuth client's** assertion using the client's registered key; `iss`/`sub` claims are typically the client ID per profile. | The issuer of a **client assertion** is not necessarily the issuer of the **access token the AS will issue**. |

### 6.1. Opaque Tokens: Trust the Introspection Endpoint, Do Not "Guess" the Issuer

Suppose the Orders API receives:

```text
Authorization: Bearer Qv5OZ7rC...random-reference...
```

This is an illustrative opaque string. The API cannot read `iss`, `aud`, or `scope` directly from it. The API must use a **preconfigured introspection endpoint** with an appropriate authentication method and policy. An illustrative AS response:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-204",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

The response may **omit `iss`**. Trust rests in the **AS and introspection endpoint that the API trusts and authenticated with**. Even when `active = true`, the API must check audience, scope, expiration, and data policy per contract. If the response lacks required fields to confirm the token is intended for the Orders API, reject or adjust the validation contract; **never guess**.

Do not take an opaque token of unknown origin and probe every internal AS until one replies "active": that breaks binding tokens to a trusted source, leaks the token to multiple services, and undermines access control.

### 6.2. OIDC and Differences Between AS, OP, Subject, and Client

In OIDC, the OP issues an ID Token containing the OP's `iss` and the end-user's `sub`. The client must determine the **expected OP for the login session** before accepting the ID Token. Example payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-204",
  "aud": "web-portal-client",
  "iat": 1800000000,
  "exp": 1800000300,
  "nonce": "nonce-associated-with-login-session"
}
```

This is only an illustrative payload; full verification depends on the OIDC flow, algorithm, and profile. `aud = "web-portal-client"` means the token is meant for the **OIDC client**, not the Orders API. The Orders API must not accept an ID Token as an access token even if `iss` and signature are valid.

If an OAuth client communicates with **multiple Authorization Servers**, there is also the risk of *authorization server mix-up*: a response from one AS gets wrongly bound to a session/flow intended for another AS. OAuth 2.0 Authorization Server Issuer Identification (**RFC 9207**) specifies an `iss` parameter in the **authorization response** to help clients verify which AS generated the response. This is **an OAuth flow protection step**, distinct from the `iss` claim inside a JWT; it must be combined with session protections like `state`/PKCE and redirect URI validation per flow rules.

## 7. Multiple Issuers, Multiple Tenants: Routing and Isolation

Suppose an API is authorized to serve two independent tenants, each with its own issuer:

```yaml
trustedIssuers:
  - issuer: "https://id.example.com/realms/retail"
    expectedAudience: "api://orders"
    keySource: "metadata-from-trusted-retail-issuer"
  - issuer: "https://partner-id.example.net/oidc"
    expectedAudience: "api://partner-orders"
    keySource: "metadata-from-trusted-partner-issuer"
```

This is illustrative configuration, not a specific framework schema. Each issuer has its own **keys, policies, and audience**, even if both happen to use the same `kid` or the same claim format.

```mermaid
flowchart TD
    A["Unverified JWT"] --> B["Read iss only as<br/>allowlist lookup hint"]
    B --> C{"Is issuer in<br/>fixed list?"}
    C -- No --> X["Reject"]
    C -- Yes --> D["Select issuer config<br/>and matching keys"]
    D --> E["Verify signature +<br/>re-check iss"]
    E --> F{"Valid aud, claims, and tenant<br/>policy?"}
    F -- No --> X
    F -- Yes --> G["Evaluate permissions<br/>on specific resource"]
```

What is **unsafe**:

```java
// WRONG: unverified JWT data controls where keys are fetched from.
String untrustedIssuer = parseWithoutVerification(rawJwt).getIssuer();
Jwks keys = httpClient.get(untrustedIssuer + "/keys");
if (verifySignature(rawJwt, keys)) {
    allowRequest();
}
```

If an attacker operates their own issuer and key, they can mint a self-signed token and direct the API to fetch their keys. Depending on URL construction, this design can also lead to SSRF. The right approach is **issuer allowlist + per-issuer metadata/JWKS + post-verify issuer check + authorization policy**.

Never check only a domain suffix like `*.example.com` to accept any issuer. A staging environment, sandbox tenant, or unrelated service could reside under the same domain without being **authorized to issue tokens for the production API**.

### Multiple Issuers and Same `sub`

The Resource Server's account identity key must preserve provenance:

```text
(iss=https://id.example.com/realms/retail, sub=42)  -> principal A
(iss=https://partner-id.example.net/oidc, sub=42)   -> principal B
```

Even after a token is verified, the Resource Server must still check **tenant/resource ownership**. The `(iss, sub)` pair answers "who according to which source," not "allowed to do anything with any data."

## 8. Stable Issuer, Key Rotation, and Issuer Migration

### 8.1. Key Rotation Does Not Require Changing `iss`

An AS can use multiple signing keys published in its JWKS:

```text
Phase A: AS signs with key-01; JWKS contains key-01
Phase B: JWKS contains key-01 and key-02
Phase C: AS begins signing with key-02
Phase D: Remove key-01 once the acceptance window for old tokens closes

Across all phases:
iss = https://id.example.com/realms/retail
```

`kid` helps pick a key within the trusted key set; it is **not the issuer**. Verifiers should maintain a JWKS cache, a safe refresh mechanism, and rate-limiting on refreshes when seeing an unknown `kid` to prevent network abuse. If an issuer/key is compromised, emergency response policies may require immediately stopping acceptance of affected keys/unexpired tokens.

### 8.2. Changing `iss` Is a Security Contract Change

If an organization migrates from `https://id-old.example.com` to `https://identity.example.com`, even with the same employees and product, at the protocol level **those are two different issuer values**. A controlled migration plan includes:

1. Inventory Resource Servers, OAuth clients, OIDC RPs, metadata/JWKS, audiences, redirect URIs, and account links relying on `(iss, sub)`.
2. Configure the new issuer **explicitly**; if the old issuer must also be trusted during a transition window, bind each issuer to its own keys/policies and set an end date.
3. Cut over new token issuance, update clients/APIs, handle caches and in-flight tokens; evaluate old refresh tokens/sessions per AS policy.
4. Apply an identity re-linking process if `(iss, sub)` changes; never merge users solely by email or matching `sub`.
5. Stop trusting the old issuer and remove legacy configuration/keys/exceptions once migration completes.

An organization's **display name** change does not necessarily require changing `iss`. Conversely, changing the actual issuer string without updating recipients will cause new tokens to be rejected as designed by security controls. Never rewrite `iss` inside a token to "make it valid," as modifying the payload breaks the JWS signature.

## 9. Issuer and Token Lifecycle Limits

Issuing authority is part of the trust model, yet it **does not guarantee** a token is still active or uncompromised:

- **Expiration:** `exp`, `nbf`, and `iat` validate time windows; NumericDate is typically in Unix UTC seconds. Recipients need a reasonable leeway and must avoid overly wide tolerances.
- **Audience/scope:** a token from the right issuer intended for the Billing API must be rejected by the Orders API. `orders:read` does not prove the caller can view every order.
- **Revocation:** a self-contained JWT can still verify successfully after a user is locked or a token is revoked if the API lacks additional state checks. Consider short TTLs, dynamic permission checks, introspection, or denylists as needed.
- **Bearer replay:** someone holding a leaked bearer access token can reuse it while valid, even with valid `iss` and signature. Avoid logging tokens in URLs/logs, enforce HTTPS, and store securely.
- **Sender binding:** mTLS certificate-bound tokens (RFC 8705) or DPoP (RFC 9449) can reduce the usability of copied tokens if both AS and RS enforce end-to-end proof-of-possession checks.
- **Refresh tokens:** used with the AS at the token endpoint, usually without reading `iss` from the string; require dedicated storage/rotation/revocation policies and must never be sent to Resource Servers.

The crux is **trusting the right issuer** while still **never allowing privilege escalation or stale state**. Source verification is just one layer in the overall authorization decision.

## 10. Issuer-Related Security Vulnerabilities

| Vulnerability | Example | Prevention |
| --- | --- | --- |
| **Trusting unverified `iss`** | Self-signed JWT declares `iss` as a valid OP. | Verify using keys/source bound to the configured issuer. |
| **Trusting arbitrary signatures** | API fetches public key from a URL in the JWT and treats a valid signature as sufficient. | Only use trust anchors and JWKS from authorized sources; check issuer post-verify. |
| **Missing audience check** | Token for `api://billing` accepted by Orders API. | Every RS validates `aud` for itself. |
| **Using `kid` as a global identifier** | Retail and Partner both use `kid = key-1`. | Cache/select keys scoped by issuer and key type, not `kid` alone. |
| **Merging users by `sub`** | Two issuers both assign `sub = 42`. | Bind identities to `(iss, sub)` with an account-linking workflow. |
| **Wildcard issuer matching** | Accepting any issuer under `*.example.com`. | Exact allowlist per issuer, environment, and tenant. |
| **Accepting ID Tokens at APIs** | OIDC ID Token with valid signature/issuer used as bearer access token. | Enforce exact token type/profile and API audience. |
| **Failing to protect multi-AS clients from mix-up** | Authorization response from AS B attached to an AS A login session. | Bind sessions to expected AS, use `state`/PKCE, and check response `iss` under RFC 9207. |
| **Unplanned issuer change** | Clients/APIs still match old issuer; new issuer tokens rejected. | Execute migration plan with clear deprecation deadline for old issuer. |
| **Assuming right issuer equals full access** | Read-scope token used to delete orders or access another tenant. | Check scope, audience, object permissions, and current state. |

## 11. Practical Scenario: Orders API and Two Issuing Authorities

Production Orders API configuration:

```text
Trusted issuer = https://id.example.com/realms/store
Expected aud   = api://orders
Expected kind  = OAuth access token
Required scope = orders:read
```

Assume no revocation and all tokens are unexpired unless noted otherwise:

| Token or Verification Result | Decision | Reason |
| --- | --- | --- |
| JWT from `store` issuer, valid signature under trusted key, right `aud`, right access token type, sufficient scope; caller authorized on target order. | **Allow** per policy. | Satisfies source, purpose, lifetime, and permission boundaries. |
| JWT stating `iss` is `store` but signed with an attacker-generated key. | **Reject**. | Self-declared claim does not prove source. |
| JWT from `partner` issuer validly signed with `partner` key, same `sub`/scope. | **Reject**. | Issuer is outside this API's trust boundary. |
| JWT from `store` with `aud = api://billing`. | **Reject**. | Right issuer does not replace audience check. |
| JWT from `store` with an extra trailing `/` in `iss`. | **Reject**. | Exact issuer string match fails. |
| ID Token from `store` intended for web client, with valid `sub`. | **Reject at Orders API**. | Wrong token purpose and audience. |
| Opaque token introspected at trusted `store` AS returns `active=true`, but lacks information identifying an appropriate audience. | **Insufficient to allow**. | Must follow introspection contract and audience/scope policy, not `active` alone. |
| Token from `store` with sufficient scope, but user lacks access to an order in tenant B. | **Reject**. | Issuer/scope do not replace per-resource permissions. |

**Self-Check Questions**

1. Why can reading `iss` in the payload after Base64url decoding not confirm the token was issued by that issuer?
2. Why must **verification keys** be bound to a **trusted issuer** before verifying a JWT?
3. What is the difference between `iss` and `aud`? How do you handle a token with the right issuer but wrong audience?
4. How does source verification for an opaque token differ from a JWT access token?
5. If two issuers both assign `sub="42"`, how should account identities be stored?
6. Why does key rotation (`kid`) not require changing `iss`, whereas changing the issuer URL requires a migration plan?
7. How does the `iss` parameter in an OAuth authorization response (RFC 9207) differ from the `iss` claim in a JWT?

**Answer hints:** (1) Payload is just sender-provided data; cryptographic or trusted-endpoint proof is needed. (2) A signature is only meaningful with a key the API authorized for that issuer. (3) `iss` is the issuing source, `aud` is the intended recipient; wrong audience must be rejected. (4) JWTs verify signatures/claims; opaque tokens require trusted introspection per contract. (5) Use the `(iss, sub)` pair. (6) Keys belong to the issuer's lifecycle; changing the issuer changes the protocol identifier. (7) One verifies which AS produced the authorization response, while the other identifies the JWT's issuer; they operate at two different points in the flow.

## 12. Implementation Checklist

- [ ] Declare the **exact trusted issuer** for each API, environment, and tenant; reject wildcard domains or arbitrary string normalization.
- [ ] For JWTs, bind issuer → metadata/JWKS → verifier/allowed algorithms; never let unverified headers or claims select arbitrary key sources.
- [ ] Verify signature/MAC and re-verify `iss` post-verification; resolve `kid` within the exact issuer's key set.
- [ ] Verify `aud`, `exp`/`nbf`, token type, scope, and permissions on each resource instance.
- [ ] For opaque tokens, call a trusted introspection endpoint and verify `active` along with audience/scope/required policy.
- [ ] For OIDC, verify expected OP, `iss`, `aud`, and ID Token conditions per flow; never use an ID Token in place of an access token.
- [ ] With multiple ASs, bind authorization responses to the expected AS and never mix flows.
- [ ] Anchor user identities to `(iss, sub)` per profile; avoid linking accounts solely by email/username.
- [ ] Maintain procedures for key rotation, JWKS refresh, issuer migration, handling in-flight tokens, and retiring old trust anchors.
- [ ] Protect tokens from leaks/logging, control replay and revocation; remember that verifying the issuer does not grant blanket permissions.

## Foundational References

- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, NumericDate, and string comparison rules.
- **RFC 7515 — JSON Web Signature (JWS):** signature/MAC, protected headers, and token verification.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer identifier and metadata/key publication.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** validating claims, token type, and audience of JWT access tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing algorithm confusion, cross-JWT confusion, and claim/key handling flaws.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata for opaque access tokens.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID Token `iss` and OP identifier.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** `iss` parameter in authorization responses to mitigate mix-up risks.
- **RFC 8705 / RFC 9449:** mTLS and DPoP when restricting reuse of copied tokens is required.

**Key takeaway:** `iss` answers **"who does the token claim issued it?"**; the verification process answers **"do we have sufficient evidence to trust this exact issuing authority?"** A secure Resource Server authenticates tokens using **keys or trusted endpoints bound to an authorized issuer**, then checks **audience, expiration, token type, scope, and resource permissions**. A valid issuing authority is a necessary condition, not a blanket grant of all access rights.
