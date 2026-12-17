# Personal Data Partitioning

Personal data can flow through many system components: signup forms, APIs, transactional databases, analytics tools, customer support services, caches, queues, logs, and backups. If components share one database and the same access privileges, a single buggy feature or compromised account can expose many individuals' data, enable off-purpose reuse, or retain records past required limits.

**Personal data partitioning (segregation)** designs storage, processing, access, and sharing boundaries so each dataset can only be used by the right principal, for the right function, for the right purpose, and under permitted conditions. Partitioning can be **logical** boundaries within a shared database, **physical** boundaries across separate databases/infrastructure, **privilege** boundaries between services, or a combination of layers.

This lesson belongs to the **Privacy by design** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Partitioning is treated as an architectural decision evaluated **prior to deployment**: least privilege, secure defaults, defense in depth, fail-safe error handling, trust boundary identification, and attack surface reduction. Merely splitting data across multiple tables or servers does not prove privacy is protected; you must govern the entire journey data takes across those zones.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish data classification, logical partitioning, physical partitioning, tenant isolation, purpose-based separation, and pseudonymization.
2. Map personal data flows, identify trust boundaries, and pinpoint risks of excessive access or data linkage.
3. Choose suitable partitioning models based on sensitivity, purpose, user scope, organization, environment, geographic region, and data lifecycle.
4. Define and enforce access policies across application, data, encryption key, and integration layers—never relying solely on UI filters.
5. Design lifecycles for data, copies, logs, analytics, backups, and deletions so protective boundaries are not lost in auxiliary systems.
6. Test cross-zone/cross-tenant access, failure modes, data migrations, and data subject requests using verifiable evidence.

## 2. Why Is Partitioning a Privacy Design Principle?

A customer database often contains groups of data serving distinct purposes: addresses for delivery, phone numbers for transaction support, payment info for reconciliation, interaction history for fraud detection, and aggregated metrics for product analytics. If every service receives read access to the entire `customers` table, an analytics service account can inspect detailed identifiers even though it only needs order counts.

Partitioning addresses this through **blast radius reduction**:

- Services see only the fields, records, and operations genuinely serving their task.
- An authorization bug in support tooling does not automatically grant access to payment records or other organizations' data.
- Data collected for purpose A does not silently bleed into purpose B simply because two systems share infrastructure.
- Lifecycles, retention limits, processing locations, and deletion requests are governed per group policy.
- Admin, backup, and investigative tasks receive dedicated controls since they can bypass application-layer boundaries.

**Key Limitation:** partitioning limits damage when a component is compromised, yet does not replace authentication, authorization, input validation, encryption, monitoring, retention policies, or risk assessments. Nor does it equal anonymizing data.

## 3. Distinguishing Easily Confused Concepts

| Concept | Question Addressed | Example | What Is Not Yet Guaranteed |
| --- | --- | --- | --- |
| Data classification | How sensitive is the data? | Labeling `public`, `internal`, `restricted` | Labels alone do not block access |
| Logical partitioning | Which zone does data belong to on shared infra? | `tenant_id`, separate schemas, row-level policies | Misconfigured enforcement still leaks across zones |
| Physical partitioning | Which zone gets dedicated infra or databases? | Dedicated database or cluster per customer | Admin, backup, or network paths may still be shared |
| Tenant isolation | Is organization A separated from B? | Every query verifies tenant from trusted identity | Does not automatically separate by purpose or sensitivity |
| Purpose separation | For which purpose may function A use data? | Order support views only fields needed for support | Does not manage retention or subject rights alone |
| Pseudonymization | Can direct identifier exposure be reduced? | Using tokens instead of emails in analytics | Still re-identifiable with linkable auxiliary data |
| Anonymization | Can data still be linked back to an individual? | Aggregated dataset passing re-identification review | Cannot merely rename fields and claim anonymity |
| Sharding | How is data split to scale load? | Hashing IDs across storage nodes | Performance shards are not security boundaries |

Designs can combine multiple partitioning forms: tenant separation at database level, sensitive fields in a separate schema, and de-identified outputs exported to analytics. Choose models based on concrete threats and goals rather than technology labels.

## 4. Identifying Dimensions to Partition By

### 4.1. By Individual and Context-Owning Organization

In multi-tenant systems, each tenant represents an organization on the platform; inside each tenant sit multiple individuals and roles. Distinguish **organization-owned data** from **access to individual profiles**: an employee holding permissions in tenant A should not automatically view every profile in A. Policies may need object-level, team-level, or business-relationship checks.

Every operation must derive the tenant from **server-authenticated and authorized context**—never trust client-sent `tenant_id` values. Record IDs and object storage paths must also be scope-bound; a guessable ID must never serve as proof of read permission.

### 4.2. By Data Type and Sensitivity

Example categories: contact profiles, delivery addresses, financial records, identity documents, behavioral data, security keys, support records, and contextually protected records. Place high-protection groups into zones with commensurate permissions, encryption keys, access logs, and retention windows.

Never assume free-text fields are "non-sensitive": support notes, filenames, URLs, search boxes, and attachments can carry personal data. Classification flows must inspect both user-entered fields and generated metadata.

### 4.3. By Processing Purpose

For example, the same email address may be used for login, transactional notices, or marketing. Different purposes often demand distinct access rules, retention durations, and usage conditions. A marketing service should not ingest complete profiles straight from the identity store merely because both stores hold emails.

Purpose must become an **enforceable attribute**: codified in policies, API contracts, service privileges, export pipelines, and audit events. Writing `purpose=marketing` in documentation without runtime checks along data paths provides zero separation.

### 4.4. By Environment, Processing Region, and Lifecycle Stage

Production, staging, development, data science, and operational support need clear boundaries. **Never copy raw production data into development** for debugging when synthetic or safely transformed data suffices. Where geographic storage or processing rules apply, track storage regions, backup regions, compute locations, telemetry sinks, and remote support paths; placing a database in the right region does not prove the entire flow stays there.

Lifecycle partitioning matters too: active records, pending-deletion records, conditionally archived records, and backups may require distinct access controls and handling workflows.

## 5. Map Flows and Trust Boundaries Before Picking Tech

Suppose an e-commerce platform manages customer info, orders, and reporting. Minimal flow map:

```mermaid
flowchart LR
    U[Customer / Staff] --> G[API Gateway]
    G --> A[Business Application]
    A --> P[Policy / Authorization]
    A --> I[(Identity and Contact Store)]
    A --> O[(Order Store)]
    A --> S[(Restricted Data Zone)]
    A --> E[Outbox / Event Router]
    E --> F[Purpose-Filtered Data Stream]
    F --> N[(De-Identified Analytics Store)]
    A --> L[(Restricted Audit Log)]
    I --> B[(Controlled Backup)]
    O --> B
    S --> B
```

This diagram is conceptual; real maps must indicate network zones, encryption keys, secret managers, identity sources, deployment regions, and external data recipients.

For every arrow, specify:

1. **Data:** which fields, sensitivity tier, direct identifiers present?
2. **Source and destination:** which sender service/actor, which receiver, mutual authentication?
3. **Purpose:** why does the destination truly need this data? Can coarser data suffice?
4. **Policy:** who decides allow/deny, based on identity, tenant, purpose, resource type, and conditions?
5. **Lifecycle:** how long retained, where copied, how deleted and restored?
6. **Failure handling:** how does the system behave if tenant context is missing, policy service fails, or deletion sync lags?

The output should be a testable **data-flow inventory**, not merely a picture.

## 6. Choosing an Appropriate Partitioning Strategy

### 6.1. Common Boundary Levels

| Model | Structure | Strengths | Risks / Costs |
| --- | --- | --- | --- |
| Shared database, shared tables | Every row carries `tenant_id`; APIs and DB enforce filters | Easy operations, resource efficiency | Query bugs, policy gaps, or DB privileges can leak cross-tenant |
| Shared database, separate schemas | Data grouped by schema; DB grants per schema | Clearer boundaries for grants and migrations | Admin rights, connection pools, and resources remain shared |
| Dedicated database per tenant or domain | Isolated connections, credentials, backups, and policies | Smaller blast radius for bugs or leaked credentials | Higher operational, deployment, and migration overhead |
| Dedicated infrastructure / cloud account | Separate network, IAM, keys, resources, and operations | Fits strict isolation requirements | High complexity, monitoring, and cost governance |
| Functional/purpose-separated zones | Independent ops, identity, analytics, and support stores | Curbs spread of unneeded data | Requires managing events, sync, deletion, and cross-zone lineage |

No single model fits every organization. Sensitivity, isolation commitments, multi-tenancy, query patterns, operational capacity, legal rules, and breach impact guide selection.

### 6.2. Decide Based on Consequence

Prefer stronger boundaries when a single bug could leak high volumes of sensitive data, explicit isolation mandates apply, or operators/vendors should never access multiple zones under one privilege. Conversely, shared tables can work for lower-sensitivity data at scale if access policies are consistently enforced, rigorously tested, and paired with impact limits.

Separating databases while sharing one `root` credential across every environment or tenant backup still leaves a weak boundary. Conversely, a shared database enforcing **row-level policies**, mandatory `tenant_id`, composite foreign keys, and least-privilege connections beats relying solely on UI filters.

### 6.3. Partitioning Is Not Sharding for Performance

When sharding data, one tenant may span shards or multiple tenants may share one shard. Routing by `shard_id` does not verify caller authorization for that tenant. Always enforce tenant and permission checks independently of shard routing. Likewise, date/month partitioning helps queries and storage; if users can still query every partition, privacy does not improve.

## 7. Turning Labels and Boundaries into Enforceable Policies

Define at least the following attributes:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `data_category` | Data group | `contact`, `order`, `identity_evidence` |
| `sensitivity` | Protection tier | `internal`, `restricted` |
| `tenant_id` | Organizational scope | `tenant_42` |
| `subject_id` | Associated subject | Internal ID never treated as auth proof |
| `purpose` | Processing purpose | `fulfillment`, `support`, `fraud_prevention` |
| `allowed_operations` | Potentially permitted actions | `read`, `update`, `export` |
| `retention_policy_id` | Lifecycle rule | `orders_v2` |
| `region_policy` | Approved storage/processing scope | `region_group_a` |
| `lineage_id` | Origin and derived outputs | Links copies, exports, and events |

Labels must come from trusted sources. Never let clients send `sensitivity=public` to downgrade protection. When unclassified, apply strict default protection until authorized owners classify it.

Example policy in prose:

> Authenticated support staff may view contact details only for customers in an assigned tenant with an open support ticket; they may not access payment details or export bulk lists. The analytics service receives only de-identified aggregates for approved purposes.

This policy must live inside APIs, DB queries, or authorization engines—not merely in role descriptions.

## 8. Enforcing Isolation at the API and Data Layers

### 8.1. Deriving Tenant from Trusted Context

Pseudocode for handling a profile read request:

```text
get_customer(request, verified_session):
    principal = require_authenticated(verified_session)
    tenant = resolve_authorized_tenant(principal, request.selected_tenant)
    if tenant is None:
        deny_and_audit("TENANT_NOT_AUTHORIZED")

    resource = repository.get_customer(
        tenant_id = tenant.id,
        customer_id = request.customer_id
    )
    if resource is None:
        return not_found_without_cross_tenant_details()

    if not policy_allows(
        principal = principal,
        action = "customer.read",
        resource = resource,
        purpose = verified_purpose(request),
        context = trusted_context(verified_session)
    ):
        deny_and_audit("POLICY_DENIED")

    return project_fields(resource, policy_visible_fields(principal, resource))
```

This is pseudocode, not a drop-in implementation. `request.selected_tenant` is merely a user-indicated **selection**; the server must verify permission within that tenant. Querying scoped by tenant from the start lowers the chance of fetching wrong records prior to authorization. For nonexistent or unauthorized resources, return consistent, safe responses to curb ID enumeration.

For mutations, enforce the same policy across all steps: read record, verify permission, update, and audit. Never split validation from writes in ways letting permissions change mid-flight without rechecking; use transactions or appropriate consistency mechanisms.

### 8.2. Protecting SQL Queries from Missing Scope Filters

Suppose you have:

```sql
CREATE TABLE customer_contact (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    email       TEXT,
    phone       TEXT,
    PRIMARY KEY (tenant_id, customer_id)
);
```

Scoped query:

```sql
SELECT customer_id, email
FROM customer_contact
WHERE tenant_id = :authorized_tenant_id
  AND customer_id = :customer_id;
```

`:authorized_tenant_id` must be derived by the backend from verified identity and authorization—never taken verbatim from requests. Use parameterized queries to prevent SQL injection. Composite primary keys `(tenant_id, customer_id)` help avoid mix-ups yet **cannot prevent** a `SELECT` query that omits the tenant predicate. Pair them with database-layer policies, least-privilege DB roles, standardized repository APIs, and tests.

Some engines support **row-level security (RLS)** to enforce row filtering by policy. This is a valuable defense-in-depth layer, yet exact DB semantics matter: table owners, privileged roles, bypass flags, policy functions, and session-context switching all affect isolation. Never rely on session variables modifiable by any SQL caller as the sole authorization proof. With connection pooling, prevent context leaks across requests and transactions. Where strict isolation is required, consider dedicated DB roles or databases while limiting arbitrary SQL execution from app layers.

### 8.3. Foreign Key Constraints and Bulk Operations

A common flaw: `orders` includes `tenant_id`, yet its foreign key references only `customer_id`, letting tenant A's order link accidentally to tenant B's customer. Enforce cross-table tenant consistency using composite foreign keys `(tenant_id, customer_id)` on matching relationships.

Specific checkpoints to verify:

- `UPDATE` and `DELETE` with tenant predicates; bulk statements can affect unintended rows.
- Search, pagination, sorting, counts, and exports; even `total_count` can leak cross-zone existence.
- `JOIN` across profiles, orders, support, and permissions; ensure join keys enforce matching scope.
- Async jobs running as service accounts; workers must receive verified tenant context and recheck policies at runtime.
- Caches and object storage; access must never depend on guessable filenames or paths.

## 9. Separating Read, Decryption, and Key Access Privileges

Encrypting data in transit and at rest is essential yet insufficient for partitioning if one service can decrypt every zone. Key privileges must mirror data boundaries:

- Separate record query privileges from decryption-key usage where risk warrants; do not grant key admin privileges to every service sharing a database.
- For highly sensitive categories or strict-isolation tenants, consider per-group or per-tenant keys with clear key policies, weighing operational, rotation, recovery, and performance costs.
- Manage keys through an audited KMS, restricting key export, scoping grants by workload identity and key lifecycle; never store keys alongside protected data under a single privilege.
- Never place secrets or decrypted plaintexts into logs, traces, errors, or unprotected caches.
- Define key-service outage behavior: operations needing decryption must fail closed or follow approved recovery policies, never falling back to plaintext storage.

**Distinguishing pseudonymization from anonymization:** replacing emails with tokens does not remove personal identifiability while mapping stores exist or tokens remain linkable across tables. Token ↔ real-ID mapping vaults require dedicated isolation, permissions, and retention. Keyed encryption also does not equal anonymity because data remains decryptable.

## 10. Controlling Cross-Zone Data Transfers

Partitioning only holds when every boundary crossing is governed. Emitting a `customer.created` event containing full profiles, phones, addresses, and identity docs onto a shared event bus undermines source database isolation.

### 10.1. Purpose-Driven Sharing Contracts

Design events and endpoints **around receiver needs** with minimal schemas instead of granting direct reads on full source tables. Example:

```json
{
  "event_type": "order.fulfillment_requested",
  "event_id": "evt_123",
  "tenant_id": "tenant_42",
  "order_id": "ord_009",
  "destination_ref": "delivery_ref_81",
  "purpose": "fulfillment",
  "schema_version": 2
}
```

All values are synthetic. `destination_ref` references an authorized delivery service instead of putting raw addresses on a bus with broad subscribers. When real addresses are required, authorized consumers fetch them via a protected API scoped strictly to the assigned order. Never treat a self-declared `purpose` field inside payloads as valid proof; authenticate senders and verify receiver permissions.

Every sharing flow needs: sender, receiver, purpose, allowed fields, data category, export-time authz checks, transport protection, consumer retention, audit trails, and revocation/rectification/deletion mechanisms.

### 10.2. Analytics Warehouses Are Separate Zones

Analytics typically needs product events and aggregated metrics, not names, emails, or phone numbers. Transfer de-identified records, strip uncontrolled free-text fields, limit joins, and allow only approved queries. Still, a persistent cross-product ID can assemble personal behavioral profiles; assess re-identification and combination risk.

Receiving only aggregates is not automatically safe: small cohorts or multi-dimensional breakdowns can disclose individuals. Apply small-group thresholds, appropriate aggregation, and risk-based query controls. Never label datasets "anonymous" without empirical assessment.

### 10.3. Support Tooling and Admin Privileges

Support staff may need customer details to resolve tickets, yet only required fields and relevant records. UI masking helps, yet APIs must restrict returned fields server-side. Break-glass access requires verification, narrow scope, justification, expiration, and independent audits; never allow generic admin accounts to browse every tenant untracked.

## 11. Data Lifecycle and Cross-Zone Deletion

Boundaries must endure from **collection → processing → replication → storage → rectification → deletion**. Each zone needs an owner, purpose, retention limit, and process for data subject requests.

### 11.1. Avoid Unbounded Copying

Every replica expands attack surface and complicates updates/deletions:

- Caches may retain records after permissions are revoked.
- Search indexes may hold emails, names, and document text after source DB deletion.
- Data warehouses may store historical pseudonymized rows still linkable to individuals.
- Export files may sit in object storage, email, or ticketing systems outside deletion flows.
- Backups retain snapshots on separate cycles and cannot easily delete single rows.

Maintain a **copy inventory and data lineage** tracking where data travels, who owns it, and corresponding cleanup mechanisms.

### 11.2. Policy-Driven Deletion and Processing Restriction

`DELETE FROM primary_table` does not finish the lifecycle. Workflows must determine which data to delete vs. retain under defined obligations/policies, execute across caches/indexes/consumers, and record completion evidence without keeping unneeded personal content.

Conceptual workflow example:

```mermaid
flowchart TD
    R[Deletion request / retention expiry] --> V[Verify scope and policy]
    V --> M[Identify records and affected zones]
    M --> D[Delete or restrict source data per decision]
    D --> E[Emit authenticated tombstone event]
    E --> C[Update caches, indexes, and receivers]
    E --> W[Process analytics / derived data per policy]
    C --> Q[Reconcile outcomes]
    W --> Q
    Q --> A[Write minimal audit and track remainder]
```

Deletion events require source authentication and sufficient identifiers to locate copies without broadcasting sensitive details. Consumer handlers should be **idempotent** with bounded retries. On consumer failure, route to monitored error queues, remediate, and report honest status—never mark complete without evidence.

### 11.3. Backups and Recovery

Backups form a distinct zone with separate security and lifecycles. Control who can access, decrypt, and restore them, storage regions, and retention limits. Per-object deletion inside backups may be infeasible; enforce bounded backup retention, restrict reuse of deleted data, and **reapply active tombstones/deletion requests** upon restoring into operational environments within applicable policy and obligations.

Never restore production backups containing sensitive data into dev or analytics tools for convenience. Run recovery drills verifying data alongside permissions, keys, storage regions, and active deletion lists.

## 12. Commonly Overlooked Zones: Logs, Traces, Caches, Search, and Pipelines

**Logs and traces** frequently capture URLs, query parameters, user IDs, emails, exception details, and request bodies—all linkable to individuals. Log only investigative fields, mask/pseudonymize as needed, and never log tokens or full sensitive payloads. Observability systems need dedicated access controls and retention.

**Caches** must include tenant scope and required policy keys; a key like `customer:123` lacking tenant ID can return cross-organization profiles. When permissions change, define invalidation or recheck policies before serving—never treat a cache hit as authorization proof.

**Search indexes** must enforce security filters at the result-serving source, covering hits, autocomplete suggestions, and facet counts. Hiding sensitive fields in the UI while shipping the full document to browsers remains a leak.

**Queues/event buses** require consumer allowlists, minimal schemas, retention caps, dead-letter policies, and admin access controls. DLQs often accumulate sensitive payloads outliving primary stores.

**Exports and object storage** need tenant-, recipient-, purpose-, and TTL-scoped access controls; signed URLs must be short-lived, narrowly scoped, and never posted publicly. Renaming files or placing objects under `/tenant-a/` creates no real boundary if credentials can read the entire bucket.

## 13. Defense in Depth and Fail-Safe Error Handling

Protective layers should reinforce one another independently:

| Layer | Control | Failure Mode Mitigated |
| --- | --- | --- |
| Authentication | Verified user/workload sessions | Unidentified callers |
| Authorization | Checks tenant, object, action, and purpose | Authenticated users exceeding privileges |
| Data | Tenant constraints, DB roles, properly configured RLS where applicable | Developer omitting filter in one query |
| Secrets and keys | Credential scoping, KMS, keys separated by risk | Single compromised service decrypting everything |
| Network and ops | Private networking, minimal IAM, audited admin access | Direct DB access bypassing APIs |
| Outbound flows | Minimal API/event schemas, consumer checks | Data leaking into unneeded systems |
| Observability | Allow/deny decision audits, anomalous access alerts | Undetected or untraceable abuse |

When tenant context, valid purpose, or authorization cannot be verified, sensitive operations must **deny by default**. Never default to `tenant_id = ALL`, drop filters when policy queries fail, or return unclassified records simply because "labeling wasn't done yet."

For analytics or reporting jobs, hold/defer awaiting approval rather than serving broader datasets. If key management fails, never fall back to plaintext storage. If deletion pipelines fail, keep incomplete status and retry without losing request evidence.

## 14. Designing APIs and Batch Jobs to Preserve Partitioning Context

A common failure occurs when online APIs enforce tenant checks accurately, yet background jobs accept `customer_id` and query data using broad admin credentials, bypassing tenant checks. Context must be propagated and verified at every step.

Example job contract:

```json
{
  "job_id": "job_572",
  "requested_by": "user_pseudonymous_18",
  "tenant_id": "tenant_42",
  "operation": "report.generate",
  "scope": "orders",
  "purpose": "business_reporting",
  "authorization_ref": "authz_decision_44",
  "expires_at": "2026-12-04T10:00:00Z"
}
```

This is an illustrative example. Workers cannot blindly trust `tenant_id`, `requested_by`, or `authorization_ref` in payloads if arbitrary clients can inject or modify messages. Jobs must originate from trusted services, queues must authenticate senders and restrict publish rights, and workers must verify expiration/scope and re-evaluate conditions at runtime in case permissions changed. Minimize high-privilege service accounts via IAM and data-layer controls.

Retries must preserve original tenant and purpose bindings. Never run blanket `"reprocess all customers"` batches lacking explicit access validation. Admin migrations require reviewed scripts, bounded scope, expiration, auditing, and rollback plans.

## 15. End-to-End Example: Multi-Tenant E-Commerce Platform

### 15.1. Context

A platform serves multiple storefronts, each managing shoppers and orders. Services include `identity`, `orders`, `fulfillment`, `support`, `analytics`, and `audit`. Personal data must be protected from cross-store access, over-privileged insiders, and leakage from operations into analytics.

**Assumed Business Rules:** store staff view only orders belonging to their assigned store; fulfillment receives only delivery details needed for active orders; analytics uses only approved de-identified data; central support views profiles strictly within assigned cases.

### 15.2. Zones and Permissions

| Zone | Primary Data | Who Needs Access | Additional Boundaries |
| --- | --- | --- | --- |
| Identity | Login email, auth factors, account status | Identity service | Credentials and keys isolated; other services query auth outcomes only |
| Contacts | Address, phone, recipient | Orders/fulfillment as needed | APIs return only authorized fields and orders |
| Orders | Orders, items, statuses | Tenant-matched staff and order service | Cross-tenant blocks, role and state-based rules |
| Sensitive ops | Role changes, bulk exports | High-privilege actors on valid purpose | Step-up/JIT where fit, audits, quotas |
| Analytics | Filtered events, aggregated reports | Analytics team | No direct access to identity/contacts stores |
| Audit / Backup | Access evidence, data snapshots | Dedicated ops team | Isolated permissions, retention, and keys |

### 15.3. An Export Report Request

1. Authenticated user selects store A. Server verifies membership in A and report export permission.
2. API verifies report type and record scope, running queries constrained by `tenant_id = A` and object-level rules.
3. Report job is created by a trusted service carrying tenant, scope, purpose, and expiration context.
4. Worker verifies job and active permissions, fetching only required fields; enforces size/field policy caps.
5. Output file lands in permission-isolated object storage with TTL, logging, and scoped/short-lived download URL; store A's report contains zero records from B.
6. Upon expiration or valid deletion request, lifecycle rules clean up the file and all system-managed copies.

### 15.4. A Mistake to Avoid

Dangerous illustrative SQL:

```sql
-- Wrong: missing tenant condition
SELECT * FROM orders WHERE customer_id = :customer_id;
```

If `customer_id` is not globally unique or is guessable, this query can return another tenant's data. Even with globally unique IDs, omitting tenant checks skips authorization. A safe design verifies tenant from authenticated identity and operation rights, includes tenant filters in queries, restricts selected columns, and optionally layers DB row/role policies to eliminate single-point failures.

### 15.5. Post-Design Verification

Architects must prove what happens if `support-service` is compromised: can it read all customers or only assigned-case profiles? If a report job token is replayed, does the worker reject it? If staff member A transfers to store B, could caches leak A's data? If restoring an old backup, could deleted data reactivate?

These questions test **real boundaries** that naming schemas or buckets alone never solves.

## 16. Threat Model and Negative Testing

Test plans must cover both valid paths and boundary-bypass attempts. Each case specifies initial state, request, expected result, audit/log evidence, and sign-off owner.

| Test Scenario | Expected Outcome |
| --- | --- |
| Tenant A user swaps `tenant_id` to B in URL/body | Blocked by server authz; zero B data or record counts leaked |
| Guessing Tenant B record IDs directly | Read/write denied; responses disclose no sensitive details |
| Analytics service calls API for granular IDs | Denied per service privileges and purpose |
| New query omits tenant filter | Caught by data layer or tests; no cross-zone data returned |
| Worker receives spoofed tenant and scope message | Rejected due to unverified origin or authorization failure |
| User permissions revoked while job sits queued | Worker re-evaluates conditions prior to export |
| Cache key collision between A and B | Zero cross-tenant leakage; hit/cold cache paths tested |
| Search/autocomplete using Tenant B keywords | Zero leaked suggestions, hits, or counts |
| Logs or DLQs contain sensitive payloads | Filter, masking, and storage-permission policies tested |
| Database or policy service disconnects | Sensitive actions fail closed without dropping authz checks |
| Backup restore contains deleted records | Deletion/restriction decisions reapplied and verified |
| Migration moves tenant to a new database | No unintended privilege shifts; sync and dual-read isolation tested |

Also test **correlation / side channels**: response timing, error messages, total counts, or object existence can leak information even without returning payloads. Not every timing variance is exploitable, yet realistically exploitable cases must be assessed.

## 17. Operations, Observability, and Post-Deployment Improvement

Translate architectural decisions into operational telemetry to catch partitioning violations:

- **Audits** on reading/modifying/exporting sensitive groups: trusted actor/workload, tenant, verified purpose, scope, allow/deny outcome, timestamp, and correlation ID; omit raw data from audits unless strictly necessary.
- **Alerts** on cross-tenant queries, anomalous exports, services touching unapproved zones, sensitive key access, break-glass events, and partitioning policy edits.
- **Inventories** of zones, flows, owners, receiving systems, copies, backups, keys, and retention policies; update whenever endpoints or consumers are added.
- **Access reviews** periodically and upon role changes, contract termination, or service decommissioning; revoke unused credentials.
- **Performance reviews** to prevent accidentally dropping security filters to speed up slow queries. Optimize only while preserving security invariants.

### 17.1. Reference Metrics

| Metric | What to Understand | Notes |
| --- | --- | --- |
| % of APIs/datasets with assigned owner and classification | How much asset surface is governed | Labels can still be wrong or stale |
| % of data flows with purpose and access enforcement | How many crossings enforce policies | Audit external consumers and exports too |
| Count of unneeded sensitive fields transmitted | Minimization effectiveness | Review schemas per flow |
| Cross-tenant access denial count | Signals probing or integration bugs | Do not assume every denial is malicious |
| Latency to fulfill deletion/rectification requests | Cross-zone lifecycle agility | Separate source, replica, index, and backup states |
| Number of zones sharing privileged credentials/keys | Blast radius of a single compromised credential | Inspect effective privileges, not key counts alone |
| Post-migration negative test pass rate | Sustained isolation over time | Run after policy, schema, queue, or cache changes |

Fewer denials is not always better; sometimes it simply signals missing audits. Pair metrics with controlled drills, telemetry coverage, operator feedback, and policy reviews.

## 18. Practice Exercise

### Scenario

A SaaS platform serves 40 organizations sharing one `customers` database with `tenant_id`. Customer support has `SELECT` across the entire table for fast troubleshooting. A nightly analytics job copies `customer_id`, email, address, and purchase history to a shared warehouse. Caches use `profile:<customer_id>`. For exports, a worker uses admin DB credentials to fetch rows by `customer_id` and writes files to a shared bucket. When customers request deletion, the system deletes only the row in `customers`.

### Requirements

1. List at least **six boundaries** or components risking leakage and explain how data can escape valid scope.
2. Propose a viable partitioning model, justifying shared-table + RLS/ABAC, separate schemas, dedicated DBs, or a hybrid. Note model limitations.
3. Write concrete access policies for support staff, the export worker, and analytics: principal, tenant, purpose, fields, operations, and retention.
4. Redesign cache keys, worker queries, export files, and analytics pipelines to block cross-tenant access and unneeded sharing.
5. Design a deletion workflow across source, cache, warehouse, search, object storage, and backups; describe how completion is proved.
6. Propose at least **five negative tests** and **three operational metrics** verifying isolation survives a migration.

### Reference Hints

Risk boundaries include support's full-table `SELECT`, analytics copies with direct identifiers, tenantless cache keys, admin-privileged workers, shared export buckets, uncontrolled file URLs, and source-only deletion. Shared tables can work early on if tenant policies are enforced at API and DB layers, foreign keys are tenant-scoped, and service roles are restricted—yet evaluate DB-role or collector compromise blast radius. Analytics should receive minimal purpose-scoped datasets excluding emails and addresses where unneeded; workers must derive tenants from trusted jobs and enforce authz. Caches need scope and invalidation, exports need authz/TTLs, and deletions must track cross-system errors and backup lifecycles.

## 19. Design Review Checklist

- [ ] Personal data assets and all copies are identified, classified, and assigned owners.
- [ ] A data-flow diagram maps trust boundaries, purposes, tenants, processing regions, and sharing conditions.
- [ ] Each service receives only fields and records required for its verified task.
- [ ] Tenant, subject, action, and purpose are verified at authoritative enforcement points.
- [ ] Queries, foreign keys, search, caches, object storage, and batch jobs block cross-tenant access.
- [ ] DB/IAM/KMS configurations provide defense in depth; admin and backup access are governed separately.
- [ ] Pseudonymization is distinguished from anonymization; mapping stores and keys are protected.
- [ ] Events, analytics, exports, and logs carry only needed data with clear recipients and retention limits.
- [ ] Deletion/rectification/restriction policies traverse all managed copies, covering failures and backups.
- [ ] Development, staging, and support never receive raw production data outside controlled policies.
- [ ] Missing context or system failures trigger fail-safe defaults.
- [ ] Negative tests, side-channel checks, and migration/recovery drills are executed.
- [ ] Privileged operations and data transfers have audits, alerts, and review workflows.

## 20. Takeaways

Personal data partitioning is **designing data usage boundaries**, not merely deciding how to split tables or place databases. Start with data flows, processing purposes, roles, and abuse scenarios; then pick proportionate logical/physical boundaries and enforce least privilege across APIs, databases, IAM, and encryption keys. Pay special attention as data enters queues, analytics, caches, logs, backups, and exports—where boundaries most easily erode. A privacy-protecting architecture must test both legitimate access and out-of-scope attempts, maintain fail-safe defaults on error, and prove compliant retention, rectification, and deletion across the full lifecycle.
