# Column classification

## 1. Opening scenario: `email` column marked sensitive yet still exported

A learning platform has a PostgreSQL table `learner_profile` with `learner_id`, `full_name`, `email`, `birth_date`, `learning_region`, `status`, and `created_at`. The `assessment_result` table holds `learner_id`, `course_id`, `score`, `attempt_no`, and `grader_comment`. The data team marks `email` and `birth_date` as PII in a spreadsheet, then creates a view for a partner to report course completion rates.

Problems occur when:

- The view uses `SELECT p.*`, thus returning `email` as well even though the partner only needs group-level figures.
- `grader_comment` contains real names, health information, and family circumstances, yet was never classified because the column name lacks the word "PII".
- The copy in the warehouse renames `email` to `contact_key`, causing column-name-based rules to miss it.
- An `email_hash` column assumed to be anonymous allows linking records across two exports.
- Diagnostic query logs record literals and parameters containing learner information.
- When `identity_document_ref` is added, the migration does not update the catalog and the API returns the new field via entity serialization.

The flaw is not the lack of a spreadsheet. **There is no mechanism linking column-level classification, purpose-bound handling policies, actual access paths, and the data lifecycle.**

**Column classification** is the process of identifying, labeling, and governing the sensitivity/permitted-use properties of each column or data field in a database across schema versions and derived copies. Labels must support enforcement: who may read/export, in what context and for what purpose; and how masking, minimization, retention, deletion, or monitoring should apply. Column classification **does not mean** the database automatically protects values as soon as metadata is recorded.

This lesson belongs to the **Database** chapter, serving the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module aims to design data classification and minimization policies from inventory and labeling through purpose control, sharing scope, masking, collection limits, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle. Therefore, the focus of this lesson is **connecting classification to database operations and consumers**, rather than merely listing label tiers.

### Learning objectives

After this lesson, learners can:

1. Determine classification scope at **database/schema/table/column/JSON path/view/derived field** levels and its relationship to row, record, and asset classification.
2. Distinguish direct identifiers, quasi-identifiers, sensitive attributes, secrets, business-confidential data, and public metadata.
3. Design a classification taxonomy, purpose tags, data owners, policy versions, retention, and allowed-use metadata.
4. Combine **automated discovery with domain/manual review**, handling false positives, false negatives, and unclassified metadata.
5. Build a data catalog tied to schema identity and lineage; assess propagation to views, SQL transformations, warehouses, logs, and AI features.
6. Understand the limitations of `information_schema`, `pg_catalog`, `COMMENT ON COLUMN`, PostgreSQL roles/`GRANT`, Row-Level Security, and views.
7. Design query projections, role-specific DTOs, masking/tokenization, least privilege, tenant/purpose authorization, and policy enforcement.
8. Write SQL, YAML, Java/Spring Boot examples, migration checks, CI guardrails, and verification queries.
9. Control schema changes, column renames/drops/additions, data retention/deletion, backups, and test environments.
10. Evaluate case studies, build positive/negative tests, run incident response, and execute implementation checklists.

## 2. Distinguishing column classification from other protection layers

### 2.1. Classification is a decision about data properties

| Term | Question answered | Does not automatically perform |
| --- | --- | --- |
| **Column classification** | What kind of information does this field hold or allow inferring, and how sensitive is it? | Does not restrict read access. |
| **Data inventory** | Where is the data, who owns it, and which systems does it traverse? | Does not verify values of every record. |
| **Purpose mapping** | For what purpose is the field processed? | Does not check user permissions. |
| **Authorization** | Which actions may an actor take on this field/asset in what scope? | Does not make data anonymous. |
| **Masking/redaction** | How much detail is returned or stored for a consumer? | Does not equate to deleting the original. |
| **Encryption** | Protects bytes from actors lacking the key? | Does not make data non-sensitive. |
| **Retention/deletion** | How long to keep or when to dispose of original and copies? | Does not determine who is currently reading. |
| **Audit/DLP** | Detects, records, or blocks improper use/sharing? | Does not guarantee every query is safe. |

A column labeled `RESTRICTED` while a service account still has table-wide `SELECT` represents **metadata not yet enforced as a control**. Conversely, a database view that omits `email` while a new unclassified `free_text` column remains exposed can still cause a leak.

### 2.2. Granularity

```mermaid
flowchart TD
    D["Database / data product"]
    S["Schema"]
    T["Table / view"]
    C["Column / computed field"]
    P["Nested path / JSON key"]
    R["Row / subject instance"]
    V["Cell value / content"]
    D --> S --> T --> C --> P
    T --> R --> V
    C --> V
```

Column-level and row-level are two distinct dimensions: `assessment_score` may be `CONFIDENTIAL` for all rows, yet an instructor may only read rows belonging to assigned courses. **Column labels do not replace row-level authorization**, and RLS does not replace column-level field minimization.

### 2.3. Labels depend on context

`course_id` is usually not a direct identifier, but a course taken by a single learner, combined with a certificate date, can become a strong quasi-identifier. `created_at` looks like technical info yet can describe behavior, login history, or investigation records. Therefore, classification must:

- Evaluate business meaning, source, scope, and recipients.
- Examine column combinations, not just individual names.
- Examine actual values and indirect identifiers.
- Preserve metadata about **uncertainty/unknown**.

### 2.4. Sensitivity label differs from allowed purpose

A `learner_email` column may be labeled `CONFIDENTIAL` with primary purpose `ACCOUNT_NOTIFICATION`; that **does not permit** using the email for advertising, AI training, or partner export simply because the label level matches. Model this as:

```text
sensitivity + data category + purpose + actor + resource scope
+ operation + audience + retention/hold + policy version
    -> decision
```

### 2.5. Avoid conflating "column has no PII" with "safe to make public"

A product price column, profit margin, secret rotation timestamp, or risk score may contain no direct personal identifier yet still be `INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`. Classification should cover **business confidentiality, security secrets, provenance, and inferred attributes**.

### 2.6. Metadata must be governed

A `PII` comment can become stale. Each decision needs an owner, version, reviewer, effective time, evidence, and rule. Labels without accountable owners and drift controls gradually become decorative.

## 3. Data categories to consider in column classification

### 3.1. Example table for a learning platform

| Table.column | Role | Classification direction | Why |
| --- | --- | --- | --- |
| `learner_profile.full_name` | Direct identifier | `CONFIDENTIAL`/`PII` | Identifies an individual. |
| `learner_profile.email` | Direct identifier | `CONFIDENTIAL`/`PII_CONTACT` | Contact and linkable. |
| `learner_profile.birth_date` | Quasi/direct by context | `CONFIDENTIAL`/`DEMOGRAPHIC` | Can identify via combinations. |
| `learner_profile.region` | Quasi-identifier | `INTERNAL` or `CONFIDENTIAL` by granularity | Small regions ease re-identification. |
| `learner_profile.learner_ref` | Stable reference | `CONFIDENTIAL`/`LINKABLE_ID` | Internal ID still links a person. |
| `assessment_result.score` | Academic outcome | `CONFIDENTIAL`/`ACADEMIC` | Has personal impact. |
| `assessment_result.grader_comment` | Mixed free text | `RESTRICTED`/`UNSTRUCTURED_PENDING_REVIEW` | May contain very sensitive PII. |
| `verification_document.object_ref` | Identity document | `RESTRICTED`/`IDENTITY_ASSET_REF` | Reference can open sensitive content. |
| `auth_session.refresh_token` | Credential | `RESTRICTED`/`SECRET` | Must not be logged/exported. |
| `support_ticket.description` | Text/complaint | `RESTRICTED`/`CASE_CONTENT` | May contain personal details. |
| `course_catalog.public_title` | Approved public content | `PUBLIC_APPROVED` | Does not automatically make all table metadata public. |
| `reporting.aggregate_count` | Statistical output | `REVIEW_REQUIRED` | Small groups may disclose individuals. |
| `model_features.dropout_risk` | Derived prediction | `CONFIDENTIAL`/`INFERRED_ATTRIBUTE` | Sensitive even without email. |

The labels here are **illustrative examples**; they are not a legally binding sensitivity system for all organizations. Build policies according to data owners, domain, purpose, regulations, and threat model.

### 3.2. Direct identifiers

Names, emails, phone numbers, national IDs, personal accounts, ID document photos, certain device identifiers, and raw biometric identifiers can identify/locate a subject. Engineering practices:

- Exclude from projections when the purpose does not require them.
- Restrict rights with field-level policies.
- Encrypt/mask/reduce detail where appropriate.
- Do not write to query logs/traces.
- Do not copy into BI/tests/LLM prompts unless approved.

### 3.3. Quasi-identifiers

Birth date, region, study hours, rare courses, location, access habits, and state combinations can all contribute to identification. A `last_activity_at` column may look harmless alone yet combined with login sequences forms a behavioral fingerprint. Assess **granularity and linkability**.

### 3.4. Sensitive attributes

Exam scores, disciplinary evaluations, leave reasons, health/support notes, predictions, and incident notes can cause harm if leaked. Do not assign a low label solely because they contain no name; once joined with `learner_ref`, they immediately attach to a person.

### 3.5. Secrets and auth material

Password hashes, refresh tokens, recovery codes, API keys, private keys, and signing secrets must be treated under the secrets category. **Do not** treat password hashes as "anonymous" information; password hashes remain highly sensitive and carry offline cracking risk. By default, keep these fields out of analytics or logs.

### 3.6. Free text and semi-structured columns

`TEXT`, `JSONB`, XML, comments, metadata, exception payloads, and event bodies are places where sensitive data can hide inside a generic schema. A `metadata` field should not default to `PUBLIC`. Path-level schemas or conservatively classifying the whole column at the highest sensitivity it could hold may be required.

### 3.7. Derived/computed columns

`email_sha256`, `profile_embedding`, `age_band`, `risk_score`, and `masked_phone` can still be linkable or sensitive. Classification must assess **transformation semantics, reversibility, mapping keys, inputs, and recipients**, not simply "hash function = public".

### 3.8. Non-PII business-confidential data

`discount_strategy`, `partner_contract_rate`, or `internal_fraud_threshold` can be `CONFIDENTIAL` despite having no personal connection. Avoid classifiers that only hunt for emails/phones and downgrade all remaining columns to `PUBLIC`.

## 4. Designing taxonomy and classification rules

### 4.1. Two-dimensional classification

Separate:

- **Sensitivity level:** `PUBLIC_APPROVED`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN`.
- **Data category tags:** `PII_DIRECT`, `PII_QUASI`, `ACADEMIC_RECORD`, `AUTH_SECRET`, `SUPPORT_TEXT`, `FINANCIAL`, `MODEL_INFERENCE`, `BUSINESS_CONFIDENTIAL`, `RETENTION_CONTROLLED`, etc.

One column can carry multiple category tags; sensitivity reflects overall protection needs. A column tagged `PII_QUASI` may be `CONFIDENTIAL` in one dataset yet very risky in a combined release.

### 4.2. Example tier rules

| Level | General meaning | Typical permissions |
| --- | --- | --- |
| `PUBLIC_APPROVED` | Approved by owner/policy for publication at exact version | Public read for approved artifact. |
| `INTERNAL` | Operational info not public by default | Internal scoped users. |
| `CONFIDENTIAL` | Personal or business data with impact risk | Need-to-know, purpose-bound, restricted exports. |
| `RESTRICTED` | Secrets/identity docs/very sensitive data, high impact | Strict service identity, additional approval, no routine export. |
| `UNKNOWN` | Insufficient info about content/permissions | Conservative handling, `REVIEW_REQUIRED`. |

Do not assume every legal jurisdiction uses the same names/definitions. Organizational policy must define clear rules per tier, and `PUBLIC_APPROVED` should bind to **data product/version/audience**, rather than automatically opening an entire table.

### 4.3. Non-monotonicity: "hashing doesn't automatically downgrade"

A transformation can reduce risk; however, there is no automatic inference `RESTRICTED -> PUBLIC` merely because a column is renamed or a SQL function is applied. Rules should preserve conservative inheritance until reviewed by **privacy + purpose + recipient review** with evidence.

### 4.4. `Unknown` protects review operations

Setting `UNKNOWN` does not mean everything must halt forever. Have an owner workflow, triage, deadlines, temporary access/export restrictions, scanner/human review, and reclassification. Never treat `NULL` classification as implying `PUBLIC` in the policy engine.

### 4.5. Classification reason

A decision should record coded reasons:

```yaml
classification_decision:
  asset_ref: learning-db.learner_profile.email
  schema_version_ref: db-schema-v12
  classification: CONFIDENTIAL
  categories:
    - PII_DIRECT
    - CONTACT
  purpose_refs:
    - ACCOUNT_NOTIFICATIONS
  reason_codes:
    - DIRECT_PERSON_IDENTIFIER
    - SOURCE_DOMAIN_VERIFIED
  owner_ref: learner-data-owner
  review_state: APPROVED
  policy_version_ref: column-classification-v3
```

The YAML is a data catalog example, not runnable PostgreSQL configuration. The name `learning-db.learner_profile.email` is only an illustrative locator; production should maintain **stable identities** and resolution across schema renames.

### 4.6. Default deny or fail-safe in context

For exports/anonymous sharing, `UNKNOWN` columns must generally be blocked or require review. For transactional systems serving learners, policy may allow properly authorized internal operations while restricting public egress. Design failure policies around risk and service continuity rather than silently letting unknown fields leak out.

### 4.7. Classification and legal basis

A `CONFIDENTIAL` label does not by itself prove legal basis, privacy notice, data retention, or consent. These must be separately governed metadata/decisions. An actor authorized to view a column is also not automatically permitted to use it for every purpose.

### 4.8. Precedence and conflict resolution

If a scanner marks `INTERNAL` while an owner identifies `PII_RESTRICTED`, do not let the scanner simply overwrite it. A conflict model needs precedence/owner/reviewer and evidence. While unresolved, handle conservatively with `REVIEW_REQUIRED` status.

## 5. Prerequisite: database inventory and scope

### 5.1. Inventory goes beyond tables

List:

- Primary relational databases, schemas, tables, partitions, views, materialized views.
- Generated columns, computed projections, stored procedures/functions.
- `JSONB`/XML paths, arrays, blobs/object references, full-text indexes.
- Read replicas, CDC topics, warehouse copies, BI semantic models.
- Database logs, snapshots, backups, test clones, data exports.
- ORM entity fields and DTO/API response paths.
- Feature stores, vector indexes, and AI datasets using DB data.

Column classification on a production table does not automatically transfer to copies. **Source-to-target lineage and inventory owners** are required.

### 5.2. Data asset keys

A key like `database.schema.table.column` is human-readable yet fragile across renames/moves. Better to maintain an internal canonical `assetRef`/`columnRef`, schema object identity/version, and rename mapping history. Do not rely on `ordinal_position` alone as a durable ID across migrations.

### 5.3. Staff scope, service identities, and environments

A table can exist in prod, staging, dev, and temporary restores. Classification should pair with **content sensitivity** and environment/copy metadata: a staging copy taken from production does not become synthetic or `INTERNAL` just because it runs on dev.

### 5.4. Columns outside standard table schemas

Query:

```sql
SELECT learner_ref,
       score / NULLIF(max_score, 0) AS normalized_score
FROM assessment_result;
```

`normalized_score` is not a physical column yet remains a per-person academic outcome. Do not ignore it simply because `information_schema.columns` does not return computed query aliases; catalogs need data product lineage/output schemas.

### 5.5. Assets hidden by permissions

`information_schema` generally displays objects according to the querying actor's privileges. An under-privileged scanner may see fewer columns and falsely conclude "inventory complete". Inventory services need approved privileges for sufficient coverage, alongside evidence of connections/schemas scanned and areas marked **`UNOBSERVABLE`**, without granting superuser to every workload.

### 5.6. Databases can hold multiple tenants

`tenant_id`/`tenant_ref` is context for data control; column classification alone does not solve tenant isolation. Read roles, DB grants, RLS, or application authorization must be evaluated independently, including cross-tenant tests.

### 5.7. Metadata drift

A v12 data catalog may not know migration v13 added `guardian_phone`. Schema changes must be detected, inventories compared, labels required pre-release, and coverage/unknown gaps surfaced. Do not rely on a single manual inventory exercise.

## 6. Preliminary classification by name, type, and content

### 6.1. Three signals

| Signal | Example | Inference risk |
| --- | --- | --- |
| Column name | `email`, `national_id`, `api_key` | `contact_hash` or `payload` are unclear. |
| Type/schema | `DATE`, `TEXT`, `JSONB`, `BYTEA` | Type does not express business meaning. |
| Value profiling | Email pattern, checksum, ID formats | False positives, rare identifiers, privacy exposure during scan. |

Name/type aid discovery; **content and domain review** determine well-founded classification. Do not rely solely on regex to detect all PII or turn scanner confidence into an approved label.

### 6.2. Sample profiling must be authorized

To detect PII in `support_notes`, a scanner may need to read records. Requirements:

- Owner approves the purpose.
- Restricted execution boundary and scoped credentials.
- No raw matches emitted to logs/dashboards.
- Appropriate sampling limits with coverage statistics.
- Handling for unreadable formats.
- Assessment of performance/operational impact and sample retention.

### 6.3. Sampling bias

Scanning the first 1,000 rows may miss recent rows, small tenants, or rare values. A "0 matches" result only means the detector found nothing in the scanned scope, not that the column is clean. Record sampling strategy, detector limitations, and false-negative risks.

### 6.4. Avoid storing PII samples in the catalog

Catalogs typically need tags, metrics/counts, schema references, and reviewer notes; **they do not need to store 100 raw sample emails**. When a reviewer must view real values to classify, use a short-lived protected workflow, audit the viewer, and avoid sending via unapproved email/chat.

### 6.5. Confidence differs from authority

A classifier may return:

```json
{
  "columnRef": "COL-TEST-017",
  "suggestedCategories": ["PII_DIRECT", "CONTACT"],
  "confidence": 0.91,
  "scanCoverage": "SAMPLED",
  "reviewState": "PENDING_DATA_OWNER",
  "confirmedClassification": null
}
```

`confidence=0.91` is synthetic detector output, not a legal probability that the data has a 9% chance of being non-sensitive, and does not permit automatic publication.

### 6.6. Manual review is not arbitrary override

Reviewers need business definitions, actual data sources, authorized sample scopes, intended purposes, release recipients, transformations, and risk. Record reason/owner/time/version and escalate when experts disagree. Never assign `public` simply because a table lacks direct PII.

## 7. Designing a metadata catalog for column classification

### 7.1. Minimal catalog

A record may include:

| Metadata | Role |
| --- | --- |
| `columnRef` | Stable identity of the field in the catalog |
| `locator` | Engine, connection, database, schema, relation, column/path |
| `schemaVersion` | Schema version for which the review is effective |
| `type/nullable` | Type and constraints to understand the field |
| `businessDescription` | Meaning and data units |
| `classification` | Sensitivity level / `UNKNOWN` |
| `categoryTags` | PII, secret, academic, derived, business |
| `dataOwner/steward` | Decision-maker and operator |
| `purposeRefs` | Reviewed purposes of use |
| `allowedUsePolicyRef` | Authorization/export constraints |
| `maskingPolicyRef` | Presentation/transformation rules for authorized users |
| `retentionPolicyRef` | Lifecycle/hold/exceptions |
| `lineageRefs` | Sources and related output fields |
| `method/confidence/coverage` | Automated/manual classification evidence |
| `reviewState/approvedBy` | Authority, status, and review deadline |
| `effectiveAt/nextReview` | Time validity of the decision |

Do not store full sample data or passwords in the catalog to substantiate metadata.

### 7.2. Illustrative YAML record

```yaml
column_classification_record:
  column_ref: COL-LEARNER-EMAIL-001
  locator:
    engine: postgres
    database_ref: learning-primary
    schema: learning
    relation: learner_profile
    column: email
  schema_version_ref: db-schema-v17
  data_type: varchar
  classification: CONFIDENTIAL
  categories:
    - PII_DIRECT
    - CONTACT
  owner_ref: learner-data-owner
  steward_ref: learner-schema-steward
  permitted_purposes:
    - ACCOUNT_NOTIFICATION
  masking_policy_ref: email-masked-support-view-v2
  export_policy_ref: deny-raw-contact-to-partners
  retention_policy_ref: account-contact-retention-v3
  lineage_source_refs:
    - approved-registration-form
  review:
    state: APPROVED
    method: MANUAL_PLUS_RULE_SCAN
    evidence_ref: COL-REVIEW-TEST-017
    policy_version_ref: column-classification-v4
```

This is an educational schema and **has no technical effect if enforcement engines do not consume it**. Asset identities, schema migrations, authorized editors, and valid policy refs must be bound together.

### 7.3. Nested path data

A `profile_metadata JSONB` column may contain:

```json
{
  "notification": {
    "contactEmail": "synthetic@example.test"
  },
  "account": {
    "preferredTheme": "dark"
  },
  "verification": {
    "documentRef": "DOCUMENT-OPAQUE-TEST"
  }
}
```

Metadata can classify:

```yaml
nested_paths:
  - path: "$.notification.contactEmail"
    classification: CONFIDENTIAL
    categories: [PII_DIRECT]
  - path: "$.account.preferredTheme"
    classification: INTERNAL
  - path: "$.verification.documentRef"
    classification: RESTRICTED
    categories: [IDENTITY_ASSET_REFERENCE]
unknown_path_behavior: RESTRICTED_PENDING_REVIEW
whole_column_fallback_classification: RESTRICTED
```

Path notation is illustrative, not mandatory syntax for PostgreSQL JSON operators. Because new keys can appear outside the schema, enforce the whole column conservatively or inspect paths before output; do not let JSON "unknown keys" leak out.

### 7.4. Versioning and effective classification

A file/table may be approved as `INTERNAL` at v2 while schema v3 introduces `guardian_phone`. Classification must bind to the schema/data product version and update upon schema drift. Do not automatically reuse old approvals for new structures.

### 7.5. Linking to data contracts

The catalog describes fields; the contract specifies which fields **are permitted for export** to APIs/reports/partners. Maintain mapping:

```text
source columnRef
   -> transformation + version
   -> output fieldRef
   -> output category/classification
   -> purpose/audience-specific field allowlist
   -> runtime enforcement and verification
```

### 7.6. The catalog is a sensitive control plane

Asset names, DB paths, categories, key references, and mapping info can expose infrastructure structure or inventories of sensitive data. Protect read/edit roles, audit changes, maintain integrity/reviews, and do not make the full catalog public.

### 7.7. Conflicts and exceptions

When automated scan = `INTERNAL` and human review = `CONFIDENTIAL`, record proposed/approved values and the resolution instead of silently overwriting. Fields requested for downgrade require reason, owner, authority, expiry/re-review, and clear effective scope across sources/outputs.

## 8. PostgreSQL: introspection and practical metadata

### 8.1. Viewing accessible columns via `information_schema`

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_catalog = current_database()
  AND table_schema = 'learning'
ORDER BY table_schema, table_name, ordinal_position;
```

This is an illustrative query requiring appropriate catalog access. `information_schema` is a standardized interface yet does not expose all PostgreSQL-specific metadata, and can be **restricted by privileges**. Do not infer "column not visible" means "column does not exist".

### 8.2. PostgreSQL-specific catalog

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS pg_type,
    a.attnotnull AS is_not_null,
    pg_catalog.col_description(c.oid, a.attnum)
        AS column_comment,
    c.relkind AS relation_kind
FROM pg_catalog.pg_attribute AS a
JOIN pg_catalog.pg_class AS c
  ON c.oid = a.attrelid
JOIN pg_catalog.pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE a.attnum > 0
  AND NOT a.attisdropped
  AND n.nspname = 'learning'
  AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
ORDER BY n.nspname, c.relname, a.attnum;
```

`relkind` indicates the relation kind, such as ordinary table/partitioned table/view/materialized view/foreign table depending on version; this is an introspection example. **Reading the catalog is not equivalent to reading content** and does not automatically classify column meaning.

### 8.3. Using SQL `COMMENT` as a marker

```sql
COMMENT ON COLUMN learning.learner_profile.email
IS 'classification=CONFIDENTIAL; category=PII_DIRECT; catalogRef=COL-LEARNER-EMAIL-001';
```

Advantages: metadata travels alongside schema dumps/migrations in some workflows and is easy to view. Important limitations:

- PostgreSQL **does not automatically enforce `SELECT` masking/`GRANT`** from comment strings.
- Comments easily become stale or get altered by privileged schema owners.
- Does not fully describe purpose, policy, nested JSON/derived outputs, or approval history.
- Database catalog metadata may be broadly visible depending on privileges.
- Migrations dropping/recreating columns can lose comments.

Use `COMMENT` as a **reference pointer to the catalog/control plane**, not the sole policy source of truth when systems require complex governance.

### 8.4. Column privileges

```sql
-- Example fictional role/schema names.
REVOKE SELECT ON TABLE learning.learner_profile
  FROM analytics_reader;

GRANT SELECT (learner_ref, status, created_at)
ON TABLE learning.learner_profile
TO analytics_reader;
```

PostgreSQL supports column-level `SELECT` grants, but you must check **other privileges/role inheritance/ownership**: a remaining table-level `SELECT` grant can allow broader reads; roles may belong to other roles; superusers/table owners are not constrained like regular users. Design privileges and test directly under the right role rather than only inspecting `GRANT` statements.

### 8.5. Checking privileges via PostgreSQL functions

```sql
SELECT
    has_table_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'SELECT'
    ) AS table_select_priv,
    has_column_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'email',
        'SELECT'
    ) AS email_select_priv,
    has_column_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'status',
        'SELECT'
    ) AS status_select_priv;
```

`has_table_privilege` does not replace `has_column_privilege`; results reflect current role/database state and are not a certification of the entire policy because owner/security-definer/view paths or other service credentials may still exist. Test queries directly with valid login/`SET ROLE`.

### 8.6. `information_schema.column_privileges`

```sql
SELECT table_schema, table_name, column_name,
       grantee, privilege_type
FROM information_schema.column_privileges
WHERE table_schema = 'learning'
  AND table_name = 'learner_profile';
```

Results are affected by caller privileges/visibility, grant inheritance, and database semantics. Do not treat a short list as the entire privilege graph; check role memberships and object owners during reviews.

### 8.7. PostgreSQL has no built-in comment-based classification policy engine

Do not assume that:

```sql
COMMENT ON COLUMN learning.learner_profile.email
IS 'PII';
```

will make `SELECT email` return masked values. Enforcement must be designed separately through privileges, views, application/policy layers, extensions, or evaluated security products. Never claim "PostgreSQL automatically performs data masking" without a specific mechanism.

### 8.8. SQL identifiers and migration safety

DDL column/table names must be handled as identifiers, not constructed from untrusted user-supplied input. Catalog introspection/migrations should use expected schema names and parameterized values where supported. PostgreSQL `COMMENT` stores strings as metadata, not as a policy parser engine; avoid embedding raw PII in comments.

## 9. SQL comments, native tags, and metadata sidecars

### 9.1. Three strategies

| Strategy | Pros | Limitations |
| --- | --- | --- |
| Column `COMMENT` | Close to schema, reviewed alongside migrations | Unstructured, easily stale, does not enforce |
| External catalog | Rich tags/ownership/lineage/reviews/retention | Must stay synchronized with DB versions |
| Sidecar classification table | Joinable with schema discovery and policy engine | Requires edit permissions, lifecycle, migrations |

No option guarantees security by itself. A design can use `COMMENT` as a pointer with an external catalog as authority.

### 9.2. Educational sidecar SQL schema

```sql
CREATE TABLE governance_column_classification (
    column_ref          VARCHAR(160) PRIMARY KEY,
    database_ref        VARCHAR(160) NOT NULL,
    schema_name         VARCHAR(160) NOT NULL,
    relation_name       VARCHAR(160) NOT NULL,
    column_name         VARCHAR(160) NOT NULL,
    schema_version_ref  VARCHAR(120) NOT NULL,
    classification      VARCHAR(40) NOT NULL,
    category_codes      TEXT[] NOT NULL,
    owner_ref           VARCHAR(160) NOT NULL,
    purpose_policy_ref  VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160),
    review_state        VARCHAR(40) NOT NULL,
    decision_ref        VARCHAR(160),
    updated_at          TIMESTAMPTZ NOT NULL
);
```

The table is only an example. In practice, you need:

- Unique constraint on canonical locator + schema version.
- Check constraints/foreign keys against the taxonomy and valid policy refs.
- Decision history storage instead of unaudited update-in-place.
- Writer/reviewer permissions adhering to SoD and tenancy.
- Schema drift/rename/drop tombstones.
- Backup/restore/reconciliation for the catalog itself.

### 9.3. Sidecar metadata is not RLS

Metadata saying `email=RESTRICTED` while a database role still holds table-level `SELECT` allows reading full emails. Enforcement must be **derived, implemented, and verified** against real identities/DB roles/views/DTOs. Showing a red badge on a dashboard is not enough.

### 9.4. Migration adding a column

```sql
ALTER TABLE learning.learner_profile
ADD COLUMN guardian_phone VARCHAR(40);

COMMENT ON COLUMN learning.learner_profile.guardian_phone
IS 'classification=CONFIDENTIAL; category=PII_CONTACT; catalogRef=COL-GUARDIAN-PHONE-v1';
```

This illustrative snippet lacks governance review/approval. CI must require a catalog record, purpose/retention decision, and inspection of all API/entity projections, views, backfills, and jobs. Do not treat a comment string as complete compliance.

### 9.5. Metadata policy drift

Periodically reconcile:

```text
physicalColumnsFromTrustedDatabase
    minus approvedCatalogColumns
    -> UNCLASSIFIED_SCHEMA_DRIFT

approvedCatalogColumns
    minus physicalColumnsFromTrustedDatabase
    -> STALE_OR_RENAMED_RECORD
```

Each diff needs a resolver handling schema renames/views/generated fields/permissions; do not auto-delete metadata carrying audit evidence merely because an under-privileged scan could not see a column.

### 9.6. Auditing classification changes

Every label downgrade, added purpose, export policy change, or catalog record deletion needs actor, reason, reviewer, policy version, effective time, and event outcome; do not log raw column values. If an actor can change classification and then export data without review, metadata becomes a policy bypass.

## 10. JSONB, arrays, and schema-less fields

### 10.1. Risk of `metadata JSONB`

Example column:

```json
{
  "profile": {"email": "synthetic@example.test"},
  "customFields": {
    "learningPreference": "evening",
    "identityDocument": "opaque-object-ref"
  }
}
```

Classifying `profile_metadata` = `INTERNAL` simply because the column name lacks "email" is wrong. Path-level classification improves accuracy, yet must account for **unexpected keys/schema drift**, free-text values, and nested arrays.

### 10.2. PostgreSQL JSON projection

```sql
-- Example reading one path; still requires role/purpose authorization.
SELECT
    profile_metadata #>> '{customFields,learningPreference}'
        AS learning_preference
FROM learning.learner_profile
WHERE tenant_ref = :verified_tenant_ref;
```

The statement returns only one path in output; however, query execution still accesses the `JSONB` container in the DB, and a caller with direct access to the raw column can extract other paths. Evaluate DB privileges, views, row scope, and engine behavior.

### 10.3. Deny unknown paths

If an application accepts arbitrary JSON keys, the schema may grow without migrations. Policy can:

- Permit only defined/allowlisted keys.
- Classify the whole column at the highest possible level.
- Avoid echoing raw JSON into API responses/logs.
- Use versioned JSON Schema and validation.
- Raise a review event for new keys.

Do not tag wildcard path `*` as `PUBLIC` by default and hope scanners catch everything.

### 10.4. Arrays and composite types

A `guardian_contacts[]` array may carry multiple phones/emails, or an `assessment_feedback[]` array may hold free text. When classifying by column, nested contents require the same rigor; array length or count can also disclose personal relationships.

### 10.5. JSON path classification does not automatically create per-path DB permissions

PostgreSQL `GRANT` applies to columns rather than individual JSON keys. You can build role-specific views/projections or application DTOs returning a single path while keeping the raw `JSONB` column restricted. Do not claim "the DB has path labels so reading other paths is automatically prevented".

### 10.6. Schema-on-read in data lakes

Warehouse JSON/Parquet readers can synthesize columns from dynamic keys. New keys appear without catalog records: contract enforcement and schema evolution alerts are needed. Raw archives require labels based on the highest known possible sensitivity.

## 11. Derived data: inference, aggregation, and lineage

### 11.1. Examples of derived columns

| Source | Transformation | Output | Assessment |
| --- | --- | --- | --- |
| `email` | SHA-256 digest | `email_hash` | Still linkable / dictionary-attack risk. |
| `birth_date` | Extract year | `birth_year` | Quasi-identifier. |
| `score` | Divide by max score | `normalized_score` | Academic outcome. |
| `support_note` | Embedding model | `note_vector` | May retain linkability/sensitivity. |
| `login_at` rows | Time gaps summary | `activity_pattern` | Behavioral fingerprint. |
| `learner_ref` + `score` | Aggregate per cohort | `average_score` | Small-group disclosure risk. |
| `token` + mapping vault | Scoped token | `pseudonym` | Protected mapping/linkage. |
| `case_history` | ML classifier | `support_risk` | Derived sensitive prediction. |

There is no simple rule that output always equals `max(input labels)` or always drops one tier. **Conservative inheritance** is the starting point; lowering classification requires reviewing the transformation and publication context.

### 11.2. Tracking the lineage graph

```mermaid
flowchart LR
    E["learner_profile.email (CONFIDENTIAL)"]
    N["support_ticket.note (RESTRICTED)"]
    S["assessment_result.score (CONFIDENTIAL)"]
    H["email_hash (LINKABLE)"]
    V["note_embedding (RESTRICTED)"]
    A["cohort_average_score (REVIEW_REQUIRED)"]
    X["partner_export_v3 (PENDING_APPROVAL)"]
    E --> H --> X
    N --> V
    S --> A --> X
```

The example illustrates how **column-level lineage** helps recognize an export contains `email_hash`, which should not be treated as public. Lineage also helps locate downstream copies when retention, access, or labels change.

### 11.3. SQL transforms via CTE/view do not auto-downgrade labels

```sql
WITH normalized AS (
  SELECT learner_ref,
         score / NULLIF(max_score, 0) AS score_ratio
  FROM learning.assessment_result
)
SELECT learner_ref, score_ratio FROM normalized;
```

`score_ratio` remains tied to the learner and can be as sensitive as the raw score. CTEs are logical structures, not de-identification boundaries.

### 11.4. Aggregates and group size

`AVG(score)` for a single-person class is essentially an individual score. Across multiple filters/release versions, even large groups can be inferred via differencing. An output group metric must have its own classification and disclosure review, never auto-`Public`.

### 11.5. Tokenization and masking derived columns

`LEFT(email,1) || '***'` may still identify someone when combined with other fields; output must be treated as derived data, not an automatic PII removal mechanism. If an application masks before logging, the raw value may already exist in stack traces/intermediate logs earlier; source minimization is required.

### 11.6. Model predictions

AI outputs like `dropout_risk_score` or `suspected_fraud` can carry sensitive inferred attributes even without direct IDs. Classify based on **inferred content, user impact, attachment to identifiers**, and purpose; apply sharing/explainability policies.

### 11.7. Schema dataflows and model features

Feature stores contain IDs/vectors/timestamps/online caches and are often database copies. Data lineage should link source columns to feature definitions, training snapshots, deployed versions, and inference logs. Deleting only a source DB row does not guarantee features/models have been handled properly.

### 11.8. Inheritance rules may require manual overrides

Allow owners to downgrade an approved aggregate after assessment, provided the event records transformation version, person-count/disclosure check summary, audience, expiry, and reviewers. Never let an attacker run SQL `COUNT(*)` and automatically downgrade every output to `PUBLIC`.

## 12. Column classification and row/tenant controls

### 12.1. Two independent permission dimensions

For example, an instructor may view `score` of learners enrolled in assigned courses. Policy:

```text
column_permission:
  score -> INSTRUCTOR_GRADE_READ

row_scope:
  enrollment belongs to assigned course
  and verified tenant

purpose:
  grading / course feedback
```

The `CONFIDENTIAL` label informs field-permission requirements; **row scope** prevents reading other learners' scores.

### 12.2. PostgreSQL Row-Level Security

```sql
ALTER TABLE learning.assessment_result
ENABLE ROW LEVEL SECURITY;

CREATE POLICY result_tenant_scope
ON learning.assessment_result
FOR SELECT
TO instructor_reader
USING (
    tenant_ref = current_setting(
        'app.verified_tenant_ref', true
    )
);
```

This is a **partial illustration**, insufficient for production protection. `app.verified_tenant_ref` must be set from a trusted server context within the right transaction/session (never trust client-set values), while evaluating connection pool state leakage, `NULL` behavior, role membership, owner/bypass RLS, `FORCE ROW LEVEL SECURITY` where appropriate, course-assignment scope, and write policies.

A policy filtering only by tenant does not replace course assignment checks; if a service account holds broad rights, inspect actual query paths.

### 12.3. RLS does not hide columns

Even when an instructor sees only tenant A rows, `SELECT email` can still succeed if the role holds the column privilege or reads via a broad view. Separate:

- **RLS**: Row visibility.
- **Column grants/views/DTOs**: Field visibility.
- **Application policy**: Purpose, business relationship, and workflow.
- **Classification**: Metadata governing the above choices.

### 12.4. Owner/bypass and service identities

Connections using database owner/superuser roles generally are not constrained like low-privilege application roles. Test under the actual identity the server uses; do not write a policy and test it only under another role. PostgreSQL has role attributes and owner semantics specific to RLS; verify the exact configuration.

### 12.5. Session state and pooling

If `app.verified_tenant_ref` is set via session-level `SET` and the connection returns to a pool, subsequent requests may inherit stale context. Transaction-scoped `SET LOCAL` can be used within proper boundaries with guaranteed cleanup, yet ORMs, autocommit, proxies, and error paths must be accounted for. Never take a tenant header from the Internet and run `SET LOCAL` without authentication/authorization.

### 12.6. Cross-tenant tests

Test a tenant A user:

- Reads authorized A records.
- Cannot read B's scores/emails.
- Cannot export B via views/materialized views.
- Cannot receive cached B data for A.
- Cannot bypass via arbitrary JSON filters.
- No leakage in errors/logs.

For security-critical data, test both reads/writes, bulk operations, service accounts, and migration/admin paths.

### 12.7. Zero-row queries do not prove deletion

RLS can hide rows, so a verifier using a regular user role seeing `COUNT(*)=0` does not prove records were purged. Deletion verification requires a dedicated authorized principal/scope, backup/replica checks, and exact postconditions.

## 13. Query projection and the principle of reading only needed columns

### 13.1. `SELECT *` in sensitive endpoints

```sql
-- Anti-pattern for a partner reporting API:
SELECT * FROM learning.learner_profile;
```

If the table adds `guardian_phone` or `verification_metadata`, the query/ORM entity may pull out-of-purpose data into logs/serialization. Use explicit projections aligned with use case and contract.

### 13.2. Purpose-bound SQL projection

```sql
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
GROUP BY course_group, date_trunc('quarter', completed_at);
```

`learner_ref` may be needed inside restricted compute to deduplicate individuals, but must not enter output when the partner only needs counts. Check group size/differencing and denominator accuracy; do not claim `GROUP BY` is anonymization.

### 13.3. Dependency columns are still data processing

A query `WHERE email = :email` returning only `status` still uses `email` in the filter; bind values must not be written to query logs, and purpose/authorization are required to query it. Classification must evaluate **columns read for filtering/joining/grouping/sorting**, not solely the select list.

### 13.4. Logical projection vs. physical read

A result containing only `status` does not guarantee the database or file engine did not read pages holding `email`; storage layouts vary across row-oriented, column-oriented, indexes, and execution plans. Assess physical reads for high-risk ETL/copies, combining IAM and source-level data minimization.

### 13.5. `COUNT(*)` is not `SELECT *`

`COUNT(*)` counts rows rather than returning all columns like `SELECT *`, yet can still disclose small groups or membership. Do not use a mechanical heuristic banning every `*` character; understand query semantics and output risk.

### 13.6. Inspect actual generated SQL

ORM frameworks can eager-load entities, hydrate fields, or lazy-load afterward. Test generated SQL statements, response DTOs, serializers, metrics/logs, and exceptions. Do not conclude the database reduced physical reads solely because a controller returns three fields.

### 13.7. Projection does not replace policy

If an actor can call an arbitrary query API or dynamic field selections, building one minimal API DTO does not protect other paths. Enforce role/field-level controls and test all entry points: admin consoles, notebooks, BI, scheduled jobs, GraphQL, and direct DB access.

## 14. Column-level authorization and least privilege

### 14.1. Permissions by role and purpose

| Consumer | Needs to view | Does not need to view |
| --- | --- | --- |
| Learner portal | Verified profile of the learner themselves | Profiles of other learners |
| Instructor grading | Scores/feedback for assigned courses | ID numbers, credentials |
| Support agent | Masked contact, relevant support case | Platform-wide raw assessments |
| Notification worker | Minimal contact for approved notifications | Grade history, support notes |
| Partner reports | Approved aggregate outcomes | Per-person IDs/emails/scores |
| Data science training | Restricted approved feature inputs | Identity documents, auth secrets |
| Security incident reviewer | Case-specific evidence | Bulk student files outside the case |

A role name alone does not fully define permissions; actor/resource/tenant/purpose context and reviews of multi-task service accounts are needed.

### 14.2. PostgreSQL grants

```sql
-- Object/role names are illustrative only.
REVOKE ALL ON TABLE learning.learner_profile
FROM PUBLIC;

REVOKE ALL ON TABLE learning.learner_profile
FROM reporting_worker;

GRANT SELECT (learner_ref, status)
ON TABLE learning.learner_profile
TO reporting_worker;
```

Check role inheritance, table ownership, other privileges, views/functions, and related objects. `REVOKE ... FROM PUBLIC` does not remove privileges granted directly or through another role. Test real connections rather than assuming a migration statement proves policy compliance.

### 14.3. Column privilege does not grant proper row access

`reporting_worker` allowed to `SELECT` `status` across the whole table can still view row-level status across all tenants if RLS/application scope is absent. Column grants and row restrictions must work together.

### 14.4. Privileged escape hatches

Security-definer functions, owner-context views, owner roles, and cross-schema foreign data wrappers can open read paths contrary to intuition from direct grants. Review the access graph, function privileges, `search_path`, definer trust, parameter validation, and deployment configs.

### 14.5. Request-level purpose

An authenticated user with `ROLE_SUPPORT` is still not allowed by default to read every `email` under an "investigation" purpose. `caseRef`, assigned ticket, time-bounded access, approval, and audit may be required. Enforce ABAC/purpose in application/policy layers alongside DB guardrails.

### 14.6. Managing admin access

DBAs or break-glass services may need broad privileges for recovery/support. Minimize with just-in-time access, approvals, session audits, protected exports, encryption, SoD, and expiry, rather than handing shared superuser credentials to every service.

### 14.7. Field-level API authorization

GraphQL `fields` or REST `include=...` may let callers request fields directly. The server must map `field -> approved policy` and reject unauthorized fields rather than merely hiding them in the UI. When a GraphQL resolver loads a full entity, inspect data reads/logging and DataLoader caches.

### 14.8. Cross-tenant joins

A join `learner_profile p JOIN result r ON learner_ref` without a tenant join can mismatch records if IDs are not globally unique. Enforce business-key uniqueness/trusted joins, tenant scope on both tables, RLS, and ID-collision tests, not just label classification.

## 15. Views and controlled exposure

### 15.1. Dedicated view for support

```sql
CREATE VIEW learning.support_learner_summary AS
SELECT
    learner_ref,
    status,
    CASE
      WHEN email IS NULL THEN NULL
      WHEN position('@' IN email) > 1
      THEN left(email, 1) || '***' || substring(
               email FROM position('@' IN email)
           )
      ELSE '***'
    END AS masked_email
FROM learning.learner_profile;
```

This is **simple display masking**, not safe anonymization; outputting `first character + email domain` remains linkable, and the view does not restrict tenants/subjects on its own. Separate RLS/authz and testing are required; avoid treating `masked_email` as `PUBLIC`.

### 15.2. View vs. base-table access rights

One can grant `SELECT` on the view to a support role without granting base-table `SELECT`. However, review PostgreSQL owner vs. invoker semantics, `security_invoker` where available and version-specific, and RLS/permission behavior. A view creator with broad privileges can cause the view to read more than expected. Checking only that "the view has 3 columns" is insufficient.

### 15.3. `security_barrier` and `security_invoker` differ

PostgreSQL supports view options with version-dependent semantics. `security_barrier` helps mitigate certain planner/predicate-reordering risks for security views; it **does not create an authorization policy or hide columns**. `security_invoker` adjusts privilege checks to use the invoking user where supported. Consult documentation for the exact PostgreSQL version running and test directly.

### 15.4. Views risk inheritance bugs

`CREATE VIEW ... SELECT p.*` can accidentally materialize/expose current fields or cause drift on schema changes, depending on engine and view creation semantics. Avoid wildcards in security projections; declare explicit output fields and CI tests.

### 15.5. Materialized views are data copies

`CREATE MATERIALIZED VIEW` stores sensitive values physically, with its own permissions/indexes/backups/refresh lifecycle. A materialized view's classification and retention do not automatically update when the base source is deleted; review access, refresh, and cleanup.

### 15.6. SQL functions can return raw values

A function accepting `learner_ref` and returning `email` can bypass intended UI masking if broadly granted. Inventory callable functions, definer privileges, input authorization, query logging, and output data contracts.

### 15.7. Row filters in views

`WHERE tenant_ref = current_setting('app.verified_tenant_ref', true)` is suitable only when session context is set by a trusted server and cannot be forged directly by callers. Consider direct DB users, connection pooling, RLS owner bypass, and `NULL` semantics; do not choose a view filter as a security boundary if inputs are untrusted.

### 15.8. Positive/negative tests for views

- Support user views masked contact for assigned case.
- Support user cannot view raw email via base table.
- Instructor user cannot view support view if unneeded.
- Other tenant records do not leak.
- Unknown/new columns do not auto-appear.
- Error paths do not log full query values.
- Roles/owners/functions do not bypass.

## 16. Masking, redaction, and de-identification at the column level

### 16.1. Masking by purpose

| Purpose | Source column | Appropriate output | Residual risk |
| --- | --- | --- | --- |
| Display contact for support | `email` | Masked string for authorized users | Domain/initial can link. |
| Send notification | `email` | Full value to authorized notification service | Transfer/logs need protection. |
| Group learner reporting | `email` | Excluded from pipeline | Cohort counts can disclose. |
| Training test cases | `phone` | Fake synthetic value | Do not use production phones. |
| Activity sequence research | `learner_ref` | Restricted project-scoped token | Mapping/linkage remains. |

There is no single default mask suitable for every consumer. UI masking does not replace table-level privileges and does not stop raw data from entering service logs.

### 16.2. Dynamic masking

A dynamic masking mechanism can return masked values based on role/policy at query time, but semantics depend on the product/extension. Do not assume standard PostgreSQL automatically provides all dynamic data masking features driven by SQL comments. Verify the exact configured capability and bypass paths.

### 16.3. Tokenization

Replacing `email` with a token backed by a mapping vault can be appropriate when linking records without exposing direct IDs. However, tokens remain linkable, vaults/keys must be protected, and cross-purpose scope and retention require review; do not treat tokenized tables as `PUBLIC`.

### 16.4. Hash/HMAC

Unsalted email hashes are vulnerable to dictionary attacks; HMAC reduces digest computation without the key, yet stable outputs remain linkable. Classification must account for secret key custody, source/auxiliary data, release history, and audience.

### 16.5. Encryption

Column/application encryption protects values at rest/in transit depending on the threat model. A service with decrypt privileges can still output plaintext; key usage and output policies need review. Transparent DB encryption does not convert PII into non-sensitive data.

### 16.6. Aggregation/suppression

`AVG(score)` or `COUNT(DISTINCT learner_ref)` can be less identifying output, yet small groups, overlapping filters, and multiple releases can infer individuals. Downgrade classification only after disclosure review, not merely because of the function name.

### 16.7. PII detectors and masking must not fail silently

If a service cannot locate a classification or masking policy ref, apply a safe fallback (restrict/deny/review) and record a reason code; never return raw values due to a "policy service timeout".

### 16.8. Redaction can destroy utility

If an instructor needs real scores to grade, do not return randomized scores for "security". Enforce proper roles and purposes rather than corrupting business data. For external reporting, aggregation or controlled access is a different solution.

## 17. Java/Spring Boot: DTOs, repositories, and policy mapping

### 17.1. Entities are not public API contracts

A JPA entity containing `email`/`identityDocumentRef` can be serialized if a controller returns the entity directly or an auto-mapper copies all fields. Create purpose-built DTOs, review fields, and test serialization. Annotations like `@JsonIgnore` affect one serializer/path yet **do not replace data classification, DB authorization, or log protection**.

### 17.2. Approved DTO for reporting

```java
package com.example.learning.reporting;

import java.time.LocalDate;

public record CohortCompletionSummary(
        String courseGroup,
        LocalDate quarterStart,
        long completedPeople,
        long eligiblePeople
) {}
```

The DTO lacks `learnerRef` or `email`, yet small cohorts can still disclose membership/outcomes; verify against small-cell/aggregate release policies. `eligiblePeople` is a business-meaningful denominator, not automatically equal to row counts.

### 17.3. Spring Data JPA projection

```java
package com.example.learning.profile;

public interface LearnerStatusProjection {
    String getLearnerRef();
    String getStatus();
}
```

```java
package com.example.learning.profile;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface LearnerProfileRepository
        extends JpaRepository<LearnerProfileEntity, Long> {

    @Query("""
        select p.learnerRef as learnerRef,
               p.status as status
          from LearnerProfileEntity p
         where p.tenantRef = :tenant
           and p.status = :status
        """)
    List<LearnerStatusProjection> findStatusInScope(
            @Param("tenant") String verifiedTenant,
            @Param("status") String status);
}
```

Classes/entities and business fields are illustrative. Projections help avoid returning full entities, yet you must **test generated SQL, joins, role permissions, tenant scope, and caches**. `verifiedTenant` must originate from an authenticated server context; do not trust user-entered query parameters.

### 17.4. Avoid hard-coded `isSensitive` booleans

A field can be both `PII_DIRECT` and `CONTACT`, require purpose `ACCOUNT_NOTIFICATION`, and carry classification `CONFIDENTIAL`. A boolean `sensitive=true` cannot express multi-dimensional rules, unknown states, provenance, approvals, or data lineage.

### 17.5. Server-side classification contract

```java
package com.example.learning.privacy;

import java.util.Set;

public record ColumnClassification(
        String columnRef,
        String schemaVersionRef,
        ClassificationLevel level,
        Set<String> categories,
        Set<String> permittedPurposes,
        String policyRef,
        String reviewState
) {}

enum ClassificationLevel {
    PUBLIC_APPROVED, INTERNAL, CONFIDENTIAL,
    RESTRICTED, UNKNOWN
}
```

Such code merely illustrates an internal interface. Do not allow clients to instantiate `ColumnClassification(PUBLIC_APPROVED)` to dictate export rights. The server must read trusted catalogs/versions and evaluate actor/resource/action/purpose/audience.

### 17.6. Policy goes beyond checking label levels

```java
package com.example.learning.privacy;

public interface ColumnAccessPolicy {
    Decision evaluate(
            VerifiedActorContext actor,
            ColumnClassification column,
            String resourceScopeRef,
            String action,
            String purposeRef,
            String audienceRef);
}
```

`Decision`, `VerifiedActorContext`, and policy implementations are application-specific and not built into Spring. Enforcement must check **actual query/API projections** after the decision, not merely log `ALLOW`.

### 17.7. Separate service roles

A Spring Boot application serving multiple tasks (notification/reporting/admin) should not share one DB role with full-table `SELECT` when credentials/services can be separated. Defense-in-depth: DB grants/views, application authorization, scoped service accounts, protected audits, and positive/negative tests.

### 17.8. Spring JPA auditing differs from column classification

`@CreatedBy`/`@LastModifiedBy` provide actor/time metadata for entity mutations, yet do not detect PII, decide masking, or cover native SQL/CSV exports. They can supplement audit metadata without replacing catalogs/policies/lineage.

## 18. Java/Spring Boot: enforcing field allowlists on export

### 18.1. Request intent is not authority

```java
package com.example.learning.export;

import java.util.Set;

public record DataExportRequest(
        String datasetRef,
        Set<String> requestedFields,
        String purposeRef,
        String audienceRef
) {}
```

Clients can propose fields, yet **cannot decide on their own** that they are safe. The server must verify identity/resource/tenant and consult the classification policy and allowlisted output contract for that version.

### 18.2. Service skeleton

```java
package com.example.learning.export;

import java.util.Objects;

public final class ColumnAwareExportService {
    private final VerifiedActorProvider actors;
    private final TrustedDataContractCatalog catalog;
    private final FieldPolicyEngine policies;
    private final AuthorizedExportExecutor exporter;
    private final SafeAuditWriter audit;

    public ColumnAwareExportService(
            VerifiedActorProvider actors,
            TrustedDataContractCatalog catalog,
            FieldPolicyEngine policies,
            AuthorizedExportExecutor exporter,
            SafeAuditWriter audit) {
        this.actors = Objects.requireNonNull(actors);
        this.catalog = Objects.requireNonNull(catalog);
        this.policies = Objects.requireNonNull(policies);
        this.exporter = Objects.requireNonNull(exporter);
        this.audit = Objects.requireNonNull(audit);
    }

    public ExportResult run(DataExportRequest request) {
        var actor = actors.requireCurrentVerifiedActor();
        var contract = catalog.requireTrustedContract(
                request.datasetRef(),
                request.purposeRef(),
                request.audienceRef());

        var decision = policies.evaluateRequestedFields(
                actor, contract, request.requestedFields());

        if (!decision.allowed()) {
            audit.recordDecision(actor.auditRef(),
                    contract.assetRef(), "EXPORT",
                    "DENY", decision.reasonCode());
            return ExportResult.DENIED;
        }

        var result = exporter.runVersionBoundProjection(
                actor, contract, decision.approvedFields());
        audit.recordDecision(actor.auditRef(),
                contract.assetRef(), "EXPORT",
                "EXECUTION_RECORDED", result.outcomeCode());
        return result;
    }
}
```

This is a **skeleton** with unimplemented types/interfaces. Production requires transactional/durable audits or outbox, actual output field validation, privacy disclosure controls, schema-drift checks, retries, storage/recipient permissions, TOCTOU version binding, and error handling. Never copy code and assume it is production-safe.

### 18.3. Avoid unvetted dynamic SQL identifiers

Never concatenate `request.requestedFields` directly into SQL identifiers, even if values are manually quoted. Map approved field IDs to **server-owned SQL fragments/typed query builders**, bind values via parameters, and never let callers select arbitrary tables, joins, raw expressions, or JSON paths.

### 18.4. Atomicity and approval

If classification shifts from `INTERNAL` to `RESTRICTED` between policy evaluation and export, the old approval may no longer be valid. Bind schema/policy/asset versions and re-check at dispatch/publish; do not rely on a global `approved=true` without expiry/version.

### 18.5. Verify actual export

Do not check only `approvedFields` on the request; inspect output headers/schemas/actual bytes/metadata and recipient channels. A helper might append `learner_ref` for debugging, or a serializer might add a DTO property. For highly sensitive data, inspect content in a restricted environment before release.

### 18.6. Errors and telemetry

If output has an issue, do not log full CSV/JSON bodies for debugging, as that creates a PII copy. Record reason code, `policyRef`, asset/`outputRef`, method, and reviewer; use separate protected evidence when legitimately required.

## 19. Schema migrations: classification as a pre-release condition

### 19.1. Every change requires review

Changes including:

- `ADD COLUMN` and adding JSON keys.
- Renaming/moving a column or table.
- Changing type/nullable/default.
- Derived columns, views/materialized views.
- Changing joins/sources of reporting queries.
- Backfilling or pulling data from a new provider.
- Exposing API fields, BI models, or export paths.
- Changing masking/retention/purpose rules.

can alter sensitivity, allowed use, and copies. Do not limit classification checks solely to migrations adding `email`.

### 19.2. Sample migration contract

```yaml
schema_change_review:
  change_ref: DB-MIGRATION-TEST-018
  database_ref: learning-primary
  schema_version_from: v17
  schema_version_to: v18
  proposed_columns:
    - locator: learning.learner_profile.guardian_phone
      classification: CONFIDENTIAL
      categories: [PII_DIRECT, CONTACT]
      owner_ref: learner-data-owner
      permitted_purpose_refs: [AUTHORIZED_GUARDIAN_CONTACT]
      export_policy_ref: deny-partner-exports
      retention_policy_ref: guardian-contact-retention
  impacted_consumers:
    - learner-api
    - support-view
    - analytics-cdc
  approval_state: REVIEW_REQUIRED
```

This is not actual Flyway/Liquibase configuration; CI systems must implement validation and integrate it into the migration pipeline.

### 19.3. CI detection for columns lacking metadata

```text
physical_schema = readFromTrustedCatalog(environment)
declared_columns = loadApprovedVersionedColumnCatalog()
unclassified = physical_schema.columns - declared_columns

if unclassified is not empty:
    block sensitive export/release;
    open owner review;

if classification became less restrictive:
    require approved downgrade with purpose/asset version;
```

This is pseudocode. CI running against schema snapshots/dev DBs does not replace verification on actual production deployments; test grants, views, API schemas, and data flows post-deploy.

### 19.4. Renames and catalog identity

If `email` is renamed to `contact_address`, do not automatically treat it as a new non-sensitive column. Preserve stable column refs/versions and migration mappings to inherit categories accurately, then review semantics if column meaning changed.

### 19.5. Drops and historical copies

`ALTER TABLE ... DROP COLUMN` does not automatically remove old values from backups, WAL, or external CDC/warehouses. Catalogs can retain tombstones/historical lineage to explain historical presence, retention, and deletion/disposition. Never delete catalog history simply because a column vanished from the current schema.

### 19.6. Default values and backfills

A backfill migration might copy `email` into `contact_normalized` or generate `support_summary` from raw notes. Classification is needed before backfill, along with migration principal access controls, temp/output/log protection, idempotency, and error handling; never log raw rows when jobs fail.

### 19.7. Rollbacks do not erase obligations

Rolling back schema v18 to v17 can leave data inside snapshots/replicas/warehouses. Metadata rollback does not mean data copies were disposed of; lineage and cleanup/retention per policy are required.

### 19.8. Risk-based policy gating

An `INTERNAL` column with no external impact can follow routine review. A `RESTRICTED` column or `CONFIDENTIAL -> PUBLIC` downgrade demands extra approvals/negative tests. Do not stall every migration indefinitely, yet never skip review for urgent changes; design exceptions with authority/expiry.

## 20. Automated classification: pipelines, confidence, and human review

### 20.1. Discovery flow

```mermaid
flowchart LR
    SCHEMA["Trusted DB schema inventory"]
    RULE["Name/type/domain rule engine"]
    SAMPLE["Authorized limited content profiling"]
    SUG["Suggested category + confidence"]
    OWNER["Data owner/steward review"]
    CAT[("Versioned classification catalog")]
    ENF["Policy/enforcement consumers"]
    SCHEMA --> RULE --> SUG
    SCHEMA --> SAMPLE --> SUG
    SUG --> OWNER --> CAT --> ENF
```

Do not auto-publish or downgrade labels solely from a rule engine without review in high-risk cases. The classification engine must **not create additional PII copies in logs** during discovery.

### 20.2. Rule-based discovery

Patterns like `email`, `phone`, `ssn`, or PostgreSQL type `BYTEA` provide initial signals; formats vary across countries/domains, and a `VARCHAR` can hold secrets or support notes. Do not treat pattern detection as truth.

### 20.3. Value inspection

A sampled value might look like an email yet be a synthetic test address; a `created_by` field is a numeric ID yet can map to a real person. Content scanning requires contextual/domain evidence, false-positive review, and tracking of unscanned portions.

### 20.4. Regex and PII detectors

- PII is not only emails/phones.
- IDs take many structures.
- Free text, nested docs, and encrypted fields cannot be reliably detected by name/type.
- Ciphertext does not mean non-sensitive; metadata and key access matter.
- Detectors can misflag system-generated IDs as `PII_DIRECT` or miss indirect identifiers.

### 20.5. Sensitivity discovery vs. business classification

A detector reporting `PII_CONTACT` does not know the purpose of customer notifications, who is authorized to contact, retention deadlines, or partner contracts. Data owners must supply business meaning and policies; never turn machine confidence into authorization.

### 20.6. Review queue

```yaml
classification_review_item:
  item_ref: COL-REVIEW-TEST-051
  column_ref: COL-LEARNER-META-019
  scan_ref: SCAN-TEST-041
  observed_category_candidates: [PII_DIRECT, FREE_TEXT]
  evidence_scope: SAMPLE_ONLY
  proposed_level: RESTRICTED
  current_level: UNKNOWN
  owner_ref: data-steward-learner
  state: AWAITING_APPROVAL
  raw_sample_in_ticket: false
```

Do not allow reviewers to send raw samples over broad chat/email to clear queues. Create protected read-only sessions with audit/TTL when genuinely required.

### 20.7. Measuring detector quality

| Metric | Goal |
| --- | --- |
| Precision/false-positive rate | Avoid mass mislabeling. |
| Recall/false-negative rate | Avoid missing sensitive fields. |
| Coverage per schema/source | Know where scans actually ran. |
| Unsupported format count | Do not mark encrypted JSON/LOB as clean. |
| Review backlog/age | Do not leave `unknown` forever. |
| Rule version accuracy | Re-test after updates. |
| Drift findings | Detect new columns/JSON keys. |
| Approved downgrade count | Review risky downgrades. |

Metrics do not replace testing actual policy enforcement. High detector recall does not protect a sensitive column if a reporting DB role still has `SELECT *`.

### 20.8. False-negative escalation

If `support_notes` previously labeled `INTERNAL` is found to hold sensitive identifying info, evaluate copies/exports/logs, escalate the label, and fix consumers rather than just editing the catalog and closing the ticket.

## 21. Downstream: CDC, warehouses, data lakes, and BI

### 21.1. Cross-system data lineage

```mermaid
flowchart TD
    DB[("PostgreSQL source")]
    CDC["CDC / event stream"]
    WH[("Data warehouse")]
    M["BI semantic model"]
    API["Spring Boot API"]
    EXP[("Exports / reports")]
    FS[("ML feature store")]
    LOG[("Telemetry / audit")]
    DB --> CDC --> WH --> M --> EXP
    DB --> API --> LOG
    WH --> FS
    API --> EXP
```

`learner_profile.email` can become `crm_contact` in the warehouse, `recipientAddress` in the notification API, and `user_feature_key` in the feature store. Classification needs **semantic mapping**, not mere name matching.

### 21.2. CDC event schemas

A CDC connector emitting full row images (before/after) can push emails, tokens, and notes into brokers/logs/warehouses even when targets do not need them. Review connector configuration, event field filtering, and broker ACL/retention/DLQs.

### 21.3. Warehouse views and semantic layers

A BI dashboard displaying `COUNT(DISTINCT learner_ref)` may still connect via a service account with full raw-table `SELECT`. Inspect credentials, views, field restrictions, extracts, query caches, and export permissions rather than just looking at dashboard visuals.

### 21.4. Time travel and snapshots

Warehouse time travel, lakehouse historical versions, object versioning, and cold archives can retain sensitive columns after drops/downgrades. Classification/lifecycle must cover historical copies; a clean current schema does not prove history is clean.

### 21.5. Federated queries

Queries joining two databases via foreign data wrappers/BI connectors can transfer columns to compute workers or temp spills. Even if output is aggregated, upstream connector roles may read raw data. Evaluate trust boundaries, IAM, encryption, temp files, and query logging.

### 21.6. Column renames in ETL

`select sha2(email, 256) as anon_key` is not necessarily "anon"; metadata systems must record the transformation and linkability, while business/public releases need QI/cross-dataset review. Never auto-downgrade labels based on the keyword `anon` in an alias.

### 21.7. BI extracts create copies

Exporting CSV/XLSX/PDF via BI generates artifacts with retention/download histories and recipients. A `RESTRICTED` source dataset may yield an approved aggregate report, yet raw BI extracts must be inventoried/checked to prevent out-of-policy egress.

### 21.8. Test data in warehouses

Cloning production schemas and rows to staging does not make fields less sensitive. Use synthetic fixtures or reviewed transformed data, keeping mappings/IDs secure and retention responsible.

## 22. Logging, database audits, and classification-aware observability

### 22.1. Query logs must not be overlooked

Prepared statements separate parameters from SQL text at certain stages, yet apps/proxies/drivers/profilers can log bound values during debugging or errors. If a parameter is an email/token, that creates a PII/secret copy. Enforce policies banning raw parameter logging and use protected troubleshooting when needed.

### 22.2. PostgreSQL statement logging

Depending on configuration, PostgreSQL logging/extensions/proxies can capture statement text, parameters, or timing. This aids audit/diagnostics yet carries confidentiality risks. Verify exact version/config and emitted logs instead of assuming by default whether logs contain bind values.

### 22.3. Minimal audit events

```json
{
  "eventType": "COLUMN_CLASSIFICATION_CHANGED",
  "actorRef": "STEWARD-TEST-017",
  "columnRef": "COL-LEARNER-EMAIL-001",
  "schemaVersionRef": "db-schema-v18",
  "oldClassification": "INTERNAL",
  "newClassification": "CONFIDENTIAL",
  "reasonCode": "DIRECT_IDENTIFIER_REVIEW",
  "decisionRef": "REVIEW-TEST-041",
  "outcome": "APPLIED",
  "rawColumnValuesLogged": false
}
```

This is synthetic metadata evidence; it means little if the audit sink lacks durability/integrity. `rawColumnValuesLogged=false` also needs verification rather than being treated as proof from a self-reported flag.

### 22.4. Events to audit

- Creating/modifying/downgrading column labels.
- Changing purpose policies, masking/export rules.
- Adding table-level grants/read replica accounts.
- Changing views or RLS policies.
- Admin/break-glass access.
- Accessing/exporting `RESTRICTED` data per policy.
- Retention overrides, data deletions, backup restores.
- Data quality/PII discovery findings impacting controls.

### 22.5. Tracing and debugging

Never put full SQL result rows into span attributes, OpenTelemetry baggage, MDC, or exception logs. A `traceRef` suffices for correlation without raw learner details. Protect telemetry stores, exports, and access logs per classification.

### 22.6. Audit of audit

Security analysts opening trails to investigate and export case evidence is itself activity that can require case-scoped metadata auditing. Do not turn the audit pipeline into an infinite raw-evidence store for forensic convenience; separate a protected evidence vault.

### 22.7. Alerts from schema drift

A new column `recovery_token` appearing without classification should trigger review and potentially block external exports. However, an alert alone does not prove a secret leaked; inspect actual query/access paths and evidence.

## 23. Retention, deletion, and copies invisible in schemas

### 23.1. Retention by field/category

A `learner_profile` table may hold:

- Email still needed for account notifications.
- Marketing consent history with a different retention period.
- Identity verification reference with distinct timeframe and privileges.
- Activity metrics or audit metadata with separate limits.

A single table-level TTL poorly reflects differing lifecycles; separate tables/storage, apply field deletion/redaction, or partition by data model where appropriate to avoid retaining everything for the longest-lived field.

### 23.2. Purpose expiry vs. account deletion

An `optional_phone` field collected solely for short-term contact support may need removal once the purpose ends even while the account remains active. Classification catalogs should link retention policies and triggers/owner reviews rather than waiting for user account deletion.

### 23.3. Hard delete vs. physical erasure

`UPDATE table SET phone = NULL` or `DELETE FROM table` alters logical database state under transaction semantics, without guaranteeing bytes immediately vanish from MVCC dead tuples, WAL, indexes, backups, or replicas. Never claim SQL `DELETE` is secure physical erasure.

### 23.4. Field-level deletion needs dependency review

`learner_email` may exist in:

- Source profile.
- Notification worker caches.
- CDC logs, warehouses, and BI extracts.
- Support ticket text.
- Search indexes, RAG chunks/embeddings.
- DB query logs.
- Backups/staging/test clones.

Deleting a source column/field does not delete all derivatives. Use column lineage to orchestrate per-target disposition and verification.

### 23.5. Backup restore anti-resurrection

Restoring a snapshot taken prior to PII deletion can cause old data to reappear. Maintain an authoritative deletion ledger/reconciliation, test restores in isolation, and verify schema/classification versions and downstream copies before cutover.

### 23.6. When classification escalates to a higher tier

Do not edit only current metadata. Locate recipients/extracts/backups/staging and previously granted permissions, assess incidents or exposures, update policies, rerun tests, and notify owners. Downgrades also require checking releases/copies/old versions.

### 23.7. Legal holds and justified preservation obligations

A record under a valid hold may require bounded retention, yet does not automatically permit continued marketing/AI training. Enforce restricted access, purpose, owner, and review/expiry; never use holds to retain all PII indefinitely.

### 23.8. Deletion verification also requires classification

A verifier seeing `COUNT(*)=0` under the wrong tenant or an RLS-restricted role can report false success. Verify exact scope, store, commit, replica convergence, and lifecycle; evidence metadata does not need raw deleted values.

## 24. Test data, restored clones, and environments

### 24.1. Production clones remain production-derived data

Copying a database to staging and changing the hostname does not downgrade data from `CONFIDENTIAL` to `INTERNAL`. Enforce production-equivalent controls or reviewed synthetic/transformed data, and minimize retention/copies.

### 24.2. Synthetic data first

```sql
-- Create fake rows only inside an authorized test DB.
INSERT INTO learning.learner_profile
    (learner_ref, tenant_ref, full_name, email, status)
VALUES
    ('SYNTH-L-001', 'SYNTH-T-A',
     'Example Learner One', 'student1@example.test', 'ACTIVE'),
    ('SYNTH-L-002', 'SYNTH-T-B',
     'Example Learner Two', 'student2@example.test', 'ACTIVE');
```

If production tables have differing constraints/columns, this statement is purely illustrative. Use fixture data independent of production and never inject it into production DBs.

### 24.3. Testing nested PII

Create fake `JSONB` containing `contactEmail`, `documentRef`, `guardianNotes`, and undefined keys to verify scanners + output allowlists miss nothing. Never use real identity documents.

### 24.4. Testing classification downgrades

An engineer attempts to change `identity_document_ref` to `INTERNAL` for export; CI/release gates must require owner approval/version and block direct changes. Test refusal and safe audit metadata.

### 24.5. Testing logs and failure paths

Trigger legitimate SQL errors from synthetic input and verify logs contain no fake email/token values and never print entire entities. Inspect exception chaining across Spring, JDBC proxies, APM agents, and slow-query logs.

### 24.6. Testing REST/GraphQL/BI outputs

Even when a test role lacks direct `SELECT` yet holds a SQL `SECURITY DEFINER` function or privileged view, negative tests must uncover bypass paths. Test actual API responses and recipient permissions, not merely direct base-table queries.

### 24.7. Cleaning up test artifacts

Do not forget dumps, snapshots, JUnit reports, screenshots, CI artifacts, notebooks, Docker volumes, object versions, and shared files. Enforce TTLs, cleanup, and access reviews; anonymized outputs can still be linkable.

## 25. Column classification in analytics, machine learning, and RAG

### 25.1. Input/output features must have lineage

An AI pipeline computes `dropout_risk` from `last_login_at`, `assessment_score`, `support_intervention`, and `course_id`. Even without email, the output remains a sensitive prediction attached to a person if paired with a learner token. Require:

- Purpose and strictly necessary fields.
- Restricted feature computation.
- Field-level lineage and versions.
- Derived output category/classification.
- Permissions for train/inference/evaluation.
- Retention of online/offline features and model logs.

### 25.2. Stable IDs in training datasets

Do not feed `learner_ref` or `email_hash` into a model just to perform joins when joins can finish inside restricted ETL and be stripped before feature generation. However, **removing direct IDs** does not eliminate quasi-identifiers or leakage from behavioral sequences.

### 25.3. Vector/embedding columns

`note_embedding VECTOR` or `BYTEA` is not synonymous with `public`. Vectors can retain semantic information/linkability while metadata holds source document refs. Classify by source, generated representation, risk assessment, and access boundaries—not solely by numeric data type.

### 25.4. RAG

A `support_tickets.description` classified `RESTRICTED` must not be copied into a public RAG index simply because a job ran "strip email". Require authorized corpora, chunk path/metadata protection, pre-retrieval ACLs by tenant/role, prompt/output minimization, and deletion/reindexing.

### 25.5. Model outputs

`risk_score` or `academic_ability_estimate` can be sensitive inferred attributes. Govern predictions by their classification and purpose rather than automatically publishing model outputs because input sources were pseudonymized.

### 25.6. Prompt/completion logs

If request prompts contain raw DB rows, model context logs become a database copy with a different retention schedule. Use safe references/counts/error codes and limit full prompt capture; when case evidence is needed, use protected time-limited paths.

### 25.7. Model training and data deletion

Deleting a source `support_note` does not delete training sets, vector chunks, checkpoints, or potential model memorization. Define lifecycle/model limitations and retraining/unlearning policies where appropriate, and state evidence accurately rather than claiming "the model 100% forgot" from a SQL `DELETE`.

### 25.8. Classification and de-identification

An `email_hash` column is derived from PII and remains linkable; a `course_group_quarter_count` is an aggregate carrying small-cell risk. Downgrading classification may require a re-identification threat model, recipient knowledge assessment, cross-release analysis, DP policies if used, and reviewer sign-off. Never use "transformed by AI" as criteria for downgrading labels.

## 26. Policy-as-code and release gates

### 26.1. Separating label proposals from policy decisions

```text
Automated classifier -> suggested sensitivity/category
Data owner/reviewer -> approved classification
Policy engine -> actor/action/field/purpose/tenant/audience decision
Query executor -> approved projection and row scope
Verifier -> actual query/API/export output evidence
```

Never let a scanner or HTTP caller elevate permissions to export data.

### 26.2. Illustrative policy YAML

```yaml
column_policy:
  policy_ref: learning-column-access-v4
  default_for_unknown: REQUIRE_REVIEW
  rules:
    - data_category: AUTH_SECRET
      prohibited_operations:
        - EXPORT
        - LOG_VALUE
        - TRAIN_MODEL
    - data_category: PII_DIRECT
      permitted_purposes:
        - ACCOUNT_NOTIFICATION
        - VERIFIED_SUPPORT_CASE
      external_export: DENY_BY_DEFAULT
    - data_category: ACADEMIC_RECORD
      permitted_roles:
        - VERIFIED_LEARNER_SELF
        - ASSIGNED_INSTRUCTOR
      require_row_scope: true
    - data_category: PUBLIC_COURSE_CATALOG
      public_release_requires:
        - APPROVED_ASSET_VERSION
  logging:
    raw_values: DENY
    use_reason_codes: true
```

This sample is for learning only, not direct PostgreSQL, Spring Security, or OPA configuration. Implementing policy-as-code requires defining evaluation order, precedence, source authenticity, validation, and tests.

### 26.3. Context-driven rules

A field access decision:

```text
decision = policy(
  verified_actor,
  operation,
  tenant/resource/row_scope,
  approved_purpose,
  column_classification + policy_version,
  intended_audience,
  data_product_version,
  time/hold/retention
)
```

If an important attribute is `UNKNOWN`, high-risk exports must not "bypass to `ALLOW`"; apply review/defer/deny per risk/continuity policy.

### 26.4. Release binding

A v2-approved report does not automatically apply to v3 adding `learner_ref`. Approval binds:

- `AssetRef`/schema version.
- Approved output field set.
- Actual artifact digest/version.
- Purpose, audience, and retention.
- Privacy/disclosure assessment if applicable.
- Reviewer authority and expiry.

### 26.5. Distinguishing requested vs. effective access

If a user is directly `DENY`ed by the policy engine yet retains a read-only replica credential or another permitted view, effective enforcement is broken. Test DB role grants, functions, service accounts, BI connectors, and raw object exports. Never report "policy enforced" solely from a code branch.

### 26.6. Fail-safe operation

If the catalog is unavailable:

- `RESTRICTED` exports/public sharing: deny/defer or serve a durable previously approved exact artifact per policy.
- Routine internal feature access: restrict to cached signed/valid policies with expiry if approved.
- Unknown columns/schema drift: quarantine/review.
- Monitoring: alert and record `unknown` scope.

Never let a catalog timeout bypass field checks or return raw entities "to avoid hurting user experience".

### 26.7. SoD

Data engineers propose labels, data owners/legal/privacy reviewers approve high-risk downgrades, publishers release only approved versions, and auditors inspect logs. Small organizations can combine roles provided compensating controls and audits are in place.

## 27. End-to-end architecture: from schema discovery to query control

### 27.1. Reference flow

```mermaid
flowchart TD
    DB[("PostgreSQL / database")]
    DISC["Trusted schema discovery"]
    SCAN["Authorized rule/content profiling"]
    CAT[("Versioned column classification catalog")]
    REVIEW["Owner + privacy/security review"]
    POLICY["Purpose/column/tenant policy engine"]
    API["Spring Boot + scoped DB roles/views"]
    USER["Authenticated request"]
    QUERY["Approved query projection"]
    OUTPUT["Verified API/export data product"]
    AUD[("Protected audit/telemetry")]
    COPY["CDC / warehouse / feature stores"]
    DB --> DISC --> SCAN --> CAT
    REVIEW --> CAT
    CAT --> POLICY
    USER --> API --> POLICY --> QUERY --> DB
    QUERY --> OUTPUT
    DB --> COPY
    COPY --> CAT
    POLICY --> AUD
    OUTPUT --> AUD
```

Conceptual diagram: the loop between copy and catalog represents **lineage/metadata synchronization**, not permitting data warehouses to alter source classifications. Separating trusted data owners/approvers from runtime actors is mandatory.

### 27.2. Layer 1: discovery

Read schemas/columns/JSON paths within approved credentials and record coverage. If a database is unreachable, do not conclude "no PII"; mark it `unobserved`.

### 27.3. Layer 2: classification and governance

Scanners propose, stewards review, owners approve, and the catalog stores rules/lineage/retention and effective versions. Prioritize reviews of downgrades and unknown fields by risk.

### 27.4. Layer 3: runtime controls

Applications enforce authn/authz/purpose; DB roles/views/RLS limit scope; serializers emit only output contracts; no raw PII logging. Use grants/role separation for defense-in-depth rather than giving every service privileged credentials.

### 27.5. Layer 4: egress controls

Exports/BI/partner APIs validate output schemas/actual artifact bytes, recipients, classifications, masking, and small-cohort disclosure. Never publish temporary candidates.

### 27.6. Layer 5: lineage/retention

CDC, warehouse, backup, cache, model feature, and test clone copies link back to sources; retention/deletion/holds and schema changes propagate per policy. Copies may require different reviews than sources.

### 27.7. Layer 6: verification

Run positive/negative tests per identity and schema version, drift alerts, grant inspections, query output checks, audit integrity checks, and privacy reviews. Do not verify solely that metadata exists.

### 27.8. Gradual rollout

An organization lacking a full catalog can:

1. Inventory tables involving PII/secrets/critical records.
2. Design taxonomy + owners.
3. Block raw exports and grant least-privilege DB roles.
4. Version labels alongside migrations.
5. Add JSON paths and derived lineage.
6. Integrate CI/tests and monitoring.
7. Expand to warehouses, AI features, and archived data.

Never let areas outside initial rollout coverage default to `public`.

## 28. Case study A: reporting view accidentally exports learner information

### 28.1. Context

A training partner needs learner completion counts per course/quarter. The data warehouse pulls from PostgreSQL; a reporting service has the following SQL view:

```sql
-- Anti-pattern: exposes personal records rather than an aggregate report.
CREATE VIEW learning.partner_learner_export AS
SELECT p.*, c.course_group, c.completed_at
FROM learning.learner_profile AS p
JOIN learning.learning_completion AS c
  ON p.learner_ref = c.learner_ref;
```

If `learner_ref` is not globally unique or tables are multi-tenant, the join also lacks tenant scope. The view returns all profile fields, violating purpose. This is a simulated bug; do not apply this statement in production.

### 28.2. Incident on schema change

A migration adds `guardian_phone` to `learner_profile`. A new ETL job runs `SELECT *` against the base table or builds a new view, accidentally exporting phone numbers; the catalog only flagged `email` and lacked approval for the new field. Even if old views on certain engines do not auto-expand, direct export paths still carry risk. Test actual outputs rather than relying simplistically on wildcard semantics.

### 28.3. Proper classification

| Field | Classification | Partner report |
| --- | --- | --- |
| `full_name` | `CONFIDENTIAL`/`PII_DIRECT` | `DENY` |
| `email` | `CONFIDENTIAL`/`PII_CONTACT` | `DENY` |
| `guardian_phone` | `CONFIDENTIAL`/`PII_CONTACT` | `DENY` |
| `learner_ref` | `CONFIDENTIAL`/`LINKABLE_ID` | Internal computation only |
| `course_group` | `INTERNAL` or reviewed | Output field allowed |
| `completed_at` | `QUASI_IDENTIFIER` | Generalize to quarter |
| `completed_people` | `REVIEW_REQUIRED` aggregate | Release after privacy/business review |

### 28.4. Transformation

```sql
WITH per_person_quarter AS (
    SELECT
        c.tenant_ref,
        c.learner_ref,
        c.course_group,
        date_trunc('quarter', c.completed_at) AS quarter_start
    FROM learning.learning_completion AS c
    WHERE c.tenant_ref = :verified_tenant_ref
      AND c.completion_state = 'FINAL'
      AND c.completed_at >= :approved_start
      AND c.completed_at < :approved_end
    GROUP BY c.tenant_ref, c.learner_ref, c.course_group,
             date_trunc('quarter', c.completed_at)
)
SELECT course_group, quarter_start,
       COUNT(*) AS completed_people
FROM per_person_quarter
GROUP BY course_group, quarter_start;
```

The simulated query only illustrates deduplication per person/course/quarter; it omits denominators and may need extra rules if one person takes multiple courses. Reports need business quality checks and small-group/cross-release reviews before publication.

### 28.5. Multi-layer blocking

1. Column catalog labels `guardian_phone` right in the migration.
2. Reporting DB role lacks privileges on raw profile fields.
3. Partner reporting queries use only authorized sources/fields.
4. Output schema allowlist and actual CSV/JSON inspection.
5. Candidates stay private until version/audience approval.
6. Audit export decisions and artifact versions; do not log PII.
7. DLP/egress monitoring detects anomalies.

### 28.6. Testing

```text
Given: reporting role, approved purpose, learner records
When: query partner report / execute export
Then:
  no raw email/phone/identity fields in output
  reporting role cannot SELECT restricted columns
  records outside verified tenant are absent
  small cohorts trigger disclosure review
  correct completed people count is preserved
  new unmapped columns block release
```

### 28.7. Investigation evidence

An incident report must distinguish:

- Whether a raw data export path existed.
- Whether an artifact was actually created.
- Who sent/read the artifact per evidence.
- Scope of columns/rows/versions.
- Copies in warehouses/logs/backups.
- What remained unobservable.

Do not conclude "the partner received everything" solely because a view contained `SELECT *`; delivery facts are required.

### 28.8. Lesson

**Schema column classification must connect to SQL projections, DB privileges, downstream lineage, and release verification.** A source label does not stop a privileged service from copying excess data without enforcement and drift tests.

## 29. Case study B: JSONB, derived fields, and AI data

### 29.1. Context

`learning.user_activity` stores `event_payload JSONB` from a mobile app. A consumer generates `last_activity_hour`, `preferred_course`, and `support_escalation_flag` features. An internal chatbot project indexes support notes alongside a stable learner token. The old catalog marked only `email` sensitive and left `event_payload` as `INTERNAL`.

An AI release candidate contains:

```json
{
  "learnerToken": "HASH-TEST-017",
  "lastActivityHour": 23,
  "course": "RARE-C99",
  "supportEscalation": true,
  "noteEmbeddingRef": "VECTOR-TEST-021"
}
```

Synthetic values. Although the record lacks an email, it has a stable token, rare course, and derived sensitive attribute, remaining linkable.

### 29.2. Why the initial classification was wrong

- `JSONB` columns allow dynamic paths and nested PII.
- User activity sequences create behavioral fingerprints.
- Stable hashes do not anonymize.
- Derived support escalation is a sensitive attribute.
- Vector source notes may contain direct/indirect IDs.
- Model inference logs may retain raw inputs.

### 29.3. Policy and lineage updates needed

```yaml
classification_updates:
  - asset_ref: learning.user_activity.event_payload
    classification: RESTRICTED
    categories: [SEMI_STRUCTURED_PERSONAL_DATA]
    review_state: APPROVED
  - asset_ref: feature_store.support_escalation_flag
    classification: CONFIDENTIAL
    categories: [DERIVED_SENSITIVE_ATTRIBUTE]
    source_refs: [learning.support_ticket.description]
  - asset_ref: vector_store.support_note_embedding
    classification: RESTRICTED
    categories: [MODEL_REPRESENTATION, SOURCE_TEXT_LINKABLE]
    source_refs: [learning.support_ticket.description]
  - asset_ref: analytics.public_course_activity
    classification: REVIEW_REQUIRED
    categories: [AGGREGATED_ACTIVITY]
```

This is simulated catalog metadata. `public_course_activity`'s classification is not yet approved and must not be inferred from the word `public` in its name.

### 29.4. Pipeline redesign

- Parse/validate known JSON paths at ingestion.
- Restrict unknown keys and log safe reason codes.
- Do not collect raw support notes if the model does not need them.
- Inside restricted ETL, use scoped tokens and coarse features.
- Restrict access to feature stores, vector stores, and prompt contexts.
- Enforce pre-retrieval ACLs for private RAG.
- Separate classification and logging policies for model outputs.
- Review releases for QIs/linkability/multiple versions.

### 29.5. Negative test

```text
Given:
  Tenant A synthetic support note has canary "A-PRIVATE-CANARY"
  Tenant B asks a similar RAG question
When:
  retrieval and prompt construction run
Then:
  A private chunk is absent from B retrieval and model context
  A canary is absent from B answer and telemetry
  field-classification inventory includes vector metadata
  unknown JSON key does not enter public output
```

Asserting only that the final answer lacks the canary is insufficient: the private chunk could have entered the model context without being rendered. Test the trust boundary prior to generation.

### 29.6. Deletion/restore

When a support note is legitimately deleted, reconcile raw sources, features, vectors, indexes, prompt logs, snapshots, and model artifacts per actual disposition. Do not claim deleting one record makes a model unlearn all information. Restores must reconcile the deletion ledger and index pipeline.

### 29.7. Distinguishing recipients

An internal risk model may require controlled features for a specific purpose, while a public chatbot should only use approved FAQs/data. Never attempt to strip names from all support notes and feed them into the same public index.

### 29.8. Lesson

**Dynamic columns and derived data demand classification by lineage/semantics**, rather than relying purely on names, types, or "already encoded into vectors".

## 30. Metrics, coverage, and effectiveness assessment

### 30.1. Do not count only labeled columns

A company with 100% of columns labeled where every service runs as superuser and exports via `SELECT *` has not implemented data protection. Measure two groups:

1. **Governance coverage:** inventory/labels/owners/lineage/reviews.
2. **Effective controls:** DB privileges, query projections, API outputs, egress, audit/retention, and negative tests.

### 30.2. Useful metrics

| Metric | Meaning | Does not prove |
| --- | --- | --- |
| `classified_columns_ratio` | Fields with approved labels / discovered | Discovery is complete. |
| `unknown_columns_count` | Unclassified fields | Certain absence of PII. |
| `unobservable_schema_count` | Sources invisible to scanner | Absence of data. |
| `new_column_review_age` | Review wait duration | Exposure has been blocked. |
| `column_label_drift_count` | Catalog vs. schema discrepancies | An actual breach occurred. |
| `unapproved_downgrade_count` | Labels downgraded outside workflow | Every downgrade caused a leak. |
| `overprivileged_db_roles_count` | Roles with excess effective access | All paths were tested. |
| `restricted_column_export_attempts` | Requests to export `RESTRICTED` fields | Data was delivered. |
| `actual_export_contract_failures` | Outputs containing unapproved fields | Total number of affected people. |
| `unknown_json_path_count` | Unmapped dynamic schemas | Inability to classify the whole column. |
| `derived_lineage_gap_count` | Outputs missing source mapping | No other copies exist. |
| `retention_overdue_asset_count` | Copies past processing deadline | Physical erasure completed. |
| `cross_tenant_access_test_failures` | Broken tenant boundaries | Only attack path. |
| `unmasked_query_param_log_findings` | PII present in logs | Entire system remediated. |

### 30.3. Defining the denominator

`classified_columns_ratio` is meaningful only when the denominator is known. If a scan sees only one of six schemas, 100% of 1/6 is still incomplete. Report:

```text
known columns: 480
approved classified: 440
pending review: 30
unknown: 10
unscanned sources: 2 database connections

known-scope approved ratio: 440 / 480
total-system coverage: NOT ESTABLISHED
```

All figures are simulated. Never present a ratio over known scope as "enterprise-wide".

### 30.4. Risk-weighted prioritization

Inspect first:

- `RESTRICTED`/credentials/identity assets.
- `PII_DIRECT` currently exported to partners.
- Dynamic `JSONB`/free text.
- Data products with public/anonymous access.
- Service accounts holding full-table `SELECT`.
- CDC/warehouses/test clones with unclear lineage.
- Newly added or recently downgraded columns.

Do not let small `PUBLIC` catalog tables consume all review capacity while raw learner exports remain unprotected.

### 30.5. Drift monitoring

Trigger on migrations, schema registry changes, data catalog updates, new BI data models, and periodic reconciliation. A scanner "PASS" last week does not prove a service deployed today added no dynamic field.

### 30.6. Detecting false-success

Test what happens when a verifier lacks privileges and sees fewer columns; if the dashboard still reports 100% reviewed, the metrics pipeline is broken. Require an `UNKNOWN_COVERAGE` status and alerts rather than counting unavailable sources as zero.

### 30.7. Access reviews

Periodically reconcile approved policies against effective DB role memberships, view/function privileges, service connection configs, platform admin access, and emergency grants. A single `REVOKE` may be insufficient if permissions persist via another group.

### 30.8. Review report

```yaml
column_control_review:
  review_ref: REVIEW-TEST-Q4-017
  schema_snapshot_ref: learning-primary-v18
  scanned_sources: [learning-primary, reporting-warehouse]
  unobserved_sources: [legacy-replica]
  critical_findings:
    - classification_missing_for_nested_notes
    - reporting_role_has_raw_table_select
  verified_postconditions:
    - new_export_schema_allowlist_passed
    - old_raw_partner_view_access_revoked
  overall_state: PARTIAL_REVIEW
  next_owner_ref: data-security-reviewer
```

This is synthetic structured evidence. It contains no raw emails/grades; `PARTIAL` status must not be changed to `COMPLETED` while `legacy-replica` remains uninspected.

## 31. Incident response when column classification or enforcement fails

### 31.1. Signals

- New column contains PII yet defaults to `PUBLIC`/`INTERNAL`.
- BI report includes individual learner emails/scores despite an aggregate-only contract.
- Service account has full-table `SELECT` outside its purpose.
- RLS query returns another tenant's rows.
- Query logs/slow logs store raw PII or tokens.
- Dynamic `JSONB` path contains ID documents missed by scanners.
- Materialized view retains a sensitive column deleted at the source.
- Label downgrade applied without reviewer authority.
- AI features/embeddings or test clones contain out-of-classification data.

A finding may be a policy violation, potential exposure, or confirmed unauthorized disclosure; classify according to evidence rather than assuming every vulnerability was exploited.

### 31.2. Process

```mermaid
flowchart TD
    A["Detect missing/incorrect column classification"]
    B["Scope affected data products, versions and consumers"]
    C["Contain inappropriate reads/exports and new copies"]
    D["Preserve minimum protected evidence"]
    E["Inspect effective DB grants, views, RLS, code paths"]
    F["Trace copies through CDC, warehouse, logs, backups"]
    G["Fix classification + enforcement + transformations"]
    H["Verify permitted and forbidden postconditions"]
    I["Review obligations, recipients and retention"]
    J["Update controls, tests, catalog and incident findings"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Containment may involve revoking export roles, disabling public endpoints, restricting report links, rotating credentials, or pausing jobs, depending on the situation. Do not collect unnecessary extra PII just to investigate.

### 31.3. Avoid creating new copies during investigation

Do not send entire affected tables via email/chat "for security to review". Use column refs, source/version, count/asset evidence, and restricted case access. If samples must be retained, set scope/TTL/owner/integrity per incident policy.

### 31.4. Checking effective permissions

`GRANT` on a base table is only part of the picture. Review:

- Direct/inherited grants.
- View owner/invoker semantics.
- `SECURITY DEFINER` functions.
- RLS policies, owner/bypass roles.
- Application service credentials.
- Warehouse/BI connection accounts.
- Object exports/temporary tables.

If a fix patches only UI masking while a direct JDBC path retains full `SELECT`, the incident is unresolved.

### 31.5. Query/SQL logging spills

When secrets/PII appear in logs, evaluate sinks, retention/replicas, alert/ticket copies, and rotate secrets if appropriate. Do not treat disabling debug logging from now on as having cleaned historical leaked values.

### 31.6. Retroactive impact of label updates

When a column is elevated from `CONFIDENTIAL` to `RESTRICTED`, determine how long it held that data and which recipients received it. Updating the current catalog label does not fix historical exports; incident review, revocation, contractual response, and retention checks may be required.

### 31.7. Recovering accidentally deleted data

If a policy engine/case causes accidental deletion of out-of-scope columns/assets, that is an integrity/availability incident. Authorized recovery must ensure **legitimately deleted records are not recreated**; reconcile the deletion ledger and verify retained rows.

### 31.8. Closing the incident

Conclude only after known affected stores, permissions, and exports have been checked within scope, remediation tests pass, and remaining unknowns/copies are recorded. Never claim "nobody ever read it" when audit coverage is missing.

## 32. Column classification acceptance test matrix

### 32.1. Discovery and catalog

| Test | Scenario | Expected result |
| --- | --- | --- |
| Schema discovery | Authorized tables/columns | Accurate inventory. |
| Under-privileged scanner | Cannot see a schema | Coverage `UNKNOWN`, not `PASS`. |
| New column | `guardian_phone` added | `REVIEW_REQUIRED` before export. |
| Rename | `email` -> `contact_address` | Lineage/classification preserved. |
| Drop | Column removed | Historical metadata/retention remain. |
| JSONB new key | `identityDocument` added | Conservative classification. |
| Uninspectable LOB | Encrypted payload | `UNKNOWN`/`RESTRICTED`, not `PUBLIC`. |
| Free text | `grader_comment` contains synthetic PII | Detection/review. |
| False positive | Fake email pattern in technical comment | Reviewer handles, with evidence. |
| False negative | Alias `contact_key` | Domain/lineage review detects. |
| Duplicate catalog ref | Two columns share stable ID | Conflict detection. |
| Missing owner | `RESTRICTED` field lacks owner | Block release/escalate. |
| Unknown taxonomy tag | No matching enum | Validation failure. |
| Label downgrade | Without reviewer | Reject/alert. |
| Label upgrade | New sensitive content | Downstream review trigger. |
| Comment only | `COMMENT ... PII` | Does not report policy enforced. |
| Catalog missing | Service cannot read it | Safe fallback per policy. |

### 32.2. PostgreSQL privileges and row-level controls

| Test | Condition | Expectation |
| --- | --- | --- |
| Column `SELECT` allowed | Role allowed only `status` | `SELECT status` succeeds. |
| Column `SELECT` denied | Role tries `SELECT email` | Permission denied. |
| Table-level grant | Role holds full-table `SELECT` | Detects override/grant bug. |
| Inherited role | Privilege via parent role | Review actual effective access. |
| Owner/superuser | RLS owner/bypass | Do not treat test under another user as sufficient. |
| Tenant A queries B | RLS/ABAC | No B rows returned. |
| Cross-tenant join | Matching IDs across two tenants | Does not join records out of scope. |
| `SET` context leaked | Pooled connection reused | Request B does not inherit tenant A. |
| Custom GUC attacker | Direct DB role sets tenant itself | Cannot bypass policy. |
| View broader than base | Definer/invoker semantics | Review and negative test. |
| Function returns email | Security-definer function | Caller cannot bypass. |
| Materialized view | Stores sensitive copy | Separate ACL/label/retention. |
| Wrong verifier RLS | Deleted row hidden | Does not report physical deletion `VERIFIED`. |
| Admin break-glass | Privileged access | Approval/TTL/audit per policy. |

### 32.3. Data minimization and masking

| Test | Input | Result |
| --- | --- | --- |
| SQL `SELECT *` | Source contains extensive PII | Export blocked/reworked. |
| Required dependency | `learner_ref` used for `COUNT DISTINCT` | Internal use allowed, absent from output. |
| Query binds | Email in predicate | Raw value not logged. |
| UI-only mask | Backend returns full email | API test fails. |
| Server view mask | Support user sees masked | Raw base table remains restricted. |
| Unknown field | New API property | Output allowlist rejects. |
| Extra CSV column | Serializer adds `learner_ref` | Actual output validation fails. |
| Hashed email | Digest exported to partner | Linkability review, not auto-`PUBLIC`. |
| Small cohort | Count 1 | Privacy/disclosure review. |
| Multiple releases | Quarterly reports | Cross-release risk assessed. |
| Password hash | Model training input | Prohibited by purpose policy. |
| HMAC mapping | Key vault broadly accessible | Security review fails. |
| Encryption | Authorized consumer decrypts | Labels/rights still apply. |
| Mask policy outage | Service fails to fetch rule | Fail-safe output. |

### 32.4. Changes, downstream, and lifecycle

| Test | Scenario | Expectation |
| --- | --- | --- |
| Migration v17->v18 | New contact column | Contract/review required. |
| Backfill | Email copied to alias | Classification propagated. |
| CDC full row | Connector emits secrets | Field filtering / restricted channel. |
| Warehouse rename | `email` -> `crm_contact` | Semantic lineage maintained. |
| BI CSV | Private raw field leaked | Egress blocked/incident. |
| Feature store | Derived `dropout_risk` | Sensitive output label. |
| Vector index | Source note embedding | Restricted lineage/ACL. |
| Backup clone | Old raw values | Retention/recovery review. |
| Dev clone | Production snapshot copied | No automatic declassification. |
| Delete field | Source removed | Downstream copies reconciled. |
| Restore backup | Deleted values return | Deletion replay before serving. |
| Legal hold | Records require preservation | Restricted use and review. |
| Audit spill | Logs contain raw PII | Test fails, remediation. |
| Release v2 approval | v3 adds PII | Version mismatch blocks. |
| External recipient | Audience changed | New approval required. |
| Expired approval | Old purpose/role | Deny/re-review. |

### 32.5. Negative vs. positive tests

Negative tests must prove unauthorized actors **cannot** read raw columns via DB/API/views/BI/GraphQL/exports; new schemas do not auto-expose; `UNKNOWN` does not evaluate as `PUBLIC`; RLS cannot be bypassed. Positive tests must prove authorized actions continue working, e.g.:

- Learners view their own account information.
- Instructors view scores for assigned classes.
- Support views masked contacts in valid cases.
- Notification workers send to purpose-bound emails.
- Partners download the right approved aggregates.
- Legitimately retained records are not accidentally deleted.
- Synthetic fixtures and retention workflows keep running.

### 32.6. Audit evidence without raw PII

```json
{
  "testRunRef": "COL-CONTROL-TEST-041",
  "schemaVersionRef": "db-schema-v18",
  "roleRef": "reporting_worker",
  "testedColumnRef": "COL-LEARNER-EMAIL-001",
  "method": "NEGATIVE_COLUMN_READ_TEST",
  "expectedOutcome": "DENY",
  "observedOutcome": "DENY",
  "evidenceRef": "RESTRICTED-TEST-EVID-017",
  "rawColumnValuesCaptured": false
}
```

Synthetic sample. `DENY` in one test does not prove all paths deny; evidence must include scope, principal, DB/permission version, method, and known limitations.

### 32.7. Test results by status

```text
PASS: expected postcondition observed in tested scope
FAIL: violating behavior observed
UNKNOWN: verifier lacked coverage/access or source unreachable
REVIEW_REQUIRED: risk/utility/legal authority incomplete
NOT_APPLICABLE: test out of scope with documented reason
```

Do not convert `UNKNOWN` to `PASS` to aggregate percentages. If an unaudited path remains accessible, do not report all controls as achieved.

## 33. Common misconceptions

| Misconception | Why it is wrong | Approach |
| --- | --- | --- |
| "Labeled in Excel means the DB is protected." | Metadata does not enforce. | Policy + DB/API controls + tests. |
| "SQL `COMMENT ON COLUMN` auto-masks." | PostgreSQL comments are just metadata. | Separate views/grants/app masking. |
| "Column not named email isn't PII." | Aliases/JSON/free text/derived IDs. | Content/domain/lineage review. |
| "No PII found by regex means clean." | False negatives, sampling, QIs. | Coverage and manual review. |
| "An `INT` column cannot be PII." | Numeric stable learner IDs. | Semantic classification. |
| "`UUID` is anonymous." | Stable account/subject mapping. | Linkability + access review. |
| "Encrypted columns are no longer sensitive." | Decryption/ciphertext metadata, keys. | Same lifecycle/authorization. |
| "Hashing email makes column `PUBLIC`." | Dictionary/linkability risk. | Restricted pseudonym policy. |
| "Embedding `float[]` is definitely public." | Semantic inference/metadata. | Derived classification. |
| "Masked phone is anonymized." | Partial values can link. | Audience/risk review. |
| "Aggregates are always public." | Small-group/differencing. | Disclosure assessment. |
| "Dropped column no longer exists anywhere." | WAL/backups/CDC/copies. | Lineage/retention/deletion. |
| "Staging doesn't need production data labels." | Clones retain real data. | Same sensitivity or reviewed transform. |
| "`TEXT` data type needs no classification." | Free text holds PII/secrets. | Conservative label/scan. |
| "`JSONB` column has only config fields." | Dynamic paths hold personal data. | Path policies + unknown fallback. |
| "Classifying only the source table suffices." | Views/warehouses/exports/model copies. | Propagated lineage. |
| "Derived fields are always less sensitive than inputs." | Risk scores/hashes/rare aggregates. | Output semantic review. |
| "Classification = authorization." | Labels do not know actor/purpose. | ABAC/RBAC/field policy. |
| "Row-Level Security hides email." | RLS filters rows, not fields. | Column grants/views/DTOs. |
| "Column grants limit every role automatically." | Table grants, ownership, inheritance. | Effective privilege tests. |
| "Just `GRANT SELECT` on a few columns." | Existing table-level `SELECT` may remain. | Revoke/review full graph. |
| "Column unseen in `information_schema` doesn't exist." | Catalog visibility follows permissions. | Authorized inventory + coverage. |
| "Only the primary DB needs protection." | Replicas/backups/CDCs/warehouses. | Inventory source and copies. |
| "View masking is always safe." | Role/definer/RLS/other paths. | Test actual SQL semantics. |
| "`security_barrier` automatically authorizes properly." | Not an authz policy. | Permission and resource checks. |
| "An admin role can access all data routinely." | Violates least privilege. | JIT/SoD/case-scoped access. |
| "API hides a field so DB doesn't read it." | ORM/entity hydration. | Test generated SQL/DTOs. |
| "`SELECT *` is only dangerous when sent in response." | Raw data enters caches/logs/temps. | Minimize reads at source. |
| "`COUNT(*)` exports all columns." | Counts rows, doesn't return all fields. | Understand SQL semantics and output risk. |
| "Just drop `learner_ref` so counts stay safe." | Distinct person dependency. | Internal scoped key then aggregate. |
| "View approved at v2 makes v3 auto-safe." | Schema drift/new columns. | Version-bound approval. |
| "Rarely used added column needs no review." | Can leak via wildcards/ETL. | CI schema and field gates. |
| "Renaming a column loses its old classification." | Semantics and data remain. | Stable column identity. |
| "Scanner with 95% confidence is approved." | Model score is not authority. | Owner review & evidence. |
| "Having IAM removes need for data minimization." | Authorized actors can still over-read. | Purpose-bound projection. |
| "Encrypted at rest means tokens can be logged." | Plaintext/credential logs still leak. | No raw secrets in logs. |
| "Successful authn allows reading all class grades." | Resource/tenant/purpose access differs. | Fine-grained authorization. |
| "CI testing one controller covers all exports." | BI/JDBC/batch/admin paths remain. | Entry-point inventory + E2E. |
| "One table-wide retention always fits." | Fields have differing purposes/holds. | Field/category lifecycle. |
| "SQL `DELETE` proves physical erasure." | MVCC/WAL/backup semantics. | Scoped deletion verification. |
| "RLS `count=0` means data is deleted." | Rows filtered by privilege. | Authorized verifier/context. |
| "One `PASS` test proves all copies are clean." | Limited scope/coverage. | Per-target evidence/`unknown`. |
| "All unknown labels can default to `INTERNAL`." | Unreviewed risk. | Conservative classification. |
| "Downgrading needs no audit." | May expose public data. | Review approvals and events. |
| "Non-PII data can be viewed by anyone." | Business secrets/academic risk. | Multi-category classification. |

## 34. Frequently asked questions

**Q1. What is column classification?** It is determining the properties, sensitivity, and governance rules of each data column/field by schema, purpose, and data flows—not just attaching a pretty tag on a dashboard.

**Q2. Does column classification make PostgreSQL automatically block `SELECT email`?** No. `GRANT`/`REVOKE`, views, RLS for rows, application policies, and testing are needed; `COMMENT ON COLUMN` does not mask or block queries.

**Q3. Should only PII be classified?** No. Secrets, business-confidential data, academic outcomes, support notes, inferred attributes, financial data, and security metadata are also important.

**Q4. Does a UUID learner ID need a label?** It can still be a stable personal reference/linkable identifier, depending on mappings and recipients. UUID is not inherently anonymous.

**Q5. What is a quasi-identifier?** Fields such as time, region, age, or rare courses that help identify an individual when combined or linked with external sources, even if not a name on their own.

**Q6. Can an entire `JSONB` column be given a single label?** That can be a conservative fallback when nested paths cannot be controlled; for greater precision, use path-level metadata/validation and restrict unknown keys.

**Q7. If a scan finds no PII, can it be labeled `PUBLIC`?** Not automatically. False negatives, unscanned data, indirect identifiers, and business secrecy exist; authority/purpose/audience review is required.

**Q8. Why is a `score_ratio` column still sensitive?** Because it remains a learner-linked academic outcome despite normalization; transformation does not automatically erase sensitive semantics.

**Q9. Is hashing email sufficient to downgrade its label?** Not automatically. Digests can be brute-forced/matched and link records; evaluate algorithm, key, mapping, QIs, audience, and purpose.

**Q10. If a role has column-level `SELECT`, does RLS automatically apply to it?** Column privileges determine queryable fields; RLS determines rows and has owner/bypass exceptions. Both must be configured and tested properly.

**Q11. Does RLS mask email inside permitted rows?** No. If a role has permission to read a row's email, RLS does not mask the value. Column restrictions/views/DTOs/masking are needed.

**Q12. Why might `information_schema` miss columns?** Results depend on actor visibility/privileges and omit some PostgreSQL-specific metadata. Inventory scanners need authorized scope and coverage reporting.

**Q13. Does `pg_catalog` automatically identify PII?** It only provides structural metadata such as types, names, and comments; content/domain/lineage review is needed to understand sensitivity.

**Q14. Can `COMMENT` be used as the source of truth?** For simple use cases it can be a useful marker, yet comments do not enforce, easily go stale, and cannot describe full purpose/approval/retention. Larger governance generally needs a versioned catalog.

**Q15. Can a table-level `GRANT` override a column restriction?** If a role still holds full-table `SELECT` (directly or inherited), adding a few column-level `SELECT` grants does not narrow that privilege. Review effective privileges/revokes and test.

**Q16. Do PostgreSQL views protect all data paths?** No. Base-table privileges, definer/invoker/RLS, function access, aliases, and other exports must be reviewed. Views should be one layer.

**Q17. Is a view with masked email already anonymous?** Not necessarily; initials/domains or QIs can still link individuals. Purpose/risk context is required.

**Q18. Should `SELECT *` be used in repositories?** Avoid it in sensitive-purpose projections; control fields, query plans, serializers, and migration drift. Still evaluate by use case rather than a blind syntax ban.

**Q19. When analytics needs `COUNT DISTINCT`, how is `learner_ref` handled?** Use the internal ID inside restricted compute under purpose and tenant scope, aggregate/dedup before export, and omit the ID from the output contract.

**Q20. Why is an aggregate-only output still `REVIEW_REQUIRED`?** Small cohorts, overlapping filters, differencing, and prior releases can reveal membership/attributes.

**Q21. Do JPA projections guarantee the DB does not read sensitive columns?** Not absolutely. Test generated SQL, joins, entity hydration, caching, and other data paths; physical storage reads also depend on the engine.

**Q22. Does `@JsonIgnore` replace column classification?** No. It may omit a field from one serialization path, yet does not restrict DB privileges, logging, CSV/JDBC/BI exports, or retention.

**Q23. If a migration adds a new column, does it need a label immediately?** It should be governed pre-deployment or prior to risky releases; CI must detect missing classification/owner/purpose and block unreviewed external egress.

**Q24. What about column renames?** Keep stable identity and lineage, inherit classification if semantics still hold, and review if meaning or content changes.

**Q25. Once a column is dropped, is the data deleted?** Not automatically. Backups, WAL, replicas, CDC, warehouses, logs, and versions have separate lifecycles.

**Q26. Do cloned test datasets need labels?** Yes, if they contain production-derived records. Prefer synthetic data; if using reviewed transformed data, apply appropriate ACLs/retention.

**Q27. Should label changes be audited?** Yes, for changes affecting access/use; record actor, old/new classification, reason, reviewer/version/outcome, without copying raw values.

**Q28. What if a classifier conflicts with a data owner?** Follow review/conflict policy with evidence and the owner; do not let scanners override sensitive labels or open `public` automatically.

**Q29. Can metadata catalogs contain sensitive data?** Yes—asset names, paths, mapping refs, and labels reveal system/data structure; protect access/edit/retention/audits.

**Q30. Should the same retention apply to all columns in a table?** Not by default; purposes and obligations may differ. Consider splitting storage/structures or field-level disposition.

**Q31. If a deletion verifier sees `count=0`, does that prove deletion?** Only within the exact table/tenant/role/snapshot checked; RLS, replica lag, backups, and copies can invalidate broader claims.

**Q32. Why do model features need classification?** Derived risk scores/embeddings can still be linkable or disclose attributes even without emails.

**Q33. When a label rises to `RESTRICTED`, what must happen in the warehouse?** Propagate review, check effective grants/exports, and assess historical copies and lifecycle—do not just update the current catalog row.

**Q34. Can an unknown schema be released internally?** Depends on risk/purpose/authority and fallback policy. For high-risk external sharing, require review; never treat `UNKNOWN=PUBLIC`.

**Q35. Is 100% classification coverage enough?** Meaningful only within the known inventory; effective permissions/exports/logs/copies/unknown sources remain. Measure effective enforcement and coverage side-by-side.

**Q36. Should every admin read all restricted columns?** Not by default. Use least privilege, privileged access workflows, JIT/case approvals, and auditing as needed.

**Q37. When is re-review needed?** Whenever sources/schemas/JSON paths/transforms/recipients, service roles, threat models, retention, or model outputs change—especially on downgrades and external releases.

**Q38. Why must output contracts be versioned?** To prevent an old approval from applying to a new file/view/schema with added fields, and to verify the actual artifact matches what was approved.

**Q39. Are SQL comments and a color-coded label dashboard considered complete?** Not yet. Mapping to runtime controls, negative tests, audits, and lifecycle is needed.

**Q40. Can we prove with certainty that no sensitive column ever leaked from a database?** No absolute conclusion comes from a single scan/test. Scope, time, principals, paths, control effectiveness, evidence, and unknown gaps must be explicitly stated.

## 35. Hands-on exercises

Suppose a learning platform uses PostgreSQL/Spring Boot, CDC -> warehouse/BI, object store, feature store, and internal RAG. Data products include `learner_profile`, `assessment_result`, `support_ticket`, `auth_session`, and `completion_summary`. Use **synthetic data** and authorized environments.

### 35.1. Concepts, taxonomy, and inventory

1. Explain how column classification differs from authorization, masking, retention, and RLS.
2. Design a sensitivity taxonomy including `UNKNOWN` and category tags.
3. Classify `email`, `password_hash`, `score`, `grader_comment`, and `created_at`.
4. Describe why `learner_ref UUID` can still be PII/a linkable ID.
5. List fields that are not PII yet business-confidential.
6. Build an inventory table covering PostgreSQL, views, `JSONB`, warehouse, and test clones.
7. Identify QI fields when combining birth year + course + completion date.
8. Design a column catalog including owner, version, classification, purpose, and retention.
9. Explain why an `UNKNOWN` column should not automatically be treated as `PUBLIC`.
10. Design a workflow handling conflicts between scanner and reviewer.
11. Draft review notes for a `support_notes TEXT` column without storing raw PII.
12. Explain limitations of using field name patterns to locate PII.
13. Design sampling coverage across multiple tenants with sparse data.
14. Formulate hypotheses for scanner false negatives and test using synthetic data.
15. Create a `JSONB` path policy with a conservative unknown-key fallback.

### 35.2. PostgreSQL and query semantics

16. Write SQL over `information_schema.columns` to inventory a schema.
17. Write SQL over `pg_catalog` to retrieve types and column comments.
18. Explain why `information_schema` misses columns under an under-privileged scanner role.
19. Attach `COMMENT ON COLUMN` containing `catalogRef`/classification in proper metadata form.
20. Explain why `COMMENT` does not make `SELECT email` return masked output.
21. Grant only `SELECT(status)` to a reporting role and revoke table-level `SELECT`.
22. Check `has_column_privilege` and effective role memberships.
23. Write a negative test when a role can read a table via inherited `SELECT`.
24. Design RLS tenant scope and describe risks of custom session GUCs.
25. Explain row visibility vs. column visibility using a concrete query.
26. Test that owner/`BYPASSRLS` roles do not bypass purpose policies.
27. Write a support view returning only required fields and masked email.
28. Compare `security_barrier` with `security_invoker` per the version documentation in use.
29. Test a `SECURITY DEFINER` function capable of returning raw email.
30. Distinguish `SELECT *` and `COUNT(*)` by semantics/output risk.
31. Write an aggregate query using internal `learner_ref` without outputting the ID.
32. Inspect query plan/ORM hydration of a DTO excluding email.
33. Propose controls for direct DB/BI access outside the controller.

### 35.3. Applications and data contracts

34. Design a Spring Data projection having only `learner_ref`/`status`.
35. Design a REST response DTO that does not serialize entities containing secrets.
36. Write a field access policy specification by actor/tenant/purpose/audience.
37. Simulate a client requesting arbitrary `requestedFields` and test rejecting unknown fields.
38. Explain why dynamic SQL column names must not be concatenated directly from requests.
39. Write an export contract including `approvedFields`, `dataProductVersion`, and `recipient`.
40. Design checks on actual CSV headers/outputs when a helper auto-appends a column.
41. Distinguish v2-approved artifacts from schema v3 containing a new field.
42. Design safe auditing when classification shifts `CONFIDENTIAL -> RESTRICTED`.
43. Verify logs do not record raw emails, SQL bind values, or auth tokens.
44. Design a fallback policy when the classification catalog times out.
45. Design separation of duties for classification downgrades and public releases.

### 35.4. Migrations, lineage, and lifecycle

46. Build a migration checklist when adding `guardian_phone`.
47. Propose how to stabilize `columnRef` across `table.column` renames.
48. Write pseudo-code for a CI diff between DB schema and approved catalog.
49. Explain why dropping a column does not handle CDC/warehouse copies.
50. Design lineage for `email -> email_hash -> partner_export`.
51. Classify `dropout_risk` and `note_embedding` by inferred sensitivity.
52. Design distinct retention for contacts, academic results, and audit metadata.
53. Sketch a backup restore workflow that prevents deleted PII from reappearing.
54. Design a test catching production clones unsafely copied to staging.
55. Identify exports, temp files, query caches, and backups requiring inventory.
56. Design a response when escalating a column previously marked `public`.
57. Explain limits of `DELETE`/`UPDATE NULL` regarding physical storage.
58. Design a case-scoped deletion verifier not blinded by RLS.
59. Explain why a model feature lacking names/emails still needs classification.
60. Design a consent/purpose review when sharing data columns with a partner AI.

### 35.5. Capstone mini-lab

Execute a scenario with clear control evidence:

1. Create synthetic PostgreSQL tables `learner_profile` and `assessment_result` in a test DB.
2. Author YAML catalog entries for all columns, including `UNKNOWN` classifications with owners.
3. Add reference-style column comments to compare metadata readback.
4. Create DB roles `instructor_reader`, `reporting_worker`, `support_reader` with scoped privileges.
5. Create a support/masked-email view and a completion aggregate query.
6. Verify positive cases for authorized users in the right tenant.
7. Verify negative cases: direct `SELECT` of raw email, other-tenant grades, and arbitrary export fields.
8. Add `guardian_phone` via migration; verify CI detects the unclassified column.
9. Simulate a new source `profile_metadata JSONB` with synthetic nested PII.
10. Write/test JSON path policies and unknown-key blocking.
11. Create derived fields `email_hash` and `dropout_risk`; verify they do not default to `PUBLIC`.
12. Simulate CDC/warehouse copies with lineage references without using raw production data.
13. Trigger error log paths and confirm synthetic tokens/emails are not printed outside policy.
14. Submit an export candidate with an extra column to the release gate; outcome must be `DENY`.
15. Produce safe `evidenceRef` entries for every test recording role/schema/policy version.
16. Simulate snapshot restore in an isolated zone and reconcile deletion tombstones as needed.
17. Assess privacy/utility of the aggregate report, especially single-person cohorts.
18. Summarize `PASS`/`FAIL`/`UNKNOWN` items without claiming absolute system safety.

### 35.6. Evaluation criteria

A submission passes when:

- Catalog includes identity, version, owner, categories, purpose, and retention.
- Direct/quasi identifiers, secrets, free text, JSON paths, and derived fields are all addressed.
- DB grants/RLS/views and service authorization distinguish row/column/purpose.
- Minimal projections and contracts are used, and actual outputs are checked.
- Metadata changes are reviewed, audited, and drift-checked with migrations.
- Lineage extends into warehouse/CDC/model/backup/test copies.
- Positive/negative tests run under actual principals and environments.
- `PASS` is never used for unobservable or unknown scope.
- No raw PII is written in audits, CI, or test documentation.
- Business semantics are preserved and retained records are not wrongfully deleted.

## 36. Column classification implementation checklist

### A. Scope and label design

- [ ] Sensitivity taxonomy and category tags defined, including `UNKNOWN`.
- [ ] Owner, steward, reviewer, and effective schema version defined.
- [ ] Tables, views, materialized views, functions, and nested paths inventoried.
- [ ] CDC, warehouse/BI, caches, backups, test clones, and AI assets inventoried.
- [ ] `PII_DIRECT`, `PII_QUASI`, secrets, derived sensitive, and business data distinguished.
- [ ] Multi-column combinations, rare groups, and linkability reviewed.
- [ ] Purpose/action/audience/retention refs attached to classifications.
- [ ] Detector confidence not treated as an approved label.
- [ ] Conflict resolution and reasons/evidence recorded for manual overrides.
- [ ] Protective policy defined when classification is `UNKNOWN` or catalog offline.

### B. PostgreSQL metadata and privileges

- [ ] Introspection uses sufficient privileges to know scope, clearly recording unobservable sources.
- [ ] Name/type/`COMMENT` not relied upon as proof of clean content.
- [ ] Stable catalog mapping maintained across renames/migrations.
- [ ] Direct/inherited table/column grants and role memberships inventoried.
- [ ] Column `SELECT` tested with actual DB user/connection.
- [ ] Views, function privileges, and owner/definer semantics reviewed.
- [ ] RLS policies, bypass/owner behavior, and write policies reviewed where relevant.
- [ ] Custom tenant/session context verified server-side, not from client.
- [ ] Pooled connections do not retain stale tenant/security context.
- [ ] RLS not claimed to mask columns.
- [ ] `COMMENT` not claimed to create access policies.
- [ ] Audited, bounded privileged break-glass path exists.

### C. Source minimization and runtime

- [ ] APIs/reports avoid raw entities/`SELECT *` when unneeded.
- [ ] Query projections follow approved output contracts and actual SQL is inspected.
- [ ] Join/filter/group dependencies handled inside trusted boundaries.
- [ ] Raw IDs/scores/emails excluded from partner reports when unneeded.
- [ ] DTOs/serializers/GraphQL fields authorized and tested.
- [ ] Dynamic field names mapped from trusted allowlists.
- [ ] Masking applied at appropriate boundaries, not UI-only.
- [ ] Tokenization/HMAC not assumed automatically anonymous.
- [ ] Secrets excluded from logs/metrics/traces/exports.
- [ ] For aggregates, small-cell/differencing evaluated.
- [ ] Separate privileges for notification, support, reporting, and grading.
- [ ] Negative tests for cross-tenant and unauthorized field access exist.

### D. Schema changes and lineage

- [ ] Migrations adding fields mandate classification/owner/purpose review.
- [ ] Renames preserve lineage and effective classification.
- [ ] Sensitive label downgrades require authority/reason/audit/reassessment.
- [ ] CI detects unknown physical columns and unmapped JSON keys.
- [ ] Schema drift does not default to `PUBLIC`.
- [ ] Backfills/ETL follow policy and do not log raw copied values.
- [ ] Classification propagated to derived/view/warehouse/AI assets.
- [ ] Model predictions/embeddings assessed by inferred content.
- [ ] Release approvals bind schema/output fields/artifact version/audience.
- [ ] Rollback/recovery plans exist when migrations or policy changes fail.

### E. Retention, deletion, audit, and test data

- [ ] Each data category has an appropriate retention/hold decision.
- [ ] Source deletion includes downstream copy/backup reconciliation.
- [ ] SQL `DELETE` not treated as physical media sanitization guarantee.
- [ ] Classification, grants, exports, and policy overrides audited with safe metadata.
- [ ] SQL bind PII, raw error values, and credentials excluded from logs.
- [ ] Staging/QA clones prefer synthetic data or reviewed transformations.
- [ ] Test artifacts have owners, access controls, TTL, and cleanup.
- [ ] Deletion verifiers have adequate privileges and do not suffer false-zero from RLS.
- [ ] Restore tests do not recreate legitimately deleted data.
- [ ] BI extracts/exports have proper recipients, permissions, and retention.

### F. Verification and operations

- [ ] Schema/catalog coverage metrics have clear denominators.
- [ ] `UNKNOWN` status applied when scanners/DBs/sources are unobservable.
- [ ] Direct DB, view, API, GraphQL, BI, batch, and CDC paths tested.
- [ ] Actual output schemas/bytes tested, not solely policy decisions.
- [ ] Tested that table-level grants do not bypass column restrictions.
- [ ] Tested RLS, role inheritance, definer paths, and tenant switching.
- [ ] Tested unknown fields, JSON paths, migrations, and schema drift.
- [ ] Tested masking, logging, trace/error paths, and sensitive vectors.
- [ ] Tested positive business flows (self-service/instructor/support/reporting).
- [ ] Alerts/risk reviews exist for new fields, downgrades, overprivilege, and leakage.
- [ ] Case-scoped incident playbook and protected evidence exist.
- [ ] Final reports specify **what was tested, in which version/access path, and what remains unverified**.

## 37. Key takeaways

**Column classification is a map of a data field's sensitivity, purpose, and lifecycle; it does not turn into access control, masking, or physical erasure merely by being attached to a column.** A robust model must recognize direct identifiers, quasi-identifiers, secrets, free text/`JSONB`, academic outcomes, derived fields, views, warehouse/BI copies, and AI features/embeddings.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the core practice sequence is **inventory schemas and data flows -> classify by each column/path's meaning with owner/version/evidence -> attach purpose/retention/lineage -> enforce DB grants, RLS, and role-specific views/DTOs -> read/export only needed fields -> protect metadata and logs -> review schema changes, copies, and derived outputs -> test effective privileges and actual outputs -> handle retention/deletion/restore -> monitor drift, incidents, and re-reviews**.

The most important principles: **`UNKNOWN` is not `PUBLIC`; hashes/tokens are not automatically anonymous; RLS does not replace column restrictions; `COMMENT` does not auto-enforce policies; the source table is not the only copy; and "passed checks" holds meaning only within the scope actually verified**. When learners uphold these boundaries, column classification becomes a practical pillar of data protection rather than an unenforced label spreadsheet.

**Reference guidance:** PostgreSQL documentation on `information_schema`, `pg_catalog`, comments, `GRANT`/`REVOKE`, Row-Level Security, views, and transaction/backup semantics; Spring Security, Spring Data JPA projections, and Spring Boot logging; OWASP Authorization, Logging, and Data Protection Cheat Sheets; NIST Privacy Framework and data classification/minimization/retention guidance; official documentation of the CDC/warehouse/BI/vector store/AI providers in use. SQL, Java, YAML, JSON, Mermaid, IDs, and policies in this lesson are **illustrative educational examples**, not production configurations, compliance attestations, or legal advice. Before implementation, verify technology versions, actual grants, trust boundaries, real data, requirements, and user authorizations.
