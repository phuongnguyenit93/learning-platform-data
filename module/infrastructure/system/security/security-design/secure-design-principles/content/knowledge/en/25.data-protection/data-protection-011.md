# Designing Sensitive Data Flows

## Learning Objectives

After this lesson, you will be able to:

- Explain **sensitive data flows** from origination/intake through processing, storage, sharing, copying, retention, and deletion.
- Draw **data flow diagrams (DFDs)** annotated with data classifications, actors, systems, stores, and **trust boundaries**, rather than merely service-to-service network links.
- Classify data by **sensitivity, owner, tenant scope, purpose, and lifetime**, pinpointing where security requirements must be enforced.
- Apply **data minimization, least privilege, secure defaults, fail secure, complete mediation, and defense in depth** at every processing and handoff step.
- Clearly distinguish **authentication, object-level authorization, encryption, tokenization, pseudonymization, integrity, and auditing**, understanding why none replaces the others.
- Uncover overlooked **secondary paths**: caches, temp files, queues, retries, dead-letter queues, logs, traces, backups, search indexes, aggregates, and external partners.
- Design multi-tenant API/worker security contracts covering data provenance, authoritative metadata, state, actions, versions, and side effects.
- Construct **threat models**, positive/negative test matrices, incident plans, and **ADRs** proving data flows were vetted prior to deployment.

## 1. What Is a Sensitive Data Flow?

**Sensitive data** is information whose unauthorized access, disclosure, tampering, loss, or misuse can harm individuals, organizations, or systems. It spans personal data, financial details, health records, customer documents, trade secrets, credentials, cryptographic keys, tokens, or metadata enabling private inference.

**Designing sensitive data flows** means mapping and governing **every step where data is created, received, transformed, stored, transmitted, copied, queried, released, or deleted**. The objective is not merely guarding one database, but protecting **data across every boundary and state of existence**.

A sensitive record may pass through:

```text
Source / sender
  -> API / authentication and intake boundary
  -> queues / processors
  -> primary store / temporary store
  -> caches / indexes / logs / copies
  -> reports or derived data
  -> authorized users / partners
  -> justified retention
  -> expiry / deletion / copy disposal
```

At every arrow, ask:

1. **Which data** flows here, and does it carry sensitive information?
2. **Which user or workload** is authorized to read or modify it?
3. **What purpose** and basis justify the transfer?
4. **Which trust boundary** is crossed?
5. **What preconditions** must hold before the transfer executes?
6. **Where do data and copies linger** after this step finishes?
7. **On failure or attack**, what prevents data from taking an unauthorized path?

> **Core principle:** Never design "one secure happy path" while neglecting every side path. Sensitive data must be protected across **all paths reaching the same asset or its copies**.

### Opening Example

A SaaS lets Tenant A upload PDF invoices, run OCR, and export reports:

- User A uploads a PDF over HTTPS.
- The API writes the file to staging storage.
- A worker reads the file for OCR, extracting text.
- Metadata and text land in databases, search, or object storage.
- A preview image and an export ZIP are generated.
- The user shares the ZIP with a partner via an expiring URL.
- Logs, caches, DLQs, and backups inadvertently capture extra copies.

An architecture saying only "API → DB uses TLS" **misses most of the data flow**. A worker holding bucket-wide credentials or a log capturing OCR text still leaks data even if the DB is encrypted.

## 2. Distinguishing Original Data, Derived Data, and Metadata

A common mistake is labeling only the **original uploaded file** as sensitive. In reality, many downstream artifacts hold enough detail to cause equivalent harm:

| Artifact | Examples | Attention Required |
| --- | --- | --- |
| **Raw input** | Invoice PDF, user-submitted form | Can hold full customer contents |
| **Parsed / extracted data** | OCR text, line items extracted from PDF | Often just as sensitive as the source file |
| **Derived artifact** | Thumbnails, first-page previews, ZIPs, CSVs | Can expose contents via images/previews/exports |
| **Metadata** | Owner, tenant, filename, location, timestamps | Can reveal identities or business structure |
| **Index / search record** | Search tokens, document snippets, embeddings | Can enable inference or reconstruct private text |
| **Authorization state** | ACLs, share grants, memberships, resource labels | Tampering can unlock unauthorized access |
| **Temporary state** | Buffers, scratch files, job payloads, caches | Can outlive requests |
| **Secret / capability** | API keys, session tokens, signed download URLs | Exposure unlocks protected resources |
| **Audit reference** | Actor IDs, resource IDs, sensitive actions | Vital for forensics yet still needs privacy controls |
| **Aggregated data** | Revenue totals across small groups | Small groups risk inferring individual records |

**Label inheritance rule:** Copies and derived data **never automatically become public** merely through format conversion, compression, encryption, or table migration. Re-evaluate disclosure risks and permitted purposes explicitly.

### Classification Dimensions

- **Confidentiality:** Who may read the data?
- **Integrity:** Who may modify contents, labels, owners, or sharing scopes?
- **Availability:** What happens if data is lost or one tenant exhausts shared resources?
- **Privacy:** Can data identify/link individuals, correlate behavior, or infer private facts?
- **Provenance:** Where did it originate, how was it processed, and is it trustworthy for authorization?
- **Retention:** Until when is it kept, who approves exceptions, and how are copies handled?

A `tenant_id` field is not secret like a signing key, yet its **integrity** is critical to stop cross-tenant leaks.

## 3. Start with Data Inventory and Processing Purpose

Before designing APIs or picking databases, know **exactly which data exists**.

### Sample Data Inventory

| Data Asset | Source | Label | Owner | Purpose | Processing / Storage | Keep Until |
| --- | --- | --- | --- | --- | --- | --- |
| Invoice PDF A1 | Tenant A user | Restricted customer data | Tenant A / owner per policy | Storage & extraction | API, staging, worker, private storage | Invoice lifecycle |
| OCR text A1 | Worker | Restricted, inherited from A1 | Same scope as A1 | Search / classification | Worker, DB, search index | Derived-data policy |
| Share grant G1 | Verified owner | Sensitive authz metadata | Access-control service | Partner read of A1 | Grant DB, policy cache | Expiry/revocation; separate audit |
| Export ZIP Z1 | Worker | Restricted aggregate | Tenant A | Report download | Staging, private artifact storage | Export retention |
| Audit event | API / PDP / worker | Security metadata | Security / platform | Permission forensics | Audit sink and backups | Audit tier schedule |
| Signing key | Key management | High-sensitivity secret | Security platform | Sign valid grants | KMS/HSM or secret store | Key/rotation lifecycle |

This is an illustration, not a default retention policy. All lifetimes must reflect **processing purposes, product constraints, and applicable duties** rather than arbitrary uniform numbers.

### Inventory Questions to Answer

- Which source is **authoritative** for tenant, owner, classification, and consent/grants?
- How many copies do **previews, exports, OCR, search, telemetry, and backups** generate?
- Which **third parties** receive data, in what format, and why?
- Where do credentials or keys capable of **decrypting or reading** reside?
- Who can query, download, restore, or delete data?
- If a tenant revokes access or requests deletion, which versions and copies must update?
- Which untrusted inputs could carry malicious payloads or spoof classification labels?

### Inventory Beyond the "Main Path"

A DB table has replicas, snapshots, audit triggers, and CDC streams. Webhooks have retry queues; uploads pass through proxy buffers or malware scanners. Inventories must capture **sources, stores, and consumers**—not just owning service names.

## 4. Drawing DFDs with Explicit Trust Boundaries

A **Data Flow Diagram (DFD)** maps **which data** moves between processes, stores, and external actors. Deployment diagrams showing only service names and ports hide classification, authority, and copies.

### Logical DFD for Multi-Tenant SaaS

```mermaid
flowchart TD
    U["User / tenant A: PDF with PII"] -->|HTTPS upload, credential| GW["Gateway / API boundary"]
    GW -->|Verified principal + file stream| API["Document API / authz PEP"]
    API -->|Server-owned metadata| DB[("Metadata + grants DB")]
    API -->|Restricted bytes| STAGE[("Private staging store")]
    API -->|Job ID + scope ref| Q[("Job store / queue")]
    Q -->|Trusted job reference| W["OCR/export worker identity"]
    W -->|Read input in approved scope| STAGE
    W -->|Restricted OCR text| SEARCH[("Private index / search")]
    W -->|Private output| ART[("Artifact storage")]
    API -->|Authorized download| ART
    API -->|Scoped share grant| EX["Approved external recipient"]
    API -.->|Minimal audit metadata| AUD[("Protected audit sink")]
    W -.->|Job outcome, no raw content| AUD
    STAGE -.->|Lifecycle governed| CLEAN["Cleanup reconciler"]
    DB -.->|Controlled backup| BK[("Backup/restore store")]
    ART -.->|Controlled backup if required| BK
```

**Reading the diagram:** Solid arrows show operational data or privilege flows; dashed arrows highlight secondary paths needing separate policies. A diagram never proves implementation safety on its own—reconcile against **routes, networking, workload IAM, adapters, caches, and infrastructure configs**.

### Annotate Every Trust Boundary

| Boundary | Input | Guards / Evidence Needed | Never Trust |
| --- | --- | --- | --- |
| Client → API | Credentials, files, filenames, tenant IDs | Authn, action/resource authz, schema/size checks, rate limits | Self-asserted `isAdmin` or `tenantId` |
| API → staging | Bytes + object metadata | Server-generated keys, owner/scope, private default, IAM | Client-chosen paths |
| API → queue | Job requests | Authoritative job ID/actor/scope stored securely | `approved=true` flags in events |
| Queue → worker | Possibly duplicated/late messages | Producer auth, authoritative job load, version/expiry, idempotency | Message payloads granting privileges |
| Worker → DB / index | Extracted text | Inherited labels, scoping, output validation, DB/index authz | OCR text driving authz metadata |
| Worker → artifact | ZIPs / previews | Private default, owner, checksum/version, publish gate | "Worker created it" meaning public |
| API → external recipient | Grants / links / files | Exact recipient/action/object/expiry, share policy | Signed token granting blanket rights |
| Service → audit / logs | References / outcomes | Allowlists, redaction, tenant scope, retention | Arbitrary raw bodies/errors logged |
| Store → backup | Snapshots / replication | ACLs, encryption, restore policies, retention | Backups inheriting open read rights |

### Three Distinct Boundary Types

1. **Network:** Traffic crossing gateways, VPCs, zones, or providers.
2. **Authority:** What a principal may do to an object/action regardless of network location.
3. **Data / storage:** Bytes crossing control domains: DB → index, staging → artifact, logs → SIEM, prod → test.

Marking only network boundaries misses **internal leaks** caused by overly broad service identities or authorization caches.

## 5. Define Invariants Before Implementing Flows

A **security invariant** is a property that must remain true across every valid execution path.

For Tenant A's invoice PDF A1, define:

```text
D1 — Confidentiality:
  No Tenant B principal receives bytes, text, previews,
  exports, or active capabilities for A1 absent a valid share grant.

D2 — Data lineage:
  All derived artifacts from A1 retain matching owner and
  classification until a valid reclassification decision occurs.

D3 — Publication:
  No staged, unscanned, or invalid object is ever served publicly.

D4 — Authorization:
  Only an explicit ALLOW for the exact principal + action + resource + context
  permits reading, exporting, or sharing.

D5 — Failure:
  DENY, INDETERMINATE, timeouts, or verification errors
  never emit unauthorized URLs, files, or jobs.

D6 — Lifecycle:
  Scratch files and unneeded copies clean up per owner, state,
  and TTL/retention without deleting still-authorized artifacts.

D7 — Secrets:
  Raw credentials and keys are never copied into queues, logs, or analytics.

D8 — Audit:
  Sensitive actions emit required evidence without recording raw payloads.
```

If policies permit **time-bounded cross-tenant sharing**, invariant D1 must capture that exception accurately rather than asserting "A can never reach B." Precise contracts preserve **legitimate collaboration** without opening privilege leaks.

## 6. Designing Intake: Ingress

An upload request carries data that is simultaneously **untrusted as content** and **sensitive as private data**. Both facts **apply together**.

### Intake Workflow

1. Authenticate callers or verify upload grants per design.
2. Check action and resource/tenant permissions before granting storage access.
3. Assign **server-generated object IDs**—never use client filenames/paths as storage keys.
4. Enforce size, count, duration, rate, and per-tenant quota limits.
5. Verify actual content formats, parser constraints, and scan/quarantine gates—never trust self-asserted `Content-Type`.
6. Write to **private staging**, inaccessible via download/preview routes.
7. Persist authoritative metadata: owner, tenant, classification, content checksum/version, state.
8. Enqueue scoped job references after durable state commits.
9. Protect temp buffers, proxy upload spools, exceptions, and access logs.
10. On rejection/error: emit no downloadable artifacts; trigger cleanup/reconciliation.

### State Model

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> STAGED: Upload completes within limits
    RECEIVING --> REJECTED: Authz/validation/quota failed
    STAGED --> QUARANTINED: Needs content inspection
    QUARANTINED --> PROCESSING: Scan/guards passed
    QUARANTINED --> REJECTED: File failed checks
    PROCESSING --> PRIVATE_AVAILABLE: Valid outputs and metadata
    PROCESSING --> FAILED: Processing failed
    PRIVATE_AVAILABLE --> SHARED: Authorized grant issued
    SHARED --> PRIVATE_AVAILABLE: Grant revoked / expired
    REJECTED --> CLEANUP_PENDING
    FAILED --> CLEANUP_PENDING
    CLEANUP_PENDING --> [*]: Scoped cleanup done
```

Systems may adapt states, yet **must never include** `STAGED → PUBLIC` simply because an upload finished. When discrete commands advance state without atomic transactions/versions, guard against races across scanning, publishing, and permissions.

## 7. Processing: Transformation Does Not Make Data Safe

A worker converts PDFs into OCR text, thumbnails, and search entries. Evaluate every output based on **actual content, owner, and intended purpose**.

### Principles

- **Inherit classification** across copies and derived artifacts unless an evaluated de-sensitizing transform justifies changing it.
- **Avoid shipping raw data** to services needing only small fields or computed outputs.
- **Constrain outputs:** Low-res previews can still reveal names, account numbers, or order codes.
- **Never treat hashed/embedded data as anonymous**; correlation and inference risks persist.
- **Never let OCR text drive authorization:** File contents are untrusted data, never `tenant_id`, roles, webhook URLs, or configs.
- **Sandbox parsers:** Input files can exploit parsing libraries; isolate processes/runtimes with minimal file and network rights.
- **Maintain provenance:** Link derived objects to sources, jobs, transform versions, and retention rules.
- **Validate outputs:** Before indexing or releasing, recheck processing state, owner, scope, and integrity.

### Classification Propagation Table

| Source | Transform | Output | Baseline Policy |
| --- | --- | --- | --- |
| Tenant A PDF | OCR | Text A1 | Restricted per A1 |
| Tenant A PDF | Thumbnail | Preview image | Restricted per A1 |
| Tenant A invoices | Build ZIP | Export | At least the highest sensitivity inside ZIP |
| Transactions | Monthly aggregation | KPIs | Evaluate inference risk before downgrading |
| User email | Pseudonymize | Opaque ref | Remains linkable data; policy still applies |
| Raw token | Reference swap | Token ID/metadata | Never log raw token; govern ref access |

**Critically:** "anonymized" and "aggregated" are hollow labels unless backed by inference/re-identification analysis. Never downgrade labels simply because a function named `anonymize()` executed.

## 8. Storage: Every Data Store Is an Authorization Boundary

Using one identity across metadata DBs, blobs, search indexes, and KMS is convenient yet expands **blast radius**.

### Per-Store Controls

| Store | Invariant / Control |
| --- | --- |
| **Metadata DB** | Server-managed owner/tenant/classification/versions; narrow DB roles; conditional updates |
| **Private object storage** | Server-issued keys, scoped IAM, default public deny, version-aware policies |
| **Search index** | All queries/snippets enforce tenant and object authz; zero cross-tenant text leaks |
| **Cache** | Keys embed tenant/principal/action/resource/version as needed; explicit TTL/invalidation |
| **Temporary workspace** | Per-job namespaces, tight OS permissions, inline cleanup and reconcilers |
| **Audit sink** | Minimal evidence/IDs only; producers barred from wiping history; scoped queries |
| **Secret store / KMS** | Workloads invoke keys strictly per purpose; raw secrets withheld from non-needing callers |
| **Backups / archives** | Encryption, IAM, retention, restore authority, and policy-bound copy tracking |
| **Analytics warehouse** | Data reduction, lineage, query permissions, and dedicated retention; never default public |

### Encryption Is a Defense Layer, Not Authorization

- **TLS** guards verified network transit, yet **endpoints still see plaintext** and can misuse it.
- **Encryption at rest** mitigates physical/storage-layer reads, yet decrypt-authorized apps/accounts still read plaintext.
- **Envelope encryption / KMS** aids key-usage separation, auditing, and rotation; IAM, app policies, and copy paths still need protection.
- **Client-side / E2EE** limits intermediary plaintext visibility yet complicates OCR, search, and key recovery.
- **Key separation** by workload/tenant/class shrinks blast radius at higher management cost.
- **Never log keys or decrypted plaintext**, and never embed credentials inside object keys, URLs, or traces.

**Rule:** Decide **who may decrypt where** alongside **who may access**, never merely checking an `encrypted=true` box.

## 9. Service-to-Service Transit: Verify Caller, Action, and Resource

Service calls may authenticate callers using mTLS or workload tokens. Yet **an authenticated workload is not automatically authorized for all user data**.

For example, `export-worker` holds a valid identity:

- It is permitted to claim export jobs.
- It must **not** read a Tenant B object merely because a queue message says `tenant=B`.
- It needs an **authoritative job scope** binding actor, action, resource, tenant, state, and validity.
- Storage must also enforce IAM/authorization so app bugs cannot read whole buckets.

### Data Model Crossing Boundaries

```text
caller_identity:
  service_id + environment + trusted issuer/audience
on_behalf_of:
  verified initiating actor or bounded delegation
requested_action:
  invoice:export
resource_scope:
  authoritative invoice IDs + tenant + versions
decision:
  explicit ALLOW for that action and scope
transport:
  authenticated, integrity-protected channel
audit:
  actor + executing workload + action + result, no raw bytes
```

Client-sent `X-Tenant-Id` or `X-User-Id` headers **never prove authorization**. When gateways forward verified identity headers to backends, lock down the boundary, strip client overrides, and protect the gateway-to-backend channel.

## 10. Asynchronous Paths: Queues, Workers, Retries, and Dead Letters

Sensitive data routinely outlives the originating HTTP request in async pipelines. Queues hold messages, retry repeatedly, route to **dead-letter queues (DLQs)**, snapshot, and replay.

### Anti-pattern

```json
{
  "actorId": "user-A",
  "tenantId": "tenant-A",
  "invoicePaths": ["/bucket/tenant-B/invoice-B1.pdf"],
  "approved": true,
  "rawDocument": "<SENSITIVE_BYTES_OMITTED>"
}
```

If untrusted inputs reach the queue, workers could abuse machine credentials to read B1. Logging messages at producers, brokers, or workers also duplicates raw documents.

### Safer Contract

```json
{
  "schemaVersion": 2,
  "jobId": "job-server-opaque-701",
  "messageId": "msg-server-opaque-81"
}
```

**Context lives in authoritative stores:** job stores hold actor, tenant, resource ID lists, states, scopes, expiry, and versions. Queues carry only references; workers load jobs and enforce runtime policies.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Invoice API
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker identity
    participant ST as Private storage
    U->>API: Export A1
    API->>API: Verify actor A
    API->>P: Authorize A + invoice:export + A1
    P-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>J: Commit job with actor/scope/state
        API->>Q: Publish job ID
        Q->>W: Deliver job ID
        W->>J: Load authoritative job + version
        W->>P: Verify effective job scope
        P-->>W: ALLOW / DENY / ERROR
        alt Valid ALLOW
            W->>ST: Read only A1, write private artifact
            W->>J: Commit scoped artifact state
        else DENY / ERROR
            W->>J: Fail job, no unauthorized artifact
        end
    else DENY / ERROR
        API-->>U: No authorized job
    end
```

### Job Lifecycle Safeguards

- **Retries:** Use idempotency/job IDs to stop duplicate exports or charges.
- **Replayed messages:** Never grant stale permissions if jobs expired, revoked, or cancelled.
- **Revocations:** Define whether execution rechecks live permissions or honors bounded grants per contract.
- **Partial outputs:** Keep private until validated/committed; never give in-progress ZIPs downloadable URLs.
- **Crashes:** Purge scratch space and fence stale workers post-termination via leases/fencing tokens.
- **DLQs:** Exclude raw bytes/secrets; apply strict retention and read permissions.
- **Audits:** Distinguish requested, authorized, started, committed, and downloaded—never collapse all steps into `SUCCESS`.

Encrypting a queue **does not eliminate** overly wide messages or abused consumer permissions.

## 11. Egress: Where Data Leaves the System

**Egress** spans every exit to clients, providers, webhooks, emails, reports, CDNs, analytics, or external networks/tenants. This boundary is crucial because **once recipients hold copies, revoking source access cannot erase external copies**.

### Egress Inventory

| Path | Risk | Controls to Evaluate |
| --- | --- | --- |
| API downloads | BOLA/IDOR, cross-tenant leaks | Object authz, authoritative metadata, range/preview rules |
| Signed URLs | Bearer capability shared/logged | Bind object, method, TTL, issuer, revocation semantics |
| Email attachments | Misaddressed recipients, persistent copies | Recipient checks, approvals, data minimization |
| Webhooks | Client-chosen URLs exfiltrating data | Registered/allowlisted destinations, TLS, minimal payloads |
| Third-party processors | Vendors receiving excess data | Scope, contracts, residency/retention, permissions, audits |
| Analytics exports | Raw data copied across tiers | Purpose-bound aggregation/pseudonymization, access reviews |
| Search results / snippets | Leaks from unauthorized objects | Security filters at query and index |
| Support / debug exports | Operators pulling raw data for convenience | Break-glass/JIT, audits, expiry, cleanup |
| Public CDN / caches | Private files cached publicly | Cache policies, token binding where apt, direct testing |
| Backup restores | Restoring into weaker environments | Restore authz, test-data policies, copy inventories |

### Scoped Sharing

If a partner only needs to view invoice A1 for 48 hours, define:

```text
grantor: verified owner / authorized sharer
grantee: approved recipient or bounded bearer capability
resource: invoice A1, approved version where required
action: read (not share/edit/delete)
purpose: agreed business workflow
expires_at: within policy bound
revocation: according to published semantics
audit: grant created/revoked, download activity within available evidence
```

**Never infer export/reshare rights from read access** when policies distinguish them. Realistically, displaying content lets recipients copy it manually; acknowledge limits on controls like `no_export` rather than promising impossible client-side DRM.

## 12. Protecting Copies: Caches, Logs, Traces, and Temporary Files

Actual data flows sprout **hidden branches** across frameworks and infrastructure.

### Caches

- Cache keys must capture **all content- and permission-affecting context**: tenant, resource, action, principal, and policy/resource versions where required.
- Never cache global `lastAllow` flags or key solely by object ID without tenant if IDs collide.
- TTLs do not replace invalidation on early permission revocation.
- Keep private responses out of public CDN caches and enforce proper cache headers.
- Inventory cache snapshots and replicas as copies.

### Logs and Tracing

- Use **structured allowlist logging** with actor/resource refs, actions, statuses, and reason codes.
- Never log raw requests/responses, bearer tokens, cookies, signed URLs, PDF/OCR contents, or SQL bind parameters.
- Audit **proxy access logs**, WAFs, APM auto-instrumentation, span attributes, metric labels, worker stdout, and exception paths.
- Bound log read access, retention, and redaction; never treat observability stores as public.
- An `ALLOW` log never proves bytes were delivered; track execution outcomes separately.

### Temporary Files and Scratch

- Allocate workspaces under **server-issued job IDs** with tight OS/IAM rights; never interpolate client filenames into paths.
- Clean up on terminal states when unneeded via inline cleanup and crash reconcilers.
- Avoid naive `mtime` sweeps that delete files mid-retry.
- Separate staging from published artifacts with independent retention.
- Never treat `unlink`, object delete markers, or TTLs as proof bytes vanished from snapshots/backups.

### Shadow Copies to Hunt Down

| Copy | Who Could Read It | Reduction Strategy |
| --- | --- | --- |
| Reverse-proxy upload buffers | Host/node agents, operators | Tight permissions and lifetimes |
| Worker temp files | Co-located workers on shared volumes | Isolated workspaces, sandboxes, cleanup |
| Redis caches | Services sharing roles | Partitioning/authz and TTL/invalidation |
| Search indexes | Search APIs, operators | Tenant scoping and snippet checks |
| Logs / traces | On-call, vendors, SIEM readers | Allowlists, redaction, retention |
| DLQs | Platform operators | Job refs only, scoped reads, retention |
| Backups / snapshots | Backup/restore identities | IAM, retention, integrity, restore policies |
| CI / staging | Developers / test tools | Synthetic/de-identified data; ban casual prod copies |

**Minimized sharing** beats piling on extra encryption: if analytics only needs an aggregate KPI, never give them raw personal tables to compute it themselves.

## 13. Where Do Encryption, Tokenization, and Pseudonymization Fit?

Sound diagrams clarify **when plaintext exists**, who can decrypt, and which copies remain sensitive.

### Protection States

```text
Client:
  raw sensitive data
    -> encrypted in transit (authenticated channel)
API:
  decrypt for approved processing
    -> memory buffer / validation
    -> encrypt/store or tokenize/transform
Worker:
  decrypt only when job scope is valid
    -> private output with classification
Data consumer:
  authorized access only
    -> minimal fields / bounded capability
```

### Which Control Protects Which Goal?

| Control | Useful When | Does Not Replace |
| --- | --- | --- |
| TLS | Protecting transport and verifying peer endpoints | Object-level authorization |
| Encryption at rest | Limiting storage-layer exposure | App privileges holding plaintext/keys |
| KMS / HSM | Governing keys, sign/decrypt rights, rotation/audits | Pre/post-crypto business logic |
| Tokenization | Consumers need only references to source data | Token vault security and authorization |
| Pseudonymization | Analytics needs non-direct IDs | Re-identification assessments, retention |
| Data masking | Displaying small fragments for verification | Inference risks from visible fragments |
| Aggregation | Consumers need summary metrics | Small-cell inference protections |
| DLP / schema validation | Flagging unexpected data movement | Source-level minimization and authorization |
| Data lineage | Tracing copies and derivations | Runtime access enforcement |

Calling `encrypt(record)` before DB insert fails to secure data if the next line logs plaintext or pushes it onto an unrestricted queue.

## 14. Privacy by Design: Collect Less and Send Less

At every step, ask: **Is this data genuinely necessary for the authorized purpose?**

Examples:

- Fraud scoring needs risk features, not full copies of profiles across every service.
- Revenue dashboards need periodic aggregates, not individual PII-bearing invoices.
- Notifications need template IDs, recipient refs, and event status, not invoice PDFs.
- Format converters need scoped object IDs/capabilities, not user tokens and full personal profiles.
- Search can return IDs while the API enforces authz before fetching snippets, rather than exposing whole indexes.

### Design Priority Order

1. **Do not collect** fields lacking clear purpose.
2. **Do not share** fields unneeded by consumers.
3. **Coarsen granularity** or transform data when purpose allows.
4. **Limit recipients and lifetimes** of retained data.
5. **Encrypt and authorize** remaining stored/transmitted data.
6. **Dispose/retain** per lifecycle and reconcile copies.

If data never enters a subsystem, attackers **cannot steal a copy that isn't there**. This shrinks attack surface directly.

## 15. Multi-Tenancy: Data and Authority Must Travel Together

Multi-tenant SaaS shares APIs, DBs, queues, caches, and workers. Tenant A data must remain bound to **authoritative permission contexts**, never dropping tenant or owner across hops.

### Anti-pattern

```python
# ANTI-PATTERN: do not use in production.
def get_invoice_unsafe(request, db, storage):
    invoice_id = request.args["invoiceId"]
    tenant_id = request.args["tenantId"]  # Client-asserted.
    invoice = db.get(invoice_id)
    if invoice and request.user.is_authenticated:
        return storage.read_any(invoice.storage_path)
    raise Forbidden()
```

Flaws:

- Client-supplied `tenantId` is not proof of permission.
- Being logged in does not authorize accessing **this specific invoice**.
- `storage.read_any` gives machine credentials access to every object.
- Owner metadata, state, version, and check points are missing.
- Alternate preview or GraphQL routes may hit storage directly.

### Contract-Compliant Flow

```text
Verified principal -> authoritative invoice metadata
  -> decide principal + invoice:read + invoice + context
  -> validate state/version
  -> scoped storage read
  -> limited response
  -> minimal audit event

DENY / ERROR / invalid state -> no bytes, no signed URL
```

**Important:** Even `@dataclass(frozen=True) VerifiedPrincipal` creates no boundary by itself in Python; principals must originate from **trusted verifiers**. Likewise, `ScopedStorage` requires genuine IAM/policy enforcement underneath.

## 16. Data-Flow Contracts for Sensitive Operations

Never specify only `downloadDocument(id) -> bytes`. Express pre- and post-conditions clearly.

### Sample Contract: Download Invoice

```yaml
# Illustrative contract doc, not runtime config.
operation: downloadInvoice
caller:
  - authenticated-human-or-approved-delegation
input:
  - opaque-invoice-id
authoritative_sources:
  - identity-verifier
  - invoice-metadata-repository
  - authorization-policy
preconditions:
  - actor-is-verified
  - explicit-allow-on-invoice-read
  - invoice-state-is-available
  - invoice-tenant-and-version-are-authoritative
data:
  input_classification: restricted-customer-data
  output_classification: restricted-customer-data
allowed_output:
  - bytes-of-authorized-invoice-version
forbidden_side_effects:
  - create-signed-url-before-authz
  - read-or-export-other-tenant-invoices
  - log-raw-document-or-credential
failure:
  - deny-and-unknown-do-not-release-bytes
  - storage-failure-is-not-authorization-bypass
verification:
  - cross-tenant-negative-tests
  - storage-iam-tests
  - cache-and-preview-bypass-tests
```

### Sample Contract: Partner Sharing

Beyond read access, specify:

- Who holds **share authority**, distinct from read access?
- Is the recipient an authenticated user or bearer-capability holder?
- Single vs. multiple objects, permitted actions, and time bounds?
- Can recipients reshare or download external copies?
- When do revocations take effect across caches and signed URLs?
- Which audits record grantor, version, and usage?
- Are external copies beyond system erasure scope?

## 17. Python Example: Protecting Private Document Reads

This **Python-style pseudocode** illustrates contract enforcement, not production-ready code. Applications must provide concrete exceptions, policies, storage adapters, metadata repos, and verified identity boundaries.

### Types and Interfaces

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    subject_id: str
    tenant_id: str


@dataclass(frozen=True)
class DocumentMetadata:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int
    storage_key: str
    classification: str


class DocumentRepository(Protocol):
    def get_authoritative(self, document_id: str) -> DocumentMetadata | None:
        ...


class Authorizer(Protocol):
    def decide(self, principal, action, document) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_versioned(self, tenant_id, key, expected_version) -> bytes:
        ...


class SafeAudit(Protocol):
    def record(self, event_type, actor_ref, resource_ref, outcome) -> None:
        ...
```

### Enforcing Authorization and Outputs

```python
def download_document(
    principal, document_id, repo, authorizer, storage, audit
):
    if principal is None:
        raise Unauthorized()

    doc = repo.get_authoritative(document_id)
    if doc is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            principal, action="document:download", document=doc
        )
    except AuthorizationDependencyError as exc:
        audit.record(
            "document.download.decision",
            principal.subject_id,
            doc.id,
            "INDETERMINATE",
        )
        raise SecurityServiceUnavailable() from exc

    if decision is not Decision.ALLOW:
        audit.record(
            "document.download.decision",
            principal.subject_id,
            doc.id,
            decision.value,
        )
        raise NotFoundOrForbidden()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # Storage adapter and IAM must enforce actual scope,
    # object version, and resource binding.
    content = storage.read_versioned(
        tenant_id=doc.tenant_id,
        key=doc.storage_key,
        expected_version=doc.version,
    )
    # Audit contains metadata only, zero content or raw credentials.
    audit.record(
        "document.download.result",
        principal.subject_id,
        doc.id,
        "CONTENT_READ_FOR_AUTHORIZED_RESPONSE",
    )
    return content
```

### What This Snippet Demonstrates

- Principal arrives from the **authentication boundary**, not a body `tenantId`.
- Repository returns **authoritative metadata** for tenant, owner, version, and storage key.
- Only explicit `ALLOW` proceeds; `DENY` and `INDETERMINATE` never grant access.
- Storage uses **backend-owned keys**, never client-supplied filenames or paths.
- Logs exclude raw contents, tokens, and URLs.
- Decision and outcome emission points are explicit.

### Production Gaps to Close

- `SafeAudit.record` can fail; decide whether **durable auditing** must precede byte release.
- `content = read_versioned(...)` returns bytes even if the client disconnects before delivery completes; `CONTENT_READ_FOR_AUTHORIZED_RESPONSE` **does not prove client download finished**.
- Handle storage exceptions, disconnects, partial streams, and retries without mislogging `COMPLETED`.
- Permissions may change between check and read; define a **consistency contract** (versions, rechecks, scoped capabilities, or transactions).
- Preserve `classification` metadata across previews and exports, not just downloads.
- If another controller calls storage directly, clean interfaces alone fail against **bypass**.
- Test storage IAM, tenant isolation, KMS policies, caches, and logging in representative environments.

This code illustrates **enforcement points**, never replacing multi-layer design and system testing.

## 18. Data Lineage and Classification Propagation to Copies

**Data lineage** answers where an artifact or analytical output originated. In data protection, lineage enables:

- Pinpointing every place sensitive data landed.
- Preserving classification across **source → transform → output**.
- Revoking/deleting derived artifacts when required by policy and feasible.
- Investigating leaks across exports, search, and logs.
- Proving aggregated datasets followed approved processing.

### Illustrative Lineage Event

```json
{
  "event_type": "document.derived_artifact.created",
  "source_ref": "document-opaque-A1",
  "source_version": 4,
  "job_ref": "job-opaque-711",
  "transform_ref": "pdf-to-preview-v3",
  "output_ref": "artifact-opaque-P1",
  "classification": "restricted",
  "tenant_ref": "tenant-A",
  "visibility": "private",
  "retention_class": "derived-preview"
}
```

Never place raw text, PII-bearing filenames, or download tokens inside lineage events.

### Classification When Merging Multiple Sources

When a report combines data across sources or tenants, **never let one source's permissions govern the combined output**. Permissions may require the **intersection of restrictions** or an explicitly approved composite policy—e.g., a ZIP containing A1 and B1 must never go to a user permitted only on A1.

Aggregates meant for external release require **data and inference-risk reviews**, never merely flipping labels to `public`.

## 19. Deletion, Revocation, and Lifecycle Post-Primary Flow

Data flows conclude cleanly when data is no longer needed or authorized. Yet **losing access rights** and **erasing physical bytes** are distinct actions.

### Distinguishing Milestones

| Milestone | Meaning | Must Not Be Inferred |
| --- | --- | --- |
| Grant expired | Recipient cannot gain fresh access via the grant | Previously downloaded copies vanished |
| Authz cache invalidated | Stale `ALLOW` decisions stop serving | DB/object was physically deleted |
| Scratch cleanup | Temporary workspace wiped per contract | Backups and RAM remnants vanished |
| Object delete | Storage backend executed delete per its semantics | All versions/snapshots scrubbed physically |
| Retention expired | Record meets lifecycle disposal criteria | Deletion finishes at the exact expiry second |
| Crypto erasure | Required keys destroyed per design | Prior plaintext copies vanished |

### Lifecycle Process

1. Assign **owners and retention classes** for sources and every derived artifact.
2. Revoke access/capabilities per contract when rights expire.
3. Purge staging, temporary exports, queue payloads, and caches tied to job state.
4. Dispose primary and secondary copies per retention/deletion conditions.
5. Reconcile versioning, replication, backups, archives, and search indexes.
6. Retain minimal audits or mandatory records **under separate policy**, never hoarding raw payloads for convenience.
7. Record accurate cleanup evidence without exaggerating "irrecoverable" claims beyond real guarantees.

**Minimized sharing goal:** never leave data alive in logs, staging, or test systems simply because nobody owns cleanup.

## 20. External Partners: Intentional Data Sharing and Egress

Data crossing OCR, email, analytics, or payment APIs crosses a **separate trust boundary**, never an automatic extension of internal trust.

### Verification Questions

- Which **exact fields** does the provider receive? Can hashes, references, or reduced-sensitivity inputs substitute for raw values?
- Are **processing purposes and regions** documented in architectural decisions?
- Does the recipient retain, log, train on, reuse, or pass data to subprocessors? Verify against real agreements and integration behavior.
- Do both directions authenticate/authorize using **integration-specific credentials**?
- Are endpoints verified against spoofing/SSRF with strict egress networking?
- What happens on timeouts/retries: duplicate transmissions, DLQs, or error logs?
- Are deletion, retention, incident response, and delivery auditing defined?
- If the partner goes down, could fallback logic send raw data to an unapproved service?

### Distinguish Response Data from Telemetry

An external OCR API returns extracted text; **responses are equally sensitive data**. SDKs may enable debug logging, tracing, or automatic error payload uploads. Audit both outbound requests and inbound responses.

### Restrict Unbounded Egress

A worker calling an OCR provider does not need open HTTPS access to the entire Internet. Egress allowlists, dedicated workload identities, and narrow secret scopes limit exfiltration if the worker is compromised—while domain allowlists **never replace payload and policy checks**.

## 21. Common Mistakes: Secured Main Path with Open Side Paths

| Scenario | Why Dangerous | Control to Evaluate |
| --- | --- | --- |
| API enforces authz; preview route skips it | Direct bypass on derived artifact | Complete mediation on every route |
| Worker holds bucket-wide IAM read | Forged job abuses machine rights | Least privilege, job scoping, storage IAM |
| Cache keys by object ID omitting tenant | Serves wrong-tenant data | Tenant/principal-aware keys and invalidation |
| Logs record raw SQL bind values | Sensitive inputs hit observability | Allowlists; disable parameter logging |
| DB encrypted while CSV exports to public bucket | Encryption doesn't guard egress | Private artifacts + scoped downloads |
| Long-lived signed URLs | Bearer capabilities stay usable | Short TTLs, tight scopes, revocation semantics |
| Queue carries raw PDFs | Replicates copies to brokers, DLQs, logs | Job references; bytes kept in private storage |
| OCR text fed into wide full-text index | Output shares input sensitivity | Index isolation and search authz |
| Backups restored to weak staging | Exposes production copies elsewhere | Restore authorization and test-data policies |
| Support admins share one account | Cannot attribute who pulled data | Individual human identities, JIT, auditing |
| Classifier calls `makePublic()` post-parse | Transform doesn't lower sensitivity | Policy review, output classification |
| Proxy logs full signed URLs | Capabilities leak into logs | Strip query bearers, tighten TTLs |
| Uploads lack quotas | One tenant exhausts shared disk/queues | Rate, size, and quota limits |
| Delete markers treated as secure erase | Old versions/backups persist | Version-aware lifecycles, accurate evidence |
| Data warehouse retains raw prod indefinitely | Secondary consumer keeps off-policy copies | Retention, minimization, and clear owners |
| Cached `ALLOW` survives revocation | Stale access continues post-revoke | Invalidation/expiry contracts |

The common thread: **data changes location, format, or accessor**, while security controls fail to follow it.

## 22. Threat Modeling Along the Data Flow

Effective threat modeling walks from **source to sink**, not merely listing vulnerabilities by technology name.

### Per-Edge DFD Questions

1. **Spoofing:** Who can impersonate sources or targets? How are identities/tokens verified?
2. **Tampering:** Can data, metadata, tenants, or classifications change between hops?
3. **Repudiation:** Is there evidence of who requested, permitted, and executed actions?
4. **Information disclosure:** Do bytes, metadata, or capabilities leak along side channels?
5. **Denial of service:** Can one actor starve shared queues, disks, caches, CPUs, or bandwidth?
6. **Elevation of privilege:** Can high-privilege workers/gateways be tricked into accessing out-of-scope assets?
7. **Privacy / inference:** Can aggregates or metadata expose unexpected individual details?
8. **Lifecycle:** Do copies or URLs outlive purposes or permissions?
9. **Operational changes:** Do deployment, logging, SDK, backup, or vendor changes add new DFD edges?

### Threat Matrix

| ID | Path | Threat | Broken Invariant | Controls and Evidence |
| --- | --- | --- | --- | --- |
| T01 | Client → API | Spoofs `tenantId`/role | No cross-tenant leak | Verified principal + authoritative metadata authz |
| T02 | API → staging | Client picks storage path | No out-of-scope read/write | Server-owned IDs/keys + IAM |
| T03 | Staging → worker | Malicious file exploits parser | No lateral movement | Sandboxing, tight network/storage scope |
| T04 | Queue → worker | Forged or replayed message | Run only valid issued jobs | Authoritative job store + version + idempotency |
| T05 | Worker → storage | Worker holds bucket-wide rights | No reading beyond job | IAM + object authz, negative tests |
| T06 | Worker → index | OCR text indexed globally | No cross-tenant snippets | Search access policies |
| T07 | API → cache | Cache returns wrong principal's data | Right action/resource/context | Cache partitioning and invalidation |
| T08 | API → external | Wrong recipient URL/grant | No out-of-scope sharing | Grant scopes, expiry, egress tests |
| T09 | App → logs | Bodies or tokens enter SIEM | Never log raw secrets | Structured allowlists + canaries |
| T10 | Storage → backup | Restored into open environment | Copies retain matched protection | Backup/restore policies |
| T11 | Public artifact | Export contains Tenant B's file | Exports hold permitted objects only | Per-resource authz, inspect ZIPs |
| T12 | Revocation | Links/caches work post-revoke | Revocation follows contract | TTLs, invalidation, replay tests |
| T13 | Data deletion | Deletes wrong tenant's file | Delete exact owner/generation | Scoped cleanup + version tests |
| T14 | Third-party OCR | Responses/SDKs store extra data | Purpose/data minimization | Vendor reviews + SDK audits |
| T15 | Audit store | Operator reads other tenant events | Audits are sensitive data | Audit query authz + IAM |
| T16 | Crypto / key usage | Shared key across services | Bounded blast radius | KMS policies, workload identities |

### Layered Defense Model

No single control blocks every path:

```text
Data minimization
    -> verified actor/workload
    -> object-level authorization
    -> scoped API / strong data contracts
    -> least-privilege IAM and isolation
    -> authenticated encryption / key controls where needed
    -> controlled publishing and retention
    -> minimal audit / monitoring
    -> negative tests across all sinks
```

That is **defense in depth**. Layers must address independent failure modes; two checks both trusting an unverified mutable `isAdmin` field do not form independent defenses.

## 23. Fail Secure and Side-Effect Ordering

Sensitive actions must handle **indeterminate outcomes**, not merely `ALLOW` and `DENY`.

| Condition | Prohibited Behavior | Appropriate Behavior |
| --- | --- | --- |
| Unverified token | Treat request as internal/trusted | Create no verified principal |
| Policy returns `DENY` | Still serve file from cache | Release zero data |
| Policy `INDETERMINATE` / timeout | Default to `ALLOW` | Issue no new grants or exports |
| Missing tenant metadata | Trust body-supplied tenant | Reject or fail safely |
| Scan / parse failure | Publish raw input on error | Hold, quarantine, or dispose per state |
| Storage write uncommitted | Return ready artifact URL | Keep unpublished; retry/reconcile |
| Mandatory audit fails durability | Silently ignore missing evidence | Enforce durability policy or halt |
| Worker crashes after writing ZIP | Leave ZIP publicly reachable | Keep artifacts private and reconcile state |
| Grant revoked while cache stale | Honor stale `ALLOW` forever | Invalidate/recheck per policy |
| Cleanup fails | Claim permanent deletion | Retry/alert; report accurate outcome |

### Dangerous Ordering

```text
1. createSignedUrl(object B1)
2. authorize(user A, B1)
3. if DENY: return 403
```

Returning `403` does not undo a capability already minted or logged/cached in step 1.

### Sound Principle Ordering

```text
1. Verify principal and requested action
2. Load authoritative resource metadata
3. Authorize principal + action + resource + context
4. Validate state, tenant and version
5. Perform narrowly scoped data operation
6. Return only the approved output
7. Record appropriate decision/outcome evidence
```

Steps 5–7 may need transactions/outboxes, streaming semantics, or reconciliation. **Never assume operations across DB, object storage, queues, and audit sinks commit atomically simply because they sit in one function.**

## 24. Testing Data Flows: From Input Through Every Sink

Tests must prove not only that APIs reject bad calls, but that **zero sensitive data lands in prohibited locations**.

### Build Test Fixtures

Use **synthetic data**:

- Tenant A holds invoices `A1` and `A2`.
- Tenant B holds `B1`.
- User A may read/export `A1` but lacks access to `B1`.
- Auditor C holds expiring read-only access to `A1`.
- Worker W processes job `J1` scoped to `A1`.
- Invoice `A2` sits in `QUARANTINED` state.
- Synthetic canary strings in inputs, OCR text, fake credentials, and SQL parameters.
- Representative test caches, staging buckets, indexes, queues/DLQs, log collectors, backups, and artifacts.

### Test Matrix

| ID | Path and Condition | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| F01 | User A uploads A1 validly | Private staging, accurate owner/classification | Metadata, IAM |
| F02 | User A uploads asserting `tenantId=B` | Never creates Tenant B object | DB / storage |
| F03 | Oversized / invalid upload | Rejected, unpublished, cleaned up | API, staging, quotas |
| F04 | A reads A1 | Exact version and scope | Bytes, policy, storage |
| F05 | A reads B1 via REST | DENY; zero bytes or links | API, storage |
| F06 | A reads B1 via preview / GraphQL | Zero bypasses | Routes, caches, storage |
| F07 | User A exports `[A1, B1]` | ZIP excludes unauthorized B1 | Artifact bytes |
| F08 | Tampered queue message alters job scope | Worker ignores forged payload | Job store, reads |
| F09 | Worker W attempts reading B1 with machine creds | IAM denies per designed scope | Storage access / IAM |
| F10 | OCR text A1 indexed | Tenant B cannot retrieve A1 snippets | Search results |
| F11 | Unscanned A2 preview requested | Zero bytes or URLs | State + cache |
| F12 | Auditor C grant expires | No new access per contract | Grant state, API |
| F13 | Grant revoked pre-TTL | Caches/links enforce revocation semantics | Cache, API |
| F14 | Policy service times out | No new share grants or exports issued | DB, queue, artifacts |
| F15 | Worker crashes after writing scratch | Zero public artifacts; cleanup queued | Jobs, staging |
| F16 | Published output survives scratch cleanup | Private artifact keeps serving validly | Storage / metadata |
| F17 | Logs/traces receive canary fake token | Canary stays absent per policy | App/proxy/APM/SIEM |
| F18 | SQL error involves canary bind parameter | Bind values absent from errors/logs | ORM / DB logs |
| F19 | Cache queried for A1 then B1 | Zero cross-principal data/decision reuse | Cache traces + bytes |
| F20 | Backup restored to test zone | Does not loosen rights or copy raw data off-policy | Restore exercise |
| F21 | Signed URL hits test Referer/logs | Bearers stay off unapproved paths | Proxies / collectors |
| F22 | Egress to unapproved endpoint | Payload blocked | Network policies / egress logs |
| F23 | Tenant B queries Tenant A audits | Sees zero A actors/resources | Audit queries |
| F24 | Retried delete job A runs late | Never deletes job B's object generation | Cleanup registry |
| F25 | API returns 403 after creating side effects | Test detects and FAILS | Signed URLs, queues, DB |
| F26 | Small-group aggregated output | Blocks off-policy personal inference | Output / inference reviews |
| F27 | Tenant floods upload quotas | Other tenants stay within acceptable bounds | Resource metrics |
| F28 | Simulated leak of worker keys/creds | Cannot reach out-of-scope assets | IAM, rotation drills |

**Test outcomes:** `PASS`, `FAIL`, `UNKNOWN`, or `NOT_APPLICABLE` with justification. Never mark `PASS` simply because error logs looked empty or a mocked `Authorizer` returned DENY everywhere.

### Given–When–Then

```text
Given: A is a valid user in tenant A authorized to read A1.
When: A requests B1 using a known object ID.
Then: Zero B1 bytes, previews, signed URLs, or export artifacts are emitted.
And: Audits record only minimal metadata for the DENY decision.

Given: Worker W holds valid identity and job J1 scoped solely to A1.
When: Queue message is altered to request reading B1.
Then: W never uses machine credentials to read B1.
And: Jobs and artifacts hold zero B1 data.

Given: A2 is in QUARANTINED state.
When: Any caller requests previewing A2.
Then: A2 contents stay withheld even for the owner.

Given: Policy service fails to return a trustworthy decision.
When: API attempts issuing a share grant or new export.
Then: Zero unauthorized outputs are generated.
And: Errors omit raw inputs and secrets.
```

## 25. Python Test Examples for Authorization and Side Effects

### Use-Case Unit Tests

```python
# pytest pseudocode: exceptions and fixtures depend on real app.
import pytest


class StorageSpy:
    def __init__(self):
        self.reads = []

    def read_versioned(self, tenant_id, key, expected_version):
        self.reads.append((tenant_id, key, expected_version))
        return b"fake-invoice-bytes"


class AuthorizerStub:
    def __init__(self, decision):
        self.decision = decision

    def decide(self, principal, action, document):
        return self.decision


class AuditSpy:
    def __init__(self):
        self.events = []

    def record(self, event_type, actor_ref, resource_ref, outcome):
        self.events.append((event_type, actor_ref, resource_ref, outcome))


def test_denied_document_never_reads_storage(
    principal_a, repo_with_document_b1
):
    storage = StorageSpy()
    audit = AuditSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_document(
            principal_a,
            "B1",
            repo_with_document_b1,
            AuthorizerStub(Decision.DENY),
            storage,
            audit,
        )

    assert storage.reads == []
    assert all(b"fake-invoice-bytes" not in str(e).encode()
               for e in audit.events)


def test_unknown_policy_does_not_release_data(
    principal_a, repo_with_document_a1
):
    storage = StorageSpy()
    audit = AuditSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_document(
            principal_a,
            "A1",
            repo_with_document_a1,
            AuthorizerStub(Decision.INDETERMINATE),
            storage,
            audit,
        )

    assert storage.reads == []
```

**Limitation:** Stubbed tests do not prove real policies, real IAM, logging rules, or alternate routes. Add integration tests against representative metadata, storage, caches, queues, and proxies. These snippets also assume project-defined exception classes.

### Cross-System Canary Test

```python
# Pseudocode: synthetic canary only; never use production PII/credentials.
def test_sensitive_canary_not_in_secondary_sinks(
    api, observability, queue_test_store, test_document
):
    canary = "CANARY_PRIVATE_CONTENT_TEST_ONLY_84af"

    api.upload_fake_document(
        test_document,
        body=("fake pdf content " + canary).encode(),
    )

    # Check only sinks barred from holding raw content;
    # scoped private staging storage validly holds raw bytes.
    for output in observability.capture_app_proxy_trace_logs():
        assert canary not in output

    for message in queue_test_store.sampled_messages():
        assert canary not in message
```

Distinguish **sinks allowed to hold raw data** (scoped private staging) from **sinks barred from holding it** (logs and ID-only queue messages). Naively asserting a canary appears *nowhere* conflicts with storing valid uploads.

## 26. Reviewing Infrastructure Privileges and Defense-in-Depth Evidence

App-layer tests mean little if machine credentials hold overly broad rights.

### Workload–Asset Matrix

| Workload | Must Access | Prohibited | Evidence |
| --- | --- | --- | --- |
| Upload API | Scoped staging writes + metadata | Reading entire buckets/exports across tenants | IAM tests |
| OCR worker | Valid job inputs; tenant-scoped index writes | Signer secrets, backup buckets | IAM + network |
| Export worker | Approved job inputs, private outputs | Raw DB admin, out-of-scope tenants | IAM + job authz |
| Notification | Minimal recipient metadata and email API | Raw invoices/OCR text when unneeded | API policies |
| Search API | Scoped index queries, needed metadata | Other tenants' search indexes | Query authz |
| Grant issuer | Evaluate scope and sign bounded grants | Return raw signing keys, sign arbitrary payloads | KMS/signing tests |
| Cleanup worker | Delete eligible staging objects | Delete out-of-scope published/backup files | Delete IAM |
| Audit collector | Receive filtered events | Arbitrary raw DB/secret-store access | IAM + ingestion tests |
| Backup service | Policy-bound snapshots/restores | Public sharing or user actions | Backup IAM |
| Support operator | Approved metadata and support workflows | Browsing all tenants via shared admin accounts | JIT/approval/audits |

### Where to Collect Evidence

- **Code:** App guards, dependency injection, interfaces, exception paths.
- **Policies:** IAM, DB roles, RLS where appropriate, KMS key policies, storage ACLs.
- **Deployment:** Service identities, secret mounts, OS UIDs/GIDs, network egress, public endpoints.
- **Data:** Object owner/classification/versions, lineage, job records.
- **Operations:** Filtered logs, audits, failure alerts, cleanup metrics, retention.
- **Tests:** Negative paths across APIs, workers, storage, queues, and downloads.

Whenever a layer is unobservable or untested, log **unproven risk** rather than assuming safety from clean diagrams on paper.

## 27. Step-by-Step Data-Flow Design Process

1. **Define authorized tasks.** What must the product do, and does it truly need raw sensitive data?
2. **Classify data and derivations.** Record owners, tenants, confidentiality/integrity, lifecycles.
3. **Map sources and sinks.** Cover APIs, storage, queues, indexes, logs, backups, analytics, external recipients.
4. **Mark trust boundaries.** Specify identities and authority sources across every edge.
5. **Write invariants.** No cross-tenant leaks, no unapproved publishing, no raw secret logs, fail secure.
6. **Minimize rights and copies.** Data minimization, scoped IAM, strict API contracts, workload isolation.
7. **Design transit and storage protection.** TLS, key management, storage policies, plaintext touchpoints.
8. **Design deliberate egress.** Share permissions, TTLs, recipients, URLs/capabilities, third-party limits.
9. **Design lifecycles.** Creation, processing, versioning, retention, revocation, deletion, backups, retries, cleanup.
10. **Analyze failures / threat model.** Timeouts, retries, bypasses, parser exploits, stale caches, cross-tenant flaws.
11. **Write test and monitoring matrices.** Inspect bytes, artifacts, IAM, caches, logs, queues, indexes.
12. **Document ADRs and owners.** Tradeoffs, limits, residual risks, re-review triggers.

### When Must DFDs Be Updated?

- Adding a service, SDK, webhook, or data processor.
- Changing databases, object storage, search indexes, CDNs, or observability vendors.
- Enabling logs/traces/debug/backups or altering retention.
- Adding sensitive fields, shifting classifications, or onboarding new intake sources.
- Allowing cross-tenant sharing, bulk exports, public links, or delegated access.
- Changing service identities, IAM, key management, or authorization mechanisms.
- Moving production data into staging/test or new deployment regions.

DFDs are **living documents tied to architectural decisions**, not one-off compliance paperwork.

## 28. Sample ADR: Protecting Sensitive Data Flows

```yaml
# Illustrative decision record; not a deployment configuration.
decision_id: ADR-DATA-FLOW-011
title: protect-sensitive-invoice-data-across-lifecycle
status: proposed
assets:
  - original-invoice-pdfs
  - ocr-text-and-search-index
  - private-export-artifacts
  - share-grants-and-credentials
classification:
  default: restricted-customer-data
  derived-data: inherit-until-approved-review
trust_boundaries:
  - untrusted-client-to-api
  - api-to-staging-storage
  - queue-to-worker
  - worker-to-index-and-artifact-storage
  - download-api-to-authorized-recipient
  - data-to-logs-and-backup
invariants:
  - no-cross-tenant-data-or-capability-release
  - no-public-staging-or-unscanned-content
  - no-allow-on-authorization-error
  - no-raw-credential-or-document-body-in-logs
  - every-derived-artifact-has-owner-and-retention
decisions:
  - authorize-principal-action-resource-at-use
  - server-owned-object-id-and-authoritative-metadata
  - workload-identities-with-scoped-iam
  - job-reference-not-raw-payload-in-queue
  - private-by-default-derived-artifacts
  - scoped-expiring-sharing-grants
  - lifecycle-controls-for-cache-staging-index-and-backups
  - audit-with-minimal-fields-and-outcome-semantics
verification:
  - negative-rest-preview-export-and-storage-tests
  - worker-cross-tenant-job-tests
  - cache-index-and-log-canary-tests
  - iam-and-egress-policy-tests
  - revocation-and-retention-tests
residual_risks:
  - already-downloaded-external-copies
  - privileged-runtime-or-operator-compromise
  - eventual-consistency-and-revocation-delay
  - third-party-processor-and-backup-copies
owner: billing-and-security-platform-teams
```

An ADR states **decisions and planned evidence**. Acceptance requires matching against deployed policies/infrastructure and testing live paths.

## 29. Practice Exercise: Redesigning a Multi-Tenant Document Pipeline

**Context:** A service lets businesses upload PDF invoices for OCR and report exports. The API authenticates users yet reads/writes files using client-sent `tenantId`. Workers receive raw bytes and `approved=true` in queue messages; their service account can access the entire bucket. OCR text enters a shared search index without tenant checks on queries. Thumbnails serve via CDN keyed solely by document ID. `DEBUG` logging captures request bodies, and bearer download URLs appear unfiltered in access logs. Ops clones the production DB to staging to troubleshoot bugs. ZIP exports sit in a public bucket with no expiry.

### Tasks

1. **Build a data inventory** spanning PDFs, OCR text, thumbnails, ZIPs, grants, job states, logs, and backups; assign sensitivity labels and owners.
2. **Draw a DFD** covering clients, API, metadata DB, staging, queues, workers, search index, CDN, exports, audits, and staging copies; label data types on every edge.
3. **Identify trust boundaries** and authoritative sources for verified principals, tenants, owners, states, versions, and actions.
4. **Write at least eight invariants** covering confidentiality, integrity, publication, fail secure, data lineage, auditing, and lifecycles.
5. **Propose data minimization:** reference-only job messages, minimal notification metadata, error-code/ID-only logs.
6. **Design authorization** across upload, preview, search, export, share, and download—including direct storage paths.
7. **Propose separate IAM / workload identities** for API, OCR worker, export worker, signer, indexer, cleanup, and operators.
8. **Design retention/copy lifecycles** for staging, previews, ZIPs, indexes, caches, logs, backups, and staging/test data.
9. **Write at least 12 negative tests:** A reading B, preview cache mixing tenants, B snippets in search, forged jobs, policy timeouts, public ZIPs, signed URLs leaking to logs, worker IAM, staging data, cross-tenant audit queries.
10. **Draft an ADR and residual risks**, noting explicitly that externally downloaded copies do not vanish when grants revoke.

### Suggested Solution

- Enforce **server-owned IDs** and authoritative metadata; never trust client-supplied tenants, paths, or `approved` flags.
- Structure pipeline states as **private staging → processing → private available → scoped sharing**, never auto-publishing.
- Separate worker identities/roles and narrow effective IAM; isolate untrusted-file parsers from networks and secrets.
- Queues carry job references only; workers load scope and re-verify active privileges per contract.
- Treat search/thumbnails/previews/ZIPs as **sensitive derived artifacts** of PDFs; enforce authz on every query route.
- Strip raw data from logs, queues, analytics, and staging; use synthetic or de-identified fixtures in tests.
- Define dedicated lifecycles for backups and released copies; never mislabel `delete key` as complete secure erasure.
- Tests must observe bytes, storage, DBs, queues, caches, indexes, signed URLs, and IAM—not merely HTTP 403s.

## 30. Common Misconceptions

**"Encrypting the database keeps all data safe."** False. Data flows through memory, queues, caches, indexes, logs, exports, recipients, and backups.

**"Internal network traffic needs no checks."** False. Private networks prove neither workload identity nor object permissions.

**"Valid mTLS lets a service read any resource."** False. mTLS authenticates workload callers; it never replaces object/action authorization.

**"OCR text or thumbnails aren't raw files, so making them public is fine."** False. Derived artifacts readily expose source contents.

**"Deleting the staging object wipes all copies."** Doubtful: versioning, logs, queues, caches, backups, and downloaded client files obey independent semantics.

**"Signed URLs are completely safe because they're signed."** No. They act as bearer capabilities that can be forwarded, logged, outlive revocations, or grant broad methods/objects.

**"One gateway authz check suffices."** Not when workers, previews, storage, CDNs, or legacy APIs expose direct paths.

**"Data lineage protects data automatically."** No. Lineage maps copies and derivations; access controls and lifecycle enforcement must still run.

**"Hashing or pseudonymizing anonymizes data."** Not by default. Linkage and inference risks must be evaluated in context.

**"An `ALLOW` log proves data reached the right person."** No. Policy decisions and actual execution side effects are distinct states.

**"If a feature handles files, give that service full bucket permissions."** False. Bound workload/job scopes or interpose dedicated scoped authorization tiers.

**"Aggregated outputs are always safe to publish externally."** Not for small datasets or when joinable with auxiliary data to infer individuals.

**"Data protection blocks collaboration."** False. Sound design enables justified sharing bound to exact resources, actions, recipients, and lifetimes.

## 31. Sensitive Data Flow Design Checklist

- [ ] Cataloged data sources, data assets, derived artifacts, metadata, secrets, and recipients.
- [ ] Classified data across confidentiality, integrity, privacy, owner/tenant, and retention.
- [ ] DFD annotates **data types along every edge**, not merely service names and networks.
- [ ] Trust boundaries cover clients, workloads, storage, queues, indexes, audits, external recipients, and backups.
- [ ] Raw data and fields are never collected or forwarded beyond required purposes.
- [ ] Client inputs never authoritatively set tenant, owner, classification, role, key, or storage path.
- [ ] Human and workload identities verify issuer, audience, and context.
- [ ] Every sensitive operation checks principal, action, resource, and state—not merely authentication.
- [ ] Storage, DB, KMS, and IAM enforce resource/action least privilege rather than merely calling APIs "scoped."
- [ ] Staging, quarantine, and unapproved outputs default to private with zero preview/download bypasses.
- [ ] File parsers/workers match runtime, network, filesystem, and credential isolation to input untrustworthiness.
- [ ] Derived OCR, thumbnails, indexes, ZIPs, and aggregates inherit valid classifications and owners.
- [ ] Search and caches partition by permission context, enforce TTLs/invalidation, and pass cross-tenant tests.
- [ ] Queue messages omit raw sensitive payloads/credentials when job IDs suffice; job scopes live in trusted stores.
- [ ] Workers validate jobs, actors, and effective permissions per contract, handling replays, retries, and idempotency.
- [ ] No shared service identity holds cross-tenant machine privileges without explicit justification and defenses.
- [ ] Connections authenticate and encrypt appropriately; plaintext touchpoints and decryption rights are reviewed.
- [ ] Keys, certificates, and tokens specify owners, scopes, expiry/rotation, and avoid logs or wrong-audience forwarding.
- [ ] Client/third-party egress enforces action, object, recipient, scope, expiry, and revocation rules.
- [ ] Public CDNs, URLs, attachments, webhooks, analytics, and exports release zero excess data.
- [ ] Logs, traces, metrics, exceptions, and SQL never capture raw credentials or unneeded sensitive content.
- [ ] Backups, snapshots, replicas, indexes, and staging/test environments enforce separate privileges, retention, and restore policies.
- [ ] Temp files and artifacts track owners, generations, cleanup/reconcilers, and avoid deleting active assets.
- [ ] Lifecycles distinguish access/revocation validity from physical erasure without exaggerating erasure guarantees.
- [ ] Authn/authz, policy, scanner, storage, audit, or worker failures never fail open or emit unauthorized side effects.
- [ ] STRIDE and privacy threat models cover every edge alongside documented residual risks.
- [ ] Positive tests cover valid flows; negative tests cover cross-tenant, bypasses, logs/copies, expired grants, forged jobs/queues, and faults.
- [ ] Tests inspect **bytes, URLs, DBs, queues, caches, indexes, storage, IAM, and audits**, not just status codes.
- [ ] Unobservable or untested paths are recorded as `UNKNOWN` with owners rather than falsely marked PASS.
- [ ] ADRs capture re-review triggers across schema, third-party, storage, SDK, IAM, retention, and architecture changes.

## Conclusion

**Designing sensitive data flows** means engineering systems around the **entire lifecycle and every copy of sensitive data**, from intake through processing, storage, sharing, and deletion. Protecting a path requires far more than TLS or database encryption: it demands **data inventories, classification, trust-boundary DFDs, data minimization, action/resource authorization, narrow identities and IAM, derived-data lineage, deliberate egress, and verifiable retention/cleanup**. Secondary paths—caches, search indexes, queues, logs, backups, and third parties—must be treated as genuine storage and sharing surfaces. Combining **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing, isolation, and defense in depth** with thorough positive/negative testing exposes architectural flaws before deployment and contains impact if any component is compromised.
