# Row classification

## Learning objectives

After this lesson, learners can:

- Explain **row classification** (record/row-level classification) and distinguish it from **column classification**, **table classification**, **row-level security (RLS)**, tenant isolation, sensitivity labels, and purpose-based access control.
- Determine **which records need individual labels**, what risk a label reflects, who the authoritative labeling source is, label version, effective timestamp, and how to re-evaluate when data changes.
- Design a taxonomy with levels such as `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, and `UNCLASSIFIED/REVIEW_REQUIRED` states, without treating level ordering as the sole model for all risks.
- Combine **tenant, subject, case, compartment, purpose, lawful/approved processing activity, data category, lifecycle/retention, legal hold**, and **role/attribute/relationship** when reading, modifying, exporting, or deleting records.
- Understand why a `classification=RESTRICTED` label does not automatically create an RLS policy, and tenant-based RLS does not automatically prevent access exceeding need-to-know within the same tenant.
- Design **data inventory, row-label provenance, authorization decisions, labeling workflows, concurrency, batch updates, CDC, joins, aggregates, views, caches, and exports** with verifiable label propagation.
- Build reference examples in **PostgreSQL SQL/RLS, Java/Spring Boot service boundaries, policy YAML, JSON Schema, Python synthetic tests, and audit evidence**, along with practical deployment conditions.
- Distinguish **masking, omission, projection, pseudonymization, and record-level filtering** in APIs/BI/analytics; avoid treating field masking as a substitute for denying an entire unauthorized row.
- Handle **reclassification, correction, purpose expiry, retention, deletion, backup restore, and derived data** without reopening improper access.
- Test using an **authorization matrix, negative cases, synthetic canaries, concurrency/role/pool tests, cross-tenant checks**, and report `VERIFIED/PENDING/UNKNOWN` accurately within scope.

This lesson belongs to the **Database** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is designing data classification and minimization policies from inventory and sensitivity labeling to determining usage purposes and sharing scope; applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. **Row classification** translates these principles into database management when **the same table holds records with different sensitivities, subjects, processing bases, or retention obligations**. One cannot simply label an entire table and treat every row identically; at the same time, one cannot add a label column and assume all access paths already obey the policy.

## 1. What is row classification?

**Row classification** is the process of **assigning and managing classification attributes for a specific record/row**, based on content nature, source, subject, purpose, sensitivity, processing context, or protective constraints. Labels inform decisions about reading, modifying, processing, sharing, retaining, and deleting within an authorized scope.

For example, a `support_cases` table stores together:

- Case C1 asking about business hours, containing no identifying data.
- Case C2 containing email, phone number, and customer support content.
- Case C3 containing ID document photos/OCR or sensitive notes.
- Case C4 retained as evidence for a specific situation.
- Case C5 whose support purpose has ended, leaving a historical record requiring lifecycle review.

All five rows may share one schema, yet **do not necessarily share the same classification, allowed purposes, access rights, retention, and serving state**.

### Decision model

A record should be understood as:

```text
Row = business fields
    + logical identity / tenant / subject scope
    + classification & data categories
    + purpose / compartment / restrictions
    + source & classification provenance
    + lifecycle state / retention / hold
    + policy version / effective time
```

Not every attribute must be a column in the same table; they can live in a registry/policy service. What matters is that **a decision can be traced to the exact record and effective version**.

## 2. How does row classification differ from related concepts?

| Concept | Question it answers | What it does **not** solve on its own |
| --- | --- | --- |
| **Database/table classification** | How sensitive is the data group across the whole DB/table? | Differing rows within the same table. |
| **Column classification** | How sensitive are columns `email`, `ocr_text`, `risk_score`? | Same column having different meaning per row. |
| **Row classification** | What labels/constraints does a specific record carry? | Does not enforce read/delete permissions yet. |
| **Cell/field value classification** | What sensitive content is inside a cell value? | Policy for the whole row and copies. |
| **Row-Level Security (RLS)** | Which rows will the DB filter/deny by principal/context? | Does not automatically detect or assign classification. |
| **RBAC** | Which role can perform which operations? | Insufficient for dynamic tenants, cases, and purposes. |
| **ABAC** | Do actor/resource/context attributes determine access? | Whether attributes are accurate/trusted. |
| **ReBAC** | What relationship does the actor have to the resource? | Does not evaluate sensitivity or retention. |
| **Masking** | When returned, which values are obfuscated? | Does not exclude out-of-scope rows. |
| **Data minimization** | Should this data be collected/stored/read? | Does not determine permissions by itself. |
| **Retention/deletion** | When may/must originals and copies be kept or disposed? | Does not mean the row's read permissions are already restricted. |
| **Encryption** | Is data protected at rest/in transit? | Applications or DBAs with decrypt rights outside scope. |

**Row classification is metadata/policy regarding sensitivity and scope; RLS is an enforcement mechanism that can consume that metadata.** A system with strong classification that DB/API fail to enforce still carries risk. A system with RLS using wrong labels or lacking purpose checks can still over-grant access.

## 3. Example: same table, differing sensitivity levels

| `tenant_ref` | `case_ref` | business description | classification | status |
| --- | --- | --- | --- | --- |
| `TENANT-A` | `CASE-101` | Inquiry on business hours | `INTERNAL` | `ACTIVE` |
| `TENANT-A` | `CASE-102` | Request to change phone number | `CONFIDENTIAL` | `ACTIVE` |
| `TENANT-A` | `CASE-103` | Attached verification document | `RESTRICTED` | `ACTIVE` |
| `TENANT-B` | `CASE-201` | Delivery feedback | `CONFIDENTIAL` | `ACTIVE` |
| `TENANT-A` | `CASE-104` | Request under specific hold | `RESTRICTED` | `PRESERVATION_HOLD` |
| `TENANT-A` | `CASE-105` | Purpose ended, awaiting cleanup | `CONFIDENTIAL` | `RESTRICTED_PENDING_DELETE` |

The table contains synthetic data. For C3, it may be necessary to restrict reading the raw document while letting an assigned agent see `status=VERIFICATION_PENDING`. This is a **decision about action/field/purpose**, not "having `RESTRICTED` clearance lets you read every field".

### Two separate requirements

- **Who can view processing status info?** Can be broader.
- **Who can view document images and OCR text?** Usually narrower, requiring purpose/case assignment.

Row-level classification **does not eliminate the need for column/cell-level and object-attachment classification**. When a single record has fields with differing risks, combine classification levels or split tables/compartments so a single broad label does not obscure differences.

## 4. When is row classification needed?

Consider it when:

1. A table is shared by multiple tenants or business units.
2. The same schema stores content spanning multiple sensitivity groups.
3. Records have case-specific confidentiality or legal holds.
4. Multiple allowed purposes exist over the same record type.
5. A row gains sensitive fields over time.
6. Data is ingested from multiple systems with differing source labels.
7. A user may view some cases within a tenant, not all of them.
8. A record is temporarily restricted due to an incident/investigation.
9. Derived data/features exist linked to individual subjects.
10. A row requires different retention/lifecycle from remaining rows.
11. A dataset containing only approved records needs to be exported.
12. Record access must be proven against a specific point in time/policy.

### When might table-level classification suffice?

If all records share the same purpose, label, subject scope, and access/retention policy inside a bounded dataset, table-level classification may be sufficient as a general governance layer. Yet **row/tenant authorization** is still needed if each user may view only a subset of records. Avoid adding an unnecessarily granular classification system if it produces no real protective decisions and causes drift; pick granularity according to threat model and business constraints.

## 5. Unit of classification: logical record or physical row?

One logical record can span multiple tables:

```text
Case C103
  ├─ case_header (tenant/case/status)
  ├─ case_messages (free text)
  ├─ attachments (object refs)
  ├─ identity_documents (restricted)
  ├─ OCR results (derived text)
  ├─ search_index (chunks + metadata)
  └─ audit_events (actor/action/decision)
```

A physical `case_header` row may contain only `status` while linking to a restricted document in another table. When speaking of "row classification", clearly define:

- Label of the **stored row** based on direct content?
- Label of the **business aggregate/entity** including derived assets?
- Minimum label of the **response** when joining multiple tables?
- Label applied to **attachments** accessible via the row?
- Whether labels are computed at **source** or recomputed downstream?

Not every header row must be marked `restricted` merely because it has a restricted attachment, yet APIs must be prevented from returning unauthorized attachments via joins or serialization. **Consistency between logical entities and physical rows must be described in the data contract**.

## 6. Classification taxonomy and risk dimensions

An illustrative system has four levels:

| Level | Reference meaning | Example |
| --- | --- | --- |
| `PUBLIC` | Approved public release for a specific purpose | Published announcement. |
| `INTERNAL` | Internal organizational use within scope | Internal tasks without raw PII. |
| `CONFIDENTIAL` | Restricted to assigned duties | Records with contact info. |
| `RESTRICTED` | High control due to content/impact | Identity documents, particularly sensitive records. |

**This is only an illustrative taxonomy**, not a mandatory standard or universal legal label. Many organizations need additional compartments: `FINANCIAL`, `HEALTH`, `IDENTITY`, `LEGAL_HOLD`, `CROSS_BORDER_RESTRICTED`, `TENANT_PRIVATE`.

### Two independent dimensions

- **Sensitivity level:** degree of sensitivity, potentially ordered.
- **Policy attributes/compartments:** purpose, legal, project, tenant, role, location, retention groups, which may **have no total ordering**.

An employee holding `RESTRICTED` clearance who is not on the case assignment may still need to be denied. A program with `HEALTH` entitlement cannot automatically read `FINANCIAL`.

### Unknown states

Never force `UNCLASSIFIED` to `PUBLIC`. Use `UNCLASSIFIED`/`REVIEW_REQUIRED`/`QUARANTINED` with rules **blocking broad serving until evaluated**, backed by owners and deadlines to prevent data from hanging forever.

## 7. Selecting labeling rules per row

Signal sources:

- Data category and PII-bearing fields.
- Source system/classification.
- Business workflow type.
- Tenant/project/organization restrictions.
- Attachments, OCR, or free-text content.
- User/processor-proposed classification (untrusted).
- Inferred sensitive attributes or model outputs.
- Case/incident/legal preservation status.
- Purpose or recipient restrictions.
- Data residency and transfer constraints.
- Reclassification by owner/auditor.
- Source version and context.

### Hypothetical rule example

```text
IF contains_approved_public_release == true
   AND authorized_publication_record == true
THEN PUBLIC for approved publication purpose

ELSE IF source_category includes IDENTITY_DOCUMENT
        OR derived_from_restricted_identity == true
THEN RESTRICTED, compartment=IDENTITY

ELSE IF contains_contact_data
        OR contains_sensitive_support_notes
THEN CONFIDENTIAL

ELSE IF business_internal_only
THEN INTERNAL

ELSE REVIEW_REQUIRED / restrict until classified
```

This is a **conceptual rule**; production must handle conflicts, source trust, false positives/negatives, exceptions, allowed purposes, and decision logging. A `contains_contact_data=false` returned by a detector does not prove no PII exists inside PDFs/free text.

### Do not auto-downgrade when one field is masked

If a row with raw identity was exported to logs/backups and the app then builds a masked version, **the new version can reduce exposure at output**, yet old rows, versions, attachments, exports, and indexes require separate handling. Do not switch all history to `PUBLIC` simply because one DTO masks a display field.

## 8. Who is the authoritative source for row labels?

Putting a `classification` column in a table and letting any writer edit it is a policy hole.

### Roles

| Role | What they may do | Conditions |
| --- | --- | --- |
| Data owner | Defines labels and reviews exceptions | Has policy, scope, and evidence. |
| Classification service | Computes/assigns labels per approved rules | Narrow workload identity, versioned. |
| Application writer | Creates/edits business fields | Cannot downgrade labels against policy. |
| Sensitive reviewer | Reviews manual escalations/downgrades | Separation of duties if needed. |
| Data steward | Catalog/lineage and label quality | No default permission to read raw. |
| Analyst | Reads approved datasets | Cannot override labels to export data. |
| Lifecycle worker | Evaluates retention/deletion | Cannot clear holds or change classification. |
| Security/auditor | Inspects policies and access outcomes | Scoped; no full PII by default. |

### Client-supplied labels are untrusted

```json
{
  "caseRef": "CASE-103",
  "classification": "PUBLIC",
  "message": "Document photo..."
}
```

If a user sends `classification=PUBLIC` and the backend accepts it, a restricted record could enter a public dataset. **Client labels are only hints/proposals**; authoritative policy must rely on verifiable sources and permissions, involving reviewers when needed.

### Downgrade reviews

Escalating labels can happen automatically via rules when high risk is detected; downgrading generally requires checking sources, old copies, current content, subjects, purposes, and allowed recipients. Never reduce every downgrade to an `editor` role changing an integer.

## 9. Minimal metadata for row classification

A row or companion registry may hold:

| Field | Role |
| --- | --- |
| `tenant_ref` | Tenant scope |
| `record_ref` | Logical ID containing no direct PII |
| `classification_level` | Sensitivity level |
| `compartment_refs` | Unordered permission/property groups |
| `data_category_refs` | PII/contact/identity/sensitive attributes |
| `purpose_refs` | Approved purposes |
| `classification_source_ref` | Which source or reviewer |
| `classification_rule_version` | Rule version |
| `classification_decision_ref` | Evidence of the label decision |
| `classification_revision` | Monotonic version |
| `effective_at` | Effective timestamp |
| `source_revision` | Business record version |
| `lifecycle_state` | `ACTIVE`/`RESTRICTED`/`DELETION_PENDING`... |
| `retention_policy_ref` | Retention/deletion rule |
| `hold_ref` | Authorized hold case |
| `owner_ref` | Accountable owner |
| `last_review_at` | Re-inspection timestamp |

A metadata field can be absent from the main table and fetched from a registry at decision time. However, **disconnection or stale cache** needs explicit behavior: for restricted data, never treat a missing label as `PUBLIC`.

### Avoid "classification as free text"

Constrain enums/codes, schema versions, and transformations; avoid undefined values like `"secret-ish"` or `"normal-private"` causing workers to make inconsistent decisions. Adding a new classification requires reviewing compatibility across all readers/exporters.

## 10. Row classification and column classification must combine

A `customer_profile` record may contain:

| Field | Illustrative classification | Purpose |
| --- | --- | --- |
| `subject_ref` | Linkable/pseudonymous | Reference/joins per privilege. |
| `display_name` | Direct identifier | Case-based support. |
| `contact_email` | Direct identifier | Purpose-bound notifications. |
| `verification_status` | Confidential business attribute | Workflow. |
| `identity_number` | Restricted identifier | Controlled verification. |
| `identity_image_ref` | Link to restricted object | Accessed only via authorized path. |
| `created_at` | Quasi-identifier by context | Audit/retention. |
| `internal_note` | Free text, potentially sensitive | Review/classification. |

If the same record contains `identity_number`, the row-level label can be `RESTRICTED` to signal risk. Yet an API for a support agent needing only `verification_status` can serve a **safe projection** per permission rather than forcing a raw row read.

### Two symmetric errors

- **Column masking only:** Users still see the existence of rows they have no permission to know exist.
- **Row filtering only:** Users can view the row yet receive all restricted fields via `SELECT *`.

Combine **row authorization + field projection/masking + purpose + action-specific access**, potentially separating materialized views/serving models to reduce risk.

## 11. Row classification is not an all-powerful "clearance number"

Oversimplification:

```text
user.clearance >= record.classification
=> ALLOW
```

This rule lacks:

- Tenant ownership.
- Case assignment/care team/project membership.
- Allowed processing purpose.
- Subject consent/basis review where applicable.
- Resource lifecycle state, holds, and export limits.
- Compartments or residency restrictions.
- Field-level permissions.
- Session trust/MFA, device/region, workload identity where needed.
- Specific actions: `read_summary` differs from `read_document`, `train` differs from `export`.
- Rate limits/bulk query controls.
- Classification and permission versions.

### Correct directional model

```text
ALLOW(action, actor, record, context)
  if and only if all effective checks pass:
  authenticated actor
  AND tenant / relationship scope
  AND purpose approved
  AND allowed action
  AND classification/compartment clearance
  AND lifecycle/retention/hold serving constraints
  AND field/output scope
  AND recipient/egress restrictions
  AND no stronger deny/exception condition
```

**This is a conceptual expression, not a policy to copy and execute.** Constraints vary by role and action; for example, a legal hold may prohibit deletion yet **still forbid regular users from reading raw content**.

## 12. What RLS enforces and what it does not

**Row-Level Security** in a database (when supported by the DBMS) applies row-level conditions to limit data for database roles/contexts or operations. It is an important protective layer, yet does not cover all paths:

- DB roles with bypass privileges/owner semantics.
- Backups, replication, data dumps, or direct storage access.
- ETL using broad-privilege service accounts.
- Materialized views/caches or already-generated exports.
- ORM raw SQL, stored procedures/security-definer functions.
- Query results passed to AI, BI, search, or processors.
- Data already downloaded offline prior to revocation.
- Lifecycle/delete/restore control privileges outside `SELECT`.
- Derived records missing labels or tenants.
- Cross-tenant data leakage prior to database insertion.

### RLS is not automatic classification

A DB may have a policy filtering only `tenant_id` without distinguishing `INTERNAL`/`RESTRICTED`. Or it may have a classification column while RLS reads a legacy `is_public` flag, creating drift. Designs require **authoritative classification -> policy binding -> DB enforcement -> API/egress verification**.

## 13. PDP, PEP, and classification registry

Can be designed as follows:

```mermaid
flowchart TD
  REQ["Actor / service / purpose / action"] --> API["API / Data access gateway: PEP"]
  API --> PDP["Policy decision: PDP"]
  REG["Row classification registry + source revision"] --> PDP
  REL["Tenant + case relationship + entitlements"] --> PDP
  LIFE["Lifecycle, retention, hold, revocation"] --> PDP
  PDP --> D{"Decision?"}
  D -- "DENY / UNKNOWN" --> BLOCK["Deny + metadata evidence"]
  D -- "ALLOW with field scope" --> SQL["DB RLS + authorized projection"]
  SQL --> ROW["Approved row & fields"]
  ROW --> OUT["Output DLP / export / recipient policy"]
  OUT --> AUD["Audit decision + execution + verification"]
  SQL -. "No broad raw logs" .-> AUD
```

- **PEP (Policy Enforcement Point):** where operations are blocked or bounded—API gateway, DB RLS, data access service, export gateway.
- **PDP (Policy Decision Point):** returns decisions based on actor/resource/context/policy—a service or internal logic.
- **PIP/attribute sources:** verified sources for tenant/case/classification/hold.
- **Registry/lineage:** maps records to labels, source versions, and derived assets.
- **Audit/evidence:** decisions, executions, and scope, avoiding raw data.

### An architectural choice

When DB RLS can strongly enforce tenant/classification filters, push those conditions into the DB to limit buggy queries. Dynamic business constraints like case assignment/purpose can live in a policy service/gateway, while assessing **whether service accounts or direct SQL can bypass them**. Defense-in-depth design does not permit one layer to bypass another.

## 14. Classification across the record lifecycle

A record can progress through:

```mermaid
stateDiagram-v2
  [*] --> CREATED_UNCLASSIFIED
  CREATED_UNCLASSIFIED --> QUARANTINED
  QUARANTINED --> CLASSIFIED_ACTIVE: Authoritative label + policy checks
  QUARANTINED --> REJECTED: Invalid purpose/content
  CLASSIFIED_ACTIVE --> REVIEW_REQUIRED: New content or drift
  REVIEW_REQUIRED --> CLASSIFIED_ACTIVE: Approved reclassification
  CLASSIFIED_ACTIVE --> RESTRICTED: Incident / purpose review
  RESTRICTED --> CLASSIFIED_ACTIVE: Authorized release
  CLASSIFIED_ACTIVE --> RETENTION_EVALUATION: Purpose ended / due
  RESTRICTED --> RETENTION_EVALUATION
  RETENTION_EVALUATION --> HOLD_RETAINED: Obligation / hold
  RETENTION_EVALUATION --> DELETION_PENDING: Eligible
  DELETION_PENDING --> DERIVED_COPY_RECONCILIATION
  DERIVED_COPY_RECONCILIATION --> VERIFIED_WITH_SCOPE
  HOLD_RETAINED --> RETENTION_EVALUATION: Approved hold release
  VERIFIED_WITH_SCOPE --> [*]
```

Classification labels can change while the lifecycle state remains `ACTIVE`. Never use a single `isSensitive` boolean to represent classification, access approval, and retention state simultaneously.

### Timestamps must be distinct

- `created_at` is record creation time, not automatically retention start.
- `classified_at` only tells when the label decision occurred.
- `effective_at` defines from when the policy applies.
- `purpose_ended_at` is a business trigger that may be needed for retention.
- `retention_due_at` is an evaluation milestone, not proof of deletion.
- `hold_released_at` can reopen eligibility evaluation.
- `verified_deleted_at` must attach to a target scope, not a system-wide flag.

## 15. Multi-source classified data: resolving conflicts

Suppose a row receives signals from three sources:

- CRM says `INTERNAL`.
- OCR service detects an ID number and proposes `RESTRICTED`.
- User form sends `classification=PUBLIC`.

A system choosing only "most recent update wins" can downgrade labels. Define **trust precedence and conflict resolution**.

### A reference design

1. Data owner approves classification taxonomy and rule versions.
2. Selected trusted sources may **escalate** labels when detecting sensitive categories.
3. Untrusted client tags must never downgrade labels.
4. Rows containing restricted raw data are quarantined or marked restricted pending review.
5. Downgrades require reviewing content, old versions/copies, and purpose.
6. Record `source_rule_ref`, `evidence_ref`, and `classification_revision`.
7. When sources disagree, transition to `REVIEW_REQUIRED` rather than picking the lowest tier.
8. Enforce default deny by action while unresolved.
9. Propagate changes to managed derived rows/exports.
10. Include regression tests for data changing after a detector already ran.

**Sensitivity ordering does not replace source label authority.** Not everyone with high clearance may modify classifications at will.

## 16. Aggregation/joins alter sensitivity

A query can produce a result with higher risk than any individual input:

```sql
-- Discouraged example for an analyst who only needs KPIs
SELECT *
FROM support_cases c
JOIN customer_profiles p
  ON c.tenant_id = p.tenant_id
 AND c.subject_ref = p.subject_ref
JOIN identity_documents d
  ON d.tenant_id = c.tenant_id
 AND d.case_ref = c.case_ref;
```

After `JOIN`, a row can combine case summary with email, ID photo, OCR, or risk score. Keeping only `support_cases`'s label **under-classifies** the query result.

### Propagation rules

- Identify participating `source_rows/source_fields` and transformation version.
- Compute **output classification** from inputs and the transformation rather than blindly copying the first table's label.
- For raw joins or concatenations, many cases require a label reflecting the **highest sensitivity and combined compartments**.
- Aggregation/generalization can reduce risk in a **reviewed output**; never auto-downgrade labels solely because SQL contains `GROUP BY`.
- Check small groups, differencing, drill-downs, and side channels revealing record existence.
- Materialized views, search indexes, caches, and BI extracts need their own classification and retention.
- When an input is reclassified, outputs may require invalidation/recomputation/restriction.
- Never use an integer `MAX(classification_level)` as proof that compartments, purpose, and recipients were fully evaluated.

### Limitation of "max label"

Combining `FINANCIAL` and `HEALTH` both at `RESTRICTED` requires **the output's compartments to reflect both**. You cannot keep only one numeric level and let every analyst with matching clearance read mixed data.

## 17. Aggregates and single-row inference risk

A result containing no raw rows can still disclose:

- `COUNT(*)=1` in a rare group.
- Total/revenue of a single subject.
- Difference between two queries differing by one record.
- Pivoting/filtering by specific location and time.
- Multi-day statistics revealing personal events.
- Metadata `has_restricted_case=true` in a single-person tenant.

### Reference mitigations

- Thresholds/suppression by cohort and purpose.
- Generalization of region/time/age.
- Restricting drill-downs and query differencing.
- Separating `view_aggregate` from `view_row` permissions.
- Considering differential privacy for suitable statistics with review.
- Auditing bulk/iterative queries and exports.
- Never treating masked identifiers as anonymization.

**Row classification and RLS do not prevent inference from aggregated outputs.** Specific data products and recipients must be reviewed.

## 18. Classification must not inherit blindly through JSON/JSONB

A JSON column `payload` can hold volatile fields:

```json
{
  "caseRef": "CASE-DEMO-104",
  "contactChannel": "EMAIL",
  "contactEmail": "synthetic@example.test",
  "note": "SYNTHETIC_IDENTITY_CANARY",
  "classification": "INTERNAL"
}
```

If the system trusts the `classification` value inside the payload, a restricted record receives a low label. If the system inspects only fixed columns without inspecting nested JSON/free text, a **schema blind spot** arises.

### Risk reduction

1. Parse and validate against an allowlist schema.
2. Strip purposeless keys prior to storage when feasible.
3. Determine categories and labels from **source context and field classification**.
4. Avoid raw JSON as a "catch-all box" lacking retention.
5. Do not log full rejected JSON on validation failure.
6. If parsers/detectors fail, keep `REVIEW_REQUIRED` or quarantine status.
7. Register schema/policy versions.
8. Inspect downstream ETL `SELECT payload` and provider exports.
9. Never treat a client-supplied classification field as authoritative.
10. Test nested arrays, encoded values, attachments, and OCR/free text.

## 19. Reference relational model for row-level labels

Depending on scale, classification info can live:

- **Inline with the row:** simple to filter, easy to synchronize when transactions update business fields.
- **Companion table:** normalized metadata with independent label-modification permissions.
- **External classification registry:** centralized policy/lineage across databases, requiring availability/cache/staleness handling.
- **Hybrid:** minimal enforcement columns inline, with a registry holding provenance, compartments, history, and decision evidence.

### Illustrative SQL schema

```sql
-- PostgreSQL illustration; IDs use system-generated UUIDs.
CREATE TABLE case_records (
    tenant_id                 UUID NOT NULL,
    record_id                 UUID NOT NULL,
    subject_ref               TEXT NOT NULL,
    case_ref                  TEXT NOT NULL,
    summary                   TEXT NOT NULL,

    classification_level      SMALLINT NOT NULL
        CHECK (classification_level BETWEEN 1 AND 4),
    classification_revision   BIGINT NOT NULL
        CHECK (classification_revision >= 1),
    classification_rule_ref   TEXT NOT NULL,
    classification_policy_ref TEXT NOT NULL,

    purpose_code              TEXT NOT NULL,
    lifecycle_state           TEXT NOT NULL
        CHECK (lifecycle_state IN (
            'QUARANTINED', 'ACTIVE',
            'RESTRICTED', 'DELETION_PENDING',
            'HOLD_RETAINED'
        )),
    source_revision           BIGINT NOT NULL
        CHECK (source_revision >= 1),

    retention_policy_ref      TEXT NOT NULL,
    created_at                TIMESTAMPTZ NOT NULL,
    updated_at                TIMESTAMPTZ NOT NULL,

    PRIMARY KEY (tenant_id, record_id)
);
```

This is an **illustrative schema**, omitting keys/triggers, compartment relations, hold foreign keys, subject key scoping, encryption, write policies, source integrity, and indexes of a real system.

### Illustrative level convention

```text
1 = PUBLIC
2 = INTERNAL
3 = CONFIDENTIAL
4 = RESTRICTED
```

Numeric labels simplify writing predicates yet **do not guarantee authorization**. A versioned taxonomy mapping table should document labels/scopes. **Never use `0 = UNKNOWN` and accidentally allow any reader with `clearance >= 0` to read**; unevaluated records should quarantine or fail closed.

### Additional metadata table that may be needed

```sql
CREATE TABLE row_classification_decisions (
    tenant_id                 UUID NOT NULL,
    record_id                 UUID NOT NULL,
    classification_revision   BIGINT NOT NULL,
    source_revision           BIGINT NOT NULL,
    rule_ref                  TEXT NOT NULL,
    policy_ref                TEXT NOT NULL,
    decision_ref              TEXT NOT NULL,
    classification_level      SMALLINT NOT NULL,
    decision_reason_code      TEXT NOT NULL,
    effective_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,
        record_id,
        classification_revision
    )
);
```

This table is metadata history and should not hold raw `summary` or OCR. Because labels/case refs can be linkable, the table still has its own classification, access, and retention.

## 20. PostgreSQL Row-Level Security: reading by tenant and label

PostgreSQL supports row security policies to filter rows by DB role and condition. This example **is only an additional constraint layer** for an application using a controlled service identity; it does not replace business authorization by case/purpose.

### Conceptual configuration

```sql
-- Example role; login/role GRANT management must be done separately.
CREATE ROLE app_case_reader NOLOGIN;

ALTER TABLE case_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_records FORCE ROW LEVEL SECURITY;

CREATE POLICY case_records_select_tenant_level
ON case_records
FOR SELECT
TO app_case_reader
USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
);
```

**This is not a complete production policy**:

- `current_setting('app.tenant_id')` and `app.clearance_level` are **session/transaction settings**. If a principal can execute arbitrary SQL, they can set these values themselves; they **are not an independent trusted identity source**.
- The application must derive tenant/clearance from authenticated/authorized context, never trust request bodies/headers, and **never expose ad hoc SQL to end users under the same DB role**.
- The role must be granted appropriate `SELECT` privileges and proper role membership; a policy does not create table read permission by itself.
- `classification_level <= clearance` still omits case assignment, purpose, compartments, field sensitivity, export rights, and holds.
- `FORCE ROW LEVEL SECURITY` applies RLS to table owners in many scenarios, yet **superusers/roles with `BYPASSRLS` and certain privileged mechanisms remain exceptions**; restrict their usage paths.
- Inspect views, functions, partitioning, replication, backups, and elevated jobs under the actual PostgreSQL version.
- `current_setting` with malformed UUID/int values can error; while policies do not broaden permissions, errors must be handled cleanly to avoid availability issues.
- Queries running as table owner or via other bypasses are not automatically protected by application logic.

### Why application-level authorization is still needed

A support agent in `TENANT-A` with `CONFIDENTIAL` clearance still must not view every confidential case of tenant A. Applications must verify **assignment/team/approved purpose** before passing `record_id` or issuing queries, and DB policies should be reinforced with relation-level constraints where modeling/cost permit.

## 21. Connection pooling: propagating tenant context per transaction

If an application uses a connection pool, a major bug is setting tenant context at session scope and returning the connection to the pool. Tenant B's request could receive a connection still holding tenant A's context.

### Conceptual pattern for transaction-local context

```sql
BEGIN;

-- Illustrative values; production backend must derive from
-- authenticated/authorized request and bind safely.
SELECT set_config(
    'app.tenant_id',
    '11111111-1111-4111-8111-111111111111',
    true
);
SELECT set_config('app.clearance_level', '3', true);

-- RLS policy is evaluated within this transaction.
SELECT record_id, case_ref, summary
FROM case_records;

COMMIT;
```

The `is_local=true` parameter makes the setting local to the PostgreSQL transaction. **In real products**, account for transaction boundaries, framework-managed transactions, datasource routing, error paths, retries, nested operations, async execution, and statement/query caches.

### Mandatory test suite

1. Tenant A queries on connection 1 and returns it to the pool.
2. Tenant B reuses connection 1.
3. No tenant A row leaks.
4. Transaction rollback does not leak stale context to the next request.
5. Without tenant/clearance context, queries deny or return empty.
6. Async tasks do not inherit security context from prior requests.
7. DBA/admin bypass paths are not used in multi-tenant APIs.
8. Read replicas or analytics connections have appropriate policies.
9. Users cannot run arbitrary `SET`/`set_config` directly under the DB role.
10. Verify ORM native queries, stored functions, and streaming cursors.

**An accurate SQL RLS policy can still fail if the connection context's trust boundary is poorly designed.**

## 22. PostgreSQL write policies and restricting label modification

Reading, inserting, and updating are distinct actions. A service may have permission to update `summary` yet **must not be allowed to lower `classification_level` on its own**.

### Example update condition by tenant/level

```sql
-- Create separate role in test environment; privileges not yet granted.
CREATE ROLE app_case_editor NOLOGIN;

CREATE POLICY case_records_editor_update
ON case_records
FOR UPDATE
TO app_case_editor
USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
)
WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
);
```

**Insufficient to protect classification integrity.** Because `WITH CHECK` evaluates the **new** row, a user permitted to update the label column could change `classification_level=4` to `2` and pass the rule. Require:

- Grant `UPDATE` only on **permitted business columns** where the DB supports it; separate the classification writer role.
- Triggers/constraints or domain services protecting classification state transitions.
- Separation of duties/approval for downgrades.
- Optimistic locking on `source_revision` and `classification_revision`.
- Authz by case/field/action/purpose, not clearance alone.
- Audit `UPDATE`/`INSERT`/`DELETE` policies and grants per role.
- Avoid overusing a shared admin role at the application layer.
- Test updates under low-privilege roles, including `UPDATE ... RETURNING` and SQL functions.

### RLS is not an immutable record policy

A record under legal hold may still be readable under a narrow scope yet must prohibit deletion/content alteration. That behavior requires **lifecycle/hold-aware write controls**, which do not emerge automatically from `SELECT` RLS.

## 23. Views, functions, owner roles, and privilege bypasses

A sound policy on a source table can be undermined through another query path.

### Areas to verify

- Table owners and roles with `BYPASSRLS`/superuser privileges.
- `SECURITY DEFINER` functions executing with the definer's privileges.
- Views having their own owner/security semantics; some PostgreSQL versions offer `security_invoker`.
- Stored procedures, triggers, custom operators, and external functions.
- Direct BI connections using DBA/service roles.
- Materialized views built by privileged jobs.
- Database dumps, logical replication, and CDC pipelines.
- Row count/existence disclosure via errors, constraints, `RETURNING`, or functions.
- Shared connection pool/service-role credentials.
- Test fixtures running as admin and bypassing all RLS tests.

### Testing principle

**Test using the exact database role and access path of real clients**, not merely running queries in `psql` as superuser and concluding RLS works. Check view/function behavior on the deployed DB version; never assume a view always honors invoker policies.

### A demo query alone is not a policy

```sql
SELECT *
FROM case_records
WHERE tenant_id = :tenant_id
  AND classification_level <= :clearance;
```

This query can be useful yet **is insufficient as an independent protection mechanism**, because developers can forget filters, pass client-controlled tenants, or use alternate query paths. Combine DB RLS, authorized views/data access services, and code/test guardrails.

## 24. Column projection and row-aware masking

A service may permit viewing a case's **status** while withholding `identity_number`. Options:

1. **Omit** unneeded fields from DTOs/SQL `SELECT`.
2. **Redact** fields completely when output needs to indicate presence.
3. **Partial mask** only on need-to-know after assessing inference risk.
4. **Tokenize** if correlation via a specialized service is needed, avoiding broad mapping rights.
5. **Separate restricted tables/objects:** reduce default returned data.
6. **Restricted field endpoints:** perform separate authorization when raw access is needed.
7. **Per-row dynamic authorization:** field masking depends on classification, purpose, and actor.

### API response example

```json
{
  "caseRef": "CASE-DEMO-103",
  "status": "VERIFICATION_PENDING",
  "documentAvailable": true,
  "documentContents": null
}
```

This may be a response for a support agent lacking document permissions, yet `documentAvailable` is also an existence signal; expose it only if serving the purpose. **Do not pass full customer entities into serializers relying on final annotation masking** if raw data was already logged/cached/serialized elsewhere.

### Separating data access objects

A `CaseSummaryView` containing only `caseRef`/`status`/`reasonCode` carries less risk than loading `CaseEntity` with raw OCR and restricted fields only to mask later. **DB/query projection** reduces volume and downstream copies.

## 25. Authorization by purpose and relationship

Within the same tenant, an employee may:

- View assigned cases.
- View only statuses for relevant team cases.
- Be barred from reading document attachments without a verification task.
- Update notes on their own cases.
- Be barred from bulk-exporting records to CSV.
- Execute scoped deletion workflows without permission to read raw content.
- Be prohibited from using cases for model training outside approved processing activities.

### Example decision table

| Actor/purpose | Record | Action | Reference outcome |
| --- | --- | --- | --- |
| Assigned agent, support workflow | Assigned `CONFIDENTIAL` case | Read summary | `ALLOW` scoped. |
| Same agent | `RESTRICTED` identity image | Read raw document | `DENY` unless approved verification role/purpose. |
| Unassigned agent | Another `CONFIDENTIAL` case | Read summary | `DENY`. |
| Tenant A actor | Tenant B case | Read any field | `DENY`. |
| Lifecycle worker | Eligible record with no hold | Delete via approved manifest | Controlled workflow. |
| Lifecycle worker | Hold-retained record | Delete | `DENY`/hold review. |
| Analyst | Aggregated KPI view | Read approved summary | `ALLOW` with disclosure checks. |
| Analyst | Raw support notes | Export | `DENY` outside approved purpose. |
| Backup restore worker | Old data snapshot | Serve externally | `DENY` until reconciliation. |

Never use `sameTenant=true` as a blanket authorization conclusion. **Tenant isolation is necessary but insufficient.**

## 26. Reclassification: when a row becomes more sensitive

Example:

```text
T0: case C103 has only a general question -> INTERNAL
T1: user adds ID number into support note
T2: detector identifies category IDENTITY
T3: classification proposes RESTRICTED
T4: owner/policy workflow confirms classification=RESTRICTED
T5: cached summaries, search results, old BI extracts require review
```

If only the `classification_level` column is updated without handling other copies:

- Query caches may serve raw data under the old policy.
- Search indexes lack the new label.
- Previously sent CSV exports still exist.
- RAG retrievers use stale metadata.
- Analytics datasets still contain restricted columns.
- Backups still contain before/after versions.
- Users may still hold open signed URLs or links.
- Frontends may hold cached responses.

### Proper workflow

1. Receive change event with source revision.
2. Re-evaluate classification per policy version.
3. If risk increases, restrict sensitive paths promptly before downstream updates complete.
4. Persist authoritative label + revision atomically where feasible.
5. Publish durable reclassification event via controlled outbox/CDC.
6. Invalidate/update managed search/caches/materialized views/exports.
7. Check recipients/processors holding copies under prior permissions.
8. Verify each target; do not report complete while items remain pending.
9. Audit decision/source/rule versions; do not log raw PII.
10. Run negative tests confirming old consumers/replays cannot downgrade labels.

## 27. Downgrades require verifiable conditions

A `RESTRICTED` record must not become `PUBLIC` solely because:

- The UI no longer displays the sensitive field.
- A user cleared text in one column while old versions remain.
- DLP regex stopped matching after one scan.
- Data hashed emails yet remains linkable.
- A processor returned a masked response while holding the raw source file.
- The account holder selected a lower tier themselves.
- Model predictions omit names and are therefore called anonymous.
- Backups are encrypted so classification is deemed unnecessary.
- One field became null while the row still holds an identity attachment.

### Review conditions

- Identify the evaluated **record version, source/derived fields, and attachments**.
- Confirm purpose and authoritative source.
- Check remaining quasi-identifiers/linkage and inference risks.
- Confirm old exports/caches/versions/backups were properly handled/restricted.
- Review who may approve downgrades and whether two-person approval is needed.
- Record policy/rule version, reason code, and effective timestamp.
- Update output/copy classifications, not solely database columns.
- Recheck authorization and run regression tests after changes.

**Downgrades must never accidentally reopen old access paths before the system synchronizes classifications across all controlled locations.**

## 28. Concurrency: avoiding drift between business data and labels

Scenario:

1. Transaction A reads row as `INTERNAL`.
2. Transaction B adds `identity_number` and commits.
3. A still uses the stale label to export.
4. Asynchronous classifier runs later and raises the label.

The window between B and the classifier is **classification lag**. For restricted data, this window can suffice for exposure.

### Design approaches

- Compute/assign labels synchronously inside the transaction creating/updating sensitive fields when feasible.
- For content needing asynchronous OCR/ML detection, hold the row/new version in `QUARANTINED`/`REVIEW_REQUIRED`, blocking serving/export.
- Use `source_revision`/`classification_revision` for optimistic concurrency.
- Write outbox events in the same transaction where possible.
- Prevent downstream consumers from treating stale events as latest.
- Where reclassification and reads happen concurrently, enforce authorization at **point of use**, not only at an earlier request-load step.
- When events fail, fail safe according to classification/purpose with retries/owners.
- Define SLA monitoring for label lag and impacted rows.
- Never use `updated_at` from multiple server clocks to order events when proper revisions exist.

### State pattern

```text
SOURCE_REV=18, LABEL_REV=18, STATE=ACTIVE
  -> sensitive update requested
SOURCE_REV=19, LABEL_REV=18, STATE=QUARANTINED
  -> classifier verified restricted content
SOURCE_REV=19, LABEL_REV=19, STATE=ACTIVE, LABEL=RESTRICTED
```

This model assumes ideal version synchronization; **do not blindly force** every pipeline onto identical revision numbers, yet ensure a reliable mechanism verifies whether a label remains valid for the served source version.

## 29. Event ordering, CDC, and distributed consumers

A change-data-capture stream may see:

- Row creation event at revision 7.
- Label escalation event at revision 8.
- Tombstone/deletion at revision 9.
- Retry of revision 7 arriving **after** revision 9.

If consumers apply "last arrival wins", a deleted row or escalated label can be **resurrected/downgraded** in search, feature stores, or exports.

### Preventing invalid replays

- Use monotonic source revisions or sequences per entity/tenant.
- Separate event time from processing/arrival time.
- Use idempotency keys combining event ID and source version.
- Consumers persist applied revision/tombstone state.
- Reject/ignore stale events, including during async repairs/rebuilds.
- Never allow an older event to overwrite a higher classification without a valid downgrade decision.
- Handle out-of-order events with reconciliation/compaction per architecture.
- Manage DLQs/poison events and payload access rights.
- When rebuilding indexes from snapshots, apply the current label/deletion ledger.
- Test concurrency, replays, duplicates, and partition/recovery scenarios.

### Do not log raw CDC records

A CDC connector may emit full before/after images; these are data copies with their own classification, purpose, recipients, and retention. Audit events should keep only metadata/refs, never dumping CDC payloads into SIEM.

## 30. Tenant isolation in row classification

A row labeled `INTERNAL` is still **internal to tenant A**, not readable by tenant B.

### Hard rules

- Resolve actor tenant from trusted auth context.
- Resolve record tenant from registry/DB, not client assertions.
- All joins across multi-tenant tables use **the tenant key combined with the record key**.
- Queries/policies must never drop tenant filters for low classifications.
- Bulk operations must verify scope of every row, not only the first row.
- Multi-tenant ETL/service accounts require explicit purpose/authorization.
- Tenant partitioning does not replace authorization if admins have cross-partition access.
- RLS in one DB does not automatically constrain exports to lakes/BI.
- Negative tests deliberately swap `tenant_ref` and `record_ref`.
- Log denied attempts without revealing row existence in another tenant.

### Incorrect vs. properly scoped JOIN examples

```sql
-- Can be wrong if case_ref is not globally unique:
SELECT c.case_ref, m.message_text
FROM support_cases c
JOIN support_messages m ON m.case_ref = c.case_ref;

-- Requires tenant mapping plus further row/purpose permissions:
SELECT c.case_ref, m.message_ref
FROM support_cases c
JOIN support_messages m
  ON m.tenant_id = c.tenant_id
 AND m.case_ref = c.case_ref;
```

**A tenant-keyed JOIN does not prove the caller is authorized.** It only avoids one class of collisions; RLS/ABAC/field restrictions remain necessary.

## 31. Mixed classifications within one tenant and one case

One case can involve multiple assets:

| Asset | Illustrative classification | Allowed usage |
| --- | --- | --- |
| Case header/status | `CONFIDENTIAL` | Support status |
| User reply free text | `REVIEW_REQUIRED`/`CONFIDENTIAL` | Assigned team only |
| Identity document | `RESTRICTED` + `IDENTITY` | Verification staff |
| OCR extract | `RESTRICTED` + `IDENTITY` | Restricted processing |
| Verification result | `CONFIDENTIAL` | Approved downstream workflow |
| Security audit event | `RESTRICTED_METADATA` | Security reviewer |
| Public FAQ article | `PUBLIC` after approval | Published website |

### Do not pull raw restricted fields into row summaries

A service might fetch an authorized `case_header`, then let the ORM eager-load `identity_documents` and serialize the full entity graph. That leaks data even if RLS permitted reading `case_header`.

**Solution:** action-specific DTO/SQL projections, separate lazy/restricted relationships, endpoint authorization for attachments, and checks on ORM mappings/JSON serialization and logs. Row-level labels serve as an input to impose limits, not a pass opening every relation.

## 32. ORM/JPA and policy bypass paths

In Spring Boot/JPA:

- Entity retrieval often loads more columns than DTOs need.
- Lazy relationships can serialize during response mapping.
- Native queries can bypass repository specifications, though **DB RLS still enforces under properly scoped roles**.
- Services calling multiple repositories/transactions may use connections with differing tenant contexts.
- Batch jobs, scheduled tasks, and migration tools hold elevated credentials.
- Second-level/query caches can return cross-tenant data if keys/scopes are wrong.
- Open Session in View can trigger unintended queries after service authorization.
- Exceptions/traces can log SQL bind values or raw entities.
- Admin/debug consoles may connect using superuser roles.
- Deserialization/client binding may allow directly modifying `classification_level`.

### A Spring Boot principle

Never accept an Entity containing a `classification` field from a request and call `save()` unconditionally. Use request DTOs with only permitted business fields, have the service resolve the record by tenant/actor and run policy, and let a separate classification writer act when needed. **DB RLS is defense in depth**, not a substitute for business validation and entity mutation controls.

### Caution with JPA entity listeners

Labeling in callbacks can lack context and misses bulk SQL/native updates or external CDC. Enforce classification at the data source/transaction boundary and test all paths, not just `@PrePersist`.

## 33. Java/Spring Boot: record- and purpose-scoped read gateway

Illustrative interfaces expressing policy boundaries:

```java
package example.classification;

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String roleRef
) {}

public record RowPolicyContext(
    String approvedPurposeRef,
    String action,
    String resourceScopeRef
) {}

public record ClassifiedRecordView(
    String recordRef,
    String tenantRef,
    String classificationRef,
    long sourceRevision,
    String lifecycleState
) {}
```

Illustrative service logic:

```java
package example.classification;

public final class ClassifiedCaseReader {
    private final ScopedCaseRepository repository;
    private final RowAuthorizationPolicy authorization;
    private final RowAccessAudit audit;

    public ClassifiedCaseReader(
        ScopedCaseRepository repository,
        RowAuthorizationPolicy authorization,
        RowAccessAudit audit
    ) {
        this.repository = repository;
        this.authorization = authorization;
        this.audit = audit;
    }

    public CaseSummaryDto readSummary(
        VerifiedActor actor,
        String caseRef,
        RowPolicyContext context
    ) {
        // Repository is scoped by trusted tenant and DB role/RLS.
        ClassifiedCase caseRecord = repository.findScoped(
            actor.tenantRef(), caseRef
        ).orElseThrow(
            () -> new SecurityException("CASE_NOT_AVAILABLE")
        );

        if (!authorization.canReadSummary(
                actor, caseRecord, context)) {
            audit.denied(
                actor.actorRef(), caseRef, "ROW_POLICY_DENIED"
            );
            throw new SecurityException("CASE_NOT_AVAILABLE");
        }

        // Projection omits raw identity_document or OCR.
        CaseSummaryDto result = new CaseSummaryDto(
            caseRecord.caseRef(),
            caseRecord.statusCode(),
            caseRecord.safeReasonCode()
        );

        audit.readAllowed(
            actor.actorRef(),
            caseRecord.caseRef(),
            caseRecord.classificationRevision()
        );
        return result;
    }
}
```

Types `ClassifiedCase`, `ScopedCaseRepository`, `RowAuthorizationPolicy`, `RowAccessAudit`, and `CaseSummaryDto` are illustrative interfaces/classes, **not a standalone compilable program**.

### Production additions needed

1. Construct `VerifiedActor` from authenticated context; never deserialize directly.
2. Verify purpose and assignment from trusted sources with version/revocation checks.
3. Prevent TOCTOU if classification/lifecycle state changes between load and serving.
4. Use only trusted DB roles and transaction-local RLS context.
5. Use query projections avoiding loading raw images/text into memory.
6. Restrict field/log/exception contents on denial.
7. Separate read/export actions with rate/volume controls.
8. Test native queries and second-level caches.
9. Test stale source revisions/classification versions.
10. Record minimal audit metadata and verify actual response scope where needed.

## 34. Policy YAML: combining classification, RLS, and lifecycle

The sample below is a **policy document for review**, not runnable config for PostgreSQL, Spring Security, or any provider.

```yaml
row_classification_policy:
  policy_id: CASE-ROW-CLASSIFICATION-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: case-data-owner
  steward_role: data-classification-steward
  processing_activity_ref: ACT-CASE-SUPPORT

  taxonomy:
    numeric_levels:
      PUBLIC: 1
      INTERNAL: 2
      CONFIDENTIAL: 3
      RESTRICTED: 4
    unknown_label: REVIEW_REQUIRED
    unknown_access: RESTRICT_UNTIL_VERIFIED
    compartments:
      - IDENTITY
      - FINANCIAL
      - LEGAL_EVIDENCE

  classification_inputs:
    trusted_source_registry: required
    schema_and_field_categories: required
    client_provided_label_trusted: false
    source_revision_required: true
    classification_rule_version_required: true
    downgrade_approval: required
    restricted_field_update_requires_reclassification: true

  row_access:
    authenticated_actor: required
    tenant_scope_from_backend: required
    case_relationship_check: required
    approved_purpose_required: true
    classification_and_compartment_check: required
    lifecycle_state_check: required
    field_projection_by_action: required
    read_summary_and_read_raw_separate: true
    export_and_train_permissions_separate: true
    unknown_context_action: DENY

  enforcement:
    database_rls: required_for_scoped_serving_roles
    elevated_roles_in_application: forbidden
    transaction_local_context: required
    pooled_connection_leak_tests: required
    native_query_and_view_review: required
    service_api_policy_checks: required
    direct_sql_to_end_user: forbidden

  lifecycle:
    retention_policy_ref: CASE-RETENTION-POLICY
    hold_registry_check: required
    deletion_ledger_ref: CASE-DELETION-LEDGER
    downstream_label_propagation: required
    derived_copy_reconciliation: required
    backup_restore_reclassification_gate: required
    stale_event_replay_guard: required

  evidence:
    no_raw_pii_in_policy_audit: true
    policy_and_classification_revision_required: true
    per_target_verification: required
    pending_unknown_states_visible: true
    synthetic_negative_tests: required

  governance:
    approval_ref: null
    reviewer_roles:
      - privacy-owner
      - security-owner
      - database-owner
    last_review_ref: null
```

### Reading it accurately

- `approval_ref: null`: not yet approved.
- `database_rls` is a requirement needing mapping to actual DBs and roles; it does not enable policies by itself.
- `transaction_local_context` is not trustworthy when principals can run arbitrary SQL.
- `unknown_context_action=DENY` requires business handling that avoids losing mandatory events/audits.
- `downgrade_approval` protects label decisions yet does not automatically verify old versions/copies.
- `derived_copy_reconciliation` needs targets, retries, evidence, and owners.
- `numeric_levels` do not replace compartments, purpose, assignment, or retention.

## 35. JSON Schema: label update event without raw content

A classification event should carry metadata needed for synchronization rather than dumping the entire record.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RowClassificationEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "eventRef", "tenantRef",
    "recordRef", "sourceRevision", "classificationRevision",
    "classificationLevel", "ruleRef", "policyRef",
    "effectiveAt", "reasonCode"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "maxLength": 80},
    "tenantRef": {"type": "string", "maxLength": 80},
    "recordRef": {"type": "string", "maxLength": 80},
    "sourceRevision": {"type": "integer", "minimum": 1},
    "classificationRevision": {"type": "integer", "minimum": 1},
    "classificationLevel": {
      "enum": ["INTERNAL", "CONFIDENTIAL", "RESTRICTED", "REVIEW_REQUIRED"]
    },
    "compartmentRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 12,
      "items": {"type": "string", "maxLength": 64}
    },
    "ruleRef": {"type": "string", "maxLength": 80},
    "policyRef": {"type": "string", "maxLength": 80},
    "effectiveAt": {"type": "string", "format": "date-time"},
    "reasonCode": {
      "enum": [
        "SENSITIVE_FIELD_DETECTED",
        "SOURCE_RECLASSIFIED",
        "OWNER_REVIEW_APPROVED",
        "PURPOSE_REVIEW_REQUIRED"
      ]
    }
  }
}
```

### Limitations

- Schema blocks extra fields **only when an enforcing validator runs**.
- `format` may be annotation or assertion depending on validator config.
- Schema does not authenticate actor/tenant/source ownership.
- `classificationLevel` omits `PUBLIC` in the illustrative event; publication/downgrade requires a separate workflow with dedicated approval. This is an **illustrative design choice**, not a standard.
- The event does not prove record content was classified accurately; rule/source evidence is required.
- Consumers must verify source revision/ordering before updating downstream.
- Never log raw rejected events or sensitive identifiers on schema failure.

## 36. Python: simulating decisions by label, tenant, assignment

This snippet uses synthetic data to illustrate a **policy decision function**, not a production authentication service.

```python
from dataclasses import dataclass
from enum import Enum

class Level(int, Enum):
    PUBLIC = 1
    INTERNAL = 2
    CONFIDENTIAL = 3
    RESTRICTED = 4

@dataclass(frozen=True)
class Actor:
    tenant_ref: str
    clearance: Level
    assigned_case_refs: frozenset[str]
    allowed_purposes: frozenset[str]
    compartments: frozenset[str]

@dataclass(frozen=True)
class ClassifiedRow:
    tenant_ref: str
    case_ref: str
    level: Level
    compartment: str
    state: str

def allow_case_summary(
    actor: Actor,
    row: ClassifiedRow,
    purpose: str
) -> bool:
    if row.state != "ACTIVE":
        return False
    if actor.tenant_ref != row.tenant_ref:
        return False
    if row.case_ref not in actor.assigned_case_refs:
        return False
    if purpose not in actor.allowed_purposes:
        return False
    if actor.clearance.value < row.level.value:
        return False
    if row.compartment not in actor.compartments:
        return False
    return True

user = Actor(
    tenant_ref="TENANT-TEST-A",
    clearance=Level.CONFIDENTIAL,
    assigned_case_refs=frozenset({"CASE-TEST-101"}),
    allowed_purposes=frozenset({"APPROVED_SUPPORT"}),
    compartments=frozenset({"SUPPORT"})
)

assigned = ClassifiedRow(
    tenant_ref="TENANT-TEST-A",
    case_ref="CASE-TEST-101",
    level=Level.CONFIDENTIAL,
    compartment="SUPPORT",
    state="ACTIVE"
)

restricted = ClassifiedRow(
    tenant_ref="TENANT-TEST-A",
    case_ref="CASE-TEST-101",
    level=Level.RESTRICTED,
    compartment="IDENTITY",
    state="ACTIVE"
)

other_tenant = ClassifiedRow(
    tenant_ref="TENANT-TEST-B",
    case_ref="CASE-TEST-101",
    level=Level.INTERNAL,
    compartment="SUPPORT",
    state="ACTIVE"
)

assert allow_case_summary(
    user, assigned, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, restricted, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, other_tenant, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, assigned, "UNAPPROVED_ANALYTICS"
)
```

### Why the example is incomplete

- `Actor` is a fixture; production must authenticate and pull relationships/purposes from trusted sources.
- An `assigned_case_refs` set can grow stale after revocation; real-time/version checks are needed per risk.
- A single compartment string does not represent complete real-world policies.
- Omits legal holds, field masking, bulk exports, row-existence side channels, and data owner exceptions.
- Includes no RLS or DB role/connection context checks.
- Includes no enforcement across caches/search/analytics/processors.
- Boolean `True` does not prove bytes were served within scope; execution evidence and tests are required.
- This test models only `read_summary`; do not reuse it for `export_raw` or `train_model`.

## 37. Row classification and retention are separate dimensions

A `RESTRICTED` label does not by default mean retaining data longer or shorter; retention must be based on **purpose, processing activity, effective obligations, start triggers, holds, and copy types**. Conversely, an `INTERNAL` record must not be kept forever just because it lacks direct sensitive info.

| Component | Decision | Example |
| --- | --- | --- |
| Row classification | Sensitivity level/compartments | `RESTRICTED` + `IDENTITY` |
| Access state | Which actor/action can be served? | Assigned verifier only |
| Business retention | Until when is there basis to retain? | Per purpose end + approved rules |
| Hold/exception | Temporarily preserved for specific obligation? | Evidence case hold |
| Derived-copy retention | Do indexes/features/exports have separate limits? | OCR cache and BI export |
| Backup retention | How long are recovery copies kept? | Per backup window/lock |
| Audit-evidence retention | Until when are decision/check events kept? | Metadata per separate policy |
| Deletion state | Which targets have been processed? | Primary verified; backup pending |

### Never use one column for everything

A field `classification_level=4` does not prove a record is under legal hold. A field `deleted=true` does not prove attachments, search caches, and backups were purged. Model dimensions separately, while **composing them into policy decisions before reading, exporting, or deleting**.

## 38. Deletion under row classification

When a record's purpose ends or a valid handling request arrives, consider these steps:

1. **Authenticate request and subject/tenant scope**.
2. **Identify exact record**, source revision, and classification.
3. **Evaluate retention and holds**, avoiding deleting data under active preservation obligations.
4. **Restrict serving/egress** once no longer permitted for use.
5. Generate a **deletion manifest** covering primary row, fields, attachments, derived objects, indexes, exports, and provider copies.
6. Process each target with authorized workloads, idempotency, and retries.
7. Update **tombstone/source revision** to prevent stale CDC/replays.
8. Verify database rows/partitions/versions per DB semantics and verifier privileges.
9. Reconcile feature stores, OCR/RAG, BI, caches, logs, and test copies.
10. Account for backups/immutable retention and restore gates.
11. Record per-target outcomes, clearly stating `pending`/`unknown`/`hold`.
12. Close scope when criteria are met, rather than relying on a single boolean.

### Row deletion spans data and relationships

A `DELETE FROM case_records WHERE record_id = ...` can:

- Omit the tenant condition.
- Be blocked by foreign keys/triggers or cascade too broadly.
- Delete business headers while leaving attachments and free text behind.
- Orphan indexes/exports.
- Lose metadata needed to locate versions/copies.
- Ignore audits/legal holds.
- Leave backups untouched.
- Fail to protect against restore/replay.

**Do not use bare SQL deletes from an unverified external request to claim data lifecycle completion.** Use authorized lifecycle workflows, manifests, and verification.

## 39. Deletion manifests and classification-aware propagation

Illustrative manifest:

```yaml
row_deletion_manifest:
  schema_version: 1
  deletion_request_ref: DEL-ROW-DEMO-104

  scope:
    tenant_ref: TENANT-DEMO-A
    record_ref: RECORD-DEMO-104
    subject_ref: SUBJECT-DEMO-04
    source_revision: 23
    classification_ref: RESTRICTED
    compartment_refs: [IDENTITY]
    purpose_ref: CASE_VERIFICATION
    policy_ref: CASE-RETENTION-V3

  eligibility:
    decision: ELIGIBLE
    hold_review_ref: HOLD-CHECK-DEMO-104
    authorized_owner_ref: OWNER-DEMO

  targets:
    - target_ref: primary_case_row
      operation_state: EXECUTED
      verification_state: VERIFIED
    - target_ref: restricted_identity_attachment
      operation_state: REQUESTED
      verification_state: PENDING
    - target_ref: case_search_index
      operation_state: EXECUTED
      verification_state: VERIFIED
    - target_ref: ocr_feature_store
      operation_state: RECONCILING
      verification_state: PENDING
    - target_ref: analytics_csv_export
      operation_state: RECIPIENT_REVIEW
      verification_state: UNKNOWN
    - target_ref: approved_processor_copies
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: immutable_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: data-lifecycle-owner
```

The sample contains only synthetic metadata, no real PII. **`Primary verified` does not mean all copies are deleted.** `UNKNOWN` is a state requiring investigation rather than `VERIFIED`.

### Manifest/evidence classification

Even without raw bodies, `subject_ref`, `record_ref`, and the fact a restricted case exists can link to a person. Audits/manifests must also be classified, access-restricted, and given reasonable retention.

## 40. Reclassification across multiple targets

A label change from `CONFIDENTIAL` to `RESTRICTED` can impact:

- API endpoints and field DTOs.
- RLS policies/role context, if inline labels are used.
- Materialized views and cache keys.
- Search index/filter metadata.
- Analytics/BI extracts.
- Online/offline feature stores.
- OCR/RAG vectors and chunk ACLs.
- Queue consumers and CDC materializations.
- External processors/recipients.
- Backups and pre-serving restore policies.
- Developer/test cloned data.
- Logs/traces that previously captured raw data.

```mermaid
flowchart TD
  SRC["Source record revision N"] --> CLASS["Authoritative classification decision"]
  CLASS --> REG["Row metadata/version registry"]
  REG --> API["API / DB policy enforcement"]
  REG --> EV["Durable event + lineage"]
  EV --> IDX["Search / RAG / OCR"]
  EV --> BI["Analytics / BI / exports"]
  EV --> FEAT["Feature store / model datasets"]
  EV --> PROC["Processors / recipients"]
  EV --> CACHE["Cache / materialized views"]
  EV --> BK["Backup restore ledger"]
  API --> VERIFY["Verification per scope"]
  IDX --> VERIFY
  BI --> VERIFY
  FEAT --> VERIFY
  PROC --> VERIFY
  CACHE --> VERIFY
  BK --> VERIFY
  VERIFY --> STATE{"All required outcomes known?"}
  STATE -- "No" --> PEND["Pending / unknown / retry / owner"]
  STATE -- "Yes" --> CLOSE["Complete within verified scope"]
```

### Do not blindly copy every label to outputs

A model may generate a reviewed aggregate or a result with a different risk level than the source. Compute classification for the **output**, transformation evidence, and recipient rights instead of merely copying a string label. However, **never automatically downgrade** raw joins/copies without justification.

## 41. Caches and authorized views must bind to classification versions

Common leak paths include:

- Cache keys built solely from `record_id`, omitting tenant/purpose/authorization context.
- Redis caches holding full raw entities while new APIs return masked data.
- Old search indexes failing to update labels.
- HTTP response caching shared across roles.
- ORM second-level caches sharing data across tenants.
- BI views materialized under privileged service-admin rights.
- Sessions holding raw rows prior to revocation.
- Download links/exports surviving after classification escalates.

### Principles

1. Caches store only **exact output scope** and prevent reuse across non-equivalent audiences.
2. Tag cache entries with classification/source/policy versions or use reliable invalidation.
3. When a label escalates, pause raw serving until data paths update.
4. Do not treat cache TTL as a revocation mechanism when immediate access termination is required.
5. Scope export/read links by action, audience, and expiry.
6. Inspect old caches after policy migrations/restores.
7. Record outcomes when invalidation is received and verified, not just enqueued.
8. Test concurrent users/tenants/roles and token reuse.

**A DB query denied by RLS accomplishes nothing if the API returns previously cached raw data without rechecking permissions.**

## 42. Row classification in analytics, AI, and batch ETL

A pipeline often generates data copies:

```text
Primary DB rows
  -> CDC/event snapshot
  -> Raw lake zone
  -> Curated warehouse table
  -> BI view / CSV export
  -> Feature store / train-eval datasets
  -> Model output / RAG embedding / logs
```

**Primary DB RLS does not automatically propagate down the entire pipeline.** If ETL uses a privileged service account to copy raw data, require:

- Purpose-specific projections and row filtering right at the source where feasible.
- Verifiable source classification, tenant, and record/version refs.
- Dedicated access policies on output datasets.
- Schema allowlists, avoiding `SELECT *` or uninspected free-text dumps.
- Review of joins and small-cell disclosure.
- Separate rights for `read_summary`, `read_raw`, `train`, `export`, and `share`.
- Copy/recipient/processor inventory and retention.
- Revision/tombstone propagation and idempotent reprocessing.
- Privacy-specific evaluation of derived model/inference outputs.
- Backup/restore gates preventing reintroduction of deleted/restricted data.

### Labels of model outputs

A `risk_score` linked to `subject_ref` can be **personal-related derived data**. It requires its own classification, access, purpose, retention, and correction/deletion impact. Do not infer from "this is a prediction, not a database input" that no PII is involved.

## 43. Logs and audits for row classification

An improperly configured DB audit/trace may log:

```text
SELECT * FROM cases WHERE email='real.person@...'
Bind params: identity_number=...
Policy failure: rejected raw message=...
```

This creates PII storage outside schema/row classification.

### What audit metadata should answer

- Which actor/workload requested the action?
- Which tenant/resource/record refs?
- Purpose, policy version, and classification revision?
- Decision `ALLOW`/`DENY`/`REVIEW_REQUIRED`?
- Which reason code?
- Did execution take place?
- Target/output scope and recipient?
- Version at check time and at serving time?
- On which targets was verification achieved?
- Any `pending`/`unknown` or exceptions?

### Example

```json
{
  "eventType": "classified_row_access_decision",
  "eventRef": "AUDIT-ROW-DEMO-104",
  "actorRef": "ACTOR-DEMO-08",
  "tenantRef": "TENANT-DEMO-A",
  "recordRef": "RECORD-DEMO-104",
  "action": "read_summary",
  "purposeRef": "APPROVED_SUPPORT",
  "classificationRef": "RESTRICTED",
  "classificationRevision": 11,
  "sourceRevision": 23,
  "policyRef": "CASE-ROW-CLASSIFICATION-V1",
  "decision": "DENY",
  "reasonCode": "CASE_RELATIONSHIP_MISSING",
  "executionState": "NOT_EXECUTED"
}
```

Never log `summary`, raw OCR, rejected payloads, SQL bind values, or signed URLs in audits. **Labels and refs in audits can still be sensitive** and require dedicated permissions and retention.

## 44. Positive, negative, and invariant testing

A test confirming only that user A can view row A **is insufficient**. Test denied cases, transitions, propagation, and concurrent usage.

### Proposed invariants

1. No valid actor -> cannot read row.
2. Wrong tenant -> cannot read, update, delete, or infer existence.
3. `unknown`/`review` label -> not served as ordinary raw data.
4. Matching clearance without case assignment -> deny.
5. Assigned without approved purpose -> deny.
6. Summary permission does not expose raw fields/attachments.
7. No ordinary actor can downgrade authoritative labels.
8. Higher classifications cannot be overwritten by stale events.
9. New source revisions must pair with matching labels or quarantine state.
10. Reclassification invalidates cached/export paths.
11. Rows under hold are not deleted against authority.
12. Deleted rows do not reappear via CDC/backup restores.
13. Audits do not store raw row content.
14. Denied access does not leak out-of-scope record existence.
15. Privileged/bypass roles are not used as default application DB logins.
16. Verified targets do not speak for unchecked copies.

### Multi-layer testing model

- Unit policy engine tests.
- Integration DB RLS tests under real roles.
- API authorization and serialization tests.
- ORM native query/projection tests.
- Connection pooling/transaction context tests.
- Search/BI/feature/RAG copy tests.
- Retention/deletion/restore pipeline tests.
- Synthetic canary end-to-end tests.

## 45. Row classification test matrix

| Scenario | Expected result |
| --- | --- |
| `INTERNAL` row, actor with valid tenant and purpose | May `ALLOW` per action/assignment. |
| `RESTRICTED` row, actor with only `INTERNAL` clearance | `DENY`. |
| Actor with `RESTRICTED` clearance yet unassigned | `DENY`. |
| Tenant B requests tenant A record | `DENY`; avoid existence leaks. |
| Missing `tenant context` in RLS query | Returns no protected rows. |
| Unparseable UUID in tenant context | Fails safe; does not widen access. |
| App role is superuser/`BYPASSRLS` | Architecture/credential control fails. |
| RLS running under table owner without `FORCE` | Review bypass semantics. |
| View/security-definer query bypasses role | Integration test catches it. |
| Pool tenant A -> tenant B reuses connection | No leakage of A context/rows. |
| Transaction rollback and retry | Context does not bleed across transactions. |
| Async task loses trusted context | Denies/retries properly; never uses another tenant. |
| Raw SQL omits `WHERE tenant` | DB RLS still enforces by role. |
| App service credential lets users run arbitrary SQL | Test fails; do not trust custom GUC. |
| Analyst holds `SELECT` on raw table | No grant violating policy. |
| Summary-authorized user runs `SELECT *` raw | Projection/field policy blocks. |
| ORM eager-loads restricted attachment | Does not serialize raw out of scope. |
| Classifier incomplete on new row | `QUARANTINED`/`REVIEW_REQUIRED`. |
| Client sends `PUBLIC` label for OCR | Does not lower authoritative classification. |
| Update adds `identity_number` | Label/serving updated safely. |
| Unapproved downgrade | `DENY` and audit. |
| Duplicate/out-of-order classification event | Does not downgrade newer version. |
| Tombstone revision newer than stale CDC | Does not recreate row. |
| Using `MAX(level)` on multi-compartment join | Compartment review still mandatory. |
| Single-subject aggregate group | Disclosure review; not auto-`public`. |
| Multiple aggregate queries enabling differencing | Query/publish risk review. |
| Client-supplied `ROW CLASSIFICATION` field in JSON | Not authoritative. |
| Raw field inside nested array | Schema detection/evaluation. |
| Restoring snapshot taken before reclassification | Current labels/revocations apply. |
| High-role cached response served to low role | No leakage. |
| CSV exported before revocation | Copy inventory/recipient handling. |
| Online feature store deleted, offline remains | `Pending`, not `all deleted`. |
| RAG retrieval fetches restricted chunk | Tenant/row/compartment authz before prompt. |
| Active legal hold | Not purged against decision. |
| Hold service timeout | Do not treat as no hold. |
| SQL delete omits tenant filter | Deny/authorized workflow and scope check. |
| Audit log has full SQL binds/PII | Logging policy test fails. |
| Classification policy revision changes | Drift/re-evaluation triggered. |
| Verifier lacks permission to observe target | `UNKNOWN`, not `PASS`. |
| Processor returns `ACK RECEIVED` | Not treated as all copies processed. |
| RLS policy denies yet service cache returns data | Test fails. |
| Synthetic record contains embedded canary | Absent from unauthorized sinks. |

### Avoiding false-security tests

- Test RLS using `app_case_reader`/realistic logins, not the `postgres` superuser.
- Test `SELECT`/`INSERT`/`UPDATE`/`DELETE`, count queries, `UPDATE ... RETURNING`, and stored functions.
- Test concurrent connections and async/reactive transitions.
- Test named roles and credential scopes rather than "mocking" all permissions.
- Test with **synthetic test tenants/records**, not real people's raw data.
- Test output field projections/serializers, logs/traces, and exports.
- Record versions/capture methods, not just `passed=true`.

## 46. Synthetic canary for row classification

Fixture representing no real person:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "recordRef": "RECORD-TEST-104",
  "caseRef": "CASE-TEST-104",
  "sourceRevision": 8,
  "classificationLevel": "RESTRICTED",
  "compartmentRefs": ["IDENTITY"],
  "syntheticContact": "row-test-user@example.test",
  "syntheticNote": "SYNTHETIC_ROW_CLASS_CANARY_4T8",
  "fakeCredential": "FAKE_ROW_TOKEN_4T8",
  "state": "ACTIVE"
}
```

### Assertions

```text
GIVEN a RESTRICTED record in tenant A
WHEN tenant B attempts read/update/export
THEN DENY with no cross-tenant body or existence leakage

GIVEN a CONFIDENTIAL assigned case
WHEN assigned agent requests summary for APPROVED_SUPPORT
THEN only approved fields are returned
 AND raw identity note is not serialized or logged

GIVEN row label has sourceRevision=8
WHEN sourceRevision=9 introduces restricted content
THEN row cannot be served with stale low classification
 AND classification workflow must reconcile version 9

GIVEN a client sends classification=PUBLIC in JSON payload
WHEN server persists a classified row
THEN authoritative classification is independently resolved
 AND client cannot downgrade the record

GIVEN policy downgrade event revision 7 arrives after revision 10
WHEN derived index processes event
THEN older event cannot replace active label revision 10

GIVEN an old backup contains record revision=8
 AND deletion ledger has tombstone revision=9
WHEN restore gate runs
THEN row is not served/reindexed before reconciliation

GIVEN a test record contains SYNTHETIC_ROW_CLASS_CANARY_4T8
WHEN logs/BI/exports/caches/AI retrieval are inspected
THEN raw canary appears only in authorized test data paths
 AND never in prohibited sinks
```

### Conclusion limits

Not seeing a canary in one log index does not prove all backups/offline exports are clean. Record **test version, principal, tenant, policy revision, source revision, action, output scope, sinks, and timestamp**. Side channels and re-identification require additional reviews beyond canaries.

## 47. On database restore: reapplying current labels and permissions

Backups may hold data and classifications **prior** to a record being restricted, deleted, or escalated.

### Runbook

1. Restore snapshot into an isolated environment.
2. Verify database schema, roles, RLS, encryption, and policy versions.
3. Load authoritative classification/deletion/access-revocation ledger **not solely from the old snapshot**.
4. Reapply current labels, tenant relationships, purpose restrictions, and tombstones.
5. Check legal hold/retention conditions.
6. Invalidate/rebuild search, caches, materialized views, and feature/RAG/indexes.
7. Test RLS under realistic roles and connection contexts.
8. Test that synthetic deleted/reclassified rows are not wrongly served.
9. Do not open APIs/exports/training until the release gate approves.
10. Audit the restore run and watch for stale CDC replays post-release.
11. Clean up test/restore copies, logs, and credentials with TTL.
12. Record `UNKNOWN` if other processors/backups could not be verified.

**Technical restore success does not mean classification and privacy lifecycles have been restored to current policy.**

## 48. Reclassification/backfill when adopting on legacy data

A running system may add classification columns after years of operation.

### Migration issues

- Existing records lack labels.
- Free text/JSON/attachments are hard to inspect automatically.
- Multiple tenants/compartments share tables.
- Some datasets were exported long ago.
- Prior roles and queries relied on `SELECT *`.
- Materialized views and search indexes lack labels.
- CDC event schemas lack classification versions.
- DB migrations/ETL run with elevated credentials.
- Computing labels across huge tables consumes resources.
- Backfills can cause locks/performance regressions.
- Old backups hold legacy schemas/labels.
- Unclear which records already exceeded purpose/retention.

### Phased rollout

1. Inventory tables, fields, records, copy paths, owners, purposes.
2. Define taxonomy/rules/source precedence and approvals.
3. Add metadata/registry defaulting to `REVIEW_REQUIRED`, not `PUBLIC`.
4. Create restricted read paths for unclassified rows.
5. Run batched backfills with idempotency and source revisions.
6. Quarantine records needing manual review; do not expose raw on dashboards.
7. Add/test row-level policies with roles and realistic negative tests.
8. Switch application queries to projections and purpose-specific APIs.
9. Synchronize versioned labels to search/BI/feature/processors.
10. Monitor data quality, unknown labels, and classification lag.
11. Audit deletion/retention/backup restores and drift.
12. Phase permission cutovers with a rollback plan that never reopens unauthorized access.
13. Put policies into CI/change reviews and train teams.
14. Assess old exports/copies; never claim "all data protected" without sufficient inventory.

### Setting the right default

Temporarily denying broad reads on unclassified rows is conservative, yet requires a **review, classification, and SLA process** so operations do not stall indefinitely simply for lack of an owner.

## 49. Performance, consistency, and operational cost

Row-level filtering, classification lookups, and audits can affect database latency.

### Issues

- Complex RLS predicates per row.
- Joins to large entitlement/case assignment tables.
- Missing indexes on tenant, classification, or record keys.
- Extra round-trips to external PDPs/classification registries.
- Stale attribute caches after grant revocation.
- Cardinality changes causing poor query plans.
- Bulk exports/training jobs scanning whole tables.
- Label backfills and index rebuilds adding load.
- Excessive row-level audit events generating PII-laden logs.
- Query result count and timing side channels.
- Row-level filtering in memory after loading raw data instead of in the DB.
- Misconfigured or high-overhead connection pool transaction setup.
- Differing RLS policies between primary and read replicas.
- Outbox/CDC backlogs delaying sink labels.

### Reducing risk without compromising policy

- Index trusted tenant/purpose/relationship keys suited to workloads.
- Use approved projections/materialized safe views per purpose.
- Cache decisions with proper scope/version/TTL and invalidate on revocation.
- Precompute classifications safely while tracking source revisions.
- Push tenant predicates early into queries/DB enforcement.
- Measure query plans using controlled synthetic/non-sensitive datasets.
- Separate bulk export/training actions from online reads.
- Run batched classification/reconciliation jobs with checkpoints.
- Never lower policy from `RESTRICTED` to `PUBLIC` solely to speed up queries.
- Audit bounded metadata; sample only when appropriate without losing mandatory events.
- Evaluate PDP/registry availability and fail-safe paths.

**Performance is an attribute to optimize after access and data invariants are defined**, never an excuse for wildcard access.

## 50. Monitoring and classification quality evidence

| Metric | Meaning |
| --- | --- |
| `row_classification_coverage` | How many records have labels from trusted sources? |
| `unclassified_rows_overdue` | `REVIEW_REQUIRED` rows past review deadline? |
| `classification_revision_lag` | How far do labels lag behind source changes? |
| `classification_conflict_count` | Disagreements among sources/rules? |
| `downgrade_approval_missing` | Downgrades lacking review/authority? |
| `restricted_row_access_denials` | Deny events by action/scope? |
| `cross_tenant_access_attempts` | Out-of-tenant attempts? |
| `db_roles_bypass_rls` | Elevated roles still on application paths? |
| `connection_context_leak_tests` | Connection-reuse tests failing? |
| `unsafe_select_star_findings` | Queries pulling unneeded raw fields? |
| `classification_mismatch_in_search` | Index labels stale compared to source? |
| `derived_copy_label_drift` | BI/feature/exports differing from authoritative labels? |
| `deleted_row_reintroduction_findings` | Backups/CDC rehydrating deleted data? |
| `row_policy_decision_errors` | Missing attributes, unavailable PDP? |
| `sensitive_fields_in_logs` | ORM/debug/traces logging raw PII? |
| `unsupported_bulk_exports` | Exports lacking approval/recipient? |
| `retention_or_hold_exceptions` | Overdue/held rows needing review? |
| `audit_evidence_gaps` | Incomplete decision/execution/target verification? |
| `classification_correction_backlog` | Label correction/quality demand? |
| `synthetic_canary_leak_findings` | Leaks into unauthorized sinks? |

### Caution when reading dashboards

High `DENY` counts may indicate attacks or broken workflows; low `DENY` counts prove nothing if callers use bypass roles. "100% rows labeled" also does not prove accuracy if everything defaulted to `INTERNAL`. Measure **source provenance, accuracy reviews, enforcement coverage, action scope, and exception lifespans**.

## 51. Incident response: row under-classified or read without authorization

Incident patterns:

- Restricted row classified as internal/public.
- Classifier missed PII in JSON/OCR.
- Client lowered label in payload.
- RLS applied wrong tenant context from connection pool.
- Service role with `BYPASSRLS` accidentally used in API.
- Analyst used direct DB access beyond need-to-know.
- Summary API serialized restricted attachment too.
- Cache/search/index used stale classification.
- Export dataset/CSV included out-of-scope fields/rows.
- Delayed reclassification event allowed raw serving.
- Backup restore reopened deleted/reclassified row.

### Runbook

1. Verify row/source version, tenant, current classification, and expected proper label.
2. Immediately block improper read/export paths; avoid hasty deletes when holds/obligations exist.
3. Record bounded incident metadata and evidence refs; never paste raw PII into broad tickets.
4. Identify principals, roles, APIs, queries, recipients, time windows, and potentially affected copies.
5. Inspect source rules/classifiers, schema drift, manual downgrades, and label-edit rights.
6. Evaluate DB roles/RLS bypasses, views/functions, connection pools, and ORM/serialization.
7. Fix authoritative labels and restrict current serving before downstream updates finish.
8. Reconcile caches/search/BI/feature/RAG, exports, processors, and backups.
9. For exposed secrets, coordinate revoke/rotate and access assessment.
10. Evaluate reporting/notification obligations per data, law, and contracts with authorized owners.
11. Run synthetic negative regression, concurrency, and restore tests.
12. Record per-target outcomes, `PENDING/UNKNOWN`, and residual risks.
13. Review root causes and update classification policies and IAM/SDLC.

**Updating one label to `RESTRICTED` fixes only source state.** If files were already exported or tokens leaked to logs, remediation must go further.

## 52. Common mistakes

1. **Treating row classification as RLS**, labeling without enforcing.
2. **Treating tenant RLS as sufficient**, omitting case assignment and purpose.
3. **Labeling only at table level**, ignoring mixed-sensitivity records.
4. **Labeling only at column level**, ignoring row-existence disclosure.
5. **Trusting client-sent labels**, creating downgrade bypasses.
6. **Missing label = `PUBLIC`**, failing open.
7. **Failing to separate sensitivity and compartments**, oversimplifying models.
8. **Comparing only numeric clearance**, ignoring relationships.
9. **`SUPPORT` role reading every case in a tenant**, violating need-to-know.
10. **Summary-authorized actors viewing raw OCR**, lacking field projection.
11. **Using `SELECT *`** in APIs/ORMs, loading unneeded raw fields.
12. **Joining without tenant keys**, leaking across tenants.
13. **Keeping first table's label after a join**, under-classifying outputs.
14. **Treating `GROUP BY` as anonymous**, ignoring small cells.
15. **Hashing emails and downgrading to public**, ignoring linkage.
16. **Not classifying inferred features/model outputs**, missing derived PII.
17. **Testing RLS as superuser**, creating false confidence in enforcement.
18. **Apps using `BYPASSRLS`/admin roles**, nullifying DB filters.
19. **Leaving custom GUC tenant context on pooled sessions**, leaking across requests.
20. **Assuming clients can safely pass `app.tenant_id`**, breaking trust boundaries.
21. **Not testing views/`SECURITY DEFINER`**, leaving function bypasses.
22. **Granting `UPDATE` on classification columns**, letting users downgrade themselves.
23. **Assuming `WITH CHECK` blocks all downgrades**, even when label columns are writable.
24. **Lacking optimistic revisions**, letting late events overwrite newer labels.
25. **Running async classifiers while making rows immediately public**, causing classification lag.
26. **Stale CDC replays recreating tombstoned rows**, lacking guards.
27. **Updating only DB labels**, ignoring caches/search/indexes.
28. **ORM eager-loading restricted attachments**, leaking through DTOs.
29. **Caches lacking tenant/role scope**, serving cross-tenant responses.
30. **Bypassing read-time authz via export/training jobs**, using shared privileged roles.
31. **Using analytics outside approved purpose**, lacking review.
32. **Assuming source RLS protects Parquet exports**, which is false.
33. **Dumping records into audit logs**, creating a new PII store.
34. **Using classification numbers for retention**, ignoring purpose/holds.
35. **Treating row deletion as purging all copies**, forgetting attachments/backups.
36. **Deleting source then restoring old backups**, re-serving rows.
37. **Lacking independent classification/deletion ledgers on restore**, losing newer policies.
38. **Skipping legal hold checks**, deleting preserved evidence.
39. **Logging only `success=true`**, lacking execution/verification scope.
40. **Treating processor `ACK RECEIVED` as completed**, lacking copy inventory.
41. **Not classifying notebook/BI datasets**, exceeding source permissions.
42. **Not versioning taxonomies/policies**, blocking decision reconstruction.
43. **No owner for unclassified rows**, leaving perpetual backlog.
44. **Downgrading after masking while old raw versions remain**, opening wrong access.
45. **Not checking free text/nested JSON**, causing detector false negatives.
46. **Treating zero DLP matches as zero PII**, overclaiming.
47. **Not testing rule/source conflicts**, picking latest timestamps blindly.
48. **RLS filters rows yet query counts/exceptions leak existence**, missing threat modeling.
49. **Software timing out and failing open**, leaking when PDP is unavailable.
50. **Claiming academic QA passed just because Markdown was written**, confusing technical authoring with content review.

## 53. Capstone exercise: row classification in a support and verification platform

Simulated system assets:

- **A — `customer_profiles`:** tenant, `subjectRef`, email, phone.
- **B — `support_cases`:** `caseRef`, status, owner, free-text note.
- **C — `case_messages`:** raw text, attachments, source revision.
- **D — `identity_documents`:** restricted ID document images and `objectRef`.
- **E — `ocr_results`:** text/fields extracted from D.
- **F — `verification_results`:** status and separate purpose.
- **G — `classification_registry`:** label, compartment, policy/source revisions.
- **H — `case_assignments`:** users/teams/case relationships.
- **I — `api_roles` and DB RLS context:** tenant, classification clearance, roles.
- **J — `search_index`:** materialized case text/chunks.
- **K — `analytics_warehouse`:** KPI/BI datasets.
- **L — `feature_store`/RAG:** derived features and vector index.
- **M — `log/audit`:** traces, SQL events, authorization evidence.
- **N — `object_storage`:** attachments, versions, and exports.
- **O — `backup/restore`:** snapshots, PITR, and recovery copies.
- **P — `processor`:** OCR/AI/SaaS vendor.
- **Q — Governance:** retention, holds, deletion ledger, policy registry.

### Sequence of events

1. Case C101 is a simple schedule question, classification `INTERNAL`.
2. A user submits an ID photo D into case C102; OCR E extracts an identity number.
3. The app keeps `classification=CONFIDENTIAL` on B because no classifier callback ran yet.
4. Backend accepts user-supplied JSON `"classification":"PUBLIC"`.
5. Support agent `TENANT-A` holds `CONFIDENTIAL` role; API checks `tenant_id` properly yet omits case assignment check.
6. Application DB role holds `BYPASSRLS` to "avoid migration errors".
7. Connection pool keeps `app.tenant_id` in session; tenant B's request reuses it.
8. API returns `CaseEntity`; ORM loads D/E too despite needing only status.
9. K builds reports using `SELECT *` and joins `subject_ref` without tenant keys.
10. J stores source label only at index time; G escalated the label yet J never received the event.
11. L stores derived `risk_score`, unclassified.
12. A query `GROUP BY district, age` produces a group of exactly one person.
13. Data owner ends purpose for D/E and approves deletion if no holds apply.
14. N holds old object versions; O holds backups pre-deletion.
15. Processor P only ACKs `REQUEST_RECEIVED`.
16. Restore of O opens API before applying Q deletion ledger and classification revisions.
17. The team claims "RLS is on and emails are masked, so the whole system is safe".

### Practice tasks

1. Build level/compartment taxonomy for rows A–F, source refs, and owners.
2. Document differences between table/column/row classification and business records.
3. Design schema G with revisions, policy refs, provenance, and effective times.
4. Fix trust boundary: client classification is only a hint, never authoritative.
5. Design RLS/tenant context for I, eliminating `BYPASSRLS` in the app.
6. Build an actor/action/tenant/assignment/purpose/clearance matrix.
7. Handle connection pooling and transaction boundaries.
8. Separate `read_summary` and `read_document` via projections/DTOs.
9. Design classification propagation to J/K/L/N/P.
10. Evaluate joins/aggregates and small-group inference.
11. Handle classification lag, source revisions, and stale CDC.
12. Build retention/deletion manifest for D/E without wrongfully deleting F.
13. Design restore gate for O and reconciliation with P.
14. Write audit events without raw OCR/emails/tokens.
15. Run at least three positive, ten negative, and one canary test.
16. Write a conclusion report covering scope, pending items, and limitations.

### Reference solution guide

| Issue | Mitigation | Why |
| --- | --- | --- |
| B labeled low while D/E restricted | Review business aggregate and restrict serving before reconciliation | Row labels must follow source content and relations. |
| Client sends `PUBLIC` | Reject/untrusted hint; server decides | Prevent downgrades. |
| Same-tenant agent unassigned | ReBAC/ABAC + API/DB policy | Clearance alone is insufficient. |
| `BYPASSRLS` role in app | Switch to scoped DB login and least privilege | RLS does not enforce if bypassed. |
| Connection pool retains tenant setting | Transaction-local verified context | Prevent cross-tenant leaks. |
| ORM eager-loads D/E | DTO projections and separate authorized endpoints | Minimize reads/serialization. |
| K uses `SELECT *`/joins lacking tenant | Purpose-specific projections and proper keys | Avoid raw data and cross-tenant joins. |
| J stale label | Source-revision-aware reclassification + invalidation | Stop serving under old labels. |
| L inferred risk score | Classify derived output, purpose, and retention | Derived data remains linkable. |
| Aggregate cohort=1 | Disclosure review, suppression/query controls | Not automatically anonymous. |
| D/E eligible for deletion | Manifest + target-specific cleanup, hold checks | Lifecycle protection. |
| F still has purpose | Retain under F's policy | Avoid deleting valid outputs. |
| N/O old versions | Controlled pending + restore ledger gate | Do not pretend all copies are purged. |
| P ACKs request | `PENDING` until contract evidence arrives | Receipt differs from verification. |
| M raw logs | Schema allowlist, no bind/raw content | Logs are copies too. |
| Security says RLS+mask suffices | Multi-layer/negative/copy tests | Enforcement extends beyond RLS. |

**Three positive tests:** Assigned support agent reads safe status of a case with valid tenant/purpose; authorized verifier reads raw document within scope; classification worker escalates label and downstream J stops serving stale version after reconciliation.

**Ten negative tests:** Cross-tenant `record_id`; unassigned agent in same tenant; client sending `PUBLIC`; RLS running under `BYPASSRLS` role; connection pool tenant leak; ORM serializing D/E; unapproved label update; delayed CDC downgrading label; K joining wrong tenant; single-person group aggregate; cross-tenant RAG; raw SQL bind values in logs; D/E deleted yet O restore resurrects; P ACK `RECEIVED` treated as `VERIFIED`.

**Canary:** `SYNTHETIC_ROW_CLASS_CANARY_4T8` appears only in authorized test data paths—never in summary DTOs, logs, unauthorized search/BI, out-of-contract processors, or restored serving after tombstone.

### Example report

```text
Scope: support case rows and restricted identity attachments.
Policy: CASE-ROW-CLASSIFICATION-V1 (example).
Source revisions: CASE-102 revision 23; label revision 11.

Verified in scoped tests:
- Client label cannot downgrade source classification.
- RLS with scoped application role denies tenant B.
- Case summary projection omits identity document content.
- Current label event is applied to selected search index.

Pending / limited visibility:
- Historical BI exports and model feature snapshots.
- Old attachment versions and immutable backup copies.
- Processor deletion/reclassification acknowledgment.
- Full restore regression and stale-event replay validation.
- All other cross-tenant consumers not yet tested.

Conclusion: CLASSIFICATION_CONTROL_RECONCILING.
No basis to claim ALL_COPIES_PROTECTED_OR_DELETED.
```

This is a **simulated scenario and result**, not audit evidence of a real production system.

## 54. Self-check questions

1. Are row classification and RLS the same mechanism?
2. Can tenant B read an `INTERNAL` row in tenant A just because its level is low?
3. May an actor with `RESTRICTED` clearance read all `RESTRICTED` rows without assignment/purpose?
4. Do free text, nested JSON, and derived fields inside a record need classification?
5. Should user-submitted `classification=PUBLIC` be trusted immediately?
6. Should an unlabeled row default to `public`?
7. Can tenant-based RLS serve as defense-in-depth for APIs?
8. Can a PostgreSQL role with `BYPASSRLS` bypass RLS policies?
9. Can a connection pool holding tenant context in a session leak across requests?
10. Does `WITH CHECK` automatically stop all classification downgrades if users can edit label columns?
11. Should summary DTOs avoid loading raw restricted fields when unneeded?
12. Can a `JOIN` make output more sensitive than the individual tables?
13. Can an aggregate table with a single-person group reveal private attributes?
14. Does masking email automatically make a row anonymous?
15. When escalating a source label, must existing caches/search/BI/exports be checked?
16. Does row classification level define business retention by itself?
17. Do source revisions/tombstones help guard against stale CDC replays?
18. Does deleting a primary row mean backup/processor copies are deleted?
19. Must restores reapply current labels and deletion ledgers before serving?
20. When a verifier lacks permission to inspect a target, should it report `VERIFIED`?
21. Can audit metadata still link to individuals and require retention?
22. Does a well-written SQL policy guarantee all app/service/admin paths are safe?
23. Does absence of a canary at one sink guarantee no data path leaks?
24. Must row/field authorization, purpose, and tenant isolation be combined?
25. Can technical QA be declared passed solely because Markdown contains full text?

**Answers:** Questions 1–3, 5, 6, 10, 14, 16, 18, 20, 22, 23, and 25 are **no**. Questions 4, 7–9, 11–13, 15, 17, 19, 21, and 24 are **yes**. The key point is treating **classification as managed metadata**, while permissions emerge from **multiple conditions and enforcement paths** backed by per-copy/target evidence.

## Key takeaways

**Row classification is record-level classification, not Row-Level Security.** Labels describe sensitivity levels, compartments, provenance, purposes, and constraints for a specific record; **RLS, IAM, application authorization, field projections, masking, export policies, and lifecycle controls** determine and enforce permitted operations. One table may hold `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, and `REVIEW_REQUIRED` records, yet **tenant, assignment, purpose, action, field scope, hold/retention, and classification version** must still be checked. Assign labels from **authoritative sources**, never trusting clients; use source/classification revisions, quarantine, and optimistic concurrency to prevent stale labels or unauthorized downgrades. In PostgreSQL, inspect DB roles, `BYPASSRLS`/owners, connection pooling, views/functions, and transaction-local contexts; **never treat a correct SQL policy as protecting the entire pipeline**. Whenever `JOIN`s, aggregates, OCR, BI, feature stores, RAG, or exports create derived data, evaluate **classification/lineage/access/retention of the derived copy**. Upon reclassification, revocation, expiry, or deletion, reconcile **caches, indexes, processors, versions, backups, and restore gates**; record `VERIFIED`/`PENDING`/`UNKNOWN` within exact scope without claiming everything is handled. The ultimate goal is **serving the right records and right fields to the right actors, for the right purposes, within the right timeframe, with matching protection and verifiable evidence**.
