# Bulk Export Restriction: Minimizing Access Privileges and Preventing Bulk Data Extraction

> **Chapter:** Access Minimization  
> **Scope:** Designing authorization, query limits, approvals, monitoring, and lifecycle controls when users or services seek to export or collect large volumes of data; tied to classification labels, processing purposes, masking, retention, deletion, and protecting logs, backups, and test environments.

## Learning Objectives

After this lesson, learners can:

1. Explain **bulk export** and why it is a form of **access scope expansion** even when individual records are readable.
2. Distinguish **single-record read**, **paginated queries**, **bulk reads**, **export file generation**, **external sharing**, and **dataset copying**.
3. Design controls based on **purpose, actor, tenant, relationship, data labels, fields, record counts, bytes, reporting period, recipient, and timing**.
4. Combine **per-request**, **time-window**, **cumulative volume**, **per-task**, and **per-identity/unit** limits to prevent splitting exports across many small requests.
5. Build the flow **request → policy evaluation → approval → bounded execution → verification → distribution → revocation/deletion**.
6. Control access across APIs, GraphQL, BI, background jobs, streams, databases, object storage, and downloadable files—including retries, timeouts, and permission changes.
7. Design approval mechanisms for sensitive exports, exception justifications, audit metadata, anomaly detection, and copy-reduction measures.
8. Write pseudo policy-as-code, SQL, and enforcement pseudocode; test quota breaches, cross-tenant access, repeated downloads, and backup restores.

## 1. What Is Bulk Export Restriction?

**Bulk export** is extracting or enabling a subject to acquire **a large dataset or cumulative slices of data**, usually to save as files, transfer elsewhere, or process outside normal single-item access workflows.

An operation can be a bulk export even **without an Export button**:

- Downloading CSV/XLSX files containing thousands of rows.
- Calling paginated APIs repeatedly to harvest all customers.
- Downloading many ID document photos via individual URLs.
- Querying GraphQL to pull batches of nested objects.
- Running BI reports and downloading underlying granular data instead of aggregated metrics.
- Creating database dumps, snapshots, or replicating tables to another system.
- Scheduled jobs periodically sending files via email, object storage, or partners.
- Using service account privileges to continuously poll "list all" endpoints.

**Bulk export restriction** is the set of controls ensuring the volume of data an actor can access, copy, or distribute **fits the approved task**, never growing unboundedly simply because the actor holds a general read privilege.

### 1.1. Why Is This an *Access Minimization* Problem?

A support agent permitted to view **assigned orders** does not need to view **every order of the year**. A notification service may need emails for **accounts in an approved campaign**, not all emails in the system. Access must bind to **record sets, operation types, granularity, and total data volume**.

Thus there are two independent questions:

1. **May they read record X?** — row/record authorization.
2. **May they collect set X, Y, Z at this total scale, for this task, at this time?** — bulk/aggregate authorization.

Checking only the first question allows an actor to gather every individually readable record into a massive dataset exceeding business need.

### 1.2. There Is No Universal Row-Count Definition

Bulk does not necessarily mean over 1,000 or 10,000 rows. For ultra-sensitive data, **20 detailed records** may already constitute a high-risk bulk export. For non-identifying statistical reports, millions of aggregated rows may be far less sensitive.

Thresholds must depend on **data category, impact level, subject rights, purpose, granularity, linkability, destination, and system traits**, not a single hardcoded row count across every API.

## 2. Distinguishing Bulk Access, Bulk Export, and Bulk Processing

| Behavior | Characteristics | Risks to control |
| --- | --- | --- |
| **Single-record read** | Reading one resource per task | IDOR, exposing out-of-scope fields |
| **Paginated list** | Reading multiple records page by page | Scraping entire dataset via repeated requests |
| **Bulk read API** | Fetching many objects or querying by ID lists | Field/row scope, cumulative volume |
| **Bulk export file** | Creating CSV/XLSX/PDF/ZIP/JSON holding data | Off-system copies, recipients, retention |
| **Bulk transfer** | Pushing streams/files to partners or other stores | Purpose, control boundaries, downstream copies |
| **Internal batch processing** | Processing many records to compute results | Service privileges, intermediate data, logs, outputs |
| **Backup/replication** | Copying for recovery/operations | Privileges and lifecycle distinct from business exports |
| **User data access request** | Providing data within valid request scope | Verifying subject, scope, and applicable conditions |

An internal batch job does not inherently need to produce **user-downloadable files**. Conversely, an API returning few records per request can still act as an export path if clients accumulate all results.

### 2.1. Distinguishing Legitimate Features from Abuse

Many bulk needs are legitimate: document reconciliation, approved data migrations, service recovery, delivering data to the right subject, or fulfilling valid requests. Access-minimization measures should not create arbitrary obstacles to those tasks.

Establish **authoritative workflows for valid bulk tasks**, instead of granting unrestricted **`export_all`** privileges to all internal users.

## 3. Threat Model of Bulk Export

Bulk exports amplify risk along multiple axes:

| Risk | Example | Consequence |
| --- | --- | --- |
| Overly broad privileges | Support role can export all customers | Out-of-task data exposure |
| Missing tenant check | Client can alter `tenantId` parameter | Accessing another organization's data |
| Pagination accumulation | 200 requests × 100 rows | Exceeds thresholds if only per-request checks run |
| Field creep | `SELECT *` auto-includes new sensitive columns | Exporting data outside contract |
| Purpose creep | Delivery export reused for marketing | Using data beyond purpose |
| Tokens/service accounts | One service key shared across many jobs | Hard to attribute accountability and budgets |
| Independent file lifecycle | CSV remains on employee laptops | Hard to revoke or enforce deletion |
| Forwarded download URLs | Unauthorized person uses valid signed URL | Sharing beyond intended recipients |
| Logs and retries | Worker logs sample raw rows on failure | Copies in telemetry/DLQs |
| Admin tool abuse | DB console/BI exports directly | Bypasses app PDP/PEP |
| Small-group reports | Aggregates reveal individual info | Re-identification via repeated queries |
| Multi-account collusion | Multiple actors harvest same scope | Bypasses single-user quotas |

Not every risk is solved by rate limits. For instance, **preventing IDOR** needs per-resource authorization; **preventing field creep** needs allowlists; **controlling post-download copies** needs content minimization and recipient policies.

## 4. Decision Principles: Who May Take Which *Set* of Data?

A bulk decision should evaluate simultaneously:

~~~text
Actor + Action + Resource Scope + Purpose + Data Labels
+ Recipient + Volume + Time Window + Workflow State
+ Retention / Additional Obligations
~~~

| Factor | Questions to answer |
| --- | --- |
| **Actor** | Which person or service? Authentication and permissions from trusted sources? |
| **Action** | `read_one`, `list`, `bulk_read`, `export_file`, `export_raw`, `share_external`? |
| **Scope** | Tenant, owner, assignment, record set, period, status? |
| **Labels** | Public/Internal/Confidential/Restricted, categories, derived labels? |
| **Purpose** | Specific approved need; which minimal data suffices? |
| **Recipient** | Who receives the file/stream, via what channel, any onward sharing? |
| **Volume** | Rows, bytes, assets, fields, total export count? |
| **Time** | Session, reporting period, quota window, privilege validity? |
| **Lifecycle** | How long are temp files, releases, logs, backups, and test data kept? |
| **Evidence** | Which metadata records approvals/exceptions and decisions? |

### 4.1. Read Permission Does Not Automatically Grant Bulk Permission

An explicit action model:

| Action | Capability | Example conditions |
| --- | --- | --- |
| **read_summary** | View statistics | Business purpose and scope |
| **read_assigned_record** | View assigned record | Row/tenant authorization |
| **read_masked** | View masked version | Server-side field masking |
| **read_raw** | View raw fields of one record | Need-to-know and workflow |
| **bulk_read** | Read multiple records | Scope and cumulative budget |
| **export_aggregate** | Generate aggregated metrics file | Aggregate thresholds and recipients |
| **export_detail** | Generate multi-row detailed file | Approved scope, fields, volume |
| **export_restricted_raw** | Generate export of ultra-sensitive data | Higher authority, duration, auditing |
| **share_external** | Transfer outside initial boundary | Separate sharing-condition checks |
| **replay_or_reexport** | Re-download or re-emit past data | Check current permissions and copies |

These action names are design choices, not a mandatory naming standard.

## 5. Data Classification Determines Bulk Control Levels

An illustrative taxonomy may use **Public < Internal < Confidential < Restricted**. Sensitivity levels are only one input; health data, identifiers, access secrets, or location histories may demand content-specific controls beyond general labels.

| Scenario | Control guidance |
| --- | --- |
| Assessed non-identifying statistical reports | Row/field contract, anti-small-group inference |
| Low-sensitivity internal lists | Task scope, quotas, and recipients |
| Personal contact data | Field allowlists, purpose/relationship, export caps |
| Sensitive identity/health records | Proper approval, case bounds, metadata logging, strict download rights |
| Document images/PDFs | Reduce source files, true redaction, metadata inspection |
| Credentials/secrets | Exclude from routine business bulk exports |
| Unclassified assets | Never assume Public; evaluate missing labels/coverage |

**Choosing the highest label** can serve as a temporary safeguard only when levels are comparable within the same taxonomy. Purpose, recipient, and retention cannot be combined via a simple `max`.

### 5.1. Derived Data and Pseudonymization

A hashed/tokenized table can still link back to users if the value domain is small, mappings persist, or join keys remain. Bulk exporting those tokens is not inherently safe. Aggregates with tiny groups can also be inferred using external datasets.

When downgrading labels or relaxing limits on derived data, assess **lineage, re-identification risk, and recipient context**.

## 6. Designing Multi-Dimensional Quotas

Limiting rows per single request is rarely enough.

| Limit | Example effect | Gap if used alone |
| --- | --- | --- |
| **Rows per response** | Avoids returning overly long lists | Accumulation across many pages |
| **Bytes per response** | Prevents huge payload transfers | Repeated requests |
| **Requests per minute** | Blocks rapid bursts | Slow sustained polling still harvests everything |
| **Rows/bytes per time window** | Caps total volume per period | Spreading into subsequent windows |
| **Concurrent export jobs** | Limits parallel processing | Running many jobs sequentially |
| **Active downloadable files** | Caps ready copies | Downloading then deleting server copy does not recall client file |
| **Unique records exposed** | Tracks distinct subjects accessed | Needs safe identifiers and counter protection |
| **Per-purpose / per-case budget** | Ties access volume to tasks | Weak workflows let actors open fake cases |
| **Per-tenant / team budget** | Caps aggregate rights across actors | Must balance legitimate organizational activity |
| **Recipient budget** | Caps data sent to the same recipient | Different targets may belong to one org |
| **Field sensitivity budget** | Tighter thresholds for sensitive data | Depends on label and category quality |

**No single numeric quota** fits every business. Limits must be approved based on necessity, impact, workflow characteristics, and legitimate task demands.

### 6.1. Why Enforce Cumulative Limits?

Suppose an API allows only 100 orders per request. A client sending 200 requests retrieves 20,000 orders if every request passes without tracking cumulative scope. Using pagination does not mean bulk is controlled.

Even a 10-minute cap falls short if an actor exports over hours or uses multiple keys. Enforce **budgets per task, user, service identity, tenant, recipient, and longer timeframes**, per the threat model.

### 6.2. Counting Rows vs. Counting Unique Entities

Repeatedly fetching the same 100 records vs. fetching 100 new records creates different risks. Tracking **distinct record counts** or emitted sources within permitted scope can help, yet counters themselves can generate sensitive metadata. Minimize granularity, bound retention, and avoid logging extra raw IDs just to count.

## 7. Budget Structure and Window Limits

An illustrative policy example:

~~~yaml
bulk_access_policy:
  version: 1
  report_type: ASSIGNED_ORDER_RECONCILIATION
  scope:
    tenant_source: trusted_identity
    records: assigned_case_only
    permitted_fields:
      - order_ref
      - status
      - approved_amount
      - updated_at
  limits:
    max_rows_per_job: 2000
    max_file_bytes: 5242880
    max_concurrent_jobs: 1
    max_jobs_per_workday: 3
    max_rows_per_case: 3000
  review_triggers:
    - request_exceeds_case_budget
    - newly_requested_sensitive_field
    - recipient_changed
    - policy_or_label_conflict
  distribution:
    only_approved_recipient: true
    require_download_authorization: true
  lifecycle:
    rule_ref: approved_case_export_lifecycle
~~~

These numbers illustrate **how to express limits**, not universal recommended values or legal mandates. In real products, "workday" needs explicit timezones, cutoff rules, and holiday handling; "per case" needs trusted case IDs clients cannot spawn endlessly.

### 7.1. Applying Multiple Limits Simultaneously

A job can only be created when all hold:

~~~text
rows_requested <= max_rows_per_job
AND bytes_estimate <= max_file_bytes
AND rows_already_exported_for_case + rows_requested <= case_budget
AND concurrent_jobs < max_concurrent_jobs
AND purpose_and_recipient_approved == true
AND actor_still_authorized == true
~~~

Protect total **approved and in-flight export** volumes to prevent race conditions: two jobs concurrently reading "2,000 rows remaining" and both overshooting the cap.

### 7.2. Estimate vs. Actual

Pre-execution row/byte estimates can be wrong. Enforce limits **during streaming/generation** too, not only at request time. When limits are breached mid-run, fail safely, never publish out-of-policy partial files, and clean up temp artifacts.

## 8. Preventing Bypasses via Pagination, Search, and Repeated Queries

### 8.1. Pagination

Pagination aids performance and UX yet **is not an anti-export mechanism**. Controls must track total pages accessed, particularly on lists supporting free sorting and filtering.

Techniques:

- Bind query scope on the backend by actor/tenant/assignment.
- Set sensible page sizes and total access budgets.
- Require separate entitlements for bulk traversal or background enumeration.
- Monitor sequential page sweeps, unusually rapid fetches, and full-set filters.
- Never issue query tokens capable of scanning the entire dataset when an actor needs only one case.

### 8.2. Cursors Are Not Permissions

Cursor pagination yields more consistent results than offsets in some cases, yet a shared/stolen cursor or one built for a broad scope still aids bulk extraction. Bind cursors to **actor, scope, timestamp, filters, and policy**; never embed unnecessary raw personal data or secrets.

### 8.3. Search Enumeration

A user can iterate letter by letter, day by day, or region by region to scrape all results. When designing search APIs, monitor **query coverage over time**, not just a 50-results-per-page cap. For statistical needs, offer aggregates instead of letting users download all search matches.

### 8.4. GraphQL and Nested Queries

GraphQL lets clients select fields, nested relations, and query sizes. Alongside row-level/field-level authorization, cap **query complexity, depth, batch size, returned node counts, and total access budgets**. A syntactically valid query does not gain rights to pull arbitrary nested fields.

## 9. Row-Level Authorization Before Applying Limits

Quotas do not fix **cross-tenant access**. If a user lacks permission to read record X, a 10-row limit is still a violation.

An illustrative query:

~~~sql
-- trusted_* parameters come from server-side identity/workflow.
-- Export permissions are verified separately before querying.
SELECT
    o.order_ref,
    o.status,
    o.approved_amount,
    o.updated_at
FROM orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.updated_at >= :approved_from
  AND o.updated_at < :approved_to
  AND EXISTS (
      SELECT 1
      FROM case_assignments AS a
      WHERE a.case_ref = :approved_case_ref
        AND a.order_ref = o.order_ref
        AND a.actor_id = :trusted_actor_id
        AND a.active = TRUE
  )
ORDER BY o.order_ref;
~~~

Never run **`SELECT *`** to export all columns and hide sensitive columns in the UI. Queries must return only approved fields; tenant and actor/resource relationship predicates must never be self-asserted by clients.

### 9.1. Row Count Is Not the Only Risk Measure

A table of 1,000 aggregated count rows carries different risk than 1,000 rows containing ID document photos. With nested objects, one row can carry hundreds of related records. Account for **sensitive objects, field counts, bytes, relationships, and granularity**, not solely SQL row counts.

### 9.2. Preventing Filter Modification Post-Approval

If a job is approved to export **disputed orders in week A**, the actor must not alter filters to **all orders in year B** at execution or download time. Persist the approved scope on the server bound to the job; workers must re-verify before running.

## 10. Field-Level Minimization and Column Restrictions

Bulk exports should use **report contracts** with explicit field allowlists, versions, and labels.

| Use case | Sufficient fields | Fields to omit by default |
| --- | --- | --- |
| Late delivery rate | `region`, `week`, `total`, `late_count` | `name`, `phone`, `address`, `note` |
| Reconcile assigned orders | `orderRef`, `status`, `amount`, `updatedAt` | Identity profiles, private histories |
| System error stats | `errorCode`, `count`, `date` | `requestBody`, `accessToken`, raw email |
| Verify documents | `verificationRef`, `status` | Full document images when unneeded |
| Check exporter status | `jobRef`, `state`, `progress` | The data being exported |

### 10.1. Do Not Reuse Business Serializers for Export

A `CustomerEntity` object may contain newly added sensitive attributes from another team. If exports auto-serialize whole entities, new schema fields leak into files without anyone editing export code. Use dedicated projections/DTOs verified by tests asserting **only approved fields** are emitted.

### 10.2. Mask Before Generating Files

If an actor is only permitted partially masked phone numbers, exports must never fetch raw numbers and rely on frontend asterisks. **Field filtering, masking, and redaction must happen inside controlled pipelines**, and final files must be inspected.

## 11. PDP/PEP Architecture for Bulk Authorization

A policy-driven access model includes:

- **PAP:** Manages and approves policies.
- **PDP:** Evaluates actor, action, resource, labels, purpose, volume, and recipient.
- **PIP:** Supplies trusted attributes from identity, catalog, workflow, quota ledger, and recipient registry.
- **PEP:** Enforces decisions at APIs, database adapters, export workers, and download endpoints.
- **Audit/reconciliation:** Tracks outcomes and verifies behavior.

```mermaid
flowchart TD
    A[Actor requests bulk] --> B[API PEP: auth/action]
    B --> C[PDP: policy + label data]
    D[PIP: roles/tenant/assignment] --> C
    E[PIP: quota ledger/recipient] --> C
    F[PAP: approved policy version] --> C
    C --> G{Decision}
    G -->|DENY| H[Safe deny + audit metadata]
    G -->|REVIEW| I[Approval workflow]
    G -->|ALLOW with obligations| J[Reserve quota + job scope]
    I --> J
    J --> K[Worker PEP: revalidate]
    K --> L[DB projection with row/field scope]
    L --> M[Check actual volume]
    M --> N[Private file with TTL]
    N --> O[Download PEP/recipient check]
    O --> P[Audit + lifecycle + cleanup]
```

**PEPs must never ignore obligations** returned by the PDP, such as `mask_phone`, `maximum_rows`, `approved_recipient`, `ttl`, and `audit`. If a worker reads only a boolean `ALLOW` and dumps all columns, the design violates policy.

### 11.1. Easily Overlooked Bypass Points

- Database consoles and BI connectors using high-privilege accounts.
- Batch jobs using long-lived credentials.
- Object storage where staff can list and download directly.
- Exports sent via email/attachments outside main APIs.
- GraphQL resolvers and search indexes.
- Retry jobs processing payloads with raw info.
- Notebooks or analytics tools able to export queried data.

You cannot claim "bulk exports are restricted" if those paths still extract equivalent datasets freely.

## 12. Quota Ledger: Tracking and Enforcing Real Budgets

A **quota ledger** records access or export units granted/consumed within appropriate scopes. It can track by **actor + tenant + purpose + case + time window**, combined with recipient or `reportType` when needed.

An illustrative metadata record:

~~~json
{
  "budgetRef": "BUDGET-DEMO-018",
  "scope": {
    "tenantRef": "TENANT-DEMO",
    "purposeRef": "ORDER_RECONCILIATION",
    "caseRef": "CASE-DEMO-023"
  },
  "windowRef": "APPROVED-REPORT-PERIOD",
  "reservedRows": 400,
  "committedRows": 350,
  "pendingJobs": 1,
  "policyRef": "bulk-access-policy-v3"
}
~~~

Avoid storing raw customer ID lists in every quota record when counters or controlled references suffice. Ledgers remain sensitive metadata requiring separate permissions, retention, and auditing.

### 12.1. Reserve → Commit → Release

Typical sequence:

1. **Reserve** budget before starting work; stops concurrent jobs from claiming the same remaining quota.
2. **Consume** as the worker processes/emits data, tracking actual rows/bytes.
3. **Commit** completed consumption once a valid file is built or data delivered per definition.
4. **Release** unused reservations on failure/cancellation per policy.
5. **Reconcile** discrepancies from crashes or timeouts to prevent locked quotas or double-counting.

In multi-worker systems, reserving and committing need sufficient consistency, such as atomic transactions or appropriate synchronization. Never rely on unsafe cached **read-modify-write** quota updates.

### 12.2. When Files Are Re-Downloaded

A generated file may be downloaded multiple times. Policies must separate **exported dataset size** from **download count/recipients**. Re-counting dataset rows on every download distorts dataset budgets; ignoring re-downloads misses distribution risk. Maintain separate **volume budgets** and **distribution/download budgets** where suitable.

## 13. Approval Workflows for Sensitive Bulk Exports

Never rely on an "Are you sure you want to export?" confirmation dialog; that confirms intent, **not permission and purpose approval**.

A review request can include:

| Attribute | What to verify |
| --- | --- |
| Requester / service | Actor and task, trusted identity |
| Purpose | Why is this dataset needed? |
| Data source/scope | System, tenant, timeframe, record set |
| Labels/categories | Data groups and sensitivity levels |
| Fields/precision | Needed fields and granularity |
| Volume estimate | Rows/bytes/records and caps |
| Recipient | Who receives it and where it will be stored |
| Alternatives | Could dashboards, aggregates, or lower-detail data work? |
| Validity | How long does approval last, and for which exact job? |
| Retention | Until when may files and copies be kept? |
| Approval | Authoritative approver, justification, and policy version |

### 13.1. Separation of Duties

High-impact exports may require approval by the **data owner** and relevant security/privacy or specialized functions per organizational policy. Simpler cases may auto-approve when verified within pre-approved safe bounds.

There is no universal rule requiring two-person approval for every export. What matters is **clear approval authority so requesters cannot self-grant out-of-scope access**.

### 13.2. Binding Approvals to Immutable Scope Manifests

Approvals should reference **job/report/version, row scope, field allowlist, purpose, recipient, and volume bounds**. Avoid generic approvals like "may export customers" that let actors pick different datasets later.

### 13.3. Handling Over-Budget Requests

When requests exceed budgets, options include: shrinking the record set, producing aggregates, splitting **by genuinely approved business scopes**, escalating via authoritative review, or denying. Never permit **chopping one task into many jobs to evade total caps**.

## 14. From Request to File: Stage-by-Stage Controls

~~~mermaid
flowchart TD
    A[Bulk export request] --> B[Authentication and action authorization]
    B --> C[Purpose/recipient + row/field contract]
    C --> D[Estimate and reserve cumulative quota]
    D --> E{Approved or review passes?}
    E -->|No| F[DENY, release quota, audit]
    E -->|Yes| G[Immutable job scope]
    G --> H[Worker revalidates permissions/labels]
    H --> I[Authorized query + streaming projection]
    I --> J[Enforce actual rows/bytes + masking]
    J --> K{Policy/schema/output check}
    K -->|Fail| L[Cleanup artifacts, reconcile quota]
    K -->|Pass| M[Private object with lifecycle]
    M --> N[Download authorization]
    N --> O[Minimal audit and consumption tracking]
    M --> P[Expire/revoke/delete per policy]
~~~

### 14.1. Never Create Raw Files and Filter Afterward

If a worker dumps an entire table to a temp file and later strips sensitive columns for the final output, raw data can still persist on temp disks, error dumps, logs, or backups. Prefer **query-level projection** and stream processing strictly on the permitted field set.

### 14.2. Validating Output

Before marking **READY**, verify:

- Schema and field count match the contract;
- Actual rows/bytes sit within limits;
- Labels/granularity and masking/redaction are accurate;
- No unauthorized hidden sheets, PDF layers, metadata, or extra files;
- Destination and download permissions match approval;
- File is stored privately with a TTL and owner.

### 14.3. Stale Jobs When Permissions Change

Someone's assignment can be revoked between job creation and file publication. Revalidate **before reading sources, before publishing, and upon download** under an approved consistency model. Never treat initial request-time authorization as immutable.

## 15. Bounding Streaming Data APIs

Streaming processes large data without holding all rows in memory, yet **does not reduce data accessed** if the server still streams the whole database.

A safe stream requires:

1. Approved bulk permissions and scope before opening the stream.
2. Cursors/queries enforcing projection and row authorization at source.
3. Tracking actual emitted counts/bytes live.
4. Runtime limits, cancellation, timeouts, and backpressure.
5. Never "fail open" when the quota service errors.
6. Never log individual rows.
7. Rules for handling streams halted after emitting partial data.
8. Audits and quota consumption reflecting actually emitted data within observable bounds.

### 15.1. Mid-Stream Aborts

If a stream sends 1,000 rows and hits a cap, previously sent bytes cannot be "recalled." Designs need **preflight estimates, upper bounds, and streaming checks** to minimize overshoot; upon abort, status and audits must clearly reflect partial delivery.

When intact files are needed, prefer **building into private temp storage, validating, and only then releasing for download**, rather than streaming incomplete, hard-to-govern CSVs directly.

## 16. Export Files: CSV, XLSX, PDF, JSON, and ZIP

A bulk export can leak data beyond visible columns:

| Format | Commonly missed content | Controls |
| --- | --- | --- |
| CSV | Extra columns, delimiters, formula-like values | Allowlists, proper encoding, anti-formula injection |
| XLSX | Hidden sheets, named ranges, comments, formulas, metadata | Build fresh workbooks, inspect all sheets/metadata |
| PDF | Text layers, annotations, embedded files, overlaid black boxes | True redaction and verification of released copies |
| JSON | Nested objects, large arrays, debug fields | Schema projections and nesting limits |
| ZIP | Unrequested extra files, manifests/paths | Inventory contents and total volume |
| Images | Pixels, QR codes, signatures, EXIF GPS, thumbnails | Inspect content and metadata, reduce source files |
| Parquet/data lake | Columns hidden from UI, extra partitions | Schema reviews, permissioned dataset access |
| Database dump | All tables, schemas, system data, histories | Special procedures; never for routine reporting |

### 16.1. CSV Formula Injection

User-entered values may start with characters interpreted by spreadsheet software as formulas. When exporting CSVs, safely encode cells appropriately for target applications; test strings containing control characters or leading whitespace before formula characters. For XLSX, format user values as **text cells** instead of formulas.

This complements minimization: even a single permitted text column can introduce risk.

### 16.2. PDF Redaction Is More Than an Overlay

When using PDFs to send partial records, rectangle overlays can leave text layers or metadata intact. Inspect actual released files: removed content must not exist in text layers, annotations, embedded files, or thumbnails. Originals hold separate permissions and retention.

## 17. Object Storage, Signed URLs, and Download Permissions

Once a worker generates a file, the **download point** must enforce separate authorization.

Typical required conditions:

- File belongs to the approved job and tenant;
- Requester is the owner or valid recipient;
- Approval is neither expired nor revoked;
- Job passed validation;
- Format and dataset still comply with policy;
- Object is unexpired and privately permissioned;
- Download count/frequency complies with policy;
- Audit metadata records neither tokens nor raw contents.

### 17.1. Signed URLs Have Limits

Signed URLs can be forwarded while valid. Short TTLs shrink the access window yet do not prevent recipients from saving files or guarantee revoking all issued URLs without matching mechanisms. For sensitive data, use **download proxies checking identity on every download** or other identity-bound distribution.

### 17.2. Downloaded Files Are No Longer Fully Under Server Control

Even if the backend deletes an object after 30 minutes, copies on recipient machines, mailboxes, or partner systems can persist. Policies must govern **recipients, onward-use obligations, and copy management**, never claiming server deletion makes all copies disappear.

## 18. Scheduled Exports and Service Accounts

Bulk exports are not only user-triggered; many systems run automated jobs:

- Morning reports emailed to distribution lists;
- CSV syncs to partners;
- Data snapshots to warehouses;
- Backup or operational exports;
- Scheduled file deliveries to auditors.

For scheduled jobs, ensure:

1. Each job has an explicit **purpose, recipient, dataset contract, and owner**.
2. Service accounts receive permissions scoped strictly to the report, never shared admin credentials.
3. Schedules run only when genuinely needed; evaluate dashboards/on-demand options.
4. Prior to each run, re-verify recipients, schemas, labels, scope, and policies.
5. Enforce per-job and per-cycle quotas, never unbounded simply because it is a service.
6. Monitor undownloaded files, delivery failures, and departed recipients.
7. Exported assets and backups carry separate lifecycles.
8. When owners or purposes expire, disable jobs and disposition copies per policy.

**A service account "previously granted access" does not prove every new record or new consumer stays within valid scope.**

## 19. Minimizing Privileges in BI, SQL Consoles, and Data Warehouses

Some systems restrict exports in the app while BI or database consoles access the exact same source directly.

| Access path | Risk | Remediation |
| --- | --- | --- |
| BI dashboard "Download underlying data" | Exports raw data instead of aggregates | Expose only approved views/reports; restrict download rights |
| SQL console | Queries whole tables via privileged accounts | Role/warehouse policies, query governance, auditing |
| Data lake object reads | Direct downloads of partition files | Tenant/dataset object permissions, lifecycle |
| Notebooks/ETLs | Easy to write DataFrames to CSV | Service identities, dataset allowlists, egress controls |
| Data warehouse shares | Consumers receive full data copies | Purpose, granularity, recipients, retention |
| Admin tooling | Bypasses app PEPs | Audited privileged access with bounded scope |

If these tools cannot integrate with the same PDP, enforce **equivalent controls at data sources, roles, query layers, network egress, and audits**, paired with reconciliation.

### 19.1. Authorizing Data at Read Points

Row-level security, column privileges, and defined views help bound queries, yet inspect privileged accounts, source-table access, and alternate export paths. Never assume a correct view means every notebook uses that view.

## 20. Protecting Logs, Metrics, Queues, and Temporary Storage

Bulk exports easily leak data into logs when:

- Logging raw SQL parameters;
- Saving request bodies containing sensitive ID lists or filters;
- Printing sample rows on serialization errors;
- Dumping entire DataFrames in exceptions;
- Logging provider responses or file previews;
- Putting raw rows into queues/retries/DLQs;
- Attaching production CSVs to tickets for debugging.

### 20.1. Sample Audit Metadata

~~~json
{
  "event": "bulk_export.request_reviewed",
  "requestRef": "BULK-DEMO-041",
  "actorRole": "reconciliation_operator",
  "purposeRef": "CASE_RECONCILIATION",
  "caseRef": "CASE-DEMO-023",
  "reportType": "ASSIGNED_ORDER_RECONCILIATION",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "VOLUME_EXCEEDS_APPROVED_BUDGET",
  "policyRef": "bulk-access-policy-v3"
}
~~~

Never log phone numbers, addresses, or CSV rows. **`caseRef`/`jobRef` can also link to personal records**, so audits require separate retention, access control, and purposes.

### 20.2. Metrics Need No Individual Customer IDs

Instead of metric labels with per-record emails or order IDs, track:

- Report types and sensitivity categories;
- Row/byte counts by permitted group;
- Approved, denied, and review-routed request/job totals;
- Quota breaches, aborted jobs, orphan files;
- Field-allowlist validation results;
- File cleanup status and revocation lag.

Keep operational granularity sufficient without building a secondary table listing every exported individual just to plot charts.

## 21. Retention of Exports and Copies

Bulk access limits who receives data. **Storage minimization** determines how long files and copies are kept.

| Copy | Policies to check |
| --- | --- |
| Worker temporary objects | Cleanup after success/failure, retries, crashes |
| Published files in object storage | TTL, owner, revocation, download rights |
| CDN/caches | `Cache-Control` and blocking revoked versions |
| Email attachments | Recipients and storage rules per procedure |
| Client-machine downloads | Guidance, permissions, and revocation limits |
| Data warehouse copies | Purpose, dataset scope, separate retention |
| Logs/traces | No raw payloads, audit retention schedules |
| Queues/DLQs | Avoid retaining raw rows beyond need; cleanup |
| Backups and object versions | Lifecycles and post-restore expired-data checks |
| Test/CI artifacts | Synthetic data, short task-bound cleanup schedules |
| External recipient copies | Onward processing terms and reconciliation capability |

### 21.1. Do Not Copy Source Retention

A source store required to retain documents under valid obligations **does not permit emailed CSVs to share the same retention duration**. Conversely, never delete mandatory records simply because a downloaded file's TTL expired. Retention must follow **copy type and purpose**.

### 21.2. Deletion and Restore

When export files expire, process primary objects, temps, caches, indexes, managed copies, and exceptions. For immutable backups, individual objects may not be immediately deletable; govern backup lifecycles and **prevent expired files from being re-served after restores**.

## 22. Policy-as-Code: Context-Aware Bulk Export Restriction

Pseudo-YAML example illustrating principles, **not a directly executable engine config**:

~~~yaml
policy_id: bulk_export_access_minimization
version: 3
taxonomy_ref: company-classification-v2
actions:
  - bulk_read
  - export_aggregate
  - export_detail
  - share_external
default:
  unknown_label: needs_review
  missing_purpose: deny_new_export
  unapproved_recipient: deny
  missing_assignment: deny
  stale_authorization: revalidate
report_contracts:
  ASSIGNED_ORDER_RECONCILIATION:
    purpose: case_reconciliation
    authorized_roles:
      - assigned_reconciliation_operator
    row_scope:
      tenant: trusted_identity
      case: trusted_workflow
    allowed_fields:
      - order_ref
      - status
      - approved_amount
      - updated_at
    forbid_fields:
      - recipient_phone
      - delivery_address
      - free_text_note
    budget_ref: reviewed_case_budget
    requires_recipient_approval: true
    lifecycle_ref: short_lived_case_export
  REGION_DELIVERY_AGGREGATE:
    purpose: approved_delivery_reporting
    authorized_roles:
      - operations_analyst
    allowed_fields:
      - region_code
      - report_period
      - total_count
      - late_count
    require_small_group_risk_review: true
    budget_ref: aggregated_reporting_budget
    lifecycle_ref: aggregate_report_lifecycle
controls:
  volume:
    enforce_request_limit: true
    enforce_cumulative_budget: true
    enforce_streaming_actual_usage: true
    reserve_budget_atomically: true
  distribution:
    reauthorize_download: true
    limit_download_window: true
  evidence:
    log_metadata_only: true
    preserve_approval_and_policy_version: true
  fail_handling:
    never_publish_partial_sensitive_export: true
    clean_temp_files: true
    reconcile_budget_reservations: true
~~~

Separate **request limits** from **cumulative budgets**. Real thresholds (rows, bytes, periods) must come from approved business policies rather than lesson defaults. If tasks legitimately exceed thresholds, route to review rather than forcing users to split jobs to evade quotas.

## 23. Pseudocode: Creating Exports with Quotas and Immutable Scope

~~~text
function requestBulkExport(actorToken, reportType, requestedFilters, recipientRef):
    actor = authenticateFromTrustedIdentity(actorToken)
    report = loadApprovedReportContract(reportType)

    if actor is invalid or report is missing:
        return safeDeny()

    purpose = resolveApprovedPurposeFromWorkflow(actor, report)
    recipient = resolveApprovedRecipient(recipientRef, purpose)
    scope = deriveAuthorizedScope(actor, report, requestedFilters)
    labels = loadApprovedLabels(report.sources, report.schemaVersion)

    policy = evaluateBulkPolicy(
        actor, "export_detail", purpose, recipient, scope, labels
    )

    if policy is DENY or policy is INDETERMINATE:
        auditMetadataOnly(actor, reportType, policy)
        return safeDeny()

    if policy is REVIEW_REQUIRED:
        return createApprovalRequestWithoutRawData(actor, report, scope)

    estimate = estimateRowsAndBytes(scope, report.allowedFields)

    reservation = quotaLedger.reserveAtomically(
        actor, purpose, scope.caseRef, recipient, estimate, policy
    )
    if reservation is rejected:
        return safeBudgetExceededResponse()

    return createJobWithImmutableScopeAndReservation(
        actor, report, scope, recipient, purpose, reservation
    )

function executeBulkExport(jobRef):
    job = loadAuthorizedJob(jobRef)

    try:
        revalidateActorPurposeLabelsAndRecipient(job)
        fields = intersect(
            job.reportAllowedFields,
            job.approvedRecipientFields,
            fieldsNecessaryFor(job.purpose)
        )

        stream = queryAuthorizedRows(job.immutableScope, fields)

        for row in stream:
            enforceActualRowByteAndSensitivityLimits(job, row)
            writeApprovedProjectionToPrivateTempFile(job, row)
            quotaLedger.recordActualUsage(job, row)

        validateFinalFileSchemaContentAndMetadata(job)
        revalidatePermissionBeforePublish(job)
        publishPrivateFileWithLifecycle(job)
        quotaLedger.commit(job.reservation)
        markReadyWithMetadataOnly(job)

    catch error:
        quarantineOrDeleteUnpublishedArtifacts(job)
        quotaLedger.reconcileFailedJob(job.reservation)
        auditErrorCategoryWithoutRawRows(job, error)
        return SAFE_FAILURE

    finally:
        cleanTransientFilesAndBuffers(job)

function downloadJob(actor, jobRef):
    authenticateActor(actor)
    validateRecipientAndCurrentPolicy(actor, jobRef)
    validateJobReadyNotExpiredOrRevoked(jobRef)
    enforceDownloadBudgetAndAudit(actor, jobRef)
    return controlledDownload(jobRef)

# Design pseudocode: requires transactional quota implementation,
# crash cleanup, concurrency, timeouts, streaming,
# policy consistency, and real-environment testing.
~~~

### 23.1. A Note on Committing Quotas

If a file is released externally and the worker crashes prior to commit, the system may **under-count** exposed volume. If committed too early without release on failure, quotas get locked. Choose exact boundaries for **reserved/consumed/published/downloaded** alongside consistent reconciliation, documenting measurement scope.

### 23.2. Do Not Turn the Quota Service into a Fail-Open Point

When the quota ledger is unreachable, never emit sensitive files unboundedly. Define approved fallback modes matched to risk and criticality, while avoiding blocking legitimate emergency workflows per procedure.

## 24. Detecting Anomalous Bulk Exports

Detection can combine **access events** with **authorized context**.

| Signal | What it may indicate | Why insufficient to conclude |
| --- | --- | --- |
| Many sequential pages | Scraping entire dataset via API | Could be legitimate work |
| Sudden spike in bytes/rows | Unusually large export | End-of-period reporting can be valid |
| Querying many regions/tenants | Unusual coverage jump | An authorized multi-tenant service |
| Many closely timed jobs | Splitting to evade limits | Could also be valid retries |
| Multiple actors targeting same recipient | Coordinated extraction | Multiple teams sharing a task |
| Repeated file downloads | Distributing to many copies | Testing or failed downloads may retry |
| Off-duty exports | Anomalous timing | On-call shifts or scheduled jobs |
| Rising raw sensitive field exports | Scope expansion | Could be an authorized decision |
| Disabling/altering loggers/PEPs | Control bypass risk | Check deployment schedules |
| New permissions followed by large export | Abuse risk or misconfiguration | Could be an approved migration |

**Detection does not replace authorization.** Never merely fire alerts after millions of records leave. Enforce **blocking controls at export points**, combined with detection, review, and incident response.

### 24.1. Responding to Anomalies

Responses depend on risk: require re-authentication, pause jobs, narrow scope, escalate reviews, bound recipients, revoke active download rights, or open authorized investigations. Never arbitrarily delete source records in response to anomalous exports.

## 25. End-to-End Testing and Bypass Scenarios

| Test case | Expected result |
| --- | --- |
| User holds `read_one` without `bulk_read` | Cannot harvest bulk data solely by paging lists |
| User authorized in tenant A | Cannot export tenant B records by altering filters |
| API caps 100 rows/request | Cumulative budget catches 200 requests for the same task |
| Two concurrent jobs claim final quota | Atomic reservation prevents exceeding caps |
| Job estimates 500 rows yet hits 5,000 | Actual streaming limit halts without publishing offending file |
| GraphQL nested query returns many nodes | Field-level/complexity/budget checks enforced |
| New column added to source | Export does not auto-emit out-of-allowlist fields |
| Field sensitivity rises Internal → Restricted | Unpublished jobs get revalidated |
| Worker runs after actor loses assignment | Does not build or publish out-of-scope file |
| Aggregate report contains tiny groups | Triggers risk review, not assumed anonymous |
| CSV holds formula-like strings | Content verified safe in target apps |
| XLSX has hidden sheets/metadata | Result file holds no out-of-contract content |
| PDF masked by overlay | Released copy verified clean in text layer/metadata |
| User B guesses user A's `jobRef` | Download PEP denies |
| Forwarded signed URL | Does not expand access beyond approved distribution model |
| Retry creates two files | Idempotency and cleanup prevent orphans |
| Worker crashes mid-build | Raw temp files never left public or lingering forever |
| Queues or error logs | Contain no raw rows or excess personal info |
| Scheduled job with departed recipient | Does not auto-send files to unauthorized people |
| Backup restore | Expired/revoked exports never re-served |
| QA needs export tests | Uses synthetic data, never copies production |
| Authorized actor runs approved large export | Workflow succeeds within right scope and retention |

### 25.1. Given–When–Then for Quotas and Permissions

~~~text
Given:
  - actor is authorized only for orders in tenant A
  - reportType allows only status, amount, and updatedAt
  - policy enforces a cumulative per-case budget
When:
  - actor calls export API and tries widening scope/fields
Then:
  - server pulls tenant and assignment from trusted sources
  - reads only contract-approved fields and rows
  - keeps phone/address out of temps, files, logs, and events
  - budget counts both pending and completed jobs

Given:
  - actor calls GET /orders?page=... repeatedly
  - each page holds 100 results all under one task
When:
  - cumulative access exceeds approved bounds
Then:
  - system enforces cumulative limit/review policy
  - does not rely solely on page size and per-minute rate limits
  - audit logs metadata and reason code without raw rows

Given:
  - job was approved before actor lost assignment
When:
  - worker is about to publish file or actor requests download
Then:
  - permissions/purpose/recipient are re-evaluated per policy
  - file is withheld if conditions no longer hold
  - temp artifacts and quota are reconciled

Given:
  - a job exceeds actual output limit while streaming
When:
  - worker receives an over-limit row
Then:
  - job halts in a safe failure state
  - invalid file is never marked READY
  - logs and DLQs contain no raw rows
~~~

Tests must traverse **API → PDP/PEP → quota ledger → worker → storage → download**, covering race conditions, retries, network failures, multi-process runs, and policy changes. Unit-testing a quota comparison function alone does not prove the system stops bulk extraction.

## 26. Practical Example: Exporting Orders from a Delivery Platform

A system has a data table:

~~~text
orders(
  order_ref,
  tenant_id,
  customer_ref,
  recipient_name,
  recipient_phone,
  delivery_address,
  region_code,
  status,
  amount,
  free_text_note,
  created_at,
  updated_at
)
~~~

Every support agent may view assigned orders. The app has **`GET /orders`** returning 100-row pages and an **Export CSV** button. The service accepts a `tenantId` parameter, queries with `SELECT *`, and a job emails the file.

Current state:

1. Support role reads all orders of any chosen `tenantId` without assignment checks.
2. Endpoint caps 100 rows/request, yet hundreds of pages can be fetched.
3. Export button is merely hidden in the UI; `POST /exports` lacks separate export authorization.
4. Clients can select any column in the request.
5. Jobs cap at 5,000 rows without weekly/case cumulative budgets.
6. Quotas update after completion, letting parallel jobs overshoot limits.
7. CSVs carry names, phones, addresses, and free text despite the purpose being status reconciliation.
8. Files auto-email to a large group inbox and persist indefinitely.
9. Error logger dumps initial rows on serialization failures.
10. QA grabs production files to test XLSX imports; backups retain expired exports.

Owner-confirmed purposes:

- **Reconcile disputed orders**, scoped to assigned case lists.
- **View regional late-delivery rates** in aggregated form.
- Supply exact documents for separately verified individual requests via matching approval workflows.

### 26.1. Classifying Issues

| Deviation | Vulnerability | Control |
| --- | --- | --- |
| Support reads all tenant orders | Missing row authorization | Verify case assignment and tenant |
| Fetches all API pages | Missing cumulative access control | Budgets per actor/case/time + detection |
| Only hides export button | Missing backend PEP | Separate export action at API/worker |
| Client picks fields freely | Missing field allowlist | Server-side report contracts |
| 5,000 rows/job yet unlimited jobs | Local-only cap | Cumulative quota per job/actor/case |
| Quota updated post-run | Race condition | Atomic reservation and commit/reconcile |
| CSV carries raw contacts | Wrong data minimization | Purpose-based projection/aggregation |
| Group email and eternal storage | Wrong recipient/lifecycle | Approved recipients, expiring downloads |
| Logger writes raw rows | Observability leak | Metadata-only logs, handle emitted logs |
| QA copies production | Nonproduction risk | Synthetic fixtures, protect test data |
| Backups keep expired files | Retention drift | Lifecycle and post-restore checks |

### 26.2. Two Appropriate Processing Flows

**Flow A — Regional Late-Delivery Report**

- Consumer receives **`region_code`, `reporting_period`, `order_count`, `late_count`**.
- Compute metrics within approved scope, evaluating tiny groups where needed.
- Prefer dashboards; export aggregates only when files are genuinely needed.
- Transmit no names, contact numbers, detailed addresses, or order notes.

**Flow B — Assigned Case Reconciliation**

- Row set derives from server-verified **`caseRef`**, never arbitrary `tenantId`.
- Fields include only **`order_ref`, `status`, `approved_amount`, `updated_at`** per task.
- Actor requires **`export_detail`** action, case permissions, and valid budget.
- If original documents are needed, file a separate request reviewing labels and storage terms.
- Files have clear lifecycles, recipients, audits, and download authorization.

### 26.3. Example Export Contract

~~~json
{
  "reportType": "ASSIGNED_ORDER_RECONCILIATION",
  "caseRef": "CASE-DEMO-023",
  "format": "CSV",
  "requestedPeriodRef": "PERIOD-DEMO-01",
  "recipientRef": "ASSIGNED-TEAM-DEMO"
}
~~~

Server verifies **`caseRef`, purpose, and recipient**; never accepts arbitrary `fields` lists from requests. If clients request beyond budget, return review status or require narrower scope rather than letting users split into multiple jobs to bypass quotas.

### 26.4. Transformation Roadmap

1. Inventory all bulk paths: paginated APIs, CSV, BI, batch, scheduled jobs, email, database consoles.
2. Document dataset labels/categories, purposes, and current recipients.
3. Define **`read_record`, `bulk_read`, `export_aggregate`, `export_detail`, `export_raw_sensitive`** actions.
4. Bind row scope on the server by tenant and case assignment.
5. Build field allowlists per `reportType`, eliminating `SELECT *` and generic serializers.
6. Build quota ledger with reservations per actor/case/purpose, not solely per job.
7. Add reviews for over-threshold exports or requests needing raw sensitive fields.
8. Build workers that revalidate policies before reading/publishing and cap actual volumes.
9. Publish files privately with permissioned, short-lived downloads.
10. Fix loggers, DLQs, temp cleanup, and orphan-file audits.
11. Use synthetic datasets for tests and reconcile historical/backup data per policy.
12. Test pagination, multi-job races, cross-tenant, revoked access, hidden file data, retries, restores.
13. Measure reduction in **actual accessed data and copy counts**, not just fewer Download clicks.

### 26.5. Acceptance Criteria

- Actors cannot access/export records outside their exact task.
- Quotas enforce per-request, per-job, and cumulative per-case/time-unit caps.
- Workers never pick up extra fields due to source schema changes.
- Files contain no raw data outside approved purposes.
- Over-limit or unauthorized jobs publish no files.
- Download endpoints deny invalid actors/recipients.
- Logs, traces, queues, and unmanaged temp artifacts hold no raw rows.
- Retention/deletion has owners and handles copies across sources and recipients.
- Valid bulk tasks proceed through clearly approved and monitored workflows.
- Evidence records policy versions, granted/consumed amounts, scope, recipients, and test results—never copying real customer data into tickets.

### 26.6. Self-Check Questions

1. Why does single-record view permission not equal bulk export permission?
2. How can 100-row pagination be abused to harvest an entire dataset?
3. What distinguishes a per-request quota from a cumulative budget?
4. Why reserve quotas before jobs run and reconcile after failures?
5. When an actor's permissions are revoked mid-job, at which points must checks re-run?
6. When can an aggregate report still carry re-identification risk?
7. Why can an expired signed URL not recall already-downloaded files?
8. What differs between total emitted rows and download counts?
9. How do you control bulk exports via BI/DB consoles if the app hides export buttons?
10. Why does testing the final output file matter more than testing a UI hidden column?
11. When does a valid bulk export require a separate approval workflow?
12. After restoring a backup, what must be done so expired files are not re-served?

## 27. Implementation Checklist

- **Identity:** Actors/services authenticated from trusted sources.
- **Purpose:** Specific purpose and bulk need verified by owners.
- **Actions:** Bulk/export/share privileges separated from single reads.
- **Labels:** Evaluated categories, classifications, lineage, and conflict states.
- **Row scope:** Tenant, record relationships, cases, and reporting periods bound on server.
- **Fields:** Explicit report contract allowlists, no `SELECT *`.
- **Precision:** Considered aggregates, coarsening, masking, or status-only outputs.
- **Quota:** Per-request, cumulative, concurrent jobs, windows, cases, and recipients where needed.
- **Atomicity:** Reservation/commit/release and reconciliation on crashes/retries.
- **Approvals:** Authoritative workflows for over-threshold or sensitive exports.
- **Worker:** Revalidates permissions, policy version, labels, and recipients before publishing.
- **Streaming:** Actual rows/bytes checked during output generation.
- **Output:** Final files contain no extra columns, sheets, layers, metadata, or objects.
- **Storage:** Temp and result files private with lifecycles and cleanup across failure paths.
- **Download:** Downloader, `jobRef`, state, expiry, and authorization verified.
- **Monitoring:** Signals track multi-page/multi-job accumulation, not just rate limits.
- **Observability:** Never log raw rows or personal ID lists unnecessarily.
- **Nonproduction:** Use synthetic data instead of production snapshots.
- **Retention:** Caches, backups, DLQs, exported files, and partners have separate lifecycles.
- **Testing:** Covers bypasses, cross-tenant, concurrency, retries, revocations, restores.
- **Evidence:** Scope measured, policy versions, reasons, decisions, and re-verification outcomes.

## 28. Summary

**Bulk export restriction** extends minimization from **a single view** to **the total volume of data an actor or service can collect and take outside within a task**. Strong controls do not merely cap page sizes or hide Download buttons; they govern **separate bulk permissions, row/field scope, purpose, recipients, cumulative quotas, approvals, actual output caps, and the full lifecycle of files/copies**.

A reliable process follows: **assess need → prefer lower-data reports → authorize by label and task → bind scope → reserve budget → worker revalidates → export exact projections and bounds → verify output → permissioned distribution → audit metadata, clean files, and verify retention/deletion**.

The objective is not banning all large exports, but ensuring **every bulk export is legitimate, goes to the right recipient, carries the right data volume, lasts the right duration, and has verifiable control evidence**, while preventing out-of-purpose data harvesting via pagination, multiple jobs, bypass paths, or forgotten copies.
