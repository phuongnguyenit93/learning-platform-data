# Boundaries Between APIs

> **Chapter:** Multiple Resource Servers  
> **Lesson:** Boundaries Between APIs  
> **Scope:** OAuth 2.0 opaque access tokens, Authorization Server (AS), multiple Resource Servers (RS), RFC 7662 Token Introspection, audience/scope/issuer, Spring Security Resource Server, API gateways, and microservices.  
> **Goal:** Design and test **trust boundaries between APIs** so that a token issued for Orders cannot be used automatically at Billing, data and permissions of one RS cannot be reused at another RS, while properly distinguishing token forwarding, token exchange, service-to-service authorization, caching, tenants, sender binding, and identity propagation.

## 1. What is an “API boundary”?

An **API boundary** is the boundary at which a service must re-establish trust conditions before accepting a request and allowing access to **that service's own** resources.

For example, suppose there are three APIs:

```text
Orders API  -> xem và sửa đơn hàng
Billing API -> xem hóa đơn và quản lý thanh toán
Profile API -> xem hồ sơ người dùng
```

All three may trust the same Authorization Server and receive **opaque access tokens**, but **a token that is active at the AS should not be assumed to be allowed for use at all three**.

For example:

```text
Token T_orders:
  active = true
  audience = https://api.example.com/orders
  scope = orders:read
  subject = alice

Orders API  => có thể nhận T_orders để kiểm quyền đọc đơn
Billing API => phải từ chối T_orders nếu không có Billing audience
Profile API => phải từ chối T_orders nếu không có Profile audience
```

This is not just about network organization or code packages. An API boundary is a **security contract** encompassing issuer, audience, scope, subject/tenant, data ownership, transport, credentials, and the metadata the AS allows an RS to see.

## 2. Why do we still need to separate boundaries with the same Authorization Server?

One AS may serve hundreds of OAuth clients and many RSs. The AS confirming that a token is “active” does not mean every RS is a valid recipient.

If an API only does:

```text
T -> AS introspection -> active=true -> ALLOW
```

then any active token belonging to the same ecosystem risks becoming a **global pass**.

The correct flow should be close to:

```text
T -> AS introspection / trusted cached result
  -> active=true
  -> đúng issuer
  -> đúng audience của API này
  -> scope/entitlement phù hợp hành động
  -> đúng principal/tenant/owner
  -> sender binding đúng nếu cần
  -> ALLOW hoặc DENY
```

The **set of active tokens** is usually larger than the **set of tokens allowed to call an API**. Restricting this set is the core of an API boundary.

## 3. Diagram of three Resource Servers with separate boundaries

```mermaid
flowchart LR
    Client[OAuth client] -->|Bearer token cho Orders| Gateway[API gateway]
    Gateway --> Orders[Orders Resource Server]
    Gateway --> Billing[Billing Resource Server]
    Gateway --> Profile[Profile Resource Server]
    Orders -->|introspect, RS credential Orders| AS[Authorization Server]
    Billing -->|introspect, RS credential Billing| AS
    Profile -->|introspect, RS credential Profile| AS
    Orders --> ODB[(Orders DB)]
    Billing --> BDB[(Billing DB)]
    Profile --> PDB[(Profile DB)]
```

The diagram should be read in two directions:

1. **Inbound:** the gateway routes the request to the target API; that API validates the token according to **its own policy**.
2. **Outbound introspection:** each RS calls the AS using a trusted credential/registration dedicated to that RS; the AS may return different projections depending on the caller.
3. **Data:** each API checks owner/tenant and permissions against the data it manages, without blindly trusting another API's decisions.
4. **Internal calls:** if Orders calls Billing, it must have a **credential permitted by Billing**, rather than forwarding the Orders token as-is by default.

The gateway helps with routing, TLS, or edge policies; **it does not automatically erase the backends' trust boundaries**.

## 4. Four identities to distinguish in a request

Consider a browser calling the Orders API:

| Value | Example | Meaning |
| --- | --- | --- |
| **End-user subject** `sub` | `orders-alice-4d2` | Subject, which may be the end user |
| **OAuth client** `client_id` of the token | `storefront-web` | Application requesting/receiving the token |
| **Resource Server** | `orders-rs` | API protecting the resource |
| **Introspection caller** | `orders-rs-introspect-client` | Identity/credential used by the RS to query the AS |

These values are **not automatically identical**. One `storefront-web` may serve many users. One `orders-rs` may act both as an RS when receiving inbound requests and as **another OAuth client** when calling Billing or calling introspection.

When testing, use the exact role names instead of a generic `clientId` variable for the token-issuing client, the handling RS, and the introspection caller.

## 5. RFC 9700 contract: audience must be checked at the Resource Server

[RFC 9700, `2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3) sets out the Best Current Practice: privileges associated with access tokens should be restricted to the minimum necessary, and in particular tokens **should be audience-restricted** to a specific RS or a small set of RSs.

With an audience-restricted token, **each RS must verify** that the token is intended for it and **must reject** the request if the audience does not match.

```text
AS issues token for Orders only.
Orders accepts based on Orders audience and other checks.
Billing receives same token.
Billing checks intended recipients.
Billing rejects even if active=true.
```

This applies to **opaque tokens** as well: the audience can be returned by the AS via the **introspection response**, or the AS can have a caller-specific introspection contract strong enough to bind the token to the RS.

**Do not misunderstand:** `active:true` is not a field meaning “valid for every resource server”.

## 6. RFC 8707: using resource indicators to request the right token

[RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html) defines the `resource` parameter so a client can indicate the API where it wants to use the token.

Example of a client requesting a token for Orders:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
&resource=https%3A%2F%2Fapi.example.com%2Forders
&scope=orders%3Aread
```

In an actual form request, the fields are joined into a valid form-urlencoded body; line breaks in the example are only for readability.

The AS can issue an opaque token with an effective audience corresponding to Orders. `resource`:

- Must be an absolute URI per RFC 8707, without a URI fragment.
- Should be specific enough to distinguish the API.
- May be an identifier URI, not necessarily a directly callable endpoint in all cases.
- Is processed by the AS according to policy; not every resource a client requests will be accepted by the AS.
- May appear multiple times, though multi-resource tokens carry their own risks.

**Do not use `scope` as a complete replacement for audience**; `orders:read` only states the action, not always proving the target resource.

## 7. Resource URI, route, and audience value do not always match literally

A system might have:

```text
External URL:   https://api.example.com/v2/orders/123
Resource value: https://api.example.com/orders
Gateway route:  /v2/orders/**
Backend host:   http://orders.svc.cluster.local:8080
Audience:       https://api.example.com/orders
```

This **can be valid** if the AS and RS agree on the resource identifier as a **logical identifier**.

Note:

- Do not use the backend pod DNS as the expected audience just because the final HTTP request goes through that pod.
- Do not take a client-controlled `Host` header as the expected audience.
- If the AS maps `resource` to a different audience string, the RS must know the trusted mapping.
- URL normalization must follow an explicit contract, without loose `startsWith` or substring matching.
- Changing an API version route does not necessarily change the audience; an explicit migration decision is needed.
- The broader the resource URI (for example, just `https://api.example.com/`), the weaker the boundary between Orders and Billing.

**Audience is a recipient constraint**, not a “close enough” URL match.

## 8. RFC 7662: the AS may return different responses to different RSs

[RFC 7662, `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) allows the AS to **respond differently to different protected resources** when they introspect the same token.

Example of a policy-valid model:

```text
Orders introspection caller:
  T -> active=true
       scope=orders:read
       sub=orders-pairwise-7a1

Billing introspection caller:
  T -> active=false
```

Or if T was intentionally issued for multiple APIs:

```text
Orders caller:
  active=true, scope=orders:read, sub=orders-pairwise-7a1

Billing caller:
  active=true, scope=billing:read, sub=billing-pairwise-2c9
```

The AS can limit the scopes and identity metadata each RS receives to protect privacy. Therefore, **an introspection result cannot be assumed to be global regardless of who calls**.

A cache or shared service that uses the token as the key while ignoring the RS identity risks turning an Orders projection into a Billing projection, breaking both authorization and privacy.

## 9. `active:false` does not always only mean a revoked token

According to RFC 7662, when an RS caller is permitted to call the introspection endpoint but **the token is inactive, does not exist, or the RS is not allowed to view that specific token**, the AS must return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Hence Billing may receive `active:false` when introspecting a token intended only for Orders, even though Orders receives `active:true`.

Distinguish:

| Observation from AS | Meaning |
| --- | --- |
| HTTP 200, `active:true` | Token is usable per the AS contract **for that caller**, still subject to RS policy checks |
| HTTP 200, `active:false` | Do not use the token at this RS; cannot infer the specific reason |
| HTTP 401 from AS | The **RS introspection caller's** credential is wrong/unauthenticated |
| AS 429/503/timeout | Cannot reach a trusted conclusion; fail closed |
| Malformed response | Contract error; do not create a principal |

**Do not call a token “globally revoked”** solely from an `active:false` at Billing; it may simply not be permitted to view an Orders token.

## 10. Boundaries must check multiple layers, not just `aud`

A request into Orders should satisfy:

```text
1. HTTP Bearer transport accepted by Orders security chain.
2. AS trusted, active=true, token not expired/revoked.
3. Intended audience includes Orders, or equivalent validated AS contract.
4. Required scopes/permissions for action are present.
5. Principal kind (user / machine / delegated) fits endpoint.
6. Tenant context is trusted and matches resource.
7. Owner / ACL / row-level policy permits this object.
8. Sender-binding proof checked where applicable.
9. Response contains only data Orders is authorized to expose.
```

A token with audience Orders and scope `orders:read` **still cannot read every order**. Audience only restricts the API receiving the token; scope only restricts the action; owner/tenant ACLs further restrict the object.

Conversely, a valid owner/tenant cannot fix a token revoked by the AS or carrying a Billing audience.

## 11. Token substitution: when one API's token is used at another API

Suppose an attacker has a token:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

The attacker sends:

```http
GET /api/billing/invoices HTTP/1.1
Authorization: Bearer <orders-token>
```

Billing is vulnerable if its code only checks:

```java
if (introspectionResult.active()) {
    return invoiceData;
}
```

Correct Billing code must check:

```text
is active AND audience contains Billing
AND scope contains billing:read
AND caller allowed for requested invoice
```

If audience is **not** checked, this is a form of **access-token substitution / cross-resource token reuse**. Same AS, same `sub`, and same credential issuer do not allow Billing to skip audience validation.

## 12. Multi-audience tokens: valid in some cases, but they expand the blast radius

RFC 8707 allows a client to request multiple `resource` values, while also warning that a bearer token with multiple intended recipients can be used by one RS to call another RS, requiring a high level of trust between them.

Example:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing"
  ],
  "scope": "orders:read billing:read"
}
```

If Orders receives a Bearer token, Orders **is capable of sending that token to Billing** with the same permissions in the token. If Orders is compromised or logs leak the token, the attacker gains another access path.

When designing:

- Prefer **separate tokens per audience** whenever feasible.
- If multi-audience is mandatory, strictly limit the number of RSs and scopes.
- Evaluate the trust level among the RSs; each RS can see the overall token.
- Do not assume all RSs operate at the same trust level.
- Consider DPoP/mTLS sender constraints to limit the use of stolen tokens.
- Keep owner/tenant checks in place at every API.

**Do not confuse “the AS allows multiple audiences” with “this architecture is low risk”.**

## 13. Scopes should be clearly namespaced by API

Overly generic scopes:

```text
read
write
admin
```

create risk because Billing might interpret `read` differently from Orders. A cleaner model to enforce is:

```text
orders:read
orders:write
orders:cancel
billing:invoice:read
billing:payment:write
profile:read
```

Benefits:

- Permission rules stay clear within the domain.
- Reduces confusion between permissions of different RSs.
- Easier to understand for audits and consent.
- Tests can verify that Orders does not accept `billing:invoice:read` as permission to read Orders.
- Resource indicators and scopes can be combined to restrict privilege.

However, **a scope prefix does not replace audience**. If Billing has a bug that sees `orders:read` and lets it pass, namespacing alone cannot fix it without proper policy.

## 14. Distinguishing scope, role, tenant, and ownership

| Condition | Example | Primary check location |
| --- | --- | --- |
| Audience | `aud=Orders` | AS contract or Orders RS introspector validator |
| Scope | `orders:read` | Spring Security HTTP/method authorization |
| Internal role | `merchant-support` | Trusted entitlement service / AS mapping |
| Tenant | `tenant-A` | Trust context + domain query |
| Owner | `owner=alice` | Orders DB/ACL |
| Session/device | `device-123` is locked | AS/session state or domain policy |
| Request intent | `PATCH` vs `GET` | Route/method security |
| Data sensitivity | Order contains PII | Field-level data policy |

**An OAuth access token does not by itself prove that the user owns every resource with the same audience**. The API boundary must enforce both **coarse-grained** (scope/role) and **fine-grained** (owner/ACL) permissions.

## 15. `sub`, `client_id`, and pairwise identifiers across RSs

The AS may return the same subject or different pseudonymous subjects for Orders and Billing:

```text
Orders: sub=orders-user-8f31
Billing: sub=billing-user-29ac
```

This can be an intentional **privacy** design per [RFC 7662, `5](https://www.rfc-editor.org/rfc/rfc7662.html#section-5).

Do not:

- Compare `sub` from Orders and Billing and assume they must be equal.
- Put a global user subject into all service logs just to “make joining easier”.
- Return the raw introspection JSON downstream.
- Use `client_id` instead of `sub` when determining the owner of an order/invoice.
- Attach an email as the subject key across APIs when unnecessary.

If a business workflow needs to link a user across APIs, use a **controlled mapping service or delegation contract**, without breaking pairwise identity by exporting global metadata.

## 16. Each RS should have its own introspection credential when feasible

Example registrations:

```text
orders-rs-introspect-client -> /introspect; allowed view Orders tokens
billing-rs-introspect-client -> /introspect; allowed view Billing tokens
profile-rs-introspect-client -> /introspect; allowed view Profile tokens
```

This separation reduces the blast radius:

- Leaking Orders credentials does not automatically allow introspecting Billing tokens.
- The AS can apply per-caller token disclosure policies.
- Audit logs record accurately which protected resource queried the token.
- Rotating or revoking one RS's credential does not have to disrupt all APIs.
- Cache namespaces align with caller identity.

**The constraint is not merely renaming `client-id`.** The AS must actually authenticate and **authorize** the caller to the introspection resource/tokens, per RFC 7662.

Do not use a single super-privileged credential across the entire system solely for configuration convenience without a documented rationale/threat model and compensating controls.

## 17. Introspection request: the token belongs to a different client than the RS credential

Client → Orders:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
```

Orders → AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<orders-access-token>
```

There are two separate secrets:

1. **Bearer access token** presented by the client to Orders.
2. **Introspection caller credential** used by Orders so the AS allows it to query the token.

Do not send raw tokens in URL query parameters. Do not forward the RS Basic secret downstream. TLS trust/hostname checks, redirects, and egress allowlists must match the registered AS.

If the AS returns HTTP 401 because the introspection caller secret is wrong, that is an RS–AS error, **not evidence that the user token has been revoked**.

## 18. “Same service namespace” does not mean the same trust boundary

In Kubernetes:

```text
orders.default.svc.cluster.local
billing.default.svc.cluster.local
profile.default.svc.cluster.local
```

Services may share a cluster, namespace, service mesh, or development team. However:

- A compromised pod can call other services.
- Network ACLs can be misconfigured.
- The API gateway can misroute requests.
- Internal HTTP headers can be forged.
- One service may handle more sensitive financial data than another.
- Different JWT/opaque token types do not remove the need to check resource scope either.

**Network locality ≠ authorization.** A service on a private network still needs proper credentials, audience, scope, and access policies when performing sensitive actions.

mTLS service identity is a good layer for caller authentication, but it does not always represent **user-level authorization** and does not automatically verify owner/tenant.

## 19. If the gateway validates tokens, what does the backend still need to do?

There are three common architectures:

| Architecture | Characteristics | Risks to check |
| --- | --- | --- |
| **Gateway routes only, RS introspects** | Each API owns its policy/token validation | AS load and consistency across APIs |
| **Gateway authenticates centrally, RS checks claims/permissions** | Edge verifies token, passes identity across internal trust boundary | Header forgery, overly broad gateway audience, backend skipping ACLs |
| **Gateway/token exchange + RS validates downstream token** | Gateway obtains token with backend's audience | Complexity, session/delegation, and exchange policy |

No single pattern fits every system. If the gateway is the only place enforcing bearer authentication:

- The backend must **not be directly callable** by clients bypassing the gateway, or must have an equivalent authentication mechanism.
- The identity context must be **signed/bound to a trusted gateway**, never trusting raw `X-User-Id` from the Internet.
- The gateway must select the right policy per RS, rather than letting every active token pass.
- The backend must still enforce **business owner/tenant/ACL** checks.
- The gateway and backend must agree on scope, audience, expiry, and revocation/caching SLOs.

**Gateway `200 authorized` is not a universal permission for every downstream endpoint.**

## 20. Why forwarding the Orders token as-is to Billing is wrong by default

Anti-pattern flow:

```mermaid
sequenceDiagram
    participant Client
    participant Orders
    participant Billing
    participant AS

    Client->>Orders: Bearer T_orders
    Orders->>AS: introspect T_orders
    AS-->>Orders: active=true, aud=Orders
    Orders->>Billing: Bearer T_orders
    Billing->>AS: introspect T_orders
    AS-->>Billing: active=false hoặc aud=Orders
    Billing-->>Orders: DENY
```

**This is the correct behavior if `T_orders` was not issued for Billing.** Orders must not alter headers or “read metadata and rewrite the audience” to force Billing to accept the token.

For Orders to call Billing legitimately, you can use:

- **Client credentials:** Orders requests an app-token dedicated to Billing to perform an approved system operation.
- **Token exchange / on-behalf-of:** Orders exchanges a permitted token at the AS for a delegated token with the proper Billing audience/scope.
- **Dedicated service delegation:** use a domain authorization mechanism with appropriate authentication and auditing.

Choose the pattern based on whether Billing needs to know **the Orders application** or also needs to know **the authorized user Alice**.

## 21. RFC 8693: token exchange when calling downstream on behalf of a user

[RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html) allows a client to present a subject token (and optionally an actor token) to request a security token suitable for a downstream resource.

Illustrative flow:

```mermaid
sequenceDiagram
    autonumber
    participant Alice as User/Client
    participant Orders as Orders API
    participant AS as Authorization Server
    participant Billing as Billing API

    Alice->>Orders: Bearer T_orders (aud Orders)
    Orders->>Orders: Validate T_orders, authorize operation
    Orders->>AS: Token exchange subject_token=T_orders, resource=Billing, scope=billing:invoice:read
    AS->>AS: Verify grant, caller Orders, delegation, requested audience
    AS-->>Orders: T_billing (aud Billing, limited scope)
    Orders->>Billing: Bearer T_billing
    Billing->>AS: Introspect T_billing using Billing caller credentials
    AS-->>Billing: active=true, aud Billing, delegated context
    Billing->>Billing: Verify scope + owner/tenant/actor policy
    Billing-->>Orders: Authorized invoice data
```

**The AS must check whether Orders is authorized to request an exchange.** Orders cannot mint `T_billing` itself or swap scopes with arbitrary strings.

RFC 8693 defines the protocol; semantics for **user delegation, act-as, audit actor, token lifetime, and revocation propagation** require an explicit AS/application contract.

## 22. Minimal HTTP token exchange and checks

An example with `subject_token`:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-exchange-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<orders-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.com%2Fbilling
&scope=billing%3Ainvoice%3Aread
```

The form fields above are shown across multiple lines for readability; a real client must encode and send a valid body. The `<orders-exchange-client-credentials>` credential is **Orders' credential acting as an OAuth client**, not the user's HTTP Bearer token, and may differ from the introspection credential.

The AS response may include:

```json
{
  "access_token": "<new-opaque-billing-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "billing:invoice:read"
}
```

**Do not assume the AS supports token exchange.** You must check the endpoint, OAuth client authorization, scopes/resources, actor/subject semantics, and error responses. In particular, do not assume the output token will mechanically carry every claim of the input token.

## 23. Exchange does not automatically create tight revocation coupling between two tokens

An important nuance of RFC 8693:

- Token exchange is **a new token issuance event**.
- It does not necessarily invalidate the input token.
- **Revoking the input token does not automatically revoke all output tokens** by protocol default.
- The output token may have a different expiry and different subject/actor metadata.
- The AS/deployment must define **delegation lineage, expiry limits, and revocation propagation** if the business requires them.

Example:

```text
12:00  T_orders issued, expires at 12:30.
12:05  Orders exchanges for T_billing, expires at 12:08.
12:06  T_orders revoked.
12:06  Does T_billing immediately revoke? Depends on AS policy, not guaranteed.
```

If the requirement is “logging out / revoking Alice cuts off all downstream access”, you must verify whether **output tokens** are revoked or bounded by lineage and SLO. Do not promise that token exchange automatically resolves graph-wide revocation.

## 24. OBO: subject, actor, and confused deputy

A request where “Orders calls Billing on behalf of Alice” contains multiple pieces of information:

```text
End-user subject: Alice
Acting service: Orders
Target resource: Billing
Requested action: billing:invoice:read
Business intent: invoice linked to Alice's order
```

An AS/token exchange profile may represent the actor through `act` metadata or another mechanism. Billing needs to check:

- Which user is being represented?
- Which service is acting on their behalf?
- Is Orders authorized to be delegated that action?
- Does the resource/tenant/billing account belong to the user?
- Does the scope match the action?
- Was the token issued for Billing, not Orders?

A **confused deputy** occurs when a more privileged service is tricked into performing an action that the real caller is not allowed to perform. Avoid using a “Billing admin” service credential to execute every user-driven request without user authorization and auditing.

## 25. Client credentials: when downstream only needs service identity

Not every inter-API call requires end-user delegation. For example, Orders sends an approved accounting event:

```text
Orders service -> Billing
grant_type=client_credentials
resource=Billing
scope=billing:reconcile
client identity=orders-worker
```

Billing checks:

1. Access token is active.
2. Audience is Billing.
3. `billing:reconcile` authority.
4. OAuth client/workload identity is in the allowlist/entitlements.
5. Request payload/transaction is valid under the business contract.
6. Do not infer a user owner from `client_id=orders-worker`.

If a Billing API is user-only, do not let a service token pass just because it shares a similar scope name. A **principal kind policy** is needed: user, machine, and delegated have distinct boundaries.

Do not set `sub=client_id` and treat it as a real user unless the AS defines that semantics.

## 26. Boundary between transport identity and application identity

An mTLS service mesh can verify:

```text
TLS peer identity = spiffe://cluster/ns/orders/sa/orders-service
```

An OAuth token can verify:

```text
sub = orders-pairwise-alice
aud = Billing
scope = billing:invoice:read
actor = Orders service (nếu AS profile cung cấp)
```

The two layers do not overlap completely:

| Layer | What it proves | What it does not automatically prove |
| --- | --- | --- |
| mTLS peer | Connection comes from a workload with a trusted cert | End-user has permission to read invoice 123 |
| OAuth access token | Token is active and has audience/scopes per the AS | Current TCP caller is the right workload if a bearer token can be copied |
| DPoP/mTLS-bound token | Proof/cert matches confirmation | Owner/tenant of every invoice |
| Domain authorization | Owner/tenant/business policy | Token issued by trusted AS if authentication is skipped |

You can combine mTLS workload identity with OAuth token context, but matching/caller binding must be checked per policy; do not treat mTLS alone as permission to access user data.

## 27. Bearer, DPoP, and mTLS-bound tokens across multiple APIs

A Bearer token has the property that **anyone holding the token can present it** to any RS where the token is valid. When multiple RSs share the same audience, the blast radius grows.

With DPoP (RFC 9449):

- An access token can be bound to a key thumbprint `cnf.jkt`.
- The RS needs to verify the DPoP proof signature, public key, `htu`/`htm`, `ath`, freshness, `jti`, and nonce where applicable.
- An Orders token exchanged for a Billing token may have a sender binding appropriate to **the Orders client calling Billing**, rather than blindly copying the proof from the original client.
- A DPoP proof for `GET /orders` cannot be reused as proof for `POST /billing`.

With mTLS (RFC 8705):

- An access token can be bound to a certificate thumbprint `cnf.x5t#S256`.
- Billing must verify that the client certificate of **the connection to Billing** matches the binding.
- TLS termination at a gateway/mesh requires a trust contract; do not read a cert thumbprint from an arbitrary Internet client-supplied header.

**Introspection returning `active:true` with `cnf` does not prove the current sender possesses the key.** It must be verified at the request boundary of the target API.

## 28. Issuer boundary: do not mix staging and production ASs

Example:

```text
https://auth-staging.example.com
https://auth.example.com
```

If Orders production accepts a staging token because both have `scope=orders:read`, this is an **issuer isolation** failure.

Each RS needs:

- An exact issuer allowlist / trust configuration.
- Corresponding introspection endpoint, client credentials, and TLS trust.
- Do not route to another issuer just because a token has a “stage” prefix.
- Do not accept an issuer from an untrusted `X-Issuer` header.
- Cache namespaces separated by environment/issuer/RS.
- Do not use a test `client_secret` in production.
- During an AS outage, do not try “whichever AS returns active” across independent issuers.

Because opaque tokens have no self-verifiable payload, an RS cannot determine a trusted issuer simply by decoding the token. Multi-issuer routing must rely on **verified context or trusted configuration**.

## 29. Multi-tenant boundary adds a fourth dimension

One Orders RS may serve multiple tenants:

```text
Issuer=Auth
Audience=Orders
Scope=orders:read
Tenant=tenant-A
Subject=alice
```

Client Alice sends:

```http
GET /api/orders/B-201 HTTP/1.1
Authorization: Bearer <token-for-tenant-A>
X-Tenant-Id: tenant-B
```

Orders must not use an untrusted `X-Tenant-Id` header to switch to tenant B if the principal/AS contract does not allow it.

Boundaries to check:

- Tenant in the token/AS projection or trusted membership mapping.
- Tenant of the resource.
- Tenant of the cache context and indexes/queries.
- Permissions when a user belongs to multiple tenants (how the active tenant is reliably selected).
- Tenant delegation when Orders calls Billing.
- Do not take a global `sub` and infer the tenant everywhere.

**A valid Orders audience is still not enough** when the target object belongs to another tenant.

## 30. Owner/ACL: crossing a boundary must not skip resource checks

Suppose a token is valid for Orders:

```text
aud=Orders
scope=orders:read
sub=alice
tenant=tenant-A
```

Orders needs to query:

```sql
SELECT id, owner_subject, tenant_id, total_amount
FROM orders
WHERE id = :requested_order_id
  AND owner_subject = :trusted_subject
  AND tenant_id = :trusted_tenant;
```

When Orders calls Billing to retrieve the related invoice, Billing must still verify that the invoice is authorized under the delegated subject/actor/service policy; do not treat “Orders says it's allowed” as absolute truth.

A backend BFF/gateway or message broker can help carry context, but data and permission boundaries **do not transfer automatically**.

## 31. Introspection caching must be partitioned by RS caller

Because RFC 7662 allows per-RS projections, a cache key based only on the token is **insufficient** when multiple resource servers share a cache.

Wrong:

```text
cache[HMAC(T)] -> {active:true, scope:orders:read, sub:orders-alice}
Billing asks T -> cache hit Orders response
```

A sample key:

```text
issuer_id
  | introspection_caller_id
  | resource_server_id
  | expected_audience
  | trusted_tenant_context (nếu projection phụ thuộc tenant)
  | policy_version
  | HMAC-SHA256(K_cache, raw_access_token)
```

Principles:

- Do not store raw tokens in cache keys, logs, or metrics.
- Manage the HMAC key as a secret; do not use a short hash as a token surrogate.
- Positive cache TTL must not exceed `exp` if the AS returns this field.
- Expired cache TTL + AS outage = no trusted fresh principal.
- Do not reuse Orders' scope/projection for Billing.
- If the AS returns per-RS pairwise `sub`, caching must not break pairwiseness.
- Cache invalidation/revocation must reach all RS instances within the SLA.

**A shared cache that “saves 80% of introspection calls” can weaken the API boundary if its namespace is wrong.**

## 32. Revocation windows across APIs are not necessarily identical

A token is revoked by the AS at `t0`:

```text
Orders RS: cache TTL 5 seconds
Billing RS: cache TTL 60 seconds
Profile RS: no cache
```

If a token is multi-audience, the moment each RS observes `active:false` may differ. Thus APIs may make inconsistent decisions during the window after revocation.

Design guidelines:

- Define revoke-to-deny SLOs tailored to each API and risk profile.
- Calculate expiry and cache TTL according to each RS's limits.
- Use invalidation events when near real-time revocation is needed.
- Do not assume logout or revoking a refresh token automatically means all access tokens are revoked.
- Monitor AS replica lag and L1/L2 cache staleness.
- Test multiple RSs concurrently, not just a single endpoint.
- High-risk Billing operations may require fresh authorization.

**Audience restriction does not solve revocation; and fast revocation does not solve audience substitution.** These are two independent conditions.

## 33. Shared gateway cache and the risk of projection swapping

A gateway may cache introspection responses for all APIs. If it uses only the token fingerprint as the key:

```text
1. Client gửi T_orders qua gateway.
2. Gateway introspects cho Orders -> active=true.
3. Client gửi T_orders đến /billing.
4. Gateway cache hit active=true, route đến Billing.
5. Backend tin gateway -> có thể bỏ audience kiểm sai.
```

For a gateway to act as a trusted PDP/authorization proxy:

1. The cache key is bound to the **route/resource audience** and caller registration.
2. The gateway must have **per-API** policies, not just `active`.
3. The backend must not be directly reachable by bypassing the gateway.
4. Identity headers are protected end-to-end and client-supplied headers are stripped.
5. The backend continues checking owner/tenant/ACL.
6. AS per-RS projections and privacy are preserved.
7. Audit logs record policy decisions without logging raw tokens.
8. Tests for wrong-audience requests through the gateway return deny.

**A centralized auth architecture does not mean centralized “allow everything”.**

## 34. Boundaries in Spring Security: each application has its own resource-server policy

A separate Orders application may configure:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
```

A separate Billing service has different values:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: billing-rs
          client-secret: ${BILLING_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/billing
```

**Distinguish standard properties from custom ones:**

- `spring.security.oauth2.resourceserver.opaquetoken.*` are Spring Boot properties.
- `app.security.expected-issuer`/`expected-audience` are **application-specific**: there must be code binding them and enforcing the check.
- There is no guarantee that simply placing `expected-audience` in YAML will make Spring Security validate the audience automatically.
- Each RS must use the secret matching its AS client registration, via a secret manager or environment variables.

If declaring a custom `OpaqueTokenIntrospector` bean, verify that it actually uses the corresponding URI, client credentials, and audience, rather than accidentally bypassing auto-configuration.

## 35. Java: audience validator for opaque introspection

A minimal decorator for Orders:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceBoundIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        if (principal == null || principal.getAttributes() == null) {
            throw new BadOpaqueTokenException("Invalid introspection principal");
        }

        Object audience = principal.getAttribute("aud");

        boolean allowed = (audience instanceof String value
                && expectedAudience.equals(value))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!allowed) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        // Không tự thêm scope, role hoặc user metadata.
        return principal;
    }
}
```

**Assumed contract:** The AS returns `aud` as a String or collection; if absent, the wrapper **fails closed**. RFC 7662 treats `aud` as optional, so if the AS uses a **caller-specific `active`** mechanism without emitting `aud`, another trust contract proven via integration tests is required — do not simply turn off audience enforcement.

This wrapper **does not check issuer/expiry/tenant/DPoP itself** and is not a complete production policy; those conditions must be handled by the AS/RS per the contract.

## 36. Instantiating an independent delegate to avoid circular dependency

With builder-compatible Spring Security APIs:

```java
@Configuration(proxyBeanMethods = false)
class OrdersIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersOpaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String rsSecret,
            @Value("${app.security.expected-audience}")
                String audience) {

        OpaqueTokenIntrospector http =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(rsClientId)
                .clientSecret(rsSecret)
                .build();

        return new AudienceBoundIntrospector(http, audience);
    }
}
```

**The snippet requires imports and a Spring Security/Boot BOM matching the actual release.** Do not inject an `OpaqueTokenIntrospector` into the `@Bean OpaqueTokenIntrospector` itself without a separate qualifier/delegate; it can create a circular dependency.

To confirm the code uses the right bean:

- Send a raw `Authorization: Bearer test-T` through the Spring filter.
- Have the AS stub return `active=true` but `aud=Billing`.
- Orders must reject it.
- Verify the AS stub received the request using the **Orders introspection client**.
- If a test only uses `.with(opaqueToken())`, it skips this introspector/validator.

## 37. Multiple `SecurityFilterChain` beans in one Spring Boot process

Sometimes Orders and Billing live in the **same JVM** on different routes. In that case, each chain can use a different introspector:

```java
@Configuration(proxyBeanMethods = false)
class MultiApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
                OpaqueTokenIntrospector orders) throws Exception {

        http.securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(orders)));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain billingChain(
            HttpSecurity http,
            @Qualifier("billingIntrospector")
                OpaqueTokenIntrospector billing) throws Exception {

        http.securityMatcher("/api/billing/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/billing/**")
                    .hasAuthority("SCOPE_billing:invoice:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(billing)));

        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

This is a **reference template**; a real application needs full imports and policies for CSRF/CORS, actuator, health/management, API versioning, and endpoint-specific rules.

Crucial points:

- `securityMatcher` **selects the entire filter chain**.
- `requestMatchers` **determines authorization within the selected chain**.
- Chains are evaluated by `@Order`; **first matching chain wins**.
- If no chain matches, a request may not be protected by Spring Security.
- A `denyAll` fallback helps prevent new routes from becoming accidentally public.
- `ordersIntrospector` and `billingIntrospector` must use different caller credentials/audiences.

**Do not copy a generic `anyRequest().authenticated()` chain and place it before the two specialized chains**, as it can match first and break per-API policy separation.

## 38. Matcher pitfalls: overlapping URLs and unprotected routes

Dangerous scenarios:

```text
/orders/** and /orders-admin/**  -> naive prefix confusion
/api/** first, /api/billing/** second -> broad chain captures Billing
/api/v1/orders/** protected; /api/v2/orders/** forgotten
/actuator/** or /internal/**  -> accidentally exposed
/graphQL route can reach Billing data via Orders resolver
```

Tests must cover:

- Happy-path routes for each API.
- Wrong audience on every route.
- Similar paths and encoded/normalized variants.
- Old/new API versions and trailing slashes.
- OPTIONS/preflight per CORS policy.
- Admin, actuator, diagnostics, export/download, and batch routes.
- Fallback for unknown routes.
- Reverse proxy path rewriting and forwarded headers.
- No route bypasses the security chain due to a mismatched matcher.

**A token rejected at `/api/billing/**` but accepted at `/internal/billing/**` is still a boundary failure.**

## 39. Outbound client: do not grab inbound `Authentication` arbitrarily

An anti-pattern in Orders:

```java
String token = extractBearerTokenFromCurrentRequest();
webClient.get()
    .uri("https://api.example.com/billing/invoices")
    .headers(h -> h.setBearerAuth(token))
    .retrieve();
```

The code **forwards the Orders token directly** to Billing. If the Orders token lacks the Billing audience, Billing must reject it; if the token happens to be multi-audience, Orders has just been handed a broader cross-API privilege that may not be needed.

Replace with a clearly designed interface:

```java
interface BillingCredentialProvider {
    String obtainBillingTokenFor(BillingCallContext context);
}
```

That provider must perform **client credentials** or **token exchange** via the AS with appropriate scopes/resource/actor, validate the token response, and store credentials securely.

**Building raw token strings manually is not recommended**; in real Spring apps you can use OAuth2 Client support / authorized client manager or a controlled token exchange library, though different extensions/versions require testing.

## 40. Outbound HTTP clients and SSRF/token leakage

Even with a Billing token carrying the right audience, if the target URL is user-controlled:

```text
User submits:
  callback_url = https://evil.example/collect

Orders creates Billing token T_billing.
Orders sends Authorization: Bearer T_billing to callback_url.
```

The access token is leaked.

Outbound boundaries:

- Obtain Billing URLs from trusted service discovery/config, not from unvalidated requests.
- Egress allowlists and DNS/TLS hostname verification.
- Do not follow cross-origin redirects with Bearer tokens or RS secrets.
- Do not log full HTTP `Authorization` headers.
- Minimum scopes and TTL for downstream tokens.
- Keep token exchange / client credential services least-privileged, not “admin all billing”.
- Do not attach the inbound token to every HTTP request by default via a global interceptor.

**An audience-scoped token is still a secret**; its transport path to the intended recipient must be protected.

## 41. Identity headers: trust only across an authenticated trust boundary

An edge proxy might forward:

```http
X-Authenticated-Subject: orders-sub-42
X-Authenticated-Tenant: tenant-A
X-Authenticated-Scope: orders:read
```

If the backend allows Internet clients to send these headers directly, an attacker can spoof identity/scopes.

A contract must be in place:

1. The edge/gateway strips reserved header names from untrusted requests.
2. The gateway adds headers **only after** verifying the token has the right audience.
3. The backend cannot be called bypassing the gateway, or authenticates peers via mTLS / signed messages.
4. Claims include integrity, audience/expiry, and replay controls if using signed assertions.
5. The backend performs its own owner/tenant/ACL checks.
6. Audit logs record the gateway identity and downstream service identity.
7. Key rotation and fail-closed behavior when headers are missing or invalid.

Do not convert headers directly into an `OAuth2AuthenticatedPrincipal` without verifiable security provenance.

## 42. Cross-API data leakage via logging, tracing, and analytics

Different RSs may receive different projections:

```text
Orders: sub=orders-pairwise-42, scope=orders:read.
Billing: sub=billing-pairwise-77, scope=billing:invoice:read.
```

If a shared observability system automatically logs every introspection response alongside raw tokens or global subjects, it can **defeat the privacy purpose of per-RS projections**.

Do not log:

- Raw access tokens / refresh tokens or Basic AS credentials.
- Complete introspection JSON payloads.
- Emails, usernames, global `sub`, or raw tenant IDs as high-cardinality metric labels.
- Inbound or outbound `Authorization` headers.
- DPoP proof JWTs or mTLS private key material.
- Downstream credentials inside exceptions.

Metrics should be categorical:

```text
introspection_result{resource_server="orders", outcome="active"}
introspection_result{resource_server="billing", outcome="inactive"}
audience_rejection_total{resource_server="billing"}
cross_api_policy_denials_total{resource_server="orders"}
outbound_token_exchange_total{target="billing", result="success"}
```

These are illustrative metric names, not built into Spring automatically. If subject correlation is needed, use a controlled mapping/HMAC governed by purpose and retention rules.

## 43. HTTP 401, 403, and AS errors: distinguishing by boundary

| Situation | At the receiving API | Meaning |
| --- | --- | --- |
| Missing token | Usually `401` | Unauthenticated |
| Token `active:false` | Usually `401 invalid_token` | No authenticated principal created |
| Token active but wrong audience | Reject authentication/policy per config | Not a valid recipient |
| Token active, right audience, missing scope | Usually `403 insufficient_scope` | Authenticated, insufficient action privilege |
| Sufficient scope, wrong owner/tenant | `403` or `404` per privacy policy | Resource-level deny |
| AS introspection 401 | Return no data; infra/caller credential error | Do not conclude user token is revoked |
| AS 429/503/timeout | Fail closed, clear error mapping | Unable to verify |
| Token exchange returns `invalid_target` | Orders must not fall back to another audience | AS rejected the resource |

**Do not insist every network outage must return 401.** The public status may depend on the Spring Security exception handler; the invariant is **no protected data is returned and no fake principal is created**.

## 44. Threat model: six ways a boundary is broken

**1. Token substitution** — Billing only checks `active:true`, without checking `aud`.

**2. Scope confusion** — Billing uses a generic `read` scope, mistakenly accepting an Orders token.

**3. Credential over-sharing** — RSs share a single introspection caller allowed to view all tokens; a compromised RS can introspect metadata of other systems.

**4. Cache poisoning / cross-projection** — A shared cache keyed only by token returns Orders metadata to Billing.

**5. Confused deputy / token forwarding** — Orders uses Billing service privileges to perform an action the user was not authorized for, or forwards a wrong-audience token.

**6. Gateway bypass** — The backend trusts `X-User-Id` without authenticating the gateway, and an attacker calls the backend directly.

**The defenses differ**; no single “validate OAuth token” layer automatically solves all six.

## 45. Cross-API test matrix: positive/negative cases

Suppose `T_O` is an Orders token, `T_B` is a Billing token, and `T_OB` is an AS-approved multi-audience token.

| # | Input and flow | Expected |
| --- | --- | --- |
| 1 | `T_O` → Orders GET, scope Orders read | May pass after ACL |
| 2 | `T_O` → Billing GET | DENY wrong audience |
| 3 | `T_B` → Billing GET, scope Billing read | May pass after ACL |
| 4 | `T_B` → Orders GET | DENY wrong audience |
| 5 | `T_O` → Profile GET | DENY |
| 6 | Active token from AS without `aud` when RS requires it | DENY |
| 7 | `aud` is String Orders | Orders accepts if other conditions pass |
| 8 | `aud` is list containing Orders | Per multi-audience policy |
| 9 | `aud` is list with Billing only | Orders DENY |
| 10 | Audience `/orders-admin` similar to Orders | DENY unless exact |
| 11 | Staging token → prod Orders | DENY wrong issuer |
| 12 | Prod token → staging Billing | DENY |
| 13 | User A tenant A token → Orders A object | May pass |
| 14 | User A tenant A token → Orders tenant B | DENY |
| 15 | User A token → user B's order in same tenant | DENY |
| 16 | Service `client_credentials` token → user-only route | DENY per principal-kind policy |
| 17 | User token → machine-only reconcile | DENY if not permitted |
| 18 | Orders token with `orders:read` only → Orders POST | DENY insufficient scope |
| 19 | Billing token with `billing:invoice:read` only → Orders GET | DENY |
| 20 | Token `active:false` returned by AS | DENY |
| 21 | AS 401 introspection caller | Fail closed, report RS–AS error |
| 22 | AS timeout | Fail closed, no data |
| 23 | Orders RS introspects `T_O` | AS returns Orders projection |
| 24 | Billing RS introspects `T_O` | `active:false` or policy-approved projection |
| 25 | Shared cache Orders metadata → Billing | **No cross-RS hit** |
| 26 | Shared cache staging/prod issuers | No cross-env hit |
| 27 | Shared cache tenant A/B | No cross-tenant hit |
| 28 | Positive cache past `exp` | Do not reuse |
| 29 | Revoke `T_O` while Orders cache still within TTL | Only within revocation SLO |
| 30 | AS outage + expired cache | Fail closed |
| 31 | Orders forwards `T_O` as-is to Billing | Billing DENY |
| 32 | Orders requests `T_B` via exchange, audience Billing | Billing may pass if policy matches |
| 33 | Exchange requests scope broader than grant | AS denies/narrows per contract |
| 34 | Exchange caller Orders not permitted to exchange | AS denies |
| 35 | Revoke `T_O` after issuing `T_B` | Per explicit revocation propagation policy |
| 36 | Orders service credential calls Billing | Only allowed machine routes/entitlements |
| 37 | Browser adds `X-User-Id` then calls gateway | Headers stripped / no privilege escalation |
| 38 | Browser calls backend directly with trusted headers | Backend rejects without trusted gateway peer |
| 39 | Billing gateway route uses Orders validator | Test must catch wrong chain |
| 40 | `/api/billing/**` matched first by generic chain | Test fails; specialized rule must take effect |
| 41 | Unknown route without a security chain | Fallback deny / not public |
| 42 | New versioned route `/api/v2/orders/**` | Policy matches version |
| 43 | Gateway rewrites route but audience differs | Per logical audience contract |
| 44 | AS per-RS pairwise `sub` | Do not force global sub |
| 45 | Billing introspection response contains Orders-only PII | Privacy test fails |
| 46 | Orders DPoP token missing proof | Deny sender-bound path |
| 47 | DPoP proof for Orders request used at Billing | Deny proof htm/htu/ath/binding |
| 48 | mTLS-bound token presented with different cert | Deny |
| 49 | Outbound Billing request redirects to unknown host | Do not forward bearer token |
| 50 | Token exchange credential leaked in logs | Test/redaction fails |
| 51 | AS per-RS credential rotation | Corresponding RS fails closed until fixed |
| 52 | AS token active, wrong owner/ACL | Deny despite valid audience/scope |
| 53 | M2M token with `client_id` and no user `sub` | Do not fabricate user subject |
| 54 | Admin role self-asserted via client header | Do not grant authority |
| 55 | Two simultaneous APIs share same token key | Do not mix principals/authorities |
| 56 | Token contains both audiences, only Orders scope | Billing does not infer `billing:read` |
| 57 | CSRF/CORS preflight at gateway | Do not confuse browser CORS with auth boundary |
| 58 | Export/download/GraphQL touches Billing data | Must apply Billing policy properly |
| 59 | AS 429/503 across many requests | Bounded retry, never accept-any |
| 60 | Introspection policy changes during rolling deploy | Do not use stale cache projection/old version wrongly |

Not every case needs to run in unit CI; however, **each boundary must have at least one integration check and negative case capable of detecting a bypass**.

## 46. JUnit/MockMvc: verifying Orders rejects a Billing token

You can test the HTTP pipeline using `@SpringBootTest` + `@AutoConfigureMockMvc` and a WireMock AS stub. A skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersAudienceBoundaryIT {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectsBillingAudienceToken() throws Exception {
        // AS stub returns:
        // active=true, aud=["https://api.example.com/billing"]
        // scope="orders:read", sub="alice".
        // Orders custom introspector must be wired to this AS stub.

        mvc.perform(get("/api/orders/A-101")
                .header("Authorization", "Bearer billing-token-for-test"))
            .andExpect(status().isUnauthorized());

        // Verify stub received an introspection POST with Orders RS credential.
        // Verify protected response body has no order data.
    }
}
```

**Not yet a fully runnable test**: it requires stub setup, Spring configuration, Orders fixtures, imports, and an appropriate error handler. In some applications an audience violation maps to a different status; test assertions must follow the defined policy. More important than the HTTP status: **the token must not be authenticated/authorized, and no business data is returned**.

**Do not use `.with(opaqueToken())` to prove audience introspection**, because that Spring Security Test helper creates a mock `Authentication` and does not call the AS.

## 47. Testing the AS caller projection contract

An HTTP contract suite can stub the AS by introspection caller:

```text
Given Basic client ID = orders-rs:
  token=T_O -> 200 active=true, scope=orders:read, aud=Orders

Given Basic client ID = billing-rs:
  token=T_O -> 200 active=false

Given Basic client ID = billing-rs:
  token=T_B -> 200 active=true, scope=billing:invoice:read, aud=Billing
```

Tests must verify:

- Orders uses Orders' exact Basic credential.
- Billing uses Billing's exact credential.
- The token is in the `application/x-www-form-urlencoded` POST body, not the URL query string.
- The AS does not disclose sensitive metadata to a wrong-resource caller.
- `active:false` is not interpreted as a caller credential error.
- If the AS returns `active:true` with the wrong `aud`, the RS validator still rejects it.
- Cache namespaces do not mix the two callers.
- TLS/redirects/timeouts fail closed.

**A contract that only checks the right token without checking which caller is asking will miss the most important security aspect of the multi-RS model.**

## 48. Case study: Orders needs to display the invoice amount

A business requirement:

> “In the Orders screen, display the total amount of the corresponding invoice managed by Billing, for user Alice.”

A common flawed design:

```text
Browser -> Orders with T_orders.
Orders validates T_orders.
Orders forwards T_orders to Billing.
Billing accepts any active token.
Billing returns invoice for any invoiceId.
```

There are at least three flaws: **wrong audience**, **Billing missing ACL**, and **Orders allowed to become a confused deputy**.

A boundary-preserving design:

1. Browser requests and uses an Orders token with scope `orders:read`.
2. Orders verifies the token and checks the order's owner/tenant.
3. Orders identifies the exact related invoice from trusted data.
4. If user delegation is needed, Orders requests a Billing token via AS exchange, requesting scope `billing:invoice:read` and audience Billing.
5. The AS checks the grant and Orders' permission to use exchange; it creates a token for the target and, if applicable, actor/sub semantics.
6. Billing introspects the token **using Billing's credential**, checking audience/scope/subject/actor/tenant and the invoice ACL.
7. Billing returns **only the permitted amount/fields**, not the full payment details.
8. Orders returns a minimal API response to the browser without exposing the Billing token.
9. Audit logs record the operation and service/user context per privacy policy.
10. The Billing token expires/revokes per the AS contract; do not cache output tokens indefinitely.

To test, try having Alice change the order ID/tenant or having an attacker send `T_orders` directly to Billing: both must be rejected.

## 49. Production checklist for multi-Resource-Server boundaries

### Tokens and AS

- [ ] Each RS has a clearly defined audience/resource identifier.
- [ ] Every RS checks audience or an AS-specific verified per-caller contract on every request.
- [ ] Scope/role mappings are domain-specific; avoid generic “read” permissions without a contract.
- [ ] AS caller credentials are separated per RS when feasible.
- [ ] Introspection `active:false` is interpreted properly under caller-specific policy.
- [ ] AS does not disclose unnecessary cross-RS metadata.
- [ ] Token issuance uses `resource` per RFC 8707 when supported by the AS.
- [ ] Multi-audience tokens are treated as an exception with an explicit threat model.
- [ ] Staging/prod issuers and tenants separate trust and caches.
- [ ] Revocation/expiry and cache stale windows are measured against SLOs.

### Gateway, backend, and downstream

- [ ] Gateway routes to the right RS; never treat `active=true` as a global permit.
- [ ] Backend cannot be called bypassing the gateway without equivalent authentication.
- [ ] Identity headers are stripped/verified; never trust client self-asserted identity.
- [ ] Do not forward inbound tokens to another API if the audience does not match.
- [ ] If token exchange is used, AS checks subject/actor/resource/scope/consent.
- [ ] Machine tokens have distinct principal-kind policies and entitlements.
- [ ] Downstream HTTP URLs have allowlists, TLS trust, and no secret forwarding on redirects.
- [ ] Do not leak raw tokens or RS secrets in logs, traces, or metrics.
- [ ] DPoP/mTLS proofs/certs are verified at the target request boundary where applicable.
- [ ] Backend always enforces domain owner/tenant/ACL checks.

### Spring Security and tests

- [ ] Each Spring Security chain enforces the right audience validator and scope rules.
- [ ] `securityMatcher`/`requestMatchers`/`@Order` are tested including lookalike paths.
- [ ] A catch-all/fallback protects routes not matched by a specific chain.
- [ ] Tests use raw Bearer headers + an HTTP AS stub, not just mock `opaqueToken()`.
- [ ] Negative tests exist for Orders token → Billing and vice versa.
- [ ] Tests cover AS per-RS introspection caller credentials and projections.
- [ ] Tests cover cache isolation across issuer/RS/tenant/policy.
- [ ] Tests cover AS outage/401/503 failing closed without creating a principal.
- [ ] Tests cover owner/tenant changes, revocation, and stale windows.
- [ ] Tests cover outbound token exchange / credential selection and no token leakage.
- [ ] Tests cover secret rotation, new API versions, and unknown routes.
- [ ] Audit/privacy policies are enforced for pairwise `sub` and PII data.

## 50. Self-check questions

**1. Can an `active:true` token be used at every RS sharing the same AS?**  
No. The RS must verify that the token has the appropriate audience and permissions for that API.

**2. How does audience differ from scope?**  
Audience restricts **the recipient/API**; scope restricts **the action / privilege range**.

**3. Which RFC recommends audience-restricted access tokens and requires RSs to reject wrong-audience tokens?**  
RFC 9700, OAuth 2.0 Security Best Current Practice.

**4. What does RFC 8707 `resource` help with?**  
It lets the client indicate the protected resource where it intends to use the access token so the AS can issue tokens per resource/audience policy.

**5. Does `resource` have to match the backend endpoint URL literally?**  
No. It can be a logical identifier URI, and the AS may map it to a different audience per contract.

**6. Why might the AS return different introspection responses for the same T?**  
RFC 7662 allows the AS to restrict metadata/scopes per protected resource caller to enforce authorization and privacy.

**7. If Billing receives `active:false` for `T_orders`, is `T_orders` definitely globally revoked?**  
No. Billing may simply not be permitted to introspect that token.

**8. Why should you not share one over-privileged introspection credential across all RSs?**  
It increases the blast radius and hinders caller-specific authorization and privacy projections.

**9. Why are multi-audience tokens riskier?**  
One RS can use that Bearer token at another RS; a token leaked in one place has more valid recipients.

**10. When Orders needs to call Billing on behalf of Alice, what is the standard approach?**  
Use a token with the Billing audience; if delegated identity is needed, use RFC 8693 token exchange permitted by the AS.

**11. Does token exchange automatically invalidate the input token or revoke the output token when the input is revoked?**  
Not as a default property; it requires an AS-specific lineage/revocation policy and tests.

**12. When should `client_credentials` be used instead of OBO?**  
When Billing only needs the service/workload identity and acts under application privileges, without representing an end user.

**13. Is mTLS between two pods enough to replace OAuth audience/scope?**  
No. mTLS authenticates the workload/channel; it does not grant user/tenant/resource permissions.

**14. Can `OAuth2AuthenticatedPrincipal.getName()` be used as a global user key across all RSs?**  
Not by default; the AS may use different pairwise subject identifiers per RS.

**15. Why is a shared introspection cache keyed only by token wrong?**  
It can mix projections and permissions of Orders/Billing, violating caller identity, issuer, or tenant isolation.

**16. Why does gateway token validation not automatically make the backend secure?**  
There can be direct access, forged identity headers, route mismatches, and missing business ACLs.

**17. When using multiple `SecurityFilterChain` beans in Spring, what matters?**  
First matching chain wins; `securityMatcher` selects the chain, `requestMatchers` controls authorization within the chain, and a fallback is needed to protect other routes.

**18. Does Spring Boot automatically validate an arbitrary `app.security.expected-audience` added to YAML?**  
No. There must be code/AS contract logic and tests enforcing it.

**19. Can an Orders token be used at Billing just because both have identically named scopes?**  
No. Audience and Billing-specific authorization are still mandatory.

**20. What is the general principle for maintaining API boundaries?**  
**Each API validates tokens meant for itself and enforces least privilege and its own ACLs; every call to another API must carry a target-appropriate credential/delegation rather than inheriting trust just for being in the same system.**

## 51. References

- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): `2.3 access-token privilege restriction, audience restriction, and requiring RSs to reject wrong-recipient tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): `resource`, resource identification, single/multi-audience, and token forwarding restrictions.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authorization, per-protected-resource responses, and privacy.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): `subject_token`, `actor_token`, target resource/audience/scope, issuance, and revocation semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, client, resource owner, grants, and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token transport, errors, and credential confidentiality.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation lifecycle.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): key binding, `htm`/`htu`/`ath`, and replay proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS callers and certificate-bound tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope authorities, and custom introspectors.
- [Spring Security — Java Configuration: Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): multiple `SecurityFilterChain`, `securityMatcher`, `requestMatchers`, filter-chain order.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): outbound OAuth client credentials / authorized clients.
- [Spring Security — Spring MVC OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` creating mock authentication without calling introspection.
- [OWASP API Security 2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA at the data boundary.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, API access control.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token/credential/PII protection in logs.

> **Remember:** **API boundaries exist even when all microservices trust the same Authorization Server.** `active:true` is not a system-wide pass. Per RFC 9700, an RS must reject access tokens not intended for it; RFC 8707 supports requesting tokens by `resource`; RFC 7662 allows the AS to return different introspection metadata per caller. Each API must enforce **issuer, audience, scope, principal kind, tenant, owner/ACL**, and sender binding where applicable. When Orders needs to call Billing, do not forward the Orders token by default: obtain a target-scoped token via client credentials or AS-authorized token exchange. Caches, credentials, gateways, and filter chains must be separated per RS so identities and permissions are never mixed. **No API inherits permissions from another API merely because they belong to the same system.**
