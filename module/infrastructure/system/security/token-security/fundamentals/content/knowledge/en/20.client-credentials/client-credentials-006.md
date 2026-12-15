# Least privilege service scope

An order-processing service needs to read shipping prices from the Pricing API. For quick integration, the development team grants the service an access token with `admin` scope, able to call every API and valid for many hours. The integration works, yet when a copy of the token leaks via logs or process memory, an attacker can read, alter, and delete data across multiple systems — even though the original business requirement was merely **reading one type of information**.

In the OAuth 2.0 **Client Credentials grant**, the client is typically a workload/backend capable of authenticating to the authorization server (AS) using a protected credential. It requests an **access token to perform actions under the client's own AS-permitted identity and permissions**, rather than representing a logged-in human user by default. **Least privilege service scope** means designing and enforcing the smallest set of permissions a service actually needs, combining **scope**, **audience/resource**, **client identity**, **tenant/data boundaries**, **time**, and controls at the resource server.

This lesson belongs to the **Client credentials** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It fits within the OAuth 2.0/OIDC trust model, distinguishing JWT/opaque tokens and access/refresh tokens; covering issuance, validating scopes/audiences/claims, storage, revocation, and preventing token theft/replay. Its direct focus is **limiting the permissions of service access tokens** in the Client Credentials flow — not granting arbitrary user permissions.

After this lesson, you will be able to:

- Distinguish **OAuth client**, **service identity**, **access token scope**, **audience**, and **business authorization**.
- Design dedicated service scopes by **API, action, data, environment, and tenant** instead of using `admin` or wildcards.
- Configure the AS to **issue only permissions within the client's allowlist** and handle requested, granted, and default scopes.
- Explain why **Client Credentials typically does not need a refresh token**, and why client authentication does not make access tokens immune to every attack.
- Validate JWT/opaque access tokens at the RS: `iss`, `aud`, `exp`, `scope`, token type, and data policies.
- Implement token caching, key/credential rotation, revocation, and sender constraints suitable for each workload.
- Write negative tests against scope escalation, audience misuse, impersonation, cross-tenant access, and token theft.

## 1. Client Credentials: application authentication, not user login

Per RFC 6749 Section 4.4, the **Client Credentials grant** lets a client use **client authentication** as the basis for requesting an access token when accessing resources **under its own control**, or under a prior arrangement with the authorization server. This flow suits batch jobs, microservices, daemons, or automated workloads.

Examples:

- `inventory-sync` reads inventory data from permitted sources.
- `shipping-quote-worker` queries shipping fees for processed orders.
- `invoice-exporter` reads invoice information for an authorized set of tenants.
- `monitoring-agent` pushes health metrics without being permitted to alter business data.

### 1.1. Four OAuth roles in an S2S request

| Role | In the example | Responsibility |
| --- | --- | --- |
| **OAuth client** | `shipping-quote-worker` | Authenticates to AS, requests access token per resource/scope, protects token |
| **Authorization server** | `https://login.example.com` | Authenticates client, checks token issuance policy, issues token |
| **Resource server** | `https://api.example.com/shipping` | Validates token, audience, scope, and business permissions before returning data |
| **Resource owner** | Organization or entity controlling data per business model | Determines authorization authority; no interactive user required at call time |

**Do not infer "client equals user."** In Client Credentials, `sub` or client identity in a token may represent a workload, not necessarily a user. `client_id` identifies the OAuth client, **not** a user's email. A service token does not prove an end user passed MFA, carries no fresh OIDC `auth_time`, and must not be used to fake actions requiring user consent.

### 1.2. Least privilege is more than picking a scope string

Example of a service needing only to read price tables:

```text
client = shipping-quote-worker
resource = https://api.example.com/pricing
requested_scope = prices.read
granted_scope = prices.read
allowed_tenants = tenant-a
allowed_operations = GET /v1/prices/{sku}
access_token_ttl = policy-defined-short-lifetime
```

This is an **illustrative contract**, not standard OAuth registration syntax. It shows that effective permission is the **intersection of multiple conditions**, not a single word like `read` or `admin`.

## 2. Why are overly broad service scopes especially dangerous?

A **bearer** OAuth access token can be used by any party holding the token unless sender constraints apply. An `admin` token or one valid across multiple APIs creates a huge **blast radius** when:

- The token leaks from reverse proxy logs, APM traces, CI/CD output, or URLs.
- A workload suffers RCE/SSRF and an attacker calls APIs under the service's identity.
- A service account/Kubernetes secret or private key is stolen.
- A developer accidentally forwards a token from system A to system B.
- An overly privileged backend is exploited as a **confused deputy** by low-privilege callers.
- A token is cached and reused across wrong tenants or environments.

**Least privilege limits the fallout; it does not replace secret protection.** Even `prices.read` can be sensitive if it returns pricing for every customer; **tenant, object, and field** limits are still required alongside resource scopes.

### 2.1. Three-question model

When reviewing a scope for a service, ask:

1. **What does the service genuinely need to do?** Read, create, update, approve, delete, or administer?
2. **Which resources may the service touch?** Specific API, data subset, tenant, environment?
3. **What maximum damage could a stolen credential cause, and for how long?** Are token lifetime, revocation, rate limits, sender binding, and abuse detection adequate?

Design should justify why **a requested scope** is needed, rather than requesting everything and looking for justification later.

## 3. Scope is a granted operation boundary, not the entire policy

In OAuth 2.0, `scope` is a string of **space-delimited scope tokens** whose semantics are defined by the AS and RS. It lets a client express the permissions it is asking for, e.g.:

```text
scope=inventory.read orders.status.write
```

Requesting `scope=orders.status.write` **does not self-grant permission**. The AS must verify the client's allowlist and grant conditions; the resource server must verify the validly issued token, audience, and business policy.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Requested scope** | Permissions the client **asks for** in the token request | `inventory.read inventory.write` |
| **Allowed scope** | AS policy defining what permissions a client ID may request | `inventory.read` only |
| **Granted scope** | Scope the AS **actually grants** in the access token | `inventory.read` |
| **Effective permission** | Concrete action permitted by the RS after all checks | Read SKUs belonging to tenant A |
| **Audience** | RS/API allowed to accept the token | `https://api.example.com/inventory` |
| **Business role/entitlement** | Out-of-band business permissions that may change over time | `warehouse-viewer`, site 12 data |

**Scope tokens are case-sensitive**: `Inventory.Read` and `inventory.read` are not equivalent. Spaces separate scopes; the RS must **match whole tokens**, never using substring checks like `scope.includes("read")` to infer read permission.

### 3.1. Scope is not RBAC

`scope=orders.read` states the token may **request reading from the Orders API**. It does not mean:

- The service can read every customer's orders.
- The service has access across all tenants.
- The service can export full payment details.
- The service can write if the scope name contains the word `orders`.
- The service is an organization admin.

Those conditions belong to **object-level/tenant authorization** at the RS or policy engine. Using one broad scope to replace business policies commonly leads to **broken object-level authorization**.

## 4. Designing a scope taxonomy for services

A good taxonomy is **clear, granular enough, and stable**, avoiding vague names usable across unrelated APIs.

### 4.1. Splitting by API and action

| API | Suggested illustrative scope | Action | Scopes to avoid |
| --- | --- | --- | --- |
| Inventory | `inventory.items.read` | View stock items | `inventory.admin` |
| Inventory | `inventory.stock.adjust` | Adjust stock per policy | `inventory.*` |
| Orders | `orders.status.read` | Read order status | `orders.all` |
| Orders | `orders.status.update` | Update valid statuses only | `orders.write_all` |
| Pricing | `pricing.quotes.read` | Fetch price quotes | `pricing.superuser` |
| Billing | `billing.invoices.read` | Read permitted invoices | `billing.full_access` |
| Billing | `billing.refunds.create` | Create controlled refund requests | `payments.root` |
| Observability | `metrics.write` | Push metrics | `admin` |

**These names are system-defined examples**, not mandatory OAuth scope names. A system might use `read:items` instead of `inventory.items.read` if clearly contracted. The goal is ensuring the AS and RS share the exact same interpretation.

### 4.2. Do not create meaningless micro-scopes

Overly broad scopes increase the blast radius; however, creating separate scopes for **individual record IDs** makes governance and token issuance unworkable. Typically, separate:

- **OAuth scopes:** API-level action/capability categories.
- **Audience/resource:** which RS the token targets.
- **Tenant/owner/entity policy:** which specific objects are permitted.
- **Conditions/assurance:** time windows, limits, actor, environment, or additional confirmation.

Instead of issuing `orders.read.tenantA.order42` for millions of order IDs, issue `orders.read` for an RS and let the RS check **whether the workload identity may read order 42 in tenant A**.

### 4.3. Write permissions should be split by action type

A generic `write` is usually too broad. For instance, a service confirming delivery should not gain permission to **delete orders**, **change recipients**, or **approve refunds**. Separate:

```text
orders.delivery.confirm
orders.address.update
orders.cancel.request
billing.refunds.create
billing.refunds.approve
```

For sensitive business operations, a scope is **not the final authorization**. The RS also checks order state, actor, limits, replay protection, segregation of duties, and approval policies.

## 5. Client Credentials flow with minimal scope

```mermaid
sequenceDiagram
    participant JOB as Shipping worker / OAuth client
    participant AS as Authorization server
    participant API as Pricing resource server
    participant POLICY as Business policy / data
    JOB->>AS: POST /token: client_credentials + scope=pricing.quotes.read + resource=Pricing
    AS->>AS: Authenticate client and check allowlist policy
    AS-->>JOB: Access token aud=Pricing, scope=pricing.quotes.read, expires_in=300
    JOB->>API: GET /quotes/SKU123 + Authorization Bearer token
    API->>API: Verify token type, issuer, aud, time, scope
    API->>POLICY: May client/service view SKUs for this tenant?
    POLICY-->>API: Allow or deny
    API-->>JOB: Permitted quote or 401/403/404
```

**There is no browser redirect or user password prompt** in this flow. The client authenticates **itself** at the token endpoint; the access token represents permissions the AS granted to the workload. If an action must happen **on behalf of a user**, design an appropriate delegation/user grant or token exchange instead of using Client Credentials to assert an arbitrary user.

### 5.1. Illustrative token request

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=pricing.quotes.read&resource=https%3A%2F%2Fapi.example.com%2Fpricing
```

`Authorization: Basic` here is illustrative **HTTP client authentication**; `client_id` and `client_secret` are encoded per RFC 6749 rules before placing them in Basic, then sent over HTTPS. Never place client secrets or access tokens in URLs/query strings. Some ASs use **private-key JWT**, **mTLS**, or workload federation instead of client secrets.

The `resource` parameter in the example comes from **Resource Indicators for OAuth 2.0 (RFC 8707)**; it is **not a mandatory parameter of the Client Credentials grant** and is used only when supported by the AS/profile. If the AS lacks `resource`, client/AS need an explicit audience contract via registration, scopes, or another supported standard mechanism — **never guess audience from URLs**.

### 5.2. Illustrative token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-issued-for-pricing-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "pricing.quotes.read"
}
```

**`expires_in=300` is an example**, not a mandatory TTL. `token_type=Bearer` specifies how to present the access token; **it does not determine whether the token is JWT or opaque**. The client must never use this response to invent extra permissions or extend `exp` in the payload.

## 6. Requested scope differs from granted scope

The client may request:

```text
scope=pricing.quotes.read pricing.quotes.write
```

Yet the AS only permits `shipping-quote-worker` the `pricing.quotes.read` scope. Depending on policy, the AS can **downscope or reject** the request. If the AS issues a token with a different scope than requested, the token response must indicate the actual granted scope per RFC 6749 Section 5.1.

| Request | AS registration/policy | Possible issued token | Conclusion |
| --- | --- | --- | --- |
| `pricing.quotes.read` | Read permitted | `pricing.quotes.read` | Valid, proceed to evaluate audience |
| `pricing.quotes.read pricing.quotes.write` | Read-only permitted | Read-only or request rejected | Write must not be treated as granted |
| `billing.refunds.approve` | Service not permitted | Rejected | No privilege escalation at token endpoint |
| Omitted `scope` | AS has default policy | Default scope or rejected | Never infer admin |
| `scope=inventory.read` with Pricing resource | AS checks resource fit | Usually rejected or policy-restricted | Never mix scopes arbitrarily across APIs |

### 6.1. What if the response omits the `scope` field?

RFC 6749 Section 5.1 lets the token response **omit `scope` when the granted scope matches the requested scope**, whereas if it differs, `scope` is required. That does not mean a client can rely on client-side request parameters to decide RS policy. The resource server must obtain scopes from the **verified access token** or introspection/trusted AS channel.

Clients should handle the AS's profile explicitly and inspect token responses, particularly when requested scopes are narrowed. **Never treat a missing `scope` as "full access."**

### 6.2. Default scopes are security decisions

If a request omits `scope`, per RFC 6749 Section 3.3, the AS must use a **predefined default** or **reject**. For Client Credentials, an overly broad default produces over-privileged access tokens whenever an OAuth library accidentally omits the parameter.

Design defaults to be:

- **As narrow as possible** or require explicit scope declarations per profile.
- **Per-client**, never a shared `admin` default across services.
- Backed by an explicit allowlist of resources and scopes requiring approval for changes.
- Covered by tests checking defaults to catch future misconfigurations.

## 7. Scope allowlists at the authorization server

Do not let clients pick arbitrary scope strings and receive them in tokens. The AS needs a **client-specific registration/policy**.

Example:

```yaml
# PSEUDOCONFIG, not syntax for any specific AS.
clients:
  shipping-quote-worker:
    grant_types: [client_credentials]
    authentication_method: private_key_jwt
    allowed_resources:
      - https://api.example.com/pricing
    allowed_scopes:
      - pricing.quotes.read
    default_scopes:
      - pricing.quotes.read
    access_token_max_ttl_seconds: 300
  invoice-exporter:
    grant_types: [client_credentials]
    authentication_method: tls_client_auth
    allowed_resources:
      - https://api.example.com/billing
    allowed_scopes:
      - billing.invoices.read
    default_scopes: []
    access_token_max_ttl_seconds: 600
```

**This YAML only illustrates a policy model**, not a real configuration. An AS may use a database, client registration store, or policy engine with a different schema.

### 7.1. Conditions the AS must enforce

1. Client is registered and allowed to use `grant_type=client_credentials`.
2. **Client authentication succeeds** using the registered credential and method.
3. Requested scope tokens are syntactically valid, in the **client allowlist**, and appropriate for the target resource.
4. Resource indicator/audience is permitted per registration and policy.
5. Client/account/workload is not locked, and credential/grant remains active.
6. Lifetime, token type, claim set, and sender constraints are computed per security policy.
7. Actually granted scope **must never exceed** grant/registration/policy limits.
8. Security/audit events are recorded without leaking client secrets or access tokens.

```text
function issueClientCredentialsToken(authenticatedClient, request):
    require request.grant_type == "client_credentials"
    require authenticatedClient.isValidAndAllowedForGrant()

    scopes = parseExactScopeTokens(request.scope)
    if request.scope is absent:
        scopes = configuredDefaultScopesOrReject(authenticatedClient)

    require scopes is permitted by clientAllowedScopes
    require resourceIsAllowedForClient(authenticatedClient, request.resource)
    require all scopes are valid for resolvedResource
    require currentClientPolicyAllowsRequestedOperationSet(scopes)

    accessToken = issueAccessToken(
        clientIdentity = authenticatedClient.id,
        audience = resolvedResource,
        scopes = narrowedOrEqualGrantedScopes,
        expiry = policyBasedShortExpiry
    )
    return tokenResponse(accessToken, grantedScopes)
```

This is **pseudocode explaining issuance boundaries**, not a complete AS implementation. Exact handling of requested vs granted scopes and error responses follows the OAuth specification and provider profile.

### 7.2. Do not use uncontrolled dynamic scope wildcards

Never issue every scope starting with `billing.` or `*` to a service merely because it sits "on the internal network." If wildcards are genuinely defined in a system, the AS/RS must enforce **clear semantics, review, auditing, and bounds**; avoid implicit wildcards becoming admin rights over all resources.

## 8. Audience and Resource Indicators: tokens must have a target

An access token granted `scope=read` without restricting the RS can be accepted by multiple APIs sharing the same scope interpretation. **Audience restriction** reduces token substitution and blast radius.

Example:

| OAuth client | Resource/audience | Scope | Permitted API |
| --- | --- | --- | --- |
| `shipping-quote-worker` | `https://api.example.com/pricing` | `pricing.quotes.read` | Pricing |
| `stock-auditor` | `https://api.example.com/inventory` | `inventory.items.read` | Inventory |
| `invoice-exporter` | `https://api.example.com/billing` | `billing.invoices.read` | Billing |

A token with `aud=pricing-api` must not be usable to call the Billing API even if:

- Both APIs share the same AS and JWKS signing keys.
- The token has a valid signature and is unexpired.
- The client authenticated using a strong private key.
- The token contains a similar-looking scope name like `read`.

### 8.1. RFC 8707 does not replace scope

The `resource` parameter lets a client specify its intended resource server when supported by the AS. Scope answers **what to do**; resource/audience answers **where**. Both must be combined with workload identity and data policies.

```text
resource = https://api.example.com/pricing
scope = pricing.quotes.read
```

The AS issues a token with the corresponding audience per profile; **the resource server verifies audience itself**. Never trust a caller-supplied `X-Target-Audience` header or `aud` query parameter when the resource server evaluates a token.

### 8.2. One service calling multiple APIs

When `order-orchestrator` calls Pricing and Billing, it should normally request **two narrow tokens**:

```text
Token P:
    aud = pricing-api
    scope = pricing.quotes.read

Token B:
    aud = billing-api
    scope = billing.invoices.create
```

Do not request `aud=[pricing-api,billing-api,inventory-api]` with all scopes absent a clear security justification. JWT allows array audiences per spec, yet the more RSs and scopes included, the more places a leaked copy can be abused.

## 9. JWT access tokens for Client Credentials

If the AS issues a JWT access token per profile (e.g., RFC 9068), an **illustrative** payload might look like:

```json
{
  "iss": "https://login.example.com",
  "sub": "shipping-quote-worker",
  "aud": "https://api.example.com/pricing",
  "client_id": "shipping-quote-worker",
  "scope": "pricing.quotes.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000300,
  "jti": "example-service-token-001"
}
```

These are **decoded claims, not a cryptographically verifiable signed JWT**. `sub` represents the client/workload in this example; never assume every AS or token profile defines `sub` identically. The RS must validate tokens against the issuer's trust contract.

### 9.1. RS must validate completely

1. **Token type/profile** for OAuth access tokens; reject OIDC ID tokens or refresh tokens as Bearer credentials.
2. **JWT/JWS signature** using keys from the configured issuer and allowlisted algorithms.
3. **`iss`** matches the trusted AS, **`aud`** contains the resource server's exact identifier.
4. **`exp`**, `nbf`, and lifetime/clock skew per policy; NumericDate is in seconds.
5. **`client_id`/`sub`** match profile semantics, establishing a trusted service identity.
6. **`scope`** contains the required operation permission, matched atomically.
7. **Tenant/data/object policy** protects the specific resource.
8. **Additional sender constraints/state** when required by the token/profile.

A validly signed JWT with `aud=shipping-api` must be rejected by the Pricing API. A JWT with `scope=pricing.quotes.read` still does not let a service read quotes for an unauthorized tenant.

### 9.2. Key rotation and never trusting key URLs inside tokens

When the AS uses JWKS, `kid` helps the RS find a key within the set **authorized by the issuer**. The RS must never fetch `jku`/`x5u` or URLs supplied by untrusted tokens, must reject `alg=none` in profiles requiring signatures, and must prevent key/algorithm confusion. When the AS rotates keys, the RS needs JWKS caching/refresh policies and compromise handling.

### 9.3. JWTs do not automatically enforce instant revocation

If an RS verifies JWTs strictly offline, revoking a client secret or deleting a refresh token **does not automatically block already-issued access tokens** before `exp`. For high-risk operations, consider short TTLs, `jti` denylists, client/account-state lookups, or opaque/introspection tokens per threat model. `jti` is only an ID; it **does not prevent replay on its own**.

## 10. Opaque access tokens and introspection

The AS may issue **opaque access tokens** for Client Credentials. The RS cannot derive scope/subject/audience from an opaque string directly, and can call OAuth 2.0 Token Introspection (RFC 7662) over HTTPS with appropriate RS authentication.

Example **illustrative response per AS contract**:

```json
{
  "active": true,
  "client_id": "shipping-quote-worker",
  "scope": "pricing.quotes.read",
  "aud": "https://api.example.com/pricing",
  "exp": 1795000300
}
```

The RS must:

- Verify responses come from a **trusted AS**, protecting authentication/transport and response schema.
- Accept the token only if `active` is literally boolean `true`.
- Verify **resource binding/audience**. RFC 7662 **does not mandate `aud` in every introspection response**; if absent, an AS contract binding the token to the trusted RS is required — never assume `active=true` suffices.
- Check **scope** and business policy; never treat HTTP 200 from introspection as a valid access token by itself.
- Handle timeouts/outages **fail closed**, except when using still-valid cached results per policy.

### 10.1. Opaque or JWT: does it change least privilege?

**The same least-privilege principles apply.** Self-contained JWTs enable fast offline RS verification but pose stale-claims/revocation challenges; opaque tokens let the AS reflect state via introspection yet add latency, AS dependency, and potential cache staleness. Token format **does not replace AS grant restrictions or RS object policies**.

## 11. Resource server must enforce scope and object policies

An RS protecting `GET /v1/prices/{sku}` cannot just check that a token signature is valid. Java-style pseudocode example:

```java
// PSEUDOCODE - illustrative class/method names and model.
HttpResponse getPrice(HttpRequest request, String sku) {
    VerifiedAccessToken token = tokenVerifier.verifyAccessToken(
        request.authorizationBearer(),
        "https://login.example.com",
        "https://api.example.com/pricing"
    );
    if (!token.isAccepted()) {
        return unauthorizedBearerInvalidToken();
    }
    if (!token.scopes().contains("pricing.quotes.read")) {
        return forbiddenInsufficientScope("pricing.quotes.read");
    }

    ProductPrice price = pricesRepository.find(sku);
    if (price == null) {
        return notFound();
    }

    if (!policy.canReadPrice(
            token.verifiedClientId(),
            price.tenantId(),
            price.customerClassification())) {
        return forbiddenOrNotFoundAccordingToPolicy();
    }
    return ok(price.onlyFieldsAllowedFor(token.verifiedClientId()));
}
```

**Never take `clientId` or `tenantId` from request bodies/headers as proof of authorization.** If a caller sends `X-Client-Id: admin-service`, the RS must ignore it or trust only an identity context authenticated by the gateway over an isolated channel.

### 11.1. Sufficient scope must still deny wrong tenants

`invoice-exporter` holds `billing.invoices.read` for tenant A. It calls `GET /invoices/9001` belonging to tenant B. Signature, audience, and scope all match. **The RS must still reject it** because tenant B's data is outside the service's permissions. Return 403 or 404 per disclosure policy.

### 11.2. Missing scope and HTTP errors

Per RFC 6750, typical cases are:

| Scenario | Typical response | Meaning |
| --- | --- | --- |
| Missing access token | `401 Unauthorized` + Bearer challenge | No credential provided |
| Invalid/expired/wrong issuer or audience token | `401` + `invalid_token` if appropriate | Credential not accepted |
| Valid token lacking `pricing.quotes.read` | `403` + `insufficient_scope` | Token lacks operation scope |
| Valid scope but tenant/owner disallowed | `403`/`404` per policy | No object-level permission |
| AS introspection unavailable | `503/5xx` or valid cache per policy | Infrastructure error, **do not fail open** |

Do not assume every 403 means missing scope. Distinguish **token permissions** from **resource-specific decisions**.

## 12. Separate workload identities instead of one "super client"

Many teams issue one shared `integration-service` for:

- Inventory sync jobs.
- Order reading services.
- Invoice generation workers.
- Monitoring systems.

Then every component shares the same `client_id`, shared secret, and `admin` scope. If one container is compromised, the attacker gains full access. Meanwhile, audits cannot distinguish which workload did what.

### 12.1. Separated design

| Workload | OAuth client | Audience | Minimal scope |
| --- | --- | --- | --- |
| SKU sync | `inventory-sync` | Inventory | `inventory.items.read` |
| Price quote lookup | `shipping-quote-worker` | Pricing | `pricing.quotes.read` |
| Invoice export | `invoice-exporter` | Billing | `billing.invoices.read` |
| Metrics push | `metrics-agent` | Metrics | `metrics.write` |
| Policy-based order cancellation | `cancellation-service` | Orders | `orders.cancel.request` |

Each workload has its own credentials, registration, access tokens, and audit trail. This shrinks the **blast radius** and allows revoking a single affected service during an incident.

### 12.2. Separate by environment

Never reuse the same client secret/workload identity across **development, staging, and production**. If staging is compromised, an attacker must not be able to obtain production tokens or call production resource APIs. ASs, audiences, scopes, trust policies, and keys must be separated per your threat model.

### 12.3. Separate by tenant when needed

If a service is authorized for multiple tenants, evaluate:

- A service identity with explicit entitlements for permitted tenants.
- Tokens bound to resource/tenant per profile if supported by the AS and meaningfully reducing risk.
- RS always enforcing tenant/object policies from trusted metadata.
- Mechanisms to revoke/narrow permissions per tenant when a customer contract ends.

**A client-supplied `tenant_id` in the request is never a grant**. Even a `tenant_id` claim inside a JWT must be a verified claim from a trusted issuer with policies governing permission changes.

## 13. Do not use Client Credentials to fake user delegation

A service `order-orchestrator` receives a request from user A and calls the Billing API to issue a refund. If it uses Client Credentials with `billing.refunds.approve` and injects `X-User-Id: A`, Billing might allow a refund **without user permission/consent**. This poses a **confused deputy** or privilege escalation risk.

### 13.1. Separate service operations from user operations

| Business task | Required identity | Architectural choice |
| --- | --- | --- |
| Batch catalog sync under system authority | Workload | Client Credentials with narrow read/write scopes |
| User viewing their own orders | User-delegated | Authorization Code/PKCE or appropriate user grant model |
| Service calling API B on behalf of a user | Service + user context | AS-supported token exchange/on-behalf-of with RS delegation checks |
| Service automatically updating delivery status | Restricted workload | Client Credentials with `orders.delivery.confirm` scope and data policies |
| Refund requiring human approval | Workload + approver/step-up | Dedicated policy, approval/audit, not merely an admin scope |

### 13.2. Token exchange and downstream audiences

RFC 8693 describes OAuth Token Exchange so an AS can issue a new token for a downstream resource under permitted conditions. When a service receives an access token with `aud=orders-api` and must call the Billing API:

- **Never forward the raw bearer token** across wrong audiences.
- **Never edit `aud` inside the JWT**; the signature will break.
- Obtain a token matching the downstream resource/actor/policy from the AS if supported.
- Billing RS verifies issuer, audience, scope, and **object permissions**, including actor/delegation per contract.

**Token exchange must not automatically grant broader permissions than the source token or policy allows**; the AS must evaluate delegation semantics to avoid turning a privileged service into a "bypass" for weak callers.

## 14. Client authentication differs from access token scope

**Client authentication** proves at the token endpoint that the client holds its registered credential. **Scope** defines what permissions the AS grants inside the access token. A strong client authentication mechanism **does not automatically unlock all scopes**.

| Method | What is it for? | Risks to control |
| --- | --- | --- |
| `client_secret_basic` | Authenticate client with shared secret via Basic over HTTPS | Secrets in configs/logs, shared blast radius |
| `private_key_jwt` | Client signs assertion with private key; AS verifies per registration | Key rotation, `aud`/`iss`/`sub`, expiry, replay |
| mTLS client authentication | Client presents certificate/private key at TLS layer | Certificate issuance, rotation, proxy termination, trust |
| Workload identity federation | Uses platform identity trusted by AS per contract | Trust mapping, claim validation, short-lived credentials |

### 14.1. Why not store a client secret in public apps?

Client Credentials is intended for **confidential clients** capable of authenticating to the AS. Embedding a fixed secret in an **SPA or mobile binary** lets users/attackers extract it and request tokens with the full application's privileges. While `client_id` is not secret, knowing a client ID **does not prove client identity**.

Even when a backend uses a secret manager, KMS/HSM, or mTLS, it still needs scope and resource limits per registration. **Strong keys do not cure over-privileged tokens**.

### 14.2. Key compromise differs from a bearer token leak

- If an attacker steals only a **bearer access token**, they can call the valid audience/scope until the token expires or is revoked.
- If they steal a **client secret/private key**, they can **request new tokens** per registration until the AS disables the credential, subject to bindings/policies.
- With RCE on the workload, an attacker can invoke client authentication and tokens right inside the runtime even if the private key is non-exportable.

Therefore enforce **workload isolation, egress controls, key rotation, auditing, short-lived tokens, and least privilege**.

## 15. Java service: requesting and caching narrow-scope access tokens

For Java backends, use vetted OAuth client libraries. The following is **Java-style pseudocode** demonstrating token selection policy; never hand-roll cryptography:

```java
// PSEUDOCODE: hypothetical APIs illustrating logic, not a specific library.
final class PricingTokenProvider {
    private final OAuthClient oauth;
    private final SecureTokenCache cache;

    AccessToken forPricingRead() {
        TokenRequest request = TokenRequest.clientCredentials()
            .issuer("https://login.example.com")
            .resource("https://api.example.com/pricing")
            .scope("pricing.quotes.read")
            .clientAuthentication(WorkloadIdentity.current())
            .build();

        TokenCacheKey key = TokenCacheKey.from(
            request.issuer(),
            request.authenticatedClientId(),
            request.resource(),
            request.scope(),
            request.senderBindingIdIfAny()
        );

        return cache.singleFlightGetOrAcquire(key, () -> {
            TokenResponse response = oauth.requestToken(request);
            validateTokenResponseTypeAndGrantedScope(response);
            // Reject tokens issued with broader scope/audience than policy permits.
            return AccessToken.fromResponse(response);
        });
    }
}
```

Design highlights:

1. **Scope/resource fixed by business logic**, never copied directly from user requests.
2. **Workload authentication credentials** loaded from trusted environment/secret managers.
3. **Full-dimension cache key:** issuer, client identity, resource/audience, granted/requested scope, and sender-binding when present.
4. **Refresh ahead of expiry** via a new Client Credentials request, rather than endlessly retrying 401 tokens.
5. **Never self-escalate scope when the API returns 403**. New permissions require reviewed policy/registration updates.
6. **Never log access tokens or client credentials**.

### 15.1. Why is caching solely by `client_id` wrong?

Suppose one service calls Inventory and Billing:

```text
BAD CACHE:
  key = client_id
  value = token_for_inventory

GOOD CACHE:
  key = (issuer, client_id, audience, granted_scope_set, sender_binding)
  value = token_for_specific_resource
```

With a shared key, the client can accidentally send the **Inventory token** to Billing. A compliant Billing RS rejects the wrong audience, yet this still causes outages and creates vulnerabilities if downstream audience validation is lax.

### 15.2. Scope is a set, not an order-dependent string

When caching by scope, treat scope tokens as an **explicit semantic set** per profile rather than treating `"a b"` differently from `"b a"` if policy defines them identically. However, **never merge** a broad-scope token with a narrow-scope token, as that silently escalates privileges. Cache keys must reflect **actual granted permissions**, not just raw request strings.

### 15.3. Cache expiry and concurrency

If a token has `expires_in=300`, configure a renewal margin accounting for clock skew and network latency. When dozens of threads need a fresh token concurrently, use **single-flight** to prevent request spikes at the AS. Never let a request lacking a valid token "temporarily borrow" a wrong-audience or expired token for availability.

## 16. Client Credentials typically does not issue refresh tokens

RFC 6749 Section 4.4.3 states that Client Credentials responses **SHOULD NOT** include a refresh token. Because the client already possesses credentials to authenticate to the AS, it can request a **new access token** whenever the old one expires:

```mermaid
sequenceDiagram
    participant S as Service
    participant AS as Authorization server
    participant API as Resource server
    S->>AS: client_credentials + client authentication + narrow scope
    AS-->>S: Access token AT1, TTL per policy
    S->>API: AT1 to target API
    Note over S,AS: AT1 nearing expiration
    S->>AS: client_credentials + client authentication + narrow scope
    AS-->>S: Access token AT2, scope/resource per current policy
    S->>API: AT2 to target API
```

**Do not claim refresh tokens are "forbidden" in every scenario**; `SHOULD NOT` is a standard recommendation, not `MUST NOT`. Yet for typical workloads, issuing extra refresh tokens expands long-lived secret surfaces and complexity with no clear benefit.

### 16.1. Never reuse a client secret as a refresh token

Client secrets/private keys are **client authentication credentials**, not refresh tokens. An OAuth refresh token, when present, is used with `grant_type=refresh_token` per policy; never send a client secret in `Authorization: Bearer` to a resource API.

### 16.2. Do not abuse long-lived access tokens to avoid re-issuance

If AS outages or client auth costs are concerns, never solve them with multi-day `admin` tokens. Instead, analyze AS availability, safe token caching, appropriate TTLs, bounded retries/backoff, and workload identity. **Minimal scope + narrow audience + short TTL** mitigate risk even when tokens must reside in memory temporarily.

## 17. Token storage and secret boundaries in services

A backend handles at least **two distinct secret classes**:

1. **Client credential:** client secret, private key, or workload credential for the AS to mint new tokens.
2. **Access token:** credential presented to resource servers, usually shorter-lived yet still sensitive.

| Location/mechanism | Used for | Considerations |
| --- | --- | --- |
| KMS/HSM/secret manager | Keys and client auth secrets | Access controls, decrypt/signing audits, rotation |
| Workload identity/federation | Short-lived credentials proving service identity | Token exchange/identity trust, fewer static secrets |
| Process memory/token cache | Short-lived access tokens | Memory dumps, concurrency, never log |
| Shared encrypted cache if needed | Access tokens across multiple instances | Isolation by client/resource/tenant, TTL, key management |
| Config files/environment variables | Possible secret injection vehicles | Process inspection, backups, logs, image leakage |
| Logs/metrics/tracing/URLs | **Never for storing tokens** | Redaction, retention, incident response |

### 17.1. Environment variables are not automatically "secure storage"

Environment variables are convenient yet can leak through process diagnostics, crash reports, container debugging, deployment inspection, or logs. For high-value keys/secrets, prefer secure secret delivery, service identity, proper file permissions/mounts, or KMS/HSM crypto APIs. **Never commit secrets to repositories**.

### 17.2. Even a token leaked in APM can cause harm

HTTP access logs, tracing instrumentation, and exception middleware can capture `Authorization` headers automatically. Redact tokens at gateways/SDKs, harden CI/CD pipelines, and store only safe metadata like request IDs, verified client IDs, audiences, policy-permitted scopes, and allow/deny outcomes.

**Never use a plain hash of an access token as a public log ID if data correlation or low-entropy token attacks are risks**. If internal fingerprinting is needed, use a protected HMAC/ID scheme.

## 18. Revocation, TTL, and changing permissions

**Least privilege is an ongoing state to maintain**, not just a decision at issuance time. Services change duties, lose tenant access, get disabled, or suffer key compromises.

| Event | Appropriate behavior |
| --- | --- |
| Service stops using an API | Remove allowed resource/scope, revoke tokens/grants as needed |
| Service is disabled | AS refuses new tokens; RS handles existing tokens per TTL/revocation |
| Client secret/private key leaked | Rotate/revoke credential, review scope/audience, revoke at-risk tokens |
| Tenant terminates contract | RS/AS updates entitlements, blocks that tenant's data |
| Business role/permissions change | RS enforces current policy, never trusting stale tokens as absolute |
| Unexpired JWT access token | Offline RS may still accept until `exp` without denylist/session check |
| Revoked opaque token | Introspection can return `active=false`; caching delays enforcement |
| AS unavailable | Never widen permissions; fail closed when unable to verify |

### 18.1. Does removing a scope from registration immediately block issued tokens?

**Not necessarily.** Stopping the AS from issuing new tokens with `billing.refunds.create` does not expire old JWT access tokens before `exp`. If instant revocation is required, design denylists, introspection, policy lookups, or short TTLs. Crucially, define the **revocation latency budget** with stakeholders.

### 18.2. JWT vs opaque under rapidly changing policies

Offline JWTs reduce AS dependencies yet require a stale-permission strategy. Opaque introspection reflects current AS state yet adds network dependency and cache latency. Choosing a token format must consider **meeting revocation deadlines**, scale, and risk — not just performance.

## 19. Sender-constrained tokens and replay

Stolen `Bearer` access tokens can be presented at APIs with matching audience/scope. **DPoP** (RFC 9449) and **mTLS certificate-bound access tokens** (RFC 8705) can bind tokens to proof of possession of the client's key/certificate.

| Token usage | Credential sent to API | Additional RS checks |
| --- | --- | --- |
| Plain Bearer | `Authorization: Bearer <token>` | Token validation, scope, audience, policy |
| DPoP-bound | `Authorization: DPoP <token>` plus `DPoP: <signed-proof-jwt>` | Key binding, method/URI, `iat`, `jti`, `ath`, nonce/replay per profile |
| mTLS-bound | Usually `Authorization: Bearer <token>` over mTLS connection | Certificate thumbprint/binding and TLS verification context |

Sender constraints help **curb replay of copied tokens from other machines**, yet **cannot fully protect when an attacker executes code directly on the workload** and can sign proofs/call APIs legitimately.

### 19.1. Which services need sender constraints?

Consider them when:

- The service holds sensitive/high-value privileges.
- Tokens traverse multiple hops/proxies with leakage risk.
- The workload has solid key management.
- APIs/providers support verifying proofs/certs end-to-end.

Sender constraints **do not replace least privilege**. An mTLS-bound token with `billing.admin` still carries a massive blast radius if the service or key is compromised.

## 20. Threat model for three incident tiers

### Tier A — Attacker copies an access token

Leak sources: logs, APM, URLs, misconfigured network hops. With a bearer token, the attacker can call the API within scope/audience until expiry/revocation. **Mitigations:** short TTLs, narrow scopes and audiences, token redaction, anomaly detection, and sender binding when appropriate.

### Tier B — Attacker steals the client credential

The attacker can **mint new access tokens** under the client's registration, even after old tokens expire. **Mitigations:** separate identities, HSM/KMS, rotation/revocation, scope/resource limits, and call-pattern monitoring.

### Tier C — Attacker achieves RCE on the workload

The attacker can act within existing permissions, read tokens from RAM, or invoke signing APIs. **Mitigations:** runtime isolation, least-privilege service identities, separated credentials, egress allowlists, RS policies, workload attestation where applicable, logging/auditing, and incident response.

### 20.1. Blast-radius control table

| Axis | High-risk design | Risk-reducing design |
| --- | --- | --- |
| **Scope** | `admin` for all operations | `pricing.quotes.read` |
| **Audience** | One token for all APIs | Dedicated token for Pricing |
| **Subject** | One shared system-wide OAuth client | Dedicated client identity per workload |
| **Tenant** | Read all tenants | Tenant entitlements enforced by RS |
| **TTL** | Multi-day without revocation | Appropriately short with revocation plan |
| **Key** | Shared secret inside image | Protected identity/explicit rotation |
| **Token usage** | Unmonitored bearer | Monitoring, sender constraints when needed |
| **Logging** | Dumping request headers | Redaction and audit metadata |

## 21. Governance: who can add or change service scopes?

Least privilege collapses if any developer can add `admin` scopes directly in production without review. Effective governance requires:

1. **Scope catalogue:** defines scopes, APIs, endpoints/actions, owners, sensitivity tiers, and testing requirements.
2. **Client registration owners:** every workload has an accountable team and an approved list of scopes/resources.
3. **Change approvals:** adding scopes requires business justification, risk review, test plans, and provisioning via IaC/policy workflows.
4. **Separation of duties:** permission to create a client does not automatically grant permission to approve `billing.refunds.approve`.
5. **Expiry/reviews:** temporary scopes, retired integrations, and unused clients must be reviewed periodically.
6. **Observability:** measure actually used scopes at the action/API level without exposing tokens.
7. **Deprovisioning:** strip credentials/scopes, revoke tokens/grants, and update RS entitlements when a service retires.

### 21.1. Illustrative scope request record

```yaml
# PSEUDOCONFIG review record - not an OAuth specification.
service: invoice-exporter
business_purpose: Scheduled invoice export
oauth_client_id: invoice-exporter-prod
resource: https://api.example.com/billing
requested_scopes:
  - billing.invoices.read
forbidden_actions:
  - billing.invoices.update
  - billing.refunds.create
tenant_entitlements:
  - tenant-a
client_authentication: private_key_jwt
token_ttl_max_seconds: 600
review_owner: billing-security-team
review_event: scope-or-tenant-change
```

This record explains **why a service needs a scope**, who reviewed it, and data bounds; however, the RS must apply **real enforcement**, not merely read YAML and assume requests are safe.

### 21.2. Metrics to detect excessive permissions

Track:

- Count of clients holding `admin`/wildcard scopes.
- Clients holding more than one resource audience.
- Scopes issued in tokens yet unused at the RS over extended periods.
- Abnormal spikes in 403 `insufficient_scope`.
- Cross-tenant request patterns, sensitive endpoint accesses, new egress destinations.
- AS access-token issue rates, client authentication failures, revoked clients still calling.

A scope unused for one week is not always redundant; quarterly jobs can be legitimate. Use metrics to trigger **reviews**, rather than blindly auto-revoking and breaking jobs.

## 22. Case study 1: shipping prices only need read access

**Context:** `shipping-quote-worker` receives an order and queries price tables from the Pricing API. The team plans to grant `pricing.admin` because "the SDK is easy to wire up."

**Least-privilege design:**

1. Register a dedicated client authenticated via workload identity/protected private key.
2. Grant only `pricing.quotes.read` for the Pricing resource.
3. Short access token TTL, cached by client+resource+scope.
4. Pricing RS checks the token and **ensures it only returns price tables for permitted customers/tenants**.
5. The worker must not send the token to Billing/Inventory or log the token.

**If the token leaks:** an attacker can still read price ranges allowed by the token and RS policy, yet cannot use it to **modify price tables** or **approve refunds** if the AS/RS properly check scope/audience. **Data-read exposure remains**, requiring TTL and telemetry management.

## 23. Case study 2: a service abused as a confused deputy

**Context:** `order-orchestrator` holds Client Credentials scope `billing.refunds.approve`. An internal API accepts a request from an unprivileged user and calls Billing to issue a refund.

**Flaw:** The orchestrator lets the caller supply `userId`, `tenantId`, and `refundAmount`, then uses its admin service token to approve without checking permissions or limits. Even though the OAuth token is valid, **the original caller is unauthorized**.

**Safer design:**

- Separate `billing.refunds.request` from `billing.refunds.approve`.
- Orchestrator verifies caller, tenant, order ownership, and business policy before invoking service credentials.
- For approvals on behalf of a user, use AS-supported delegated context/token exchange when needed, checking actor/user at Billing RS.
- Enforce approvals/audits, idempotency keys, and policy limits.
- Reserve service credentials strictly for explicitly authorized background tasks.

**Lesson:** Narrow service scopes mitigate risk, yet **do not replace authorizing the original caller** or enforcing business approvals.

## 24. Case study 3: token cache mixing audiences/tenants

**Context:** `analytics-worker` uses a cache keyed solely by `client_id`. The worker acquires a token with `aud=warehouse-api` and `warehouse.read`, then needs to call Billing.

**Technical bug:** The cache hands the Warehouse token to Billing. If Billing checks audience, requests fail 401; if Billing checks only the signature, token substitution leaks data. If the cache also shares tokens across tenants, cross-tenant access can occur.

**Fix:**

1. Key the cache by issuer/client/resource/scope/sender-binding and tenant when tokens/entitlements are tenant-bound.
2. RS checks dedicated audience and owner/tenant policies.
3. Cap cache TTL and purge tokens when scopes/entitlements change.
4. Negative tests asserting wrong tokens receive 401/403 without "falling back" to a broad token.

## 25. Case study 4: service credential leaks, token scope stays narrow

**Context:** A developer accidentally commits `metrics-agent`'s client secret. The AS registration only permits `metrics.write` for the Metrics API.

**Impact:** An attacker can mint new tokens and inject fake metrics within policy bounds; they cannot read Billing if resource/scope bindings hold. Although the blast radius is smaller than an admin token, the incident still demands response.

**Response:**

1. Disable and rotate the client credential; review unexpired access tokens.
2. Inspect token issuance history and request anomalies.
3. Scrub the secret from accessible artifacts/logs rather than merely deleting the latest commit.
4. Enforce revocation/TTL targets.
5. Harden secret delivery and monitoring to prevent recurrence.

**Lesson:** Least privilege bounds damage; **it does not make a leaked credential harmless**.

## 26. Least-privilege service scope test matrix

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Valid Client Credentials request with allowlisted scope | AS issues token per policy, scope does not exceed request/permissions |
| 2 | Client requests `billing.refunds.approve` outside allowlist | AS rejects or narrows, never grants out-of-policy permissions |
| 3 | Client omits `scope` | AS applies narrow default or rejects |
| 4 | Different scope casing | AS/RS do not normalize into identical permissions |
| 5 | Similar scope `orders.read.all` | RS does not substring-match as `orders.read` |
| 6 | Client requests scope belonging to another resource | AS rejects/restricts per resource policy |
| 7 | Wrong client auth secret | AS issues no token |
| 8 | Client uses unregistered grant type | AS rejects |
| 9 | Client B uses Client A's credential/token unauthorized | AS/RS reject per identity/binding |
| 10 | JWT access token wrong `iss` | RS rejects |
| 11 | JWT bad signature or `alg=none` | RS rejects |
| 12 | JWT wrong `aud` with same issuer/JWKS | RS rejects |
| 13 | OIDC ID token sent as Bearer to API | RS rejects wrong token type/audience |
| 14 | Refresh token sent to API | RS rejects |
| 15 | Expired JWT or future `nbf` | RS rejects per time policy |
| 16 | Opaque introspection HTTP 200, `active=false` | RS rejects |
| 17 | Opaque `active=true` lacking trusted resource binding | RS does not auto-allow |
| 18 | Introspection outage | Fail closed or valid cached result per policy |
| 19 | Valid audience but missing endpoint scope | 403/`insufficient_scope` |
| 20 | Token has scope but resource belongs to another tenant | RS blocks 403/404 |
| 21 | Low-privilege user caller, strong service token | No confused deputy; checks original caller/delegation |
| 22 | Worker reads Pricing token and sends to Billing | Billing rejects wrong audience |
| 23 | Cache returns token for different tenant/resource | Not used, proper isolation |
| 24 | Wildcard scope accidentally added to registration | Caught by IaC/policy review/tests |
| 25 | Token response grants fewer scopes than requested | Client/RS apply granted scope only |
| 26 | Locked service registration requests new token | AS rejects |
| 27 | Issued JWT still unexpired after client revocation | Matches TTL/denylist/revocation budget |
| 28 | Revoked opaque token while introspection cache stale | Delay within committed bounds |
| 29 | DPoP-bound token missing proof/wrong `ath` | RS rejects |
| 30 | mTLS-bound token missing matching certificate | RS rejects |
| 31 | Token written to access logs or traces | Caught/blocked by redaction and tests |
| 32 | Client secret/private key leaked | Rotation/revocation, audits, and scope limits hold |
| 33 | Two threads concurrently request token for same resource | Single-flight/cache prevents request storm |
| 34 | AS timeout and client lacks valid token | Never falls back to over-privileged or expired token |
| 35 | Service with `orders.status.read` attempts deleting order | RS rejects |
| 36 | Tenant entitlement removed while JWT unexpired | RS enforces current policy per security requirement |

**Combine** unit tests for policy allowlists, integration tests with AS/RS, gateway/mesh authorization tests, failure injection for cache/outages, and security tests for token theft, confused deputy, and cross-tenant access. A token-fetch returning HTTP 200 **does not prove least privilege is enforced**.

## 27. Production checklist: constraining service scope

1. **Does every workload have its own identity?** Avoid shared clients with `admin` permissions and shared secrets across apps.
2. **Which actions does the service truly need?** Clear per-API/action scopes without open-ended wildcards?
3. **Does the AS enforce allowlists?** Clients cannot request scopes/resources outside registration and policy.
4. **Are default scopes safe?** If the client omits `scope`, the AS does not grant unexpected broad permissions.
5. **Is audience explicit?** Tokens are issued for the target API, never reused between Pricing/Orders/Billing.
6. **Is client authentication strong?** Secret manager, private-key JWT, mTLS, or appropriate workload identity and key rotation?
7. **Is token TTL sensible?** Reasonably short access tokens with an outage/backoff plan, not multi-day `exp` just for caching.
8. **Is a refresh token needed?** Client Credentials typically requests new ATs via client authentication; avoid unnecessary long-lived RTs.
9. **Does the RS validate tokens properly?** JWT signature/issuer/audience/type/expiry/scope or opaque introspection/resource binding?
10. **Are object policies enforced?** A service with the right scope still cannot read/write unauthorized tenants or records.
11. **Are user-delegated actions separated?** Never impersonate users with Client Credentials and untrusted `X-User-Id` headers.
12. **Do downstream tokens match audiences?** Token exchange/delegation or valid Client Credentials for distinct RSs.
13. **Is caching safe?** Keyed by issuer/client/audience/scope/binding, TTL, and concurrency; never shared across contexts.
14. **Are secrets/tokens protected?** TLS, log redaction, short-term token storage, KMS/HSM, workload identity, and backup controls.
15. **Is revocation realistic?** Understand offline JWT/opaque cache behavior, adding TTL/denylists/introspection when needed.
16. **Is replay risk assessed?** Consider DPoP/mTLS if the service holds high privilege and infrastructure supports it.
17. **Scope governance?** Owners, change reviews, expiry, deprovisioning, metrics, and audits in place?
18. **Enough negative tests?** Wrong issuer/aud/scope/tenant, locked clients, credential leaks, AS outages, confused deputy, and logs?

**Conclusion:** **Least privilege service scope in Client Credentials is designing the minimum set of permissions for each workload, not merely picking a memorable scope name.** The authorization server must authenticate the exact client and bind tokens to **permitted scopes and audiences**, while the resource server must verify the access token and enforce **tenant/object/business authorization**. Client Credentials does not represent a user by default; a privileged service must not act as a bypass for weak callers. Short-lived access tokens, context-keyed token caches, credential management, revocation, sender constraints, and audits limit damage when a token or workload is compromised.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 3.3 Scope, Section 4.4 Client Credentials, Section 5 token responses, and Section 2.3 client authentication.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): least privilege, access token protection, sender-constrained tokens, and current OAuth risks.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, restricting access token audiences.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, `Authorization` header, HTTP errors, and token disclosure.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token type, issuer, audience, `scope`, `client_id`, and RS validation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and time-based validity.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token type separation, issuer/audience/algorithm validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque access token status, scope, and metadata from AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and revocation limits.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and sender binding.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): `private_key_jwt`/client assertions per profile.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs, token sender constraints, and replay reduction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange/delegation when services need downstream tokens.
- [OWASP API Security Top 10 — API1: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): checking permissions at the data object level.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): access-token protection, client authentication, and OAuth deployment security.
