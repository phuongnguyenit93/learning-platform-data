# Downstream authorization — Enforcing access control across a microservices chain

## Learning objectives

Upon completing this lesson, learners can:

1. Distinguish **service-to-service authentication**, **workload authorization**, and **end-user authorization** as a request traverses multiple microservices.
2. Explain why **the API Gateway allowing a request** does not mean every downstream service is permitted to retrieve data and execute commands; recognize **confused deputy**, **cross-tenant access**, BOLA/IDOR, BFLA, and privilege amplification.
3. Design identity/context propagation flows with **trusted provenance, exact audience, exact action/resource, bounded lifetime, and revocability** instead of blindly forwarding tokens or trusting self-declared headers.
4. Build **downstream PEP/PDP/PIP** with RBAC, ABAC, ownership/ReBAC, tenant, field-level, delegation, service permissions, SoD, and **deny by default/fail closed**.
5. Assess differences across **synchronous RPC**, **async queues/events/jobs**, service mesh/mTLS, token exchange, service accounts, decision caches, and TOCTOU.
6. Read, write, and test TypeScript policies, API handlers, SQL with tenant/ownership guards, negative tests, and audits separating **decision and execution outcome**, including downstream failures and duplicate requests.

## 1. The problem: downstream services still must check permissions

An application has:

~~~text
Browser -> API Gateway -> Report Service -> Document Service -> Database
                                      |
                                      +-> Export Worker -> Object Storage
~~~

Lan is permitted to export **document D-A1 of tenant T-A**. The UI calls `POST /reports/exports` and the Gateway verifies the session, while Report Service holds technical credentials to call Document Service. If Document Service assumes "requests coming from Report Service can always read any document", a minor bug in Report Service can expose **D-B9 belonging to tenant T-B**.

**Downstream authorization** means **every service executing an action or providing data must verify the call's authorization in the exact business context**, rather than merely verifying that the upstream service is "internal".

A rule of thumb:

> **Permission to connect to service B is not permission to read or modify every resource owned by B.**

### Two distinct questions at Document Service

1. **Service-to-service authentication:** Did the request genuinely arrive from a validly identified `report-service` workload?
2. **Domain authorization:** Is that workload permitted to fetch **D-A1** on behalf of **Lan**, in **T-A**, for **report export**, right now, with only **allowed fields**?

Answering "yes" to question 1 **does not replace** question 2. A service may be trusted in its identity while **not being trusted with every claim it asserts about a user's permissions**.

## 2. From one request to multiple enforcement points

~~~mermaid
flowchart TD
    U["Lan / Browser"] -->|"Export D-A1"| GW["Gateway: authn + coarse access"]
    GW --> RP["Report Service: check export action"]
    RP -->|"Scoped downstream call"| DS["Document Service: PEP/PDP"]
    DS --> DB["Document DB: tenant/object guard"]
    RP -->|"Authorized job"| Q["Queue"]
    Q --> WK["Export Worker: reauthorize/job scope"]
    WK --> DS
    WK --> ST["Object Storage: scoped file"]
    ST --> DL["Download API: check download rights"]
    DS -.-> AUD["Audit/outbox"]
    WK -.-> AUD
~~~

At every arrow pointing to another service, answer:

- **How is the caller authenticated?** JWT access token, mTLS workload identity, opaque token/introspection, or another trusted channel?
- **Who is the effective subject?** Human user, service principal, or service acting on behalf of a user?
- **What is the canonical action?** `report.export`, `document.readForExport`, `file.download`, or `document.approve`?
- **Which resource?** Tenant, document, project, field, file, job; not just an API path.
- **Which conditions?** Status, ownership/ACL, approval, classification, TTL, SoD, device/purpose, quota, deny rules.
- **When must it be re-evaluated?** At request receipt, data retrieval, write/commit, worker execution, or file download?

## 3. Authentication, authorization, and delegation

| Concept | Question answered | Example | Does not prove on its own |
| --- | --- | --- | --- |
| **Service authentication** | Which workload is calling? | mTLS verifies `report-service` | Allowed to view every tenant/document |
| **End-user authentication** | Who is the initiating user? | Session/JWT verifies Lan | Lan has permission on D-A1 |
| **Workload authorization** | Which operation types may the service call? | `report-service` may call `document.readForExport` | Every document is valid |
| **Delegation/on-behalf-of** | May the service act within user-granted bounds? | Lan → report-service for D-A1, TTL | Can expand to D-B9 |
| **Domain authorization** | Do subject/action/resource/context pass? | Lan has exporter role + ACL on D-A1 | Allowed to read `riskNote` field |
| **Enforcement** | Are side effects/data leaks actually blocked? | PEP and DB guards | A client flag `allowed=true` suffices |

### Three principals to distinguish

~~~text
initiating actor:   user-lan
calling workload:   report-service
effective subject:  user-lan (when valid delegation exists)
target resource:    document D-A1, tenant T-A
~~~

A scheduled system call without a user:

~~~text
initiating actor:   service:retention-scheduler
calling workload:   retention-worker
effective subject:  service principal under separate grant
target resource:    expired documents in granted tenants
~~~

**Do not fabricate a fake `admin` user to legitimize system tasks.** Service principals have their own policies covering action, tenant, resource, lifetime, purpose, and auditing.

## 4. Permissions to call another service must not expand across hops

Suppose:

~~~text
Lan has permission to export D-A1.
Report Service is allowed to call Document Service.
Document Service is allowed to call Storage Service.
~~~

**Do not infer**:

~~~text
Lan -> Report Service    : export D-A1
Report -> Document       : read any document
Document -> Storage      : download any file
~~~

Downstream contracts must **narrow/preserve valid scope**, never expanding beyond the granted basis:

~~~text
Lan -> Report:
  action=report.export
  tenant=T-A, document=D-A1

Report -> Document:
  action=document.readForExport
  tenant=T-A, document=D-A1
  fields={title, status}
  expires shortly

Document -> Storage:
  action=storage.readAuthorizedObject
  tenant=T-A, objectKey=key resolved from D-A1
  short TTL / service identity
~~~

Some architectures use independent downstream policies to decide scope instead of embedding field lists in tokens. Either way, the **callee** must verify the requested action **falls within granted bounds**.

### Avoid blind "transitivity"

If A trusts B and B trusts C, that does not mean A can delegate all its rights to C, nor that C should trust claims from every caller. Every trust edge needs:

- Identity and audience of the recipient.
- Allowed business operation types.
- Provenance of the effective actor/source grant.
- Action/resource/tenant/field/TTL scope.
- Policy for when the source grant is revoked.

## 5. Authorization at gateway vs. downstream differs

| Layer | What does it usually know? | What can it check? | What is easily missing? |
| --- | --- | --- | --- |
| **Gateway/ingress** | Token/session, method, route, client, network | Authentication, coarse scope, rate limits | Object owner/status/SoD |
| **Orchestrator service** | Workflow request and user intent | Whether user can create job/export | Actual permissions on each downstream document |
| **Domain service** | Resources and business rules | Object/tenant/field permissions | Sometimes lacks source context if not propagated |
| **Storage/DB** | Tenant keys, rows, versions, constraints | Row-level/transactional guards | Purpose/step-up, external policy |
| **Async worker** | Job provenance, queue, service identity | Job/domain scope, revalidation | Roles/owners may change after enqueue |

Recommendation: Gateway verifies **external inputs** and grants no default internal trust; downstream places a **PEP at command/query boundaries** with enough info to evaluate exact actions/resources. Defense in depth via scoped queries/conditional writes prevents multi-layer failures.

### The "gateway-only authorization" vulnerability

~~~text
Gateway: verifies Lan has exporter role at T-A.
Report Service: receives documentId = D-B9 without verifying tenant.
Document Service: only checks caller is report-service.
Database: SELECT * FROM documents WHERE id = D-B9.
~~~

**Result:** an authenticated request turns into BOLA/cross-tenant leakage. The attacker does not need to compromise a service; simply passing an out-of-scope ID into an endpoint lacking domain checks suffices.

## 6. Every downstream operation needs a canonical action

A service may expose:

| Endpoint or command | Canonical action | Additional checks required |
| --- | --- | --- |
| `DocumentService.GetById` | `document.read` | Tenant, object relation, fields |
| `DocumentService.ReadForExport` | `document.readForExport` | Delegated task, export scope, fields, TTL |
| `DocumentService.UpdateContent` | `document.updateContent` | Editor/owner/draft/version |
| `DocumentService.Approve` | `document.approve` | Approver, pending, SoD, step-up |
| `StorageService.GetDocumentFile` | `attachment.download` | Parent document, tenant, classification |
| `MembershipService.AssignRole` | `membership.grantRole` | Grantable role, tenant, 2-person approval |
| `AuditService.QueryEvents` | `audit.events.read` | Audit case, purpose, tenant/fields |
| `EventConsumer.ProcessGrant` | `membership.applyAuthorizedGrantEvent` | Producer provenance + business grant rule |

**An RPC method name, HTTP POST, Kafka topic, or gRPC service is not automatically a permission.** The server maps operations to actions using a managed catalog; never let callers arbitrarily pass `action="document.read"` into a command that actually approves documents.

### Coarse scope vs. fine-grained permission

An access token with `documents.read` can only be **one necessary condition**, not a Permit for every document. And a `reports.export` token intended for Report API **is not valid** at Document API: exact downstream audience and authority are required per contract.

## 7. Trusted vs. untrusted fact sources

| Value | Risky source | Trusted source to use |
| --- | --- | --- |
| `userId` | Self-declared body/header `X-User-Id` | Verified principal or authenticated delegated identity |
| `serviceId` | Header `X-Service` | mTLS/SPIFFE-like identity or verified workload token |
| `tenantId` | Path/query/header | Candidate; check membership and real resource tenant |
| `roles` | Unchecked stale token, request JSON | Trusted IAM/PIP with appropriate freshness |
| `resourceId` | URL/job/event payload | Tenant-scoped lookup and object permissions |
| `ownerId` | Hidden input/body | Database source of truth |
| `action` | Caller claim `read` | Fixed mapping at callee/domain method |
| `audience` | Unverified decoded JWT payload | Token verification against trusted issuer/STS |
| `stepUpVerified` | Client boolean | Identity/workflow service with provenance and TTL |
| `auditReady` | Request header | Audit/outbox guaranteed within transaction |
| `delegationExpiresAt` | Client-populated | Signed by STS/authorization service and checked by PDP |

### Trusted request context is not a client request

A TypeScript object named `TrustedContext` **does not automatically become trustworthy**. Only middleware/adapters that have verified the caller, token/delegation, and data sources may construct it. Never let a publicly exposed internal endpoint accept a raw "trusted" object from JSON and feed it into policy.

## 8. Directly forwarding tokens downstream: audience and scope problems

Example user token for Report API:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-lan",
  "aud": "report-api",
  "scope": "reports.export",
  "exp": 1893456000
}
~~~

**The payload is an example, not a real JWT or verified evidence.** If Report Service forwards that bearer token to Document Service, Document Service must **reject** it when `aud` does not include the designed Document API. Never accept a wrong-audience token just because the signature is valid or the user is Lan.

### Options for propagating authority downstream

1. **Token exchange/on-behalf-of (OBO):** Report Service asks Authorization Server/STS to issue a token **intended for Document API**, with restricted scope/resource/tenant/actor, based on a valid source grant. Not all providers support the same standards/claims.
2. **Internal delegated capability:** Authorization service signs/issues a credential binding `actor + caller service + audience + action + resource + tenant + TTL`; Document Service verifies per contract, with revocation/freshness.
3. **Service-only access with separate policy:** Batch workflows without end users use workload identity and a specific service grant, without faking impersonation.
4. **Caller identity + server-side lookup:** Callee authenticates the workload and looks up a delegation/grant ID in the authorization store, instead of trusting permissions in the body.

**No default approach grants universal access.** Token exchange is only safe if STS checks source delegation and does not issue scopes broader than granted policy; downstream must still check object/status/tenant.

## 9. Token exchange, audience, and attenuation

Logical example:

~~~text
Incoming token -> report-api:
  subject: user-lan
  scope: reports.export
  tenant: T-A

Report Service -> STS:
  requested audience: document-api
  requested operation: document.readForExport
  requested resource: D-A1
  requested tenant: T-A

STS:
  verify caller service and incoming authorization
  verify report-export policy/grant
  issue only approved narrower authority

Downstream credential -> document-api:
  actor: user-lan
  calling workload: report-service
  action: document.readForExport
  tenant: T-A
  resource: D-A1
  expiry: short
~~~

**The token does not necessarily carry all fields:** it can carry a `grantId` for Document Service to introspect, or carry a signed capability. What matters is having **verified binding and provenance**, not a specific field layout.

### Downscoping must reduce permissions, never add them

A token for `document.readForExport(D-A1)` must never be used for:

- `document.updateContent(D-A1)` or `document.approve(D-A1)`.
- `document.readForExport(D-B9)`.
- Tenant `T-B`.
- Unpermitted restricted fields.
- Time after expiry.
- Another service or another audience.

The new grant carries strictly the downstream permissions needed; **it does not have to use the same scope string as the source token**, since report export is a different workflow from document read. STS/PDP need proof that **the downstream workflow is allowed by policy**, rather than inferring `reports.export` automatically equals `documents.read`.

### Never read token claims from unverified sources

A JWT is a signed string, yet the API must verify issuer, audience, signature/algorithm, expiry/not-before, token type, and relevant bindings; opaque tokens require introspection or equivalent verification. Merely Base64-decoding and inspecting `sub` or `scope` is not authentication.

## 10. mTLS and service mesh are foundations, not domain Permits

A service mesh can:

- Authenticate workloads via mTLS.
- Enforce traffic policies between namespaces/services.
- Supply the caller's identity.
- Block connections from unauthorized workloads.
- Handle telemetry, retries, timeouts, rate limits, or routing.

**However, mTLS `caller=report-service` does not prove "Lan is allowed to read D-A1".** Sidecars typically lack complete ownership/SoD/field facts unless integrated with appropriate domain policies.

### "Internal network" is not a strong enough trust boundary

Even inside a private VPC, an SSRF in another service, a leaked service account, or a misrouted config can reach internal APIs. Never write:

~~~ts
// UNSAFE
if (request.ip.startsWith("10.")) {
  return await db.findAnyDocument(request.params.id);
}
~~~

Private IPs or network locations cannot replace resource and actor authorization.

### End-to-end policy when traversing a proxy

If the mesh authenticates workloads and passes identity via a header like `X-Authenticated-Workload` to the app, ensure:

- Untrusted inbound traffic cannot set/spoof that header.
- The header only arrives from the trusted gateway/sidecar after identity verification.
- No direct path bypasses the sidecar to reach the application port.
- The app has an integrity-check approach when mesh/gateway are not on the call path.
- Caller identity is **bound** to the delegated token if present.

Header names are not proof of authority; **origin and authentication mechanism determine trustworthiness**.

## 11. Multi-hop: intermediate services must not "launder" permissions

Consider the chain:

~~~text
Lan -> Gateway -> Report Service -> Document Service -> File Service
~~~

Report Service may be authorized to **export D-A1**. When Document Service wants to fetch an attachment, it must call File Service with valid authority:

~~~text
Document Service -> File Service:
  calling workload = document-service
  effective actor = user-lan (if acting-on-behalf)
  action = attachment.readForExport
  parent document = D-A1
  attachment = F-7
  tenant = T-A
  purpose = report-export
~~~

If Document Service forwards `report-service`'s raw token to File Service while `aud= document-api`, File Service must reject the wrong-audience token. If it uses an app-only credential to fetch the file, an equivalent **service grant and parent/resource scope check** are required.

### Every hop must preserve critical constraints

| Constraint | When crossing hops, what can replace it? | What must never happen |
| --- | --- | --- |
| User Lan | Verified subject or delegated grant ID | Setting `subject=admin` |
| Tenant T-A | Verified tenant + target tenant lookup | Switching to T-B from request body |
| Document D-A1 | Resource-bound token/grant or server lookup | Opening up to arbitrary IDs |
| Read-for-export | Corresponding operation at callee | Turning into delete/approve |
| Fields allowlist | Signed capability/field PDP/projection | Returning raw ORM entity |
| Expiry/revoke | Short TTL, grant version, and revalidation | Infinite-lifetime permissions |
| Initiating client | Verified client trace/provenance | Recording only the service account |

### Cost and risk of "token relay"

Forwarding the exact same bearer token through every service expands the exposure surface in logs, traces, or service memory, while causing **audience confusion** and making downscoping difficult. **Prefer per-audience/hop credentials** or trusted policy lookups with narrow scope, rather than copying original tokens merely for implementation convenience.

## 12. Multi-tenant authorization everywhere data is executed

Suppose a token has `tenantId=T-A`; the user also has membership in `T-A`. The request contains `documentId=D-B9` belonging to `T-B`. Downstream must not:

~~~sql
-- UNSAFE: trusting an apparently valid ID.
SELECT * FROM documents WHERE id = :document_id;
~~~

Instead, Document Service must resolve **the object's tenant from the source of truth** and verify:

~~~text
credential tenant scope == verified request tenant (T-A)
verified request tenant == resource.tenantId
user membership active at resource.tenantId
service/delegation authorized at resource.tenantId
object relation/context permits action
~~~

### Tenant ID is a candidate, not a privilege

If the user can choose a tenant in the UI, header `X-Tenant-Id` or path `/tenants/T-A` is only a **candidate**. The caller must have active membership or an authoritative grant, and the target resource must truly belong to that tenant. **A service-to-service token issued by Report Service** cannot turn T-B into T-A.

### Tenant IDs can collide across tables or services

In databases where IDs are only unique within a tenant, `D-17` in T-A and T-B may be two distinct resources. If caches/SQL/queries key only by ID, downstream may read the wrong one:

~~~text
wrong cache key: document:D-17
a safer cache key must bind tenant, actor/visibility, and version.
~~~

When a model allows cross-tenant collaboration, an **explicit cross-tenant grant** is required with subject, source tenant, target tenant, action, resource, TTL, approval, and auditing. Never assume "member of one tenant" grants access to another tenant's data.

## 13. Object authorization and field-level projection must not be forgotten

Report Service may only need:

~~~json
{
  "documentId": "D-A1",
  "title": "Overview",
  "status": "approved"
}
~~~

Yet Document Service may additionally store:

~~~json
{
  "documentId": "D-A1",
  "title": "Overview",
  "status": "approved",
  "riskNote": "Internal investigation details",
  "bankAccount": "Restricted financial info",
  "internalPolicyReason": "Security team only"
}
~~~

**Do not return the entire document to Report Service and ask Report Service to strip fields.** Once data leaves Document Service, the security boundary has been crossed. The callee should return **the authorized projection**, for example:

~~~ts
function toReportDocumentView(record: {
  id: string;
  title: string;
  status: string;
  riskNote: string | null;
  bankAccount: string | null;
}) {
  return {
    id: record.id,
    title: record.title,
    status: record.status
  };
}
~~~

`toReportDocumentView` is only called **after Permit**; field projection in a real system must follow policy for actor, tenant, classification, purpose, and resource. If a `secretKeyReference` field is later added to the entity, the allowlist will not automatically emit it.

### Aggregated data can still leak

Counts, facets, sorting, search snippets, pagination, existence checks, response timing, and error details can also reveal documents of another tenant. Downstream must apply permission filters **before aggregating**, never loading all data and filtering in the frontend or Report Service.

## 14. Service-only authorization: systems without a direct human user

Not every call carries an end user. For example, `retention-worker` purges documents past retention:

~~~text
workload: retention-worker
action: document.purgeExpired
tenants: {T-A, T-C} per service grant
resource condition: retentionEndsAt <= now
legalHold: false
approval: approved policy/batch job
~~~

In this model, **do not attach `user-lan`** to allow deletion. The callee needs to:

1. Verify the real service principal (mTLS or workload token).
2. Verify service permission for `document.purgeExpired`.
3. Check grants against the specific **set of tenants/resources** and execution-time conditions.
4. Prevent the service from switching the action to `document.approve` or `membership.grantRole`.
5. Audit service identity, job/batch ID, source approval, resource, and outcome.

A client credentials token or workload identity may contain application permissions; do not assume they share the same semantics as delegated user scopes. **The callee distinguishes principal types and applies the appropriate policy.**

### Platform-wide service roles must be intentionally constrained

A backup or data migration system may genuinely need cross-tenant permissions, yet those rights require **dedicated service purpose**, isolation, retention, security review, auditing, and operational controls. Never use "internal service" as a shortcut to grant platform admin to every worker.

## 15. Confused deputy: when a privileged service is tricked into acting for a weak caller

**Confused deputy** occurs when a component with broad technical privileges executes a weak caller's request **without checking the constraints granted to that caller**.

### Export scenario

~~~text
Minh: viewer, only reads D-A1 in T-A.
Report Service: service account can call DocumentService
                with read access across multiple tenants.
Minh sends export request {documentId: D-B9}.
Report Service pushes D-B9 down to DocumentService.
DocumentService only checks serviceId=report-service.
=> D-B9 is returned via export.
~~~

**How to prevent:**

- Upstream checks `report.export` and validates the request before creating the workflow.
- STS/grant service only issues approved resources, never letting callers attach D-B9 arbitrarily.
- Downstream checks both **caller service** and **effective actor/source grant**, tenant, object, action, and fields.
- Storage/download still checks principal/recipient, never trusting job ID as an authorization secret.

### Never trust a header saying "from service A"

~~~http
GET /internal/documents/D-B9 HTTP/1.1
X-Internal-User: admin
X-Internal-Tenant: T-B
X-Caller-Service: report-service
~~~

Client-supplied headers carry zero authority. If infrastructure has a trusted ingress forwarding identity headers, inbound spoofing must be blocked and the application must not be reachable via paths bypassing the proxy/sidecar.

## 16. SoD, approvals, and multi-step commands

Microservice orchestration makes **separation of duties** easy to overlook. Example workflow:

~~~text
Expense API -> Approval Service -> Payment Service
~~~

Caller has `expense.submit`, Approval Service has approval-check rights, Payment Service has disbursement credentials. **Do not infer**:

~~~text
submit expense => approve expense => execute payment
~~~

Steps require separate actions and events/decisions:

~~~text
expense.submit:
  creator allowed to submit

expense.approve:
  approver role, not creator, amount threshold,
  active case and step-up

payment.execute:
  approved expense with verified approval provenance,
  payment role/service grant, max amount/currency/recipient,
  idempotency and audit
~~~

A forged `expense.approved` event is not grounds to transfer money. Payment Service must authenticate producer/provenance, link the real decision, and check business policy; **mTLS between services does not confirm a transaction was properly approved**.

## 17. Synchronous RPC: every service has its own checkpoint

A gRPC/HTTP call from Report Service to Document Service can be protected in layers:

~~~text
Report Service
  |
  | TLS/mTLS (service authentication)
  | delegated credential (actor + audience + scope)
  v
Document API transport adapter
  1. verify workload identity
  2. verify delegation credential, caller binding
  3. map RPC method -> document.readForExport
  4. resolve document and membership
  5. evaluate policy
  6. project allowed fields and query tenant scoped
  v
Document Repository
~~~

Request deadlines, timeouts, and retries must match risk. If PDP/PIP is unavailable or credentials cannot be verified, **never fall back to Allow because "this is internal traffic"**.

### Direct RPC must not bypass controller guards

If only `GET /documents/:id` middleware checks permissions while gRPC `DocumentService.GetDocument` or repository methods are called directly, bypass occurs. Place policy at the **domain command/query boundary** or shared service method used by all transports, paired with ingress defense-in-depth.

## 18. Asynchronous jobs: permissions at enqueue vs. execution time

Example:

~~~text
T1: Lan is allowed to export D-A1; Report API enqueues job.
T2: Lan loses project membership or D-A1 becomes classified.
T3: Worker runs 20 minutes later with service credentials.
~~~

A job valid at T1 **is not automatically** valid at T3. Make an explicit choice:

- **Current-authority:** reauthorize when the worker executes/delivers, suitable for sensitive data.
- **Approved snapshot capability:** workflow is locked with explicit scope/TTL and policy allows execution within that window, with a revocation strategy and auditing.

**Never place `{"authorized":true}` from the client or plaintext user tokens in the queue as an authorization-free pass.**

### Server-created job metadata

~~~json
{
  "jobId": "JOB-501",
  "createdByActorId": "user-lan",
  "executingServiceId": "report-worker",
  "verifiedTenantId": "T-A",
  "canonicalAction": "report.export",
  "resourceIds": ["D-A1"],
  "allowedFields": ["title", "status"],
  "grantReference": "DG-101",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z",
  "policyVersion": "report-export.v3"
}
~~~

This metadata must be **created by a trusted API and integrity-protected in the queue/job store**; merely having the word `verified` does not make it trustworthy. The worker must verify job source, effective actor or service principal, tenant, scope, expiry, real document, and current permissions under the chosen model.

### A queue consumer having topic read access is not enough

Kafka/AMQP ACLs protect queue/topic read access. The consumer still must check **event/job provenance and domain authorization**, because forged events, replays, compromised producers, or cross-tenant mixed messages can trigger unauthorized commands.

## 19. Event-driven authorization and replay

A consumer receives:

~~~json
{
  "eventType": "membership.roleGranted",
  "tenantId": "T-A",
  "actorId": "admin",
  "targetUserId": "attacker",
  "roleId": "tenant-admin"
}
~~~

If the consumer merely inspects the event type and creates a role assignment, anyone with publish rights on a misconfigured topic can cause privilege escalation.

### Protecting producers and events

- Authenticate the service producer using allowed channels/credentials.
- Verify event schema, type, issuer/producer, and tenant/resource binding.
- Link the event to a **Permitted business transaction/approval/grant record**.
- Distinguish **fact events** from **commands requesting mutation**; never treat arbitrary messages as authority.
- Restrict subscribers/consumers by tenant/topic/field, DLQ, and replay window.
- Maintain appropriate idempotency/ordering/sequencing or transaction/fencing.
- Audit producer identity, effective actor, event ID, and execution outcome.

### Replay does not automatically grant current authority

An old, once-valid event is not allowed by default to re-execute after roles are revoked, approvals expire, or workflows complete. Consumers must define explicit replay semantics and avoid duplicate side effects.

## 20. Retries, timeouts, and partial failures must not "relax" permissions

In distributed systems, downstream may time out after committing. A retry must never:

- Skip authz because the previous request "probably checked it".
- Use a broad service account to "rescue" the workflow.
- Re-send raw data whose access was revoked.
- Create two payments or two role grants due to missing idempotency.

### States to distinguish

| Outcome | Authorization | Execution |
| --- | --- | --- |
| Invalid token | No basis of authority | Do not invoke business command |
| PDP Deny/NotApplicable/Indeterminate | No Permit | Do not create side effects |
| Permit, transaction conflict | Had Permit at check | Did not commit, report conflict |
| Permit, commit succeeded, response timeout | Permission at commit succeeded | May have committed; requires idempotency/reconciliation |
| Worker retry after revocation | Depends on current/snapshot policy | Do not proceed by default |
| Event published, consumer error | Event exists | Handle repeats, ack/commit, and audit |

**Fail closed does not mean every error returns 403**; responses may be 401, 403, 404, 409, 412, 503 per contract. The core invariant is **do not execute without a final Permit**.

### Transactional outbox and Saga

Transactional outbox ties DB changes to event creation; Sagas coordinate multi-step workflows/compensation, yet **they do not replace authorization at each step**. Compensation is also a **sensitive action**: refunding money, revoking roles, or deleting files requires its own service permission/transaction provenance.

## 21. Building an authorization contract for downstream

Do not call downstream using a contract like:

~~~http
GET /internal/documents/D-A1 HTTP/1.1
X-User-Id: user-lan
X-Is-Admin: true
X-Tenant-Id: T-A
~~~

Instead, the caller must send credentials with **verified provenance**, while the request states only **resource, fields, and parameters**:

~~~text
Transport:
  mTLS workload identity = report-service

Delegated credential (STS-signed / trusted introspection):
  issuer = trusted-authorization-service
  audience = document-api
  effective actor = user-lan
  authorized caller = report-service
  operation = document.readForExport
  tenant = T-A
  resource = D-A1
  fields <= {title,status}
  expires <= 5 minutes
  grantId = DG-101

RPC request:
  documentId = D-A1
  fields = {title,status}
~~~

**Note:** "fields", "caller", and "grant ID" are not mandatory standard claims of every OAuth token. This is an **illustrative application contract**; credentials may be issued as opaque tokens, JWT capabilities, or grant-store references. Security comes from **issuance origin, verification, binding, and enforcement**, not property names.

### A context-rich decision

~~~text
decide(
  subject = {
    callingService: report-service,
    effectiveUser: user-lan,
    originatingClient: reporting-web
  },
  action = document.readForExport,
  resource = {tenant:T-A,document:D-A1,fields:[title,status]},
  context = {
    authenticatedWorkload:true,
    verifiedDelegation:DG-101,
    now:...,
    currentMembership:...,
    documentStatus:...,
    purpose:report-export,
    explicitDeny:false
  }
) -> Permit/Deny/Indeterminate + obligations
~~~

A Permit for `document.readForExport` only suffices to return the **allowed export DTO**, never granting `document.approve`, `document.delete`, or internal fields.

## 22. TypeScript: trusted data and decision outcomes

The example below models **a user exporting a document via `report-service`**. To make the lesson broadly applicable, distinguish:

- `VerifiedWorkload` created by an authentication adapter after verifying mTLS/service credentials.
- `VerifiedDelegation` created by an adapter after verifying token/capability/introspection and bindings.
- `Membership` and `Document` fetched from tenant-scoped IAM/PIP/database.
- `VerifiedContext` holding checked ABAC/deny/obligation conditions.

This is **pure policy logic**; cryptographic verification resides in real adapters and must never be skipped in implementation.

~~~ts
type DownstreamAction =
  | "document.readForExport"
  | "document.updateContent"
  | "document.approve";

type ExportField = "title" | "status";
type Role = "viewer" | "editor" | "exporter";

type VerifiedWorkload = {
  serviceId: string;
  authenticated: true;
};

type VerifiedDelegation = {
  issuer: string;
  audience: string;
  callingServiceId: string;
  effectiveUserId: string;
  tenantId: string;
  action: DownstreamAction;
  resourceId: string;
  allowedFields: readonly ExportField[];
  notBeforeMs: number;
  expiresAtMs: number;
  grantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  title: string;
  status: "draft" | "approved" | "archived";
  classification: "normal" | "restricted";
  version: number;
  riskNote: string | null;
};

type VerifiedContext = {
  nowMs: number;
  verifiedTenantId: string;
  serviceGrantActive: boolean;
  delegationGrantActive: boolean;
  explicitDeny: boolean | null;
  mandatoryAuditReady: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string; allowedFields: readonly ExportField[] }
  | { effect: "Deny"; reasonCode: string };

const TRUSTED_ISSUER = "https://identity.example.test/";
const DOCUMENT_API_AUDIENCE = "document-api";
const READ_FOR_EXPORT = "document.readForExport";
~~~

**Never use TypeScript `authenticated: true` as security evidence.** That value may only be constructed after the adapter actually authenticates the workload; external callers must not pass JSON `{"authenticated":true}` into the domain service.

## 23. TypeScript: downstream policy combining service, user, and object

~~~ts
function decideReadDocumentForExport(input: {
  workload: VerifiedWorkload;
  delegation: VerifiedDelegation;
  membership: Membership | null;
  document: Document;
  requestedFields: readonly string[];
  context: VerifiedContext;
}): Decision {
  const {
    workload, delegation, membership, document,
    requestedFields, context
  } = input;

  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  // 1. Workload must be authenticated with the granted service ID.
  if (workload.authenticated !== true ||
      workload.serviceId !== "report-service" ||
      !context.serviceGrantActive) {
    return deny("WORKLOAD_NOT_AUTHORIZED");
  }

  // 2. Delegated credential must match issuer/audience/caller,
  //    be currently valid, and match canonical action/resource.
  if (delegation.issuer !== TRUSTED_ISSUER ||
      delegation.audience !== DOCUMENT_API_AUDIENCE ||
      delegation.callingServiceId !== workload.serviceId ||
      delegation.action !== READ_FOR_EXPORT ||
      !delegation.grantId ||
      !context.delegationGrantActive ||
      !Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(delegation.notBeforeMs) ||
      !Number.isSafeInteger(delegation.expiresAtMs) ||
      context.nowMs < delegation.notBeforeMs ||
      context.nowMs >= delegation.expiresAtMs) {
    return deny("DELEGATION_INVALID_OR_EXPIRED");
  }

  // 3. Tenant and object scope must match completely.
  if (context.verifiedTenantId !== delegation.tenantId ||
      document.tenantId !== delegation.tenantId ||
      document.id !== delegation.resourceId) {
    return deny("TENANT_OR_RESOURCE_SCOPE_MISMATCH");
  }

  // 4. Real user must still hold current domain permissions.
  if (!membership ||
      membership.userId !== delegation.effectiveUserId ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      !membership.roles.includes("exporter")) {
    return deny("EFFECTIVE_USER_EXPORT_PERMISSION_MISSING");
  }

  // 5. Object relation and classification are independent of token scope.
  if (document.ownerId !== delegation.effectiveUserId &&
      !document.readerIds.includes(delegation.effectiveUserId)) {
    return deny("OBJECT_RELATION_MISSING");
  }
  if (document.classification !== "normal" ||
      document.status === "archived") {
    return deny("DOCUMENT_NOT_EXPORTABLE");
  }

  // 6. Field scope exists in BOTH delegated grant and operation catalog.
  const supportedFields = new Set<string>(["title", "status"]);
  const grantFields = new Set<string>(delegation.allowedFields);
  if (requestedFields.length < 1 ||
      requestedFields.length > supportedFields.size ||
      new Set(requestedFields).size !== requestedFields.length) {
    return deny("INVALID_FIELD_REQUEST");
  }
  for (const field of requestedFields) {
    if (!supportedFields.has(field) || !grantFields.has(field)) {
      return deny("FIELD_SCOPE_NOT_ALLOWED");
    }
  }

  // 7. Never skip explicit deny or mandatory obligations.
  if (context.explicitDeny !== false ||
      !context.mandatoryAuditReady) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }

  return {
    effect: "Permit",
    ruleId: "delegated-export-read.v1",
    allowedFields: requestedFields as readonly ExportField[]
  };
}
~~~

### A decision checked at the callee

Even though the STS already issued a token for `D-A1`, Document Service still checks the `exporter` role, tenant, object ACL, classification, fields, and current policy. This prevents an old capability from becoming permanent permission after membership/ownership changes.

**Another model may also be valid:** If the system intentionally uses a **revocable snapshot capability** so a task can finish after a user leaves a project, the policy must specify the freeze timestamp, scope, TTL, and revocation. Never copy the `current membership` policy above verbatim into a snapshot system without evaluating business goals.

### Completeness of role checks

The `roles.includes("exporter")` rule is illustrative. Production may use permission catalogs, role hierarchies, ABAC cases, explicit denies, conditional project grants, and tenant-specific role assignments. **Never rely on global role names or unverified user claims.**

## 24. TypeScript: projection after Permit, never returning raw entities

~~~ts
type AuthorizedDocumentView = {
  id: string;
  fields: Partial<Pick<Document, ExportField>>;
};

function toAuthorizedExportView(
  document: Document,
  decision: Extract<Decision, { effect: "Permit" }>
): AuthorizedDocumentView {
  const fields: Partial<Pick<Document, ExportField>> = {};
  for (const field of decision.allowedFields) {
    if (field === "title") fields.title = document.title;
    if (field === "status") fields.status = document.status;
  }
  return { id: document.id, fields };
}
~~~

`riskNote` exists on the domain entity, yet is never returned to Report Service. An SQL `SELECT *` followed by serializing the raw object **can bypass field authorization even when the user has `document.read` permission**.

### Avoid "projecting after sending"

Unsafe:

~~~ts
const raw = await documentDb.findById(id);
await httpClient.sendToReportService(raw); // Data already crossed the boundary.
delete raw.riskNote;                      // Too late.
~~~

Instead, the callee runs the PDP, queries/derives authorized fields, and returns a DTO. For highly sensitive data, the DB query should also **SELECT only the required columns**, limiting leaks via logs/traces.

## 25. TypeScript: HTTP/gRPC PEP adapter at Document Service

~~~ts
async function readForExport(
  request: DownstreamRequest
): Promise<DownstreamResponse> {
  // verify* functions are executed by trusted adapters.
  // Never use request.body.workloadIdentity to decide.
  const workload = await verifyCallingWorkload(request);
  const delegation = await verifyDownstreamDelegation({
    request,
    expectedAudience: DOCUMENT_API_AUDIENCE,
    expectedCallerServiceId: workload.serviceId
  });

  const operation = READ_FOR_EXPORT; // Canonical at server.
  const query = parseExportReadRequest(request.body);

  // verifiedTenantContext verifies tenant via delegated credential
  // and service policy, never accepting arbitrary tenant headers.
  const tenantId = await verifiedTenantContext({
    workload, delegation, query
  });

  let facts: {
    document: Document | null;
    membership: Membership | null;
    serviceGrantActive: boolean;
    delegationGrantActive: boolean;
    explicitDeny: boolean | null;
    mandatoryAuditReady: boolean;
  };
  try {
    facts = await authorizationPip.loadCurrentFacts({
      serviceId: workload.serviceId,
      actorId: delegation.effectiveUserId,
      tenantId,
      documentId: query.documentId,
      grantId: delegation.grantId,
      action: operation
    });
  } catch {
    return serviceUnavailable(); // Fail closed.
  }
  if (!facts.document) return notFound();

  const decision = decideReadDocumentForExport({
    workload,
    delegation,
    membership: facts.membership,
    document: facts.document,
    requestedFields: query.fields,
    context: {
      nowMs: Date.now(),
      verifiedTenantId: tenantId,
      serviceGrantActive: facts.serviceGrantActive,
      delegationGrantActive: facts.delegationGrantActive,
      explicitDeny: facts.explicitDeny,
      mandatoryAuditReady: facts.mandatoryAuditReady
    }
  });
  if (decision.effect !== "Permit") {
    await recordDeniedAttemptBestEffort({
      serviceId: workload.serviceId,
      effectiveUserId: delegation.effectiveUserId,
      tenantId, documentId: query.documentId,
      reasonCode: decision.reasonCode
    });
    return forbiddenOrNotFound();
  }

  // Only build/return DTO after Permit.
  const view = toAuthorizedExportView(facts.document, decision);

  // If audit is an obligation, must commit/sink reliably before returning data
  // per contract; a readiness flag alone is insufficient.
  await commitMandatoryAccessAudit({
    workload, delegation, documentId: facts.document.id,
    ruleId: decision.ruleId,
    outcome: "AuthorizedRead"
  });
  return ok(view);
}
~~~

This is **pseudocode**, not a standalone runnable handler. `DownstreamRequest`, STS verifier, PIP, audit, response, and query parser must be implemented. In implementation, if `verifyCallingWorkload` or `verifyDownstreamDelegation` throws, middleware must return an error **without continuing the business action**; never use a global catch to fall back to `system-user` or read the DB.

### Security properties highlighted

1. **Caller does not choose action:** `READ_FOR_EXPORT` is fixed at the operation.
2. **Workload and delegated token must bind:** credentials meant for `report-service` cannot transfer to `unknown-worker`.
3. **Resource resolved within tenant:** do not use unrestricted `findById` and return responses before policy.
4. **Field scope filtered at both decision and serialization:** do not return the entire entity.
5. **Audit at the right time:** if mandatory obligations are unmet, do not leak payloads.
6. **Error handling does not disclose out-of-scope resources:** choose 403/404 per privacy policy.

### Note on TOCTOU for reads

The illustrative handler may race between `loadCurrentFacts` and `ok(view)` if ACLs/resources change. For sensitive documents, use snapshot/revalidation/lease/version consistency per risk, or return **ID-only** and require Report Service to re-fetch under use-time authorization. Function structure alone does not eliminate all races.

## 26. SQL: data and tenant boundaries at the resource-owning service

A Document Service may use PostgreSQL with **tenant-scoped composite keys**. This schema serves the example and does not replace a policy engine.

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft','approved','archived')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    version BIGINT NOT NULL DEFAULT 1,
    risk_note TEXT,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE service_document_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    service_id TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, document_id, service_id, action),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_document_read_grants_actor
    ON document_read_grants (tenant_id, user_id, status);

CREATE INDEX idx_service_grants_lookup
    ON service_document_grants
       (service_id, tenant_id, action, expires_at);
~~~

### Meaning of keys and scopes

- `documents(tenant_id,id)` forces the repository to locate the exact document within the tenant.
- `document_read_grants` represents object-level ACLs; requires current active status.
- `tenant_role_assignments` prevents a user role in one tenant from applying in another tenant.
- `service_document_grants` constrains the **workload** to an action/document/tenant tuple with expiry.
- Actor STS/delegation grants may live in **another IAM/service**, not automatically appearing in this schema.

**Note:** Allowing direct `tenant_id` updates can break integrity and tenant isolation. Ownership/tenant transfers must be dedicated business commands with policy, transactions, and auditing.

## 27. SQL: read-for-export queries must restrict all three parties

Query selects only columns needed for export:

~~~sql
SELECT d.id, d.title, d.status, d.version
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :effective_user_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.classification = 'normal'
  AND d.status <> 'archived'
  AND (
    d.owner_id = :effective_user_id
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS rg
      WHERE rg.tenant_id = d.tenant_id
        AND rg.document_id = d.id
        AND rg.user_id = :effective_user_id
        AND rg.status = 'active'
    )
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :effective_user_id
      AND ra.role_id = 'exporter'
      AND ra.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM service_document_grants AS sg
    WHERE sg.tenant_id = d.tenant_id
      AND sg.document_id = d.id
      AND sg.service_id = :verified_calling_service_id
      AND sg.action = 'document.readForExport'
      AND sg.status = 'active'
      AND sg.expires_at > CURRENT_TIMESTAMP
  );
~~~

**This is defense-in-depth in the data layer**, not the entirety of authorization:

- Service identity in `:verified_calling_service_id` must come from an mTLS/workload verifier.
- `:effective_user_id` comes from the authenticated delegated credential, never the body.
- `:verified_tenant_id` must match the tenant of the delegation and document.
- SQL does not automatically check JWT signature, audience, token type, action binding, field scope, external step-up/case/explicit deny, or audit obligations.
- If roles/ACLs/grants reside in external IAM, queries may need PIP/PDP or a synchronized replica with defined freshness.
- May return **0 rows** due to lack of permission or missing resource; HTTP/gRPC errors should not leak the difference outside policy.

### Never return the entire entity and filter afterward

~~~sql
-- WRONG for report flow if it leaks the risk_note field:
SELECT * FROM documents
WHERE id = :document_id;
~~~

Even if an intermediate service does not intend to display `risk_note`, letting it receive that field can expose it later via logs, traces, caches, or future bugs.

## 28. SQL: downstream write commands need conditional transactions

Suppose Approval Service calls Document Service to approve a document. Document Service must still check SoD, tenant, status, and user permissions:

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND d.owner_id <> :effective_approver_id
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :effective_approver_id
      AND m.status = 'active'
      AND ra.role_id = 'approver'
      AND ra.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM service_document_grants AS sg
    WHERE sg.tenant_id = d.tenant_id
      AND sg.document_id = d.id
      AND sg.service_id = :verified_calling_service_id
      AND sg.action = 'document.approve'
      AND sg.status = 'active'
      AND sg.expires_at > CURRENT_TIMESTAMP
  )
RETURNING d.tenant_id, d.id, d.status, d.version;
~~~

**This is a specific policy example, not a universal document approval flow for all apps.** It assumes approval for documents in `draft`, barring owners from self-approving; another domain might require `pending` and distinguish `createdBy` rather than `ownerId`. Real applications must use statuses/SoD matching the workflow, e.g., `createdBy <> approverId`, approval cases, amount thresholds, and step-up.

### Layers missing from SQL

Before running the query, the PEP must verify **delegation intended for Document Service and action approve**, workload identity, case/step-up, explicit deny, policy version, and audit requirements. Never assume "SQL returned a row" suffices to prove all obligations were met.

### Transactions and races

If a user role is revoked **concurrently** with the `UPDATE`, an `EXISTS` clause inside one transaction does not automatically guarantee all immediate-revocation models: PostgreSQL MVCC/locking/isolation and permission-change flows must be designed explicitly. When permissions live in external IAM, TTL, version checks, locks/protocols, or a reviewed stale SLA are needed. If `UPDATE` returns 0 rows, **never report business success**.

### Never perform side effects before the decision

If the approve command also emits a `document.approved` event, tie the outbox/audit to the commit instead of publishing first and checking permissions afterward. Event producers must never let downstream consumers think approval succeeded when the transaction rolled back.

## 29. Caching permissions and data across multiple services

Caches may reside at the Gateway, Report Service, Document Service, authz service, Redis, or CDN. Each cache requires **exact permission scoping**:

| Cache | What it can store | Risk |
| --- | --- | --- |
| Authentication cache | Token active, issuer/audience, subject | Token revoked yet cache remains active |
| PIP cache | Roles, memberships, ACLs, owner, classification | Policy evaluated on stale facts |
| PDP decision cache | Permit/Deny for subject/action/resource/context | Permit for D-A1 applied to D-B9 |
| Domain response cache | Document/field view | Restricted fields leak across users/clients/tenants |
| Job permission cache | Grant/allowed scope at enqueue | Worker uses stale authority after revocation |

### Never use overly coarse cache keys

~~~text
WRONG:
  decision: "document.readForExport" -> Permit
  response: "document:D-A1" -> all fields

Required corresponding bindings:
  actor/effective subject
  caller service & intended audience
  action
  tenant + document
  field set/classification
  role/grant/resource/policy versions
  context/purpose and expiry
~~~

Not every attribute must sit directly inside the key; short TTLs, version stamps, invalidation, or **no caching** for sensitive actions can be used. However, authorization conditions must never disappear for performance.

### Revoked permissions across multiple services

~~~text
T1: Lan has exporter role and read ACL on D-A1.
T2: Report Service caches Permit for D-A1.
T3: Admin revokes exporter role or ACL.
T4: Export Worker uses stale cache and returns report.
~~~

If policy requires current authority, **revalidation** at execution/delivery time or version/invalidation/fencing meeting the SLA is required. Never claim instant revocation if queues/sockets/caches can still hold data.

## 30. Cross-service TOCTOU and consistency

**Time-of-check/time-of-use** in microservices is more complex than in a single transaction because facts are distributed:

~~~text
T1: Report Service checks Lan has export permission on D-A1.
T2: STS issues delegated credential scoped to D-A1, TTL 5 minutes.
T3: D-A1's owner changes; Lan's role is revoked.
T4: Document Service receives the old call.
T5: Report Worker writes file to storage and sends link.
~~~

If every layer merely trusts a Permit from T1, an unexpired token can allow leakage after revocation.

### Strategies

1. **Re-check permissions near point of use:** Document Service checks actor, owner/ACL, and classification on read; Download API re-checks before serving the file.
2. **Grant/resource versions:** Delegated credentials or grant stores carry versions; callee compares against current versions.
3. **Bounded TTL:** Limit the staleness window and block retries with expired grants.
4. **Transactions/conditional DML:** On writes, enforce owner/role/status/version at commit.
5. **Revocation notifications:** Caches/subscriptions/jobs are canceled or invalidated when IAM/resources change.
6. **Data minimization:** When sent data cannot be recalled, return only minimal fields/resources.
7. **Policy specifying timing checkpoints:** Specify whether rights are evaluated at enqueue, execution, or delivery, with concrete revocation SLAs.

**There is no default "distributed transaction" just because all services use gRPC.** If business logic requires atomicity across multiple DBs, choose a protocol/saga/outbox/idempotency and evaluate consistency levels, rather than dropping downstream authorization.

### Checking at file delivery time

An export job may be valid when run, yet the user loses access before downloading. File links often remain downloadable until expiry if a signed URL was issued. For sensitive data, prefer a **Download API with a PEP** and short-lived URLs, or a revocation/access control strategy on object storage.

## 31. Fail-closed, obligations, and distributed system failures

When PIP/PDP/STS cannot provide trusted facts, **never self-Permit**:

~~~ts
// UNSAFE
let allowed = true;
try {
  allowed = await authz.canReadForExport(input);
} catch {
  logger.warn("authz unavailable, continuing");
}
if (allowed) {
  return await documentService.getAnyDocument(id);
}
~~~

Safer:

~~~ts
const decision = await authz.evaluate(input).catch(() => ({
  effect: "Indeterminate" as const
}));
if (decision.effect !== "Permit") {
  throw new AuthorizationUnavailableOrDeniedError();
}
// Execute only when remaining required obligations and transaction guards are met.
~~~

In production, distinguish `Deny` from `Indeterminate` for accurate responses/telemetry, yet neither **proceeds** with the command.

### Common obligations

- **Durable auditing** before/with sensitive actions.
- **Field masking** prior to returning data.
- **Step-up/MFA** or active approval/case.
- **Rate/volume limits** for exports.
- **Watermarking/retention** for files or reports.
- **No-store/cache headers** as appropriate.
- **Dual control/SoD** before role grants or payments.

A boolean `auditReady=true` or `approved=true` from the body does not satisfy an obligation. The PEP must **enforce the obligation** or obtain trusted evidence per policy.

### HTTP/gRPC status is not the final decision

| Failure | Safe behavior |
| --- | --- |
| Invalid token/issuer/audience | Reject authentication, do not use claims |
| Service not allowed to call operation | Deny, do not fetch data |
| Delegated token lacks scope/resource | Deny exact action/resource |
| Caller has permission, user does not | Deny (if acting-on-behalf policy requires both) |
| User has permission, service does not | Deny |
| PIP/PDP/STS timeout | Do not execute; appropriate service error |
| DB 0 rows/transaction conflict | Do not report success; audit outcome separately |
| Commit succeeded, response timed out | Check idempotency/reconcile, never retry blindly |
| Stale cached Permit | Revalidate/version/invalidate per SLA |

## 32. Cross-service auditing: who executed and why?

For multi-hop requests, recording only `actor=report-service` loses track of user Lan, whereas recording only `actor=Lan` hides which workload actually called Document Service.

An audit event should include:

~~~json
{
  "event": "authorization.downstream_decision",
  "traceId": "trace-501",
  "spanId": "span-doc-3",
  "initiatingActorId": "user-lan",
  "effectiveSubjectId": "user-lan",
  "callingServiceId": "report-service",
  "originatingClientId": "reporting-web",
  "tenantId": "T-A",
  "action": "document.readForExport",
  "resourceId": "D-A1",
  "requestedFields": ["title", "status"],
  "delegationGrantId": "DG-101",
  "audience": "document-api",
  "policyId": "delegated-export-read.v1",
  "effect": "Permit",
  "executionOutcome": "AuthorizedRead",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### Decision differs from execution outcome

~~~text
Document PDP: Permit
DB query: 0 rows because ACL just changed
ExecutionOutcome: NotFoundOrConflict, not Succeeded.

Document PDP: Deny
ExecutionOutcome: NotExecuted, no data sent.

Export Worker: file written successfully
Download API: recipient revoked
Download ExecutionOutcome: Denied, even though job Succeeded.
~~~

Each hop can emit its own audit event. Correlation IDs/trace IDs link the chain, **but never use trace IDs as bearer credentials** or bases for Permit.

### Never log secrets into logs and traces

Avoid access tokens, refresh tokens, client secrets, private keys, session cookies, full delegated credentials, raw `riskNote`, or full restricted payloads. You may log **grant IDs, safe token hashes/key IDs when needed, policy versions, minimal scope names, and tenant/resource IDs** under audit access controls and retention.

### Operational metrics

- Count of requests rejected due to wrong audience/caller/delegation.
- Count of cross-tenant/object attempts downstream.
- Count of token exchange requests asking for broader scope than granted.
- Count of service principals lacking grants for actions/resources.
- Count of downstream calls missing PEP/canonical action metadata.
- Count of PDP/PIP/STS failures and fail-closed rate.
- Count of workers/exports/downloads using stale permissions after revocation.
- Count of SQL `UPDATE`s returning 0 rows yet API reporting success — target **0**.
- **Count of unauthorized data/side effects must be 0** per policy.

## 33. Downstream authorization scenario matrix

**Fixture:**

~~~text
Tenant T-A:
  Lan: exporter, owner D-A1, normal, draft
  Minh: viewer, no export permission
  Hà: exporter, has read ACL on D-A2

Tenant T-B:
  Hoa: exporter, owner D-B9

Documents:
  D-A1 — T-A, owner Lan, normal
  D-A2 — T-A, owner Minh, normal
  D-A3 — T-A, owner Lan, restricted
  D-B9 — T-B, owner Hoa, normal

Services:
  report-service: allowed to call document.readForExport with valid grant
  unknown-worker: no grants
  retention-worker: only has dedicated service-only purge policy

Delegation DG-101:
  effectiveUser=Lan
  callingService=report-service
  audience=document-api
  tenant=T-A
  document=D-A1
  action=document.readForExport
  fields={title,status}
  TTL 5 minutes
~~~

| Downstream call | Result | Reason |
| --- | --- | --- |
| Report Service reads `D-A1` with DG-101, Lan still authorized | **Permit** | Workload, delegation, tenant, object, and fields are all valid |
| Report Service uses DG-101 to read `D-B9` | **Deny** | Resource/tenant mismatch |
| Report Service uses DG-101 to read `D-A2` | **Deny** | Resource not in grant |
| Report Service uses DG-101 to call approve | **Deny** | Wrong canonical action |
| Report Service requests `riskNote` field | **Deny** | Field not in allowlist/grant |
| Unknown-worker reuses DG-101 | **Deny** | Wrong caller binding |
| Token meant for `report-api` sent to `document-api` | **Deny** | Wrong audience |
| Delegation expired/revoked | **Deny** | Grant lifecycle |
| Lan's exporter role revoked before downstream read | **Deny** | Current user permission |
| Lan is no longer owner/reader ACL of D-A1 | **Deny** | Current object relation |
| D-A1 changed to `restricted` | **Deny** per sample policy | Classification |
| Lan's membership suspended | **Deny** | Tenant membership |
| Valid service identity only, no delegation | **Deny** for OBO route | Missing effective authority |
| Valid delegation only, workload unauthorized | **Deny** | Missing workload permission |
| Body self-sends `X-User=admin` | **No privilege elevation** | Untrusted header |
| Report Service holds unverified issuer token | **Unauthenticated** | Decoding JWT alone is insufficient |
| Worker enqueue valid, job runs after revocation | **Recheck or explicit snapshot policy** | Do not default to stale permissions |
| R2 changes owner between PDP check and commit | **No unauthorized commit** | Consistency/TOCTOU |
| Read list spanning multiple tenants | **Filter permissions before counts/fields** | BOLA/metadata leakage |
| PDP/PIP/STS timeout | **Do not execute** | Fail closed |
| Data returned from another actor's cache | **Deny/never use wrong cache** | Scope/binding |
| File exported, user loses rights before download | **Separate downstream download policy** | Job success does not mean permanent download rights |
| Forged approve event published | **No state change** | Producer/approval provenance |

### Do not interpret "Permit" as total permission

A Permit for reading `title,status` on `D-A1` only yields a response like:

~~~json
{
  "id": "D-A1",
  "fields": {
    "title": "Plan",
    "status": "draft"
  }
}
~~~

It does not allow the service to read `riskNote`, approve the document, change the owner, switch tenants, or emit an unprotected export file.

## 34. TypeScript unit tests with `node:test`

Assume the `type` definitions and `decideReadDocumentForExport`, `toAuthorizedExportView` from sections 22–24 are exported from a policy module. The tests below **mock adapter-verified identity/delegation** to focus on domain decisions; they do not replace integration tests for token verifiers.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;

const workload: VerifiedWorkload = {
  serviceId: "report-service",
  authenticated: true
};

const delegation: VerifiedDelegation = {
  issuer: TRUSTED_ISSUER,
  audience: DOCUMENT_API_AUDIENCE,
  callingServiceId: "report-service",
  effectiveUserId: "lan",
  tenantId: "T-A",
  action: "document.readForExport",
  resourceId: "D-A1",
  allowedFields: ["title", "status"],
  notBeforeMs: now - 1_000,
  expiresAtMs: now + 60_000,
  grantId: "DG-101"
};

const membership: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["exporter"]
};

const document: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "lan",
  readerIds: [],
  title: "Plan",
  status: "draft",
  classification: "normal",
  version: 1,
  riskNote: "Confidential audit finding"
};

const context: VerifiedContext = {
  nowMs: now,
  verifiedTenantId: "T-A",
  serviceGrantActive: true,
  delegationGrantActive: true,
  explicitDeny: false,
  mandatoryAuditReady: true
};

function decide(overrides: {
  workload?: VerifiedWorkload;
  delegation?: VerifiedDelegation;
  membership?: Membership | null;
  document?: Document;
  requestedFields?: readonly string[];
  context?: VerifiedContext;
} = {}): Decision {
  return decideReadDocumentForExport({
    workload: overrides.workload ?? workload,
    delegation: overrides.delegation ?? delegation,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    document: overrides.document ?? document,
    requestedFields: overrides.requestedFields ?? ["title", "status"],
    context: overrides.context ?? context
  });
}

test("right workload + delegation + tenant + owner + role = Permit", () => {
  const decision = decide();
  assert.equal(decision.effect, "Permit");
  if (decision.effect === "Permit") {
    assert.deepEqual(decision.allowedFields, ["title", "status"]);
  }
});

test("unknown workload cannot borrow delegated token", () => {
  assert.equal(decide({
    workload: { ...workload, serviceId: "unknown-worker" }
  }).effect, "Deny");
});

test("revoked or inactive service grant results in Deny", () => {
  assert.equal(decide({
    context: { ...context, serviceGrantActive: false }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, delegationGrantActive: false }
  }).effect, "Deny");
});

test("wrong issuer or audience token does not grant access", () => {
  assert.equal(decide({
    delegation: {
      ...delegation, issuer: "https://untrusted.example.test/"
    }
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, audience: "report-api" }
  }).effect, "Deny");
});

test("delegation caller binding mismatching workload results in Deny", () => {
  assert.equal(decide({
    delegation: {
      ...delegation, callingServiceId: "another-service"
    }
  }).effect, "Deny");
});

test("delegation lacking exact action cannot be used for export-read", () => {
  assert.equal(decide({
    delegation: { ...delegation, action: "document.approve" }
  }).effect, "Deny");
});

test("delegation cannot expand to another resource", () => {
  assert.equal(decide({
    document: { ...document, id: "D-A2" }
  }).effect, "Deny");
  assert.equal(decide({
    document: { ...document, tenantId: "T-B" }
  }).effect, "Deny");
});

test("tenant context differing from delegation is forbidden", () => {
  assert.equal(decide({
    context: { ...context, verifiedTenantId: "T-B" }
  }).effect, "Deny");
});

test("expired or not-yet-valid delegation results in Deny", () => {
  assert.equal(decide({
    delegation: { ...delegation, expiresAtMs: now }
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, notBeforeMs: now + 1 }
  }).effect, "Deny");
});

test("effective user without exporter role results in Deny", () => {
  assert.equal(decide({
    membership: { ...membership, roles: ["viewer"] }
  }).effect, "Deny");
  assert.equal(decide({
    membership: { ...membership, status: "suspended" }
  }).effect, "Deny");
  assert.equal(decide({ membership: null }).effect, "Deny");
});

test("cannot use another user's membership", () => {
  assert.equal(decide({
    membership: { ...membership, userId: "minh" }
  }).effect, "Deny");
});

test("losing ownership and ACL results in Deny despite unexpired token", () => {
  assert.equal(decide({
    document: { ...document, ownerId: "hoa", readerIds: [] }
  }).effect, "Deny");
  assert.equal(decide({
    document: {
      ...document, ownerId: "hoa", readerIds: ["lan"]
    }
  }).effect, "Permit");
});

test("restricted classification or archived document results in Deny", () => {
  assert.equal(decide({
    document: { ...document, classification: "restricted" }
  }).effect, "Deny");
  assert.equal(decide({
    document: { ...document, status: "archived" }
  }).effect, "Deny");
});

test("new or out-of-grant fields cannot be exported", () => {
  assert.equal(decide({
    requestedFields: ["title", "riskNote"]
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, allowedFields: ["title"] },
    requestedFields: ["title", "status"]
  }).effect, "Deny");
});

test("duplicate fields or empty field requests are rejected", () => {
  assert.equal(decide({
    requestedFields: ["title", "title"]
  }).effect, "Deny");
  assert.equal(decide({
    requestedFields: []
  }).effect, "Deny");
});

test("explicit Deny, unknown, or missing audit never Permits", () => {
  assert.equal(decide({
    context: { ...context, explicitDeny: true }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, mandatoryAuditReady: false }
  }).effect, "Deny");
});

test("projection does not leak riskNote or raw entity", () => {
  const decision = decide({ requestedFields: ["title"] });
  assert.equal(decision.effect, "Permit");
  if (decision.effect !== "Permit") return;
  const view = toAuthorizedExportView(document, decision);
  assert.deepEqual(view, {
    id: "D-A1",
    fields: { title: "Plan" }
  });
  const body = JSON.stringify(view);
  assert.equal(body.includes("Confidential audit finding"), false);
  assert.equal(body.includes("riskNote"), false);
  assert.equal(body.includes("status"), false);
});
~~~

### Logic tests do not prove real identity

In unit tests, `VerifiedDelegation` is built from fixtures. That **does not verify JWT signatures, mTLS, JWKS, token exchange/STS, middleware header sanitization, or database transactions**. Integration tests using real tokens/credentials from a test issuer and real call graphs are required.

## 35. Integration tests: across Gateway, RPC, queues, and storage

**Do not test only controllers or pure policies.** Downstream authorization often breaks due to mismatches across transport, identity propagation, deployment, caching, workers, or databases.

### Negative test matrix

| Test | Behavior that must be blocked | Evidence to collect |
| --- | --- | --- |
| Client bypasses UI, calls Report API directly | User lacking export creates no job | No job/export/file |
| Gateway receives spoofed `X-User-Id: admin` header | Header does not elevate privileges | Subject from verified token |
| Internal connection missing mTLS/workload token | Caller is not authenticated | Domain method not called |
| Unknown service uses `report-service`'s token | Wrong caller binding | No payload |
| JWT has valid signature yet wrong `aud` | Token confusion | Deny before object read |
| Token `aud=document-api` yet different scope | Wrong action | No action fallback |
| Source token `reports.export` forwarded directly | Not accepted as Document API token | Deny or valid exchange |
| Delegated token for D-A1 requests D-B9 | Cross-resource | No DB rows, no DTO |
| Delegated token for T-A requests T-B | Cross-tenant | No T-B access |
| User's exporter role revoked | Stale user authority | No payload exported |
| Service grant revoked | Stale workload authority | Deny |
| Delegation expired/revoked | Stale delegation | Old token unusable |
| Object owner/ACL changed | BOLA | Does not proceed under current policy |
| `riskNote` field requested | Field-level leak | Field absent from response/traces |
| Service DB returns raw entity | Excessive data exposure | Inspect serialized bytes |
| Worker uses `authorized=true` from job body | Forged queue metadata | No export created |
| Worker runs after role revocation | Stale job permission | No leak per policy |
| Download link used after revocation | Stale download | Deny or defined TTL strategy |
| Forged Kafka `membership.roleGranted` event | Unauthorized command | No role created |
| Right approve role, approver is creator | SoD | No approval |
| Valid mTLS yet missing delegation token | Confused deputy | Deny user-only route |
| Calling GraphQL/gRPC instead of REST | Route bypass | Same domain policy |
| PIP timeout/introspection failure | Fail open | No data sent |
| Another user's authorization cache | Decision confusion | Never use out-of-scope Permit |
| Response cache contains restricted field | Data leakage | No unauthorized bytes returned |
| Commit succeeded, response timed out | Retry creates duplicate side effects | Idempotency/transaction outcome |
| Role revoked between check and commit | TOCTOU | No commit violating freshness policy |
| Multi-tenant list/count/filter query | Metadata leakage | Counts/fields match scope |

### Sending requests with test credentials

Example in an **authorized local/test environment**:

~~~http
POST /reports/exports HTTP/1.1
Authorization: Bearer <test-user-token>
Content-Type: application/json

{
  "tenantId": "T-A",
  "documentIds": ["D-B9"],
  "fields": ["title", "status", "riskNote"]
}
~~~

Whether sent from the official browser or an HTTP tool, Report API must verify user export rights, tenant/resource, and fields. Even if a request slips past Report API, Document Service must **Deny** based on verified delegation and domain policy.

### Multi-layer assertions

~~~text
External response:
  no unauthorized data/metadata;
  no erroneous HTTP 2xx.

Report DB / Queue:
  no job created with unauthorized scope;
  no fake "Succeeded" event/outbox.

Document DB:
  no row read/UPDATE outside tenant/object (via test instrumentation);
  no side effects without Permit.

Storage:
  no file/link created containing restricted fields.

Audit:
  accurate actor, calling service, audience, action, tenant,
  grantId, decision, execution outcome.

Cache:
  no Permit/response reused outside actor/service/resource/version.
~~~

**Observing HTTP 403 alone is insufficient** if Report Service already wrote a sensitive file or a worker sent an email before returning the error.

## 36. Fault injection and controlled race testing

### Failures to actively simulate

1. STS refuses to issue a token when requested scope exceeds source grant.
2. STS times out; Report Service does not fabricate an `allow=true` claim.
3. Document Service cannot fetch trusted JWKS/introspection.
4. Workload mTLS identity changes after a mesh rollout.
5. Attacker injects sidecar identity headers via a direct port.
6. IAM/PIP member lookup times out.
7. Mandatory audit sink fails to commit.
8. Database update returns 0 rows due to version conflict.
9. Role cache still holds stale version after revocation.
10. Queue executes job after expiry.
11. Worker loses network between file creation and audit.
12. Event publish succeeds while business transaction rolls back.
13. Request times out after committing and client retries.
14. GraphQL mutation or internal gRPC method skips the shared PEP.
15. Sender-constrained token used by a mismatched workload.

**Expectation:** Zero unauthorized data or side effects; when policy cannot be verified, requests/jobs fail closed. The system must emit telemetry distinguishing normal Denies from STS/IAM/PDP dependency failures.

### Race: ACL revoked between Permit and response

~~~text
1. Lan has exporter role + owner/ACL on D-A1.
2. Document Service loads current facts -> PDP Permit.
3. Pause right before SELECT/serialize response.
4. Admin revokes read ACL or changes D-A1 classification.
5. Let Document Service resume.
6. Under the system's consistency model,
   do not let sensitive payload escape past the committed revocation point.
7. Check data snapshot/version, audit, cache, and retries.
~~~

A mutex/transaction inside **one** DB cannot simultaneously guard every change in IAM, object storage, and other services. If immediacy cannot be guaranteed, define an **SLA stale window**, fetch-time reauthorization mechanisms, and document residual risk.

### Race: revocation between check and commit

~~~text
1. Hà has approve permission and step-up; document D-A1 is pending.
2. Approval Service PDP Permits.
3. Pause call before Document Service UPDATE.
4. R2 revokes approver role or changes document status, commits.
5. Resume UPDATE.
6. Conditional DML/permission version/locking blocks unauthorized commit.
7. Do not emit document.approved event if UPDATE affects 0 rows.
~~~

**Never use random sleeps to guess request ordering.** Barriers/hooks in the test harness make races reproducibly verifiable.

### Measuring revocation timing

~~~text
revokeCommittedAt
lastAllowedCallAt
lastQueuedJobAt
lastDocumentReadAt
lastDownloadAt
cacheInvalidationObservedAt
~~~

These timestamps verify actual revocation timing goals. Avoid claiming "instant revoke" if token caches, queues, or signed URLs do not support it.

## 37. Practice exercise: Report Service and Document Service

### Prompt

A multi-tenant application has:

~~~text
Tenant T-A:
  Lan: exporter, owner D-A1, normal, draft
  Minh: viewer, allowed to read D-A1 but not export
  Hà: exporter, owner D-A3 (restricted)

Tenant T-B:
  Hoa: exporter, owner D-B9

Services:
  Gateway
  Report Service
  Document Service
  Export Worker
  File Download Service

Grant DG-101:
  issuer=trusted-authorization-service
  caller=report-service
  audience=document-api
  user=Lan
  tenant=T-A
  document=D-A1
  action=document.readForExport
  fields=[title,status]
  expiresIn=5m
~~~

The current architecture has a flawed handler:

~~~ts
async function insecureReadDocument(request: any) {
  // Checks service named report-service, yet header can be spoofed.
  if (request.headers["x-caller-service"] === "report-service") {
    // Does not restrict tenant, owner, fields, or action.
    return database.findById(request.params.id);
  }
  throw new Error("Forbidden");
}
~~~

### Analysis questions

1. Why is `X-Caller-Service` not trustworthy authentication?
2. Even if mTLS authenticates real `report-service`, why does the handler still have BOLA/cross-tenant flaws?
3. Report Service receives a token with `aud=report-api`; should it forward it to Document Service?
4. At minimum, which attributes must a downstream credential bind?
5. If Lan only has the `exporter` role without owner/ACL on the target document, what is the result?
6. Why are `report.export` and `document.readForExport` not necessarily the same scope?
7. How do you distinguish user-delegated calls from service-only maintenance jobs?
8. If Document Service runs `SELECT *` and filters `riskNote` in Report Service, which boundary was violated?
9. If the user is revoked after enqueue, how should the worker behave under current-authority?
10. If the worker already created the file yet the user lost rights before download, what does Download Service need?
11. When PIP times out, can the system use a cached Permit without TTL?
12. Is a forged `document.approved` event enough for Payment Service to disburse funds?
13. Which SQL query checks tenant, actor export role, object ACL, and service grant?
14. Name a TOCTOU scenario where `@PreAuthorize` or Gateway checks alone are insufficient.
15. Write at least 12 negative tests and assertions across DB, queue, storage, response, and audit.

### Suggested solutions

**1–3.** Headers can be spoofed; mTLS only proves the caller is a workload, not user/resource rights. Wrong-audience tokens must not be used at Document API; use delegated credentials/token exchange or policy-compliant service grants.

**4–6.** Need caller binding, effective actor, tenant, action, resource, audience, expiry, provenance, fields, and revocation strategy. Upstream scope authorizes requesting the workflow; downstream operation is a restricted capability serving that workflow.

**7–8.** User-delegated calls have an effective user and current role/object policy; service-only calls have dedicated service principals/grants. Downstream must mask/project before data crosses the boundary.

**9–11.** Workers reauthorize or use snapshot capabilities with clear policies, never trusting a job `authorized` flag. Downloads need a PEP at user fetch time. PDP/PIP failures must never Permit, and caches require freshness.

**12–14.** Consumers must verify producer/approval transactions and domain actions. Refer to section 27 for SQL; sections 30/36 for TOCTOU.

**15.** Test the cases from section 35, prioritizing wrong audience, wrong service, wrong resource/tenant, missing user permission, stale grants, field leakage, and side effects on Deny.

### Lab exercise: refactoring in a test environment

Create two operations:

~~~text
POST /reports/exports
  action: report.export
  principal: authenticated user

DocumentService.ReadForExport
  action: document.readForExport
  principal: authenticated workload + verified delegation
~~~

Implement:

1. Define policies for service principal, effective user, resource, tenant, fields, TTL, and deny.
2. Map actions on the server instead of reading them from the body.
3. Write adapters verifying workload and downstream credentials against a test issuer.
4. Load current membership, document, and grants from trusted PIP/DB.
5. Return only authorized DTOs, never serializing raw documents.
6. Persist jobs via a trusted queue and re-check at worker execution per policy.
7. Add SQL tenant/resource guards and optimistic versioning if write commands exist.
8. Create negative tests and verify all side effects.

**Passing criteria:** Callers cannot escalate permissions simply by passing IDs, tenants, headers, roles, actions, scopes, job flags, or wrong-audience tokens; **every downstream call requires a specific Permit by subject–action–resource–context**.

## 38. Downstream authorization review checklist

- [ ] Every service distinguishes **workload identity** from **end-user/effective subject identity**.
- [ ] Never treat private networks, service meshes, mTLS, or API Gateways as complete domain authorization.
- [ ] Distrust self-declared `X-User-Id`, `X-Role`, `X-Tenant`, or `X-Service`.
- [ ] Workload identity is verified; direct paths bypassing sidecar/ingress are blocked.
- [ ] Tokens are verified for exact issuer, signature/introspection, audience, type, expiry, and bindings.
- [ ] Never use ID tokens or tokens meant for service A as default authority at B.
- [ ] Delegation/token exchange/downscoping requires valid source grants and never escalates permissions.
- [ ] Caller service, effective actor, originating client, and grant provenance remain distinct.
- [ ] Service-only app permissions do not imply user-delegated permissions.
- [ ] Canonical action is selected at the downstream command/query, never taken from client body.
- [ ] Workloads may only invoke actions/resources/tenants inside **service grants**.
- [ ] Acting-on-behalf-of must hold authority for the effective actor under current policy or an explicit snapshot contract.
- [ ] Resource tenant is resolved from DB/PIP, never merely trusting tenant headers/tokens.
- [ ] Object owner/ACL/ReBAC and RBAC/ABAC/SoD are still checked at the data-owning service.
- [ ] Field-level projection/allowlisting happens **before data leaves downstream**.
- [ ] Services never return raw ORM entities, restricted fields, internal audit notes, or secrets.
- [ ] List/search/count/facet/export queries filter by permissions before aggregating/paginating.
- [ ] Bulk/multi-resource authorization is checked per item, never one Permit for an entire batch.
- [ ] All transports—REST/gRPC/GraphQL/WebSocket/queues—pass through appropriate domain PEPs.
- [ ] The same action has no bypass path via repositories, cron jobs, or workers.
- [ ] Tokens/capabilities bind audience, caller, action, resource, tenant, TTL, and revocation policy.
- [ ] Never forward bearer tokens across all services dropping audience or scope attenuation.
- [ ] Broad service accounts have explicit purposes, tenant/resource grants, audits, and boundaries.
- [ ] Consumers check producer/event provenance; forged events never create business privileges.
- [ ] Queued jobs have trusted actor/service/source grants; workers reauthorize per consistency policy.
- [ ] File/export downloads have dedicated authorization; signed URL TTLs/revocation are considered.
- [ ] JWT/PIP/PDP/response caches bind principal/action/tenant/resource/policy version with TTL/invalidation.
- [ ] Revoked tokens, roles, owners, classifications, policies, or service grants take effect within SLA.
- [ ] SQL queries are tenant-scoped; write commands use conditional DML/transactions/versions.
- [ ] Never run ID-only UPDATE/DELETE or report success when 0 rows were affected.
- [ ] SoD, approvals, step-up, cases, and obligations are enforced at the exact command/commit.
- [ ] Sagas/compensation/retries never skip authentication or create new permissions.
- [ ] Idempotency, transactional outbox, and audits distinguish Permit, commit, and delivery outcomes.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, and PDP/PIP/STS unavailable never execute.
- [ ] 401/403/404/409/503 are handled per API contract without leaking out-of-scope metadata.
- [ ] Traces/logs record real actor, workload, action, tenant, resource, grant, and outcome; never log tokens/secrets.
- [ ] Unit tests cover service/user/tenant/object/field/TTL/deny/obligations.
- [ ] Integration tests use real test tokens/workload identities to check signature/audience/binding.
- [ ] Fault injection tests caching/revocation, queues, timeouts, workers, files, and event provenance.
- [ ] Side-effect assertions verify DB, queues, events, storage, responses, caches, and audits—not just HTTP status.

## 39. Key takeaway

**Downstream authorization** ensures that **the service supplying data or executing a command verifies the call's permissions itself**, rather than blindly trusting intermediate services or the Gateway. As a request traverses microservices, you must preserve **real actor, workload identity, canonical action, tenant, resource, fields, context, grant provenance, lifetime, and revocation semantics**. mTLS, service meshes, and token signatures authenticate identity/channels; **they do not grant business permissions over all objects**. Wrong-audience token relays, self-declared headers, overbroad service accounts, workers trusting job flags, forged events, and stale Permit caches can all become **confused deputy**, BFLA, BOLA, or cross-tenant leakage. Downstream PEP/PDP/PIP must evaluate RBAC, ABAC, ownership/ReBAC, SoD, and field-level rules, using **data minimization**, **tenant-scoped SQL**, and **conditional transactions**; permissions must be re-checked under an explicit freshness model at worker execution, write time, or download time. Whenever facts are unverified or authorization services fail, the system must **deny by default / fail closed** and verify **zero unauthorized data or side effects**.
