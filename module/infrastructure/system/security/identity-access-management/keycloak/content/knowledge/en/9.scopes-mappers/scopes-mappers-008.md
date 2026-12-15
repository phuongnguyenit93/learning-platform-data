# Audience mappers and binding tokens to target APIs

An access token with a valid signature is not automatically permitted at every API that receives it. The token may have been issued by the right Keycloak instance, for the right user, yet be intended solely for a different service.

The `aud` claim represents audience—the intended recipient of the token. Audience mappers in Keycloak place this information into tokens per design. APIs must verify audience alongside the remaining conditions to prevent accepting a token outside its intended scope of use.

## 1. Lesson objectives

After this lesson, you will be able to:

- Distinguish audience, issuer, requesting client, and subject roles.
- Choose an Audience mapper or Audience Resolve mapper based on the system's authorization model.
- Configure explicit audiences for users and service accounts.
- Design APIs to accept only tokens intended for them.
- Test wrong-audience tokens, multi-audience tokens, missing claims, or mistyped claims.
- Evaluate audience across gateways, multiple APIs, and multi-tenant architectures.

This lesson focuses on OIDC/OAuth JWT access tokens in Keycloak, independent of language or framework. For introspection or other token formats, the recipient-binding principle must still be applied via the corresponding verification contract.

## 2. Four questions a token must answer separately

| Question | Relevant data or condition |
|---|---|
| Who issued the token? | `iss` along with key and trust configuration |
| Which subject does the token represent? | `sub` and agreed identity context |
| Which client requested the token? | `azp` in Keycloak tokens per context, or equivalent protocol data |
| Which API is allowed to receive the token? | `aud` |
| What may the subject do? | Roles, scopes, permissions, and resource policies |

These questions do not substitute for one another. Right issuer does not mean right API; right audience does not mean sufficient permissions; having a role does not mean the token was meant for that API.

For example:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "azp": "employee-portal",
  "aud": ["orders-api"],
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Interpreted under the example contract:

- Keycloak in realm `company` issued the token.
- The subject is the user represented by `sub` under that issuer.
- `employee-portal` is the client involved in requesting the token.
- `orders-api` is the target API listed in audience.
- `order-reader` is an action permission to be interpreted by the API alongside data conditions.

The payload above illustrates structure only, not a usable token.

## 3. Risks of checking only the signature

Suppose an organization runs `orders-api` and `billing-api`, both trusting Keycloak in realm `company`.

```text
Token T intended for orders-api
  -> valid Keycloak signature
  -> not expired
  -> user authenticated
```

If `billing-api` checks only signature and expiration, it could accept T even though the token was not intended for it. Risk increases when tokens carry unrelated roles, overly broad mappers, or when an API misinterprets a generic claim out of scope.

Audience verification adds an explicit constraint:

```text
billing-api receives T
  -> aud does not include billing-api
  -> reject per verification contract
```

Do not wait until business-logic checks to discover a token belongs to another service. Audience is part of token acceptance conditions.

### Audience does not eliminate all token reuse risks

A bearer access token can still be used by whoever holds it at its valid audience during its valid window and conditions. Audience restricts recipients; it does not bind tokens to a specific device or connection.

Protecting tokens from leakage, managing lifetimes, and sender-constraining mechanisms (if used in your architecture) remain separate concerns.

## 4. Naming audience as a contract

In Keycloak, audience can be a client ID representing an API or an agreed custom value.

For example:

```text
orders-api
```

or:

```text
urn:company:api:orders
```

Audience does not have to be the API's network URL. What matters is that the issuer, requesting client, and API agree on its meaning and comparison rules.

### Practical rules

- Audience should identify a recipient with a clear trust boundary.
- APIs configure expected values server-side.
- Do not take expected audience directly from arbitrary caller-supplied request parameters.
- Do not use substring matching or domain wildcards for audience.
- If multiple equivalent names exist during a migration, enumerate an intentional, time-bounded allowlist.

A URI in `aud` is an identifier to match per contract, not an instruction for the API to fetch content from that URI.

## 5. Audience mapper: explicitly adding a recipient

The Audience mapper allows configuring a specific audience to insert into tokens when the mapper is active. Configuration can pick a client audience or custom audience depending on version capabilities.

Example of a client scope for order access:

```text
Client scope: orders-access
  audience mapper:
    orders-api
  role scope mappings:
    order roles permitted by design
  role mappers:
    permission structure needed by the API
```

When the scope applies properly and the mapper emits audience into the access token, the target result is:

```json
{
  "aud": ["orders-api"]
}
```

### Illustrative configuration snippet

```json
{
  "name": "orders-api-audience",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-audience-mapper",
  "config": {
    "included.client.audience": "orders-api",
    "access.token.claim": "true",
    "id.token.claim": "false"
  }
}
```

This is an illustrative mapper, not a full client or client scope representation. Verify fields supported by your version and read back the effective configuration after applying.

If using a custom audience, configure the custom value field per the corresponding mapper instead of assuming you must create a dummy client named after a URI audience.

### Audience mappers do not automatically grant roles

Adding `orders-api` to audience does not grant `order-reader` to the subject. The API must still check permissions and resource scope.

With a hardcoded audience mapper, a subject can receive that audience whenever the mapper applies without holding corresponding client roles. This is not inherently a bug; it requires the API to enforce action permissions after checking audience.

## 6. Audience Resolve mapper: deriving audience from client roles

The Audience Resolve mapper derives audience based on client roles resolved during token issuance per Keycloak configuration.

Idea:

```text
Subject has eligible permissions for orders-api
    -> client orders-api can be resolved as audience
```

If the subject holds roles across multiple clients and current scope allows them, the result may contain multiple audiences. Role scope mappings, Full Scope Allowed, and related mapper settings must be evaluated together.

### Example

```text
Effective roles:
  orders-api: order-reader
  reporting-api: report-reader

Token scope:
  allows orders-api roles
  disallows reporting-api roles by design

Resolved audience target:
  orders-api
```

Do not infer from direct role lists in the Admin Console that audience will always match that client list. Roles can arrive via groups or composites, and resolution in a token context still depends on applicable scopes.

### Convenience and control trade-offs

Audience Resolve reduces static audience declarations when the role model already reflects which APIs need access. However, it also creates coupling between role changes and emitted audiences.

For example, adding a `billing-api` client role into a broad composite can affect resolved audiences on clients using this mapper. Assess both permissions and token output whenever editing the role graph.

Do not treat Audience Resolve as automatic discovery of every API an application will call. It relies on the configuration model, not runtime observation of application architecture.

## 7. Which mapper to choose?

| Scenario | Approach to consider |
|---|---|
| Client targets a specific API and audience should not depend on roles | Specific Audience mapper |
| API has a custom audience not using a client ID | Audience mapper with custom audience |
| System deliberately uses client roles to identify relevant resource servers | Audience Resolve mapper, paired with restricted scopes |
| A token should serve only a narrow business context | Dedicated client scope and audience mapper for that context |
| Calling multiple APIs from one token | Explicitly evaluate audience list, per-API permissions, and blast radius |

There is no rule forcing a single mapper across an entire realm. However, multiple mappers adding audiences can create a broader recipient set than intended.

When reviewing, check mappers on the client, its dedicated config, default client scopes, and applied optional client scopes. Do not inspect only a newly created mapper while overlooking a shared scope adding another audience.

## 8. Audience, default scopes, and optional scopes

An audience mapper in a default client scope can apply without the client explicitly sending that scope's name in the request.

A mapper in an optional client scope typically requires the scope to be requested and accepted per corresponding OIDC configuration.

For example:

```text
employee-portal
  default scopes:
    profile-lite
  optional scopes:
    orders-access
    reports-access
```

Target:

```text
scope=openid orders-access
  -> audience orders-api per configuration

scope=openid reports-access
  -> audience reporting-api per configuration
```

Actual outcomes still depend on scope applicability conditions, role scopes, and other mappers. Do not treat a scope name as carrying audience semantics unless a mapper is configured.

### Optional is not a secret

A client permitted to request a scope can know and send that scope name. Do not attach a scope with a sensitive audience merely because the normal UI does not request it.

Permission to request an audience, action permissions, and emitted data must be bounded by real policies, not by hiding scope names in frontend code.

## 9. Configuring APIs to verify audience

An API must hold its own trust configuration, such as:

```text
Trusted issuer:
  https://sso.example.internal/realms/company

Accepted audience:
  orders-api

Order read permission:
  resource_access.orders-api.roles contains order-reader
```

A general verification sequence:

```text
1. Extract access token from the location permitted by the API contract.
2. Verify token with trusted keys and algorithms.
3. Check issuer, timestamps, and token type per chosen verification profile.
4. Check audience contains the exact recipient identifier of this API.
5. Check required roles/scopes/permissions.
6. Check tenant, ownership, and resource conditions.
```

Libraries may perform these checks in different orders and APIs. What matters is that all required conditions execute before permitting sensitive operations.

### String and array forms

The `aud` claim can be a string or an array of strings per JWT structure accepted in the contract.

```json
{ "aud": "orders-api" }
```

```json
{ "aud": ["orders-api", "reporting-api"] }
```

Applications must handle supported shapes accurately. Do not check by substring matching in raw JSON or joining an array into a string and searching.

For example, `orders-api-test` must not match `orders-api`. Missing `aud`, wrong type, or missing expected value must follow the API's rejection policy.

## 10. Recipient verification pseudocode

```text
function authorizeReadOrder(request, order):
    token = verifyAccessToken(
        request.bearerToken,
        trustedIssuer = COMPANY_ISSUER,
        expectedAudience = "orders-api"
    )

    if token is invalid:
        return DENY

    roles = token.resource_access["orders-api"].roles or emptySet
    if "order-reader" not in roles:
        return DENY

    if not membershipService.mayRead(token.subject, order.tenantId, order.id):
        return DENY

    return ALLOW
```

`verifyAccessToken` represents full verification per the system's library and token profile, not merely base64 decoding or reading payload fields.

Do not use a key or key URL arbitrarily chosen by the caller from the token to bypass trusted issuer configuration. Key retrieval, algorithm selection, and rotation must stay inside the designed trust boundary.

If an API accepts multiple issuers or audiences, configure explicit trust relationships. Do not open wildcards across all realms or all API names just to save lines of configuration.

## 11. Why azp does not replace aud

In Keycloak tokens you commonly see:

```json
{
  "azp": "employee-portal",
  "aud": ["orders-api"]
}
```

The two values answer different questions:

```text
azp: which client was involved in requesting the token?
aud: which recipient is permitted to accept the token?
```

If `orders-api` checks only `azp=employee-portal`, it has not verified the token was issued for the API itself. The same client can obtain tokens for different contexts or APIs.

An API can additionally enforce a policy accepting tokens only from a specific set of calling clients when needed. That is an extra condition, not a reason to drop audience or permission checks.

Do not treat `azp` as an administrative role or proof the user completed a specific MFA level.

## 12. ID tokens and access tokens have different audience contracts

An ID token serves an OIDC client receiving authentication results. Its audience usually binds to that client per protocol.

An access token serves a resource server/API in the authorization architecture. APIs must verify per access token contract rather than accepting an ID token simply because signatures and some claims look similar.

### An easily confused design

If a component acts both as a login client ID and uses the same string as an API audience, checking `aud` alone may not distinguish which token type the API must accept.

Define a clear verification profile for token type, issuer, audience, and conditions matching Keycloak and your library. Do not rely on a `typ` value guessed from another product without checking real tokens.

The example mapper in this lesson puts audience into the access token and not into the ID token via the illustrative flags. That setting supports a clear contract but does not replace verification configuration in applications.

## 13. Service accounts and API audience

Suppose `stock-sync-service` uses client credentials to call `orders-api`.

```text
Authenticating client:
  stock-sync-service

Subject:
  corresponding service account

Target audience:
  orders-api

Required permission:
  orders-api: order-reader
```

An illustrative token may contain:

```json
{
  "azp": "stock-sync-service",
  "aud": ["orders-api"],
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

The calling service's client ID does not automatically become the required audience for the receiving API. Configure an audience mapper or appropriate resolve mechanism.

Also do not add `orders-api` to audience and skip service account roles. A token with the right recipient yet lacking read permissions must still be rejected by the API.

A missing-audience error should not be "fixed" by disabling audience validation on the API. Reconcile mappers, client scopes, role scopes, and the service's token flow.

## 14. One token for multiple APIs

A token can contain multiple audiences:

```json
{
  "aud": ["orders-api", "reporting-api"]
}
```

This puts both APIs in the declared recipient set. It does not automatically grant all system APIs permission to accept the token, nor does it give both APIs' roles identical meaning.

Evaluate:

- Why the same token must work across both APIs.
- Whether the token carries unnecessary data or permissions for the other API.
- If one token holder is compromised, what reuse blast radius exists at the remaining audiences.
- Whether both APIs share lifetime and revocation needs.
- Whether per-context tokens or another supported delegation mechanism should be used instead.

Do not add every API to one shared audience mapper just so every call works. That defeats most of the value of recipient binding.

## 15. Gateways, internal APIs, and token forwarding

An architecture might look like:

```text
Client -> API Gateway -> orders-api -> shipping-api
```

Determine which party is the token recipient and where tokens are verified.

### Gateways do not automatically change audience

If the gateway forwards an `aud=orders-api` token straight to `shipping-api`, the token does not automatically become meant for `shipping-api` just because an internal component forwarded it.

Architectural options can include:

- Designing a logical resource server with clearly defined trust boundaries.
- Issuing tokens with an actively evaluated audience set.
- Using a supported token exchange or delegation mechanism to obtain a token for the downstream API.
- Using a dedicated service identity for internal calls when appropriate to business requirements.

Each option has consequences for subject, permissions, and auditing. Do not rewrite the `aud` claim in a payload and assume the token remains valid; signed contents cannot be modified like a routing header.

### Headers added by gateways

If internal APIs trust identity headers injected by a gateway, protect the channel and header source, and block external callers from spoofing them. An audience mapper does not automatically authenticate forwarded headers.

Do not remove token checks from internal APIs simply because the network is labeled internal without an explicit alternative trust contract.

## 16. Audience in multi-tenant systems

Audience identifies the receiving API, not necessarily which tenant a subject may access.

```json
{
  "aud": ["orders-api"],
  "tenant_ids": ["tenant-a"]
}
```

This token may be intended for `orders-api`, yet it must not allow reading tenant B's orders. The API must still verify authoritative membership and the resource's tenant.

If using separate realms per tenant, verify the exact tenant realm issuer and allowed issuer-audience pairings. Two realms can both emit audience `orders-api`, yet an API must not trust every realm merely because audience strings match.

If deliberately using per-tenant audiences, manage cardinality, provisioning sources, and comparison logic. Do not let callers pick expected audience from a tenant parameter and accidentally validate out-of-scope tokens.

## 17. Audience test matrix

Prepare two test APIs and tokens issued under controlled configurations.

| Token or scenario | Result at orders-api |
|---|---|
| Valid issuer, valid audience, sufficient permissions and data scope | Allowed per business logic |
| Valid issuer, `aud=billing-api` | Rejected |
| Has `order-reader` but lacks orders-api audience | Rejected |
| Has orders-api audience but lacks `order-reader` | Rejected for operations requiring that role |
| Has orders-api audience but untrusted issuer | Rejected |
| Missing audience claim | Rejected per API contract |
| Audience as exact string | Handled properly if accepted by contract |
| Audience as array containing exact value | Handled properly per multi-audience policy |
| Audience contains similar name `orders-api-test` | Not treated as a match |
| Wrong token type, such as ID token | Not accepted as access token based only on signature/audience |
| Right audience but different resource tenant | Rejected for out-of-scope resource |
| Old token from before mapper edit | Distinguish old payload from current config |

With Audience Resolve, include test cases changing roles via groups, composites, and role scopes. With specific Audience mappers, test a user lacking business roles to confirm the API does not treat audience as action permission.

Do not test variations by manually editing JWT payloads and disabling signature verification. In test suites, every token used to evaluate audience should have signature state and issuance matching the test goal.

## 18. Diagnosing missing or overly broad audience

### Missing audience

Check sequentially:

1. Are you inspecting a fresh access token for the right client and realm?
2. Is the audience mapper inside an effective configuration?
3. If via optional client scope, was that scope requested and accepted?
4. Does the mapper emit audience into the right output type?
5. If using Audience Resolve, is the client role resolved within token scope?
6. Does the configured client ID or custom audience match the API contract?
7. Does a special token mode require extra settings?

### Overly broad audience

Look for:

- Unexpected audience mappers in default scopes.
- Multiple mappers each adding recipients.
- Audience Resolve combined with Full Scope Allowed or broad composite roles.
- Optional scopes requested by the application more broadly than needed.
- A recently modified shared client scope.
- Old tokens inspected after configuration was narrowed.

Do not fix errors by making the API accept an unnecessarily broad audience list. Identify the mapper or scope producing out-of-contract values.

## 19. Mapper changes and already issued tokens

Editing an audience mapper does not modify old JWTs. Tokens already carrying a broad `aud` keep that payload until expiration or until appropriate revocation takes effect.

A plan to narrow audience should check:

- Do new tokens have the right recipient set?
- Is the API configured with the target audience?
- Which clients or services still rely on the old value?
- How do refreshes and token-issuance sessions behave under current configuration?
- Until when are old tokens still accepted?
- Is emergency credential or session handling needed if out-of-scope tokens were issued?

Do not retain multiple legacy audiences indefinitely merely because dependents are unknown. Inventory dependencies and conclude the transition period once verified.

## 20. Governing audience contracts

A configuration record should capture:

```text
API: orders-api
Trusted issuer: realm company at canonical public URL
Canonical audience: orders-api
Clients issued tokens for this API: per approved catalog
Audience mechanism: specific mapper or reviewed resolve
Scope containing mapper: name and link type per client
Action permissions: roles/scopes per API contract
Data conditions: tenant and resource ownership
Tests: wrong audience, missing audience, wrong issuer, missing permission
```

Shared client scopes can make an audience change impact multiple applications. Review all linked clients and update automated config sources rather than editing one screen while leaving old templates intact.

Test evidence should mask tokens and personal data. Do not write bearer tokens to logs or send real tokens to public decoders just to prove the `aud` field is present.

## 21. Common mistakes

| Mistake | Correction |
|---|---|
| Valid Keycloak signature means any API can accept it | Check specific issuer and audience |
| Valid `azp` replaces `aud` | Distinguish requesting client from receiving API |
| Right audience means already authorized | Check roles, scopes, and resources separately |
| Having client role guarantees audience is right | Inspect mappers and actual tokens |
| Audience mapper grants roles to users | Mappers only add recipient constraints per configuration |
| Add every API to audience for convenience | Limit to context and genuine need |
| Gateway forwards token so downstream API accepts it automatically | Design delegation and trust boundaries explicitly |
| Matching audience by substring | Use exact value matching against accepted set |
| Audience solves tenant isolation | Verify membership and resource tenant |
| Editing mapper updates old tokens | Handle already issued tokens and sessions separately |

## 22. Self-assessment questions

1. How does a token with valid issuer but wrong audience differ from a token missing a role?
2. When should you use a specific Audience mapper instead of Audience Resolve?
3. How can adding a client role to a composite affect resolved audiences?
4. Why should an API not take expected audience from arbitrary caller-supplied parameters?
5. How must string and array forms of `aud` be handled to avoid false matches?
6. Can a service account with the right audience yet no read role call a read endpoint?
7. Why should an ID token not be accepted as an access token based solely on signature?
8. When `orders-api` calls `shipping-api`, what conditions must be designed for forwarded/downstream tokens?
9. Does audience prove a user can access every tenant?
10. When narrowing a mapper, which tokens or sessions still require review?

Audience mappers define a critical boundary for where tokens may be used. Emit audience under explicit contracts, verify it at APIs, and keep subject, action permission, and resource decisions separate. Doing so ensures a token issued for one context is not easily accepted outside its designed scope.