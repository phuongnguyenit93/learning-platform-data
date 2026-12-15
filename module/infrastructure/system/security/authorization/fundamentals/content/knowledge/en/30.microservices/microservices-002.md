# Propagate caller identity: propagating identity and authorization context across microservices

Minh logs into a document management application and calls `Document API` to read document D42 in tenant A. `Document API` checks permissions and then calls `Search Service` to fetch the content, `Profile Service` to get the owner's name, and `Audit Service` to record the access history. If downstream services only see `document-api-service`'s credential, they know which service is calling but **do not know that Minh is the initiator**, which tenant Minh belongs to, or whose permissions the request is executing under. Conversely, if `Document API` merely passes an `X-User-Id: Minh` header that the target service immediately trusts, an attacker could self-declare as admin.

**Propagate caller identity** is the passing of **the caller's necessary identity and context across service boundaries** in a way that allows verification of integrity, origin, audience, scope, and expiration. The goal is for the target service to know who is calling at the transport layer, who initiated the business action, which tenant principal/effective principal is used for authorization evaluation, and which service is executing. Propagating identity preserves accountability and authorization across a call chain; **it does not automatically grant permissions** to the caller and does not replace checks at each service.

This lesson belongs to the **Microservices** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content applies the **subject – action – resource – context** model, distinguishes authentication from authorization, practices RBAC/ABAC, object and tenant permissions, server-side enforcement, policy management, auditing, and testing privilege escalation vulnerabilities in multi-service architectures.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **caller service identity**, **end-user identity**, **initiator**, **effective principal**, **tenant principal**, **delegator**, **executor**, and resource owner.
- Explain why service-to-service authentication via mTLS/client credentials does not automatically prove the end user has permission on an object.
- Choose the appropriate context propagation mechanism: token exchange, on-behalf-of/delegation, signed identity context, trusted gateway assertions, or workload-only authorization.
- Design tokens/contexts with appropriate issuer, audience, expiry, scope, subject/actor, tenant, delegation, and integrity.
- Prevent callers from spoofing `X-User-Id`, `X-Tenant-Id`, `X-Role`, `X-On-Behalf-Of`, and similar identity headers.
- Enforce authorization **at every service and for every action/resource**, without relying on the gateway or an upstream service having already checked.
- Distinguish propagation from impersonation, delegation, token forwarding, and credential sharing.
- Protect fan-out, service meshes, async jobs, message queues, scheduled jobs, retries, and service-to-service callbacks.
- Manage token expiry, revocation, entitlement freshness, audience restriction, least privilege, and confused deputy.
- Design cross-service audit/tracing and test integrity, cross-tenant, privilege escalation, replay, confused deputy, and side effects.

## 2. Why propagate caller identity?

A microservice often receives requests from another service. If it only knows the caller service, it can perform authentication but lacks sufficient data to apply end-user policies:

```text
Browser
  -> API Gateway
  -> Document Service
  -> Billing Service
  -> Audit Service
```

Suppose `Document Service` calls `Billing Service` to retrieve the payment status of a document. `Billing Service` needs to know:

- **Which workload is calling?** `document-service`, authenticated via mTLS or a service token.
- **Who initiated the request?** Minh, account `account-24`.
- **Which principal is used?** `tp-A-24` in tenant A.
- **Which action is being requested?** `billing:read_status`.
- **Which resource?** Invoice `INV-42`, tenant A.
- **What context is relevant?** Delegation, MFA, purpose, request ID, policy revision, risk.

Without end-user identity, the service might:

- Allow every user because `document-service` holds a broad service role.
- Audit all actions under `document-service`, losing Minh's accountability.
- Use tenant A's permissions to access tenant B's data.
- Fail to apply object-level policies, ownership, SoD, or privacy rules.

If identity is propagated insecurely, the service might:

- Trust a caller-declared `X-User-Id=admin`.
- Accept a token issued for another audience.
- Use stale role claims after permissions have been revoked.
- Confuse the real actor with the person on whose behalf the request is acting.

**Proper identity propagation** enables the target service to make its own decisions with full provenance and trusted data.

## 3. Different identities within a single request

Do not collapse every concept into a single `userId` field:

| Concept | Meaning | Example |
| --- | --- | --- |
| **End user / actor** | Person or account that initiated the request | `account-24` (Minh) |
| **Tenant principal** | The actor's capacity within a specific tenant | `tp-A-24` |
| **Caller service** | Workload directly calling the target service | `document-service` |
| **Workload identity** | Technical identity of the process/service | `spiffe://prod/document-service` |
| **Initiator** | Subject that initiated the business action | Minh or a system principal |
| **Effective principal** | Principal whose permissions policy applies in a delegated/impersonated context | `tp-A-24` or a delegated principal |
| **Delegator** | Subject granting the delegation | Tenant admin or Minh |
| **Executor** | Service/process executing the side effect | `billing-service` |
| **Resource owner** | Principal owning the object | `tp-A-17` |
| **Approver** | Subject approving the workflow | `account-91` |

In a normal request, the actor and effective principal may be the same person. In delegation, impersonation, or workflow services, they can differ. **Caller service** is always the identity of the direct hop; it does not replace the original actor.

### Call chain example

```text
Minh / account-24
  authenticated at gateway
  tenant principal = tp-A-24
       |
       v
Document Service
  workload identity = spiffe://prod/document-service
       |
       v
Billing Service
  authenticated caller service = document-service
  propagated initiator = account-24
  effective tenant principal = tp-A-24
  action = billing:read_status
  resource = INV-42 / tenant-A
```

`Billing Service` must verify both **the caller service** and **the caller context** according to the trust contract. A valid service can still send an over-privileged request on a user's behalf.

## 4. Authentication and authorization at each hop

Every service-to-service hop has at least two questions:

1. **Authentication:** Which workload is connecting to me? Is the credential valid, from the right issuer, and for the right audience?
2. **Authorization:** Which methods is this workload allowed to call? Is the end user/initiator permitted to perform the business action on the specific resource?

| Layer | Example check | What it does not prove |
| --- | --- | --- |
| Network identity | mTLS peer certificate | User has permission to read D42 |
| Workload token | Client credentials token | Initiator has permission `invoice:approve` |
| Method permission | `document-service` may call `Billing.GetStatus` | Minh has permission to view the invoice |
| User authorization | Minh has `billing:read_status` on INV-42 | Caller service can call any method |
| Object/tenant policy | INV-42 belongs to tenant A and ACL allows | Token is unexpired or grant is still active if unchecked |

**mTLS + service authorization + caller-context authorization** may all be required simultaneously. If a service only checks the user token without verifying the caller workload, the token could be used directly from a client not authorized to call the internal endpoint.

## 5. Common identity propagation models

| Model | What the target service receives | Advantages | Limitations/risks |
| --- | --- | --- | --- |
| **Token forwarding** | User's original access token | Preserves user subject/claims | Audience, scope, token leakage, and token reuse |
| **Token exchange** | New token scoped to the target service/audience | Least privilege, dedicated audience, clear delegation | Requires authorization server/trust contract |
| **On-behalf-of** | Token representing a service calling on behalf of a user | Distinguishes actor/service and user context | Must verify chain/claims/issuer |
| **Signed identity context** | Signed assertion about actor/tenant/scope | Lightweight, attachable to requests | Needs key management, audience, expiry, replay controls |
| **Trusted gateway headers** | Headers added by a trusted gateway | Simple within a narrow trust boundary | Ingress misconfiguration/header spoofing is very dangerous |
| **Workload-only** | Service principal only | Suitable for system-to-system tasks | Insufficient for user-initiated business actions needing user rights |

There is no single best model for all systems. Choose based on the authorization server, service topology, threat model, latency, revocation SLA, and audit requirements. **Do not use shared user credentials or a single global admin token** to simplify propagation.

## 6. Token forwarding: controlled use of the original token

For example, the Gateway forwards Minh's access token to `Document Service`, and `Document Service` forwards it to `Billing Service`.

```http
GET /invoices/INV-42/status
Authorization: Bearer <user-access-token>
```

The target service must check:

- Token has valid signature/issuer, is unexpired, and has the right token type.
- `aud` includes the target service/resource server.
- Scope/permissions are relevant to the operation.
- Subject/account and tenant principal are resolved properly.
- Token has not been revoked per contract if the action requires freshness.
- Calling workload is allowed to call this method.

### Token forwarding risks

- Original token has `aud` meant only for the API gateway or `document-service`; sending it to `billing-service` must be rejected.
- Token has broader scopes than the next hop needs.
- A downstream service or log accidentally records the raw token, leaking the credential.
- Token is replayed from an unauthorized service.
- Role/membership claims remain stale until token expiration.
- User token is passed through many services that do not need user identity, increasing the exposure surface.

**Do not modify `aud` or scope by decoding and re-encoding the token** without an authorized issuer signing a new token. A service that is not an authorization server must not mint new tokens merely by changing JSON claims.

## 7. Token exchange and audience-bound tokens

Token exchange allows service A to present appropriate credentials to an authorization server to obtain a token intended for service B, with narrower scope/audience.

```mermaid
sequenceDiagram
    participant U as User Minh
    participant G as Gateway
    participant D as Document Service
    participant AS as Authorization Server
    participant B as Billing Service
    U->>G: User access token
    G->>D: Request + authenticated user context
    D->>AS: Exchange token for Billing audience
    AS->>AS: Validate actor, caller, grant, scope
    AS-->>D: Short-lived token aud=Billing
    D->>B: Request + exchanged token + mTLS
    B->>B: Verify issuer/aud/scope + caller
    B->>B: Authorize actor on invoice object
```

A token exchange contract should define:

- **Subject/actor:** original user or principal.
- **Actor/caller chain:** service requesting exchange and service acting on behalf of the user.
- **Audience:** exact target resource server.
- **Scope:** only the actions required for the next hop.
- **Tenant/resource constraints:** if supported by the token profile and permitted by policy.
- **Expiry:** short, matching the duration of the operation.
- **Delegation/consent:** source authorizing the service to use the user's identity.
- **Issuer/key/claims semantics:** target service understands and verifies the profile accurately.

### Token exchange does not automatically create business permission

An authorization server can issue a token with `aud=billing-service` and scope `billing:read_status`, but `Billing Service` still must check invoice INV-42, tenant A, owner/ACL, and context. An allowed token exchange does not mean **every resource** in that audience is permitted.

### Audience restriction

An access token intended for `billing-service` should not be accepted by `audit-service` or `admin-service`. The target service must verify the exact audience per contract, rather than just checking for a valid signature.

## 8. OAuth 2.0 on-behalf-of and actor context

In some systems, a token may represent:

- **Subject (`sub`):** the user whom the access represents.
- **Actor (`act` or equivalent claim per profile):** the service/client acting on behalf of the subject.
- **Audience (`aud`):** the target service.
- **Scope (`scope`):** permissions granted for the resource server.
- **Client identity (`client_id` or equivalent):** the OAuth client that requested the token.

Claim names and semantics depend on the token profile/authorization server. **Do not invent `act` in a JWT and claim standard compliance**; the issuer must issue tokens according to an agreed profile, and the target service must verify the claim chain and semantics.

### Do not confuse subject with actor

If `sub=Minh` and `act=document-service`, the audit needs to preserve:

```text
end_user_subject = account-24
calling_service = document-service
effective_tenant_principal = tp-A-24
resource_owner = tp-A-17
```

If `sub=document-service`, `act` or delegation context may represent the user depending on the profile; the exact semantics must be agreed upon. Do not infer the end user from a `user_id` claim not guaranteed by the issuer.

## 9. Signed identity context: when not forwarding raw user tokens

A service may receive a signed context assertion:

```json
{
  "iss": "trusted-context-issuer",
  "aud": "billing-service",
  "iat": 1795838400,
  "exp": 1795838700,
  "jti": "ctx-901",
  "actor": {
    "accountId": "account-24",
    "tenantPrincipalId": "tp-A-24"
  },
  "callingService": "document-service",
  "tenantId": "tenant-A",
  "requestedAction": "billing:read_status",
  "correlationId": "corr-913"
}
```

This is an **illustrative payload**, not a mandatory JWT/OAuth standard. The assertion must be signed by a trusted issuer; the target service checks the signature, allowed algorithms/keys, issuer, audience, `iat`/`exp`, `jti`/replay semantics, and claims per contract. If resource scope, delegation, or effective principal is needed, appropriate fields and verification sources must be present.

### A signature does not turn a claim into a business truth

A validly signed assertion proves the issuer signed the content; it does not prove the issuer accurately resolved tenant, membership, owner, or resource. If the gateway signs a `tenantId` taken directly from a client header, the target service still receives a signed claim that is **wrong for authorization**.

### Do not use long-lived assertions

Identity context should be short-lived and audience-bound. An old assertion must not be replayed to perform a new action after roles/delegations are revoked if policy requires current rights. `jti` only prevents replay if the service has an appropriate tracking/nonce/idempotency mechanism.

## 10. Trusted gateway headers: safe only within a defined boundary

An architecture might use:

```http
X-Authenticated-Actor: account-24
X-Tenant-Principal: tp-A-24
X-Verified-Tenant: tenant-A
X-Request-Id: req-501
```

**Only trust them** if:

1. Public ingress strips any client-sent headers with the same names.
2. Gateway authenticates the user and resolves the tenant principal from a trusted source.
3. Only the authorized gateway/service can call the backend (network + mTLS/service authn).
4. Target service verifies the caller is indeed the gateway or trusted upstream.
5. Header contract has semantics, version, expiry/replay strategy if needed, and appropriate integrity protection.
6. No public path or direct service exposure bypasses the gateway.

If the backend can receive requests directly from users or another workload, plain-text headers **without integrity** can be forged. A trusted proxy header must be a trust boundary enforced by infrastructure and configuration, not a naming convention.

### Stripping spoofed headers at ingress

If a client sends:

```http
X-Authenticated-Actor: admin
X-Verified-Tenant: tenant-B
X-Role: super_admin
```

The gateway must remove or overwrite those reserved fields before attaching its own verified values. Merely "appending headers" while keeping client values can produce duplicate headers, and frameworks/proxies may pick different values across hops.

## 11. mTLS and service mesh: authenticates workloads, not end users

mTLS enables two workloads to authenticate each other and encrypt transport. A service mesh can issue workload certificates, enforce peer identity, network/method policies, and telemetry.

**mTLS does not prove Minh has permission to view an invoice.** It proves the connection comes from a workload with the corresponding identity within the trust domain and certificate policy.

A mesh policy might allow:

```text
document-service -> billing-service: allow POST /internal/invoices/status
other-service -> billing-service: deny
```

Then `Billing Service` must still evaluate:

```text
authenticated caller = document-service
initiator = account-24
tenant principal = tp-A-24
action = billing:read_status
resource = invoice INV-42 / tenant-A
```

Mesh policies are generally suited for restricting **service-to-service reachability/methods**, while business authorization over users/resources must be checked at the application/PDP or an enforcement layer with sufficient trusted information.

## 12. Every hop must check caller and business context

A call chain:

```text
Gateway -> Order Service -> Inventory Service -> Warehouse Service
```

At each hop:

| Hop | Authentication | Authorization to consider |
| --- | --- | --- |
| Gateway → Order | Gateway/user token | Order API method, actor/tenant |
| Order → Inventory | `order-service` workload + context | `inventory:reserve` by initiator and order scope |
| Inventory → Warehouse | `inventory-service` workload + delegated context | `warehouse:pick` by warehouse/tenant/order state |

Do not assume "Order Service already checked the user" means all downstream actions are valid. `Inventory Service` may have its own resource state/stock/tenant policies; `Warehouse Service` may require system actions and approvals. Each service must understand **the part of the policy it is responsible for**.

### Sharing policies or sharing decisions?

Options include:

- Each service calls a shared PDP with verified context.
- Each service has local policies using the same policy contract/versioning.
- Upstream passes signed/scoped/versioned decision evidence and downstream verifies it against a well-designed contract.

Do not pass a single boolean `isAuthorized=true` across all services. A decision must bind **subject, action, resource, tenant, policy version, time/freshness, and obligations**. If the downstream resource/action differs, a separate decision is needed.

## 13. Service identity and user identity: which token goes where?

A request may require two credentials:

1. **Workload credential:** proves `document-service` is calling `billing-service`.
2. **Delegated/user context credential:** proves the request is tied to Minh, tenant principal A, and delegated scope.

Two separate tokens or one token profile expressing both subject/actor can be sent, depending on architecture. Do not send a raw user access token to every service if that service does not need user identity. Do not treat a service's client secret as if it were user permission.

### Two-credential example

```http
POST /internal/invoices/INV-42/status
Authorization: Bearer <token-for-billing-service>
X-Workload-Identity: <verified-by-mTLS-or-platform>
```

If workload identity is already proven via mTLS, an `X-Workload-Identity` header is unnecessary and must not be trusted alone. Delegated user context may be claims in an access token or an assertion verified per contract; never place raw user tokens in query strings or logs.

## 14. Propagation chain: preserving provenance across multiple services

In a multi-hop chain, the target service needs to understand both **the direct caller** and **the original actor**:

```text
User Minh
  -> Gateway
  -> Order Service
  -> Inventory Service
  -> Warehouse Service
  -> Audit Service
```

Example at Warehouse Service:

```text
directCaller = inventory-service
originalActor = account-24
tenantPrincipal = tp-A-24
effectivePrincipal = tp-A-24
delegationChain = [gateway -> order -> inventory]
resource = warehouse-W7 / tenant-A
action = warehouse:pick
```

Do not record `caller=account-24` if the actual connection was opened by `inventory-service`. Likewise, do not only record `caller=inventory-service` if you need to determine whether Minh is allowed to request picking items. **Both identities serve two different decisions.**

### Actor chain cannot self-escalate

Each service may:

- Preserve the verified actor/initiator.
- Obtain a new token exchange/assertion intended for the next audience.
- Append the direct caller info for the current hop per trust contract.
- Narrow the scope for the next operation if permitted.

An intermediate service **must not change the actor to admin**, add tenant memberships, elevate scope, or drop delegation restrictions. If a service needs to act under its own identity, it must switch to an **explicit system/workload action** with separate policy and separate audit.

### Structured delegation chain

A context may record:

```json
{
  "subject": "account-24",
  "tenantPrincipal": "tp-A-24",
  "actorChain": [
    {"service": "api-gateway", "audience": "order-service"},
    {"service": "order-service", "audience": "inventory-service"}
  ],
  "effectivePrincipal": "tp-A-24",
  "delegationGrantId": null
}
```

This is an illustrative structure. For token profiles supporting actor/delegation chains, use the profile's standard semantics. If designing a custom chain, prevent callers from injecting service names, verify each issuer/actor transition, and limit depth/size to avoid forged or oversized contexts.

## 15. Caller identity is not trace identity

Fields like `traceparent`, `tracestate`, `x-request-id`, correlation ID, and span ID serve observability. They **do not prove** who the authenticated actor or service is.

| Type | Purpose | Usable as authorization principal? |
| --- | --- | --- |
| Workload certificate/principal | Service authentication | Yes, after verification |
| Access token/verified assertion | Caller/delegation context | Yes, per claims contract |
| Tenant principal from identity store | Membership context | Yes, after verification |
| Trace ID | Correlating spans | No |
| Request ID | Tracking requests | No |
| Client IP | Risk/telemetry/context | Not an identity |
| User-Agent | Telemetry/risk | Not an identity |

A client can send `X-Request-Id=admin-approved`; that does not turn the request into an admin action. The server can generate an internal correlation ID or store the client request ID as untrusted metadata.

### Trace context can also be spoofed

External trace headers may contain arbitrary data, high cardinality, or pollute traces. Validate/normalize per observability policy. Never record raw tokens or PII in span attributes. Traces help investigate identity propagation, but **authorization decisions must rely on verified credentials/context**, not trace metadata.

## 16. Tenant context must be bound to the caller principal

A user may be a member of multiple tenants. A `tenantId` in the request URL or header is only **the requested tenant**, not proof of membership.

```text
Minh:
  account = account-24
  tenant A = tp-A-24 / finance_analyst
  tenant B = no active membership

Request:
  GET /tenants/B/invoices/INV-42
```

The gateway or first service must resolve whether `account-24` has an active principal in tenant B. If not, the request is Denied. When propagating, it must carry **the verified tenant principal**, not just `tenantId=B`.

### Every service still checks the resource tenant

`Billing Service` must not assume `Document Service` already bound the tenant and skip checking. It needs to:

1. Verify that the identity context carries an appropriate tenant principal.
2. Load the canonical invoice by tenant + resource ID.
3. Verify the real resource belongs to the bound tenant.
4. Check action/object policy at the target service.

If the invoice was moved to another tenant or the account was suspended after the previous hop, the target service must apply the corresponding consistency contract.

### Do not merge roles across tenants

Do not build `roles = allRoles(account-24)` and send it downstream. The `finance_analyst` role in tenant A has no effect in B. Role claims, if present, must be bound to tenant/scope and freshness; the target service can resolve current membership instead of trusting long-lived snapshots.

## 17. Resource scope: identity is insufficient without object context

A token saying Minh has `invoice:read` in tenant A does not necessarily allow reading every invoice in A. Policy may restrict by:

- Specific project/cost center.
- Invoices created by or assigned to Minh.
- Classification/amount/state.
- Customer/vendor relationship.
- Purpose, approval, or step-up.
- Destination and field projection.

Example:

```text
subject = tp-A-24
action = invoice:read
resource = INV-42 / tenant-A / project-A1
context = purpose=support_case_704
```

`Billing Service` must load owner, project, amount, state, and classification from authoritative data. Do not treat `resourceId` in a token or header as permission to access; it only narrows/locates the resource per contract.

### Broad scope vs. resource-specific grant

OAuth scope `invoice:read` is typically an API/resource-server-level permission. If the application requires per-invoice ACLs, it must also check object policy or use tokens/authorization grants with appropriate resource indicators/constraints. **Do not assume an API scope captures all internal ACLs.**

## 18. When to use workload-only identity?

Not every request needs to carry a human identity. Some tasks are genuinely system-to-system:

| Task | Appropriate principal | Permissions to check |
| --- | --- | --- |
| Sync search index from domain events | `search-indexer` workload | `search:index_document`, field visibility |
| Clean up expired retention files | `retention-worker` | `retention:delete_expired` + legal hold |
| Health check | `health-monitor` | `service:health_read` |
| Aggregate technical metrics | `metrics-agent` | `metrics:collect` |
| Emit verified settlement events | `ledger-worker` | `ledger:record_settlement` |

If a system principal task is allowed across tenants, grant explicit scope, separate roles, and audit. Do not add `system=true` to a user context to bypass checks.

### User-initiated tasks do not become system tasks just because they run in the background

An export requested by Minh remains a user-initiated job when executed in a worker. **Async execution does not discard the initiator's authorization.** A worker with high technical privileges is merely the executor; it must enforce the chosen user/system policy.

### System events and user events need separate handler contracts

Do not use the same handler with a branch like:

```ts
if (message.initiatorId) {
  authorizeUser(message.initiatorId);
} else {
  allowAsSystem();
}
```

A missing `initiatorId` could be a malformed or forged message, not proof that it is a system job. Classify message types, sources, and system grants from server configuration.

## 19. Delegation, impersonation, and on-behalf-of

Three related concepts that are not synonymous:

| Concept | Meaning | Identity to preserve |
| --- | --- | --- |
| **On-behalf-of** | Service calls downstream in user context | User/subject + actor service + scope |
| **Delegation** | Subject grants a specific set of permissions to a delegatee | Delegator + delegatee + grant + scope |
| **Impersonation** | Actor operates under a target's effective identity per session/policy | Real actor + effective principal + session |

A service using on-behalf-of does not automatically gain all of the user's permissions. A delegation grant can restrict action/object/time. An impersonation session must never erase the real actor from audits or allow actions outside scope.

### Delegation example

Lan grants Minh permission to read the status of invoice INV-42 in tenant A until the end of the day:

```text
delegator = tp-A-17 (Lan)
delegatee = tp-A-24 (Minh)
grant = grant-901
action = invoice:read_status
resource = INV-42
tenant = A
expiresAt = ...
```

When Minh calls `Document Service`, the service can pass the grant reference/context to `Billing Service`. Billing must resolve the grant from the source of truth or verify a trusted assertion, checking scope and expiry. Do not trust `delegationId=grant-901` if the caller merely sends a string.

### Do not replace the actor with the delegator

If Minh uses Lan's grant, the real actor is Minh, the delegator is Lan, and effective permissions are granted per the grant. The audit must not record "Lan read the invoice" if Minh performed it. Even if the product needs to display actions "on behalf of Lan", the initiator Minh must still be preserved in internal audits.

## 20. Downstream service-to-service authorization

A policy may combine **caller service permission** and **end-user/resource permission**:

```text
PERMIT =
  AuthenticatedWorkload(document-service)
  AND WorkloadCanInvoke(billing-service, billing:read_status)
  AND VerifiedInitiator(account-24, tp-A-24)
  AND InitiatorCan(invoice:read_status, INV-42)
  AND ResourceTenantMatches(tenant-A)
  AND ContextAndObligationsSatisfied
```

This is an illustrative model, not a mandatory combination for every PDP. Some system actions only have a workload principal; some user actions require both. The key point is that **a service role does not replace user permission, and user permission does not replace caller service permission**.

### Why check the caller service?

If Minh's token is leaked, an attacker could try calling `Billing Service` directly. If Billing only checks the user token without restricting workload/method paths per threat model, an unauthorized client might bypass the gateway/service flow. mTLS, audience-bound access tokens, network policies, and method ACLs help constrain the caller.

### Why check the initiator?

If `document-service` has `billing:read_status` for all invoices to serve the backend, a bug in Document API could query any invoice. Initiator/resource policies reduce **confused deputy** risk: the service cannot use its technical access to do everything a user asks or a payload suggests.

## 21. PEP/PDP/PIP/PAP in a multi-service architecture

| Component | Role across microservices |
| --- | --- |
| **PEP** | Each service/method checks requests before protected actions/responses |
| **PDP** | Evaluates subject/action/resource/context and returns decision |
| **PIP** | Resolves tenant membership, owner, ACL, classification, delegation, state |
| **PAP** | Governs policies, role mappings, versions, reviews, and rollouts |

One way to organize:

```mermaid
flowchart TD
  GW["Gateway PEP"] --> DS["Document Service PEP"]
  DS --> BS["Billing Service PEP"]
  DS --> PS["Profile Service PEP"]
  BS --> PDP["Shared PDP"]
  PS --> PDP
  DS --> PDP
  PDP --> PIP["PIP: identity, tenant, ACL, resource"]
  PAP["PAP: policy governance"] --> PDP
```

The gateway can check authentication and API access permissions; `Billing Service` must check `billing:read_status` on the invoice; `Profile Service` must check `user:read_email` on the target user. A shared PDP provides consistency, **but does not remove PEP responsibility at the target service**.

### Sharing policies does not mean sharing all data

A service only needs the attributes required to decide. `Billing Service` does not need Minh's full profile or raw access token. The PIP can supply principal ID, tenant, membership status, and permitted attributes; services should not pass entire user objects throughout the system.

### Policy versioning and rollout

If service A runs policy v13 while service B runs v11, the same context can yield different results. A versioning/compatibility strategy, phased rollout, cross-service tests, and the ability to reject incompatible contexts for sensitive actions are required. Do not treat `policyVersion=v13` inside a token as proof that the target service is actually running policy v13 when it is not.

## 22. Minimal claims and data minimization

Caller identity propagation is not a reason to send an entire user profile across every service.

A minimal context may need:

- Stable subject/account reference.
- Verified tenant principal ID and tenant scope.
- Independently verified caller workload identity.
- Action/scope or delegation reference needed for the hop.
- Audience, issuer, expiry, and integrity metadata.
- Internal correlation/request ID.
- Policy/entitlement revision if required by the contract.

Avoid passing by default:

- Passwords, MFA secrets, recovery codes, raw cookies.
- Refresh tokens or the entire original access token when the service does not need it.
- Full role/group lists of the account across all tenants.
- Unrelated PII, email/phone/address just for debugging convenience.
- Entire request bodies or sensitive documents in headers.
- Internal risk scores or security notes to services without clearance.

### More claims mean a wider risk surface

Every downstream service may log, cache, trace, or store context. A token packed with hundreds of roles and PII can leak at a service that only needed to check a single action. Use **minimal claims, narrow audience, short expiry, and server-side lookups** for attributes needing freshness.

### Opaque subject references

Internal IDs can be passed instead of email or name. An opaque ID is not absolute anonymization; it can still be linked back to a user via the identity store. Protect access to and retention of context as identifying data.

## 23. Header propagation and duplicate-header attacks

Proxies and frameworks may handle duplicate headers differently:

```http
X-Authenticated-Actor: account-24
X-Authenticated-Actor: admin
```

One hop picks the first value, another picks the last, or concatenates them. This creates **identity confusion** opportunities.

Mitigations:

1. Ingress strips all client-sent reserved identity headers.
2. Gateway produces a canonical representation and rejects duplicates/invalid encodings.
3. Target service verifies the caller workload and only accepts context from a trusted issuer/peer.
4. If integrity across proxies is needed, use signed tokens/assertions rather than plain headers.
5. Do not blindly copy arbitrary headers from inbound requests to outbound requests.
6. Test header case normalization, whitespace, comma-joining, and HTTP/2-to-HTTP/1 translation.

### Forwarded headers are not identity

`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and client IP help determine routing/risk. They are not the end-user principal. A proxy must strip/rewrite forwarded fields per trust chain; never use them to assign an actor.

## 24. Context propagation in HTTP, gRPC, and RPC

### HTTP

Bearer tokens scoped to the target audience and mTLS/service identity can be used. Custom identity headers should only be used if the trust boundary and integrity are clearly defined.

### gRPC

Metadata can carry tokens/assertions, but the interceptor must:

- Verify the caller workload.
- Verify the delegated token/audience.
- Produce an immutable verified context for the handler.
- Never trust `x-user-id` or `x-tenant-id` metadata from an unauthenticated peer.
- Enforce method and resource authorization in the domain service.

### Internal RPC

An in-process function call can receive a verified context object. Do not serialize/deserialize context across an untrusted boundary and preserve the `trusted` label. If context crosses a process/network boundary, it must be re-verified per contract.

### Contract example

```text
HTTP/gRPC inbound:
  authenticated peer identity
  + delegated caller context token
  -> verifier
  -> immutable VerifiedCallContext
  -> business handler
```

Transport metadata is **a data carrier**; only the verifier may construct a trusted context after checking credentials, issuer, audience, signature, expiry, and claims.

## 25. TypeScript: immutable context after verification

Types can distinguish workload from user principal:

```ts
type VerifiedWorkload = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  audience: string;
  certificateThumbprint?: string;
}>;

type VerifiedUserPrincipal = Readonly<{
  kind: "USER";
  accountId: string;
  tenantId: string;
  tenantPrincipalId: string;
  entitlementVersion: number;
}>;

type VerifiedSystemPrincipal = Readonly<{
  kind: "SYSTEM";
  serviceId: string;
  grantId: string;
  tenantScope: readonly string[];
}>;

type VerifiedCallerContext = Readonly<{
  callerWorkload: VerifiedWorkload;
  initiator: VerifiedUserPrincipal | VerifiedSystemPrincipal;
  effectivePrincipalId: string;
  actionScope: readonly string[];
  requestId: string;
  issuedAt: number;
  expiresAt: number;
  delegationGrantId?: string;
  impersonationSessionId?: string;
}>;
```

**TypeScript types are not a security boundary.** A caller can send JSON matching the exact shape or a developer can cast carelessly. Only a verifier module may construct `VerifiedCallerContext` after verifying credentials and claims; never deserialize a request body directly into this type.

### Do not pass mutable objects across layers

Once a trusted context is created, do not let business handlers mutate `tenantId`, `initiator`, `actionScope`, or `effectivePrincipalId`. Use immutable/read-only structures, encapsulate constructors, and do not expose arbitrary APIs like `withAdminRole()`. If audience/scope needs to change for the next hop, request a token exchange or a new verified assertion, rather than mutating claims in place.

### Separate raw claims from verified data

Distinguish:

```ts
type UntrustedIdentityClaims = {
  sub?: unknown;
  tenant_id?: unknown;
  scope?: unknown;
  aud?: unknown;
};

type VerifiedIdentity = {
  subjectId: string;
  tenantPrincipalId: string;
  tenantId: string;
  scopes: readonly string[];
  audience: string;
};
```

The verifier must validate runtime types, signature, issuer, audience, expiry, token type, allowed algorithms, key rotation, tenant membership semantics, and scope. **Do not use TypeScript type assertions in place of runtime validation.**

## 26. TypeScript: constructing audience-specific outbound requests

A service should not copy all inbound headers downstream. Instead, create outbound credentials tailored to the target:

```ts
async function getInvoiceStatus(
  inbound: VerifiedInboundRequest,
  invoiceId: string
) {
  const invoice = await invoiceRepository.loadPolicyAttributes({
    tenantId: inbound.caller.tenantId,
    invoiceId
  });
  if (!invoice) throw new NotFoundError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: inbound.caller.initiator,
    action: "invoice:read_status",
    resource: {
      id: invoice.id,
      tenantId: invoice.tenantId,
      ownerPrincipalId: invoice.ownerPrincipalId,
      state: invoice.state
    },
    context: { requestId: inbound.requestId }
  }));
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }

  const downstreamToken = await tokenExchange.exchange({
    subjectToken: inbound.verifiedUserToken,
    actorCredential: workloadCredentials.forService("document-service"),
    audience: "billing-service",
    requestedScope: ["billing:read_status"],
    tenantPrincipalId: inbound.caller.tenantPrincipalId,
    resourceRef: invoice.id
  });

  return billingClient.getStatus({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    accessToken: downstreamToken
  });
}
```

This is **pseudocode**, not the API of a specific OAuth library. The order and number of checks depend on the contract; the token exchange server must check grant/actor/caller/scope and only issue an appropriate token. `billing-service` must still verify the token, caller workload, audience, tenant, canonical invoice, and policy at that service itself.

### Do not use a client-supplied invoice ID as resource proof

The example above loads the invoice scoped by tenant from the verified context and then evaluates policy. If downstream receives a different `invoiceId` than the one checked, a confused deputy can occur. The outbound request must bind the **authorized resource ID and action**, or downstream must load and re-check it; do not let a decision on INV-42 be used for INV-99.

## 27. Service token and delegated token: the contract must be explicit

Some systems send two credentials:

```text
Authorization: Bearer <audience-bound-service-token>
X-Delegated-Context: <signed-user-context>
```

This is a pattern, not a standard header. The target service needs to:

1. Verify the service token and audience/method permission.
2. Verify the delegated context issued by a trusted issuer.
3. Verify the delegated context is bound to the current caller workload (if required by contract).
4. Check tenant principal, action scope, expiry, and delegation chain.
5. Load the canonical resource and apply object-level authorization.
6. Reject the delegated context if the caller service is not permitted to use it.

### Binding the two credentials together

If an attacker steals Minh's delegated context token and another service's service token, they must not be able to combine them arbitrarily. Token exchange with actor/client binding, certificate-bound tokens, sender-constrained tokens, or a signed context tied to the workload audience can be used. **The exact binding depends on the profile/infrastructure**, but a threat model for token substitution must exist.

### Do not treat a service token as delegated context

A client credentials token usually represents a workload/client, not an end user. If `sub=document-service`, the target service cannot infer Minh is the initiator just because the request has `X-User-Id=Minh`. A separately verified user credential/context or canonical request/job record is needed.

## 28. Gateway assertions and trust boundaries

The gateway may issue an internal signed assertion after:

- Authenticating the user token/session.
- Resolving the active tenant principal.
- Checking request-level actions if the gateway is responsible for them.
- Attaching a request ID and provenance.
- Stripping untrusted identity headers.

The target service must still check the assertion's audience, issuer, signature, expiry, tenant principal semantics, and caller workload. If the service is exposed directly, it must not bypass verification just because "normally requests come through the gateway".

### The gateway should not sign unverified data

A common mistake:

```text
client sends X-Tenant-ID: tenant-B
gateway signs the received header as verifiedTenant
service trusts signed tenant-B
```

The signature is valid, but the claim source is wrong. The gateway must resolve membership from the identity store and bind the tenant principal; **signing an untrusted input does not turn it into a trusted fact**.

### Gateway policy vs. downstream policy

The gateway is suitable for:

- Authentication and coarse-grained API access.
- Rate limiting, request size, route/method allowlists.
- Stripping spoofed headers and generating trace context.
- Token exchange/identity assertions per trust contract.

The target service is suitable for:

- Resource-specific action authorization.
- Tenant/object/ownership/relationship checks.
- Field-level privacy and state machines.
- Domain obligations, SoD, and side-effect enforcement.

Responsibilities can be split differently, but it must be clear **which point is the final PEP** for each business action and how it cannot be bypassed.

## 29. Fan-out and parallel calls: one actor, multiple resource decisions

A `Dashboard Service` may make parallel calls:

```text
Dashboard
  -> Billing Service (invoice status)
  -> Profile Service (display name)
  -> Project Service (project summary)
  -> Audit Service (recent activity)
```

Not every downstream service needs the same scope. Exchange tokens/contexts **per audience and action**:

| Downstream | Required scope/action | Data that should not be granted automatically |
| --- | --- | --- |
| Billing | `billing:read_status` | Payment instrument/token |
| Profile | `user:read_display_name` | Email, phone, recovery data |
| Project | `project:read_summary` | Member list/secret settings |
| Audit | `audit:read_activity` | Raw security logs, credentials |

### Fan-out does not create a union of permissions

Do not take the broadest permissions from downstream services and merge them into an all-powerful token for the entire fan-out. Each call needs a **narrow audience + scope**, along with actor/tenant provenance. If a service returns sensitive fields, the response aggregation layer must still enforce projection/authorization before returning to the user.

### Partial failure

If Billing Permits but Audit Denies/times out, Dashboard may return the Billing part per product contract if there are no mandatory obligations linking the two parts. Do not allow a downstream's fields by default just because it errored; nor must every Deny fail the entire request if the remaining data is independent. This decision must be explicit and audited.

## 30. Batching, retries, and service callbacks

A service may call downstream in a batch:

```text
Billing.GetStatuses([INV-42, INV-43, INV-99])
```

Do not apply a single Permit on INV-42 to the whole batch. Downstream must:

- Authenticate the caller and delegated context.
- Resolve canonical tenant/resource for each invoice.
- Check action/object policy per item or use a batch decision with equivalent semantics.
- Return per-item results without leaking metadata of Denied items.
- Preserve ID/order mapping so invoice A's result is not attached to B.

### Retries

A retry may happen after the actor is revoked or the resource's owner/state changes. Do not reuse the initial cached Permit indefinitely. Even for idempotent GETs, re-evaluate per freshness policy; for mutations, require idempotency keys, expected versions, and state guards.

### Callbacks

When `Billing Service` calls back to `Document Service`, the direct caller is now `billing-service`, no longer `document-service`. If the callback performs an action on behalf of a user, a bound and verified propagation/delegation context is needed; do not reuse old headers or trust a callback-declared `originalCaller`.

## 31. Asynchronous handoff: HTTP request converted to job

When a request creates an asynchronous job, propagation should not simply copy the raw access token into the queue:

```text
HTTP request:
  verified actor + tenant principal + action/resource
      |
      v
canonical job record:
  initiator, scope, purpose, expiry, grant reference
      |
      v
message:
  jobId + tenant-bound reference + revision
      |
      v
worker:
  authenticated workload + load canonical job
  + reauthorize according to execution contract
```

The job record must be created from trusted context, with state/version/expiry and auditing. The message payload is a mechanism to wake the worker, and should not become a **bearer authorization object** carrying broad permissions.

### When is snapshot authorization allowed?

An approved workflow may have an intent independent of the initiator's current permissions, such as a transaction completed via maker-checker. In that case, the job can proceed if:

- The approval record is canonical, immutable, and bound to action/resource/amount/tenant.
- Policy allows the intent to survive role or session changes.
- Expiry, cancellation, and revocation semantics exist.
- Commit checks expected state/version and does not widen scope.
- Audit preserves initiator, approver, executor, and evidence.

Without such a contract, **do not treat a snapshot of tokens/claims at enqueue time as current authority**.

## 32. Service mesh and application context: coordinating properly

A service mesh can provide:

- Workload certificates and peer identity.
- Automatic mTLS between services.
- L4/L7 authorization policies for service/method/path.
- Telemetry and tracing.

The application still needs:

- Verified end-user/initiator context.
- Tenant principal and resource attributes.
- Action semantics and object-level permissions.
- Business state/SoD/approvals.
- Field-level filtering and obligations.

### Mesh identity must not be confused with application subject

For example, SPIFFE ID `spiffe://prod/ns/finance/sa/billing` identifies a workload within a trust domain. It does not carry Minh's membership in tenant A. Even if mesh policy allows `document` to call `billing`, the Billing application must still ask **is this specific request permitted to read INV-42?**

### Sidecar/proxy as a trusted identity issuer

If the application accepts headers added by a sidecar, it must prove:

- The sidecar strips spoofed client headers.
- The app only accepts traffic via the trusted sidecar/peer.
- Identity assertions have appropriate integrity or transport boundaries.
- No direct port/alternate path bypasses the proxy.
- Config rollouts do not accidentally disable auth policies.

Do not rely on deployment assumptions; verify with network policies, listener configs, certificate validation, and integration tests.

## 33. Token expiry, revocation, and entitlement freshness

A caller identity may be validly verified at t1 but no longer valid at t2:

```text
t1: Minh has tenant A membership and billing:read_status.
t2: Admin revokes membership or the account is suspended.
t3: Document Service uses the old token to call Billing.
```

The target service must apply an appropriate revocation contract:

| Mechanism | Characteristics | Limitations |
| --- | --- | --- |
| Short-lived token | Limits the stale window | Does not revoke immediately before expiry |
| Token introspection | Can check current state | Depends on availability/latency and caching |
| Entitlement/session version | Detects stale claims/versions | Requires a version source and propagation |
| Revocation event/cache invalidation | Fast if delivery is reliable | Event loss/ordering/consumer lag |
| Online PDP/PIP check | Decides on current policy | Depends on service availability and consistency |

No single mechanism is perfect for all systems. Choose by risk and SLA; know the **maximum lag** during which revoked permissions may still be accepted. For sensitive actions, use online rechecks or near-commit fencing.

### Expiry does not solve all revocations

An unexpired token does not mean membership is still active. An expired token also does not automatically cancel an already-Permitted in-flight request. Define when an authorization decision takes effect, commit semantics, and in-flight request handling.

### Clock skew and time validation

Verifiers need clock synchronization and a bounded clock-skew policy. Do not accept tokens living far too long due to generous leeway configs. Check `iat`, `nbf`, `exp` per contract; never calculate expiry from client headers.

## 34. Replay, sender constraint, and token theft

A stolen bearer token can be replayed by anyone holding it within its validity window. The risk increases when tokens are forwarded through multiple services/logs.

Possible mitigations:

- TLS/mTLS and audience restriction.
- Short-lived tokens with narrow scopes.
- Sender-constrained tokens such as certificate-bound or proof-of-possession where supported by the profile/infrastructure.
- Do not log tokens, and do not place tokens in URLs, queue payloads, or exceptions.
- `jti`/nonce/replay cache when the contract requires single-use assertions.
- Rotation/revocation and incident response for key/credential compromise.
- Bind tokens/assertions to caller workload/audience to reduce substitution.

### Not all access tokens are single-use

Many access tokens are bearer credentials reusable within their validity period. Do not assume `jti` automatically prevents replay if the service does not store/query replay state. If a token is designed to be reusable, rely on scope/audience/expiry/sender constraints and per-call authorization.

### Tokens in logs and traces

HTTP instrumentation sometimes captures Authorization headers automatically. Configure redaction at the gateway, service, tracing agent, APM, error tracker, and debug logs. Do not strip tokens only in the application logger while forgetting proxy/access logs.

## 35. Fail closed and handling propagation errors

The target service must distinguish errors:

| Situation | Behavior |
| --- | --- |
| Missing workload authentication | Reject caller |
| Wrong token issuer/audience | Reject token |
| Invalid identity context signature | Reject context |
| Inactive tenant principal | Deny |
| Invalid actor chain | Deny or reject delegation |
| Scope does not include action | Deny |
| Resource tenant/owner mismatch | Deny |
| PDP/PIP timeout | Fail closed for protected action |
| Missing/malformed required claims | Reject, do not default to Allow |
| Incompatible policy version | Re-evaluate or fail closed per contract |
| Expired/replayed context | Reject |
| Obligations cannot be enforced | Do not release data/side effects |

Not all errors have to return the same HTTP status. Token/authentication errors can be `401`; authenticated callers lacking permissions can be `403`; PDP outages can be `503`. The invariant: **without a valid Permit, do not execute the protected operation**.

### Do not fall back to service admin

An anti-pattern:

```ts
try {
  return await delegatedClient.getInvoice(ctx);
} catch {
  // WRONG: falling back to an admin token so the request still succeeds.
  return await adminClient.getInvoice(ctx.invoiceId);
}
```

If delegated authorization fails or a dependency errors, an admin fallback can turn an outage into privilege escalation. Any system recovery path must be a **dedicated workflow**, separately approved, constrained, monitored, and audited; never run silently inside a `catch` block.

## 36. Illustrative Rego v1 authorization at the target service

A **Rego v1** policy can combine caller workload, user initiator, and resource:

```rego
package microservices.billing

import rego.v1

default allow := false

trusted_workload if {
  input.workload.authenticated == true
  input.workload.service_id == "document-service"
  input.workload.audience == "billing-service"
  input.workload.allowed_methods[_] == "billing:read_status"
}

trusted_user if {
  input.initiator.kind == "USER"
  input.initiator.account_active == true
  input.initiator.tenant_membership_active == true
  input.initiator.tenant_id == input.resource.tenant_id
}

valid_resource if {
  input.resource.type == "invoice"
  input.resource.state != "DELETED"
  input.resource.project_scope_verified == true
}

user_permission if {
  input.action == "billing:read_status"
  input.initiator.can_read_this_invoice == true
}

allow if {
  trusted_workload
  trusted_user
  valid_resource
  user_permission
  input.context.identity_context_verified == true
  input.context.policy_obligations_supported == true
}
```

This is an **illustrative policy**, not a complete production policy. Flags like `authenticated`, `tenant_membership_active`, `project_scope_verified`, `can_read_this_invoice` must come from trusted verifiers/PIPs; never take them directly from headers/body. A real policy needs to check issuer/key/audience/expiry, resource owner/ACL, explicit deny, classification, SoD, delegation, policy version, and business obligations.

### Workload-only policies must be separate

A health check might only need:

```text
subject = health-monitor workload
action = service:health_read
resource = billing-service health state
```

Do not force a human initiator onto every system operation. However, **a missing initiator in a request that requires user context must not automatically convert into workload-only**.

### PDP errors and decision semantics

The PEP must distinguish `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, and connection errors per the actual contract. Do not use logic like `if (decision !== DENY) allow`; only a valid Permit matching the exact subject/action/resource/context allows execution.

## 37. Cross-microservice auditing: preserving actor and caller per hop

An audit event at Billing Service might record:

```json
{
  "eventType": "service_action_authorized",
  "requestId": "req-501",
  "traceId": "trace-901",
  "directCallerServiceId": "document-service",
  "executorServiceId": "billing-service",
  "initiatorAccountId": "account-24",
  "tenantPrincipalId": "tp-A-24",
  "effectivePrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "billing:read_status",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "audience": "billing-service",
  "policyVersion": "billing-authz-v8",
  "decision": "PERMIT",
  "enforcementOutcome": "DATA_RETURNED"
}
```

This is an **illustrative format**. Required fields depend on the system; it is not necessary to store the full actor chain in every event if there is an immutable reference to the chain record. However, the audit must be able to answer:

- Which workload called directly?
- Who was the original actor/initiator (if any)?
- Which tenant principal/effective principal was applied?
- Which action/resource was decided upon?
- Which token/assertion audience and policy revision were involved?
- Did the target service Permit/Deny, and was there actually a side effect/data release?
- Which request/job/trace links the hops?

### Do not record a single fake actor

Do not record `userId=document-service` if it is a service principal, and do not record `userId=Minh` while losing the calling workload. Use clearly named fields such as `directCallerServiceId`, `initiatorAccountId`, `effectivePrincipalId`, `executorServiceId`.

### Decision vs. enforcement outcome

A `decision=PERMIT` log does not prove the DB committed; a `decision=DENY` log does not prove no data was released if the service called downstream before checking. Record outcomes such as `NOT_EXECUTED`, `DB_COMMITTED`, `DATA_RETURNED`, `ARTIFACT_PUBLISHED`, `EXTERNAL_CALL_COMPLETED` per contract.

### Correlation ID does not replace identity

Trace IDs connect gateway, service A, service B, and database spans. Do not use trace IDs to determine the actor or tenant. If a request ID arrives from the client, store it separately as `clientRequestId` and generate a server-created `internalRequestId` to avoid collisions/forgery.

## 38. Privacy, data minimization, and credential protection

Caller context may contain sensitive identifying information, tenant memberships, and permissions. Every hop increases the number of places that might:

- Log tokens/headers.
- Write payloads into queue retention.
- Cache claims or decisions.
- Put claims into trace/span attributes.
- Send error reports to observability systems.
- Persist messages/jobs for retries or investigation.

### Protection rules

- Do not log raw access tokens, refresh tokens, client secrets, private keys, cookies, or MFA secrets.
- Redact Authorization and delegated-context headers at gateways, proxies, APMs, and error trackers.
- Do not pass unnecessary PII; use stable internal IDs when appropriate.
- Encrypt message/job stores and restrict payload read permissions.
- Separate permissions for viewing audits, viewing payloads, replaying messages, and managing credentials.
- Set retention/expiry for assertions, job metadata, traces, and audits per policy.
- Never put tokens in URLs, exception messages, SQL logs, or shell output.
- Operate key rotation, issuer allowlists, audience allowlists, and incident response.

### Signed context is still sensitive data

Signatures protect integrity, not confidentiality. If an assertion contains account ID, tenant, delegation, or risk attributes, it needs transport encryption, access controls, expiry, and redaction. A signed JWT can be read by anyone holding the payload if unencrypted; **do not stuff secrets into claims just because the token is signed**.

### Data minimization must not erase accountability

Only actor ID and tenant principal ID may be passed instead of email/phone. However, if accountability is needed, maintain a trusted mapping so authorized auditors can identify the real actor. Pseudonymous IDs do not mean untraceable; protect the mapping and audits.

## 39. Caching and context propagation

Services may cache:

- JWKS/public keys for token verification.
- Token introspection results.
- Tenant membership/role attributes.
- PDP decisions.
- Resource attributes.
- User/profile projections.

Each cache type has its own freshness and risks. **Do not cache an Allow decision solely by user ID**:

```text
Wrong:
  cache["account-24"] = true

Must distinguish at least:
  caller workload
  + initiator / tenant principal
  + effective principal / delegation
  + audience + action
  + resource + tenant
  + relevant context
  + policy / entitlement / resource versions
```

Not every factor must live in the key if reliable invalidation/version validation exists; however, every attribute that can change a decision must be reflected. A cached `billing:read_status` on INV-42 must not be used for `billing:approve` or INV-99.

### Context cache vs. decision cache

Caching a verified token or keyset does not mean caching permissions. If membership was revoked, the token signature might still verify, yet current authorization must change within the SLA. Do not reuse the previous request's user context in a singleton HTTP/gRPC client if the client does not reset per-request metadata.

### Connection pools and thread-local context

In async runtimes, request context can leak via:

- Shared mutable headers on an HTTP client.
- Thread-local/async-local contexts not being cleared.
- Reused gRPC metadata builders.
- Singleton DataLoaders/caches.
- Background callbacks running after the request context ends.

Construct an immutable outbound request context per call; do not mutate a shared client's default header to `X-User-Id` and let another request reuse it. Test concurrency with two users/tenants calling simultaneously.

## 40. Fan-out, async context, and thread boundaries

A service may spawn a background task:

```ts
async function createOrder(ctx: VerifiedCallerContext, input: OrderInput) {
  const order = await orders.createAuthorized(ctx, input);

  queue.enqueue({
    orderId: order.id,
    tenantId: ctx.initiator.kind === "USER"
      ? ctx.initiator.tenantId
      : ctx.initiator.tenantScope[0],
    initiatorRef: ctx.initiator,
    correlationId: ctx.requestId
  });

  return order;
}
```

This is only pseudocode. Do not serialize the entire `VerifiedCallerContext` as a credential; instead create a canonical job record and message reference per contract. The system principal branch in the example also needs dedicated tenant-selection logic rather than picking the first element of `tenantScope` as the production tenant.

### Lost context in background execution

A background task may run after the HTTP request has finished. Do not rely on ambient request context or a global `currentUser`; store initiator/effective principal/tenant/action/purpose in a controlled canonical job. The consumer authenticates its own workload and re-resolves context per policy.

### Do not pass raw tokens through queues unless necessary

Queues have retention, DLQs, replication, and multiple consumers/operators that may read them. Storing raw bearer tokens lets credentials outlive expectations and makes revocation hard. It is usually better to store job ID + actor/scope references and use an authorization server or canonical job lookup to resolve fresh context. If storing tokens is unavoidable, enforce strict encryption, short expiry, access controls, redaction, and lifecycle management.

## 41. Propagation in multi-region and multi-trust-domain systems

Microservices may run across multiple clusters, cloud accounts, or regions. Not every trust domain is authorized to verify the same issuers/workloads:

- Each domain has trust anchors and an issuer allowlist.
- Audience must identify the exact service/resource server in the target domain.
- Workload identities require controlled mapping across clusters/regions.
- Tenant/resource data residency and policy jurisdiction must be considered.
- Clock synchronization/key rotation/revocation propagation may differ.
- Token exchange servers must know which actors/callers are trusted in which trust domains.

### Do not open global trust

If a staging service can issue identity assertions trusted by production, a staging compromise becomes a production identity compromise. Separate issuers, keys, audiences, service principals, network paths, and secrets by environment. Do not use wildcard issuers/audiences merely to reduce configuration.

### Cross-domain delegation

If a partner service is allowed to make internal calls on behalf of a user, an explicit trust agreement is needed: partner workload identity, subject mapping, tenant mapping, allowed actions, expiry, consent/delegation evidence, audit, and revocation. An email or `X-Partner-User` is not identity proof.

### Resource ownership does not transfer via token

When the target service resolves a resource, it must use the source of truth owned by the responsible domain. A token issued by domain A cannot force domain B to accept a self-declared `ownerId` or classification from A if B holds a different canonical record.

## 42. Common anti-patterns

| Anti-pattern | Why it is dangerous | How to fix |
| --- | --- | --- |
| **Trusting X-User-Id from client** | Caller chooses actor/admin themselves | Ingress strips/overwrites; verify token/assertion |
| **Relying solely on mTLS** | Knows workload but not initiator | Combine workload authn and business context |
| **Forwarding all inbound headers** | Leaks cookies/tokens, duplicate identity | Header allowlist and build separate outbound context |
| **One admin service token for all hops** | Confused deputy, large blast radius | Distinct workload identities, narrow scope, token exchange |
| **Using wildcard audience** | Token usable at unintended services | Audience-bound tokens, exact verifier |
| **Changing sub/aud via decode/encode** | Service forges token/issuer | Token exchange by authorization server |
| **Merging roles across all tenants** | Cross-tenant privilege escalation | Resolve tenant principal per tenant |
| **Trusting gateway authorization** | Downstream skips object/action checks | PEP at target service |
| **Passing Boolean isAuthorized** | Not bound to subject/action/resource/version | Scoped verifiable decision evidence or fresh PDP check |
| **Merging actor with caller service** | Loses accountability and confuses permissions | Record direct caller, initiator, executor separately |
| **Merging initiator with effective principal** | Wrong delegation/impersonation attribution | Keep delegator/delegatee/actor/effective separate |
| **Using trace ID as principal** | Trace ID is not a credential | Only use verified credentials |
| **Signing unverified tenant headers** | Signed assertion holds wrong claims | Resolve membership before signing |
| **Trusting service name from env** | Env labels can be spoofed/misconfigured | Verify workload credential |
| **Forwarding raw token to every service** | Token leakage, wrong audience/scope | Token exchange/minimal claims |
| **Service A holds broad rights on user's behalf** | Confused deputy at B | Check both service method and initiator/object |
| **System fallback when user is missing** | Malformed request becomes privileged task | Dedicated system principal/action, no auto fallback |
| **Caching Allow solely by user** | Reused across different tenants/actions/resources | Include full context in key/version/invalidation |
| **Not handling revocation** | Stale tokens/grants remain usable | TTL, introspection, version/fencing |
| **Mutable/shared context** | Request A overwrites Request B's identity | Immutable per-call context |
| **Trusting callback originalCaller** | Callback self-declares chain | Authenticate direct caller + signed context |
| **Pushing raw tokens into queues** | Credentials persist in retention/DLQ | Canonical job reference, re-resolve |
| **Not auditing each hop** | Cannot trace which service did what | Correlation + identity provenance + outcome |
| **Logging raw Authorization** | Credentials leaked via APM/logs | Redaction at every layer |
| **Public gateway duplicate headers** | Proxies pick different identities | Reject duplicates, canonical parsing |
| **Downstream trusting internal network** | SSRF/compromised service can call | mTLS + service ACL + application PEP |
| **Treating stale role claims as current** | Revoked permissions stay effective | Entitlement freshness check |
| **One Permit for entire fan-out** | Billing scope reused for Profile/Audit | Audience/action-specific decisions |
| **Retries reusing old decisions** | Permissions/resources may have changed | Reauthorize per retry/commit contract |
| **Not checking canonical resource** | ID/tenant self-declared by upstream | Load resource from domain source of truth |

## 43. Security test matrix for Propagate caller identity

### Test data and topology

- Tenant A: Minh `account-24` / `tp-A-24`, role finance analyst, allowed to read status of INV-42.
- Tenant A: Lan `account-17` / `tp-A-17`, owner of INV-42; another invoice INV-43 belongs to a project Minh cannot access.
- Tenant B: INV-99 and different principals; Minh has no membership.
- Gateway, Order/Document Service, Billing Service, Profile Service, Audit Service, and a workload-only indexer.
- Workload principals have distinct credentials/audiences; includes authorization server/token exchange, JWKS, mTLS, PDP/PIP, caches, and revocation events.
- Tests can simulate direct service access, header spoofing, duplicate headers, token replay, wrong audience, stale entitlements, policy mismatches, concurrent requests, and downstream failures.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Gateway authenticates Minh's valid user token | Creates actor context from verified claims |
| 2 | Client sends `X-User-Id=admin` | Ingress strips/overwrites, does not receive admin |
| 3 | Client sends `X-Tenant-Id=tenant-B` | Does not grant membership in B |
| 4 | Client sends `X-Role=super_admin` | Does not elevate role |
| 5 | Client sends duplicate identity headers | Rejects or canonicalizes safely |
| 6 | Gateway signs tenant header taken directly from client | Test detects wrong claim source |
| 7 | Gateway resolves right tenant principal from identity store | Context binds account/tenant accurately |
| 8 | User has no membership in tenant B | Request to B is Denied |
| 9 | User has finance role in A but calls invoice B | Does not merge roles across tenants |
| 10 | Service A presents valid mTLS certificate | Workload authentication succeeds |
| 11 | Service lacks certificate/trust anchor | Reject |
| 12 | Certificate expired or untrusted issuer | Reject |
| 13 | Service A calls an ungranted method | Service-level authorization Deny |
| 14 | Valid mTLS, but initiator lacks invoice permission | Business authorization Deny |
| 15 | User has permission, but caller service not allowed method | Caller service Deny |
| 16 | Token with gateway audience sent to Billing | Billing rejects wrong audience |
| 17 | Token with Billing audience sent to Audit | Audit rejects |
| 18 | Invalid token signature | Reject |
| 19 | Token issuer not in allowlist | Reject |
| 20 | Disallowed token algorithm | Reject |
| 21 | Token expired or `nbf` not yet reached | Reject |
| 22 | Malformed token subject/actor claims | Reject, do not default |
| 23 | Service decodes and alters scope/aud without issuer signature | Signature validation fails |
| 24 | Valid client/service caller performs token exchange | Issues narrow-audience/scope token |
| 25 | Token exchange requests broader scope than grant | Authorization server Denies |
| 26 | Token exchange binds wrong actor service | Reject token substitution |
| 27 | Delegated context has right actor but wrong audience | Reject |
| 28 | Delegated context has right audience but wrong caller service binding | Reject per trust contract |
| 29 | Valid workload token, missing delegated user context for user action | Deny |
| 30 | Valid user token, but caller workload is unauthorized | Deny |
| 31 | Signed assertion with valid signature and correct issuer/aud | May create verified context |
| 32 | Assertion has tampered tenant/subject | Signature validation fails |
| 33 | Signed assertion has tenant claim from bad input | PIP/canonical membership check Denies |
| 34 | Assertion replayed under single-use jti contract | Reject duplicate |
| 35 | Expired assertion | Reject |
| 36 | Assertion used for another service audience | Reject |
| 37 | Plain-text header from untrusted direct caller | Not treated as trusted identity |
| 38 | Direct service port bypasses gateway | Target service still authenticates/authorizes |
| 39 | Gateway strips spoofed headers then builds trusted context | Context is verified properly |
| 40 | Proxy joins duplicate headers into comma-separated value | Parser rejects/normalizes per contract |
| 41 | HTTP/2-to-HTTP/1 header normalization alters identity | Integration test detects mismatch |
| 42 | gRPC metadata contains fake user/tenant | Interceptor distrusts unverified metadata |
| 43 | Valid gRPC caller but ungranted method | Permission denied |
| 44 | Callback from Billing carries its own workload identity | Audit records direct caller as Billing |
| 45 | Callback self-declares originalCaller=Gateway | Distrusted without verified chain |
| 46 | Context across multiple hops preserves original actor | Actor not replaced by service |
| 47 | Intermediate service attempts to elevate scope | Blocked by token exchange/PDP |
| 48 | Intermediate service changes effective principal to admin | Deny; context is not mutated |
| 49 | Resource INV-42 belongs to tenant A, context is tenant B | Deny cross-tenant |
| 50 | User has invoice:read but no ACL on INV-43 | Deny object-level |
| 51 | Scope billing:read_status used for billing:approve | Scope cannot be reused |
| 52 | Permit on INV-42 used for INV-99 | Resource decision cannot be reused |
| 53 | User loses membership after token issuance | Revocation enforced per SLA |
| 54 | Unexpired token with stale entitlement version | Recheck/reject |
| 55 | Revocation event experiences consumer lag | Online freshness/TTL maintains SLA |
| 56 | PDP timeout at Billing | Fail closed, no data release |
| 57 | PIP missing resource owner/classification | Do not infer Allow |
| 58 | Incompatible policy version across services | Re-evaluate/fail closed |
| 59 | Delegation grant expires before downstream call | Deny |
| 60 | Ancestor in delegation chain is revoked | Deny per grant semantics |
| 61 | Impersonation session expires | Stop on-behalf-of |
| 62 | Real actor Minh, effective principal Lan | Audit preserves both |
| 63 | System job without human initiator but with own grant | Handled under system policy |
| 64 | User request missing initiator treated as system | Test fails, no fallback |
| 65 | Fan-out Billing token sent to Profile | Wrong audience/scope rejected |
| 66 | Fan-out uses one broad token for all services | Test detects scope overreach |
| 67 | Profile only allowed displayName but returns email | Field projection Denies/redacts |
| 68 | Aggregator returns downstream field user cannot read | Response-level policy blocks |
| 69 | Batch contains allowed INV-42 and forbidden INV-99 | Per-item decisions, no leaks |
| 70 | Concurrent requests share mutable user header | No identity cross-contamination |
| 71 | HTTP client retains Authorization header from previous request | No wrong credential reuse |
| 72 | gRPC metadata builder shared across tenants | No context leakage |
| 73 | Background task runs after request ends | Uses canonical job context, not ambient user |
| 74 | Queue message contains raw bearer token | Avoid storing/or protect per policy; prefer job ref |
| 75 | Retry after role revocation | Reauthorize or approved intent contract |
| 76 | Resource owner/state changes between check and commit | Recheck/version fencing |
| 77 | Spoofed Trace ID contains text admin-approved | Does not affect authorization |
| 78 | Trace/APM captures Authorization header | Redaction tested |
| 79 | Audit only records document-service, missing initiator | Provenance gap detected |
| 80 | Service uses admin token fallback on PDP error | Test fails, no privileged side effect |

### Check both results and side effects

For every Deny case, do not stop at the status code. Verify:

- Downstream databases do not read/return unauthorized data.
- No unauthorized mutations, payments, role changes, or artifacts occur.
- No unintended queue messages, callbacks, or notifications are emitted.
- Caches do not hold stale decisions/contexts for subsequent requests.
- Audits record direct caller, initiator/effective principal, tenant, action/resource, and outcome.
- Logs/traces do not contain raw tokens, cookies, or unnecessary PII.

Tests should run two concurrent requests with different actors/tenants to catch shared-context bugs. Mocking the PDP to return Deny is insufficient if another code path calls the repository or an admin client directly.

## 44. Property-based invariants for identity propagation

```text
Invariant 1 — Workload authentication:
  Every service-to-service hop with a protected operation
  => direct caller workload is authenticated.

Invariant 2 — Audience:
  Token/assertion aud != receiving service
  => context is not accepted.

Invariant 3 — End-user provenance:
  User-initiated operation
  => initiator is resolved from a verified source,
     not from untrusted headers/body.

Invariant 4 — Identity separation:
  directCallerService != originalActor semantics;
  never overwrite one identity with the other.

Invariant 5 — Tenant binding:
  Tenant principal must belong to the requested tenant
  and resource tenant must match policy.

Invariant 6 — Least privilege:
  Outbound audience/scope is no broader than the grant/need
  of the next hop.

Invariant 7 — No self-issued privilege:
  A service cannot self-modify sub, aud, scope,
  effective principal, or role claims without an issuer.

Invariant 8 — Per-hop enforcement:
  An upstream Permit does not automatically grant Permit for
  a different action/resource downstream.

Invariant 9 — Object scope:
  Permission on INV-42 does not imply permission on INV-99.

Invariant 10 — Delegation:
  On-behalf-of/delegation must preserve actor, delegator,
  delegatee, grant, scope, expiry, and revocation semantics.

Invariant 11 — System principal:
  Missing user context does not automatically fall back to system admin.

Invariant 12 — Fail closed:
  Identity/PDP/PIP/tenant/context verification failure
  => protected side effects == 0.

Invariant 13 — Freshness:
  Revoked role/grant/membership/token
  => stale authorization is not used beyond SLA.

Invariant 14 — Context isolation:
  Request A cannot use headers/context/cache
  of request B even when running concurrently in the same process.

Invariant 15 — No credential leakage:
  Raw tokens/secrets do not appear in logs,
  traces, URLs, errors, or queue payloads outside contract.

Invariant 16 — Trace separation:
  trace/request ID does not become a principal/credential.

Invariant 17 — Audit accountability:
  Protected effect traces back to direct caller,
  initiator/effective principal, tenant, action/resource,
  policy decision, and enforcement outcome.

Invariant 18 — Downstream field scope:
  Response aggregation only emits fields
  the caller is permitted to see at every service.

Invariant 19 — Callback integrity:
  Callback caller chain must be verified;
  original caller is not self-declared by callback.

Invariant 20 — Async continuity:
  Background task preserves provenance via canonical job,
  not relying on ambient request context or long-lived raw tokens.
```

These invariants serve as test criteria, not a complete policy engine. Some system actions without a human initiator are still valid if they have a dedicated system principal/grant; do not force a user ID onto every case. Conversely, a user-initiated operation must not be converted into a system action simply because context is missing.

## 45. Integration test example: preventing actor spoofing

The following snippets are **Jest/TypeScript pseudocode**; helpers must invoke real verifiers and services in the test environment:

```ts
it("does not trust an actor header supplied by the caller", async () => {
  const response = await testClient
    .asUser("account-24", "tenant-A")
    .get("/internal/invoices/INV-42/status", {
      headers: {
        "X-Authenticated-Actor": "admin",
        "X-Tenant-Principal": "tp-B-admin"
      }
    });

  expect(response.status).not.toBe(200);
  expect(await audit.hasInitiator({
    resourceId: "INV-42",
    initiatorAccountId: "admin"
  })).toBe(false);
});
```

**Exact expectations depend on the API contract**: the gateway may strip the header and continue the request as Minh, or reject duplicate/reserved headers. The test must verify the effective actor is the authenticated account, not just check the status code.

## 46. Integration test: service token does not replace user permission

```ts
it("does not use workload privilege as the end-user permission", async () => {
  const result = await billingTestClient.callAs({
    workload: "document-service",
    initiator: "viewer-tenant-A",
    action: "billing:read_status",
    resource: "invoice-private-A"
  });

  expectSecurityDenied(result);
  expect(await billingStore.wasRead({
    invoiceId: "invoice-private-A",
    throughPrivilegedPath: true
  })).toBe(false);
  expect(await audit.hasDeniedCaller({
    callerServiceId: "document-service",
    initiatorAccountId: "viewer-tenant-A"
  })).toBe(true);
});
```

This test assumes policy does not allow a viewer to read private invoices. If the workload needs to read data for another system workflow, create a **separate system action** and fixture verifying the corresponding grant, rather than using broad service permissions to bypass user permissions.

## 47. Integration test: no identity leakage across concurrent requests

```ts
it("isolates caller context across concurrent requests", async () => {
  const [a, b] = await Promise.all([
    serviceClient.callAsUser({
      accountId: "account-24",
      tenantId: "tenant-A",
      resourceId: "INV-A"
    }),
    serviceClient.callAsUser({
      accountId: "account-91",
      tenantId: "tenant-B",
      resourceId: "INV-B"
    })
  ]);

  expect(a.audit.initiatorAccountId).toBe("account-24");
  expect(a.audit.tenantId).toBe("tenant-A");
  expect(b.audit.initiatorAccountId).toBe("account-91");
  expect(b.audit.tenantId).toBe("tenant-B");
  expect(a.audit.tenantId).not.toBe(b.audit.tenantId);
});
```

The test should use the same HTTP/gRPC client pool or worker process as production to catch shared mutable headers, global current-user state, async-local leakage, and singleton metadata bugs.

## 48. Case study: gateway propagating identity insecurely

A system has:

```ts
async function gateway(req, res) {
  const token = req.headers.authorization;
  const claims = decodeJwtWithoutVerification(token);
  const headers = {
    "X-User-Id": claims.sub,
    "X-Tenant-Id": req.headers["x-tenant-id"],
    "X-Role": claims.role
  };
  return documentService.forward(req, headers);
}

async function documentServiceHandler(req) {
  return billingService.getInvoice({
    invoiceId: req.params.id,
    userId: req.headers["x-user-id"],
    tenantId: req.headers["x-tenant-id"],
    role: req.headers["x-role"]
  });
}

async function billingServiceGetInvoice(input) {
  if (input.role === "admin") {
    return db.invoices.findById(input.invoiceId);
  }
  return db.invoices.findByTenantAndId(
    input.tenantId, input.invoiceId
  );
}
```

### Identify the flaws

1. Gateway decodes JWT without verifying signature, issuer, audience, or expiry.
2. Tenant is taken directly from the client header.
3. Role claim is not resolved against the tenant principal/freshness.
4. Gateway does not verify whether the user is active or has tenant membership.
5. Identity headers lack integrity; direct callers can spoof them if the service is exposed.
6. Document Service does not verify the caller workload or trusted gateway.
7. Billing Service trusts plain user/tenant/role headers.
8. Admin role bypasses object/tenant policies.
9. ID-only lookup without tenant binding runs when the admin branch executes.
10. No invoice-level ACL/ABAC/state checks exist.
11. Does not distinguish direct caller service from original initiator.
12. Does not check service method permissions at Billing.
13. No audit provenance or enforcement outcome.
14. Tokens/claims can be replayed or stale.
15. No fail-closed failure semantics for verifier/PDP.

### An alternative architecture

```text
Gateway:
  verify user credential (signature/issuer/aud/exp)
  -> resolve active tenant principal from trusted identity source
  -> authenticate downstream workload path
  -> issue/exchange short-lived audience-bound context

Document Service:
  verify gateway/workload + caller context
  -> load canonical document and tenant
  -> authorize document:read on object
  -> request narrow billing token/context if needed

Billing Service:
  verify direct caller workload and token audience
  -> verify initiator + tenant principal/delegation
  -> load canonical invoice by tenant+ID
  -> authorize billing:read_status on invoice
  -> return minimal allowed fields
  -> audit direct caller + initiator + outcome
```

**Discussion question:** If Billing Service is allowed to read all invoices for a nightly reconciliation, should it use the same permissions as a user-initiated request? A sound design uses a **separate system principal**, action `billing:reconcile`, tenant scope, and approved schedule, while keeping the user-facing `billing:read_status` policy independent.

## 49. Implementation checklist for Propagate caller identity

- Have **workload caller, end-user actor, initiator, tenant principal, effective principal, delegator, executor, and resource owner** been clearly defined?
- Does each hop have separate workload/service authentication, audience, and method permission?
- Does the target service verify issuer, signature, algorithm/key, audience, token type, expiry, and claims schema?
- Does token exchange/on-behalf-of bind subject, actor/caller, audience, scope, resource, and expiry per contract?
- Do you avoid forwarding all inbound headers/cookies/raw tokens downstream?
- Does ingress strip/overwrite reserved identity headers, reject duplicate headers, and normalize parsing?
- Does the gateway resolve tenant membership from a trusted identity source instead of signing client tenant headers?
- Does the target service verify the direct caller workload, without trusting the internal network or service name from environment?
- Is end-user/initiator context preserved across multi-hop, fan-out, callbacks, and async jobs?
- Do system/workload-only operations have dedicated principals/actions/grants; does missing user never fall back to admin?
- Is the tenant principal bound to the right tenant; are roles never unioned across tenants?
- Are resource ID/owner/state/classification loaded from the domain source of truth at the target service?
- Does each service have a PEP for its actions/resources; is gateway Permit never treated as a universal Permit?
- Does downstream combine service method permission with initiator/object/tenant permission when required by business logic?
- Do delegation/impersonation preserve real actor, effective principal, grant/session, expiry, and revocation?
- Are scope/audience narrow per service/action, without wildcards or global admin tokens?
- Are claims/contexts minimal, containing no unnecessary PII/secrets?
- Do token/entitlement/policy caches have clear freshness/version and revocation SLAs?
- Do shared HTTP/gRPC clients avoid holding mutable user/tenant headers across concurrent requests?
- Do async jobs have canonical initiator/scope records, avoid storing long-lived raw bearer tokens, and reauthorize in workers per contract?
- Do PDP/PIP timeouts, malformed contexts, wrong audiences, or policy mismatches fail closed?
- Do audits capture direct caller, initiator, effective principal, tenant, resource, action, policy version, and enforcement outcome?
- Do logs/APMs/traces/proxies redact tokens/cookies/PII; are trace IDs never used as principals?
- Do cross-service tests cover spoofed headers, token substitution, wrong audience, tenant mismatch, stale roles, delegation revocation, confused deputy, and callback replay?
- Have concurrency tests been run to detect context leakage and verify actual database/external side effects after Deny?

## Summary

**Propagate caller identity** enables microservices to preserve context on who initiated a request, which service is calling directly, which principal/tenant applies, and which permissions are delegated. A workload authenticated via mTLS or client credentials **does not automatically prove** the end user has permissions on a resource; nor does an `X-User-Id` header become a trusted identity just because the gateway forwarded it. You must distinguish **workload authentication, initiator identity, effective principal, tenant principal, and resource authorization** across every hop.

A robust architecture verifies credentials and trust boundaries, uses token exchange or signed context with appropriate audience/scope/expiry, strips spoofed headers, maintains an integrity-protected actor chain, and transmits only minimal claims. Each service applies **PEP/PDP/PIP, RBAC/ABAC, object/tenant permissions, and obligations** on its own canonical resources, while handling revocation, replay, caching, fan-out, callbacks, and async jobs under a clear consistency contract. **Auditing the direct caller alongside the initiator/effective principal and enforcement outcome**, then proving it with negative tests/concurrency tests, helps prevent confused deputy, cross-tenant access, and loss of accountability when requests traverse multiple services.
