# Token Substitution Between Two APIs

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, an access token is the authorization proof that a **Resource Server** (API) uses to decide whether to serve a request. This lesson focuses on a critical design flaw in multi-API systems: **using a token issued for API A in place of a token that should have been issued for API B**, often called *token substitution* or *cross-resource token confusion*.

After completing this lesson, you will be able to:

- Explain why a token with a **valid issuer and signature** must still be rejected when `aud` is not intended for the receiving API.
- Distinguish *audience*, *scope*, *issuer*, *subject*, *client*, and object-level permissions.
- Analyze the ways tokens are used out of context: intentional client token swapping, intermediary APIs forwarding bearer tokens, or Resource Servers accepting ID Tokens in place of access tokens.
- Design issuance flows for **target-API-specific tokens**, using OAuth Resource Indicators or Token Exchange when supported by the system.
- Verify JWTs, opaque tokens, and sender-constrained tokens according to exact trust boundaries.
- Build negative tests to prevent token substitution, privilege escalation, and *confused deputy* attacks.

## 1. What Is Token Substitution?

**Token substitution between two APIs** occurs when a party presents **token X**, originally issued for a **different** recipient or purpose, to access an API requiring **token Y** tailored to itself. The hazard arises when the target API checks only signature/issuer/expiration without **properly checking audience and token type**.

Suppose a system has one Authorization Server (AS) and two Resource Servers:

```text
Authorization Server: https://identity.example.com

Orders API:
  audience = api://orders
  scope    = orders:read

Billing API:
  audience = api://billing
  scope    = billing:read, billing:approve
```

A client requests an access token to call the Orders API:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "client_id": "sales-portal",
  "aud": "api://orders",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000600
}
```

This is only an **illustrative JWT payload**, not a complete token. Assume the token is properly signed by the AS, unexpired, and the caller is allowed to view some orders. The client **is permitted to use it at the Orders API**, but **must not use it at the Billing API**. If the Billing API accepts the token because it only checks `iss` and signature, it has opened a token-misuse path across resource boundaries.

> **Core rule:** "Issued by a trusted AS" does not mean "issued for every API that trusts that AS." Each API must also answer **"Is this token intended for me?"** via `aud` or equivalent audience evidence per the token validation contract.

### Comparison with Related Issues

| Issue | What Happens? | Key Control |
| --- | --- | --- |
| **Token substitution** | A token intended for API/purpose A is used at API/purpose B. | Check audience, token type, issuer, scope, and issuance contract. |
| **Replay attack** | **The same token** is reused, often after theft. | TTL, bearer token protection, revocation, mTLS/DPoP if supported. |
| **Token forgery** | A token has modified claims or is signed with a fake key. | Verify signature/MAC with trusted keys, algorithm allowlist. |
| **Privilege escalation** | Caller gains privileges beyond authority, possibly via token substitution. | AS restricts issuance rights; Resource Server enforces policy. |
| **Confused deputy** | A privileged service is tricked into using its privileges for a less-privileged party. | Bind actor/subject context, verify delegation, audience, and object policy. |

These flaws can combine: a token stolen from Orders API is then *substituted* into Billing API if Billing is weakly configured.

## 2. How Does Audience Differ from Scope and Issuer?

In JWT, `aud` (*audience*) identifies **the recipient toward which the token is directed**. Per RFC 7519, its value can be a string or an array of strings; a JWT processor must verify it belongs to the token's audience set. In OAuth systems, a Resource Server uses audience to bind an access token to the authorized API.

| Claim/Attribute | Question | Example | What Cannot Be Inferred |
| --- | --- | --- | --- |
| `iss` | **Who issued the token?** | `https://identity.example.com` | Same issuer means every API may accept it. |
| `aud` | **Who is the token for?** | `api://orders` | Right audience grants all scopes and data permissions. |
| `scope` | **What types of operations are requested?** | `orders:read` | Having read scope grants access to every tenant or other API. |
| `sub` | **Which subject is the token about?** | `user-42` or `billing-worker` | The subject is an admin or end user in every case. |
| `client_id` | **Which client participated in requesting the token?** | `sales-portal` | A valid client may use another resource's token. |
| `exp`/`nbf` | **When is the token valid?** | NumericDate | Unexpired means right purpose or unrevoked. |
| `typ` (JOSE header) | **Which profile/type does the token belong to?** | `at+jwt` | An unverified header is proof accepted by the API. |

**Audience and scope are two independent boundaries**. Billing API must not accept an `aud=api://orders` token even if the payload unexpectedly contains the string `billing:read`. Conversely, an `aud=api://billing` token is still forbidden from approving invoices if it lacks `billing:approve` or does not satisfy permissions on that invoice.

### Why Is Checking Only the Signature Still Wrong?

Two APIs may use **the same issuer and the same JWKS** to verify JWTs. Both an Orders token and a Billing token therefore **carry valid signatures under the AS's key**. If Billing checks only the signature, an Orders token can easily be treated as valid for Billing even though the AS never authorized it for that purpose.

A JWS signature protects **integrity** and signing origin per trusted key; it **does not authorize every usage of the token**. Interpreting `aud`, `scope`, and token type is the Resource Server's responsibility.

## 3. How a Token Substitution Attack Unfolds

Suppose a client can easily obtain an access token with scope `orders:read`, whereas obtaining a token with Billing privileges requires stricter policy. The Billing API has the flaw of **not checking audience**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    participant B as Billing API (vulnerable)
    C->>AS: Request token for Orders API
    AS-->>C: Token A: aud=api://orders
    C->>O: GET /orders (Token A)
    O->>O: Verify signature, iss, aud, scope
    O-->>C: Authorized result
    C->>B: GET /invoices (Token A)
    B->>B: Verify only signature, iss, exp
    Note over B: Skips aud / token type
    B-->>C: May return unauthorized data
```

The flaw is not that the AS issued the Orders token: that token may be completely legitimate. **The Billing API misidentified the authorization proof**. If Billing also relies on generic claims like `read`, or fails to check scopes and object policies thoroughly, the impact is even worse.

**Correct flow:** Billing API rejects the `aud=api://orders` token right inside the authentication/token validation layer. A client wanting to access Billing must obtain an **access token issued for Billing** with matching scopes per AS policy.

### A Variant: API A Forwards the Token to API B

Malicious clients are not the only cause. In microservices architectures, **Orders API might accidentally forward the request's raw `Authorization` header to Billing API**:

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Portal
    participant O as Orders API
    participant B as Billing API
    U->>O: Token A: aud=orders
    O->>O: Verify A, process order
    O->>B: Forward Token A
    alt Billing validates audience properly
        B-->>O: Reject (wrong token audience)
    else Billing trusts only issuer/signature
        B-->>O: Returns data outside token contract
    end
```

This is a *token forwarding* or *token relay* design flaw. A token issued for **Orders API** is not a credential automatically usable at **Billing API** simply because both APIs belong to the same organization. If service A needs to call B, it must determine **whose permissions are being exercised** and select the proper way to obtain a token for B.

## 4. The Audience Contract Between AS, Client, and Resource Server

A secure architecture should clearly answer:

1. **Who identifies the target API?** An identifier such as `api://orders` or a resource URI such as `https://api.example.com/orders` can be used; the value must be registered/agreed upon between the AS and RS.
2. **Which APIs may the client request tokens for?** The AS checks client registration, grant, user/consent, and resource policies; clients cannot pick audiences arbitrarily beyond authority.
3. **How does the AS set `aud`?** It can be a string or audience set per contract, but should be scoped tightly to actual need.
4. **Which `aud` does the RS verify?** Each API has its own **expected audience**. Never leave it blank or "trust all tokens from this issuer."
5. **Which resource do the token's scopes/permissions belong to?** `orders:read` and `billing:read` must have clear semantics; do not treat a generic `read` string as permission across all APIs.
6. **When API A calls B, what is the authorization source?** User permissions, service principal permissions, or an AS-approved delegation/token exchange?

### String and Array Audience

JWT examples:

```json
{"aud": "api://orders"}
```

```json
{"aud": ["api://orders", "api://billing"]}
```

Under RFC 7519, both `aud` representations can be valid. The Resource Server must check **exact membership** per contract, not convert the array to a string and call `contains("orders")`.

Multi-audience tokens are **not inherently non-compliant**. However, if a token works at two unrelated APIs, its usage scope and leak impact expand. To apply *least privilege*, issue tokens with a narrow audience or an explicitly designed and controlled recipient set. **Never add Billing to the audience of every Orders token to "fix" 401 errors.**

### Audience Does Not Necessarily Equal Endpoint URL

Strings like `api://orders` and `https://api.example.com/orders` might both designate the Orders API in **different contracts**. The Resource Server should not assume they are equivalent; it must match **the exact audience value agreed between the AS and API**.

With JWT, exact string matching has clear semantics. Never use substrings, URL prefixes, domain names, or path splitting to widen audience outside the contract. Checking redirect URLs, CORS origins, and `aud` are **three different problems**; an API whose CORS allows an origin does not mean it accepts tokens intended for that origin/API.

## 5. AS Issuing Target-Specific Tokens: OAuth Resource Indicators

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter for clients to describe the **intended resource/Resource Server** when requesting authorization or tokens, if the AS supports this profile.

Example of a confidential client requesting a token solely for Orders:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

The AS must verify the client is allowed to use `client_credentials`, authorized to request `orders:read`, and allowed to access this resource. Example response:

```json
{
  "access_token": "<orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

The actual access token may be JWT or opaque. If JWT, `aud` may be mapped to `api://orders` per AS configuration; there is no universal rule that it **must** match the `resource` string in the request. For opaque tokens, the RS relies on contract/introspection to prove equivalent audience.

**`resource` is a controlled request, not a right to self-grant audience.** If a client sends `resource=https://api.example.com/billing` without permission to use Billing, the AS must reject or handle it per appropriate issuance policy, not issue a token merely because the URL is syntactically valid.

### Separating Audience and Object Access Permissions

A token with `aud=api://orders` is necessary to call the Orders API, yet the API must still enforce limits:

```text
Access token: aud=api://orders, scope=orders:read

GET /orders/order-101 -> check tenant/owner/ACL, may allow
GET /orders/order-202 -> check tenant/owner/ACL, may deny
POST /orders          -> requires separate write permission, must reject read-only token
```

Audience restricts the **target API**, scope restricts the **operation type**, and object/tenant authorization restricts **specific data**. These layers do not replace one another.

## 6. API A Needs to Call API B: Proper Ways to Obtain Tokens

When API A processes a request and needs to call B, first distinguish **two access semantics**.

| Need | Permission Source | Suitable Approach |
| --- | --- | --- |
| Orders API calls Billing with the **service's own permissions**, e.g., system sync job. | Identity and permissions of `orders-service`. | Confidential client obtains a Billing token via Client Credentials, if AS permits. |
| Orders API calls Billing **on behalf of the user** to view only invoices the user is allowed to see. | User + client/actor + delegation chain. | Delegation/on-behalf-of or OAuth Token Exchange if AS supports it and policy is configured. |
| Orders API only needs a few Billing fields to return a report. | Permissions narrowed to task and resource. | Request downscoped token: Billing `aud`, narrow scope, appropriate TTL; verify data permissions at Billing. |
| Client originally has Orders token yet needs to call Billing directly. | User/client permissions toward Billing. | Client obtains a **separate access token for Billing** via appropriate OAuth flow; do not reuse Orders token. |

### 6.1. Token Exchange: Exchanging Tokens, Not "Editing `aud`"

**RFC 8693 — OAuth 2.0 Token Exchange** provides a framework for a client to present an input token and request an output token for a different resource/audience, per **AS policy**. Not every AS supports or enables this feature.

```mermaid
sequenceDiagram
    autonumber
    participant P as Portal
    participant O as Orders API
    participant AS as Authorization Server
    participant B as Billing API
    P->>O: Token A (aud=api://orders)
    O->>O: Verify A, object policy
    O->>AS: Token exchange request<br/>subject_token=A, resource=Billing
    AS->>AS: Authenticate client + verify delegation<br/>scope, audience, actor, user
    alt Permitted
        AS-->>O: Token B (aud=api://billing, narrow scope)
        O->>B: Call Billing + Token B
        B->>B: Validate Token B + invoice permissions
        B-->>O: Authorized result
    else Not permitted
        AS-->>O: Reject exchange
    end
```

Token A **is not modified**. The AS issues a **new Token B** if policy permits, with suitable audience/claims/credential binding. Fields like `subject_token` and `actor_token` in Token Exchange can help describe user and actor per specific profiles. The AS must verify whether the client is permitted to exchange, what delegation it holds, and whether it may request that scope/resource.

Never assume token exchange automatically preserves all user permissions, nor automatically lets a service obtain a stronger token than the input token. When a flow requires user permissions, **using the service's Client Credentials to bypass user authorization** can turn the service into a *confused deputy*.

### 6.2. Client Credentials Flow Does Not Replace User Context

An access token obtained via `grant_type=client_credentials` typically represents **application permissions**, without end-user authentication/authorization in that grant.

For example, `orders-service` has technical permission `billing:read` to read internal payment details. When a user is not allowed to view sensitive invoices, Orders API **cannot rely solely on the service token to return that data to the user**. It must check the user's access policy and specific data before returning results to the caller.

Right audience is a necessary condition, yet **does not cure misuse of service credentials**.

## 7. How Does a Resource Server Validate Audience?

### 7.1. JWT Access Tokens

Suppose Billing API configures:

```yaml
trustedIssuer: "https://identity.example.com"
expectedAudience: "api://billing"
acceptedTokenProfile: "JWT access token"
acceptedAlgorithms: ["RS256"]
requiredScopeForRead: "billing:read"
```

This is an **illustrative configuration**, not a schema to copy directly into a specific framework.

A verification pipeline:

1. **Extract token from the proper location** (usually `Authorization: Bearer` over HTTPS), checking syntax/size limits.
2. **Select trusted issuer** from configuration. Use unverified `iss` only as a *hint* to pick an issuer from a configured allowlist when supporting multiple issuers; do not trust the claim immediately.
3. **Verify JWS signature/MAC** using keys linked to that issuer and allowed algorithms. `kid` only selects a key from the trusted key set; never fetch JWKS from an arbitrary URL in the header.
4. **Check verified claims:** exact `iss` match, valid `exp`/`nbf` and profile-compliant token type, `aud` accurately contains `api://billing`.
5. **Check permissions:** `billing:read` scope for the read endpoint, tenant/owner/ACL permissions, invoice state, and user/client context.
6. **Apply revocation/dynamic permission state** if business requirements need fresher state than the JWT's TTL.

Illustrative Java pseudocode:

```java
VerifiedAccessToken authenticateBilling(HttpRequest request) {
    String raw = extractBearerToken(request);

    // Verifier is configured with trusted issuer, allowed algorithms, and key set.
    VerifiedJwt jwt = trustedJwtVerifier.verify(raw);

    requireExactIssuer(jwt, "https://identity.example.com");
    requireAudienceMember(jwt.audiences(), "api://billing");
    requireValidTokenTimes(jwt, clock.now());
    requireExpectedAccessTokenType(jwt);
    requireScope(jwt, "billing:read");

    return toVerifiedAccessToken(jwt);
}

Invoice getInvoice(String invoiceId, HttpRequest request) {
    VerifiedAccessToken token = authenticateBilling(request);
    Invoice invoice = invoiceRepository.findById(invoiceId);
    authorization.requireCanReadInvoice(token, invoice);
    return renderAllowedInvoiceFields(invoice);
}
```

This is **pseudocode**, not built-in Spring Security APIs. In Spring Security Resource Server, issuer/JWK configuration can support token verification; **audience validators and object-level authorization must be configured/checked per framework version**. Do not assume setting `issuer-uri` alone enforces each API's expected audience.

**Bug-prevention example:** Never check `jwt.getAudience().toString().contains("billing")`; compare **exact audience elements**. If a token has `aud=api://billing-test` or `aud=https://billing.attacker.example`, substrings can lead to false acceptance.

### 7.2. Opaque Access Tokens

Opaque tokens have no contract for the Resource Server to decode `aud` itself. Billing API uses a **trusted configured introspection endpoint** (RFC 7662). The response might look like:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-42",
  "aud": "api://billing",
  "scope": "billing:read",
  "exp": 1800000600
}
```

`active=true` alone **is not enough**. The API must prove the token is active **and** intended for Billing, with valid scope/permissions. If the AS does not return `aud` in introspection, there must be a **trusted alternative contract** (e.g., resource-scoped introspection and designed audience confirmation); never assume every active token is valid for Billing.

Do not send an opaque token to a list of ASs to guess which one accepts it. That both leaks the token and breaks the Resource Server's issuer/trust boundary.

### 7.3. OIDC ID Tokens Do Not Replace API Access Tokens

An **OIDC ID Token** is a JWT intended for an **OIDC client/Relying Party**; its `aud` typically contains `client_id`, not Billing API's resource identifier. The API must not accept an ID Token as an access token merely because the ID Token carries a signature from the same OP and is unexpired.

With JWT access tokens under **RFC 9068**, header type `typ=at+jwt` and a dedicated validation profile help reduce *cross-JWT confusion*. Verify exact `aud`, token type, and required claims so tokens intended for the **client** are not used at an API intended for a **resource**.

Refresh tokens must also never be sent as bearer access tokens to an API: they are credentials for the client to request new tokens at the AS, with different lifecycles and protection policies.

## 8. Two APIs Sharing Issuer and Scope Names: Resource Binding Is Still Required

An easily overlooked case is two APIs using generic scope names:

```text
Analytics API: aud=api://analytics, scope=read
Admin API:     aud=api://admin,     scope=read
```

If Admin API checks only `scope=read` and verifies signature and issuer, an Analytics token will be wrongly accepted. Scope names should carry clear context, such as `analytics:read` and `admin:read`, **yet renaming scopes still does not replace audience validation**.

Another scenario:

```json
{
  "iss": "https://identity.example.com",
  "aud": ["api://analytics", "api://admin"],
  "scope": "read",
  "exp": 1800000600
}
```

A multi-audience token may be valid under the JWT standard, yet **the scope and permission contract across APIs becomes ambiguous**. If a token genuinely needs to work at multiple APIs, per-resource policies, scoped permissions, and clear per-API scope meanings must be designed. For sensitive operations, resource-specific tokens are usually easier to control and limit blast radius.

## 9. Multi-Tenant Systems and Multiple Authorization Servers

An API may serve multiple tenants or trust multiple issuers. This makes token substitution more complex:

- **Wrong issuer:** tokens from staging/another tenant must not be trusted merely because they use the same Identity Provider or share a `kid`.
- **Wrong audience:** tokens from the right issuer yet intended for another resource must still be rejected.
- **Wrong tenant:** tokens with right issuer and audience do not automatically permit accessing another tenant/record.
- **Wrong subject semantics:** `sub` in Client Credentials may represent a service principal, not an end user. Do not map it directly to user permissions.
- **Key confusion:** a `kid` is meaningful only within the key set bound to the right issuer; never cache keys globally by `kid` alone and ignore issuer.

Example of an API using two **explicitly permitted** issuers:

```yaml
trustedIssuers:
  - issuer: "https://id.example.com/realms/tenant-a"
    expectedAudience: "api://orders"
    keySource: "jwks-from-configured-tenant-a-issuer"
  - issuer: "https://id.example.com/realms/tenant-b"
    expectedAudience: "api://orders"
    keySource: "jwks-from-configured-tenant-b-issuer"
```

This is an illustrative configuration only. Even when both issuers share audience `api://orders`, Orders API must still enforce **tenant isolation** on data; sharing an audience does not mean all data shares one permission domain.

In multi-AS setups, reading unverified `iss` should only be used to **select an issuer configuration from an allowlist**, then verify the signature with that issuer's keys and re-verify `iss`. Never dynamically fetch metadata from any `iss` URL provided by the token: that can allow attackers to self-sign tokens for an issuer they operate, or even open SSRF vectors.

## 10. Stolen Tokens, Replay, and Limits of Audience

**Audience is not a complete anti-replay defense.** It prevents a token from being used at an **API outside its audience**, yet if a bearer token is stolen, whoever holds it can try using it at **the valid target API** until the token is rejected.

Additional protection layers:

| Layer | Goal | Limitation to Understand |
| --- | --- | --- |
| **Narrow audience** | Token works only at the needed API; reduces cross-resource token substitution. | Does not stop thieves from using the token at the right-audience API. |
| **Narrow scope + object policy** | Only permitted operations and data. | Broad scopes or weak object checks still permit abuse. |
| **Short TTL, `exp`/`nbf`** | Shrinks the window a token can be used. | Token can still be used during its validity window. |
| **HTTPS, secure storage & logging** | Prevents bearer token leakage in transit, URLs, observability. | Does not replace token validation or authorization. |
| **mTLS certificate-bound token** (RFC 8705) | Binds token to sender's certificate/key. | RS must verify key proof of possession and token binding. |
| **DPoP** (RFC 9449) | Binds token to client key and request proof. | Requires AS/RS support and proper proof verification. |
| **Introspection/revocation/dynamic policy** | Reflects changed token status and permissions. | Long caches or APIs skipping status checks still have revocation lag. |

Rotating `client_secret` during an incident **does not automatically invalidate already-issued JWT access tokens**. Active circulating tokens, revocation mechanisms, denylists, TTLs, user/client states, and data permissions must be addressed.

## 11. Validation Policy Pattern and Error Responses

Suppose Billing API's rules are:

```text
Expected issuer:  https://identity.example.com
Expected audience: api://billing
Expected token:   OAuth access token
For GET /invoices/{id}: scope billing:read
Object policy:    user/client is allowed to view invoice within tenant
```

The decision can be expressed as:

```text
allow(request) =
    tokenValidAndTrusted
    AND tokenIsAccessToken
    AND issuerMatchesConfiguredAS
    AND audienceIncludesApiBilling
    AND tokenWithinValidityWindow
    AND requiredScopePresent
    AND principalMayAccessRequestedInvoice
```

```mermaid
flowchart TD
    A["Billing API receives bearer token"] --> B{"Valid token?<br/>source, signature/status, timestamps"}
    B -- No --> X["401 / invalid_token"]
    B -- Yes --> C{"Valid access token<br/>and aud=api://billing?"}
    C -- No --> X
    C -- Yes --> D{"Has billing:read<br/>for endpoint?"}
    D -- No --> Y["403 / insufficient_scope"]
    D -- Yes --> E{"Allowed to access invoice<br/>per tenant/ACL/policy?"}
    E -- No --> Z["403 or 404 per policy"]
    E -- Yes --> F["Allow with permitted<br/>data fields"]
```

Under OAuth Bearer Token Usage (RFC 6750), invalid token errors usually return `401 Unauthorized` and an appropriate `WWW-Authenticate`, while missing scope usually leads to `403 Forbidden`, possibly with `insufficient_scope`. Choosing `403` versus `404` for unauthorized objects depends on policies to avoid disclosing existence. Never return raw tokens, sensitive claims, or key details in error messages.

**Never "quick-fix" by removing the audience validator** when service A receives `401` from B. The fix is inspecting the token service A sent, the requested grant/resource, scope registrations, and AS policy to issue **the right token B for the purpose**.

## 12. Security Test Scenarios

Setup:

```text
Single issuer: https://identity.example.com
Orders API:    aud=api://orders,  scope=orders:read
Billing API:   aud=api://billing, scope=billing:read
Admin API:     aud=api://admin,   scope=admin:manage
```

All JWTs in the table are assumed unexpired unless noted otherwise.

| Token / Request | Expectation at Billing API | Reason |
| --- | --- | --- |
| JWT `aud=api://billing`, valid signature/issuer/token type, `billing:read`, valid invoice permission. | **Allow** per policy. | Right audience, action, and resource. |
| JWT `aud=api://orders`, valid signature/issuer, `orders:read`. | **Reject**. | Token was issued for Orders API. |
| JWT `aud=api://orders` yet payload also includes `billing:read`. | **Reject**. | Scope does not replace audience. |
| JWT `aud=api://billing-test` or `api://billing-old`. | **Reject**. | Must not match audience via prefix/substring. |
| JWT `aud=["api://orders","api://billing"]`, valid Billing scope, policy permits multi-audience tokens. | **May allow** after all checks. | Array audience valid if contract permits and permissions suffice. |
| JWT `aud=api://billing` lacking `billing:read`. | **Reject**. | Insufficient scope. |
| JWT `aud=api://billing`, sufficient scope, invoice belongs to another tenant. | **Reject**. | Object/tenant authorization remains mandatory. |
| JWT validly signed by unknown issuer with that issuer's private key. | **Reject**. | Signature does not come from trusted source. |
| OIDC ID Token with `aud=sales-portal`, valid issuer/signature. | **Reject**. | Wrong token type/purpose and audience. |
| Opaque token introspection `active=true` yet does not prove Billing audience per contract. | **Reject / insufficient authorization proof**. | `active` does not equal valid `aud`. |
| Old Billing JWT already expired despite sufficient scope. | **Reject**. | Token no longer within validity window. |
| Billing JWT copied and replayed at Billing, still unexpired. | **Risk of acceptance if purely bearer**. | Right audience does not block replay itself; requires protection/binding/revocation. |

### Reasoning Exercises

**Question 1.** Why must Billing API reject Token A intended for Orders even when both APIs share an AS and verify using the same public key?

**Question 2.** A developer proposes adding `api://billing` to the `aud` array of every Orders token to avoid requesting a new token. What are the security impacts of this design?

**Question 3.** When Orders API calls Billing **on behalf of a user**, why can using Orders' Client Credentials with higher Billing privileges than the user be a bug?

**Question 4.** How are `resource` in RFC 8707 and `aud` in JWT related? Can a client pick any resource arbitrarily?

**Question 5.** If `aud` matches yet `scope` is missing, or `scope` suffices yet the resource belongs to another tenant, how must the API respond?

**Question 6.** An opaque token has `active=true` with no `aud` in the introspection response. What should the API do to avoid token substitution?

**Question 7.** Why do DPoP or mTLS not replace the audience validation step?

**Answer guidance:**

1. The signature proves the token was signed by the right AS, whereas audience identifies the **target API**; two APIs have no right to swap tokens.
2. Expands usage scope and leak impact, blurring scopes/policies across APIs; separate tokens tailored to exact needs should be issued.
3. A service token reflects **application permissions**, not automatically proving the user is allowed to access Billing. Policy-compliant delegation/token exchange and object-level authorization are needed.
4. `resource` is a parameter where the client requests a resource; the AS evaluates permission and can map it to audience per contract; clients cannot self-grant.
5. **Reject** whenever any condition fails; scope and data permissions are independent layers.
6. Use a trusted introspection/resource-binding contract confirming the token is for the API; lacking required evidence, **never accept based on `active` alone**.
7. Sender-constraining proves the sender possesses the key bound to the token; it does not determine **which API** or permissions the token was issued for.

## 13. Implementation Checklist

- [ ] Each Resource Server has a **clear expected audience** and checks audience on every access token.
- [ ] AS restricts which resources/audiences and scopes clients may request; tokens are issued strictly for needed purposes.
- [ ] For JWTs, verify issuer, signature, algorithm, expiration, token type, audience, and scope per contract.
- [ ] Compare audience **by exact element**, supporting string/array per profile; never use substrings or lookalike domains.
- [ ] For opaque tokens, use a trusted introspection source and ensure evidence of matching audience/resource.
- [ ] Never use ID Tokens, refresh tokens, or client assertions as API OAuth access tokens.
- [ ] Never forward API A bearer tokens to API B by default; request a token for B via valid grant or token exchange.
- [ ] When using delegated access, preserve exact user and actor context; never elevate privileges via service credentials.
- [ ] Enforce scope, tenant, owner/ACL, and per-object permissions alongside audience checks.
- [ ] Limit TTL, token scope, storage, and logging locations; consider mTLS/DPoP in high-risk environments.
- [ ] Test wrong audience, lookalike audience, wrong issuer, wrong token type, missing scope, wrong-tenant object, and replayed tokens.
- [ ] Audit token source, client/subject, audience, and denial decisions **without storing raw tokens or credentials**.

## Foundational Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS, Resource Server, client, access token, and scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting tokens at APIs, `invalid_token`, and `insufficient_scope`.
- **RFC 7519 — JSON Web Token (JWT):** `aud`, `iss`, time claims, and string/array forms of audience.
- **RFC 7662 — OAuth 2.0 Token Introspection:** confirming opaque tokens and `active`, `aud`, `scope` metadata where applicable.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting tokens for target resources.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens and binding delegation across services.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** distinguishing token types and validating JWT access tokens.
- **RFC 8725 — JWT Best Current Practices:** preventing algorithm, issuer, and token type confusion.
- **RFC 8705 / RFC 9449:** mTLS certificate-bound access tokens and DPoP to limit abuse of stolen bearer tokens.

**Key takeaway:** A token issued for **API A** does not become a valid credential for **API B** merely because its signature is valid, it shares an issuer, or it has a familiar-looking scope name. **Audience is the token recipient boundary**, scope is the operation boundary, and object/tenant permissions must be enforced by the API. To call API B, obtain **the right token for B** per AS policy and verify every condition before use.
