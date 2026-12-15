# Tenant Revocation

**Tenant revocation** is the process of **terminating the right to use a tenant or access that tenant** under system policy—for instance, when a tenant is locked due to a security incident, contract termination, or organizational revocation of delegation. In an HMAC HTTP request authentication architecture, this is especially critical because **a valid HMAC only confirms possession of the shared secret**; it does not prove the tenant is still active or that the principal is permitted to operate on the tenant's resources.

This lesson belongs to the **Multi-tenant** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches designing HTTP request authentication using **HMAC shared secrets** and a **canonical request** covering method, URI, signed headers, or body per contract; practicing signature verification, timestamp/nonce anti-replay, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

> **Core principle:** The verifier must authenticate the request by **exact credential ID**, rebuild canonical bytes, and compare the tag; however, **before permitting any action on the tenant**, the system must evaluate **tenant status and principal → tenant permissions** from a trusted source. If the tenant is revoked, **a valid MAC, an `ACTIVE` key, a new nonce, and a fresh timestamp must never grant access**. Across multiple nodes/gateways, clearly define the exact point in time and consistency level at which revocation is guaranteed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **tenant revocation**, **key revocation**, **client revocation**, **grant revocation**, **tenant suspension**, and **tenant deletion**.
2. Explain why a valid HMAC verification can still require **denying a revoked tenant**.
3. Design registry data structures for credentials, principals, tenant status, and principal–tenant grants.
4. Bind the **target tenant/resource** into the canonical request to prevent tenant swapping after signing.
5. Define policies when a principal owns multiple tenants or holds cross-tenant delegation.
6. Build an admission pipeline combining HMAC, timestamp, nonce, tenant status, authorization, and business execution.
7. Analyze revocation propagation across gateways, verifier caches, replicas, regions, and HTTP keep-alive connections.
8. Handle **in-flight requests, queues, retries, asynchronous workers, webhooks, and transactions** after revocation.
9. Write a Java 17 policy/revocation gate model, fake stores, and JUnit 5 negative/boundary tests.
10. Evaluate logs/metrics, runbooks, fault injection, and test matrices for multi-tenant isolation.

## 2. Tenant, Client, Credential, and Grant Are Four Distinct Layers

A multi-tenant API may serve:

~~~text
Tenant A ── Client A-app ── Key A3 ── HMAC secret KA3
         └─ Client A-job ── Key A4 ── HMAC secret KA4

Tenant B ── Client B-app ── Key B1 ── HMAC secret KB1

Service partner P ── Key P7 ── principal partner-P
               ├─ grant: read Tenant A
               └─ grant: read Tenant B
~~~

Where:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Tenant** | `tenant-A` | Organizational/data/service-relationship boundary |
| **Client** | `app-A` | Software/workload sending requests |
| **Key ID** | `client-a-k3` | Untrusted selector in a signed request |
| **Shared secret** | Key bytes of A3 | Input to HMAC |
| **Principal** | `client-a-service` | Identity from credential record after HMAC |
| **Grant** | P holds `orders:read` on A | Permission issued by trusted policy |
| **Tenant status** | `ACTIVE`/`SUSPENDED`/`REVOKED` | Lifecycle state of the tenant, independent of keys |
| **Key status** | `ACTIVE`/`RETIRING`/`REVOKED` | Credential's own lifecycle |
| **Target tenant** | `tenant-A` in route | Tenant the request intends to access |
| **Operation ID** | `order-create-O42` | Used for business idempotency |

### 2.1. Revoking One Key Does Not Mean Revoking the Tenant

When `client-a-k3` is compromised, you may revoke **only `k3`** and issue `k4` to A. If tenant A remains `ACTIVE`, A's other credentials can continue operating per policy.

Conversely, if **tenant A is revoked**, any key or principal whose authority rests solely on its relationship with A **must not be allowed to operate on A**, even if some keys remain `ACTIVE` to serve tenant B or approved administrative routes.

### 2.2. Revoking a Grant Does Not Mean Revoking the Tenant

Partner P may hold read grants on both A and B. When tenant A **revokes P's access**, grant `P→A` is revoked while tenant A stays `ACTIVE`; P can still access B if its grant on B remains valid.

Example:

~~~text
Tenant A: ACTIVE
Tenant B: ACTIVE
Principal P: HMAC credential P7 ACTIVE
Grant P -> Tenant A: REVOKED
Grant P -> Tenant B: ACTIVE

Request P on A -> DENY
Request P on B -> MAY ALLOW, if action/resource policy matches
~~~

A common bug is using a global `principalDisabled` boolean to handle revoking A alone: it inadvertently strips P's access to B, violating isolation.

### 2.3. Revoking a Tenant Is Not Necessarily Deleting Data

`REVOKED` or `SUSPENDED` is typically an **access-control state**. It does not automatically define data deletion, retention, exports, backup purges, or legal obligations. Data lifecycle/offboarding is a separate workflow with its own milestones and approvals. A revoked tenant may still need to retain audits, allow controlled exports, or handle legal requests via a **separate administrative capability**.

## 3. Threat Model: Valid Request Yet Tenant No Longer Permitted

Suppose HMAC credential `client-a-k3` is still `ACTIVE` and the client holds secret `KA3`. An admin transitioned tenant A to `REVOKED` at `T_revoke`.

An attacker or former client can still:

- Generate a current timestamp, an unused nonce, and a valid full HMAC tag.
- Call the endpoint directly or via a secondary gateway.
- Use another key of the same tenant if policy only revoked `k3`.
- Send requests signed before revocation that **arrive after** revocation.
- Keep sending bursts of requests that were in flight before revocation.
- Place conflicting target tenants across path/query/header/body to exploit parser mismatches.
- Use a principal authorized on tenant B to hit a tenant A route.
- Enqueue messages before revocation so workers process them after revocation.

Protection goals:

1. **Accept no further unauthorized business operations after revocation takes effect.**
2. Never use client-supplied `X-Tenant-Id`, `X-Role`, or key ID prefixes as permission sources.
3. HMAC verification and tenant policy must use **the exact same target resource semantics** executed by the application.
4. Access to B must remain unaltered when only A is revoked.
5. `REVOKED` state must be enforced across all relevant verifiers/gateways/workers within the published **consistency guarantee**.
6. Never "resurrect" a tenant from stale caches, failover snapshots, or status rollbacks outside an approved workflow.
7. Preserve investigation, audit, and operation-status tracking without letting public endpoints for a revoked tenant continue operating freely.

### 3.1. Valid HMAC Does Not Prove the Tenant Is Still `ACTIVE`

~~~text
keyId       = client-a-k3 (ACTIVE)
secret      = KA3
signature   = HMAC(KA3, canonicalRequest) -> MATCH
timestamp   = fresh
nonce       = new
target      = tenant-A
tenantState = REVOKED

Authentication: cryptographic key possession verified
Tenant policy: DENY
Business handler: MUST NOT perform protected action
~~~

A system that skips `tenantState` because the MAC passed has confused **authentication** with **authorization/admission policy**.

### 3.2. Replay Defense Does Not Solve Tenant Revocation

Timestamps/nonces catch unauthorized re-submissions of an existing signed request. Yet a client holding a valid secret can sign a **new** request with a fresh nonce after the tenant is locked. Revocation cannot depend on "whether the nonce has been used."

### 3.3. A Signed Timestamp Predating Revocation Is Not Permission to Continue

Wrong:

~~~text
if request.signedTimestamp < tenant.revokedAt:
    acceptEvenAfterTenantRevoke()
~~~

A client holding the secret can backdate a timestamp within the freshness window and compute a valid MAC. Client-generated `signedTimestamp` is a **secret-integrity-protected claim**; it is **not** a trusted server receipt time proving the server received the request before revocation.

Under strict policy, tenant authorization decisions must rely on **server-authoritative state at the admission/commit boundary**, not merely comparing a client-signed timestamp against `revokedAt`.

## 4. Revocation Scopes and States Must Be Explicitly Defined

Illustrative tenant state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE: activate
    ACTIVE --> SUSPENDED: reversible business/security hold
    SUSPENDED --> ACTIVE: authorized reactivation
    ACTIVE --> REVOKED: final access revocation
    SUSPENDED --> REVOKED: termination
    REVOKED --> DECOMMISSIONED: data offboarding workflow
    DECOMMISSIONED --> [*]
~~~

This is not a mandatory universal state machine. In many systems, **`SUSPENDED`** is recoverable after verification, while **`REVOKED`** represents permanent/long-term access termination. If an organization must support re-onboarding a tenant after revocation, create a new revision/identity lifecycle with explicit approvals rather than silently flipping a cached `REVOKED` back to `ACTIVE`.

### 4.1. Different Types of Revocation

| Event | Revoked Target | What Must Be Blocked? |
| --- | --- | --- |
| Compromised key | One credential/key ID | Requests authenticated with that key |
| Client suspension | One client principal | Requests from that client on locked scopes |
| Tenant suspension | One tenant | Operations covered by suspension policy |
| **Tenant revocation** | One tenant | All operations targeting the revoked tenant, regardless of valid credentials |
| Grant revocation | Principal P → Tenant A | P can no longer act on A |
| Scope revocation | `orders:write` of a principal | Write operations; reads remain if policy permits |
| Service/audience revoke | Credential disallowed on `payments-api` | Requests targeting wrong audience |
| Data deletion | Tenant data | Per retention/offboarding, not inferred from access revocation |

### 4.2. Global Tenant Revocation vs Principal–Tenant Grant Revocation

A policy must separate:

~~~text
tenantStatus(tenant-A) = REVOKED
   -> deny all normal user/workload operations on A

grantStatus(partner-P, tenant-A) = REVOKED
   -> deny P access to A, while A may remain ACTIVE

credentialStatus(client-A-k3) = REVOKED
   -> deny k3 authentication, irrespective of target tenant
~~~

Use the exact **policy dimension** rather than a vague `active` flag with unclear subject.

### 4.3. Behavior of Exception Endpoints

A `REVOKED` tenant may still require **narrow exceptions**, such as system health checks, reading a final invoice via a dedicated admin portal, authorized investigations, or contractual data exports. Never allow bypasses like "tenant is revoked, yet if `X-Admin: true` then allow."

If exceptions exist, design **separate privileged principals, explicit action allowlists, additional approvals/audits**, trusted administrative routes, and independent enforcement. This lesson defaults to **denying all normal tenant business operations** for `REVOKED`.

## 5. Trusted Identity and Tenant Binding in HTTP Requests

A signed request:

~~~http
POST /v1/tenants/tenant-A/orders?dryRun=false HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Key-Id: client-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <43-char-base64url-hmac-sha256-tag>

{"orderId":"O42","amount":250000}
~~~

The verifier must determine:

- Which **credential key ID** is being requested?
- Who is the trusted **principal** after the tag matches?
- Which **target tenant** will the router/handler actually act on?
- Does the key match audience, algorithm, and validity?
- Does the principal hold a **grant/action/scope** on this tenant?
- Is the tenant status `ACTIVE` with a trusted revision?
- Has the nonce been admitted once under the right namespace?
- If the request is long-running/async, must state be rechecked at commit time?

### 5.1. Signing a Tenant Header Alone Does Not Grant Tenant Access

~~~http
X-Tenant-Id: tenant-A
X-Role: owner
~~~

Even if the client HMAC-signs these headers, it only proves **the caller asserted** tenant A / role owner. HMAC verification does not promote a client claim into server permission. The server must check the trusted registry/grant store and actual resource.

### 5.2. The Canonical Path Must Include the Target Tenant

If the route is `/v1/tenants/{tenantId}/orders`, the target tenant ID is in the path and the path must be HMAC-signed in **the exact executed representation**. Avoid one layer verifying tenant A in the path while a router processes tenant B due to differing decoding or rewrites.

If the target tenant sits in the body, sign the raw body digest and ensure the handler uses the verified body; never let an untrusted `X-Target-Tenant` silently override the path.

### 5.3. Request Tenant ID May Differ from the Principal's Default Tenant

A principal P may serve tenants A and B via grants. Therefore, avoid a naive rule like "path tenant must always equal the key's home tenant"; evaluate policy:

~~~text
principal P
  allowedTenantGrants = {A:read, B:read}
  requestedTenant = B

if tenant B ACTIVE and grant P->B ACTIVE:
    MAY ALLOW read B
else:
    DENY
~~~

In a single-client-single-tenant example, equality checks may be used, provided it is clearly documented as a **simplified policy**, not the only multi-tenant model.

## 6. Canonical Contract `HMAC-HTTP-V1` for Tenant Revocation

For practice, pick a fixed illustrative protocol (**not a general HTTP authentication RFC**):

~~~text
HMAC-HTTP-V1
POST
/v1/tenants/tenant-A/orders
dryRun=false
audience:orders-api
host:orders.example.test
content-type:application/json
key-id:client-a-k3
timestamp:1800000030
nonce:0123456789abcdef0123456789abcdef
body-sha256:<lowercase-hex-of-actual-raw-body-digest>
~~~

Lines joined by LF, UTF-8 encoded, no trailing LF. Under this contract:

1. `method`, path, canonical query, host, and content-type are signed components.
2. `key-id`, `timestamp`, and `nonce` are bound into signed bytes.
3. `audience:orders-api` is a marker matching route/registry policy; callers cannot alter it freely.
4. `body-sha256` is recomputed by the server from the actual received raw body bytes.
5. Signature is the full 32-byte HMAC-SHA256 encoded as 43 unpadded Base64URL characters.
6. `X-Signature` is the **output tag**; never place the tag into the HMAC input that produces it.
7. Tenant ID is part of the **signed path**; verifier and router must agree on the exact target tenant.
8. The server never accepts client-sent `tenantStatus` in canonical input as authority; tenant status is queried **separately** at policy decision time.
9. Path/query percent-encoding, duplicate keys, proxy rewrites, and signed header whitespace must have versioned rules—never "try multiple normalizations until the MAC matches."

### 6.1. Tenant Revocation Is Dynamic State, Not a Signed Claim

This is critical:

~~~text
Client signs at T0:
    tenant=A, HMAC valid

Server revokes A at T1.

Client sends at T2>T1:
    same valid MAC or new MAC

Server tenant status at T2:
    REVOKED -> DENY.
~~~

A field `tenant-status:active` signed at `T0` can never override current state. Signatures protect claimed bytes; **authorization decisions must use fresh trusted state**.

### 6.2. Never Sign One Tenant While Routing to Another

If `X-Tenant-Id` claims tenant A while the path targets tenant B, define a single authoritative tenant source and reject mismatches. Never read the header tenant during verification while routing/executing business logic on the path tenant. **Sign what you execute**, then enforce policy on that exact resource/tenant.

## 7. The Tenant Policy Gate in the HMAC Pipeline

Every HTTP request must pass **three independent layers**: credential/key policy (key valid), tenant policy (tenant active), and authorization grants (principal permitted on resource/tenant).

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Reject duplicate or malformed signed headers]
    B --> C[Exact key lookup and credential status]
    C --> D[Recreate canonical bytes and compare full HMAC]
    D --> E{HMAC valid?}
    E -- No --> X[Reject authentication]
    E -- Yes --> F[Check timestamp freshness]
    F --> G[Resolve signed target tenant from route]
    G --> H[Read tenant status and principal-tenant grants]
    H --> I{Tenant ACTIVE and grant permits action?}
    I -- No or unknown --> Y[Deny tenant admission]
    I -- Yes --> J[Atomic nonce claim in shared replay store]
    J --> K{Nonce NEW?}
    K -- No or uncertain --> X
    K -- Yes --> L[Business handler with trusted tenant context]
    L --> M[Commit-time policy recheck if contract requires]
    M --> N[Commit durable operation]
~~~

Some systems check nonces before tenant/grants, while others check tenant before nonces to avoid consuming nonces on denied requests. This lesson uses **HMAC → freshness → tenant/grant → nonce → business**. Regardless of order, ensure:

- Invalid MACs never write to the nonce store (prevents replay-state poisoning).
- `REVOKED` tenants never execute protected business actions even with a valid tag.
- No trusted principal is minted from a key ID before HMAC succeeds.
- Client-signed `tenant-status` is never trusted as current policy.
- A `NEW` nonce never serves as proof of tenant permission.
- If tenant/grant state sources are unreachable, **fail closed** for sensitive operations.

### 7.1. Classifying Outcomes at the Right Layer

| Scenario | Rejection Layer |
| --- | --- |
| Missing or revoked Key ID | Authentication / credential policy |
| Tag mismatch | Authentication |
| Stale timestamp or nonce replay | Freshness / replay admission |
| Valid HMAC, yet tenant `REVOKED` | Tenant policy / authorization |
| Tenant `ACTIVE`, yet `P→A` grant revoked | Authorization |
| Tenant `ACTIVE`, grant sufficient, yet object owned by another tenant | Resource authorization |
| Tenant status store timeout; cannot verify | Fail-closed policy uncertainty |

External APIs can return generic errors to avoid leaking tenant or credential existence; internal logs must distinguish reason codes. Whether HTTP status is `401`, `403`, or another code is a contract choice, **not** a substitute for denying properly.

### 7.2. Never Turn Signed Timestamps into "Pre-Revocation Passes"

If a request carries a timestamp signed at `T0` and the tenant is revoked at `T1`, arriving at the server at `T2 > T1` **does not** entitle it to pass. A caller with the secret can set `T0` anywhere inside the freshness window. Only a trusted **server-side receipt/admission record** or dedicated protocol can prove the server admitted a request before revocation.

## 8. Effective Point: Admission vs Commit

A vital question: "When an admin revokes a tenant, can an in-flight request still commit?" Publish the exact guarantee.

### 8.1. Admission-Time Guarantee

~~~text
T0 R passes ACTIVE check and is admitted
T1 Admin revokes tenant A
T2 R finishes its work
~~~

If the contract only blocks **new admissions after effective revoke**, R may complete. Never describe this as "no side effects can occur after revocation."

### 8.2. Commit-Time Guarantee (Stronger)

If policy requires **zero business commits after the effective revocation point**, the business layer must check status at commit within a suitable consistency boundary:

~~~text
Business DB transaction:
  lock tenant_policy row of A
  assert status ACTIVE and expected policy epoch
  check authorization for action/resource
  commit tenant-owned writes while lock/transaction covers check

Admin revoke transaction:
  lock same tenant_policy row of A
  write REVOKED and increment policy epoch
  commit
~~~

A database supporting proper transactional locks can serialize revocations against writes. When side effects span separate DBs or external payment processors, checking a tenant row in one DB **does not give cross-system atomicity**. That requires fencing, outboxes, idempotent workflows, and compensation, with limitations clearly documented.

### 8.3. Policy Epochs Fence Stale Permissions

~~~text
Tenant A: ACTIVE epoch=17
Request R admitted at epoch=17

Revoke A:
  REVOKED epoch=18

Worker wants to commit R:
  current epoch=18; expected epoch=17 -> ABORT
~~~

Epochs must come from trusted server policy, never a caller-supplied `X-Tenant-Epoch` header. Checking the epoch and committing in two non-atomic steps still leaves a **time-of-check/time-of-use race**. An epoch acts as a true fence only when the storage/handler enforces it at the commit boundary.

### 8.4. Past Side Effects Cannot Be "Un-Authenticated"

Revocation does not reverse already committed transactions. Cancelling orders or issuing refunds requires business compensation per policy. Incident response must classify: requests accepted before revocation, in-flight operations, post-revocation commits, pending queues, external calls, and notifications.

### 8.5. Policy Boundaries and Clocks

`revokedAt` should be set by a trusted server/control plane using reliable UTC time for auditing. Yet **timestamps do not replace transaction ordering**: when two nodes have clock skew, relying on timestamp strings to "decide who came first" is insufficient. Rely on durable state transitions, epochs, and authority commit ordering per the chosen guarantee.

## 9. Cluster Consistency and Cache Invalidation

Tenant status may be cached across gateways, verifiers, authorization services, workers, and replicas:

~~~mermaid
flowchart LR
    R[Admin revokes Tenant A] --> P[Authoritative tenant policy store]
    P --> G1[Gateway G1 cache]
    P --> G2[Gateway G2 cache]
    P --> V1[Verifier V1]
    P --> V2[Verifier V2]
    V1 --> B1[Business node 1]
    V2 --> B2[Business node 2]
~~~

If G1 sees `REVOKED` while V2 still reads stale `ACTIVE` from cache, requests over secondary paths may succeed. **A `REVOKED` row in the database does not prove the entire system has stopped granting tenant access.**

### 9.1. Race: Stale `ACTIVE` Overwrites `REVOKED`

~~~text
T0 Loader A fetches ACTIVE tenant-A revision 17
T1 Admin revokes A -> REVOKED revision 18
T2 Loader B caches REVOKED revision 18
T3 Loader A completes late and overwrites cache with ACTIVE revision 17
T4 A new request passes stale ACTIVE check
~~~

Use monotonic revisions/epochs, event/version fencing, cache invalidation, and change audits. Never let revision 17 overwrite 18. Even so, local version fencing **does not protect a partitioned node that never received the new revision**.

### 9.2. Models and Limitations

| Solution | Strengths | Limitations |
| --- | --- | --- |
| Local cache TTL | Low latency | Revocation lag; stale `ACCEPT` possible |
| Versioned push invalidation | Fast state propagation | Lost events/network partitions need fallbacks |
| On-request authoritative lookup | Near-current state, clear audits | Higher latency and availability coupling |
| Emergency denylist | Blocks a tenant immediately on receiving nodes | Must reach every admission path |
| Strong-consistency tenant authority | Clear decision ordering | Latency/availability trade-off |
| Transactional commit-time check | Protects writes inside the same commit boundary | Does not automatically protect external distributed side effects |
| Eventually consistent multi-region replicas | Locality/throughput | Does not guarantee global immediate revocation |

### 9.3. Fail Closed Under Uncertain State

A strict policy cannot let a partitioned node accept requests indefinitely on stale `ACTIVE` state. Define cache leases / max staleness, effective revoke deadlines, regional ownership, fallbacks when the policy authority is unreachable, and mechanisms to block a tenant/route when current state cannot be verified.

If using eventual consistency, document the **window of risk** rather than claiming "instant global revocation" when unguaranteed. Payment or admin APIs may need strong authority or commit-time rechecks.

### 9.4. Tenant State and Replay State Are Distinct

The replay store atomically claims nonces; it **does not know** whether the tenant is still `ACTIVE`. The tenant policy store knows A is `REVOKED`, not whether nonce `N` was already used. Both must work accurately and be tested independently.

## 10. Delegated Principals, Grants, and Tenant Hierarchy

A principal can hold one key alongside multiple per-tenant grants. An authorization decision takes the form:

\[
\operatorname{allow}=
\operatorname{credentialValid}
\land\operatorname{tenantActive}
\land\operatorname{grantActive}
\land\operatorname{actionAuthorized}
\land\operatorname{resourceAuthorized}
\]

Meanwhile HMAC, freshness, and replay remain separate gates.

### 10.1. Global Tenant Revocation

If tenant A is `REVOKED`:

~~~text
Client A-app with key A3 -> DENY normal operations on A
Partner P with key P7, grant P->A -> DENY on A
Tenant B unrelated -> still ACTIVE
Partner P with grant P->B -> MAY continue B
~~~

A grant into A does not override a global tenant `REVOKED` state.

### 10.2. Revoking Only a Principal–Tenant Grant

~~~text
Tenant A = ACTIVE
Tenant B = ACTIVE
Principal P key P7 = ACTIVE
Grant P -> A = REVOKED
Grant P -> B = ACTIVE

P requests A -> DENY
P requests B -> MAY ALLOW if resource/action matches
Client A's own request -> MAY ALLOW if all policies pass
~~~

If an application checks `principalHasAnyGrant` and lets P access A simply because P still holds a grant on B, it has broken **tenant isolation**.

### 10.3. Parent/Child Tenant Inheritance

In an organization → workspace → project hierarchy:

~~~text
Org A: REVOKED
   Workspace A1: ACTIVE
      Project A1P: ACTIVE
~~~

If policy mandates **inherited deny**, project `A1P` must still be blocked even though its leaf state is `ACTIVE`. Test tenant moves, inherited grants, stale ancestor caches, tenant hierarchy versions, and partial delegations.

### 10.4. Shared Resources

If a document/order is shared between A and B, revoking A does not necessarily strip B's legitimate access, yet any rights derived from A must be reviewed. Ownership and cross-tenant sharing are domain policies—never inferred from key ID prefixes or client-supplied headers.

## 11. Queued Jobs, Async Workers, and Long-Lived Connections

**HTTP `202 Accepted` does not mean the business operation has committed.** A tenant can be revoked between queue insertion and worker execution:

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant API as HMAC API
    participant Q as Durable Queue
    participant T as Tenant Policy
    participant W as Worker
    participant DB as Business DB

    C->>API: POST /tenant-A/jobs with valid HMAC
    API->>T: Read tenant A ACTIVE epoch=17
    API->>Q: Enqueue trusted tenant+principal+epoch
    API-->>C: 202 Accepted
    T->>T: Revoke A epoch=18
    Q->>W: Deliver pending job
    W->>T: Recheck tenant status and epoch
    T-->>W: REVOKED epoch=18
    W->>Q: Cancel or defer by explicit policy
    W--xDB: Do not create unauthorized side effect
~~~

### 11.1. Trusted Context in Queues

A job can store:

~~~text
operationId
targetTenantId from verified resource
trustedPrincipalId from authenticated credential
authorizedAction
policyEpochAtAdmission
correlationId
validatedPayloadReference
~~~

This metadata needs protected integrity and provenance between API, queue, and worker. Never let a worker re-authorize from a caller-asserted `X-Tenant-Id` or `X-Role`, and never treat the enqueue-time HTTP HMAC tag as **permanent permission**.

### 11.2. Revalidate Before Side Effects

The worker should verify whether the tenant is `ACTIVE`, the grant/action remains valid, the epoch changed, dependent credentials/statuses were revoked, and whether a transactional commit check is required.

Not every job of a revoked tenant must be discarded: some compensation or administrative workflows must still run. Yet those must be **explicit exceptions with clear policy, approval, and auditing**.

### 11.3. Retries, Streams, and Issued Tokens

A failed job retrying minutes later may find the tenant `REVOKED`. Likewise, WebSockets, HTTP/2 streams, SSE, long-polling, or sessions authenticated prior to revocation may still be open. Define policies to close, reauthorize, or invalidate subscriptions.

If a pre-revocation HMAC request issued a bearer token or session, **revoking the tenant does not automatically invalidate them** if downstream services only check token signatures without checking tenant status. Tenant-aware validation, session revocation, or policy-epoch checks at each protected action are needed.

## 12. Nonces, Tenant Scope, and Business Idempotency

A replay key under **credential scope**:

~~~text
hmac-replay:v1:orders-api:client-a-k3:0123456789abcdef0123456789abcdef
~~~

It contains version, trusted audience, exact signed key ID, and signed nonce; it does not use caller-asserted `X-Tenant-Id` as a namespace.

### 12.1. A Revoked Tenant Cannot Be "Rescued" by a `NEW` Nonce

An attacker holding `A3`'s secret can generate a fresh timestamp and a new nonce `N2`; the nonce store returns `NEW`, yet tenant A is `REVOKED`, so the request **is still denied**. Conversely, an `ACTIVE` tenant never makes a replayed nonce valid.

### 12.2. Same Nonce Across Tenants

Under a contract where nonces are unique **per key ID**, the same nonce text `N` for `A3` and `B1` can each be claimed once initially. If one principal uses one credential for both A and B, the nonce is guarded by **credential**, preventing `N` from being reused on tenant B simply by changing the tenant path. Per-tenant nonces would require a different contract and explicit protection of the signed target tenant.

### 12.3. Aligning TTL with Freshness

With max past age `A`, future skew `F`, and safety margin `M`, a conservative bound when TTL starts at claim time:

\[
TTL_{\mathrm{nonce}} \ge A+F+M
\]

For example, `A=300s`, `F=30s`, `M=30s` → minimum TTL `360s`. Never shorten TTL to save memory while a tenant is temporarily locked; that can open a replay gap if the tenant's state changes back.

### 12.4. Business Idempotency Scoped by Trusted Tenant

Two signed requests with nonces `N1`/`N2` and the same `orderId=O42` can pass replay checks. The business layer should use a durable idempotency key scoped by tenant/principal/operation, e.g.:

~~~text
idempotencyKey = trustedTenantId + ":" + principalId + ":" + operationId
~~~

Never let tenant A's keys collide with B, and never use an arbitrary caller-supplied tenant header as a trusted scope. Idempotency never overrides tenant revocation; an uncommitted operation must still obey the active policy at commit time per the chosen contract.

## 13. Java 17: Tenant Status, Grants, and Policy Authority

To test HMAC and tenant revocation independently, model **two separate sources of trusted state**:

- Credential registry resolving key ID → secret, principal, audience, key lifecycle.
- Tenant authority resolving tenant status/epoch and `principal→tenant` grants.

The following Java 17 snippets use test data and simplified storage. Place each public enum/record/class/interface in its own Java file when integrating into a project; these examples are not a production library that has undergone specialized QA.

### 13.1. Tenant Status, Snapshot, and Revision

~~~java
public enum TenantStatusV1 {
    PROVISIONING,
    ACTIVE,
    SUSPENDED,
    REVOKED,
    DECOMMISSIONED
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;

public record TenantSnapshotV1(
        String tenantId,
        TenantStatusV1 status,
        long epoch,
        Instant stateChangedAt) {

    public TenantSnapshotV1 {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(status);
        Objects.requireNonNull(stateChangedAt);

        if (tenantId.isBlank() || epoch < 0L) {
            throw new IllegalArgumentException("Invalid tenant state");
        }
    }
}
~~~

`epoch` is a revision incremented by the **trusted tenant authority** on policy changes. Never accept a request header `X-Tenant-Epoch` to determine the current epoch. `REVOKED` typically needs protection as a **terminal/monotonic deny** per policy, never silently accepting a lower-revision stale `ACTIVE` snapshot.

### 13.2. Exact Principal + Tenant Grant

~~~java
import java.util.Objects;
import java.util.Set;

public record TenantGrantV1(
        String principalId,
        String tenantId,
        Set<String> actions,
        boolean active,
        long revision) {

    public TenantGrantV1 {
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(actions);

        if (revision < 0L) {
            throw new IllegalArgumentException("Invalid revision");
        }
        actions = Set.copyOf(actions);
    }
}
~~~

A revoked `P→A` grant does not imply `P→B` is revoked. `actions` are trusted server-side permissions, never derived from client-asserted `X-Scopes`.

### 13.3. Authority Interface and Uncertain Outcomes

~~~java
import java.util.Optional;

public interface TenantAuthorityV1 {
    /**
     * Empty only when an authoritative lookup confirms tenant absent.
     * Timeout/partition must throw, never convert to empty/ACTIVE.
     */
    Optional<TenantSnapshotV1> findTenantExact(String tenantId);

    /**
     * Exact principal + tenant grant; never wildcard/any-grant.
     */
    Optional<TenantGrantV1> findGrantExact(
            String principalId, String tenantId);
}
~~~

~~~java
public final class TenantAuthorityUnavailableV1
        extends RuntimeException {
    public TenantAuthorityUnavailableV1(String message) {
        super(message);
    }
}
~~~

In production, global tenant state and grants may reside in separate stores. Loading them independently requires a consistency/snapshot/epoch policy so an invalid mix of old and new data never yields `ALLOW`. Single-JVM test helpers **do not prove** distributed authorization consistency.

### 13.4. Trusted Principal After HMAC

~~~java
public record VerifiedHmacPrincipalV1(
        String principalId,
        String credentialKeyId,
        String credentialAudience) {}
~~~

This is a value type for **trusted internal context**, created solely by the HMAC verifier after tag/credentials and freshness pass. Never map JSON, HTTP headers, unauthenticated RPCs, or client-controlled queue messages directly into this record to bypass the verifier.

Production can make the constructor package-private, use sealed/opaque security contexts, protect internal RPCs, or issue integrity-protected internal assertions so callers cannot forge identities.

### 13.5. Policy Outcome Is Not an HMAC Result

~~~java
public enum TenantPolicyOutcomeV1 {
    ALLOW,
    TENANT_NOT_FOUND,
    TENANT_SUSPENDED,
    TENANT_REVOKED,
    TENANT_NOT_ACTIVE,
    GRANT_NOT_FOUND,
    GRANT_NOT_ALLOWED,
    AUTHORITY_UNAVAILABLE
}
~~~

~~~java
public record TenantPolicyDecisionV1(
        TenantPolicyOutcomeV1 outcome,
        String trustedTenantId,
        long allowedEpoch) {

    public boolean allowed() {
        return outcome == TenantPolicyOutcomeV1.ALLOW;
    }

    public static TenantPolicyDecisionV1 deny(
            TenantPolicyOutcomeV1 outcome) {
        return new TenantPolicyDecisionV1(outcome, null, -1L);
    }
}
~~~

The `allowedEpoch` field on `ALLOW` is the **trusted epoch** to carry to a business commit fence when required by contract. A deny response must never expose an epoch or tenant context for business execution.

## 14. Java 17: Tenant Gate Evaluates Only Trusted Identity

### 14.1. Parsing Exact Target Tenant from Signed Route

The illustrative V1 contract accepts only paths of the form:

~~~text
/v1/tenants/<tenantId>/orders
tenantId grammar: [A-Za-z0-9_-]{1,64}
~~~

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class TenantRouteV1 {
    private static final Pattern PATH = Pattern.compile(
            "/v1/tenants/([A-Za-z0-9_-]{1,64})/orders");

    private TenantRouteV1() {}

    public static String targetTenantId(String rawPath) {
        if (rawPath == null) {
            throw new IllegalArgumentException("Missing route");
        }

        Matcher matcher = PATH.matcher(rawPath);
        if (!matcher.matches()) {
            // Reject encoded slashes/dot segments/ambiguous paths.
            throw new IllegalArgumentException("Invalid tenant route");
        }
        return matcher.group(1);
    }
}
~~~

This is a **tight demo contract** and does not support arbitrary valid URIs/percent-encodings. Production requires a full canonicalization spec aligned with the router/gateway. Never apply V1 rules blindly to other endpoints as if they were universal HTTP standards.

### 14.2. `TenantPolicyGateV1`

~~~java
import java.util.Objects;
import java.util.Optional;

public final class TenantPolicyGateV1 {
    private final TenantAuthorityV1 authority;

    public TenantPolicyGateV1(TenantAuthorityV1 authority) {
        this.authority = Objects.requireNonNull(authority);
    }

    /**
     * PRECONDITION:
     * - principal was created by a trusted HMAC verification layer.
     * - rawPath is the signed route actually processed by the handler.
     * - action comes from server-side route mapping, never caller-supplied.
     */
    public TenantPolicyDecisionV1 evaluate(
            VerifiedHmacPrincipalV1 principal,
            String rawPath,
            String requiredAction) {

        if (principal == null || requiredAction == null) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.GRANT_NOT_ALLOWED);
        }

        final String targetTenant;
        try {
            targetTenant = TenantRouteV1.targetTenantId(rawPath);
        } catch (IllegalArgumentException badRoute) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.TENANT_NOT_FOUND);
        }

        final Optional<TenantSnapshotV1> tenant;
        try {
            tenant = authority.findTenantExact(targetTenant);
        } catch (TenantAuthorityUnavailableV1 unavailable) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.AUTHORITY_UNAVAILABLE);
        }

        if (tenant.isEmpty()) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.TENANT_NOT_FOUND);
        }

        TenantSnapshotV1 snapshot = tenant.get();
        if (!snapshot.tenantId().equals(targetTenant)) {
            // Defend against an incorrect/aliasing registry adapter.
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.AUTHORITY_UNAVAILABLE);
        }

        switch (snapshot.status()) {
            case REVOKED, DECOMMISSIONED -> {
                return TenantPolicyDecisionV1.deny(
                        TenantPolicyOutcomeV1.TENANT_REVOKED);
            }
            case SUSPENDED -> {
                return TenantPolicyDecisionV1.deny(
                        TenantPolicyOutcomeV1.TENANT_SUSPENDED);
            }
            case PROVISIONING -> {
                return TenantPolicyDecisionV1.deny(
                        TenantPolicyOutcomeV1.TENANT_NOT_ACTIVE);
            }
            case ACTIVE -> {
                // Continue to exact principal-tenant grant.
            }
        }

        final Optional<TenantGrantV1> foundGrant;
        try {
            foundGrant = authority.findGrantExact(
                    principal.principalId(), targetTenant);
        } catch (TenantAuthorityUnavailableV1 unavailable) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.AUTHORITY_UNAVAILABLE);
        }

        if (foundGrant.isEmpty()) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.GRANT_NOT_FOUND);
        }

        TenantGrantV1 grant = foundGrant.get();
        if (!grant.principalId().equals(principal.principalId())
                || !grant.tenantId().equals(targetTenant)
                || !grant.active()
                || !grant.actions().contains(requiredAction)) {
            return TenantPolicyDecisionV1.deny(
                    TenantPolicyOutcomeV1.GRANT_NOT_ALLOWED);
        }

        return new TenantPolicyDecisionV1(
                TenantPolicyOutcomeV1.ALLOW,
                targetTenant,
                snapshot.epoch());
    }
}
~~~

### 14.3. Properties of the Tenant Gate

- Global tenant `REVOKED` **overrides** every grant issued into that tenant.
- When `P→A` is no longer `ACTIVE`, P cannot access A even if `P→B` remains permitted.
- Key credentials are never used to infer tenant state; the tenant authority is a separate source.
- `targetTenant` is parsed from the **actual signed route**.
- An authority returning a record that fails exact ID matching is treated as a trust error, never silently accepted.
- Authority timeouts never default the tenant to `ACTIVE`.
- An `ALLOW` outcome carries a policy epoch, yet **does not by itself prove side effects remain safe if policy changes afterward**.

### 14.4. Example Using the Right Order

~~~java
// 1) Upstream: strict HTTP parsing, key lookup, MAC verification,
//    timestamp validation have ALL succeeded.
// 2) Only trusted verifier creates this principal.
VerifiedHmacPrincipalV1 principal =
        new VerifiedHmacPrincipalV1(
                "partner-P", "partner-p-k7", "orders-api");

// 3) Tenant policy is independent from HMAC success.
TenantPolicyDecisionV1 decision = tenantGate.evaluate(
        principal, "/v1/tenants/tenant-A/orders", "orders:create");

if (!decision.allowed()) {
    // Deny. Do not invoke business handler.
}

// 4) Next: atomic nonce claim; then handler authorization and
//    optional commit-time tenant epoch fencing.
~~~

This snippet illustrates a trusted internal code path; **never** let clients send a serialized `VerifiedHmacPrincipalV1` straight to `tenantGate`.

### 14.5. What Is Still Missing in This Example?

- `TenantPolicyGateV1` itself does not run the HMAC primitive, strict Base64URL tag decoding, or canonicalization; those are **verifier preconditions before the gate**.
- Timestamp freshness and replay claims are omitted here and require separate middleware.
- Object ownership, hierarchies, security groups, and delegated scopes beyond `requiredAction` are not evaluated.
- Cross-store atomic snapshots across tenant/grant stores and business writes are absent.
- mTLS / trusted context transport from the gateway is omitted.
- Authorization exceptions for privileged offboarding endpoints are omitted.

The example intentionally separates responsibilities so **policy decisions** are never mistaken for HMAC authentication.

## 15. Java 17: HMAC Verifier Must Bind the Tenant Route

For the tenant gate to be meaningful, HMAC must sign the exact route used by the tenant gate.

### 15.1. Illustrative Canonical Bytes

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class TenantHmacCanonicalV1 {
    private static final Pattern KEY =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private TenantHmacCanonicalV1() {}

    public static byte[] bytes(
            String method, String rawPath, String rawQuery,
            String host, String contentType, byte[] rawBody,
            String keyId, long timestampSeconds, String nonceHex)
            throws NoSuchAlgorithmException {

        // Validate before creating a canonical representation.
        TenantRouteV1.targetTenantId(rawPath);
        if (!"POST".equals(method)
                || !("dryRun=false".equals(rawQuery)
                     || "dryRun=true".equals(rawQuery)
                     || rawQuery == null)
                || !"orders.example.test".equals(host)
                || !"application/json".equals(contentType)
                || keyId == null || !KEY.matcher(keyId).matches()
                || nonceHex == null
                || !NONCE.matcher(nonceHex).matches()
                || timestampSeconds < 0
                || rawBody == null
                || rawBody.length > 1_048_576) {
            throw new IllegalArgumentException("Invalid canonical input");
        }

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(rawBody));

        String canonical = String.join("\n",
                "HMAC-HTTP-V1",
                method,
                rawPath,
                rawQuery == null ? "" : rawQuery,
                "audience:orders-api",
                "host:" + host,
                "content-type:" + contentType,
                "key-id:" + keyId,
                "timestamp:" + timestampSeconds,
                "nonce:" + nonceHex,
                "body-sha256:" + digest);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

Both signer and verifier use the same V1 contract. `rawPath` is the signed route understood identically by the tenant gate and business handler. Never accept a caller-supplied raw body digest instead of computing the digest server-side.

### 15.2. Full HMAC-SHA256 Tag Comparison

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256V1 {
    private HmacSha256V1() {}

    public static byte[] tag(byte[] trustedSecret, byte[] canonical)
            throws GeneralSecurityException {

        if (trustedSecret == null || trustedSecret.length == 0
                || canonical == null) {
            throw new IllegalArgumentException("Invalid HMAC input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static boolean sameTag(
            byte[] expected32, byte[] presented32) {

        return expected32 != null && expected32.length == 32
                && presented32 != null && presented32.length == 32
                && MessageDigest.isEqual(expected32, presented32);
    }
}
~~~

The server must look up **one exact key record**, validate lifecycle/audience/algorithm, strictly decode the full 32-byte Base64URL tag, construct canonical bytes from a request parsed at the proper boundary, and compare expected vs presented tags. Never try all secrets on mismatch, never let clients choose `algorithm=none`, and never create a principal before MAC verification.

### 15.3. An End-to-End Chain That Must Not Be Reordered

~~~text
Client signed request
  -> edge strict header/URI parsing
  -> exact key lookup + credential policy
  -> server canonical bytes include signed tenant path
  -> HMAC tag verify
  -> timestamp freshness
  -> trusted principal from key record
  -> tenant/grant policy gate
  -> atomic nonce admission
  -> business handler and object-level authorization
  -> commit-time tenant epoch check when required
~~~

If the backend accidentally executes a different route after HMAC (e.g., the gateway stripped a prefix not covered by the contract), the tenant gate may check A while the handler operates on B. That is a **routing/canonicalization mismatch**, which must be rejected and tested through the gateway rather than "fixing" the path to make the MAC match.

## 16. JUnit 5: Testing Tenant Revocation, Cross-Tenant Grants, and Fail-Closed

These examples use **Java 17 + JUnit Jupiter** with the types from Sections 13–15. Place each public class/enum/record in its own Java file if running them directly. They are practice materials, **not proof that STEP 4 ran builds or tests**.

### 16.1. Fake Trusted Tenant Authority

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeTenantAuthorityV1
        implements TenantAuthorityV1 {

    private final Map<String, TenantSnapshotV1> tenants =
            new ConcurrentHashMap<>();

    private final Map<String, TenantGrantV1> grants =
            new ConcurrentHashMap<>();

    private volatile boolean unavailable;

    public void putTenant(TenantSnapshotV1 tenant) {
        tenants.put(tenant.tenantId(), tenant);
    }

    public void putGrant(TenantGrantV1 grant) {
        grants.put(key(grant.principalId(), grant.tenantId()), grant);
    }

    public void setUnavailable(boolean state) {
        unavailable = state;
    }

    private static String key(String principal, String tenant) {
        // Only trusted test fixtures; production should use a
        // structured unique key / database composite key.
        return principal + "|" + tenant;
    }

    @Override
    public Optional<TenantSnapshotV1> findTenantExact(String tenantId) {
        if (unavailable) {
            throw new TenantAuthorityUnavailableV1(
                    "Test tenant store unavailable");
        }
        return Optional.ofNullable(tenants.get(tenantId));
    }

    @Override
    public Optional<TenantGrantV1> findGrantExact(
            String principalId, String tenantId) {
        if (unavailable) {
            throw new TenantAuthorityUnavailableV1(
                    "Test grant store unavailable");
        }
        return Optional.ofNullable(
                grants.get(key(principalId, tenantId)));
    }
}
~~~

This fake `ConcurrentHashMap` **does not** simulate replication, transaction isolation, hierarchies, or distributed caching. It serves solely to exercise policy decision branches over provisioned data.

### 16.2. Main Test Suite

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

public final class TenantPolicyGateV1Test {
    private static final Instant NOW =
            Instant.parse("2026-06-15T12:00:00Z");

    private FakeTenantAuthorityV1 store;
    private TenantPolicyGateV1 gate;

    private final VerifiedHmacPrincipalV1 partnerP =
            new VerifiedHmacPrincipalV1(
                    "partner-P", "partner-p-k7", "orders-api");

    private final VerifiedHmacPrincipalV1 clientA =
            new VerifiedHmacPrincipalV1(
                    "client-A", "client-a-k3", "orders-api");

    private static String path(String tenant) {
        return "/v1/tenants/" + tenant + "/orders";
    }

    private static TenantSnapshotV1 tenant(
            String id, TenantStatusV1 status, long epoch) {
        return new TenantSnapshotV1(
                id, status, epoch, NOW);
    }

    private static TenantGrantV1 grant(
            String principal, String tenant,
            boolean active, String... actions) {

        return new TenantGrantV1(
                principal, tenant, Set.of(actions), active, 5L);
    }

    @BeforeEach
    void setup() {
        store = new FakeTenantAuthorityV1();
        store.putTenant(tenant(
                "tenant-A", TenantStatusV1.ACTIVE, 17));
        store.putTenant(tenant(
                "tenant-B", TenantStatusV1.ACTIVE, 4));

        store.putGrant(grant(
                "partner-P", "tenant-A", true, "orders:create"));
        store.putGrant(grant(
                "partner-P", "tenant-B", true, "orders:create"));
        store.putGrant(grant(
                "client-A", "tenant-A", true, "orders:create"));

        gate = new TenantPolicyGateV1(store);
    }

    @Test
    void validPrincipalAndActiveTenantAreAllowed() {
        var result = gate.evaluate(
                clientA, path("tenant-A"), "orders:create");
        assertTrue(result.allowed());
        assertEquals("tenant-A", result.trustedTenantId());
        assertEquals(17L, result.allowedEpoch());
    }

    @Test
    void globalTenantRevokeDeniesOwnClientAndPartner() {
        store.putTenant(tenant(
                "tenant-A", TenantStatusV1.REVOKED, 18));

        var own = gate.evaluate(
                clientA, path("tenant-A"), "orders:create");
        var partner = gate.evaluate(
                partnerP, path("tenant-A"), "orders:create");

        assertEquals(TenantPolicyOutcomeV1.TENANT_REVOKED,
                own.outcome());
        assertEquals(TenantPolicyOutcomeV1.TENANT_REVOKED,
                partner.outcome());
        assertFalse(own.allowed());
        assertNull(own.trustedTenantId());
    }

    @Test
    void revokingTenantADoesNotRevokeTenantB() {
        store.putTenant(tenant(
                "tenant-A", TenantStatusV1.REVOKED, 18));

        assertEquals(TenantPolicyOutcomeV1.ALLOW,
                gate.evaluate(partnerP,
                        path("tenant-B"), "orders:create").outcome());
    }

    @Test
    void revokingGrantPToADoesNotRevokePToB() {
        store.putGrant(grant(
                "partner-P", "tenant-A", false, "orders:create"));

        assertEquals(TenantPolicyOutcomeV1.GRANT_NOT_ALLOWED,
                gate.evaluate(partnerP,
                        path("tenant-A"), "orders:create").outcome());

        assertEquals(TenantPolicyOutcomeV1.ALLOW,
                gate.evaluate(partnerP,
                        path("tenant-B"), "orders:create").outcome());

        assertEquals(TenantPolicyOutcomeV1.ALLOW,
                gate.evaluate(clientA,
                        path("tenant-A"), "orders:create").outcome());
    }

    @Test
    void authenticatedPrincipalWithoutGrantCannotAccess() {
        var stranger = new VerifiedHmacPrincipalV1(
                "client-C", "client-c-k1", "orders-api");

        assertEquals(TenantPolicyOutcomeV1.GRANT_NOT_FOUND,
                gate.evaluate(stranger,
                        path("tenant-A"), "orders:create").outcome());
    }

    @Test
    void wrongActionIsRejectedDespiteExistingGrant() {
        assertEquals(TenantPolicyOutcomeV1.GRANT_NOT_ALLOWED,
                gate.evaluate(clientA,
                        path("tenant-A"), "orders:delete").outcome());
    }

    @Test
    void suspendedAndProvisioningAreNotActive() {
        store.putTenant(tenant(
                "tenant-A", TenantStatusV1.SUSPENDED, 18));
        assertEquals(TenantPolicyOutcomeV1.TENANT_SUSPENDED,
                gate.evaluate(clientA,
                        path("tenant-A"), "orders:create").outcome());

        store.putTenant(tenant(
                "tenant-A", TenantStatusV1.PROVISIONING, 19));
        assertEquals(TenantPolicyOutcomeV1.TENANT_NOT_ACTIVE,
                gate.evaluate(clientA,
                        path("tenant-A"), "orders:create").outcome());
    }

    @Test
    void unknownTenantAndMalformedPathAreRejected() {
        assertEquals(TenantPolicyOutcomeV1.TENANT_NOT_FOUND,
                gate.evaluate(clientA,
                        path("tenant-Z"), "orders:create").outcome());

        assertEquals(TenantPolicyOutcomeV1.TENANT_NOT_FOUND,
                gate.evaluate(clientA,
                        "/v1/tenants/%2e%2e/orders",
                        "orders:create").outcome());
    }

    @Test
    void authorityUnavailableFailsClosed() {
        store.setUnavailable(true);

        var result = gate.evaluate(
                clientA, path("tenant-A"), "orders:create");

        assertEquals(TenantPolicyOutcomeV1.AUTHORITY_UNAVAILABLE,
                result.outcome());
        assertFalse(result.allowed());
    }
}
~~~

### 16.3. Valid MAC Yet Tenant `REVOKED`

A test must prove two layers **produce different yet both correct outcomes**:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

public final class HmacVsTenantRevocationV1Test {
    @Test
    void validMacStillCannotAccessRevokedTenant()
            throws Exception {

        byte[] testSecret =
                "test-only-independent-hmac-secret-A"
                .getBytes(StandardCharsets.US_ASCII);

        byte[] body = "{\"orderId\":\"O42\"}"
                .getBytes(StandardCharsets.UTF_8);

        byte[] canonical = TenantHmacCanonicalV1.bytes(
                "POST",
                "/v1/tenants/tenant-A/orders",
                "dryRun=false",
                "orders.example.test",
                "application/json",
                body,
                "client-a-k3",
                1_800_000_030L,
                "0123456789abcdef0123456789abcdef");

        byte[] presented = HmacSha256V1.tag(
                testSecret, canonical);
        byte[] expected = HmacSha256V1.tag(
                testSecret, canonical);

        // HMAC primitive proves key possession over signed bytes.
        assertTrue(HmacSha256V1.sameTag(
                expected, presented));

        var store = new FakeTenantAuthorityV1();
        store.putTenant(new TenantSnapshotV1(
                "tenant-A", TenantStatusV1.REVOKED, 18L,
                Instant.parse("2026-06-15T12:00:00Z")));
        store.putGrant(new TenantGrantV1(
                "client-A", "tenant-A",
                Set.of("orders:create"), true, 5L));

        // In a real pipeline this trusted principal is created
        // only after HMAC, key status, timestamp verification.
        var principal = new VerifiedHmacPrincipalV1(
                "client-A", "client-a-k3", "orders-api");

        var result = new TenantPolicyGateV1(store).evaluate(
                principal,
                "/v1/tenants/tenant-A/orders",
                "orders:create");

        assertFalse(result.allowed());
        assertEquals(TenantPolicyOutcomeV1.TENANT_REVOKED,
                result.outcome());
    }
}
~~~

The point of the test is that **a valid MAC does not make a tenant `ACTIVE`**. This is not a full E2E test because it uses fixtures and constructs the trusted principal internally; production tests must send requests through the real gateway/verifier and verify the handler never runs.

### 16.4. Why Test Both `P→A` and `P→B`?

If you only test revoking tenant A, code could accidentally set `principal.disabled=true` and block B as well. `revokingTenantADoesNotRevokeTenantB` and `revokingGrantPToADoesNotRevokePToB` enforce **accurately scoped revocation**.

### 16.5. Strict Policy and Public Responses

The outcome enums help tests and metrics distinguish causes. Do not necessarily return `TENANT_REVOKED` directly to unauthenticated Internet callers, as that can disclose tenant existence/status. APIs should distinguish trusted callers/admins from public policy redaction.

## 17. Commit-Time Fencing and Race Testing

### 17.1. Checking Epoch Before Commit Is Necessary Yet May Be Insufficient

Example helper checking if the epoch still matches:

~~~java
public final class TenantEpochCheckV1 {
    private final TenantAuthorityV1 authority;

    public TenantEpochCheckV1(TenantAuthorityV1 authority) {
        this.authority = authority;
    }

    public boolean stillAllowed(
            String tenantId, long admittedEpoch) {

        try {
            var current = authority.findTenantExact(tenantId);

            return current.isPresent()
                    && current.get().tenantId().equals(tenantId)
                    && current.get().status() == TenantStatusV1.ACTIVE
                    && current.get().epoch() == admittedEpoch;
        } catch (TenantAuthorityUnavailableV1 bad) {
            return false;
        }
    }
}
~~~

**Warning:** an epoch check helper is **necessary but not sufficient** to promise "zero commits after revocation," because a revocation can still occur after `stillAllowed` returns and before the transaction commits. Both the check and the business write must sit inside **the same transaction/locking boundary** or an equivalent distributed fencing scheme.

### 17.2. Testing Admission vs Commit Policy

~~~text
1. Store tenant A ACTIVE epoch=17.
2. HMAC request R is valid.
3. Tenant gate ALLOW with epoch=17.
4. Pause worker before write using a barrier.
5. Revoke tenant A: status=REVOKED epoch=18.
6. Worker resumes.
7. Commit fence sees epoch mismatch or REVOKED.
8. No new business write under strict commit-time guarantee.
~~~

Use barriers/latches rather than `Thread.sleep` to coordinate the race. Unit tests on a fake authority prove only branching; integration tests must test real rollbacks and transactional guarantees. When revocation and business writes live in two different stores, also test failures between commits, retries, and external side effects.

### 17.3. An Illustrative SQL Pattern

~~~sql
-- Business transaction, on a DB supporting row locks
BEGIN;

SELECT status, epoch
FROM tenant_policy
WHERE tenant_id = :tenantId
FOR UPDATE;

-- Require status = 'ACTIVE', epoch = :admittedEpoch.
-- If not, ROLLBACK.
-- Enforce principal grants/object ownership under policy.

INSERT INTO tenant_orders(tenant_id, order_id, payload)
VALUES (:tenantId, :orderId, :payload);

COMMIT;
~~~

The revoke command must contend for the same lock:

~~~sql
BEGIN;

SELECT status, epoch
FROM tenant_policy
WHERE tenant_id = :tenantId
FOR UPDATE;

UPDATE tenant_policy
SET status = 'REVOKED', epoch = epoch + 1
WHERE tenant_id = :tenantId;

COMMIT;
~~~

This is **one pattern when tenant policy and business writes share a transactional datastore**; syntax, isolation levels, and deadlock handling depend on the DB. In microservices, you cannot simply copy the SQL above to obtain cross-service atomicity.

### 17.4. In-Flight Actions May Not Support Cancellation

If a payment was already sent to an external processor before revocation, an internal tenant epoch check afterward cannot undo that external side effect. Place checks before external calls, use idempotency/operation tracking, apply compensation/refunds per business rules, and document residual risk.

## 18. Gateways, Proxies, and Cross-Tenant Routing

A multi-tenant system typically involves:

~~~mermaid
sequenceDiagram
    participant C as HMAC client
    participant G as Edge gateway
    participant V as Verifier
    participant T as Tenant authority
    participant A as Application
    participant DB as Tenant DB

    C->>G: Signed request for Tenant A
    G->>G: Reject duplicate auth/tenant headers and bad framing
    G->>V: Trusted signed request semantics
    V->>V: Exact key lookup, canonical bytes, full HMAC
    V->>T: Tenant A status + principal-A grant
    T-->>V: ACTIVE or REVOKED with epoch
    V->>V: Timestamp freshness and nonce admission
    V->>A: Trusted principal + tenant context
    A->>A: Authorize action and object ownership
    A->>DB: Commit with tenant fence when required
~~~

### 18.1. Header Injection and Tenant Ambiguity

A client may send:

~~~http
X-Tenant-Id: tenant-A
x-tenant-id: tenant-B
~~~

HTTP field names are **case-insensitive**. If the gateway uses first-wins and the handler uses last-wins, the two layers can agree on HMAC for A while the application processes B. Reject duplicate signed/identity headers at ingress—even identical duplicate values—before a proxy merges or drops evidence.

If only a path tenant is used, **forbid `X-Tenant-Id` completely** rather than offering two sources of tenant selection. If the protocol requires both, sign both and verify **exact equality** between the signed path tenant and header claim.

### 18.2. `X-Forwarded-*` and Original URI

Fields such as `X-Original-URI`, `X-Forwarded-Host`, or `X-Authenticated-Tenant` asserted by the caller **are not trusted metadata**. The gateway must strip/overwrite them per a trusted proxy contract, and the backend must only trust context carried over mTLS / integrity-protected assertions or equivalent mechanisms.

Never use an Internet-supplied `X-Original-URI` to "repair" the canonical path when the verifier sees an HMAC mismatch; establish a fixed signing boundary and test proxy path rewrites.

### 18.3. HTTP/1.1 ↔ HTTP/2 Conversion

Check:

- HTTP field name case normalization.
- Duplicate `Authorization`, `X-Key-Id`, `X-Tenant-Id`.
- HTTP/2 pseudo-headers `:authority` and `:path`.
- Encoded slashes/dot segments and percent-encoded queries.
- Path-prefix stripping or service-mesh rewrites.
- `Content-Length`/`Transfer-Encoding`/framing ambiguity.
- Altered body bytes from proxy decompression/re-serialization.
- Host/authority mismatches against audience and server routing.

**The tenant gate must inspect the exact resource semantics executed by the business handler.** If the gateway and backend could disagree, reject instead of trying multiple normalizations.

### 18.4. Gateway Bypass or Secondary Ingress

If the public gateway already denies tenant A while an internal backend endpoint or disaster-recovery hostname still accepts A, revocation is incomplete. Test all paths: public ingress, alternate hostnames, internal ingress, service mesh, blue-green deployments, and background workers.

### 18.5. Connections and Caches

An HTTP keep-alive or HTTP/2 connection opened before revocation **does not grant permanent access**. Each new request needs current policy evaluation; long-lived streams may need reauthorization or closure after a revocation event. Previously gateway-authenticated contexts must never linger in thread-locals or mutable global caches and get applied to another tenant.

### 18.6. Tenant Context Leakage Across Threads

A Java anti-pattern:

~~~java
// WRONG: mutable global state shared by concurrent requests.
static String currentTenant = "tenant-A";
~~~

When requests from A and B run concurrently, B can read A's context. Tenant context must be **request-scoped**, immutable when passed to handlers, and properly cleaned up when using thread-local or reactive contexts. Context must only be created after authentication + tenant policy, never from raw headers.

## 19. Tenant Revocation Operations Runbook

A clear runbook separates roles:

- **Requesting authority:** party authorized to request revocation.
- **Approver/incident commander:** decides scope and urgency.
- **Control-plane operator:** executes the tenant policy transition.
- **Application/data owner:** decides handling of in-flight jobs, data retention, and compensation.
- **Security/audit:** preserves evidence, monitors, and checks for bypasses.

### 19.1. Phase 1 — Scope and Decision

1. Confirm the exact tenant ID in the trusted tenant registry.
2. Distinguish full tenant revocation, temporary suspension, revoking one grant, or revoking a specific credential.
3. Identify parent/child tenants, shared resources, and delegated principals.
4. Inventory normal business routes, API gateways, services, queues, workers, sessions, and external integrations.
5. Select **admission-time** or **commit-time** guarantees based on risk level.
6. Confirm any exception endpoints have separate approval; never rely on self-asserted "admin headers."
7. Record correlation/incident ID, actor, reason code, expected scope, and timestamp.

### 19.2. Phase 2 — Control-Plane Revocation

1. Record the transition from `ACTIVE`/`SUSPENDED` to `REVOKED` with a new epoch/revision.
2. Persist a trusted state-change audit rather than merely flipping a cache flag.
3. Emit invalidation/revocation events carrying the revision to block stale overwrites.
4. If immediate containment is required, block gateway/backend/commit paths via trusted authority.
5. Per policy, revoke tenant-scoped tokens/sessions and disable relevant background jobs and grants; never revoke tenant B's credentials solely because of a shared principal.
6. Never revert `REVOKED` back to `ACTIVE` on a rollout error; require a formal approval/re-onboarding workflow.

### 19.3. Phase 3 — Verification of Enforcement

1. Sign a test request for tenant A using a **valid credential**; confirm HMAC passes while tenant policy returns `DENY`.
2. Verify across gateways, backends, secondary ingress, nodes, regions, and supported HTTP versions.
3. Send a request for tenant B using a principal holding a B grant and confirm B **is unaffected**.
4. Revoke only grant `P→A`; verify `P→B` remains valid.
5. Inspect pending queues/workers, streams, and in-flight operations against the guarantee.
6. Observe cache epochs, replica lag, authority outages, and old-policy admissions.
7. Inspect logs/metrics to establish **`effectiveRejectTime`** across the topology.

### 19.4. Phase 4 — Business, Data, and Auditing

1. List operations admitted before the revocation mark yet completed afterward.
2. Reconcile durable transaction records, outboxes, queue retries, idempotency stores, and external side effects.
3. Apply separate data retention/offboarding rules rather than arbitrarily deleting databases upon lock.
4. Execute compensation/notifications per policy for unintended effects.
5. Finalize the audit: actor, approval, old/new state, epoch, propagation deadline, exceptions, and uncertainties.
6. Add regression tests for the discovered root cause.

### 19.5. Recommended Canary/Drill Scenarios

Before executing production revocations, practice with test tenants and test keys to validate the pipeline. Never trigger real financial effects or delete real data during drills unless explicitly scoped and approved.

One useful drill is **pausing a worker before commit**, triggering revocation, and resuming to confirm the commit fence; another is intentionally disconnecting a verifier from the tenant authority to confirm fail-closed behavior.

## 20. Tenant Revocation Test Matrix

### 20.1. Credentials, HMAC, and Tenant Binding

| Test | Scenario | Expectation |
| --- | --- | --- |
| Valid HMAC, A `ACTIVE` | Principal holds grant for A | Passes tenant gate |
| Valid HMAC, A `REVOKED` | Same key, fresh nonce | Deny A |
| Valid HMAC, A `SUSPENDED` | Same key | Deny normal operations |
| Valid HMAC, A `PROVISIONING` | Not yet activated | Deny |
| Valid HMAC, A `DECOMMISSIONED` | Data offboarding | Deny normal operations |
| Invalid HMAC, A `ACTIVE` | Tampered tag | Reject before policy principal |
| Key `REVOKED`, A `ACTIVE` | MAC computes cleanly with old secret | Reject credential |
| Key A3 `ACTIVE`, tenant A `REVOKED` | Independent statuses | Deny tenant |
| Timestamp predates `revokedAt`, request arrives later | Signed timestamp fresh | Deny tenant |
| Nonce `NEW`, tenant `REVOKED` | Replay gate may see `NEW` | Zero business effect |
| Nonce `REPLAY`, tenant `ACTIVE` | Valid MAC, yet nonce already used | Reject replay |
| Malformed Key ID grammar | Unicode/CRLF/leading space | Reject before lookup |
| Duplicate `Authorization`/Key-ID | Differing header name casing | Reject HTTP ambiguity |
| Signed path A altered to B | Old tag kept | MAC mismatch |
| Path tenant A, signed header tenant B | Two conflicting sources | Reject mismatch |
| Body target tenant altered | Body digest signed | MAC mismatch or request rejected |
| Wrong audience | Orders key calling payments | Reject |
| Client asserts `X-Role: admin` | No trusted grant | Deny |

### 20.2. Grants, Tenant Scope, and Hierarchy

| Test | Scenario | Expectation |
| --- | --- | --- |
| P holds A and B grants; A revoked | P accesses A | Deny A |
| P holds A and B grants; A revoked | P accesses B | May allow B |
| `P→A` revoked, tenant A `ACTIVE` | P accesses A | Deny P |
| `P→A` revoked, tenant A `ACTIVE` | Client A accesses A | May allow |
| P holds only `orders:read` | Attempts `orders:create` | Deny action |
| P holds create on tenant A | Object owned by B | Deny object |
| Ancestor A `REVOKED`, child `ACTIVE` | Inherited deny policy | Deny child |
| Unrelated tenant B | Global revoke on A | B unaffected |
| Trusted administrative operation | A `REVOKED` | Allowed only via separate privileged policy |
| Unknown tenant A | Caller guesses ID | Deny; avoid tenant enumeration |

### 20.3. Distributed Consistency and Races

| Test | Failure Mode | Expectation |
| --- | --- | --- |
| Cache A `ACTIVE` v17, revoke v18 | Stale refresh arrives later | Must not overwrite v18 |
| Gateway G1 sees revoke, G2 does not yet | Propagation lag | Meets guarantee; alerts if exceeded |
| Region B partitioned | Authority unverifiable | Strict fail-closed |
| Tenant authority timeout | Current state unknown | Deny |
| Grant store timeout | Permissions unknown | Deny |
| Registry timeout | Credential unverifiable | Reject |
| Nonce store timeout | Admission uncertain | Reject |
| HTTP keep-alive request after revoke | Same connection | Deny |
| WebSocket stream after revoke | Open subscription | Close/reauthorize per policy |
| Request admitted before revoke | Commits after revoke | Matches admission/commit guarantee |
| Strict commit-time policy | Epoch changes `17→18` before commit | Abort business write |
| DB and payment processor in separate transactions | External side effect in-flight | Never claim atomicity if absent |
| Queued job after revoke | Enqueued before revoke | Worker rechecks policy |
| Outbox retry after revoke | Delayed publish | Follows explicit business policy |
| Replica failover with old snapshot | `REVOKED` state disappears | Test fencing / durable authority |
| Direct backend access | Gateway already denies | No policy bypass |

### 20.4. Operational and Auditing

| Test | Scenario | Expectation |
| --- | --- | --- |
| Global revoke A | P/B still hold valid rights | Never mistakenly revoke B |
| Revoke single grant | Exact principal–tenant | Never alter global tenant state |
| Unknown tenant flood | Many raw IDs | Bounded metrics/cardinality |
| Logs | HMAC secrets / expected tags | Never log raw values |
| Admin revoke audit | Status and epoch change | Captures actor/time/reason/approval |
| Cancellation | In-flight jobs | Recorded outcome and business reconciliation |
| Deployment rollback | Old cache/policy version | Never resurrects `REVOKED` |
| Emergency override | Admin privileged route | Separate approval, auditing, and least privilege |
| Incident tabletop | Multi-node stale `ACTIVE` | Verify enforcement across all admission paths |

## 21. Common Implementation Mistakes

### 21.1. "If the HMAC Is Valid, the Tenant Must Still Be Permitted"

No. HMAC only protects signed bytes and proves the signer used the corresponding shared secret. Tenant status and grants are **dynamic server-side trusted state**; an `ACTIVE` key cannot pull a `REVOKED` tenant back to `ACTIVE`.

### 21.2. "Revoking Key A3 Revokes Tenant A"

Tenant A may have multiple keys (`A3`/`A4`), and partner P may hold a grant to A. If the goal is global tenant revocation, block **the tenant scope** across all principals, credentials, and admission paths. Key revocation is a distinct operation.

### 21.3. "Revoking Tenant A Disables Every Principal That Ever Held a Grant to A"

A principal P may still hold valid grants to B. Revoking A must not strip P's permissions on B outside approved scope.

### 21.4. "Writing `REVOKED` in the Database Is Enough"

Gateways, verifiers, workers, replicas, and tenant caches may still see `ACTIVE`. Test propagation, failover, stale snapshots, and the actual consistency guarantee.

### 21.5. "A Client-Signed Timestamp Before `revokedAt` Should Still Be Processed"

A client holding the secret can backdate timestamps inside the freshness window. A signed timestamp is not a trusted server admission receipt.

### 21.6. "Checking Status Before the Handler Guarantees Zero Post-Revoke Commits"

A race exists between status checks and side effects. Commit-time guarantees require transactional locks/fencing/consistency at the write boundary, not just an early boolean check.

### 21.7. "The Epoch Was Passed in the Queue, So the Worker Can Skip Rechecking"

The admission-time epoch shows only **previously observed state**. Workers must recheck current status/epoch per policy, especially when jobs incur queuing delay.

### 21.8. "Higher Cache Revisions Automatically Solve Network Partitions"

Revision fencing blocks stale overwrites once a node has seen the newer revision, yet a partitioned node may never have learned about the revocation. Leases, authority checks, fail-closed rules, and published SLAs are required.

### 21.9. "Tenant ID in `X-Role`/`X-Tenant-Id` Grants Authority Because It Was Signed"

HMAC proves the caller asserted that value, not that the server granted access. The target tenant must match the signed resource route, and grants must come from trusted policy.

### 21.10. "Only Check the Leaf Tenant in a Hierarchy"

If the parent is `REVOKED` under an inherited-deny policy, an `ACTIVE` child is still insufficient. Check relevant ancestor statuses within a trusted authority/epoch.

### 21.11. "Revoking a Tenant Means Immediately Deleting Its Data"

Access revocation and data retention/deletion/offboarding are separate. Data deletion needs its own policies and approvals; audits or controlled exports may still be required.

### 21.12. "A `NEW` Nonce Proves the Request Is Allowed"

A nonce shows only that the request has not been claimed previously in the defined namespace. A `REVOKED` tenant must still be denied.

### 21.13. "Because the Key Is Still `ACTIVE`, Enqueued Background Jobs Remain Valid"

Policy can change before the worker runs. Revalidating tenant/grant and commit policies is mandatory when required by contract.

### 21.14. "Because the Gateway Rejects Tenant A, the Backend Needs No Policy"

Secondary ingress, direct backend routes, stale gateways, or forged trusted contexts can exist. The backend must protect its boundary and enforce corresponding tenant-aware authorization.

### 21.15. "Admins Can Bypass All Authorization via `X-Admin: true`"

A caller-supplied header carries zero authority. Administrative exceptions require trusted principals, separate permissions, auditing, and approvals.

### 21.16. "Keep the Entire Request in Logs for Easier Investigation"

That can expose HMAC tags, secrets, raw bodies, and tenant data. Log per policy, redact sensitive fields, and rely on correlation IDs.

### 21.17. "When the Tenant Store Fails, Keep Serving Cached `ACTIVE` Forever to Avoid Downtime"

That fails open when tenant activity cannot be confirmed. High-risk APIs need fail-closed behavior or an explicitly accepted bounded-staleness contract.

### 21.18. "Idempotency Solves Tenant Revocation"

Idempotency stops duplicate operations for one operation ID, not brand-new unauthorized operations or enqueued jobs running post-revocation in violation of policy.

## 22. Practice Exercises

### Exercise 1 — Global Tenant Revocation vs Key Revocation

Create tenant A with client keys `k2`/`k3` and partner P holding grant `P→A`. When revoking only `k2`, identify which requests remain valid. Next, revoke tenant A globally and verify all normal business requests to A are denied even though `k3`/`P7` still produce valid MACs.

### Exercise 2 — Revoke Grant `P→A` While Preserving `P→B`

Using `TenantPolicyGateV1` and the fake authority, give principal P grants to A and B. Revoke only `P→A`; assert `P→A` returns `DENY` while `P→B` can still `ALLOW` when B is `ACTIVE`, and client A's own grant on A is unaffected.

### Exercise 3 — Valid HMAC Yet Tenant `REVOKED`

Build raw body, canonical bytes, and full 32-byte HMAC with a test secret. Verify `HmacSha256V1.sameTag` returns true while the gate returns `TENANT_REVOKED`. Explain why this is not an HMAC failure.

### Exercise 4 — Backdating Timestamps to Bypass Revocation

Set `serverNow=T` and `tenant.revokedAt=T-10s`. Have a client holding the secret sign a request with `signedTimestamp=T-20s` (still inside the freshness window). Verify the test denies the tenant despite the pre-revocation timestamp.

### Exercise 5 — Commit-Time Fence

Let R pass the tenant gate at epoch 17; hold the worker before DB write using a barrier, then revoke A to epoch 18. Resume the worker; under a strict commit-time contract the business transaction must abort. Explain why calling `TenantEpochCheckV1.stillAllowed` and writing the DB in a separate transaction is **insufficient**.

### Exercise 6 — Stale Cache Race

Loader A fetches `ACTIVE` revision 17 and pauses. An admin revokes to revision 18, and loader B writes the new snapshot. Loader A resumes; the cache must not overwrite revision 18 with 17. Also test a partitioned node that never receives the new revision and state the fail-closed policy.

### Exercise 7 — Revoked Parent Tenant

Org A owns workspace A1 and project A1P. Set the leaf `ACTIVE` while parent is `REVOKED`; under inherited-deny policy, all protected operations on the child must deny. Test moving A1 to another org via an authorized workflow.

### Exercise 8 — Queues After Revocation

Enqueue a job while tenant A is `ACTIVE` at epoch 17, then revoke to epoch 18 before the worker receives the job. The worker reads current state and cancels/defers per policy. Assert zero side effects and complete status/correlation ID auditing.

### Exercise 9 — Gateway Path/Tenant Mismatch

Send a signed request for path tenant A with `X-Tenant-Id: tenant-B`; verify edge rejects per contract. Repeat with case-variant duplicate tenant headers, HTTP/2 downgrades, and encoded slashes. Verify the handler and verifier never receive two different targets.

### Exercise 10 — Nonce and Idempotency

Set A `REVOKED` with fresh nonce `N1`; outcome must still deny. Set B `ACTIVE` and send `N1` under key B's namespace; it may pass replay if HMAC/grants pass. Send two requests with the same `orderId` and distinct nonces; business idempotency must prevent duplicates.

### Exercise 11 — Multi-Region Emergency Revocation

Region A receives `REVOKED` immediately, while B is network-partitioned with a cached `ACTIVE`. Define the desired security guarantee, test requests hitting B, and choose fail-closed / strong authority / tenant kill-switch accordingly. Never claim immediate global revocation if the architecture does not support it.

### Exercise 12 — Auditing and Business Reconciliation

Tenant A is revoked while 40 jobs are in flight: 12 committed prior to revocation, 8 timed out, and 20 remain pending. Design classification using durable operations, commit timestamps, and epochs rather than inferring success or failure from incomplete HTTP responses.

## 23. Tenant Revocation Deployment Checklist

### 23.1. Credentials and Signed Requests

- [ ] HMAC key IDs are strictly parsed, looked up exactly, and never try default or other-client secrets.
- [ ] Key status, audience, algorithm, and validity are verified before constructing a trusted principal.
- [ ] Canonical request signs exact method, URI/tenant path, signed headers, and body digest per contract.
- [ ] Key ID, timestamp, nonce, and audience are bound into signed bytes.
- [ ] Full HMAC tags are safely decoded and compared; never compare prefixes or accept truncated tags.
- [ ] HTTP edge rejects duplicate/ambiguous auth/tenant headers and malformed framing.
- [ ] Gateway, router, and backend share identical target-tenant semantics and signing boundaries.
- [ ] Client-supplied role/tenant/admin headers never become trusted authority.

### 23.2. Tenant Policy and Authorization

- [ ] Separate global tenant revocation, principal grant revocation, client revocation, and credential revocation.
- [ ] Tenant status has an explicit owner, enum/transitions/epoch, and audit trail.
- [ ] Only `ACTIVE` tenants execute normal business operations per contract.
- [ ] Global `REVOKED` denies all normal grants into that tenant.
- [ ] Grants check exact `principal + target tenant + action + resource`; never use `anyGrant`.
- [ ] Revoking A does not automatically break P's rights on B outside approved scope.
- [ ] Hierarchical parent `REVOKED` is enforced when inherited-deny policy applies.
- [ ] Administrative exceptions use trusted principals, explicit allowlists/approvals, and audits.
- [ ] Tenant state and grant state are never taken from signed client claims.
- [ ] Unavailable tenant-status or authorization stores never fail open.

### 23.3. Revocation Propagation and In-Flight Operations

- [ ] Define whether the revocation guarantee is admission-time or commit-time.
- [ ] Record effective revocation point, actor, reason, trusted timestamp, and epoch.
- [ ] Cache invalidation / version fencing prevents stale `ACTIVE` from overwriting newer `REVOKED`.
- [ ] Define propagation deadlines/SLAs and metrics across gateways, verifier nodes, and regions.
- [ ] Partitioned nodes cannot accept stale `ACTIVE` indefinitely when strict policy applies.
- [ ] Direct-backend bypass protections, secondary ingress tests, and HTTP-version tests are in place.
- [ ] Explicit policies exist for in-flight requests, background jobs, retries, streams, and sessions.
- [ ] Commit-time fencing is enforced within the transactional/consistency boundary where required.
- [ ] External side effects have idempotency/operation tracking and compensation policies.
- [ ] Revocation is never treated as data deletion; offboarding/retention have a separate workflow.

### 23.4. Replay, Monitoring, and Tests

- [ ] Timestamp/nonce are signed, with consistent freshness windows and replay TTLs.
- [ ] Nonce claims are atomic on a shared authority with an unambiguous namespace.
- [ ] Bad MACs never poison the nonce store; a `NEW` nonce never overrides `REVOKED`.
- [ ] Replay store uncertainties/outages never allow side effects by failing open.
- [ ] Business idempotency scopes by trusted tenant + principal + operation ID.
- [ ] Tests cover valid HMAC + revoked tenant, `A/B` grant revocation, ancestor deny, and async workers.
- [ ] Tests cover admission-vs-revoke-vs-commit races, failovers, and stale-cache epochs.
- [ ] Tests cover registry/tenant-authority outages and gateway tenant mismatches.
- [ ] Metrics separate key failures, tenant revocations, grant denials, stale caches, replays, and commit aborts.
- [ ] Logs/traces redact shared secrets, raw signatures, and sensitive signed requests; limit key/tenant enumeration.
- [ ] Incident runbooks verify revocation takes effect across **all admission paths**, not just the DB.

## 24. Self-Check Questions

1. **What is tenant revocation?** Revoking the ability to use or access a tenant under trusted policy, not merely rotating an HMAC secret.
2. **Why can a request with a valid HMAC tag still be denied?** The tenant may be `REVOKED`, or the principal may lack grant/resource permissions.
3. **How does key revocation differ from tenant revocation?** Key revocation blocks a credential; tenant revocation blocks normal operations on the tenant across all credentials and principals.
4. **Does revoking `P→A` revoke `P→B`?** No, if only the A grant was revoked.
5. **What if tenant A is revoked while key `A3` is still `ACTIVE`?** The key may be cryptographically valid, yet the tenant gate must deny A.
6. **Does a signed timestamp predating `revokedAt` prove the request arrived before revocation?** No; a client with the secret can backdate timestamps.
7. **Does a `NEW` nonce allow a revoked tenant?** No; nonce checks and tenant authorization are independent gates.
8. **Why sign the target tenant path?** So signer, verifier, and handler never act on a different tenant's resource than what was signed.
9. **Does a signed client-supplied `X-Tenant-Id` become authorization?** No; a signed claim does not replace trusted policy.
10. **Does global revocation of A override an `ACTIVE` `P→A` grant?** Yes, under normal business policy.
11. **What if the tenant is `ACTIVE` and grant `P→A` is `REVOKED`?** Deny P on A.
12. **Does admission-time revocation stop all post-revocation commits?** Not necessarily; in-flight requests may still finish.
13. **What does a commit-time guarantee require?** Checking status/epoch within a transactional/fencing boundary covering the side effects.
14. **Is comparing the epoch by reading first and writing later enough?** No; that leaves a TOCTOU race.
15. **Does a higher cache version solve network partitions?** No; a node that has not seen the new revision can remain stale.
16. **During a tenant store outage, can a sensitive API keep using a cached `ACTIVE` state forever?** Not when strict revocation policy requires failing closed.
17. **Why must queue workers revalidate the tenant?** Policy can change after the job is enqueued.
18. **Can a WebSocket authenticated before revocation stay open indefinitely?** Not by default; policy should reauthorize or close it.
19. **If a parent is `REVOKED` and a child is `ACTIVE`, is access allowed?** No, when policy mandates inherited deny.
20. **Does revoking a tenant mean deleting tenant data?** No; data retention/offboarding is a separate workflow.
21. **Why does idempotency not replace tenant revocation?** It only stops duplicate operations per key, not new unauthorized operations.
22. **Is a valid HMAC enough permission to modify another tenant's object?** No; object-level authorization must be checked separately.
23. **If revocation is written in the DB while an old gateway still accepts requests, is revocation complete?** Not under a strict global guarantee.
24. **How do you measure revocation enforcement?** Trusted epochs/statuses, propagation metrics, and E2E tests across all admission paths.
25. **Must you test tenant B after revoking A?** Yes, to verify you did not revoke out of scope.

## 25. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Symmetric MAC foundations; limitations of HMAC regarding authorization and tenant status.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Known-answer tests for the HMAC primitive.
- **RFC 9110 — HTTP Semantics.** Request methods, HTTP fields, authentication, and status semantics.
- **RFC 9112 / RFC 9113 — HTTP/1.1 / HTTP/2.** Header parsing, framing, and proxy/gateway conversions.
- **RFC 3986 — URI Generic Syntax.** Paths, queries, and percent-encoding affecting target tenant binding.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management.** Key lifecycles, scopes, and revocation.
- **NIST SP 800-61 — Incident handling guidance.** Analysis, containment, and recovery for access incidents.
- **OWASP API Security guidance.** Broken Object Level Authorization, authentication, and multi-tenant resource access.
- **OWASP Authorization Cheat Sheet.** Least privilege, deny-by-default, and revalidation of access rights.
- **OWASP Secrets Management Cheat Sheet.** Credential isolation, secret storage, key rotation, and auditing.
- **Java SE 17 — `javax.crypto.Mac`, `MessageDigest.isEqual`, `Instant`, `Clock`, `Pattern`.** APIs used in the examples.
- **JUnit Jupiter User Guide.** Boundary, negative, mutation, and integration tests for policy.
- **Transactional locking, isolation, and row versioning mechanisms of the deployed DB.** Must be verified against specific DB documentation when implementing commit-time fencing.

**Conclusion:** **Tenant revocation is a dynamic policy decision at the tenant level**, not an outcome of the HMAC calculation. A valid credential can sign a new request with a matching tag, timestamp, and nonce, yet **must still be denied if the tenant is `REVOKED` or the grant/action/resource is no longer permitted**. The system requires binding the target tenant into the canonical request, exact key lookups, trusted tenant/grant authorities, distributed cache consistency, fail-closed handling, and explicit rules for in-flight and queued operations. In particular, distinguish **blocking new admissions** from **preventing post-revocation commits**; stronger guarantees must be enforced at the proper transaction/fencing boundary and verified across gateways, nodes, regions, and business side effects.
