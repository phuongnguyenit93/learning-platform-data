# Service identity — Service identity and authorization between microservices

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions evaluate **principal, action, resource, and context**; authentication does not mean authorization. In a **Microservices** architecture, a principal can be a **service, workload, background job, batch worker, CI/CD runner, or service account**, not just an end user.

The **Service identity** lesson helps learners:

1. Distinguish **service identity, workload identity, service principal, credential, user actor, and delegated principal**.
2. Design **service-to-service authentication** and authorization by action, resource, tenant, and environment; never trust the "internal network" as an authorization boundary.
3. Understand the distinct roles of **mTLS, SPIFFE/SVID, OAuth 2.0 client credentials, OIDC workload federation, Kubernetes ServiceAccounts, and cloud managed identities**.
4. Apply **least privilege** and separate workload identity from user identity in delegated calls to prevent **confused deputy**.
5. Handle issuance lifecycle, rotation, revocation, token/audience validation, auditing, and infrastructure failures with **fail closed**.
6. Apply PEP/PDP/PIP/PAP, TypeScript, SQL, flow diagrams, negative testing, exercises, and checklists.

## 1. What is service identity?

Suppose an e-commerce application consists of:

~~~text
User An -> API Gateway -> Order Service
                             |-> Inventory Service
                             |-> Payment Service
                             |-> Event Broker
~~~

**Service identity** is the logical identity assigned to and authenticated for a service or workload, independent of the identity of the human user using the application.

~~~text
Authenticated service = svc:orders:prod
Authenticated user    = user:an@north
Called service        = inventory-service
Action                = inventory.reserve
Resource              = product-81
Context               = tenant=north, environment=prod
~~~

Having a valid identity **svc:orders:prod** only proves **who is calling** via an identity mechanism; it does not automatically grant **inventory.reserve**, much less **payment.refund** or **roles.assign**.

### 1.1. Foundational vocabulary

| Term | Example | Meaning |
| --- | --- | --- |
| **Service identity** | svc:orders:prod | Logical identity of a service |
| **Workload identity** | orders pod in production | Identity bound to a running workload |
| **Service principal** | IAM application principal | Subject granted permissions in policy |
| **Credential** | Token, certificate, private key | Evidence to authenticate a principal, not blanket permission |
| **Caller/peer identity** | svc:orders:prod | Principal of the party opening the connection |
| **User actor** | user:an | Human user who actually initiated the business operation |
| **Delegated principal** | user:an in an on-behalf-of call | User permissions requiring additional evaluation |
| **Audience** | inventory-api | Target for which the token was issued to be used |
| **Scope/action** | inventory.reserve | Action granted to the service |
| **Resource** | product-81 belonging to north | Real object being operated upon |
| **PEP/PDP/PIP/PAP** | Middleware / Policy / Attribute source / Policy admin | Responsibilities of the authorization system |

**Service identity is not an IP, hostname, DNS name, or container name.** Those details can assist routing or attestation, but do not by themselves prove identity within a verifiable trust boundary.

### 1.2. Logical service identity vs. workload instance

A service has 20 replicas. The pods may share the service principal **svc:orders:prod** for policy evaluation, but auditing and workload attestation may need to know the **specific pod/instance**, deployment, namespace, and cluster.

If pod A can obtain service B's credentials, policies based on two service names no longer provide real isolation. The credential issuance system must verify **exactly which workload may receive which identity**, rather than just naming them similarly.

## 2. Distinguishing user and service identities across hops

~~~mermaid
sequenceDiagram
    participant U as User An
    participant G as API Gateway
    participant O as Order Service
    participant I as Inventory Service
    participant P as Authorization PDP
    U->>G: POST /orders (user credential)
    G->>G: Verify user
    G->>O: Trusted user/delegated context
    O->>P: Can An create order in north?
    P-->>O: PERMIT or DENY
    O->>I: Reserve stock (service credential)
    I->>I: Verify order-service identity
    I->>P: Can this service reserve stock-81?
    P-->>I: PERMIT or DENY
    I-->>O: Result
    O-->>G: Business outcome
    G-->>U: Response
~~~

Two independent questions are needed:

1. Is **An** allowed **order.create** on this object and tenant?
2. Is **order-service** allowed **inventory.reserve** on that stock object?

The broker, inventory, or payment service should not trust **"the gateway already checked"** without a clearly designed trust contract, binding, and propagation.

### 2.1. Types of actions

| Type | Principal at target service | Required checks |
| --- | --- | --- |
| User calls API directly | Verified user | User/action/resource/context |
| Service calls service | Workload/service principal | Service/action/resource/context |
| Service acts on behalf of user | Service identity + delegated user evidence | **Both service scope and user scope** |
| Scheduler without user | Scheduled workload | Dedicated system-purpose permission, job scope |
| Event consumer | Consumer service + event provenance | Broker topic permission and business action authorization |
| CI/CD deployment | Deployment identity | Deploy/namespace/cluster permissions, not automatic business data access |

A scheduled job may have no user actor. Do not assign a generic "system admin user" and skip checks; there must be a **system principal and purpose-specific policy**.

### 2.2. Anti-pattern: confused deputy

~~~text
User An lacks payment.release
  -> calls order-service
  -> order-service uses svc:superadmin to call payment-service
  -> payment-service only checks service credential
  -> payment is released violating user permissions
~~~

**Service permissions cannot replace business authorization.** If a service acts on behalf of a user, trusted delegation evidence must be propagated or the target service must re-evaluate user/action/object. Never trust self-declared `userId` and roles from request bodies/headers.

## 3. Service-to-service authentication mechanisms

| Mechanism | Evidence | Value | What must not be inferred |
| --- | --- | --- | --- |
| **mTLS** | Peer certificate | Mutual authentication and channel encryption | Valid cert = permission to every API |
| **SPIFFE/SVID** | Workload identity document | Identifies workload by trust domain | SPIFFE ID in header is sufficient |
| **OAuth 2.0 client credentials** | Short-lived access token | Machine-to-machine API with scope/audience | Token scope = permission on every object |
| **OIDC workload federation** | Trusted issuer token for exchange | Avoids storing static cloud keys | Every subject from same issuer is trusted |
| **Cloud managed identity** | Platform-issued short-lived credential | Reduces secret management | IAM role has unlimited permissions |
| **Kubernetes ServiceAccount** | ServiceAccount JWT/identity | Workload→Kubernetes/federation | Kubernetes RBAC = business authorization |
| **Static API key/secret** | Shared secret | Limited legacy integration | No need for rotation/attribution |
| **Network location** | IP/subnet/hostname | Routing/segmentation | Reliable authentication or authorization |

Mechanisms can be combined: **mTLS for peer/transport**, **OAuth access tokens for API audience/scopes**, **PDP for resource-level authorization**. Not all of them are needed in every system.

### 3.1. mTLS does not automatically grant API access

A certificate from a trusted CA is only valuable when the server verifies the trust chain, expiry, peer identity, key usage, and associated policy. One CA may issue identities to both **orders** and **finance**; both are valid workloads, yet they should not be allowed to invoke the same actions.

Policy needed:

~~~text
principal=svc:orders:prod
action=inventory.reserve
resource=inventory:north/*
effect=PERMIT

principal=svc:orders:prod
action=payment.release
effect=DENY
~~~

**Same trust domain does not mean same permissions.**

### 3.2. SPIFFE/SVID

Example SPIFFE IDs:

~~~text
spiffe://prod.example/ns/commerce/sa/orders
spiffe://prod.example/ns/finance/sa/payments
~~~

An SVID can be in **X.509-SVID** or **JWT-SVID** form, with different verification processes. The server must verify the **trust bundle/trust domain**, issuer and audience when using JWT, the proven identity, and the policy mapping. Never trust **X-Workload-Id: spiffe://...** self-sent by a client.

If federation between trust domains is accepted, explicit rules are required; an identity from staging must not automatically gain production permissions.

### 3.3. OAuth 2.0 client credentials

~~~text
client identity   = svc-orders-prod
grant_type        = client_credentials
token audience    = inventory-api
requested scope   = inventory.reserve
~~~

The target service must check:

- Token signature or introspection with a trusted authority.
- **Issuer, audience, exp/nbf**, token type, and allowed algorithms using a vetted library.
- Service/client principal along with permissions/scopes.
- Resource/tenant/object-level policy from a trusted PIP.
- Rotation, revocation/epoch, and proper time synchronization.

**Payment API must not accept a token issued only for inventory-api** even if both APIs trust the same issuer; prevent audience confusion.

### 3.4. Kubernetes ServiceAccounts and cloud workload federation

A Kubernetes ServiceAccount represents a workload inside a cluster and can be used as an OIDC federated identity when properly configured. It does not automatically grant business permissions in `payment-service`.

Checks required:

- Trusted issuer, audience, subject/namespace/serviceAccount, token lifetime, and workload binding where appropriate.
- Each workload uses a dedicated narrow-scoped ServiceAccount; avoid an overly broad **default SA**.
- Do not mount the Kubernetes API token into pods that do not need that API, where configurable.
- Federation trust policies must not use a wildcard across all namespaces/pods to grant finance roles.
- Do not store long-lived cloud access keys in source code or images when short-lived federation is available.

A successfully issued token only verifies the token's identity/scope, **not a final PERMIT for a business resource**.

## 4. Service mesh, gateway, and zero trust

~~~mermaid
flowchart LR
    U["User"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> D1[("Inventory DB")]
    P --> D2[("Payment DB")]
    O --> B[("Event Broker")]
    A["Identity / PDP"] -.-> G
    A -.-> O
    A -.-> I
    A -.-> P
~~~

A service mesh can enforce peer identity, mTLS, and source/destination/path policies. However, a mesh **does not inherently know which tenant invoice-81 belongs to, who the owner is, or whether a user has approve permission**.

Therefore:

~~~text
Mesh PERMIT order-service -> payment-service
  != PERMIT payment.release(invoice-81)
~~~

The target application must verify **business action, resource tenant/object, user/delegation, and mandatory DENY**.

### 4.1. Internal network is not enough

Private IPs, VPCs, localhost, the same Kubernetes namespace, or a certificate issued by a shared CA do not automatically create business permissions. A compromised service can still send HTTP requests to any service the network permits.

### 4.2. Spoofed identity headers

~~~http
X-Service-Name: finance-service
X-Service-Role: superadmin
X-Tenant-Id: north
X-Authenticated: true
~~~

These headers **are not trustworthy on their own**. If a gateway forwards verified identity headers, it must strip client-supplied versions, authenticate the gateway→backend hop, block direct backend bypass, and have a clear trust contract. Whenever feasible, the service verifies the token or peer identity itself.

## 5. Service permissions must still check tenant/object

~~~http
POST /inventory/reservations
Authorization: Bearer <service-token>
Content-Type: application/json

{
  "tenantId": "north",
  "productId": "product-81",
  "quantity": 2
}
~~~

Merely seeing that the service token has scope **inventory.reserve** is insufficient. The PDP must evaluate:

- Which tenants/namespaces is the workload permitted to reserve in?
- Which tenant does `product-81` actually belong to in the data store?
- Does the user actor or delegated grant still have permission on the order/stock if acting for a user?
- Are status, quantity, rate limits, ABAC policies, and mandatory DENY satisfied?
- Can an operation PERMITted in tenant `north` be applied to `south` by tampering with the body?

**`tenantId`, `ownerId`, or `isAuthorized` in the request body are not sources of authorization.**

### 5.1. Legitimate multi-tenant services

A billing engine processing multiple tenants can use identity **svc:billing-engine:prod** without faking a per-tenant service user. However, every operation must be bound to a trusted **job, business purpose, tenant, invoice/charge object, action**, and scope.

~~~text
servicePrincipal = svc:billing-engine:prod
action           = invoice.charge
tenantContext    = tenant north (verified)
resource         = invoice-81 (actual tenant north)
purpose          = scheduled-charge-v3
~~~

A cross-tenant grant may be valid by policy, but a caller must not be allowed to arbitrarily choose any tenant to receive data/side effects.

### 5.2. Databases and brokers also need separate service identities

A service may need `SELECT` on stock and `UPDATE` on reservations, without needing `DROP TABLE` or `SELECT` on payroll. An event publisher needs `Write` on a specific topic, not default `Read` on all topics or `Manage ACL`.

Do not share a **database root**, **broker superuser**, or **cloud admin role** across all microservices just for operational convenience; this destroys attribution and increases blast radius.

## 6. Service-to-service policy by action and resource

An authorization decision should not stop at **"Is this service allowed to call that service?"**. It needs to evaluate:

~~~text
principal = svc:orders:prod
action = inventory.reserve
resource = stock:product-81
context = tenant north, environment prod,
          workload identity verified, purpose order-checkout

decision = PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

### 6.1. Action catalog and least privilege

| Target service | Action | Principal that may be granted | Constraints |
| --- | --- | --- | --- |
| Inventory | inventory.stock.read | orders, warehouse | Tenant/product scope |
| Inventory | inventory.reserve | order-service | Verified order and tenant |
| Inventory | inventory.adjust | warehouse workflow | Approval, audit, and ABAC |
| Payment | payment.intent.create | checkout service | Order, amount, tenant |
| Payment | payment.release | settlement worker | SoD and approvals |
| Identity | user.profile.read_summary | support gateway | Field projection |
| Identity | user.mfa.disable | identity recovery | Requires dedicated workflow |
| Authorization | role.grant | IAM admin workflow | Scope, four-eyes, audit |
| Broker | topic.publish | Specific producer | Topic/tenant/env |
| Storage | object.read | Report processor | Object ACL, tenant, and KMS |

**Do not grant a cluster-wide `service.call` role** and treat all actions as equivalent. Authorization should follow **business actions** and real resources.

### 6.2. RBAC, ABAC, and object permissions

- **RBAC:** The `order-reservation-producer` role only includes `inventory.reserve`, not `inventory.adjust`.
- **ABAC:** The workload must run in a trusted environment, with an unexpired session, a resource belonging to the appropriate tenant, and a valid purpose.
- **ACL:** The service is only allowed to read specific granted buckets/projects/documents.
- **ReBAC/ownership:** The processor is assigned to handle a specific job or project.
- **Mandatory DENY:** Blocks `payment.release` for `orders-service` even if another role accidentally grants it.

When a decision depends on a human user, the **business PDP** must also evaluate user/tenant/object grants, not just service roles.

### 6.3. Deny by default and fail closed

~~~text
No matching allow rule -> NO PERMIT
Wrong audience -> NO PERMIT
Unknown service identity -> NO PERMIT
Missing tenant mapping -> NO PERMIT
Expired/revoked service principal -> NO PERMIT
Policy/PIP unavailable -> NO PERMIT
Protected operation without explicit action -> NO PERMIT
~~~

Internally, these cases may be `DENY` or `INDETERMINATE`, but **the PEP must not execute the protected action** without a trusted `PERMIT`.

### 6.4. Environment isolation and cross-tenant grants

Permissions for **svc:orders:staging** do not automatically apply to **svc:orders:prod**. A valid multi-tenant service can process multiple tenants, but each request still needs **tenant context from a trusted source, action, and real object**.

Do not use service names or string prefixes like **svc-billing-north** to conclude the real workload belongs to `north` without corresponding identity registry/issuer binding.

## 7. Delegation, token exchange, and confused deputy

When a service acts on behalf of a user, **both identities** must be preserved:

~~~text
callingWorkload = svc:orders:prod
userActor = user:an
targetService = payment-api
requestedAction = payment.intent.create
resource = payment for order-81
tenant = north
~~~

Keeping only the service identity can bypass user permissions. Keeping only the user identity hides which service called and enables a compromised service to abuse user permissions out of scope.

### 7.1. Two ways to design delegated permissions

**Approach A — Delegated access token:** The identity authority issues a token **with the exact `payment-api` audience**, short lifetime, bound to actor/subject/calling service/action and granted scope. The target service verifies the token together with peer workload identity and business policy.

**Approach B — Server-side reauthorization:** The target service receives **user context with trusted provenance**, then looks up current user/action/resource permissions from PDP/PIP. A `userId` field from the body is not delegated evidence.

Both must maintain the boundary: **downstream permissions must never exceed the delegated user and service permissions**, except for a separately documented and approved system-purpose workflow.

### 7.2. Token exchange

~~~mermaid
sequenceDiagram
    participant U as User An
    participant G as Gateway
    participant O as Order Service
    participant T as Token Service
    participant P as Payment Service
    participant D as PDP
    U->>G: Checkout request
    G->>G: Authenticate user
    G->>O: Verified user context
    O->>T: Exchange for payment-api audience
    T->>T: Verify caller, actor and requested scope
    T-->>O: Short-lived delegated token
    O->>P: Service peer auth + delegated token
    P->>P: Verify both credentials/audiences
    P->>D: Service + user + action + resource
    D-->>P: PERMIT/DENY
    P-->>O: Operation result
~~~

Principles:

1. A token meant for **inventory-api** must not be used at `payment-api`.
2. The caller must not self-elevate **scope, role, or subject** when requesting a token exchange.
3. Token exchange must verify source identity, user authority, and **allowed delegation chain**.
4. Each hop checks action/resource/tenant; do not use an `audience=all-services` token by default.
5. Audits preserve user actor, calling workload, effective principal, delegation reference, and outcome.
6. Revocation/expiry/reauthorization must be defined according to the sensitivity of the action.

### 7.3. Confused deputy

~~~text
Attacker lacks invoice.charge permission for tenant south.
Attacker calls public API with south's invoiceId and
isScheduled=true in the body.
Billing engine uses an all-tenants service role to call payment-api.
Payment API only checks billing engine's role.
=> Can charge an invoice out of scope if business context is missing.
~~~

To prevent this, the system must verify **scheduled job provenance from an authorized scheduler, exact tenant/invoice, action, business state, and policy conditions**. Never trust **isScheduled=true** sent by the client.

### 7.4. Impersonation is not the same as delegation

A support session impersonating a user may only be allowed to view summaries. It must not automatically grant **payment.release**, **MFA reset**, or **roles.assign** in downstream services. The context must preserve **real support actor, target subject, and session action restrictions**, or an equivalent trusted mechanism.

### 7.5. Background jobs without an end user

A scheduled settlement may be allowed to call `invoice.charge` without a user actor. Use a **system principal, workflow/job identity, business purpose, tenant/object scope, approval**, and dedicated audit. Never invent a "system-admin" user to bypass authorization.

## 8. PEP, PDP, PIP, and PAP in microservices

~~~mermaid
flowchart TD
    A["Service request"] --> B["Verify peer/token/issuer/audience"]
    B --> C{"Identity valid?"}
    C -->|"No"| X["Reject without protected side effect"]
    C -->|"Yes"| D["Resolve service principal and delegated user"]
    D --> E["Canonical action from endpoint"]
    E --> F["Load trusted resource tenant, owner, status"]
    F --> G["PDP: service and business authorization"]
    G --> H{"All mandatory checks PERMIT?"}
    H -->|"No/unknown"| X
    H -->|"Yes"| I["Execute projection/transaction"]
    I --> J["Audit decision and execution outcome"]
~~~

| Component | Responsibility |
| --- | --- |
| **Service PEP** | Authenticates identity and enforces authorization at the server |
| **PDP** | Combines service grants, user grants, resource, tenant, ABAC, mandatory DENY |
| **PIP** | Provides workload registry, token issuer trust, ACLs, tenant/object metadata |
| **PAP** | Manages service roles, token exchange policies, grants/exceptions, publishes versions |
| **Identity issuer/STS** | Issues credentials/tokens with audience, expiry, and identity claims |
| **Audit/outbox** | Distinguishes authz decision, enforcement, commit, publish |

Not every component needs to be a separate microservice. Even if the gateway/mesh enforces peer policies, the **business PEP** at the target service must still check resource-sensitive actions.

### 8.1. Route permission does not automatically grant object permission

~~~text
Token scope includes inventory.reserve
  -> service may call route per scope.
Inventory object belongs to tenant south
  -> service only has delegated scope north.
Result: DENY.
~~~

**Do not take `tenantId` from a self-declared body/client** to establish facts about the object. The PIP must load metadata from the authoritative source.

### 8.2. Conditional trusted gateway headers

A gateway may forward verified actor/peer info to the backend, but it must **strip client-supplied identity headers**, authenticate gateway→backend, prevent direct access bypass paths, and define a clear trust boundary. Otherwise, an attacker could self-send **X-User-Role: admin** or **X-Service-Name: payments**.

## 9. Illustrative policy-as-code

~~~yaml
# Educational illustration, not a standard IAM/Istio/OPA DSL.
policyId: service-identity-v5
default: DENY
services:
  - principal: svc:orders:prod
    workload:
      trustDomain: prod.example
      namespace: commerce
      serviceAccount: orders
    grants:
      - action: inventory.reserve
        resourceType: inventory_stock
        tenantScope: trusted-delegated-tenant
        constraints:
          authorizedOrderRequired: true
          requiredAudience: inventory-api
    mandatoryDenies:
      - payment.release
      - user.mfa.disable
      - role.grant
  - principal: svc:billing-engine:prod
    grants:
      - action: invoice.charge
        resourceType: invoice
        constraints:
          verifiedScheduledJobRequired: true
          requiredAudience: payment-api
lifecycle:
  shortLivedCredentials: required
  revokedPrincipal: deny
  unknownResourceTenant: deny
audit:
  servicePrincipal: required
  delegatedActor: when-present
  actionResourceOutcome: required
~~~

A clean YAML file **does not replace broker/mesh/cloud/database enforcement**. You must check **actual effective permissions**, superuser exceptions, IAM resource policies, role hierarchies, deployed policies, and drift.

### 9.1. Separating data-plane and control-plane permissions

A service that only needs `inventory.reserve` must not be able to:

- Modify Kubernetes RoleBindings/ClusterRoleBindings.
- Impersonate finance's ServiceAccount.
- Read secrets or token-signing keys of other services.
- Modify cloud IAM, mesh authorization, token issuer trust, or audit retention.
- Grant itself new permissions to bypass the PEP.

Permissions to issue credentials or modify policies require review, approval, and audit; apply separation of duties for author/reviewer/publisher when risk is high.

## 10. TypeScript: verifying service identity and delegated user before action

An Inventory API receives a request:

~~~http
POST /internal/inventory/product-81/reservations
Authorization: Bearer <service-access-token>
X-Delegation-Token: <separate-delegated-token>
Content-Type: application/json

{"quantity":2}
~~~

Using two tokens in this example is only to **illustrate two separate pieces of evidence**. Do not treat a header named **X-Delegation-Token** as a mandatory standard; in production you need specific conventions for HTTPS, token storage, audience, gateway forwarding, telemetry redaction, and threat modeling.

**Do not write your own JWT decode function and trust the payload.** Use a vetted library/adapter capable of verifying signatures or introspection, issuer, audience, expiry, token type, and policy against trusted configuration.

### 10.1. Data types at the trust boundary

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedServiceIdentity = {
  principalId: string;
  trustDomain: string;
  environment: "production" | "staging";
  active: boolean;
  credentialId: string;
};

type VerifiedDelegation = {
  actorUserId: string;
  callingServiceId: string;
  audience: "inventory-api";
  action: "inventory.reserve";
  tenantId: string;
  expiresAtMs: number;
  delegationId: string;
};

type StockItem = {
  id: string;
  tenantId: string;
  productId: string;
  available: number;
  version: number;
  deleted: boolean;
};

type Reservation = {
  id: string;
  stockItemId: string;
  quantity: number;
};

interface ServiceAuthenticator {
  // Must verify token/mTLS identity, issuer, audience, and validity.
  authenticateForAudience(
    credential: string,
    audience: "inventory-api"
  ): Promise<VerifiedServiceIdentity | null>;
}

interface DelegationVerifier {
  // Returns VerifiedDelegation only when token is valid; never trusts JSON headers.
  verifyForCaller(
    credential: string,
    caller: VerifiedServiceIdentity,
    action: "inventory.reserve"
  ): Promise<VerifiedDelegation | null>;
}

interface InventoryStore {
  loadStockMetadata(itemId: string): Promise<StockItem | null>;

  // A real conditional mutation inside a DB transaction.
  reserveWhenCurrent(input: {
    stockItemId: string;
    tenantId: string;
    expectedVersion: number;
    quantity: number;
    actorUserId: string;
    callerServiceId: string;
    delegationId: string;
  }): Promise<
    | { state: "committed"; reservation: Reservation }
    | { state: "conflict" }
  >;
}

interface InventoryAuthorization {
  checkService(
    caller: VerifiedServiceIdentity,
    action: "inventory.reserve",
    resource: StockItem
  ): Promise<Decision>;

  checkDelegatedUser(
    context: VerifiedDelegation,
    action: "inventory.reserve",
    resource: StockItem
  ): Promise<Decision>;
}

type InventoryResult =
  | { status: "committed"; reservationId: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

The **Verified...** types are programming contracts. They hold zero security value if the real adapter merely reads claims without verifying or relies on client-controlled headers.

### 10.2. Fail-closed handler

~~~typescript
async function reserveInventoryForUser(
  serviceCredential: string,
  delegationCredential: string,
  requestedStockId: string,
  rawQuantity: unknown,
  authn: ServiceAuthenticator,
  delegationVerifier: DelegationVerifier,
  store: InventoryStore,
  pdp: InventoryAuthorization,
  nowMs: () => number
): Promise<InventoryResult> {
  if (typeof rawQuantity !== "number" ||
      !Number.isInteger(rawQuantity) ||
      rawQuantity < 1 ||
      rawQuantity > 100) {
    return { status: "forbidden" };
  }
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedStockId)) {
    return { status: "forbidden" };
  }

  const caller = await authn.authenticateForAudience(
    serviceCredential, "inventory-api"
  );
  if (!caller?.active || caller.environment !== "production") {
    return { status: "unauthenticated" };
  }

  const delegated = await delegationVerifier.verifyForCaller(
    delegationCredential, caller, "inventory.reserve"
  );
  if (!delegated) {
    return { status: "forbidden" };
  }

  // Prevent using a token meant for another service or after expiry.
  if (delegated.callingServiceId !== caller.principalId ||
      delegated.audience !== "inventory-api" ||
      delegated.action !== "inventory.reserve" ||
      nowMs() >= delegated.expiresAtMs) {
    return { status: "forbidden" };
  }

  const item = await store.loadStockMetadata(requestedStockId);
  if (!item || item.deleted) return { status: "forbidden" };

  // The item's tenant is server metadata, not caller-declared.
  if (item.tenantId !== delegated.tenantId) {
    return { status: "forbidden" };
  }

  const serviceDecision = await pdp.checkService(
    caller, "inventory.reserve", item
  );
  if (serviceDecision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (serviceDecision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const userDecision = await pdp.checkDelegatedUser(
    delegated, "inventory.reserve", item
  );
  if (userDecision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (userDecision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const result = await store.reserveWhenCurrent({
    stockItemId: item.id,
    tenantId: item.tenantId,
    expectedVersion: item.version,
    quantity: rawQuantity,
    actorUserId: delegated.actorUserId,
    callerServiceId: caller.principalId,
    delegationId: delegated.delegationId
  });

  if (result.state === "conflict") return { status: "conflict" };
  return {
    status: "committed",
    reservationId: result.reservation.id
  };
}
~~~

### 10.3. What the example protects

- **Caller service** is authenticated for the exact Inventory API audience.
- **Delegation evidence** is bound to calling service, action, audience, tenant, and expiry.
- Stock item is looked up by ID, but its **real tenant** from the database must match the delegated scope.
- There are **two checks**: service grant and user/delegation grant. Both must PERMIT.
- DENY/NOT_APPLICABLE/INDETERMINATE never execute the mutation.
- Mutation uses **tenant + expected version** and quantity validation to prevent writing on a stale snapshot.

### 10.4. What production still needs to do

1. **Exception handling:** token verifier, store, or PDP may throw. Global error handlers must fail closed, never catch an exception and PERMIT.
2. **Token audience and issuer:** Real token signature verification must check issuer, audience, exp, nbf, key rotation, algorithm allowlist, token type, and trusted subject mapping.
3. **Service principal validity:** `Principal.active` must be computed from the current identity registry/policy, not merely a stale claim inside a token.
4. **User permission:** `checkDelegatedUser` must evaluate active user, tenant membership, object grant, ABAC, action restrictions, and revocation. Do not merely compare `delegated.actorUserId` with `ownerId`.
5. **Quantity/payload validation:** The code only illustrates one integer; full request schema and quotas must be validated.
6. **Audit:** The handler must record decision, caller, actor, resource, tenant, policy version, enforcement, and DB commit outcome; the code focuses on the authz flow so it omits an audit adapter.
7. **Transaction:** `reserveWhenCurrent` must be atomic, prevent negative stock, match version, and avoid unlocked `SELECT` then `UPDATE`.
8. **TOCTOU:** The stock item version does not change when group/user grants in another IAM system are revoked. An authz epoch/online check/consistency protocol matching the SLA is needed.
9. **Replay:** A valid delegated token may be reused before expiry if stolen; consider token binding, short TTL, idempotency keys, and replay protection as needed.
10. **MFA/workflow:** A sensitive action may require separate step-up or approval; token scope does not guarantee obligations were fulfilled.
11. **Response mapping:** 401/403/404/409/503 must follow the API contract and conceal-existence policy without leaking another tenant's stock.
12. **Monitoring:** Log wrong audience, principal mismatches, cross-tenant attempts, and authorization failures; never log raw tokens.
13. **Peer mTLS:** If the architecture uses mTLS alongside access tokens, bind peer identity to caller principal rather than trusting them independently as unrelated.
14. **System jobs:** This code requires a delegated user. Jobs without a user must use a **separate system-purpose endpoint/policy**, never sending a fake user ID.
15. **Policy updates:** Tokens/roles can become stale; do not serve cached PERMITs after revocation beyond the acceptable window.

### 10.5. Never let middleware errors fall back to "service trusted"

Anti-pattern:

~~~typescript
// WRONG: authorization exception turns into PERMIT.
let allowed = true;
try {
  allowed = await pdp.canReserve(caller, stockId);
} catch (_) {
  allowed = true;
}
if (allowed) await inventory.reserve(stockId, quantity);
~~~

Correct in principle: **only an explicit PERMIT may execute**; PIP/PDP failures return unavailable with zero side effects.

## 11. SQL: service grants must combine with resource scope

Suppose an internal inventory IAM has the following schema:

~~~text
service_principals(
  id, environment, active
)
service_grants(
  service_id, action, tenant_id, active, expires_at
)
stock_items(
  id, tenant_id, product_id, available, version, deleted
)
user_tenant_memberships(
  user_id, tenant_id, active
)
user_stock_grants(
  user_id, stock_item_id, action, active
)
~~~

This is a **simplified educational model**, not an exact representation of Kubernetes, cloud, or production policy engines.

### 11.1. Query verifying service grant and resource tenant

~~~sql
-- $1 = verified service principal ID
-- $2 = requested stock ID
-- $3 = verified delegated tenant ID
SELECT s.id, s.tenant_id, s.available, s.version
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND s.deleted = FALSE
  AND EXISTS (
    SELECT 1 FROM service_principals AS p
    JOIN service_grants AS g ON g.service_id = p.id
    WHERE p.id = $1
      AND p.environment = 'production'
      AND p.active = TRUE
      AND g.action = 'inventory.reserve'
      AND g.tenant_id = s.tenant_id
      AND g.active = TRUE
      AND (
        g.expires_at IS NULL
        OR g.expires_at > CURRENT_TIMESTAMP
      )
  );
~~~

If the query returns no rows, it may be because the resource does not exist, belongs to another tenant, the principal is disabled, or the grant is missing/expired. **Do not assume an empty row means the principal is error-free**; database timeouts/exceptions represent an **unknown/unavailable** state.

### 11.2. Checking user/delegation in a separate layer

~~~sql
-- $1 = verified delegated user ID
-- $2 = requested stock ID
-- $3 = verified tenant ID
SELECT 1
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND EXISTS (
    SELECT 1
    FROM user_tenant_memberships AS tm
    WHERE tm.user_id = $1
      AND tm.tenant_id = s.tenant_id
      AND tm.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM user_stock_grants AS ug
    WHERE ug.user_id = $1
      AND ug.stock_item_id = s.id
      AND ug.action = 'inventory.reserve'
      AND ug.active = TRUE
  );
~~~

**These two queries do not verify tokens/delegation themselves**, nor do they model role inheritance, explicit DENY, ABAC, ownership, approvals, and transactional consistency. Use them to illustrate the principle that **both service permission and user permission are necessary**, not as a production authorization engine.

### 11.3. Conditional update at the database

~~~sql
-- $1 stock ID; $2 verified tenant; $3 expected version
-- $4 validated quantity; runs only after authorization PERMIT.
UPDATE stock_items AS s
SET available = s.available - $4,
    version = s.version + 1
WHERE s.id = $1
  AND s.tenant_id = $2
  AND s.version = $3
  AND s.deleted = FALSE
  AND s.available >= $4
RETURNING s.id, s.version, s.available;
~~~

Report commit only when the transaction actually succeeds and the row is updated under the exact conditions. **The stock item version does not automatically protect against cases where user/service grants are revoked concurrently in an external source outside the database.**

### 11.4. Database RLS and service identity

Row-Level Security can protect tenant/object boundaries in PostgreSQL, but if all microservices use a **shared DB superuser** or set session context from caller-supplied values, RLS cannot identify trusted users/workloads.

An RLS design must control **database principals, trusted tenant/user context, transaction boundaries, bypass roles, table ownership, and grant updates**. RLS is defense in depth; business permissions and identity must still be checked at the PEP.

## 12. Service identity on events/queues and background workers

Microservices do not communicate solely over HTTP:

~~~text
User API -> Order Service -> Event Broker
                              -> Payment Worker
                              -> Email Worker
~~~

The broker may know **svc:payment-worker:prod** is allowed to consume a topic; that does not prove a message containing **payment.refund** is an approved request. Consumers must verify producer provenance, business actor/tenant/resource, and workflow state before side effects.

### 12.1. Producer and consumer service principals differ

- Producer **order-service** has permission **topic.publish orders.events**.
- Consumer **payment-worker** has permission **topic.consume orders.events** and the corresponding group.
- Payment worker can create a payment intent but does not automatically have **role.grant** or **user.mfa.disable**.
- DLQ/replay services have their own identity and action scope; they do not by default have permission to read every tenant or replay to arbitrary destinations.

### 12.2. Confused deputy in workers

An attacker may craft a job message containing:

~~~json
{
  "tenantId": "south",
  "actorId": "finance-admin",
  "authorized": true,
  "resourceId": "payment-81",
  "operation": "payment.release"
}
~~~

**Message headers/bodies do not prove identity and permissions.** The worker needs source provenance/issuer, integrity, job origin, action/resource/tenant policy, idempotency, expiry/delegation, and processing-time authorization per contract.

### 12.3. Scheduled jobs and service identity

A scheduler can dispatch work to a worker via a signed job descriptor or trusted queue. It needs:

- Authenticated scheduler principal authorized to dispatch the exact job.
- Worker principal with permission to execute on the resource.
- Granted job scope/action/tenant/purpose.
- Audit of the real service/initiating actor if any.
- Job expiry, replay controls, cancellation, and revocation.

Never treat **"a message in an internal queue"** as proof of permission.

## 13. Threat model: attacker compromises a service

Suppose an attacker exploits RCE in **web-frontend service** and wants to read financial data.

~~~mermaid
flowchart TD
    A["Compromise web-frontend workload"] --> B["Steal mounted credentials or use running process"]
    B --> C["Call internal payment API"]
    C --> D{"Peer/workload identity valid for payment?"}
    D -->|"No"| X["Reject"]
    D -->|"Yes"| E{"Action and resource scope PERMIT?"}
    E -->|"No"| X
    E -->|"Yes"| F["Business user/delegation constraints"]
    F --> G{"All conditions PERMIT?"}
    G -->|"No"| X
    G -->|"Yes"| H["Only authorized operation"]
~~~

A strong design must limit **blast radius**. If all pods share the same static secret or cloud admin role, an attacker can move laterally with ease.

### 13.1. Attack paths to consider

| Path | Risk | Defense |
| --- | --- | --- |
| Service token leak | Calling other services under victim's identity | Short TTL, audience, revocation, key hygiene |
| mTLS private key leak | Impersonating workload | Hardware/storage protections, rotation, workload attestation |
| Overbroad ServiceAccount token | Calling Kubernetes API/role escalation | Least-privilege Kubernetes RBAC, scoped SA, token mounting policy |
| SSRF to metadata service | Stealing cloud credentials | IMDS controls, egress policy, workload identity hardening |
| Static keys in image/repo | Credentials copied long-term | Secretless federation and secret scanning |
| Token `audience=all` | Token used at unintended services | Audience restriction/token exchange |
| Spoofed `X-Role` header | Self-elevating roles | Trusted ingress, claim verification, block direct bypass |
| IAM wildcard all resources | Cross-tenant/data exfiltration | Per-resource least privilege, permission reviews |
| Shared DB superuser | Bypasses all tenant/row permissions | Per-service DB roles, proper RLS |
| Compromised internal producer | Forging payment/role events | Event provenance, business authz, idempotency |
| Untrusted CI/CD deployment | Deploying workload impersonating service | Deploy identity/attestation, pipeline approvals |
| Namespace/service account reuse | Another pod inherits target service's rights | Workload identity binding, namespace isolation |
| Sidecar/gateway policy gap | HTTP route bypasses policy | Defense in depth at target PEP |

### 13.2. Do not blindly trust service names

A request arriving from DNS hostname **payment-service.internal** does not automatically prove the calling process's identity. DNS/IP routing identifies network endpoints; authenticated peer identity proves a workload within a trust domain; authorization decides allowed actions.

### 13.3. "Trusted services" still require auditing

Even when a service holds valid permissions, unusual behavior such as **spikes in `payment.release` calls, switching target tenants, off-hours access, creating role grants, or calls from unfamiliar workload instances** must be monitored and audited. This complements the PEP rather than replacing enforcement.

## 14. Service identity lifecycle: provisioning, operations, revocation

A service identity does not only exist at application startup. It has an **owner, scope, credential issuance, rotation, policy changes, revocation, and decommissioning**.

~~~mermaid
flowchart LR
    A["Register workload + owner"] --> B["Approve role/scope"]
    B --> C["Issue short-lived credential"]
    C --> D["Authenticate and authorize operations"]
    D --> E["Rotate credential / review grants"]
    E --> D
    D --> F["Revoke or retire workload"]
    F --> G["Disable grants + sessions + secrets"]
    G --> H["Reconcile audit and residual access"]
~~~

### 14.1. Provisioning must bind a specific workload

When creating a service identity:

1. Declare **service owner**, business purpose, and environment.
2. Define trust domain, cluster, namespace, service account, or workload selectors.
3. Define **who is permitted to deploy workloads carrying this identity**.
4. Review required role/action/resource/tenant scopes before granting.
5. Configure credential issuer, audience, TTL, rotation, and revocation mechanisms.
6. Attach the identity to **audit/monitoring**; ensure a principal is not reused for unrelated services.
7. Assess control-plane permissions such as **who can edit a deployment to run pods under a privileged SA**.

**Workload attestation is just as critical as token validation.** If any pod can request `finance-service`'s identity, short-lived tokens will still be issued to the wrong workload.

### 14.2. Credential issuance: avoid long-lived secrets

Better alternatives to hard-coded API keys typically include:

- Short-lived certificates issued via a workload identity control plane.
- OIDC federation and cloud STS issuing temporary credentials.
- Platform-managed identities.
- Client credentials tokens with protected keys/secrets and automated rotation.
- SPIFFE/SVID with proper identity attestation.

**Short-lived does not automatically mean safe.** If an attacker has compromised the process, they can request new tokens throughout the compromise window. Combine runtime isolation, secret protections, threat detection, and identity revocation.

### 14.3. Rotation and key rollover

Distinguish:

- **Key/certificate rotation:** Replacing cryptographic material.
- **Secret rotation:** Replacing old client secrets/API keys and updating deployments.
- **Identity policy update:** Changing which actions the same principal is allowed to perform.
- **Principal replacement:** Replacing the identity entirely during migration or compromise response.

During key rotation:

1. Issue new credentials from a trusted source.
2. Set a sufficiently short overlap window for workload rollout.
3. Verify the target service accepts the new key and rejects out-of-policy keys.
4. Revoke/expire the old key on schedule.
5. Check active sessions, sidecars, token caches, and autoscaling replicas.
6. Audit issuance/rotation/revocation without logging private keys.

Never allow the system to **fall back to a cluster-wide shared secret** when certificate/STS issuance fails.

### 14.4. Revocation differs from expiration

- **Expiration:** Credential expires according to its issued lifetime.
- **Revocation:** Authority actively invalidates a credential or principal before expiry.
- **Deprovision:** Workload ceases to exist and all grants/capabilities are reviewed/removed.
- **Authorization change:** Policy changes, so the same credential may no longer be allowed an action.

A validly signed JWT may still carry an old role or represent a disabled workload. For sensitive actions, you need a strategy to check **principal active state, authz epoch, policy revision, online PDP, or token invalidation**.

### 14.5. When a workload is compromised

A workable runbook:

1. Identify the involved principals and credential IDs, and which services/audiences were used.
2. Block sensitive actions via policy/PEP as needed and ensure decisions do not fail open.
3. Revoke credentials/roles, lock the service account, or terminate the workload per infrastructure capabilities.
4. Rotate affected secrets or trust material and inspect token caches/sessions.
5. Check delegated tokens, cross-tenant access, database/broker grants, and pending jobs.
6. Analyze audits of actions performed, especially data exports, payments, and role changes.
7. Restore the service with a safe identity/credential, requiring approval for necessary exceptions.
8. Reconcile policies and test permissions from the revoked principal.

Never delete audits or assume revoking a token can recall data already exfiltrated.

## 15. Authorization freshness, caching, and TOCTOU

Microservices often cache JWT claims, policy decisions, service registries, and ACLs to reduce latency. An improperly scoped cache can turn a revoked permission into a stale `PERMIT`.

### 15.1. Decision-scoped cache keys

Dangerous example:

~~~text
cache["inventory.reserve"] = PERMIT
cache["product-81"] = "access_ok"
~~~

A proper cache must bind or revalidate all critical factors:

~~~text
authenticatedServicePrincipal,
credential/token identity and validity,
delegatedActor and allowed scope,
action, resourceId, realTenantId,
policyVersion, resourceVersion, serviceAuthzEpoch,
userMembershipRevision, classification, ABAC context
~~~

It is not mandatory to put everything into a single key string, **but you must never reuse a decision across two different principals, audiences, tenants, actions, or projections**.

**An exact cache key still does not guarantee immediate revocation.** TTL, invalidation, online checks, or epochs are needed per SLA.

### 15.2. TOCTOU when grants change

~~~text
t0 svc:orders:prod has inventory.reserve on north.
t1 PDP returns PERMIT product-81.
t2 IAM revokes this permission.
t3 Service still executes update using the stale result.
~~~

If ACLs/IAM and the database live in two separate transaction domains, a database row version may not reflect a revocation. A **consistency contract** is needed: does revocation take effect at request start, at commit, or within a maximum propagation window? Depending on the action, designs can use authorization epochs, near-commit checks, or state machines to avoid unwanted side effects.

**Calling the PDP twice does not eliminate all race conditions** if permissions can still change between the final check and commit. Document the actual level of guarantee.

### 15.3. TOCTOU when an object changes tenant

~~~text
t0 product-81 belongs to tenant north.
t1 service PDP checks north and returns PERMIT.
t2 product-81 is moved to south.
t3 UPDATE runs by ID without checking tenant/version.
~~~

Use **conditional UPDATEs by ID + real tenant + appropriate version/row lock**, and re-evaluate business rules when a resource moves parent/tenant. The client must never supply an old `tenantId` as authority.

### 15.4. Propagation across mesh, gateway, broker, and cloud IAM

Revoking at the policy store does not necessarily synchronize instantaneously with:

- API gateway token caches.
- Sidecar/service mesh policy snapshots.
- Service registries/group memberships.
- Broker ACL caches and connections.
- Cloud STS temporary credentials.
- Database connection pools or in-transaction execution rights.
- Background workers and queues.

Set a **revocation propagation SLA**, monitor drift, and use short-lived identities without promising "instant revocation" when mechanisms cannot guarantee it.

### 15.5. Replay and token theft

A stolen short-lived access token can be replayed within its lifetime if it is a bearer token. Consider mTLS-bound tokens, proof-of-possession, sender-constraining, audience binding, JTI/replay detection, or server-side session revocation depending on the threat model.

You cannot merely inspect the **jti** claim and conclude replay is prevented; you must enforce storage/checks if the policy requires one-time use.

## 16. Error handling in service identity and service authorization

A request between microservices can fail for different reasons:

| Case | Meaning | Handling direction |
| --- | --- | --- |
| Missing service credential | Cannot authenticate | `401`/`UNAUTHENTICATED` per protocol |
| Invalid token signature/issuer/audience | Authentication invalid | `401`, do not execute |
| mTLS peer identity outside trust | Authentication failure | Reject handshake/connection |
| Service authenticated properly but lacks action | Authorization DENY | `403`/`PERMISSION_DENIED` |
| Service has route grant but object is out of tenant | Object-level DENY | `403` or `404`-hide-existence per contract |
| Delegated token not bound to calling service | Delegation invalid | DENY, audit |
| User actor has valid token but lacks object grant | Business DENY | Do not execute |
| Policy returns NOT_APPLICABLE | No matching allow rule found | Default deny |
| Policy returns INDETERMINATE | Cannot verify | Fail closed; usually `503` during temporary outage |
| IAM/PIP/PDP timeout | Dependency unavailable | Never fall back to admin credentials |
| Credential expired after job enqueue | Identity/authorization no longer valid | Revalidate or scoped delegation per contract |
| Resource version conflict | State has changed | `409`/`412` per HTTP contract after disclosure checks |
| Database committed, response timed out | Outcome unknown on caller side | Idempotency and transaction status |
| Broker publish timeout | Unknown if message persisted | Outbox, event IDs, and safe retries |

Do not turn every error into "access denied" in audits, because operations must distinguish **an unauthorized service** from **a failing identity provider**. However, **regardless of the error, protected side effects must not execute without a PERMIT**.

### 16.1. Fail-safe mechanisms must not create a bypass

Anti-pattern:

~~~typescript
// WRONG: fallback path using root client when service authn fails.
try {
  return await inventoryClient.reserve(input, serviceToken);
} catch (err) {
  return await rootInventoryClient.reserve(input);
}
~~~

A system may have a separately approved break-glass procedure, but it is never "if authz errors, automatically use admin rights"; it requires a real actor identity, narrow scope, approval, expiry, audit, and post-incident review.

### 16.2. Error messages must not leak identity metadata

If a service is not permitted to know a resource belongs to another tenant, errors must not return **the real resource tenant, owner, policy role path, or secrets**. Internal audits can store detailed reasons under restricted access, while public responses use safe codes, `requestId`, and appropriate HTTP/gRPC semantics.

### 16.3. Retries can duplicate business actions

An HTTP 503 or timeout does not always prove the action failed to commit. For **payment.intent.create**, **inventory.reserve**, and **role.grant**, retries require idempotency keys/transaction semantics to avoid duplicate effects. Token expiry must never cause a worker to retry using a higher-privilege identity.

## 17. Auditing, monitoring, and investigating service identity activity

### 17.1. Audits capture both service and business actor

Sample event:

~~~json
{
  "eventId": "audit-svc-771",
  "requestId": "req-811",
  "time": "2026-11-28T10:30:00Z",
  "servicePrincipalId": "svc:orders:prod",
  "serviceCredentialReference": "cred-rotating-17",
  "delegatedActorReference": "user:an",
  "delegationReference": "delegate-118",
  "targetService": "inventory-api",
  "action": "inventory.reserve",
  "resourceId": "product-81",
  "resourceTenantId": "north",
  "environment": "production",
  "policyVersion": "service-identity-v5",
  "serviceDecision": "PERMIT",
  "userDecision": "DENY",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

**Key observation:** The service received PERMIT while the user received DENY, so **enforcement remained blocked**. If logs only recorded `serviceDecision=PERMIT`, operators might mistakenly think authorization succeeded.

### 17.2. Distinguishing decision, enforcement, and commit

~~~text
Authorization: service PERMIT + delegated user DENY
Enforcement: blocked
Execution: not_started
~~~

vs.:

~~~text
Authorization: both PERMIT
Enforcement: allowed
Execution: database_version_conflict / rolled_back / committed
~~~

A critical bug requiring alerts is **DENY yet the business transaction still committed**, or a service granted a narrow action accessing data outside scope.

### 17.3. Keeping credentials out of logs

Do not log:

- Access/refresh tokens, raw JWTs, authorization headers, session cookies.
- Private keys, mTLS key material, ServiceAccount tokens.
- Cloud STS credentials, client secrets, Kubernetes secrets.
- Payloads containing PII or business secrets unnecessary for decisions.
- Full user identity claims, email/phone, or sensitive request bodies without purpose.

Use **credential ID/key ID references, service principals, actions, resource types/scopes, policy versions, and safe reason codes** for auditing. Audits themselves also require IAM/tenant restrictions and retention policies.

### 17.4. Monitoring metrics

| Metric | Meaning |
| --- | --- |
| service_authn_failed_total | Credential/mTLS/JWT authentication failed |
| service_authn_wrong_audience_total | Token used at wrong service |
| service_authz_denied_total | Service/action/resource denied |
| service_authz_cross_tenant_denied_total | Cross-tenant access attempted |
| service_delegation_invalid_total | Delegation missing binding/expiry/scope |
| service_business_authz_denied_total | Workload PERMIT but user/business DENY |
| service_identity_revocation_lag_seconds | Revocation propagation delay |
| service_credential_near_expiry_total | Credentials nearing expiration |
| service_policy_indeterminate_total | PDP/PIP unable to decide |
| service_policy_drift_total | Desired vs. actual grants mismatch |
| service_iam_wildcard_grants_total | Overbroad grants needing review |
| service_unauthorized_control_plane_total | Unauthorized attempts to create roles/secrets/SAs |
| service_authz_enforcement_mismatch_total | Denied action still produced side effects |
| service_replay_or_duplicate_total | Duplicate requests/jobs needing handling |
| service_legacy_shared_secret_usage_total | Long-lived/shared credentials needing reduction |
| service_unexpected_identity_assumption_total | Workload assuming identity outside allowlist |

Never use raw tokens, `requestId`, or millions of user IDs as metric labels. Keep details in access-restricted audits.

### 17.5. Investigating when a service unexpectedly receives PERMIT

1. Verify the **real identity** via issuer, token subject, peer mTLS, or workload attestation.
2. Trace the source of **effective grants** from roles, groups, cloud IAM, resource policies, mesh, DB, and broker.
3. Identify audience, action, tenant/resource, and trusted ABAC claims.
4. Check whether tokens/credentials were replayed, leaked, or reused across environments or workloads.
5. Inspect delegated user context, request purpose, and workflow state.
6. Reconcile PDP decisions against DB/broker commits and audit output.
7. Fix policies/identity bindings/secrets; invalidate caches and re-evaluate active sessions.
8. Run regression/negative tests before restoring sensitive permissions.

**Service identity is not managed solely in the Identity Provider.** Reviewing execution paths across mesh, APIs, databases, brokers, workload registries, and deployment pipelines reveals effective authorization.

## 18. Service identity test matrix

**Mock data:**

- Tenants **north** and **south**.
- Services **svc:orders:prod**, **svc:inventory:prod**, **svc:payments:prod**, **svc:billing-engine:prod**, **svc:analytics:prod** and their staging counterparts.
- User **An** belongs to `north` with order creation permission in `north`; user **Bình** belongs to `south`.
- Stock **stock-N81** in `north`, stock **stock-S91** in `south`.
- Service tokens use a trusted issuer, separating audiences **inventory-api** and **payment-api**.
- Some workloads use mTLS/SPIFFE; some use OIDC federation/managed identity.
- Includes gateway, service mesh, PDP, authorization caches, database, event broker, background workers, and auditing.

### 18.1. Authentication and workload binding

| Test | Expected result |
| --- | --- |
| svc:orders:prod presents token with right issuer, audience, expiry | May authenticate, not automatically PERMIT |
| Missing service credential | Does not execute protected action |
| Invalid token signature | Reject |
| Wrong token issuer despite valid signature with another key | Reject |
| Token `audience=payment-api` calling `inventory-api` | Reject |
| Token `audience=inventory-api` calling `payment-api` | Reject |
| Expired token | Reject |
| Token `nbf` in the future beyond defined clock skew | Reject |
| Token using algorithm outside allowlist | Reject |
| Token contains scopes tampered by client after signing | Reject |
| Token is an ID token when API expects an access token | Reject per token type/issuer contract |
| Client self-sends `X-Service-Role=admin` | Grants no permissions |
| Client self-sends `X-Service-Name=payments` | Does not alter real identity |
| Caller uses staging credential in production | Reject per environment/trust policy |
| Staging pod shares ServiceAccount name with prod pod | Does not automatically get prod rights |
| ServiceAccount token has Kubernetes audience used at business API | Reject if API does not accept that audience |
| Workload has wrong namespace service account | Cannot obtain target identity/role |
| Regular pod spoofs SPIFFE ID in header | Reject |
| Expired mTLS certificate | Reject |
| mTLS certificate from untrusted CA | Reject |
| mTLS certificate from out-of-policy trust domain | Reject |
| Valid certificate, but workload lacks action | Authorization DENY |
| JWT and mTLS peer identity mismatch | Reject per binding policy |
| Service instance disabled | No new rights beyond revocation SLA |
| Workload mounts credentials not belonging to it | Detects credential boundary failure |
| Static API key leaked and used from unfamiliar workload | Detect/revoke per threat model |
| CI runner from wrong repo/branch/env tries to assume prod cloud role | Reject federation trust conditions |
| Service has cloud managed identity with overbroad role | Negative permissions test catches overgrant |

### 18.2. Authorization by action, resource, and tenant

| Test | Expected result |
| --- | --- |
| Orders service reserves stock in north for an authorized order | May PERMIT |
| Orders service calls `payment.release` | DENY |
| Orders service calls `roles.assign` | DENY |
| Orders service calls `inventory.adjust` without grant | DENY |
| Orders service has `inventory.reserve` scope, but stock is in south | DENY if delegated tenant is north |
| Client sends `tenantId=north` for stock in south | Server trusts real tenant, DENY |
| Client sends `ownerId=An` and `authorized=true` | Does not produce PERMIT |
| Orders service has Read stock grant but calls Delete route | DENY |
| Service has Read on `object-81`, tries reading `object-82` outside ACL | DENY |
| Service role has tenant-wide grant, but object-level policy restricts | PERMIT only when both gates pass |
| Resource classification elevated to `restricted` | Re-evaluate ABAC/field permissions |
| Resource moved project/tenant after policy check | Conditional operation protects scope/version |
| Unknown new action added to API | Default deny |
| No matching policy | NOT_APPLICABLE, no PERMIT |
| Explicit DENY applies even if another role has PERMIT | Per combining/mandatory policy, cannot bypass |
| PDP returns INDETERMINATE | Fail closed |
| IAM/PIP timeout | Do not fall back to admin service account |
| Gateway PERMITs route, but service object-level DENYs | Do not execute |
| Mesh PERMITs peer, but business PDP DENYs | Do not execute |
| Broker allows service to publish, but business actor lacks permission | Do not emit business event |
| Shared database root bypasses app RLS | Test detects missing data boundary |
| Service with read-only DB role tries `ALTER`/`DROP` | DENY at DB |
| Service with KMS decrypt for north tries decrypting south key | DENY |
| Service with write on `orders` topic tries consuming `payments` topic | DENY |

### 18.3. Delegation and human users

| Test | Expected result |
| --- | --- |
| Both Orders service and An PERMIT `inventory.reserve` | May process if business state is valid |
| Orders service PERMIT, An DENY | Do not reserve |
| An PERMIT, caller service lacks permission | Do not reserve |
| Calling service presents delegated token meant for another service | Reject |
| Delegated token issued for service A used from service B | Reject caller binding |
| Delegation scope is `read`, calling `update` | DENY |
| Delegation scope is `north` only, resource in `south` | DENY |
| `ActorUserId` altered in request body | Does not change trusted user identity |
| Service requests token for another `finance_admin` user | STS/PDP refuses without valid delegation |
| User An's role revoked while token unexpired | Handled per authz freshness/revocation SLA |
| User account disabled while job pending | Reauthorize or scoped delegation per policy |
| Read-only support impersonation calls MFA disable | DENY downstream as well |
| Payment-service checks only service role, ignoring user/payment object | Negative test catches confused deputy |
| Scheduled job without a real user actor | Uses system-purpose principal/scope, not fake user |
| Attacker sends `isScheduled=true` to trigger billing engine | Does not grant system-purpose access |
| Chain `order→inventory→payment` uses `all-services` token | Test detects overbroad audience/scope |
| Request correlation ID altered by attacker | Never treated as authorization |
| Delegated token replayed | Blocked/constrained by binding, TTL, idempotency, and policy |
| Worker receives message with `actorRole=admin` in header | Distrusts header for authz decisions |

### 18.4. Credential lifecycle and consistency

| Test | Expected result |
| --- | --- |
| Service token rotated, new key valid | Workload continues operating per policy |
| Old token after revocation/expiry | Reject per SLA |
| JWKS/key rollover | Rejects keys outside issuer trust, never fails open |
| Issuer key service unreachable | Disallows new unverified tokens |
| Stale role cache after service grant revocation | Not used beyond freshness SLA |
| Principal disabled in registry while JWT unexpired | Decided by principal status/freshness |
| Service account deleted while old pod still running | No permissions beyond revocation policy |
| New policy restricts `inventory.reserve` to north | Does not keep ALLOWing south from cache |
| PDP returns PERMIT, then stock tenant changes before commit | Transaction/conditional update blocks wrong-scope write |
| Grant revoked between check and commit | Verify defined consistency level, do not promise instant revoke without mechanism |
| Service identity renamed during rollout | Does not open access via wrong alias or stale out-of-policy principal |
| Credentials in logs | Secret scanning/tests detect leakage |
| Static key shared across multiple services | Review and reduce scope/risk |
| Cloud wildcard role unexpectedly grants rights to new service | Effective grants drift detection |
| Mesh policy not yet synced on one sidecar | Verify propagation and fail-closed policy |
| Retry after 503 on `inventory.reserve` | Idempotency, no double reserve |
| Token expiry causes worker to retry with root credential | No high-privilege fallback |
| Background job pending after principal disabled | Revalidate/stop per policy |
| Service decommissioned while grants/keys remain | Orphan identity audit detects it |
| Credential issuance occurs outside approval workflow | Control-plane alert/deny |

### 18.5. Auditing and responses

| Test | Expected result |
| --- | --- |
| Service DENY yet DB still UPDATEs | Detects enforcement mismatch |
| Service PERMIT, user DENY yet API returns success | Detects missing dual authorization |
| User and service PERMIT, transaction conflict | Audits conflict outcome, not committed |
| Public error reveals real tenant of out-of-scope object | Sanitized 403/404 per disclosure policy |
| Raw JWT/client secret logged to audit | Test detects secret leak |
| Audit has `userId` without calling service | Test detects missing attribution |
| Audit has `serviceId` only on user-delegated action | Test detects missing actor attribution |
| Policy version missing in sensitive event | Traceability failure |
| Metrics use user ID/token as high-cardinality labels | Fix metrics schema |
| Client-supplied `RequestId` contains newline/log injection | Validate or generate server ID |
| Cross-tenant access spike from a service | Alert/incident review |
| Valid workload calls unusual action repeatedly | Alert based on behavior and policy |
| Identity PIP unavailable yet error converter returns 200 | Test detects fail-open |

**Tests must run against real PEPs/APIs and databases/brokers**, not just unit test functions comparing service names. For tokens/certificates, use **valid and invalid issuer/audience/trust fixtures**, verifying zero unauthorized data or side effects on DENY.

### 18.6. "Change one variable" testing

Hold the context constant:

~~~text
caller service = svc:orders:prod
delegated user = user:an
action = inventory.reserve
resource = stock-N81
tenant = north
audience = inventory-api
~~~

Then:

1. Change **service** to `svc:analytics:prod` → DENY.
2. Change **user** to a user without a grant → DENY.
3. Change **action** to `inventory.adjust` → DENY.
4. Change **resource** to `stock-S91` in `south` → DENY.
5. Change **audience** to `payment-api` → reject authentication.
6. Keep everything else, revoke service principal → reject per SLA.
7. Keep everything else, revoke user grant → business DENY per SLA.
8. Keep everything else, change stock version during concurrent reserve → conflict, no overbooking.
9. Keep everything else, token missing/invalid → no business side effects.
10. Keep everything else, call GraphQL/batch/worker path instead of REST → same permission invariants.

## 19. Case study: privileged service account masking user permissions

**Context:** A SaaS has tenants **atlas** and **nova**, running on Kubernetes and using cloud managed IAM.

- User An belongs to `atlas`, permitted to create orders but not release payments.
- User Bình belongs to `nova`, only permitted to view `nova`'s orders.
- **orders-service** runs with ServiceAccount **orders-sa** and mTLS identity **svc:orders:prod**.
- **inventory-service** only accepts service credentials with audience **inventory-api**.
- **payments-service** accepts access tokens issued by the same issuer without checking audience.
- **billing-worker** uses a cloud IAM role allowing it to charge invoices across multiple tenants.
- Gateway authenticates users but forwards **X-User-Id** and **X-Tenant-Id** downstream without stripping client-supplied headers.
- `orders-service` uses a privileged service role to call **payment.release** without checking An's permissions.
- A test pod in another namespace can select ServiceAccount **orders-sa** due to an overly broad deployment policy.
- `payments-service` allows an `inventory-api` token to call payment routes because it only verifies signatures.
- PDP caches PERMITs by **action + serviceId**, omitting tenant/resource/user.
- A background job is enqueued with client-supplied `tenantId=nova` and the service worker uses an admin credential.
- The team just revoked `billing-worker`'s grant, yet the temporary token has not expired.
- Audits only record **servicePrincipal=orders-service**, omitting user actor or real tenant/resource.

**Questions:**

1. Does `orders-service` authenticated via mTLS mean it is permitted to call `payment.release`?
2. Why must `payments-service` verify the token audience?
3. If user An has `order.create`, does she automatically have `payment.release`?
4. What abuse vector is created when the gateway trusts client-sent `X-User-Id`/`X-Tenant-Id`?
5. What risk arises when a test pod assumes `orders-sa` identity?
6. Which factors are missing from a PERMIT cache keyed by `action+serviceId`?
7. Does `billing-worker` having permission to charge multiple tenants mean caller-supplied `tenantId` is valid?
8. Should scheduled charges use user permissions or system-purpose permissions?
9. Which identities and attributes must a delegated token bind?
10. When an `inventory-api` token is used at `payments-service`, what result must be returned?
11. When grants are revoked before token expiry, can immediate revocation be promised?
12. If a payment resource switches tenants after the PDP check, how must the commit be protected?
13. How should audits be fixed to trace who/what executed the payment action?
14. What is the most important set of negative tests to prove the patch works?
15. How should roles be separated across orders, inventory, payments, billing-worker, and the deployment pipeline?
16. During an STS/PDP outage, should a root credential be used so workflows do not stall?
17. Why are ServiceAccounts and Kubernetes RBAC insufficient for business authorization?
18. If a worker receives an event with `actorRole=finance_admin`, should it trust it?

### 19.1. Suggested solutions

1. **No.** mTLS verifies the peer workload; `payment.release` still requires action/resource/business authorization and SoD/approval.
2. Audience prevents an access token issued for inventory from being misused at payment, stopping token confusion.
3. **No.** `order.create` and `payment.release` are distinct actions with separate constraints.
4. Clients can spoof admin user/tenant to gain privileges; headers must be stripped, gateway→backend protected, and verified context used.
5. An unauthorized pod can impersonate `orders-service`; workload attestation, SA/namespace/deploy permissions must be bound strictly.
6. Missing **delegated actor, tenant, resource ID/metadata, policy version, grant/credential revision, ABAC context**, and invalidation/recheck mechanisms.
7. **No.** Billing worker must verify trusted job purpose, real invoice tenant, action, and assigned scope.
8. Scheduled workflows can use **system-purpose principal/job authorization**, not a fabricated finance admin user; if acting for a user, a real delegated grant is required.
9. Caller service, user actor, target audience, action, tenant/object scope, expiry, issuer, and token/session reference; appropriate revocation policy.
10. **Reject** because the token has the wrong audience even with a valid signature.
11. Not by default. Need revocation epoch/online status checks or document real TTL/propagation SLAs.
12. Conditional DB operation with tenant/version/locking and a sufficiently strong consistency policy, avoiding ID-only updates.
13. Record **authenticated service, delegated user, verified tenant, resource, action, policy revision, decision, enforcement, and commit outcome**, without logging raw tokens.
14. Test **wrong audience, spoofed headers, cross-tenant, missing user grant, service-only PERMIT, wrong-SA pod, stale cache, revocation race, PDP timeout, worker privileges**, and DB outcomes.
15. Each workload only gets required actions; separate data plane from IAM/deploy/secret admin, avoiding shared root and cluster-wide wildcards.
16. **No.** Root fallback turns an outage into fail-open; fail closed or use a separately controlled break-glass workflow.
17. Kubernetes SA authenticates workloads and RBAC manages Kubernetes resources; business APIs need permissions by invoice/tenant/action.
18. **No.** Event payloads/headers can be forged; require producer provenance, business state, and trusted PDP/delegation.

## 20. Service identity design checklist

- [ ] Every service/workload has a clear identity, owner, and business purpose.
- [ ] Never use IP, DNS, shared secrets, or network membership as sole proof of permission.
- [ ] Distinguish user actor, authenticated service caller, and delegated principal.
- [ ] Choose an appropriate workload identity mechanism: mTLS/SPIFFE, OAuth2, OIDC federation, or cloud managed identity.
- [ ] Token verification checks issuer, signature/introspection, audience, expiry, token type, and subject mapping.
- [ ] Workload attestation binds the exact pod/namespace/SA/deployment to the issued identity.
- [ ] Kubernetes ServiceAccounts and Kubernetes RBAC are not confused with business API permissions.
- [ ] Each service role has least-privilege action/resource/tenant/environment scope.
- [ ] ABAC policies, owner/ACL/ReBAC, and mandatory DENY are combined when needed.
- [ ] Service-to-service route permissions do not replace object-level authorization.
- [ ] Calls on behalf of users check both service scope and user/delegated scope.
- [ ] Token exchange only issues narrow audience/scope, never self-elevating actor privileges.
- [ ] Gateway distrusts client-declared identity headers and blocks direct bypass paths.
- [ ] Service mesh can protect peers, but the business PEP still enforces exact object/action rules.
- [ ] Shared multi-tenant services must bind trusted tenant/job/resource per request.
- [ ] Never use a shared service/root/admin identity to bypass authorization on errors.
- [ ] Separate DB, broker, storage, KMS, and IAM roles per workload.
- [ ] Use short-lived credentials, rotation, and revocation; minimize static secrets.
- [ ] Separate credential issuance/policy management permissions from data-plane service roles.
- [ ] Configure cloud federation trust policies restricting issuer/audience/subject/workload.
- [ ] Access tokens are never used for wrong audiences or forwarded carelessly across every hop.
- [ ] Cached PERMITs are never reused across wrong service/user/action/tenant/resource/context.
- [ ] Maintain a revocation propagation SLA and test stale credentials/grants.
- [ ] Transactions use tenant/version conditions to prevent data-layer TOCTOU.
- [ ] Background jobs and events verify provenance, delegated/system purpose, workflow state, and idempotency.
- [ ] PIP/PDP unavailable or `INDETERMINATE` decisions must fail closed.
- [ ] Error contracts distinguish authn/authz/outage and do not leak out-of-scope metadata.
- [ ] Audits preserve caller service, user actor when present, action, resource, tenant, policy version, and outcome.
- [ ] Negative tests cover audience, issuer, mTLS trust, SA spoofing, cross-tenant, delegation, and credential revocation.
- [ ] Periodically review orphan identities, wildcard IAM grants, policy drift, and credential leaks.
- [ ] Assess workload impersonation/compromise blast radius across APIs, DBs, brokers, and CI/CD.

## Key takeaway

**Service identity verifies which service/workload is calling, but does not automatically grant permissions across all APIs or resources.** In microservices, every hop needs **workload authentication** and **server-side authorization by principal–action–resource–context**, while preserving **user actor/delegated principal** when executing business operations on behalf of users. **mTLS, SPIFFE, OAuth2, OIDC federation, Kubernetes ServiceAccounts, and cloud managed identities** are ways to prove or issue identity; **RBAC/ABAC, tenant/object scope, mandatory DENY, and the business PDP** decide whether a specific action is PERMITted. With **least privilege, audience binding, token rotation/revocation, confused deputy prevention, fail-closed handling, conditional transactions, auditing, and negative tests**, a system can contain blast radius when a workload is misconfigured or compromised.
