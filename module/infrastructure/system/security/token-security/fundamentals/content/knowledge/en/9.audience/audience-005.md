# Audience Aliases and Migration

A system issues access tokens for an orders API with the claim `aud = "orders-api"`. After an upgrade, the API is assigned a new identifier `"https://api.example.com/orders"`. If the Authorization Server (AS) changes `aud` immediately while the Resource Server (RS) still only accepts `orders-api`, valid requests will receive authentication errors. Conversely, letting the API accept every audience containing the word `orders` allows a token meant for a different API to be misused.

The usual solution is a **phased migration**: define permitted aliases, update the verifier first, switch the issuer afterward, observe old tokens until they expire, and then remove the alias. The core goal is preserving the token's **trust boundaries** throughout the entire process.

This lesson belongs to the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects JWT and opaque tokens with access/refresh tokens, OAuth 2.0/OIDC, issuance, claim and scope validation, revocation, storage, and preventing token theft or replay. The focus is **audience aliases and migration**—changing the token recipient identifier in a controlled manner.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `aud` and distinguish it from `iss`, `sub`, `client_id`, `scope`, and tenant.
2. Distinguish an **official canonical audience identifier**, a **temporary alias**, network URLs, API versions, and scopes.
3. Design exact audience checks for JWT access tokens and opaque access tokens via introspection.
4. Plan zero-downtime migrations in the order **Resource Server → Authorization Server → Client → remove old alias**.
5. Assess risks of **token substitution**, cross-API token confusion, overly broad audiences, and multi-audience tokens.
6. Establish observability, rollback, revocation conditions, and a test suite to conclude migration safely.

## 2. What Is Audience?

`aud` (*audience*) specifies **the recipient toward which a token is directed**. In JWT (RFC 7519), `aud` can be a string or an array of strings. A JWT processor must determine whether it belongs to the specified audience set, according to the token contract and security configuration.

In OAuth 2.0:

- **Authorization Server (AS)** issues access tokens, selecting audience based on valid requests and authorization policy.
- **Resource Server (RS)** is the API receiving access tokens and checking whether the token was issued **for this API**.
- **OAuth Client** requests tokens and presents them when calling APIs; the client must not arbitrarily modify `aud` inside a signed JWT.
- **OpenID Provider (OP)** in OIDC typically issues ID tokens whose `aud` is the login party's **client ID**. ID tokens must not be used as Resource Server access tokens.

Example roles in a retail system:

| Attribute | Illustrative Value | Question Answered |
|---|---|---|
| `iss` | `https://login.example.com` | Who issued the token? |
| `sub` | `user-742` | Which subject is the token about? |
| `client_id` | `shop-web` | Which client requested/was bound to the token per profile? |
| `aud` | `orders-api` | Which API is the token intended for? |
| `scope` | `orders:read` | Which action scopes were granted to the token? |
| `tenant_id`, if present | `tenant-beta` | Which tenant context, per the system's dedicated contract? |

**Valid issuer and signature are not enough.** An access token from `https://login.example.com` with `aud=payments-api` must still be rejected by `orders-api`. Scope `orders:read` does not fix a wrong audience either.

### 2.1. String Matching Must Be Exact

Audience is an identifier agreed by contract between the issuer and Resource Server. Do not shorten or normalize it arbitrarily:

~~~text
"orders-api"                     != "orders-api-v2"
"https://api.example.com/orders" != "https://api.example.com/orders/"
"https://API.example.com/orders" != "https://api.example.com/orders"
"api://orders"                   != "api://orders-v2"
~~~

In JWT, standard `aud` comparison is **case-sensitive** matching of each string value. Do not apply `startsWith`, `contains`, broad regular expressions, host suffix matching, casing changes, or arbitrary trailing `/` stripping. If two spellings are permitted, declare **both specific values in a controlled list**.

Having a URI-shaped audience does not mean the RS must treat it as a routing URL or DNS lookup; its primary purpose is **resource identification**, and issuer/RS must agree on usage. Changing DNS, operational hostnames, or route URLs does not necessarily require changing audience.

## 3. What Is an Audience Alias?

An **audience alias** in this lesson is one or more alternative audience identifiers that the system **intentionally allows** to represent the same Resource Server or API boundary during a transition period. This is an **implementation convention** of the AS/RS, not a standard OAuth/JWT claim named `aud_alias`.

Example:

~~~yaml
resourceServer: orders-api
issuer: https://login.example.com
canonicalAudience: https://api.example.com/orders
temporarilyAcceptedAudiences:
  - orders-api
  - https://api.example.com/orders
migrationId: orders-audience-2026
~~~

This is an illustrative policy document, **not a built-in Spring Security configuration**.

| Term | Meaning | Example |
|---|---|---|
| **Canonical audience** | The target audience identifier the AS will issue once migration completes | `https://api.example.com/orders` |
| **Legacy audience** | The identifier the AS previously issued for the same Resource Server | `orders-api` |
| **Accepted audiences** | The exact set of audiences the RS may accept during a time window | `{orders-api, https://api.example.com/orders}` |
| **Migration window** | The duration maintaining acceptance of both old/new tokens per policy | From when RS accepts new alias until old alias is removed |
| **Rollback** | The procedure to revert to old issuance/acceptance config upon error | AS stops issuing new aud while RS still accepts both |

Avoid **alias collision**: never use one audience string to designate two APIs with different trust boundaries. For instance, `orders-api` and `payments-api` must not be treated as aliases merely because they share a gateway or domain.

### 3.1. An Alias Is Not a Wildcard

The following configurations are dangerous:

~~~text
acceptAnyAudience = true
acceptedAudiencePrefix = "https://api.example.com/"
acceptIfContains = "orders"
acceptAnySignedTokenFromIssuer = true
~~~

They can cause the orders API to accept tokens intended for a different API from the same issuer. **An alias must be a specific, finite, vetted set of identifiers**, bound to the issuer, Resource Server, and transition period.

### 3.2. An Alias Does Not Grant Permissions by Itself

Even when a token's audience lies in the permitted set, the API must still verify:

- Token type is a profile-valid **access token**, not an ID token/refresh token.
- `iss` matches the trusted issuer and signature/key, or introspection returns trusted data for opaque tokens.
- `exp`, `nbf`, and time conditions are valid.
- Scope/permission fits the action.
- Permissions on the resource, tenant, user state, client, and business policies hold.

The token recipient **must not use an audience alias to bypass authorization**.

## 4. Which System Changes Actually Require an Audience Migration?

| System Change | Must `aud` Change? | Notes |
|---|---|---|
| Changing DNS/CDN or IP of the same API | **No** | Audience is a logical identifier; network endpoints can change while audience stays intact. |
| Changing API domain while keeping same permission boundary | **Not necessarily** | Keeping the old audience is often simpler and safer if there is no requirement to change identifiers. |
| Standardizing audience from short name to stable URI | **Yes, if intentionally changing contract** | Use a temporary alias with a removal plan. |
| Splitting a monolith API into orders-api and payments-api | **Requires boundary re-evaluation** | Do not let both new APIs accept old-audience tokens by default; risk of privilege expansion. |
| Merging two APIs behind one gateway | **Not automatically** | Gateway can route, yet each backend must preserve appropriate policies. |
| Upgrading API v1 to v2 with unchanged permissions | **Depends on audience contract** | Every URL version does not require a new audience. |
| Changing Authorization Server or issuer | **Not merely an audience migration** | Must handle `iss`, JWKS, trust, and policy changes separately; never blur trust keys. |
| Changing a request's tenant | **No** | Audience identifies the receiving API; tenant is a separate authorization boundary. |

**Question to answer before creating an alias:** Do the old and new audiences truly represent **the exact same Resource Server or security perimeter**? If the answer is no, separate tokens or token exchange must be designed; a shared alias is generally unsafe.

## 5. Trust Model During Migration

Suppose the components are:

~~~text
Authorization Server:
  issuer = https://login.example.com

Legacy audience:
  orders-api

New canonical audience:
  https://api.example.com/orders

Resource Server:
  Order Service (same old permission boundary)

OAuth Clients:
  shop-web
  order-worker

Endpoint:
  GET /orders/{id} requires orders:read
~~~

During migration, the RS may temporarily accept:

~~~text
issuer == "https://login.example.com"
AND access_token_profile_is_valid
AND aud intersects {
    "orders-api",
    "https://api.example.com/orders"
}
AND exp/nbf is valid
AND scope and object-level permissions allow the request
~~~

The `aud intersects` check in the example is **appropriate when both identifiers have been verified as aliases of the same resource boundary**. Do not treat "any audience in the array matches" as an excuse to ignore unwanted audiences: a multi-audience JWT may require stricter control rules depending on API nature and AS policy.

### 5.1. Do Not Confuse "Signed by Same AS" with "Permitted Across the Same API"

The AS can issue tokens for `payments-api` and `orders-api` using the same signing key. If Order Service skips `aud` checks, payment tokens could be misused to call orders. This hazard is called **token substitution** or **cross-resource token replay**, depending on context.

Comparison diagram:

~~~mermaid
flowchart LR
    AS[Authorization Server]
    AS -->|aud = orders-api| O[Orders Token]
    AS -->|aud = payments-api| P[Payments Token]
    O --> ORD[Orders Resource Server]
    P --> PAY[Payments Resource Server]
    P -. must not be used .-> ORD
    O -. must not be used .-> PAY
~~~

An alias must bridge **only the old and new identifiers of the same Orders boundary**, never bridging all validly signed tokens from the AS.

### 5.2. Aliases Must Be Bound to a Trusted Issuer

If an API trusts multiple Authorization Servers, audience lists may differ per issuer:

~~~yaml
trustedIssuerProfiles:
  - issuer: https://login.example.com
    allowedAudiences:
      - orders-api
      - https://api.example.com/orders
  - issuer: https://login.partner.example
    allowedAudiences:
      - partner-orders-api
~~~

This is just a policy template. Do not use a global alias set across all issuers when identifiers and permissions of each issuer differ. A token must be evaluated only with the profile and keys of its **corresponding issuer**, before matching audience/claims.

## 6. Zero-Downtime Migration Procedure

The ordering principle is **enable verification capability before changing issuance**, then remove backward compatibility once sure no tokens/clients still need it.

### Phase 0 — Inventory and Scope Lock

Before deployment:

1. List **all Resource Servers** accepting the old audience: public APIs, microservices, workers, gateways, scheduled tasks, and applicable environments.
2. Identify which **issuers** issue old tokens, token profiles, JWKS/introspection, and related clients/grants.
3. Record maximum access token TTL, allowed clock skew, cache durations, refresh mechanisms, and exception-issued tokens.
4. Confirm the new audience has the **same security boundary** as the old audience. If the API is splitting permissions, a separate design is needed.
5. Define canonical audience, temporary alias, cutoff date for issuing the old audience, and alias-removal criteria. Have a rollback plan.
6. Confirm how to measure token volume by audience **without logging raw tokens or sensitive data**.

### Phase 1 — Deploy Verifiers Accepting Both Old and New Audiences

Update all relevant RSs to temporarily accept **both exact values**. Keep issuer, signature, token type, expiry, scope, and permissions unchanged.

~~~text
Accepted by orders-api:
  "orders-api"                       => valid candidate
  "https://api.example.com/orders"   => valid candidate

Rejected:
  "payments-api"
  "https://api.example.com/orders-admin"
  "https://api.example.com/orders/"
  "https://api.example.com/"
  missing aud
~~~

Roll out progressively via staging/canary, synchronizing instances and gateways. **Do not switch the AS to issue the new token** before all necessary RSs can accept the new audience; otherwise, requests will suddenly return `401`.

### Phase 2 — Switch AS to Issue the New Audience

Once RSs verify the new value successfully:

1. Change the AS's audience mapping from `orders-api` to `https://api.example.com/orders` for the configured resource.
2. Ensure the new audience is issued only for **valid grants/clients/scopes**; arbitrary values sent by clients in requests are not proof of authorization.
3. Run a canary with selected clients, verifying the new token is accepted across all gateways/RSs.
4. Monitor the rate of requests carrying the new aud, `invalid_token` errors, audience mismatches, and the issuance timestamp of the last token with the old aud.

**Goal:** from this point onward, **no new access token is issued with the old audience** in the relevant flows. If refresh token grants keep issuing old-audience access tokens, migration has not entered the wind-down phase yet.

### Phase 3 — Wait for Old Tokens to Expire and Handle Legacy Clients

The Resource Server still temporarily accepts both audiences. Ensure all old issuance paths have stopped, including:

- Scheduled jobs, service credentials, and token exchange.
- Refresh token grants and offline clients with old endpoint/resource configs.
- Desynchronized Authorization Server instances or regions.
- Long-lived tokens, introspection caches, and clock skew.
- Undeployed or rolled-back Resource Servers still running old versions.

**The minimum waiting window must not be measured solely from AS deployment time.** It depends on the last issued old token **plus its maximum remaining lifetime, clock skew limits, and relevant caches/policies**, and actual behavior must be confirmed via telemetry.

A refresh token can outlive an access token; this **does not force keeping the old alias forever** if the AS has switched all refreshes to issuing new-aud access tokens and clients are compatible. However, if old clients still request tokens for the old resource and the AS still fulfills them, fix/remove that issuance path first.

### Phase 4 — Stop Accepting the Old Audience

Once exit criteria are satisfied:

- RS accepts only `https://api.example.com/orders`.
- AS rejects or performs controlled conversion on requests demanding only the old audience, per the agreed contract.
- Remove alias configuration across all instances/gateways; update docs and tests.
- Keep metrics detecting `aud=orders-api` requests to identify unmigrated clients, but **do not reopen** uncontrolled aliases.

Temporary aliases should never become permanent: the more values accepted, the larger the surface for misconfiguration and token misuse.

## 7. Deployment Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant OPS as Operations team
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant C as OAuth Client
    OPS->>RS: Deploy acceptedAudiences={old,new}
    RS-->>OPS: All instances ready for new aud
    OPS->>AS: Switch issuance to new canonical audience
    AS-->>OPS: Confirm new tokens have new aud
    C->>AS: Request valid access token
    AS-->>C: New-aud access token
    C->>RS: Call API with new token
    RS-->>C: Accept if token + permissions valid
    Note over RS,AS: Unexpired old-aud tokens accepted during migration window
    OPS->>OPS: Check telemetry, TTL, refresh, legacy clients/regions
    OPS->>RS: Remove legacy audience once criteria met
    RS-->>OPS: Accept only canonical audience
~~~

Key takeaway: this is a **contract change between the issuer and Resource Server**, not merely renaming a variable in code.

## 8. JWT Access Tokens: How Should the Validator Handle Aliases?

Example JWT access token before migration:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "shop-web",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

New token, issued by AS after the switch:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "client_id": "shop-web",
  "iat": 1893456000,
  "exp": 1893459600
}
~~~

Timestamps are illustrative only; real testing must use tokens issued by the AS with valid times.

### 8.1. Verification Pseudocode

~~~text
function validateOrdersAccessToken(rawToken, trustedIssuer, timeNow):
    token = trustedJwtLibrary.verify(
        rawToken,
        issuer = trustedIssuer,
        trustedKeys = configuredIssuerKeys,
        allowedAlgorithms = configuredAlgorithms,
        requiredTokenProfile = "access_token",
        requiredTimeClaims = configuredTimeClaims
    )

    if token.invalid:
        reject 401

    allowedAudiences = {
        "orders-api",                      # temporary alias
        "https://api.example.com/orders"   # canonical
    }

    if token.aud is missing:
        reject 401

    if none of token.aud equals an allowed audience:
        reject 401

    if not ("orders:read" in token.scopes):
        reject 403

    if not policy.canReadOrder(token.sub, requestedOrder):
        reject 403

    accept
~~~

`token.aud` is normalized into a string list after JWT verification; **do not match partial strings**. At the final stage, the set contains only the canonical audience.

A JWT library may verify signatures and expiration by default yet **still not check audience** if the application has not configured a dedicated validator. Configuring only issuer and JWKS does not guarantee a safe migration.

### 8.2. Spring Security Resource Server Example

The example below illustrates the audience validator portion for JWT with **pre-configured** issuer and JWKS. It assumes the app uses Spring Security properly and has separate endpoint security, token profile, and policy configurations.

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

public final class AudienceMigrationDecoder {
    private AudienceMigrationDecoder() {}

    public static NimbusJwtDecoder create() {
        String issuer = "https://login.example.com";
        String jwksUri = "https://login.example.com/oauth2/jwks";

        // Use only during a controlled migration window.
        Set<String> accepted = Set.of(
            "orders-api",
            "https://api.example.com/orders"
        );

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUri)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            List<String> tokenAudiences = jwt.getAudience();
            boolean matches = tokenAudiences != null
                && tokenAudiences.stream().anyMatch(accepted::contains);

            return matches
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error(
                    "invalid_token",
                    "Token audience is not accepted",
                    null
                ));
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(issuer),
            audienceValidator
        ));

        return decoder;
    }
}
~~~

Explaining the limitations of this example:

- `jwksUri` is an illustrative URL only and must come from trusted configuration matching the issuer; HTTPS and key rotation management are required.
- `JwtValidators.createDefaultWithIssuer` verifies default/issuer claims per framework version; `audienceValidator` adds exact `aud` checking.
- Do not assume the example covers every `typ`/token-purpose requirement under the JWT access-token profile (e.g., `at+jwt`), client/tenant/permission checks, or all algorithm constraints. Appropriate validators and policy configs are needed.
- In production, trusted keys and algorithms, issuer, token profile, scope/authority, and resource-level authorization must be configured and tested separately.
- `accepted` is a **time-bounded** config set. After migration, remove `orders-api` and continue checking only the new `aud`.

Replacing `anyMatch` with `jwt.getAudience().stream().anyMatch(a -> a.startsWith("https://api.example.com"))` turns an exact allowlist into a risky wildcard.

## 9. When a Token Has Multiple Audiences

JWT allows `aud` to be an array:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": [
    "orders-api",
    "https://api.example.com/orders"
  ],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

A token with two audiences means the issuer **is specifying multiple recipients** per contract. Do not edit tokens yourself to add both values, and **do not issue dual-audience tokens** merely so the RS accepts old/new: normally the AS issues **one audience** at a time, while the RS accepts both during the transition period.

Reasons to be cautious with multi-audience tokens:

1. If both strings truly alias the same Resource Server, the token may be compatible; yet it still increases control obligations.
2. If the two audiences belong to **two independent APIs** (`orders-api` and `payments-api`), the bearer token is usable at both; risks of cross-resource leakage, scope, and trust boundaries must be evaluated carefully.
3. Do not treat `aud` as scope. Having two audiences does not mean all actions at both APIs are permitted.
4. If a Resource Server's policy requires a **single unique audience** to reduce token substitution, multi-audience tokens must be rejected per that policy even if one element looks like a match.

**Design recommendation:** in a pure rename migration, have the RS accept both names while the AS prefers issuing access tokens **with only the new canonical audience**.

## 10. Opaque Access Tokens and Audience Migration

Not every access token is a JWT. For opaque tokens, the Resource Server can use **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted lookup to obtain status and metadata.

Example introspection response before migration:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

After migration, the AS can return `aud = "https://api.example.com/orders"` for new access tokens. The RS applies the **same finite accepted-audiences set** to verified information from introspection.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer opaque access token
    RS->>AS: Introspection over TLS, RS authenticated
    AS-->>RS: active, iss, aud, scope, expiry...
    RS->>RS: Verify active + issuer/profile + accepted audience
    RS->>RS: Verify scope and resource permissions
    RS-->>C: 200 / 401 / 403
~~~

**`active=true` is not enough.** A token may be active yet intended for `payments-api` or missing `orders:read`. Introspection can return different metadata depending on the AS and caller privileges; an explicit contract regarding audience and token type is required.

### 10.1. Be Careful with Introspection Caching

During migration:

- Caches may hold old audience metadata for still-valid tokens.
- After the AS switches issuance, the RS must accept old metadata during the transition window.
- When tokens are revoked or aliases are removed, cached `active=true` entries may preserve stale state if TTL is too long.
- Never allow **cache misses or AS unavailability** to make the API skip audience checking. When trusted decision data is missing, **fail closed**.

An API Gateway performing centralized introspection must also carry the right alias policy version. Downstream services must not trust `X-Audience`, `X-User`, or `X-Scope` headers sent by external callers.

## 11. AS Issuing New Audience: Resource Indicators and Client Migration

In OAuth 2.0, clients may need to specify which Resource Server they want to call. **RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter for certain token-issuance requests.

Illustrative authorization request example:

~~~http
GET /authorize?response_type=code&
    client_id=shop-web&
    redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
    scope=orders%3Aread&
    resource=https%3A%2F%2Fapi.example.com%2Forders&
    state=opaque-state&
    code_challenge=challenge&
    code_challenge_method=S256
Host: login.example.com
~~~

The `resource` parameter must be checked by the AS against registration/policy. **The client must not dictate the JWT's `aud` by sending an arbitrary string and having the AS grant permissions to that resource.** The AS can map `resource` to a canonical audience; `resource` and `aud` do not have to be identical strings in every implementation.

When changing audience:

1. Clients are updated to send the new resource indicator if the AS uses this mechanism.
2. AS checks whether the client is permitted to request the target resource.
3. AS issues access tokens with audience per the finalized mapping.
4. RS verifies the issued audience, rather than relying on a resource parameter unapproved by the AS.

**Never use a refresh token as an API access token**. If the AS allows a refresh grant to request a specific resource, the AS must still bind audience/scope to the grant and policy; a refresh token is not a license to request access tokens for arbitrary APIs.

### 11.1. OAuth Scope Does Not Replace Audience

Scope `orders:read` could be issued on a token with `aud=payments-api` due to issuer misconfiguration or a shared permission namespace. Orders API must still reject the wrong-audience token despite matching scope strings. Conversely, a token with the right aud yet missing scope must also be rejected.

## 12. When Is Token Exchange Needed Instead of an Alias?

Suppose `monolith-api` previously contained both orders and payments. After splitting:

~~~text
Monolith API -> Orders Service (aud=orders-api)
            -> Payments Service (aud=payments-api)
~~~

If both new services permanently accept `aud=monolith-api`, an old over-privileged token can continue passing through both and break the new permission boundaries. **This is a resource boundary change**, not a simple rename.

Remediation approaches:

- AS issues separate access tokens per Resource Server with minimal audience and scope.
- Gateway/BFF requests tokens with the right audience for the corresponding backend.
- When needing to call B on behalf of a user or service, **OAuth 2.0 Token Exchange (RFC 8693)** may be used if supported by AS and permitted by policy; the new token must restrict audience/scope appropriately.
- Legacy token transition periods must be short, have dedicated conditions, monitoring, and abuse prevention.

**Do not assume** a gateway can forward an `orders-api` bearer token to Payments API and let Payments API skip aud checks because it is "the same system." Forwarding tokens across APIs is safe only when an authorization mechanism designed for the target resource is in place.

## 13. Audience Aliases, Client Identity, ID Tokens, and Tenants

### 13.1. ID Tokens Do Not Belong in API Aliases

An OIDC ID token may look like:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "shop-web",
  "azp": "shop-web",
  "exp": 1893453000
}
~~~

OIDC Client `shop-web` verifies the ID token per OIDC. Orders API requires an **access token** with Orders API's audience; it must not add `shop-web` to the Resource Server's accepted audiences merely to accept ID tokens. `azp` (*authorized party*) likewise does not give an ID token authority to call APIs.

### 13.2. `client_id` and `aud` Are Different

`client_id=shop-web` identifies the application associated with requesting the token. `aud=orders-api` identifies the API receiving the token. During migration, changing audience **does not require changing client ID**, unless there is a separate app-registration change.

If an API has a client allowlist, verify `client_id` from verified token/metadata **after validation**, alongside issuer and policy. Client ID does not itself prevent token replay because a stolen bearer token keeps that claim intact.

### 13.3. Tenant Is Not Audience

An access token for `orders-api` may carry `tenant=beta` context per system contract. An audience alias only resolves the identity of the **receiving API**; the API must still verify membership, role, tenant, and permissions on specific data. The `orders-api` alias does not grant access across all tenants.

### 13.4. JWKS Rotation Is Not Audience Migration

**Key rotation** changes verification keys; **audience migration** changes the recipient identifier. The two can occur independently. Mixing both changes in one rollout makes diagnosing `401` errors hard. If they must happen together, plan separate testing, monitoring, and rollback for issuers/keys and audience.

## 14. Telemetry and Conditions for Removing an Alias

To know when migration is complete, gather metrics **without exposing tokens**:

| Metric | Purpose |
|---|---|
| Tokens issued by AS by `issuer + audience + grant/client` | Confirm AS stopped issuing old audience, including refresh and service tokens. |
| Requests by **verified** audience at RS | Monitor remaining old tokens in use; never rely on unverified payloads. |
| `401 invalid_token`, audience mismatch rate | Detect undeployed RSs or clients requesting wrong resources. |
| `403 insufficient_scope` / authorization errors | Distinguish permission errors from audience errors. |
| Maximum lifetime of old tokens | Calculate a safe time to remove the alias. |
| Cache TTL at gateway/RS and introspection | Avoid accidentally accepting stale tokens due to overlong caching. |
| Clients/regions still generating old-aud requests | Identify places needing upgrades before deprecation date. |
| Verifier configuration version at each RS | Confirm every instance accepts canonical audience before AS switches issuance. |

**Never log raw access/refresh tokens** or `Authorization` headers. If token analysis is needed, log only verified metadata approved for retention under proper data-protection policies.

### 14.1. Conditions to Meet Before Removing the Old Alias

1. AS has stopped issuing the old audience in **all relevant environments/regions/flows**.
2. The maximum remaining lifetime of old tokens plus relevant clock skew/cache bounds has elapsed.
3. Clients, jobs, services, and gateways now use the canonical audience.
4. Zero valid traffic with the old aud occurs during the defined observation window.
5. Negative test suite verifies the old audience is rejected after removal; other audiences remain rejected.
6. Rollback is clearly defined with change records/owners to handle any un-upgraded clients that surface.

If the lifetime of a token class cannot be proven, **do not assume it has expired**; apply revocation or an explicitly communicated cutover agreement.

## 15. Rollback and Incident Handling

### 15.1. AS Just Switched Audience, Some RSs Have Not Received Update

Symptom: new tokens carry the canonical aud, but old RS instances return `401`. Remediation:

1. Confirm audience mismatch errors via safe metadata/logs.
2. Roll back **AS issuance** to the old aud while RSs still accept the old aud, or push verifier updates supporting canonical aud to lagging instances.
3. Never open wildcard rules or disable audience validation as a "quick fix."
4. Once RSs are synchronized, re-roll out new token issuance via canary and monitor.

### 15.2. Old-Aud Tokens Keep Appearing After Expected Cutoff

Identify the issuing source: refresh grants, service accounts, partner ASs, un-upgraded workers, or stale instances. If the AS is still issuing the old aud, **the TTL countdown since last issuance has not started yet**. Use AS telemetry and trusted issuer/client metadata; do not measure only API request counts.

### 15.3. Detecting One API's Token Used at Another API

This is a trust-boundary incident. Inspect alias collisions, verifier configuration, token profiles, issuers, and audiences. Narrow accepted audiences down to the exact set; if tokens were abused, revoke and handle the incident per policy. **Do not preserve an alias for compatibility if it breaks security isolation.**

### 15.4. System Rolled Back Mid-Flight

To keep rollback feasible:

- During the initial phase, RSs still accept **both** audiences.
- Simply flipping AS issuance back to the old value works while verifiers still accept it.
- If the legacy audience has already been removed from RSs, rolling the AS back to issuing old tokens will cause `401` errors; a plan to redeploy compatible verifiers—along with a security review before reopening an alias—is required.
- Never blindly restore all old rules if there are signs the alias caused token substitution.

## 16. Migration Test Matrix

Suppose Order Service has issuer `https://login.example.com`, old audience `orders-api`, and new audience `https://api.example.com/orders`. During migration, RS accepts both strings, and the read-order endpoint requires `orders:read`.

| Token / Request | During Migration | After Alias Removal | Why |
|---|---|---|---|
| Valid issuer/signature JWT, `aud=orders-api`, sufficient scope & permissions | Allow | Reject | Legacy alias accepted only temporarily. |
| Valid JWT, `aud=https://api.example.com/orders`, sufficient scope & permissions | Allow | Allow | Canonical audience. |
| Valid JWT, `aud=payments-api` | Reject | Reject | Wrong Resource Server. |
| Valid JWT, `aud=https://api.example.com/orders-admin` | Reject | Reject | Not an exact string match. |
| Valid JWT, `aud=https://api.example.com/orders/` | Reject | Reject | Trailing `/` differs; not declared as alias. |
| JWT with right aud but bad signature | Reject | Reject | Never read untrusted claims. |
| JWT with right aud but `iss` from different issuer | Reject | Reject | Issuance source configuration. |
| JWT with right aud but expired | Reject | Reject | Token no longer valid. |
| JWT with right aud, only `orders:read`, calling DELETE | Reject | Reject | Missing scope/business permission. |
| JWT with right aud/scope, order belongs to another tenant | Reject | Reject | Object/tenant authorization. |
| OIDC ID token `aud=shop-web` from same OP | Reject | Reject | Wrong token purpose/audience. |
| Opaque token introspection `active=false` | Reject | Reject | Token is inactive. |
| Opaque token `active=true`, new aud, sufficient scope/permissions | Allow | Allow | Valid introspection/metadata and permissions. |
| Old-aud token refreshed into new aud | Allow per new token | Allow per new token | Refresh token is not sent to API; AS reissues access token. |
| Token with `aud=[orders-api,payments-api]` | Per vetted multi-audience policy | Per post-removal policy | Avoid accidentally opening access across two resources. |

**Additional checks:** multi-instance rollout, stale cache, key rotation, clock skew, clients with un-updated `resource`, token exchange, AS rollback, and tokens still alive post-logout.

### 16.1. Tests Against Accepting Wrong Strings

Use automated tests to prove the implementation does not falsely accept strings:

~~~text
assertAccepts("orders-api")                     # during migration only
assertAccepts("https://api.example.com/orders")
assertRejects("payments-api")
assertRejects("https://api.example.com/orders/")
assertRejects("https://api.example.com/orders-admin")
assertRejects("https://api.example.com/")
assertRejects("ORDERS-API")
assertRejects("")
assertRejects(null)
~~~

These functions are pseudocode and **assume all other claims are valid**; the test goal is strictly audience alias logic. Post-migration, change `assertAccepts("orders-api")` to `assertRejects("orders-api")`.

## 17. Practice Exercise: Designing a Migration Plan

Prompt: A SaaS currently uses JWT access tokens with `aud=inventory-api`. Engineering wants to change the canonical audience to `https://api.example.com/inventory`. Maximum token lifetime is 20 minutes; maximum allowed clock skew is 60 seconds. The system has three Resource Server instances, one gateway, a web client, and a scheduled worker.

Answer:

1. **Where must deployment happen first?** On the relevant gateway/RS/verifiers to accept both audiences; verify all instances before the AS issues new tokens.
2. **Must every client change immediately?** Only if clients request resource/audience under the applicable contract. AS and client cutovers must be coordinated; clients do not unilaterally decide issued tokens.
3. **After AS stops issuing old aud, is waiting exactly 20 minutes enough?** Not necessarily. Count from the **last old token** issued, plus applicable clock skew and cache/state durations; confirm no old-token issuance path remains.
4. **What if the worker still requests old-aud tokens?** Update the worker or AS mapping; start the alias-removal countdown only once old issuance actually stops.
5. **Can `inventory-api-v2` be accepted via a `startsWith("inventory-api")` rule?** No; an exact, vetted alias list is required.
6. **If the inventory API later splits into inventory-read and inventory-admin, is reusing the old alias for both okay?** Not automatically. Boundaries must be evaluated and separate audiences/scopes/permissions issued; use token exchange when needed.

### 17.1. Design Critique Exercise

A colleague proposes:

~~~text
if token.signatureValid && token.iss == trustedIssuer:
    if token.aud.contains("api"):
        allowRequest()
~~~

Find at least five flaws. Hints:

- `contains("api")` is not exact audience matching.
- Does not check `exp`/`nbf`, token purpose/profile, or required claims.
- Does not check endpoint scope.
- Does not check resource and tenant permissions.
- Assumes any token issued by the same issuer suffices for all APIs.
- Lacks policy for accepting/removing audience aliases.
- Does not handle revoked tokens or replay if the system requires extra state checks.

Rewrite this into token validation conditions, a finite per-issuer audience list, and a separate authorization step.

## 18. Execution Checklist

- [ ] Identified **canonical audience**, **legacy alias**, issuer, and target Resource Server by exact identifiers.
- [ ] Vetted that both audiences genuinely refer to the exact same API/permission boundary.
- [ ] JWT verifier or introspection checks exact issuer, token purpose, aud, timestamps, and signature/status.
- [ ] No disallowed wildcards, prefixes, suffixes, or case-insensitive matching.
- [ ] Updated verifiers across **every instance/gateway** before AS changes issuance.
- [ ] AS validates resource indicators/clients/grants and issues the new audience only per policy.
- [ ] Clients, service workers, and refresh/token-exchange paths verified not to keep generating old-aud tokens.
- [ ] Determined max TTL, caches, clock skew, and issuance time of the last old token.
- [ ] Audience telemetry based on verified metadata exists without logging raw tokens.
- [ ] Time bounds, owner, exit criteria, and rollback plan exist for the alias.
- [ ] Post-migration, removed legacy audience and re-tested rejection of old tokens.
- [ ] Tests exist for cross-API token substitution, wrong issuer, bad signature, ID tokens, missing scope, and wrong resource permissions.
- [ ] Risks of refresh tokens, revocation, bearer replay, and multi-tenant authorization remain handled independently.

**Key takeaway:** An audience alias is a **controlled exception** during an access token recipient-identifier transition. To migrate safely, the Resource Server temporarily accepts **exact** old and new names after confirming they share a permission boundary; the Authorization Server switches to issuing the new name; the system observes old tokens until expiry and removes the alias. **Never trade away `aud`, scope, issuer, or resource-permission checks for compatibility.**

### Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** `aud` and audience representation rules.
- **RFC 8725 — JSON Web Token Best Current Practices:** audience validation, preventing token substitution/confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and Resource Server validation.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Authorization Server, Resource Server, access/refresh tokens, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer access token usage.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata of opaque access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and specifying Resource Servers.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens for target resources/actors when needed.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** restricting audience/scope and preventing abuse.
- **OpenID Connect Core 1.0:** matching ID token audience to client, distinct from access token audience.
