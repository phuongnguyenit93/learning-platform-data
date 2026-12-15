# Service-to-service authorization — Authorization between services in a microservices architecture

> **Chapter:** Microservices  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** When one service calls another, the target server must verify the **identity of the calling workload** and decide **which service is allowed to perform what action on which resource, belonging to which tenant, and in what context**. Internal connectivity, mTLS, or a valid token **does not automatically grant business permissions**.

A SaaS platform has the following flow:

~~~text
Browser -> API Gateway -> order-service -> invoice-service
                                     \-> notification-service
batch-worker -----------------------> invoice-service
support-service --------------------> invoice-service
~~~

A call:

~~~http
POST /internal/tenants/t1/invoices/inv42/approve
Authorization: Bearer <service-token>
Content-Type: application/json

{"approvedBy":"u17","tenantId":"t1"}
~~~

If `invoice-service` only verifies that the request comes from an mTLS-connected service, that service can be abused to select an invoice of another tenant, spoof the approver, or perform an over-privileged action. `order-service` might need to read an invoice to display an order, but **that does not grant it permission to approve, delete, or refund an invoice**.

**Service-to-service authorization** is the granting and enforcement of **permissions for a calling workload/service to access APIs/resources belonging to another service**, potentially including end-user-delegated permissions, tenant/object policies, ABAC workflows, deny rules, and auditing. This is a natural extension of the **subject – action – resource – context** model, RBAC, ABAC, object-level authorization, tenant isolation, and server-side enforcement.

### Learning Outcomes

After this lesson, learners can:

- Distinguish between service authentication, service authorization, and user delegation/on-behalf-of.
- Design workload identities and service permissions following least privilege.
- Understand mTLS, service mesh, SPIFFE-style identities, OAuth 2.0 service tokens, audience/scope/expiry.
- Prevent token substitution, confused deputy, BOLA, BFLA, and lateral movement.
- Apply PEP/PDP/PIP/PAP at the target service, checking actor service, user, tenant, action, and resource.
- Write TypeScript middleware/PDP examples, guarded SQL, and authorization across gRPC, queues, and workers.
- Design policy versioning, token rotation/revocation, consistency, auditing, and test matrices.

## 1. Authentication differs from authorization between services

**Service authentication** answers: "Which workload identity does this request prove?"  
**Service authorization** answers: "What is that workload allowed to do on this API/action/resource?"  
**End-user authorization** answers: "If the call acts on behalf of a user, does the user have that permission on the specific object?"

Example:

~~~text
callerService = service:order-service
targetService = service:invoice-service
businessAction = invoice.readSummary
resource = invoice:inv42
resourceTenant = t1
originalUser = user:u17 (if a delegated flow is present)
~~~

A valid mTLS certificate can identify `order-service`. It **does not prove** that `order-service` has the `invoice.approve` permission, and it does not prove that `u17` approved it.

| Check | Type | Example |
|---|---|---|
| Valid certificate/token? | Authentication | Verify certificate, JWT signature, issuer/audience |
| Service allowed to call function? | Function-level | `order-service` has `invoice.readSummary` |
| Tenant allowed? | Tenant-level | Grant for `t1` |
| Object allowed? | Object-level | `inv42` belongs to the right tenant/order |
| Original user has permission? | Delegated authorization | `u17` is allowed to view `inv42` |
| State/business policy valid? | ABAC/SoD | Invoice is in the appropriate state, independent approval |
| Which fields are exposed? | Field-level | Amount is readable, payment secret is not leaked |
| Permission still valid at write time? | Enforcement | Conditional update/transaction |

**Authenticated ≠ authorized.** Do not skip object-level checks just because the calling service is "internal".

## 2. Distinguishing actor, workload, and resource

In microservices, "who is calling" can sometimes have multiple layers:

| Component | Meaning | Trusted Source |
|---|---|---|
| `callerService` | Workload directly calling the target API | Validated mTLS/token |
| `targetService` | Workload/API receiving the request | Service routing/audience |
| `originalUser` | End user initiating the request if present | Validated user/delegation context |
| `effectiveSubject` | Subject used in business policy | PDP-defined |
| `tenantId` | Tenant of the object and access scope | Trusted DB/PIP, membership |
| `resourceId` | Requested resource | Request ID + DB resolution |
| `delegationGrant` | Actions allowed on behalf of the user | Trusted issuer/authorization service |
| `purpose` | Business/job reason | Verified workflow/ticket |

### Two types of operations

Machine-owned:

~~~text
retention-worker ->
document-service: document.expireByRetentionPolicy
subject = service:retention-worker
~~~

On-behalf-of:

~~~text
u17 -> order-service -> invoice-service
callerService = order-service
originalUser = u17
requestedAction = invoice.readSummary
~~~

In the latter flow, the target usually must check **both the caller service and the original user**. Do not turn the original user into the service, and do not use a boolean `isInternal=true` to bypass user permissions.

## 3. Threat model: why is an internal network not secure enough?

Dangerous assumptions:

- "Running in the same Kubernetes namespace/VPC means every service has permission."
- "mTLS succeeded, so approving an invoice is allowed."
- "The API gateway already authenticated the user, so downstream doesn't need authz."
- "`X-Service-Name` in the header is a trusted identity."
- "A workload with `invoice.read` also has `invoice.refund` permission."
- "A worker has no user, so it can write to every tenant."
- "A JWT with the same issuer can be accepted by any target service."
- "If the PDP times out, we should allow to avoid downtime."

Real risks:

1. **Lateral movement:** A low-privilege service is compromised and calls high-privilege service APIs.
2. **Confused deputy:** A privileged service is used to act on behalf of an under-privileged actor.
3. **Cross-tenant BOLA:** The caller selects an object ID belonging to another tenant.
4. **BFLA:** The caller invokes an administrative action beyond its scope.
5. **Token substitution:** A token with a different audience or a different token type is accepted.
6. **Header spoofing:** The caller sends forged `X-User-Id`/`X-Tenant-Id`.
7. **Stale grants:** A role/service grant has been revoked, but the cache still returns ALLOW.
8. **Overprivileged service principal:** All workloads share a common root secret.
9. **Data-layer bypass:** Raw SQL/workers write to the DB without going through guards.
10. **Lost actor in audit:** Logs only record the target service or target user.

**Design under the assumption that an internal workload can be compromised** and is granted only least privilege.

## 4. Zero trust architecture and layer responsibilities

~~~mermaid
flowchart TD
    A[User or Scheduler] --> B[Caller service]
    B --> C[Workload identity and mTLS token]
    C --> D[Target PEP verifies caller token]
    D --> E[PIP roles membership resource tenant]
    F[PAP policies grants deny rules versions] --> G[PDP evaluates action object context]
    E --> G
    G --> H{PERMIT?}
    H -- No --> I[DENY audit]
    H -- Yes --> J[Handler repository guards]
    J --> K[DB transaction output projection]
    K --> L[Audit decision and outcome]
~~~

Roles:

- **PEP:** Intercepts at the target service before side effects; gateway/mesh can add extra barriers.
- **PDP:** Returns PERMIT/DENY/obligations given caller, action, resource, and context.
- **PIP:** Provides caller identity, grants, user memberships, tenant/resource/ACL/state.
- **PAP:** Manages permissions, role assignments, policy versions, and revocation.
- **Repository/DB:** Enforces the right rows/fields and mutation conditions.
- **Audit:** Records full service actor, delegated user if present, action/resource, decision, and outcome.

**Zero trust** means no privileges are inherited solely because the network/namespace/cluster is connected. Every boundary must verify according to appropriate authority evidence.

## 5. Inter-service permission matrix

Suppose we have:

~~~text
order-service
invoice-service
payment-service
notification-service
retention-worker
admin-service
~~~

| Caller → Target | Business action | Default policy |
|---|---|---|
| order → invoice | `invoice.readSummary` | May PERMIT for the right tenant/order |
| order → invoice | `invoice.approve` | DENY |
| payment → invoice | `invoice.markPaidFromVerifiedSettlement` | Only when settlement evidence is valid |
| notification → invoice | `invoice.readRecipientMetadata` | Narrow PERMIT, field-filtered |
| notification → invoice | `invoice.updateAmount` | DENY |
| retention-worker → document | `document.expireByRetentionPolicy` | By tenant/job scope |
| admin → invoice | `invoice.refund` | Do not auto-PERMIT just because the name is "admin" |
| Unknown workload → any target | Any action | DENY |

**An endpoint name or service name does not automatically grant permission.** A `POST /internal/invoices/markPaid` must map to the exact business action.

A permission catalog:

~~~text
invoice.readSummary
invoice.readSensitive
invoice.createFromOrder
invoice.markPaidFromVerifiedSettlement
invoice.approve
invoice.cancel
invoice.refund
serviceGrant.manage
~~~

A service that only needs `invoice.readSummary` should not be granted a wildcard `invoice.*`. Read permission does not automatically grant write, approve, refund, or permission-granting rights.

## 6. Workload identity: identifying the calling service accurately

A **workload identity** is issued to a process/service rather than a human user. It can be represented by:

- **mTLS client certificate** binding the workload to a trusted CA.
- **SPIFFE-style ID** such as `spiffe://prod.example/ns/orders/sa/order-service` in systems adopting SPIFFE/SPIRE or similar.
- **OAuth 2.0 client credentials** issuing an access token to a service principal.
- **Cloud managed/workload identity** binding a runtime service account to an identity provider.
- **Short-lived service credential/capability** with audience, scope, expiration, and issuer.

Distinguish:

~~~text
prod/order-service
staging/order-service
prod/payment-service
prod/notification-service
~~~

Do not use a shared generic identity `service=backend` for all workloads. A staging environment must not be able to call production resources just because the service has the same name.

### Service identity differs from service permission

~~~text
Authenticated identity:
  spiffe://prod.example/ns/orders/sa/order-service

Authorization policy:
  MAY invoke invoice.readSummary
  MAY NOT invoke invoice.approve
  MAY read only invoices authorized for requested tenant/order
~~~

The certificate verifies peer identity; it does not know which tenant an invoice belongs to, who created the invoice, or whether an SoD rule applies.

## 7. mTLS: protects transport, does not replace business permissions

**Mutual TLS** allows the client and server to verify each other's certificates against a trust configuration. When configured properly, it provides transport encryption and peer workload authentication.

Key requirements:

1. Verify certificate chain, issuer/CA, expiry, and expected peer identity.
2. Bind certificate identity to the actual workload, not just namespace or IP.
3. Separate trust domains/prod–staging or manage federation strictly.
4. Issue short-lived certificates with automatic rotation; do not share a private key across multiple services.
5. Do not issue wildcard workload identities unless truly designed with a tight scope.
6. If TLS terminates at a sidecar/ingress, define **which paths are allowed to call the app directly**.
7. Proxy-added identity headers must be **stripped/overwritten** by the proxy from client requests; do not trust self-declared values.
8. Re-check policies after rotation, revocation, and reconnection; long-lived connections may continue using previously authenticated context according to their lifecycle.
9. Combine network policy/service mesh with a PEP in the service.

An anti-pattern:

~~~ts
// WRONG: attacker/client can send this header themselves.
const caller = request.headers["x-service-name"];
if (caller === "payment-service") {
  await invoice.markPaid();
}
~~~

Even when mTLS succeeds, the target server must still verify **whether the caller has the `invoice.markPaidFromVerifiedSettlement` permission**, that the invoice belongs to the right tenant, and that the settlement evidence is valid.

### Service mesh is an additional defense layer

A mesh can check peer identity, allowed methods/routes, or certain claims. However, a mesh usually lacks business facts such as `invoice.ownerId`, `document.classification`, `amount`, `SoD`, or `expectedVersion`. Therefore, **the service handler and repository** must still enforce object/action/field-level policies.

## 8. OAuth service tokens: issuer, audience, scope, and lifetime

A service access token may contain an **illustrative, unsigned** JWT payload:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "service:order-service",
  "aud": "invoice-api",
  "scope": "invoice.readSummary",
  "tenant_scope": ["t1"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "service-token-42"
}
~~~

Required conditions:

- `iss` is in the trusted issuers list, and the token signature/alg is verified by a standard library.
- `aud` contains **the exact target API**, not just the same organization.
- `sub`/`client_id` is interpreted according to the issuer contract and bound to the service principal.
- `scope` is the maximum permission granted by the issuer to the token; the target must map it to the exact action.
- `tenant_scope` is a custom claim and **is only trusted when issued by an authorized issuer**; the actual tenant must still be checked against the resource.
- `iat`, `nbf`, `exp` follow time validation with reasonably configured clock skew.
- `jti` can be used for audit/denylist/replay policy, not to prove permission by itself.
- Do not accept tokens from query strings or log raw tokens.
- Short TTL, with protected refresh/rotation; a short TTL does not replace revocation design.

A token with `invoice.readSummary` **does not allow the service to read all invoices** because each invoice is still governed by tenant, user delegation, object ACL, and data classification.

### Preventing token substitution

~~~text
Token A:
  aud = notification-api
  scope = notification.send

Request:
  POST invoice-api/invoices/inv42/approve
~~~

Even if the JWT has a valid signature from a shared issuer, `invoice-service` must reject it because **the audience is invalid**, the scope does not match, and the action violates policy.

If a token is issued for multiple audiences, there must be a clear security/architectural reason, rather than sharing the entire access token across services by default.

## 9. Client credentials differ from user-delegated permissions

**Client credentials** is a machine-to-machine flow using a service identity:

~~~text
subject = service:retention-worker
action = document.expireByRetentionPolicy
resource = document:doc42
context = approvedJobId, tenant t1, retention policy version
~~~

It **does not produce evidence that user u17 consented or completed MFA**.

A **delegated/on-behalf-of request** has an initiating end user:

~~~text
u17 -> order-service -> invoice-service
callerService = order-service
originalUser = u17
resource = inv42@t1
action = invoice.readSummary
~~~

At minimum, the target needs to check:

~~~text
serviceAllowed(order-service, invoice.readSummary)
AND delegationValidForUser(u17)
AND userAllowed(u17, invoice.readSummary, inv42)
AND resourceTenant(inv42) = t1
AND noExplicitDeny
~~~

Do not blindly forward a raw user bearer token to every downstream service regardless of audience and scope. Use **token exchange/on-behalf-of** performed by an authorization server to create a token specific to the target, or another delegation mechanism with clear provenance and boundaries.

## 10. Token exchange and actor-chain provenance

A token representing a user may contain **illustrative** claims:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "user:u17",
  "act": {"sub": "service:order-service"},
  "aud": "invoice-api",
  "scope": "invoice.readSummary",
  "tenant_id": "t1",
  "exp": 1800000900
}
~~~

In designs using actor-chain claims, `sub` represents the user being represented and `act` represents the acting actor. **Not every token exchange protocol/issuer emits claims in this structure**, so the receiver must use **the defined issuer contract**, rather than assuming `act` always exists.

A conceptual flow:

~~~mermaid
sequenceDiagram
    participant U as User u17
    participant O as order-service
    participant AS as Authorization server
    participant I as invoice-service
    U->>O: GET order invoice view
    O->>AS: Request delegated token for invoice-api
    AS-->>O: Audience-scoped token with user/actor provenance
    O->>I: GET inv42 + delegated token + workload identity
    I->>I: Verify target audience caller actor user scope tenant
    I->>I: Check object permission and fields
    I-->>O: Only authorized invoice summary
~~~

**A service must not be allowed to self-assert `act=user:u17` or `userId=u17` in JSON and have it trusted as delegation.** Provenance must be verified from an identity provider/authorization server, a signed capability, or an equivalent trusted source. If both mTLS and tokens are used, clearly define whether the token is bound to the workload and how to handle conflicts between claims and the peer certificate.

### Token forwarding needs clear boundaries

If an API gateway receives a user token with `aud=gateway` and forwards the raw token unchanged to `invoice-service`, the invoice backend must not accept a wrong-audience token just because it came through the gateway. Use a target-appropriate token or an architecture where the receiver verifies trust/authentication context on a sound basis.

## 11. Confused deputy: a service tricked into performing forbidden work

Scenario:

~~~text
u17 is allowed to view order ord42 of tenant t1.
order-service has a service token to read invoices across multiple tenants.
u17 sends invoiceId=inv44 belonging to tenant t2 in the query.
order-service uses its service credential to read inv44 and returns it to u17.
~~~

If `invoice-service` only checks the service token and skips user/tenant/object context, `order-service` becomes a **confused deputy**.

Combined defenses:

1. `order-service` checks whether the user is allowed to invoke this business operation.
2. `invoice-service` verifies the caller service identity, target audience, and service permission.
3. Delegated context/user authority must be verified (do not trust a raw user ID).
4. Invoice tenant/order linkage and user permissions must be checked from DB/PIP.
5. Data-layer queries include `tenant_id`, `invoice_id`, and order link/ACL guards.
6. Return only `invoice.readSummary` fields, not the full invoice entity.
7. Audit user u17, caller order-service, invoice, and outcome.
8. Do not allow "internal" requests to bypass checks just because the caller is order-service.

### Do not use `isAdminService` as a shortcut

An `admin-service` still needs specific permissions for `invoice.cancel` or `user.roleGrant`, plus approval/SoD if required. If break-glass exists, it must be a **separate emergency policy**, with clear scope/time/actor/audit, never a `skipAuthorization=true` header.

## 12. Effective permission: intersection of multiple conditions

A formula for a delegated flow:

~~~text
PERMIT =
  ValidCallerIdentity
  AND ValidTokenForTargetService
  AND CallerAllowedForBusinessAction
  AND ValidDelegationForOriginalUser
  AND OriginalUserAllowedOnResource
  AND TenantAndObjectScopeSatisfied
  AND WorkflowStateAndABACSatisfied
  AND NoExplicitDeny
~~~

For a machine-owned flow:

~~~text
PERMIT =
  ValidWorkloadIdentity
  AND ServicePrincipalHasExactActionGrant
  AND JobPurposeOrTriggerAuthorized
  AND TenantResourceScopeSatisfied
  AND BusinessStateAndHardConstraintsSatisfied
  AND NoExplicitDeny
~~~

**Do not try to fabricate `userId=system` and automatically grant full permissions.** Machine-owned jobs need a valid service principal, action, and scope, not a fake user.

Example:

~~~text
order-service: invoice.readSummary=t1
user u17: invoice.readSummary(inv42@t1)=true
=> may PERMIT if context/field policy is satisfied.

order-service: invoice.approve=false
user u17: invoice.approve(inv42@t1)=true
=> DENY because the service lacks the action grant.

order-service: invoice.readSummary=t1
user u17: invoice.readSummary(inv44@t2)=false
=> DENY even though the service technically has DB query capability.
~~~

**Do not take the union of service permissions and user permissions** to elevate privileges. For certain dedicated support workflows, there may be explicit support actions and separate approvals; do not pretend a regular user has broader permissions.

## 13. Trusted fact sources and tenant isolation

A request might contain:

~~~http
GET /tenants/t1/invoices/inv42
X-User-Id: u17
X-Tenant-Id: t2
X-Service-Name: payment-service
~~~

These headers can be forged. The target server should:

- Obtain `callerService` from a verified mTLS identity or service access token.
- Obtain the original user from a verified delegated token/capability, rather than relying on an unprotected `X-User-Id`.
- Check `tenantId` from server-side context/verified claims and cross-check it against the resource tenant in the DB.
- Resolve the actual invoice by `(tenant_id, invoice_id)`, without treating the tenant in the path as proof of permission.
- For actors with memberships in multiple tenants, do not automatically apply a t1 role to a t2 resource.
- Do not let a service broker/job arbitrarily switch tenants via a field lacking provenance.
- Bind action/policy-version/object scope to the decision and query.
- Do not grant wildcard tenant access to an ordinary service just to make batch processing easier.

A query filtering only by `id` easily leads to **BOLA**:

~~~sql
-- WRONG: looking up an invoice by ID without tenant/permission checks.
SELECT * FROM invoices WHERE id = $1;
~~~

At minimum, tenant/object scope and additional permission guards are required. `tenant_id` alone is also insufficient when a user only has access to a subset of invoices within a tenant.

## 14. Decision sequence at the target service

~~~text
1. Verify peer workload or service credential.
2. Verify token signature/issuer/audience/type/expiry.
3. Map endpoint to a specific business action.
4. Check whether the caller service is allowed that action on the target.
5. If delegated: verify the user/actor chain provenance and user permissions.
6. Resolve resource/tenant/owner/ACL/state from DB/PIP.
7. Check ABAC, SoD, explicit deny, and version.
8. If any condition is missing -> DENY, no side effects.
9. If PERMIT -> guarded data-layer operation.
10. Audit decision and execution outcome separately.
~~~

Result types:

| Decision | Meaning | Enforcement |
|---|---|---|
| `PERMIT` | Satisfies policy conditions | Run guarded operation |
| `DENY` | Violates authorization | Do not read/write forbidden data |
| `INDETERMINATE` | PDP/PIP error or missing evidence | Do not fail-open |
| `STEP_UP_REQUIRED` | Additional approval/MFA needed | Do not execute yet |
| `NOT_APPLICABLE` | Policy does not apply to action | Do not automatically allow |

Do not execute the business mutation first and check permissions afterward. Do not take `action` directly from JSON as evidence; the route/domain command must map to a PAP-managed permission.

## 15. TypeScript: defining identity and resource

~~~ts
type ServiceId = "order-service" | "payment-service"
  | "notification-service" | "retention-worker";

type BusinessAction = "invoice.readSummary" |
  "invoice.readSensitive" | "invoice.approve" |
  "invoice.markPaidFromVerifiedSettlement";

type VerifiedWorkload = {
  serviceId: ServiceId;
  environment: "prod" | "staging";
  identityRef: string;
};

type VerifiedToken = {
  issuer: string;
  audience: string;
  callerServiceId: ServiceId;
  type: "service" | "delegated";
  actions: readonly BusinessAction[];
  tenantScope: readonly string[];
  delegatedUserId: string | null;
  expiresAtMs: number;
  tokenId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  orderId: string;
  status: "draft" | "issued" | "paid" | "cancelled";
  classification: "normal" | "restricted";
  version: number;
};

type UserGrant = {
  userId: string;
  tenantId: string;
  active: boolean;
  invoiceId: string;
  canReadSummary: boolean;
  canReadRestricted: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-authz-v4";

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode,
           policyVersion: POLICY_VERSION };
}
function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode,
           policyVersion: POLICY_VERSION };
}
~~~

`VerifiedWorkload` and `VerifiedToken` are **outputs from trusted verifiers**, not objects sent by the client. `UserGrant` is fetched from the PIP/database; classification, invoice tenant, and version come from the authoritative resource source.

TypeScript types only assist developers; **they do not verify JSON at runtime**.

## 16. TypeScript: verifying caller and token

Do not implement JWT algorithms yourself. Use a standard verifier/library configured with the right issuer, audience, algorithms/keys, and token type. Pseudocode:

~~~ts
interface WorkloadVerifier {
  verifyPeer(req: Request): Promise<VerifiedWorkload>;
}
interface TokenVerifier {
  verifyForAudience(
    bearer: string, audience: string
  ): Promise<VerifiedToken>;
}

type VerifiedContext =
  | { ok: true; workload: VerifiedWorkload;
      token: VerifiedToken }
  | { ok: false; reason: string };

async function verifyCaller(
  req: Request,
  workloadVerifier: WorkloadVerifier,
  tokenVerifier: TokenVerifier
): Promise<VerifiedContext> {
  try {
    const peer = await workloadVerifier.verifyPeer(req);
    const bearer = readBearerHeader(req);
    if (!bearer) return { ok: false, reason: "TOKEN_MISSING" };

    // Verifier checks signature, issuer, audience, exp/nbf,
    // algorithm/key, schema, and token class.
    const token = await tokenVerifier.verifyForAudience(
      bearer, "invoice-api"
    );

    if (peer.environment !== "prod" ||
        token.callerServiceId !== peer.serviceId ||
        token.audience !== "invoice-api") {
      return { ok: false, reason: "CALLER_TOKEN_MISMATCH" };
    }
    return { ok: true, workload: peer, token };
  } catch {
    return { ok: false, reason: "CREDENTIAL_INVALID" };
  }
}
~~~

The example requires **both a verified peer identity and a token**, though not every architecture requires both layers. An architecture using only workload tokens needs equivalent trust boundaries and validation. The key is never to treat a client header `X-Service-Name` as a credential.

**Do not accept a wrong-`aud` token just because it shares the same issuer.** If an endpoint requires a delegated user, do not take `userId` from the body as a substitute for token delegation.

## 17. TypeScript: PDP for service + user + tenant + object

~~~ts
type ReadContext = {
  trustedTenantId: string;
  nowMs: number;
  policyVersion: string;
};

function decideInvoiceRead(
  workload: VerifiedWorkload,
  token: VerifiedToken,
  invoice: Invoice | null,
  grant: UserGrant | null,
  ctx: ReadContext
): Decision {
  if (workload.environment !== "prod" ||
      workload.serviceId !== "order-service") {
    return deny("CALLER_SERVICE_DENIED");
  }
  if (token.issuer !== "https://identity.example.invalid" ||
      token.audience !== "invoice-api" ||
      token.callerServiceId !== workload.serviceId ||
      token.type !== "delegated" ||
      !token.actions.includes("invoice.readSummary")) {
    return deny("SERVICE_ACTION_OR_TOKEN_DENIED");
  }
  if (!Number.isFinite(ctx.nowMs) ||
      ctx.nowMs >= token.expiresAtMs ||
      ctx.policyVersion !== POLICY_VERSION ||
      !token.tenantScope.includes(ctx.trustedTenantId)) {
    return deny("TOKEN_OR_POLICY_OUT_OF_SCOPE");
  }
  if (!invoice || invoice.tenantId !== ctx.trustedTenantId) {
    return deny("INVOICE_NOT_ACCESSIBLE");
  }
  if (!token.delegatedUserId || !grant?.active ||
      grant.userId !== token.delegatedUserId ||
      grant.tenantId !== invoice.tenantId ||
      grant.invoiceId !== invoice.id ||
      !grant.canReadSummary) {
    return deny("DELEGATED_USER_NOT_ALLOWED");
  }
  if (invoice.classification === "restricted" &&
      !grant.canReadRestricted) {
    return deny("CLASSIFICATION_DENIED");
  }

  return permit("INVOICE_SUMMARY_ALLOWED");
}
~~~

**The example assumes the PIP has computed the object grant and service permissions are governed by the issuer/PAP**, rather than using a user-supplied `grant.canReadSummary`. In production, additional rules are needed for direct ACLs, order ownership, account state, expiration, explicit deny, and permission revision.

Do not cache PERMIT solely by `(serviceId, action)` and reuse it across all invoices. Cache keys/decisions must bind action, resource, tenant, subject/delegation, and policy version, while also meeting revocation consistency.

## 18. TypeScript: invoice-service PEP and response projection

~~~ts
app.get(
  "/internal/tenants/:tenantId/invoices/:invoiceId/summary",
  async (req, res) => {
    const verified = await verifyCaller(
      req, workloadVerifier, tokenVerifier
    );
    if (!verified.ok) return res.sendStatus(401);

    const tenantId = parseTenantId(req.params.tenantId);
    const invoiceId = parseInvoiceId(req.params.invoiceId);
    if (!tenantId || !invoiceId) return res.sendStatus(400);

    if (!verified.token.delegatedUserId) {
      return res.sendStatus(403);
    }

    const invoice = await invoiceRepo.findScoped({
      tenantId, invoiceId
    });
    const grant = await authorizationInfo.loadInvoiceGrant({
      userId: verified.token.delegatedUserId,
      tenantId, invoiceId
    });
    const decision = decideInvoiceRead(
      verified.workload, verified.token, invoice, grant,
      {
        trustedTenantId: tenantId,
        nowMs: serverClock.now(),
        policyVersion: POLICY_VERSION
      }
    );
    await auditDecision({
      callerService: verified.workload.serviceId,
      delegatedUser: verified.token.delegatedUserId,
      action: "invoice.readSummary",
      tenantId, invoiceId, decision
    });
    if (decision.effect !== "PERMIT") return res.sendStatus(403);

    // Final query must include DB scope and permission guards.
    const summary = await invoiceRepo.readSummaryAuthorized({
      tenantId, invoiceId,
      delegatedUserId: verified.token.delegatedUserId,
      expectedVersion: invoice?.version
    });
    if (!summary) return res.sendStatus(404);

    return res.json({
      id: summary.id,
      orderId: summary.orderId,
      status: summary.status,
      totalMinor: summary.totalMinor
    });
  }
);
~~~

This is **pseudocode**: `app`, verifier, parser, repo, and audit are interfaces that must be implemented. The data layer and serializer must only return **allowed fields**, never serializing the entire object (payment secrets, risk flags, internal notes). A `PERMIT` from the PDP where the final query returns 0 rows must not be reported as a successful read.

## 19. SQL: tenant- and object-scoped read

Example read permission with `invoice_read_grants` and `tenant_memberships` tables:

~~~sql
-- $1 trusted tenantId, $2 invoiceId,
-- $3 userId from verified delegated token,
-- $4 expectedVersion (if required by contract).
SELECT i.id, i.order_id, i.status, i.total_minor
FROM invoices AS i
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.version = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_read_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.user_id = $3
      AND g.permission = 'readSummary'
      AND (g.expires_at IS NULL
           OR g.expires_at > CURRENT_TIMESTAMP)
  );
~~~

This is only an illustrative grant policy. If permissions are determined by owner, project relationships, classification, or deny overrides, they must be added to the PDP/query. **A tenant guard does not replace object authorization.**

If RLS is used, the database runtime role must not be a superuser and must not have `BYPASSRLS`; the tenant context must be set by the server within the proper transaction/connection, without trusting the body. Tenant-only RLS does not replace invoice-level and field-level policies.

## 20. Guarded write: payment-service cannot arbitrarily markPaid

An anti-pattern:

~~~sql
-- WRONG: a service with strong credentials can write to any invoice.
UPDATE invoices SET status = 'paid' WHERE id = $1;
~~~

A guarded `invoice.markPaidFromVerifiedSettlement` command:

~~~sql
-- $1 tenantId, $2 invoiceId
-- $3 verified paymentId, $4 expectedVersion
UPDATE invoices AS i
SET status = 'paid',
    paid_payment_id = $3,
    version = i.version + 1
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.status = 'issued'
  AND i.version = $4
  AND EXISTS (
    SELECT 1 FROM verified_settlements AS s
    WHERE s.tenant_id = i.tenant_id
      AND s.invoice_id = i.id
      AND s.payment_id = $3
      AND s.status = 'settled'
      AND s.amount_minor = i.total_minor
      AND s.currency = i.currency
  )
RETURNING i.id, i.version;
~~~

**Mandatory outside the query:** The target PEP verifies that the caller is `payment-service`, that the action/tenant scope is valid, and that the settlement record comes from a trusted pipeline, not a self-declared user body. Idempotency, duplicate settlement prevention, appropriate isolation/locking, payment evidence audit, and an outbox if publishing `InvoicePaid` are required.

If `RETURNING` is empty, `APPLIED` must not be recorded. For other actions such as `invoice.refund`, `invoice.approve`, or `invoice.cancel`, separate permissions/workflows are required; do not reuse a markPaid token as a wildcard permission.

## 21. Gateway, service mesh, and target PEP

A request may pass through:

~~~text
Browser -> API Gateway -> order-service
        -> mesh sidecar -> invoice-service
        -> repository / DB
~~~

Each layer has a role:

| Layer | Can check | Cannot infer on its own |
|---|---|---|
| Gateway | User authentication, route policy, throttling | Permission on a specific invoice in the target DB |
| Mesh | mTLS peer identity, service allowlist, routing | Invoice state, owner, SoD |
| Target service | Token audience, caller permission, delegation, action/object | Must not trust arbitrary user headers |
| Repository | Tenant/object/field guards and version | A general PERMIT as permission for every row |
| Broker/worker | Workload provenance and job scope | That internal messages always carry sufficient permissions |

**Do not only protect the gateway** if a direct path to `invoice-service` still exists. The target service must verify caller and business authorization even if the request arrives from the mesh, a debug endpoint, or a private network.

If a sidecar forwards client identity via headers, the sidecar must strip/overwrite incoming client-supplied headers, and the app must not be directly reachable via a bypass path.

## 22. gRPC, GraphQL, and non-REST internal APIs

An `invoice.readSummary` action can appear in:

~~~text
REST: GET /invoices/:id/summary
gRPC: InvoiceService.GetSummary
GraphQL: invoiceSummary(id)
Worker: GenerateInvoiceSummaryJob
~~~

Every entry point must map to the **same business action/policy**. A gRPC interceptor can verify the service principal and method-level permission, but the handler must still resolve the real invoice and check tenant/user/object. GraphQL resolvers, gRPC, legacy REST, and workers must not use an open `findById` repository method just because they bypass REST middleware.

Test paths that can be directly accessed, nested GraphQL field resolvers, gRPC reflection/admin methods, and interceptors. **Method names are not authorization**: knowing the name `InvoiceService.Refund` does not grant refund permission.

## 23. Queues and async workers: do not trust payloads as grants

Flow:

~~~text
u17 -> order-service: place order ord42
order-service -> queue: InvoiceCreateRequested
invoice-worker -> invoice-service: create invoice
~~~

Illustrative payload:

~~~json
{
  "jobId": "job42",
  "producerService": "order-service",
  "originalUserId": "u17",
  "tenantId": "t1",
  "action": "invoice.createFromOrder",
  "orderId": "ord42",
  "policyVersion": "orders-v4",
  "idempotencyKey": "create-invoice-ord42"
}
~~~

**Do not treat this JSON as proof of permission.** The worker must verify the trusted producer/job record, workload identity, action, tenant, order linkage, policy/approval, and current resource state.

There are two models:

1. **Recheck at execution:** The actor/user and service grant must still be valid when the worker runs.
2. **Committed authorization artifact:** An operation was approved/committed in a previous step, and the worker is allowed to complete it under a grant with clear provenance, action/resource binding, TTL, revocation, and semantics.

Do not choose (2) just because the user token expired or rechecking is inconvenient. A service-owned background operation needs its own identity, job purpose, and specific permissions, not `userId=system` with full permissions.

### Confused deputy through a worker

~~~ts
// WRONG: worker trusts tenant and user ID in the message.
await invoiceRepo.create({
  tenantId: job.tenantId,
  ownerId: job.originalUserId,
  orderId: job.orderId
});
~~~

If the message is forged or the producer has overly broad permissions, the worker can create an invoice in the wrong tenant. Cross-check order/tenant/actor in a trusted data source, use guarded writes, and use a least-privilege DB role.

## 24. Idempotency and retries between services

HTTP/gRPC timeouts or queue at-least-once delivery can cause the same command to execute twice:

~~~text
Call #1: payment-service -> markPaid, DB commits but response times out.
Call #2: retry -> markPaid same payment.
~~~

Without idempotency, duplicate events may be emitted, quotas deducted multiple times, or duplicate side effects created.

The idempotency key must bind:

~~~text
callerServiceIdentity
delegatedUser/grant if present
tenantId + resourceId
businessAction
canonical request fingerprint
idempotencyKey
~~~

Do not let another actor reuse the key as a bearer capability. The key prevents duplicate side effects; **it does not replace authentication/authorization**.

### Outbox

`invoice-service`'s DB transaction does not automatically cover the broker, payment gateway, or email provider. Use a transactional outbox and idempotent consumers when needed; auditing and reconciliation determine whether the operation actually committed. Do not claim distributed all-or-nothing atomicity just because of a single SQL COMMIT.

## 25. Credential lifecycle, token rotation, and revocation

A token with a valid signature must still be blocked if:

- It is expired/not yet valid, or has the wrong issuer/audience/type.
- The caller service is suspended or lost its permission.
- The tenant scope or delegated user ACL has changed.
- The workload certificate/issuer trust has been revoked.
- A new policy version forbids the action.
- The token was leaked and replayed from another peer/workload.
- The service account was deleted or moved to another environment.

Coordinated measures:

- Short-lived service tokens; automated key/cert rotation.
- Managed workload identity instead of static shared secrets in repos.
- Verify service principal and sender binding when using mTLS-bound tokens.
- Introspection/denylist or server-side revision checks if rapid revocation is needed.
- Permission/ACL cache invalidation and policy versioning.
- Monitor identity issuance, anomalous peer calls, and failed verification.
- Clean up stale sessions/connections after revocation.

**A token with a 15-minute TTL does not guarantee immediate permission revocation.** Revocation SLA must account for verifier caches, mesh connections, background workers, replication, and token state.

## 26. Policy cache, latency, and fail closed

An overly broad cache key:

~~~text
allow[order-service] = true
allow[u17, invoice.read] = true
~~~

will wrongly apply to other target actions, invoices, or tenants.

A decision cache should consider:

~~~text
caller workload identity + environment
target audience + business action
token type + relevant scopes
delegated user/grant if present
tenant ID + object ID
policy version + ACL/membership revision
time/state/risk context when needed
~~~

Even with a sufficient cache key, expiration/invalidation/consistency is required. Sensitive actions (approve/refund/grant) need near-commit rechecks and appropriate conditional writes.

If the PDP/PIP times out or is unavailable, **do not `allowAllInternalServices`**. Return a retryable error or DENY per contract; do not rely on stale ALLOW without guarantees. Rate limits and circuit breakers help reduce load, not create permission.

## 27. SoD, approvals, and sensitive cross-service permissions

A workflow:

~~~text
order-service creates invoice inv42.
payment-service confirms settlement.
admin-service requests refund.
~~~

Each step has its own action and actor provenance. `admin-service` having the refund permission **is not enough** if the business requires an independent reviewer, MFA, an amount threshold, or customer approval.

- Check that the caller service has the exact action/tenant/scope.
- Check the original human requester/approver if required by the workflow.
- Do not trust body fields `approvedBy`, `mfaComplete`, `ticketApproved`.
- Enforce maker–checker based on the **real actor**, not just the effective user.
- Bind the approval artifact to the exact action/resource/reviewer/TTL.
- Do not allow the caller to impersonate an admin/user to self-grant/self-approve.
- For bulk permissions, check each role/resource/recipient individually and prevent self-grant.
- Audit permissions, evidence, and business transitions.

**A machine token must not be treated as human consent** for actions that require human intent or independent approval.

## 28. Auditing and tracing across microservices

A request traversing multiple services needs auditing that can answer:

- Who is the actual caller service, and where was its identity obtained?
- Does the original user/delegated actor exist and remain valid?
- Which target service/API, action, resource, and tenant were requested?
- Which token audience/scope and policy version were applied?
- Did the PDP return `PERMIT`, `DENY`, `ERROR`, or require step-up?
- How many rows did the data layer actually read/write, and did it commit?
- Which trace ID, job ID, or request ID links the hops?

Audit example:

~~~json
{
  "eventType": "authorization.service_request",
  "requestId": "req-invoice-42",
  "traceId": "trace-1024",
  "callerService": "order-service",
  "targetService": "invoice-service",
  "delegatedUserId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.readSummary",
  "tokenAudience": "invoice-api",
  "policyVersion": "invoice-authz-v4",
  "decision": "PERMIT",
  "enforcementResult": "RETURNED_FILTERED_SUMMARY"
}
~~~

A case of `PERMIT` where the database failed to update:

~~~json
{
  "eventType": "authorization.service_write",
  "callerService": "payment-service",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.markPaidFromVerifiedSettlement",
  "decision": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "requestId": "req-markpaid-42"
}
~~~

**PERMIT does not mean APPLIED.** Authorization may be valid at policy evaluation time while the mutation is rejected due to a state/version/transaction conflict. Audits must distinguish **authorization decision** from **enforcement outcome**.

### Do not log secrets

Do not log raw bearer tokens, mTLS private keys, cookies, payment credentials, or full customer data. Logs may record identity references, service subjects, issuer/audience, reason codes, resource IDs, and correlation IDs under appropriate retention and access controls.

### Monitoring

Valuable signals:

1. Workloads without grants repeatedly attempting to call sensitive actions.
2. Tokens with wrong audience/type/issuer despite valid signatures.
3. mTLS caller identity differing from the service principal in the token.
4. Cross-tenant object access attempts.
5. Services calling unusual actions such as refund, role grant, or export.
6. Spikes in PDP/PIP errors or detection of fallback ALLOW.
7. Workers lacking trusted job provenance.
8. Cached PERMIT hits after role/ACL revocation.
9. One token ID used from multiple workload identities.
10. Abnormal occurrences of PDP PERMIT followed by guarded writes returning 0 rows.

## 29. Attack scenarios and defenses

### A. Internal does not mean unconditionally trusted

A compromised `notification-service` calls `invoice-service /refund`. If the target only checks internal IPs, the attacker gets to refund. **Defense:** Workload identity, exact service action grant, business policy, approval/SoD, and guarded writes.

### B. Wrong-audience token

~~~text
Token:
  aud = notification-api
  scope = notification.send

Target:
  invoice-api
~~~

Even if the token is validly signed by the issuer, `invoice-service` must **DENY** because the audience/action does not match.

### C. Header spoofing

~~~http
X-Service-Name: payment-service
X-User-Id: finance-admin
X-Tenant-Id: t2
~~~

Do not use client-supplied headers as authority; verify identity and delegation from a trusted boundary.

### D. Cross-tenant confused deputy

~~~text
u17 is allowed to view order ord42@t1.
u17 asks order-service to read invoice inv44@t2.
order-service has a broad service token.
invoice-service only checks the service token, skipping user/object rights.
~~~

**Defense:** Verify user delegation, tenant/order↔invoice relationship, object permission, projection, and audit at the target.

### E. Self-approval through an intermediary service

`u17` creates an invoice and uses `admin-service` to approve it. If the target only looks at `callerService=admin-service`, SoD can be bypassed. **Defense:** Preserve original actor, enforce maker–checker, and require an independent approval artifact.

### F. Worker using stale permissions

~~~text
T0: u17 enqueues a refund job.
T1: admin revokes u17's role.
T2: worker runs using a privileged service credential.
~~~

**Defense:** Recheck permissions at execution or use a committed grant with clear action/resource/TTL/revocation.

### G. Token replay from another workload

`order-service`'s service token is stolen and used from `notification-service`. **Defense:** Verify token/peer binding if required, reduce TTL/scope, monitor, and revoke tokens/credentials.

### H. Field-level leak after PDP PERMIT

PDP allows `invoice.readSummary`, but the query/serializer returns the entire invoice including `paymentSecret`. **Defense:** DB query projection and serializer allowlist.

### I. Policy drift

Policy v5 revokes a grant, but another service still caches v4. **Defense:** Policy version/revision, invalidation, re-evaluation, and SLAs.

### J. Shared root service principal

All pods share one secret with `invoice.*`, `payment.*`, `user.*`. One compromised pod exposes the entire system. **Defense:** Separate workload identities, least-privilege grants, isolated environments, rotation, and auditing.

## 30. Service-to-service authorization test matrix

| Scenario | Result |
|---|---|
| Valid workload, token, user, and object grant | May PERMIT |
| Missing workload credential | DENY |
| mTLS peer outside trust domain | DENY |
| Expired certificate or wrong peer | DENY |
| Missing service token when required by endpoint | DENY |
| Invalid JWT signature/algorithm | DENY |
| Untrusted token issuer | DENY |
| Token `aud=notification-api` calling invoice-api | DENY |
| Expired token or before `nbf` | DENY |
| Staging workload calling prod | DENY |
| Notification peer presenting order-service token | DENY |
| Spoofed `X-Service-Name` header | Does not change identity |
| Spoofed `X-User-Id` header | Does not create delegated grant |
| Order-service has readSummary but calls approve | DENY |
| Service has tenant scope t1 but object belongs to t2 | DENY |
| User has object grant but service lacks action | DENY |
| Service has action but user lacks object grant | DENY |
| Delegated token missing user when endpoint requires it | DENY |
| Inactive user/lost tenant membership | DENY |
| Valid object ID but user lacks ACL | DENY |
| Invoice tenant differs from URL tenant | DENY |
| ReadSummary token calling readSensitive | DENY |
| Response leaks payment secret or fraud notes | Do not expose fields |
| Client credentials calling delegated-only endpoint | DENY |
| Role/ACL revoked after token issuance | Within consistency/revocation SLA |
| Service principal suspended while token still valid | Do not continue PERMIT beyond policy |
| Old policy version revoked | DENY/migrate per rules |
| Sender-bound token used from another workload | DENY |
| Unverified settlement | Do not markPaid |
| Settlement has wrong invoice/tenant/amount | Do not markPaid |
| Invoice cancelled or status is not issued | Do not markPaid |
| UPDATE with stale expectedVersion | CONFLICT/0 rows |
| UPDATE wrong tenant | 0 rows |
| Bulk request with one cross-tenant item | Do not write unauthorized item |
| gRPC handler missing object check | Caught by tests |
| Overbroad GraphQL resolver query | Caught by tests |
| Debug/legacy endpoint bypassing gateway | Target PEP still DENYs |
| Worker receives forged queue message | Not treated as grant |
| User role revoked after enqueue | Recheck or valid committed grant |
| Scheduler without original user | Dedicated service-owned action scope |
| Retry with same idempotency key and body | No duplicate side effects |
| Reuse idempotency key with different actor/tenant/body | Do not reuse authority |
| PDP/PIP timeout | Fail closed |
| Stale permission cache | Within revocation contract |
| RLS missing tenant context | Do not read out-of-scope rows |
| Runtime DB role has BYPASSRLS | Config test fails |
| PDP PERMIT, DB UPDATE 0 rows | Outcome NOT_APPLIED |
| Gateway blocks but direct target port open | Target PEP still blocks |
| SoD maker/checker same actor | DENY |
| Admin-service without refund approval | DENY |

### PDP unit tests

~~~ts
const invoice: Invoice = {
  id: "inv42", tenantId: "t1", orderId: "ord42",
  status: "issued", classification: "normal", version: 3
};

const workload: VerifiedWorkload = {
  serviceId: "order-service", environment: "prod",
  identityRef: "spiffe://prod.example/ns/orders/sa/order-service"
};

const token: VerifiedToken = {
  issuer: "https://identity.example.invalid",
  audience: "invoice-api",
  callerServiceId: "order-service",
  type: "delegated",
  actions: ["invoice.readSummary"],
  tenantScope: ["t1"],
  delegatedUserId: "u17",
  expiresAtMs: 1_800_000_100_000,
  tokenId: "token42"
};

const grant: UserGrant = {
  userId: "u17", tenantId: "t1",
  invoiceId: "inv42", active: true,
  canReadSummary: true, canReadRestricted: false
};

const ctx: ReadContext = {
  trustedTenantId: "t1",
  nowMs: 1_800_000_000_000,
  policyVersion: POLICY_VERSION
};

expect(decideInvoiceRead(
  workload, token, invoice, grant, ctx
).effect).toBe("PERMIT");

expect(decideInvoiceRead(
  workload, { ...token, audience: "notification-api" },
  invoice, grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, { ...token, actions: ["invoice.approve"] },
  invoice, grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, { ...invoice, tenantId: "t2" },
  grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, invoice, { ...grant, active: false },
  ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, invoice, grant,
  { ...ctx, nowMs: token.expiresAtMs }
).effect).toBe("DENY");
~~~

**Unit tests only verify the PDP function with assumed-verified objects.** Integration tests are required across token verifiers, mTLS peers, REST/gRPC/GraphQL, PIP/DB roles, queue workers, concurrent writes, and auditing.

## 31. Practice exercises

Suppose:

~~~text
Target = invoice-service, audience=invoice-api
Caller = order-service (prod), mTLS verified
Service token: scope=invoice.readSummary, tenant=t1
Delegated user: u17, active member t1
u17 has permission readSummary inv42@t1
u17 does not have permission inv44@t2
inv42: status=issued, classification=normal

payment-service: has markPaidFromVerifiedSettlement
notification-service: only has readRecipientMetadata
~~~

**Questions:**

1. Does successful mTLS grant `order-service` permission to approve `inv42`?
2. Should a token with a valid signature but `aud=notification-api` be accepted by `invoice-api`?
3. Is a client-supplied `X-Service-Name=payment-service` header trustworthy?
4. Why does the `invoice.readSummary` scope not replace object ACLs?
5. Can `inv44@t2` be read because `order-service` is an internal service?
6. If `u17` loses permission on `inv42` while the token is still alive, how should this be handled?
7. Why must `callerService` and `delegatedUser` be kept separate?
8. If `order-service` lacks the action permission but `u17` has it, is it PERMIT?
9. If `order-service` has the permission but `u17` does not, is it PERMIT?
10. Does a machine-owned `retention-worker` require an original user?
11. What risk arises when a worker accepts a client-declared job `tenant=t2`?
12. What does `userId=u17` in a JSON body prove?
13. When should token exchange/on-behalf-of be used?
14. Why not forward every raw user token downstream?
15. The peer is `notification-service` but the token claims `order-service`; how should this be handled?
16. Should one shared root service account be used for all workloads?
17. Why does a gateway PERMIT not prove a DB query is safe?
18. Does gRPC `InvoiceService.GetSummary` need object-level authorization?
19. If `payment-service` has the `markPaid` permission, does it automatically have the `refund` permission?
20. Where must settlement evidence come from?
21. If `UPDATE` returns 0 rows, should `APPLIED` be audited?
22. Why does an idempotency key not replace permissions?
23. What if a role is revoked between enqueue and worker execution?
24. Does a service token expiring in 15 minutes guarantee immediate revocation?
25. Which factors must be represented in an authorization cache key?
26. When PDP/PIP times out, should we allow so the system isn't interrupted?
27. Can `approvedBy` from the body be used to bypass SoD?
28. What audit data is needed to investigate a confused deputy?
29. Which API paths besides REST must be tested?
30. Why is response projection part of service authorization?

### Suggested Answers

1. **No**, `invoice.approve` and the SoD/approval workflow are required.
2. **No**, wrong audience for the target API.
3. No, caller identity must be verified from a trusted workload/token/proxy.
4. Scope limits the action; permissions on each invoice still require tenant/ACL checks.
5. No, wrong tenant/object.
6. Recheck grants/revisions according to the revocation consistency contract.
7. To know which workload executed the action and which user was represented, preserving audit/SoD.
8. No, caller permission is a mandatory condition.
9. No, delegated user permission is also mandatory.
10. No; use a dedicated service principal, job purpose, and action scope.
11. Confused deputy/cross-tenant write.
12. It only proves the client sent a string, not authority.
13. When the caller needs a target-audience token with user/actor provenance.
14. It may have the wrong audience, over-propagate permissions, and increase token theft risk.
15. DENY when the token/peer binding policy requires matching identities.
16. Should not; it increases blast radius and reduces accountability.
17. The gateway lacks the downstream database's object/tenant/state context.
18. Yes, interceptor + handler/repository enforcement are needed.
19. No, refund is a different business action.
20. Trusted payment verification pipeline and authoritative settlement records.
21. No; record NOT_APPLIED/CONFLICT.
22. Idempotency prevents duplicates; it does not create an authorization grant.
23. Recheck at execution time or use a committed grant with clear semantics.
24. No; TTL does not replace server-side revocation/revision checks.
25. Service identity, target/action, tenant, object, user/delegation, policy revision/context.
26. No, fail closed.
27. No; reviewer provenance must be verified by the server.
28. Caller, delegated user, target, action, resource, tenant, policy decision, and actual outcome.
29. gRPC, GraphQL, queues/workers, legacy/debug/admin/internal endpoints.
30. Reading the right row can still leak sensitive fields if the full entity is serialized.

## 32. Service-to-service authorization implementation checklist

- [ ] Issue distinct workload identities by service, environment, and trust domain.
- [ ] Do not use shared static root secrets or all-powerful service accounts.
- [ ] Authenticate peer/token: trust chain, issuer, signature/algorithm, audience, expiry, token class.
- [ ] If token sender binding is used, verify the peer workload matches the caller principal.
- [ ] Do not trust self-declared `X-Service-Name`, `X-User-Id`, `X-Tenant-Id`.
- [ ] Clear action/permission catalog; do not grant wildcard scopes to services that only need read.
- [ ] Gateway/mesh blocks early, but the target service PEP always checks business permissions.
- [ ] Direct routes, gRPC, GraphQL, admin/debug/legacy handlers cannot bypass checks.
- [ ] Caller service and original user/delegation have separate identities/provenance.
- [ ] Delegated tokens are restricted to permitted target audience, action scope, user, and tenant.
- [ ] Machine-owned jobs have dedicated service actions and purpose/tenant scopes, not fake all-powerful users.
- [ ] PDP checks service permission **and** user permission when an action carries delegation.
- [ ] Tenant/resource comes from trusted DB/PIP, without trusting ID/path/body as proof of permission.
- [ ] Object-level, field-level, RBAC/ABAC/ReBAC, SoD, and explicit deny still apply.
- [ ] Response projection returns only allowed fields.
- [ ] Data layer has tenant/object/state/version guards and proper transactions to prevent TOCTOU.
- [ ] RLS/DB roles are not bypassed by shared root runtime credentials.
- [ ] Workers/queues verify producer/job grants, not treating raw messages as authority.
- [ ] Idempotency/outbox makes retries safe but does not replace authorization.
- [ ] Token/cert rotation, key management, revocation, and policy versioning have SLAs.
- [ ] Authorization cache is keyed by caller/action/object/tenant/user/revision with invalidation.
- [ ] PDP/PIP errors or missing context must fail closed.
- [ ] Audits store caller, delegated actor, target, action, tenant/resource, decision, and outcome.
- [ ] Logs do not contain raw tokens/private keys/PII or sensitive payloads.
- [ ] Monitor lateral movement, token substitution, cross-tenant attempts, and revoked grants.
- [ ] Test invalid/missing tokens, audience mismatch, expired claims, and peer mismatch.
- [ ] Test confused deputy, BOLA/BFLA, data exposure, SoD, and conditional DB writes.
- [ ] Test gRPC/GraphQL/workers, direct service bypass, and cross-environment identities.
- [ ] Test concurrent permission changes, stale caches, token revocation, and audit accuracy.
- [ ] Never treat "internal", "valid JWT", or "mTLS connected" as the final PERMIT.

**Key takeaway:** **Authenticating a workload does not mean granting business permissions.** Every call between microservices must verify **caller identity**, **target audience**, **exact business action**, **tenant/object/field scope**, and **user delegation if applicable**. The target service must enforce PEP/PDP along with guarded data access, protect the worker/token lifecycle, and audit **which service did what, on behalf of whom, and with what actual outcome**. That is how to stop confused deputy and privilege escalation from propagating in distributed systems.
