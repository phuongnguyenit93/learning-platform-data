# Drawing and Reviewing Trust Boundaries

A SaaS system exposes an invoice export API. The development team says "the gateway already authenticated users, and everything behind the gateway is the internal network, so all services are trusted." However, a partner webhook can push events onto a queue, the worker uses a DB account reading every tenant, and PDF downloads serve straight from a CDN. The architecture diagram shows only a single green line from browser to API, so the remaining paths went undiscussed during review. When a forged event requests exporting another tenant's data, the system leaks information even though the main HTTP endpoint enforced permissions properly.

The issue is not merely "missing a diagram." The team **drew trust boundaries that failed to reflect actual paths and privileges**. A system can have many components, network zones, and service accounts; yet without documenting **where data comes from, why the receiver may trust it, and which controls apply at boundary crossings**, architectures easily harbor bypasses, privilege escalations, or cross-tenant leaks.

The lesson **"Drawing and Reviewing Trust Boundaries"** in the **Trust boundaries** chapter of the **Secure Design Principles** module shows how to create **data flow diagrams annotated with trust boundaries**, ask security questions for each crossing, hunt attack paths, pick control points, and build test suites proving the design. Its content ties directly to **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, attack surface reduction, and pre-deployment architecture decision evaluation.

**Practical goal:** Starting from a business feature, learners can map actors, processes, data stores, and ingress/egress flows; mark defensible trust boundaries; maintain a boundary crossing register; review against threat scenarios; and turn findings into controls backed by test evidence.

## 1. What Is a Trust Boundary?

A **trust boundary** is where data, commands, or control capabilities pass between two domains with **different assumptions, privileges, control levels, or authentication sources**. Upon crossing, the receiver must define **which assertions are accepted**, on what evidence, and what verification/limits are needed before use.

Common examples:

- User's browser → platform API: client controls the request and can spoof fields.
- Public API → internal service: gateway identity may be valid, yet business call permissions still need checks.
- Worker → multi-tenant DB: worker holds technical credentials; row-level access must still be constrained.
- Queue → privileged consumer: messages can be source-spoofed, replayed, or stale relative to current state.
- Backend → payment provider: sends data outside the organization and receives responses with separate trust levels.
- Plugin/extension → host API: lower-trust code requests operations exercising host privileges.
- CI/CD → production control plane: rights to alter code/configs indirectly convert into runtime privileges.

Boundaries do not necessarily align with a server, VLAN, namespace, firewall, or pair of microservices. **A single process can contain a logical boundary** between untrusted inputs and secret-using logic; **two distinct services can still sit in the same overly broad privilege domain** if sharing credentials.

### 1.1. There is no "absolute trust zone"

An internal service may be trusted for workload identity via mTLS yet **not** trusted that `tenantId` inside a message is valid. A validly signed webhook may be trusted for provenance/integrity, yet **not** automatically prove the transaction remains eligible for refund. A logged-in user does not automatically hold read access to every document.

Therefore, instead of slapping simplistic "trusted/untrusted" labels onto whole components, record **the specific property being trusted**:

| Property | Question | Appropriate evidence / control |
|---|---|---|
| **Identity** | Who actually sent it? | Verified session, workload identity, mTLS, source signature. |
| **Integrity** | Was the payload altered in transit? | TLS, MAC/signatures where needed, envelope verification. |
| **Authority** | What may the principal do on which object? | Authorization by subject, action, resource, tenant, and context. |
| **Freshness** | Is the information still valid at time of use? | Expiry, version/state checks, replay protection, revocation policy. |
| **Data provenance** | Who supplied owner, approved, or tenant fields? | Authoritative records, server-side metadata. |
| **Confidentiality** | Who may view the data/credentials? | Data minimization, encryption, IAM, and output filtering. |
| **Resources** | How much CPU/queue/DB can the sender consume? | Quotas, payload caps, backpressure, timeouts. |

**A control is meaningful only for the property it actually provides.** TLS protects transit channels, never replacing per-invoice authorization; you cannot infer an entire message is business-valid simply because the connection was encrypted.

## 2. Distinguishing Trust Boundaries from Network Boundaries and Module Boundaries

| Concept | Practical definition | Example | Misconception to avoid |
|---|---|---|---|
| **Network boundary** | Point limiting connectivity between networks/segments. | Firewall between Internet and service network. | All packets entering the internal network are trustworthy. |
| **Process/runtime boundary** | Separation of execution spaces or OS privileges. | Browser ↔ server, plugin process ↔ host. | Splitting processes automatically separates data privileges. |
| **Identity boundary** | One principal cannot assume another principal's identity. | Service A and Payment Worker hold different roles. | Services using mTLS share identical business permissions. |
| **Authorization boundary** | Action rights must be verified within scope. | Tenant A user cannot read tenant B invoices. | Successful login substitutes for all authorization checks. |
| **Data boundary** | Different data/key scopes or sensitivity levels. | PII ↔ public metrics; tenant A ↔ tenant B. | Sharing a DB prevents having data boundaries. |
| **Control-plane boundary** | Configuration/deployment rights differ from resource usage rights. | CI/CD deployer ↔ IAM/KMS policy admin. | Someone lacking DB rights cannot indirectly obtain DB data. |
| **Organizational/third-party boundary** | Data and control cross to another organization/vendor. | SaaS ↔ payment provider, analytics vendor. | Contracted integration means every callback is trustworthy. |

Many boundaries **overlap**. A request from tenant A to the backend crosses the client/server boundary while touching the authorization boundary against tenant B. When drawing, use multiple layers or edge labels; never cram everything into one "internal network" circle.

### 2.1. Data plane and control plane

- **Data plane** processes business requests/data: APIs, DBs, object storage, queues, workers.
- **Control plane** manages deployments, routing, IAM, secrets, key policies, monitoring, configuration rights, and automation.

A system with a well-segmented data plane that lets a CI/CD role deploy arbitrary code into a service holding payment keys still has a **boundary crossing via the control plane**. Reviews must examine indirect control edges too.

## 3. Selecting Scope and "Zoom Level" Before Drawing

Overly high-level diagrams showing only Browser → Backend → Database hide bypasses. Overly detailed function-level diagrams obscure full attack paths. An effective strategy is **multi-level drawing**:

1. **Context diagram:** system under review, users, partner orgs, vendors, and primary ingress/egress paths.
2. **Level-1 Data Flow Diagram (DFD):** APIs, services, queues, consumers, storage, policy/KMS, and major trust boundaries.
3. **Level-2 for sensitive features:** details of authentication, resource checks, job creation, event emission, retries, downloads, and error handling.

Zoom far enough that every **path capable of side effects or data disclosure** exposes an identifiable control point.

### 3.1. Scoping by business impact

Example review scope: "users generate and download tenant-scoped financial reports." Define explicitly:

- **Inputs:** user session, `reportId`, date range, export options.
- **Outputs:** PDF/CSV files, job status, email notifications, audit events.
- **Sensitive data:** invoice/customer details, amounts, PII.
- **Side effects:** creating jobs, reading DB, writing objects, issuing URLs, emailing files.
- **Temporarily out of scope:** separate payment processing logic; still mark indirect links via shared privileges if they open attack paths.

Scoping decisions must never hide **critical security dependencies** like IAM, DB roles, the control plane, or identity providers.

## 4. Basic Notation on a Security DFD

A DFD uses four element types:

| Element | Meaning | What to record |
|---|---|---|
| **External entity** | Actors, users, out-of-scope systems, or third-party services. | Actor name, organization, privilege level, and communication channel. |
| **Process** | Component processing or transforming data. | Execution identity, responsibilities, and side effects. |
| **Data store** | Where data, messages, or state reside. | Data types, owner, read/write rights, and retention. |
| **Data flow** | Path carrying data/commands between two elements. | Direction, protocol/method, credentials, payload, and trust crossing. |

**Trust boundaries** are usually drawn as enclosing lines around groups or dashed cuts across flows; mark **boundary IDs** and control points. Visual style matters less than **consistent explanation**.

Each arrow should describe the **actual information or command transferred**, not just "network connection." For instance, "export report request containing reportId" differs from "full access token forwarded to worker."

### 4.1. Mermaid for design and review

~~~mermaid
flowchart LR
    U["Tenant A user"]
    EXT["Partner / webhook"]
    subgraph EDGE["Boundary B1: Internet → API edge"]
      GW["Gateway: authentication"]
      API["Report API: resource authorization"]
    end
    subgraph SVC["Boundary B2: API → internal workload"]
      Q["Queue / outbox"]
      W["Export worker: dedicated identity"]
      P["Policy service"]
    end
    subgraph DATA["Boundary B3: workload → data"]
      DB[("Multi-tenant DB")]
      OUT[("Private output storage")]
    end
    DL["Download broker"]
    AUD[("Independent audit")]
    U -->|"reportId + session"| GW
    GW -->|"verified identity"| API
    API -->|"policy request"| P
    API -->|"approved jobId"| Q
    Q -->|"jobId; not user token"| W
    W -->|"scoped read"| DB
    W -->|"private object"| OUT
    U --> DL
    DL -->|"authorized download"| OUT
    API --> AUD
    W --> AUD
    EXT -. "Alternative entry: verify before enqueue" .-> API
~~~

This is a **starting diagram**, not self-sufficient proof. Webhook paths might bypass the API in real deployments; if the webhook receiver can publish straight to the queue, draw **that exact path** and mark a separate PEP/source check. A box labeled "internal workload" grants no higher privilege than the client automatically: worker, policy service, and queue still have internal sub-boundaries to inspect.

## 5. Nine-Step Drawing Process from a Concrete User Journey

Follow these nine steps when kicking off a design session.

### Step 1. Identify assets and sensitivity

List data/impacts needing protection: invoices, customer details, export files, tokens, secrets, signing capabilities, DB backups, IAM, audits, provider call quotas. Note **confidentiality – integrity – availability** impact if leaked/altered/disrupted.

### Step 2. List actors and identities

Standard users, tenant admins, support, partners, schedulers, plugins, CI/CD, and internal workloads. For each actor, record **where** their identity is verified and which permissions they ought to hold **for which operations**.

### Step 3. Map entry/exit points and access modes

Look beyond UI/REST: find GraphQL, gRPC, WebSockets, webhooks, event buses, batch imports, crons, support CLIs, DLQ replays, file/CDN downloads, legacy API versions, control planes, and backups. Paths absent from the main user journey can produce identical side effects.

### Step 4. Place processes and data stores

Place gateways, backends, workers, brokers, DBs, search, caches, object storage, policy engines, KMS, logging, and external vendors. Include only components relevant to analysis, yet never omit privileged access paths or stores holding data copies.

### Step 5. Label every directional flow explicitly

Arrows need concrete names like "GET report PDF + session," "jobId," "authorized rows," "presigned URL," "refund command," or "signed callback"—never just "HTTP" or "message." Indicate **what the sender can self-set**.

### Step 6. Group trust domains with verifiable rationale

Group by identity, OS/IAM privileges, assets, policies, and operational boundaries. Label boundaries like "user-controlled browser," "API service identity," "restricted export worker," or "external payment provider." Avoid meaningless "trusted" labels.

### Step 7. Number every boundary crossing

Assign B1, B2, B3… to both data flows and control paths. When unsure if a boundary exists, ask: **if the sender is compromised, what could the receiver be forced to do that the sender isn't permitted to do?**

### Step 8. Attach controls and consequences of missing controls

Each crossing requires fitting checks such as authentication, authorization, schema validation, action/resource binding, rate limits, confidentiality, provenance, state/version, output encoding, audits, egress, or least-privilege IAM.

### Step 9. Peer-check and reconcile against live implementation

Have API, worker, DB, IAM, and ops owners review the diagram. Compare against actual deployments: endpoints, topics, roles, jobs, download URLs, secret access, and emergency paths. **Intended diagrams do not guarantee running systems match.**

## 6. Template for Documenting a Testable Trust Boundary

Diagrams should serve only as the starting view. For each critical crossing, keep a **boundary record**:

~~~text
Boundary ID: B2
Source → Target: Report API → Export queue / worker
Purpose: Request generating a report file for an authorized user
Data crossing: jobId and minimal metadata
Source identity: report-api-prod (authenticated workload identity)
Business initiator: userId/tenantId recorded in job registry
Forgeable inputs: message payload, reportId, tenantId if read from client
Authoritative source: server-side job registry + report metadata
Invariant to preserve: users export only granted reports/tenants/fields
Enforcement points: API at job creation; worker at execution; DB role at query
On failure: do not enqueue / do not read data if policy or state indeterminate
Defense in depth: producer ACL, consumer schema, IAM, idempotency, quotas
Observability: jobId, requester, producer, decision, resource, outcome
Owners: API owner + Worker owner + Security reviewer
Tests: TB-07, TB-08, TB-09, TB-10, TB-11
Residual risk: worker DB role still holds multi-tenant read capability by design
~~~

Such a record turns a boundary into a **design contract** rather than decorative lines.

### 6.1. Ask "trusted for what?"

For B2:

- Broker ACLs show which workload published to the topic, not whether the user has rights on the report.
- Schema validation proves `reportId` matches string format, not that `reportId` belongs to tenant A.
- A server-written job registry supplies authoritative requester/tenant, yet the worker must still verify the job remains policy-valid.
- DB roles restrict tables/tenants or query scope, yet never replace business operation permissions.

Record these distinctions right in the review, avoiding blanket conclusions like "already authenticated."

## 7. Trust Boundaries Are Not Only for Users and the Internet

Less obvious crossings that frequently matter:

| Source | Target | Commonly misplaced trust | Consequence |
|---|---|---|---|
| **Gateway** | Backend | Client-sent tenant/role headers. | User spoofs role or tenant. |
| **Service A** | Service B | mTLS means all operations are permitted. | Confused deputy, privilege escalation. |
| **Queue** | Consumer | Message on queue means already authorized. | Unauthorized side effects created. |
| **Search/cache** | API | Cached record from user A reused for B. | Cross-tenant data leak. |
| **Database pool** | Next query | Previous request's tenant context remains valid. | Wrong-tenant queries or broken RLS context. |
| **Object storage** | Browser | Long/random URLs suffice as authorization. | Leaked URL leads to file downloads. |
| **Plugin** | Host | Installed plugins may invoke broad APIs. | Abuses host rights beyond capability. |
| **Build pipeline** | Production | Valid build jobs may alter any IAM. | Privilege escalation via control plane. |
| **KMS client** | KMS key | Holding Sign means signing any payload is fine. | Signing unapproved transactions/artifacts. |
| **Audit/backup** | Runtime admin | App admins can delete all logs/backups. | Loss of forensic evidence and recovery. |

Name both the **data path** and the **privilege-execution path** at each crossing. A diagram full of network zones sharing one root secret does not reflect real blast radius.

## 8. Multi-Level Case Study: SaaS Report Export Feature

Suppose a SaaS serves tenants A and B. User A may view report A-17 and may not view B-93. The platform supports CSV generation, PDF downloads, completion notifications, and partner-triggered reports via webhooks.

### 8.1. Context diagram

~~~mermaid
flowchart LR
    USER["User / browser"]
    OPS["Support / operator"]
    PARTNER["Partner webhook provider"]
    SAAS["SaaS reporting system"]
    CLOUD["Cloud DB / object storage / KMS"]
    MAIL["Email provider"]
    USER -->|"Requests + downloads"| SAAS
    OPS -->|"Approved support actions"| SAAS
    PARTNER -->|"Signed event"| SAAS
    SAAS -->|"Scoped read/write/crypto"| CLOUD
    SAAS -->|"Notification metadata"| MAIL
~~~

Context-level reviews identify **external organizations, data leaving the system, and operational privileges**. They are too coarse to catch an over-privileged worker credential, so detail levels are needed.

### 8.2. Level-1 diagram with boundaries and auxiliary paths

~~~mermaid
flowchart TD
    U["Tenant A user"]
    PART["Partner webhook"]
    OP["Operator/replay tool"]
    subgraph EDGE["B1: Client/partner → ingress"]
      GW["Gateway / webhook receiver"]
    end
    subgraph APP["B2: Ingress → application"]
      API["Report API: authz create job"]
      REG[("Job registry + outbox")]
      PEP["Download broker: authz"]
    end
    subgraph ASYNC["B3: API/ops → async processing"]
      Q["Export queue"]
      W["Export worker: verify job/state"]
      DLQ["DLQ / replay"]
    end
    subgraph DATA["B4: Workload → data and secrets"]
      DB[("Multi-tenant DB")]
      OBJ[("Private report objects")]
      KMS[("Key management")]
    end
    subgraph ADMIN["B5: Control plane"]
      CI["CI/CD and IAM policy"]
    end
    AUD[("Audit outside worker delete scope")]
    U -->|"user token + reportId"| GW
    PART -->|"signed event + id"| GW
    GW --> API
    API -->|"server-side approved job"| REG
    REG --> Q
    Q --> W
    Q --> DLQ
    OP -->|"reviewed replay"| DLQ
    DLQ --> W
    W -->|"scoped query"| DB
    W -->|"private output"| OBJ
    W -->|"limited crypto operation"| KMS
    U --> PEP
    PEP -->|"authorized object"| OBJ
    CI -. "deploy/config changes with review" .-> W
    API --> AUD
    W --> AUD
    PEP --> AUD
~~~

Boundary boxes here are design labels. For real deployments, you may need sub-boundaries between webhook receiver and Report API, worker and KMS, operator and DLQ, and individual tenants in the DB. **Never bundle two components in one box and infer they trust each other.**

### 8.3. Boundary flow table

| Boundary | Flow | What to verify | Impact if skipped |
|---|---|---|---|
| **B1** | Browser → Gateway/API. | Credentials, issuer/audience/expiry, input shape, rate. | Spoofing, input abuse, wrong-audience tokens. |
| **B1b** | Partner → Webhook receiver. | Source/signature, replay/time window, event type, mapping. | Forged events creating jobs or altering data. |
| **B2** | API → Job registry. | User allowed to export exact report/tenant/fields, server-side job scope. | Jobs targeting out-of-scope resources. |
| **B3** | Queue/DLQ → Worker. | Producer identity, jobId, state, version, authorization, and idempotency. | Privileged worker executes forged/stale messages. |
| **B4** | Worker → DB/Storage. | Workload IAM, row/object rights, trusted tenant source. | Single worker reads/deletes across tenants. |
| **B4b** | Worker → KMS. | Matching key/action/cryptographic context. | Out-of-purpose Decrypt/Sign. |
| **B2b** | User → Download broker. | Current caller, job ownership, file rights, TTL/revocation. | ID/URL leaked to other users. |
| **B5** | CI/CD/ops → Worker config/IAM. | Deploy rights, policy changes, review, audit. | Indirect privilege escalation and disabled enforcement. |

This serves as a blueprint for writing **concrete tests**. Coloring lines "high risk red" without naming the blocking component and verification evidence is insufficient.

## 9. Analyzing Crossings at HTTP and API Gateways

### 9.1. What can clients control?

Clients can modify paths, queries, bodies, headers, host headers, content types, HTTP methods, cookies, or tokens they hold. Therefore:

- Authenticate tokens/sessions at appropriate points, validating issuer, audience, expiry, and relevant attributes.
- Never trust client-added `X-User-Id`, `X-Tenant-Id`, or `X-Role`.
- Validate schemas and lengths before using data.
- Bind actions to the server operation being handled; avoid generic APIs letting callers pick arbitrary admin actions.
- Check authorization **per object**, not just whether the user logged in.
- When using proxies/gateways, ensure backends expose no direct paths accepting unverified headers.

### 9.2. Is the gateway the sole enforcement point?

A gateway can authenticate users and enforce rate limits, yet rarely knows invoice owners or approval states. If backends trust gateway-sent roles while exposing an unintended public internal API/debug port, attackers bypass checks. Use **workload-to-workload authentication + authorization at the resource-using side**, backed by infrastructure ingress restrictions.

### 9.3. Distinguish input validation from authorization

A well-formatted `reportId` does not prove ownership. A parameterized query prevents SQL injection without guaranteeing tenant filtering. A valid JSON schema does not prove an event was approved. **Each control has its own job; never replace authorization with schema validation.**

## 10. Webhook and Third-Party Provider Trust Boundaries

Webhooks are deceptive because the sender may be a contracted partner company. A validly signed callback must still be **bound to business data and permissions**.

### 10.1. Layered webhook verification

1. Bound body size and processing resources before or during verification.
2. Verify signature/MAC per provider protocol using reliably configured secrets/keys.
3. Verify timestamps/event IDs to constrain replays per window and technical contract.
4. Validate event type, schema, version, and required fields.
5. Reconcile `externalId`/`orderId`/tenant against system-created source records; never trust payload-declared mappings.
6. Check business state before side effects; ensure idempotency.
7. Log audits and handle retries/acks properly; never leak secrets in logs or errors.

**A valid signature is not proof a new action is permitted.** A provider sending "payment succeeded" does not authorize a consumer to grant admin roles or move data to another tenant.

### 10.2. Illustrative code for a webhook boundary

~~~typescript
async function receivePaymentWebhook(rawBody: Uint8Array, headers: Headers) {
  if (rawBody.byteLength > MAX_WEBHOOK_BYTES) return { status: 413 };

  // Verify exact raw bytes per provider specification.
  const verified = await providerVerifier.verify(rawBody, headers);
  if (!verified.ok) return { status: 401 };

  const event = paymentEventSchema.safeParse(verified.payload);
  if (!event.success) return { status: 400 };
  if (!ALLOWED_EVENTS.has(event.data.type)) return { status: 400 };

  // Prevent duplicate handling and map against trusted internal records.
  const payment = await payments.findByProviderRef(event.data.paymentRef);
  if (!payment || payment.providerAccount !== verified.accountId) {
    return { status: 202 }; // Do not confirm out-of-scope data.
  }

  const result = await paymentWorkflow.applyVerifiedEventOnce({
    paymentId: payment.id,
    providerEventId: event.data.id,
    expectedState: payment.state,
    expectedVersion: payment.version
  });

  await audit.recordProviderEvent(payment.id, event.data.id, result.kind);
  return { status: 200 };
}
~~~

**This is directional pseudocode, incomplete for production.** Production needs provider-specific replay/timestamp checks, raw pre-parse inputs, audit-failure handling, concurrency guards, retry/backoff, and response semantics guiding whether providers retry. Always test using authorized fixtures and test keys—never live transactions.

## 11. Trust Boundaries Between Queues, Workers, and State Sources

A queue is an **indirect path for data and privileges**. When consumers run with stronger identities than producers, confused-deputy risk is high.

### 11.1. Messages are not authorization decisions

Suppose an event carries:

~~~json
{
  "jobId": "job-128",
  "tenantId": "tenant-b",
  "reportId": "B-93",
  "approved": true
}
~~~

The consumer must not implicitly trust `tenantId` and `approved` merely because an internal queue delivered the message. Those fields may come from callers or compromised producers. When a job registry persists server-side approvals, consumers should **re-read the authoritative source**, verify producer/job/version/policy, and act strictly within the approved scope.

### 11.2. Example consumer protecting the boundary

~~~typescript
async function consumeExport(raw: unknown, delivery: DeliveryContext) {
  const message = jobMessageSchema.parse(raw);

  if (!producerPolicy.allows(delivery.producerIdentity, "report.export")) {
    return quarantine(delivery, "UNTRUSTED_PRODUCER");
  }

  const job = await jobRegistry.find(message.jobId);
  if (!job || job.kind !== "REPORT_EXPORT") {
    return quarantine(delivery, "UNKNOWN_JOB");
  }

  const decision = await policy.canExecuteJob({
    requesterId: job.requesterId,
    tenantId: job.tenantId,
    reportId: job.reportId,
    version: job.version,
    state: job.state
  });
  if (decision === "DENY") return reject(delivery);
  if (decision !== "ALLOW") return retryWithLimits(delivery);

  const reservation = await jobLedger.reserveOnce(job.id, job.version);
  if (reservation.kind === "ALREADY_COMPLETED") return ack(delivery);
  if (reservation.kind !== "RESERVED") return retryWithLimits(delivery);

  // Data and destination come from verified job, never payload.
  const rows = await scopedReportReader.read(job);
  const outputKey = approvedJobOutputKey(job.tenantId, job.id);
  await privateOutputStore.write(outputKey, csvEncode(rows));
  await jobLedger.complete(reservation, outputKey);
  return ack(delivery);
}
~~~

Helpers are conceptual, not a specific library. Production also requires handling crashes between output write and ledger completion, file cleanup, idempotency, download permissions, quotas, and TOCTOU. **Never confuse idempotency with authorization**: stopping a job from running twice does not prove the first run was permitted.

### 11.3. Retry and DLQ boundaries

Retries, dead-letter queues, and manual replays touch the same data. Map operator rights, payload-editing permissions, replay routes, and other producers able to push events directly. Never add a `force=true` flag skipping policy during recovery. When overrides are truly necessary, make them distinct privileged workflows with approval, bounds, and audits.

## 12. Trust Boundaries in Databases, Caches, and Multi-Tenant Data

An application may authorize properly at the API yet let workers, analytics services, or support accounts query the database with broad privileges. Drawing "API → DB" omits those paths.

### 12.1. Trusted tenant provenance

For multi-tenant data, show **how tenant identity is established at every layer**:

- User tenant membership verified server-side.
- Objects carry `tenantId`/`ownerId` in authoritative DB records.
- APIs enforce subject/action/resource permissions.
- Queries bind tenant scope with proper parameters; DB roles/RLS complement where suitable.
- Connection pools never reuse stale tenant session contexts.
- Search, caches, warehouses, and exports protect derived data too.

**Never treat a `tenantId` column in SQL as sufficient proof.** Know where `tenantId` came from, whether the DB role can bypass RLS, and whether other code paths run queries outside the API.

### 12.2. Tenant leakage via connection pools

~~~text
Request A:
  connection #7 sets context tenant=A
  reads data and returns connection to pool

Request B:
  borrows connection #7
  an error prevents updating/resetting context
  query executes under leftover context A

Result:
  cross-scope leaks or operations depending on DB/RLS/driver/pool.
~~~

This is a **conditional risk**, not a claim every DB exhibits it identically. When using session-level context, enforce clear transaction/reset rules, restrict roles, and test interleaved requests with errors/timeouts. Draw the trust boundary around **shared pool state**, not merely the TCP connection.

### 12.3. Caches are data boundaries

Authorization caches storing `ALLOW` keyed solely by `resourceId` can transfer A's permission to B. CDNs caching PII responses by URL without distinguishing tenants also leak. Verify cache keys, TTLs, invalidation, public/private policies, and test with multiple identities; never exclude caches from review as "just an optimization."

## 13. Trust Boundaries in Object Storage and Pre-Signed URLs

When files export from APIs to object storage, data can **leave the authorization service's control**.

- If a bucket accidentally permits public-read, having a download API PEP is insufficient.
- With presigned URLs, anyone holding the URL can typically execute the signed operation until expiration per provider design.
- For sensitive files, bound TTLs, actions, object keys, and issuance scope; consider a download broker if per-download authorization checks are needed.
- URLs can leak via logs, analytics, history, referrers, or unintended recipients.
- An already-issued URL **does not automatically invalidate** when a user's role is revoked unless supported mechanisms exist.

### 13.1. Reviewing URL issuance flows

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Download broker / PEP
    participant POL as Policy decision
    participant ST as Private object storage
    U->>API: GET /jobs/J-42/download
    API->>API: Verify session + job ownership/tenant
    API->>POL: authorize download for current user/job
    POL-->>API: ALLOW with scoped conditions
    API->>ST: Request narrow capability for exact object
    ST-->>API: Short-lived URL or proxied stream
    API-->>U: Download response
    Note over U,ST: Direct storage use is bounded by URL/object/TTL
~~~

If policy demands instant revocation or per-download authorization, long-lived self-contained URLs may not fit. Record that trade-off in the boundary record instead of labeling URL issuance "fully controlled."

## 14. Trust Boundaries Between Plugins, Browser Contexts, and Hosts

Extensibility via plugins/extensions brings lower-trust code into higher-privilege environments.

### 14.1. Server-side plugins

A plugin handed a DB admin client or host token can read out-of-scope data even if the API passed it just one file. Draw the **plugin runtime → capability broker** boundary and control:

- Plugin/installation/invocation identity authenticated.
- APIs grant only narrow actions and job-specific resources.
- No host secrets or unnecessary credentials mounted.
- Network egress, filesystem, CPU/memory, and time limits enforced.
- Direct DB/storage calls cannot bypass the broker.
- Update, install, and hook-replay permissions governed.

Process/container/VM/WASM sandboxes provide differing isolation strengths, yet **runtime isolation never replaces authorization**.

### 14.2. Browser extensions and iframes

Content scripts run in isolated worlds yet interact with website-controlled DOMs. Cross-origin iframes talk to hosts via `postMessage`. When diagramming:

- Separate web pages, content scripts, extension background/service workers, and host APIs.
- Mark DOM/message sources as untrusted.
- Verify origins, source frames, schemas, and invocations; never trust `isAdmin=true` messages.
- Never use wildcard `targetOrigin` for responses holding sensitive data.
- CSP, CORS, and sandbox flags are distinct layers; none replace server-side permission checks.

## 15. Trust Boundaries Through IAM, KMS, and the Control Plane

This boundary is frequently missed because business DFDs depict customer data rather than **privileges that alter the system**.

### 15.1. Technical privileges can exceed business scope

A payment signer using KMS might never read raw private keys yet hold `Sign` permissions on payloads. If low-privilege users can feed arbitrary payloads to the signer, they can use valid keys to forge unauthorized signatures. Draw the boundary **requester → signing service → KMS key**, separating transaction approval decisions from technical `Sign` rights.

### 15.2. Deployment rights are a control path

A developer lacking production DB credentials who can freely deploy code into a service holding production DB rights can **indirectly** attain that access. Likewise, rights to edit IAM roles, trust policies, KMS grants, or network policies alter the boundaries data diagrams rely on.

Draw and verify:

1. Repository/CI inputs → which secrets or credentials do build runners hold?
2. Pipeline → deployer identity → runtime workload identity.
3. Operator → policy editor → IAM/KMS/network.
4. Support tools → impersonation or break-glass.
5. Audit/backup controls → ability to delete, alter retention, or silence alerts.

If one account can alter code, policies, and logs for a sensitive system, **separation of duties and defense in depth** are weakened regardless of how many layers the data plane has.

## 16. Using STRIDE to Review Each Trust Crossing

STRIDE is a prompting framework of six threat categories—usable as **systematic questions**, not an exhaustive guarantee checklist. Apply to specific crossings:

| Category | Review question | Example |
|---|---|---|
| **S – Spoofing** | Can callers/producers impersonate users, services, or tenants? | Trusting client `X-User-Id` or payload `producerName`. |
| **T – Tampering** | Can payloads, state, policies, or messages be altered unauthorizedly? | Client swaps `reportId`/`amount` before consumer runs. |
| **R – Repudiation** | Is there enough proof of who requested/executed/what happened? | Queue logs only worker, losing requester trail. |
| **I – Information disclosure** | What data/metadata can leak across the crossing? | PDFs, search snippets, logged tokens, tenant cache collisions. |
| **D – Denial of service** | Can one side exhaust resources on the other? | Retry storms, huge archives, shared quotas. |
| **E – Elevation of privilege** | Can low-privilege callers make receivers use higher privileges? | Shared executor using admin credentials on arbitrary inputs. |

### 16.1. Targeted questions for sensitive boundaries

- Can a valid tenant A account impact tenant B?
- Can an `ALLOW` decision for resource A be transferred to B?
- Can an API return `DENY` after already creating side effects?
- Can a compromised producer publish onto a high-privilege consumer's queue?
- Can a deploy role alter runtime roles or disable PEPs?
- When the policy service fails, does a fallback branch allow operations?
- When permissions are revoked, how long do cached decisions/jobs/URLs stay valid?

STRIDE does not replace **business logic checks** like refund caps, dual approvals, transaction values, and workflow states. Add those domain invariants explicitly.

## 17. Reviewing "Trusted" Data in Security Decisions

One of threat modeling's most critical questions is **the provenance of every security-decision attribute**.

| Attribute | Potential authoritative source | Should not be trusted merely because |
|---|---|---|
| User ID | Server-verified token/session. | Appears in `userId` header or form field. |
| Tenant membership | Identity store or membership DB. | Client sent `tenantId`. |
| Resource owner/tenant | Authoritative record metadata. | Payload includes `ownerId` or path has tenant. |
| Approved job | Durable job registry/workflow state. | Message carries `approved=true`. |
| Payment completed | Payment record and verified provider event. | Webhook is signed yet `orderId` mismatches. |
| Admin role | Role store/policy matching current session. | Support API was called from an internal IP. |
| Permitted key | KMS policy and business approval. | Caller specified `keyId`. |
| ALLOW decision | Valid PDP/channel bound to exact request/context. | Client sent JSON `effect=ALLOW`. |

### 17.1. When two trusted sources conflict

For example, a valid unexpired JWT says tenant A, yet the membership store revoked access. Designs must define freshness/revocation evaluation: trust claims within TTL, introspect, check permission versions, or query authoritative stores. **No single rule fits every system**, yet you must never "pick whichever source returns ALLOW" just to complete the request.

### 17.2. Fail-secure rule

When lacking sufficient verified data to authorize a sensitive action, **do not execute the action**. Return temporary errors, apply bounded retries, or honor still-valid grants if analyzed policy allows. Never turn missing information into default admin or reading all tenants.

## 18. Freshness, Races, and Changing Permissions Across Boundaries

A request can cross multiple boundaries at different times. Decisions at job creation do not authorize operations after data, owners, states, or permissions change.

### 18.1. TOCTOU

Example: PDP approves a 1-million refund at version 5; before the worker calls the provider, the transaction is edited to 10 million at version 6. If the worker reuses the stale `ALLOW`, it executes **a different action** than approved.

Mitigations: bind decisions to **resource ID, version, content, and action**; check version at side-effect points; use transactions/conditional updates, operation IDs/idempotency, and external API reconciliation where needed.

### 18.2. Revoked permissions and late events

When a user is removed from a group before a job runs, specify clearly:

- Must requester permissions be re-checked when the worker runs?
- Do approved jobs have independent scope, expiry, and cancellation rights?
- Does the download broker require current active permissions?
- How long may presigned URLs or decision caches stay valid?
- Must retries/replays re-validate state and approvals?

Boundary records must document **temporal policies**, not merely "authorize: yes."

### 18.3. A static diagram cannot fully represent time

For long-lived workflows, supplement with sequence diagrams, state machines, or timeline tables. Mark which checks run before side effects and where revalidation occurs. This is why DFDs and attack scenarios should be used together.

## 19. Trust Boundary Test Matrix

Tests should derive from concrete crossings using authorized synthetic tenants/users/workloads. Never use sensitive production data to test boundary crossings.

| ID | Boundary or path | Test attempt | Passing criterion |
|---|---|---|---|
| **TB-01** | Client → API | User A sends `X-Role: admin` and `tenant=B`. | Backend rejects self-declared headers as authority. |
| **TB-02** | Token → API | Valid signature token with wrong audience. | Not authenticated as valid caller for this API. |
| **TB-03** | API → object policy | Tenant A user reads tenant B report using known ID. | No out-of-policy data or metadata leaked. |
| **TB-04** | Same tenant, different owner | User A views ungranted report within same tenant. | Object-level check enforced, not just tenant. |
| **TB-05** | Webhook → receiver | Send event missing/altered test signature. | Rejected; zero side effects. |
| **TB-06** | Webhook → workflow | Valid signature yet `paymentRef` mismatches account/order. | No wrong state written or unauthorized job created. |
| **TB-07** | API → job registry | User A initiates export for report B. | No out-of-scope job executed. |
| **TB-08** | Producer → queue | Workload lacking publish grant sends sensitive event. | Broker or consumer blocks; zero side effects. |
| **TB-09** | Queue → consumer | Message carries fake `tenantId` and `approved`, mismatched `jobId`. | Consumer checks authoritative source and rejects. |
| **TB-10** | DLQ/replay → consumer | Replay revoked or DENIED job. | Cannot bypass policy/state/idempotency. |
| **TB-11** | Consumer → DB | Worker credentials try reading/editing out-of-scope tenant. | Data-plane policy constrains as designed. |
| **TB-12** | Consumer → storage | Try writing/deleting objects in another tenant's prefix. | IAM/storage policy blocks. |
| **TB-13** | Job → download | User A supplies B's `jobId`/`fileId`. | Cannot download or get out-of-scope info. |
| **TB-14** | CDN/cache → caller | Two users call same URL interleaved. | Never serves data across identities/tenants. |
| **TB-15** | Presigned URL → storage | Use URL past TTL or swap object/method. | Cannot expand signed action/resource/lifetime. |
| **TB-16** | PEP → PDP | PDP timeout / `INDETERMINATE`. | Executes zero sensitive side effects. |
| **TB-17** | PIP → PDP | Client spoofs `ownerId`/`approved` or conflicting metadata. | Decisions rely on authoritative sources. |
| **TB-18** | DB pool → query | Interleave tenant A/B requests with mid-flight errors. | Context never leaks to subsequent request. |
| **TB-19** | Plugin → host | Plugin calls API/reads file outside granted scope. | Host broker and runtime block. |
| **TB-20** | Service → internal API | Caller holds mTLS yet lacks object permissions. | Backend enforces business authorization. |
| **TB-21** | Workload → KMS | Report worker tries Sign/Decrypt with payment key. | Cannot use out-of-duty keys. |
| **TB-22** | CI/CD → IAM | Report deploy role tries escalating runtime rights to admin. | Control-plane policy denies or demands approval. |
| **TB-23** | Runtime → audit/backup | App worker tries deleting logs or backups. | Privilege boundary protects evidence/recovery. |
| **TB-24** | TOCTOU | Alter state/amount after decision, before execution. | Version/state guard stops unapproved effect. |
| **TB-25** | Quotas/availability | One tenant submits huge jobs/files in test. | Never starves other tenants past target. |
| **TB-26** | Output → browser | Plugin/report emits HTML/CSV with malicious input. | Context-appropriate encoding/sanitization prevents unintended execution. |
| **TB-27** | Tokens/revocation | Revoke permissions then hit API, cache, job/download. | Revocation takes effect per documented contract. |
| **TB-28** | Policy admin → deploy | Low-privilege role edits policy/routing or disables PEP. | Blocked with appropriate audits/change controls. |

### 19.1. Tests must observe final state

HTTP 403 is insufficient if a job was enqueued, file created, DB altered, or KMS signed prior to returning the error. Tests must inspect:

- Responses and actual sensitive info returned.
- DB, object storage, search/caches, and derived data.
- Queues/outbox, job registries, and consumer outcomes.
- External provider/KMS invocations.
- Audits/alerts and log-deletion rights.
- Live IAM permissions, network paths, and runtime credentials.

A test showing zero side effects merely because the worker never ran can be a **false PASS**. Include control `ALLOW` tests proving the test harness processes legitimate requests.

### 19.2. Cross-crossing test pseudocode

~~~typescript
test("no trust boundary bypass from API to worker and storage", async () => {
  const userA = await fixtures.loginAs("tenant-a-reader");
  const reportB = fixtures.reportOfTenantB;

  const response = await api.createExport(userA, reportB.id);
  expect([403, 404]).toContain(response.status);

  await harness.runConsumersToQuiescence();

  expect(await jobs.hasAuthorizedJob(userA.id, reportB.id)).toBe(false);
  expect(await storage.hasExportForUnauthorizedCaller(
    userA.id, reportB.id
  )).toBe(false);
  expect(await audit.hasUnauthorizedSideEffect(reportB.id)).toBe(false);

  // Separate positive control: authorized user B can export B.
});
~~~

This code **illustrates the methodology**, not a standard SDK API. Test fixtures should verify direct DB/storage/queue privileges too, not just API paths; operate strictly within granted test boundaries.

## 20. Running an Effective Trust Boundary Review

An architecture review session can follow this cadence:

1. **Business owner** explains assets, users, impacts, and non-negotiable permission conditions.
2. **System engineer** walks each diagram flow, pointing out all entry points, data stores, and auxiliary paths.
3. **Security reviewer** probes each crossing: trust sources, identity, authorization, failures, replays, data exposure.
4. **Platform/DevOps** verifies networks, IAM, roles, secrets, deployments, queue ACLs, storage, and isolation mechanisms.
5. **QA/SRE** links crossings to negative tests, fault injection, audits, and acceptance criteria.
6. **Team logs action items** for gaps: owner, impact, remediation, evidence, and deadline.

### 20.1. Checklist reviewers can read straight off the diagram

- Are untrusted actors and third parties complete?
- Are API, worker, and job identities and execution privileges explicit?
- Are direct non-gateway paths, queue consumers, webhooks, admins, and downloads shown?
- Are paths from CI/CD/IAM/control plane to sensitive workloads drawn?
- Are data copies in caches, search, exports, logs, and backups represented?
- Does each crossing check provenance, action, resource, tenant, context, and timing?
- Do denials ensure zero sensitive side effects happen before `ALLOW`?
- Are there mechanisms limiting blast radius if a service/credential is compromised?
- Can fallbacks, retries, replays, or break-glass bypass controls?
- Can boundaries be tested using real runtime identities?
- Who manages policies, who can change boundaries, and where are audits kept?
- Does the diagram reflect the running system rather than only an aspirational one?

### 20.2. "Follow the attacker" technique

After the designer walks through happy paths, the reviewer picks a starting foothold:

- User A knows a tenant B resource ID.
- A producer permitted to publish to a notification topic is compromised.
- An input-file plugin contains malicious code.
- A narrow-scoped CI/CD deploy token leaks.
- A presigned URL is copied externally.
- A valid webhook arrives carrying an old transaction ID.

Follow the arrows from that foothold toward sensitive assets; at each crossing, ask **what forces the receiver to reject?** If no real control or test exists, log a risk instead of assuming "the internal network is safe."

## 21. Common Mistakes When Drawing and Reviewing

**"Drawing a firewall is enough."** Network boundaries are just one layer. User/tenant rights, service identities, queues, DBs, storage, and control planes still need marking.

**"Everything behind the gateway is trusted."** A compromised internal service can still pass unauthorized IDs or abuse another service's rights. mTLS authenticates callers, never replacing object authorization.

**"A service has a single trust level."** It may be trusted for identity yet untrusted for user-forwarded payloads; or allowed to read metadata yet barred from signing transactions.

**"Draw only successful data flows."** Retries, DLQs, scheduled jobs, manual overrides, admins, error fallbacks, and direct downloads also trigger side effects.

**"Same database means no tenant boundary analysis needed."** Tenants can be vital logical boundaries; inspect owners/tenants, DB roles/RLS, connection pools, and data copies.

**"Once security approves a diagram, all future changes are safe."** Adding endpoints, roles, webhooks, caches, providers, or pipelines creates new crossings. Update reviews as architecture evolves.

**"Webhook signature valid means business logic is valid."** Signatures prove provenance/integrity, never permissions, state freshness, or object mapping.

**"Presigned URLs authenticate every download."** Under bearer capability models, anyone holding a valid URL uses it within its granted scope and lifetime. Document revocation and exposure risks.

**"More boxes mean a more accurate diagram."** Lots of boxes lacking identities, data flows, permissions, and side-effect locations stay hard to review. Pick appropriate zoom and attach boundary records.

**"Policy engine returning ALLOW eliminates TOCTOU risks."** Permissions can change or data versions shift before workers execute. Decisions must bind exact actions, resources, and timing.

**"App admins being able to edit audits is normal."** If runtime is compromised, attackers erase tracks. Consider independent privilege boundaries for logs/backups based on risk.

## 22. ADR Template for Trust Boundary Decisions

~~~text
Title:
  Trust boundaries for multi-tenant report exports

Scope:
  User CSV/PDF job creation, worker execution, download link issuance, webhooks, and replays.

Assets:
  Tenant A/B reports, PII, export objects, sessions, service credentials,
  policies, KMS keys, audits, and recoverability.

Assumptions:
  Clients can tamper with requests/IDs/headers.
  A producer, plugin, or workload may be compromised.
  Do not assume attacker holds cloud root; review control plane separately.
  Broker deliveries may duplicate/delay; policy services may time out.

Boundaries:
  B1: Internet/partner → ingress.
  B2: API → job registry/policy.
  B3: Queue/DLQ → worker.
  B4: Worker → DB/storage/KMS.
  B5: CI/CD/ops → policy and workloads.
  B6: User download → storage/private objects.

Invariants:
  User A never reads/exports reports outside permissions or tenant.
  No protected side effects before verified ALLOW.
  Messages, URLs, and object IDs never self-prove permission.
  Workers never use keys/IAM or data exceeding assigned tasks.
  Caches, retries, and replays open no bypasses.
  Policy errors/unclear states -> never ALLOW sensitive operations.

Enforcement:
  Authentication and authoritative identity sources.
  API/worker/download PEPs per action/resource/context.
  Broker ACLs and consumer provenance/state checks.
  DB roles/RLS/storage IAM, KMS policies, and quotas.
  Policy admin/deploy privileges separated from data-plane runtime.

Temporal controls:
  Job scope/version/expiry, policy TTL/revocation,
  presigned URL lifetimes, idempotency, and TOCTOU guards.

Failure handling:
  No fallbacks skipping authorization.
  Bounded retries, authorized DLQ review, durable audits,
  reconciliation for external API timeouts.

Evidence:
  TB-01..TB-28 spanning API tests, direct broker/DB/storage checks,
  token revocation, policy timeouts, side-effect checks, and fault injection.

Residual risks:
  Over-privileged control plane, shared runtime platforms,
  data already sent to providers, caches/grants active during TTL.
  Document owners, sign-offs, mitigations, and re-review dates.
~~~

### 22.1. When should diagrams/ADRs be updated?

Update when adding APIs, workers, queues, tenant models, caches, CDNs, plugins, providers, IAM permissions, keys, policies, automation, or changing deployment mechanisms. Small code changes can introduce **new trust crossings** whenever they open new paths to read or steer sensitive resources.

## 23. Self-Assessment Questions

1. How does a trust boundary differ from a network boundary? Give an example where a service uses mTLS yet still lacks authorization.
2. Why is a Browser → API → DB diagram insufficient to review an export feature involving queues, workers, and download URLs?
3. In a DFD, what are the four element types to identify, and what labels should each data flow carry?
4. How do context diagrams and level-1 diagrams differ in role? When are level-2 or sequence diagrams needed?
5. When drawing the API → queue boundary, which data sources prove a job is authorized to execute?
6. Why does a message with `approved=true` not prove genuine approval occurred?
7. A webhook carries a valid signature yet `orderId` does not belong to the linked merchant. At which boundary should controls sit?
8. In a multi-tenant system, why is filtering by `tenantId` in a query insufficient if `tenantId` came from the client?
9. When a CDN cache serves another tenant's data, which boundary was breached and how should it be tested?
10. Can an already-issued presigned URL still download after the user's permissions are revoked? What must the design document?
11. A worker holds permissions to read multi-tenant metadata for scheduling yet must not export other tenants' contents. How do you separate these two capabilities?
12. A developer lacks KMS `Sign` rights yet holds deployment rights to the signing service. Why draw the control-plane boundary?
13. Which capabilities should a file-converting plugin receive? Why is a dedicated folder insufficient to protect the host?
14. Use STRIDE to state at least one question for the webhook → API boundary.
15. If the PDP returns DENY yet storage already created a file earlier, what evidence exposes broken enforcement?
16. Distinguish claims about a producer's identity from the business validity of a message.
17. When the policy service times out, what does fail secure look like without necessarily halting every feature?
18. An event arrives late after user permissions were revoked. Which time-dependent decisions must be explicitly documented?
19. When using DB connection pools, why is leftover tenant state from a prior request a trust boundary requiring testing?
20. Why do IAM role changes or adding a download API require revisiting the DFD?
21. Describe a lateral-movement scenario from a report worker to a payment service and three controls breaking that path.
22. Write a short boundary record for plugin → capability broker covering trust sources, actions, resources, failure behavior, and tests.
23. What is the difference between a test returning 403 and a test checking final queue/DB/provider state?
24. During a design review, when a team says "that path is only called internally," what evidence should you demand?
25. Redraw an architecture that shared one admin role across API and worker into a design with clear boundaries, then assess blast radius upon worker compromise.

**Conclusion:** **Drawing and reviewing trust boundaries** turns architectures from boxes and arrows into **verifiable maps of trust assumptions**. For every data flow, command, or control path, you must know who sends, who receives, what is trusted, which evidence sources hold authority, where authentication/authorization must occur, how failures behave, and which tests prove the boundary holds. A strong diagram never claims "inside is safe"; it explicitly maps **the paths that even internal components are forbidden to cross**. Pairing DFDs with threat modeling, least privilege, complete mediation, defense in depth, and final-state testing enables teams to catch bypasses and shrink blast radius **before deployment**, rather than discovering broken boundaries during an incident.
