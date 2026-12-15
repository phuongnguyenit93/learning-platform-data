# Schema classification – Classifying data directly within the Database structure

**Schema classification** is the process of identifying, describing, labeling, approving, and maintaining the **data categories, sensitivity levels, and handling constraints** of database structural components: databases, schemas/namespaces, tables, columns, document fields, JSON paths, views, query results, and derived copies. The goal is not merely to know which column is an email, but also to **select the right data to collect, grant permissions to the right actors and purposes, minimize data during query/export, protect copies, enforce retention, and prevent deleted data from returning after a restore**.

For example, an order delivery system database has an `orders` table with `order_status` and `sku_code` as operational information, `contact_phone` and `delivery_address` as contact information, and `identity_document_ref` referencing verification documents that require high protection. If the database is labeled only as `INTERNAL` because most tables are orders, a `SELECT *` query or a copy to QA could expose sensitive information to people who do not need to know it. Conversely, if source data still contains `identityDocument` in the table and the application **only masks the column when rendering the UI**, the database or backup cannot be considered low-sensitivity data.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, chapter **Database**, this lesson connects **data inventory, classification, labeling, processing purposes, sharing scope limits, masking, collection minimization, retention, data deletion, logs, copies, and test data**. Schema classification is a **versioned data contract** serving as input for technical controls and data owner decisions, not a static note table.

> **Core principle:** classification labels must be based on **meaning and actual accessible data**, not merely column names, SQL types, comments, or a single detector. For unknown data, **do not automatically assign `PUBLIC`**. Every decision needs **provenance, scope, version, owner, purpose, verification state, and an enforcement path**; when schema or content changes, controls must be re-evaluated.

## 1. Why classify at the schema level?

Classifying only at the database or service level is usually **too coarse**. A single table can hold data serving multiple purposes, from order statuses to personal addresses and data entered into free text. The schema/column level helps determine **which fields are needed for each operation**, rather than handing over the entire object or a full dump.

| Scenario | Incomplete schema classification | Risk |
| --- | --- | --- |
| `SELECT * FROM customers` for a dashboard | Does not distinguish phone/address from status | Dashboard/BI receives more data than needed. |
| New field `identityNumber` added to DTO | Migration only adds `VARCHAR` | CDC, API, logs, and backups receive sensitive data without policy updates. |
| `notes` of type `VARCHAR/TEXT` | Treats `TEXT` as `INTERNAL` because it is not named PII | Customers enter emails, records, or secrets into free text. |
| JSON payload has nested `customer.contact` | Only checks the payload column name | Nested fields are not inventoried/masked. |
| Masked view | Treats the raw table as downgraded in classification | A DB role can read the raw table directly. |
| An encrypted column | Labeled `PUBLIC` because it is ciphertext | A principal with decrypt access can see the real content. |
| Analytics joins three tables | Uses the lowest label of each table | Inference/linkage of personal behavior. |
| Replication and backup | Labels exist only on the primary database | Copies contain raw data with different permissions. |
| Record deleted at SoR | Does not track history in snapshots/logs | Restore makes the data reappear. |

**Classification does not replace authorization.** Knowing a column is `CONFIDENTIAL` only has operational meaning when APIs, SQL roles, views, export jobs, ETL, backups, and administrative privileges are designed accordingly.

## 2. Distinguishing schema metadata, actual data, and decisions

Three layers should not be conflated:

1. **Schema metadata:** column name, SQL type, nullable, default, foreign key, index, constraint, comment, and usage locations.
2. **Data/content evidence:** actual values present in rows, nested JSON, documents, free text, history, or derived versions.
3. **Classification decision:** data category, sensitivity, owner, allowed purpose/recipient, handling restrictions, record class, and approval/evidence.

For example, a column named `account_ref` with type `TEXT`: from metadata alone, it is unknown whether it is an untraceable random ID or a key that can look up a personal profile. If `account_ref` can be joined with `customer_profile` under the reader's privileges, it may be a **linkable personal identifier**; it should not be assumed harmless.

| Information source | Used for | Insufficient to conclude |
| --- | --- | --- |
| `information_schema` | Listing tables/columns/types/defaults under current permissions | Does not tell what data category every record belongs to. |
| Column comment | Communicating purpose/classification hints | Does not guarantee comments are accurate, complete, or enforced. |
| ERD/foreign keys | Finding join paths and linkage levels | Does not represent all join logic in application/ETL. |
| Data contract | Field scope and semantics used at API/event boundaries | Does not guarantee producers have not sent unknown fields. |
| Content detector | Finding certain PII/secret patterns | False negatives, sampling limits, and unsupported formats. |
| Data owner decision | Confirming meaning/purpose/retention | Still needs reconciliation with actual content and effective controls. |
| Runtime authorization test | Verifying a specific principal/action | Does not prove no bypass paths exist. |

## 3. Taxonomy: data category is not sensitivity level

**Data category** answers "what kind of data is this?", whereas **classification level** answers "what level of protection is needed?". A single label does not necessarily describe tenant, purpose, or retention obligations accurately.

### Category examples

| Category | Example fields | Context worth examining |
| --- | --- | --- |
| **CONTACT** | `email`, `mobilePhone`, `alternateContact` | Can contact an individual. |
| **LOCATION** | `deliveryAddress`, `gpsCoordinates` | Address or location may be sensitive depending on context. |
| **IDENTITY** | `identityNumber`, `documentImageRef` | Identification and verification documents. |
| **PAYMENT** | `paymentInstrumentRef`, `billingAddress` | Do not log/over-export; subject to separate policies. |
| **AUTH_SECRET** | `apiKey`, `resetToken`, `authSession` | Credentials, usually requiring specialized handling. |
| **BUSINESS_INTERNAL** | `discountPolicy`, `internalCost` | Trade secrets, not necessarily PII. |
| **OPERATIONAL** | `retryCount`, `inventoryState` | May be less sensitive if not linked to individuals. |
| **FREE_TEXT** | `supportMessage`, `internalNote` | May contain multiple unexpected data categories. |
| **DEVICE_OR_NETWORK** | `ipAddress`, `deviceId`, `fingerprint` | May link or infer behavior. |
| **DERIVED_FEATURE** | `segmentScore`, `modelEmbedding` | May reveal or enable inference of personal information. |

### Illustrative label scale

Suppose an organization uses **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED**. This is only an **internal example**, not a standard applicable everywhere.

| Level | Illustrative example | Suggested handling |
| --- | --- | --- |
| **PUBLIC** | Public product category approved for publication | Public scope only; still govern integrity. |
| **INTERNAL** | Non-public operational codes | Valid workforce/service roles only. |
| **CONFIDENTIAL** | Contact, `deliveryAddress`, certain transaction data | Field/record access, purpose-based export, and logging minimization. |
| **RESTRICTED** | Identity documents or privileged secrets | Strict privilege limits, scoped decrypt/export, purpose review. |

A database may contain **CONFIDENTIAL data with separate residency restrictions**, or **INTERNAL data under a legal hold**. Do not infer legal basis, allowed region, or retention days from a single label scale.

## 4. Classification levels: database, namespace, table, column, row, JSON path

Depending on the workload and DB engine, classification is needed at multiple levels:

| Level | Example | Limitations |
| --- | --- | --- |
| **DB instance/cluster** | Commerce production database | Conservative general protection level; too broad for specific consumers. |
| **SQL schema/namespace** | `customer_core`, `reporting`, `archive` | Groups tables; does not guarantee the same data category across all tables. |
| **Table/collection** | `customer_profile`, `support_ticket` | May contain multiple levels by column/row. |
| **Column/field** | `contact_phone`, `status`, `identity_doc_ref` | Free text/JSON may contain data outside declared semantics. |
| **JSON path/nested field** | `profile.contacts.secondaryEmail` | Varying paths, arrays/dynamic keys make inventory difficult. |
| **Row/record** | Ticket of a person with sensitive documents | Requires record-scoped policy and ownership/tenant conditions. |
| **Cell/value** | A value in free text containing a token | Detectors usually only have content evidence; hard to enforce in pure SQL. |
| **View/materialized view** | `customer_support_projection` | Label depends on projection, joins, filters, and inference risk. |
| **Query result/export** | CSV from analytics | New dataset with its own purpose/recipient/retention and classification. |
| **Snapshot/backup/replica** | Full DB backup from last month | May retain historical data and pre-change labels. |

**Classification scope differs from authorization scope.** For example, metadata of a single `RESTRICTED` column may require **the entire database snapshot to be protected at a high level** if the snapshot can restore all data, whereas a `READ` API for a view returning only `order.status` can be granted under different conditions if raw fields are not exposed.

### Schema is not just SQL DDL

In NoSQL/document DBs, schemas may reside in **JSON Schema, collection validators, application DTOs, event contracts, or be inferred from actual data**. Lack of fixed DDL is not a reason to exempt classification.

## 5. Multi-dimensional classification and composition principles

A system may use a linear confidentiality scale for protection levels, while keeping **purpose, tenant, record class, export restriction, residency, hold, and retention** as independent dimensions.

~~~text
columnClassification = {
  columnRef: "customer_profile.contact_phone",
  dataCategoryRefs: ["CONTACT"],
  confidentiality: "CONFIDENTIAL",
  allowedPurposeRefs: ["ORDER_FULFILLMENT", "CUSTOMER_SUPPORT"],
  permittedRecipientRefs: ["APPROVED_SHIPPING_SERVICE"],
  tenantScopeRequired: true,
  exportPolicyRef: "SCOPED_CONTACT_EXPORT",
  recordClassRef: "CUSTOMER_CONTACT_DATA",
  retentionPolicyRef: "CONTACT_RETENTION"
}
~~~

### Protection level of mixed tables

With a linear sensitivity dimension and an unsplit table, one can use:

\[
L_{\text{table}} = \max \{L_{\text{readable columns and contents}}\}
\]

This **does not mean every column is `RESTRICTED`**. It only states that a role able to `SELECT` the entire table or restore the entire snapshot must be protected according to the highest scope within it.

### Constraints that may conflict

If data from source A may only be processed in region X and source B only in region Y, a table joining both may **have no valid destination**. Do not resolve this by assigning a "more sensitive" label. One must **minimize data, split tables, change the join approach, or not perform** that operation.

### Do not average labels

A million-row table with one `RESTRICTED` `identityDocument` column must still not be treated as `INTERNAL` just because 99% of fields are order statuses. When less sensitive data is extracted, the **output subset** can be evaluated separately after verifying it contains no out-of-scope raw/history/hidden fields.

## 6. Data inventory and schema graph

Inventory needs to connect **source data -> schema/field -> query/processing -> output/copy -> recipient**. Do not stop at an ERD.

~~~mermaid
flowchart TD
  A["Data owner, approved purpose, record classes"] --> REG["Trusted classification registry"]
  DB["Source DB and schema versions"] --> CAT["Metadata inventory / data catalog"]
  DB --> DISC["Scoped content discovery"]
  REG --> DEC["Classification decision engine"]
  CAT --> DEC
  DISC --> DEC
  DEC --> GOV["Field/row access + purpose and tenant policy"]
  GOV --> API["API, ORM and query services"]
  GOV --> VIEW["Views, stored procedures, query results"]
  DB --> CDC["CDC / stream / ETL"]
  CDC --> OUT["Warehouse, SaaS, exported files"]
  DB --> BK["Snapshot, backup, replica, restore"]
  DEC --> LINE["Copy lineage and policy propagation"]
  OUT --> LINE
  BK --> LINE
  API --> LINE
  LINE --> LIFE["Retention, correction, deletion and verification"]
~~~

### Metadata components to register

- **DB/instance ref, schema/namespace, object/column identity, and version**.
- **Data owner, business meaning, approved purposes, and affected record classes**.
- **Data category, sensitivity, tenant/subject scope, key/identifier semantics**.
- **Source/decision provenance, classifier version, coverage, and timestamp**.
- **Consumers: views, jobs, CDC connectors, APIs, dashboards, exports, backups**.
- **Effective access policies, masking/encryption, retention/hold refs, and copies**.

### Do not write raw PII into the catalog

The catalog is **control-plane metadata**; it may be necessary yet still capable of linking data. Use opaque `assetRef`, `fieldRef`, and `evidenceRef`; do not store sample rows containing emails/phones, private keys, or full raw JSON in classification descriptions.

## 7. Illustrative scenario: e-commerce schema

Consider a logical schema (illustrative field names) with tables:

~~~sql
CREATE TABLE customer_profile (
    tenant_ref          text NOT NULL,
    customer_ref        text NOT NULL,
    display_name        text,
    contact_email       text,
    contact_phone       text,
    delivery_address    jsonb,
    preferences         jsonb,
    account_state       text NOT NULL,
    PRIMARY KEY (tenant_ref, customer_ref)
);

CREATE TABLE orders (
    tenant_ref          text NOT NULL,
    order_ref           text NOT NULL,
    customer_ref        text NOT NULL,
    status              text NOT NULL,
    sku_code            text,
    support_note        text,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE identity_verification (
    tenant_ref          text NOT NULL,
    customer_ref        text NOT NULL,
    document_ref        text NOT NULL,
    verification_state  text NOT NULL
);
~~~

This is an **educational model** and does not fully represent foreign keys, unique constraints, concurrency, indexes, or all multi-tenant design requirements. Do not use it directly as a hardened production schema.

### Field classification examples

| Object.field | Data category | Illustrative label | Notes |
| --- | --- | --- | --- |
| `customer_profile.tenant_ref` | `TENANT_IDENTIFIER` | `INTERNAL`/`CONFIDENTIAL` depending on context | Mandatory tenant filter; can link records. |
| `customer_profile.customer_ref` | `LINKABLE_IDENTIFIER` | `CONFIDENTIAL` when profile lookup is possible | Do not infer opaque means anonymous. |
| `customer_profile.display_name` | `PERSONAL_NAME` | `CONFIDENTIAL` | Needed only for certain purposes. |
| `customer_profile.contact_email` | `CONTACT` | `CONFIDENTIAL` | Do not log raw; restrict export. |
| `customer_profile.contact_phone` | `CONTACT` | `CONFIDENTIAL` | Depending on use case, use relay/ref instead of raw. |
| `customer_profile.delivery_address` | `LOCATION` + `FREE_FORM_JSON` | `CONFIDENTIAL` | Nested fields need inventory and protection. |
| `customer_profile.preferences` | `PREFERENCES`/`UNKNOWN_DYNAMIC` | Requires content/risk review | May contain unexpected addresses or notes. |
| `customer_profile.account_state` | `OPERATIONAL` + `LINKABLE` | `INTERNAL` or higher depending on context | Do not separate from tenant/record permissions. |
| `orders.status` | `OPERATIONAL` | `INTERNAL` | Insufficient to downgrade the entire `orders` table. |
| `orders.sku_code` | `BUSINESS_OPERATIONAL` | `INTERNAL` | When joined, may reveal purchasing behavior. |
| `orders.support_note` | `FREE_TEXT` | `CONFIDENTIAL`/`RESTRICTED` depending on content | May contain user-entered PII/secrets. |
| `identity_verification.document_ref` | `ID_DOCUMENT_LINK` | `RESTRICTED` by scope | Reference can open sensitive documents. |

**A `document_ref` column does not contain document pixels**, but if it is a locator capable of retrieving a document, the access policy for the column and the dereference endpoint remains critical. Do not use "just a reference" to grant unrestricted bulk export permissions.

## 8. Columns without sensitive names can still hold sensitive data

Some field names are misleading:

| Name assumed harmless | Possible actual content | Handling approach |
| --- | --- | --- |
| `message` | Full name, ID number, phone, symptoms, secrets | Label `FREE_TEXT`, scan by context, and restrict output. |
| `metadata` | JSON with email, IP, auth context | Nested path inventory and schema validation. |
| `payload` | Serialized customer object | Prevent unknown fields via ingestion contract. |
| `error` | Upstream response/exception containing token | Error code and safe metadata, no raw dump. |
| `notes` | Address or family information | Purpose/recipient review and retention. |
| `raw_event` | Before/after images from CDC | May mirror the entire table. |
| `blob` | PDF/image/other structured files | Object classification + parser coverage. |
| `fingerprint` | Device information linking users | Device category and inference risk. |
| `feature_vector` | Embeddings/model features | May link or infer source data. |

### Historical data

A current column may contain non-sensitive new rows, while **backups, audit history, CDC logs, or old partitions** still carry values from before the classification policy was updated. For schema changes, evaluate **effective content at each point in time and derived copies**, not just current DDL.

## 9. Classifying JSON, XML, arrays, and nested structures

Many systems use `JSONB`/`JSON` columns or document-oriented DBs to hold extensible information. A column named `payload` containing a **dynamic schema** does not eliminate classification requirements.

~~~json
{
  "orderRef": "order-opaque-17",
  "shipping": {
    "regionCode": "R01",
    "receiver": {
      "contactPhone": "synthetic-phone-example",
      "fullAddress": "synthetic-address-example"
    }
  },
  "support": {
    "messages": [
      {"category": "REQUEST_UPDATE", "text": "sample free text"}
    ]
  }
}
~~~

### Path-based classification

| JSON path | Content | Decision |
| --- | --- | --- |
| `$.orderRef` | Order reference | Linkable identifier if traceable back. |
| `$.shipping.regionCode` | Regional area code | Evaluate precision and context. |
| `$.shipping.receiver.contactPhone` | Contact | `CONFIDENTIAL` per example. |
| `$.shipping.receiver.fullAddress` | Delivery location | `CONFIDENTIAL` per example. |
| `$.support.messages[*].text` | Free text | `REVIEW`/`CONFIDENTIAL` or higher depending on content. |

### The dynamic keys problem

A client may add `$.shipping.receiver.identityNumber` even though the prior schema did not have it. **You cannot classify only known paths and let unknown paths pass automatically**. Data contracts should **reject/quarantine or strip unknown fields per approved design**; scanners must account for arrays, embedded objects, polymorphic values, and formats/versions.

### XML/LOB and attachments

XML has elements/attributes, embedded documents, and namespaces. LOB/BLOB may contain images/PDFs or serialized objects. If the DB classifier cannot read the content, record **UNSUPPORTED/DECRYPT_UNAVAILABLE**, inherit the source protection floor, and require review; do not default a `BLOB` column to `INTERNAL`.

## 10. Controlled data discovery and schema profiling

A discovery tool may **read metadata, inspect data samples, collect pattern statistics, or evaluate document content**. Classification needs coverage and limits; do not automatically grant `SELECT` on all tables just so a scanner can operate.

### Evidence layers

| Method | Good at detecting | Limitations |
| --- | --- | --- |
| **Metadata inspection** | Column names/types, comments, FKs, schema/version | Does not see actual values or data inside JSON. |
| **Contract-driven labels** | Field semantics approved by data owner | Out-of-contract data may still appear. |
| **Content detectors** | Identifier, contact, and secret patterns | False positives/negatives, format variants. |
| **Safe statistical profiling** | NULL ratio, length distribution, format counts | Aggregates can still be sensitive in small groups. |
| **Sample-based scan** | Fast pattern evaluation in a subset | Does not prove the entire dataset contains no PII. |
| **Full scoped scan** | Covers rows/fields per plan | Resource/latency/permission constraints and unsupported values. |
| **Application lineage** | Object-to-field business meaning | Not certain every downstream copy is registered. |
| **Manual owner review** | Rationale for use case/retention/recipient | Does not automatically verify actual content and runtime access. |

### Scan statuses

**NOT_STARTED, IN_PROGRESS, COMPLETE_WITH_FINDINGS, COMPLETE_NO_FINDINGS_WITH_COVERAGE, PARTIAL_COVERAGE, UNSUPPORTED_FORMAT, DECRYPT_UNAVAILABLE, SCAN_FAILED, RESULT_STALE** must be expressed distinctly. "No findings" only means the detector found nothing within the readable scope and current rule set.

### Operational sensitivity of inspection

A profiler can increase I/O, lock pressure, query contention, or cloud DB costs. Choose a **read-only role, projection, purposeful sampling, rate limits, query timeouts, an appropriate replica, and a valid processing region**. If a scanner exports raw rows to logs, buckets, or vendors, it creates **a new data copy** requiring its own policy.

### How to transmit results without PII

Instead of storing `"samplePhone=..."`, record **categoryRef=CONTACT, detectorRef, countBucket, confidenceBand, coverageRef, observedAt, and evidenceRef**. If a reviewer needs to view real examples, use an authorized, purpose-bound, audited access path; do not add plaintext to the catalog.

## 11. Classification based on schema contracts, not SQL types alone

**Field name + type** provide hints, but are insufficient to determine whether data relates to an individual or can be used as a credential.

| Type/shape | Possible semantics | Inference risk |
| --- | --- | --- |
| `VARCHAR(255)` | Email, `customerRef`, enum, secret | One type covers many categories. |
| `INTEGER` | Age, retry count, `internalId` | `INT` can still be personal/linkable data. |
| `UUID` | `EventRef`, `customerRef`, `tenantRef` | `UUID` is not automatically anonymous. |
| `JSONB` | Profile, config, payload | Dynamic nested PII and secrets. |
| `TIMESTAMP` | System timestamp or personal behavior | Linking to actor/event may be sensitive. |
| `BYTEA/BLOB` | Encoded document, encrypted token, binary media | Cannot guess by format. |
| `DECIMAL` | Price, income, payment | Business context determines handling. |
| `ARRAY` | Tags, contact list, role claims | May hold different data categories. |

### What is a data contract?

A **data contract** defines field name/type, business meaning, allowed values, producer, consumer, permitted purposes, category/label, null semantics, retention, and version/compatibility rules. A contract also states **which fields must not be collected**, not only those already present.

### Changing type does not reduce sensitivity

Encrypting email into `BYTEA`, mapping phone to `BIGINT`, or moving address to JSON does not make data non-sensitive. One must evaluate **decryption/read capability, key linkage, and recipient permissions**.

## 12. Column and table labels: inheritance, escalation, downgrade

**A table with multiple columns** should store granular classification per scope, while full-table reads, full backups, or bulk exports must consider the highest level and composed constraints.

### Example

~~~text
table: orders
  status                 INTERNAL
  sku_code               INTERNAL
  customer_ref           CONFIDENTIAL / LINKABLE_IDENTIFIER
  support_note           CONFIDENTIAL / FREE_TEXT
  verification_doc_ref   RESTRICTED / ID_DOCUMENT_LINK

effectiveTableProtectionFloor: RESTRICTED
readStatusView:
  fields: [order_ref, status]
  currentHandling: assessed separately for purpose and linkability
fullTableBackup:
  handling: RESTRICTED plus record-class and tenant obligations
~~~

### Inheritance is not blind tag copying

- **Full table snapshot:** covers all columns/rows present in the captured version.
- **Projection view:** can reduce scope if it truly does not read/expose fields outside the projection and consumer privileges cannot bypass it.
- **Join view:** can increase linkability or inference even if individual source columns are not highly sensitive.
- **Aggregate:** must evaluate small groups, repeated queries, and auxiliary data.
- **Archived partition:** do not downgrade labels merely because data is old.
- **Masked/tokenized output:** requires evidence-backed reclassification and a separate recipient scope.

### Downgrading requires evidence

If a data owner moves `support_note` from `RESTRICTED` down to `INTERNAL` due to "no more PII", one must verify **actual content/format, historical partitions, materialized views, backups, logs, CDC, and copies**. Downgrading the current schema does not automatically clean historical copies.

## 13. Keys, indexes, constraints, and metadata can also be sensitive

Schema metadata can contain information useful for investigations or attackers. Indexes can store values/derived keys; unique constraints and error messages can reveal the existence of a value.

| Component | Risk example | Control |
| --- | --- | --- |
| **Primary/foreign keys** | ID allows joining profiles across tables | Classify linkability; do not assume random keys are anonymous. |
| **Unique constraint** | Uniqueness violation message reveals an email already exists | Standardize error responses and rate limits; do not echo raw values. |
| **B-tree/GiST/GIN indexes** | Indexed values/text tokens depending on DB engine | Protect backups/raw storage and index permissions. |
| **Partial indexes** | Predicate reveals the group of people meeting a condition | Review metadata visibility and query leakage when applicable. |
| **CHECK/DEFAULT expressions** | May contain literals, sensitive enums, or config | Do not embed secrets in DDL/comments/defaults. |
| **Column comments** | Author pastes real sample data | Restrict metadata values, review, and minimize catalog entries. |
| **Triggers/stored procedures** | Copy PII into audit/history | Inventory derived tables and allowed operations. |
| **Partition keys** | Tenant/region/period metadata | Restrict metadata access if linkage risk exists. |
| **Statistics/query plans** | Aggregate distributions by column value | Restrict permissions and precision when needed. |

### Error and diagnostic output

DB engines or ORMs can return **constraint names, offending input, SQL text, bind values, and row details** depending on situation/version. Do not blindly log all exceptions in APIs. Use **errorCode/SQLState/class**, approved field paths, and opaque `correlationRef`; log query templates instead of raw bound data.

### Database metadata is not exempt from security

Comments like `"this table contains RESTRICTED identities"` may be needed for governance but also help adversaries locate targets. Grant catalog/DDL/column comments on a need-to-know basis; **an auditor needing to read the classification registry does not automatically need to read all database rows**.

## 14. Views, materialized views, and query results must be reclassified

Data classification does not stop at source tables. A view can be a **restricted data window** or a **bypass path** if permissions are misconfigured.

| Output | Content | Classification issue |
| --- | --- | --- |
| **Simple projection** | `order_ref`, `status` | ID may link to customer; scope needs review. |
| **Join** | Orders + `customerProfile` + device | Creates new re-identification/behavioral capability. |
| **Materialized view** | Cached customer analytics | Independent physical copy needing owner/retention/access. |
| **Temporary query result** | CSV/report in notebook | Data leaves the DB protection boundary. |
| **Stored procedure result** | User-defined masked fields | Functions/privileges may execute under special security contexts. |
| **ORM projection** | DTO returned by API | New field may auto-expose if entity is serialized. |

### `SELECT *` is a schema drift risk

A query using `SELECT *` can return **new columns** as soon as a migration adds sensitive fields. For APIs, ETL, and exports, prefer **reviewed explicit projections**; contract tests detect added fields outside the allowlist.

### Views do not protect every read path

A view that masks columns is only effective if consumers **do not have direct `SELECT` on the raw table**, cannot call misconfigured `SECURITY DEFINER` functions, and cannot read dumps/backups. Test effective permissions, not just the view's SQL text.

## 15. Query inference, joins, and low-cardinality data

Even when raw PII has been removed, an output set can allow inferring personal information from linked data.

### Example

A report by `regionCode`, `ageBand`, and `rareDiagnosis` has a **group size of one person**. Even without exporting names/emails, a recipient who knows the sole person in that group can infer private attributes. A series of similar `COUNT` queries can also expose data via **differencing**.

### Questions to answer before downgrading output

1. Are there **direct identifiers** or **quasi-identifiers**?
2. Does the consumer have auxiliary data to link output to individuals/tenants?
3. Does the dataset contain overly small groups or unique combinations?
4. Can multiple queries be issued to infer masked values?
5. Do fields represent new sensitive inferences even if the initial source was operational?
6. Is the output **isolated, without accompanying raw sources, query logs, or mappings**?

### Aggregation is not automatically anonymization

Depending on purpose, thresholds, bucketization, suppression, query restrictions, or appropriate statistical disclosure controls may be applied. However, **an arbitrary count threshold does not guarantee anonymity**; risk must be evaluated by data, consumer, and query patterns.

## 16. SQL metadata introspection: safe schema discovery

**PostgreSQL** example using `information_schema` to list columns. The query returns metadata according to the access/catalog visibility of the executing role, **not by scanning table values**.

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

### Caveats to note

- `information_schema` returns results based on **database engine/version and permissions**; it does not assert visibility of every schema/table/column when the role is restricted.
- A view or foreign table may appear with different semantics; map object types when designing the catalog.
- **`column_default`** may contain risky literals if sensitive values are placed in DDL; control who reads/reports/exports metadata.
- Column names, types, and nullability **do not confirm actual data** or complete JSON paths.
- For MySQL, SQL Server, Oracle, or document DBs, schema introspection has different syntax/catalog systems; do not copy this query and assume cross-platform equivalence.

### Listing views as data assets

~~~sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
~~~

To fully govern **materialized views, partitions, triggers, stored routines, policies, and indexes**, corresponding DB engine catalogs or APIs are required. `information_schema.tables` alone is not an inventory of all data assets.

## 17. SQL metadata introspection: foreign keys and initial lineage

Foreign keys help find **structured linkage paths**, but do not cover logical joins in application code, ETL, JSON references, or BI.

~~~sql
SELECT
    tc.table_schema AS source_schema,
    tc.table_name AS source_table,
    kcu.column_name AS source_column,
    ccu.table_schema AS target_schema,
    ccu.table_name AS target_table,
    ccu.column_name AS target_column
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_catalog = kcu.constraint_catalog
 AND tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
  ON tc.constraint_catalog = ccu.constraint_catalog
 AND tc.constraint_schema = ccu.constraint_schema
 AND tc.constraint_name = ccu.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY tc.table_schema, tc.table_name, kcu.ordinal_position;
~~~

**Important note:** for **multi-column foreign keys**, joining through `constraint_column_usage` as above does not necessarily map each column pair by exact position. This query is suitable only for **preliminary discovery**. To build accurate lineage, use **constraint ordinals and engine-specific catalogs** (e.g., `pg_constraint` with `conkey`/`confkey` combined with ordinality in PostgreSQL) or a verified metadata API. Do not make per-column permission decisions from this preliminary query.

### Other lineage paths

- SQL joins in code/migrations, views/materialized views.
- ORM relationships and repository queries.
- Stored procedures/triggers and event processors.
- CDC, stream topics, ETL jobs, file exports.
- Data warehouses, search indexes, caches, SaaS syncs, AI/RAG indexing.
- Backups, snapshots, and restores.

**Finding an FK does not mean knowing who is reading the data.** Classification must combine the dependency graph with **access logs/consumer registry and purpose**; do not collect raw queries/rows when metadata suffices for discovery.

## 18. Versioned schema classification: migration is a data event

Every schema migration can **alter data collection and sharing scope**, even when the database continues running smoothly and migrations deploy automatically.

### Changes requiring review

| DDL/application change | Classification risk |
| --- | --- |
| `ADD COLUMN contact_phone` | Adds `CONTACT` data to table and exports. |
| `ADD COLUMN metadata JSONB` | Dynamic nested PII without a path registry. |
| `RENAME COLUMN` | Labels/policies referencing the old name are lost or misapplied to another column. |
| `DROP COLUMN` | Raw values may remain in backups, WAL, replicas, or query results. |
| `CHANGE TYPE` | Column changed from enum to `TEXT` may hold free text. |
| `ALTER DEFAULT` | Puts secret/PII literal into DDL or logs. |
| `NEW VIEW / SELECT *` | Output may automatically include newly added sensitive fields. |
| `ADD TRIGGER/history` | Creates derived data/old values. |
| `NEW INDEX` | Creates copy/index containing sensitive keys/tokens. |
| `NEW CDC publication` | Data flows to new consumer/vendor. |
| `NEW PARTITION/ARCHIVE` | Retention/labels may not auto-apply to child copies. |

### Definition of "migration done"

Not merely DDL applying successfully. It requires **schema contract version**, owner/label of new/renamed paths, consumer impact, permission tests, DLP coverage, backup/export lineage, and rollback plan. If a column change causes a new field to flow into SaaS, the migration has **data-sharing impact**.

### Rename does not automatically mean a new field

If a column is renamed from `phone` to `contact_phone`, identity and classification can be preserved via a stable `columnRef` or migration mapping. Otherwise, the pipeline might treat `contact_phone` as `UNKNOWN` or accidentally lose existing labels. **Do not assume identical meaning purely from similar names; require owner review** when semantics change.

## 19. Manifest JSON: field-level classification with provenance

A versioned manifest connects **schema, data owner, scope, field labels, scan evidence, and control decisions** without placing raw rows in the catalog.

~~~json
{
  "datasetRef": "commerce-customer-profile",
  "databaseRef": "commerce-managed-db",
  "schemaRef": "public",
  "tableRef": "customer_profile",
  "schemaVersionRef": "customer-schema@18",
  "observedAt": "2026-11-30T09:10:00Z",
  "ownerRef": "customer-data-owner",
  "tenantScopeRef": "MULTI_TENANT_SCOPED",
  "labelVocabularyRef": "DATA_LABELS@2",
  "sourceInventoryRevision": 84,
  "fieldClassifications": [
    {
      "columnRef": "customer_profile.contact_email",
      "categoryRefs": ["CONTACT"],
      "sensitivity": "CONFIDENTIAL",
      "recordClassRef": "CUSTOMER_CONTACT_DATA",
      "allowedPurposeRefs": ["ORDER_FULFILLMENT", "CUSTOMER_SUPPORT"],
      "decisionRef": "field-decision-opaque-1"
    },
    {
      "columnRef": "customer_profile.delivery_address",
      "jsonPathRefs": [
        "$.street",
        "$.district",
        "$.recipientName"
      ],
      "categoryRefs": ["LOCATION", "PERSONAL_NAME"],
      "sensitivity": "CONFIDENTIAL",
      "recordClassRef": "DELIVERY_CONTACT_DATA",
      "decisionRef": "field-decision-opaque-2"
    },
    {
      "columnRef": "customer_profile.preferences",
      "categoryRefs": ["PREFERENCES", "UNKNOWN_DYNAMIC"],
      "sensitivity": "REVIEW_REQUIRED",
      "scanCoverageRef": "preferences-scan-opaque-8",
      "decisionRef": "field-decision-opaque-3"
    }
  ],
  "tableProtectionFloor": "CONFIDENTIAL_WITH_UNKNOWN_REVIEW",
  "currentHandlingDecision": {
    "policyRef": "SCHEMA_CLASSIFICATION_BASELINE@3",
    "decisionRef": "table-handling-opaque-10",
    "state": "RESTRICTED_PENDING_DYNAMIC_JSON_REVIEW",
    "rawBulkExportAllowed": false,
    "generalQaRestoreAllowed": false
  },
  "lineage": {
    "consumerRegistryRef": "customer-consumers-opaque-5",
    "backupScopeRef": "customer-backup-chain-opaque-2",
    "copyLineageRef": "customer-copy-graph-opaque-9"
  }
}
~~~

### Reading the `UNKNOWN` label properly

When `preferences` has uninspected nested fields, you must not take `tableProtectionFloor=CONFIDENTIAL` and treat read/export as open with no remaining risk. **The effective protection level must accompany `REVIEW_REQUIRED` state and corresponding restrictive actions**.

### Why `sourceSchemaVersion` is needed

If a migration adds a sensitive field while the scanner and policy only know `schema@18`, the manifest must be treated as **STALE** for `schema@19`. An approval applied to an older version must not automatically open export paths for new fields.

## 20. SQL: classification catalog independent of business tables

PostgreSQL example building a metadata catalog with stable identities and decision history. This is a **logical model**, not a full governance system with authorization, FKs to source registries, or migrations.

~~~sql
CREATE SCHEMA IF NOT EXISTS data_governance;

CREATE TABLE data_governance.dataset_catalog (
    dataset_ref             text PRIMARY KEY,
    database_ref            text NOT NULL,
    sql_schema_ref          text NOT NULL,
    sql_object_ref          text NOT NULL,
    object_type             text NOT NULL,
    source_schema_version   text NOT NULL,
    owner_ref               text NOT NULL,
    approved_purpose_refs   text[] NOT NULL,
    tenant_scope_ref        text NOT NULL,
    label_vocabulary_ref    text NOT NULL,
    effective_label_ref     text NOT NULL,
    current_decision_ref    text NOT NULL,
    retention_policy_ref    text NOT NULL,
    last_verified_at        timestamptz
);

CREATE TABLE data_governance.field_classification (
    field_ref               text PRIMARY KEY,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    column_ref              text NOT NULL,
    path_ref                text,
    data_category_ref       text NOT NULL,
    sensitivity_ref         text NOT NULL,
    record_class_ref        text NOT NULL,
    source_schema_version   text NOT NULL,
    classification_source   text NOT NULL,
    evidence_ref            text,
    owner_review_state      text NOT NULL,
    UNIQUE (dataset_ref, column_ref, path_ref, data_category_ref)
);

CREATE TABLE data_governance.classification_decision_history (
    decision_ref            text PRIMARY KEY,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    field_ref               text,
    schema_version_ref      text NOT NULL,
    policy_version_ref      text NOT NULL,
    action_ref              text NOT NULL,
    decision_state          text NOT NULL,
    reason_code             text,
    approver_ref            text,
    evidence_ref            text,
    decided_at              timestamptz NOT NULL
);

CREATE TABLE data_governance.dataset_consumer (
    consumer_ref            text NOT NULL,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    consumer_type           text NOT NULL,
    approved_purpose_ref    text NOT NULL,
    data_projection_ref     text NOT NULL,
    recipient_ref           text NOT NULL,
    last_verified_at        timestamptz,
    PRIMARY KEY (consumer_ref, dataset_ref)
);

CREATE TABLE data_governance.dataset_copy (
    copy_ref                text PRIMARY KEY,
    source_dataset_ref      text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    destination_ref         text NOT NULL,
    copy_type               text NOT NULL,
    artifact_version_ref    text,
    effective_label_ref     text NOT NULL,
    access_policy_ref       text NOT NULL,
    retention_policy_ref    text NOT NULL,
    lifecycle_state         text NOT NULL,
    verified_at             timestamptz
);
~~~

### Notes on `UNIQUE` and `NULL`

In PostgreSQL, standard `UNIQUE` semantics for `NULL` differ from some expectations for path identifiers; if `path_ref` is `NULL`, multiple rows with otherwise identical columns might be allowed despite seeming like duplicates. **This example requires canonical path/dedup rules or constraints/indexes suited to the DB version** in actual implementation. Do not use the demo catalog as unreviewed production DDL.

### Notes on catalog access control

The catalog contains information about sensitive fields and consumer graphs. Separate `READ_GOVERNANCE_METADATA` from raw row read permissions, restrict `ALTER`/`UPDATE` on decisions, and store history/audits so no producer can change sensitivity on its own to relax permissions.

## 21. SQL: querying drift between metadata and the classification registry

The following example queries support **reviewing missing labels/version mismatches**, and do not by themselves prove classifications are accurate or enforce policies.

~~~sql
-- List columns present in the database that lack a field classification.
SELECT
    c.table_schema,
    c.table_name,
    c.column_name,
    c.data_type
FROM information_schema.columns AS c
LEFT JOIN data_governance.dataset_catalog AS d
  ON d.sql_schema_ref = c.table_schema
 AND d.sql_object_ref = c.table_name
LEFT JOIN data_governance.field_classification AS f
  ON f.dataset_ref = d.dataset_ref
 AND f.column_ref = c.column_name
 AND f.path_ref IS NULL
WHERE c.table_schema = 'public'
  AND c.table_name IN ('customer_profile', 'orders', 'identity_verification')
  AND f.field_ref IS NULL
ORDER BY c.table_name, c.ordinal_position;

-- Dataset catalog entries marked as needing review or not yet verified.
SELECT
    dataset_ref,
    source_schema_version,
    effective_label_ref,
    last_verified_at
FROM data_governance.dataset_catalog
WHERE effective_label_ref IN ('UNKNOWN', 'REVIEW_REQUIRED')
   OR last_verified_at IS NULL;

-- Fields under review or with undecided labels.
SELECT
    dataset_ref,
    field_ref,
    column_ref,
    path_ref,
    data_category_ref,
    owner_review_state
FROM data_governance.field_classification
WHERE owner_review_state <> 'APPROVED'
   OR sensitivity_ref IN ('UNKNOWN', 'REVIEW_REQUIRED');

-- Copies not yet reconciled or with lifecycle exceptions.
SELECT
    copy_ref,
    source_dataset_ref,
    copy_type,
    destination_ref,
    lifecycle_state
FROM data_governance.dataset_copy
WHERE verified_at IS NULL
   OR lifecycle_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL');
~~~

### Limitations of the queries

- If catalog `fieldRef` stores a path with a JSON subfield, a `LEFT JOIN` by column does not confirm **all JSON paths have been approved**.
- A dataset with multiple data categories for the same column can produce multiple rows; a clear cardinality model is needed.
- If `dataset_catalog` lacks a corresponding row, the `LEFT JOIN` only returns unknown candidates; columns must not be assumed to belong to any fixed label.
- **No missing rows** does not prove owner/category info is correct. Reconcile against trusted data contracts, source versions, and actual content.
- For views/materialized views/partitions, additional inventory via engine-specific catalogs is required.

### Detectors generate proposals, not permissions

If a scanner detects an ID number in `notes`, it should create a **finding/evidenceRef and `REVIEW_REQUIRED`** or raise the protection floor per approved rules. Do not let a scanner grant `EXPORT_PERMISSION` just because a column did not match a pattern.

## 22. Policy-as-data: baseline Schema classification

The YAML below is a **conceptual model for a policy registry/CI gate**, not default syntax of PostgreSQL, Spring Boot, an ORM, or cloud DBs.

~~~yaml
schemaClassificationPolicy:
  policyId: SCHEMA_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: data_protection_governance
  dataOwnerRole: dataset_owner
  schemaChangeReviewerRole: database_security
  labelVocabularyRef: DATA_LABELS@2
  dataCategoryRegistryRef: DATA_CATEGORIES@2
  recordClassRegistryRef: RETENTION_RECORD_CLASSES
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES

  trustedSources:
    schemaRegistryRef: APPROVED_DB_SCHEMA_CONTRACTS
    fieldLabelRegistryRef: TRUSTED_FIELD_CLASSIFICATIONS
    businessOwnerRegistryRef: AUTHORITATIVE_DATA_OWNERS
    consumerRegistryRef: APPROVED_DB_CONSUMERS
    trustClientSuppliedClassification: false

  discovery:
    requireDatabaseAndObjectInventory: true
    requireColumnAndJsonPathReview: true
    requireViewsTriggersAndDerivedTables: true
    requireSensitiveDataCategoryEvidence: true
    requireScannerCoverageMetadata: true
    unsupportedOrUnknownAction: RESTRICT_AND_REVIEW
    prohibitDowngradeFromNoFindingAlone: true

  scope:
    confidentialityFloor: HIGHEST_ACCESSIBLE_SENSITIVITY
    combinePurposeTenantResidencyConstraints: true
    requireOwnerAndApprovedPurposePerDataset: true
    requireRecordClassAndRetentionRef: true
    prohibitOneLabelForAllFieldSemantics: true

  schemaChanges:
    requireStableFieldRefsOrMigrationMappings: true
    requireClassificationOnNewColumns: true
    requireNestedJsonPathPolicy: true
    reviewRenamesTypeChangesAndFreeText: true
    reviewNewViewsTriggersIndexesAndCdcExports: true
    blockHighRiskReleaseOnUnknownLabel: true
    recordSchemaAndLabelVersion: true
    verifyEffectiveControlsAfterDeploy: true

  access:
    enforceActionSpecificRoles: true
    requireTrustedTenantAndOwnershipCheck: true
    requireFieldProjectionForServiceApis: true
    prohibitUnapprovedSelectAllExports: true
    requireRestrictedReadPathForSensitiveColumns: true
    verifyRlsAndColumnPrivilegesWhereSupported: true
    prohibitDirectRawTableBypassForMaskedConsumers: true
    requireApprovedExportRecipientAndPurpose: true

  transformations:
    requireSourceToOutputLineage: true
    requireMaskingOrTokenizationEvidence: true
    prohibitDowngradeFromHashingOrEncryptionAlone: true
    assessJoinLinkabilityAndSmallGroupInference: true
    reviewResultSchemasAndRawFileExports: true

  copies:
    propagateClassificationToCdcAndEtls: true
    registerSnapshotsBackupsReplicasAndRestores: true
    requireDestinationPolicyVerification: true
    requireRestoreTimeDeletionAndLabelReconciliation: true
    requireTestDataMinimizationAndTtl: true

  lifecycle:
    enforcePurposeAndRecordClassRetention: true
    checkScopedLegalHoldBeforeDisposal: true
    trackPhysicalAndDerivedCopies: true
    prohibitRetentionFromSensitivityLabelAlone: true
    requireVerifiedDispositionEvidence: true

  alerts:
    - new_unlabeled_field
    - new_dynamic_json_path
    - new_unapproved_consumer
    - suspicious_free_text_finding
    - classification_downgrade_without_approval
    - rls_or_masking_policy_drift
    - raw_sensitive_field_in_logs_or_exports
    - schema_version_or_label_version_mismatch
    - unauthorized_cross_tenant_data_access
~~~

### Reading the YAML properly

**HIGHEST_ACCESSIBLE_SENSITIVITY** is only a principle for the confidentiality dimension within an appropriate scope; it does not resolve all multi-dimensional constraints. **verifyRlsAndColumnPrivilegesWhereSupported** reminds us to test database engine capabilities, not that a product inherently includes a governance module. **requireClassificationOnNewColumns** is a CI/approval requirement that must actually be implemented—merely adding config will not block DDL.

## 23. Pseudocode: classifying schemas from trusted sources and content evidence

~~~text
function classifyDatabaseSchema(sourceDbRef, schemaVersionRef):
    source = trustedInventory.resolveDatabase(sourceDbRef)
    assertAuthorizedCurrentActor("CLASSIFY_SCHEMA", source)

    contract = trustedDataContractRegistry.getApproved(source, schemaVersionRef)
    metadata = trustedDbIntrospector.fetchReadOnlyMetadata(source)

    if contract is null or metadata.incomplete:
        return RESTRICT_AND_REVIEW("SOURCE_SCHEMA_UNVERIFIED")

    coverage = trustedCoverageEngine.compareMetadataAndContract(
        metadata.tablesColumnsViewsAndJsonPaths, contract
    )
    if coverage.hasUnknownNewObjects:
        createReviewTask(coverage.missingObjects)

    classifications = []
    for scope in metadata.includedDataScopes:
        sourceLabel = trustedLabelRegistry.resolve(
            scope.stableFieldRef, schemaVersionRef
        )
        contentEvidence = trustedScopedScanner.getEvidence(
            scope, version = schemaVersionRef
        )
        businessMeaning = trustedOwnerRegistry.getApprovedMeaning(scope)

        if sourceLabel.missing or businessMeaning.missing:
            decision = trustedPolicy.conservativeUnknownHandling(scope)
        else:
            decision = trustedPolicy.combine(
                sourceLabel, businessMeaning,
                contentEvidence.withCoverage,
                scope.tenantPurposeAndRecordClassObligations
            )

        classifications.add(decision)

    tableHandling = trustedPolicy.composePerTableConstraints(classifications)
    lineage = trustedConsumerRegistry.resolveViewsCdcExportsAndBackups(source)
    result = trustedGovernanceCatalog.registerVersionedDecision(
        source, schemaVersionRef, classifications,
        tableHandling, lineage, coverage
    )

    if not result.persistedAndAudited:
        return RESTRICT_AND_REVIEW("CATALOG_COMMIT_FAILED")
    return result.metadataOnlyDecisionRefs
~~~

**This is pseudocode** and does not by itself confirm the current schema can be scanned completely. If migrations run concurrently, **bind decisions to the schema revision and effective policy version**, avoiding using a prior version's content scan to open permissions on a new version.

### Analyzing unknown paths

Dynamic JSON fields without a contract should not be automatically assigned `INTERNAL`. On the ingest path, one can **reject/strip/quarantine fields per policy**, while keeping error logs metadata-only. If scanning is unavailable, allow only approved safe actions; do not fail open to public sharing or raw export.

## 24. Pseudocode: gate for migrations adding or altering columns

~~~text
function evaluateSchemaMigration(migrationRef, targetDeploymentRef):
    change = trustedMigrationRegistry.loadSignedChange(migrationRef)
    before = trustedSchemaRegistry.load(change.sourceSchemaVersion)
    after = trustedSchemaParser.computeProposedSchema(before, change.ddl)

    diff = trustedSchemaDiff.compareByStableFieldRefs(before, after)
    if diff.containsUnresolvedRenamesOrUnknownColumns:
        return BLOCK_OR_OWNER_REVIEW("FIELD_IDENTITY_UNRESOLVED")

    labelDecisions = trustedClassificationRegistry.resolveForSchema(after)
    if labelDecisions.missingForAnyNewOrChangedSensitiveScope:
        return BLOCK("UNCLASSIFIED_SCHEMA_CHANGE")

    consumers = trustedLineage.findAffectedConsumers(diff)
    impact = trustedImpactEngine.evaluate(
        diff,
        labels = labelDecisions,
        consumers = consumers,
        purposes = trustedPurposeRegistry.getCurrent(),
        copies = trustedCopyRegistry.getCurrent(),
        retention = trustedRecordPolicyRegistry.getCurrent()
    )
    if impact.hasUnapprovedExportOrCrossTenantPath:
        return BLOCK("DATA_FLOW_NOT_APPROVED")

    if not trustedTests.passFor(diff, [
        "QUERY_PROJECTIONS",
        "COLUMN_PERMISSIONS",
        "TENANT_RLS",
        "MASKING_VIEW",
        "CDC_SCHEMA",
        "LOG_PAYLOAD_EXCLUSION"
    ]):
        return BLOCK("CONTROL_TEST_FAILURE")

    if not trustedReview.approved(impact, change.ownerRef):
        return PENDING_REVIEW("DATA_OWNER_APPROVAL")

    release = trustedDeploymentGate.approveBoundRevision(
        migrationRef, after.version, labelDecisions.version
    )
    return RELEASE_APPROVED_WITH_POST_DEPLOY_VERIFICATION(release)
~~~

### After deployment

The system must still **verify runtime schema version, roles/permissions, downstream CDC, query exports, and DLP evidence**. If deployment only partially succeeded or the policy registry is out of sync, keep consumer access restricted per decision. Do not report a migration as "data protection PASS" solely because the DDL tool returned success.

## 25. Workflow from schema change to data access

A database schema classification program must connect **schema registry, application contracts, reviews, and real runtime access controls**.

~~~mermaid
flowchart TD
    A["DDL / migration / new JSON path"] --> B["Versioned schema diff"]
    B --> C["Resolve stable field identities"]
    C --> D["Classification owner + record/purpose review"]
    D --> E["Content evidence and scanner coverage"]
    E --> F{"Labels and obligations complete?"}
    F -->|No| G["Block/restrict change or new egress"]
    F -->|Yes| H["Impact analysis: views, CDC, APIs, exports"]
    H --> I{"Policy and data-flow approvals pass?"}
    I -->|No| G
    I -->|Yes| J["Migrate with bounded rollout"]
    J --> K["Verify effective DB rights, data contract and sinks"]
    K --> L{"Runtime checks pass?"}
    L -->|No| M["Contain, compensate, review rollback"]
    L -->|Yes| N["Register versioned decision and evidence"]
    N --> O["Monitor schema/classification/consumer drift"]
    O --> B
~~~

### Three distinct verification layers

**Design check:** field/label/purpose approved. **Deployment check:** migration, policy, and applications deployed with matching versions. **Runtime check:** real principals can only read/export data within scope; CDC/vendors/backups receive the proper projection. These three checks cannot be collapsed into a single `migrationSucceeded` boolean.

### Approach when business needs to deploy before classification is complete

One can apply an **expand-and-contract pattern with a restricted step**: add the column without granting read/export permissions or enabling producers to write real data, complete owner review and classification, and only then open ingestion/consumers. Specific conditions must consider fail-safe behavior and compatibility; do not simply set a temporary `INTERNAL` label to ship faster.

## 26. RBAC, column privileges, and Row-Level Security

In relational DBMSs, **GRANT/REVOKE, column privileges, views, functions, and Row-Level Security (RLS)** are different tools. Schema classification indicates which scope needs protection; it **does not automatically create SQL privileges**.

| Mechanism | Scope | Does not solve on its own |
| --- | --- | --- |
| **Table GRANT** | Permits operations on a table | May be too broad if the table contains `RESTRICTED` columns. |
| **Column SELECT privilege** | Allows reading specific columns on supported engines | Does not replace tenant/row filtering. |
| **RLS** | Restricts rows by policy/role | Does not mask columns; has bypass conditions depending on role/engine. |
| **Views** | Provides projections/derived outputs | Consumers may still read raw if other privileges remain. |
| **Stored procedures/functions** | Creates data-access APIs with custom logic | Misconfigured `SECURITY DEFINER`/ownership can bypass privileges. |
| **Dynamic masking** | Replaces/hides values for readers per policy | Raw values still exist in storage, backups, or admin paths. |
| **Application authorization** | Purpose/tenant/ownership per workflow | Does not replace DB-layer least privilege if app credentials leak. |
| **Encryption/KMS** | Protects data/keys under conditions | Principals authorized to decrypt still read plaintext. |

### An RBAC principle

An order-support role does not automatically need `SELECT` on `identity_document_ref`; a data analyst may need reviewed aggregates without needing raw `contact_phone`. **Do not grant full-table `SELECT` to every role and rely on UI to hide columns**. When the DB supports column privileges, views, or functions, establish dedicated access paths and test negative cases.

### RLS is not row-level classification metadata

RLS enforces **row filters** by tenant/owner/access predicate, but does not label cells `RESTRICTED` or check processing purposes automatically. When using RLS, examine **table owner, superuser, `BYPASSRLS`, `SECURITY DEFINER`, direct copies/exports, and engine-specific policies**.

## 27. PostgreSQL example: minimal column read privileges and view

The example below shows **projecting a small set of fields for a role**. This is illustrative PostgreSQL SQL for the `orders` table in section 7; real role/privilege governance is required—do not copy directly to production.

~~~sql
-- Role receives only fields approved for operational reporting.
CREATE ROLE order_status_reader NOLOGIN;

-- If the app has a separate LOGIN role, DBA assigns membership via approved workflow.
-- Do not GRANT broad permissions to PUBLIC or roles without a purpose.
REVOKE ALL ON TABLE public.orders FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO order_status_reader;

GRANT SELECT (tenant_ref, order_ref, status)
    ON public.orders
    TO order_status_reader;

-- Projection view excludes customer_ref or support_note.
CREATE VIEW public.order_status_projection AS
SELECT tenant_ref, order_ref, status
FROM public.orders;

-- If granting via view, still inspect owner/role/RLS.
GRANT SELECT ON public.order_status_projection TO order_status_reader;
~~~

### Deployment warnings

- In PostgreSQL, **views have semantics tied to the view owner's privileges**; on versions supporting `security_invoker`, choosing that mode also impacts privilege/RLS checks. Do not assume views always use the caller's privileges across all versions.
- The view in the example does not filter tenants itself. If a reader has `SELECT` across other tenants, restricting columns alone is insufficient.
- Even if a role is granted column privileges, if it is simultaneously a member of a role with **table-level `SELECT`**, effective privileges remain broader.
- **RLS must be designed and tested independently** for multi-tenancy, even when queries only access views.
- Data exports via other connections, DB superusers, managed backup APIs, or snapshot restores **are not necessarily constrained by application role `GRANT`s**.

### Do not expose raw tables to view-only consumers

If using a view as a data API, consumers must not inherit raw-table privileges through another role. You may need to place views in an accessible schema and raw tables in a restricted schema, with reviewed privileges/ownership; depending on DB version, attend to security context, security barriers, function volatility, and side-channel inference.

## 28. PostgreSQL example: tenant-scoped RLS and safety conditions

**Row-Level Security** can restrict data by `tenant_ref`. The SQL below illustrates a basic policy; **it is insufficient for production if callers can choose `tenant_id` themselves** or possess bypass privileges.

~~~sql
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_read_policy
ON public.orders
FOR SELECT
TO order_status_reader
USING (
    tenant_ref = current_setting('app.tenant_ref', true)
);
~~~

### Mandatory security conditions

1. **`current_setting('app.tenant_ref')` is a context variable that can be `SET` by any session permitted to run SQL.** Do not treat it as a trusted tenant authentication source if users have arbitrary SQL access.
2. An authoritative application layer must **authenticate the principal and bind the tenant from server-side trusted identity**, not directly from request parameters.
3. Connection pooling must **reset/scope context per transaction** to avoid cross-request tenant leakage; test transaction boundaries and error paths.
4. Accessing roles must not have **`BYPASSRLS`** or privileges/ownership enabling policy bypass; `FORCE ROW LEVEL SECURITY` has specific semantics and does not apply to superusers or `BYPASSRLS` roles.
5. A `SELECT` policy does not cover **`INSERT`, `UPDATE`, `DELETE`**; action-specific `USING`/`WITH CHECK` and privileges are required.
6. Views, `SECURITY DEFINER` routines, child tables, materialized views, backups/replicas, and CDC may have **different effective security contexts**.
7. **Tenant isolation does not replace classification:** a tenant A row containing `RESTRICTED` data still does not automatically allow role A to export all tenant data.

### Stronger models when required by the threat model

If customers run SQL directly or multiple complex roles exist, consider **database-per-tenant/schema isolation, dedicated roles, signed/validated context at a control layer, or proxy query policies**, depending on DB/provider and risk level. Do not rely on a user-settable custom GUC as an authentication primitive.

### Tests to perform

Query with the same role for **tenant A**, **tenant B**, **no tenant context**, **session reuse**, **elevated role**, and **view access**. Verify tenant B rows are not leaked when tenant A context is active; also probe export/copy APIs outside the normal SQL path to find bypasses.

## 29. Dynamic masking, static masking, and tokenization by schema

Schema classification identifies **which fields need obfuscation or exclusion**; transformations must be chosen by purpose and enforcement point.

| Measure | Output | Key concerns |
| --- | --- | --- |
| **Field projection** | Omits unneeded fields | Preferred over masking when workflow does not need the field. |
| **Dynamic view masking** | Caller sees masked values by role | Raw tables, backups, and admin paths still hold plaintext. |
| **Static masking** | Copy with replaced values | Must check free text, FKs, histories, and staging/raw copies. |
| **Tokenization** | ID/secret replaced with token | Token mapping vault/keys still require classification and privileges. |
| **Redaction** | Removes sensitive spans from documents/notes | Hidden content/metadata/attachments may remain. |
| **Hashing** | Digest values | Email/phone are easily brute-forced, and stable hashes enable linkage. |
| **Aggregation** | Group totals | Small groups/differencing can infer individuals. |
| **Synthetic fixtures** | Fake data for testing | Must verify it does not closely replicate real data. |

### Purpose determines whether raw fields are needed

For instance, a logistics service may temporarily need `delivery_address` for delivery; analytics only needs `regionCode` and count. **Do not export full addresses and mask them in BI** when projection can happen right at the query/ETL layer. Conversely, lacking needed operational data must not lead to a workaround of downloading uncontrolled full DB dumps.

### Illustrative contact-hiding view

~~~sql
-- Illustrative minimal output; not a protection mechanism
-- if consumers still have SELECT on the raw table.
CREATE VIEW public.customer_contact_summary AS
SELECT
    tenant_ref,
    customer_ref,
    (contact_phone IS NOT NULL) AS has_contact_phone,
    account_state
FROM public.customer_profile;
~~~

**A boolean value can still carry privacy meaning** depending on purpose, and the view may be joined with other sources. Both tenant isolation and consumer permissions must be considered; do not default this view to `PUBLIC`.

## 30. Field-level encryption, KMS, and secret handling

Encryption at rest/TLS protects certain threat paths, but **does not downgrade raw data labels**. An encrypted field can still be `RESTRICTED` if an actor has decrypt permissions or plaintext remains in logs/backups.

### Common misconceptions

| Scenario | Reason to retain classification |
| --- | --- |
| Column encrypted as `BYTEA` | Plaintext can be decrypted by service/KMS. |
| Application-managed encryption | App logs or exceptions may print plaintext before encryption. |
| DB transparent data encryption | Valid DB `SELECT` still returns plaintext. |
| Always-encrypted/client encryption | Some consumers hold keys and read it; schema discovery may be limited. |
| Shared key across fields/tenants | Key scope creates blast radius; does not support single-subject deletion. |
| Tokenized `customerRef` | Token vault, mapping, and correlations still need protection. |
| Deterministic encryption/hash | Supports equality matching but introduces linkability. |

### For passwords/secrets

**Password verification** should generally use **dedicated password hashing with appropriate salt and work factor**, rather than storing plaintext or easily decryptable "encrypted passwords" for verification. API keys/reset tokens should be designed with separate scopes, lifecycles, and verification methods. Do not put secrets in column comments, database migration scripts, query logs, or debugging payloads.

### Key erasure does not replace record deletion

Destroying a shared KMS key to delete one subject can render other obligated records unreadable. Crypto-erasure is only viable when **key scope, alternate copies, plaintext exports, key backups, and dependencies** are verified and align with policy/platform capabilities.

## 31. Multi-tenant DB: combining classification with owner/tenant boundaries

In a shared database model, one table stores rows from multiple tenants. **Sharing the `CONFIDENTIAL` label does not grant tenant A permission to view tenant B's data**.

| Mechanism | Meaning | What must be verified |
| --- | --- | --- |
| **Tenant-scoped queries** | Restricts rows by tenant | Trusted tenant binding; do not use spoofable input. |
| **RLS** | DB-layer predicate protection | Role bypass/ownership and transaction context. |
| **Database-per-tenant** | Isolates resources/credentials | Shared services/logs/backups may still mix data. |
| **Application field authorization** | Returns only columns valid for the operation | DTO/query projection and nested JSON. |
| **Tenant-aware CDC** | Consumers receive only approved rows/fields | Broker topics, DLQ, replay, connector privileges. |
| **Backup/restore isolation** | Restores within scope on private network | Full shared backups may contain multiple tenants. |

### Cross-tenant scenario example

A customer of tenant A is authorized to retrieve "their account backup". If the backup tool captures **the entire shared DB**, that full backup must not be handed to tenant A. Design **tenant-scoped logical export/restore** where possible, with classification, auditing, verification that tenant B/C rows are absent, and export retention.

### Admin roles and broad privileges

DBAs, backup operators, and service accounts may have different privilege levels than app readers. Classification must connect to **administrative access controls, just-in-time approvals, auditing, and separation of duties**, rather than claiming RLS governs every principal in the cluster.

## 32. CDC, event streams, and ETL: propagating classification downstream

A new column added to a source can automatically flow through a **change-data-capture connector, raw event topic, data lake, and SaaS API** if the pipeline emits full records.

### Illustrative data flow

~~~mermaid
flowchart LR
    DB["Classified DB schema/version"] --> CDC["CDC capture"]
    CDC --> RAW["Raw change stream"]
    RAW --> PROJ["Field allowlist + event contract"]
    PROJ --> LAKE["Curated warehouse/lake"]
    PROJ --> SAAS["Approved SaaS connector"]
    RAW --> DLQ["Retries / DLQ"]
    REG["Classification/consumer registry"] --> PROJ
    REG --> CDC
    REG --> LAKE
    REG --> SAAS
    DB --> BK["Backup/WAL/restore"]
    LAKE --> EX["Queries / BI exports"]
    SAAS --> EX
    DLQ --> LIFE["Copy lineage + retention"]
    EX --> LIFE
    BK --> LIFE
~~~

### Requirements when adding a field

1. CDC producers emit only **`schemaVersion` and contracted fields**, rather than auto-including every column in output.
2. Consumers have **approved purposes and categories**, not merely topic-level read access.
3. Raw CDC streams containing before/after rows must be classified by their **most sensitive field**, with narrow privileges and appropriate retention.
4. DLQ/retries may retain original events and require **access/TTL/hold and deletion plans**.
5. Data lake/storage files must not bypass SQL masking via direct object access.
6. SaaS connectors must be approved for **fields, OAuth scopes, region, recipient, and onward sharing**.
7. When a source label escalates or a field is deleted, **reclassification and copy lineage reconciliation** are required.

### Failing open is very dangerous

If the classification registry is unavailable, do not ship full raw records "to keep analytics on time" while promising to scrub later. One can **hold privately in an approved zone, pause unapproved egress, or emit metadata-only events** per policy/safety. Data minimization must occur **before data leaves the trust boundary**.

## 33. Backups, snapshots, replicas, and exports under schema classification

A column data label does not automatically propagate to **database backups, logical dumps, WAL/PITR logs, replicas, snapshots, or test restores**. Copies may contain data from **historical schema versions and label revisions**, not matching the current state.

| Asset | Content to examine | Policy |
| --- | --- | --- |
| **Full database snapshot** | All tables/columns/rows in restorable scope | Protection floor sufficient for all data, backup owner, and keys. |
| **Incremental/differential backup** | Changes plus base dependencies | Artifact label and effective restore point may differ. |
| **WAL/PITR segments** | Before/after change values, transactions | May hold content later updated/deleted. |
| **Logical SQL dump** | Row values, schema/DDL, extensions | Needs classification manifest for dump file; restrict export access. |
| **Replica/read-only DB** | Data similar to source with different permissions | Reconcile role/IAM/row policies, region, and CDC state. |
| **Cold archive** | Partitions/old tables/history | Do not downgrade labels merely for infrequent access. |
| **Temporary restore** | New copy in QA/DR/incident | Isolated network, current labels/ACL/deletion ledger, and TTL. |
| **BI/CSV export** | Query result with projections/joins | New asset with its own recipient/purpose/retention/lineage. |

### Example of labels changing over time

~~~text
T0:
  customer_profile.contact_email = CONFIDENTIAL
  orders.support_note = INTERNAL (old label, content not yet reviewed)
  full snapshot F0 captured

T1:
  scanner detects identity documents pasted in support_note
  owner upgrades support_note to RESTRICTED
  current source and existing copies need impact review

T2:
  support_note data is cleaned at source
  new backup F1 may have a different content scope
  historical F0 can still contain RESTRICTED values

T3:
  DR engineer restores F0 to a test database
  current labels, deletion/correction decisions and access policy
  must be applied before data can be served or exported
~~~

**Downgrading the current source does not mean all old backups are downgraded.** Bind manifests to backup identity/capture time/source version and perform reconciliation on restore.

### Classifying post-query copies

If a user exports only `order_ref` and `status` for a report, the output needs its **own classification** based on actual content, linkability, recipient, and purpose. **Raw snapshots** retain the label of the entire DB; do not downgrade the original copy because one consumer uses a subset.

## 34. Retention, correction, and deletion tied to record classes

**Sensitivity does not define retention.** A `contact_email` field and a transaction record may both be `CONFIDENTIAL`, yet differ in **purpose, triggers, retention obligations, and deletion conditions**.

### Lifecycle decision dimensions

| Dimension | Example | What to record |
| --- | --- | --- |
| **Record class** | `CUSTOMER_CONTACT`, `TRANSACTION_RECORD`, `SUPPORT_TICKET` | Specific rules per record type. |
| **Processing purpose** | Shipping, support, analytics, fraud review | Until what point/condition it is used. |
| **Trigger** | Account closed, order completed, incident closed | Authoritative event source. |
| **Retention rule** | Duration approved for the applicable context | `PolicyRef`/version; do not infer from label. |
| **Valid hold** | Record/case scope retained for valid requirements | Authority, owner, review trigger, expiry/closure. |
| **Copy dependency** | Incrementals depend on full backup | Do not break valid recovery capability via deletion. |
| **Data location** | Source, archive, SaaS vendor, QA, search, logs | Per-copy disposition/evidence scope. |

### Dropping a schema field differs from deleting content

**`DROP COLUMN`** changes DDL, but raw values may remain in snapshots, WAL, archives, or exports; DB engines and storage semantics vary. Do not report "all copies completely deleted" merely because a migration removed the field. A dedicated **data disposition workflow** may be needed for source records, derived tables, backup versions, vendor copies, and restore suppression.

### Individual deletion requests do not unconditionally delete other records

A customer requesting deletion of contact data may not allow immediate deletion of transactions still under retention obligations. Data owners/legal reviewers determine **record class, scope, and valid exceptions**; the system executes per decision rather than using a `deleteAllCustomerData` flag that destroys multi-user DB backups.

### Reapplying decisions on restore

Store deletion/correction/hold decisions in a **trusted registry independent of old backups**. Restore into a private environment, synchronize decisions post-backup timestamp, and verify row/field access, classification, tenant isolation, and secrets before serving. Do not test solely whether "the restored database can run SQL".

## 35. Database audits, query logs, and label-aware telemetry

DB logs and application telemetry can contain **SQL text, bound values, exception details, credentials, user IDs, record samples, trigger payloads, or CDC before/after images**. Column classification identifies **which fields must not be auto-logged**, while actual logger paths must be controlled.

| Producer | Risk | Safer alternative |
| --- | --- | --- |
| ORM SQL debug | Prints query params containing phone/ID | Query fingerprint/template, duration, SQLState. |
| Database slow query logs | May contain literal values in SQL | Query shape/normalized plan and access/retention controls. |
| API exception logger | Serializes entire entity or validation body | Error class, `reasonCode`, `routeTemplate`. |
| Trigger audit/history | Stores full before/after row | Selective audit fields, scoped purpose, record class. |
| CDC error/DLQ | Dumps message payload on parse failure | `EventRef`, `schemaVersion`, `errorCode`; protect DLQ. |
| DB monitoring/APM | Bind values, SQL text, session IDs | Metadata-only tracing, vendor controls. |
| Migration tools | DDL logs contain seed data/secrets | Do not use raw production data in migration logs. |

### Audits may need independence from debugging

**Security audits** require provenance/integrity and dedicated access controls, yet must still minimize data. Do not use audit needs to justify printing raw entities into `WARN`/`ERROR` logs or retaining query results indefinitely.

### Points to test

Send a synthetic request containing a fake token/email to a DB flow, and inspect **stdout, ORM logger, DB logs, APM, collector spool, SIEM, vendors, and CI reports** within feasible scope. If an SDK only "masks in the UI" while raw events already reached the vendor, data minimization is not achieved.

## 36. NoSQL/document schema classification and schema-on-read

Mongo-like/document stores, key-value stores, and data lakes may **lack a rigid physical schema per record**. Nevertheless, applications still have a **logical schema** via validators, DTOs, API contracts, topics, and written data.

### Challenges

| Challenge | Example | Governance solution |
| --- | --- | --- |
| **Dynamic fields** | A document self-adds `identityNumber` | Contract allowlist and unknown path review. |
| **Heterogeneous documents** | V1/V2/V3 in the same collection | Classify by schema/version and actual content. |
| **Nested arrays** | `contacts[*].email` | Path wildcard/array element handling. |
| **Sparse keys** | Field exists only in some records | Sampling does not prove absence of sensitive fields. |
| **Embedded files** | Base64 PDF/image in JSON | Type/content scan or preserve protection floor. |
| **Schema-on-read** | Querying Parquet files/JSON objects | File-level classification, query result lineage. |
| **Indexes/search documents** | Copies text from source to inverted index | Derived copy classification and access/retention. |
| **TTL index/document expiry** | DB auto-deletes certain records | Must check replicas, backups, audits, and holds. |

### Schema evolution is not only DDL

When an API receives JSON payloads, **new fields can enter a collection without any migration file**. CI/contract tests, controlled production schema sampling, and unknown-key alerts are needed; do not treat the database accepting a document as approval for that field.

### Document-level access

Document classification can cover **nested field categories and record-level sensitivity**, but database/SDK access policies may not support SQL-like field masking. If unenforceable at the store, use **narrow services/APIs, split collections, projections, or minimize stored data**; do not claim a policy exists merely by annotating a JSON Schema.

## 37. Handling under-classification incidents and exceptions

**Under-classification** occurs when a field contains more sensitive data than its current decision/label reflects. For example, `support_note` is labeled `INTERNAL` yet contains ID documents or production API keys; readers are granted content via reports or logs.

### Summary runbook

1. **Validate finding:** determine field path, schema version, record class, source, detector coverage, and reliability.
2. **Contain exposure:** restrict raw `SELECT`/export, disable broad BI views or SaaS sync in scope as needed, tighten keys/roles.
3. **Identify copies:** DB/replica/CDC, warehouse, indexes, backups, QA, logs, vendors, and manual exports.
4. **Assess actual access:** what privileges principals held, whether read/download evidence exists; do not assume absence of logs means never read.
5. **Reclassify:** owner/authority updates label and current handling, preserving historical decisions/evidence.
6. **Handle secrets:** coordinate with credential owners to evaluate revoke/rotate if active secrets were exposed.
7. **Remediate consumers:** fix projections/views/RLS/masking, shrink CDC payloads, update API/SDK defaults.
8. **Review lifecycle:** correction/deletion/retention/hold within scope; do not recklessly delete audit/forensic copies.
9. **Verify:** synthetic access tests, copy-level policy reconciliation, scan coverage, and destination restrictions.
10. **Prevent recurrence:** CI migration gate, unknown field detection, policy test corpus, and ownership.

### Exceptions do not alter classification

An investigation team might need permission to view `RESTRICTED` `support_note` for a specific `incidentRef`. Approve by **principal, action, records, purpose, time window, destination, and audit**, rather than downgrading `support_note` to `INTERNAL` just to make a query run.

### When the scanner cannot read

An encrypted BLOB or unsupported document format requires **`UNKNOWN_WITH_PROTECTION_FLOOR`**. It can remain private per policy to avoid breaking services, but must not be allowed broad bulk export or QA restore as if scanned clean.

## 38. Metrics and monitoring for a Schema classification program

Do not measure success solely by the count of labeled columns. Measure **coverage, accuracy, access-control effectiveness, and copy governance**.

| Metric | Meaning | Issue detected |
| --- | --- | --- |
| **Schema inventory completeness** | Tables/views/fields/JSON paths with owner and version | Some schemas/partitions lack catalog entries. |
| **Field classification coverage** | Share of fields with category/label/decision | New fields bypassing review. |
| **UNKNOWN field count** | Unverified fields/JSON paths | Out-of-contract content or parser errors. |
| **Scan coverage by category** | Share of scope actually inspected by detectors | Metadata-only scan mistaken for full scan. |
| **Under-classification findings** | Fields/records more sensitive than current label | Slow owner review and runtime restrictions. |
| **Source schema to catalog drift** | DDL revision differs from catalog | Migrations not updating classification. |
| **Unknown consumers** | Views, jobs, CDC/SaaS lacking purpose/owner | Shadow data pipelines. |
| **SELECT-star high-risk paths** | Queries/DTOs/ETL that can auto-pull new columns | Data minimization broken on schema changes. |
| **Sensitive field export count** | Raw exports within controlled scope | Bulk export outside purpose. |
| **Cross-tenant data access violations** | Tenant B rows exposed to A | Broken query/RLS/role context. |
| **RLS/column permission drift** | Runtime grants diverge from policy | Broad roles, owner/bypass, or views. |
| **Masking bypass findings** | Raw tables/backups/files readable outside view | Data planes beyond SQL layer. |
| **Copy-level label coverage** | Replicas/backups/warehouses have current handling | Data copies lacking owner/retention. |
| **Retention rule coverage** | Record classes have triggers/policies/holds | Infinite retention or wrongful deletion. |
| **Restored deleted-record findings** | Deleted records served after restore | Failure to apply current decision ledger. |
| **DB log PII leak findings** | SQL params/errors contain raw PII/secrets | Loggers/agents/collectors unminimized. |
| **Classification review turnaround** | Time to process findings/migrations | Bottlenecks pushing developers to bypass. |
| **Policy decision evidence coverage** | Labels have provenance, approval, and runtime tests | Tag-only governance. |
| **New sensitive data category discovery** | New data categories found in free text/JSON | Taxonomy or contracts lagging behind. |
| **Exception age and scope** | Exemptions outliving necessity | Permission creep. |

### Metrics must also be minimized

Do not create monitoring labels containing **emails, phones, citizen IDs, or raw `customerRef`**. Use **`datasetRef`, `categoryRef`, `policyRef`, `schemaVersion`, `service`, `outcome`**, and aggregate counts. If investigating a subject is needed, use case-scoped data access and separate auditing.

### KPIs that can mislead

"100% of columns tagged" still does not prove scanners read content or RLS blocks other tenants. "Zero PII findings" may be due to unscanned encrypted JSON. Measure **field accuracy, coverage confidence, effective denial tests, and data flows** simultaneously.

## 39. Schema classification test matrix

| Scenario | Expected outcome |
| --- | --- |
| New database has tables without catalog entries | `RESTRICT`/`REVIEW` for high-risk sharing. |
| New `VARCHAR` column `contact_phone` | Migration gate requires category/label/owner. |
| Column named `state` containing fake ID numbers | Content finding + owner review, not name-based. |
| `UUID` column storing `customerRef` | Recognizes linkability; not auto-`PUBLIC`. |
| Nested JSON adds `$.identity.documentNo` | Unknown path rejected/quarantined/reviewed. |
| JSON array contains nested emails | Scanner/contract inspects wildcard path. |
| Free-text notes contain production-like synthetic token | Routed to incident/secret category; do not log canary. |
| Encrypted BLOB cannot be scanned | `DECRYPT_UNAVAILABLE`; do not auto-downgrade label. |
| Scanner inspects only a 10% sample | Coverage records exact 10%; do not report whole dataset `CLEAN`. |
| DDL rename preserves field semantics | Preserves stable `fieldRef`/decision mapping after review. |
| DDL rename changes meaning | Does not auto-inherit label by similar name. |
| `ALTER` type enum to `TEXT` | Reviews potential for new sensitive free text. |
| `DROP COLUMN` with historical backups | Retains labels for old copies; separate lifecycle handling. |
| New view uses `SELECT *` | Contract test detects newly exposed field. |
| Materialized view contains raw phone | View inventoried as copy and protected per content. |
| Masked view while role holds raw table `SELECT` | Effective access test FAILS. |
| Role has only approved column `SELECT` | Cannot read `support_note`/`identity_doc_ref`. |
| RLS `tenantRef` missing | Does not display rows belonging to other tenants. |
| Caller arbitrarily `SET`s `app.tenant_ref` | Threat model/test recognizes GUC cannot be trusted identity. |
| Connection pool reuses session | Tenant context properly reset; no cross-request leak. |
| App role has `BYPASSRLS` | Access review flags inappropriate privilege. |
| `SECURITY DEFINER` routine reads raw table | Function/ownership review and negative test. |
| Tenant B row with same label as tenant A | A is still denied on B. |
| Support agent can view ticket but attempts bulk export | Action-scoped policy blocks export outside purpose. |
| Table classified `INTERNAL` but one column `RESTRICTED` | Table/backup protection floor reflects `RESTRICTED`. |
| Analytics join produces single-person cohort | Inference review; not auto-anonymous. |
| Static masked output still has free-text PII | No auto-downgrade; transform verification fails. |
| Hashed email in export | Linkability review; not treated as anonymous. |
| Field-level encryption with broad key grants | Decrypt/recovery permissions reviewed independently of label. |
| SQL error returns offending raw value | Log/exception sanitization test detects it. |
| ORM bind parameter `TRACE` enabled | Does not emit plaintext email/token to sinks. |
| CDC auto-emits new column | Contract/allowlist blocks unapproved egress. |
| CDC DLQ stores original message | Access/retention/copy inventory checks it. |
| Data lake view masks while raw file is public | Direct storage read blocked; test detects bypass. |
| SaaS connector requests extra OAuth fields | Change approval checks recipient/purpose. |
| Full backup is `RESTRICTED`, incremental only `INTERNAL` | Restore-point protection does not drop to incremental level. |
| Snapshot F0 taken before source deletes contact | Restore gate reapplies deletion before serving. |
| Data correction occurs after backup | Restore gate applies current corrected value/restriction. |
| Legal hold applies to a subset | Neither violates hold nor retains entire database indefinitely without review. |
| QA requests raw production restore | Restricted or requires isolated approval; prefer synthetic. |
| Catalog stale when new schema deploys | Reclassification/release gate does not open export. |
| Source label registry unavailable | Sensitive export fails safe; does not pass on stale tags. |
| Copy sent to unapproved region | Destination policy denies or requires review. |
| Data owner requests downgrade without evidence | Deny/review; preserve decision history. |
| DB admin can read raw data outside RLS | Boundary documented; independent admin/JIT/audit controls. |
| Tests run only with superuser | Add tests with real app roles and denied identities. |
| Versioned manifest scanned v1, schema v2 | Do not reuse approval on mismatched version. |

### Three test levels

**Unit:** classification rule composition, category/field mappings, unknown handling, and stable field identity. **Integration:** migrations, ORM queries, views, column `GRANT`, RLS, scanners, CDC, and log sinks. **End-to-end:** using **synthetic data**, test real identities/tenants/roles/consumers in permitted environments, verifying data copies/restore and denied exports.

### Why negative tests matter

Testing only that user A can successfully read A's orders is insufficient. You must prove **A cannot read B**, support cannot see `RESTRICTED` documents, analysts cannot bypass views via raw files, backup operators cannot release full DB dumps to QA, and parser errors do not dump sensitive JSON into logs.

### Verification limitations

A test with 10 fake records can verify **policy routing**, not that data discovery covered all of production. A scanner detecting a fake token does not prove every secret format in free text is recognized. Reports should separate **functional access tests, content coverage, and copy/retention evidence**.

## 40. Case study: classifying schemas for a delivery platform

A Spring Boot system using PostgreSQL serves multi-tenant orders:

~~~text
core database:
  customer_profile:
    tenant_ref, customer_ref, display_name, contact_email,
    contact_phone, delivery_address (JSONB), preferences (JSONB),
    account_state

  orders:
    tenant_ref, order_ref, customer_ref, status, sku_code,
    support_note (free text)

  identity_verification:
    tenant_ref, customer_ref, document_ref, verification_state

  order_audit:
    order_ref, before_image (JSONB), after_image (JSONB), changed_at

  event_outbox:
    event_id, event_type, payload (JSONB), published_at

  analytics:
    materialized view orders_by_region
    nightly CSV export to BI SaaS

baseline:
  only table-level labels exist
  customer_profile = CONFIDENTIAL
  orders = INTERNAL
  identity_verification = RESTRICTED
  support_note assumed INTERNAL without a content scan
  developer runs SELECT * in repository methods

database controls:
  app_role shares one database pool across tenants
  tenantRef is accepted from an HTTP header
  row policies compare tenant_ref with app.tenant_ref session GUC
  order_status_reader has a broad inherited SELECT role
  view masks contact_phone, but analytics service can read raw table
  backups include full database and WAL/PITR

data pipelines:
  Debezium-like CDC publishes entire row images to raw topic
  analytics ETL joins orders, customer and device data
  CRM SaaS integration receives order and contact payload
  support AI tool can retrieve support_note and ticket attachments

recent changes:
  migration adds orders.identityNumber as TEXT
  a new JSON path preferences.secondaryEmail arrives from mobile app
  source owner learns support_note sometimes contains ID photos/links
  a customer contact deletion request is approved
  source contact rows are deleted, but full snapshot F0 is older
  QA requests F0 restore for regression tests
  data owner requests external partner export of order status only

observed problems:
  catalog still has schema version 17 while DB runs 18
  data lake has unrestricted raw CDC topic access to analytics role
  support vendor can run broad SELECT customer_profile
  a DB error log contains synthetic phone and token canary
  BI export includes new identityNumber due to SELECT *

initial proposal:
  add a comment 'CONFIDENTIAL' to every database column
  keep all existing SQL roles
  rely on storage encryption and UI masking
  send F0 to QA without extra steps
  delete only active customer rows
~~~

### Practice requirements

1. Build a **field/JSON path classification matrix** for the five tables, categories, labels, and record classes.
2. Compute the **protection floor** of `orders` and `customer_profile`, distinguishing columns, views, and full backups.
3. Design a **schema inventory + stable field IDs + provenance/decision version** for schemas 17/18.
4. Distinguish **metadata discovery, content scans**, and gaps in free text/JSON/WAL.
5. Design a **migration gate** for `orders.identityNumber` and `preferences.secondaryEmail`.
6. Propose query projections to avoid `SELECT *` and reduce API/CDC/BI payloads.
7. Show why **`tenantRef` from HTTP headers and session GUCs** is not trusted authentication.
8. Design **RLS, role/column privileges, views, function access, and negative tests**.
9. Assess raw-table permissions of analytics and the support vendor.
10. Handle classification for CDC outbox, `order_audit`, warehouse joins, and SaaS exports.
11. Classify F0, WAL/PITR, and QA restores based on historical source labels/decisions.
12. Design handling for **contact deletion**, transaction retention, and scoped legal holds if any.
13. Build a **logging/privacy incident response** for the canary in DB error logs.
14. Propose **metrics, tests, owners, and evidence** to conclude remediation is effective.

## 41. Reference solution guide for the scenario

### Step 1 – Classify per field instead of broad table labels

**`contact_email`, `contact_phone`, `delivery_address`, and `secondaryEmail`** belong to `CONTACT`/`LOCATION`, requiring handling appropriate to `CONFIDENTIAL` per the example; `identityNumber` and `document_ref` belong to the identification group at `RESTRICTED`; `status`/`sku_code` are purpose-bound operational info, though `customer_ref`/`order_ref` can link to individuals. **`support_note` and JSON payloads** must be marked `FREE_TEXT`/`UNKNOWN_DYNAMIC` with a conservative protection floor until sufficient evidence is gathered. **`orders` must not keep the `INTERNAL` label after adding `identityNumber`**.

### Step 2 – Store verifiable manifests and schema revisions

Record the versioned catalog with **stable `fieldRef`, `sourceSchemaVersion=18`, owner, category, label, purpose, record class, evidence, current handling, and consumers**. The data owner reviews new fields; scanners only supply findings/coverage and do not decide exports. The old schema 17 manifest is kept for audit but does not grant permissions for schema 18.

### Step 3 – Block egress paths before emitting new data

Route the new `identityNumber` through the **classification/migration gate**; without approval, do not auto-publish via CDC/outbox or BI exports. Replace `SELECT *` with explicit columns per purpose. A partner needing only order status uses a **scoped projection** with tenant/recipient/purpose checks, without sending full `orders` rows or customer contacts.

### Step 4 – Fix tenant isolation and permissions

Do not accept `tenantRef` from an HTTP header as a source of truth if callers can spoof it. The application authenticates the principal and derives tenant scope from a trusted authorization context; the DB pool sets/resets context per transaction if using RLS. Inspect **role memberships, `BYPASSRLS`, table-level grants, view owners, and vendor `SELECT`**; narrow raw table reads for analytics/vendors, providing only approved views/APIs.

### Step 5 – Handle free text and JSON

Scan `support_note`, `order_audit.before_image`/`after_image`, `outbox.payload`, and `preferences.*` with appropriate permissions and coverage. If free text contains document links or secrets, assess **data classification + source/copy exposure**, rotate credentials as needed, restrict raw logs, and lock down AI/RAG access paths. Do not assume every `TEXT` column is harmless or treat a 10% scan as full coverage.

### Step 6 – CDC, warehouse, and SaaS

The CDC raw stream contains before/after rows and potentially `identityNumber`; classify it by the most sensitive field in scope, and restrict permissions, retention, and DLQs. Curated events use an **allowlist** rather than emitting full rows; warehouse joins are evaluated for linkability. BI CSVs require **manifests/output classification and copy lineage**; CRM SaaS OAuth scopes are restricted by fields/recipient.

### Step 7 – Historical backups and data deletion

F0 and WAL/PITR may retain deleted contacts. Do not downgrade F0 just because the current SoR finished processing; do not arbitrarily delete base backups while incrementals still depend on them or retention obligations exist. When QA needs regression testing, prefer **synthetic/verified masked datasets**; if a restore is approved, use a private isolated environment and reapply deletion/correction/labels/ACL/secrets before opening to users.

### Step 8 – Logging and runtime verification

Disable raw SQL parameter/error-body capture outside policy, and do not write tokens/phones to logs. Inspect **ORM, DB engine, APM, collectors, SIEM/vendors, and backup log copies** where feasible. Run synthetic canary tests, compare actual SQL `GRANT`/RLS/view/role privileges, run negative access tests from another tenant and the vendor role, and reconcile the catalog with schema 18 post-migration.

### Step 9 – Completion evidence

Sufficient basis for reporting exists when there is a **classification matrix/manifest, migration approvals, SQL projection diffs, effective role/tenant tests, CDC/export verification, scanner coverage, backup/restore safeguards, and copy retention evidence**. If a vendor only promised to delete old data, record **`PENDING_VENDOR_CONFIRMATION`**, not that all copies have disappeared.

## 42. Common anti-patterns and mistakes

| Anti-pattern | Why it is dangerous | Fix |
| --- | --- | --- |
| Labeling only the whole DB `INTERNAL` | Misses sensitive columns/JSON/records | Field-level classification + protection floor. |
| Column name lacks "email" so it is harmless | Free text/payloads still hold PII | Data meaning + content/coverage review. |
| `UUID` is anonymous | Can be joined back to individuals | Linkability and purpose review. |
| `INTEGER` is not PII | IDs/ages/location codes can still link | Context-based classification. |
| `JSONB` is always `INTERNAL` | Dynamic paths hold new IDs/secrets | Contract + unknown path gating. |
| Scanner has zero findings = `PUBLIC` | Parsers/samples have limitations | Evidence/coverage and conservative handling. |
| Logging sample raw rows in the catalog | Governance becomes a PII copy | Opaque refs + metadata-only evidence. |
| Putting secrets in column comments | Catalog/DDL logs expose secrets | Record only classification refs. |
| Averaging column labels | A single `RESTRICTED` field gets ignored | Composed table/backup protection floor. |
| Auto-downgrading when UI masks a field | Raw tables/backups remain | Distinguish source and derived copies. |
| SQL `SELECT *` in ETL/APIs | New columns silently flow to consumers | Explicit projections + schema contracts. |
| Column `GRANT` replaces RLS | Other tenants' rows remain readable | Tenant-scoped row policies and tests. |
| RLS replaces column masking | Sensitive columns remain in allowed rows | Column rights/views and purpose. |
| Trusting client-sent `app.tenant_ref` | Callers can switch context | Trusted identity/tenant binding. |
| Not resetting session tenant in pool | Cross-tenant leakage | Transaction-scoped context/reset and tests. |
| RLS stops all admin/backup access | Owners/superusers/`BYPASSRLS` differ | Separate privileges/JIT/audit and restore policies. |
| Masked `VIEW` means raw table unreadable | Role inherits direct `SELECT` | Effective permission audits. |
| Downgrading because column is encrypted | Can be decrypted, and logs hold plaintext | Content label independent of encryption. |
| Hashing email makes it anonymous | Easily brute-forced and linked cross-datasets | Risk review/minimize/scoped tokens. |
| Not classifying materialized views/indexes | Derived copies may contain raw data | View/index/consumer lineage. |
| Dropping column deletes all data | WAL/backups/exports hold historical values | Lifecycle/copy disposition. |
| Schema rename loses classification | Consumers use new `fieldRef` without labels | Stable identities + migration mappings. |
| CDC emits full rows by default | New sensitive fields spread to analytics | Event projection + schema review. |
| Allowing raw export when DLP fails | `UNKNOWN`/false negative leaks | Fail safe/restrict. |
| SaaS app can `SELECT` whole CRM for support | Recipient scope too broad | Field projection/service broker. |
| QA restores raw production by default | Creates a new sensitive data store | Synthetic/masked + isolate/TTL. |
| New `INTERNAL` incremental lowers whole chain | Full base remains `RESTRICTED` | Restore-point classification. |
| `RESTRICTED` label means keep forever | Labels do not define retention | Record class/purpose/hold/trigger. |
| Deleting SoR deletes all copies | Snapshots/indexes/CDC/logs/SaaS remain | Copy lineage + evidence per copy. |
| DB role `SELECT` means purpose is valid | Action/recipient/volume may differ | Policy by principal/action/purpose. |
| Testing only with superuser | Does not represent app/tenant permissions | Negative tests with real roles. |
| Relying on classification comments to enforce | SQL engines do not auto-enforce comment policies | Explicit IAM/SQL grants/masking/approvals. |
| Counting only labeled fields | Labels may be wrong/stale | Drift/coverage/effective policy metrics. |
| Deleting all logs/audits on under-classification | May destroy evidence/holds | Contain + scoped incident/lifecycle review. |

## 43. Self-assessment checklist and learning outcomes

- Can I explain **Schema classification** and why table/database-level labels alone are insufficient?
- Do I distinguish **data category, confidentiality level, purpose, tenant, record class, label source, and policy decision**?
- Do I understand that **schema metadata is not sufficient evidence of content**?
- Does the data inventory include **databases, schemas, tables, columns, JSON paths, rows, views, stored procedures, indexes, backups, and derived outputs**?
- Do I have **data owner, stable `fieldRef`, `schemaVersion`, `labelVocabularyVersion`, `decisionRef`, and `evidenceRef`**?
- Can I classify `CONTACT`, `LOCATION`, `IDENTITY`, `PAYMENT`, `AUTH_SECRET`, `FREE_TEXT`, and `LINKABLE_IDENTIFIER` columns by context?
- Do I understand that **column types `VARCHAR`/`UUID`/`JSONB`/`BLOB` do not determine sensitivity on their own**?
- Do I know why **a single `RESTRICTED` column can raise the protection floor of a full table backup**?
- Do I avoid taking the **average/majority of field labels** as the classification of a mixed table?
- Do JSON/nested arrays have **path allowlists, unknown field handling, and versioned contracts**?
- Do content scans record **scope, coverage, detector version, and error/unsupported/decrypt states**, rather than just a `CLEAN` flag?
- Do I understand that **a scan with no findings** is insufficient to conclude there is no PII or secrets?
- Do profilers avoid writing raw samples into **catalogs, logs, tickets, or vendors** outside purpose?
- Have I checked **FKs, views, materialized views, triggers, indexes, audit history, and dependencies** per DB capabilities?
- Do I distinguish **metadata introspection, content evidence, and owner decision approval**?
- Does a schema migration adding/altering/renaming/dropping columns undergo an **impact review** across APIs/CDC/BI/logs/backups?
- Do I use **stable field IDs/migration mappings** so labels are not lost after renames?
- Do I understand why **`DROP COLUMN` does not automatically delete all historical backup copies**?
- Do applications/ETL/exports use **explicit field projections** rather than uncontrolled `SELECT *`?
- Do IAM/SQL roles grant privileges by **action, field, row, tenant, purpose, and recipient**?
- Do I distinguish **column-level `SELECT` privileges, views, RLS, dynamic masking, and encryption**?
- Do I know that **RLS does not mask columns** and **column `GRANT` does not filter rows by tenant**?
- Does RLS tenant context come from **trusted authentication**, not HTTP headers or self-declared session settings?
- Do connection pools handle **reset/context binding** to prevent cross-request tenant leakage?
- Have I accounted for **DB owner, `BYPASSRLS`, `SECURITY DEFINER`, and admin/backup paths** as separate privilege boundaries?
- Does a masked view leave no **raw table `SELECT`** path for unauthorized consumers?
- Do I understand that **encryption does not reduce classification**, especially when key/decrypt grants remain active?
- Do tokenization/hashing/aggregation undergo **linkability/inference assessment** rather than being treated as automatically anonymous?
- Is schema classification propagated to **CDC, event buses, DLQs, warehouses, SaaS, and BI query exports**?
- Do raw CDC topics and underlying lake files have **access/retention controls** independent of SQL views?
- If a new field lacks a label, is **unapproved egress blocked or restricted** instead of failing open?
- Are data categories/labels re-evaluated when **free-text findings, schema drift, or join outputs change**?
- Do I distinguish **artifact classification and restore-point classification** for full/incremental backups?
- Do backups, WAL/PITR, read replicas, snapshots, and QA clones have **labels/copy lineage/owners/retention**?
- Does legitimately corrected/deleted data have a **reconciliation ledger upon restore**?
- Is retention based on **record class, purpose, trigger, valid hold, and recovery dependencies**, not labels alone?
- Do copies in logs, exports, SaaS, or tests have **scoped disposition evidence**?
- Do DBs/ORMs/APMs avoid emitting **raw SQL binds, PII, or secrets** into routine telemetry?
- Does under-classification have a runbook to **contain, discover copies, reclassify, remediate, and verify**?
- Are exceptions scoped by **principal/action/resource/purpose/time**, without downgrading general labels to open access?
- Have I tested **unauthorized columns, cross-tenant rows, direct raw table access, `SELECT *`, unknown JSON, CDC drift, and restore safety**?
- Do tests use **synthetic records/secret canaries** and check error/collector/log paths?
- Do metrics track **coverage, stale decisions, label drift, runtime grants, exports, unknown consumers, and copy retention**, not just total tag counts?
- Do I understand that **a manifest/policy YAML is only a design** and requires verifying effective privileges under real identities and versions?
- Can I explain **who decides, who enforces, who reviews, and what evidence proves** proper classification at each data scope?

### Four artifacts to maintain during implementation

1. **Versioned data contract & classification manifest:** source, schema version, field/JSON paths, category, label, purpose, record class, and owner.
2. **Consumer/lineage inventory:** views, APIs, stored procedures, CDC, exports, SaaS, backups, and derived copies.
3. **Policy & runtime evidence:** SQL privileges/RLS/views/masking, safe defaults, migration gates, negative tests, and drift monitoring.
4. **Lifecycle & exception register:** retention/hold/correction/deletion, restore reconciliation, vendor copies, approvals, and audits.

Without the **first artifact**, labels tend to be assigned by name and miss fields. Without the **second artifact**, you do not know where new fields have spread. Without the **third artifact**, labels may go unenforced. Without the **fourth artifact**, data may be kept too long, deleted improperly, or resurrected after a restore.

**Expected learning outcome:** learners can **design Schema classification** for relational databases and document stores; define taxonomies by category/sensitivity alongside purposes and record classes; inventory tables/columns/JSON paths and data lineage; distinguish metadata from actual content and scan coverage; handle schema migrations, renames, views/joins, and CDC drift; map classification to SQL `GRANT`, RLS, views, masking, encryption, and tenant rights; protect backups, logs, exports, SaaS, and QA copies; and build **JSON manifests, YAML policies, SQL catalogs, migration gates, test matrices, monitoring, and practical scenarios** so data is collected, read, shared, backed up, corrected, and deleted within **the right scope, for the right recipients, for the right purposes, and within verifiable timeframes**.
