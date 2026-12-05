# Per-API Scopes

When a system has multiple **Resource Servers** (RS) such as **Orders API**, **Billing API**, **Inventory API**, and **Admin API**, an opaque access token should not be treated as a master key that opens every service. Each API needs to publish **its own scopes corresponding to operational permissions**, verify **audience/resource binding**, trust introspection metadata only from a trusted **Authorization Server** (AS), and enforce **object/tenant-level permissions** in business logic.

The lesson **“Per-API Scopes”** is in the chapter **“Multiple Resource Servers”** of the module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. The module aims to understand opaque access tokens in OAuth 2.0, distinguish them from JWTs, verify them via introspection, and manage scopes, audience, expiration, revocation, caching, and fault tolerance. The focus of this lesson is **designing authorization boundaries between APIs**, from when the AS issues a token, the RS introspects and checks scopes, to when one service calls another.

> **Rule number one:** **Scope and audience answer two different questions**. `scope=orders:read` states that the token was granted an operational permission with that name; `aud=orders-api` states that the token is intended for the Orders API. A token for Billing **does not become a valid Orders token** just because it contains the string `orders:read`. Conversely, a token with the Orders audience but without the required scope still **must not** read orders.

The examples use OAuth 2.0, RFC 7662 introspection, and Spring Security Servlet Resource Server. **The `iss`, `aud`, and `tenant_id` fields in the introspection response depend on the AS–RS contract; RFC 7662 does not require every AS to return all of those fields.** A system that requires audience must configure the AS to provide appropriate information or ensure RS-exclusivity through another specified introspection/trust mechanism. When there is insufficient evidence, **fail closed**—do not “skip audience just to make it work”.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `scope`, `audience`, `issuer`, `client_id`, `subject`, and data-level permissions.
2. Design **independent scope sets for each API** following the principle of least privilege.
3. Describe how the Authorization Server restricts scopes by client, consent/grant, resource, and policy.
4. Understand RFC 8707 **Resource Indicators** and cases where the AS issues tokens with a specific audience.
5. Understand why RFC 7662 `active:true` **is not sufficient on its own** if the RS does not verify audience/scope in the right trust context.
6. Configure Spring Security `hasAuthority("SCOPE_...")` for Orders/Billing instead of lumping every API into `authenticated()`.
7. Wrap `OpaqueTokenIntrospector` to check audience from trusted metadata without issuing a principal when data is missing or invalid.
8. Design gateways, BFFs, and service-to-service calls so they do not forward tokens to the wrong API.
9. Partition the introspection cache by AS/RS/audience/policy, and maintain expiration/revocation SLOs.
10. Test cross-API replay, scope confusion, multi-tenant/ACL, token exchange, outages, and configuration drift.

## 2. Real-World Problem: One AS, Multiple Resource Servers

Suppose an organization has the following APIs:

| Resource Server | Primary Data | Logical Audience | Initial Scopes |
|---|---|---|---|
| Orders API | Orders | `orders-api` | `orders:read`, `orders:write` |
| Billing API | Invoices/payments | `billing-api` | `billing:read`, `billing:charge` |
| Inventory API | Inventory | `inventory-api` | `inventory:read`, `inventory:adjust` |
| Admin API | System administration | `admin-api` | `admin:audit`, `admin:users:manage` |

The names `orders-api` and the scopes above are **system-defined contract examples**, not mandatory OAuth values. In practice, the audience can be a URI (`https://api.example.com/orders`) or an identifier agreed upon with the AS. What matters is that **the AS and RS agree on the exact representation/matching rules**.

### What happens if you only check whether a token is “logged in”?

Suppose the Billing API has the rule:

```java
.anyRequest().authenticated()
```

If it accepts every active token from the same AS, a token intended only for Orders can be used to call Billing. **Successful authentication does not prove authorization for the right resource.**

### A Better Design

```text
Access token T:
  issuer   = trusted AS
  audience = orders-api
  scope    = orders:read

GET /orders/42:
  audience check PASS, scope PASS, Order ACL required

GET /billing/invoices/42:
  audience check FAIL before business handler
  even if token contains another overlapping scope string
```

## 3. Four Authorization Boundaries That Must Be Evaluated Independently

```mermaid
flowchart TD
    C["Client sends opaque Bearer token T"] --> R["Resource Server receives T"]
    R --> A["Introspection with trusted Authorization Server"]
    A --> V{"Verified active and metadata valid?"}
    V -- "No / unknown" --> X["DENY / fail closed"]
    V -- "Yes" --> I{"Issuer / AS trust domain correct?"}
    I -- "No" --> X
    I -- "Yes" --> U{"Audience belongs to this API?"}
    U -- "No" --> X
    U -- "Yes" --> S{"Required API scope present?"}
    S -- "No" --> Y["DENY insufficient permission"]
    S -- "Yes" --> D{"Tenant / object ACL permits?"}
    D -- "No" --> Y
    D -- "Yes" --> H["Execute protected handler"]
```

Four main layers:

1. **Trust/issuer**: was the token verified by an AS trusted by the RS, with the proper AS client authentication and profile?
2. **Resource binding/audience**: is the token intended for this RS?
3. **Action authorization/scope**: does the token have the read/write/adjust permission corresponding to the endpoint?
4. **Domain authorization/ACL**: is the subject/client permitted to operate on the specific **record, tenant, or account**?

**Do not substitute one layer for another**. An active token with the `orders:read` scope can still be denied when the Order belongs to another tenant.

## 4. What Is a Scope, Who Defines It, and Who Interprets It?

In OAuth 2.0, `scope` is a set of strings indicating the scope of permissions granted to an access token. **RFC 6749** defines the syntax of scope, while the specific meaning of each value is defined by the AS and the resource ecosystem.

For example:

```text
orders:read
orders:write
billing:read
billing:charge
inventory:read
inventory:adjust
```

### Key Takeaways

- `orders:read` **is not a global standard**. It is a scope named by the organization.
- A generic `read` easily collides in meaning across APIs; **namespacing** makes it clearer for readers and configurations.
- Spring Security by default can convert a scope into `GrantedAuthority("SCOPE_orders:read")`.
- A scope **is not a URL path**; you must map endpoint/action → required authorities.
- A scope **does not by itself state** that a user is the owner of a resource.
- A scope is **a grant boundary**, not a requirement that every request carrying a token must be allowed.
- The AS may issue fewer scopes than the client requested.
- Scopes can also be attached to machine-to-machine clients, without necessarily involving end-user consent.

### Do Not Design Scopes Like This

```text
read
write
admin
all
api
user
full_access
```

These names easily lead to overly broad permissions when multiple RSs share an AS. If generic scopes are still used by policy, you must ensure **audience binding and separate mapping**, along with unambiguous documentation.

## 5. How Does Audience Differ from Scope?

| Property | Scope | Audience |
|---|---|---|
| Question | What kind of action is the caller allowed to perform? | Which resource is the token intended for? |
| Example | `orders:read` | `orders-api` |
| Definition | Ecosystem authorization semantics | AS–RS resource identifier contract |
| Can it have multiple values? | Yes | Yes, depending on profile/AS |
| Mapped by Spring to `SCOPE_`? | Usually yes | **Not automatically an authorization rule** |
| Replaces object ACL? | No | No |
| Prevents using an Orders token at Billing? | Insufficient without audience | Yes, when the RS enforces it accurately |
| Needs validation from a trusted AS? | Yes | Yes |

**Do not treat a scope prefix as an audience check.** A token with `scope="orders:read billing:read"` but `aud="orders-api"` **must not** be used at Billing, unless the system has additional valid evidence/contract for the Billing audience.

### One Token with Multiple Audiences?

An AS can issue a token with `aud=["orders-api","billing-api"]` under an approved profile. In that case, the token has a **wider blast radius**: if leaked at Orders, it can be taken to Billing if the Billing scope is also present. Prefer **narrow-audience tokens** whenever feasible; using multiple audiences must be a deliberate security decision.

## 6. `client_id` and `sub` Do Not Replace Audience

An introspection response may contain:

```json
{
  "active": true,
  "client_id": "web-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

- `client_id`: the client confirmed by the AS to have received the token, not where the token is permitted to be used.
- `sub`: subject identifier (may be a user, or per profile); not an audience by itself.
- `aud`: which resource(s) the token is intended for under the AS contract.
- `scope`: which action-type permissions are granted.

A BFF with `client_id=web-bff` can request **two different access tokens**, one for Orders and one for Billing. Sharing a client ID does not mean they should share an access token.

### Machine-to-Machine

A client credentials token may have `client_id=settlement-worker` and **no user `sub`**. The Billing API can still verify the audience and `billing:charge`, and then check the business policy for the workload. Do not arbitrarily assign `sub=client_id` to “fix null”.

## 7. RFC 7662 Introspection in a Multi-RS System

Each RS calls the introspection endpoint authorized by the AS, typically using the RS's own credentials:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders RS
    participant B as Billing RS
    participant A as Authorization Server
    C->>O: Bearer T_orders
    O->>A: introspect(T_orders), client=orders-rs
    A-->>O: active=true, aud=orders-api, scope=orders:read
    O-->>C: Authorized Orders response
    C->>B: Reuse Bearer T_orders
    B->>A: introspect(T_orders), client=billing-rs
    A-->>B: active=false OR active=true with aud=orders-api
    Note over B: Billing must reject in either case
    B-->>C: Protected request denied
```

**RFC 7662 `active` has context-dependent semantics**: an AS may return `active:false` to an RS that is not authorized to know about or use the token. Another AS may return `active:true` while providing `aud` for the RS to enforce itself. **Do not assume** that an AS always behaves in one single way, or that `active:true` automatically means the token is valid for every RS.

### Introspection Fields to Understand

| Field | Meaning | Notes |
|---|---|---|
| `active` | AS result indicating the token is active in context | Mandatory boolean field in a successful introspection response |
| `scope` | Space-separated scope values per RFC | Avoid wrong casts when libraries normalize |
| `client_id` | Client confirmed by the AS | Do not infer audience |
| `sub` | Subject | Do not assume email/user for every grant |
| `aud` | Intended audience | Optional field per RFC 7662; AS–RS need a contract |
| `iss` | Issuer | Optional field; if absent, the trust anchor must come from AS endpoint config |
| `exp` | Expiration timestamp | NumericDate epoch seconds on the wire |
| `nbf`, `iat` | Not-before/issued-at | Do not replace `exp`/cache TTL |
| `cnf` / extensions | Sender binding or other metadata | Trust only when supported by the AS profile and the RS verifies proof |

**Do not synthesize `active:true` from an error response, `HTTP 200` with malformed JSON schema, or an expired cache.**

## 8. Sample Introspection of an Orders Token

Request from the **Orders Resource Server** to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-authentication>
Content-Type: application/x-www-form-urlencoded

token=<opaque-orders-token>
```

Illustrative response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "web-bff",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

**Evaluation at Orders**:

- Are AS trust/credentials correct? Yes.
- Is `active` boolean true? Yes.
- Does `aud` contain `orders-api`? Yes.
- Is the token unexpired and unrevoked under policy? AS/RS validation and cache SLO.
- Does `scope` contain `orders:read`? Yes.
- Does the user have permission on the specific Order in tenant A? **Must be checked next**; it cannot be inferred from scope.

**Evaluation at Billing**: `aud` does not contain `billing-api`, so deny, **even if** the AS for some configuration returns `active:true`.

## 9. Designing a Scope Registry: Owners and Naming Convention

An ecosystem with multiple APIs should maintain a clear **scope registry**:

| Scope | API Owner | Permitted Meaning | Does Not Imply |
|---|---|---|---|
| `orders:read` | Orders team | Read orders permitted by ACL | Invoices/payment/card |
| `orders:write` | Orders team | Create/update orders per policy | User administration |
| `billing:read` | Billing team | Read billing records per ACL | Performing a charge |
| `billing:charge` | Payments team | Create charge requests per contract | Refunds/admin |
| `inventory:read` | Inventory team | Read permitted stock | Adjusting stock |
| `inventory:adjust` | Inventory team | Adjust stock per policy | Approving user roles |
| `admin:audit` | Security/Admin team | Read permitted audit records | Creating new admin privileges |

### Scope Contract Details to Record

1. Standard scope name, case sensitivity, version/purpose.
2. API owner and intended audience.
3. Client types allowed to request the scope.
4. User consent/approval requirements, if any.
5. List of endpoints/actions using the scope, with specific methods.
6. Distinction between coarse-grained scopes and domain/tenant ACLs.
7. Default scopes and ability to issue a subset.
8. Revoke/deprecate/migrate procedures.
9. Audit, security review, and test ownership.
10. Policy-as-code may be used for AS registration and RS authorization, without auto-generating broad grants.

**Namespacing is a naming convention, not a cryptographic boundary**: a real boundary requires AS issuance policy, audience binding, and RS enforcement.

## 10. Choosing Scope Granularity: Neither Too Broad Nor Too Fine

**Too broad**:

```text
api:all
orders:admin
system:write
```

Risk: when a token is leaked, an attacker can perform many types of operations.

**Too fine-grained**:

```text
orders:read:order-42:line-2:field-status
orders:read:order-43:line-5:field-price
...
```

Risk: scope explosion, difficult-to-manage grants/consents, and stale authorization when ownership changes.

### Recommended Layering

- **Scope**: type of action on an API/capability, e.g., `orders:read`.
- **Audience**: API receiving the token, e.g., `orders-api`.
- **Role/entitlement**: organizational job permissions (if any) from a trusted source.
- **Object ACL/ABAC**: record, tenant, owner, order status, data classification.
- **Risk approval**: special operations such as payment charge/refund require additional controls.

An API with few endpoints can use `orders:read` + `orders:write`. A Payments API should distinguish `billing:read`, `billing:charge`, and `billing:refund` because their risks differ. Design from the **threat model and business domain**, rather than picking the number of scopes based on trends.

## 11. Default Scopes and the Principle of Least Privilege

If an authorization request does not specify scopes, the AS may issue **default scopes** per AS policy. This does not mean the defaults must include all of the client's scopes.

### Bad Configuration

```yaml
# PSEUDOCODE policy anti-pattern
client: web-bff
allowed-scopes: [orders:read, orders:write, billing:charge]
default-scopes: [orders:read, orders:write, billing:charge]
```

A frontend that only intends to read Orders will accidentally receive a token with Billing charge if the AS issues broad scopes by default.

### Tighter Configuration

```yaml
# PSEUDOCODE AS policy, không phải YAML schema chuẩn của Spring.
clients:
  web-bff:
    allowed-audiences: [orders-api, billing-api]
    allowed-scopes:
      orders-api: [orders:read, orders:write]
      billing-api: [billing:read]
    default-scope-per-audience:
      orders-api: [orders:read]
      billing-api: [billing:read]
```

**This is only a semantic policy example**; each AS has different schemas/features. A client requesting a scope **does not guarantee** the AS grants it; the RS must check the **actually granted** scopes, not rely on the scopes the client requested.

## 12. AS Authorization Does Not Replace RS Controls

When a client requests:

```text
scope=orders:read billing:charge
resource=orders-api
```

The AS should determine which scopes are meaningful and permitted for the Orders audience. It may:

- Reject the invalid request.
- Issue a subset according to policy.
- Issue an Orders-audience token with `orders:read` without granting `billing:charge`.
- Return a standard/profile error if the request is inappropriate.

**There is no universal rule requiring every AS to automatically filter scopes by prefix**, because prefixes are a custom naming contract. Therefore, the RS must always validate **audience AND required scope**.

### Example Authorization Decision

```text
AS:
  authenticated client web-bff
  user approved Orders read
  resource request orders-api
  issues token T with aud=orders-api, scope=orders:read

Orders RS:
  verifies T via introspection
  checks aud, scope, issuer/tenant
  grants Orders read only if domain ACL permits

Billing RS:
  rejects T because aud!=billing-api
```

## 13. RFC 8707 Resource Indicators: Requesting a Token for the Right API

**RFC 8707** defines the **`resource`** parameter so clients can specify the target resource server, typically used at the authorization endpoint and token endpoint depending on AS profile/support.

**Illustrative** authorization request example (simplified URL, containing no secrets):

```http
GET /oauth2/authorize?response_type=code&client_id=web-bff&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcb&state=<random-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

**Note:** This request represents an **authorization-code + PKCE** workflow, with state/challenge placeholders; code exchange/redirect validation is mandatory per OAuth security BCP. `resource` is meaningful only if the AS supports it and the audience mapping contract is clear.

At the token endpoint, the AS may accept the corresponding `resource` when exchanging the authorization code or under a supported grant. **Do not assume that simply adding `resource` makes the AS enforce audience automatically**, or that a client can arbitrarily request any resource. The AS must apply client registration/grant/consent policies.

### Resource Identifier and Audience Value Are Not Always the Same String

`resource=https://api.example.com/orders` may be mapped by the AS to `aud=["orders-api"]` per contract. If the RS compares the exact URI while the AS returns a different identifier, the mapping must be aligned. Do not write:

```java
// RỦI RO: bỏ aud check vì "URL không giống literal".
return principal;
```

Use an audience verifier with a **trusted, configured** set of allowed identifiers.

## 14. Authorization Code Grant: One Client, Two Scopes May Require Two Access Tokens

A BFF needs to read Orders and then read Billing for the same user. A typically safer design:

```mermaid
flowchart LR
    U["User + BFF client"] --> AS["Trusted AS"]
    AS --> O["T_orders: aud orders-api, scope orders:read"]
    AS --> B["T_billing: aud billing-api, scope billing:read"]
    O --> ORS["Orders Resource Server"]
    B --> BRS["Billing Resource Server"]
    O -. "Must NOT reuse T_orders" .-> BRS
```

The AS may allow obtaining per-resource tokens via authorization code/refresh/token exchange depending on the profile. **Not every OAuth deployment supports multiple access tokens for a single grant by default**, so an explicit AS/client workflow must be designed.

### When Sharing a Multi-Audience Access Token

This may be reasonable in tightly coupled, reviewed systems. Considerations:

- Do the client and AS have an explicit policy for issuing multi-audience tokens?
- Are each API's scopes restricted?
- If a token leaks at one RS or in edge logs, can an attacker take it to the other RS?
- Does token revocation affect all APIs at the same time?
- Do the introspection cache and RS validation share the same semantics?
- Is there a sender-constrained token (mTLS/DPoP) to limit replay?

**Prefer narrow audiences by default** to reduce blast radius and keep responsibility boundaries clear.

## 15. Client Credentials Grant: Separate Scopes for Workloads and APIs

When the **Settlement Worker** service needs the Billing API, it can request a token using **client credentials** if the AS authorizes that client:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <settlement-worker-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Acharge&resource=https%3A%2F%2Fapi.example.com%2Fbilling
```

Illustrative response:

```json
{
  "access_token": "<opaque-token-for-billing>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "billing:charge"
}
```

The Resource Server **does not rely on the token endpoint response as self-reported by the client**. It must **introspect the raw token** or verify it via a trusted AS cache/policy, receiving the audience, scope, and client identity. `expires_in` is the lifetime advertised by the token endpoint to the client; when caching introspection, the RS uses `exp`/AS contract and remaining lifetime per RS policy.

### Granting Scopes by Client

The AS may define:

```yaml
# PSEUDOCODE AS registration policy.
clients:
  settlement-worker:
    grant-types: [client_credentials]
    audiences: [billing-api]
    scopes: [billing:charge, billing:read]
  inventory-worker:
    grant-types: [client_credentials]
    audiences: [inventory-api]
    scopes: [inventory:read, inventory:adjust]
```

**Do not let `inventory-worker` request `billing:charge`** just because it knows the scope name. The AS must verify client registration, grant, allowed resources, and scopes. The RS still verifies the granted permissions.

### Machine Tokens and User Identity

`client_credentials` usually does not carry an end-user `sub` in the delegated-user sense. Billing must identify the workload by `client_id` or subject per AS profile, checking the **client allowlist**, business tenant/account contract, idempotency, and transactions. The `billing:charge` scope **is not by itself permission to debit every account**.

## 16. Service-to-Service: When Orders Calls Billing, Which Token Should It Use?

A common flow:

```mermaid
sequenceDiagram
    autonumber
    participant U as User / BFF
    participant O as Orders API
    participant A as Authorization Server
    participant B as Billing API
    U->>O: Bearer T_orders (aud=orders-api)
    O->>A: Acquire Billing-scoped token (client credentials or token exchange)
    A-->>O: T_billing (aud=billing-api, scope=billing:read)
    O->>B: Bearer T_billing
    B->>A: Introspect T_billing as billing-rs
    A-->>B: active=true, aud=billing-api, scope=billing:read
    B->>B: Check Billing ACL and caller delegation
    B-->>O: Billing response
```

**Do not do this:**

```java
// RỦI RO: chuyển tiếp token dành cho Orders sang API Billing.
String incomingToken = request.getHeader("Authorization");
billingClient.getInvoice(incomingToken);
```

### Two Different Semantic Contexts

**Service identity:** The Orders backend calls Billing under the service's own authority, requesting a `billing:read` token via client credentials if allowed by the AS and business policy. Billing needs to know the request comes from the Orders service and restrict which invoices the service can view.

**Delegated user identity:** Orders wants to call Billing **on behalf of the user**. This requires a token exchange/delegation profile supported by the AS, the Billing audience, appropriate scopes, and caller/subject/tenant checks—not attaching a self-asserted `X-On-Behalf-Of: user-123` header to fabricate authority.

**Security must not be lowered** when moving from HTTP ingress to the internal network. An internal request is still a request to another resource.

## 17. OAuth 2.0 Token Exchange (RFC 8693) and Target Scopes

**RFC 8693** defines OAuth 2.0 Token Exchange. A system can use the current token (subject token) to ask the AS to issue a new token for Billing under a specific delegation policy.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<incoming-orders-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.com%2Fbilling&scope=billing%3Aread
```

This is an **illustrative request**: the AS must support the grant, resource indicators, client authentication, and delegation policy. A client **has no right** to receive a Billing token merely because it possesses an Orders token.

### AS Policies That Must Be Checked

1. Is the subject token active and from an allowed issuer/trust context?
2. Is the `orders-service` client permitted to perform token exchange?
3. Can the exchanged token represent a user or only a workload?
4. Is switching to the Billing audience permitted?
5. Is requesting `billing:read` permitted when the subject token only has `orders:read`?
6. Is additional consent/actor information or approval required?
7. Which tenants are allowed to call Billing?
8. How long does the new token live, and is its revocation linked to the subject token?
9. Does Billing introspection return sufficiently trusted actor/delegation context?
10. Is there an audit chain for cross-service transactions?

**The new scope is not implicitly a string-subset** of the old scope; the AS must have an explicit **permission-translation policy**. Do not treat token exchange as a way to “upgrade scopes by renaming”.

## 18. One Token, Multiple Audiences: Lateral Movement Risks

Suppose the AS issues:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders:read billing:read",
  "sub": "user-123",
  "exp": 1924992000
}
```

Both RSs may accept the token within their respective scopes. This **can be an approved design**, but requires checking:

- Does the client truly need to use the same credential for both APIs?
- Can a token leaked at one RS be replayed at the other RS?
- Is the same TTL/revocation behavior reasonable for both domains?
- Can it be replaced with two audience-specific tokens with acceptable overhead?
- Is the token sender-constrained?
- Are domain-specific scopes truly enforced at each API?
- Does the cache avoid using an entry validated at Orders to “vouch” for Billing while bypassing different policies?

### Scopes Cannot Compensate for Audience Blast Radius

Even when each API requires its own scope, an access token carrying both scopes still holds **permissions across two APIs**. When that token is leaked, risk can rise significantly. **Least privilege is a combination of narrow scope + narrow audience + short lifetime + sender binding + domain ACL**, not a single factor alone.

## 19. Overlapping Scope Names Across Systems

Suppose both Orders and Billing previously used a scope named `read`. A token:

```json
{"active":true,"scope":"read","aud":["orders-api","billing-api"]}
```

When each API uses `hasAuthority("SCOPE_read")`, the token can access both places if the audience also matches, even if the granter only intended “read Orders”.

### Separating Namespaces

```text
orders:read
billing:read
inventory:read
```

However, do not just rename them in the RS! AS registration, consent screens, default grants, clients, token exchange, tests, and policy docs **must change in sync**.

### Controlled Migration

- Define new scopes and ownership.
- Audit clients currently requesting `read`.
- Switch the AS to issue `orders:read` for Orders and `billing:read` for Billing.
- Update RS policies, adding integration tests for both new and old tokens.
- During the transition, legacy scopes may be temporarily supported **only when audience and client restrictions are strictly tightened**; set a deadline for removal.
- Do not keep `read OR orders:read` permanently across all APIs.
- Record deprecation metrics by client category without logging raw tokens.

**An overly broad legacy scope alias can defeat the entire goal of per-API authorization.**

## 20. From Granted Scope to `GrantedAuthority` in Spring Security

Spring Security Resource Server for opaque tokens typically takes the result from `OpaqueTokenIntrospector` and maps scopes into `GrantedAuthority` instances with the **`SCOPE_`** prefix.

For example, the AS returns:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "aud": ["orders-api"]
}
```

The Authentication may contain:

```text
SCOPE_orders:read
SCOPE_orders:write
[other framework/version-specific authorities]
```

In newer versions of Spring Security, there may be a **factor authority** such as `FACTOR_BEARER`; do not assume the authorities collection contains only two elements.

### Very Important Point

`hasAuthority("SCOPE_orders:read")` checks **the authority string produced by the converter**. It **does not automatically check** issuer/audience/expiration/tenant unless those checks were already performed in the introspector/validator/filter.

```java
// Chỉ có scope rule, chưa phải toàn bộ token validation:
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

**Do not use `hasRole("orders:read")`** when you want to check the default scope authority: `hasRole` checks the `ROLE_` prefix by default, which differs from `SCOPE_`.

## 21. Orders Resource Server: Spring Boot + Opaque Introspection

An **independently deployed** Orders service has its own AS credentials issued to **orders-rs**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_INTROSPECTION_SECRET}

security:
  resource:
    expected-audience: orders-api
```

Resource Server route rules:

```java
import static org.springframework.http.HttpMethod.*;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain security(
        HttpSecurity http,
        OpaqueTokenIntrospector ordersAudienceIntrospector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(ordersAudienceIntrospector)
                )
            )
            .build();
    }
}
```

**Specific imports and the introspector bean are implemented in the next section.** This is a security skeleton example; production must decide CSRF/CORS/session/Actuator and other HTTP methods. Do not add `.anyRequest().authenticated()` if every endpoint has specific permissions or a sensible deny fallback.

## 22. Billing Resource Server: Configured Against the Same AS, Different Permissions

The Billing API has its own **RS client credential** if the AS supports distinct introspection clients:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: billing-rs
          client-secret: ${BILLING_INTROSPECTION_SECRET}

security:
  resource:
    expected-audience: billing-api
```

Rules:

```java
@Bean
SecurityFilterChain billingSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector billingAudienceIntrospector
) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/invoices/**")
                .hasAuthority("SCOPE_billing:read")
            .requestMatchers(POST, "/api/charges/**")
                .hasAuthority("SCOPE_billing:charge")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(billingAudienceIntrospector)
            )
        )
        .build();
}
```

**Note:** This is **a separate Billing application**, not a second bean that can be copied into the same Orders Spring Boot app without designing chain matching/bean qualification. If both APIs share a deployment, proper `securityMatcher` and `@Order` are required—see Section 25.

### Why Separate Introspection Clients?

- The AS can restrict which RS can introspect which tokens.
- Credentials leaked at Orders should not be able to query Billing tokens/metadata.
- Easy to revoke/rotate individual RS credentials, and audit/trace per API.
- The AS can return `active:false` when an RS is not authorized.
- Caching must be partitioned by **RS client identity** to avoid reusing results from another RS.

**Not every AS requires a separate client ID for every RS**, but an equivalent clear identity/trust boundary is needed.

## 23. `OpaqueTokenIntrospector` Wrapper for Controlled Audience Enforcement

The `Default` introspection pipeline focuses on `active` and converting metadata/scopes into a principal. To enforce a **per-API audience**, one pattern is wrapping a delegate `OpaqueTokenIntrospector`.

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceBoundIntrospector(
        OpaqueTokenIntrospector delegate,
        String requiredAudience
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        if (requiredAudience == null || requiredAudience.isBlank()) {
            throw new IllegalArgumentException("Audience is required");
        }
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token); // Only trusted AS validation.

        Object rawAud = principal.getAttribute("aud");
        boolean matched =
            (rawAud instanceof String audience
                && requiredAudience.equals(audience))
            || (rawAud instanceof Collection<?> audiences
                && audiences.stream().anyMatch(
                    requiredAudience::equals));

        if (!matched) {
            throw new BadOpaqueTokenException(
                "Access token not intended for this resource");
        }

        return principal;
    }
}
```

### Exact Meaning

- If the AS returns `aud` as a String or Collection, match the intended API identifier **exactly**.
- A wrong or missing `aud` when required by contract → reject.
- The delegate must verify the AS response, `active`, issuer/trust anchor, and other metadata before the wrapper returns the principal.
- Exceptions must not be turned into “create a default principal”.
- The wrapper **does not check scopes or domain ACLs itself**; those are separate authorization layers.
- A Collection `aud` must not be allowed to contain invalid values while bypassing validation; the AS contract should define allowed cardinality/naming.
- If the AS does not return `aud` per its profile, **do not delete the wrapper to bypass it**. Change the contract instead: AS audience-aware introspection or another verifiable resource-binding guarantee.

### Boundaries That Must Not Be Spoofed

**Never take `requiredAudience` from a caller-sent `X-Audience` request header.** It must be trusted server-side configuration per RS. Do not automatically select another RS because the token does not match.

## 24. Wiring an Audience-Bound Introspector per Application

Orders example:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersAudienceIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${security.resource.expected-audience}")
        String audience
    ) {
        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceBoundIntrospector(remote, audience);
    }
}
```

The builder API in this example belongs to Spring Security versions that support `withIntrospectionUri(...).clientId(...).clientSecret(...).build()`. On other versions, use `SpringOpaqueTokenIntrospector(String, RestOperations)` or `RestClientOpaqueTokenIntrospector` as appropriate, **but always test bean wiring**.

### Important Limitations

1. This code only checks audience; production must also consider `iss`/AS trust domain, `exp`/`nbf`, tenant/client policies, and sender constraints.
2. If `aud` in the AS response is a complex type other than String/Collection, normalize it **under a type-checked contract**, rather than accepting arbitrary `toString()`.
3. The HTTP client must have proper HTTPS trust, timeouts, AS credentials, and response validation.
4. A `@Bean` of this kind may cause Boot auto-config to back off; verify that the Spring Security chain uses **the right bean**.
5. Do not expose `clientSecret` in logging or config dumps.
6. If there are multiple AS issuers, use routing/trust selection **from a verified source**, instead of trying to introspect the token at every AS.
7. Keep scope filtering/authorization consistent with the AS; `SCOPE_orders:read` does not replace the audience check.

## 25. Multiple `SecurityFilterChain` Beans in the Same Deployment

Sometimes Orders and Billing live in the same Spring Boot deployment while still having **two groups of endpoints/resource policies**. In that case, explicit matchers and ordering are required:

```java
@Bean
@Order(1)
SecurityFilterChain ordersChain(
    HttpSecurity http,
    @Qualifier("ordersAudienceIntrospector")
    OpaqueTokenIntrospector orders
) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque -> opaque.introspector(orders))
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain billingChain(
    HttpSecurity http,
    @Qualifier("billingAudienceIntrospector")
    OpaqueTokenIntrospector billing
) throws Exception {
    return http
        .securityMatcher("/api/billing/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/billing/invoices/**")
                .hasAuthority("SCOPE_billing:read")
            .requestMatchers(POST, "/api/billing/charges/**")
                .hasAuthority("SCOPE_billing:charge")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque -> opaque.introspector(billing))
        )
        .build();
}

@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().denyAll())
        .build();
}
```

**The example requires static `GET/POST` imports, `@Order`, `@Qualifier`, and two actual introspector beans with corresponding names.** Spring selects **the first `SecurityFilterChain` that matches** the request; it does not “merge permissions” or run two chains sequentially. A fallback deny ensures unintended paths do not slip through.

### Warnings for Same-App Deployments

- `@Order` and `securityMatcher` must be tested across all methods, path normalization, gateway rewrites, and actuator routes.
- The `/api/billing/**` chain must not accidentally use the Orders introspector.
- Do not place a catch-all `permitAll()` before protected chains.
- Default form login/Basic/session mechanisms can cause the API to accept non-Bearer callers if enabled.
- If users use browser cookies/BFF, CORS/CSRF require specific policies—do not blindly disable them to fix a 403.
- A request missing a Bearer token usually does not call the AS; the protected route is denied, which is not the same as an inactive token.

## 26. Method Security and Per-API Domain ACL

HTTP scope rules are only coarse-grained. If the Orders service has a method:

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(
    CurrentCallerContext caller, String orderId
) {
    return ordersRepository.findAuthorized(
        caller.issuer(),
        caller.subject(),
        caller.tenantId(),
        orderId
    );
}
```

`CurrentCallerContext`, `OrderDto`, and `ordersRepository` are hypothetical domain types. `findAuthorized` must check tenant membership/ownership/ACL via a safe query, not merely filter strings from the request.

### Requirements

- Enable `@EnableMethodSecurity` on the Spring configuration when using `@PreAuthorize`.
- Ensure calls go through the Spring proxy/interceptor; **self-invocation** can bypass the advice.
- `authentication` from `OpaqueTokenIntrospector` has already been validated for AS/issuer/audience.
- Distinguish service/workload tokens from user tokens.
- Do not automatically assign `ROLE_ADMIN` from `scope=admin` unless there is a verified policy mapping.
- A `GET /api/orders/42` request from tenant A must never see an Order from tenant B even with `SCOPE_orders:read`.
- A Billing service may enforce billing-specific ACLs and fraud/idempotency controls beyond scope.

**Do not pass the entire `OAuth2AuthenticatedPrincipal`/raw Bearer into the domain database layer** when only a verified caller context with bounded identifiers/scopes is needed.

## 27. Per-API Scopes and Tenant/Organization Boundaries

Example:

```text
Token:
  aud = orders-api
  scope = orders:read
  tenant_id = tenant-a
  sub = user-123

Order #42:
  tenant_id = tenant-b
  owner = user-999
```

The AS can confirm that the token is intended for Orders and has `orders:read`; Order #42 must still be **DENIED**.

| Check Source | Typically Enforced By |
|---|---|
| AS issuer trust | Opaque introspector / authentication adapter |
| Intended audience | Resource-bound introspector / token policy |
| Scope authorization | Spring HTTP/method authorization |
| Tenant membership | IAM/domain authorization service |
| Object-level ACL/ownership | Domain service + data access query |
| Risk/fraud/idempotency | Business transaction controls |

**Do not take a self-declared `X-Tenant` header to expand permissions**. If an API allows selecting an active tenant per request, it must verify from a trusted source that the user/workload belongs to that tenant.

## 28. Error Handling: Wrong API Token, Missing Scope, or AS Down?

| Condition | Evidence the RS Has | Typical Outcome |
|---|---|---|
| No Bearer token at protected API | No credential | 401 + `WWW-Authenticate: Bearer` |
| Bearer inactive according to AS | AS confirms `active:false` | 401 `invalid_token` |
| Token active, but `aud` lacks current API | Resource validation failed | 401 or token-not-acceptable per contract; **deny** |
| Token active, audience valid, missing scope | Authenticated but lacks authority | 403 `insufficient_scope` when applicable |
| Scope valid, but Order belongs to another tenant | Domain authorization deny | 403 or 404 per anti-enumeration policy |
| AS introspection timeout | Token state unknown | Fail closed; possibly 503 via custom mapping |
| Wrong RS introspection client credential | Cannot verify token | Dependency/configuration failure; do not assume end-user token expired |
| Token past `exp` | Trusted expiration bound | Do not create an authenticated principal |

**HTTP status codes depend on handlers/config and version**; the table above is a semantic model for Bearer resource APIs, not a claim that every Spring app returns those exact codes by default.

### `WWW-Authenticate`

Example when credential is missing:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

Example when token is active but lacks the required scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
```

`scope` in the challenge should only be advertised if policy permits; avoid revealing internal details, unnecessary admin permissions, or other tenants' data. Do not report `expired` when the token actually has the wrong audience or the AS timed out.

## 29. Introspection Cache Must Isolate API Boundaries

A shared cache is dangerous if it only stores `HMAC(token) → active:true` and lets all RSs share it. The AS may return status **depending on the identity of the Resource Server calling introspection**: Orders receives `active:true` for an Orders token, while Billing must reject it.

### Key by Trust Context

```text
cache_key = (
    trusted_AS_id,
    RS_introspection_client_id,
    expected_audience,
    policy_version,
    HMAC_SHA256(secret, raw_token)
)
```

It is not mandatory to use every single field in one implementation; **there must be enough context to prevent reusing verification results across different resources**. Token fingerprint HMAC does not replace partitioning conditions; if the HMAC key is rotated, old cache entries must be handled explicitly.

### Cache Hit Conditions

- Positive entry was **verified** by both the AS and RS policy.
- AS trust/issuer, intended audience, and RS identity match.
- `exp` and the cache deadline have not passed; TTL must not exceed `exp` when that field is present in the response.
- Policy version/tenant context remains valid.
- Scope authorization still runs per endpoint.
- Domain ACL and mTLS/DPoP sender proof are checked **on the current request**.
- Entry did not originate from a timeout or malformed JSON.

**Do not cache the entire `SecurityContext` and reuse it across requests/users.** Caching verified introspection metadata does not mean reusing an authentication/authority context from another HTTP request.

## 30. TTL and Revocation Differ per API

Problem:

```text
t=00 Billing caches token T: active=true, aud=billing-api,
     scope=billing:charge, positive TTL=30s
t=05 Security admin revokes T
t=12 Cache can still show active=true
t=30 Cache expires
t=31 AS says active=false; Billing denies
```

If Billing requires **revocation within at most 5 seconds**, a 30-second TTL does not meet it even if the token's `exp` is 10 minutes away. Choose a shorter TTL, or reliable event-driven invalidation, or online recheck for sensitive transactions.

| Resource | Typical Permission Change | What to Measure |
|---|---|---|
| Orders read | User loses permission to read Order | ACL freshness / revoke lag |
| Inventory adjust | Workload locked from adjusting stock | Client revoke propagation |
| Billing charge | Fraud signal revokes token | Ultra-short enforcement lag per risk policy |
| Admin user management | Role privilege removed | Fresh role/revocation policy |

**There is no default TTL suitable for every API**. Beyond cache TTL, account for AS replication, multi-region, in-flight introspection, and invalidation races. `active:true` from the AS at the start of a request does not make permissions immutable for a multi-hour job.

## 31. An AS Outage Does Not Permit Switching APIs or Fabricating Scopes

A request with an Orders token enters Billing; Billing queries the AS, and the AS times out. **The state is unknown**: there is no evidence the token is valid for Billing. Do not:

```java
// ANTI-PATTERN:
catch (Exception ex) {
    return authenticatedPrincipalWith("SCOPE_billing:charge");
}
```

Nor should you try the token sequentially across a list of other ASs to find one that returns `active=true`. **An opaque token cannot reliably identify its issuer by itself**; multi-AS routing must rely on authoritative trust/config, not on token prefixes or client-supplied headers.

### Fail-Closed Resilience

- Finite connect/read/overall timeouts.
- Budgeted retries with backoff when appropriate.
- Circuit breaker and bulkhead per AS dependency.
- Cached verified entries **still within TTL** may be used if policy allows.
- Stale entries past TTL must not be extended when the AS is down.
- An `active:false` response must not be treated as an AS outage to trigger a retry storm.
- An RS credential `401` from the AS does not automatically mean the user token is expired.
- HTTP dependency status (such as a custom-mapped 503) must be distinguished from an invalid-token 401.

**Do not relax to `anyRequest().permitAll()` or fabricate default `SCOPE_...` authorities during an AS incident.**

## 32. Threat Model: Token Reuse Across APIs

| Threat | Exploit Path | Defense |
|---|---|---|
| Cross-API replay | `T_orders` accepted by Billing | Verify `aud` at Billing |
| Scope collision | `read` understood by both Orders and Billing | Namespaced scopes, AS policy |
| Overly broad multi-audience token | Token leaked at Orders can call Billing | Narrow audience, sender-constrained |
| Broad default scope | Web client accidentally gets `billing:charge` | Least privilege issuance |
| Wrong introspector bean | Billing chain uses Orders AS credential | Explicit bean qualification + tests |
| Cache confusion | Billing uses Orders' verified cache entry | AS/RS/audience/policy cache partition |
| Forged identity headers | Client sets `X-Audience` or `X-Role` | Strip/verify at trusted gateway |
| Client credentials abuse | Inventory worker requests Billing charge | AS client registration allowlist |
| Token exchange privilege gain | Orders exchanges token for Billing admin | AS delegation rules |
| Tenant IDOR | Valid read scope, accesses another tenant | Object ACL |
| Revocation lag | Cached active token still accepted | TTL/invalidation SLO |
| Fail-open outage | AS timeout produces fake principal | Fail closed |
| Credential logging | Raw Bearer appears in traces | Redaction, retention controls |
| Session mode bypass | Bearer-only API accidentally accepts Basic/session | Separate chain/auth scheme tests |

A proper policy must answer **who issued the token, to which client, for which API, for what action, on which object, and until when**.

## 33. Gateway: Forward the Token or Authenticate on Behalf of the Backend?

A gateway has two distinct models:

**Model A — Forward Bearer:**

```text
Client -- T_orders --> Gateway -- T_orders --> Orders RS
Orders RS -> AS introspection -> aud=orders-api, scope=orders:read
```

The Orders RS must verify the token itself. The gateway must forward only to the right upstream, never log Authorization, and never send an Orders token to Billing.

**Model B — Authenticate at gateway:**

```text
Client -- T_orders --> Gateway
Gateway introspects T_orders, validates AS/audience/scope
Gateway -- trusted identity assertion --> Orders backend
Orders backend verifies gateway trust + audience + domain ACL
```

If the backend no longer introspects, there must be a **pre-authentication trust contract**: the gateway strips untrusted headers, the connection is authenticated/mTLS, asserted principal/authorities are signed or bound by design, with deadlines/audience and auditing. **Do not trust browser-sent `X-User-Id`/`X-Scope` headers.**

### Do Not Mix Models

If the gateway consumes the Bearer header while the downstream RS still expects a raw token, the request will 401 due to missing credentials. **Fix the forwarding/trust contract**—do not disable RS security.

## 34. Sender-Constrained Tokens Do Not Replace Scope or Audience

With RFC 8705 mTLS or RFC 9449 DPoP, a token can be bound to a key/certificate (e.g., `cnf`). This helps reduce replay of a copied token, yet:

- The token still needs the right `aud`.
- The endpoint must still check `SCOPE_orders:read` or `SCOPE_billing:charge`.
- Domain ACL/tenant membership remains mandatory.
- Sender proof must be checked **on every HTTP request**, even on a cache hit.
- `X-Client-Cert` or `DPoP` headers are not automatically trusted if the gateway/RS has not verified them.
- JWT vs. opaque token validation differ; do not decode an opaque string as a JWT to look for proof.
- Token exchange to a new resource requires AS authorization, not just signing a new DPoP proof.

**Four distinct concerns:** caller owns key, token intended for API, token permits action, actor authorized for object.

## 35. Browser/BFF, CORS, and CSRF Do Not Grant OAuth Scopes

A browser may call multiple APIs directly or call a BFF:

- **SPA calling APIs directly**: must use an access token with the right audience for each API per the AS/SDK contract.
- **BFF**: the browser holds a session cookie; the BFF holds Orders/Billing tokens server-side and calls each RS with the appropriate credential.
- **Gateway-session**: identity assertions need a trust contract, and cookie mutations need a CSRF threat model.

CORS preflight `OPTIONS` typically has no Bearer token. A CORS allowance only lets the browser send the request; **it does not grant `billing:charge`**. Do not disable CSRF on a cookie-backed BFF just to avoid 403s on POST. Do not place access tokens in query URLs, analytics logs, or browser storage against policy.

## 36. Scope Versioning and Migration

A new API version **does not necessarily** need a new scope if permission semantics do not change:

```text
GET /v1/orders/{id} -> orders:read
GET /v2/orders/{id} -> orders:read
POST /v2/orders/{id}/cancel -> orders:cancel
```

The new `orders:cancel` scope has different business semantics from `orders:write`. Billing may need `billing:refund` separate from `billing:charge`.

### Migration Process

1. Inventory AS client registrations, grants, and legacy scopes.
2. Design new scopes with the API owner, audience, and action semantics.
3. Register scopes/consent policies at the AS before requiring clients to use them.
4. Update RS authorization rules/validators; test missing permissions.
5. Release client SDK/config updates and issue new tokens with the right audience.
6. If legacy aliases exist, restrict clients/audiences and set a **sunset date**.
7. Measure usage of old scopes without logging raw tokens.
8. Remove broad legacy scopes from default grants.
9. Test downstream token exchange and domain ACLs.
10. Verify other APIs are not accidentally affected by the new scopes.

**Do not keep `read OR orders:read` permanently across all RSs**, as that can nullify the goal of separation.

## 37. Wildcard Scopes and Internal Roles

Some ASs support scopes like `orders:*`, but this **is not standard wildcard semantics applied automatically by OAuth or Spring Security**.

```java
.hasAuthority("SCOPE_orders:read")
```

typically checks **exact authority**, without automatically treating `SCOPE_orders:*` as implying it. If a system expands wildcards itself, it must do so inside a trusted mapper/policy, validate client/audience, and audit the resulting permissions.

### Role vs. Scope

- `ROLE_ADMIN` may be a user's role in the system.
- `SCOPE_orders:read` is a permission of an **access token**.
- `aud=orders-api` specifies that the token is intended for Orders.
- An admin role **does not automatically grant** Billing charge to a token intended only for Orders.

**Effective permissions must be the intersection of conditions**, not the union of every permission the user has ever held.

## 38. Observability and Auditing per Resource Server

Metrics should categorize:

| Metric | Purpose |
|---|---|
| `oauth_introspection_requests_total` by RS/AS | Remote call load |
| `oauth_introspection_inactive_total` | Verified inactive, excluding network errors |
| `oauth_wrong_audience_total` | Token used on wrong API |
| `oauth_insufficient_scope_total` | Authenticated but missing scope |
| `oauth_domain_acl_denied_total` | Tenant/object-level denial |
| `oauth_introspection_timeout_total` | AS unable to verify |
| `oauth_cache_hit_total` by RS/context | Cache effectiveness |
| `oauth_revocation_enforcement_delay_seconds` | Speed of rejecting revoked tokens |
| `oauth_token_exchange_denied_total` | AS rejected privilege expansion |
| `oauth_legacy_scope_use_total` | Migration progress |

**Do not** tag by raw access token, email, subject ID, secret, or full request URI with query strings. Use **route template, logical AS/RS ID, audience alias, and scope category** under cardinality and privacy controls.

Illustrative event:

```json
{
  "event": "oauth.resource_access.denied",
  "resource_server": "billing-api",
  "as_id": "auth-main",
  "reason": "wrong_audience",
  "expected_audience": "billing-api",
  "request_id": "req-817a",
  "token_logged": false
}
```

AS timeout/unknown must emit an event distinct from `wrong_audience`. Do not print the full introspection response for debugging because it can expose `sub`, tenant, scopes, and sensitive metadata.

## 39. Testing the Token × API × Scope Matrix

A two-API system can start with this matrix:

| Token Fixture | Orders `GET /orders` | Orders `POST /orders` | Billing `GET /invoices` | Billing `POST /charges` |
|---|---|---|---|---|
| No token | 401 | 401 | 401 | 401 |
| `T_orders_read`: aud Orders, scope `orders:read` | Scope sufficient, subject to ACL | 403 | **Deny wrong audience** | Deny |
| `T_orders_write`: aud Orders, scope `orders:write` | 403 | Scope sufficient, subject to ACL | Deny | Deny |
| `T_billing_read`: aud Billing, scope `billing:read` | Deny | Deny | Scope sufficient, subject to ACL | 403 |
| `T_billing_charge`: aud Billing, scope `billing:charge` | Deny | Deny | 403 | Scope sufficient, subject to fraud/account policy |
| `T_multi`: aud Orders+Billing, read scopes for both | Scope sufficient, subject to ACL | 403 | Scope sufficient, subject to ACL | 403 |
| Inactive/revoked token | 401 | 401 | 401 | 401 |
| Valid scope but expired | Deny | Deny | Deny | Deny |
| Valid scope but foreign issuer | Deny | Deny | Deny | Deny |

**HTTP status codes are expected values under a Bearer-only policy**. For wrong-audience tokens, assert **denied + controller not invoked** first, then assert the exact status per the application's error mapping. When a user token is not mapped to the right principal or another session authentication exists, status codes may differ. In each “scope sufficient, subject to ACL” cell, test tenant/owner separately.

### Required Coverage Beyond the Happy Path

- AS returns `active:false` or malformed JSON response.
- AS returns `active:true` but lacks `aud`/issuer per AS contract.
- `aud` as String vs. Array; no wrong cast.
- Scope String with unusual whitespace, duplicate scopes, or case mismatch.
- Gateway path rewrite mistake selecting the wrong `SecurityFilterChain`.
- AS introspection client credentials rotated/leaked.
- Shared cache using another RS's cached result.
- User token vs. M2M client token.
- Unauthorized client token exchange.
- Role/tenant revocation and AS outage.
- Invalid or missing DPoP/mTLS sender proof.

**Every denial test must verify there is no business side effect or cross-tenant data leak**, not just an HTTP status code.

## 40. Spring Security MockMvc: Testing Scope Is Not Testing Audience

Spring Security Test provides `opaqueToken()` to create a mocked `Authentication`. It is suitable for testing HTTP authorization:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrdersScopeTests {

    @Autowired MockMvc mockMvc;

    @Test
    void ordersReadScopeCanPassCoarseGrainedCheck()
            throws Exception {
        mockMvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void billingReadScopeDoesNotGrantOrdersRead()
            throws Exception {
        mockMvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_billing:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**To run:** Requires a Spring Test context, `GET /api/orders/42` controller fixtures, `SecurityFilterChain`, and a domain policy permitting order 42 in the positive test. If Order 42 does not exist, a 404 is reasonable, not a framework test failure.

### Very Important Limitation

`opaqueToken()` **does not call AS introspection**, does not use a real token string, and does not prove that `AudienceBoundIntrospector` runs. You can construct a fake token with `aud=billing-api` while still passing `SCOPE_orders:read` in the test and passing the HTTP scope check if the test skips introspection. Therefore:

> **MockMvc `opaqueToken()` tests authorization of already-mapped scopes; raw Bearer + a real/stub introspector is what tests audience enforcement in the authentication pipeline.**

Do not claim “cross-API replay is blocked” based solely on scope unit tests.

## 41. Integration Test: Raw Bearer Flowing Through the Right Introspector

An integration test needs:

```text
Client sends:
  GET /api/orders/42
  Authorization: Bearer opaque-test-T

Orders Spring Security:
  BearerTokenAuthenticationFilter resolves token
  AudienceBoundIntrospector delegates trusted AS client
  AS test stub returns active=true, aud=orders-api, scope=orders:read
  Spring Security grants SCOPE_orders:read
  Domain ACL checks Order 42
```

### Two Key Variants

**Orders token sent to Orders API:**

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-123",
  "exp": 1924992000
}
```

→ Authenticates with right audience and sufficient scope; proceeds to ACL. **Note:** `exp` in the JSON is illustrative: tests must set expiration **in the future relative to the test Clock**, rather than copying a fixed past timestamp and assuming the token is valid.

**The same token sent to Billing API:**

```text
Billing AS stub behavior A:
  active=false (AS hides token from billing-rs)

OR behavior B:
  active=true, aud=["orders-api"], scope="orders:read"

Expected in either case:
  Billing authentication fails / request denied
  Billing handler/service not called
  No Billing invoice data
```

### Bean Wiring Test Skeleton

```java
// PSEUDOCODE: fixture test có MockMvc, Mockito stubs, TestConfiguration,
// các Order/Billing controllers và beans đã wire như production.
@Test
void ordersTokenCannotBeUsedAtBilling() throws Exception {
    when(remoteBillingIntrospector.introspect("orders-only-token"))
        .thenReturn(principal(
            "orders-api", "orders:read", "user-123"
        ));

    mockMvc.perform(get("/api/billing/invoices/9")
            .header("Authorization", "Bearer orders-only-token"))
        .andExpect(status().isUnauthorized());

    verify(billingService, never()).readInvoice(anyString());
}
```

**`principal(...)` is a hypothetical helper**, and `AudienceBoundIntrospector` must actually wrap `remoteBillingIntrospector` in the Billing chain. If the app maps wrong audience to 403, assert the exact **error contract**, while the invariant is never reaching the Billing domain handler. Do not mock the wrapper as well: doing so hides bugs in the wrapper.

### Real HTTP AS Tests Should Also Exist

With a mock AS HTTP endpoint, verify:

- The introspection request goes to the right URI and uses the right **Billing RS client credential**.
- `active`, `aud`, `scope`, and `exp` in the response are parsed per the exact schema.
- AS HTTP 401/5xx/timeout creates no principal.
- Raw tokens do not appear in logs.
- Cache does not reuse an Orders entry at Billing.
- Caller/tenant ACL is enforced after authentication succeeds.

## 42. Two Case Studies on Per-API Scopes

### Case Study A — Billing Accepts an Orders Token Because It Only Checks `active`

**Hypothetical context:** AS issues a token:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "web-bff"
}
```

Orders and Billing share an AS. The Billing Resource Server has the rule:

```java
.anyRequest().authenticated()
```

If the Billing introspector accepts `active:true` without checking audience, a request carrying `T_orders` can pass authentication and enter the Billing controller. If the domain endpoint lacks further ACLs, this leads to **cross-API access**.

**Proper fix:**

1. Make `aud=billing-api` mandatory at Billing.
2. Use specific `SCOPE_billing:read`/`SCOPE_billing:charge` per method/action.
3. Allow Billing to introspect only with the right AS client credential/trust context.
4. If `aud` is absent, require a new AS contract or AS-side resource-specific introspection.
5. Check domain ACL/fraud policies.
6. Add `T_orders → Billing denied` and `T_billing → Orders denied` tests.
7. Verify cache partitioning by RS/audience.
8. Do not use broad `permitAll`/`authenticated` in place of scope gates.

### Case Study B — Token Exchange Unintentionally Expands Privileges

**Hypothetical context:** The Orders service receives a user token `aud=orders-api`, `scope=orders:read`. Because AS policy lacks checks, the service exchanges the token for a new one `aud=billing-api`, `scope=billing:charge`.

Even though the new Billing token has the right audience, this is still **privilege amplification**: read-only access on Orders was used to obtain Billing charge permission.

**Proper fix:**

- The AS allows token exchange only for authorized clients.
- Translated scopes must go through an explicit delegation policy (never inferred from the old token).
- Actor/subject/tenant constraints must be preserved accurately.
- Charge operations require user consent/approval or service-specific business authorization per profile.
- Billing must check `billing:charge` **and** account/tenant/fraud policies.
- Do not issue a refresh token or new long-lived token merely because a subject token is present.
- Record an audit chain without logging raw tokens.
- Test denial when Orders requests `billing:charge` without approval.

**Common lesson:** AS issuance correctness and RS authorization correctness must both hold. A right audience with wrongly granted scopes is still dangerous; a right scope with the wrong audience is also dangerous.

## 43. 88-Case Test Matrix for “Per-API Scopes”

The test plan covers issuance, introspection, audience/scope/ACL, delegation, caching, gateway, and failures. Specific HTTP expectations depend on the application contract, but every negative test must verify **no unauthorized permission, no business side effect, and no data/token leak**.

| # | Scenario | Expected |
|---:|---|---|
| 1 | AS issues `T_orders`, aud Orders, scope `orders:read` | Orders reads per ACL |
| 2 | `T_orders` sent to Billing GET | Deny due to wrong audience |
| 3 | `T_billing` sent to Orders GET | Deny due to wrong audience |
| 4 | `T_orders_write` sent to Orders POST | Passes scope, subject to domain ACL |
| 5 | `T_orders_read` sent to Orders POST | 403 missing `orders:write` |
| 6 | `T_orders_write` sent to Orders GET | 403 if missing `orders:read` |
| 7 | `T_billing_read` sent to Billing GET | Passes scope, subject to ACL |
| 8 | `T_billing_read` sent to Billing charge | 403 missing `billing:charge` |
| 9 | `T_billing_charge` sent to Billing charge | Passes scope, subject to account/fraud policy |
| 10 | `T_billing_charge` sent to Inventory adjust | Deny wrong audience |
| 11 | Active token with legacy `read` scope | Does not automatically grant `orders:read` |
| 12 | Token with `orders:read` but aud Billing | Deny |
| 13 | Token aud Orders but scope `billing:read` | Deny on Orders read |
| 14 | Token aud Orders and scopes for both Orders/Billing | Billing still denies if aud lacks Billing |
| 15 | Token aud Orders+Billing, read scopes for both | Allows only proper read + ACL per API |
| 16 | Token aud Orders+Billing, only Orders scope | Billing denies missing Billing scope |
| 17 | Token aud Billing, scope Billing, untrusted issuer | Deny |
| 18 | Token aud Billing but `active:false` | Deny |
| 19 | Introspection returns `active:"true"` string | Reject malformed |
| 20 | Introspection missing `active` | Reject malformed |
| 21 | AS returns `aud` as valid String | Accept on exact match |
| 22 | AS returns `aud` as valid array | Accept when containing expected audience |
| 23 | AS returns `aud` null/absent when required | Deny |
| 24 | AS returns `aud` as number/map | Reject |
| 25 | AS returns `aud` with different casing | Exact-match policy does not auto-lowercase |
| 26 | Expected audience taken from `X-Audience` header | Security test fails |
| 27 | Expected audience taken from query `?aud=...` | Security test fails |
| 28 | Client sends `X-Scope: billing:charge` | Does not grant Billing scope |
| 29 | Client sends `X-Role: admin` | Does not grant admin |
| 30 | Client alters `sub` in request body | Principal unchanged |
| 31 | Token `sub` from issuer A matches issuer B | Identities not confused |
| 32 | AS returns `active:true` but `exp` expired | Deny |
| 33 | AS returns valid scope but `nbf` in future | Deny per profile |
| 34 | M2M token has no user `sub` | Do not create fake user |
| 35 | Inventory worker requests `billing:charge` | AS denies request |
| 36 | Web BFF granted Orders read by default | Not automatically granted Billing charge |
| 37 | Client requests many scopes, AS grants subset | RS relies on granted scopes |
| 38 | Client requests unregistered scope | AS denies or omits per policy |
| 39 | Client requests disallowed resource | AS denies |
| 40 | AS does not support RFC 8707 `resource` | Client/profile must establish contract, not assume right audience |
| 41 | Resource URI maps to different `aud` identifier | Use configured trusted mapping |
| 42 | Authorization code token with wrong client/redirect/PKCE | AS denies per protocol |
| 43 | Token exchange not authorized for client | AS denies |
| 44 | Token exchange Orders read → Billing charge without approval | AS denies |
| 45 | Token exchange with delegated user per policy | Billing verifies actor, scope, audience, ACL |
| 46 | Service identity token calling Billing with read scope | Does not implicitly carry human user identity |
| 47 | Service ID not in Billing allowlist | Deny even if scope granted |
| 48 | Multi-audience token leaked at Orders | Threat/PoP tests limit replay |
| 49 | Sender-constrained token missing mTLS cert | Deny |
| 50 | DPoP proof has wrong `htu/htm/jti` | Deny |
| 51 | Orders cache verified `active:true` | Billing does not share wrong-context entry |
| 52 | Cache key only HMAC(token) without AS/RS | Test catches cross-resource reuse |
| 53 | Cache policy version changes | Old entry invalidated/missed |
| 54 | Cached entry past `exp` | Reject |
| 55 | AS revokes T, cache still within positive TTL | Measure lag within SLO |
| 56 | Invalidation event arrives before delayed AS response | Does not reinsert stale entry |
| 57 | Cached `active:true` but domain ACL changed | Current ACL denies |
| 58 | AS connection timeout on Billing | Fail closed, no fake Billing principal |
| 59 | AS HTTP 5xx | Unknown, do not infer inactive |
| 60 | AS HTTP 401 due to wrong `billing-rs` secret | Dependency error, do not infer user token expired |
| 61 | AS HTTP 200 `active:false` for Orders token at Billing | Billing denies, no retry storm |
| 62 | AS returns `active:true` Orders token at Billing with aud Orders | Billing wrapper denies |
| 63 | Wrong introspector bean in Billing chain | Raw Bearer test catches it |
| 64 | Two `SecurityFilterChain` orders reversed | Route mapping regression test |
| 65 | `/api/billing/**` matches no chain | Fallback deny |
| 66 | Broad `permitAll("/api/**")` before rules | Security test fails |
| 67 | Bearer-only API accidentally accepts Basic/session | Test catches auth scheme confusion |
| 68 | GET Orders token missing Authorization | 401 Bearer challenge, no introspection |
| 69 | OPTIONS CORS preflight without Bearer | CORS handled properly, no business auth |
| 70 | POST cookie-backed BFF without CSRF token | CSRF security still applies |
| 71 | Gateway drops Authorization header | RS 401, no bypass |
| 72 | Gateway sets trusted identity header without stripping client input | Security test fails |
| 73 | Gateway token assertion has wrong audience | Backend denies |
| 74 | Proxy logs raw Authorization token | Redaction test fails |
| 75 | AS logs introspection `token=...` | Redaction test fails |
| 76 | Metrics label contains raw access token | Privacy/cardinality test fails |
| 77 | User A has `orders:read`, Order belongs to tenant B | Domain ACL denies |
| 78 | Billing charge valid scope but account outside allowlist | Domain/fraud policy denies |
| 79 | Inventory adjust valid scope but warehouse outside tenant | Deny |
| 80 | Admin role but token only has Orders scope | Cannot perform Billing/admin action |
| 81 | Legacy `read` still enabled past sunset date | Migration test fails |
| 82 | `SCOPE_orders:*` interpreted as read without policy | Deny |
| 83 | `hasRole("orders:read")` mistakes default prefix | Test catches it |
| 84 | `MockMvc.opaqueToken()` passes while audience wrapper unwired | Raw Bearer test catches it |
| 85 | AS issuer context depends on RS credential | Cache not shared across RSs |
| 86 | Production mocks AS with allow-all introspector | Startup/security test fails |
| 87 | Framework upgrade changes scope conversion | Authorities regression test |
| 88 | Long-lived job continues after token revoke/expire | Explicit reauthorization/delegation policy |

### Running Tests by Layer

**Unit:** scope registry, audience matcher, `SCOPE_` mapper, domain ACL policy, client registration rules.

**Spring MVC:** `@WebMvcTest`/`MockMvc` with `opaqueToken()` to test **scope-based authorization**; does not replace AS validation.

**Filter integration:** raw `Authorization: Bearer`, AS stub or mock delegate wired into the right chain, asserting **audience fails closed**.

**Gateway integration:** client→gateway→RS path, ensuring forwarding, audience routing, header stripping, and CORS/CSRF contract.

**End-to-end security:** real AS in test environment, user and M2M grants, token exchange, revocation/caching, multi-tenant data, and cross-API replay.

### Sample Acceptance Criteria

```text
For token T_orders = (trusted AS, aud orders-api, scope orders:read):
  GET Orders         -> only when ACL permits
  POST Orders        -> deny if no orders:write
  GET Billing        -> deny due to wrong audience
  POST Billing       -> deny
  GET Inventory      -> deny
  AS timeout/cache miss -> no verified principal
  Stolen token with wrong sender proof -> deny
  Cross-tenant Order -> deny
```

**Do not assert only `status=401`**: verify which introspector was called, scope/AS context, controller/service call counts, database side effects, and response/log redaction.

## 44. Per-API Scope Implementation Checklist

### AS, Resource, and Scope Design

- [ ] Each API has a **resource identifier/audience** agreed upon between the AS and RS.
- [ ] Scope registry has owners, semantics, endpoint actions, and a review process.
- [ ] Names like `orders:read`/`billing:read` are not assumed to be automatic security namespaces.
- [ ] Default client scopes follow least privilege.
- [ ] The AS restricts scopes by client registration, grant, audience, and consent.
- [ ] RFC 8707 `resource` is used only when the AS truly supports and enforces policy on it.
- [ ] New tokens target the right resource, avoiding unreviewed multi-audience defaults.
- [ ] Client credentials/M2M scopes are not treated as user scopes.
- [ ] RFC 8693 token exchange has a delegation policy, with no automatic privilege escalation.
- [ ] Scope names do not accidentally encode global roles/ACLs.
- [ ] A process exists to migrate/deprecate broad legacy scopes.

### Spring Security Resource Server

- [ ] Orders and Billing use the right `OpaqueTokenIntrospector` for each trust context.
- [ ] AS introspection credentials are protected, rotated/revoked separately where feasible.
- [ ] `active:true` is checked from a trusted AS/trust anchor, not from request headers.
- [ ] `aud` is verified for the right API, not just `active`/`scope`.
- [ ] When the AS omits `aud`, another trusted resource-binding contract exists or deny.
- [ ] `iss`/AS trust anchor is validated, never inferred from an unverified token string.
- [ ] `exp`/`nbf` and token state are enforced per profile.
- [ ] `SCOPE_` authorities mapping matches exact names and casing.
- [ ] GET/POST/PATCH/DELETE routes have explicit rules; unknown defaults to deny.
- [ ] Each `SecurityFilterChain` has proper `securityMatcher`/`@Order` and a fallback.
- [ ] Mixed Basic/session/Bearer authentication is enabled only on intended routes.
- [ ] `@PreAuthorize`/domain policies are not bypassed via self-invocation.
- [ ] Client/user identity and tenant/object ACL are checked in the domain layer.

### Caching, Revocation, and Resilience

- [ ] Cache keys partition AS, RS, and audience/policy context.
- [ ] Raw access tokens are never stored in keys, logs, or shared metrics.
- [ ] Positive TTL does not exceed `exp` and satisfies revoke SLO.
- [ ] Cache hits preserve audience/issuer/authorities constraints.
- [ ] mTLS/DPoP sender proof is verified on the current request.
- [ ] When a token is revoked, cache/invalidation propagation reaches all RSs properly.
- [ ] Tests exist for stale in-flight responses after revocation.
- [ ] AS outage/cache miss fails closed without fabricating principals.
- [ ] Retries/bulkheads/circuit breakers are bounded and do not trigger on `active:false`.
- [ ] Multi-region AS failover stays within valid trust domains with a state replication contract.

### Gateway/BFF/Privacy

- [ ] Gateway does not forward Orders tokens to Billing.
- [ ] Gateway does not allow clients to spoof `X-User`/`X-Audience`/`X-Scope`.
- [ ] If the edge authenticates on behalf of the RS, verified assertions/mTLS/trust architecture exist.
- [ ] BFF stores per-resource tokens server-side under session security policy.
- [ ] Browser CORS is handled separately; CORS is not used in place of authentication.
- [ ] CSRF on session/cookie-backed mutations is not bypassed.
- [ ] Traces, request dumps, and tickets contain no bearer/introspection credentials.
- [ ] Error descriptions do not disclose unnecessary ACL/token metadata.

### Pre-Release Verification

- [ ] Test the scope-audience matrix in both Orders→Billing and Billing→Orders directions.
- [ ] Test malformed/absent/wrong-audience tokens never reach business handlers.
- [ ] Test AS token exchange, allowed client scopes, and M2M.
- [ ] Test clients requesting broader scopes than allowed by the AS.
- [ ] Test AS HTTP 401, `active:false`, 5xx, and timeouts are classified properly.
- [ ] Test cross-RS cache isolation and revocation freshness.
- [ ] Test tenant/owner ACL with no unauthorized database side effects.
- [ ] Test security matcher order/fallback across gateway path rewrites.
- [ ] Test CORS preflight, CSRF, and mixed authentication explicitly.
- [ ] Test for zero token/PII leaks in responses/logs/metrics.
- [ ] Security owner sign-off for any broad scope/multi-audience exceptions.
- [ ] Regression suite when changing AS profile, Spring Security version, or scope registry.

## 45. 24 Self-Check Questions

**1. What problem do per-API scopes solve?**

They clarify and limit the operational permissions carried by a token to **a single API/capability**. They help avoid `read` collisions across APIs, but must be paired with audience validation.

**2. Why does `orders:read` not replace `aud=orders-api`?**

Scope describes the type of permission; audience specifies which resource is permitted to accept the token. A token with that scope but a Billing audience must still be rejected by Orders if Orders is not an intended audience.

**3. Is `active:true` from introspection enough to grant access at every RS?**

No. The AS may return different responses depending on RS context. The RS must still verify issuer/trust, audience, scope, expiry, tenant, and ACL.

**4. Why might each RS need its own introspection credential?**

So the AS can limit the information/status an RS is allowed to see, separate trust boundaries, and rotate/revoke and audit independently.

**5. Does `scope="orders:read billing:read"` prove the token is accepted at both APIs?**

No. The token may only be used at audiences permitted by the AS. Scope does not create audience.

**6. Is the name `read` forbidden by OAuth?**

No. It is a valid definable name, but it is too ambiguous across multiple APIs. Separate namespaces clarify meaning.

**7. What authority does Spring Security map `orders:read` to by default?**

Typically `SCOPE_orders:read` in an opaque Resource Server.

**8. Can `hasRole("orders:read")` be used instead of `hasAuthority("SCOPE_orders:read")`?**

Not equivalent by default: `hasRole` typically uses the `ROLE_` prefix.

**9. Audience is an optional field in RFC 7662; what if the AS does not return it?**

There must be another trusted and verifiable AS–RS resource-binding contract, or the token must be rejected when audience is mandatory. Do not drop the check as a “fix”.

**10. What does RFC 8707 `resource` mean?**

The client can indicate the target resource to the AS when supported by the flow/profile; the AS must apply registration/grant/consent and audience mapping.

**11. Might a user via a BFF need two tokens?**

Yes. One token with the Orders audience and one with the Billing audience generally reduces blast radius compared to a multi-audience token, depending on AS/client capabilities.

**12. When Orders needs to call Billing, should it forward the original Orders token?**

Not if the token is not intended for Billing. Use a service token or AS-authorized token exchange/delegation with the Billing audience.

**13. Does RFC 8693 Token Exchange automatically escalate Orders read to Billing charge?**

No. The AS must have an explicit delegation policy. Token exchange does not automatically permit escalation.

**14. Does a client credentials token always have an end-user `sub`?**

No. Workload identity is typically tied to `client_id` or per AS profile; do not fabricate a fake user.

**15. What should happen to a token with the right audience but missing scope?**

Typically 403/`insufficient_scope` in a Bearer API after the token has been authenticated, depending on error handlers and policy.

**16. What should happen to a token with the wrong audience even if it has the right scope?**

It is rejected during token verification for the resource; the business handler must not be called.

**17. Why does `orders:read` not grant permission to read every Order?**

Because it is a coarse-grained permission; tenant/owner/object ACLs further determine which records can be viewed.

**18. Why can a shared introspection cache keyed solely by HMAC(token) be dangerous?**

The AS can return different results depending on the RS credential/audience/policy. Cache keys need trust/resource context.

**19. Does an AS timeout mean the token is `active:false`?**

No. The state is unknown; fail closed unless a policy-approved, unexpired verified cache entry exists.

**20. What if a token has been revoked while a positive cache entry remains?**

The RS may see a stale active result within the TTL. You need a revocation SLO, TTL/invalidation propagation, and multi-RS tests.

**21. Do DPoP/mTLS sender proofs replace the audience check?**

No. Proof verifies the sender, audience verifies the destination, and scope verifies the action.

**22. Why does `MockMvc.opaqueToken()` not prove an API blocks wrong-audience tokens?**

It creates a mocked Authentication, bypassing introspection and wrappers. Raw Bearer + AS stub/real introspector integration is required.

**23. Can a gateway trust a browser's `X-User-Id` when no Bearer token is present?**

No. Assertions must be stripped/verified, with a defined trusted gateway-to-RS identity contract.

**24. When an API adds version v2, does it need a `orders:v2:read` scope?**

Not necessarily. A new scope should reflect genuinely different permission semantics, not merely a URL version change.

## Remember

**Per-API scopes are part of a multi–Resource Server protection architecture, but they do not replace audience binding.** With opaque tokens, the Resource Server must query a **trusted Authorization Server via RFC 7662** or use an **unexpired verified cache**, confirm the token is intended for that API, and then check the exact `SCOPE_...` and domain/tenant ACL. `orders:read` does not grant Billing access, nor does it allow reading another tenant's Orders.

**The AS and every RS must jointly enforce least privilege**: the AS restricts scopes by client/grant/consent/resource, while the RS restricts scopes by route/action and verifies audience/issuer/expiration/revocation. For service-to-service calls, avoid forwarding tokens to the wrong resource; use client credentials or policy-governed token exchange. With multiple APIs, caches must be partitioned by AS/RS/audience, revocation events and sender-binding must be context-accurate, and AS outages must never cause the system to fail open.

**A correct implementation must be verified with a token × API × scope matrix, raw Bearer integration tests, cross-API replay/tenant ACL security cases, cache/AS failure tests, and zero credential leaks**, rather than just `authenticated()` unit tests or a single happy-path request.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax, authorization code/client credentials, token responses, and client registration.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, Resource Server context, scope, audience, and caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and resource-bound access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/service access token exchange.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protected resource responses, `WWW-Authenticate`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation state.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims including `aud`; used for comparison with opaque introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token protection, and OAuth threat model.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449).
- [Spring Security — OAuth 2.0 Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, `SCOPE_` authority, customizing validation.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, request matchers, and authorization policies.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and service-layer checks.
- [Spring Security — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `jwt()`, and tests.

**Note on versions and examples:** Spring Security/Boot APIs, annotation support, and introspector constructors may vary by BOM; the AS client policy configs and domain helpers in this lesson are **pseudocode or illustrative skeletons**, not a complete schema of any AS vendor. You must complete imports, bean wiring, HTTP client credentials, URI validation, timeouts, error mapping, and integration tests per your project before production deployment. This is a **STEP 4** lesson and does not replace the **STEP 6** expert review.
