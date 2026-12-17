# Identifying Boundaries in a System

## 1. What Is a Boundary and Why Identify It Before Designing Controls?

A **trust boundary** is where data, requests, or execution authority pass from **a domain with one set of trust assumptions to a domain with different trust assumptions**. When a flow crosses a boundary, things assumed true on the source side **are not automatically true** on the target side: identity may be unverified, objects may be out of scope, content may have been modified, data may not be permitted in the receiving zone, or a workload may hold stronger privileges than the requester.

For example, a browser sends a request to view an order to the backend. The browser is user-controlled, so the backend must not trust `tenant_id`, `role`, or `order_id` fields merely because they appear in the request. The system must verify **who is calling**, **what they are permitted to do**, **with which order**, and only then return data. Even when the gateway authenticates the token, the Orders Service still needs to determine permissions on the specific order at the business boundary.

In practice, a boundary does not necessarily align with a **firewall** or a **line drawn between two microservices**. A boundary can appear within the same process when less-trusted code calls a high-privilege function, between two tenants stored in the same database, between a queue's producer and consumer, between production and analytics, or between an application account and a key management system.

The lesson **"Identifying Boundaries in a System"** belongs to the **Trust boundaries** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. The module's goal is to apply **least privilege**, **secure defaults**, **defense in depth**, and **fail secure**, identify trust boundaries, reduce attack surfaces, and evaluate architectural decisions before deployment.

By the end of this lesson, you will be able to:

1. Distinguish **components, data flows, trust zones, boundaries, and control enforcement points**.
2. Mark boundaries on system diagrams based on **identity, privileges, data sources, tenants, sensitivity levels, ownership, and operational mechanisms**, not solely on networking.
3. Build an inventory table for each boundary-crossing flow covering actor, asset, action, assumptions, controls, blocking points, and failure scenarios.
4. Spot commonly overlooked boundaries in queues, jobs, caches, databases, storage, admin interfaces, pipelines, third parties, and fallback paths.
5. Translate boundaries into **security invariants**, negative tests, failure tests, and evidence-backed architectural decisions.

## 2. Five Concepts to Keep Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Component** | A processing/storage element or principal in the architecture | Browser, Gateway, Orders API, DB, Worker |
| **Data flow** | Data or commands transmitted between components, with direction and purpose | Browser sends request, worker reads event, API issues payment command |
| **Trust zone/domain** | A domain within which trust assumptions and mechanisms are defined | Client device, production services, admin zone, tenant A |
| **Trust boundary** | The intersection between domains with different trust levels/rules | Internet → Gateway; service → DB; tenant A → B's data |
| **Security control / PEP** | A mechanism that detects, restricts, or blocks unauthorized actions; PEP is where access decisions are enforced | Token checks, resource authz, IAM, DB grants, KMS policy |

**A boundary is where assumptions must be verified; a control is the measure enforcing rules.** A boundary line may have multiple controls, or it may currently be **missing controls**—which is precisely why it must be identified. Never mark "has Gateway" and conclude all downstream boundaries are safe.

### Three quick questions to spot a boundary

1. **Who controls the data or code on the source side?** End user, internal workload, vendor, operator, or an unauthenticated component?
2. **What is the target side trusting?** Identity, tenant claims, integrity, transaction state, data freshness, or permission to execute an action?
3. **What changes upon crossing?** Accountability, execution privilege, asset type, sensitivity level, environment, authentication mechanism, or ability to cause impact?

If any of the three questions reveals an assumption that cannot prove itself, mark a boundary on the diagram and analyze it.

### Boundaries are not geographic landmarks

The same internal subnet can host workloads from different teams or two different tenants. Two microservices sharing a single broad-privilege DB account may have an **architectural line on a diagram**, yet **weak actual privilege enforcement boundaries**. Conversely, two components in the same process still have a boundary when an untrusted plugin is given a narrow capability to invoke a privileged operation.

**Trust levels are relative and operation-dependent.** A service trusted to send emails is not necessarily trusted to read payment data. An operator allowed to restart a service does not necessarily have permission to view customer records. Do not classify an entire system with a single "trusted/internal" label.

## 3. Dimensions That Help Locate Trust Boundaries

Every flow should be inspected across multiple dimensions, because a boundary can exist even when the network path does not change.

| Analysis dimension | Example boundary | Checks typically required |
| --- | --- | --- |
| **Source of control** | Browser or mobile client → backend | Validation, source authentication, parameter anti-tampering |
| **Identity/delegation** | Gateway → business service | Workload identity, delegated identity, subject–action–resource rights |
| **Execution privilege** | Read-only API → write/delete executor | PEP before side effects, separation of duties |
| **Tenant or data owner** | Request A → B's object on shared DB | Tenant isolation, resource authorization, DB grants |
| **Sensitivity level** | Public info → PII/secret vault | Data minimization, field authorization, key usage |
| **Environment** | Development/CI → production | Identity, approvals, secrets, and deployment permissions |
| **Owner/partner** | Internal system → payment provider | Service authentication, request/response checks, data contracts |
| **Temporal aspect** | API enqueue → delayed worker execution | Provenance, still-valid permissions, state/version, idempotency |
| **Storage type** | DB → cache/search/index/backup | Separate ACLs, scoping, retention, encryption, no derived leakage |
| **Control plane** | Operator → IAM/policy/network/KMS | Least privilege, approval, audit, anti-tampering of controls |
| **Reachability** | Public URL → object storage/CDN | Bounded capabilities, object policies, revocation or auth proxy |
| **Availability** | Tenant A → worker pool shared with B | Quotas, fairness, resource isolation, noisy-neighbor protection |

A good **boundary inventory** records both *source → target* and *asset/action*. "Gateway → Orders API" is insufficient: **reading orders**, **issuing refunds**, and **exporting data** have different scopes, side effects, and permission requirements.

### Where risk rises above the current level

Pay special attention to places where privileges or sensitivity **increase**:

- From a user request to a service holding DB credentials broader than the user's permissions.
- From a JSON event to a worker able to update order states or issue payment commands.
- From checked API output to a forwardable file download URL.
- From an ordinary service to a secret manager, signing service, or policy admin.
- From a production process with masked logs to a debug system storing raw requests.

Boundaries here help detect **confused deputies**: high-privilege components steered by low-privilege callers into performing tasks beyond the caller's authority.

## 4. Building a Data Flow Diagram (DFD) with Trust Boundaries

A **Data Flow Diagram** depicts *external entities*, *processes*, *data stores*, and *data flows*. When used for security reviews, add **trust zones**, **boundary IDs**, and **control evidence**. Diagrams should reflect both normal paths and auxiliary paths: admin, background, file export, webhooks, direct DB, and failover paths.

Example of a multi-tenant orders platform:

~~~mermaid
flowchart LR
    subgraph Z0["Z0 - External / client devices"]
        WEB[Browser / Mobile]
        PARTNER[Payment provider]
    end
    subgraph Z1["Z1 - Edge"]
        GW[API Gateway]
        WH[Webhook Receiver]
    end
    subgraph Z2["Z2 - Application workloads"]
        ORD[Orders Service / PEP]
        JOB[Reporting Worker]
        QUEUE[(Queue)]
    end
    subgraph Z3["Z3 - Protected data"]
        DB[(Orders DB)]
        OBJ[(Private report storage)]
        KEY[Secret / Key Manager]
    end
    subgraph Z4["Z4 - Operations"]
        OPS[Operator / CI-CD]
    end
    WEB -->|B1: auth request| GW
    GW -->|B2: delegated identity| ORD
    PARTNER -->|B3: signed event| WH
    WH -->|B4: enqueue| QUEUE
    ORD -->|B5: enqueue work| QUEUE
    QUEUE -->|B6: consume| JOB
    ORD -->|B7: SQL| DB
    JOB -->|B8: report reads| DB
    JOB -->|B9: write file| OBJ
    WEB -.->|B10: file download| OBJ
    ORD -->|B11: secret access| KEY
    OPS -->|B12: privileged changes| DB
    OPS -->|B13: policy and keys| KEY
~~~

**Labels B1–B13 are purely example identifiers.** In a real system, verify whether each flow exists, whether other sources exist, and whether a single node exposes multiple interfaces carrying different privileges. The dashed line B10 highlights that file download URLs may go **directly** to storage without returning through the Gateway.

### Why draw data stores and administrative channels too?

If a team only draws User → Gateway → API → DB, they may miss:

- Workers reading the same DB without passing through the API PEP.
- Webhooks carrying data from untrusted partners onto an internal broker.
- Exported report files having separate shareable URLs.
- CI/CD or operators having privileges to modify KMS/IAM that normal users lack.
- Backups/search/logs holding copies of customer data under different read policies.

Not every arrow requires an online PDP query; **each boundary must have an explanation of appropriate controls** and how to prove they protect the actions passing through.

## 5. First Practical Step: Listing Assets, Actors, and Entry Points

Before drawing boundaries, identify **what is worth protecting** and **who can get near it**.

### Asset inventory

| Asset | Sensitivity or impact | Actions to protect |
| --- | --- | --- |
| Multi-tenant orders | Contains PII, transactions, financial state | Read, update, cancel, export |
| Refund commands | Changes money and third-party state | Authorize, approve, execute, retry |
| Contact information | Personal data | Read, use-for-notification, export |
| Report files | May aggregate many people's data | Create, list, share, download, delete |
| Access tokens, API keys, signing keys | Can impersonate principals | Issue, rotate, use, revoke |
| IAM/policy/network configs | Can disable other guardrails | Edit, approve, deploy |
| DB snapshots and backups | May contain multi-tenant data | Create, read, restore, delete |
| Logs and analytics | May contain derived metadata/PII | Query, export, retain, purge |

### Actor inventory

Do not just write "user":

- Customer A, customer B, support staff, refund approvers.
- Unauthenticated browser/mobile clients or expired sessions.
- Order, Reporting, Notification, Payment Adapter workloads.
- Queue producers/consumers and webhook senders.
- Operators, DBAs, backup operators, CI/CD bots.
- Payment partners, integrated SaaS systems.
- Assumed attackers controlling a client, credential, or workload.

### Entry point inventory

Includes public methods/routes, legacy API versions, websocket subscriptions, internal listeners, queue topics, crons, DB roles, object storage URLs, admin APIs, debug endpoints, webhook receivers, feature flags, CLI tools, and migration pipelines. For each entry point, specify **which sources can reach it**, not merely "internal."

## 6. Reading Boundaries by Flow Rather Than Static Diagrams

For each arrow in the DFD, apply these questions:

1. **To what extent is the source actually trusted?** Browsers are user-controlled; webhooks may be authentic yet carry semantically unverified payloads; queues may hold stale/duplicate messages.
2. **What action will the target perform?** Only read public content, write to database, grant permissions, export files, or issue financial commands?
3. **Which attributes must be re-verified?** Token, workload identity, delegated user, tenant, owner, object state, signature, quota, policy version?
4. **What happens if the input is forged or altered?** Return wrong records, cross tenants, call wrong keys, trigger side effects, or starve other tenants?
5. **Where do controls live and can they be bypassed?** Gateway, service PEP, DB grants, queue ACLs, storage IAM, KMS, policy engine?
6. **Failure cases and temporal changes?** PDP timeouts, missing keys, revoked permissions, changed object owner, retries, or deleted objects?
7. **Will outgoing data remain subject to original policies?** Cached responses, directly downloaded reports, raw events stored in DLQs, or restored snapshots?

### Boundary table template

| ID | Source → Target | Data/action | What must not be assumed | Required controls |
| --- | --- | --- | --- | --- |
| B1 | Browser → Gateway | Token, order ID, requested tenant | Client-declared role/tenant | Validate token, anti-tampering, rate limits |
| B2 | Gateway → Orders | Actor + action on order | "Logged in means allowed to do everything" | Verify workload/delegation and resource authz |
| B3 | Partner → Webhook | Payment event | Event is real, fresh, matches transaction | Verify source/signature, replay, order mapping |
| B4 | Webhook → Queue | Event queued for later execution | Producer is allowed to affect any tenant | Queue ACL, schema, provenance, idempotency |
| B6 | Queue → Worker | Async job | Approval at enqueue remains valid forever | Execution authority, resource state, version |
| B7 | Service → DB | SQL read/write | Credential may read every schema | Least-privilege DB grants, tenant scope |
| B9 | Worker → Storage | Create report | Object path/ACL are inherently safe | Private-by-default, scope, expiry, owner |
| B10 | Client → Storage | Download report | Having URL means permanent permission | Capability/proxy, appropriate lifetime and revocation |
| B13 | Operator → KMS | Use/modify keys | Service operator has access to all keys | Separate admin/use key grants, approval, audit |

**Key analytical point:** A single flow may cross **multiple boundaries simultaneously**. For example, export: user→API (identity), API→worker (time/delegation), worker→DB (tenant/credentials), worker→object storage (distribution path), client→storage (download authority). Collapsing this into "authenticated when clicking Export" obscures downstream boundaries.

## 7. Analyzing Threats Right at the Boundary Crossing

After identifying boundaries, ask **what can go wrong when data/authority crosses**. **STRIDE** can serve as a prompting framework, not an exhaustive proof list:

| STRIDE category | Boundary question | Example in orders system |
| --- | --- | --- |
| **Spoofing** | Who can claim to be another user/workload? | Caller sends `role=admin` header, wrong-audience token |
| **Tampering** | Can payloads, queue events, or state be altered? | Refund event alters amount/order_id |
| **Repudiation** | Can we determine who requested, approved, and executed? | Export job omits actor and approval |
| **Information disclosure** | Can data leave to insufficiently privileged places? | Cache B receives A's result, public report URL |
| **Denial of service** | Can one party exhaust shared resources? | Tenant A sends massive job volume, B times out |
| **Elevation of privilege** | Does the target hold higher privileges than the source and can it be steered? | Export worker uses DB superuser on self-declared tenant |

Do not assume every boundary needs testing across all six categories with equal priority. Analyze based on the **threat model**, asset sensitivity, and actions. However, if a boundary is not examined under any threat category, explain why it is out of scope for the current review.

### One boundary can hold multiple distinct assumptions

**Gateway → Orders Service** may simultaneously require:

- Verifying this is truly the Gateway or an authorized workload, not any host in the subnet.
- Verifying who the represented end user is, and that tokens/claims are unforged and valid.
- Checking roles **and** permissions on the specific order, plus tenant/assignment.
- Limiting rates, request sizes, and parse errors.
- Never trusting `internal=true` fields sent by clients or other services.
- Never letting the Gateway/Service auto-grant permissions on PDP timeout.

**A trust boundary is not an absolute "trust/distrust" line.** Instead of labeling all of zone Z2 as "trusted," record **which attributes are trusted under what conditions**. A service may be trusted as a source of order state information, yet not trusted with permission to modify IAM policies.

## 8. Identifying Boundaries Through Identity, Permissions, and Delegation Chains

Multi-tier systems often involve **two or more identities** in a single request:

1. **Caller identity:** The workload or client directly opening a connection to the target component.
2. **Delegated subject:** The user or business workflow on whose behalf the request acts.
3. **Executor identity:** The service role performing the actual side effect, such as DB/KMS/payment credentials.

For example, the Orders API calls the Payment Adapter. The Payment Adapter must know **Orders Service is allowed to call this endpoint**; simultaneously, it must verify **which order to refund, which tenant it belongs to, and who/what approval authorized it**, rather than using its own credentials to fulfill arbitrary requests.

### Identity comparison table

| Identity | Who controls or issues it? | Where is it usually checked? | What must not be inferred |
| --- | --- | --- | --- |
| End user | IdP/session or user identity mechanism | Gateway and business services per design | Logged in grants permission to every resource |
| Service caller | Workload identity, mTLS, service tokens | Upon entering service/broker/KMS | "Internal" grants permission to every action |
| Delegated authority | Tokens/capabilities or trusted authorization state | PEP prior to side effects | Caller self-declaring principal or scope is valid |
| Database principal | DB credentials/roles from secret management | Database on each statement | Allowed to connect means allowed to read all schemas |
| Admin/operator | IAM, admin devices/workflows | Control plane and executors | Can both edit policies and self-approve all changes |
| Job executor | Worker identity and job/capability | When consumer executes | Job in queue stays approved forever |

**Privilege transitions** occur when a low-privilege caller asks a powerful component to act on its behalf. This is an especially sensitive spot for **confused deputies**. Restrict APIs to specific intents, use scoped tokens/capabilities, bind tenants, and check authorization at the executor.

### Incorrect example: trusting tenant from request header

~~~python
# WRONG: identity and tenant come from an untrusted source.
def get_order(request, order_id):
    tenant_id = request.headers["X-Tenant-Id"]
    return repository.get_order(tenant_id, order_id)
~~~

Even if the sender has a valid access token, they can alter the tenant header. A better approach:

~~~python
# Pseudocode: verifying identity and permissions, not a full library.
def get_order(request, order_id):
    actor = verify_request_identity(request)
    if actor is None:
        return deny_without_exposure()

    # Allowed tenants come from server-side identity and registry,
    # never directly using X-Tenant-Id as source of truth.
    scope = trusted_authorization.allowed_scope(
        actor=actor,
        action="orders.read",
    )
    if scope is None:
        return deny_without_exposure()

    order = repository.find_within_scope(
        order_id=order_id,
        allowed_tenants=scope.tenant_ids,
    )
    if order is None:
        return not_found_without_cross_tenant_details()
    if not trusted_authorization.can(
        actor=actor,
        action="orders.read",
        resource=order,
    ):
        return deny_without_exposure()
    return project_authorized_fields(actor, order)
~~~

In real systems, any call to policy, registry, or DB can fail. You must define **fail secure**: lacking valid authority, do not return sensitive data or fall back to all tenants. Pseudocode also does not replace DB grants or RLS if the threat model requires defense in depth.

## 9. Boundaries Within the Same Process, Same DB, and Same Tenant

A common mistake is marking boundaries only where two IPs/hosts exist. The following cases can still cross trust levels **without changing a network hop**.

### Untrusted plugin or library calling high-privilege code

A plugin accepts tenant-uploaded data and calls a module allowed to read secrets or create files. This is a boundary between **tenant-controlled code/data** and **host process privileges**. If the plugin is handed whole objects containing DB connections, policy admin clients, or filesystem handles, it can abuse authority beyond its task.

Design approaches include narrow capabilities, sandboxing, or process isolation if required by the threat model, schema validation, CPU/IO limits, and blocking points on all privileged operations. **Sharing a process does not mean sharing a trust level.**

### Multiple tenants in one database

Tenants A and B sharing a table or database still have a data boundary: A's access rights do not include B. Merely having `tenant_id` in records is insufficient protection if the runtime role can read all rows when a PEP omits scoping. Verify query scoping, row-level policies where appropriate, DB grants, caches, and analytics paths.

### Users in the same tenant with different responsibilities

Sales staff and refund approvers in the same tenant still have different permissions. The boundary here is **privileged actions**: preparing a refund request differs from permission to approve/execute a refund. Do not lump them into a single "member" role just because both belong to the same network and organization.

### Classified data copied into less-controlled zones

Contact data is stored in a protected vault, yet a service logs raw bodies into traces or a shared DLQ. **A new boundary forms when data leaves the vault**, and the destination must have commensurate protection. Architecture reviews inspecting only the vault read path will miss the copies.

## 10. Asynchronous Boundaries Across Time

A worker consuming messages crosses more than a boundary between two processes. It also crosses the **time of authorization check**: the request was approved at enqueue time, while the actual impact happens later.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as API / PEP
    participant Q as Queue
    participant W as Worker / PEP
    participant D as Protected DB
    participant S as Storage
    U->>A: Submit export(tenant A)
    A->>A: Verify identity, scope, policy
    A->>Q: Scoped job ID + verified metadata
    Note over Q,W: Time passes; permissions and state may change
    Q->>W: Consume job
    W->>W: Verify provenance, execution authority, expiry
    alt Invalid or no Permit
        W-->>Q: Reject / safe retry state
    else Valid
        W->>D: Read permitted scope
        D-->>W: Authorized data
        W->>S: Save private scoped export
    end
~~~

### Distinguish submit-time permissions from execute-time permissions

A job may run under:

- **Requester permissions re-evaluated** when the worker executes.
- An issued **transactional capability**, with explicit scope/expiration and revocation mechanisms.
- **Organizational authority** to fulfill a committed obligation, approved through a separate workflow.

No single option fits every job. However, never use a self-declared **`approved=true`** flag in a message as sole evidence, nor let a worker use a DB admin credential assuming queue data always belongs to the right tenant.

### Things that can change while waiting

| Attribute | Example change | Risk |
| --- | --- | --- |
| Requester permissions | Role revoked or session invalidated | Export beyond current authority |
| Ownership/tenant | Object reassigned to another handler/tenant | Out-of-scope access |
| Order state | Order already refunded or canceled | Duplicate impact / violated business conditions |
| Policy version | New rule bans PII export | Job uses stale policy |
| Destination | URL/bucket modified | Data sent to out-of-scope location |
| Executor workload | Worker granted different credentials | Silent privilege escalation |
| Job payload | Altered / re-sent via DLQ | Wrong-scope or repeated retries |

Therefore, check **provenance, integrity, scope, idempotency, state, and authority at the appropriate execution point**. TOCTOU also occurs when the DB changes between PEP decision and write; combine transactions/versions, idempotency, and conditional checks at the executor.

## 11. Outbound Boundaries: Responses, Files, Caches, and Third-Party Systems

Do not mark only **data entering** the system. Data can leave the protected domain via:

1. **HTTP responses:** An authorized endpoint may still return extra sensitive fields; apply field-level projection and resource checks.
2. **Caches/CDNs:** User A's response served to B if cache keys and policies omit proper scope; caches do not check business permissions on their own.
3. **Object storage:** Export files created legitimately, yet public buckets or overly long signed URLs create download paths outside the API.
4. **Search/analytics:** Multi-tenant data is indexed or aggregated, and query users hold different permissions than the source application.
5. **Logs/traces/DLQs:** Payloads, tokens, or secrets copied into monitoring systems readable by many people.
6. **SaaS/payment providers:** Data crosses to third parties with their own permissions, retention, failure behaviors, and obligations.
7. **Backups/restores:** Multi-tenant snapshots downloaded or restored into another environment.

### Data classification must travel with the flow

A PII field may be valid in the Orders DB, yet **invalid on a public analytics dashboard**. When data crosses a boundary, document:

- **Data source:** Which fields/objects, classification, and owner.
- **Transformations:** Filtering, masking, aggregation, tokenization, encryption, or unmodified.
- **Recipient:** Principal/workload, network, storage policy, and tenant.
- **Purpose:** Approved function, lifetime, and retention needs.
- **Scope of authority:** Who may read/decrypt/replay/forward or make copies.

Even if output is ciphertext, you still must know **who holds decrypt privileges** and whether data existed in plaintext in logs/caches before encryption. TLS encrypts transit, not whether the recipient holds business authorization.

## 12. Control Plane, Maintenance, and Break-Glass Boundaries

An architecture may block unauthorized data-plane access very well yet be defeated through **administrative** paths. Anyone able to modify IAM roles, gateway routes, secrets, policy engines, or KMS grants can alter the effective boundaries of the entire system.

| Admin path | Boundary | Controls to consider |
| --- | --- | --- |
| Developer → CI/CD → production | Code-edit privilege differs from deploy privilege | Review, artifact integrity, CI identity, separation of duties |
| Operator → database | Bypasses application PEP to access data | Task-scoped DB accounts/roles, JIT, audit, approval |
| Operator → IAM/KMS | Operational privilege to grant/decrypt privilege | Separate grant vs. use vs. approve permissions, audit |
| Support tool → user data | Support tools have different scope than users | Controlled impersonation, tickets, expiry |
| Debug/maintenance → service | Auxiliary routes may bypass gateway | Close or protect equivalently, network restrictions |
| Break-glass → production | Emergency authority differs from normal workflow | Narrow scope/duration, MFA, notifications, post-audit |
| Failover/restore → data zones | Data/snapshots cross environments | Snapshot identity, target validation, keys/grants |

**Break-glass is still a controlled path**, not a master switch turning off all security. If emergency operations are needed, record who can trigger them, conditions, privilege limits, duration, monitoring, and approval/post-audit. Never leave a production endpoint like `disable_all_auth` sitting around indefinitely.

### Boundaries also emerge when architecture changes

Changes such as adding an internal API, opening IPv6 ingress, moving workloads to another cluster, swapping service accounts, creating a new report bucket, or reusing a shared queue topic **can create new boundaries**. Thus, DFDs must be living documents updated with the system, not one-off drawings archived permanently.

## 13. From Identifying Boundaries to Defining Verifiable Controls

After marking a boundary, do not stop at "needs authentication." You must answer **which control**, **where**, **against which threat**, **backed by what evidence**, and **what happens on failure**.

### A minimal boundary record

~~~yaml
# Sample record, not an executable product configuration.
boundary_id: B2
name: Gateway-to-Orders-Service
source_zone: edge
target_zone: application
actor:
  workload: api-gateway
  delegated_subject: verified-end-user
asset: orders
actions:
  - orders.read
  - orders.refund
trust_assumptions:
  - service identity is verified independently
  - user claims are validated or re-verified
  - order tenant and state come from a trusted repository
security_controls:
  - service identity authentication
  - resource-level authorization PEP
  - least-privilege access to data
failure_behavior: no_protected_side_effect_without_valid_permit
evidence:
  - cross_tenant_negative_test
  - direct_service_access_test
  - policy_timeout_test
owner: orders-team
status: needs_verification
~~~

**source_zone/target_zone** fields must map to a verifiable diagram; the **owner** is responsible for reviewing when interfaces or permissions change. **status: needs_verification** means safety cannot be declared merely by filling out the form.

### Checking distinctions among control layers

| Control type | Role | Limitations |
| --- | --- | --- |
| Authentication | Verifies user/workload or caller source | Does not grant permission over every object |
| Authorization/PEP | Blocks unauthorized operations by subject, action, resource, context | One PEP does not protect paths that bypass it |
| Input validation | Checks format, bounds, structure | Well-formed ID/tenant does not imply authorization |
| Network isolation | Limits which paths can reach a service/DB | Does not check business authorization itself |
| Data minimization | Reduces sensitive data transmitted/stored | Does not stop connected callers with wrong permissions |
| Encryption/key control | Protects confidentiality/integrity under specific conditions | Clients with decrypt rights can read the data |
| Audit/monitoring | Traceability, abuse detection, forensic support | Logging does not prevent side effects |
| Quota/rate limit | Limits abuse and shared-resource impact | Does not replace object permissions |

A boundary often needs **multiple layers with distinct goals**. For example, Internet→Gateway needs authn/validation/rate limits; Gateway→Orders Service needs resource-level authorization; Orders Service→DB needs appropriate roles/grants and consistent transactions; DB→Backup needs IAM/retention/restore controls.

### Non-bypassability and complete mediation in boundary marking

**Non-bypassability:** Is there any path to the asset that avoids the appropriate controls? For instance, a worker accessing the DB directly, bypassing the service PEP.

**Complete mediation:** Is every access to a protected object evaluated for proper scope and validity? For instance, an API checking roles at session creation without checking permissions on each order.

**Trust boundary identification** comes first: find **where those two questions apply**, then verify controls along the flows. Pretty colored diagrams do not substitute for real access-test evidence.

## 14. Prioritizing Boundaries by Impact and Uncertainty

Not all boundaries carry equal risk. Dedicate the most effort where **impact is high**, **privileges escalate**, **sources are low-trust**, **data is sensitive**, **auxiliary paths are hard to observe**, or **control status is unverified**.

An easy-to-apply qualitative method:

| Factor | Lower | Higher |
| --- | --- | --- |
| Request source | Identified service, clear scope | Anonymous Internet, third party, payloads without provenance |
| Target/asset | Public content, no side effects | PII, payments, secrets, policies, production admin |
| Privilege escalation | Preserves narrow privileges | Caller steers a more powerful service/credential |
| Bypass potential | Single route proven to have a PEP | Multiple routes, legacy, direct DB, worker/admin |
| Temporal volatility | Stateless synchronous action | Long-running jobs, stale tokens/caches, multi-step approvals |
| Evidence confidence | Tested with real runtime identities | Only diagrams or unverified assumptions |
| Blast radius | Single resource/caller | Multiple tenants or shared control plane |

Do not turn this table into an automated "exact risk score." If internal scoring is used, state the formula, data sources, and unmeasured risks. A rarely used administrative path can still warrant very high priority due to system-wide impact.

### Three questions to decide when deep review is needed

1. If a trust assumption is **wrong**, what is the maximum data or privilege that could be affected?
2. If one control **fails or is disabled**, is there an independent control blocking unauthorized impact?
3. If one component **is compromised**, which additional boundaries can an attacker cross using its credentials or data?

This connects boundaries to **blast radius**, defense in depth, and isolation—rather than merely counting arrows crossing a firewall.

## 15. A Repeatable Boundary Identification Workflow

An iterative architecture review process:

1. **Lock scope and assets:** features, environments, sensitive data, impacts, and risks under review. State what is out of scope.
2. **Catalog actors and trust domains:** end users, internal workloads, partners, operators, CI, vendors, and individual tenants where relevant.
3. **Collect entry points:** public APIs, internal routes, queue topics, scheduled jobs, file links, DB credentials, admin tools, webhooks, failover.
4. **Draw a directional DFD:** all paths bringing data/commands in, between components, to data stores, to vendors, and back to clients; include error flows and copies.
5. **Label sources of control and assumptions:** which attributes are trusted and from where; where sources can alter claims, payloads, IDs, or timing.
6. **Spot zones where privileges/sensitivity/purpose change:** assign boundary IDs; never assume two services in a private network share the same trust level.
7. **Analyze threats at each boundary:** STRIDE where useful, adding domain-specific abuse cases for tenants, money, secrets, workflows, and availability.
8. **Map controls and PEPs:** authn, authorization, DB grants, queue provenance, storage policies, encryption, quorum/approvals, quotas; pinpoint side-effect paths.
9. **Write invariants and test cases:** valid Permit, Deny, missing data, stale authority, failure fallbacks, direct-path bypass, concurrency, and outgoing data checks.
10. **Verify against the live system:** inspect routes, IAM, effective roles, runtime policies, storage/queue ACLs, and test access in authorized environments.
11. **Make decisions and store evidence:** assign owners, Verified/Unresolved status, residual risks, release criteria, and ADRs.
12. **Update on change:** adding routes, keys, vendors, events, data stores, CI steps, or tenant models can shift boundaries. Integrate this review into design and change workflows.

### Common mistakes during boundary reviews

| Anti-pattern | Why it is wrong | How to improve |
| --- | --- | --- |
| "Only the Internet is untrusted" | Internal workloads, admins, and queue data can still be wrong/malicious | Record assumptions and principals per flow |
| "TLS means it's secure" | TLS does not decide which order a caller may edit | Verify both identity and resource authorization |
| "We have a Gateway so we're done" | Services/DB/workers may have direct paths | Inventory entry points and PEPs per boundary |
| "Same tenant has no boundaries" | Roles and actions have different sensitivities | Separate approve, execute, export, and read rights |
| "Encrypted data is no longer sensitive" | May be decrypted at target or leaked as plaintext in copies | Review decrypt privileges and full-lifecycle data flow |
| "Job has approved=true so it's enough" | Producers can be spoofed, rights expire, payloads tampered | Verify provenance, state, and authority at executor |
| "Not in code means it doesn't exist" | Ingress/IAM/cloud configs and operations create new paths | Verify runtime evidence and approved configs |
| "One request equals one action" | APIs can write DB, enqueue, and create files at once | Mark boundaries at every side effect |
| "Logs are a preventive control" | Logs only observe after impact | PEPs must block before side effects |
| "Tested 403 so it's safe" | Files/events/payments may have fired before denial | Inspect actual data and side effects |

## 16. Boundary Test Matrix and Post-Crossing Behavior

The cases below use authorized environments, synthetic tenants A/B, distinct test data, and clearly scoped workload permissions. Evaluate both API responses and **impact at target assets**.

| Code | Boundary and scenario | Expected evidence |
| --- | --- | --- |
| B01 | Unauthenticated browser calls Orders API | Receives no protected data |
| B02 | Token with forged signature, wrong issuer/audience, or expired | Not treated as a valid identity |
| B03 | User A swaps tenant ID to B | Cannot access B's objects |
| B04 | User A changes order ID to B's order | Does not return B's order or sensitive metadata |
| B05 | Support role calls refund out of scope | Does not create refund command |
| B06 | Gateway authenticates but service lacks resource permission | Service PEP blocks the specific object/action |
| B07 | Test workload calls service directly, bypassing Gateway | Cannot bypass service PEP/identity |
| B08 | Legacy API version route or alias | Has equivalent controls or is closed |
| B09 | Self-declared role, principal, or `internal=true` header sent | Unverified claims are not used to grant permissions |
| B10 | Webhook with wrong signature, source, or transaction | Does not update payment status |
| B11 | Valid webhook but event is replayed | Does not produce duplicate effects outside rules |
| B12 | Unauthorized producer publishes message to queue | ACL/provenance prevents sensitive job creation |
| B13 | Worker receives job with out-of-scope `tenant_ref` | Does not read/write wrong tenant |
| B14 | Requester permission revoked while job is queued | Executor follows authority/expiry rules |
| B15 | Queue event scope or ID altered after approval | Detected or uses trusted state, does not grant privilege |
| B16 | DB runtime role A queries B's table/schema | DB/IAM denies per policy |
| B17 | Service lacks tenant mapping / registry error | Does not fall back to global schema or admin role |
| B18 | PDP timeout / Indeterminate / NotApplicable | No Permit or side effects created |
| B19 | Cached tenant A response fetched by request B | Does not disclose out-of-scope data |
| B20 | Report URL has altered object ID or is expired | Storage/proxy does not serve out-of-scope file |
| B21 | Bucket/CDN has direct download path | Does not leak data outside approved mechanism |
| B22 | GraphQL field/selection returns PII | Field-level policy still enforced |
| B23 | WebSocket subscribes to another tenant's channel | Subscriptions/messages are scope-limited |
| B24 | Notification service tries to read payment secret | Key/secret IAM blocks access |
| B25 | Operator with app rights attempts to edit IAM policy | Control plane has separate permissions/approvals |
| B26 | Debug/admin endpoint over internal network | No privilege bypass or unintended public data |
| B27 | Staging tries to use production secrets or snapshots | Environment boundary blocks/restricts as specified |
| B28 | Concurrent job modifies resource between check and use | Invariant holds against TOCTOU/race |
| B29 | Tenant A sends over-quota jobs starving B | Fairness/limits meet stated targets |
| B30 | Batch contains in-scope order and B's order | No effect created on unauthorized object |
| B31 | API returns 403 after emitting event or creating file | Test catches invalid side effect; fails acceptance |
| B32 | Backup operator restores A's snapshot into B | Target validation, permissions, and approvals block wrong data |
| B33 | Export containing PII writes raw data to logs/DLQ | Secondary data stays protected and minimized |
| B34 | Missing feature flag or unloaded policy during deploy | Sensitive routes do not enter allow state |
| B35 | New ingress, IPv6 port, or failover path added | Has dedicated boundary/controls and tests, no bypass |
| B36 | Simulated compromised workload credentials try accessing other secrets | Blast radius bounded by narrow roles/grants |

### What makes a passing test case?

**HTTP 403 alone is not enough.** For refunds, verify the Payment Provider received no unauthorized command; for exports, no sensitive files, URLs, or queue jobs were created; for reads, no out-of-scope data/fields/counts leaked; for KMS, no out-of-zone decrypt occurred; for deploys, no unauthorized IAM/policy changes occurred.

At the same time, **Permit** tests are required: legitimate operations actually work, preventing acceptance of a design that locks everything out and breaks business needs. Load/concurrency and auxiliary-path tests verify assumptions that unit tests on an `authorize` function miss.

**Limits of testing:** A finite test suite does not prove all access paths were enumerated. Combine diagrams with network/service inventories, live IAM, DB grants, queue policies, storage configs, CI/CD, and telemetry. For untested paths, mark **Unresolved** with reason/owner rather than self-labeling Verified.

## 17. Practice Exercise: Finding Every Boundary in a Multi-Tenant Ordering Platform

### Hypothetical scenario

An order management SaaS for tenants **A**, **B**, and **C** has the following architecture:

- Customers use browser/mobile → Public API Gateway → Orders Service.
- Gateway validates JWTs and roles; Orders Service has endpoints to read orders and issue refunds.
- Customer support has a **Support Portal** calling Orders Service directly via internal hostname.
- Orders Service and Reporting Worker share a **DB credential able to read multiple schemas**.
- Reporting Worker consumes requests from a Queue; an internal producer can enqueue messages without passing through Public Gateway.
- A **Webhook Receiver** accepts partner payments and forwards messages to the queue for a worker to update orders.
- Reports are stored in object storage; signed download links have long lifetimes and are not bound to recipients.
- A Redis cache serves multiple tenants; report keys contain only the report ID.
- Logs and dead-letter queues record raw report payloads on errors.
- Operators have tools to alter policies, KMS grants, and create DB snapshots; approval rights are not separated from execution rights.
- During PDP outages, a legacy branch in Orders Service uses **allow to keep business running**.
- The team is about to open a **failover** path for Reporting Worker in another cluster.

The product team believes the system is secure because **Gateway authenticates users**, **servers sit inside a private network**, and the database uses TLS.

### Task A — Identify assets and actors

Create at least two tables:

1. Assets: orders, customer data, payment status, refund rights, report files, DB credentials, KMS keys, production policies, audits, and snapshots.
2. Actors: customers A/B/C, support operators, Orders API, Reporting Worker, Webhook Receiver, Payment Provider, another queue producer, operators/CI, and an assumed compromised source.

For each actor, specify **actions, tenant scope, and effective usable privileges**. Do not use a single "internal" role to represent all workloads.

### Task B — Draw a boundary-labeled DFD

Represent all normal and auxiliary paths. At minimum include:

~~~text
Client -> Gateway -> Orders Service -> DB
Support Portal -------------> Orders Service
Payment Provider -> Webhook Receiver -> Queue -> Worker -> DB
Orders Service -> Queue -> Reporting Worker -> DB -> Storage
Client ----------------------------> Storage download
Orders/Reporting -> Redis Cache
Reporting/Worker -> Logs/DLQ
Operator/CI -> IAM/KMS/Policy/DB backup
Failover Worker -> Data stores / Queue / Storage
~~~

Mark at least **ten boundaries**. For each boundary, explain **what was previously untrusted**, why the target has different privilege/impact levels, and which controls need checking.

### Task C — Build a flow table with assumptions and controls

Fill in using this template:

| Boundary | Possible wrong assumption | Mandatory invariant | Test evidence |
| --- | --- | --- | --- |
| Browser → Gateway | Client-sent tenant ID and role are valid | Use only verified identity/attributes | Forged token, spoofed role, tenant A→B |
| Gateway/Support → Orders | Any internal caller can access any order | PEP checks action/resource/tenant | Direct service, out-of-scope support |
| Webhook → Queue | Events from partners are always genuine | Source/signature/replay and transaction verified | Bad event, duplicate, mismatched amount |
| Queue → Worker | `approved=true` and job payload are always trustworthy | Verify job provenance/authority at execution | Forged job, stale, replay, wrong tenant |
| Orders/Worker → DB | Credential reading all schemas means allowed | Least-privilege DB rights and exact scope | Runtime role attempts to read other schema |
| Worker → Storage | Once file is created anyone with URL can download | Private objects and proper download rights | Cross-tenant/expired URL |
| Service → Redis | Report ID cache is unique so no tenant needed | Never return cross-scope/actor data | A's cache fetched by B's request |
| Service → Logs/DLQ | Debugging justifies logging raw PII | Minimal logs, masked data, ACLs | Inspect log contents and read permissions |
| Operator → Policy/KMS | Ops operators may self-grant permissions | SoD/JIT, separate rights and audits | Attempt out-of-scope grant/approve |
| Failover → Production data | Backup route is safe via shared network | Same identity, permissions, and PEP as primary | Direct access from failover cluster |

Add **owner**, **failure behavior**, **collected evidence**, and **unverified risks**. If a boundary covers multiple distinct actions, split rows or state the exact scope.

### Task D — Find paths bypassing controls

Set the goal "user A wants to obtain report B without permission" and **trace the architectural paths**:

- Through Public API Export.
- Through Support Portal / direct Orders API.
- Through the queue via an unauthorized producer publishing a message.
- Through shared cache keys.
- Through object storage download URLs.
- Through shared DB roles or reporting accounts.
- Through backup/restore or operator tools.

For each path, locate the **actual blocking point** and failure evidence for unauthorized requests. If a path has no blocking point, record a **bypass candidate** and architectural recommendation; do not merely add Gateway alerts.

### Task E — Propose protection measures

Specify corresponding solutions:

1. **Identity:** Authenticate both workloads and delegated subjects; derive tenants from trusted sources.
2. **Authorization:** Service PEP by action–resource–tenant, not just roles at Gateway.
3. **Queue:** Verify provenance, schema, authority/expiry, and idempotency at the worker.
4. **DB:** Narrow workload roles and tenant policies if required by the threat model.
5. **Storage/cache:** Scope, ACLs, keys, TTL/expiry, retention, cache invalidation.
6. **Logs:** Strip unnecessary data, restrict readers and retention.
7. **Admin/failover:** Separate permissions, reviews, new-route checks, and drift alerts.
8. **Fail secure:** Without Permit or on policy error, do not execute protected operations.

Explain **why controls are placed there** and which paths can bypass them. If opting to isolate services/tenants or use separate keys, evaluate complexity and operations—do not equate more components with higher security.

### Task F — Testing, before/after evaluation, and ADR

Select at least **12 cases from B01–B36**, mandating: cross-tenant, direct service, wrong-source webhook, queue stale/replay, cache, signed URL, DB role, PDP timeout, overly broad admin, and failover. Each case must verify **no unauthorized data/side effects** at target assets.

Compare before/after by **number of paths with verified PEPs**, **number of over-privileged accounts**, **number of unverified paths**, **maximum blast radius of one compromised workload**, and **latency or valid availability**. State measurement limitations rather than claiming all paths are proven safe.

**Passing criteria:** Learners identify boundaries beyond the Internet, map controls and enforcement evidence for all critical flows, distinguish paths lacking evidence from safe paths, maintain fail-secure behavior, and provide evidence-based architectural trade-offs.

## 18. Architecture Decision Record (ADR) Template

~~~text
ADR-SEC-TRUST-BOUNDARIES-002 — Boundary Definition for Orders Platform

Context:
  Gateway authenticates, yet internal APIs, workers, webhooks,
  caches, storage, and admin paths share data or privileges.

Goal:
  No unauthorized paths to orders, payments, reports, KMS,
  backups, or policies; incident blast radius bounded by actor/tenant.

Assets:
  Orders, customer records, refunds, report files,
  credentials, policy configuration, backups.

Trust domains:
  Client/untrusted; Edge; Application workloads;
  Queue/async; Protected data; Operations; External vendor.

Boundaries:
  B1-B13 in DFD plus direct/internal/failover flows
  verified from runtime inventory.

Threats:
  Identity/tenant spoofing; event replay/tampering;
  cross-tenant disclosure; confused deputy; stale authority;
  overprivileged credentials; Noisy Neighbor; admin bypass.

Invariants:
  Every sensitive action must have proper authority;
  no read/write outside tenant/scope; no side effects
  without Permit; copies retain protections; no auto-opened fallback paths.

Options:
  A. Keep auth at Gateway, add no service-level policies.
  B. Resource-level PEP at services + DB/Storage/IAM grants,
     queue provenance and execution guards, admin controls.
  C. Isolate runtime/storage/keys for high-sensitivity domains,
     retaining business guards from B.

Illustrative decision:
  Choose B for baseline flows, additionally evaluate C for high-risk
  data zones or tenants. Never treat internal networks as sufficient.
  Each boundary has owners, controls, failure behavior, and tests.
  Route/queue/vendor/key changes must update DFDs and tests.

Trade-offs:
  More policy checks, IAM, cross-boundary tests, admin quotas,
  latency, and operational overhead; requires managing cache/revocation.

Residual risks:
  Admin/control plane retains concentrated privileges;
  stale cache/capabilities, already-downloaded data, shared policy bugs,
  undiscovered or untested paths.

Evidence:
  DFD, boundary inventory, effective IAM/DB grants,
  scoped B01-B36 results, DB/payment/storage/log observations,
  ingress configs, and failover routes.

Release gate:
  No known bypass to sensitive assets within test scope.
  Valid flows operate; every unresolved path has an owner and deadline.

Owners:
  Application, platform, data owner, IAM/Security, operations.
~~~

This ADR is a **learning template**, not proof a real production system meets these conditions. Fill in **zone names, runtime diagrams, identities/roles, configs, test metrics, scope limits, and accountable owners** when applying it. If critical boundaries remain unverified, state the risks clearly and make appropriate acceptance/remediation decisions.

## 19. Pre-Deployment Boundary Identification Checklist

- [ ] Business goals, assets, sensitivity levels, and actions with side effects are defined.
- [ ] **Trust boundaries** are distinguished from **network hops** or decorative divider lines.
- [ ] Actor inventory includes users, workloads, partners, queue producers, operators, and CI/CD.
- [ ] DFD shows direction, sources/targets, data stores, trust domains, and boundary IDs.
- [ ] Public, internal, legacy, debug, admin, async, failover, and direct access paths are all listed.
- [ ] Every boundary specifies **data/actions**, **control source**, **assumptions**, and **owner**.
- [ ] Self-declared client roles/tenants/inputs are not used as authority without verification.
- [ ] Workload identity, delegated user authority, and executor/DB identity are distinguished.
- [ ] Privilege-escalation points or sensitive data moving to new zones are prioritized for review.
- [ ] PEPs and companion controls are placed where they can block real side effects.
- [ ] All Gateway/PEP bypass paths are inventoried, closed, or given equivalent controls.
- [ ] Service accounts, DB roles, storage IAM, and key grants are verified for least privilege.
- [ ] Webhooks, queues, workers, crons, and DLQs have provenance, scope, expiry, and retry rules.
- [ ] Caches, search, logs, backups, exports, URLs, and analytics are marked as new data-receiving zones.
- [ ] Admin/CI/break-glass paths have appropriate privileges, approvals, lifetimes, and audits; no global bypass flags.
- [ ] Policy errors, missing keys/tenants/context, or timeouts never turn into Permit.
- [ ] Tests cover valid users, unauthorized access, dependency failures, stale jobs, direct paths, and concurrency.
- [ ] Test results verify actual side effects in DB, queues, payments, and storage.
- [ ] Unverified boundaries carry Unresolved status, owners, and resolution plans.
- [ ] ADR documents threat model, trade-offs, residual risks, and release criteria.
- [ ] Route, workload, vendor, or data-store change processes include updating boundary diagrams.

## 20. Self-Assessment Questions and Summary

1. What is a trust boundary? Why can multiple boundaries exist within the same internal subnet?
2. How does a boundary differ from a security control/PEP?
3. What three questions help locate a new boundary when reading a data flow?
4. Is a valid TLS connection sufficient proof of permission to modify customer data? Why?
5. Why does Gateway token authentication not replace resource-level authorization in the Orders Service?
6. In a multi-tenant system, where can boundaries between A and B lie if both tenants share a database?
7. Which identities must be distinguished when a service calls the Payment Adapter on behalf of a user?
8. How can a confused deputy occur if a worker holds overly broad DB credentials?
9. Does a webhook event with a verified signature still require transaction and state checks?
10. How do queues introduce a **temporal** boundary? Can a job enqueued while authorized execute automatically after permissions are revoked?
11. Why do signed URLs or CDNs create additional paths needing review after data was legitimately exported by the API?
12. Why must logs, backups, search indexes, and DLQs appear on DFDs?
13. When an operator can edit IAM/KMS policies, what kind of boundary is that and how does it affect other zones?
14. How do non-bypassability and complete mediation complement boundary identification?
15. An API returns 403 yet already wrote a refund event to the queue. Which invariant was violated?
16. Why is testing one `authorize` function insufficient to prove every execution path has a PEP?
17. When the authorization policy service is unavailable, where must fail secure be demonstrated?
18. Which boundaries need re-evaluation when opening a failover route or moving a service to a new cluster?
19. Why does a statistic like "100% of known boundaries have controls" fail to prove no undiscovered access paths remain?
20. Which boundary would you prioritize reviewing: a public page returning only docs, or an internal Admin API able to grant KMS decrypt? Explain using threat model and impact.

**Key takeaway:** **Trust boundary identification means pinpointing where a trust assumption can no longer be carried across to the other side by default.** Trace **actor → data flow → action → asset**, marking ingress, egress, asynchronous flows, and control planes. For each boundary, describe what must be verified, where controls are enforced, how failures must deny, and what evidence proves no unauthorized access path exists. That is the foundation for applying least privilege, secure defaults, defense in depth, attack-surface reduction, and making verifiable architectural decisions.
