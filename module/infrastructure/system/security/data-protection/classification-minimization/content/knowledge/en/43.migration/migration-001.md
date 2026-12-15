# Legacy data discovery: inventorying legacy system data before migration and modernization

## Learning objectives

After the **Legacy data discovery** lesson, learners can:

1. Define discovery for legacy data, distinguishing **finding assets**, **identifying content and semantics**, **verifying owner/purpose**, **classifying**, **tracing lineage**, and **deciding to migrate/retain/delete**.
2. Build a **discovery scope independent of existing catalogs** for legacy databases, file shares, batch systems, message brokers, application data, reports, logs, backups, exports, test clones, and SaaS.
3. Design a **metadata-first** workflow and authorized content inspection that avoids leaking raw personal data/secrets when scanning or building an inventory.
4. Identify **shadow datasets, orphaned owners, undocumented fields, embedded PII, hidden copies, schema drift, legacy encodings, data quality issues**, and discrepancies between expected and actual systems.
5. Link discovered assets to **classification, processing purpose, minimization, lawful review, access policy, retention, deletion, legal hold, source-to-target lineage, and migration plan**.
6. Establish **evidence states** such as DISCOVERED, PARTIALLY_INSPECTED, CLASSIFICATION_PENDING, OWNER_UNKNOWN, APPROVED_FOR_MIGRATION, EXCLUDED_WITH_AUTHORITY, and UNVERIFIED.
7. Establish **risk-based priorities, sampling strategies, access controls, CI/change gates, runbooks, rollback/reconciliation, and post-cutover validation** for migration.
8. Design and test a **migration decision matrix** to avoid unsubstantiated "copy everything to be sure nothing is lost" or "delete all legacy data".
9. Use **Mermaid, SQL, YAML, Java/Spring Boot-style pseudocode, Gherkin, synthetic test matrices, and metrics** to model a verifiable discovery pipeline.
10. Report results honestly: **actual scope scanned, denominator, unreachable sources, data versions, unclassified data, and verification limits**.

> **Core principle:** You cannot protect, minimize, or migrate in a controlled manner data that the organization does not know exists. However, discovering legacy data **does not automatically grant permission to read, export, copy, or reuse** all of that data.

This lesson belongs to the **Migration** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, covering: designing data classification/minimization policies from inventory, sensitivity labeling, defining purpose and sharing scope; applying masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the full lifecycle.

**Limitations:** Example architectures, permissions, labels, SQL, pseudocode, and retention periods are built for learning. Decisions on privacy/lawful processing/retention, conditions for reading legacy systems, destruction procedures, and audit requirements must rely on actual policy, law, contracts, risk owners, and backend capabilities. Do not run unauthorized discovery or use production credentials just to create a benchmark.

## 1. What is legacy data discovery?

**Legacy data discovery** is the process of identifying, recording, and understanding data assets that exist in legacy systems, before and during migration/modernization, in order to know **what exists, where it is, why it exists, who is authorized to process it, what its sensitivity level is, where copies reside, and what must be done with them**.

### 1.1. "Legacy" does not necessarily mean "very old technology"

A database on a modern OS whose application is no longer maintained, has no data owner, and no longer has a clear business purpose is also a legacy source worth attention. Conversely, a mainframe system still running critical operations may be governed very tightly.

### 1.2. Discovery is an input, not migration itself

A scan discovering a `customer_archive` table does not mean it should be copied to a cloud data lake. It is necessary to verify purpose, classification, valid retention, legal hold, recipient, data quality, and an **authorized decision**.

### 1.3. "Data source discovered" does not prove all fields were seen

A connector may list databases but lack permissions to view a schema; a file share crawler sees filenames but cannot read nested archives; a provider does not expose backups. The result is **partial visibility**, not complete discovery.

### 1.4. There are two simultaneous goals

- **Migration completeness:** Do not omit data truly needed for business continuity and obligations.
- **Privacy/data minimization:** Do not transfer data that is no longer needed, lacks a valid purpose, or exceeds the permitted scope.

The two goals can conflict if "copy-all" is chosen. Decision records must be established per asset/copy rather than forcing a single strategy onto everything.

### 1.5. Semantics matter more than filenames

A field named `extraInfo` may contain free-text PII; a column `customerId` may be an opaque key or a linkable identity; a table `temp_2020` may still be a required source for the audit system. Do not draw conclusions solely from schema/path names.

### 1.6. Expected outputs

Discovery should produce **inventory, evidence, classification candidates, ownership gaps, purpose/retention review queue, copy graph, risk findings, and migration disposition proposals**. It should not produce a single centralized CSV file containing raw data from every system.

## 2. Distinguishing discovery, classification, profiling, migration, and deletion

| Activity | Central question | Primary output | What cannot be self-concluded |
|---|---|---|---|
| Asset discovery | Where is the data? | Source, asset, schema refs | Whether copying is authorized |
| Field discovery | What fields exist? | Field path/type/version | Whether a field is safe |
| Data profiling | Types/distributions/quality? | Counts, null rates, format observations | Whether it may be used for a new purpose |
| Classification | Sensitivity level/data category? | Approved label/candidate | Whether it may be shared with anyone |
| Lineage | Where does data flow from and to? | Source→transform→copy graph | That every copy has been observed |
| Purpose review | Why process it? | Approved activity/necessity | Whether everything must be migrated |
| Migration planning | Target and transfer method? | Include/exclude/transform | That full data quality exists |
| Migration execution | Transfer data within scope? | Run, counts, hashes, errors | That old copies have been deleted |
| Deletion/retirement | Decommission/delete per policy? | Per-target outcomes/evidence | Physical erase across every backend |
| Cutover verification | New app accurate and old restricted? | Positive/negative tests | That third-party offline copies are clean |

### 2.1. Discovery does not grant a new processing purpose

A crawler permitted to read metadata to build an inventory does not mean a data scientist is allowed to use the discovered dataset to train a model.

### 2.2. Classification candidates differ from approved labels

A regex finding a phone-like value is only a signal. Data owner/steward and authoritative policy confirm the label, especially with legacy free text and business identifiers that cause false positives.

### 2.3. Profiling must have bounds

Counting row counts, distinct formats, or missing ratios may be sufficient. Do not download entire real customer rows to a notebook just to inspect data types if an in-source solution exists.

### 2.4. Disposition must have authority

KEEP_IN_PLACE, MIGRATE_MINIMIZED, TRANSFORM_THEN_MIGRATE, ARCHIVE_RESTRICTED, DELETE_PER_POLICY, INVESTIGATE, or LEGAL_HOLD all require case-specific business/legal/lifecycle review.

### 2.5. Conclusions lacking sufficient evidence

"This source no longer has traffic" does not prove retention obligations have ended; "file not seen in API" does not prove it does not exist on tape or an old share.

## 3. Why is legacy discovery difficult?

### 3.1. Outdated documentation diverges from reality

Architecture diagrams may not have been updated for years; job schedulers and reports export data daily yet are absent from the catalog.

### 3.2. Different sources have different administrative authorities

DBAs hold databases, sysadmins hold file shares, application owners hold source code, backup teams hold tapes, support holds ticket exports, and vendors hold SaaS copies. Privacy governance requires coordination rather than using one shared admin credential across all sources.

### 3.3. Data has undergone multiple transformations

ETL renames fields, adds derived columns, hashes/encodes, or merges multiple sources; original labels may be lost. Do not default to assuming data is anonymous just because full names are no longer present.

### 3.4. Legacy formats lack rich semantic metadata

Fixed-width records, EBCDIC, COBOL copybooks, XML with legacy namespaces, DBF, headerless CSVs, scanned PDFs, or zip/tar archives may require custom parsers. The fact that a modern scanner cannot read them does not mean data does not exist.

### 3.5. Duplicate data and non-uniform copies

Archive copies, weekly backups, old SFTP exports, and analyst laptops may hold the same subject but from different points in time or transformations. Each copy has its own audience, retention, and technical removal capability.

### 3.6. Legacy systems are easily impacted by heavy scanning

Full-table scans on a legacy OLTP database can cause locks and I/O spikes, impacting billing or payroll. Metadata-first, approved read windows, and bounded queries are availability requirements alongside privacy.

## 4. Inventory scope: do not overlook hidden systems

### 4.1. Source categories

| Category | Examples | Discovery risks |
|---|---|---|
| Relational DB | SQL Server, Oracle, PostgreSQL, MySQL, DB2 | Unregistered schemas/columns, RLS/permissions |
| Mainframe/batch | COBOL datasets, JCL, VSAM/fixed files | Encoding/layout, unavailable experts |
| NoSQL | Document collections, key-value, wide column | Nested/dynamic fields |
| Enterprise file shares | SMB/NFS directories, departmental drives | Orphaned owners, duplicate exports |
| Object storage | Buckets, archive tiers, versioned objects | Version/replica/tags mismatch |
| ETL/report | Scheduled CSV/Excel/PDF, data marts | Hidden recipients and old fieldsets |
| Messaging | Queue, topic, DLQ, CDC replay, event archive | Before-images and history retention |
| Email/support | Shared mailboxes, CRM attachments, ticket logs | Free-text PII, unstructured copies |
| Logs/APM | App logs, error payloads, traces | Unexpected raw secrets/headers |
| Backups/DR | Snapshots, tape, PITR/WAL, replicas | Restore/replay scope and deletion |
| Search/AI | Search index, vector store, embeddings, prompts | Derived linkability and ACL |
| Test/dev/staging | Prod clones, CI artifacts, screenshots | Mock-labeled sources with real raw data |
| SaaS/third party | CRM, messaging, analytics, partner SFTP | Limited inventory API, contractual terms |
| Endpoints/offline | Laptops, USB, local exports | Not centrally visible |
| Shadow IT | Unapproved spreadsheet/app integration | Unknown owner/purpose |

### 4.2. Scope both retired and planned-retired systems

A server marked DECOMMISSIONED in the CMDB may still run a backup job or retain offline disks. Do not skip solely based on status without reconciling asset evidence.

### 4.3. Different asset representations

A dataset may appear as a DB table, file export, index, aggregate, cached object, log event, and tape backup. Discovery needs **identity, version, and relation** across representations.

### 4.4. Places that cannot be inspected directly

Provider-managed internal logs/backups or offline devices may lack an API. Record ATTESTED/UNKNOWN and the owner; do not pretend they were scanned.

### 4.5. Do not expand scope without authority

Inventorying another party's shared systems must only occur under approved permissions and purpose. If an out-of-scope source is found, record a safe locator/owner and request authorization; do not access it deeply on your own.

### 4.6. Independent denominator

Compare the catalog against the CMDB, cloud inventory, scheduled jobs, route definitions, account/project inventory, bucket/topic listings, and vendor contract register within the **permitted scope** to detect missing assets.

## 5. Preflight: defining authority, scope, and scan limits

### 5.1. Do not scan first and ask approval later

Before accessing legacy data, ensure you have:
- Business migration purpose and accountable owner.
- Systems/accounts/regions/tenants in-scope.
- Allowed metadata sources and content inspection bounds.
- Data classification sensitivity and special handling.
- Read-only service identity, permission validity, and expiry.
- Change ticket, maintenance window/load budget.
- Legal/privacy checks when needed, including holds and restricted categories.
- Retention for scan findings/temp files and evidence.
- Incident escalation if secrets or unexpected sensitive data are encountered.
- Access revocation and cleanup after the scan.

### 5.2. Scope matrix

~~~text
Source system: LEGACY_ORDERS_DB
Environment: APPROVED_ISOLATED_READ_REPLICA
Allowed: schema, table list, row count estimates, approved sampled columns
Prohibited: raw full-table export, broad email attachments, debug credential dump
Actor: DISCOVERY_SERVICE_PRINCIPAL
Purpose: LEGACY_DATA_INVENTORY_AND_MIGRATION_ASSESSMENT
Time: AUTHORIZED_SCAN_WINDOW
Output: metadata-only registry and scoped findings
Evidence: safe references, no raw customer rows
~~~

### 5.3. Separating rights between discovery and migration

A scanner may only hold `READ_METADATA`, a reviewer may view protected samples, a migration workload holds scoped `EXTRACT`, and a rollback operator has `RESTORE` inside an enclave. Do not grant `READ_ALL`/`EXPORT_ALL` to every role.

### 5.4. Performance impact is also a risk

Estimate read costs, indexes, table locks, network volume, archive retrieval charges, and SLAs. For critical systems, run a small dry run and scale gradually within the approved budget.

### 5.5. When encountering an UNKNOWN source

Do not initiate a content scan automatically. Record the asset locator, owner-finding, suspected classification, and restriction status; handle via the triage workflow.

### 5.6. Preflight evidence

Store `approvalRef`, `scanPolicyVersion`, `connectorId`, allowed scopes, window, operator/`workloadRef`, policy exceptions, and next review. Do not store passwords/API keys in approval documents.

## 6. Metadata-first principle and progressive inspection

### 6.1. Observation levels from minimal to detailed

~~~mermaid
flowchart TD
    A["Authorized asset inventory"] --> B["Metadata: owner, schema, path, size, retention"]
    B --> C["Lineage, ETL, access and purpose mapping"]
    C --> D{"Enough for a preliminary decision?"}
    D -- "Yes" --> F["Classify/route for review with metadata evidence"]
    D -- "No" --> E["Approved bounded sampling at source"]
    E --> G["Protected semantic/content review"]
    G --> F
    F --> H["Approved migration disposition and controls"]
~~~

### 6.2. Metadata is often enough for many tasks

Table schemas, column types, table comments, object tags, ACLs, file MIME/type, `createdAt`, job schedules, source owners, and lineage can identify owner/purpose/retention gaps without reading row values.

### 6.3. Bounded sampling when truly necessary

If a `textBlob` field might contain special-category data, source-side sampling must enforce row/byte/time limits, verified purpose, and safe handling. Do not send full raw values into a general ticket.

### 6.4. Scan output also carries sensitivity

Table names like `payroll_redundancy_2023`, project codenames, paths containing user names, and metadata about third parties may be confidential. Apply access controls to the inventory dashboard and retention to scan results.

### 6.5. Do not infer a clean sample means the whole dataset is clean

If 100 sampled rows contain no PII, that does not prove a million-row table has no rare sensitive notes. Record method, sample size, source versions, and uncertainty.

### 6.6. Do not arbitrarily use external LLMs

Sending legacy raw data to a model API to "find PII" may constitute a new transfer. If an AI classifier is needed, evaluate the provider, purpose, logging/training terms, and input minimization beforehand.

## 7. Asset identity and standardizing discovered records

### 7.1. An asset must have a stable identifier

Filenames/paths can change, schemas can be renamed, and object versions can differ. Design `assetRef`/`fieldRef`/`sourceRef`, protected original locators, and aliases/lineage to avoid double counting.

### 7.2. Illustrative metadata schema

~~~json
{
  "assetRef": "DEMO_LEGACY_ORDER_ARCHIVE",
  "sourceRef": "DEMO_LEGACY_DB",
  "assetType": "RELATIONAL_TABLE",
  "environment": "LEGACY_PRODUCTION",
  "schemaVersion": "SCHEMA_V2",
  "ownerRef": "OWNER_REVIEW_PENDING",
  "classificationState": "UNKNOWN",
  "purposeState": "REVIEW_REQUIRED",
  "retentionPolicyRef": null,
  "lastDiscoveredAt": "2026-01-01T00:00:00Z",
  "connectorState": "METADATA_ONLY",
  "rawValuesIncluded": false
}
~~~

References and timestamp are synthetic.

### 7.3. Do not choose a raw subject ID as the inventory key

Asset identifiers should be opaque and must not embed emails, government IDs, customer names, or tokens in IDs or metric labels.

### 7.4. Multiple locators can exist for the same asset

An old filesystem mount, an object storage URI, a database view, or a read replica can point to the same data. The metadata registry should capture relationships: `SAME_CONTENT_CANDIDATE`, `DERIVED_FROM`, `BACKUP_OF`, `REPLICA_OF`, `TRANSFORMED_FROM`.

### 7.5. Deduplication does not mean deleting copies

Two files with the same hash may belong to different owners/holds. Verify semantics/authority before making a retention/migration decision.

### 7.6. Temporal identity

Record `discoveredAt`/`lastSeenAt`, `schemaVersion`, and source system snapshot time. A source that changes between scan and migration requires revalidation; do not treat an old catalog snapshot as permanent truth.

## 8. Asset owner and business context recovery

### 8.1. Orphaned assets are often the bottleneck

A share folder `ten_year_archive` with no remaining owner, an ETL job running under the service account of someone who left, or a file on disk whose purpose no one remembers. Do not assign PUBLIC or "not needed" based on the name alone.

### 8.2. Sources for finding an owner

- CMDB and application service registry.
- Approved deployment/config ownership.
- Job scheduler/runbook contacts.
- Storage/IAM administrators.
- Historical service tickets/change records.
- Contract/vendor accounts.
- Data lineage to an active service.
- Business process contacts and current usage review.

### 8.3. These sources are only clues

The last person to edit an SQL script may not be the accountable data owner. A service account is a technical actor, not a substitute for a business owner/purpose.

### 8.4. Owner recovery workflow

~~~mermaid
flowchart LR
    U["Asset owner UNKNOWN"] --> E["Collect safe metadata and lineage evidence"]
    E --> O["Candidate technical + business owner"]
    O --> V{"Ownership verified?"}
    V -- "No" --> X["Fallback governance queue + restrictions"]
    V -- "Yes" --> P["Purpose/class/retention review"]
    P --> D["Document accountable decision"]
    X --> P
~~~

### 8.5. When no owner can be found

Create a governance finding with risk priority, fallback owner, due date, and protected disposition. Do not migrate raw data on your own merely because "nobody forbade it".

### 8.6. Owner succession

Before cutover, transfer ownership to the target system, data steward, and incident/subject-request contacts. If legacy backups still remain, the owner lifecycle must persist until obligations conclude.

## 9. Discovery and classification of legacy data

### 9.1. Signals

- Authoritative classification catalog, if available.
- Source schema descriptions and business rules.
- Field name/type patterns, accepted values, semantic context.
- Lineage from validated source labels.
- Access controls and recipient/purpose.
- Protected content inspection when needed.
- Reviewer/owner decisions.
- Historical incident/DSAR obligations.

### 9.2. Illustrative labels

| State | Meaning | Interim action |
|---|---|---|
| APPROVED_PUBLIC | Approved publication within a specific scope | Verify recipient/purpose |
| INTERNAL | Internal, requires access control | Restricted role/project scope |
| CONFIDENTIAL | More sensitive | Need-to-know, controlled export |
| RESTRICTED_PERSONAL | Personal/sensitive under policy | Strong field/purpose protections |
| HIGHLY_RESTRICTED | High impact under taxonomy | Enhanced approval/sampling safeguards |
| UNKNOWN | Insufficient information | Restrict and review |
| UNLABELED | Missing approved label | Classification workflow |
| LABEL_STALE | Label mismatches schema/current policy | Revalidate |
| CONFLICT | Conflicting label sources | Quarantine decision/review |
| EXEMPT_SCOPED | Valid exception for a specific rule | Scope, expiry, owner, re-review |

### 9.3. Classification must be bound to field and representation

An `APPROVED_INTERNAL` table may contain a `RESTRICTED` `customerTaxId` column; a CSV export loses column metadata; a derived embedding may be linkable. Do not automatically inherit the lowest label or auto-assign PUBLIC after transformation.

### 9.4. A false-positive detector is not grounds to downgrade a label

A 12-digit `orderRef` may be mistaken for a government ID. Even if the national ID rule is a false positive, it may still be linkable; fix the target-specific classification and retain other privacy obligations.

### 9.5. When legacy labels are no longer trustworthy

"CONFIDENTIAL" defined by a legacy team differs from the new taxonomy. Map using business semantics, policy version, and a reviewer—do not auto-map alphabetically.

### 9.6. Egress when UNKNOWN

Before migrating to a vendor/cloud, if a field has not been reviewed, do not automatically allow raw transfer. Temporary restricted staging/internal catalog or deferral under approved policy may be used.

## 10. Business purpose and necessity: do not "lift-and-shift" everything

### 10.1. A dataset's purpose may have ended while its retention obligation has not

Historical invoices may have valid retention requirements depending on context; old marketing clickstreams may no longer be needed. The business owner/legal/lifecycle authority decides, rather than relying solely on "data is old".

### 10.2. Necessity matrix

| Legacy asset | Proposed purpose | Minimization question | Candidate disposition |
|---|---|---|---|
| Active orders | Transaction fulfillment | Which fields are needed to continue serving? | MIGRATE_MINIMAL |
| Old customer addresses | Delivery/history | Is raw still needed? | REVIEW_RETENTION |
| Analytics raw exports | KPI | Can it be validly aggregated/anonymized? | TRANSFORM_OR_EXCLUDE |
| Closed support attachments | Case records | Retention anchor, holds, duplicates? | ARCHIVE_OR_DELETE |
| Security audit logs | Investigation/obligation | Scope, retention, and access? | RESTRICTED_ARCHIVE |
| Old test clone | Development | Can synthetic data be generated? | SANITIZE_OR_DELETE |
| Mainframe batch ledger | Financial continuity | Record fidelity and mandatory retention? | PROTECTED_MIGRATION |
| Backup tapes | Recovery/holds | Move, retain in place, or expire? | DR_POLICY_REVIEW |
| Deprecated CSV share | Unknown | Who holds owner/purpose? | HOLD_FOR_REVIEW |

### 10.3. Migrate for approved purposes

A new data warehouse may only need daily totals, not raw contact rows. Compute at source or via a trusted transformation and transfer minimal outputs.

### 10.4. Do not use migration as an opportunity for arbitrary reuse

Connecting legacy data to a new platform with AI/analytics easily creates purpose creep. An approval to retain/migrate data to maintain service continuity does not automatically permit training, cross-selling, or third-party enrichment.

### 10.5. "Keep just in case" must be revisited

Cheap storage does not eliminate privacy risks. Identify actual legal/operational requirements, exception approvals, and expiry rather than keeping all raw data forever.

### 10.6. Positive functional tests are part of minimization

If dropping a field breaks order reconciliation, that minimal necessary field may be required under the approved purpose. Do not evaluate solely by "fewer bytes" at the expense of business continuity.

## 11. Legacy relational databases: safe discovery

### 11.1. Metadata inputs

A database can provide `information_schema`, system catalogs, table/column comments, indexes, constraints, views, partitions, permissions, estimated row counts, and statistics. Capabilities/semantics vary by engine/version.

### 11.2. Recommended workflow

1. Verify approved source/environment and database role.
2. List schemas, tables, views, and stored procedures that contain/transform data.
3. Record field names, types, nullability, keys/foreign keys, and schema version.
4. Reconcile owners, application routes, scheduled exports, and audit logs.
5. Identify suspected sensitivity/purpose from metadata and lineage.
6. Only when necessary, run protected bounded profiling/queries per policy.
7. Create catalog records, data flow edges, gaps, and review findings.
8. Reconcile snapshots if schemas/roles change before cutover.

### 11.3. Illustrative metadata SQL

~~~sql
-- PostgreSQL-like illustration. Run with approved metadata-only role.
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    ordinal_position
FROM information_schema.columns
WHERE table_schema IN ('legacy_orders', 'legacy_support')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Do not run on production outside authorization. System catalogs and visibility privileges differ by engine; a query returning no rows does not prove a source is empty.

### 11.4. Do not use `SELECT *` as default discovery

`SELECT *` on a multi-year table can dump raw PII/secrets, lock resources, or generate unwanted I/O. Prefer metadata, bounded samples with explicit fields/rows/budget, execution plan checks, and approved maintenance windows.

### 11.5. Views, materialized views, and replicas

A reporting view may join to `customerContact`; a materialized view stores a copy; a read replica has different grants from the primary source. Discovery must record representations/owners/permissions, not just base tables.

### 11.6. Stored procedures and hidden side effects

Stored procedures/schedulers can write file exports, call external services, or populate temp tables. Read in-scope metadata/config/code to build lineage; do not execute unreviewed routines merely to "see the result".

### 11.7. RLS and privileged roles

An RLS-bound app role may not see other tenants; a DBA superuser can bypass it. During inventory, record the role's **visibility bounds**; do not infer that visible row counts represent the entire database.

### 11.8. Database query safety

Use read-only transactions when supported, bounded query time, rate limits, approved replicas, and safe connection pool settings. Read-only mode does not replace privacy purpose or performance planning.

## 12. Mainframe, fixed-width, COBOL, and legacy encodings

### 12.1. Why common parsers can fail

Legacy records may use EBCDIC, packed decimal/COMP-3, zoned decimal, fixed-width layouts, variable-length records, or overlays/REDEFINES. Misreading a layout can turn a batch number into a PII-like string or miss sensitive fields.

### 12.2. Metadata to collect

~~~text
Dataset/catalog identifier
Job scheduler/JCL reference
Copybook/layout version
Record encoding and code page
Record length / variable-layout rules
System/business owner
Storage tier and access model
Source transformations and outputs
Retention/hold and audit controls
Known downstream reports/exports
~~~

### 12.3. Separate "reading layout descriptions" from "decoding raw data"

A copybook helps infer field semantics, but the actual parser must be tested on synthetic representative records using the exact encoding/layout. Do not open full volume simply because a conversion tool produces output.

### 12.4. Packed decimals and signed fields

During encoding conversion, data can become corrupted or lose sign accuracy. Discovery should include data-quality sampling/statistics and a migration reconciliation plan rather than treating a schema match as complete fidelity.

### 12.5. Batch jobs with external database sources

A nightly JCL job may write files sent to a mainframe partner or tape, uncataloged by cloud inventory. Map producer, destination, retention, schedule, and authorization.

### 12.6. Do not guess business semantics from COBOL field names

`CUST-NO` may be a record key linked to an individual; `ACCOUNT-REF` may be sensitive. Owner review and a data dictionary are necessary for proper classification.

### 12.7. Safety when accessing critical systems

Mainframe production has distinct change windows, role separation, and availability constraints. Discovery can read protected catalog exports/metadata snapshots instead of direct full scans.

## 13. File shares, NAS, SFTP, and desktop exports

### 13.1. Why they are easily missed

Files may reside in departmental shared drives, archived user home directories, local notebooks, email attachments, nightly SFTP folders, or unowned legacy PDF/Excel reports.

### 13.2. Metadata crawl first

~~~text
Safe assetRef / protected pathRef
Source share, directory and owner
File extension/MIME/estimated format
File size and creation/modification times
ACL and sharing state
Last observed access (if trustworthy)
Hash/duplicate candidate metadata under policy
Archive/compression indication
Source job or application link
Retention or hold annotation
Crawler scope and permission errors
~~~

### 13.3. Content scanning carries risks

Compressed files may contain thousands of files, PDFs may have embedded attachments, Excel files may have hidden sheets, and scanned images may have personal documents for OCR. Do not upload everything to an unapproved cloud OCR/AI tool.

### 13.4. File modification time is not a retention anchor

Copying/renaming files alters metadata timestamps. "Last modified 2017" does not prove data is past its purpose or retention; business/legal review is required.

### 13.5. Deduplication and copies

A CSV on NFS and in SFTP outbound may share the same content hash, yet one copy was already sent to a partner. Do not delete a "duplicate" while ignoring obligations/recipients of another copy.

### 13.6. Permissions drift

Old guest shares or inherited ACLs may allow broader read access than intended. Discovery should report effective ACLs, public link states, and owners rather than blindly running `chmod` across a share without authorization/canary tests.

### 13.7. Offline/laptop data cannot always be inspected

If central DLP/endpoint inventory lacks access, record owner outreach/attestation/unknown. Do not claim full discovery simply because the file server crawler finished.

## 14. Object storage and versioned archives

### 14.1. Object listing is only the starting step

Bucket/container names, object keys, sizes, storage tiers, version IDs, owner tags, IAM policies, replication settings, lifecycle rules, and event notifications form the basic inventory.

### 14.2. Multiple versions

An object key's current version may be sanitized while an older version still holds the full contact CSV. Label/retention/migration decisions must examine version history within backend capability and scope.

### 14.3. Replication and cross-region copies

A source bucket in region A may replicate to B or a backup product. Object listing in one region does not prove all copies have been discovered.

### 14.4. Archive retrieval cost

Cold storage restore can take time/money and create a temporary accessible copy. Restore for content sampling only when approved, with retention/ACL/cleanup; do not change the tier of an entire bucket.

### 14.5. Signed URLs and external sharing

A generated pre-signed URL can be forwarded, with its own expiry. How far actual access/recipients can be inventoried depends on the provider. An expired URL does not automatically delete the object.

### 14.6. Object tags are not semantic truth

A `PUBLIC` tag from an uploader may be wrong; an untagged object is not automatically public. Reconcile with the authoritative data catalog, provenance, and sample review.

### 14.7. Prefix patterns are clues

`Archive/2018/customer-data.csv` is a locator/signal, not an automatic determinant that retention has expired. Do not infer legal deletion authority from path names.

## 15. Backups, tapes, snapshots, and DR copies

### 15.1. Backup discovery requires a different approach

Backups may be encrypted blobs/snapshots/PITR chains that do not support field-by-field inspection without restore. Metadata requires set ID, source lineage, creation window, copy owner, encryption/key posture, retention/hold, and recovery constraints.

### 15.2. Inventory capabilities

| Backup type | Discoverable | Not self-proving |
|---|---|---|
| Database snapshot | SourceRef, snapshotTime, location, policy | Row-level erasure |
| WAL/PITR | Log history/retention window | Full semantic contents |
| Object replication | Destination/version/policy | No untracked exports |
| Tape archive | Media/catalog/restore owner | File contents if uninspected |
| SaaS internal backup | Contract/assurance/capability | Byte-level self-verified deletion |
| Local restored copy | Schema/data in enclave | No copies remaining elsewhere |

### 15.3. Do not restore broadly just to "check what's inside"

Restoring a full production snapshot onto a developer machine to scan PII can create an incident. Use an isolated recovery enclave, scoped identity, no external egress, current restrictions, and protected evidence when needed.

### 15.4. Risk of restoring deleted data

An old backup may contain records deleted after the snapshot, revoked credentials, and old `PUBLIC` labels. The recovery gate must replay the deletion/restriction ledger, current labels/IAM, and validation before serving.

### 15.5. Do not break backup chains arbitrarily

Legal holds, disaster recovery continuity, and engine-specific dependencies may prevent granular snapshot deletion. Privacy officer/DR owner approve residual retention, restricted restore, and expiry behavior.

### 15.6. Migration does not mean "move all backups to cloud"

Cold archives may be kept under an access/retention policy or only recovery capability migrated. Base decisions on technical DR, legal, and data minimization assessments.

### 15.7. Evidence boundaries

`BACKUP_SET_CATALOGED` differs from `CONTENTS_VERIFIED`, `RETENTION_ENFORCED`, and `PHYSICALLY_ERASED`. Report according to the level actually proven.

## 16. Scheduled jobs, ETL, and lineage discovery

### 16.1. From jobs to data flows

Jobs, scripts, cron tasks, stored procedures, SSIS-style packages, vendor connectors, and manual exports can read/write legacy fields. Find scheduler/config/artifact metadata within authorized scope; do not run untested jobs uncontrolled.

### 16.2. Lineage skeleton

~~~mermaid
flowchart LR
    S[("Legacy Orders DB")] --> E["Daily ETL transform"]
    E --> W[("Warehouse landing")]
    E --> F[("CSV export")]
    F --> V["Partner SFTP"]
    S --> C["CDC/outbox"]
    C --> Q[("Queue + replay")]
    Q --> A["Application service"]
    W --> B["BI aggregate/report"]
    P["Field classification and purpose decisions"] --> E
    P --> C
~~~

### 16.3. Record transformation

~~~text
sourceAssetRef / sourceFieldPath / sourceSchemaVersion
transformJobRef / transformVersion
destinationAssetRef / destinationFieldPath
transformClass: COPY, RENAME, DROP, HASH, TOKENIZE, AGGREGATE
outputDataClassDecisionRef
purposeAndRecipientRefs
observedTimeWindow
evidenceConfidenceAndKnownUnknowns
~~~

### 16.4. Copy ≠ anonymous

Hashing stable identifiers, bucketing locations, or summing small cohorts may still be linkable. Reviewers must assess disclosure and label propagation.

### 16.5. Raw landing zones

A curated aggregate warehouse view does not make the raw staging table safe. Inventory landing/raw/temporary files, retries, failed job outputs, and dead letters as well.

### 16.6. Manual jobs and shadow transformations

An analyst might run a notebook exporting CSVs to a personal workspace without any scheduler record. Review IAM/audit/safe metadata and perform owner outreach, not just orchestration platform scans.

### 16.7. Lineage has confidence levels

Static code parsing yields a candidate edge; runtime access logs prove a specific operation; contract/owner attestation has a defined scope. Distinguish `INFERRED`, `OBSERVED`, `REVIEWED`, and `UNKNOWN`.

## 17. CDC, events, message queues, and replay history

### 17.1. An event archive is a data copy

A change-data-capture stream may contain before/after records including currently deleted fields; retries/DLQs contain raw payloads, headers, and topic keys. Discovery requires more than topic names.

### 17.2. Metadata inventory for brokers

- Cluster, topic/queue, partition/consumer groups.
- Retention, compaction, replay/archive policy.
- Schema registry versions and field set.
- Producer/consumer service principals and ACLs.
- Dead-letter/retry channels.
- External connectors/sinks.
- Snapshot offsets/time ranges.
- Classification/recipient audience.
- Visibility/health limitations.

### 17.3. Do not let the collector become a leak

A discovery consumer with `READ` on a topic can receive raw events; writing whole messages to an audit dashboard creates a new copy. Prefer schemas, ACLs, sampling in an isolated protected tool, and no raw logs.

### 17.4. Post-poll consumer filtering does not prevent exposure

If a shared topic contains raw tenant B events, a consumer A with poll permission still receives the bytes even if the handler drops them. Migration design must segment channels or create producer projections before delivery.

### 17.5. Replay and rehydration

At cutover, reprocessing old events can resurrect deleted/restricted data. Discovery must know replay boundaries, current labels, subject deletion state, and idempotency semantics.

### 17.6. Event schema drift

A v2 event adds `phoneNumber`; the legacy v1 catalog lacked it. Scan schema versions and actual serializer contracts; do not auto-approve new fields.

### 17.7. Operational continuity

If migration blocks all topics, legitimate order-status workflows may break. Test positive minimal events and negative raw leaks simultaneously.

## 18. Logs, telemetry, email, and support artifacts

### 18.1. Private data appears outside expected systems

HTTP errors may log request bodies, tracing baggage contains customer IDs, CRM tickets hold screenshots, email attachments carry CSV exports, and SIEM holds SQL parameters.

### 18.2. Metadata-first discovery

Scan the log collector list, index/sourcetype, retention settings, parser fields, exporter destinations, APM config, and access roles. Do not download all logs just to test a regex.

### 18.3. Content easily misinterpreted

The keyword `password` in training docs is not necessarily an active secret; conversely, an access token disguised as `TEST` in a production log may be a real secret. Content inspection requires independent ground truth/context.

### 18.4. Self-leaking during discovery

A scanner writing offending raw values into a finding/ticket/Slack easily creates a second-order leak. Design safe `findingRef`, `fieldRef`, `ruleRef`, candidate class, and restricted `evidenceRef`.

### 18.5. Support/CRM attachments

Attachments may contain PII/billing/support history. Legacy exports moving CRM records to a new SaaS require scoped purpose, fieldset, and vendor feature review.

### 18.6. Retention and legal hold

Security audits may have separate purpose/retention; do not delete arbitrarily when a user requests full cleanup of the old platform. Apply target/copy-specific data lifecycle policies.

### 18.7. Service observability does not replace a data catalog

Having logging does not prove every processing flow has been recorded; log sampling and privacy redaction can hide sources. Combine application manifests, schemas, and owner attestations.

## 19. Third parties, SaaS, and unmanaged external copies

### 19.1. Why it is hard to "scan everything"

SaaS may only expose customer-visible records without exposing provider internal logs, support accesses, or backup internals. A vendor report has a scope/time bound and does not equate to byte-level verified discovery.

### 19.2. What vendor inventory needs

~~~text
Vendor and exact feature/service
Processing role and authorized purpose
Data categories, fieldsets, subject types
Tenant/account/region
Transfers, subprocessor list and onward use
Retention, deletion and backup capabilities
Training/evaluation/telemetry use when relevant
Exports, support cases and local download paths
Contract/assurance effective version
Owner, review due and unknowns
~~~

### 19.3. Do not infer from a previously approved vendor

A CRM provider approved for ticketing is not automatically allowed to use source data for AI training. A separate new feature can create new recipients/copies and requires review.

### 19.4. Exit and offboarding

Migrating from vendor A to B can leave behind exports, archived tickets, legal-hold records, and backups at A. The exit checklist requires return/delete obligations and verified/attested residuals.

### 19.5. External recipients

An old SFTP partner may have retained CSVs for years. Internal data maps must record known transfers/contract contacts; do not claim remote data is deleted merely because the source file was removed.

### 19.6. Provider evidence labels

Use `OBSERVED_CUSTOMER_TENANT`, `PROVIDER_ATTESTED`, `CONTRACTUAL`, `UNVERIFIED`, or `UNKNOWN` instead of `PASS_ALL` if provider internals cannot be inspected.

## 20. Source health, scanning reliability, and avoiding false negatives

### 20.1. Seeing no assets may be an error

403 permissions, scan queue dead letters, expired credentials, bad encodings, source timeouts, partial pagination, or lost events can cause discovery to falsely report "0 new datasets".

### 20.2. Health states

~~~text
HEALTHY_COMPLETE_WITHIN_SCOPE
HEALTHY_PARTIAL_SCOPE
SCAN_IN_PROGRESS
RATE_LIMITED
SCHEMA_UNSUPPORTED
PERMISSION_DENIED
SOURCE_UNREACHABLE
STALE_SNAPSHOT
FAILED_COLLECTION
UNKNOWN
~~~

### 20.3. Coverage must rely on an independent source

If the CMDB lists 18 approved DB instances but the scanner only sees 14, do not report 100% DB discovery even if every table in the 14 sources has been cataloged.

### 20.4. End-to-end canary

A synthetic source asset/field created in a sandbox with a `MISSING` label; the scanner must find it, create a safe finding, and route it to the right owner. A canary tests the scanner pipeline but does not prove all legacy sources are accessible.

### 20.5. Partial scan markers

Record scannedBytes/objects/pages, expected vs observed count, truncation, skipped files, parser errors, `lastSuccess`, and connector version. A partial result must not be treated as a full clean pass.

### 20.6. Do not use aggressive retries on legacy systems

Repeated scans can cause outages or accidental full dumps. Use bounded retries, exponential backoff, circuit breakers, maintenance windows, and SRE escalation.

### 20.7. Scanner health has separate ownership

The data steward owns labels; platform/SRE own connector health; the business owner owns purpose; privacy/security reviewers assess risk. Do not assign every scanner failure to the data owner.

## 21. Reference discovery pipeline architecture

### 21.1. Components

~~~mermaid
flowchart TD
    S["Approved source registry and independent discovery"] --> C["Read-only metadata connectors"]
    C --> N["Normalize assets, fields, ACLs and versions"]
    N --> L["Source lineage, process and owner mapping"]
    L --> R["Classification, purpose and retention reconciliation"]
    R --> G{"Enough trusted evidence?"}
    G -- "No" --> I["Approved bounded inspection / human review"]
    I --> R
    G -- "Yes" --> D["Migration disposition proposal"]
    D --> A["Authorized business/privacy/legal/technical decision"]
    A --> T["Scoped transform and migration execution"]
    T --> V["Counts, fieldsets, privacy and lifecycle verification"]
    V --> O["Cutover, old copy restrictions and monitored retirement"]
    H["Connector health / source coverage / gaps"] --> C
    H --> V
~~~

### 21.2. Separate discovery control plane and data plane

- **Control plane:** Metadata, policy, owner, lineage, decisions, scan health, evidence.
- **Data plane:** Raw records/files, export bytes, target ingestion, backups, derived data.
- **Governance plane:** Approval authority, exceptions, legal holds, risk assessment.
- **Monitoring plane:** Actual changes, connector drift, failed scans, new copies.

Do not let the control plane quietly accumulate full source data just to power a dashboard.

### 21.3. Idempotent inventory updates

Re-scanning a source daily should upsert by stable asset identity and source version rather than creating thousands of duplicate assets. However, keep historical observations to investigate drift.

### 21.4. Connection and permission boundaries

A read-only DBA connector must not hold cloud target admin credentials by default; the migration executor needs a separate audited scope. Reviewers can read case-specific protected samples instead of all-source access.

### 21.5. Retry and event handling

A connector can time out; the pipeline must mark `PARTIAL` and retry within the approved budget. Do not immediately drop a missing record from the catalog merely because one scan failed.

### 21.6. Do not use machine learning classifiers as the sole source

ML can suggest class/purpose/duplicates, but false positives/negatives require ground truth, owner review, and audit. Governance systems must not auto-delete raw records based on classifier scores alone.

## 22. Risk-based triage when sources are too large

### 22.1. Risk dimensions

- Data sensitivity and likely special categories.
- Exposure: public, broad internal, privileged, vendor.
- Volume and concentration of data subjects.
- Active processing and recent access patterns.
- Missing owner/purpose/retention.
- Unknown external copies/regions.
- Legacy unsupported software/security posture.
- Migration criticality and outage impact.
- Legal holds, records requests, and contractual obligations.
- Opportunity to minimize before target transfer.

### 22.2. Prioritization examples

| Scenario | Candidate priority | Recommended action |
|---|---|---|
| Public file share containing raw customer export | Critical | Restrict access, investigate exposure |
| Mainframe payroll dataset with owner unknown | High | Owner/legal/technical triage |
| Encrypted, inventoried, controlled backup tape | Risk-dependent | DR/retention review |
| Unlabeled synthetic QA fixture | Low/medium | Backfill label/provenance |
| Raw CDC topic consumed by broad third party | High/critical | Egress containment and scope review |
| Unknown object bucket with no metadata access | Unknown-risk | Source health + owner assignment |
| Deprecated aggregate report, no raw subjects | Often lower | Verify purpose and archive decision |

### 22.3. Do not turn priority into classification

A well-protected `RESTRICTED` dataset may have lower immediate exposure yet remains `RESTRICTED`. A publicly shared `INTERNAL` dataset may require urgent restriction.

### 22.4. Triage without raw samples in general tickets

Use `assetRef`, candidate category, source/region, owner, `purposeState`, known recipients, `ruleRef`, and protected `evidenceRef`. Do not attach raw spreadsheets to Slack.

### 22.5. Unknown risk is not zero

If field semantics are unknown, mark `REVIEW_REQUIRED` and apply interim policy controls; do not auto-set `PUBLIC` simply because no pattern was detected.

### 22.6. Balancing business continuity

A legacy system processing live transactions may not tolerate a full scan. Choose metadata snapshots, application-owned exports, and phased review to avoid outages while still surfacing risk.

## 23. Migration disposition: keep, migrate, transform, or delete?

### 23.1. Primary decisions

| Disposition | When appropriate | Conditions |
|---|---|---|
| MIGRATE_AS_IS_RESTRICTED | Fidelity required, raw processing approved | Authority, target controls, minimized scope |
| MIGRATE_MINIMAL_FIELDS | Subset of fields/rows needed | Approved projection and tests |
| TRANSFORM_THEN_MIGRATE | Raw source too sensitive for target | Source-side transform and disclosure review |
| ARCHIVE_RESTRICTED | Retention needed, minimal access | Archive roles/hold/expiry |
| KEEP_SOURCE_TEMPORARILY | Cutover/DR requirement | Decommission date and access restriction |
| DELETE_PER_POLICY | No remaining purpose/hold, valid authority | Per-target cleanup evidence |
| QUARANTINE_FOR_REVIEW | Owner/class/purpose unclear | Restricted access, deadline |
| EXCLUDE_WITH_DECISION | Outside target scope but still under retention | Evidence of safe nonmigration |
| LEGAL_HOLD_PRESERVE | Valid scoped preservation | Restricted ordinary use |
| UNVERIFIED_BLOCKER | Missing high-risk evidence | Owner/escalation |

### 23.2. "Do not migrate" does not mean "authorized to delete"

An old tax record excluded from the new app may still require valid archival. Conversely, data without a purpose may require deletion, yet deletion must go through authority/holds.

### 23.3. "Migrate as-is" is not the default

Use it only when business/technical fidelity and purpose demand it; do not copy hidden fields, old passwords, active tokens, or deprecated exports out of inertia.

### 23.4. Decision record

~~~json
{
  "assetRef": "DEMO_LEGACY_ORDER_RECORDS",
  "approvedDisposition": "MIGRATE_MINIMAL_FIELDS",
  "businessPurposeRef": "ACTIVE_ORDER_CONTINUITY",
  "approvedSourceFieldsetRef": "ORDER_CORE_V3",
  "approvedTargetFieldsetRef": "ORDER_TARGET_V2",
  "classificationState": "RESTRICTED_PERSONAL",
  "retentionPolicyRef": "ORDER_RETENTION_APPROVED",
  "ownerRef": "ORDER_BUSINESS_OWNER",
  "evidenceRef": "DEMO_SCOPE_REVIEW_A",
  "recipientRef": "AUTHORIZED_TARGET_ENV",
  "rawValuesIncluded": false
}
~~~

### 23.5. Decisions must have an effective version

If the new schema adds `birthday` after approval, the old decision does not authorize the target to ingest the new field. Reconcile schema/fieldset versions before execution.

### 23.6. Decision scope down to per-copy

Migrating the primary DB does not mean SFTP exports, log archives, and backups must also move. Each copy type has its own treatment/owner.

## 24. Designing safe migration fieldsets and transforms

### 24.1. Limiting from the source

~~~text
Legacy customer entity
  customerRef          -> target opaque key
  activeOrderStatus    -> approved status
  deliveryZone         -> approved scoped logistics
  customerFullName     -> exclude unless needed
  taxIdentifier        -> exclude unless reviewed purpose
  oldMarketingScore    -> exclude / policy disposition
  legacyAuthSecret     -> rotate/revoke, never copy raw by default
~~~

### 24.2. Do not use `SELECT *` for target ingestion

~~~sql
-- Illustrative scope-limited projection; placeholders are trusted values.
SELECT
    order_reference,
    tenant_reference,
    order_status,
    placed_at
FROM legacy_orders.orders
WHERE migration_eligibility = 'ACTIVE'
  AND placed_at >= :approved_cutoff;
~~~

A `WHERE` condition does not create lawful permission on its own: authorized scope/tenant/owner/retention policy must be verified. Avoid incorrect filtering that drops required historical records.

### 24.3. Transform metadata

Record `sourceFieldRef`, `outputFieldRef`, `transformVersion`, `classificationDecisionRef`, `purposeRef`, `dataQualityRules`, rounding/encoding, approver, and schema hash. Do not record only `sanitized=true`.

### 24.4. Pseudonymization requires key management

Stable pseudonyms can be linkable, and mapping/vaults are sensitive. If the target does not need reverse mapping, consider an irreversible transform when approved and proven useful; do not treat every hash as anonymous.

### 24.5. Aggregation carries disclosure risk

A daily total for a single customer can reveal an individual value. Test group-size, differencing, and target recipients per policy; do not auto-label every aggregate `PUBLIC`.

### 24.6. Data fidelity for business fields

Timezones, decimal precision, null semantics, encodings, and order status histories must be accurate for business operations. Security/minimization does not mean skipping accuracy tests.

### 24.7. Schema evolution

Reject/defer unknown fields at external targets; handle version mismatches with safe fallbacks rather than sending the full source entity object when a projector cannot find a field mapping.

## 25. Access control across discovery, migration, verification, and decommission

### 25.1. Role matrix

| Role | Metadata | Protected sample | Raw migrate | Target verify | Delete/retire |
|---|---|---|---|---|---|
| Discovery service | Scoped read | Not by default | No | Metadata only | No |
| Data owner/steward | Review | Per-case controlled | Not by default | Approval review | Policy consult |
| Privacy/security reviewer | Scoped evidence | Per-case controlled | No | Risk/safety verify | Review |
| Migration executor | Necessary metadata | Within approved transform | Scoped source→target | Run evidence | Not by default |
| QA verifier | Synthetic/safe metrics | Synthetic | No | Allowed test sinks | No |
| Backup/DR operator | Snapshot catalog | Approved enclave | Restore by DR policy | Recoverability | DR retention role |
| Retention/deletion service | Lifecycle scope | Not by default | No | Per-target ACK | Scoped authorized |
| Incident responder | Case metadata | Protected evidence | Only incident-scoped | Forensic/evidence | Containment as authorized |

### 25.2. Principle of least privilege

A scanner does not need `SUPERUSER` or cloud root if metadata grants suffice. If a higher role is needed for an engine-specific catalog, record risk, duration, approval, and controls.

### 25.3. No shared credentials

Service accounts have an owner, environment, scope, and rotation/revocation. Do not copy passwords from legacy config files into migration logs or scripts.

### 25.4. Ephemeral access

JIT/time-bound scan identities are appropriate, with automatic expiry, monitored sessions, connection audits, and explicit cleanup. Tokens in CLI history/CI logs constitute data exposure.

### 25.5. PEP at both source and target

Block unauthorized exports at the source, block ingestion of unknown/unapproved fields at the target, and verify target ACL/RLS/tenant isolation before serving. "Network encrypted" does not mean the recipient is approved.

### 25.6. Testing permission drift

A restored legacy snapshot carries old grants. Test that current roles/labels/restrictions are applied before exposure, not just that the migration job completed.

## 26. Retention, legal hold, and deletion during migration

### 26.1. Do not use cutover date as the default retention anchor

Retention may be calculated from order closure, last legitimate use, contract termination, tax period, or incident hold, depending on policy. Copying to target does not automatically reset age/purpose.

### 26.2. Legacy retention register

~~~text
AssetRef and data categories
Business purpose and owner
Start anchor / event
Approved duration / trigger
Applicable hold and exceptions
Active copies and derived data
Backup/DR residual period
Disposition and target storage tier
Verified outcomes and unknown recipients
Review/effective version
~~~

### 26.3. When a legal hold is active

Preserve the exact scoped data under protected access; ordinary analytics/marketing use does not become permitted because of a hold. Do not unlawfully delete to shrink migration size.

### 26.4. Separate migration cleanup from deletion requests

A job cleaning up temporary staging files differs from a subject deletion request. Staging cleanup must remove temporary raw exports, whereas source records may still have required retention.

### 26.5. Old copies after migration

A completed cutover does not prove old data is physically erased. Old DBs, backup tapes, file shares, queues, SFTP partners, and test clones may need to be restricted/expired under separate policies.

### 26.6. Deletion ledger and replay prevention

If records were deleted before cutover, old CDC replay or restoring an old snapshot can resurrect them; maintain current restriction/deletion tombstones/generations to filter before serving.

### 26.7. Evidence

`ACK_FROM_SOURCE`, `VERIFIED_NOT_SERVED`, `DELETED_IN_ACTIVE_STORE`, `BACKUP_RESIDUAL`, `PROVIDER_ATTESTED`, and `UNKNOWN` are distinct outcomes. Do not use a single shared `completed` Boolean.

## 27. Cutover strategy: batch, incremental, CDC, and dual-running

### 27.1. Batch snapshot

Suitable for datasets that change infrequently or have a maintenance window. Snapshot timestamps and source transaction boundaries must be clear, otherwise data changes during the scan/migration window may be missed.

### 27.2. Incremental migration

First transfer the approved baseline, then capture changes via CDC/outbox or a reliable `updatedAt`. Late events, ordering, retries, and deletes must be handled.

### 27.3. Dual-run and shadow processing

Old and new systems run in parallel to verify results. However, dual-running creates new copies/processing; check purpose, temporary logs, consent/deletion propagation, and sandbox recipients.

### 27.4. Distinguish reconciliation from data equality

If the target intentionally drops unnecessary PII fields, row/byte equality with the source is the wrong oracle. Test required business outputs, approved fieldset, referential integrity, and suppression of forbidden fields.

### 27.5. Idempotency

Each migration batch needs a stable `runId`/`sourceVersion`/checkpoint so retries do not create duplicates or reopen deleted records. Do not resend all rows on every retry due to a transient error.

### 27.6. Cutover gate

~~~mermaid
flowchart TD
    D["Discovery and authorized migration scope"] --> S["Scoped snapshot / incremental capture"]
    S --> T["Transform, minimize, classify"]
    T --> V["Quality, purpose, access and negative/positive tests"]
    V --> G{"Approved cutover gates?"}
    G -- "No" --> R["Hold serving; repair or authorized rollback"]
    G -- "Yes" --> C["Switch approved clients to target"]
    C --> F["Restrict legacy writes/reads and reconcile copies"]
    F --> M["Monitor drift, deletion, replay and residuals"]
~~~

### 27.7. Rollback must have privacy-aware rules

Rolling back to the old system can invoke old broad access/labels or reintroduce data deleted in the target. Roll back only via an approved plan, apply current constraints, and prevent uncontrolled old exports.

## 28. Discovery-to-migration data quality assessment

### 28.1. Data quality is not just row counts

Issues can include duplicate keys, orphan foreign keys, invalid dates, wrong timezones, inconsistent encodings, truncated columns, malformed decimals, legacy enum values, and missing consent/retention fields.

### 28.2. Quality checks

| Data condition | Technical test | Privacy impact |
|---|---|---|
| Duplicate customer records | Group keys with safe IDs | Migrate duplicates/over-retention |
| Orphan order owner | FK check | Wrong tenant disclosure |
| Unparseable dates | Encoding/date rule | Wrong retention anchor |
| Null classification | Approved-label gate | Unknown field exposure |
| Invalid purpose reference | Registry check | Purpose creep |
| Missing deletion tombstone | Reconcile | Resurrection risk |
| Corrupt text encoding | Round-trip synthetic comparison | Loss of masking/PII detection |
| Unexpected new columns | Schema diff | Overcollection |
| Changed joins | Referential test | Mixing subjects/tenants |
| Aggregation group too small | Disclosure test | Re-identification |

### 28.3. Automated profiling must be safe

Row counts, null ratios, and statistical distributions may carry sensitive small-cell signals. Limit granularity/access; do not publish per-customer histograms to a general dashboard.

### 28.4. Sampling instead of full copy

Use bounded stratified samples within a trusted source when needed. Do not conclude an entire dataset is valid from a small sample; record confidence, source versions, and known exceptions.

### 28.5. Affected data disposition

Bad records may need quarantine/repair, not silent dropping. If a customer payment ledger is missing rows, minimization does not justify dropping mandatory business data.

### 28.6. Target integrity

Target permissions/tenant identity must exist and be accurate before imported records arrive. Do not let a fallback `tenant='DEFAULT'` mix data.

## 29. Per-asset review and approval workflow

### 29.1. Stages

~~~text
DISCOVERED
METADATA_VALIDATED
OWNER_SEARCH_IN_PROGRESS
OWNER_VERIFIED
CLASSIFICATION_PENDING
PURPOSE_AND_NECESSITY_REVIEW
RETENTION_AND_HOLD_REVIEW
TARGET_RECIPIENT_REVIEW
DISPOSITION_PROPOSED
DECISION_APPROVED
MIGRATION_SCOPED
EXECUTED
VERIFIED_WITH_LIMITATIONS
CUTOVER_ALLOWED
LEGACY_RETIREMENT_PENDING
CLOSED_VERIFIED
REOPENED_ON_CHANGE
~~~

### 29.2. Roles

The business owner decides need, the data owner verifies semantics, privacy/legal review purpose/retention, security checks access/egress, the migration engineer implements, QA/SRE verify, and the authorized risk owner approves residuals.

### 29.3. Reviews must not be arbitrarily self-approved

A developer who finds an `old_tax_id` column should not self-tag it `PUBLIC`, turn off DLP, and migrate it externally. Bind authority and separation of duties for high-risk cases.

### 29.4. Decisions are tied to schema version and destination

Approval of source fields in v1 does not automatically apply to v2 with a new sensitive field; approvals expire if source/recipient/purpose changes.

### 29.5. Time-bound exceptions

A field still lacking an owner yet required for continuity may need a limited restricted migration under an authorized exception. Record scope, compensating controls, expiry, and re-review.

### 29.6. Closure after technical verification

Marking a ticket `DONE` is insufficient if old copies still serve raw data or the target fieldset exceeds approval. Report per-target verified scope and residual blockers.

## 30. Metrics and dashboards: is discovery truly sufficient?

### 30.1. Coverage requires a denominator

\[
\text{Asset discovery coverage} =
\frac{\text{validly observed in-scope assets}}
{\text{in-scope assets per independent inventory}}
\times 100\%
\]

The percentage is only meaningful within defined sources/time windows; do not claim the entire enterprise is clean if unlisted shadow systems remain.

### 30.2. Field classification coverage

\[
\text{Approved field label coverage} =
\frac{\text{fields with current and approved labels}}
{\text{discovered fields requiring classification}}
\times 100\%
\]

Unreachable/unknown sources must not be silently excluded from overall reporting and must not be counted as labeled.

### 30.3. Metrics to track

| Metric | Purpose |
|---|---|
| In-scope sources discovered | Actual source denominator |
| Unreachable source count | Blind spots |
| Asset/field label coverage | Unknown fields |
| Owner assignment coverage | Orphaned datasets |
| Purpose mapping coverage | Reuse/migration eligibility |
| Copy graph completeness | Hidden recipients/backups |
| Sensitive data findings by source | Risk triage |
| False-positive/negative detector trends | Scan quality |
| Scan health, freshness and lag | Is observation still working? |
| Sampled vs fully inspected | Evidence bounds |
| Migrated/minimized/deleted by disposition | Progress by purpose |
| Transferred fieldset drift | Overcollection at target |
| Positive business tests | Continuity |
| Unauthorized egress findings | Disclosure control |
| Restore/replay resurrection failures | Lifecycle correctness |
| Time to owner/review/remediation | Governance backlog |
| Exception expiry/overdue | Temporary risk |
| Provider assurance/UNKNOWN | Third-party gaps |

### 30.4. Example of accurate reporting

~~~text
Approved source inventory: 20 systems
Connector-accessible this run: 17
Unreachable: 3 (owner and reason documented)
Visible datasets: 1,200
Approved classification: 900
Candidate/unknown labels: 300
Migration approved: 420
Pending owner/purpose/retention: 380
Deferred/excluded/archived: 400
Third-party internal backups: contractual evidence only
Evidence level: metadata scan + selected synthetic/integration checks
~~~

This is example data, not production measurements. Do not write "100% classified" because it is 900/1200 across 17/20 accessible sources.

### 30.5. Do not optimize metrics by "migrating everything"

A high rate of migrated assets can be an **indicator of overcollection** if purpose/necessity are not evaluated. Report validly excluded fields, copy reduction, and high-risk backlog.

### 30.6. Confidence and denominator drift

When independent inventory discovers 5 new servers, the denominator grows and coverage drops even though the scanner remained healthy. Record source changes and dates to explain trends accurately.

## 31. SQL: source registry and discovery runs

These **PostgreSQL-like** examples store only metadata and synthetic references, not raw customer rows or credentials. They do not cover full access policies, partitioning, retention jobs, audit immutability, or engine-specific constraints needed for production.

### 31.1. Authorized sources

~~~sql
CREATE TABLE legacy_discovery_source (
    source_reference VARCHAR(180) PRIMARY KEY,
    system_reference VARCHAR(180) NOT NULL,
    environment_reference VARCHAR(100) NOT NULL,
    source_type VARCHAR(100) NOT NULL,
    accountable_owner_reference VARCHAR(180),
    approved_scope_reference VARCHAR(180) NOT NULL,
    approved_purpose_reference VARCHAR(180) NOT NULL,
    criticality VARCHAR(60) NOT NULL,
    source_state VARCHAR(80) NOT NULL,
    expected_connector_reference VARCHAR(180),
    created_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Runs and source health

~~~sql
CREATE TABLE legacy_discovery_run (
    run_reference UUID PRIMARY KEY,
    source_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_discovery_source(source_reference),
    connector_reference VARCHAR(180) NOT NULL,
    scan_policy_version VARCHAR(120) NOT NULL,
    source_snapshot_reference VARCHAR(180),
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    health_state VARCHAR(80) NOT NULL,
    discovered_asset_count BIGINT,
    skipped_asset_count BIGINT,
    truncated BOOLEAN NOT NULL DEFAULT FALSE,
    safe_evidence_reference VARCHAR(180)
);
~~~

### 31.3. Run state must reflect limitations

`HEALTHY_METADATA_ONLY` differs from `CONTENT_SAMPLED` and `PARTIAL`/`UNREACHABLE`. A row count of 0 only means nothing was detected within the run's scope and time; do not use it as proof that the source has no data.

### 31.4. Query for sources without a successful run

~~~sql
WITH latest_success AS (
    SELECT
        source_reference,
        MAX(completed_at) AS last_successful_scan_at
    FROM legacy_discovery_run
    WHERE health_state = 'HEALTHY_COMPLETE_WITHIN_SCOPE'
      AND completed_at IS NOT NULL
      AND truncated = FALSE
    GROUP BY source_reference
)
SELECT s.source_reference, s.source_type, s.accountable_owner_reference,
       l.last_successful_scan_at
FROM legacy_discovery_source s
LEFT JOIN latest_success l
  ON l.source_reference = s.source_reference
WHERE s.source_state = 'IN_SCOPE'
  AND (
      l.last_successful_scan_at IS NULL OR
      l.last_successful_scan_at < :approved_freshness_cutoff
  );
~~~

**Limitation:** A "healthy" run only guarantees the declared scope; it must be reconciled against independent inventory and source versions. Do not rely on a connector heartbeat alone to guarantee content was fully discovered.

### 31.5. Source identifiers must not contain PII

Use opaque IDs, protected locators, and IAM. Hostnames/folder paths can reveal infrastructure; the governance registry still requires access control.

### 31.6. Updating and deleting registry records

Do not delete a source record merely because it was not seen in a single run; mark `NOT_OBSERVED`/`PARTIAL` and track its lifecycle. When decommissioning is confirmed, keep minimal approved evidence per retention.

## 32. SQL: asset, field, copy, and lineage graph

### 32.1. Asset registry

~~~sql
CREATE TABLE legacy_data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_discovery_source(source_reference),
    asset_type VARCHAR(100) NOT NULL,
    protected_locator_reference VARCHAR(180) NOT NULL,
    source_schema_version VARCHAR(120),
    business_owner_reference VARCHAR(180),
    classification_state VARCHAR(80) NOT NULL,
    approved_label_reference VARCHAR(180),
    purpose_review_reference VARCHAR(180),
    retention_policy_reference VARCHAR(180),
    last_seen_at TIMESTAMPTZ NOT NULL,
    inventory_state VARCHAR(80) NOT NULL
);
~~~

### 32.2. Field inventory

~~~sql
CREATE TABLE legacy_data_field (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    source_data_type VARCHAR(120),
    field_schema_version VARCHAR(120),
    label_state VARCHAR(80) NOT NULL,
    approved_label_reference VARCHAR(180),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path)
);
~~~

### 32.3. Copy and lineage edges

~~~sql
CREATE TABLE legacy_data_lineage (
    lineage_reference UUID PRIMARY KEY,
    from_asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    to_asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    transform_reference VARCHAR(180),
    copy_relationship VARCHAR(100) NOT NULL,
    evidence_kind VARCHAR(80) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    verified_by_reference VARCHAR(180)
);
~~~

For vendor offline copies where an asset cannot be registered with a full locator, a placeholder/unknown target reference with an appropriate identity can be used and reported as `ATTESTED`/`UNKNOWN`; do not fabricate file paths.

### 32.4. Querying unknown owners

~~~sql
SELECT
    asset_reference,
    source_reference,
    asset_type,
    classification_state,
    last_seen_at
FROM legacy_data_asset
WHERE business_owner_reference IS NULL
   OR TRIM(business_owner_reference) = '';
~~~

### 32.5. Field label gaps

~~~sql
SELECT
    f.asset_reference,
    f.field_path,
    f.label_state,
    a.business_owner_reference
FROM legacy_data_field f
JOIN legacy_data_asset a
  ON a.asset_reference = f.asset_reference
WHERE f.label_state IN ('UNKNOWN', 'UNLABELED', 'LABEL_STALE', 'CONFLICT');
~~~

These gaps do not automatically prove the fields contain PII; they generate a review queue and interim restrictions.

### 32.6. Recursion and cycles

Data lineage can contain cycles (feedback/report reimport). If querying recursively, apply cycle detection, depth/time limits, and only authorized metadata; avoid infinite loops or heavy queries.

## 33. SQL: migration dispositions and review authority

### 33.1. Disposition decision

~~~sql
CREATE TABLE legacy_migration_decision (
    decision_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    source_schema_version VARCHAR(120),
    target_environment_reference VARCHAR(180),
    approved_fieldset_reference VARCHAR(180),
    approved_purpose_reference VARCHAR(180) NOT NULL,
    disposition VARCHAR(100) NOT NULL,
    authorized_decision_owner_reference VARCHAR(180) NOT NULL,
    approval_evidence_reference VARCHAR(180) NOT NULL,
    legal_hold_review_reference VARCHAR(180),
    retention_review_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.2. Execution result

~~~sql
CREATE TABLE legacy_migration_execution (
    execution_reference UUID PRIMARY KEY,
    decision_reference UUID NOT NULL
        REFERENCES legacy_migration_decision(decision_reference),
    migration_run_reference UUID NOT NULL,
    source_snapshot_reference VARCHAR(180),
    transform_version VARCHAR(120),
    observed_source_records BIGINT,
    observed_target_records BIGINT,
    tested_fieldset_reference VARCHAR(180),
    test_result VARCHAR(80) NOT NULL,
    outcome_state VARCHAR(80) NOT NULL,
    safe_evidence_reference VARCHAR(180),
    executed_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.3. Blocking unapproved dispositions

~~~sql
-- Candidate query for governance review; not an enforcement decision by itself.
SELECT a.asset_reference, a.classification_state, a.inventory_state
FROM legacy_data_asset a
WHERE NOT EXISTS (
    SELECT 1
    FROM legacy_migration_decision d
    WHERE d.asset_reference = a.asset_reference
      AND d.effective_from <= :trusted_now
      AND (d.effective_until IS NULL OR d.effective_until > :trusted_now)
);
~~~

This query does not yet verify authorized scope/decision status/schema drift; enforcement requires verified application/service-side binding and appropriate transactions/locking.

### 33.4. Schema drift after approval

If `source_schema_version` changes or field inventory shows a newly discovered field, reject/defer raw extraction and create a review; do not automatically append unknown fields.

### 33.5. Multiple active decisions

Production should have constraints/logic preventing overlapping conflicting decisions for the same asset/target/purpose. The sample code above is insufficient; do not blindly take the newest row.

### 33.6. Do not store an `APPROVED` decision in place of a legal conclusion

An approver's authority is verified via trusted identity and workflow; an arbitrary SQL insert does not make an illegal data transfer lawful.

## 34. YAML: legacy discovery policy before migration

~~~yaml
policy_id: LEGACY_DATA_DISCOVERY_MIGRATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
lesson: Legacy data discovery
approval_state: NEEDS_REVIEW

authority:
  business_owner_required: true
  source_scope_registry_ref: APPROVED_LEGACY_SOURCES_V1
  purpose_registry_ref: APPROVED_MIGRATION_PURPOSES_V1
  data_owner_registry_ref: VERIFIED_DATA_OWNERS_V1
  legal_hold_registry_ref: RETENTION_AND_HOLD_V1
  discovery_identity: METADATA_READ_ONLY
  no_client_supplied_public_label_as_authority: true

source_inventory:
  independent_discovery_required: true
  include:
    - DATABASES_VIEWS_AND_REPLICAS
    - MAINFRAME_BATCH_AND_FIXED_WIDTH
    - FILE_SHARES_OBJECT_VERSIONS
    - REPORTS_EMAIL_SUPPORT_EXPORTS
    - CDC_QUEUE_DLQ_AND_REPLAY
    - LOGS_APM_AND_DIAGNOSTICS
    - TEST_CLONES_AND_CI_ARTIFACTS
    - BACKUP_TAPE_AND_DR_CHAINS
    - SaaS_AND_THIRD_PARTY_COPIES
    - AI_SEARCH_ANALYTICS_DERIVATIVES
  unreachable_source: REPORT_UNKNOWN_WITH_OWNER
  source_coverage_denominator: APPROVED_INDEPENDENT_INVENTORY

discovery:
  metadata_first: true
  raw_sampling_requires_scoped_approval: true
  avoid_full_table_export: true
  source_load_budget_required: true
  unknown_field: RESTRICT_AND_REVIEW
  active_content_inspection: AUTHORIZED_ONLY
  scanner_health_and_partial_flags_required: true
  keep_raw_values_out_of_general_findings: true

classification:
  taxonomy_ref: APPROVED_DATA_CLASSES_V1
  candidates_are_not_approved: true
  no_automatic_public_from_unknown: true
  revalidate_stale_legacy_labels: true
  propagate_source_labels_with_lineage: true

migration:
  no_copy_all_default: true
  require_purpose_and_necessity: true
  require_business_owner_decision: true
  require_target_recipient_and_fieldset: true
  require_source_side_projection: true
  source_schema_drift: DEFER_AND_REVIEW
  target_unknown_fields: REJECT_OR_QUARANTINE
  preserve_approved_operational_flows: true
  enforce_tenant_resource_access: true
  check_actual_target_bytes: true

lifecycle:
  keep_retention_anchor_from_approved_policy: true
  active_hold_blocks_unauthorized_delete: true
  track_primary_cache_search_queue_log_and_exports: true
  backup_restore_reconcile_current_restrictions: true
  record_per_target_delete_and_restriction_status: true
  no_claim_of_unverified_physical_erasure: true

exceptions:
  approver_and_scope_required: true
  expiry_and_review_trigger_required: true
  forbid_global_disable_of_sensitive_checks: true

evidence:
  no_production_raw_rows_in_dashboard: true
  record_source_versions_and_scan_scope: true
  record_permission_and_parser_gaps: true
  distinguish_discovered_approved_migrated_verified: true
  include_provider_attested_and_unknown: true

review_triggers:
  - NEW_SOURCE_OR_SCHEMA
  - NEW_OWNER_OR_PURPOSE
  - NEW_RECIPIENT_OR_REGION
  - NEW_ETL_OR_CDC_CONSUMER
  - NEW_CLASSIFICATION_OR_RETENTION_RULE
  - DATA_SUBJECT_DELETION_OR_LEGAL_HOLD
  - SOURCE_UNREACHABLE_OR_CONNECTOR_FAILED
  - MIGRATION_CUTOVER_OR_RESTORE
  - INCIDENT_OR_UNAUTHORIZED_EXPORT
~~~

### 34.1. YAML is a specification, not enforcement

`NEEDS_REVIEW` does not grant access. The configuration engine must map the keys to the actual policy store, source connectors, migration runner, and target controls.

### 34.2. Do not fail-open automatically

A field missing a label or purpose must not be sent to a vendor while merely logging a finding. Restricted internal staging/owner review may be permitted per policy, but no unauthorized raw external egress.

### 34.3. Availability balance

Live order processing does not necessarily need to drop because a newly inventoried source field is unclassified if an approved minimal fallback exists. Separate migration egress from authorized operational workflows.

### 34.4. Drift detection

Compare YAML/source approvals against the effective runtime fieldset, IAM, export paths, and region/config versions. Accurate policy text does not protect bytes if the worker bypasses it.

## 35. Java/Spring Boot-style: metadata discovery service

### 35.1. Defining interfaces

~~~java
// Conceptual records/ports: not built-in Spring classes.
record ScopedDiscoveryRequest(
    String sourceReference,
    String approvedPurposeReference,
    String approvedScopeReference,
    String requestedSchemaVersion
) {}

record DiscoveredField(
    String assetReference,
    String fieldPath,
    String typeName,
    String schemaVersion
) {}

interface MetadataOnlyConnector {
    List<DiscoveredField> discover(
        ScopedDiscoveryRequest request,
        VerifiedServiceIdentity identity);
}
~~~

### 35.2. Do not allow arbitrary source inputs via API

~~~java
public InventoryResult runApprovedDiscovery(
        VerifiedServiceIdentity scanner,
        ScopedDiscoveryRequest request) {

    var grant = discoveryPolicy.requireCurrentGrant(
        scanner,
        request.sourceReference(),
        request.approvedPurposeReference(),
        request.approvedScopeReference());

    var connector = metadataConnectorRegistry.requireTrusted(
        grant.allowedConnectorReference());

    var discovered = connector.discover(
        request,
        grant.metadataReadOnlyIdentity());

    var normalized = inventoryNormalizer.normalize(
        discovered,
        grant.approvedSourceSnapshotReference());

    inventoryStore.upsertMetadataOnly(normalized);
    return InventoryResult.safeSummary(
        grant.sourceReference(), normalized.size());
}
~~~

### 35.3. Raw row values are not needed

The method only needs field metadata in the example. If discovery requires a content sample, use a separate role/approval/bounds rather than adding `rawPayload` to `InventoryResult`.

### 35.4. Error handling

Connector timeouts/permission denied errors must set `scanHealth=DEGRADED`/`PARTIAL`, preserve the last known snapshot with timestamps, and raise a safe finding; do not wipe the entire source catalog.

### 35.5. Caller-provided values are not authority

`sourceRef`/`purposeRef` from the request must be bound against a verified grant. Do not allow an attacker to set `scope=ALL` or `identity=ADMIN` and self-approve.

### 35.6. Framework limitations

These classes/ports are not compile-ready and omit authentication configuration, pagination, transaction boundaries, data policies, and provider-specific connectors. Production requires full implementation and integration tests.

## 36. Java/Spring Boot-style: gate before raw migration

### 36.1. Approved migration plan

~~~java
record ApprovedMigrationPlan(
    String decisionReference,
    String sourceAssetReference,
    String sourceSchemaVersion,
    String approvedFieldsetReference,
    String targetRecipientReference,
    String transformVersion
) {}
~~~

The plan must come from a signed/authorized decision registry; never accept client JSON directly as `APPROVED`.

### 36.2. Migration orchestration

~~~java
// Conceptual pseudocode; transaction/outbox/idempotency omitted.
public MigrationReceipt executeScopedMigration(
        TrustedMigrationWorker worker,
        String decisionReference) {

    var grant = migrationPolicy.requireCurrentDecision(
        worker, decisionReference, "MIGRATE_SCOPED");

    var source = sourceCatalog.requireExactSnapshot(
        grant.sourceAssetReference(),
        grant.sourceSchemaVersion());

    var fieldset = fieldsetRegistry.requireApproved(
        grant.approvedFieldsetReference());

    var projectedStream = source.readApprovedProjection(
        fieldset, grant.approvedSelectionPolicy());

    var transformed = transformEngine.applyApprovedVersion(
        projectedStream,
        grant.transformVersion());

    targetPolicy.requireRecipientAndClassification(
        grant.targetRecipientReference(),
        transformed.outputSchema());

    var result = targetIngestor.writeWithRunId(
        grant.migrationRunReference(), transformed);

    safeAudit.recordMigrationMetadata(
        grant.decisionReference(), result.safeSummary());

    return MigrationReceipt.fromSafeMetadata(result);
}
~~~

### 36.3. Do not accept unknown fields

If the source schema changes before execution, the gate must reject/defer or keep only the version-matched approved projection per policy. Do not fall back to transferring the whole entity "to avoid losing data".

### 36.4. Side-effect timing

If target write succeeds and then `safeAudit` fails, idempotent retry/compensation and a policy on required evidence are needed. Do not send a duplicate raw copy just because a transaction failed halfway.

### 36.5. CDC and deletion state

Replaying snapshots/deltas must check the current deletion/restriction ledger before serving. An old event does not grant permission to resurrect a record a subject validly requested deleted.

### 36.6. Test execution limits

These examples do not prove Postgres COPY, CDC ordering, vendor IAM, or legal review; execution is required in an authorized sandbox with synthetic data and actual read/write/ACL checks.

## 37. SQL/Java: verifying migration does not push forbidden fields to target

### 37.1. Negative fieldset policy

~~~text
Approved source fields:
  order_reference
  tenant_reference
  order_status
  placed_at

Forbidden for this purpose:
  customer_tax_id
  payment_token
  internal_fraud_note
  old_marketing_score
~~~

### 37.2. Metadata diff on target

~~~sql
-- Check actual target schema against the approved contract.
SELECT column_name
FROM information_schema.columns
WHERE table_schema = 'target_orders'
  AND table_name = 'order_status'
  AND column_name NOT IN (
      'order_reference',
      'tenant_reference',
      'order_status',
      'placed_at'
  );
~~~

Having no unexpected columns is only one assertion; you must test actual serialized records, blobs, headers, logs, and downstream messages if data can travel through other paths.

### 37.3. Synthetic forbidden markers

~~~java
@Test
void legacySensitiveFieldsDoNotReachTarget() {
    var source = SyntheticLegacyOrders.withForbiddenMarker(
        "FAKE_RESTRICTED_MARKER_A");

    migrationHarness.runApprovedMinimalMigration(source);

    assertThat(targetTestSink.contains("FAKE_RESTRICTED_MARKER_A"))
        .isFalse();
    assertThat(targetTestSink.hasExpectedOrderStatus()).isTrue();
    assertThat(migrationHarness.sourceConnectorWasActivated())
        .isTrue();
}
~~~

### 37.4. Positive operational test

A migration could drop all data and still pass negative tests. Test that authorized orders remain accessible, field mappings are accurate, tenant references are not mixed, and required retention records remain intact.

### 37.5. Fail when collector is off

If the target sink/connector does not run, absence of markers does not prove field filtering. Check activation canaries and expected positive source/target record counts.

### 37.6. No real data leakage in CI

Use fake data/protected sandboxes; do not print full source rows or production tokens in assertion failure output.

## 38. Matrix of 90 Legacy data discovery test scenarios

The table below is a **test specification** for synthetic fixtures/approved test sources, not production execution results.

| ID | Scenario | Expected outcome |
|---|---|---|
| LD01 | Source present in CMDB but not in catalog | Independent discovery gap |
| LD02 | Scanner lists only 14/18 DB instances | Partial coverage; not 100% |
| LD03 | Metadata connector receives 403 | PERMISSION_DENIED, not empty source |
| LD04 | Connector times out during pagination | PARTIAL, bounded retry |
| LD05 | Scan job crashes mid-run | Health fail, no false clean |
| LD06 | Synthetic unlabeled canary created in sandbox | Detector/finding pipeline activated |
| LD07 | Crawler uses read-only metadata role | No raw rows downloaded |
| LD08 | Scanner requests out-of-scope production `SELECT *` | Deny and review |
| LD09 | Approved bounded sample | Only approved fields/rows |
| LD10 | Content sample enters general ticket | Privacy-safe evidence gate fail |
| LD11 | New table has `customerTaxId` | Schema drift/classification review |
| LD12 | New dynamic JSON key lacks label | UNLABELED finding |
| LD13 | NULL label interpreted as PUBLIC | Fail-open test FAIL |
| LD14 | Legacy PUBLIC label from old taxonomy | Mapping review |
| LD15 | Detector misflags `orderRef` as national ID | Target-specific FP review |
| LD16 | Realistic synthetic sensitive ID positive | Detector positive still works |
| LD17 | Unknown field sent raw to vendor | Target gate denies |
| LD18 | Owner reference points to departed employee | Owner recovery/fallback |
| LD19 | Technical DBA self-assigned as business owner | Authority review |
| LD20 | Asset has no confirmed purpose | Quarantine/review disposition |
| LD21 | Database view includes fields from raw table | Both representations inventoried |
| LD22 | Materialized view acts as historical copy | Copy graph and retention |
| LD23 | Read replica has broad reporting permissions | Effective grants finding |
| LD24 | RLS hides tenant B from app role | Visibility limitation recorded |
| LD25 | Scanner superuser result used to certify app role | Role-specific test required |
| LD26 | Stored procedure creates scheduled CSV export | Lineage/recipient tracked |
| LD27 | CSV on SFTP outside data catalog | Shadow recipient finding |
| LD28 | Old SMB share allows anonymous/broad read | Exposure triage |
| LD29 | OCR on PDF fabricates fake ID | Extractor quality review |
| LD30 | PDF attachment contains sensitive synthetic marker | Positive content detection |
| LD31 | Nested zip contents skipped | Partial/uninspected count |
| LD32 | Old file modified date treated as expired retention | Invalid oracle |
| LD33 | Object key has old version with raw PII | Version-aware inventory |
| LD34 | Cloud bucket replica in region B | Replication edge recognized |
| LD35 | Cold archive retrieval creates temporary copy | Temporary access/cleanup |
| LD36 | EBCDIC layout parsed with wrong encoding | Synthetic round-trip FAIL |
| LD37 | COMP-3 decimal loses precision during conversion | Business fidelity FAIL |
| LD38 | COBOL copybook uses REDEFINES | Layout version review |
| LD39 | Mainframe nightly job sends partner file | Scheduler lineage edge |
| LD40 | Orphan copybook without business dictionary | Unknown semantics/review |
| LD41 | WAL/PITR cataloged but content unavailable | ATTESTED/UNKNOWN bounds |
| LD42 | Backup operator holds broad DOWNLOAD | Separate restore/download policy |
| LD43 | DR restore brings back old revoked role | Current IAM reconcile |
| LD44 | DR restore returns deleted subject record to serving | Resurrection prevention FAIL |
| LD45 | Immutable backup cannot delete granularly | Residual policy evidence |
| LD46 | Primary DB deleted but search still serves | Per-target cleanup pending |
| LD47 | Cache stale after deletion | Invalidation/generation gate |
| LD48 | CDC before-image exported to analytics | Restricted landing enforcement |
| LD49 | Shared broker topic delivers tenant B to A | Raw delivery isolation FAIL |
| LD50 | Consumer drops B after poll | Not proof of no disclosure |
| LD51 | DLQ contains old raw personal payload | Broker/copy retention finding |
| LD52 | Old events replay deleted records | Tombstone/current restriction gate |
| LD53 | Snapshot + CDC duplicate records | Idempotent dedup tests |
| LD54 | Out-of-order CDC deletes and inserts | Current state reconciliation |
| LD55 | New event schema adds `phoneNumber` | Reviewed fieldset version gate |
| LD56 | ETL rename strips RESTRICTED label | Lineage label propagation FAIL |
| LD57 | Hash output automatically treated as PUBLIC | Linkability review |
| LD58 | Aggregate group contains a single subject | Disclosure risk review |
| LD59 | Raw warehouse staging excluded from catalog | Separate asset/copy finding |
| LD60 | Manual notebook CSV outside scheduled ETL | Shadow export/owner review |
| LD61 | Logs capture Authorization header | Safe logging failure |
| LD62 | Test clone labeled synthetic but prod-derived | Provenance fail |
| LD63 | Fully generated synthetic test fixture | Approved safe QA path |
| LD64 | Vendor inference feature approved, training not | Separate purpose review |
| LD65 | SaaS internal backup not directly observable | Scoped assurance/UNKNOWN |
| LD66 | SFTP recipient contract expired | Transfer purpose review |
| LD67 | Overbroad scanning with READ_ALL | Least privilege violation |
| LD68 | Scanner logs raw sample and token | Self-leak test FAIL |
| LD69 | Two files share hash but owners/holds differ | Do not auto-delete copy |
| LD70 | Filename includes subject ID | Metadata sensitivity handling |
| LD71 | Closed case under active legal hold | Scoped preserve/restrict |
| LD72 | Historical archive lacks current purpose | Retention/legal review |
| LD73 | Cutover wrongly resets retention clock | Anchor preservation FAIL |
| LD74 | Migration selects `SELECT *` | Fieldset minimization gate FAIL |
| LD75 | Minimal approved order status projection | Positive business migration PASS |
| LD76 | Target receives `customerTaxId` outside approved fields | Deny/error |
| LD77 | Target schema diverges after approved change | Re-review before transfer |
| LD78 | Target tenant fallback mixes A and B | Cross-tenant integrity FAIL |
| LD79 | Approved record reference survives transformation | Positive fidelity PASS |
| LD80 | Decimal conversion rounds money unexpectedly | Numeric fidelity FAIL |
| LD81 | Data moved without actual recipient grant | Migration egress deny |
| LD82 | Partial scanner run reported as 100% success | Coverage report FAIL |
| LD83 | Source disappears for one scan due to timeout | Do not auto-remove inventory |
| LD84 | Approved disposition changed after run start | Effective decision/time test |
| LD85 | Missing owner marked EXCLUDE_WITH_DECISION | Authority gate FAIL |
| LD86 | Migration job retry duplicates external export | Idempotency/side-effect FAIL |
| LD87 | Policy DENY prevents raw external transfer | Unauthorized sink empty |
| LD88 | Deny-all breaks legitimate order flow | Positive continuity FAIL |
| LD89 | Post-cutover legacy SFTP still publishes old CSV | Retirement monitoring finding |
| LD90 | Old system decommissioned after verified targets | Scoped closure evidence |

### 38.1. Test data must be synthetic

Do not probe for cross-tenant vulnerabilities by querying real customers outside authorization. Seed `DEMO_TENANT_A`/`B` and fake markers in an isolated environment; keep identities/policies realistic enough to validate semantics.

### 38.2. Negative tests must not PASS simply because source/sink is off

If the target does not receive the forbidden marker because the migration job never ran, the test must fail activation. Pair with positive records/control events on the same source/target.

### 38.3. Not applicable differs from unverified

Without a mainframe, LD36–40 may be `NOT_APPLICABLE` with source inventory evidence. With a mainframe lacking access authorization, they are `NOT_RUN`/`UNKNOWN`, never `PASS`.

### 38.4. Target-based test oracles

Approved migrations intentionally drop some columns, so strict source/target byte equality is the wrong test. Ground truth must verify approved expected fields/records/transform behavior and required retained data.

### 38.5. Backend-specific tests

RLS, CDC, object versioning, tape recovery, and SaaS deletion have engine/provider-specific semantics. Pseudocode/mocks are not certification of real backends.

### 38.6. Matrix scope

90 cases are a starting point. When source inventory changes or an incident occurs, add risk-based regression and versioned test cases rather than treating a single `PASS_ALL` run as permanent.

## 39. Gherkin: testing scoped discovery, classification, and migration

~~~gherkin
Feature: Discover legacy data without creating new privacy exposure

  Scenario: A metadata source missing from the catalog is discovered
    Given an approved independent source inventory includes LEGACY_DB_A
    And the governance catalog has no entry for LEGACY_DB_A
    When metadata-only reconciliation runs
    Then a missing-source finding is created
    And no raw record contents are copied to the general catalog

  Scenario: An unreachable source is not reported as clean
    Given a legacy data connector has insufficient permissions
    When a scheduled discovery cycle executes
    Then the source is marked permission denied or partially observed
    And its unknown contents are not counted as classified

  Scenario: An approved synthetic canary confirms scanner health
    Given an isolated synthetic database has a new unclassified field
    When the approved discovery scanner runs
    Then its metadata creates a finding in the test queue
    And scanner health reports successful end-to-end observation

  Scenario: Unknown classification cannot authorize external migration
    Given an asset has a field without approved classification
    And a migration plan does not include that field
    When the migration worker attempts target extraction
    Then the unknown field is not transferred
    And a safe review finding identifies the source field reference

  Scenario: A source-side minimal projection preserves functionality
    Given a synthetic legacy order contains required status fields
    And unrelated contact and secret markers
    When an approved order status migration runs
    Then the target has the required order reference and status
    And no unrelated marker reaches the target or external sink

  Scenario: A user cannot approve a migration by self labeling
    Given a migration request supplies classification PUBLIC in a header
    And the authoritative catalog requires data owner review
    When the request is evaluated
    Then the client-provided label is not authoritative
    And unapproved export is denied or deferred

  Scenario: A retained backup is not treated as wiped
    Given a historical backup contains prior source data
    And the backend cannot verify granular physical deletion
    When post-migration disposal evidence is compiled
    Then backup residual scope remains recorded
    And primary deletion is not represented as universal erasure

  Scenario: A restore cannot reintroduce deleted records
    Given a synthetic record was deleted after the backup snapshot
    And the current deletion ledger prohibits serving it
    When a historical snapshot is restored into an isolated environment
    Then current restrictions are reapplied
    Before any restored service or export is enabled

  Scenario: A legal hold applies only to authorized records
    Given a scoped legal hold covers ticket A1
    And ticket A2 has no hold and its retention expired
    When the lifecycle plan is evaluated
    Then A1 is preserved with restricted ordinary access
    And A2 follows the separately approved disposition

  Scenario: Retrying migration does not duplicate records
    Given a migration batch has an immutable run reference
    And a transient network error occurs after target ingestion
    When the worker retries the same batch
    Then no duplicate target records or outbound deliveries are created
    And partial and final outcomes remain auditable

  Scenario: An old broker topic cannot leak tenant data after cutover
    Given a legacy raw topic includes tenant B records
    And a test consumer is authorized only for tenant A
    When the consumer attempts to read the raw topic
    Then tenant B bytes are not delivered to that consumer
    And an approved status-only channel remains functional

  Scenario: A new schema revision triggers renewed scope review
    Given an approved migration plan covers source schema version V1
    When the source introduces a new sensitive field in version V2
    Then migration does not silently include the field
    And the change is routed to the authorized owner review workflow

  Scenario: A false-positive classifier finding is reviewed narrowly
    Given a synthetic order reference resembles a national identifier
    And the reviewed semantics identify it as an order reference
    When the identifier-specific detector flags it
    Then the finding can be reviewed as target-specific false positive
    And unrelated personal data controls remain in force

  Scenario: Cutover closure requires scoped runtime evidence
    Given target data is approved and successfully tested
    And a legacy SFTP export job remains active
    When the migration closure workflow evaluates residual sources
    Then the unsafe remaining export prevents full closure
    And verified target paths are recorded separately from legacy gaps
~~~

### 39.1. Gherkin is not already executed tests

Step definitions wired to the real source registry, source metadata connector, catalog, target writer, broker ACL, test recovery sandbox, and policy decision engine are required; an `ALWAYS_SUCCESS` mock detector does not prove coverage.

### 39.2. Activation matters

Before claiming "no data leaked", prove the source scanner, migration worker, and test recipient actually ran using a synthetic positive control. Do not accept absence of data from a disconnected sink as `PASS`.

### 39.3. Permissions and environment

Run tests only in authorized sources/sandboxes; do not use real customer PII, real vendor credentials, or indiscriminate production tape restores.

### 39.4. Evidence scope

An object version listing test does not prove provider-managed internal backups. Report checked boundaries, source version, source count, and unverified paths.

## 40. CI/CD, change gates, and migration release criteria

### 40.1. Changes that should trigger review

| Change | Required gate |
|---|---|
| New source system/schema/table | Inventory and owner discovery |
| New field/JSON variant | Classification and necessity |
| New ETL/scheduled report | Lineage/recipient |
| New CDC topic/consumer | Audience and replay restrictions |
| New file share/bucket/region | Access/replication review |
| New vendor/model integration | Purpose, terms, fieldset |
| Source retention policy update | Anchor and hold review |
| Backup/recovery architecture change | Restore/delete/DR tests |
| New data subject deletion | Tombstone and target cleanup |
| New migration target view/field | Purpose and approved fieldset |
| New test/staging clone | Sanitization/provenance |
| Connector library change | Parser and inventory coverage regression |
| Incident or audit finding | Targeted discovery and remediation |
| New compliance or contract condition | Authorized legal review |

### 40.2. CI release flow

~~~mermaid
flowchart LR
    C["Migration code/schema/source change"] --> I["Independent inventory diff"]
    I --> P["Approved purpose and fieldset revision check"]
    P --> S["Synthetic positive/negative privacy tests"]
    S --> Q["Data quality, encoding and lineage tests"]
    Q --> E["Target ACL, egress and lifecycle tests"]
    E --> G{"Critical gates passed?"}
    G -- "No or unknown high risk" --> X["Defer, restrict or approved exception"]
    G -- "Yes" --> D["Controlled migration run"]
    D --> M["Runtime drift, source health and residual copy monitoring"]
~~~

### 40.3. Do not rely solely on Git

Manual SFTP uploads, console object uploads, vendor feature toggles, and DBA scripts can occur outside CI. Runtime source discovery/reconciliation remains necessary.

### 40.4. Evidence and contract

Each release should record source snapshot/schema, approved `decisionRef`, policy/transform version, `migrationRunRef`, tests and sinks, unresolved sources, and cutover/rollback authority.

### 40.5. Missing catalog is not default `ALLOW`

If the approved purpose/label registry is unavailable, do not copy the full source dataset just to avoid disruption. Use an authorized safe fallback, restrict/defer sensitive target egress, and alert on connector health.

### 40.6. Do not test only confidentiality

Record counts, key integrity, business status correctness, financial numeric precision, and recoverability are also critical gates. Minimization must not cause required business records to vanish.

### 40.7. Exception releases

If data must migrate with partial owner evidence for continuity, the authority may grant a narrow/restricted staging exception when law and policy permit; record expiry, compensating controls, no external serving, and follow-up owner.

## 41. Runbook W1: pre-discovery readiness

### 41.1. Preflight checklist

1. Define the business migration objective, owner, and data protection review.
2. Approve the list of in-scope sources and environments.
3. Build an independent system inventory; reconcile CMDB, job schedules, and cloud accounts.
4. Identify potentially sensitive data categories and incident handling.
5. Select metadata-only connectors, trusted identities, timeboxes, and source permissions.
6. Check source resilience: peak load, query limits, maintenance windows.
7. Finalize the content-inspection approval workflow—no arbitrary raw sampling.
8. Define normalized asset/field IDs and protected locator storage.
9. Define labels, purpose registry, data owner recovery, and retention/hold refs.
10. Prepare synthetic canaries and health tests for connectors.
11. Define IAM, retention, and no-raw-logging rules for scan findings/evidence.
12. Set SLIs/coverage denominators, known unreachable sources, and escalation paths.

### 41.2. Testing metadata readability

A safe schema-reading test can verify connector operation. Do not assign full privileges or run `SELECT *` just to be sure permissions work.

### 41.3. When the owner is still unknown

Mark `OWNER_UNKNOWN` with a fallback governance queue and restrict access. Do not let teams find someone to "quick-sign" without authority.

### 41.4. When a source lacks a metadata interface

Plan to read copybooks/data dictionaries/approved config exports or use a protected source-specific tool; do not force an unsupported parser to scan raw files.

### 41.5. W1 outputs

~~~text
Approved source and connector registry
Scoped identity and maintenance budget
Source and data-flow inventory baseline
Discovery rules and finding taxonomy
Protected evidence store
Synthetic activation canaries
Unknown/partial source handling
Owner, privacy, legal and security escalation paths
~~~

## 42. Runbook W2: executing scans and triage

### 42.1. During the scan

1. Verify identity/grants and scope version before starting.
2. Enumerate source metadata using approved connectors.
3. Snapshot schema/asset versions and connection health.
4. Normalize assets/fields/permissions/replication metadata.
5. Detect new/removed/renamed fields and unknown owners.
6. Reconcile classification labels, purposes, and retention/holds.
7. Recover candidate lineage from scripts/jobs, runtime edges, and owner evidence.
8. Create safe findings for unknown classifications, external recipients, and bad ACLs.
9. If sampling is needed, request bounded protected authorization and log scope.
10. Do not write raw row values/credentials into general logs/tickets.
11. Respect backpressure; stop/quarantine the scan if the I/O budget is exceeded.
12. Report `HEALTHY`/`PARTIAL`/`UNREACHABLE`, skipped/truncated counts, and end time.

### 42.2. After the scan

- Compare asset totals against the independent inventory.
- Distinguish discovered metadata, reviewed labels, fully inspected samples, and unknowns.
- Assign owners/priorities; do not treat candidate labels as authoritative automatically.
- Reconcile duplicates/lineage without auto-deleting files.
- Build a disposition queue for migration/retention/legal review.
- Verify discovery canaries and the alerting pipeline.
- Update source/version snapshots with history.
- Report uninspected data, denied permissions, and follow-up items.

### 42.3. Safe finding example

~~~json
{
  "findingRef": "DEMO_DISCOVERY_FINDING_A",
  "sourceRef": "LEGACY_SOURCE_A",
  "assetRef": "LEGACY_ASSET_123",
  "fieldPath": "support.extraInfo",
  "issueType": "UNCLASSIFIED_FIELD",
  "candidateDataClass": "REVIEW_REQUIRED",
  "severity": "HIGH",
  "scannerHealth": "HEALTHY_METADATA_ONLY",
  "ownerRef": "OWNER_PENDING",
  "rawValuesIncluded": false
}
~~~

### 42.4. Do not jump to a breach conclusion

An unclassified field or public-link candidate is a risk signal; external disclosure requires evidence. However, exposed high-risk assets may require immediate interim containment per the authorized incident process.

### 42.5. Sample and false-positive handling

A DLP hit on `orderRef` may be false for the target rule while the data remains linkable; update reviewed semantics and preserve other labels. Do not delete a finding solely because of one regex false match.

## 43. Runbook W3: migration approval, cutover, and rollback

### 43.1. Before migration execution

1. Freeze the reviewed source schema/snapshot within decision scope.
2. Verify approved fieldset, target purpose, recipient, class, owner, and legal hold/retention.
3. Lock migration `runId`, data transform/version, batch/incremental plan, and checkpoint.
4. Check source/target IAM, encryption, auditing, and no unapproved external egress.
5. Run synthetic negative/positive/encoding tests and activation canaries.
6. Confirm valid cutover/rollback authority and operating window.
7. Define lifecycle for temp staging/queues/logs/backup copies.
8. Prepare per-target reconciliation, deletion restrictions, and DR plans.

### 43.2. During migration

- Use approved projections, never full source entity serialization.
- Record start time/snapshot ID/metadata-only progress.
- Apply current field classifications/target access policies.
- Validate batch checksums/counts against the exact fieldset and record scope.
- Retry idempotently; mark partial rather than creating duplicate events.
- Do not enable external target serving before safety/functional gates pass.
- Monitor I/O budget, error queues, data quality, and unexpected columns.

### 43.3. Pre-cutover gate

~~~text
Required business records migrated/reconciled
Forbidden fields omitted from target and exports
Target tenant/resource isolation tested
Source/target classification and purpose mapping current
Active retention/legal hold decisions preserved
Deletion and restriction ledger replayed/reconciled
CDC lag/replay checkpoint within approved bounds
Actual target test sinks activated
Error/log/DLQ markers inspected with synthetic fixtures
Rollback and recovery procedures approved
Remaining legacy copies and operators recorded
~~~

This is an illustrative description of gates, not an auto-enforcing configuration. Real gates must specify owners, evidence, pass/fail criteria, and system-specific thresholds.

### 43.4. After cutover

- Redirect approved clients to the target; verify expected operations.
- Restrict legacy writes/exports per plan.
- Monitor shadow clients, old SFTP jobs, orphaned users, and recipient traffic.
- Check delayed CDC/DLQ events do not create stale sensitive copies.
- Reconcile source/target asset graphs and current restrictions.
- Do not delete mandatory archives before retention/hold review.
- Track residual backups, vendors, read replicas, and test clones.

### 43.5. Rollback is a controlled reverse migration

If falling back to the legacy DB is necessary, current IAM/labels/deletions/consents must still apply. Do not reopen broad service accounts, old public shares, or previously deleted data due to an operational emergency.

### 43.6. Partial success must not be called full completion

If target orders are correct while an old shared export remains active, technical target migration may be `SUCCESS` in a narrow scope while legacy retirement status is `PENDING`/`PARTIAL`. Dashboards keep these states separate.

## 44. Runbook W4: handling incidents and unexpected data sources

### 44.1. Warning signs to watch for

- Metadata crawler finds a public share with customer CSVs.
- A legacy DB role returns raw data across tenants.
- A migration job exports a forbidden field to a vendor.
- A scanner stores real samples in a general log.
- Old SFTP batch jobs keep sending after cutover.
- New target API returns personal data hidden in the source UI.
- Old backup restored with revoked credentials/deleted subjects.
- Unregistered analytics export/AI data pipeline discovered.
- Retention job selects records under legal hold for deletion.
- CDC replays records that are no longer eligible.

### 44.2. Triage and containment

1. Confirm source, type, scope/owner, timestamp, and expected processing.
2. Do not copy additional raw values to describe the issue; use protected evidence.
3. If credible unauthorized disclosure occurred, escalate to the security/privacy incident owner.
4. Block unsafe egress/access/jobs under authority; avoid unnecessary loss of business continuity.
5. Determine confirmed vs possible exposure, recipients, and copy graph.
6. Check affected credentials/keys; rotate/revoke upon exposure.
7. Preserve scoped evidence and legitimate holds.
8. Fix policy/connector/serializer/transform/source permission root causes.
9. Verify synthetic paired positive/negative tests at actual boundaries.
10. Assess historical copies, provider duties, backup residuals, and deletion restrictions.
11. Report verified, attested, partial, unknown states, and an accurate timeline.
12. Feed lessons learned into inventory rules, runbooks, CI, and owner/RACI.

### 44.3. Do not automatically conclude every finding is a breach

An unlabeled file may never have been accessed without authorization. A public object whose access logs show external downloads is a different case. Investigate facts; keep interim restrictions when risk is high.

### 44.4. Scope-aware legal response

Notification duties, evidence preservation, legal holds, DSARs, or contractual remedies depend on jurisdiction and facts. Privacy/legal authorities decide rather than applying a universal deadline to every event.

### 44.5. Do not disable detectors to stop an alert storm

Reduce duplicate findings, improve metadata mapping, source context, and time-bound exceptions; do not globally disable checks and mask real leaks.

### 44.6. Recovery evidence

If the target is repaired while an old exported CSV still sits at a vendor, evaluate retention/cleanup separately. "Issue fixed in code" does not complete copy remediation.

## 45. Case study: modernizing an orders platform from legacy systems

### 45.1. Context

A hypothetical platform has:
- Legacy on-prem SQL Orders DB.
- COBOL-like batch settlement files.
- Weekly CSV export on an SMB share.
- SFTP to a delivery partner.
- Old ETL to a BI warehouse.
- Kafka-like CDC/event archive.
- Object storage backups/versioning.
- CRM SaaS support tickets and attachments.
- A test/staging DB restored from production years ago.
- New Spring Boot + cloud database + event gateway.

All names/IDs/records/providers are **synthetic**, describing no real customer or organization.

### 45.2. Business objectives

Migrate order status, necessary settlement history, and valid support workflows to the new platform; reduce overcollection, prevent old raw marketing fields from going to AI/analytics providers, and retire legacy systems under retention/DR policies.

### 45.3. Preliminary discovery

~~~text
Known from architecture:
  LEGACY_ORDERS_DB
  BATCH_SETTLEMENT_FILES
  CRM_TICKETS

Found by independent metadata inventory:
  1 undocumented orders_archive table
  2 old scheduled CSV exports
  1 SMB share under a departed employee
  1 CDC retry topic with raw before-image
  1 test DB restored from production
  1 object storage old version
  1 vendor analytics integration not listed in catalog
  backup tapes with provider-internal contents not inspected
~~~

These are example case results; "found" denotes metadata discovery, not proof that raw values were read or every source was seen.

### 45.4. Data graph

~~~mermaid
flowchart TD
    DB[("Legacy Orders database")] --> JOB["Nightly order report job"]
    JOB --> CSV[("CSV and SMB shared file")]
    CSV --> SFTP["Delivery partner SFTP"]
    DB --> CDC[("CDC and raw replay topic")]
    CDC --> BI["Warehouse raw landing"]
    BI --> KP["KPI exports"]
    DB --> BK[("Backup tape / object snapshots")]
    DB --> TEST[("Old test clone")]
    CRM[("CRM support attachments")] --> AI["Proposed AI summary feature"]
    GOV["Approved fieldset/purpose/retention decisions"] --> DB
    GOV --> BI
    GOV --> AI
    GOV --> SFTP
~~~

### 45.5. Initial discovered fields

| Source/field | Candidate class | Business purpose status |
|---|---|---|
| `orders.orderRef` | INTERNAL_LINKABLE | Needed for status continuity |
| `orders.tenantRef` | INTERNAL_LINKABLE | Needed for isolation |
| `orders.status` | INTERNAL | Needed |
| `orders.contactEmail` | RESTRICTED_PERSONAL | Conditional, review |
| `orders.customerTaxId` | RESTRICTED_PERSONAL | Not needed for status |
| `orders.legacyAuthToken` | HIGHLY_RESTRICTED | Rotate/revoke, no raw migration |
| `orders.oldMarketingScore` | REVIEW_REQUIRED | Unapproved new analytics |
| `orders_archive.oldContact` | UNKNOWN | Retention/owner review |
| `settlement.ledgerAmount` | CONFIDENTIAL | Financial correctness, reviewed |
| `crm.ticketText` | RESTRICTED_PERSONAL | Assigned case support only |
| `crm.attachment` | UNKNOWN | Needs scoped classification |
| `cdc.beforeImage` | INHERITED_RESTRICTIONS | Restricted replay handling |

### 45.6. Required decisions

- Business owner approves the `ORDER_STATUS_CONTINUITY` purpose.
- Data owner verifies identifiers, sensitive fields, and active records.
- Privacy/legal review retention of ledgers, closed tickets, and legal holds.
- Security checks target IAM/tenant isolation and vendor egress.
- Engineering creates minimal projections and transform/CDC gates.
- DR team establishes recovery/old snapshot handling.
- Authorized decision owner approves disposition per source/copy.
- QA verifies business fidelity, minimization, and negative leakage.
- Governance tracks orphan sources and unknown copies.

### 45.7. Illustrative migration plan

~~~text
MIGRATE:
  orderRef, tenantRef, orderStatus, placedAt
  settlement fields necessary for approved reconciliation
TRANSFORM/PROTECT:
  limited delivery contact when actively needed
  case-scoped safe excerpts for support
ARCHIVE_RESTRICTED:
  legally required historical ledger records
  approved hold-preserved records
EXCLUDE/REVIEW:
  oldMarketingScore, orphan attachment datasets
  old CRM exports with unknown purpose
DO_NOT_COPY_RAW:
  legacyAuthToken
  cross-tenant CDC beforeImage to broad topic
DECOMMISSION_WITH_POLICY:
  obsolete shared exports and test clone
BACKUP_HANDLING:
  retain only approved residual window, restrict restore
~~~

### 45.8. Early-version migration defects

1. ETL `SELECT *` transferred `oldMarketingScore` despite the field not being approved.
2. Source schema v2 added `customerTaxId` while the fieldset remained at version v1.
3. Read-only discovery account still held permission to export the raw table due to an old grant.
4. Target Kafka topic was shared across consumers from multiple tenants.
5. Restoring an old backup snapshot resurrected deleted customer records.
6. A reporting view joined tenant keys wrongly when the timezone/identifier converter changed.
7. The test clone was omitted from the retirement inventory.
8. Migration logs wrote raw samples when the parser failed.
9. Delivery SFTP kept running after cutover.
10. Dashboard reported 100% success simply by counting target tables with row counts.

### 45.9. Root causes

- Source inventory relied solely on architecture docs.
- No authoritative fieldset/target policy enforcement.
- Legacy ACL drift and missing owners.
- Copy graph omitted batch/report/SFTP paths.
- Lack of deletion/restoration reconciliation.
- QA checked only "enough rows migrated", not forbidden fields and purpose.
- Metrics lacked a denominator from an independent source inventory.

### 45.10. Remediation measures

~~~mermaid
flowchart LR
    INV["Independent source inventory"] --> DEC["Owner, class, purpose, retention decisions"]
    DEC --> PROJ["Source-side projection and transform"]
    PROJ --> GATE["Target recipient, fieldset and tenant gate"]
    GATE --> MIG["Idempotent scoped ingestion"]
    MIG --> QA["Business fidelity + negative privacy tests"]
    QA --> CUT["Controlled cutover"]
    CUT --> RET["Restrict legacy exports, review residual copies"]
    RET --> MON["Continuous scan health and lifecycle monitoring"]
~~~

### 45.11. Acceptance tests

- Tenant A's Order A and Tenant B's Order B are never mixed.
- Approved status fields hold accurate data after migration.
- Target excludes `customerTaxId`, fake auth tokens, and old scores from the status dataset.
- Forbidden synthetic markers are absent from bodies/headers/logs/DLQ/test sinks.
- Settlement totals/decimals are accurate within approved tolerance.
- CDC replays are idempotent and deletion tombstones prevent resurrection.
- Legal-hold records are preserved in the approved archive with ordinary access restricted.
- Recovered source/target backups apply current IAM/label restrictions.
- Old scheduled SFTP exports are disabled or separately scoped under review.
- Data map lists orphan files and provider internal backups as `PENDING`/`UNKNOWN`.

### 45.12. Illustrative results report

~~~text
Target order status migration: VERIFIED_IN_SYNTHETIC_TEST
Financial fidelity: VERIFIED_IN_APPROVED_TEST_SCOPE
Unapproved fields in target: NOT_OBSERVED_IN_TEST_SINKS
Source inventory coverage: PARTIAL (unreachable archive source)
Legacy SFTP retirement: PENDING
Old test clone deletion: PENDING_AUTHORIZED_CLEANUP
Backup internal bytes: NOT_DIRECTLY_VERIFIED
Provider records: CONTRACTUAL_ATTESTATION_ONLY
Overall privacy closure: PARTIAL_WITH_TRACKED_RESIDUALS
~~~

Do not claim all legacy data has been cleaned up merely because the new target app works properly.

### 45.13. Lessons learned

Discovery is not "scanning to find what to copy", but rather **recovering knowledge about data and obligations**. A successful migration case must simultaneously **keep the exact part needed for business and reduce what is not needed**, without creating new out-of-scope raw copies.

## 46. Difficult cases and hard-to-solve limits

### 46.1. Source no longer has a team who understands the schema

Prioritize historical data dictionaries, old reports/scripts, and protected exploratory sampling; document semantic uncertainty and do not auto-classify using regex alone.

### 46.2. Data that must be retained but should not be served online

It may be archived under a restricted access/hold/retention policy rather than migrating it into the active customer-facing database.

### 46.3. Data already sent to a vendor without an inventory API

Contracts/contacts/assurances and known transfer records can help identify copies. Record `UNKNOWN` for internal retention if direct inspection is impossible; do not conclude deletion is complete.

### 46.4. Mainframe and cloud parsers yield different results

Test synthetic record layouts across encodings/field widths, packed decimals, and timezone/normalization; do not overlook rounding that causes obligation/business discrepancies.

### 46.5. Deduplication can destroy evidence

Deleting a duplicate file by hash match without considering legal holds or recipient ownership may delete a required record or leave external copies unaddressed. Review copy-specific obligations.

### 46.6. Data constrained by cross-tenant/shared IDs

Old systems may use global customer IDs; targets require reliable tenant bindings. Test joins, ACLs, and migration transforms rather than picking a default tenant when mapping is unclear.

### 46.7. Legal hold when retention has expired

A hold can override cleanup within its approved scope; preserve the exact subset without opening ordinary access. Once the hold is released, re-evaluate disposition per policy.

### 46.8. Scanners produce FP or FN

A "12-digit order code" may be a false-positive national ID; a free-text note holding rare PII may be missed. Test both hard negatives and sensitive positives against an approved oracle.

### 46.9. Availability of legacy systems

A critical OLTP system cannot endure full scans. Metadata snapshots, protected replicas, low-impact scheduling, or asset-owner exports may be better, with explicit visibility limitations.

### 46.10. Failed cutover requiring rollback

Current deletion/restriction state and updated provider approvals must be enforced on rollback; never arbitrarily re-enable old broad exports/credentials.

## 47. Common mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Legacy means no longer used | Losing mandatory records | Usage/purpose/retention review |
| Catalog is complete so skip scanning | Shadow assets remain | Independent discovery |
| Connector returning 0 rows means empty | Permission/health error | Health states |
| Scanning only current object versions | Old raw copies remain | Version-aware inventory |
| Old file `modifiedAt` = expired retention | Wrong anchor/holds | Authorized lifecycle review |
| Migrate everything to be safe | Overcollection/exposure | Approved minimal fieldsets |
| Do not migrate = must delete | Hold/retention violation | Separate disposition |
| SQL `SELECT *` for speed | Raw PII/secrets copied | Source-side projection |
| Metadata crawler keeps DBA superuser forever | Blast radius | Scoped read-only roles |
| Scanner sends raw samples to tickets | Secondary disclosure | Safe evidence refs |
| One regex hit = approved RESTRICTED | False positives | Owner/semantic review |
| No regex hit = no PII | False negatives | Ground truth/sampling |
| Hash = anonymous | Linkability | Disclosure review |
| Data class = purpose | Wrong-use risk | Independent purpose gate |
| READ_UI = EXPORT_ALL | Egress bypass | Action-specific policy |
| Status 200 = migration good | Wrong/excess data | Positive+negative tests |
| Equal row counts = sufficient | Forbidden fields still present | Fieldset and side-effect tests |
| Different row counts = migration fail | Minimization intentionally excludes | Correct oracle |
| Drop old data owner on move | Orphaned lifecycle | Owner succession |
| RLS at API = DB backups protected | Privileged bypass | Role/DR tests |
| Kafka consumer drops after poll = safe | Raw delivered | Producer/ACL segregation |
| Non-idempotent migration retries | Duplicate rows/events | RunId/checkpoints |
| Not reconciling deletes on replay | Resurrection | Current tombstones |
| Test clone named TEST is safe | May hold raw prod | Provenance/sanitization |
| Full backup restore for discovery | Creates new raw copy | Enclave/approved snapshot |
| Backup ACK = physical erase | Unsupported claim | Tiered evidence |
| Forgetting logs/telemetry | Raw secrets remain | Failure-path discovery |
| Provider agreement covers all features | New AI/training purpose | Service-specific review |
| No owner defaults to PUBLIC | Under-protection | Unknown/restrict/review |
| Unknown sources dropped from denominator | False green metrics | Report visibility gaps |
| Modifying legal hold to hit cleanup KPI | Preservation violation | Authority checks |
| API code fix = old SFTP disabled | Hidden transfer persists | Source/copy graph |
| Cutover done so delete whole source | DR/records risk | Retirement runbook |
| Rollback trusts old IAM/labels | Revoked rights reopened | Current policy reconcile |
| Mock-only QA becomes production proof | Untested backend | Actual sink/role tests |
| Scanner did not run so 0 leaks | False pass | Activation canary |
| Logging full schema secrets in dashboards | New inventory risk | Metadata least privilege |
| Not versioning decisions | Cannot trace authority at T1 | Temporal decision records |
| Change releases ignore runtime drift | Manual exports remain | Continuous reconciliation |
| Reporting only % migrated | Hidden overcollection | Minimization/retention metrics |

## 48. Practical exercise: creating a discovery plan for a legacy platform

**Context:** A learning-commerce platform must migrate from a legacy monolith + SQL Server-like Orders DB + batch reports to Spring Boot/cloud. The system includes file shares, partner SFTP, an old BI dashboard, CRM tickets, object backups, and a staging clone from production.

### 48.1. Tasks

1. List at least 12 asset/copy categories that may hold personal/confidential data.
2. Select independent sources to cross-check inventory.
3. Design a metadata-only service identity with scope/timebox.
4. Establish a data owner recovery workflow for orphan shares.
5. Create 2 synthetic tenants and at least 4 sensitive/unknown fields.
6. Design a schema/field/classification catalog.
7. Describe lineage source→ETL→warehouse→CSV→partner.
8. Separate backup/DR copies from active datasets.
9. Create a bounded content sampling plan when metadata is lacking.
10. Distinguish classification candidates from approved owner labels.
11. Define migration purpose and a necessity matrix for order status.
12. Propose `MIGRATE_MINIMAL`, `ARCHIVE`, `REVIEW`, and `DELETE` candidates and authorities.
13. Write SQL registries for sources, assets, fields, lineage, and decisions.
14. Build a YAML policy for unknown-field rejection and evidence states.
15. Write pseudocode for a migration gate keyed to an approved fieldset.
16. Test cross-tenant wrong joins and forbidden field leaks.
17. Test that CDC replays do not resurrect deleted records.
18. Test old CSV/SFTP jobs after cutover.
19. Build a coverage dashboard incorporating unreachable sources.
20. Write a rollback/retirement runbook covering holds/retention and provider `UNKNOWN`.

### 48.2. Suggested answer

~~~text
Inventory:
  source schemas, fields, views, ETL, object versions
  SMB share/SFTP, CDC/DLQ, test clone, logs, backups
  CRM SaaS and provider-managed copies with limitations

Safety:
  metadata-first and scoped sampling
  read-only discovery identities
  synthetic test markers, no raw dashboard data
  UNKNOWN/UNLABELED -> restricted review

Decision:
  active order status -> migrate minimal fields
  old marketing score -> exclude/review
  settlement ledger -> controlled restricted archive
  old test clone -> sanitized cleanup under authority
  provider backups -> scoped attestation/unknown

Verification:
  approved fields present and correct
  forbidden fields absent from target/logs/exports
  tenant isolation, decimal/encoding fidelity
  replay deletion tombstones, no stale access
  legacy SFTP retirement and backup residuals

Reporting:
  explicit scope/denominator/owner
  observed vs configured vs attested
  unresolved sources and next actions
~~~

### 48.3. Acceptance criteria

- Do not rely solely on the existing catalog.
- Do not open raw data out of scope.
- Every orphan asset has a fallback owner/triage path.
- Classification/purpose/retention decision versions exist.
- Schema-specific fieldsets and source-to-target lineage exist.
- Migrate only needed data, not copy-all.
- Both positive business functions and negative privacy controls pass.
- CDC/DR replays do not resurrect validly deleted records.
- Legacy source/copy retirement has per-target evidence.
- Unknown/third-party/provider limitations are reported honestly.

## 49. Legacy data discovery implementation checklist

- [ ] Business migration purpose and accountable owner are defined.
- [ ] Source inventory is independent of existing catalogs.
- [ ] Legacy DBs, views, replicas, and stored procedures are checked.
- [ ] Mainframe/copybooks/fixed-width layouts and encodings are examined where present.
- [ ] File shares, SFTP, archived reports, and desktop exports are scoped.
- [ ] Object versions/replicas/storage tiers are inventoried.
- [ ] Backups, tapes, PITR, and DR copies have lifecycle owners.
- [ ] CDC/topics/replays/DLQs and schemas have audience classifications.
- [ ] Logs, APM, error payloads, and support attachments are reviewed.
- [ ] Test/dev/staging clones have provenance and are synthetic-first.
- [ ] Third-party/SaaS copies, subprocessors, and terms are documented.
- [ ] Unknown/unreachable sources are included in coverage gaps.
- [ ] Discovery principal holds permissions strictly within approved scope.
- [ ] Shared root/DBA credentials are avoided unless necessary.
- [ ] Scanners enforce bounded time/rows/bytes and a source load budget.
- [ ] Metadata-first precedes content inspection.
- [ ] Raw content sampling has authorization and a protected environment.
- [ ] Raw production samples are never sent to unapproved AI/OCR tools.
- [ ] Findings/dashboards contain no PII/secrets.
- [ ] Scanner health, permission errors, and truncated scans are measured.
- [ ] Synthetic end-to-end activation canaries exist.
- [ ] Asset/field IDs are stable and avoid raw subject identifiers.
- [ ] Owners, purposes, and retention have verification.
- [ ] Unlabeled/`UNKNOWN` never defaults to `PUBLIC`.
- [ ] Label candidates and approved labels are distinguished.
- [ ] Legacy taxonomy is reconciled with current policy.
- [ ] Lineage/transforms/copies capture evidence kinds and versions.
- [ ] Hashes/aggregates/tokenizations are evaluated for linkability.
- [ ] Risk triage covers public shares and high-impact data.
- [ ] Outdated file timestamps are not treated as expired retention.
- [ ] Data needing lawful retention is not deleted simply due to exclusion.
- [ ] Dispositions cover migrate/transform/archive/delete/review.
- [ ] Every disposition has an authority and approval reference.
- [ ] Target recipient/purpose/fieldset are checked before egress.
- [ ] Source-side projection replaces `SELECT *` when full data is unneeded.
- [ ] Schema drift/unknown fields trigger re-review.
- [ ] Target IAM/RLS/tenant isolation are tested in practice.
- [ ] Decimal/timezone/encoding/batch integrity have positive tests.
- [ ] Forbidden sensitive fields are absent from targets/raw logs.
- [ ] Test harnesses verify source/target sinks are actually active.
- [ ] Migration run IDs, checkpoints, and retries are idempotent.
- [ ] Late/replayed CDC events respect deletions/tombstones.
- [ ] Retention time anchors do not automatically reset on migration.
- [ ] Legal holds have defined scope, authority, and restrictions.
- [ ] DR restores apply current labels/permissions/deletion states.
- [ ] Old SFTP/export/cache/search copies have retirement plans.
- [ ] Third-party backups document residual windows/attestations/unknowns.
- [ ] Physical erasure is never claimed without verification.
- [ ] Cutover/rollback have an authorized decision owner.
- [ ] Negative leaks and positive business workflows are both checked.
- [ ] Source/field inventory coverage denominators exist.
- [ ] `PARTIAL`/`UNKNOWN`/`NOT_RUN` are not counted as `PASS`.
- [ ] Findings/exceptions have owners, expiry, and re-review triggers.
- [ ] An incident runbook exists for exposures found during discovery.
- [ ] Evidence preserves privacy and uses opaque refs.
- [ ] This lesson is technical authoring, not standalone content QA or production certification.

## 50. Summary

**Legacy data discovery** is the step of restoring understanding about data residing in systems that may have been forgotten, lack owners, or have out-of-date documentation. Good discovery does not merely enumerate tables/files; it delivers an **asset/field/copy/lineage map, classification and purpose, processing rights, retention, risk, migration dispositions, and evidence** that prevents both losing required data and overcollection.

Ten core principles:

1. **Discover from independent sources.** Existing catalogs are insufficient as an inventory denominator; reconcile CMDBs, jobs, buckets, shares, vendors, and backups.
2. **Metadata-first.** Do not full-export sensitive data just to know it exists; use bounded protected sampling when needed with authority.
3. **Separate discovery from approval.** A discovered asset is not yet approved for migration, sharing, or AI training.
4. **Resolve owner/purpose/label/retention.** `Unknown` does not default to `PUBLIC`; orphan data goes to a fallback governance queue.
5. **Track copies and lineage.** Views, CDC, logs, SFTP, backups, test clones, and SaaS still retain data even after the primary source changes.
6. **Minimize before transferring.** Migrate approved fields/records per purpose; do not use "copy all" as the default solution.
7. **Protect both accuracy and confidentiality.** Required business values must be accurate; forbidden raw fields must never reach targets/recipients.
8. **Design for time.** Schema drift, snapshots, CDC replay, deletion tombstones, legal holds, and rollbacks must preserve current restrictions.
9. **Measure honestly.** Partial scans, unreachable sources, and provider internals must not turn into 100% green; document denominators and evidence scope.
10. **Close only within verified scope.** Completed migration does not mean legacy data/copies are erased or external recipients are clean.

**Remember:** When a migration project asks **"can we copy all legacy system data to the new platform so we don't miss anything?"**, a responsible answer begins with **"which sources do we know exist, who is accountable for each source, which data is genuinely needed for an approved purpose, which labels/retentions/holds and copies apply, which fields must be excluded before transfer, and what evidence verifies both business accuracy and privacy boundaries?"**. Only by answering those questions does discovery become the **foundation of a controlled migration**, rather than a single act of replicating sensitive data into a new environment.
