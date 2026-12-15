# Protecting the Introspection Endpoint

An order management system uses **opaque access tokens**. When an application sends `Authorization: Bearer ...` to the Orders API, the API must ask the authorization server (AS) whether the token is still active, which resource it targets, and what scopes it carries. The AS exposes an **OAuth 2.0 Token Introspection Endpoint** per **RFC 7662**.

This is a **sensitive** endpoint: anyone able to invoke it can learn token state and, depending on access rights, receive metadata such as `sub`, `client_id`, `scope`, `aud`, and lifetimes. If implemented as "anyone submitting a token receives user info," the introspection endpoint turns into a **token-scanning oracle, stolen-token validator, and identity data leak**. Conversely, if a resource server treats `active=true` as enough to allow requests, tokens issued for other APIs risk being accepted.

**Protecting the introspection endpoint** means securing **both sides**:

- **AS side:** authenticate and authorize the resource server/client calling introspection; restrict which tokens the caller may look up and which claims are disclosed; enforce TLS, rate limiting, auditing, and anti-enumeration policies.
- **RS side:** call only endpoints of trusted issuers; protect introspection credentials; verify `active` plus **issuer, audience, scope, token type, expiry, tenant, and business policies**; handle caching, outages, and revocation within the trust model.

This lesson belongs to the **Introspection** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. We will apply RFC 7662 principles across OAuth 2.0/OIDC, distinguish JWT/opaque tokens and access/refresh/ID tokens, review Spring Security configuration, HTTP/Java examples, network security, cache–revocation management, threat modeling, and a test suite.

## 1. What Is Introspection and Why Must the Endpoint Be Protected?

**Token introspection** is a request from an authorized party—usually a resource server—to an authorization server asking for the **status and metadata of a token**.

Example:

```text
Application sends request:
  GET /api/orders/42
  Authorization: Bearer OPAQUE_ACCESS_TOKEN

Orders API:
  POST https://id.example.test/oauth2/introspect
  token=OPAQUE_ACCESS_TOKEN
  + Orders API's dedicated credential for calling introspection

Authorization Server:
  authenticates Orders API
  checks whether Orders API may inspect this token
  returns { "active": true, ... } or { "active": false }

Orders API:
  checks active, issuer/audience/scope, order/tenant permissions
  PERMIT or DENY
```

Introspection is commonly useful for **opaque tokens**, since the RS cannot decode them into meaningful claims itself. Some systems also introspect **JWT access tokens** when checking revocation state or dynamic policies. However, **introspecting JWTs does not mean every JWT must be introspected**, and RFC 7662 does not force an RS to use it instead of signature verification.

### Why Is This Endpoint Sensitive?

A response for an active token can provide:

| Data | Utility | Risk If Exposed |
|---|---|---|
| `active` | Does the AS still recognize the token? | Confirms whether a stolen token still works. |
| `sub` | Subject identifier. | Leaks identity / correlates user activity. |
| `client_id` | OAuth client holding the token. | Exposes app–user relationships. |
| `scope` | Granted permissions. | Reveals credential capabilities and attack surface. |
| `aud` | Intended resource server(s). | Exposes API topology or confirms where token works. |
| `exp` / `iat` / `nbf` | Time bounds. | Lets attackers know validity windows. |
| `iss` / `jti` | Issuer/token reference. | Enables correlation/token scanning under lax policies. |
| Custom claims | Tenant, organization, service role. | Leaks internal data or sensitive attributes. |

**Never grant permission to read full token metadata merely because a caller knows the token string.** The introspection caller needs its own identity/authority, and metadata must be minimized to need.

## 2. Separating the Token Under Inspection from Caller Credentials

This is the single most important principle in endpoint protection.

An introspection request typically carries **two independent pieces of information**:

1. **`token` in the form body:** the access token/refresh token value the RS wants checked.
2. **Credentials authenticating the caller to the AS:** e.g., RS client ID + client secret, mTLS certificate, or AS-permitted client assertion.

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic ORDERS_RS_AUTH_PLACEHOLDER

token=OPAQUE_ACCESS_TOKEN_PLACEHOLDER&token_type_hint=access_token
```

**Never use the `token` being inspected as proof the caller is authorized to invoke introspection.** If the AS lets "anyone knowing a token introspect it" without other controls, a token thief can query the AS to learn whose token it is, what privileges it carries, and when it expires.

| Credential | Source | Purpose | Can It Replace the Other? |
|---|---|---|---|
| `token` (token under inspection) | Sent by client to resource API. | Subject whose status/claims are checked. | **No.** |
| RS client secret/private-key assertion/mTLS | Issued or trusted by AS per registration. | Authenticates the **caller** requesting introspection. | **No.** |

An AS may allow another policy-approved auth method, such as a **dedicated OAuth access token** issued to the caller for accessing the introspection service. The core rule is not mandating HTTP Basic everywhere, but **requiring the AS to authenticate/authorize introspection access**.

## 3. Standard RFC 7662 Requirements for the Endpoint

RFC 7662 defines token introspection at an AS endpoint. Foundational rules:

- The RS/caller uses **HTTP POST** with an `application/x-www-form-urlencoded` form body.
- The form has the required **`token`** parameter, and optionally **`token_type_hint`** advising token type.
- The introspection endpoint must be **protected**, requiring **authorization to access the endpoint** (e.g., client authentication or a dedicated access token).
- The AS evaluates the token per policy and returns JSON with a top-level **`active`** boolean field.
- Tokens that are inactive, nonexistent, or not permitted for that caller to introspect must follow **`active=false`** semantics without disclosing unneeded token attributes.
- The AS may attach additional metadata for active tokens, such as `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`; these are not implicitly mandatory in every response.
- Protected resources may cache introspection data per policy while accounting for revocation lag and consistency.
- Transport must use **TLS** alongside secure network/credential controls.

**Two failure classes must stay distinct:**

1. **Caller is not permitted to use the endpoint** ⇒ endpoint refuses access, typically HTTP 401/403 per authentication/authorization scheme.
2. **Caller is permitted to call the endpoint, yet the token is inactive or outside the caller's lookup rights** ⇒ introspection response may contain only `{"active":false}` per RFC 7662.

Do not collapse all errors into `{"active":false}`: invalid RS credentials are not reliable proof that the user's token was revoked.

## 4. RFC 7662 Request: HTTP POST, Encoding, and Parameters

Example RS request:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic INTROSPECTION_CLIENT_AUTH_PLACEHOLDER

token=OPAQUE_ACCESS_TOKEN_PLACEHOLDER&token_type_hint=access_token
```

**In real requests:**

- Send over HTTPS verifying TLS server certificates and hostnames.
- Form-encode the body properly, especially when tokens contain `+`, `&`, or `=`.
- Never place tokens in URL queries, paths, access logs, or trace attributes.
- The `Authorization` header must hold the **caller's** credentials, not the access token being introspected (unless an AS-approved dedicated endpoint auth profile says otherwise).
- `token_type_hint` helps the AS optimize lookup; it is **not a trustworthy assertion of token type**, and cannot waive real verification.
- Never POST forms containing raw tokens to endpoints taken straight from user input.

### `token_type_hint` Does Not Prove a Token Is an Access Token

A client can send:

```text
token_type_hint=access_token
```

while the actual `token` value is invalid or another credential type. The AS must identify the real token using its own logic. Nor may the RS treat the hint as proof the token can invoke business APIs.

For APIs accepting only access tokens, if metadata shows the token is a refresh token or ID token, **reject it**. Never substitute `token_type_hint` for type/profile validation.

## 5. `active=true` Response: Still Not "Access Granted"

Example AS response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "invoice-companion",
  "sub": "user-123",
  "token_type": "Bearer",
  "exp": 1795410600,
  "iat": 1795410000,
  "iss": "https://id.example.test",
  "aud": "orders-api"
}
```

This illustrative data merely shows the token is recognized as active under AS policy. **The Orders API cannot blindly allow every request yet.**

A strict resource server must ask:

| Check | Question |
|---|---|
| **Trusted AS/issuer** | Did the response come from the pinned/configured introspection endpoint for this issuer? |
| **`active`** | Is the value a real boolean `true`, not the string `"true"`? |
| **Token purpose/type** | Is this a valid access token for the resource API? |
| **`aud`/resource** | Was the token issued for the **Orders API**? |
| **`scope`** | Does it include the exact scopes for this endpoint? |
| **`exp`/`nbf`** | Is it unexpired per contract and policy? |
| **`client_id`/subject** | Do client and subject match an allowed principal type? |
| **Tenant/owner** | Does the principal have rights to the specific order? |
| **Revocation/cache** | Is there revocation state newer than the cached response? |

**When required metadata is missing**, the RS must have **another trusted verification source** or **reject**. Never interpret missing `aud` as "token meant for every resource server," or missing scope as "full access."

## 6. `active=false`: Limiting Information Disclosure

Response for an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
```

Causes leading to `active=false`:

- Token does not exist at the AS.
- Token has expired.
- Token was revoked or its grant is no longer valid.
- Token does not match the state/class checked under policy.
- Caller **is not authorized to introspect that specific token**.
- Other AS-determined validity conditions.

**The RS must not use `active=false` to guess exact causes**, and the AS should not disclose "this token belongs to user X, whom you cannot inspect" to unauthorized callers.

A response like the following leaks unnecessary data:

```json
{
  "active": false,
  "sub": "user-123",
  "client_id": "sensitive-partner",
  "reason": "revoked_by_admin",
  "last_used_ip": "203.0.113.40"
}
```

**Never return such responses** in general security design: `active=false` alone suffices for the client to reject. Avoid adding details about inactive tokens, per RFC 7662 security guidance.

## 7. Endpoint Authentication and Token Authorization Are Two Separate Layers

An AS should make **two independent decisions**:

1. **Is the caller permitted to use the introspection endpoint?**
2. **Is this caller permitted to know the status/metadata of the requested token?**

```mermaid
flowchart TD
    REQ[POST /introspect] --> TLS{Valid TLS and endpoint policy?}
    TLS -- No --> TRANSPORT[Reject connection / request]
    TLS -- Yes --> AUTH{Valid caller credentials?}
    AUTH -- No --> ERR[401/403 per scheme]
    AUTH -- Yes --> ALLOW{Caller authorized to introspect this token?}
    ALLOW -- No --> FALSE[200: active=false]
    ALLOW -- Yes --> STATUS{Token still active per AS?}
    STATUS -- No --> FALSE
    STATUS -- Yes --> META[200: active=true + restricted metadata]
```

**Illustrative example:**

- `orders-api` has its own credentials to introspect tokens for Orders.
- `payments-api` has separate credentials restricted to Payments tokens.
- An unregistered caller `analytics-job` is denied at the endpoint.
- `payments-api` queries an Orders-only token ⇒ AS returns `active=false` to avoid leaking out-of-scope tokens.
- `orders-api` queries a valid Orders token ⇒ AS returns `active=true` with the minimal claims needed by Orders API.

This restriction stops a compromised RS credential from introspecting tokens across the **entire** ecosystem.

## 8. Client Authentication for the Introspection Endpoint

Caller protection methods, depending on AS/profile:

| Method | Proof Mechanism | Security Requirements |
|---|---|---|
| `client_secret_basic` | Client ID/secret via HTTP Basic in TLS. | Secret manager, rotation, never log headers. |
| `client_secret_post` | Secret in form body when supported by AS. | Body logging risks; strict protection and redaction. |
| `private_key_jwt` | Caller signs client assertion with AS-trusted private key. | Validate `iss`, `sub`, `aud`, `exp`, `jti`/replay per profile. |
| **mTLS client authentication** | Caller proves possession of certificate private key. | Proper end-to-end/proxy-trust mTLS, cert lifecycle. |
| **Dedicated introspection access token** | Bearer/sender-constrained token for introspection service. | Audience/scope bound to endpoint, short TTL, caller policy. |

**Never share "one common secret across all resource servers."** If one RS is breached, a shared secret exposes token states belonging to all other RSs.

### Credentials Must Bind to the Right Caller

The AS authenticates identity and maps it to policy:

```text
Authenticated caller: orders-api-introspector
Allowed issuer: https://id.example.test
Allowed token usage: access_token
Allowed audience: orders-api
Allowed metadata: active, scope, client_id, sub, aud, exp
Rate/quota policy: orders-specific
```

This is an **illustrative policy**, not a mandatory RFC 7662 claim set.

If the RS authenticates via `private_key_jwt`, **the client assertion JWT is not an access token** for the Orders API. The assertion's audience normally targets the token/introspection endpoint per profile, whereas the verified access token's audience targets the Orders API.

## 9. Least-Privilege Model per Resource Server

Suppose one AS serves three APIs:

| RS Caller | Permitted Endpoint | Introspectable Tokens | Metadata Needed |
|---|---|---|---|
| Orders API | AS introspection endpoint | Tokens for `orders-api` | `active`, `aud`, `scope`, `sub`, `client_id`, expiry. |
| Payments API | AS introspection endpoint | Tokens for `payments-api` | Payment claims and risk context per policy. |
| Inventory API | AS introspection endpoint | Tokens for `inventory-api` | Matching scope/subject/resource. |
| Public web app | Not by default | No arbitrary token introspection rights. | None. |

**Never rely on a caller-submitted RS name in the body**, such as `resource=orders-api`, to grant caller permissions. Constraints must derive from the **authenticated caller identity** and AS policy.

For multi-audience JWTs, the AS may let multiple RSs introspect the same token, yet must filter returned metadata. Just because `aud` includes Payments does not mean Orders needs sensitive payment claims.

### Resource-Specific Metadata Filtering

The AS can shrink disclosure surface by returning only what the RS needs:

```json
{
  "active": true,
  "client_id": "invoice-companion",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

If the RS needs `sub` for ownership checks, the AS provides `sub` per policy. If not needed, withhold profile/email/PII even if stored in the token store.

**Privacy by design:** token metadata can be sensitive, especially in OIDC and multi-tenant systems.

## 10. Preventing Token Scanning and Enumeration

An attacker may send floods of guessed tokens to discover valid ones:

```text
POST /introspect token=AAAA...
POST /introspect token=AAAB...
POST /introspect token=AAAC...
...
```

With high-entropy opaque tokens, exhaustive brute force is infeasible, yet the following remain threats:

- Low-entropy or predictable token generation from a buggy AS.
- Attackers holding tokens harvested from logs/traces/leaks wanting to sort which remain active.
- Stolen RS caller credentials.
- AS leaking existence differences via response/latency side channels.
- Unthrottled endpoint enabling DoS against the AS token database.

**Defense-in-depth controls:**

1. **Bearer/opaque tokens need strong entropy and safe structure**, generated via CSPRNG.
2. **Authenticate callers** and scope permissions by audience/client/tenant.
3. **Rate limiting and quotas** per client ID, RS identity, token reference/ASN/IP per policy.
4. **Cap request/body/token sizes**, Content-Type, processing time, and concurrency.
5. **Never return inactivation causes** to callers that do not need them.
6. **Normalize timing to avoid obvious side channels** between existing and nonexistent token lookups.
7. **Audit and alert** on high `active=false` rates, anomalous lookup velocity, and audience distribution shifts.
8. **Isolate system resources** across token issuance, user authentication, and introspection to prevent cascading overloads.

Rate limiting must account for API gateways, load balancers, NATs, and valid RS node fleets. A naive IP-only quota can lock out an entire RS fleet behind one egress NAT.

## 11. Preventing Token Type Confusion

An AS can manage multiple credential classes:

- **Access token:** presented to RSs.
- **Refresh token:** presented to the token endpoint to obtain new access tokens.
- **ID token (OIDC):** verified by the RP for authentication.
- **Authorization code/device code:** temporary grant-flow credentials; not access tokens.

Thus, the introspection endpoint must never become a "universal verifier enabling any credential at any API."

| Credential Placed in `token` | Can Endpoint Handle It? | May Business RS Accept It? |
|---|---|---|
| Opaque access token | Yes, if AS supports and caller is permitted. | Only when `active=true` with matching audience/scope/type. |
| JWT access token | Possible, depending on AS and profile. | Still requires validation/type/audience; introspection does not grant open access. |
| Refresh token | AS may support introspecting for authorized callers. | **No.** Refresh tokens never call business APIs. |
| OIDC ID token | Not part of standard access-token introspection profile by default. | **No.** ID tokens belong to RPs. |
| Authorization code/device code | Must not be treated as access token. | **No.** |

**Never trust `token_type_hint=access_token` when the real token is a refresh token.** If the AS returns `active=true` for a refresh token and the RS skips type checking, **credential confusion** occurs.

Where an RS should only query access tokens, the AS should restrict introspection by token class; the RS can require trusted classification metadata and fail closed if ambiguous.

## 12. Compromised Client Credentials Differ from Compromised Access Tokens

If an attacker steals a user's **access token**, they can invoke APIs within its allowed audience/scopes while valid, absent sender constraints or blocking.

If an attacker steals the **Orders API's introspection credential**, they can:

- Call the AS endpoint as Orders RS within its granted permissions.
- Query active status and metadata for tokens Orders RS is allowed to introspect.
- Overload the AS or widen reconnaissance if rate limiting is weak.
- Combine the stolen credential with tokens leaked elsewhere to triage targets.

**Introspection credentials should never directly allow minting user access tokens**, unless that same client credential was mistakenly granted another OAuth grant. Separate **RS introspection identities** from **OAuth client credentials used to request access tokens**, granting least privilege.

On compromise, **rotate/revoke the introspection credential** and review queried token metadata, rate limits, and logs—do not merely invalidate access tokens.

## 13. TLS, mTLS, Reverse Proxies, and Network Boundaries

**The introspection endpoint must be protected in transit.** Moreover, enabling HTTPS only at ingress is insufficient if internal networks remain untrusted.

### Operational Questions to Answer

| Boundary | Control |
|---|---|
| RS → AS public DNS | TLS certificate validation, hostname check, DNS/route allowlist. |
| Egress gateway | Block user-driven arbitrary hosts/IPs, control redirects and proxies. |
| AS ingress | Caller authentication, rate limits, TLS policy, body size limits. |
| Load balancer → AS backend | Evaluated TLS or network trust, accurate proxy identity binding. |
| mTLS termination | Ensure client certificate identities cannot be spoofed via Internet headers. |
| Debug/observability | Redact form tokens and `Authorization`/client assertions. |
| Secrets store | Workload-scoped secret read permissions, rotation, auditing. |

**Never configure the token introspection URL from a JWT payload, user-input `iss`, or arbitrary request headers.** Pin the AS in RS configuration or discover via **trusted issuer** metadata with SSRF/mix-up defenses.

### mTLS Does Not Make Private Networks Inherently Trustworthy

mTLS authenticates callers via certificates, yet if a gateway accepts external `X-Client-Cert` headers and trusts them, attackers can spoof clients. Accept verified identities only from trusted TLS termination, strip/overwrite untrusted headers, and secure internal hops.

## 14. Introspection URIs, AS Discovery, and Anti-SSRF

RFC 8414 defines AS capability metadata, which may publish `introspection_endpoint` and supported authentication methods.

Illustrative metadata example:

```json
{
  "issuer": "https://id.example.test",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "introspection_endpoint": "https://id.example.test/oauth2/introspect",
  "introspection_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
```

**Metadata is configuration input from an already-trusted issuer**, not a URL for clients/users to pick.

- The RS must have a **trust anchor** for the issuer and the AS serving the resource.
- For multiple issuers, enforce a clear mapping `issuer → introspection URL → credential → allowed audience`.
- Never let callers pass queries like `?issuer=http://127.0.0.1:...` causing the RS to send tokens to arbitrary endpoints.
- Never follow cross-origin redirects carrying raw access tokens in the body.
- Defend against DNS rebinding, private/link-local addresses, and risky proxy settings per threat model.
- Never mix cached metadata/credentials across tenants/issuers.

**An SSRF bug on the introspection call simultaneously leaks access tokens**, because the RS POSTs users' raw tokens to an attacker-controlled host.

## 15. How Should the Resource Server Process Introspection Responses?

A safe decision flow:

```mermaid
flowchart TD
    API[HTTP request + Bearer access token] --> AS{Introspection caller authenticated by AS?}
    AS -- No / timeout --> UN[Reject or use valid cache per policy]
    AS -- Yes --> ACT{active strictly boolean true?}
    ACT -- No --> U[401 invalid_token]
    ACT -- Yes --> ISS{Trusted issuer / endpoint?}
    ISS -- No --> U
    ISS -- Yes --> TYPE{Token type / profile matches access token?}
    TYPE -- No --> U
    TYPE -- Yes --> AUD{Audience targets RS?}
    AUD -- No --> U
    AUD -- Yes --> TIME{Expiry / nbf valid?}
    TIME -- No --> U
    TIME -- Yes --> SCOPE{Scope covers operation?}
    SCOPE -- No --> F[403 insufficient_scope]
    SCOPE -- Yes --> RES{Service/user tenant/owner policy?}
    RES -- No --> F
    RES -- Yes --> OK[PERMIT]
```

Note that **the AS returning `active=true` does not prove the RS checked audience**. Withholding tokens from unauthorized callers reduces risk on the AS side, yet the RS must still enforce required attributes itself.

### Checking Data Types

A server returning:

```json
{"active": "true"}
```

is not the same as:

```json
{"active": true}
```

The RS must not coerce loosely so that `"false"` or `1` becomes boolean `true`. `aud` may be a string or list depending on profile; check types strictly. `scope` is space-delimited per OAuth 2.0, never substring-searched.

## 16. Spring Security Resource Server: Configuring Opaque Token Introspection

Spring Security 6.x supports OAuth 2.0 Resource Server introspection for opaque bearer tokens.

Sample Spring Boot configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: "https://id.example.test/oauth2/introspect"
          client-id: "ORDERS_INTROSPECTION_CLIENT_ID"
          client-secret: "INTROSPECTION_SECRET_FROM_SECRET_MANAGER"
```

Strings containing `CLIENT_ID`/`SECRET_MANAGER` are **placeholders**, not real credentials. Production must inject secrets via a secret manager or secure config without committing secrets to repositories. This configuration only specifies the endpoint and caller auth; it **does not automatically prove the token has the Orders audience** or meets tenant policy.

An illustrative `SecurityFilterChain`:

```java
@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                .hasAuthority("SCOPE_orders.approve")
            .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

In Spring Security, introspected scopes normally map to `GrantedAuthority` entries prefixed with `SCOPE_`. However, **scope mapping does not replace audience validation**. A Payments token carrying a similarly named `orders.read` scope must still be rejected by the Orders API if its audience is wrong.

**Example limitations:** imports, CSRF/CORS/session policies, exception handling, secret rotation, timeouts, multi-issuer support, and business authorization are omitted. Never disable CSRF globally on apps still relying on browser cookies; evaluate separately if an API authenticates solely via Bearer tokens without ambient credentials.

## 17. Spring Security: Adding Audience Checks to Introspection

You can wrap `OpaqueTokenIntrospector` to verify audience **before creating an authenticated principal**.

Java/Spring Security 6.x example (constructor APIs may vary by version; consult your version's docs):

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class IntrospectionPolicyConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                settings.uri(),
                settings.clientId(),
                settings.clientSecret());

        String requiredAudience = "orders-api";
        String expectedIssuer = "https://id.example.test";

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token); // rejects inactive/invalid token

            Object aud = principal.getAttribute("aud");
            Object iss = principal.getAttribute("iss");

            if (!matchesAudience(aud, requiredAudience)
                    || !expectedIssuer.equals(iss)) {
                throw new OAuth2IntrospectionException(
                    "Introspection metadata policy mismatch");
            }

            return principal;
        };
    }

    private static boolean matchesAudience(Object value, String expected) {
        if (value instanceof String single) {
            return Objects.equals(single, expected);
        }
        if (value instanceof Collection<?> many) {
            return many.stream().anyMatch(expected::equals);
        }
        return false; // missing/malformed aud -> reject
    }
}
```

`IntrospectionSettings` is an **application-defined configuration record/class** holding `uri/clientId/clientSecret`—not a built-in Spring class. Production code must validate settings against trusted issuers and protect credentials.

**Key points:**

- The delegate calls the AS and builds a principal only when the token is active per implementation.
- The wrapper checks `aud` and `iss` from **trusted** metadata, rejecting missing/wrong-type fields.
- If the AS omits `iss` or `aud` when the contract requires them, **never disable the validator by default**. Fix the AS–RS contract/mapping or enforce another verified assurance.
- When supporting multiple issuers, use separate credential/endpoint/policy mappings; never let tokens choose the introspection endpoint.
- Production also requires **token-type/client-policy/tenant checks** per profile; this example alone is not production-complete.
- Avoid putting raw token strings into exception messages or metrics.

## 18. Java: Fail-Closed Scope and Metadata Checks

To authorize an operation, the RS can inspect authorities built by the framework from the introspection response:

```java
// Illustrates business authorization after the principal is verified.
boolean canReadOrders(VerifiedCaller caller, Order order) {
    return caller.authorities().contains("SCOPE_orders.read")
        && caller.issuer().equals("https://id.example.test")
        && caller.audiences().contains("orders-api")
        && order.tenantId().equals(caller.permittedTenantId())
        && orderServicePolicy.clientAllowed(caller.clientId());
}
```

`VerifiedCaller` and these APIs are **application pseudocode**, not standard Spring Security classes.

Mistake:

```java
// WRONG: treats active=true alone as sufficient without aud/scope/tenant checks.
if (introspectionResponse.isActive()) {
    return allOrders;
}
```

Right direction:

1. Verify caller/metadata from a trusted AS.
2. Check `active`, token type, audience, and lifetimes.
3. Check scopes with **exact value matching**.
4. Check user/service principal, tenant, and object ownership.
5. Audit the decision without storing raw tokens.

## 19. AS Side: Authorizing the Introspection Endpoint

If using **Spring Authorization Server**, leverage its built-in token introspection component and client authentication/authorization rather than writing a public REST controller returning arbitrary claims.

A conceptual AS policy:

```text
on POST /oauth2/introspect:

  require TLS, valid form Content-Type and bounded request size

  caller = authenticateIntrospectionCaller(request)
  if caller not authenticated or not permitted endpoint use:
      return scheme-specific 401/403

  token = request.form["token"]
  if missing/invalid token shape:
      return protocol error or active=false per policy

  record = lookupTokenWithSafeIndex(token)
  if record missing/inactive:
      return {"active": false}

  if !policy.mayIntrospect(caller, record):
      return {"active": false}

  metadata = policy.filterClaimsForCaller(caller, record)
  return {"active": true, ...metadata}
```

This is **pseudocode**, not instructions to replace a security framework with a custom endpoint lacking RFC protections.

### Persistence Considerations

- Token references can be stored as appropriate hashes/HMACs/digests instead of plaintext to reduce database-leak impact.
- Database lookups must be indexed and resource-bounded against DoS.
- Check `exp`, `nbf`, grant state, revocation, client status, and token class.
- **Never return data for inactive tokens.**
- Never let callers request arbitrary extra metadata via query/form parameters.
- Token scopes/resources must come from the **issued record**, not from the introspection request.
- Lookups and response generation must account for concurrency and revocation timing.

**AS caller authorization does not replace RS business permissions.** The AS may confirm the token is active and matches audience, while the Orders API still rejects if the order belongs to a different tenant or user.

## 20. Response Shaping and Privacy

An introspection response can carry claims beyond the base RFC 7662 set. Accordingly, the AS must govern its schema as a sensitive data API.

| Caller | Needed Metadata | Metadata to Restrict |
|---|---|---|
| Orders API | `active`, `sub` or service principal, `aud`, `scope`, `exp`. | Email, phone, Payments roles if unneeded. |
| Payments API | Payment claims and risk context per policy. | Unrelated Orders records. |
| Gateway | `active`, `aud`, `scope`, and required route auth context. | Detailed PII when business services check it themselves. |
| Monitoring | Aggregate metrics/correlation IDs. | Raw access/refresh tokens, subject details when unnecessary. |

If the AS returns personally identifiable information, review retention periods, log retention, access controls, and data-sharing agreements. **Introspection must not become a profile-fetching API extending beyond consent/authorization boundaries.**

**ID tokens belong to the RP** in OIDC; do not use the introspection endpoint to replace the UserInfo endpoint or dump full OIDC profiles to every RS.

## 21. Introspection Caching: Performance vs. Revocation Latency

Without caching, every API request can trigger an RS-to-AS request. Under heavy traffic, that hurts latency, cost, and fault tolerance. Yet caching `active=true` too long **delays revocation detection**.

### Example

```text
T=00s: AS introspection returns active=true, exp in 10 minutes
T=01s: RS caches result for 60 seconds
T=15s: User revokes grant/token at AS
T=20s: RS uses cached active=true -> may still allow
T=61s: Cache expires; RS re-queries AS -> active=false
```

**Revocation at AS ≠ immediate RS denial if the RS retains a policy-valid cache.** Similarly, a self-contained JWT checking only signature/`exp` can miss revocations prior to expiry.

### Factors Determining Cache TTL

| Factor | Impact |
|---|---|
| Access token expiry | Never cache active past token lifetime. |
| Target revocation latency | TTL must stay compatible with security commitments. |
| API sensitivity | Payments/PII may need shorter TTLs than Orders reads. |
| Introspection latency/load | Short TTLs raise AS request volume. |
| Outage policy | Never extend caches infinitely just to "keep services up." |
| Permission changes | Roles, scopes, tenants, or policies can change between cache refreshes. |
| Sender-constrained tokens | Caching token state **never replaces verifying proof on every request**. |

Conceptual formula:

```text
cacheTtl <= min(
    tokenRemainingLifetime,
    configuredMaximumCacheDuration,
    securityRevocationLatencyBudget
)
```

This is a **design principle**, not a rigid TTL formula prescribed by RFC 7662. Account for clock skew, AS response time, cache jitter, and any operations requiring immediate state.

### Cache Keys and Partitioning

Never cache naively by **raw token alone** omitting issuer/caller/resource:

```text
WRONG:
  cacheKey = token

RIGHT DIRECTION:
  cacheKey = HMAC(token) + trustedIssuer + introspectionCallerId
             + policyVersion + audienceContext
```

Use a protective HMAC/digest to keep raw tokens out of readable metrics/cache keys/logs. Key strictly per trust model: **the same token may be `active=true` for Orders RS yet `active=false` for Payments RS** due to caller-specific disclosure. Never share caches across tenants/issuers merely because token strings happen to match.

### Negative Caching

`active=false` responses can be cached briefly to curb scanning, yet account for pending token states or state propagation delays. Never mistakenly turn a **network error or caller `401`** into a negative cache entry marking the token invalid.

## 22. AS Outages, Timeouts, and Fail-Open vs. Fail-Closed

When the RS cannot reach the introspection endpoint, several causes are possible:

- AS or network failure.
- Introspection credential expired or revoked.
- Broken DNS/TLS trust.
- Caller rate-limited.
- Endpoint returned schema-invalid response.
- Token genuinely invalid/`active=false`.

**These states are not equivalent.**

| Scenario | Safe Handling |
|---|---|
| AS returns `active=false` | RS rejects token. |
| RS credential gets `401`/`403` | RS does not treat token as valid; alert and fix auth/config. |
| Timeout without valid cache | Fail closed per security policy; may return `503`/appropriate `5xx` to signal outage. |
| Timeout with valid positive cache | May use cache within policy-approved TTL. |
| `5xx` from AS | No unbounded synchronized retries; circuit breaker/backoff. |
| Malformed response, missing `active` or wrong type | Reject, audit schema error. |
| Token has wrong audience/scope | Reject even when AS is healthy. |

**Never design:**

```java
// SERIOUS FLAW:
try {
    return introspect(token);
} catch (Exception error) {
    return permitEverything();
}
```

Clients may receive HTTP **503 Service Unavailable** when the system cannot verify tokens during an outage (rather than asserting the token is invalid via 401), yet **never grant data access based on guesses**. Choose HTTP status codes per contract/UX/rate-limiting needs while ensuring DENY whenever trust is unverified.

## 23. Rate Limiting, Bulkheads, and Anti-Thundering-Herd Controls

When an API serves 20,000 requests/s and every request calls the AS, the AS can become a bottleneck.

Load-shedding layers:

1. **Bounded connection pools and timeouts.**
2. **Per-caller quotas** at the introspection endpoint.
3. **Short-term caching** with proper partition keys and clear revocation budgets.
4. **Request coalescing/single-flight** per token/caller, preventing 1,000 duplicate concurrent introspections.
5. **Circuit breakers and bounded queues** at the RS, never failing open.
6. **Jittered backoff** on connection/5xx errors; avoid generic retries across all 4xx.
7. **Bulkheads** isolating introspection pools from critical upstream services.
8. **Monitoring** token-check latency, `active=false` ratios, caller auth failures, and cache hit rates.
9. **Protection against oversized input** and AS database lookup abuse.

Rate limiting should not rely solely on source IP when multiple RS instances share a NAT. Likewise, per-client-ID quotas must key off the **authenticated identity**, never unconditionally trusting a caller-supplied `client_id`.

## 24. Multi-Issuer, Multi-Tenant, and Metadata Confusion

An RS supporting multiple ASs must distinguish **trust sources**.

Suppose the Orders API accepts:

```text
Issuer A: https://id-a.example.test
Introspection A: https://id-a.example.test/introspect

Issuer B: https://id-b.example.test
Introspection B: https://id-b.example.test/introspect
```

**Never select an endpoint based on an issuer field read from an opaque token**, since opaque tokens lack trustworthy structure. Also never let user requests pick an issuer via an arbitrary header causing the RS to broadcast raw bearer tokens widely.

Approaches:

- Configure **a single issuer** per API/tenant.
- Enforce trusted routing by verified hostname/resource/tenant configuration.
- Use an AS–RS-agreed token format/namespace sufficiently separated to pick the provider without trusting unverified data.
- Isolate introspection clients, credential stores, and caches per issuer/tenant.
- Reject tokens whenever the trust domain cannot be determined safely.

### Cross-Issuer Token Confusion

A token recognized by AS B is not automatically valid for an RS trusting only AS A. Even if both ASs return `active=true`, the RS must verify **issuer against policy** and resource audience.

**The introspection endpoint is a trust oracle chosen by the RS**, never "call whichever server returns `active=true` and trust it."

## 25. Introspection vs. Self-Contained JWTs: When to Use Which?

| Criterion | JWT Local Validation | RFC 7662 Introspection |
|---|---|---|
| Source of state | JWT signature/claims and RS-trusted keys. | AS returns status/metadata at query time. |
| Supports opaque tokens | No. | Yes, typically. |
| Per-request AS network dependency | No, once JWKS/cache is populated. | Yes, unless RS caches. |
| Pre-`exp` revocation | Requires separate denylist/state lookup. | AS can return inactive, bounded by caching. |
| Verification endpoint security | JWKS/issuer, key rotation. | Caller auth/authz, TLS, rate limits, privacy. |
| Metadata exposure | JWT claims readable by bearer if unencrypted. | AS controls claims disclosed per caller. |
| Latency/availability | Lower at RS, though key retrieval/policy still matter. | Governed by AS/network/caches. |

**You do not need one universal model across all APIs.** For example, use JWTs for short-lived read APIs and opaque/introspection for APIs requiring fast revocation or dynamic metadata. What matters is documenting **revocation lag, trust boundaries, and RS responsibilities**.

### Does JWT Introspection Eliminate JWT Signatures?

If an RS relies completely on **AS introspection over a trusted channel** and the AS takes responsibility for verifying the token per profile, the RS may skip parsing/verifying JWT signatures itself just as with opaque tokens. Yet if the RS processes JWTs locally, it **must verify signatures and matching claims**. Never let "the JWT looks structurally valid" replace both mechanisms.

Specifically, an AS returning only `active=true` without guaranteeing audience, token type, or issuer under contract remains insufficient for RS authorization.

## 26. DPoP/mTLS-Bound Tokens: Introspection Does Not Replace Proof-of-Possession

A token can be **sender-constrained**:

- **mTLS certificate-bound tokens** (RFC 8705) may use `cnf` holding a certificate thumbprint.
- **DPoP-bound access tokens** (RFC 9449) may use `cnf.jkt` binding the client's key.

An introspection response can supply binding metadata when supported by AS/profile:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "cnf": {
    "jkt": "PUBLIC_KEY_THUMBPRINT_PLACEHOLDER"
  }
}
```

**Having `cnf` does not automatically secure a bearer token.** The RS must verify the **DPoP proof on every HTTP request** or matching TLS client certificate per profile, including method/URL, timestamps, and replay nonces/`jti` where applicable.

| If RS Checks Only... | Vulnerability |
|---|---|
| `active=true` | Accepts tokens from callers lacking the key. |
| Presence of `cnf.jkt` | Fails to verify matching DPoP proof. |
| Signed DPoP proof | Misses `htu`, `htm`, time, replay, and token binding. |
| One-way HTTPS TLS | Does not prove the client holds the mTLS private key. |

**Caller authentication to use the introspection endpoint** differs from **proof-of-possession of the client sending an access token to the RS**. Never conflate the two credentials.

## 27. Auditing the Introspection Endpoint Without Leaking Tokens

Events to observe:

| Event | Appropriate Data |
|---|---|
| `INTROSPECTION_REQUESTED` | Authenticated caller identity, issuer, trace ID, timestamp. |
| `INTROSPECTION_CALLER_AUTH_FAILED` | Client reference (if any), method, reason category. |
| `INTROSPECTION_TOKEN_ACTIVE` | Token HMAC/reference, caller, audience, minimal metadata class. |
| `INTROSPECTION_TOKEN_INACTIVE` | Caller, safe token reference, decision code leaking no client details. |
| `INTROSPECTION_SCOPE_DENIED` | RS, requested operation, required/granted scope references. |
| `INTROSPECTION_AUDIENCE_DENIED` | Caller/RS, expected audience, policy version. |
| `INTROSPECTION_RATE_LIMITED` | Caller ID, quota window, counters. |
| `INTROSPECTION_TIMEOUT` | Endpoint ID, latency, retry/circuit state. |
| `GRANT_OR_TOKEN_REVOKED` | Grant/token reference, propagation outcome. |

**Never record raw `token`, client secrets, `Authorization` Basic headers, private-key client assertions, refresh tokens, ID tokens, or unnecessary PII.**

Keep tokens out of:

- URL queries, structured log fields, trace/span attributes.
- High-cardinality metric labels, exception messages, stack trace contexts.
- Plaintext-visible cache keys, unencrypted distributed queue payloads.
- Support tickets or troubleshooting screenshots.

Use trace IDs and HMAC(`token`) with a dedicated managed key when correlation is needed. **An HMAC reference is not a license to retain token records forever**; enforce retention, access control, and secret rotation.

## 28. Incident Response Playbook for Compromised Introspection Credentials

Suppose `orders-api-introspector` credentials are committed to Git or exposed in observability logs.

**Do not just delete one log line and call it done.**

1. **Immediately restrict access** to the exposed secret and log/backup outputs.
2. **Revoke or rotate** the credential at the AS, swapping the RS secret/certificate/key under a low-disruption plan.
3. **Audit endpoint permissions:** which audiences/token classes could that caller introspect?
4. **Query audits** for anomalous introspection calls, `active=false`/`true` ratios, volumes/timestamps/sources.
5. **Assess exposed metadata/PII**; an introspection credential can leak token state even without minting tokens.
6. **Tighten egress and rate limits**; restrict client IPs/networks where appropriate.
7. **Check if any bearer/refresh tokens also leaked**; if so, run grant revocation and incident response.
8. **Separate credentials per resource server**, enforce least privilege, and fix logging/supply-chain/secret policies.
9. **Verify caches/rollouts** post-rotation and hunt down RS instances still holding old credentials.
10. **Review threat models, alerts, and postmortems** without including raw credentials.

If attackers obtained only the introspection credential without tokens, **do not assume they gained business API access**; yet enumeration and metadata-leak risks remain. If they also hold bearer tokens, severity escalates.

## 29. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Public endpoint with no caller auth. | Token/metadata scanning. | Require caller authentication/authorization. |
| Anyone holding a token can view all claims. | Token leak turns into profile leak. | Caller-specific introspection policy and response minimization. |
| Shared introspection secret across all RSs. | Single breach exposes whole system. | Dedicated credentials, least privilege. |
| AS returns `active=false` on bad caller credentials. | Hides auth failures, masks RS attacks. | Separate endpoint auth errors from token state responses. |
| Wrong-audience token returns `active=true` to any caller. | Cross-resource token exposure. | AS caller-specific policy; RS validates `aud`. |
| RS allows on `active=true` without scope check. | Endpoint privilege escalation. | Exact scope matching and business authorization. |
| RS skips checking `aud`. | Accepts tokens meant for other APIs. | Expected audience validator. |
| Introspection returns claims for inactive tokens. | Information leakage. | Return only `active=false`. |
| RS trusts `token_type_hint` to accept refresh tokens. | Token type confusion. | Validate token purpose/profile. |
| AS returns unneeded email/PII. | Privacy leakage. | Filter claims per caller/resource. |
| User allowed to specify introspection endpoint. | SSRF and raw token exfiltration. | Pin issuer/endpoint, egress allowlist. |
| Following HTTP redirects to attacker hosts with token body. | Bearer token leak. | Disable redirects, strict host validation. |
| Logging raw tokens/Basic credentials. | Credential theft and replay. | Redaction, HMAC references, access controls. |
| Caching `active=true` past `exp`. | Accepts expired tokens. | Cap TTL by expiry and policy. |
| Sharing caches across issuers/RS callers. | Cross-tenant/cross-resource trust leak. | Partition keys. |
| Permitting when AS times out. | Fail-open security hole. | Fail closed or valid cache policy. |
| Retrying all 401/403/429 indefinitely. | Credential abuse and DoS. | Classify errors, backoff/circuit policies. |
| DPoP `cnf` present yet proof unchecked. | Sender-constrained token used like Bearer. | Proof validation at RS. |
| Treating introspection HTTP 200 as active token. | Accepts `active=false` on status code alone. | Enforce boolean `active`. |
| Unbounded AS token-store lookups. | Database DoS. | Bounded input/indexes/rate limits. |
| Service `sub` treated as a human user. | Impersonation and bad audits. | Principal type/client policy. |
| Treating UI consent/logout closure as instant token revocation. | Unaccounted revocation lag. | Grant/token state and cache strategy. |

## 30. Test Matrix for Protecting the Introspection Endpoint

Assume AS `https://id.example.test` supports RFC 7662. Orders API is a caller with its own credentials, permitted to introspect only access tokens targeting `orders-api`. The RS requires `orders.read` for GET Orders and enforces tenant isolation.

| ID | Scenario | Expected Result |
|---|---|---|
| I01 | Orders RS valid credentials, active token with Orders audience. | AS returns active true with permitted metadata. |
| I02 | Missing caller authentication. | Endpoint rejects (401/403 per scheme). |
| I03 | Wrong caller secret. | Endpoint rejects; never mimics inactive token. |
| I04 | Revoked/suspended caller. | Endpoint rejects. |
| I05 | Payments caller tries introspecting Orders-only token. | AS hides metadata; `active=false` per token rights. |
| I06 | Unregistered caller lacking introspection privilege. | Endpoint rejects. |
| I07 | Nonexistent token. | `active=false`, no claims disclosed. |
| I08 | Expired token. | `active=false`. |
| I09 | Revoked token. | `active=false` per AS state. |
| I10 | Token whose grant was revoked. | Introspection reflects inactivity per policy. |
| I11 | `active=false` yet response contains `sub`/email. | Security test flags metadata leakage. |
| I12 | RS receives HTTP 200 with `active=false`. | API request rejected. |
| I13 | Response has string `active="true"`. | Malformed schema rejected. |
| I14 | Response missing `active`. | Fail closed; schema alert triggered. |
| I15 | Response `active=true` yet missing contracted `aud`. | RS rejects. |
| I16 | Response carries Payments audience at Orders. | RS rejects token. |
| I17 | Response `scope=orders.read-all`, route requires `orders.read`. | No substring match; rejected. |
| I18 | Response `scope=orders.read`, route requires `orders.approve`. | `403 insufficient_scope`. |
| I19 | Valid scope/audience yet order belongs to another tenant. | RS rejects per object policy. |
| I20 | `client_id` outside sensitive endpoint allowlist. | RS rejects per policy. |
| I21 | Refresh token sent to Orders API. | RS rejects wrong-purpose token even if recognized by AS. |
| I22 | OIDC ID token sent instead of access token. | RS rejects token purpose/audience. |
| I23 | `token_type_hint=access_token` for another token type. | Hint never enables bypass. |
| I24 | Multipart/GET introspection request when unsupported. | AS rejects non-contracted request. |
| I25 | Token contains `+` and `&`. | Properly form-encoded, exact value looked up. |
| I26 | Oversized multi-MB token request. | AS enforces size and resource limits. |
| I27 | Caller floods thousands of fake tokens. | Quota/rate limiting blocks unbounded scanning. |
| I28 | Multiple RS nodes behind shared egress NAT. | Caller-identity rate limit avoids locking out whole fleet. |
| I29 | AS returns excess PII claims unneeded by RS. | Response-minimization test fails. |
| I30 | Caller modifies header claiming to be another RS. | AS relies on authenticated identity, not arbitrary headers. |
| I31 | mTLS proxy receives forged certificate header from Internet. | Gateway strips header, rejects spoofing. |
| I32 | RSA/`private_key_jwt` assertion wrong `aud`/signature/expiry. | Caller authentication rejected. |
| I33 | User supplies arbitrary issuer/introspection URL. | RS never sends token there; SSRF blocked. |
| I34 | AS returns cross-origin HTTP redirect. | RS does not follow with token body/credentials. |
| I35 | Wrong TLS hostname/cert. | RS drops connection. |
| I36 | AS timeout with no valid cache. | RS fails closed, never permits. |
| I37 | AS 401 due to expired RS credential. | RS does not classify as `active=false`; auth/config alert. |
| I38 | AS 5xx with thousands of concurrent requests. | Circuit breaker/backoff/bulkhead; no retry storm. |
| I39 | 100 concurrent requests for same token. | Coalescing/caching per policy without dropping validation. |
| I40 | Positive cache outlives token `exp`. | Test flags; cap TTL by token lifetime. |
| I41 | Token revoked at T=15, active cache stays until T=60. | Verify revocation latency complies with policy. |
| I42 | Cache shared across Orders/Payments callers. | Test flags cross-resource contamination. |
| I43 | Cache shared across two issuers. | Partition by trust domain, no cross-use. |
| I44 | Negative cache stores caller 401 error as inactive token. | Test fails; do not conflate outages/auth with token state. |
| I45 | DPoP-bound token missing proof on API call. | RS rejects despite active introspection. |
| I46 | mTLS-bound token with mismatched cert. | RS rejects. |
| I47 | OIDC ID token with RP client `aud` sent to API. | RS rejects; introspection is not universal auth. |
| I48 | Valid Spring opaque token config missing audience wrapper. | Integration test catches gap. |
| I49 | New RS route lacking policy. | Default deny. |
| I50 | Logs/traces contain raw tokens or caller credentials. | Redaction/security test flags error. |
| I51 | AS manages two-tenant grants; tenant A caller queries B's token. | `active=false` or policy denial leaking zero metadata. |
| I52 | User revokes consent yet refresh family keeps minting tokens. | Grant/revocation integration test catches. |
| I53 | Token type/class mapped to wrong user principal. | Authorization test rejects or applies proper service policy. |
| I54 | AS returns malformed or oversized JSON. | RS handles schema error, fails closed, bounded memory. |

### Layered Testing

- **Unit tests:** boolean `active`, exact scope parsing, string/array audience, missing metadata, TTL/cache keys, error classification.
- **AS integration tests:** caller client authentication (secret/`private_key_jwt`/mTLS), per-token authorization, inactive response privacy, revocation, and rate limits.
- **RS integration tests:** opaque tokens with trusted signed/configured introspection stubs, issuer/audience/scope/owner/tenant, 401/403.
- **Security tests:** SSRF, redirect exfiltration, TLS/mTLS termination, token scanning, credential leakage, and claim minimization.
- **Resilience tests:** AS timeouts/5xx/401, circuit breakers, coalescing, cache revocation latency, races between revocations and requests.
- **Sender-constraint tests:** DPoP proofs, mTLS certificate matching, replay/non-disclosure per profile.

Spring Security Test `jwt()` or mock principals test endpoint matchers yet **never prove the RS actually calls introspection with valid credentials or that the AS protects the endpoint properly**. True end-to-end assurance requires integration tests against a real AS and token lifecycle.

## 31. Scenario Exercises

### Scenario A — Endpoint Returns `active=true` to Every Resource Server

Payments API receives introspection credentials. It submits any access token to the AS, even tokens meant strictly for Orders; the AS always returns `active=true` with `sub` and `scope`.

**Problem:** Payments sees metadata outside its authority; if the RS skips audience validation, it also accepts the wrong token. **Fix:** AS enforces caller-specific introspection authorization and metadata filtering; RS validates audience independently.

### Scenario B — Caller Auth Error Logged as Inactive Token

Orders API rotates its introspection secret, yet one node still uses the old secret. The AS returns `401`. The application turns any non-200 response into `active=false` and returns `401 invalid_token` to all users.

**Problem:** Valid tokens are reported invalid; credential/config alerts are masked. **Fix:** classify AS caller auth failures separately, fail closed while signaling outage/config errors, and never populate negative token caches.

### Scenario C — Revoked Token While Positive Cache Holds 5 Minutes

A user revokes their refresh/access grant. Orders RS has an introspection cache keeping `active=true` for 4 more minutes.

**Problem:** An exposed bearer token remains accepted until cache expiry. **Fix:** establish a revocation latency budget, cap cache TTLs, and add invalidation/denylists for sensitive operations.

### Scenario D — Opaque Token Sent to the Wrong Place

A user-supplied `issuer` parameter is used by the RS to build the introspection URL. An attacker sends `https://attacker.example.test/introspect`. The RS POSTs the raw access token to that host.

**Problem:** SSRF leading directly to **token exfiltration**. **Fix:** pin issuers/URLs from trusted config, restrict redirects/egress, and never read endpoints from unverified requests.

### Scenario E — `active=true` Yet Missing Audience

The AS returns only `active=true`, `sub`, `scope` for every token. Orders API is configured to require `aud=orders-api`, yet lets requests through whenever `aud` is missing.

**Problem:** Unproven that the token was meant for Orders. **Fix:** require the AS to return audience metadata or provide an equivalent trusted binding; missing evidence must fail closed.

### Scenario F — DPoP-Bound Token Only Introspected

The AS returns `active=true` with `cnf.jkt`. Orders API skips checking the request's DPoP proof and accepts the token as plain Bearer.

**Problem:** Copied tokens can be replayed by anyone lacking the private key. **Fix:** verify DPoP proofs/token bindings on every request per RFC 9449.

### Scenario G — Inactive Token, Attacker Probes Ownership

An attacker calls introspection with an expired token and receives `active=false, sub=user-123, reason=revoked`.

**Problem:** Metadata leaks even for inactive tokens. **Fix:** return only `active=false`, withhold inactive claims/reasons, and mandate caller authorization.

### Scenario H — One Secret Shared by Two APIs

Orders and Payments share one introspection secret. Orders' secret leaks, letting attackers query Payments tokens.

**Problem:** Cross-resource blast radius. **Fix:** dedicated identities/credentials per RS, AS caller-specific token authorization, plus audits/rate limits.

### Self-Assessment

1. How does the introspected token in the form body differ from the caller's credentials?
2. Why does RFC 7662 need endpoint access authorization, not just TLS?
3. When does the AS return `active=false` instead of a caller authentication error?
4. Why omit `sub`, `client_id`, and revocation reasons on inactive tokens?
5. Does `token_type_hint` prove a token is an access token?
6. Which attributes must the RS check after seeing `active=true`?
7. Why do scope and audience still need validation in an opaque-token model?
8. What risks arise when an RS's introspection credentials are compromised?
9. How do local JWT validation and opaque introspection differ in revocation latency?
10. How must cache TTLs be bounded by expiry and revocation policies?
11. Why must cache keys be partitioned by caller, issuer, and resource?
12. During an AS outage, why must all tokens not be "temporarily let through"?
13. How do CORS, mTLS, DNS, and redirect policies help block SSRF/token exfiltration?
14. Does introspection `cnf.jkt` replace DPoP proof validation?
15. Why must logs never contain raw tokens, even for debugging?
16. Which integration tests genuinely prove caller authentication, inactive response privacy, and audience enforcement?

## 32. Key Takeaways

- **RFC 7662 introspection is a protected endpoint**, not a public verification service for anyone holding a token.
- **Distinguish the inspected token from the caller's credentials**; the AS must authenticate/authorize the RS/client calling introspection.
- **AS authorization must be resource-specific**, curbing token scanning and metadata leaks. Callers cannot inspect arbitrary tokens.
- **`active=false` means only that the token cannot be used**, not a diagnostic message pinpointing where it failed; disclose no claims on inactive tokens.
- **`active=true` does not mean API access is granted.** The RS needs issuer, token type, audience, scope, time, client/principal, tenant/owner, and policies.
- **`token_type_hint` is only a hint**, not proof of access-token type.
- **TLS, endpoint pinning, credential isolation, mTLS/`private_key_jwt` where appropriate, rate limits, and audits** secure the introspection channel.
- **Never let untrusted requests pick the introspection URL**: SSRF directly leaks raw access tokens.
- **Introspection caching trades latency for revocation freshness**; never cache past `exp` or share across trust domains.
- **AS outages must never trigger fail-open**; separate 401 caller credentials, inactive tokens, 5xx/timeouts, and malformed responses.
- **Opaque tokens need trusted metadata from the AS**, while JWTs can validate locally; both still need scope/audience/owner authorization.
- **Sender-constrained access tokens require per-request proof verification at the RS**; `cnf` in a response does not stop replay by itself.
- **Protecting logs and introspection credentials** is core to the token lifecycle, not a secondary operational detail.

### Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint, `active`, protected resource authentication, metadata, security, and caching.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access/refresh tokens, scopes, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protecting access token transport and `invalid_token`/`insufficient_scope` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation limits.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `introspection_endpoint` and authentication method metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, token type, scopes, and JWT security.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, refresh security, policies, and sender constraints.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing token confusion, algorithms, and validation.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): client authentication and sender-constrained access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing RP ID tokens from resource-API access tokens.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration, authorization, scope mapping.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): authorization server endpoint security/configuration.
