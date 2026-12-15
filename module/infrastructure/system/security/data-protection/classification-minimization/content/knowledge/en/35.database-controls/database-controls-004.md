# Sensitive Column Discovery: Detecting Sensitive Columns in Databases

**Sensitive column discovery** is the process of **finding, cataloging, evaluating, and tracking columns/fields in database management systems that may contain information requiring protection**. This process uses multiple signals: column names and types, schemas/constraints, metadata descriptions, data contracts, data flow sources and destinations, controlled value samples, classifiers/DLP, data owner knowledge, and evidence of intended purpose. The output is not merely a list of "columns containing the word `email`", but **classification decisions with scope, version, confidence, owner, and corresponding protection actions**.

This lesson belongs to the **Database** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module: designing data classification and minimization policies, from inventory and sensitivity labeling to purpose of use and sharing scope; applying **masking, collection restriction, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle**. Therefore, sensitive column discovery must be tied to **effective access permissions, query/DTO projection, derived data, retention, and deletion verification**, rather than stopping at a schema scan report.

> **Principle:** Metadata discovery produces *candidates*, content discovery produces *signals*, and **classification decisions** must be based on data, purpose, context, provenance, and accountable owners. Never assume undiscovered columns are safe, never extract full real values externally just to prove they are sensitive, and never treat "labeled" as "all read paths blocked."

**Learning objectives:** After this lesson, learners can build a table/column/view/JSON path inventory; identify direct identifiers, quasi-identifiers, financial data, secrets, and free text; design metadata-first scanning followed by minimal sampling; protect scanner permissions and data samples; understand false positives/negatives and coverage gaps; create versioned catalog/label decisions; build CI/CD workflows, drift detection/reviews; apply masking, RBAC/ABAC, RLS, and projection at the right layers; control logs/CDC/warehouses/backups; implement PostgreSQL SQL, policy YAML, Java/Spring Boot pseudocode, negative tests, a case study, and a checklist.

**Example scope limits:** Service names, SQL, policies, thresholds, permissions, retention periods, and detection methods below are **educational samples**, not legal regulations or production configurations of a specific database. PostgreSQL, SQL Server, Oracle, MySQL, managed databases, and data warehouses differ by version in metadata/catalogs, sampling characteristics, permissions, masking, and auditing. Never assume a query running in PostgreSQL applies verbatim to every backend; never use real customer data when synthetic/test data suffices for verification.

## 1. Why Detect Sensitive Columns Instead of Protecting Only Tables?

An `orders` table may contain order IDs, amounts, delivery status, delivery phone numbers, and support notes. They **do not share the same purpose, sensitivity level, or retention period**. If a system protects the entire table under a single role, users who only need to view revenue might inadvertently read phone numbers; if the entire row/table is deleted when contact information expires, valid invoices are lost as well.

**Sensitive column discovery** answers specific questions:

1. Which columns contain **direct or indirect personal identifiers**?
2. Which columns contain **credentials, secrets, tokens, or references capable of granting access**?
3. Which columns contain **financial, transaction, or contract** information requiring separate authorization?
4. Which columns are **free text/JSON/blobs** that may introduce new data or mix sensitive types?
5. Which columns are copied by **ETL, CDC, exports, caches, logging, BI, or AI indexing**?
6. Who truly needs **raw visibility**, who only needs masked/hinted/aggregated data, and who does not need the field at all?
7. Are columns with different **retention triggers** stored together in the same row/snapshot?
8. When schemas change, which labels and policies risk **falling behind**?
9. Does the scanner have **sufficient visibility permissions**, or is a "0 findings" result caused by missing privileges?
10. Have findings been translated into **enforcement at the database/API/export layer**?

**The ultimate goal is reducing exposed data**, not maximizing regex match counts.

## 2. Distinguishing Database Discovery, Classification, Control, and Deletion

| Step | Question | Output | Does Not Automatically Prove |
| --- | --- | --- | --- |
| **Inventory** | Which databases/schemas/tables/columns exist? | Asset/column references, owners, versions. | Whether a column actually stores PII. |
| **Candidate discovery** | Do names/types/schemas/lineage show sensitivity signals? | Candidates + reasons. | What data type is actually stored. |
| **Content profiling** | Do value samples match patterns/semantic categories? | Bounded metrics, confidence, and coverage. | Scanning every row or 100% classifier accuracy. |
| **Classification decision** | Official label and purpose/owner/retention? | Versioned approved decision. | That IAM/masking/retention has been applied. |
| **Control binding** | Which policies apply to read/export/backup? | PEP/IAM/query/ETL obligations. | That all bypass paths have been blocked. |
| **Effective verification** | Does actual access match scope? | Bounded tests/evidence. | That all external copies have been revoked. |
| **Lifecycle review** | Does the field still need retention; are there holds/copies? | Retention/deletion decision. | That an API DELETE on primary wiped all historical copies. |

A column labeled `RESTRICTED` where analysts still have `SELECT *` and export via warehouse raw landing remains an **enforcement failure**, regardless of how complete the metadata report is.

## 3. Data Types to Look For: Direct, Quasi, Secrets, and Free Text

| Category | Column Examples | Impact to Assess |
| --- | --- | --- |
| **Direct identifiers** | `email`, `phone`, `full_name`, `government_id`. | Directly links to an individual; requires purpose limitation. |
| **Quasi-identifiers** | `birth_year`, `postal_code`, `device_model`, `event_time`. | Can re-identify when joined, even if each column alone is insufficient. |
| **Linkable internal IDs** | `customer_ref`, `session_ref`, `account_ref`. | A pseudonym is not automatically anonymous if a mapping persists. |
| **Financial/transaction** | `balance`, `invoice_number`, `payment_reference`. | Requires authorization/recordkeeping and obligation-driven handling. |
| **Secrets/authentication** | `api_key`, `password_hash`, `access_token`, `cookie_value`. | May cause account takeover or offline attacks if exposed. |
| **Sensitive business context** | `contract_terms`, `fraud_flag`, `support_case`. | Discloses internal operations or personal context. |
| **Unstructured content** | `notes`, `description`, `request_payload`, `ocr_text`. | Prone to carrying PII/secrets outside expected schema bounds. |
| **Nested/semistructured** | `event_json`, `metadata_jsonb`, `attributes`. | New keys/paths may go undetected by metadata scanners. |
| **Large binary/object refs** | `document_bytes`, `attachment_uri`, `blob_ref`. | Content resides in external files/objects; links may contain bearer tokens. |
| **Derived features** | `risk_score`, `profile_segment`, `embedding_vector`. | Can infer behaviors/groups; requires separate context evaluation. |
| **Audit/log-like columns** | `raw_request`, `trace_payload`, `sql_parameters`. | Replicates source data into observability systems. |

**Not every column with the same name carries the same risk.** `token_count` for AI computation is not an API token; `account_id` may be an internal business reference or a linkable identifier; `notes` may hold benign text or PII. Classification also depends on **values, business descriptions, linkability, permissions, purpose, and downstream destinations**.

## 4. Database Asset Graph: Beyond Physical Tables

Discovery scope must be clearly defined and include objects that actually store or expose data:

- **Schemas, databases, tables, columns**, partitioned tables, partitions, foreign tables, and approved extensions.
- **Views and materialized views** (including views executing with elevated privileges).
- **Generated/computed columns**, expressions, triggers, stored procedures/functions, and result sets.
- **JSON/JSONB, XML, arrays, nested records**, dynamic properties, and user-defined types.
- **Indexes, full-text search, materialized extracts** that may store representations/snapshots.
- **Staging/temp tables, ETL landing zones**, retry/DLQ snapshots, and import buffers.
- **Read replicas, logical subscribers, CDC topics**, warehouses, BI tables, and caches.
- **Backups/snapshots/PITR, test clones, archived exports**, external file/object storage.
- **Row-level data access paths**, database APIs, and service DTOs with distinct field projections.

### Relationship Map

```mermaid
flowchart TD
    SRC[("Source DB: schema + records")] --> COL["Column inventory and metadata"]
    SRC --> SAM["Approved bounded profiling"]
    COL --> DET["Candidate detector"]
    SAM --> DET
    LIN["Lineage / ETL / CDC / exports"] --> DET
    DET --> REV["Data owner classification review"]
    REV --> CAT[("Versioned column catalog")]
    CAT --> POL["Purpose / retention / sharing policies"]
    POL --> API["Query/DTO projection + ABAC/RLS/field masking"]
    POL --> PIPE["ETL/export/download constraints"]
    POL --> LIFE["Retention/deletion/copy controls"]
    API --> AUD[("Minimal verification audit")]
    PIPE --> AUD
    LIFE --> AUD
    AUD --> DRIFT["Schema and copy drift reconciliation"]
    DRIFT --> CAT
```

**Note:** Discovering a sensitive column in PostgreSQL **does not automatically mean raw copies in warehouses, archives, or export files have been scanned**. Data lineage and owners are needed for each target, with explicit `VERIFIED` or `UNKNOWN` status.

## 5. Choosing Detection Granularity: Schema, Column, JSON Path, Record

| Granularity | Used For | Blind Spots |
| --- | --- | --- |
| Database/schema | Scope, owner, environment, IAM boundary. | May mix different data classes. |
| Table/view | Sensitivity floor, access group, retention class. | Cannot distinguish needed vs. unnecessary fields. |
| Column | Email, phone, payment ref, ID, free text. | A single JSON/text column can hold multiple categories simultaneously. |
| JSON path | `payload.contact.phone`, `attributes.auth.token`. | Changing paths, nested arrays, unstable keys. |
| Record/tenant | Restricting recipients/retention per record. | Metadata scans do not automatically enforce row-level access. |
| Field value/fragment | Automated DLP sampling on content. | Cost, false positives, privacy exposure during scans. |
| Downstream artifact | CSV/PDF/Office exports, object copies. | Source labels do not guarantee final artifacts lack hidden data. |

**Table-level labels** usually act as the floor for storage/IAM; **column/path labels** enable APIs to decide masking/omission; **record/tenant conditions** remain essential so another party's data is not returned. Never use classification as a substitute for tenant authorization.

## 6. Column Inventory: Metadata-First Is the Safe Default

Reading catalogs/schemas usually carries lower risk than SELECTing full data, though metadata itself can be sensitive. A safe discovery cycle:

1. Obtain **approved scope**: account/cluster/database/schema/table, tenant, and environment.
2. Verify **metadata read** permissions by owner; avoid superuser unless strictly required.
3. Enumerate table/column names, data types, nullability, constraints, comments, and relevant indexes.
4. Link with **schema registries, ORM mappings, and data contracts** when validly provided in the workflow.
5. Flag **candidates** using naming/type/semantic rules rather than assigning final verdicts.
6. List columns missing an owner, label, purpose, retention, or scan coverage.
7. Request **content sampling** only for candidates lacking sufficient evidence and with authorization.
8. Store findings as **opaque asset/column refs, category, reason, confidence, and coverage**, without copying raw values.
9. Have owners/reviewers confirm, bind versions, and then activate controls.
10. Track drift/DDL/data changes and re-run according to risk level.

### Why Metadata Also Needs Protection

Names like `vip_customer_watchlist`, `fraud_investigation_notes`, or a comment containing payment structures can leak business context. Database catalogs, query logs, schema diffs, and migration plans may be exported to CI/CD/SaaS; never casually expose raw DDL or comments in public tickets.

## 7. PostgreSQL: Retrieving Column Catalogs from `information_schema`

`information_schema.columns` is useful for inspecting table/view columns visible to the current identity. Results may be **restricted by the caller's privileges**; never assume invisibility means non-existence.

```sql
-- Metadata-only discovery. Bind approved schemas on the caller side.
-- information_schema visibility depends on the querying role.
SELECT
    c.table_catalog,
    c.table_schema,
    c.table_name,
    c.column_name,
    c.ordinal_position,
    c.data_type,
    c.udt_name,
    c.is_nullable,
    c.column_default,
    c.is_generated
FROM information_schema.columns AS c
WHERE c.table_schema = :approved_schema
ORDER BY
    c.table_schema, c.table_name, c.ordinal_position;
```

**Cautions:**

- `column_default` may contain literals/paths or configuration details; export only if purposeful, and never log raw defaults containing secrets into broad audits.
- Results may include views or columns with varying permissions; this represents only a **discovery surface**, not coverage certification across all objects/roles.
- `data_type` may be `USER-DEFINED`, array, domain, or text; inspect `udt_name` and backend-specific metadata for clarity.
- A `text` column may contain emails, JSON strings, base64, or simple status codes; type alone does not determine content.
- Metadata does not uncover all **dynamic SQL, JSON paths, and file/blob contents**; extend coverage via lineage/purpose.

### Distinguishing Catalog, Privileges, and Data Plane

A user with catalog read access does not necessarily have `SELECT` on a column; conversely, a user with `SELECT` on a table through another role can read data even if the discovery service misses it due to differing scope/identity. Measure **discovery coverage** separately from **effective access review**—do not conflate them.

## 8. PostgreSQL: `pg_catalog` for Object Types, Comments, and Generated Columns

In PostgreSQL, `pg_catalog` provides richer details but requires understanding **visibility, system objects, dropped columns, and inherited/partition metadata**.

```sql
-- Metadata-only; scoped to one approved schema.
-- Do not log raw column comments by default.
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    c.relkind AS relation_kind,
    a.attname AS column_name,
    a.attnum AS column_position,
    format_type(a.atttypid, a.atttypmod) AS formatted_type,
    a.attnotnull AS not_null,
    a.attgenerated AS generated_kind,
    pg_catalog.col_description(c.oid, a.attnum)
      AS column_comment
FROM pg_catalog.pg_namespace AS n
JOIN pg_catalog.pg_class AS c
  ON c.relnamespace = n.oid
JOIN pg_catalog.pg_attribute AS a
  ON a.attrelid = c.oid
WHERE n.nspname = :approved_schema
  AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY n.nspname, c.relname, a.attnum;
```

**Common `relkind` meanings:** ordinary table `r`, partitioned table `p`, view `v`, materialized view `m`, foreign table `f`. An inheritance/partition tree can cause the same logical column to appear across parent and child relations; design the registry around **stable relation identity/version** and avoid double-counting them as unrelated items.

**Limitations:** The query above does not prove the reviewer has permission to read every row; `pg_catalog` visibility may differ from `information_schema`. `col_description` is read for signals and should not be exported verbatim by default if comments contain sensitive data. Generated columns can still store sensitive data even when not directly entered by users.

## 9. Candidate Detection Based on Names, Types, and Schemas

Names can provide hints: `email`, `mobile`, `national_id`, `birth_date`, `access_token`, `card_last4`, `payload`. However, misleading names and differing contexts produce false positives.

### Metadata-Only Regex for Candidate Columns

```sql
-- PostgreSQL example: name signal, NOT a final classification.
SELECT
    table_schema,
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = :approved_schema
  AND column_name ~* '(^|_)(email|phone|mobile|dob|birth|address|passport|token|secret|password|ssn|payload|note)(_|$)'
ORDER BY table_name, column_name;
```

**False positive examples:** `token_count` is not an `access_token`, `service_address` may just be a host URL, `mobile_app_version` is not a phone number, and `invoice_number` is a business reference rather than automatically a government ID.

**False negative examples:** `x1`, `attr_13`, `external_ref`, `value`, `blob`, `note`, or names in another language can still hold PII. When ORM or ETL code uses different names than the schema, data contracts and owner reviews must be used.

### Signal Hierarchy

- **Name and type:** fast, minimal data touch, uncertain precision.
- **Constraints/comments/catalog tags:** indicate intent, may be outdated/unreliable.
- **Lineage/foreign keys:** an `external_ref` joining to a customer table may be an identifier.
- **Value patterns/semantic classifiers:** evidence about content, incurs privacy cost and FP/FN.
- **Owner-approved purpose:** determines labels and handling rather than relying solely on regex.

Never assign `sensitivity=PUBLIC` simply because a column failed a name match.

## 10. Constraints, Relationships, and Lineage Can Expose Sensitivity

Information can become sensitive **due to joinability**, even when values contain no names or phone numbers.

| Signal | Scenario | Assessment Direction |
| --- | --- | --- |
| Foreign key to customer/account | `actor_ref` is an internal code. | Linkable identifier, tenant/access controls. |
| Unique constraint | `external_id` can serve as a stable identifier. | Identifiability, scope, analytics joins. |
| Index on free text | Full-text index holds support notes. | Search index is a derived copy needing permissions/retention. |
| Generated column from JSON | `user_email` extracted from payload. | Copy classification from source path; track versions/triggers. |
| Hash/pseudonym | `email_sha256` can be compared/looked up. | Unsalted deterministic hash does not prove anonymity. |
| Embedding/feature | `customer_vector` contains representations from notes. | Assess inference/linkage and export purpose. |
| Event correlation | `trace_ref` links multiple services. | Re-identification and log access controls. |
| Partner reference | `loyalty_member_ref` resolved via a partner. | Recipient, contract, and sharing policy. |

**Security does not reside solely inside a column's bytes:** mapping tables, access permissions, and joined datasets can render an opaque reference identifiable.

## 11. JSON/JSONB, Arrays, and Schemaless Content

A `details JSONB` column might contain:

```json
{
  "event_type": "shipment_updated",
  "contact": {
    "phone": "+00-000-000-demo"
  },
  "context": {
    "customer_ref": "opaque-demo-17"
  }
}
```

This is **synthetic illustrative data**, not real PII. Metadata only indicates the JSONB type and cannot see `contact.phone` or dynamically generated keys.

### Discovery Approach for Nested Data

1. Inspect schemas/JSON Schemas/data contracts if available and trustworthy.
2. Flag a **nested structure inventory**; list key/path categories without retaining values.
3. Use approved **bounded profiling** to identify observed keys, frequencies, and data types in samples.
4. Enforce guards for **nested arrays, object depth, file refs, and user-defined fields**.
5. If a scanner only checks top-level fields, record `NESTED_PATHS_UNVERIFIED`, not "scan clean."
6. Bind classification to **document path/version**, accounting for dynamic fields and mixed categories.
7. When new fields are added, CI/ETL contracts must trigger **re-review** before raw export.
8. Avoid sending raw JSON values to out-of-scope logging/LLMs/tools just to auto-classify them.
9. A JSON object holding data for multiple individuals/tenants requires granular authorization or data model separation.
10. If field masking cannot be enforced on a JSON store, use a **trusted projection API** or separate restricted storage.

### Example Query (Synthetic/Test Scope)

```sql
-- Never use a client-supplied JSON path to bypass field authorization.
-- Example against a synthetic table in an approved test schema:
SELECT
    count(*) AS inspected_rows,
    count(*) FILTER (
        WHERE jsonb_typeof(payload -> 'contact') = 'object'
    ) AS contact_object_rows,
    count(*) FILTER (
        WHERE (payload -> 'contact') ? 'phone'
    ) AS phone_key_rows
FROM demo_synthetic_events
WHERE created_at >= :approved_window_start
  AND created_at < :approved_window_end;
```

**Limitations:** Key-counting queries do not prove a phone number is real, nor do they reveal other keys or deeply nested values; on small datasets or rare counts, inference remains possible. Never run full production scans under the excuse of "just counting" without scope/performance/privacy review.

## 12. Metadata-Only, Bounded Sampling, and Deep Scanning: Three Risk Tiers

| Tier | Approach | Suitable Outcome | Risks |
| --- | --- | --- | --- |
| **M0 – Metadata only** | Catalog schemas, names, types, constraints, owners. | Candidate inventory, drift detection. | Comments/identifiers may be sensitive; misses content. |
| **M1 – Bounded profiling** | Run aggregates/patterns on scoped, authorized samples. | Category likelihood, null/format rates. | Read load, inference, sampling bias, permissions. |
| **M2 – Restricted deep inspection** | Scan actual sensitive data or files/blobs when justified. | Validation for high-risk unknowns. | Leaks via findings, logs, scanner buffers, or vendors. |

**Do not jump straight to M2** just to boost recall. Prioritize metadata/lineage/owner signals and use the **least intrusive evidence** sufficient to decide.

### Sampling Does Not Guarantee Bounded Cost

PostgreSQL `TABLESAMPLE` has block/row method characteristics and sampling bias; a query may read more blocks than expected to meet targets. A `LIMIT` placed after an aggregation does not limit the number of rows scanned by the aggregate itself. Production scans require **cost plans, timeouts, statement/resource budgets, maintenance windows, and backend-specific techniques**, not merely "adding LIMIT 100."

## 13. Bounded Profiling Query Pattern: Returning No Raw Values

This example runs only on a **synthetic table or approved scope**; it returns counts instead of dumping PII. `TABLESAMPLE` may be used inside a capacity-checked and authorized workflow.

```sql
-- PostgreSQL demonstration on a SYNTHETIC table.
-- System sampling is approximate and does not guarantee fixed row counts.
WITH sampled AS (
    SELECT
        delivery_phone,
        delivery_email
    FROM demo_synthetic_orders
         TABLESAMPLE SYSTEM (1) REPEATABLE (37)
)
SELECT
    count(*) AS sampled_rows,
    count(*) FILTER (
        WHERE nullif(btrim(delivery_phone), '') IS NOT NULL
    ) AS nonblank_phone_rows,
    count(*) FILTER (
        WHERE delivery_email ~* '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'
    ) AS email_pattern_candidates
FROM sampled;
```

**Significance:**

- These are **counts/profiles**, returning no emails/phones to the client.
- Simple email regexes can have false positives/false negatives and are neither full email validators nor complete PII classifiers.
- Counts can still enable single-individual inference in small groups; only authorized reviewers/scanners should receive appropriate outputs with suppression/aggregation when needed.
- `TABLESAMPLE SYSTEM (1)` performs page/block-level sampling at an approximate **1%** rate by PostgreSQL design; it does not guarantee equal per-row probability across all configurations/clusters and may miss rare values.
- The `demo_synthetic_orders` table is illustrative only and must not be assumed to exist or be authorized in production.
- Production profiling requires query approval, scan budgets, row/time/tenant guards, metadata-only tracing, timeouts, resource monitoring, and cleanup.

### Ways to Reduce Scan Risk

1. Run **metadata-only** across the full schema first.
2. Select candidate columns based on risk, owners, and data contracts.
3. Use aggregates returning no raw values; if deep inspection is mandatory, view within an **isolated review surface**.
4. Avoid logging statement bind values or sample content into application/database logs.
5. Block scans triggered by arbitrary queries from untrusted requests.
6. Bound results and permissions, without mistaking `LIMIT` for a resource cost guarantee.
7. Account for **RLS/role conditions** restricting samples to a subset; report coverage and limitations.
8. Never retain raw samples beyond their purpose or move them into unapproved support tickets/notebooks.

## 14. Least Privilege and Scanner Execution Boundaries

Scanners require tiered permissions:

| Task | Ideal Least Privilege | Do Not Grant by Default |
| --- | --- | --- |
| Enumerate schemas/columns | Metadata visibility on approved databases/schemas. | Superuser or entire cloud org access. |
| Read column comments/catalog tags | Scoped metadata read. | Exporting raw comments/DDL containing secrets to SaaS. |
| Inspect masked/safe aggregates | Approved query selected read/projection. | `SELECT *` on all production tables. |
| Deep value validation | Time-bound, audited, isolated privileged workflow. | Allowing analysts to bulk download raw rows. |
| Write classification decisions | Governed registry writer with authority. | Letting scanners downgrade sensitivity or approve public. |
| Query copies/warehouses | Separate catalog/connector scopes and owners. | Inferring source DB privileges apply to every target. |
| Change production access policies | Separate IAM/policy workflow with independent review. | Having scanners both detect and self-grant/export/delete. |
| Remediate retention/deletion | Approved lifecycle authority and hold checks. | `DROP`/`TRUNCATE` privileges triggered by regex findings. |

**RLS/RBAC/column privileges** may prevent a scanner from seeing data in other rows/tenants. That can be a **proper safeguard**; if broader coverage is needed, design a scoped service identity and purpose review rather than disabling RLS globally just to guess sensitivity.

**Warning** regarding views, `SECURITY DEFINER` functions, database owners, and managed service roles: certain read paths alter effective privileges compared to standard SELECTs. Never rely solely on a database role name or HTTP 200 to conclude least privilege. Scanners should be **read-only against source data**; metadata decision writers belong in a separate, governed catalog system.

## 15. Signal Fusion: Never Let One Regex Make Final Classification Decisions

A discovery engine can collect independent signals:

| Signal | Example | Reliability Considerations |
| --- | --- | --- |
| **Name/type** | `delivery_phone VARCHAR`. | Schema intent; prone to misnaming. |
| **Constraint/relationship** | `customer_ref` foreign key to customer table. | May link identity even without raw PII. |
| **Schema/data contract** | Producer defines `shipping_contact` for fulfillment. | Rich semantics; may lag behind drift. |
| **Content pattern** | Samples match email/phone expressions. | FP/FN; depends on sampling and locale formats. |
| **Semantic/context analysis** | Free text contains customer-related content. | Requires permissions, parsers/models, and accuracy checks. |
| **Lineage** | Warehouse column copies raw `orders.delivery_phone`. | Must verify transformation and version. |
| **DLP classifier** | Reports category Personal Contact. | FP/FN rates vary by data type and parser. |
| **Owner review** | Data steward confirms business purpose. | May lack visibility into hidden content. |
| **Existing label** | Data catalog tagged `RESTRICTED`. | May be stale or self-assigned. |

### Result Model Example

```json
{
  "finding_ref": "column_finding_demo_031",
  "column_ref": "column_demo_phone",
  "schema_version_ref": "schema_v23",
  "candidate_categories": ["PERSONAL_CONTACT"],
  "signals": [
    "NAME_PATTERN",
    "FIELD_CONTRACT",
    "UPSTREAM_LINEAGE"
  ],
  "confidence_band": "HIGH_CANDIDATE",
  "coverage": {
    "metadata": "COMPLETE_FOR_APPROVED_SCHEMA",
    "content": "NOT_SCANNED",
    "json_nested_paths": "NOT_APPLICABLE"
  },
  "classification_status": "REVIEW_PENDING",
  "raw_cell_value_embedded": false
}
```

**`HIGH_CANDIDATE` is not `APPROVED_RESTRICTED`**. Confidence scores help prioritize review, but must be **measured/calibrated** against representative test datasets rather than treated directly as accuracy probabilities or legal conclusions.

### Prioritizing Findings

Prioritize based on **exposure impact, number of access paths, current export/copy status, evidence strength, ownership, remediation complexity, and retention duration**. A column holding live tokens in a public view takes precedence over a regex-matched `token_count` column, even if both appear in the candidate list.

## 16. False Positives, False Negatives, and Coverage Gaps

**False positive (FP):** the scanner flags data not actually belonging to the category. For instance, `phone_extension` holds internal conference room extensions; a "16-digit" pattern matches an order code rather than a card number.

**False negative (FN):** the scanner misses sensitive data. Examples include non-standard phone formatting, data inside images/PDFs, unexpected nested JSON keys, encrypted blobs, unusual Unicode/encodings, or free-text addresses written in another language.

**Coverage gap:** the scanner lacked permissions or support for a region/schema/format. **Not found** due to lack of scanning must never be reported as a **verified negative**.

| Result | Interpretation | Action |
| --- | --- | --- |
| `MATCH_CANDIDATE` | Signal requires evaluation. | Review, increase protection when risk is high. |
| `LIKELY_BENIGN` | Signal has plausible non-sensitive rationale. | Owner validation, log rationale and revisit trigger. |
| `CONFIRMED_SENSITIVE` | Evidence meets policy for classification. | Bind label, owner, purpose, controls. |
| `UNCLASSIFIED` | No decision yet. | Restrict high-risk actions, review backlog. |
| `UNSCANNABLE` | Portion of content unreadable/unparseable. | Record coverage gap; do not mark clean. |
| `STALE_DECISION` | Label decided for an older schema/content version. | Revalidate and track downstream targets. |
| `CONFLICTING_EVIDENCE` | Owner/catalog disagrees with scanner. | Escalate; do not downgrade autonomously. |

**Minimization during review as well:** reviewers do not need to read thousands of raw rows to distinguish FPs; they can use schema contracts, synthetic reproducers, category counts, and narrow samples inside controlled environments if approved.

## 17. Encryption, Tokenization, Hashing, and Unreadable Data

An `encrypted_payload` column can hold sensitive information **even when the scanner sees only ciphertext**. Likewise, hashed/pseudonymized/tokenized columns are not automatically anonymous.

| Form | What the Scanner Sees | Further Evaluation Needed |
| --- | --- | --- |
| Plaintext email/phone | Pattern-recognizable. | Need-to-know, purpose, masking, and retention. |
| Column ciphertext | No plaintext visible to regex. | Source/category provenance, key access, decrypt policy. |
| Deterministic hash | Consistent string linking identical inputs. | Dictionary attacks/linkability; not automatically anonymous. |
| Tokenization | Opaque ref and mapping vault. | Mapping authority, detokenize permissions, lifecycle. |
| Password hash | Should not log/scan actual values. | Credential security, pepper/salt, algorithm policy; treat sensitive. |
| Encoded/base64 blob | May obscure JSON/PII/secrets. | Format/provenance; do not auto-decode broadly outside approved processes. |
| Compressed/archive | Content hidden inside files/containers. | Parser availability, decompression risk, nested files. |

**Do not grant the scanner system-wide decryption keys** solely to raise coverage. When unable to decrypt, rely on **trusted producer/data contract provenance**, inherited labels, restricted defaults, and `UNVERIFIED_CONTENT` status. Any deep scan requiring decryption demands separate purpose/approval, narrow key grants, isolated memory/storage, and cleanup.

## 18. Lineage: Source Columns Propagate Sensitivity Across Views, CDC, and BI

A sensitive column does not disappear when renamed:

- `orders.delivery_phone` → `report.contact_value` via SQL alias.
- `customer.email` → `activity.account_hash` via linkable hash.
- `support.notes` → `search.fulltext` via indexing/OCR.
- `transactions.payment_reference` → `partner_export.ref` via ETL.
- `events.payload` → `raw_landing.event_json` via CDC.
- `shipment.address` → `logs.error_message` via serializers/exceptions.
- `user_profile` → `feature_store.vector` or inferred segments.

### Lineage Attributes to Record

```yaml
column_lineage_edge:
  edge_ref: lineage_demo_021
  source:
    asset_ref: orders_primary
    column_ref: delivery_phone
    schema_version_ref: orders_v23
    classification_ref: restricted_contact_v2
  transform:
    kind: PROJECTION_AND_MASKING
    logic_version_ref: report_projection_v7
  target:
    asset_ref: support_summary_view
    column_ref: phone_hint
    schema_version_ref: support_summary_v7
  target_classification:
    decision_state: REVIEWED_WITH_INFERENCE_RISK
    inherit_source_restrictions: true
  evidence_ref: projection_validation_demo_12
```

A `MASK` transform can reduce raw exposure while preserving **last4 digits, length, existence, lookup keys, or joinability**; never automatically downgrade to PUBLIC without assessing re-identification risk and recipients.

### Database Views Can Mislead Discovery

A `public_customer_summary` view can SELECT from a restricted table. A scanner enumerating only view column names sees the new name without knowing upstream lineage. Fetch **dependency metadata + query definitions** via authorized workflows, enrich lineage, and verify effective DB privileges. Because DDL/view definitions may hold sensitive literals and business logic, do not expose them publicly in reports by default.

## 19. Materialized Views, Search Indexes, Caches, and Derived Data Representations

Systems routinely store identical information across multiple copies:

| Target | Data That May Persist | How to Find It |
| --- | --- | --- |
| Ordinary view | Read output from source. | Column mapping, dependencies, permissions. |
| Materialized view | Persisted data at refresh time. | Schema/catalog and target classification. |
| Index (B-tree/full-text/functional) | Values/derived expressions for search. | Index definitions and access routes. |
| Warehouse fact/dimension | Raw/staged fields and aggregates. | Lineage, ETL specs, field inventory. |
| Search/OCR/vector index | Full text, snippets, embeddings, metadata. | Derived-data inventory and content policy. |
| Cache/session store | API field projections or raw objects. | Cache contracts, keys/TTL, refill paths. |
| CDC topic/DLQ | Change-event payloads with before/after images. | Schema registry, topic ACLs, retention. |
| Backup/snapshot/replica | Historical/near-real-time source state. | Recovery catalog, keys/retention/restore paths. |
| Export artifact | CSV/Parquet/PDF/Office or debug bundles. | Artifact classification/recipient/expiry. |

**Protecting read views does not automatically protect materialized stores or raw landing zones.** When upstream classifications change or data is deleted, each target has an **owner, update/delete semantics, and retention** requiring reconciliation.

### Common Mistake: `SELECT *`

An ETL pipeline running `SELECT * FROM orders` can automatically pull a newly added `customer_note` column containing PII without changing code or approvals. **Fixed field allowlists, schema diff checks, lineage updates, and final artifact validation** help prevent drift.

## 20. Mapping Categories to Controls: Discovery Must Lead to Action

| Discovered Category | Suggested Protection Purpose | Controls to Evaluate |
| --- | --- | --- |
| Direct contact | Valid fulfillment/support only. | API projection, row/tenant auth, masking, short purpose-bound retention. |
| Government identifier | User scope and approved business flow. | Restricted storage/access, export restrictions, query auditing. |
| Authentication token/secret | Zero proliferation; credential security. | Vault/key rotation, logging prohibition, incident response. |
| Payment/financial reference | Valid reconciliation, transaction security. | Least privilege, field allowlists, encryption, retention. |
| Free-text support note | Assigned case viewing only. | Restricted search, DLP, document/PII scans, data minimization. |
| Linkable IDs/quasi-identifiers | Reduce re-identification via joins. | Purpose-bound queries, aggregate thresholds, export checks. |
| JSON nested PII | Path-level restrictions. | Schema contracts, path-level projection, or split storage. |
| Debug/audit payload | Scoped troubleshooting/forensics only. | Log redaction, retention, restricted viewers, copy reviews. |

**Category alone does not determine retention duration.** Retention must consider **record type, triggers, legal/contractual obligations, holds, business purpose, and backup semantics**, approved by an authorized owner.

### Never Equate Classification with Authorization

An actor with role `RESTRICTED_VIEWER` is not automatically authorized to read every tenant's `delivery_phone`. Authorization still depends on **actor, legitimate purpose, assignment, tenant/record, action, field, time, recipient, and environment**.

## 21. Policy YAML: Column Discovery and Classification Architecture

The following sample is **illustrative policy-as-code**, not runnable syntax for a specific DLP tool or PostgreSQL engine.

```yaml
sensitive_column_discovery_policy:
  id: commerce_column_discovery_v4
  status: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_ref: security_data_governance

  source_scope:
    approved_database_ref: commerce_production
    approved_schema_refs: [orders, support]
    metadata_only_default: true
    deny_raw_data_export: true
    unapproved_target: DENY

  inventory:
    include:
      - ordinary_tables
      - partitioned_tables
      - views
      - materialized_views
      - foreign_tables_when_authorized
      - generated_columns
      - nested_json_paths
      - derived_dataset_lineage
    coverage_gap: RECORD_UNKNOWN_NOT_CLEAN

  detectors:
    metadata:
      - name_and_type_patterns
      - constraints_and_relationships
      - contract_categories
      - source_and_destination_lineage
    values:
      require_explicit_scan_approval: true
      mode: BOUNDED_AGGREGATE_PROFILING
      query_and_time_budget_ref: approved_database_scan_budget
      raw_sample_storage: DENY
      log_full_sql_parameters: DENY
    confidence:
      candidate_is_not_approved_label: true
      false_positive_review_required: true
      unsupported_or_encrypted: UNVERIFIED_CONTENT

  classification:
    vocabulary: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
    unknown: REVIEW_REQUIRED
    approval_registry_ref: versioned_column_classifications
    downgrade_requires_separate_review: true
    bind_to_schema_and_column_version: true
    allow_client_to_self_classify: false

  mandatory_output:
    - database_schema_asset_ref
    - trusted_column_ref
    - schema_version_ref
    - candidate_category_codes
    - signal_types
    - confidence_and_coverage_bands
    - owner_and_review_state
    - approved_decision_ref
    - control_binding_state
    - downstream_lineage_refs

  enforcement:
    raw_read: REQUIRE_ACTION_SPECIFIC_AUTHORIZATION
    masked_read: SERVER_SIDE_PROJECTION
    export: REQUIRE_SEPARATE_APPROVAL_AND_FIELD_ALLOWLIST
    retention_delete: REQUIRE_TRUSTED_POLICY_HOLD_REVIEW
    unknown_column: RESTRICT_HIGH_RISK_ACTIONS

  events:
    triggers:
      - migration_schema_change
      - new_table_or_column
      - json_contract_change
      - new_replica_or_warehouse_target
      - classification_override
      - new_export_consumer
      - unverified_dlp_parser
    reconcile_with_provider_inventory: true

  audit:
    raw_cell_values_in_findings: false
    store_opaque_refs_and_decisions: true
    preserve_coverage_limitations: true
    evidence_retention_ref: approved_classification_evidence_schedule
```

**Actual enforcement** requires mapping catalog/scan outcomes to API authorization, DB grants/roles, field projection, export pipelines, retention workflows, and auditing. If a backend cannot enforce field restrictions, do not fabricate guarantees in YAML; use **gateways, split storage/views, or deny high-risk paths**.

## 22. Workflow from Finding to Verified Protection

```mermaid
flowchart TD
    INV["Approved scope + metadata inventory"] --> DET["Column candidate detectors"]
    CONT["Contracts / lineage / schema diff"] --> DET
    DET --> SEL{"Content evidence truly needed?"}
    SEL -- "No" --> PROF["Metadata + context evidence"]
    SEL -- "Yes, approved" --> SCAN["Bounded privacy-safe profiling"]
    SCAN --> PROF
    PROF --> DEC["Owner / steward classification review"]
    DEC --> LAB[("Versioned label decision registry")]
    LAB --> BIND["Bind purpose/field/tenant/access/retention controls"]
    BIND --> PEP["Database / API / ETL / export PEP"]
    PEP --> VER["Verify effective read/mask/export permissions"]
    VER --> COPY["Check warehouse/index/logs/backup copies"]
    COPY --> AUD[("Metadata-only evidence + residual gaps")]
    AUD --> CI["Schema drift and periodic reconciliation"]
    CI --> INV
```

**Never mark `DONE` merely because a scanner returned a candidate or a data owner clicked Approve.** **Effective controls** must be verified along query/export paths, accompanied by explicit untested coverage details.

### States to Distinguish

- `DISCOVERED_METADATA`: column existence known, content unverified.
- `CANDIDATE_SENSITIVE`: sensitivity signals present.
- `CONTENT_UNVERIFIED`: unscanned due to scope/privileges/format.
- `OWNER_REVIEW_PENDING`: awaiting business decision.
- `APPROVED_CLASSIFICATION`: versioned approved label.
- `CONTROL_BINDING_PENDING`: policy not yet applied or unsupported by PEP.
- `CONTROLS_VERIFIED`: verified across authorized access paths in scope.
- `DRIFT_DETECTED`: labels/permissions out of sync with new schema.
- `PARTIAL_COVERAGE`: missing tables/copies/roles/parsers.
- `SUPERSEDED`: label decision for an older schema version.

## 23. Illustrative PostgreSQL Schema: Registry Storing No Raw Cell Values

A catalog system can manage columns and review outcomes via metadata. This is not a production-ready schema.

```sql
CREATE TABLE discovery_column_registry (
    column_ref UUID PRIMARY KEY,
    database_asset_ref TEXT NOT NULL,
    schema_name TEXT NOT NULL,
    relation_ref TEXT NOT NULL,
    column_name TEXT NOT NULL,
    provider_type_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE column_discovery_runs (
    scan_run_ref UUID PRIMARY KEY,
    approved_scope_ref TEXT NOT NULL,
    scanner_identity_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    mode TEXT NOT NULL CHECK (
        mode IN ('METADATA_ONLY','BOUNDED_PROFILE','DEEP_RESTRICTED')
    ),
    coverage_state TEXT NOT NULL CHECK (
        coverage_state IN ('FULL_WITHIN_SCOPE','PARTIAL','UNOBSERVABLE')
    ),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);

CREATE TABLE column_discovery_findings (
    finding_ref UUID PRIMARY KEY,
    scan_run_ref UUID NOT NULL REFERENCES column_discovery_runs(scan_run_ref),
    column_ref UUID NOT NULL REFERENCES discovery_column_registry(column_ref),
    category_code TEXT NOT NULL,
    signal_types TEXT[] NOT NULL,
    confidence_band TEXT NOT NULL,
    coverage_detail_ref TEXT NOT NULL,
    raw_cell_payload_stored BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT raw_cell_payload_forbidden CHECK (raw_cell_payload_stored = FALSE)
);

CREATE TABLE column_classification_decisions (
    decision_ref UUID PRIMARY KEY,
    column_ref UUID NOT NULL REFERENCES discovery_column_registry(column_ref),
    schema_version_ref TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')
    ),
    purpose_ref TEXT NOT NULL,
    retention_ref TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('PENDING','APPROVED','SUPERSEDED','REJECTED')
    ),
    evidence_ref TEXT NOT NULL,
    reviewer_ref TEXT,
    policy_version BIGINT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX column_findings_by_column
  ON column_discovery_findings (column_ref, created_at);

CREATE INDEX classifications_by_version
  ON column_classification_decisions (column_ref, schema_version_ref);
```

**Warning about the example itself:** The `raw_cell_payload_stored = FALSE` constraint only validates the boolean flag—it **does not guarantee** other text columns lack raw values. **Schema review, input validation, logging rules, access controls, and data retention** remain necessary for findings. `column_name` itself can be sensitive metadata; do not expose the registry to all roles.

### Additions Needed for Production

1. Stable database/relation identities and **rename/drop/recreate** semantics instead of concatenating schema/table/column strings.
2. Multi-tenant owner/permission model, RLS, and reviewer SoD for the registry.
3. Approval versioning and optimistic concurrency/decision uniqueness per content/schema version.
4. Signal provenance and signed/audited scan results; prevent finding tampering.
5. Data lineage edges, foreign key references, partition inheritance, and derived copies.
6. Scan budget/run outcomes, errors, and statistics quality; never equate `FULL_WITHIN_SCOPE` with all regions/copies.
7. Encryption/access controls on evidence refs; never dump sample rows into review comments.
8. Control verification per **action and PEP** (DB grants, API, ETL, export, archive), with residual owners.
9. Retention and legal holds for evidence, especially when schemas are deleted.
10. Idempotency for scan retries, duplicate events, and stale review states.

### Query to Find Unapproved Columns for the Current Schema Version

```sql
SELECT
    c.column_ref,
    c.database_asset_ref,
    c.schema_name,
    c.relation_ref,
    c.column_name,
    c.schema_version_ref,
    c.owner_ref
FROM discovery_column_registry AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM column_classification_decisions AS d
    WHERE d.column_ref = c.column_ref
      AND d.schema_version_ref = c.schema_version_ref
      AND d.approval_state = 'APPROVED'
);
```

This query only returns **registered** columns. If the schema inventory is incomplete, returning zero rows **does not prove** full database discovery is complete.

## 24. PostgreSQL: Column Privileges, RLS, and RBAC Limits

Data protection privileges can be applied at multiple layers:

| Control | What It Helps With | What It Cannot Replace |
| --- | --- | --- |
| **Database roles/GRANT** | Restricts SELECT on tables/columns. | Safe handling in exports/APIs/logs/copies. |
| **Column-level grants** | Role only SELECTs approved fields. | Row/tenant policies or `SECURITY DEFINER` views. |
| **Row Level Security (RLS)** | Restricts rows by role/tenant condition. | Field-level masking; table owner/`BYPASSRLS` caveats. |
| **Views/projections** | Returns only purposeful fields. | Overly broad base table grants; view security semantics. |
| **Database masking features** | Reduces display of select fields if supported by backend. | Superuser roles, alternate APIs, backups, client exports. |
| **Application ABAC** | Purpose/ticket/field/action and row scope. | Direct database access by out-of-API accounts. |
| **Encryption at rest/in transit** | Protects storage/transport channels. | Data minimization and users authorized to decrypt/raw SELECT. |
| **Audit** | Tracks access/changes. | Preventing excessive privileges or raw data logging. |

### Column GRANT Example on a Synthetic Table

```sql
-- Education only; synthetic data and synthetic role.
-- Database/admin must separately secure grants from PUBLIC/other roles.
REVOKE ALL ON TABLE demo_synthetic_orders FROM PUBLIC;
GRANT SELECT (order_ref, status_code, amount_minor)
    ON TABLE demo_synthetic_orders TO demo_finance_reader;
```

**Important:** `GRANT SELECT (cols)` does not revoke a broader table-level `SELECT` grant held through another role, and `REVOKE ... FROM PUBLIC` only removes grants to the `PUBLIC` role (not all existing direct/inherited grants). Audit effective permissions, object ownership, inheritance, functions/views, and all access paths.

### RLS Is Not Column Masking

RLS decides **which rows** are visible. If an authorized row contains `delivery_phone`, `SELECT *` can still return the phone number. **Column privileges, restricted views, or API projections** are required, along with verifying roles do not bypass controls via owner/admin functions.

### Inference from Queries

Even when a sensitive field is absent from the SELECT list, a user can infer it via `WHERE restricted_field = ...`, `ORDER BY`, counts, errors, or execution timing if the role/query planner permits. Query gateways and schema permissions must govern **predicates/search/filters**, not only response columns.

## 25. Spring Boot Pseudocode: Least-Privilege Discovery Orchestration

The following example is **Java-style pseudocode** and cannot be compiled/run directly. It demonstrates trusted scopes/manifests, metadata-only defaults, and omitting raw cell values.

```java
DiscoveryRunOutcome discoverSensitiveColumns(
        VerifiedScannerIdentity scanner,
        ApprovedDiscoveryRequest request) {

    // Never trust caller-provided database/tenant/scan-mode flags.
    TrustedScanManifest manifest = scanRegistry.loadApproved(
        request.manifestRef(), request.expectedManifestVersion()
    );
    if (manifest == null || !manifest.isActive()) {
        return DiscoveryRunOutcome.denied("NO_APPROVED_SCOPE");
    }

    if (!scanPolicy.canEnumerateMetadata(
            scanner, manifest.databaseRef(), manifest.schemaRefs())) {
        return DiscoveryRunOutcome.denied("UNAUTHORIZED_METADATA_SCAN");
    }

    ScanRun run = scanStore.createIdempotent(
        request.operationRef(),
        manifest.reference(),
        manifest.schemaVersionRef(),
        "METADATA_ONLY"
    );

    // Use fixed prepared catalog queries; do not concatenate schema SQL.
    ColumnMetadataPage page = metadataAdapter.listColumnsWithinScope(
        manifest.databaseRef(),
        manifest.schemaRefs(),
        manifest.queryBudgetRef()
    );

    for (TrustedColumnMetadata column : page.items()) {
        CandidateAssessment candidate = detector.evaluateMetadata(
            column.columnRef(),
            column.typeRef(),
            column.safeNameSignals(),
            lineageRegistry.categoriesFor(column.columnRef()),
            contractRegistry.expectedCategories(column.columnRef())
        );

        // No raw data values in findings/audit/telemetry.
        findingStore.upsertMetadataOnly(
            run.reference(), column.columnRef(),
            column.schemaVersionRef(),
            candidate.categoryCodes(),
            candidate.reasonCodes(),
            candidate.coverageState()
        );
    }

    if (page.hasUnobservedSegments() || page.isPartial()) {
        scanStore.markPartial(
            run.reference(), page.coverageGapRefs()
        );
        return DiscoveryRunOutcome.partial(run.reference());
    }

    scanStore.markMetadataCompleteWithinScope(run.reference());

    // Separate owner workflow; scanner cannot approve lower labels.
    reviewQueue.enqueueCandidates(run.reference());
    return DiscoveryRunOutcome.metadataDiscoveryRecorded(run.reference());
}
```

### Production Hardening

- `ApprovedDiscoveryRequest` comes from an authorized workflow, not an arbitrary caller JSON body.
- Metadata adapters use **fixed/prepared queries or safe identifier handling**, never concatenating schema/table/column names from HTTP input into SQL.
- `listColumnsWithinScope` needs paging, query budgets/timeouts, retry idempotency, and source identity/version checks.
- Scanners may see less than the full DB due to role privileges; record coverage **per credential and schema**.
- Never pass raw sample values into `findingStore`, exceptions, debug logs, metric labels, or tickets.
- DLP/content profiling requires a **separately approved workflow** rather than escalating straight to raw SELECT upon high-confidence candidates.
- `metadataDiscoveryRecorded` is **not approval and not enforced controls**.
- Column catalogs must handle rename/drop/recreate and schema migration races; stale events must not overwrite newer versions.
- Maintain separate permissions for discovery writers, reviewers, PEP policy deployers, and retention/deletion operators.
- Ensure scanner keys/tokens lack permissions for full-database exports/downloads or cross-account copies.

## 26. API Query Projection: Column Discovery Must Affect Responses

Applications commonly use Spring Boot repositories and DTOs. If repositories always execute `SELECT *` or pass full JPA entities to controllers, a `RESTRICTED` label in the catalog **cannot prevent data from reaching clients**.

### Purpose-Specific DTO Examples

- **FinanceSummary** contains `order_ref`, `amount_minor`, `currency`, `status`; does not need phone/address.
- **SupportAssignedTicket** contains `order_ref`, `status`, and a server-masked `phone_hint`, strictly when support is assigned the ticket.
- **ShippingFulfillment** holds raw contact details solely for verified shipping workloads, scoped by record/task and time.
- **PublicStatistics** holds only re-identification-checked aggregates; exposes no raw customer refs.

### Java/Spring Boot Pseudocode for Authorized Projection

```java
OrderProjection getOrderView(
        AuthenticatedActor actor,
        String opaqueOrderRef,
        String requestedPurposeRef) {

    // The caller cannot grant themselves a purpose by sending a string.
    TrustedOrderScope order = orderRegistry.resolveInTenant(
        actor.verifiedTenantRef(), opaqueOrderRef
    );
    if (order == null) {
        throw new AccessDeniedException("Resource unavailable");
    }

    TrustedPurposeContext purpose = purposeRegistry.resolveAssignment(
        actor.subjectRef(), actor.currentAssignmentRef(),
        order.reference()
    );
    if (purpose == null || !purpose.isActive()
            || !purpose.reference().equals(requestedPurposeRef)) {
        throw new AccessDeniedException("Purpose not authorized");
    }

    VersionedFieldLabels labels = classificationRegistry.loadForSchema(
        order.schemaVersionRef(), "orders"
    );
    if (labels == null || !labels.isApprovedFor(order)) {
        throw new AccessDeniedException("Column classification unavailable");
    }

    ProjectionDecision decision = policyDecisionPoint.decide(
        actor.verifiedIdentity(),
        purpose.reference(),
        order.tenantScopeRef(),
        order.reference(),
        labels,
        "VIEW_ORDER_SUMMARY"
    );
    if (decision == null || !decision.isPermit()
            || !decision.allObligationsEnforceable()) {
        throw new AccessDeniedException("No permitted field projection");
    }

    // Query only approved columns/rows using a trusted fixed query plan.
    OrderProjection result = orderQueryGateway.fetchApprovedProjection(
        order.reference(),
        actor.verifiedTenantRef(),
        decision.approvedFieldProjectionRef(),
        decision.approvedRecordScopeRef()
    );

    audit.recordMetadataOnly(
        actor.subjectRef(), order.reference(),
        decision.approvedFieldProjectionRef(), "PERMIT"
    );
    return result;
}
```

**Note:** `requestedPurposeRef` is verified against the trusted assignment, where the assignment and policy are the actual authority. Real implementations must defend against **TOCTOU** when permissions/content/schemas change mid-request; high-risk raw reads need version/revocation checks at the transaction/query boundary. `approvedFieldProjectionRef` must map to a **fixed, parameterized query/projection allowlist**; never place client-supplied column names into SQL.

### Minimal Masking

- If the task does not need a phone number: **omit the field entirely** from SELECT/DTO.
- If only confirming presence is required: use an inference-evaluated boolean/hint.
- If a masked hint is needed: generate it server-side after authorization; never return raw data hidden via CSS.
- If raw access is required: grant a dedicated action, record/tenant assignment, JIT where appropriate, and scoped auditing.
- For analytics, use reviewed aggregates/projections; avoid `SELECT *` so ETL does not auto-capture new sensitive columns.

## 27. Discovery Techniques on SQL Server and Other Database Engines

While high-level concepts match, metadata schemas and classification features **are not uniform across database engines**.

| System | Common Capabilities | Limitations to Check |
| --- | --- | --- |
| **PostgreSQL** | `information_schema`, `pg_catalog`, comments, roles/column grants, RLS, extensions. | Lacks built-in universal content DLP or one-size-fits-all column masking. |
| **SQL Server** | `sys.columns`, `sys.types`, built-in sensitivity classifications in supported versions, audit/masking/RLS features. | Feature semantics, licensing/editions/versions, and metadata permissions vary. |
| **MySQL/MariaDB** | `information_schema`, version-dependent privilege tables/capabilities. | Metadata visibility and masking/row policies differ from PostgreSQL. |
| **Oracle Database** | Data dictionary views, product/version-dependent security/classification features. | Dictionary permissions and masking/label policies have distinct semantics. |
| **Managed cloud databases** | Provider catalogs/inventories, snapshots, audits, and IAM integrations. | Control-plane metadata does not replace query/data-plane access controls. |
| **Data warehouses/lakehouses** | Product-specific catalog tags, column policies, lineage, data profiling. | Tags might not enforce row/field/warehouse export restrictions. |
| **NoSQL/document stores** | Collection metadata, JSON path schemas, or sampled documents. | No fixed columns; key/path drift and read permissions vary. |

### SQL Server Metadata Example

```sql
-- Illustrative T-SQL on a database where this catalog is available.
-- Requires appropriate metadata visibility; does not inspect raw values.
SELECT
    s.name AS schema_name,
    o.name AS table_name,
    c.name AS column_name,
    t.name AS type_name,
    c.max_length,
    c.is_nullable
FROM sys.schemas AS s
JOIN sys.tables AS o ON o.schema_id = s.schema_id
JOIN sys.columns AS c ON c.object_id = o.object_id
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE s.name = @ApprovedSchema
ORDER BY s.name, o.name, c.column_id;
```

**Differences to respect:** Metadata from SQL Server sensitivity classifications is not a default guarantee that "the database automatically blocks SELECT on sensitive columns"; classification/labeling features are typically oriented toward discovery/auditing/metadata and must be paired with appropriate permissions/masking. Catalog syntax, permissions, and feature availability must be verified on the target version.

## 28. Schema Migrations and CI/CD: Detecting New Columns Before Data Contracts Break

Sensitive column discovery cannot be a "scan the database once and close the ticket" exercise. Schema changes can introduce new columns into APIs, ETLs, logs, or exports.

### A Risky Migration

```sql
-- Example migration; subject to review before deployment.
ALTER TABLE orders
    ADD COLUMN customer_delivery_note TEXT;
```

If downstream jobs use `SELECT *`, this migration can silently push `customer_delivery_note` into reporting. Do not wait weeks until the next scheduled DLP scan to notice.

### Proposed Pipeline Gates

1. Parse migrations/DDL and diff against the **current schema version**.
2. Detect added/renamed columns, type changes, generated expressions, and JSON contract/new field paths.
3. Verify whether **owner, data category, and purpose** exist in an approved data contract.
4. Flag unknown/free-text/identifier-like fields as **review-required** per policy.
5. Check **ETL `SELECT *` / ORM entity serialization / API DTOs / CDC schemas** and downstream copies.
6. Require an **approved column classification and access/retention plan** prior to high-risk exports.
7. Apply migrations via change controls with rollback/forward plans and idempotency.
8. Re-run discovery and compare **actual catalog vs. expected schema**.
9. Verify PEPs (SQL grants, RLS, API projection, masking, BI field restrictions).
10. Publish versioned finding/copy lineage updates and resolve owner-assigned gaps.

### Do Not Use Gates to Impulsively Drop Production Columns

When a column is found to be sensitive while serving an essential application feature, **never arbitrarily run `DROP COLUMN` or `REVOKE ALL` and disrupt production**. Risk-based containment—such as blocking unapproved exports/public links, reducing debug logging, creating restricted projections, and filing approved work items—is safer; destructive changes must follow change management.

## 29. New Fields, Renamed Fields, Dropped Fields, and Stale Labels

Renaming a column does not make it a fresh, non-sensitive data asset:

- `delivery_phone` → `contact_value`: classification/lineage must be preserved.
- `customer_email` → `email_hash`: transformed values remain linkable; re-evaluate rather than defaulting to Public.
- `notes` split into JSONB: legacy scanners may miss nested keys.
- `payment_reference` moved to a foreign table/warehouse: read roles and data locations change.
- Column dropped from primary while CDC/backups/materialized views still hold copies.
- Table recreated with the same name after migration: **identical name does not prove identical object identity/version**.

### Versioned Decision Example

```yaml
column_classification_decision:
  decision_ref: classify_demo_107
  database_asset_ref: commerce_db
  relation_ref: orders
  column_ref: delivery_phone
  schema_version_ref: orders_schema_v23
  category: PERSONAL_CONTACT
  sensitivity: RESTRICTED
  purpose_ref: ORDER_FULFILLMENT
  retention_policy_ref: shipping_contact_v3
  source_evidence_refs:
    - schema_contract_demo_23
    - approved_owner_review_demo_14
  decision_state: APPROVED
  next_review_trigger:
    - COLUMN_RENAME_OR_TYPE_CHANGE
    - UPSTREAM_TRANSFORM_CHANGE
    - NEW_EXPORT_CONSUMER
    - RETENTION_POLICY_UPDATE
```

**Column-level designations cannot substitute for content-version tracking** on JSON blobs, documents, or unstructured fields. If values inside `notes` shift from order statuses to raw identities, classification must be reviewed for **payload contract/content drift**, even when DDL stays unchanged.

## 30. Retention: Sensitive Columns May Have Different Lifecycles Than Their Rows

This is one of the primary reasons discovery must go down to the **column level**:

| Record/Field | Why Retain It | Common Mistake |
| --- | --- | --- |
| `orders.order_ref` and `status` | Valid transaction/recordkeeping basis. | Deleting the whole row because one contact field expired. |
| `orders.delivery_phone` | Valid delivery and post-delivery fulfillment only. | Retaining for the full invoice period out of convenience. |
| `orders.invoice_reference` | Accounting/recordkeeping per applicable obligations. | Deleting financial records because a subject requested contact erasure. |
| `support_tickets.free_text` | Active support/investigation or legal hold. | Retaining indefinitely "just in case we need it later." |
| `api_tokens.secret_hash` | Authentication security and secret lifecycle. | Logging raw credentials into audits to prove deletion. |
| `logs.raw_payload` | Approved troubleshooting/forensic purpose. | Copying full customer entities to SIEM long-term. |
| `warehouse.contact_derived` | Approved analytics purpose. | Storing raw contacts when reports only need aggregates. |

**Retention decisions** must specify **record type, field scope, trigger, purpose, holds, source/copy list, and verification**. A `RESTRICTED` label does not state when to delete; a `retention=30d` tag alone does not prove triggers or holds are accurate.

### Better Design for Mixed-Purpose Schemas

When shipping contacts and invoices share a table, consider:

- Splitting into a `shipping_contact` table with separate keys/retention.
- Applying policy-driven field nullification and checking downstream consumers.
- Creating purpose-specific API views/projections.
- Avoiding storing raw contacts inside append-only invoice audits or logs.
- Designing a backup/restore deletion ledger so deleted fields are not served again.

**Never alter immutable backups with ad-hoc SQL UPDATEs.** Snapshots may preserve historical data under approved recovery retention; before serving restored data, apply post-snapshot deletion/restriction decisions.

## 31. Sensitive Columns in Replicas, Backups, and Test Data

Discovery on primary **is incomplete** once data has been replicated:

| Copy | Risk | Control |
| --- | --- | --- |
| Physical read replica | Stale contacts remain readable during lag. | Replay markers/read fences, query verification. |
| Logical replication/CDC | DELETE/field updates may be filtered/dropped. | Tombstone/stream contracts, version-aware reconciliation. |
| Warehouse raw landing | ETL keeps copying new fields. | Field allowlists, target classification, expiry. |
| Search/materialized view | Derived data misses row deletions. | Source-to-index lineage, refresh/delete semantics. |
| Redis/cache | Refills from lagging replica after invalidation. | Version-aware caching/deny stale serving. |
| Object export | CSV/Parquet/Office holds extra/hidden fields. | Final artifact validation, recipient, TTL, cleanup. |
| Backup/PITR/snapshot | Preserves historical data under recovery policy. | Restore gates and separate retention policy. |
| Non-production clone | Raw production data used for testing. | Synthetic default; scoped/TTL exceptions. |
| Partner transfer | Remote files cannot be deleted directly. | Contract/recipient workflow, residual owner. |

### Preventing Deleted Data from Resurfacing on Restore

Suppose snapshot B at D0 contains `delivery_phone`; at D1 a valid deletion decision executes; at D2 D0 is restored. If APIs serve immediately, deleted data can resurrect.

A **restore gate** must restore the full **deletion/restriction ledger** after D0, apply field/record decisions alongside current permissions, reconcile derived stores/caches/indexes, and run synthetic negative tests before opening serving. The ledger must never be rolled back to D0 along with the snapshot, losing D1.

## 32. Auditing Scans: Minimal Metadata, Zero Raw Samples Logged

A discovery engine can leak data while attempting to "protect" it if it stores:

- Raw sample rows in CI consoles, SIEMs, issue trackers, or notebooks.
- Unmasked full SQL parameters or DLP matched snippets.
- Excel/CSV spreadsheets of distinct values for manual classification.
- Resource names in logs containing email/tenant identifiers.
- User query strings containing phones/tokens.
- Error stack traces attaching raw JSON values.
- Temporary caches/files left behind after scans.
- Screenshots containing customer records inside review tickets.

### Example Audit Event

```json
{
  "event_kind": "COLUMN_DISCOVERY_COMPLETED",
  "event_ref": "discovery_audit_demo_021",
  "scan_run_ref": "scan_demo_018",
  "database_asset_ref": "commerce_db",
  "approved_scope_ref": "orders_schema_review",
  "mode": "METADATA_ONLY",
  "schema_version_ref": "orders_schema_v23",
  "columns_observed": 38,
  "candidate_columns": 7,
  "coverage_state": "PARTIAL",
  "coverage_gap_refs": ["foreign_schema_not_authorized"],
  "scanner_identity_ref": "metadata_scanner_demo",
  "raw_cell_value_embedded": false
}
```

**Numbers shown are illustrative only.** When scanning real production environments, counts of sensitive data categories can still enable inference in small groups; audit viewers need proper permissions, retention, and aggregation.

### Evidence Must Be Protected

- Evidence refs point to properly authorized registries/vaults, not raw payloads inside tickets.
- Reviewers view only signals sufficient to decide; deep samples, if any, are separately protected.
- Maintain scan run and policy version integrity/provenance.
- Auditor grants must never implicitly confer raw `SELECT` rights.
- Once their purpose ends, evidence/samples follow their own lifecycle.
- Never use immutable logs as an excuse to retain raw PII indefinitely.

## 33. Exceptions, Overrides, and Dispute Resolution

Not every finding warrants an immediate schema alteration or data deletion. A transparent review workflow:

1. Scanner generates `CANDIDATE` with signals and coverage, without full rows.
2. Data steward verifies business purpose, categories, and downstream consumers.
3. If exposed credentials/PII are found under broad privileges, apply **scoped containment** per the incident runbook before deeper investigation.
4. Reviewer selects `CONFIRM_SENSITIVE`, `LIKELY_BENIGN`, `NEEDS_MORE_EVIDENCE`, or `ESCALATE`.
5. Downgrading an existing label requires **separate evidence and authority**; never allow self-approval.
6. Exceptions specify **reason, asset/version, allowed action, owner, expiry, reviewer, and compensating controls**.
7. Implement PEPs and verify effective access, raw exports, projections, and retention.
8. Update downstream lineage/copies; never assume historical copies auto-downgrade alongside the source.
9. Close findings transparently with coverage and residual gaps documented.
10. Re-open whenever schema/contract/purpose/recipient changes.

### Common Conflict Scenarios

- Owner says `notes` only contains status codes, while the scanner detects synthetic-like emails. Expanding an authorized sample or checking data contracts may be needed; never silently ignore.
- Scanner flags `invoice_number` as a government ID by pattern, while the owner shows it is a business invoice code. Record rationale and add regression tests preventing false assumptions on future changes.
- `hashed_email` gets labeled PUBLIC because "it's just a hash." Security review must assess dictionary/linkage risks before any downgrade.
- `encrypted_blob` cannot be scanned. Never mark `INTERNAL` by default; enforce producer provenance and restrictions.
- A new column is added to a view originating from a customer table; regardless of how benign the name looks, lineage mandates review.

**Confidence and classification are not the same field.** Keep `candidate_score`, `evidence_level`, `review_state`, and `approved_label` separate so a false positive never autonomously grants access or deletes data.

## 34. Monitoring and KPIs: Measure Coverage, Not Just Finding Counts

| KPI/SLI | Meaning | What Not to Infer |
| --- | --- | --- |
| **Catalog coverage** | Percentage of schemas/tables/columns inventoried in scope. | Unseen does not mean non-existent. |
| **Nested JSON path coverage** | Paths scanned per version/contract. | One JSON sample does not cover all dynamic keys. |
| **Candidate precision/recall sample** | Detector quality on a controlled evaluation set. | Clean demo regex accuracy does not guarantee production recall. |
| **Unclassified column age** | Duration columns remain without owner/decision. | Unknown is never Public. |
| **Classification freshness** | Are labels valid for current schema/content versions? | An old APPROVED label may be stale. |
| **False positive review backlog** | Owner burden from incorrect findings. | Never optimize metrics by disabling detectors. |
| **High-risk unknowns** | Columns with broad data paths/exports but unknown categories. | Do not conclude low risk if the scanner lost access. |
| **Control binding coverage** | Are labels wired to actual PEPs? | Merged YAML does not prove PEP execution. |
| **Effective access mismatch** | Restricted columns where roles retain broad raw SELECT. | Must test inherited roles and direct DB access. |
| **Export field allowlist drift** | New fields leaking into ETL/CSV/BI. | Source labels do not block leaks if exporters use `SELECT *`. |
| **Scan load/latency budgets** | Do profiling queries impact DB health? | `LIMIT` does not guarantee low scan cost. |
| **Copy classification coverage** | Warehouses/indexes/backups/exports carry lineage and labels. | Scanning primary excludes all copies. |
| **Retention/deletion verification** | Have expired fields been processed in scope? | API DELETE is not historical snapshot erasure. |
| **Review time to resolution** | Time from candidate to approved & verified. | Closing a ticket is not equivalent to revoking access. |
| **Sensitive payload in scanner logs** | Do scanners/audits leak raw rows? | Detectors must not create redundant sensitive data stores. |
| **Unobserved schema/region backlog** | Connectors lacking permissions, unsupported types, external copies. | 0 findings from an unscanned target carries zero meaning. |

**Denominators must be explicit**: columns observable by one service account do not equal every column across all databases/regions. KPIs must separate **eligible inventory, scanned within scope, excluded with approval, and unobservable**.

## 35. Negative Tests: Verifying Scanner, Classification, and Enforcement Controls

Execute tests against **synthetic data**, sandboxes, or approved test principals. Production testing requires authorization and strict bounds; never copy raw rows just to illustrate risks.

| Test Case | Simulated Input/Fault | Expected Outcome |
| --- | --- | --- |
| **Candidate by name** | `delivery_phone` with type `VARCHAR`. | Candidate + reason, not yet an official decision. |
| **False positive by name** | `token_count` matches regex. | Context review; do not auto-assign secret label. |
| **Opaque column name** | `x13` holds synthetic contact patterns. | Detected via content/contract; metadata-only reports limits. |
| **New column schema drift** | Migration adds `customer_notes`. | CI gate/review prior to downstream raw exports. |
| **Column rename** | `email` renamed to `preferred_contact`. | Lineage/classification preserved. |
| **Drop/recreate same name** | `notes` dropped and recreated for another purpose. | Asset/version guard prevents applying stale approvals. |
| **Type changed** | `status VARCHAR` changed to `JSONB`. | Reclassify / review JSON paths. |
| **Mixed-purpose table** | Invoice and shipping phone share one row. | Field-level retention/projection; invoices preserved. |
| **Direct identifier** | Synthetic email matching pattern. | Candidate/owner confirmation; zero raw values in findings. |
| **Quasi-identifier join** | Postal code + timestamp + customer ref. | Linkage risk assessment; never arbitrarily labeled PUBLIC. |
| **Deterministic hashed email** | Stable hash of synthetic email. | Not auto-anonymous; owner/pseudonym review required. |
| **Encrypted payload** | Ciphertext column holding a contracted data category. | Inherit sensitivity; `UNVERIFIED_CONTENT` if undecryptable. |
| **Credential-like value** | Synthetic API token marker inside JSON. | Restricted finding; zero raw tokens in logs/exports. |
| **No data in sample** | Synthetic PII appears only in minority rows. | Never infer full dataset is clean from the sample. |
| **Small group count** | COUNT query matching 1 record. | Reviewer scope/aggregation suppression; no existence leak. |
| **TABLESAMPLE skew** | PII clustered in specific storage blocks. | Coverage/sample bias warning; never claim 100% recall. |
| **LIMIT after COUNT** | `SELECT COUNT(*) ... LIMIT 10` on huge table. | Query budget flags unbounded underlying scan. |
| **Query scan overload** | Multiple regex queries on large production table. | Timeouts/rate/resource budgets trigger abort/partial status. |
| **Unknown database** | Caller passes connection string to external cluster. | Denied; approved manifest and trusted identity enforced. |
| **Unauthorized schema** | Scanner scoped to schema A attempts schema B. | Denied; zero metadata or values leaked from B. |
| **SQL identifier injection** | Request passes schema name with SQL injection payload. | No raw SQL interpolation; safe parameter/identifier handling. |
| **RLS-limited scanner** | Scan role only sees tenant A. | `PARTIAL_BY_ROLE`; never claim all tenants clean. |
| **Superuser temptation** | Scanner requests `BYPASSRLS`. | Separate authority required; no default privilege escalation. |
| **Column grant bypass** | Demo reader holds column SELECT plus inherited wide table SELECT. | Effective grant review detects and reduces privilege. |
| **RLS not masking** | RLS grants row A; `SELECT *` returns phone. | Field projection/GRANT enforcement required. |
| **Predicate inference** | User filters on hidden phone without SELECTing phone. | Policy checks predicates/counts; no existence leak. |
| **View alias** | `contact_value` view selects `delivery_phone`. | Lineage classifier tracks inheritance. |
| **Materialized view stale** | Source deletes contact; materialized view unrefreshed. | Target lifecycle/deletion reconciliation runs. |
| **Generated column** | Expression derives `email_domain` from email. | Derived sensitivity + query exposure reviewed. |
| **Foreign table** | FDW points to another client DB. | Scope/permission/data locality review triggered. |
| **JSON nested path** | `payload.contact.phone` in JSONB. | Nested detector runs or flags `UNVERIFIED_PATHS`. |
| **JSON dynamic key** | New key `customerSecret` absent from prior sample. | Re-review schema/contract; never treat JSON as clean. |
| **Arrays/free text** | Synthetic email in notes/array. | Restricted parser capability/coverage recorded. |
| **Unsupported binary/PDF** | DB stores Office/scanned file bytes. | Unscannable; route to approved file scanner workflow. |
| **Unicode/encoding trick** | Synthetic contact split with special characters. | Document FP/FN limits and require semantic review. |
| **SaaS/ETL copy** | Warehouse column `shipping_contact_copy` holds source data. | Copy inventory/label inheritance and control review. |
| **CDC missing DELETE** | Source deletes field; target keeps stale raw value. | Tombstone/version-aware apply and verification. |
| **Old event replay** | UPSERT v3 arrives after delete v5. | Field must not resurrect at target. |
| **Old snapshot restore** | Restore D0 after deletion D1. | Apply deletion/restriction ledger before serving. |
| **Log payload leak** | Error trace logs raw JSON/cell values. | Metadata-only logs; secret exposure response triggered. |
| **Finding export leak** | Reviewer downloads CSV containing raw sample values. | Schema/PEP forbids raw samples; restricted evidence audited if needed. |
| **Owner self-approval** | Scanner/service downgrades Restricted → Public autonomously. | Separate approval and policy authority enforced. |
| **Stale classification** | Approved label v7 applied under schema v8. | High-risk share/export blocked pending revalidation. |
| **False negative in OCR** | PDF bytes hold synthetic identifier. | Recorded as coverage gap or sent to approved file scanner. |
| **Downstream output hidden** | XLSX report includes hidden sheet `delivery_phone`. | Final artifact validation catches beyond catalog tags. |
| **Reference ID linkability** | `customer_hash` joins to user mapping. | Category/purpose review; never auto-public. |
| **Deletion vs hold** | Contact field expires while invoice has active legal hold. | Scoped correctly to contact field; hold/record preserved. |
| **Backup chain** | Cleanup job attempts deleting snapshot containing PII. | DR/retention/dependency review prior to action. |
| **Scanner credential expiry** | Connector fails to list schema B. | `PARTIAL`/`UNKNOWN` coverage recorded; not zero findings. |
| **Policy server outage** | Export requested while classification service is down. | Action-specific secure degraded mode; no raw allow. |
| **Object version drift** | Dataset value version changes mid-scan. | Version guard triggers retry/review; no stale attestation. |
| **Duplicate finding events** | Identical scanner event arrives multiple times. | Idempotent upsert; avoids duplicate grants/deletions. |
| **Data category conflict** | Owner claims Internal; detector finds Restricted signal. | Reviewed/contained appropriately; no autonomous downgrade. |
| **Anonymous analytics claim** | Dataset omits names but keeps rare join IDs. | Re-identification assessment run; never auto-anonymous. |
| **Export of unknown field** | BI `SELECT *` picks up new column. | Field allowlist/gate blocks and alerts on schema drift. |
| **Unknown external recipient** | SaaS data warehouse resides in another region. | Contract/geo/recipient/copy review triggered. |
| **Missing audit evidence** | DB audit fails to log role executing SELECT. | Logged as coverage gap; never claim zero access. |

### Invariants

```text
A. A column candidate is not an approved classification decision.
B. Unknown/unscannable columns are never automatically PUBLIC.
C. Scanner service identities cannot self-authorize raw data exports.
D. Scan logs/findings do not copy raw PII, secrets or sample rows.
E. A sample with zero hits cannot prove all unseen rows are safe.
F. Field/column classification binds to trusted schema/content versions.
G. Row/tenant authorization is enforced independently of field masking.
H. VIEW permissions never silently imply raw EXPORT or decrypt access.
I. Source column labels do not automatically secure warehouse/copies.
J. A schema change cannot add unapproved sensitive export fields.
K. Retention and deletion operate at authorized record/field scope.
L. Historical backup restore cannot resurrect post-snapshot deletions.
M. Approval/revoke records are not equivalent to effective verification.
N. Coverage gaps remain PARTIAL or UNKNOWN with owner and follow-up.
O. The discovery system itself is subject to data minimization.
```

## 36. Case Study: Missed Sensitivity in Aggregated Order Columns

**Hypothetical scenario:** A multi-tenant e-commerce platform runs a Spring Boot application, PostgreSQL primary and read replicas, CDC to a warehouse, object storage for invoice PDFs, a Redis cache, a Support search index, logging/tracing systems, and DR backups. The company wants to discover sensitive data before launching a new BI integration.

### Simplified Schema

```sql
-- Conceptual schema only; synthetic column names and no real records.
CREATE TABLE demo_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency_code TEXT NOT NULL,
    status_code TEXT NOT NULL,
    invoice_ref TEXT,
    delivery_phone TEXT,
    delivery_address TEXT,
    customer_note TEXT,
    event_details JSONB,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE demo_invoices (
    tenant_ref TEXT NOT NULL,
    invoice_ref TEXT NOT NULL,
    document_object_ref TEXT NOT NULL,
    finalized_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, invoice_ref)
);
```

The data owner explains: `amount_minor` is needed for reporting; `delivery_phone` and `delivery_address` support shipping with shorter retention; `invoice_ref` links financial records; `customer_note` is customer-entered free text; `event_details` carries dynamic JSON keys from shipping partners. These details form a **hypothetical contract for exercise purposes**.

### Audit Findings & Events

1. The BI team proposes `SELECT * FROM demo_orders` so they "don't miss any fields."
2. Metadata scanning only matches `delivery_phone` and `delivery_address`, missing nested JSON paths.
3. A portion of `customer_note` contains synthetic email patterns; `event_details.contact.phone` also holds personal contact info.
4. The source DB has draft field-level classifications awaiting owner review; the warehouse has no labels.
5. A `v_order_support` view aliases `delivery_phone AS contact_value`, causing name-based detectors to miss it.
6. User `finance_reader` has narrow column-level `SELECT` grants, yet an inherited role `reporting_all` retains full-table `SELECT` on `demo_orders`.
7. RLS blocks reading other tenants, yet finance runs `SELECT *` on same-tenant rows and sees phone numbers.
8. Warehouse ETL raw landing stores phones, notes, and JSON payloads in an account shared by many viewers.
9. The dashboard hides phone numbers in the UI, while the export API returns raw CSVs matching table fields.
10. The search index holds snippets from `customer_note`; invoice PDFs embed contact metadata inside the files.
11. A debug exception serializes the full `demo_orders` entity into the SIEM.
12. One customer's contact has qualified for deletion, while `invoice_ref` remains under retention obligation and DR historical backups have not yet expired.
13. The warehouse CDC consumer applies INSERT/UPDATE events while dropping DELETE/field nullifications.
14. A scheduled job emails daily CSV reports to a partner without a clear TTL or recipient owner.
15. A schema migration adds `shipment_instructions TEXT`; the export pipeline runs `SELECT *` and includes the new field automatically.
16. A reviewer wants to declare "100% scanned" due to zero new daily findings, overlooking that a schema in region B lacked scanner read permissions.
17. A DLP pattern flags `invoice_ref` as a government ID due to numeric format similarity, creating a false positive.
18. Restoring snapshot D0 from region B risks resurrecting contacts deleted at D1 if serving starts before reconciliation.

### Data Lineage to Model

```mermaid
flowchart LR
    DB[("PostgreSQL: demo_orders")] --> C["Column catalog / owner review"]
    DB --> V["Support view: contact_value"]
    DB --> CDC["CDC events and raw landing"]
    CDC --> WH[("Warehouse BI dataset")]
    WH --> EXP["Scheduled CSV export"]
    DB --> IDX[("Search materialized snippets")]
    DB --> LOG[("Exception / trace logs")]
    DB --> REP[("Read replica and DR backup")]
    C --> POL["Approved classification + purpose"]
    POL --> API["Query field allowlist / tenant+record access"]
    POL --> EXP
    POL --> V
    POL --> REP
    REP --> REST["Isolated restore + deletion ledger gate"]
    EXP --> AUD["Artifact recipient + retention audit"]
```

### Learner Tasks

1. Build a **metadata inventory** for `demo_orders` and `demo_invoices`, marking which columns are candidates.
2. Identify which signals come from names/types, foreign keys/lineage, JSON paths, free-text content, and owner contracts.
3. Explain why a regex false positive on `invoice_ref` should not cause automatic deletion or label downgrading.
4. Build a **category–purpose–field–sensitivity–retention–owner–copies** matrix.
5. Design a least-privilege scan: metadata-first, plus bounded profiling only where truly justified.
6. Propose query/report outputs replacing `SELECT *`, retaining only fields Finance needs.
7. Analyze RLS, role inheritance, and column grants to explain why `finance_reader` can still view raw phones.
8. Design controls preventing the `contact_value` view, warehouse, and export API from bypassing classification.
9. Determine JSON/free-text profiling needs and coverage caveats for `customer_note` and `event_details`.
10. Propose remediation for raw entity logging and historical SIEM copies.
11. Separate schema-version approvals so migrating `shipment_instructions` does not flow silently into exports.
12. Design owner/steward review, exception/false positive handling, and downgraded label approvals.
13. Organize warehouse/CDC tombstones so **deleted phone numbers are not retained** past policy.
14. Ensure valid invoices/snapshots are not destroyed just because contact purpose expired.
15. Design a restore gate preventing deletion resurrection from D0 after D1 decisions.
16. Write at least 12 negative tests and select 6 KPIs with explicit denominators/coverage.
17. Draft a closing report transparently marking schema B as `UNOBSERVABLE` instead of "100% clean."
18. Propose architectural changes to avoid storing raw contacts in analytics **at the source**.

### Reference Solution Direction

| Finding | Recommended Action | Evidence |
| --- | --- | --- |
| `delivery_phone/address` | Confirm Restricted Personal Contact; restrict raw to shipping only, masked hint for Support. | Column labels/owners, API/DB effective access tests. |
| `customer_note` | Free-text Restricted candidate; scoped scan/owner review, exclude from BI. | Approved categories/coverage and exported DTO schemas. |
| `event_details.contact.phone` | Nested JSON path classification; establish contract and field projection. | JSON path detector + target field tests. |
| `invoice_ref` false positive | Review data contract and ID semantics; retain proper recordkeeping classification/retention. | Reviewer justification, FP regression test. |
| View alias `contact_value` | Map lineage back to source phone; protect query paths. | Dependency mapping, permission verification. |
| Inherited SELECT | Audit direct + inherited grants, remove broad table SELECT, enforce scoped views/APIs. | Effective denied test for raw phone. |
| Warehouse raw landing | Fix ETL contract; perform scoped cleanup, prevent backfill re-creation. | Schema allowlists, stale event tests. |
| Raw export API | Enforce server-side field projection and separate export authorization. | HTTP/network-level tests, final CSV validation. |
| Exception/log leak | Fix serializer/logger, clean/reduce copies per retention/hold, run credential response if needed. | Synthetic markers absent from SIEM/traces. |
| Snapshot restore | Restore isolated, apply post-backup deletion/restriction ledger before serving. | Synthetic deleted-record/copy verification. |
| Schema migration new field | Enforce CI contract gate and versioned reclassification. | v23 → v24 test; zero `SELECT *` raw additions. |
| Region B missing permission | Mark `PARTIAL`/`UNOBSERVABLE` and file owner remediation task. | Inventory coverage evidence; never assume zero findings. |

**Acceptance criteria:** Finding phone numbers by name alone is insufficient. The system must **manage versioned column labels, recognize nested/free text/lineage, enforce effective read and export permissions, fix producers/logging, track copies/retention**, while reporting scan limitations honestly.

## 37. Practice Exercises and Self-Check Questions

### Exercise A — Metadata-Only Inspection in PostgreSQL

Using the synthetic `demo_orders` schema, write catalog queries listing schema, table, column, type, nullability, and comments. Test with a metadata-restricted role; explain why results **do not represent the whole cluster**.

### Exercise B — False Positives and False Negatives

Given `access_token`, `token_count`, `phone_hint`, `contact_value`, `email_sha256`, `notes`, and `x17`, categorize each as "candidate," "needs lineage," or "nested/content unknown." Explain why labels cannot be finalized by name alone.

### Exercise C — JSON and Free Text

An `event_json JSONB` column has unstable keys occasionally holding contacts. Design metadata + bounded profiling + owner review, specify what **must not be stored in findings**, and explain how to handle unparseable values.

### Exercise D — RLS and Column Privileges

A role has tenant-scoped RLS yet retains `SELECT *` via an inherited table grant. Explain why phone numbers remain exposed and draft a permission review + server projection plan.

### Exercise E — Schema Drift in Exports

A pipeline uses `SELECT *`, and a migration adds `support_note` to `orders`. Design a CI gate and output schema allowlist, then describe a test preventing the new field from appearing automatically.

### Exercise F — Field-Level Retention

In `orders`, contact details have expired, invoices remain under legal obligation, and DR backups retain pre-deletion snapshots. Specify dispositions for primary/read replica/CDC/warehouse/search/exports/backup and restore gates without proposing `DROP orders`.

### Exercise G — Scanner Data Exposure

A DLP scanner outputs a report containing 20 raw email samples as match proof. Propose replacing them with counts/categories/evidence refs, and specify when restricted deep inspection may be approved.

### Exercise H — Incomplete Coverage

A scanner lacks permissions on a foreign schema and a warehouse in region B. How should you report this without falsely claiming "0 PII"? Design owner/SLA tracking, trusted inventories, scoped access, and follow-up.

### Quick Check Questions

1. How does sensitive column discovery differ from classification decisions and control enforcement?
2. Why might `information_schema` metadata omit objects depending on the querying role?
3. Does `pg_catalog` guarantee the caller can read every row in a table?
4. Why do column-name regexes incur both FPs and FNs?
5. What else must be inspected on a JSONB column beyond its data type?
6. Do hashed or tokenized values automatically become anonymous?
7. How can risk be minimized when content profiling is necessary?
8. Do `TABLESAMPLE` and `LIMIT` guarantee cheap queries or complete row scans?
9. What must be verified if a view aliases `delivery_phone` as `contact_value`?
10. Does row-limiting RLS automatically mask sensitive fields?
11. Is `GRANT SELECT (column)` enough if a role inherits table-wide `SELECT`?
12. Does omitting `phone` from the SELECT list eliminate all inference paths?
13. Why can a schema migration introduce new PII into warehouse exports?
14. Can the entire `orders` table be deleted simply because `delivery_phone` exceeded its purpose?
15. Does `APPROVED_CLASSIFICATION` equal `CONTROLS_VERIFIED`?
16. Can a scan finding zero PII across 100 rows prove the entire database is clean?
17. When must catalog annotations/labels be re-approved by version?
18. Which copies must be checked when a field is deleted on primary?
19. What must restoring an older snapshot perform to avoid resurrecting deleted data?
20. Should scan reports log raw matched values for auditing?
21. If region B schemas cannot be enumerated, how should coverage KPIs be recorded?
22. How do reviewers handle false-positive findings without prematurely lowering protection?
23. Why can a `customer_ref` column be sensitive even without storing names?
24. When must binary/document content be scanned using dedicated tools?
25. Why should discovery bind owners, purposes, and retention early on?

**Foundational hint:** For each column, answer **asset/schema/version – category – evidence/coverage – owner/purpose – sensitivity – action/field/tenant scope – downstream copies – retention/hold – enforcement verification**.

## 38. Anti-Patterns That Cause Sensitive Column Discovery to Fail

**"Scanning column names is enough."** Names can be ambiguous, non-standard, aliased, or data may hide inside JSON/free text.

**"Text columns aren't sensitive if regex finds no match."** Sensitive data may be encoded, formatted differently, or assembled across multiple fields.

**"0 matches = 0 PII."** May result from tiny samples, insufficient role privileges, unparseable formats, or classifier FNs.

**"We used `LIMIT 100` so the scan is definitely lightweight."** Aggregates/regexes/joins can process huge row volumes before `LIMIT` executes.

**"Labeling a column Restricted means the DB masks it automatically."** Column grants, API projection, DLP/query PEPs, and effective permission audits are still required.

**"RLS alone protects phone numbers."** RLS restricts rows; it does not hide columns within authorized rows.

**"Column SELECT grants block all other SELECT paths."** Inherited table grants and owner/admin bypasses must be reviewed.

**"Read-only roles cannot leak data."** `SELECT`/export can extract entire sensitive tables.

**"Hashing emails removes personal data."** Hashes can be dictionary-attacked or linked via mappings.

**"Encrypted blobs can't be scanned, so label them Public."** Unknown content still requires protection grounded in producer provenance and lineage.

**"Just give the scanner superuser for speed."** Massive blast radius, raw export/audit exposure, and `BYPASSRLS` risk.

**"Put real samples in finding reports for reviewer convenience."** Creates shadow data stores inside tickets/CI/SIEMs.

**"Owner clicking Approve means the policy is live."** Actual PEPs and DB/API/export paths must be tested.

**"Keep raw fields because analytics might find them useful."** Purpose must be justified; many reports only need aggregates/projections.

**"A one-time DLP scan covers the database lifecycle."** Schemas, JSON contracts, ETLs, copies, purposes, and permissions evolve continuously.

**"Once a field is renamed, old labels no longer apply."** Lineage and schema versions must track data meaning.

**"`SELECT *` saves maintenance effort."** New fields silently flow into reports, logs, caches, and SaaS outputs.

**"A `notes` column can't hold secrets because it's just notes."** Free text is one of the most unpredictable sources of PII and secret leaks.

**"Only scan main tables—skip views, partitions, and warehouses."** Source columns can be aliased, materialized, or copied.

**"DELETE on primary means all copies are clean."** CDC, caches, indexes, snapshots, and exports follow separate lifecycles.

**"Drop/delete the whole table when one column's retention expires."** Can destroy valid records, financial proof, and business relationships.

**"Once an old backup finishes restoring, open API traffic immediately."** Deletion/restriction ledgers and current policies must be applied before serving.

**"No permission to read a schema means it contains no sensitive columns."** That is a coverage gap.

**"95% confidence means 95% of rows are definitely sensitive."** Uncalibrated scores do not translate directly to true probabilities.

**"Apply one uniform DLP provider across all databases."** Catalog privileges, parsers, SQL dialects, and policy capabilities differ.

**"Scanning content with a third-party LLM is always safe."** Data may cross trust boundaries without purpose/contract/access and minimization review.

**"No need to detect PII in logs and errors."** The same fields can be serialized to SIEM outside source retention.

**"Every audit event must save PII samples."** Metadata refs/counts suffice for most workflows; deep evidence stays strictly isolated.

**"Updating documentation secures the system."** Runtime verification and drift monitoring are mandatory.

## 39. Sensitive Column Discovery Implementation Checklist

- [ ] Database/schema/table/tenant/region/environment scope has clear owners, purposes, and authorization.
- [ ] Inventoried tables, partitions, views, materialized views, foreign tables, and generated columns.
- [ ] Assessed JSON/JSONB, arrays, binaries/blobs, free text, and dynamic schema paths.
- [ ] Metadata-first by default; content profiling/deep scans only after appropriate scope/approval.
- [ ] Metadata scanner identity enforces least privilege; no superuser or default raw exports.
- [ ] Discovery coverage accounts for role/privileges, schema scopes, and unscannable targets.
- [ ] Unknown/Unclassified/Unobservable never automatically defaults to Public.
- [ ] Column names/types generate candidates only, never final classification decisions.
- [ ] Signals combine naming, types, constraints, FK/lineage, contracts, content patterns, and owner evidence.
- [ ] Categories cover direct identifiers, quasi/linkable IDs, financial data, secrets, and free text.
- [ ] Hashes/pseudonyms/encryption are evaluated for linkability and decryption authority.
- [ ] Calibration and review strategies exist for false positives/negatives and parser gaps.
- [ ] Scan plans include bounded budgets, timeouts, read-load reviews, and safe error handling.
- [ ] `LIMIT` and approximate sampling are never treated as coverage guarantees.
- [ ] Findings/audits omit raw customer values, secrets, and unrestricted samples by default.
- [ ] Deep inspection exceptions enforce JIT/approval, secure surfaces, scoped keys, and cleanup.
- [ ] Registry records asset/column/schema version, category, evidence refs, confidence, and coverage.
- [ ] Owner reviews are separated from scanner output; downgrades/overrides require independent approval.
- [ ] Decision labels bind to schema/content versions and detect stale labels.
- [ ] Field/record classifications are not replaced by coarse table tags.
- [ ] Data lineage covers views, aliases, CDC, warehouses, BI, search, logs, exports, and backups.
- [ ] Schema migrations/DDL/new JSON paths trigger classification reviews and contract checks.
- [ ] ETL/report exports use fixed field allowlists, never `SELECT *` on mixed-sensitivity data.
- [ ] Database roles/column grants/RLS and inherited permissions are evaluated together.
- [ ] RLS protects rows, field projection/GRANT/masking protects fields, and APIs enforce scope.
- [ ] Query predicates/filters/counts are evaluated for inference risks beyond SELECT lists.
- [ ] Application DTOs do not serialize raw sensitive entities into responses/logs.
- [ ] Raw view/export/decrypt actions enforce separate permissions and purposes from masked views.
- [ ] Control bindings connect to live PEPs and effective access tests, not merely YAML/catalog configs.
- [ ] Record types and field retentions separate contacts, invoices, notes, audits, etc.
- [ ] Legal holds and recovery dependencies are reviewed prior to deletion or resource decommissioning.
- [ ] Primary, replicas, warehouses, caches, indexes, exports, backups, and recipient copies follow distinct lifecycles.
- [ ] CDC/ETL processes deletes/nullifications and prevents replay/backfill from resurrecting erased fields.
- [ ] Snapshot restores apply post-snapshot deletion/restriction decisions prior to serving.
- [ ] Non-production environments default to synthetic data; production samples are scoped/TTL-bound exceptions.
- [ ] Audit/profiling counters and metadata are protected and retained under approved schedules.
- [ ] KPIs include inventory/coverage denominators rather than claiming 100% while connectors/roles are missing.
- [ ] Negative tests cover aliases, JSON, false positives, RLS, role inheritance, schema drift, copies, and restores.
- [ ] Reviewers can view `PARTIAL`/`UNKNOWN` states, owners, causes, and next actions.
- [ ] Detection findings follow a full lifecycle: candidate → review → approved → control applied → verified.
- [ ] Systems monitor continuously for new schemas/versions, permission drift, and off-purpose data copies.
- [ ] Completing technical documentation is not treated as executing specialized Content QA or production scans.

## 40. Summary

**Sensitive column discovery** turns an **opaque database schema** into a **clear inventory of fields with defined risk and purpose**, enabling organizations to know what requires protection without extracting all real data externally. Effective discovery starts from metadata, combines names/types/constraints, lineage, and owner/data contracts, and invokes sampling/deep inspection only when genuinely needed and authorized. Outputs always distinguish **candidates, evidence, confidence, coverage, classification decisions, and control states**.

**Detection is not protection.** A column labeled `RESTRICTED` can still leak via inherited `SELECT`, `SELECT *`, raw API entity serialization, JSON paths, warehouses/CDC, search indexes, logs, exports, and backups. Catalogs must therefore be wired into **row/tenant authorization, field projection/masking, least privilege, retention/deletion, export allowlists, schema drift gates, lineage, and verification**. Fields with distinct retention periods require independent lifecycles; historical backups require restore reconciliation rather than reckless deletion or serving stale records.

**The ultimate goal is not "scans returning 0 findings" or "every column has a label"**, but rather **knowing accurately which columns and copy paths need protection within verified scope, processing only strictly necessary data for legitimate purposes, enforcing permissions/fields/retention in practice, and reporting every unobservable gap honestly alongside owners, risk levels, and remediation plans**.
