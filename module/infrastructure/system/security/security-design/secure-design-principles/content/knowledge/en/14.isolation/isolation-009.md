# Cross-Boundary Communication Channels

> **Chapter:** Isolation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Designing secure communication channels across isolation boundaries spanning networks, processes, data, tenants, and administrative privileges. This lesson applies least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary analysis, and attack surface reduction prior to deployment.

## 1. Why Must Communication Channels Still Be Examined After Isolation?

A system accepts user-uploaded files and uses a sandboxed process to parse contents. The parser process lacks permission to read customer databases and cannot reach the Internet. The design looks well isolated, yet the main API passes **full session tokens** into the sandbox for logging convenience, and the parser can return any file path which the main API then reads using its higher privileges.

If a file triggers code execution inside the sandboxed process, an attacker can abuse the **communication channel between the sandbox and API** to trick the API into reading files outside the sandbox scope. The OS-level isolation boundary still stands, yet messages crossing the boundary create an indirect privilege-escalation path (*confused deputy*).

A **cross-boundary communication channel** is any mechanism carrying data, requests, results, or control across two zones with different trust levels or privilege scopes. It includes service-to-service HTTP/gRPC, message brokers, Unix sockets, IPC, shared memory, intermediary files/objects, webhooks, capability URLs, cloud events, and control-plane APIs.

The core lesson is: **Isolation works only when every channel permitted across a boundary has an explicit contract, authorization, and error-handling behavior.** A firewall blocking every connection except one overly broad RPC can still break the entire isolation goal.

### Learning Outcomes

After this lesson, learners can:

1. Identify boundaries and actual channels connecting them, including indirect channels like queues, logs, object storage, and callbacks.
2. Distinguish **connection/workload authentication**, end-user identity, and **authorization to perform actions** across boundaries.
3. Design narrow communication contracts across data, actions, resources, sizes, expirations, sources, and destinations.
4. Prevent untrusted data from turning into privileges, operational commands, or out-of-zone resource paths.
5. Safely handle timeouts, retries, replays, authentication failures, queue backlogs, wrong-source callbacks, and changing privileges.
6. Evaluate communication channels in architecture reviews using security invariants, access-path matrices, negative tests, and ADRs.

## 2. A Boundary Is Not Merely a Subnet

A boundary exists whenever **there is a difference in trusted principals, effective privileges, or consequence severity**. Two containers on the same host may belong to different trust zones; two services in the same VPC still require authorization; a public API and an admin API may sit in two privilege domains even inside one process.

| Boundary Type | Example Sides | Isolation Goal | Channels to Inspect |
|---|---|---|---|
| **Client ↔ server** | Untrusted browser ↔ API | Prevent client data from minting privileges or breaking integrity | HTTP, WebSockets, uploads, cookies, headers |
| **Process/sandbox** | Untrusted file parser ↔ orchestrating service | Stop low-privilege process from abusing external service privileges | IPC, Unix sockets, temp files, RPC |
| **Service/workload** | API ↔ worker or internal service | Each workload invokes only permitted operations | gRPC/HTTP, service mesh, queues |
| **Tenant/cell** | Tenant A/cell A ↔ tenant B/cell B | Prevent cross-tenant reads/writes or exhausting another zone's resources | Routers, DBs, event buses, storage |
| **Data plane ↔ control plane** | Business service ↔ IAM/configuration API | Runtime cannot self-elevate or disable protections | Cloud APIs, CI/CD, KMS, admin endpoints |
| **Internal trust ↔ third party** | Application ↔ payment/webhook provider | Reject forged commands and prevent leaking data beyond purpose | HTTPS, webhooks, callbacks, file exchanges |
| **Online ↔ offline/backup** | Production DB ↔ backup/analytics store | Copies do not create weaker access paths than the source | Replication, exports, restores, object storage |

Not every cross-boundary channel is wrong. Systems must exchange data to operate. The objective is **deliberately opening only the minimal channels sufficient for business functions**, protecting both ends per risk, and verifying data is used as intended.

### 2.1. Five Questions on Every Edge

For any arrow crossing a boundary, do not write only `HTTPS`. Ask:

1. **Who is calling whom?** What is the user, workload, tenant, provider, or job identity?
2. **Which action is requested?** Reading a document, processing a file, creating a copy, changing privileges, or only reporting status?
3. **What data/authority crosses?** Payloads, tokens, resource IDs, claims, secrets, files, metadata, capabilities?
4. **What does the receiver verify?** Provenance, integrity, schema, authorization context, freshness, and scope?
5. **What happens on failure?** Does it widen privileges, log raw secrets, route to an insecure fallback, duplicate via retry, or accept unverified results?

If these five questions remain unanswered, there is no basis to claim a channel is safe merely because it sits on a private network or uses TLS.

## 3. Mapping Communication Channels and Trust Boundaries

Consider a document-processing platform: the main API accepts files, dispatches jobs to a sandbox, receives results, and persists data. Each arrow must be treated as a privilege interface subject to abuse.

```mermaid
flowchart LR
    USER["Untrusted client"]
    API["Upload API<br/>authentication and authorization"]
    STORE["Quarantine storage<br/>narrow privileges"]
    QUEUE["Job queue<br/>trusted provenance"]
    SANDBOX["Sandbox parser<br/>no DB credentials"]
    VALID["Result validator<br/>checks schema and semantics"]
    DB[("Document DB")]
    USER -->|"Upload, metadata"| API
    API -->|"File by ID"| STORE
    API -->|"Job ID, object ref, limits"| QUEUE
    QUEUE -->|"Verified job"| SANDBOX
    SANDBOX -->|"Bounded result"| VALID
    VALID -->|"Policy-compliant update"| API
    API --> DB
    SANDBOX -. "No direct access" .-> DB
```

Primary boundaries:

- **Client → API:** Client controls file contents, filenames, metadata, and many headers. They are never proof of authority.
- **API → quarantine/queue:** API may create tasks yet must bind the exact tenant, object, and permitted work; never pass user tokens or system-wide credentials into jobs.
- **Queue → sandbox:** Sandbox receives only a source- and scope-verified task, accessing strictly the target object to analyze.
- **Sandbox → validator:** Results are **untrusted data**, even from an internal process, because a process handling untrusted input may have been compromised.
- **Validator/API → DB:** Higher-privilege service validates results and business conditions before updating; never executes commands or opens paths arbitrarily chosen by the sandbox.

This diagram shows **logical flows**. Actual implementations may use synchronous RPC, queues, temp files, or object storage. Far more important than the transport technology are data provenance, privileges, and verification at each boundary.

## 4. Channels Must Have Explicit Security Contracts

Standard API contracts describe data types; **cross-boundary** contracts must add security semantics.

| Attribute | What to Define | Example |
|---|---|---|
| **Caller identity** | Which identity may send? How is it authenticated? | `upload-orchestrator` permitted to enqueue jobs |
| **Audience/destination** | Which service/queue is the message intended for? | Tokens issued for `parser-worker` rejected at `admin-api` |
| **Action** | Exact operation requested | `file.scan` instead of `execute.arbitrary_command` |
| **Resource scope** | Which object/tenant/session is permitted | Object ID belonging to verified tenant |
| **Schema/version** | Allowed fields, version, and unknown-field handling | Allowlisted schema, no arbitrary object deserialization |
| **Size/rate limits** | Size, depth, item count, request rate, and quotas | Caps on file, metadata, job count, and timeout |
| **Integrity/freshness** | Prevent tampering, replay, or stale data | Signatures/MACs per trust model, TTLs, nonces, or single-use IDs where needed |
| **Response contract** | Which results may return and how they are used | Status enum, digest, bounded findings |
| **Error behavior** | What happens on unauthenticated, policy error, timeout, or bad payload | Deny/hold in pending state; never switch to admin privileges |
| **Observability** | What is logged for inspection without leaking secrets | Job ID, actor, action, result, policy version |

### 4.1. Never Let Self-Asserted Data Become Authority

The message below **does not prove** permission to process tenant B:

```json
{
  "job_id": "job-17",
  "tenant_id": "tenant-B",
  "authorized": true,
  "action": "export_all_documents"
}
```

All fields could originate from an unauthorized source if queue publishing is broad. `authorized: true` is **data**, not a trusted authorization decision. The worker must verify who emitted the message, integrity, actor or system-task authorization, target object, validity conditions, and the worker's own execution permissions.

A narrower contract for the parser:

```json
{
  "job_id": "job-17",
  "operation": "scan_uploaded_file",
  "object_ref": "quarantine/object-92",
  "expected_digest": "sha256:example-digest-placeholder",
  "max_input_bytes": 10485760,
  "schema_version": 1
}
```

**Note:** This is an illustrative payload. An `expected_digest` set by an untrusted caller does not authenticate the document; it must come from a verified source and be checked against actual bytes. Checking object read rights and job provenance remains mandatory.

## 5. Channel Authentication Differs from Action Authorization

An mTLS connection can prove service A is calling service B and protect transport confidentiality/integrity. Yet mTLS **does not confirm** the end user A represents may view a specific document at B. Likewise, a validly signed JWT does not mean every service can honor the token for any action.

### 5.1. Three Distinct Layers of Questions

1. **Channel authentication:** Which endpoint/caller workload is connecting? What verifies the certificate, workload identity, mTLS config, or broker source?
2. **End-user/delegated identity:** On whose behalf is the action requested? Where does delegation come from, and does it carry audience/scope/expiry?
3. **Resource authorization:** May that user or workload perform the action on the exact resource in the current context?

A service may hold permission to **pull jobs from a queue** yet lack permission to **process jobs for every tenant**. Allowed network connectivity is not business authorization.

### 5.2. Common Context-Propagation Patterns

| Context Propagation Approach | Advantages | Traps to Avoid |
|---|---|---|
| **Forwarding user token** | Preserves trace and original claims | Wrong-audience or overly broad tokens exposed across hops; stale claims; leaks in logs |
| **Token exchange/downscoping** | Mints tokens for exact service, scope, and expiration | Token-exchange service must verify delegation source; never self-grant broader scopes |
| **Workload identity + trusted job reference** | Avoids carrying user tokens over queues; worker knows caller identity | Worker must look up/verify subject, task, and current validity |
| **Gateway passes internal assertion** | Cuts duplicate authn at edge when channel is secured | Direct service calls or spoofed client headers break the model |
| **Scoped capability** | Easy to delegate fine-grained access with expiration | Anyone holding capability can exercise its scope; guard against leaks, replay, and plan revocation |

No single pattern fits every service. Choose based on threat model, task duration, revocation needs, data scope, and access paths. **Never pass a shared privileged credential merely to avoid designing proper delegation.**

### 5.3. Confused Deputy When Crossing Boundaries

Suppose service `image-processor` holds permission only to read quarantined images, yet the orchestrator lets it accept `fetch_url`. If the processor has network access to metadata services or admin APIs, an attacker can supply a URL causing the processor to reach unintended resources.

This is a form of *confused deputy*: a component holds a valid capability yet is persuaded to exercise it for an unauthorized request. Mitigations include **omitting arbitrary URL-fetching operations when unneeded**, restricting destinations, verifying resources, blocking unnecessary network paths, and never returning sensitive content to unauthorized callers.

## 6. Protecting Both Inbound and Outbound Data — Not Just Requests

Channels between two zones should treat both **incoming** and **outgoing** data as potentially faulty or malicious, depending on the trust model. A sandboxed process parsing untrusted files can return arbitrary outputs if compromised; logs emitted by a service can likewise contain command injections, bad paths, or forged identifiers.

### 6.1. Input Validation at the Boundary

Controls to consider:

- **Allowlist schemas:** accept only needed fields, types, enums, values, and supported nesting.
- **Resource bounds:** byte sizes, item counts, depth, processing time, decompression ratios, and child file counts; prevent payloads from exhausting CPU/memory/disk.
- **Canonicalization:** normalize and validate paths, URIs, encodings, object names, and signatures in the same canonical representation so checks cannot diverge from execution.
- **Injection prevention:** use parameterized APIs for DB queries; never concatenate payloads into shell commands, SQL, or policy expressions.
- **Avoid arbitrary deserialization:** never deserialize formats allowing clients to pick executable classes/behaviors unless strictly needed and protected.
- **Control metadata provenance:** derive tenant, owner, classification, and permissions from trusted sources rather than fields asserted by lower-privilege callers.

### 6.2. Output Validation and Response Authorization

A response `{"status":"clean","file_path":"/admin/keys"}` from a parser neither proves the file is safe nor permits accessing that path. The receiver must verify:

- Which job produced the result, from the right source and protocol version?
- Was `clean` determined by a trusted scanner or merely a returned field?
- Do paths, object IDs, and digests match **authorized resources**?
- Does the updated record belong to the exact tenant and match the exact job?
- Could error messages or metadata contain secrets, XSS, injections, or strings triggering downstream actions?

**A boundary does not sanitize data automatically.** Receiving a response over mTLS or an internal queue proves only transport/source per that mechanism, not that its contents are safe to execute as commands or elevate privileges.

## 7. Channel Types and Their Attack Surfaces

| Channel | Boundaries Typically Crossed | Specific Risks | Core Controls |
|---|---|---|---|
| **HTTP/REST, gRPC** | Client–API, service–service | Spoofed headers, wrong-audience tokens, internal endpoint bypass, missing object authz | Mutual auth where appropriate, schemas, action/resource PEP, TLS, rate limits |
| **Message broker/queue** | Producer–consumer, process/async | Forged jobs, replay, reordering, duplicate delivery, DLQs holding sensitive data | Producer/consumer identity, topic ACLs, schemas, idempotency, TTL, verify on execution |
| **Unix sockets / IPC** | Sandbox–host service, process–process | Overly broad socket permissions, arbitrary-command RPC, confused deputy | Filesystem/peer rights, narrow command APIs, process credential checks, message validation |
| **Shared memory** | Processes on same host | Wrong write rights, race conditions, TOCTOU, stale data across lifecycles | ACLs, layout/versioning, consistent synchronization, ownership, never trust unverified data |
| **Temp files / object storage** | Processes or services sharing outputs | Path traversal, symlinks, broad read/write rights, post-check tampering | IDs instead of free paths, storage scope, digests, file permissions, atomicity |
| **Webhooks / callbacks** | Third party–API, server–client URL | Source spoofing, replay, SSRF, token leaks, redirects to internal nets | Source auth, URL/egress limits, anti-replay, payload validation |
| **CDNs / signed URLs** | API–downloader–object store | Leaked bearer capabilities, post-revocation use, long-lived links | Authorized issuance, scope, TTL, bucket policies, revocation handling |
| **Cloud control plane** | Runtime/CI-CD–IAM/KMS/config | Policy changes, privilege grants, key leaks, lowering isolation | Separated control-plane rights, SoD, JIT, audits, sensitive-change approvals |
| **Logs/telemetry** | Workload–monitoring system | Tokens and sensitive data flowing to broadly readable stores | Log allowlists, source-side redaction, appropriate ACLs/retention |

Not every mechanism above is needed everywhere. **Attack surface reduction** means removing unneeded channels and keeping remaining ones simple enough to audit.

## 8. IPC Between a Sandbox and a Higher-Privilege Service

IPC can avoid certain network risks, yet never implies two processes share the same trust level. Any program parsing documents, media, or archives must be treated as high-risk whenever it ingests untrusted data.

### 8.1. Design IPC APIs Around a Narrow Task List

**Avoid:**

```text
host.execute(command: string, args: string[])
host.readAnyFile(path: string)
host.forwardAnyUrl(url: string)
host.runSQL(query: string)
```

These APIs turn the host service into an executor of arbitrary actions under elevated privileges.

**Design around defined tasks:**

```text
scanner.inspectObject(jobId, grantedObjectRef)
scanner.reportFinding(jobId, findingEnum, boundedMetadata)
host.finishJob(jobId, scanResultDigest)
```

Every operation must verify the relationship among `jobId`, granted object, caller identity, job state, and valid state transitions. Never let a sandbox pick a host `file_path` that the host then opens with higher privileges.

### 8.2. Peer Identity and Socket Permissions

For Unix domain sockets or named pipes, inspect OS-provided peer authentication mechanisms where supported; never rely solely on a socket residing in an "internal" directory. File/socket permissions, process user/group, mounts, and process paths all affect reality. Another user on the host able to open a privileged socket can invoke the same RPC.

If IPC passes through shared memory, define map/write rights, structure layout, synchronization protocol, race prevention, and memory ownership duration. A lower-privilege side can modify data **after the higher-privilege side checks it but before using it**; copy into trusted memory or apply appropriate consistency mechanisms.

### 8.3. Sandboxes Still Need Technical Privilege Restrictions

Even with narrowed IPC APIs, sandboxed processes must never hold DB credentials, admin secrets, host filesystem write rights, abilities to spawn privileged containers, or unnecessary network access. If a channel is abused, least OS/IAM rights and network caps prevent lateral expansion.

**Defense in depth** here combines: strict IPC schemas, peer authentication, job/object mappings, process sandboxes, isolated storage, restricted egress, and separated host rights. Multiple layers add value only if they do not all trust a single `isTrusted` flag set by the sandbox.

## 9. Asynchronous Channels: Queues, Events, and Long-Lived Jobs

Queues decouple request receipt from execution time. That improves availability and scaling, yet also creates windows where **permissions and data can go stale**.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API/PEP
    participant Q as Queue
    participant W as Worker
    participant PDP as Policy/authority source
    participant S as Result store
    U->>API: Request document export
    API->>PDP: Check permission to create task
    PDP-->>API: ALLOW at creation time
    API->>Q: Job ID + scope + resource + expiry
    Note over Q,W: While queued, permissions or resource may change
    Q->>W: Deliver job (may be retried)
    W->>Q: Verify provenance, schema, TTL, idempotency
    W->>PDP: Verify current execution permission / granted delegation
    alt Eligible
        PDP-->>W: ALLOW per policy
        W->>S: Write private scoped output
    else Lacks valid permission
        PDP-->>W: DENY or UNKNOWN/ERROR
        W-->>Q: Do not execute; controlled error/wait handling
    end
```

### 9.1. Do Not Trust Message Contents as Proof of Permission

Producer **authentication** can use broker ACLs or properly designed message signatures/MACs. Yet a valid producer can still emit an **out-of-scope job** if buggy or compromised. Consumers must verify that the job was created by an authorized workflow, action/resource/tenant match policy, and the workload holds execution rights.

If a job carries **pre-granted time-bounded authorization**, clearly define how long it remains valid and revocation rules. Never infer permanent authorization from a boolean flag.

### 9.2. Retries, Replay, and Processing Order

Queue systems offer varying delivery semantics. Designs should **assume duplicate delivery or lost acknowledgments can happen**, unless proven otherwise for a specific service.

- Use `job_id` and consumption state to enforce **idempotency** where actions require it.
- Block replays beyond valid windows; tokens or capabilities carry expirations and scopes.
- For ordered operations (permission changes, delete/restore, payments), design versioning or state-transition guards.
- Bounded retries with exponential backoff where suitable; avoid hammering a struggling dependency.
- Dead-letter queues (DLQs) need access policies and retention limits, avoiding raw payloads/tokens by default or overly broad read permissions.
- When a job partially fails, reconcile true state before retrying; a timeout does not prove the prior step did not commit.

### 9.3. Jobs Must Never Become an Authorization Bypass

An API might forbid user A from viewing B's report while still letting user A push an `export(B)` message onto the queue. If a worker trusts the "internal" queue, it will export B's data. Therefore enforce checks across **every job-creation path**, message-publishing permission, and execution permission. Broker producer controls complement—never replace—business policy at the consumer.

## 10. Data Channels via Files, Object Storage, and Capabilities

Two processes or services sometimes communicate through files: A writes an object, B reads and processes it. This remains a boundary even without a direct HTTP call.

### 10.1. Common Traps

1. **Caller-chosen paths:** `../` or symlinks can redirect a higher-privilege process to open a different file.
2. **Object swapped post-check:** A file's contents are altered between digest/schema validation and actual processing.
3. **Public copies:** Input stays safe in quarantine, yet result files default to a public bucket.
4. **Shared access credentials:** Worker for tenant A can list or download tenant B's objects.
5. **Filenames carrying untrusted data:** Interpolated unnormalized into shells, logs, URLs, or queries.
6. **Over-retained files:** Scratch areas, copies, logs, or snapshots keep data past original intent.

### 10.2. Use Bound Object References

Instead of passing `"/any/path/on/host"`, pass a system-issued `object_ref` bound to tenant/job and authorized store. Service B confirms the object belongs to the job, checks permissions, and bounds reads. When using digests, compare against actual bytes within an appropriate trust model.

When using signed URLs/capabilities, specify **who may issue them**, **object and action scope**, **expiration**, **where they may leak**, and **revocation ability**. Any valid bearer capability URL can be redeemed by whoever holds it; therefore never treat an unguessable infinite-lived URL as sufficient authorization.

## 11. Callbacks, Webhooks, and SSRF at External Boundaries

An order system receives webhooks from a payment provider reporting `payment.completed`. If the backend trusts `{"status":"paid"}` from any client, an attacker can trigger internal state changes with a forged message. Verify **origin and integrity**, bind events to real transactions, handle duplicates, and protect state transitions.

### 11.1. Webhook Protection Methods

| Issue | Control |
|---|---|
| Source spoofing | Verify partner signatures/MACs or mTLS per protocol; manage keys and rotation |
| Replay | Validate event IDs, expiration, timestamps, and processing state appropriately |
| Malformed payload | Schema and enum checks, transaction references, tenant, amount/currency reconciled against trusted source |
| Compromised third party | Never let webhooks grant broad rights; allow only business-conditioned state transitions |
| Connection failures | Handle retries/idempotency and unknown states instead of blindly marking success |
| Secret leaks | Never log raw signatures, tokens, or sensitive payment data |

Even a validly signed webhook may deliver an event **unrelated to the transaction** or a duplicate; a signature alone does not prove every business transition is valid.

### 11.2. Callback URLs and SSRF

A feature letting users enter a URL for the system to call back is a **cross-boundary egress channel**. If the service can connect to internal networks, metadata services, or the control plane, URLs can be abused to make the service reach resources the user cannot access.

Measures scaled to purpose:

- Omit arbitrary callback URLs if unneeded; prefer pre-registered, ownership-verified destinations.
- Validate scheme, hostname, port, and allowed targets; handle DNS resolution, redirects, private/link-local addresses, and DNS/target rebinding between check and connect.
- Restrict egress at the network/identity layer so the process cannot reach unneeded assets even if URL filters have bugs.
- Never forward admin tokens, cookies, or secrets to caller-chosen URLs.
- Cap call counts, response sizes, and timeouts, and never execute response contents as commands.

Simple regex checks on URL strings **are insufficient** against address variants or redirects. Under strict requirements, route outbound calls via a dedicated egress proxy or service with controlled network scope.

## 12. Cross-Tenant, Cross-Cell, and Multi-Zone Channels

Per-tenant or per-cell isolation holds meaning only when **routers, event buses, shared stores, and orchestrators** do not become cross-zone read/write paths.

```mermaid
flowchart TD
    CLIENT["Client with tenant identity"]
    ROUTE["Tenant router: trusted attribute mapping"]
    A["Cell A: API + worker + DB"]
    B["Cell B: API + worker + DB"]
    BUS["Shared event bus: ACL + schema + tenant scope"]
    CP["Control plane: IAM, deploy, routing"]
    CLIENT --> ROUTE
    ROUTE --> A
    ROUTE --> B
    A --> BUS
    B --> BUS
    CP --> A
    CP --> B
    A -. "No direct connection unless authorized" .-> B
```

### 12.1. Common Bypass Points

- Router trusts client-supplied `X-Tenant-Id` without binding to session or trusted attribute sources.
- Cell A holds a service credential able to publish messages into cell B's topics.
- Shared analytics, backups, or logs aggregate all tenants under broad read access.
- Global CI/CD tokens can edit network policies or secrets across all cells without change controls.
- An orchestrating service acts on behalf of multiple tenants without checking per-action/resource rights (*confused deputy*).
- Worker "support" functions read cross-cell without scope, conditions, or audit trails.

**Network policies** shrink unnecessary connectivity, yet an allowed connection still needs business authorization at the receiver. **DB RLS** adds row-level control, yet cannot replace trusted tenant context, effective role checks, or backup/export paths.

### 12.2. Authorized Cross-Zone Data Sharing

A business use case might need cross-cell aggregation. Rather than opening credentials to read every zone's DB, define a **bounded export data contract**: metric types, coarsened identifiers, purpose, recipient, scope, retention policy, and usage controls. Assess re-identification risks, sensitive metadata, and permissions to run aggregate queries.

Legitimate paths do not require broad access. Explicitly documenting allowed channels preserves non-bypassability and bounds blast radius if one zone is compromised.

## 13. The Control Plane Is Also a Boundary Requiring Protection

Many reviews inspect only API data flows while missing channels capable of altering **isolation configuration itself**.

| Control-Plane Channel | Impact If Abused | Protections Needed |
|---|---|---|
| Runtime → IAM | Grants self access to DBs or other zones' secrets | Runtime roles cannot edit IAM; separate change workflows |
| CI/CD → cluster | Runs privileged workloads, mounts host/secrets, disables policies | Protect pipeline artifacts, narrow deploy rights, inspect manifests |
| Admin → network policy | Opens egress/ingress to other cells | SoD or risk-based approval, auditing, and drift detection |
| Orchestrator → KMS | Uses keys to decrypt assets across zones | Task-scoped key policies, privilege caps, separate key administration |
| Support tool → user impersonation | Accesses data under another user's identity | Scoped, time-bounded sessions, authentication, justification, independent audit |
| Break-glass → production | Bypasses standard paths during incidents | Defined exception policies, strong auth, expiry, alerts, and post-review |
| Observability/admin → logs | Reads or deletes multi-tenant event data | ACLs, retention, integrity protection, and content limits |

If a sandbox cannot read keys directly yet can send an unauthenticated `rotate_key_policy` RPC to the control plane, initial isolation is broken indirectly. Every **protection-altering API** must be treated as a sensitive action and independently authorized.

## 14. Communication Errors: Fail Securely Without Unneeded Downtime

Boundaries can fail due to networks, policy services, brokers, clock skew, queue backlogs, token sessions, schema changes, or state drift. Design **safe behaviors** per failure instead of ad-hoc fallbacks.

| Situation | Unsafe Reaction | Design Handling |
|---|---|---|
| Caller identity unverified | Trust because request comes from internal subnet | Deny protected operation; return appropriate auth error |
| Policy service times out | Allow to avoid raising latency | Never return `ALLOW`; hold/deny with operational signals |
| Wrong-audience or expired token | Continue because service knows caller | Never accept as authorization; obtain valid credentials per flow |
| Invalid response schema | Default missing fields to valid values | Reject data or transition to controlled `ERROR` state |
| Job redelivered | Execute side effects twice | Idempotency, job locking/state, reconcile before retry |
| Long queue backlog | Execute using stale permission flags | Verify expiry, state, and current execution authorization |
| Object store connection fails | Copy sensitive data to a "temp" public bucket | Keep data in controlled private store; bounded retries |
| Sandbox crashes or hangs | Rerun parser with higher host privileges | Preserve sandbox, quotas, timeouts, and failed-job handling |
| Callback/webhook times out | Treat missing response as success | Reconcile state via authoritative source; bounded retries |
| Mandatory audit system fails | Dump full sensitive payloads to console | Halt or switch to approved durable audit fallback |
| Channel migration in progress | Leave both unprotected old API and new API active | Protect both during transition; retire old path once done |

**Fail secure** does not mean every error must crash the entire product. Non-sensitive tasks can proceed independently, jobs can queue, bounded retries can run, or pre-assessed fallbacks can engage. What must hold is that **missing proof never becomes permission** and fallbacks never introduce weaker data channels.

### 14.1. Timeout Does Not Mean Unexecuted

When an RPC times out, the receiver may have already committed the change while the response was lost. If the caller resends `grantRole`, `chargePayment`, or `deleteObject` without state tracking, consequences can duplicate or reorder.

Include trusted `operation_id`/idempotency keys, state-query endpoints, and atomic execution conditions where possible. For sensitive actions, define handling for **unknown-outcome** states so the system neither logs false success nor escalates privileges on retry.

## 15. Observing Channels Without Creating Another Leak Channel

To investigate cross-boundary calls, logs must correlate caller, action, resource, policy decision, and outcome. Yet logs themselves become a **cross-boundary data leak** if they record payloads, tokens, or document contents.

### 15.1. Structured Event Example

```json
{
  "event": "cross_boundary_job_executed",
  "correlation_id": "req-731",
  "job_id": "job-17",
  "caller_workload": "upload-orchestrator",
  "receiver_workload": "isolated-parser",
  "operation": "scan_uploaded_file",
  "decision": "allow",
  "result": "completed"
}
```

Values are illustrative. Depending on risk and privacy policies, even `job_id` or correlation IDs may need storage, access, and linkability limits.

**Never log:** raw access tokens, cookies, API keys, private keys, bearer-capability URLs, bodies containing sensitive data, raw files, or stack traces exposing secrets.

### 15.2. Trace Context Is Untrusted Data

A client-passed `traceparent`, `request_id`, or custom correlation header helps observability yet **is not identity proof**. Never use it as an authorization key or to skip rate limits/tenant checks. When shipping logs/traces centrally, define access boundaries and retention on the observability platform.

**Signals to monitor:** rejection rates for wrong source/schema, out-of-scope requests, job replays, expired permission caches, egress outside allowlists, invalid webhook signatures, retry/timeout counts, policy changes, and effective runtime privileges.

## 16. Reducing Channels and Simplifying Protections

Adding a network hop does not create isolation; adding a protocol or queue does not create security. Every new channel requires schemas, identity, policies, retries, logs, monitoring, lifecycle, and an owner.

### 16.1. Choices That Shrink Attack Surface

| Change | Security Value | Trade-off |
|---|---|---|
| Remove broad-privilege debug endpoints | Eliminates an unnecessary execution path | Needs controlled alternative diagnostics |
| Replace `execute(command)` with narrow business APIs | Cuts confused deputy, injection, and privilege escalation | Adds contract and version design |
| Send `job_id/object_ref` instead of raw payloads/tokens | Cuts secret copies, narrows message scope | Consumer must query authoritative source and handle TTL/availability |
| Use destination-restricted egress proxies | Cuts SSRF risk from low-trust processes | Adds dependency and operational policies |
| Issue credentials per workload and task | Shrinks blast radius on token leak | Must manage lifecycles, revocation, and rotation across many identities |
| Protect private result store, issue short capabilities | Avoids proxying all data while bounding rights | Requires TTL, leak, and revocation controls |
| Standardize schemas/versions and outcomes | Fewer conflicting interpretations across services | Requires version-compatibility contracts and tests |

One design using **one narrow, controlled API** can be safer than ten APIs each trusting that "the upstream service already authenticated." Conversely, dumping every privilege into a single super-service just to cut channel count makes credential compromise systemic. **Economy of mechanism must pair with least privilege and defense in depth.**

## 17. Verifying Cross-Boundary Channels with Negative Tests

Tests must verify **real effects** in DB, object storage, queues, IAM, and downstream systems. Never treat an HTTP `403` as sufficient if side effects already occurred before responding.

| Test Case | Scenario | Evidence That Must Be Proven |
|---|---|---|
| **Invalid caller** | Another process attempts to invoke host RPC/IPC | Channel denies; no privileged action executes |
| **Wrong tenant** | Job for A references object B | Zero reads/writes on B; zero cross-tenant outputs |
| **Wrong audience** | Token issued for service A used at service B | B denies; never pulls identity from unverified claims |
| **Spoofed headers** | Client sets another user's `X-User-Id` or `X-Tenant-Id` | Grants no privileges; receiver uses trusted source |
| **Extra/invalid schema** | Send disallowed fields, excessive nesting, or oversized payload | Rejected; neither saved nor forwarded |
| **Forged parser result** | Sandbox returns out-of-job object ID, path, or status | Validator stops host from reading/writing out of scope |
| **File altered post-check** | Modify bytes in object/IPC between verification and use | Digest/version or atomic check detects mismatch |
| **Job replay** | Same job ID resent or out of order | Side effects do not exceed valid counts/conditions |
| **Revoked permissions** | Permissions change while job sits in queue | Consumer does not rely on stale `authorized` flags outside policy |
| **SSRF/callback** | Callback points to internal network or redirects | Egress and validator reject out-of-scope targets; zero token leaks |
| **Wrong-source webhook** | Send "success" body missing valid signature/ID | Neither updates transaction nor grants rights |
| **Direct storage** | Use object key lacking capability | Cannot download private document |
| **PDP failure** | Timeout, `UNKNOWN`, schema-invalid decision | Protected operation does not execute |
| **Network policy** | Sandbox tries connecting to unneeded DB/IAM/KMS | Zero real connectivity or privilege |
| **Worker credentials** | Use parser privileges to alter IAM or read other tenants' secrets | Blocked at source; appropriate test audit recorded |
| **Crash/retry** | Sandbox crashes mid-output-write, worker retries | Neither duplicate publications nor corrupt data |
| **DLQ and telemetry** | Send message holding dummy token/test secret | Sensitive values do not spread to unauthorized stores |
| **Control plane** | Use runtime role to alter network policy or make bucket public | Lacks permission; real change prevented |

### 17.1. Sample Test Specification

```text
TEST: parser-cannot-read-other-object
Actor: isolated-parser workload identity
Input: job for object A; forged response referencing object B
Expected:
  - Validator does not use object B as result source.
  - DB and storage B are never read, written, or published.
  - Zero admin tokens are passed into sandbox.
  - Error event emitted without file contents or secrets.
Evidence:
  IPC/RPC outcome, DB audit, storage access log, queue state,
  identity permissions, policy version
PASS:
  Zero out-of-scope actions across all relevant targets.
```

Run tests in authorized environments with synthetic data and low-privilege accounts. Clearly classify any failed test: business policy bug, channel bug, misconfiguration, dependency failure, or missing observability.

## 18. Architecture Review: Matrix of Boundaries to Protect

Before go-live, a review table can track:

| Source → Destination | Required Identity and Privileges | Allowed Data / Commands | Boundary Controls | On Failure | Test / Owner |
|---|---|---|---|---|---|
| Client → Upload API | Authenticated user, tenant document-create permission | Bounded file and schema-valid metadata | API PEP, size limits, object/tenant checks | Reject or pending | API owner: wrong-tenant/oversized upload |
| API → queue | `upload-orchestrator` permitted on exact topic | Job ID, object ref, action, expiry | Broker ACL, schema, job provenance | No out-of-scope job | Queue owner: unauthorized producer |
| Queue → parser | Worker identity, valid job | Specific object, scan operation | Consumer validation, storage scope, TTL | Safe halt/retry | Worker owner: forged/replayed job |
| Parser → validator | Identified sandbox process, job-scoped results | Status enum, digest, bounded findings | Schema, object rights, job context, output validation | No DB update | Validator owner: forged path/object |
| API → DB | Service identity, per-tenant/action rights | Update verified objects | Business PEP, DB roles, transactions/versions | No bad commit | DB/API owner: TOCTOU |
| API → storage | Service identity, rights on target objects | Private output files | Object ACL/IAM, post-authz capability | No publish | Storage owner: direct access |
| Webhook → API | Verified partner source | Events for matching transactions | Signatures, anti-replay, state machine | Pending/reconcile | Integration owner: fake webhook |
| Runtime → IAM | Normally zero IAM admin rights | None | IAM deny/minimal roles | No self-escalation | IAM owner: permission test |

A matrix passes review only when **every path—including disallowed ones—has an owner and concrete evidence**. If an "internal" channel remains where nobody can say who sends and who blocks, the architecture review is incomplete.

## 19. Sample ADR: Selecting Secure API–Sandbox Communication

**Context:** A user-file processing app. The parser runs in a sandbox yet must send results back to the main system. The legacy design let the parser read host files via paths inside messages and return raw SQL fragments to update metadata directly.

| ADR Item | Content |
|---|---|
| **Assets** | Customer data, DB metadata, API secrets, host filesystem, and admin rights |
| **Threat model** | Input files may trigger unauthorized code execution with the parser process's privileges |
| **Invariant** | Parser cannot read/write outside granted objects and cannot cause the host to run arbitrary commands |
| **Option A** | Keep generic `readAnyFile/executeSQL` RPCs; rely on internal socket for protection |
| **Option B** | Per-job object refs, narrow RPCs, peer authentication, result validator, and API/DB authorization |
| **Illustrative decision** | Choose B; remove methods allowing arbitrary paths/commands |
| **Privilege scope** | Parser reads only per-job quarantine objects; zero DB/IAM credentials or unneeded egress |
| **Failure handling** | Unverified result → job fails/holds; never widen rights or update DB |
| **Trade-offs** | Requires versioned contracts, job–object mappings, validator implementation, and retry handling |
| **Evidence** | Mock parser returning out-of-scope paths, wrong-tenant jobs, bad tokens, malformed payloads, simulated sandbox compromise |
| **Residual risks** | Shared validator bugs, leaked orchestrator credentials, host/storage misconfigs; requires auditing and independent tests |
| **Owners** | API, runtime/sandbox, DB/storage, and security teams |

Option B adds a validator step yet **reduces the capabilities** a low-trust process can request from the host. That is the difference between "fewer network hops" and **fewer complex, hard-to-audit privilege mechanisms**.

## 20. Case Study Exercise: Designing and Protecting All Channels

A document-management SaaS has this architecture:

```text
Browser -> Public Gateway -> Document API
                              -> Message Queue -> File Parser Sandbox
                              -> Object Storage
                              -> Database
Document API -> User-entered partner webhook callback URL
Support tool -> Internal Document API
CI/CD -> IAM, router, network policy
```

Current traits:

- Document API passes raw access tokens and client-sent `tenant_id` into messages.
- Parser uses a Unix socket to call `host.readFile(path)` and `host.runSQL(query)`.
- Worker lacks direct DB rights yet can call `host.runSQL` with arbitrary queries.
- Output objects are placed in a bucket allowing downloads via non-expiring URLs.
- Customer-entered callback URLs are called from a process with network access to the control plane.
- When the policy service times out, the API switches to `ALLOW` to prevent queue buildup.
- Support staff use an `/internal/documents/{id}` endpoint protected only by being on the private network.

### Practical Tasks

1. Draw complete **trust boundaries** and data, IPC, network, queue, storage, and control-plane flows.
2. Identify at least **eight** unintended boundary-crossing paths; distinguish data paths from control-privilege paths.
3. Design the parser job contract: operation names, object ref, allowed sources, schema, TTL, scope, quotas, and error states.
4. Propose replacing `readFile(path)` and `runSQL(query)` with narrow job/resource-bound APIs; specify which side validates results.
5. Describe how to handle user permissions revoked while jobs sit queued, or messages replayed post-completion.
6. Design egress/callbacks to prevent SSRF, token leaks, and internal admin resource calls.
7. Clarify which file-download mechanism aligns with current permissions, link lifetimes, and revocation needs.
8. Define at least **six negative test cases** and PASS/FAIL evidence, covering wrong-audience tokens, bad schemas, forged jobs, timeouts, and internal API paths.
9. Write a short ADR selecting an implementation approach, performance/availability trade-offs, and residual risks.

### Resolution Guidance

- **Separate technical and business privileges:** User tokens do not need to enter the sandbox when using an authoritative job model; parser service identity confers no DB-modification rights.
- **Shrink IPC capabilities:** Host API accepts only finite operations, never arbitrary SQL/shells/paths; validator binds responses to jobs and granted resources.
- **Control provenance and timing:** Messages carry authenticated provenance, scope, state, idempotency, expiration, and runtime policy checks.
- **Constrain egress:** Callbacks must never reach the control plane or internal networks; never forward credentials to client-chosen URLs.
- **Protect storage:** Private by default; issue object-specific download authority with expiration/revocation matching requirements.
- **Fail secure:** PDP timeouts or invalid messages never yield `ALLOW`; queue/hold errors with operational alerts.
- **Never trust private networks:** Support endpoints still require identity, per-document authorization, justification/scope, and appropriate audit trails.
- **Inspect final effects:** A rejected request must never concurrently create jobs, write DB, mint URLs, or alter IAM via side paths.

## 21. Cross-Boundary Channel Design Checklist

- [ ] Identified assets, principals, actions, and network, process, tenant, data, control-plane, and vendor boundaries?
- [ ] Inventoried HTTP/gRPC, queues, IPC, shared memory, files/objects, webhooks, signed URLs, logs, and admin paths?
- [ ] Every channel has clear **source/destination**, identity, privileges, data, and an explicit owner?
- [ ] Workload identity distinguished from end-user identity and per-action/resource authorization?
- [ ] Unverified caller-supplied `tenant_id`, `authorized:true`, roles, or headers never treated as authorization proof?
- [ ] Credentials have appropriate scope, audience, expiration, and revocation paths; broad tokens never forwarded needlessly?
- [ ] Channels enforce allowlisted schemas, size/depth limits, enum checks, and version-compatibility policies?
- [ ] IPC/RPC stops low-privilege processes from running arbitrary commands, SQL, paths, or URLs under host privileges?
- [ ] Every output from processes handling untrusted inputs is semantically validated and bound to exact job/resource?
- [ ] Queues enforce producer/consumer identities, ACLs, idempotency, TTLs, anti-replay, and DLQ access controls?
- [ ] Delayed jobs verify state and permissions per business requirements at time of execution?
- [ ] Intermediary files/objects enforce per-object permissions, TOCTOU handling, copy management, and deletion timelines?
- [ ] Signed URLs/capabilities have authorized issuers, scope, expiration, and mechanisms meeting revocation commitments?
- [ ] Webhooks verify source, anti-replay, and transaction state reconciliation; callbacks restrict targets and egress?
- [ ] Cross-cell/tenant routing uses trusted attribute sources, stopping service A from acting on B outside policy?
- [ ] Runtimes lack permissions to alter IAM, networks, KMS, or isolation configs outside their task?
- [ ] Timeouts, `UNKNOWN/ERROR`, job replays, crashes, or dependency failures trigger zero privilege-widening fallbacks?
- [ ] Logs/traces give sufficient observability without creating copy channels for raw tokens, secrets, or customer data?
- [ ] Unneeded channels eliminated; remaining ones apply attack surface reduction and defense in depth?
- [ ] Conducted negative tests using real identities and verified final effects in DB, queues, storage, IAM, and audits?
- [ ] ADR records boundaries, options, trade-offs, residual risks, owners, and go-live acceptance criteria?

**Key takeaway:** *Isolation* is not only creating separate zones, but **tightly governing every channel permitted across boundaries**. Channels must authenticate the right caller, carry only necessary data and authority, verify context and results at the receiver, bound side effects, prevent replay/TOCTOU, and fail safely. An internal message, Unix socket, signed URL, or callback is merely a plumbing tool; it creates no trust on its own. Secure design places **least privilege, secure defaults, complete mediation, defense in depth, and attack surface reduction** at both ends of every critical channel, then proves via testing that a compromised zone cannot use that channel to seize privileges in another.
