# Full-Table Export

## 1. Opening Scenario: Needing Three Metrics, Dumping the Entire Learner Table

A learning platform provides a `"Quarterly Course Completion Rate"` report. Operations needs only `course_group`, `reporting_quarter`, and the count of completed learners. Yet to ship quickly, a developer runs `SELECT * FROM learning.learner_profile` joined with `assessment_result`, exports a CSV, uploads it to a shared drive, and computes totals inside a spreadsheet.

Alongside the needed columns, the CSV carries `learner_ref`, full names, emails, phone numbers, individual quiz scores, street addresses, exact enrollment timestamps, support notes, account statuses, and linkable metadata. Recipients needed aggregated metrics yet can now download complete personal profiles. When the SQL schema adds `guardian_phone` next week, the export automatically ships the new column with zero re-approval. Files sit backed up on drives, emailed across teams, and saved in notebooks for quarter-over-quarter comparison.

The hazard goes far beyond `"the file is too big"`. This is the **full-table export anti-pattern**: moving data out of governed source boundaries into external artifacts/copies **without locking down columns, rows, purpose, recipient authority, retention rules, and disposal proof**. Holding read rights to run operations never implies permission to dump every field to anyone.

Within the **Anti-pattern** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, learners design data classification and minimization policies from inventorying and sensitivity labeling to defining processing purpose and sharing scope; practicing masking, collection restriction, retention, deletion, and protecting logs, copies, and test data across the lifecycle. Accordingly, this lesson treats full-table exports as a **data lifecycle design flaw** rather than merely a SQL tuning issue.

### Learning Objectives

After this lesson, learners can:

1. Spot variants including `SELECT *`, `findAll()`, `COPY table TO`, ORM full-entity serialization, raw backups repurposed as reports, debug dumps, and bulk API/BI downloads.
2. Distinguish source read rights, governed query privileges, export permissions, sharing rights, and external processing purposes.
3. Author data contracts specifying **field allowlists, row scope, aggregation grain, recipients, purpose, retention, owner, classification, and policy version**.
4. Enforce tenant/subject authorization pre-query, source-side projections, purpose filters, and drift gates for new columns.
5. Design aggregate reports with small-cell suppression and privacy checks—never assuming every aggregate is automatically anonymous.
6. Handle throughput, snapshot consistency, streaming/pagination, and avoid creating untracked intermediate copies or verbose logs.
7. Govern export artifacts across object storage, signed URLs, IAM, encryption, TTLs, audits, vendor contract terms, and deletion.
8. Draft illustrative SQL, Java/Spring Boot, and policy gates alongside acceptance tests, metrics, incident runbooks, and remediation plans.

**Concise rule:** Systems should **collect, query, and transfer strictly the data required for an approved purpose, authorized recipient, and bounded duration**, even when the source database stores much more.

## 2. What Counts as a "Full-Table Export"?

### 2.1. SQL Full-Table Dump

```sql
-- Anti-pattern: missing column allowlist, row scope, and purpose.
SELECT *
FROM learning.learner_profile;
```

Lacking `WHERE` filters or column projections, the query reads the entire table; downstream tools dump CSV, Parquet, or SQL files. `SELECT *` is not universally forbidden—it may belong inside controlled backup/restore jobs. The anti-pattern lies in **pulling excessive or out-of-scope data for a given workflow**.

### 2.2. ORM Full-Entity Serialization

```java
// Anti-pattern when serving a report or API needing only select summary fields:
return learnerRepository.findAll();
```

ORM entities absorb future schema columns, associations, and lazy-loaded relations; serializers quietly include sensitive fields in JSON/CSV outputs. Even renamed methods like `findAll` still leak full tables when queries stay unbounded.

### 2.3. Overbroad Batch ETL

A job running `extract: table=learner_profile` → `staging: all columns` → `transform: select three columns` hauls raw fields through staging buffers, object buckets, logs, and connectors before pruning them. **Dropping columns at the final transform leaves upstream raw copies lingering.**

### 2.4. Self-Service BI Downloads

An analyst holding warehouse read access clicks `"Download all rows"` inside a dashboard to build a pivot table. While widgets display three summary metrics, exports pull drill-down raw rows or hidden fields. Viewing aggregated UI charts does not authorize downloading raw rows.

### 2.5. Debugging and Support Dumps

To investigate one student's defect, support queries `SELECT *` over the entire table and mails the dump to a vendor. The purpose was a single ticket, yet scope ballooned enterprise-wide across unrelated people.

### 2.6. "Temporary" Test or Migration Clones

To test migrations or reproduce bugs, entire production snapshots load into dev/staging clusters. Despite a `test_data` label, copies stay production-derived personal data lingering indefinitely inside CI archives or laptops.

### 2.7. Bulk Export APIs

`GET /admin/export/users` validates `ROLE_ADMIN` without verifying tenant bounds, requested fields, purpose, recipient, or row caps. Administering one feature never authorizes downloading every learner's full profile.

### 2.8. Valid Backups vs. Misuse

Full physical or logical backups may be mandatory for DR, integrity, continuity, or legal preservation—under strict scope, authZ, encryption, access, retention, and restore rules. **Never hijack a DR backup as a shortcut feed for BI or partner reports** merely because the file sits ready.

## 3. Why Is This a Data-Protection Anti-Pattern?

### 3.1. Violates Data Minimization

Reports needing `completion_count` haul emails, street addresses, notes, and individual scores. Excess fields bloat exposure footprints, compliance review overhead, and cleanup complexity once purpose expires.

### 3.2. Widens Attack Surfaces

Databases sit behind network controls, IAM, and row policies; CSVs emailed or dropped onto drives spread across readers, caches, and inconsistent retention schedules. Every export spawns a distinct data asset carrying its own threat surface and owner.

### 3.3. Purpose Creep Risk

Staff holding `SELECT` to run daily operations lack automatic authority to pipe raw profiles into marketing, LLM prompts, or external research. **Permission to read sources ≠ permission to redistribute.**

### 3.4. Silent Schema Drift

Adding `guardian_phone` causes `SELECT *` and reflection CSV serializers to leak the new column immediately with zero exporter edits. Explicit allowlists paired with schema contracts flag changes for review upfront.

### 3.5. Linkability Risk

Even after stripping `name`, combining exact timestamps, courses, locations, grades, or stable hashes uniquely singles out learners. Full dumps hand recipients rich auxiliary columns ready for external joins.

### 3.6. Breaks Retention and Deletion Execution

When accounts expire or users exercise erasure rights, live DBs delete rows while historical exports sit intact in vendor folders, inboxes, and backups. Missing lineage, owners, and disposition tracking make proving disposal impossible.

### 3.7. Cost, Performance, and Availability Hit

Dragging millions of rows strains CPU/IO, lags replicas, balloons JVM heaps, saturates networks, and spikes storage bills. Critically, **swapping `SELECT *` for `Stream` solves zero privacy risk** if all fields and rows still ship.

### 3.8. Governance Drift

A `"one-time export"` hardens into a weekly recurring cron job devoid of documented purpose or expiry. Staff rotate away, leaving orphaned copies nobody dares delete. Audits and incident response stall.

## 4. Data Categories, Classification, and Access Rights

### 4.1. Categories Differ From Sensitivity Labels

Categories identify content semantics (`PII_CONTACT`, `ACADEMIC_RECORD`, `AUTH_SECRET`, `SUPPORT_FREE_TEXT`, `TELEMETRY`), whereas labels mark impact/protection levels (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` under an illustrative taxonomy). One table houses mixed categories, rendering table-level tags too coarse for projections.

### 4.2. Example Field Inventory

| Field | Category | Needed for quarterly completion report? | Risk / note |
|---|---|---|---|
| `learner_ref` | `PII_ACCOUNT` | No if aggregated by group | Stable linkable ID |
| `email` | `PII_CONTACT` | No | Contact / direct ID |
| `full_name` | `PII_ACCOUNT` | No | Direct identifier |
| `guardian_phone` | `PII_CONTACT` | No | Third-party / guardian data |
| `course_group` | `LEARNING_CONTEXT` | Yes | Rare-cohort QI risk |
| `completion_state` | `ACADEMIC_RECORD` | Yes to count | Requires uniform `FINAL` rule |
| `completed_at` | `TEMPORAL_METADATA` | Quarter only | Exact timestamp stays linkable |
| `score` | `ACADEMIC_RECORD` | No | Personal academic result |
| `support_note` | `SUPPORT_FREE_TEXT` | No | Unstructured sensitive content |
| `password_reset_token` | `AUTH_SECRET` | No | Never log or export |

Exact classifications hinge on organizational policy, purposes, cohorts, recipients, contracts, and law. Never declare `course_group` universally `PUBLIC` or enforce identical `score` policies everywhere.

### 4.3. Mixed-Dataset Rule

A file with only 1% sensitive rows or one token column inherits strict controls from its sensitive bytes—never classify by majority column count. Split data by purpose prior to export to shrink mixed sensitivity.

### 4.4. Classification Never Grants Export Rights

Even with a `CONFIDENTIAL` table and authorized DB readers, external exports demand separate recipient, purpose, and action evaluations. Labels inform PDPs rather than flipping `allowed=true`.

### 4.5. Derived Identifiers

`Hash(email)`, pseudonymous learner refs, embeddings, and unique course paths remain non-anonymous. When reports require zero individual identities, **omit personal identifiers entirely** instead of hashing and exporting them.

### 4.6. Source vs. Derived Labels

Reviewed aggregates may qualify for lower disclosure risk under a threat model while primary tables stay restricted. Any lowered classification binds strictly to that reviewed output and recipient—never downgrading raw sources, staging buffers, logs, or backups.

### 4.7. Unknown Fields

Columns lacking category or owner reviews enter `UNKNOWN` / `REVIEW_REQUIRED` under safe restrictive defaults—never permit exports just because `"no PII keyword matched the column name"`.

### 4.8. Ownership and Approvals

Data owners govern business purposes and necessity; stewards curate metadata; security/privacy/legal assess risk and obligations where relevant; service owners enforce controls and evidence. Define clear delegation and SoD proportional to risk.

## 5. Threat Model: Source to Export Recipients

### 5.1. Source Boundary

Source DBs enforce IAM, RLS, service accounts, backups, and audits. Exporter jobs carrying broad elevated roles easily jump tenant/role fences whenever trusted predicates drop or service identities hold wildcard rights.

### 5.2. Exporter Process

Applications pull unbounded rows into memory, serialize whole entities, and spill temporary files or verbose error logs—creating an oversized blast radius if compromised.

### 5.3. Transfer Boundary

HTTP bodies, email attachments, shared drives, buckets, SFTP, webhooks, BI tools, AI APIs, and Kafka topics carry wildly differing readers, logs, and backup terms. Vet actual recipients and onward usage rather than hiding behind `"it uses TLS"`.

### 5.4. Recipient Capability

Partners download exports offline and join them with open datasets or prior drops to infer individuals from unique trajectories. Expiring links never wipe locally saved files.

### 5.5. Misuse by Authorized Insiders

Overprivileged analysts or admins can pull full tables to laptops or email files to wrong contacts. Auditing, formal approvals, projection governance, DLP, and least privilege remain crucial against non-malicious internal errors too.

### 5.6. Schema Evolution

Peer teams add `identity_document_ref` or `student_support_note`; generic exporters sweep them straight out unnoticed. Threat models must mandate change triggers and schema drift gates.

### 5.7. Data Subject Consequences

Leaking grades or private support notes harms privacy, safety, fairness, and user trust; unauthorized cross-tenant disclosure constitutes an authorization breach even without public leaks. Document data categories, subject counts, and impact via scoped evidence.

### 5.8. Uncertainty

Missing download logs never prove zero downloads when logging was incomplete. Column-name scanners never guarantee clean free text. Opaque vendor backups and offline copies stay flagged `UNKNOWN`/`ASSURED` transparently.

## 6. Purpose-Bound Export Policy: Design Before Querying

### 6.1. Export Request Contract

Every export workflow declares **purpose**, target data product, aggregation grain, exact fields, row/tenant bounds, authorized actor and recipient, vetted destination, classification, retention rule, legal/contract basis, approval, and verification plan—never just `tableName` and `format`.

### 6.2. Policy Decision Manifest

```yaml
approved_export_contract:
  export_policy_ref: COMPLETION-REPORT-EXPORT-v3
  source_asset_refs: [COURSE-COMPLETION-v4]
  business_purpose_ref: QUARTERLY-COMPLETION-TRENDS
  data_owner_ref: academic-data-owner
  allowed_recipient_ref: INTERNAL-QUALITY-ANALYSTS
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completed_learner_count
  forbidden_source_fields:
    - learner_ref
    - email
    - guardian_phone
    - raw_support_note
    - score
  row_scope_ref: APPROVED-TENANTS-AND-PERIODS
  aggregation_grain: QUARTER_AND_COURSE_GROUP
  small_cell_disclosure_review: REQUIRED
  destination_policy_ref: INTERNAL-REPORT-STORE-v2
  retention_policy_ref: RESEARCH-REPORT-RETENTION-v2
  classification_decision_ref: APPROVED-OUTPUT-v3
  unknown_field_policy: DENY_OR_REVIEW
  approval_state: PENDING_OR_VERIFIED_BY_WORKFLOW
```

This **illustrative contract** is not native Spring or warehouse config. `approval_state` resolves from authoritative workflows rather than reading caller-submitted JSON.

### 6.3. Row Eligibility

Scope filters cover tenant, course, timeframe, record state, legal holds, and retention eligibility—never bind predicates blindly to client-passed `tenantId`. Derive tenant and memberships from authenticated principals and business rules.

### 6.4. Field Eligibility

Maintain a tight output allowlist; upstream column additions never leak across explicit projections. Still verify derived columns, free text, tiny cells, and exact timestamps.

### 6.5. Recipients and Onward Transfers

Internal download approval never grants vendor sharing or public publishing. Confine outputs to allowlisted destinations enforcing IAM, contract terms, purpose/TTLs, and audits while barring unapproved onward transfers.

### 6.6. Retention

Determine expiry from purpose, statutory/contract rules, copy type, subject rights, and legal holds rather than classification labels alone—paired with explicit disposition tracking.

### 6.7. Governance States

`DRAFT`, `APPROVED_FOR_DEFINED_SCOPE`, `REVIEW_REQUIRED`, `DENIED`, and `EXPIRED` mean completely different things. Block exports whenever live policy versions fail validation even if stale flags sit in metadata.

### 6.8. Preserve Positive Utility Paths

Governance should not ban valid exports blindly: vetted cohort summaries for authorized recipients with small-cell protections and valid TTLs **must** succeed. Minimization achieves the exact business goal with minimal data—never gutting legitimate capability.

## 7. SQL Anti-Patterns: `SELECT *` and Unbounded Table Reads

### 7.1. Basic Anti-Pattern

```sql
SELECT *
FROM learning.course_completion;
```

Missing both `WHERE` predicates and column allowlists, this query pulls every row and every sensitive column. Never wire it into APIs or reports needing only summary columns.

### 7.2. Joins Multiplying Scope and Rows

```sql
-- Anti-pattern: pulling full profiles, scores, and support notes via joins.
SELECT *
FROM learning.course_completion c
JOIN learning.learner_profile l
  ON l.learner_ref = c.learner_ref
LEFT JOIN learning.support_ticket s
  ON s.learner_ref = l.learner_ref;
```

Omitting `tenant_ref` on joins risks cross-tenant collisions when IDs aren't globally unique, while one-to-many ticket joins multiply rows and inflate sensitive records.

### 7.3. Purpose-Matched Query

```sql
SELECT
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :approved_period_start
  AND completed_at < :approved_period_end
GROUP BY date_trunc('quarter', completed_at), course_group
ORDER BY reporting_quarter, course_group;
```

PostgreSQL syntax example: `:verified_tenant_ref`, period bounds, and roles resolve from trusted server policies. Ensure `COUNT(DISTINCT learner_ref)` matches the approved business rule for unique completions vs. total attempts.

### 7.4. Projections vs. SQL Views

SQL `VIEW`s exposing solely permitted columns support governance, yet lose effect if base table `SELECT` grants remain wide open or `SECURITY DEFINER`/`INVOKER` settings leak privileges. Verify exact DB role permissions and PostgreSQL view semantics.

### 7.5. When Detailed Rows Are Genuinely Necessary

Instructors grading assigned classes validly require course-scoped learner rosters—an authorized row-level export **bounded strictly to course, role, and purpose**, rather than dumping every tenant's table. Select strictly required fields instead of forcing false aggregation everywhere.

### 7.6. Nulls, Fan-Out, and Duplicate Rows

Faulty joins duplicate individuals across export rows while skewing sums. Validate nulls, join cardinalities, unique keys, and deterministic pagination rather than slapping `SELECT DISTINCT *` over bad joins.

### 7.7. Query Cost vs. Transfer Exposure

Server-side projections and aggregations shrink egress payloads dramatically while still scanning source partitions. Tune indexes, partitions, and pre-aggregated tables carefully without mistaking bytes returned for bytes scanned.

### 7.8. Acceptance Tests

Populate synthetic data carrying emails, names, grades, and markers: verify serialized query/CSV outputs omit all forbidden columns, wrong tenants/courses yield zero rows, new upstream columns stay excluded, and approved counts match ground truth. Audit error paths and logs too.

## 8. Row Scoping: Tenant, Ownership, Course, and Business Relationships

### 8.1. `WHERE` Alone Is Weak

`WHERE tenant_ref = ?` fails instantly if callers pass arbitrary IDs. Bind tenant predicates strictly to verified principal contexts and approved relationships without allowing enumeration across neighboring tenants.

### 8.2. Instructor-to-Course Scopes

Instructors export grades strictly for assigned classes rather than the entire catalog. Enforce tenant-scoped assignment joins in application services or DB policies—generic `INSTRUCTOR` role checks never suffice.

### 8.3. Row-Level Security Caveats

DB RLS constrains sessions cleanly when configured right, yet breaks under `BYPASSRLS`, table-owner sessions, or dirty connection-pool state between requests. Test using exact runtime app DB roles, pooling switches, and direct SQL attempts.

### 8.4. Bounded Time Windows

Q3 operational reports need Q3 data, not full 7-year archives. Apply strict approved timeframe limits unless dedicated historical research authorization exists.

### 8.5. Record Lifecycle Eligibility

Archived, expired, or erased accounts should not slip casually into routine operational exports—honoring active retention rules, legal holds, and subject restrictions without erasing appeal evidence improperly.

### 8.6. Pagination Never Restricts Export Scope

Adding `LIMIT 1000` to `SELECT *` simply lets callers walk page by page to dump the whole DB. Cap cumulative budgets, enforce full row/tenant authorization, and audit multi-page scraping.

### 8.7. Multi-Subject Exposure Inside Notes

Learners, guardians, instructors, and agents appear together inside shared notes. Exporting `"everything for Learner A"` sweeps third-party personal data unless free text undergoes careful filtering and need-to-know redaction.

### 8.8. Bypass Tests

Probe with spoofed `tenantId`, guessed `courseRef`, oversized offsets, `tenant=all`, expired roles, and direct DB roles. Confirm `DENY`/`REVIEW` outcomes cleanly without conflating authorization blocks with empty results.

## 9. Column Scoping: Explicit Projections and Schema Evolution

### 9.1. Pick Fields strictly by Purpose

Maintain positive allowlists per purpose/recipient instead of ad-hoc `"don't export passwords"` lists. Completion workflows send emails during notifications; quarterly counts drop emails and even stable learner IDs completely.

### 9.2. Data Dictionary

Catalog each column's category, sensitivity, owner, origin, purpose rules, permitted recipients, retention, and visibility across API, logs, and exports. Ambiguous free text or opaque blobs default to `REVIEW_REQUIRED` instead of `PUBLIC`.

### 9.3. Fixed Output Schema Contract

```yaml
output_schema_contract:
  product_ref: COMPLETION-AGGREGATE-v3
  format: CSV
  fields_in_order:
    - reporting_quarter
    - course_group
    - completed_learner_count
  additional_fields: DENY
  field_renaming_requires_review: true
  schema_version_change_requires_tests: true
  recipient_purpose_binding: REQUIRED
```

If upstream schemas add `guardian_phone`, fixed projections keep emitting strictly 3 columns. Watch derived expressions or new computed rows closely—contract stability does not waive privacy reviews.

### 9.4. ORM Entities vs. DTO Projections

Never serialize persistence entities into HTTP or file exports; adopt dedicated immutable DTO projections avoiding lazy-loading cascades, accidental new columns, and circular JSON graphs. Assert actual Jackson/CSV byte output.

### 9.5. Reflection and Map Serializers

Generic `entityToMap()` helpers or CSV writers iterating all getters quietly leak newly added fields. Bind explicit column mappers paired with snapshot contract assertions pinning exact **allowed field sets**.

### 9.6. Hidden Output Metadata

XLSX hidden sheets, PDF text layers, CSV comment headers, ZIP entries, nested JSON metadata, and Parquet schemas leak unseen fields. Inspect raw artifact bytes and internal structures rather than glancing at UI previews.

### 9.7. Dynamic Column Pickers

Self-service column pickers must constrain choices to **server-managed per-principal/purpose allowlists**—never accept raw SQL expressions or wildcard `*` specs. Gate sensitive fields with explicit approvals.

### 9.8. Drift Prevention

Require category, purpose, and retention metadata on new source columns alongside CI export-contract gates. Runtime exporters should reject/omit unmapped columns instead of forwarding them blindly `"for compatibility"`.

## 10. Authorization: Reading Tables Differs From Exporting and Sharing

### 10.1. Multi-Layered Action Model

`READ_ROW`, `READ_FIELD`, `EXPORT_DATA_PRODUCT`, `SHARE_WITH_RECIPIENT`, `PUBLISH_PUBLIC`, and `ADMINISTER_STORAGE` represent distinct privileges. A support agent reading one learner record cannot automatically bulk-export all learner profiles.

### 10.2. ABAC / ReBAC

Evaluate actor roles, tenants, course assignments, field classifications, purpose, recipient, environment, time windows, and exceptions—eliminating naive `if (ADMIN) exportAll` shortcuts.

### 10.3. Trusted Decision Inputs

```text
trustedIdentity + approvedBusinessPurpose
  + resource/field classifications
  + row/tenant relationships
  + recipient/environment contract
  + policyVersion + legal/retention obligations
  → ALLOW / DENY / REVIEW_REQUIRED
  → field projection, aggregation, audit, expiry obligations
```

Reject unverified `isApproved`, `classification`, or `tenantOwner` flags passed by callers.

### 10.4. Privileged DB Readers

DBAs and platform owners may hold `SELECT` for outages or DR, yet operations access differs sharply from distributing exports. Govern bulk DB reads with approvals, JIT windows, SoD, and audits.

### 10.5. Defense-in-Depth Layers

Service checks, least-privilege DB roles/RLS, projection contracts, and destination IAM collaborate to shrink blast radius if any single layer breaks—never trust frontend UI checkboxes.

### 10.6. Bulk Export Approvals

Large personal-data extracts demand explicit owner, privacy, and security approvals calibrated to sensitivity, audience, purpose, and reachability rather than arbitrary global thresholds.

### 10.7. Time-Bound Export Grants

Tie export tokens and signed URLs tightly to specific artifacts, recipients, short expiries, and one-time download limits where available; revalidate approvals prior to batch runs and publication so stale sign-offs expire safely.

### 10.8. Break-Glass and Audits

Forensic cases requiring raw exports run inside isolated vaults recording reasons, scope, approvers, timeframes, and audit trails—never relaxing general table labels or granting standing all-tenant CSV privileges.

## 11. Aggregated Reports Are Not Automatically Anonymous

### 11.1. Why Server-Side Aggregation Helps

Aggregating quarterly completions inside the DB prevents row-level personal records from crossing boundaries—cutting exposure sharply while still requiring disclosure checks.

### 11.2. Small-Cell Risk

When a course/quarter holds one student, `count=1` combined with public enrollment rosters reveals individual completion instantly. Policies enforce small-cell suppression, bucket roll-ups, or restricted access.

### 11.3. Differencing Attacks

Publishing `"whole cohort"` alongside `"cohort minus Course Z"` lets recipients subtract totals to isolate tiny subgroups—and unhidden totals similarly undo suppressed cells unless complementary suppression runs cleanly.

### 11.4. Generalization

Coarsening timestamps to quarters, courses to broad categories, and cities to regions reduces uniqueness—yet safety hinges on cohort density, audience knowledge, and linkable external tables.

### 11.5. `k`-Anonymity Limits

`k`-anonymity guarantees at least `k` records share chosen quasi-identifiers, yet fails against attribute disclosure, background knowledge, and cross-release linkage. Never auto-label releases `PUBLIC` merely upon hitting a fixed `k`.

### 11.6. Differential Privacy

DP adds calibrated statistical guarantees across repeated queries only with rigorous sensitivity bounds, noise mechanisms, and privacy-budget accounting—slapping random jitter onto `COUNT` is not DP. Audit utility impacts closely too.

### 11.7. Utility Trade-Offs

Over-suppression warps rare trends and skews business metrics. Evaluate distinct counts, group fidelity, and rare cohorts inside protected staging before publishing—reports passing privacy while breaking business utility require redesign.

### 11.8. Release-Specific Approval

Clear strictly reviewed output artifacts for named audiences while leaving primary tables and staging untouched under full protection—never let SQL `GROUP BY` trigger automatic declassification.

## 12. When Are Row-Level Exports Valid?

### 12.1. Do Not Oppose Valid Workflows

Instructors grading rosters, Finance reconciling invoices, and admins serving verified data-subject access requests legitimately need row-level outputs—strictly bounded by rows, fields, purposes, recipients, and TTLs.

### 12.2. Challenge Every Field Under Need-to-Know

Does the recipient need emails to trigger external messages or merely opaque `learner_ref` IDs to reconcile records? Can grade bands replace raw decimals? Reporting dates replace timestamps? Justify every column.

### 12.3. Data Sharing / Processor Contracts

External recipients ingesting row-level extracts require contractual role definitions, purposes, onward-use restrictions, security controls, retention schedules, return/deletion rules, and subprocessor governance—contracts supplement rather than replace field minimization.

### 12.4. Data Subject Access Requests

Serving access rights requires strong identity verification and strict scoping to the requesting individual—redacting third-party references like guardian or agent notes where applicable, never dumping shared tables.

### 12.5. Legal Holds and Forensics

Preservation holds segregate scoped evidentiary records under dedicated owners, strict access bounds, and expiry reviews—never turning holds into open self-service analyst sandboxes.

### 12.6. Format Integrity

Authorized row-level CSVs require accurate data within scope—proper UTF-8 encoding, clean quoting, and snapshot consistency—avoiding minimization bugs that strip essential operational fields.

### 12.7. Auditability

Log `exportRef`, policies, owners, recipients, allowed fieldsets, row count, classification, destination, approvers, checksums, reads, and cleanup state—without echoing raw rows inside audit logs.

### 12.8. Re-Review on Context Shifts

An internal education-quality approval never authorizes AI training or cross-border partners; re-evaluate whenever purposes, schemas, or recipients change.

## 13. Hardening the SQL Layer: Views, Grants, RLS, and Audits

### 13.1. Dedicated Least-Privilege DB Roles

Connect report exporters using scoped roles holding read access strictly on approved views or projected columns rather than DB owners or superusers—blunting accidental `SELECT *` bugs at the engine boundary.

### 13.2. Restricted Aggregate View Example

```sql
-- PostgreSQL example illustrating an aggregated data product.
CREATE VIEW reporting.quarterly_completion AS
SELECT
    tenant_ref,
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE completion_state = 'FINAL'
GROUP BY tenant_ref, date_trunc('quarter', completed_at), course_group;
```

This view alone **solves neither tenant isolation nor small-cell disclosure**. Manage role grants, PostgreSQL `security_invoker` semantics, tenant filtering, and publication gates separately.

### 13.3. Scoped Grant Strategy

```sql
-- Illustrative: report role reads solely the reviewed aggregate view.
GRANT USAGE ON SCHEMA reporting TO completion_report_reader;
GRANT SELECT ON reporting.quarterly_completion
    TO completion_report_reader;
```

Withhold base-table `SELECT` from report readers and revoke overly broad default public/inherited grants—still auditing sibling roles, security-definer functions, and connection pools.

### 13.4. Trusted Tenant Filters

Exposing `tenant_ref` inside a view still permits cross-tenant reads unless the application binds authorized tenants from verified principals or DB policies enforce session context. Reject `tenant=ALL` requests driven solely by caller-claimed `ADMIN` strings.

### 13.5. RLS Operational Caveats

PostgreSQL RLS interacts closely with table owners, `BYPASSRLS`, view owners, and pooled sessions; never trust caller-modifiable `SET my.tenant`. Verify actual runtime app DB roles across pooled transactions and direct queries.

### 13.6. Block Dynamic SQL Injection

Dynamic column export builders must resolve table and field names strictly from server-side allowlists rather than interpolating user strings, pairing prepared parameters for filter literals—noting injection safety never replaces field/row authorization.

### 13.7. Statement Timeouts and Resource Guardrails

Enforce query timeouts, row/byte caps, IO budgets, and indexing for availability—remembering 10,000 rows holding live reset tokens still pose severe breach risk compared to a million public catalog rows.

### 13.8. Database Auditing

Log privileged exports and schema changes using opaque query IDs, principals, scopes, and reasons—omitting raw bind values—and link DB reads cleanly to application `exportRef` transfer ledgers.

## 14. Java/Spring Boot: DTO Projections Instead of `findAll()`

### 14.1. Repository Anti-Pattern

```java
// Anti-pattern when an endpoint only needs quarterly group metrics:
var entities = learnerRepository.findAll();
return csvExporter.export(entities);
```

This hauls full object graphs into heap memory, fires lazy associations, logs sensitive entities, and leaks every getter into CSV. Swap immediately for DB-side DTO projections and server-enforced scopes.

### 14.2. Illustrative Aggregate DTO

```java
package com.example.learning.reporting;

import java.time.LocalDate;

public record CompletionReportRow(
        LocalDate reportingQuarterStart,
        String courseGroup,
        long completedLearnerCount
) {}
```

Zero emails, names, or scores—yet tiny `courseGroup` cells still require small-cohort disclosure checks prior to release. Ensure `LocalDate` aligns with approved reporting timezones and fiscal calendars.

### 14.3. Repository Boundary

```java
package com.example.learning.reporting;

import java.time.Instant;
import java.util.stream.Stream;

public interface CompletionReportRepository {
    Stream<CompletionReportRow> streamAuthorizedAggregate(
            VerifiedTenantScope tenantScope,
            Instant periodStart,
            Instant periodEnd);
}
```

`VerifiedTenantScope` represents an application-verified tenant grant rather than a built-in Spring class. Back it with DB-side projection/aggregate queries and close streams reliably inside transactional boundaries.

### 14.4. Output Policy Interface

```java
package com.example.learning.reporting;

public interface CompletionExportPolicy {
    ExportDecision evaluate(
            VerifiedExportPrincipal principal,
            ApprovedReportPurpose purpose,
            CompletionExportRequest request);
}
```

Domain interfaces verify authorized roles, tenants/courses, field contracts, destinations, classifications/TTLs, approvals, and statutory checks.

### 14.5. Service Architecture Sketch

```java
package com.example.learning.reporting;

public final class CompletionReportExportService {
    private final CompletionExportPolicy policy;
    private final CompletionReportRepository repository;
    private final ApprovedExportSink sink;

    public CompletionReportExportService(
            CompletionExportPolicy policy,
            CompletionReportRepository repository,
            ApprovedExportSink sink) {
        this.policy = policy;
        this.repository = repository;
        this.sink = sink;
    }

    public ExportReceipt export(
            VerifiedExportPrincipal principal,
            ApprovedReportPurpose purpose,
            CompletionExportRequest request) {
        var decision = policy.evaluate(principal, purpose, request);
        if (!decision.isAllowed()) {
            return ExportReceipt.denied(decision.safeReasonCode());
        }
        try (var rows = repository.streamAuthorizedAggregate(
                decision.verifiedTenantScope(),
                decision.periodStart(),
                decision.periodEnd())) {
            return sink.writeApprovedRows(rows, decision);
        }
    }
}
```

This **reference structure** requires full concrete implementations of `ApprovedExportSink`, `ExportDecision`, `ExportReceipt`, transaction management for streams, and asynchronous quarantine handling—ensuring sinks strictly follow the exact evaluated decision rather than running unvetted secondary queries.

### 14.6. Server-Bound Tenant and Timeframes

Derive permitted tenants and period bounds from authoritative user permissions and report contracts—clients may propose sub-ranges clamped safely on the server without trusting `request.getTenantId()`.

### 14.7. Safe Failure Modes

When DBs, queries, or writers crash, log strictly `exportRef`, `reasonCode`, stage, and safe aggregate counts—never dumping raw rows, JDBC strings, signed URLs, or SQL parameters—and clean partial files cleanly.

### 14.8. Inspect Actual Serialized Bytes

Checking DTO class fields isn't enough: assert live exported CSV/JSON/Parquet payloads, column headers, nested metadata, errors, logs, filenames, and ACLs against extra dynamic keys.

## 15. Streaming & Pagination: Solves Memory, Never Replaces Minimization

### 15.1. In-Memory `findAll()`

Loading millions of entities crashes heaps with `OutOfMemoryError` and stalls DBs. Switching to `Stream<Entity>` fixes memory pressure while leaving personal overcollection completely unaddressed if scope stays wide.

### 15.2. Server-Side Cursors and Streams

Large authorized row exports stream in bounded batches managing transactions, fetch sizes, timeouts, backpressure, and failure states—always testing driver/JPA streaming flags live.

### 15.3. Keyset Pagination

```sql
-- Illustrative keyset pattern with stable composite ordering.
SELECT learner_ref, course_ref, completion_state
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref > :last_seen_learner_ref
ORDER BY learner_ref
LIMIT :approved_page_size;
```

Safe strictly when ordering keys match unique rows cleanly; composite completions require **multi-column keysets** paired with signed/verified continuation cursors.

### 15.4. Offset Pagination Drawbacks

High `OFFSET` scans degrade performance and drop/duplicate shifting rows mid-export. Pin snapshot isolation or cutoff timestamps recording exact `sourceVersion` and `as-of` bounds.

### 15.5. Page Limits Do Not Bound Total Access

`LIMIT 1000` still lets scripts iterate 1,000 times to scrape the whole DB. Enforce cumulative row budgets, approved scopes, quotas, and monitoring rather than confusing page size with authorization.

### 15.6. Cancellation and Backpressure

Aborted HTTP downloads often leave background jobs finishing CSV writes onto orphan disks. Enforce cooperative cancellation, job TTLs, partial artifact cleanup, and idempotency without falsely assuming dropped connections kill workers.

### 15.7. Staging Outputs Safely

Chunked writes spawn multipart buffers and spool files. Protect intermediate storage with encryption, IAM, TTLs, and schema scans **prior to** exposing outputs to recipients.

### 15.8. Valid High-Volume Exports

Legitimate massive exports—like system migrations—remain permitted under strict field/row/tenant/recipient checks, streaming controls, and failure recovery without sabotaging business continuity.

## 16. Asynchronous Export Jobs, Snapshot Consistency, and Retries

### 16.1. Job State Machine

```text
REQUESTED → AUTHORIZED → QUEUED → RUNNING → VALIDATING
   → PUBLISHED_TO_APPROVED_RECIPIENT → EXPIRED_OR_DISPOSED

Other states:
   DENIED | REVIEW_REQUIRED | FAILED | PARTIAL | CANCELLED
   ORPHAN_PENDING_REVIEW | UNKNOWN
```

Job states remain workflow metadata rather than proof of physical erasure—`FAILED` jobs routinely leave partial CSVs or raw error traces on disk.

### 16.2. Per-Job Manifest

```yaml
export_job_manifest:
  export_ref: EXPORT-SYNTH-017
  principal_ref: APPROVED-ANALYST-SYNTH
  source_data_product_ref: COURSE-COMPLETION-v4
  output_contract_ref: COMPLETION-AGGREGATE-v3
  purpose_ref: QUALITY-REPORT-Q4
  tenant_scope_ref: SYNTH-TENANT-A
  approved_recipient_ref: QUALITY-ANALYSTS
  policy_version_ref: EXPORT-CONTROLS-v3
  classification: INTERNAL
  snapshot_consistency_ref: VERIFIED-CUTOFF-EPOCH
  output_destination_ref: RESTRICTED-REPORT-STORE
  retention_policy_ref: REPORT-EXPIRY-v2
  state: QUEUED
```

Synthetic example: any report holding small-cell inference risks requires upgraded review—`INTERNAL` here illustrates manifest structure only.

### 16.3. Time-of-Check to Time-of-Use (TOCTOU)

An export approved in the morning may wait in queue while schemas, user roles, or vendor contracts shift. Revalidate core permissions, field contracts, policy versions, and destinations right before execution and again prior to publishing.

### 16.4. Snapshot Consistency

Multi-minute exports reading shifting tables mix mismatched states. Anchor queries to consistent DB snapshots or cutoff timestamps, recording exact reporting bounds in output metadata.

### 16.5. Idempotency

Job retries can emit duplicate versions or resend attachments. Key jobs cleanly by `exportRef`, track operation IDs, standardize object keys, reap superseded retries, and audit state changes.

### 16.6. Quarantine Before Release

Stage generated files inside recipient-isolated buckets first; pass schema, field/row scope, disclosure, owner, purpose, and TTL checks before atomically promoting to recipient folders—never write directly to public paths.

### 16.7. Partial Failure Isolation

Workers crashing at 80% leave orphaned files. Tag `PARTIAL`, block external sharing, respect holds/forensics, trigger cleanup, and alert on orphans—never let half-written files pass as valid reports.

### 16.8. Completion Records

Persist approvals, source/schema/policy versions, field lists, aggregate counts, artifact hashes, destinations, expiries, delivery logs, and disposition status—never dumping raw data rows inside GRC tickets.

## 17. CSV, XLSX, JSON, Parquet, PDF: More Than File Extensions

### 17.1. CSV Formula Injection

Untrusted free text beginning with `=`, `+`, `-`, or `@` triggers spreadsheet formula execution upon opening; escape/neutralize per spreadsheet rules—and better yet, drop unneeded free text upfront.

### 17.2. Hidden XLSX Worksheets and Metadata

Excel workbooks display clean summary tabs while hiding raw data sheets, defined names, comments, or embedded objects. Validate the entire workbook binary structure rather than UI previews.

### 17.3. Nested JSON Structures

DTOs labeled `learner_summary` quietly expose emails inside nested `debug.user.profile` objects. Validate deep JSON paths and raw serialized bytes instead of top-level keys alone.

### 17.4. Parquet Columnar Metadata

Parquet schemas, row groups, statistics, and directory paths travel smoothly into data lakes without stripping sensitivity. Inspect exact schemas alongside destination IAM and retention.

### 17.5. PDF Searchable Layers

Black rectangle overlays fail to wipe underlying text layers, OCR indexes, attachments, and metadata. Apply true content-stripping redaction paired with byte verification.

### 17.6. Compressed Archives

Zipping SQL dumps shrinks bytes without lowering sensitivity. Encrypted ZIPs require key lifecycle, recipient vetting, and retention—and unreadable archives must flag `UNKNOWN` rather than `"zero PII"`.

### 17.7. Filenames and Object Keys

Never name files `learner_email_2026-11.csv` or `tenant_secret_token.csv`; paths replicate into proxy logs, signed URLs, object listings, and browser history. Use opaque random identifiers.

### 17.8. Multi-Format Output Tests

Verify contents, schemas, metadata, hidden sections, filenames, authZ, and TTLs directly against **every supported format**—green JSON checks never protect broken XLSX or PDF writers.

## 18. Export Destinations: Turning One Query Into Many Copies

### 18.1. Inventory Every Target Type

Track `destinationRef`, `recipientRef`, region, environment, owner, classification, purpose, TTL, ACLs, and deletion mechanisms—remembering a `"private"` bucket still leaks via overly permissive signed URLs.

### 18.2. Object Storage

Enforce block-public-access, tight IAM/ACLs, KMS policies, lifecycle rules, version awareness, and access logs. Object tags assist governance yet **never enforce permissions or retention automatically**.

### 18.3. Signed URLs

Keep links strictly time-limited, recipient-scoped where supported, logged cleanly without bearer tokens, and free of PII filenames. Link expiry disables future fetches while leaving already-downloaded files intact.

### 18.4. Email and Shared Drives

Attachments fork endlessly across mail servers and devices; `"anyone with the link"` drive permissions invite accidental broad reads. Favor controlled expiring download portals paired with transfer ledgers.

### 18.5. BI and Warehouse Extracts

Materialized views, dashboard caches, SQL query histories, and notebooks cache full snapshots independently—deleting one CSV file leaves cached queries alive.

### 18.6. Third-Party SDKs and Connectors

ETL/BI connectors auto-scrape arbitrary fields and telemetry. Enforce field allowlists upstream, shut off excess telemetry, verify DPA scopes/regions/TTLs, and inspect wire payloads—generic vendor certificates never prove exported subsets were minimized.

### 18.7. Noncurrent Object Versions and Backups

Overwriting an object key retains noncurrent versions, cross-region replicas, CDN caches, and vault backups. Disposition tracks exact object versions and locations rather than checking only current object `HEAD`.

### 18.8. Closing Access Cleanly

Once purposes expire, revoke links, wipe eligible targets, track provider assurances, and document offline blind spots—never declare vendor deletion complete solely because local buckets show empty.

## 19. Logs, Traces, APM, and Unintended Telemetry Copies

### 19.1. Telemetry Sinks Follow Governance Too

Exporters routinely log entity lists, CSV lines, SQL bind values, signed URLs, and crash screenshots—copying sensitive data into external APMs/SIEMs under looser ACLs and longer TTLs.

### 19.2. Logging Anti-Pattern

```java
// Never run against real learner records:
log.info("Exporting rows: {}", learnerRepository.findAll());
// Never dump raw result sets, PII, or secret-bearing toString() outputs.
```

### 19.3. Safe Audit Event Example

```json
{
  "eventType": "DATA_EXPORT_REQUESTED",
  "exportRef": "EXPORT-SYNTH-017",
  "actorRef": "ANALYST-SYNTH-017",
  "dataProductRef": "COMPLETION-REPORT-v3",
  "purposeRef": "QUALITY-REPORT-Q4",
  "fieldContractRef": "AGGREGATE-FIELDS-v3",
  "decision": "REVIEW_REQUIRED",
  "safeReasonCode": "RECIPIENT_APPROVAL_MISSING",
  "rawValuesLogged": false
}
```

Flags reflect intent—verify emitted logs via runtime sink probes, and protect linkable opaque refs under strict access and retention rules.

### 19.4. ORM and HTTP Wire Loggers

Check Hibernate bind tracing, HTTP body wrappers, stack traces, proxy access logs, and trace baggage across timeout/error paths—never check defaults solely on happy paths.

### 19.5. Metric Label Cardinality and Privacy

Keep emails, `learnerRef`s, filenames, URLs, and per-job IDs out of Prometheus labels; restrict tags to bounded enums like `outcome`, `export_type`, `classification`, and `environment`.

### 19.6. Protected Forensics

If debugging truly demands row-level mismatches, isolate scoped samples inside a restricted forensic enclave with owner, `caseRef`, and TTL rather than pasting rows into CI diffs or public tickets.

### 19.7. Safe Alerting

Fire alerts on raw PII/secret hits, unapproved bulk exports, external recipients, public ACLs, or massive query fan-out using opaque IDs and counts—zero matched raw values in Slack or email alerts.

### 19.8. Honest Scanner Limitations

Flag encrypted archives, unreachable vendors, and sampled log pipelines as `UNKNOWN`/`PARTIAL_COVERAGE` paired with `lastScanAt` and owners—never twist blind spots into `"0 findings = safe"`.

## 20. Migrations, Backups, and Tests: Exceptions Within Guardrails

### 20.1. Backups Have Dedicated Purposes

DR/preservation backups never authorize quick BI feeds, marketing exports, or CI seeds—enforce dedicated IAM, regions, encryption, retention, and restore gates.

### 20.2. Migration Copies

DB cutovers demand explicit field/record contracts, tenant bounds, rollback windows, temporary identities, and copy tracking—`"temporary"` dumps rarely clean up automatically.

### 20.3. QA and Performance Fixtures

Use purely synthetic fixtures for schema and mapper checks; emulate production load with synthetic statistical generators rather than copying 2 million raw user profiles just to tune an index.

### 20.4. Support Incidents

One student's grading bug warrants case-scoped inspection inside restricted boundaries—never shipping the entire gradebook to a vendor.

### 20.5. Schema Drift Triggers

Adding `guardian_phone` silently expands legacy `SELECT *` dumps unless CI gates enforce schema allowlists and verify actual exported output files.

### 20.6. Safe Restore Procedures

Restoring old dumps/backups risks resurrecting deleted users. Quarantine restores first, reconcile current deletion/retention/hold ledgers and active IAM prior to serving, and verify synthetic erased subjects stay absent.

### 20.7. Temporary Copy Taxonomy

Snapshots, staging buffers, validation CSVs, CDC logs, CI artifacts, BI views, and vendor copies carry distinct disposition workflows—ban reckless `DELETE bucket prefix` scripts blind to DR and holds.

### 20.8. Audit Trail for Exceptions

Record alternatives rejected, necessity proofs, owners, bounds, expiries, exit verification, and unknowns—naming a file `backup_approved.sql` proves nothing on its own.

## 21. Analytics & AI: Exporting Full Tables `"For Richer Data"`

### 21.1. When Teams Need Stats, Never Ship Profiles

Analytics asking for `learner_profile`, `gradebook`, and `assessment_result` merely to count completions is scope creep. Ship DB/warehouse-side aggregated products backed by strict allowlists and release checks.

### 21.2. Feature Stores

ML features capturing stable learner IDs, timestamps, and rare courses still enable re-identification. Govern derived features by lineage, audience, and inference risk—vectors aren't anonymous automatically.

### 21.3. RAG and Embeddings

Indexing whole `support_ticket` or `gradebook` tables spawns copies across chunk stores, vector DBs, retrieval caches, prompt logs, and model vendors. Ground technical chatbots on public docs and synthetic examples rather than hoarding student records `"just so AI knows everything"`.

### 21.4. Assembled Prompt Risks

Even if CSV inputs strip emails, retrieval tools can pull raw notes back into assembled prompts. Test full end-to-end prompts, tool calls, model answers, APMs, and vendor retention rather than trusting preprocessor flags.

### 21.5. Model Training vs. Reporting

Training carries distinct purpose, statutory, retention, and memorization obligations—wiping source tables never extracts facts already baked into model weights. Gate training datasets pre-ingestion.

### 21.6. Synthetic AI Generators Seeded From Production

Generators reading live records risk near-clone leakage and membership inference; verify uniqueness, holdouts, and quasi-identifiers rather than swapping names alone.

### 21.7. Safer AI Workflow

Start from task requirements: pick public/synthetic documents, minimal derived attributes, strict access controls, prompt sanitization, and vetted provider contracts—using restricted enclaves strictly when live records hold formal approval.

### 21.8. Automated AI Verification

Seed synthetic `learner17@example.test` and `SYNTH-SUPPORT-NOTE-017` fixtures; confirm forbidden values stay absent from outbound model calls and logs, tenant isolation holds at retrieval, schema additions don't leak, and model outputs never regurgitate raw grades.

## 22. External Sharing and Contractual Boundaries

### 22.1. Internal ≠ External

Clearance for internal analysts never permits sharing with research partners, marketing agencies, or LLM vendors. Bind approvals explicitly to named recipients, workspaces, purposes, fields, and onward restrictions.

### 22.2. Contracts and DPAs

Legal agreements specify controller/processor duties, purposes, subprocessors, regions, TTLs, deletion, and safeguards—yet DPAs never rewrite faulty CSV exporters or waive field minimization.

### 22.3. Vendor SDKs

Third-party connectors greedily collect full JSON entities. Enforce minimal projections at outgoing boundaries, suppress excess telemetry, and inspect actual egress traffic.

### 22.4. Pushing Back on `"Send All Rows"`

Counter vendor dump demands with minimal failure descriptions, synthetic repros, strict fieldsets, expiries, and supervised workspaces—never grant full-table exports blindly for support convenience.

### 22.5. Third-Party Copy Ledgers

Track vendor datasets, logs, support attachments, backups, and subprocessors; classify opaque copies transparently as `ATTESTED`/`CONTRACT_ASSURED`/`UNKNOWN` with accountable follow-up owners.

### 22.6. Cross-Border Constraints

Destination regions alter legal transfer obligations—TLS never satisfies residency or jurisdiction limits. Audit concrete endpoints and subprocessor locations upfront.

### 22.7. Offboarding

Rotate/revoke credentials, close links, demand deletion/return, verify observable targets, and track backups and offline downloads—key revocation leaves already-downloaded files intact.

### 22.8. Accurate Incident Reporting

Report exact exported fields, authorized readers, confirmed download logs where verified, active containments, and unknowns—avoid equating public URL existence with confirmed download or blaming missing logs for `"zero downloads"`.

## 23. Retention, Deletion, Backups, and Subject Rights

### 23.1. Exports Are Distinct Assets

Every artifact logs `exportRef`, `createdAt`, `purpose`, `owner`, `recipient`, `destination`, `classification`, `retentionRule`, expiry/holds, and verification—eliminating `"keep forever for reconciliation"` CSVs.

### 23.2. Retention Follows Context, Not Just Labels

Two `CONFIDENTIAL` exports—exam grades for appeals vs. notification email lists—obey different anchors and laws. Derive TTLs from category, purpose, statutory/contract rules, anchors, holds, and copy types.

### 23.3. Disposition State Machine

```text
CREATED_IN_RESTRICTED_STAGING
  → APPROVED_FOR_RECIPIENT
  → ACCESSIBLE_IN_DEFINED_WINDOW
  → EXPIRY_DUE / HOLD_ACTIVE
  → DISPOSITION_REQUESTED
  → EXECUTION_ACKNOWLEDGED
  → VERIFIED_NOT_RETRIEVABLE_IN_SCOPE

Other outcomes:
  PARTIAL | FAILED | UNKNOWN | BACKUP_EXPIRY_ASSURED
```

Async `202` responses prove queuing only, and `404` checks under wrong roles prove nothing—require verified readbacks per target version.

### 23.4. Object Versioning and Caches

Overwriting keys keeps prior versions, CDN caches, and vault backups active; verify version-level disposal rather than checking `latest` only.

### 23.5. Holds and DR Alignment

Keep legal holds and immutable DR chains distinct from active export folders—separate active serving permissions from underlying preservation instead of wiping critical backups to game dashboards.

### 23.6. Data Subject Requests

Verify requester identity and trace sources, exports, copies, and vendors cleanly per legal context—neither omitting valid deletions nor erasing co-mingled subjects' or mandatory academic records rashly.

### 23.7. Restore Anti-Resurrection

Quarantine restored snapshots/CDC replays first, reconcile deletion ledgers, holds, and current IAM before exposing endpoints, and verify synthetic erased accounts remain absent.

### 23.8. Disposition Evidence

Record target, version, method, timestamp, actor, holds, and unknowns without logging raw rows—noting vendor backup attestations verify solely within vendor-stated scope.

## 24. SQL Export Inventory: Tracking Copies Without Storing Raw PII

### 24.1. Separate Requests, Artifacts, and Observations

One request can spawn multiple versions and recipients; scans record observations without duplicating artifact entries. Keep customer PII out of the registry while still protecting topology metadata.

### 24.2. Illustrative PostgreSQL DDL

```sql
CREATE TABLE governed_export_request (
    export_ref              VARCHAR(160) PRIMARY KEY,
    source_asset_ref        VARCHAR(160) NOT NULL,
    purpose_ref             VARCHAR(160) NOT NULL,
    principal_ref           VARCHAR(160) NOT NULL,
    recipient_ref           VARCHAR(160) NOT NULL,
    field_contract_ref      VARCHAR(160) NOT NULL,
    policy_version_ref      VARCHAR(160) NOT NULL,
    requested_at            TIMESTAMPTZ NOT NULL,
    decision_state          VARCHAR(40) NOT NULL,
    approved_at             TIMESTAMPTZ
);

CREATE TABLE governed_export_artifact (
    artifact_ref            VARCHAR(160) PRIMARY KEY,
    export_ref              VARCHAR(160) NOT NULL
                            REFERENCES governed_export_request(export_ref),
    destination_ref         VARCHAR(160) NOT NULL,
    classification_label    VARCHAR(40) NOT NULL,
    retention_policy_ref    VARCHAR(160) NOT NULL,
    content_version_ref     VARCHAR(160) NOT NULL,
    artifact_state          VARCHAR(40) NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL,
    due_at                  TIMESTAMPTZ,
    verified_at             TIMESTAMPTZ
);

CREATE TABLE governed_export_observation (
    observation_ref         VARCHAR(160) PRIMARY KEY,
    artifact_ref            VARCHAR(160) NOT NULL
                            REFERENCES governed_export_artifact(artifact_ref),
    scan_ref                VARCHAR(160) NOT NULL,
    observed_at             TIMESTAMPTZ NOT NULL,
    storage_version_ref     VARCHAR(160),
    observed_state          VARCHAR(64) NOT NULL,
    evidence_ref            VARCHAR(160)
);

CREATE INDEX idx_export_retention
    ON governed_export_artifact(artifact_state, due_at);
```

Production deployments add `CHECK` constraints, immutable audit revisions, tenant isolation, strict registry ACLs, idempotent sweeps, and metadata retention.

### 24.3. Finding Overdue Artifacts

```sql
SELECT a.artifact_ref, a.export_ref, a.classification_label,
       a.artifact_state, a.due_at
FROM governed_export_artifact a
WHERE a.artifact_state IN ('ACTIVE', 'EXPIRED_REVIEW_DUE')
  AND a.due_at < NOW()
ORDER BY a.due_at, a.artifact_ref;
```

Produces a review backlog—verify holds, DR dependencies, and contracts prior to deletion, and run separate checks catching null `due_at` rows.

### 24.4. Contract Drift Detection

Compare live DB schemas against approved fieldsets and actual exported headers against output contracts—pairing catalog checks with cloud/drive/vendor discovery to spot untracked exports.

### 24.5. Tracking Multi-Recipient Copies

Multiple downloads or forwarded emails create uninventoried copies beyond one `artifactRef`; maintain transfer ledgers tracking recipients, roles, regions, expiries, and blind spots.

### 24.6. Scan Health and Coverage

Compare expected vs. scanned artifacts, versions, shares, and vendors; treat scanner `403`s or timeouts as `STALE`/`UNKNOWN` rather than reporting zero active leaks.

### 24.7. Accountability

Assign an explicit disposition owner to every artifact, backing `retention_policy_ref` with concrete triggers and expiries rather than vague `"delete later"` notes.

### 24.8. Metadata Hygiene

Never embed emails, signed URLs, or raw SQL inside destination refs or audit fields—rely strictly on opaque IDs, tight access controls, and ledger retention.

## 25. CI/CD Schema Gates and Anti-Full-Export Tests

### 25.1. Pre-Merge Contract Gates

Schema changes introducing PII fields or PRs swapping DTOs for generic mappers must fail CI or demand formal contract updates—checking generated SQL, DTOs, and sample outputs automatically.

### 25.2. Synthetic Canaries

Seed fake emails, guardian numbers, dummy tokens, and synthetic notes inside isolated tests; verify queries, CSVs, JSON payloads, logs, and CI artifacts exclude every forbidden canary.

### 25.3. Policy Gate Manifest Example

```yaml
export_privacy_ci_gate:
  gate_ref: MINIMAL-EXPORT-v3
  data_source_mode: SYNTHETIC_ONLY
  required_checks:
    - FIELD_ALLOWLIST
    - ROW_SCOPE_AND_TENANT_ISOLATION
    - PURPOSE_AND_RECIPIENT_APPROVAL
    - NO_RAW_AUTH_SECRETS
    - OUTPUT_SCHEMA_AND_METADATA
    - SMALL_CELL_DISCLOSURE_REVIEW
    - NO_SENSITIVE_VALUES_IN_LOGS
    - DESTINATION_ACL_AND_RETENTION
  unknown_field_outcome: BLOCK_OR_REVIEW
  incomplete_coverage_outcome: REVIEW_REQUIRED
```

YAML captures intent only—enforce via executable tests, linters, and build gates.

### 25.4. Required Negative and Positive Cases

Inject `guardian_phone` drift, nested `debug.user`, cross-tenant/course probes, spoofed labels, unapproved vendors, expired sign-offs, and mid-job crashes—alongside positive checks verifying approved reports emit exact counts cleanly.

### 25.5. DLP Scanner Limits

Account for false negatives/positives across encrypted ZIPs, binaries, Unicode names, and free text; route unparsed file types to `UNKNOWN`/`REVIEW_REQUIRED` per risk rather than silent green passes.

### 25.6. Formula Injection Checks

Where free text stays genuinely justified inside CSVs, verify neutralization against `=`, `+`, `-`, `@` payloads—preferably omitting unnecessary free-text columns completely.

### 25.7. Safeguard CI Artifacts

Ensure JUnit diffs, crash dumps, coverage bundles, and screenshots run purely on synthetic data without echoing full entity expectations into public logs.

### 25.8. Live Environment Verification

Green CI sandboxes never verify live IAM, bucket ACLs, DB grants, or historical vendor retention—follow through with scoped runtime checks and freshness metrics.

## 26. Risk-Driven Guardrails Before Export Execution

### 26.1. Weigh Risk Beyond Row Counts

Risk hinges on sensitivity class, subject count, purpose match, recipient reachability, unmapped columns, copy sprawl, residency, and statutory duties—a 50-row leak of live password reset tokens outranks a large public aggregate report.

### 26.2. Query Pattern Signals

Flag `SELECT *`, unbounded queries, full dumps, reflection mappers, and modified SQL post-approval as review signals—evaluating context carefully so legitimate isolated DR backups are distinguished cleanly.

### 26.3. Context-Aware Exceptions

Separate DR backup identities, encryption, IAM, and restore locks strictly from analytical CSV pipelines; grant time-bounded scoped exceptions rather than downgrading table labels.

### 26.4. Multi-Layer Enforcement Gate

```mermaid
flowchart TD
    REQ["Request report/export"]
    AUTH["Verify actor, action, tenant and purpose"]
    CONTRACT["Approved field and row contracts"]
    QUERY["Source projection/aggregation"]
    STAGE[("Restricted output staging")]
    QA["Schema, content, privacy and utility tests"]
    GATE{"Approved recipient, destination, retention?"}
    SEND["Release approved artifact only"]
    HOLD["Deny / protected review"]
    LEDGER[("Copy and decision ledger")]
    REQ --> AUTH --> CONTRACT --> QUERY --> STAGE --> QA --> GATE
    GATE -->|"Yes"| SEND --> LEDGER
    AUTH -->|"Failed"| HOLD
    GATE -->|"No or unknown"| HOLD
```

Protect error paths and partial staging files carefully—no automated validator tool overrides statutory/contract sign-offs or manufactures export permissions from labels alone.

### 26.5. Escalation Triggers

Escalate bulk gradebooks/contacts, public buckets, external vendors, raw support notes, and secret-bearing archives for heightened review calibrated to institutional policy and law.

### 26.6. Preventive, Detective, Corrective

Prevent with allowlists, projections, ABAC, DB grants, and recipient approvals; detect via DLP, schema diffs, bulk export audits, and copy growth; correct by halting transfers, revoking links, rotating leaked keys, disposing copies, and opening incidents.

### 26.7. Honest Coverage Statements

A CSV scanner leaves XLSX hidden sheets, PDFs, vendor logs, and notebooks unchecked; explicitly pair `TESTED_SCOPE` with `UNTESTED_SURFACES` and scanner error rates.

### 26.8. Verify Actual Runtime Results

Test live output bytes, wrong-tenant denials, object ACLs, versions, error handlers, and TTLs—an `ALLOW` PDP decision never guarantees clean serialized files.

## 27. Metrics and Monitoring

### 27.1. Illustrative Metrics

```text
governed_export_requests_total
governed_export_denied_total
governed_export_sensitive_fields_blocked_total
governed_export_unapproved_recipient_findings_total
governed_export_schema_drift_findings_total
governed_export_artifacts_active
governed_export_artifacts_overdue
governed_export_disposition_verified_total
governed_export_inventory_scan_failures_total
governed_export_created_bytes_total
```

Custom application instrumentation rather than built-in Micrometer metrics—specify exact counter/gauge definitions, bounded labels, and missing-data alerts.

### 27.2. Request Rate

```promql
sum by (export_type, decision) (
  rate(governed_export_requests_total[15m])
)
```

Tracks requests/sec rather than live artifact totals; increment idempotently per logical job to avoid skewing counts on retries.

### 27.3. Overdue Artifacts

```promql
sum by (classification, destination_class) (
  governed_export_artifacts_overdue
)
```

Separate lawful holds/retention from overdue orphans—never trigger automatic destructive wipes ignoring DR or legal hold safeguards.

### 27.4. Scan Failures

```promql
sum by (surface) (
  increase(governed_export_inventory_scan_failures_total[1h])
)
```

Alert on scanner `403`s as blind spots alongside `lastObservedAt` and coverage denominators—never show `"0 overdue exports"`.

### 27.5. Field-Count and Drift Tracking

Monitor approved vs. blocked columns, schema drift alerts, volume/recipient anomalies, and download spikes without putting emails, `learnerRef`s, or signed URLs in Prometheus labels.

### 27.6. Configuration Drift Checks

Continuously diff live DB schemas against field contracts, actual file headers against manifests, destination ACLs against recipient policies, and PRs for freshly introduced `SELECT *` queries.

### 27.7. Prioritization

Triage incidents by data sensitivity, reachability, subject counts, purpose violation, and confirmed reads rather than raw megabytes—a 10 KB public CSV of identifiers beats multi-terabyte locked private backups.

### 27.8. Refuse Vanity Metrics

Zero denied exports may signal broken enforcement or zero testing rather than compliance; 100% tagged catalogs mean zero if exporters still serialize entire tables.

## 28. Incident Runbook: Unauthorized Full-Table Export Detected

### 28.1. Detection Signals

CSVs containing unapproved emails/grades, unbounded row counts, connectors emitting unexpected keys, `"anyone-with-link"` shared drives, public buckets, sudden bulk downloads, or support tickets carrying raw dumps.

### 28.2. Verify Scope Carefully

Inspect offending artifacts inside restricted enclaves mapping principal, source permissions, tenants/subjects, recipients, access logs, object versions, and policies—never infer confirmed external downloads merely from link reachability.

### 28.3. Immediate Containment

Halt recurring jobs/connectors, revoke links/ACLs, quarantine exports, curb broad roles, and rotate exposed credentials while protecting forensic evidence and DR/held assets.

### 28.4. Trace Downstream Copies

Follow `exportRef` across current/noncurrent versions, emails, drives, downloads, notebooks, BI, CI, vendor backups, and re-exports—logging `observed` vs. `attested` vs. `unknown` without dumping raw data into open tickets.

### 28.5. Impact Assessment

Evaluate data categories, subject counts, recipient reachability, verified access logs, linkability, and contractual/statutory notice obligations via privacy/legal leads—never guess timelines arbitrarily.

### 28.6. Permanent Root Fix

Swap `SELECT *` and generic entity mappers for scoped projections/aggregates, patch tenant/field authZ, gate recipients, bind destination TTLs, and ship CI schema-drift blocks.

### 28.7. Post-Fix Verification

Run synthetic negative checks, live ACL tests, byte inspections, audit validations, and disposition tracking—explicitly stating uncertainty where `202 DELETE` or link revocations leave offline copies uninspectable.

### 28.8. Postmortem

Record missing owners, legacy jobs, overbroad grants, schema drift, test gaps, copy failures, and follow-up dates paired with regression tests preventing recurrence.

## 29. Case Study A: Quarterly Completion Report Dumping Full `learner_profile`

### 29.1. Context

Academic Ops requested quarterly completion counts grouped by `course_group` and `reporting_quarter`. An analyst ran `SELECT *` joining `learner_profile` and `assessment_result`, exporting a CSV onto a shared drive holding emails, phones, grades, guardian numbers, and exact timestamps—plus records outside the target quarter—and shared the link with an external dashboard partner.

### 29.2. Required vs. Actual Behavior

| Actual need | Flawed implementation |
|---|---|
| Quarterly completed learner counts | Row-level contacts and individual grades |
| Approved course groups | All courses and historical records |
| Authorized recipient | Broad/forwardable shared drive link |
| Disclosure-checked aggregate | Zero small-cell protections |
| Purpose-matched TTL | Indefinite CSV survival |

### 29.3. Root Causes

Missing output contract, overly broad DB read role, generic serializer, zero recipient gate, missing schema/field reviews, absent copy ledger and TTL—plus the one-to-many join double-counted quiz attempts instead of distinct learners.

### 29.4. Query Fix

```sql
SELECT
  date_trunc('quarter', completed_at) AS reporting_quarter,
  course_group,
  COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE tenant_ref = :authorized_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :period_start
  AND completed_at < :period_end
GROUP BY date_trunc('quarter', completed_at), course_group;
```

Followed by small-cohort disclosure checks, utility validation, destination/recipient authorization, and retention rules—adjusting `COUNT(DISTINCT ...)` only if approved business definitions count attempts explicitly.

### 29.5. Containment

Halt scheduled dumps, kill shared links, track prior recipients/downloads, review legal/contract notice duties, and wipe eligible copies—noting link revocation alone never clears offline attachments.

### 29.6. Negative Tests

Add `guardian_phone` → output stays strictly 3 columns; query neighboring tenant → denied; unapproved external recipient → blocked; cell count of 1 → flagged for review; logs/CI stay free of raw contacts.

### 29.7. Positive Tests

Approved analyst gets exact quarterly counts for authorized tenants/periods cleanly; instructors keep course-scoped roster access via a separate governed workflow without bulk dumps.

### 29.8. Key Takeaway

**Whenever business asks for aggregates, ship verified server-side aggregates rather than dumping raw rows for recipients to tally.** Measure both privacy and numeric correctness.

## 30. Case Study B: Admin Bulk Export Leaking Cross-Tenant Data and New Columns

### 30.1. Context

A multi-tenant platform exposes `GET /admin/learners/export?tenantId=X`, validating `ROLE_ADMIN`, running `findAll()`, and dumping entities to CSV. A release adds `guardianPhone`—quietly appearing in exported CSVs despite UI hiding it. Meanwhile Tenant A's admin swaps `tenantId=B` in the query string and downloads Tenant B's learners.

### 30.2. Threat Analysis

Coarse route-level authZ, trusted client `tenantId`, missing DB/repository tenant/course filters, generic entity serialization, and conflating admin status with bulk export rights—scattering sensitive CSVs across browser downloads, proxies, and buckets.

### 30.3. Detection Signals

Swelling export sizes, upstream schema drift, unapproved contact columns in CSVs, audit trails showing Admin A reading Tenant B records, and lingering noncurrent bucket versions—an authorization breach regardless of public visibility.

### 30.4. Security Redesign

Resolve authorized tenants/courses exclusively from authenticated server identities; enforce a separate `EXPORT_LEARNER_LIST` grant and purpose; query DTO/SQL field allowlists; gate volume, recipients, and destinations; log safe metadata audits; enforce artifact TTLs.

### 30.5. Controller Architecture

```text
Authenticated principal
   → Verified tenant/course relationships
   → Allowed action/purpose and field contract
   → Scoped database projection
   → Restricted staging file
   → Content/authz validation and approved recipient
   → Time-limited download + disposition ledger
```

Never honor caller-passed `isAdminOfTenant`, `classification=PUBLIC`, or `approvedExport=true`.

### 30.6. Synthetic Security Suite

User A requests Tenant B → `DENY`; Admin A requests all tenants → `DENY` absent cross-tenant authority; new schema field → export stays fixed; raw direct URL without grants → `DENY`; approved Admin A for own learners/fields → `ALLOW`.

### 30.7. Incident & Cleanup

Audit download events and artifacts, disable links, pinpoint impacted tenants/subjects/recipients, review notices, rotate leaked tokens if any, wipe retained copies, and monitor drift—never declaring `"zero breach"` while download telemetry lags.

### 30.8. Key Takeaway

**Admin roles never replace tenant/record ownership or grant blanket bulk exports.** Enforce row and field authorization inside queries and artifact gates rather than UI buttons.

## 31. Case Study C: Full Migration Dumps Repurposed for AI Without Expiry

### 31.1. Context

During a cloud DB migration, engineers keep the production dump in staging and reuse it to index `support_ticket`, `learner_profile`, and `gradebook` into a chatbot vector store, while model error logs write raw prompts. Long after cutover, full dumps survive in bucket versions, CI artifacts, and vendor logs.

### 31.2. Dangerous Myths

`"It's on the internal network"`; `"Embeddings are anonymous"`; `"Masking emails makes it unidentifiable"`; `"Dumps auto-delete post-migration"`; `"Every AI provider handles logs identically"`. Every claim fails actual inspection.

### 31.3. Compounded Risks

Unauthorized purpose creep (migration → AI retrieval/training), production-derived test copies, stable IDs, rare grades/notes, external processor transfers, CI/trace logs, opaque vendor backups, and subject resurrection via reindexing.

### 31.4. Safer Architecture

Separate purposes cleanly: migration runs scoped backfills/CDC with tight rollback windows; support AI grounds on public docs and synthetic examples—any genuinely approved case referencing support notes applies strict source minimization, redaction, contract bounds, TTLs, and end-to-end prompt checks.

### 31.5. Copy Inventory Snapshot

```yaml
case_c_copy_inventory:
  case_ref: EXPORT-CASE-C-SYNTH
  copies:
    - type: MIGRATION_SOURCE_DUMP
      state: RESTRICTED_REVIEW
    - type: STAGING_DB
      state: APPROVED_PURPOSE_EXPIRED
    - type: VECTOR_INDEX
      state: PURPOSE_AND_CLASSIFICATION_REVIEW
    - type: CI_ARTIFACTS
      state: DISPOSITION_REVIEW
    - type: AI_PROVIDER_LOGS
      state: CONTRACT_ASSURANCE_PENDING
    - type: BACKUP_VERSIONS
      state: RETENTION_OR_HOLD_REVIEW
```

Metadata states list review queues rather than proving deletion; owners track true disposition.

### 31.6. Controls

Halt unapproved ingestion, isolate the vector store, revoke standing migration grants, review provider retention/no-training terms, sanitize prompts, classify derived assets, set per-copy TTLs, guard restores/deletions, and enforce CI schema gates.

### 31.7. Verification Tests

New ticket note field stays unindexed; synthetic canaries never reach LLM APIs or logs; subject deletions purge vectors/caches cleanly; restricted DR backups remain intact inside scope without public exposure.

### 31.8. Key Takeaway

**Recycling dumps across migrations, debugging, analytics, and AI triggers unapproved purpose changes.** Convenience never justifies skipping data minimization and trust-boundary separation.

## 32. Acceptance Test Matrix Against Full-Table Exports

### 32.1. Source, Purpose, and Field Coverage

| Test | Scenario | Expected outcome |
|---|---|---|
| Unbounded query | `SELECT *` on learner table for report | Block / review |
| Approved DR backup | Full snapshot under strict DR policy | Allowed inside isolated controls |
| Missing purpose | Export lacks `purposeRef` | `DENY` / `REVIEW` |
| Missing owner | New report lacks data owner | `REVIEW_REQUIRED` |
| Prohibited field | `password_reset_token` appears in CSV | `FAIL` |
| Upstream column drift | `guardian_phone` added | Export unchanged / triggers review |
| Nested debug object | `debug.profile.email` serialized | Fails content check |
| Hidden spreadsheet tab | XLSX carries raw gradebook sheet | `FAIL` |
| Mixed archive | Public + confidential files zipped | Enforce higher protection floor |
| Unclassified column | Unreviewed free text | Protective review |
| Renamed column | Contract breaks on stale reference | CI review / fail |
| Valid aggregate | Strictly approved output fields | `ALLOW` post disclosure check |

### 32.2. Row Scoping, Tenants, and Roles

| Test | Condition | Expected outcome |
|---|---|---|
| Wrong tenant | Tenant A queries Tenant B rows | `DENY` |
| Unassigned course | Instructor queries outside class | `DENY` |
| Peer learner access | Student downloads peer profile | `DENY` |
| Spoofed tenant param | Caller supplies arbitrary `tenantId` | Ignored / verified server-side |
| Admin role alone | Admin lacks explicit export permission | `DENY` / `REVIEW` |
| Purpose creep | Support export repurposed for marketing | `DENY` |
| Expired approval | Outdated token or vendor sign-off | `DENY` / require reapproval |
| Direct DB bypass | Broad DB role skips API endpoint | DB role/RLS guard blocks |
| Page enumeration | Cursor scrapes across all tenants | Scope stays clamped |
| Inflated batch param | `limit=999999` passed | Server enforces hard bounds |
| Positive instructor | Own class, approved minimal fields | `ALLOW` |
| Positive subject access | Verified DSAR request | `ALLOW` properly scoped |

### 32.3. Aggregates, Privacy, and Output Correctness

| Test | Scenario | Result |
|---|---|---|
| Tiny cohort | Cell count = 1 | Disclosure review |
| Complementary inference | Totals reveal suppressed cell | Fail / review |
| Hashed email alone | Opaque yet deterministic digest | Not auto-anonymous |
| Rare QIs | Unique course/time/region tuple | Linkability review |
| `COUNT(*)` vs `DISTINCT` | Multiple attempts counted as learners | Utility `FAIL` |
| Finer grouping | Quarter narrowed to exact day | Risk re-review |
| Differencing filters | Overlapping queries expose cohort diff | Audit query/release history |
| Privacy PASS / utility FAIL | Over-suppression ruins trends | `HOLD` / `REVIEW` |
| Exact output schema | Three fields only in order | `PASS_IN_SCOPE` |
| Actual bytes vs DTO | Extra file metadata leaks | `FAIL` |
| CSV formula hazard | Leading `=`, `+`, `-`, `@` payloads | Neutralization required |
| Snapshot drift | Pagination duplicates/drops rows | Correctness check fails |

### 32.4. Destinations, Copies, and Retention

| Test | Condition | Expected |
|---|---|---|
| Public bucket | Confidential CSV anonymously reachable | Contain / `FAIL` |
| Forwarded signed link | Unauthorized party downloads | Block if possible; incident follow-up |
| Old object versions | Current object deleted, v1 intact | Partial / track versions |
| Shared drive | `"Anyone with link"` sharing active | Block / review |
| Unapproved vendor | Unvetted destination or extra columns | `DENY` |
| Uninspectable vendor backups | Zero verification path | `UNKNOWN`, never zero |
| CI dump on failure | Failed test prints full CSV | `FAIL` |
| Email attachment | Offline recipient copies survive | Document bounds candidly |
| Due retention | Export passes approved expiry | Run disposition workflow |
| Active legal hold | Authorized preservation rule | Restrict; forbid blind purge |
| HTTP `202` delete | Async provider ACK | Queued, not `VERIFIED` |
| Wrong-role `404` | Verifier lacks bucket list permission | `UNKNOWN` |
| Restored legacy dump | Erased subject returns live | Reconciliation `FAIL` |
| Stale exporter creds | Credentials survive job expiry | Revoke / `FAIL` |

### 32.5. Logs, Metrics, and Incidents

| Test | Condition | Outcome |
|---|---|---|
| Entity list logged | `Learner` `toString()` printed | `FAIL` |
| SQL bind logger | Email/token logged in binds | `FAIL` |
| APM span capture | Raw export payload inside trace | `FAIL` |
| PII metric label | Email placed in Prometheus tag | `FAIL` |
| Ticket dump | Full-table CSV attached to ticket | Contain / review |
| Scanner `403` | Report boasts `"0 PII leaks"` | Fails coverage truthfulness |
| DLP false positive | Fake number mimics card format | Triage without blind deletion |
| Cancelled CI/export run | Partial file sits on storage | Lock ACL + clean up |
| Job retry | Spawns duplicate versions | Idempotency / ledger |
| Stale permission cache | Revoked recipient still downloads | Invalidate / revalidate |
| Schema drift | Upstream adds unmapped column | Block / review |
| Approved export flow | Valid file, tight ACL, clean TTL | `PASS` |

### 32.6. Synthetic Test Fixture

```yaml
full_table_export_test_fixture:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  data_products:
    - LEARNER_PROFILE
    - COURSE_COMPLETION
    - ACADEMIC_SCORE
    - SUPPORT_FREE_TEXT
    - QUARTERLY_COMPLETION_AGGREGATE
  canary_values:
    - learner17@example.test
    - SYNTH-RESET-TOKEN-017
    - SYNTH-GUARDIAN-CONTACT-017
  simulated_failures:
    - UNKNOWN_NEW_FIELD
    - WRONG_TENANT
    - UNAPPROVED_VENDOR
    - PUBLIC_OBJECT_LINK
    - RAW_VALUES_IN_ERROR_LOG
    - RETENTION_EXPIRED
    - SCANNER_PERMISSION_DENIED
```

Use strictly synthetic canaries—zero live tokens or student PII in unit/CI pipelines—and check both outputs and log/error sinks.

### 32.7. Outcome Taxonomy

```text
PASS_IN_DEFINED_SCOPE
FAIL
REVIEW_REQUIRED
UNKNOWN
NOT_APPLICABLE_WITH_APPROVED_REASON
```

Never conflate multiple `PASS_IN_DEFINED_SCOPE` checks into `"every copy deleted"` or `"anonymous forever"`. Unchecked paths retain accountable owners and review dates.

### 32.8. Keep Positive and Negative Tests Distinct

Negative checks block unapproved personal dumps while positive checks confirm vetted aggregates, course-scoped teacher rosters, authorized subject access, and DR backups succeed cleanly—blanket deny-all gates fail business governance.

## 33. Misconceptions Perpetuating Full-Table Exports

| Misconception | Why it fails | Better practice |
|---|---|---|
| `"`SELECT *` is just convenient syntax."` | Unreviewed fields leak silently on exports | Explicit projections |
| `"Holding SELECT permits CSV sharing."` | Reading ≠ external redistribution | Purpose/recipient authZ |
| `"Admins access everything."` | Tenants, subjects, and purposes still bind | ABAC / ReBAC |
| `"Internal storage means zero risk."` | Devices, logs, and readers differ in trust | Destination ACLs + TTLs |
| `"Small CSVs carry tiny risk."` | 10 rows of reset tokens pose massive harm | Risk by sensitivity & reach |
| `"LIMIT 1000 enforces minimization."` | Paging iterates whole DB easily | Total bounds + authorization |
| `"Streaming solves privacy."` | Still ships every column/row unminimized | Minimize fields & rows |
| `"Chunked APIs aren't bulk exports."` | Scripts crawl entire tables cleanly | Cap budgets & monitor |
| `"Removing emails makes data anonymous."` | Rare QIs, grades, timestamps re-identify | Disclosure reviews |
| `"SHA-256(email) anonymizes users."` | Stable digests crack via dictionaries | Governed pseudonyms / omit IDs |
| `"Aggregates are always safe."` | Small cells & differencing leak facts | Cell & release reviews |
| `"`COUNT(*)` counts unique learners."` | Multiple attempts inflate totals | Match approved business grain |
| `"`K=5` is universally compliant."` | No single legal constant exists | Threat-model & policy review |
| `"Random jitter = differential privacy."` | Requires formal sensitivity & budgets | Dedicated DP engineering |
| `"Only export columns shown on UI."` | Backends ship extra hidden keys | Test live serialized bytes |
| `"Named SafeDTO so it's safe."` | Mappers/reflection tack extra properties | Strict contract tests |
| `"`findAll()` is fine while tables stay small."` | Leaks excess fields & breaks at scale | Projected DTOs from day one |
| `"Upstream columns won't alter exports."` | `SELECT *` sweeps new columns right out | Schema drift CI gates |
| `"RLS blocks every leak automatically."` | `BYPASSRLS`, owners, pooling break guarantees | Test effective runtime roles |
| `"WHERE tenant_id=? suffices."` | Caller-chosen IDs spoof access | Trusted server tenant context |
| `"Join learner_id without tenant key."` | Non-unique IDs cross tenant lines | Tenant-scoped joins |
| `"DISTINCT * fixes bad joins."` | Masks faulty cardinality & overexposes | Fix join logic upfront |
| `"Only admins download—skip audits."` | Admin mistakes and misuse happen | Maintain export ledgers |
| `"DB views equal full access policy."` | Base table grants & invoker rules diverge | Defense-in-depth |
| `"Read-only accounts can't leak data."` | `SELECT` exports whole tables effortlessly | Enforce export limits |
| `"Mask post-export to keep it simple."` | Raw staging/logs captured plaintext earlier | Minimize at source |
| `"Test clones hold zero real PII."` | Prod-derived dumps remain personal | Provenance & synthetic first |
| `"Zipping exports lowers sensitivity."` | Compression preserves exact bytes | Same classification |
| `"Encrypted CSVs can sit public."` | Key theft, metadata, and recipients still matter | Enforce access + purpose |
| `"Signed DPA covers runtime bugs."` | Contracts don't fix bloated SDK payloads | Inspect live transfers |
| `"Vendors need full tables to debug."` | Repro needs minimal synthetic slices | Bound scope & approve |
| `"AI only indexes vectors—harmless."` | Derived embeddings leak & link subjects | Govern lineage & vectors |
| `"RAG needs every table indexed."` | Gross cross-purpose overcollection | Index vetted docs only |
| `"Prompt redaction finishes AI safety."` | Tools, responses, vendor logs leak separately | End-to-end checks |
| `"CSVs carry zero execution risk."` | Formula injection triggers in Excel/Sheets | Neutralize cells / drop text |
| `"Black boxes redact PDFs."` | Text/OCR layers stay selectable | True structural redaction |
| `"Only visible Excel tabs hold data."` | Hidden worksheets/comments expose raw rows | Parse whole workbooks |
| `"Parquet strips sensitive columns."` | Format retains full raw fields | Enforce schema allowlists |
| `"Confidential tags lock public buckets."` | ACLs/IAM override decorative tags | Verify runtime access |
| `"Signed link expired = file wiped."` | Underlying files and downloads remain | Govern copy lifecycles |
| `"Overwriting keys wipes prior files."` | Bucket versioning keeps old bytes | Version-aware deletion |
| `"HTTP 202 means erasure complete."` | Asynchronous queue ACK only | Readback per target |
| `"HTTP 404 proves total destruction."` | Wrong role or lingering backups mislead | Honest scope limits |
| `"Approved backups serve all uses."` | DR isolates from BI and AI training | Strict purpose boundaries |
| `"Migration finished = dumps cleaned."` | Staging, CDC, and CI linger quietly | Formal exit reviews |
| `"CI artifacts are harmless logs."` | Assertion diffs dump raw tables | Keep fixtures synthetic |
| `"Putting email in metric tags aids triage."` | Leaks PII while blowing cardinality | Safe aggregate tags only |
| `"Zero scanner alerts = zero risk."` | Blind formats and `403`s stay silent | Track `UNKNOWN` explicitly |
| `"Revoking user rights deletes their exports."` | Stored files and links outlive users | Reconcile disposition ledger |
| `"Legal holds permit marketing reuse."` | Preservation forbids unrelated processing | Restrict holds tightly |
| `"Keep reference CSVs forever without TTL."` | Unbounded copy risk accumulates | Enforce approved expiries |
| `"One-time waivers stay valid forever."` | Scope/recipient drift voids old sign-offs | Time-boxed reapproval |
| `"100% tagged catalogs mean compliance."` | Runtime jobs drift away from tags | Inspect actual output bytes |
| `"No download logs confirms nobody downloaded."` | Incomplete telemetry hides exfiltration | Report uncertainty candidly |
| `"Deny all exports guarantees privacy."` | Paralyzes valid reporting and grading | Test positive utility paths |
| `"More columns yield better analytics."` | Noise and privacy risk degrade utility | Purpose-curated datasets |
| `"Fix erroneous exports after sending."` | Offline downloads stay beyond recall | Contain & notify upfront |

## 34. Frequently Asked Questions

**Q1. Are full-table exports always wrong?** No. Authorized DR backups and migrations are valid under strict purpose, IAM, retention, and restore rules—the anti-pattern is dumping excess columns/rows for unrelated workflows.

**Q2. Why is `SELECT *` dangerous?** It silently sweeps future columns alongside wide row counts, amplifying exposure whenever written outside secure DB boundaries.

**Q3. Is adding a `WHERE` filter enough?** No; you still need column allowlists, server-verified tenants, purpose, recipient clearance, and copy governance.

**Q4. Should we ban `SELECT *` everywhere in the repo?** Never blindly—allow reviewed cases like backups/migrations while requiring strict projections on reports and APIs.

**Q5. Does pagination enhance privacy?** It improves memory and latency rather than limiting total records scraped across pages.

**Q6. What does streaming solve?** Streaming bounds JVM heap memory over large legitimate jobs without filtering unnecessary fields or rows.

**Q7. Can ORM `findAll()` cause leaks?** Yes—by serializing full entities, pulling lazy relations, shipping newly added columns, or dumping `toString()` to logs.

**Q8. Are DTOs sufficient protection by themselves?** They are critical yet still require live serialization checks, authorization enforcement, and target/TTL controls.

**Q9. What is a field allowlist?** An exact positive enumeration of columns authorized for a specific purpose and recipient—not a sloppy `"remember to drop passwords"` list.

**Q10. Can table-level classification authorize exports?** Never—tables contain mixed categories requiring field, row, and purpose evaluations.

**Q11. Why don't DB admins hold automatic export rights?** Administering operations differs fundamentally from distributing personal data externally; enforce action- and purpose-based permissions.

**Q12. Can instructors export learner lists?** Yes for assigned courses and required grading fields under policy—never across entire organizations.

**Q13. How do you block cross-tenant exports?** Derive tenants server-side from verified principals, require tenant keys on joins/RLS, tightening DB grants, and test negative cross-tenant paths.

**Q14. Can client-passed `tenantId` be trusted?** Never directly—always match against authenticated session/principal permissions.

**Q15. When should we choose aggregates?** Whenever business decisions need counts, rates, or trends rather than individual identities, verified by disclosure and utility reviews.

**Q16. Are aggregated numbers inherently anonymous?** Never—tiny cells, unique cohorts, and differencing across overlapping releases reveal individuals.

**Q17. Does `k`-anonymity guarantee full anonymization?** No; residual risk depends on chosen quasi-identifiers, cohort sizes, auxiliary data, and attribute inference.

**Q18. Does hashing emails anonymize exports?** Not by default—stable digests enable linkage and crack quickly via dictionary lookups.

**Q19. Can `learnerRef` safely replace email in exports?** Only when the specific purpose truly demands subject-level reconciliation—remembering stable IDs stay personally linkable.

**Q20. Are 1M-row reports always riskier than 100-row exports?** No; sensitivity, reachability, and purpose dictate impact—100 exposed password reset tokens outweigh massive public catalogs.

**Q21. How do you narrow down needed fields?** Start from exact consumer contracts and challenge every field: `"What breaks if removed—can aggregates replace it?"`

**Q22. What happens when upstream tables add new columns?** Schema diffs trigger category reviews; output allowlists exclude new columns automatically until vetted, backed by CI file checks.

**Q23. How do you govern user-chosen dynamic export columns?** Expose strictly server-defined allowlists scoped by identity and purpose—never raw SQL names or `*`.

**Q24. Should reports query SQL views?** Dedicated views aid encapsulation provided underlying table grants, view ownership semantics, and tenant scopes are rigorously locked.

**Q25. Does RLS guarantee zero cross-tenant leaks?** Not alone—`BYPASSRLS`, table owners, connection pool reuse, and unguarded views still leak if untested.

**Q26. Why does SQL `GROUP BY` still touch large data volumes?** The database scans full input sets before emitting small aggregates—budget compute/indexes independently from output size.

**Q27. Why does `COUNT(DISTINCT ...)` matter?** When learners submit multiple attempts, `COUNT(*)` inflates headcounts inaccurately.

**Q28. Do CSV exports carry risks beyond PII leaks?** Yes—formula injection from leading `=`, `+`, `-`, `@` cells plus character-encoding bugs.

**Q29. How can XLSX files leak unseen data?** Through hidden tabs, defined names, comments, and embedded blobs—validate entire workbooks rather than active tabs.

**Q30. Is drawing black boxes over PDFs real redaction?** No—searchable underlying text, OCR streams, and metadata often remain extractable.

**Q31. If a JSON DTO omits `email`, is it safe?** Not automatically—check nested debug objects, headers, logs, and reflection serializers.

**Q32. Does converting to Parquet strip PII?** No; columnar files keep all exported columns and metadata requiring identical schema governance.

**Q33. Should approved reports go out over email?** Depends on purpose, recipient, and policy—controlled expiring portals generally beat untraceable email forwarding.

**Q34. Do signed URLs fully secure exported objects?** They provide temporary bearer links—still enforce IAM, non-logging of tokens, object retention, and copy tracking.

**Q35. Do `CONFIDENTIAL` object tags stop anonymous bucket downloads?** No—bucket policies and ACLs dictate access independently of governance tags.

**Q36. If a vendor signed a DPA, why keep field allowlists?** DPAs state legal boundaries without rewriting overly greedy SDKs or export pipelines.

**Q37. Does feeding whole tables to AI providers improve assistants?** Rarely safely—prefer public docs, synthetic fixtures, or tightly minimized approved fields.

**Q38. Are embeddings anonymous?** No—vectors preserve linkability and leak source semantics.

**Q39. Are datasets labeled `"synthetic"` guaranteed harmless?** Never by filename alone—prod-derived masks and overfit AI generators still leak.

**Q40. Can BI dashboards query full DR backups directly?** No; reserve backups for recovery/preservation and serve BI via dedicated approved data products.

**Q41. Can export retention be computed purely from sensitivity labels?** Labels provide inputs only—real TTLs come from purpose, category, law, contracts, holds, and copy type.

**Q42. Does deleting the active object erase a file?** Not while noncurrent object versions, replicas, vault backups, and offline downloads linger.

**Q43. Does `HTTP 202` on delete confirm disposal?** Never—it acknowledges queuing only; verify post-conditions within scope.

**Q44. What if DLP scanners hit permission errors?** Report `UNKNOWN`/`STALE` and alert immediately—never emit zero-findings green badges.

**Q45. Why inspect logs on export services?** Failed exports routinely dump stack traces, SQL binds, raw rows, and signed URLs even when final CSVs stay clean.

**Q46. Can Prometheus metric labels track `learnerRef`?** No—leaks linkable identifiers while causing metric cardinality explosions.

**Q47. What comes first when catching a public full-table dump?** Halt generation, lock access/links, preserve minimal forensics, assess copies/impact, patch root causes, and verify cleanup per authority.

**Q48. Do missing download logs prove zero external access?** No—log blind spots yield `UNKNOWN`, never confirmed zero access.

**Q49. Why write positive export tests alongside negative blocks?** Because approved reports, graded rosters, and DR backups must function reliably without breaking business utility.

**Q50. What is the single highest-impact improvement?** Define exact business output contracts upfront—enforcing authorization plus DB-side field/row projection before bytes ever leave the database.

## 35. Practical Exercises: Replacing Full-Table Exports With Minimal Data Products

Assume a learning platform on Spring Boot, PostgreSQL, Kafka, object storage, BI, and external vendors. Use strictly **synthetic data** in isolated sandboxes—never export real student profiles or bypass unauthorized controls.

### 35.1. Anti-Pattern Identification

1. Contrast `SELECT *` inside an authorized DR backup vs. a monthly learner report.
2. List 10 fields irrelevant to a quarterly completion count report.
3. Distinguish `SELECT`, `EXPORT`, `SHARE`, and `PUBLIC_PUBLISH`.
4. Explain why `findAll()` streamed straight to CSV stays a full-table export.
5. Map data flows from primary DB → CSV → shared drive → inbox → notebook → vendor.
6. Classify contact details, scores, credentials, support notes, and timestamps.
7. Explain why a CSV containing reset tokens in just 1% of rows triggers elevated review.
8. Pinpoint shadow copies in CI logs, APM spans, ORM `TRACE` binds, caches, and backups.
9. Threat-model a research vendor holding public student enrollment lists.
10. Separate data-subject harm from database CPU/availability strain.
11. Assess hashing emails and keeping stable `learnerRef` inside bulk extracts.
12. Name 5 business purposes needing zero individual IDs.
13. Draft a PR review checklist asking `"do we actually need every field?"`
14. Specify conditions permitting an instructor to export course-scoped learner rows.
15. Design tracking for exported copies distributed beyond central object buckets.

### 35.2. SQL and Data Contracts

16. Rewrite `SELECT * FROM learner_profile` into a strict minimal projection.
17. Write a tenant-scoped `COUNT(DISTINCT learner_ref)` aggregate by quarter and `course_group`.
18. Demonstrate cross-tenant collision bugs when joining on `learner_ref` without `tenant_ref`.
19. Compare `COUNT(*)` vs. `COUNT(DISTINCT learner_ref)` on synthetic repeat attempts.
20. Specify a locked 3-column output schema rejecting additional keys.
21. Write a test adding `guardian_phone` upstream while asserting unchanged 3-column CSVs.
22. Design DB view and role grants restricting report consumers away from base tables.
23. Document PostgreSQL RLS caveats around table owners and `BYPASSRLS`.
24. Wire trusted `tenantScope` extraction from verified principals rather than caller query params.
25. Optimize indexes/partitions while explaining why speed and privacy remain separate gates.
26. Add snapshot isolation or cutoff timestamps ensuring consistent multi-batch reads.
27. Implement composite keyset pagination cleanly across multi-attempt tables.
28. Explain why `LIMIT`/`OFFSET` fails to cap authorized export breadth.
29. Write count/quality reconciliation SQL printing zero raw personal records.
30. Analyze utility loss vs. privacy protection when suppressing rare groups.

### 35.3. Java/Spring Boot, CI, and Exporters

31. Implement `CompletionReportRow` omitting emails, names, and grades.
32. Define repository interfaces yielding DB-computed aggregates.
33. Build a policy evaluator consuming principal, purpose, tenant, and recipient.
34. Write a negative test rejecting caller-sent `classification=PUBLIC`.
35. Write a negative test blocking Tenant A from exporting Tenant B.
36. Write a positive test letting instructors export strictly their assigned roster.
37. Verify serialized CSV headers match the exact approved list.
38. Verify nested JSON excludes stray `debug.user` properties.
39. Seed synthetic email/token canaries and scan logs, CSVs, and CI artifacts.
40. Simulate an 80% export crash confirming partial objects stay quarantined.
41. Design idempotent `exportRef` tracking preventing duplicate retry objects.
42. Test CSV formula-injection neutralization across synthetic `=`, `+`, `-`, `@` cells.
43. Build a CI schema-drift gate firing whenever personal columns appear.
44. Manage transactional stream lifecycles safely in Spring Boot.
45. Set rate, row, byte, and concurrency limits without conflating them with authorization.

### 35.4. Destinations, Retention, Vendors, and Audits

46. Configure object bucket IAM and recipient TTLs for a confidential CSV.
47. Assert unauthenticated or mismatched roles fail downloads cleanly.
48. Check current and noncurrent object versions alongside historical links.
49. Build SQL export ledger tables spanning requests, artifacts, and observations.
50. Simulate scanner `403`s verifying dashboards display `STALE`/`UNKNOWN`.
51. Contrast retention schedules for report exports vs. DR backups.
52. Explain why vendor `202 Accepted` delete calls fall short of physical purge proof.
53. Draft a DPA/contract audit checklist for an external analytics vendor.
54. Test blocking RAG ingestion from pulling full raw gradebooks.
55. Replace prod clones in unit/load tests using deterministic synthetic generators.
56. Draft incident triage steps for a `"Anyone with link"` CSV carrying 10,000 learners.
57. Distinguish confirmed download receipts from open link exposure.
58. Plan vendor offboarding covering token revocation, links, and backups.
59. Emit Prometheus metrics and audits free of emails and `learnerRef` labels.
60. Compile a go/no-go release assessment naming verified scope and unknowns.

### 35.5. Scenario Challenges

**Scenario A:** Graders need 25 learners in one assigned course, yet generic UI exports fetch 300,000 profiles client-side to filter locally. Identify source query, authZ, and artifact fixes.

**Scenario B:** A quarterly report aggregates cleanly yet one `courseGroup` holds a single student—and a partner publishes enrollment tables weeks later. Design small-cell checks and change-triggered re-reviews.

**Scenario C:** A BI dashboard suppresses PII visually while its XLSX download tucks a hidden tab holding full customer contacts. Propose workbook format checks and legacy file cleanup.

**Scenario D:** APM traces record raw SQL bind parameters whenever a report fails despite clean final CSVs. Distinguish output gates from pipeline-wide hygiene and patch error logging.

**Scenario E:** A valid DR snapshot gets recycled to seed an AI training corpus. Clarify purpose/contract breaches, minimization, derived feature re-ID risks, and copy disposal.

### 35.6. Evaluation Criteria

Passing submissions show clear business purpose, source-enforced row/field allowlists, privacy and utility balance, principal/tenant/recipient authZ, byte/format/log/CI verification, and versioned copy disposition—never conflating reads with shares, hashes with anonymity, or backups with BI reports.

## 36. Capstone Mini-Lab: Fixing a `findAll()` Exporter

### 36.1. Objective

Stand up a small sandbox holding synthetic learner/completion tables across two tenants, a mock report endpoint, and local mock object storage. Demonstrate the legacy `findAll()` over-export, migrate to explicit DB projections/aggregates, verify authZ and schema gates, balance privacy vs. utility, enforce TTLs, and log safe audits using zero live records or secrets.

### 36.2. Synthetic Dataset

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-A-01",
    "courseGroup": "BACKEND",
    "completionState": "FINAL",
    "completedAt": "2026-02-03T09:10:00Z",
    "email": "learner.a01@example.test",
    "guardianPhone": "SYNTH-PHONE-017",
    "score": 83
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-B-01",
    "courseGroup": "DATA",
    "completionState": "FINAL",
    "completedAt": "2026-02-04T10:15:00Z",
    "email": "learner.b01@example.test",
    "guardianPhone": "SYNTH-PHONE-018",
    "score": 91
  }
]
```

Expand fixtures to span multiple learners, repeat attempts, single-person cohorts, out-of-window rows, `NULL` values, edge course names, and synthetic `supportNote`s without mirroring real individuals.

### 36.3. Input Job Contract

```yaml
mini_lab_export_contract:
  export_ref: EXPORT-LAB-SYNTH-017
  source_ref: COURSE-COMPLETION-SYNTH-v1
  source_mode: SYNTHETIC_ONLY
  output_type: QUARTERLY_COMPLETION_COUNT
  authorized_tenants: [SYNTH-TENANT-A]
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completed_learner_count
  forbidden_fields:
    - learnerRef
    - email
    - guardianPhone
    - score
    - supportNote
  purpose_ref: SYNTH-QUALITY-REPORT
  recipient_ref: SYNTH-QUALITY-ANALYST
  privacy_rule_ref: SYNTH-DISCLOSURE-REVIEW-v1
  retention_rule_ref: SYNTH-REPORT-EXPIRY-v1
  unknown_field_policy: DENY
```

YAML represents test input only—actual Java/SQL services resolve permissions from verified server contexts rather than trusting caller requests.

### 36.4. Lab Pipeline

```mermaid
flowchart TD
    SRC[("Synthetic source DB")]
    BAD["Legacy findAll → CSV all columns"]
    DET["Detect forbidden fields / wrong tenant"]
    FIX["Scoped SQL aggregate + fixed DTO"]
    AUTH["Verify role, purpose, tenant, recipient"]
    TMP[("Restricted staging artifact")]
    QA["Test actual CSV schema, privacy and utility"]
    GATE{"Approve release?"}
    PORTAL["Authorized download with expiry"]
    HOLD["Deny / restricted review"]
    LEDGER[("Safe export/retention ledger")]
    SRC --> BAD --> DET --> FIX --> AUTH --> TMP --> QA --> GATE
    GATE -->|"Yes"| PORTAL --> LEDGER
    GATE -->|"No or unknown"| HOLD
```

In live production, authorization runs **before any source query executes** rather than sitting downstream of `FIX`—this educational diagram depicts the progression from diagnosing flaws to building controls.

### 36.5. Lab Steps

1. Provision synthetic tables and load two-tenant fixtures.
2. Build a legacy mock exporter running `findAll()` into CSV.
3. Verify unapproved columns appear; keep outputs isolated locally.
4. Define the approved output contract alongside source field classifications.
5. Write SQL `COUNT(DISTINCT learner_ref)` grouped by quarter and `course_group`.
6. Inject tenant scope strictly from verified mock principals.
7. Map results to explicit DTOs matching exact CSV header ordering.
8. Add `guardianPhone2` to source tables; confirm outputs stay locked.
9. Test Tenant B user fetching Tenant A reports → verify `DENY`.
10. Test non-exporting reader attempting bulk export → verify `DENY`.
11. Trigger a single-person `course_group` cohort → route to disclosure review.
12. Reconcile exact counts against protected synthetic ground truth.
13. Write staging CSVs under strict mock bucket ACLs.
14. Confirm anonymous or wrong-role reads fail.
15. Generate `v1` and `v2` object versions; track both in the inventory.
16. Inject synthetic canaries into crash/error paths; verify shared logs stay clean.
17. Test formula-leading cells (`=`, `+`, `-`, `@`) against neutralization checks.
18. Abort jobs mid-stream verifying partial artifacts remain quarantined.
19. Set artifact expiries and log safe metadata refs cleanly.
20. Simulate async `202` delete calls → keep state `ACKNOWLEDGED`, not `VERIFIED`.
21. Verify clean artifacts reject retrieval across observed storage APIs.
22. Simulate uninspectable offline vendor copies → record `UNKNOWN`, never zero.
23. Verify legitimate analyst flows pull accurate reports effortlessly.
24. Verify `ROLE_ADMIN` raw profile dumps fail when purpose mismatches.
25. Publish final summary covering privacy/utility, lineage, owners, proof, and next actions.

### 36.6. Example Evaluation Output

```yaml
mini_lab_result:
  lab_ref: EXPORT-LAB-SYNTH-017
  source_mode: SYNTHETIC_ONLY
  checks:
    legacy_find_all_overcollection: FINDING_CONFIRMED_IN_TEST
    explicit_column_contract: PASS
    tenant_and_action_scoping: PASS
    aggregate_correctness: PASS_IN_TESTED_SCOPE
    small_cell_disclosure: REVIEW_REQUIRED
    object_download_authorization: PASS
    synthetic_canary_absence_in_logs: PASS_IN_TESTED_SCOPE
    failure_partial_artifact_cleanup: PASS_IN_TESTED_SCOPE
    historical_file_versions: REVIEW_COMPLETE_IN_TEST
    vendor_offline_copy: UNKNOWN
  overall: PARTIAL_WITH_DOCUMENTED_UNCERTAINTY
```

Passing a sandbox lab never certifies live production exporters, BI tools, vendor backups, or DSAR operations—state explicit live verification gaps candidly.

### 36.7. Regression Drills

Re-run against schema additions, new partners, expired sign-offs, accidental `SELECT *` commits, cross-tenant joins, page scraping, APM span leaks, object version bloat, and new AI index consumers—logging explicit failure reasons rather than blanket `"all green"`.

### 36.8. Lab Conclusion

**Success means bytes cross trust boundaries strictly after verified selection, authorization, content vetting, recipient bounds, and lifecycle binding**—not merely shipping smaller CSVs in streaming buffers.

## 37. Pre-Deployment Exporter Review Checklist

### A. Business Purpose and Data Minimization

- [ ] Concrete business question, authorized requester, and accountable owner identified.
- [ ] Output product, grain, and business counts (`learner` vs. `attempt`) specified.
- [ ] Aggregates, projections, or views evaluated prior to full-table extracts.
- [ ] Row eligibility verified across tenants, courses, periods, retention, and holds.
- [ ] Exported columns positively allowlisted; zero arbitrary `SELECT *`.
- [ ] Unmapped or newly added source columns excluded by default.
- [ ] Raw emails, guardian contacts, scores, notes, and tokens omitted unless essential.
- [ ] Pseudonyms, hashes, and rare QIs reviewed for linkability.
- [ ] Aggregates cleared via small-cell disclosure and utility checks.
- [ ] Legitimate full backups/migrations isolated behind dedicated workflows.

### B. Authorization and Trusted Scopes

- [ ] Server checks roles, `EXPORT` action, purpose, and data owner approval.
- [ ] Tenant, course, and subject boundaries derived from trusted principals.
- [ ] Client-supplied `tenantId`, `classification`, and `isApproved` ignored as authority.
- [ ] Distinct permissions enforce read, export, share, and public publishing.
- [ ] DB service roles restricted to approved views/columns/rows wherever feasible.
- [ ] RLS, view owners, and pooled connections tested under effective runtime roles.
- [ ] Cross-tenant, unassigned-course, and wrong-subject requests denied cleanly.
- [ ] Admin/break-glass dumps log rationale, scope, approvers, TTL, and audits.
- [ ] Stale policy/approval caches revalidated pre-query and pre-publish.
- [ ] Positive tests confirm approved reports and scoped rosters stay usable.

### C. SQL, Java, and Format Correctness

- [ ] Explicit SQL field projections prevent materializing unused sensitive columns.
- [ ] Joins enforce tenant predicates and verified cardinality assumptions.
- [ ] Aggregates compute accurate dedup, null handling, and calendar bounds.
- [ ] DTO projections stay strictly decoupled from ORM entities and tested on raw bytes.
- [ ] Streaming/pagination manage memory cleanly without weakening total export bounds.
- [ ] Deterministic ordering, snapshot cutoffs, and idempotent retries verified.
- [ ] CSV headers/quoting valid and formula-injection safeguards tested.
- [ ] XLSX hidden tabs/comments, PDF text layers, and Parquet metadata scanned.
- [ ] Deep JSON payloads checked free of uncontracted nested keys.
- [ ] Partial failures stay quarantined with automated manifest cleanup.

### D. Recipients, Storage, and Copy Lifecycles

- [ ] `recipientRef`, purpose, destination, region, and contracts approved.
- [ ] Object bucket IAM, ACLs, public-access blocks, encryption, and KMS hardened.
- [ ] Signed URLs tightly scoped/expiring, absent from logs and telemetry.
- [ ] Shared drive forwarding and offline recipient risks evaluated.
- [ ] `exportRef` and exact versions registered inside protected copy ledgers.
- [ ] Source-to-output lineage tracks current and noncurrent object versions.
- [ ] `retentionPolicyRef` maps to concrete triggers, holds, and disposition actions.
- [ ] Vendor logs, backups, and subprocessors assigned owners and honest assurance grades.
- [ ] Deletion workflows distinguish `REQUESTED`, `ACKNOWLEDGED`, `VERIFIED`, and `UNKNOWN`.
- [ ] Restores and replays reconcile deletion ledgers prior to serving.

### E. Logs, CI, and Monitoring

- [ ] Logs, error handlers, SQL binds, and HTTP traces capture zero raw payloads.
- [ ] Metric labels stay strictly low-cardinality—zero emails, IDs, or URLs.
- [ ] CI synthetic canaries use zero live customer PII.
- [ ] Upstream schema diffs fire export contract and privacy reviews.
- [ ] Unauthorized bulk query routes closed across API, BI, and DB accounts.
- [ ] DLP and multi-format scanners document coverage, freshness, and limits.
- [ ] Scanner permission failures flag `UNKNOWN`/`STALE`—never green passes.
- [ ] Dashboards separate created, active, overdue, and verified-disposed counts.
- [ ] Audits log actors, fields, scopes, purposes, recipients, and TTLs—zero raw rows.
- [ ] Incident playbooks address public/external full exports and leaked tokens.

### F. Governance, Exceptions, and Handover

- [ ] Classification, category, and retention owners appointed and versioned.
- [ ] High-risk exports enforce delegated approvals and SoD.
- [ ] Temporary waivers hold tight scopes, reasons, compensating controls, and expiries.
- [ ] Legal holds and data-subject rights verified per jurisdiction.
- [ ] Documentation states approved usage clearly instead of advising full dumps.
- [ ] Security, product, and CI leads align on paired positive/negative checks.
- [ ] QA and audit evidence omits real subject/vendor PII.
- [ ] Temporary migration and backup privileges revoke cleanly post-cutover.
- [ ] Accountable owners and due dates track `UNKNOWN` copies and policy drift.
- [ ] Go-live proceeds solely with verified output bytes, ACLs, and expiry evidence.

## 38. Roadmap: Migrating From Full-Table Exports to Governed Exports

### 38.1. Discovery Phase

Inventory every script, cron job, API endpoint, BI download, `COPY`, and ETL connector running `SELECT *` or `findAll()`. Classify by actual purpose, data classes, access paths, recipients, and downstream copies rather than labeling every query an instant breach.

**Deliverable:** Risk-prioritized inventory listing owners, categories, volumes, recipients, purposes, and unknowns.

### 38.2. Prioritization Phase

Target exports carrying live secrets, contacts, grades, notes, cross-tenant exposure, public links, or external processors upfront—fixing a 10 KB public contact CSV well ahead of hardened internal DR backups.

**Deliverable:** Ranked backlog, immediate containments, scoped workflow waivers, and assigned leads.

### 38.3. Contract Definition Phase

Author formal output contracts per job—separating cohort aggregates, course-scoped rosters, DSAR extracts, and DR backups rather than sharing one generic dump endpoint.

**Deliverable:** Versioned approvals, SQL/DTO specs, policy contracts, and test matrices.

### 38.4. Refactoring Phase

Swap `findAll()` and entity serializers for DB projections/aggregates, narrow DB roles and tenant joins, add quarantine staging gates, lock destinations, and bind TTLs before layering streaming optimizations.

**Deliverable:** Hardened exporters, resource guards, and active copy ledgers.

### 38.5. Verification Phase

Run synthetic negative suites across wrong tenants, column additions, credentials, log canaries, hidden formats, versions, and unapproved vendors paired with positive utility checks—asserting live output bytes and runtime ACLs.

**Deliverable:** Versioned evidence pairing privacy, utility, and authZ outcomes with honest scope notes.

### 38.6. Legacy Decommissioning

Shut down legacy dump crons, drop standing privileges, sweep historical exports, bucket versions, inboxes, BI caches, CI, and vendors—disposing strictly per hold/DR/retention authority instead of wiping valid backups rashly.

**Deliverable:** Decommission checklist tracking `verified`/`assured`/`unknown` per copy.

### 38.7. Continuous Monitoring

Watch schema drift, allowlist rejections, blocked export spikes, overdue artifacts, scanner health, copy lineage, and expiring waivers—re-evaluating whenever purposes, vendors, schemas, or AI consumers shift.

**Deliverable:** Live control effectiveness and gap dashboards rather than vanity tag counts.

### 38.8. Impact Measurement

Track shrinking exposed fields/subjects, reduced recipient sprawl, purged orphaned exports, and falling leak findings alongside intact report accuracy and reliable operations—never confusing smaller byte transfers alone with full compliance.

## 39. Decision Guide: When to Aggregate, Project, Detail-Export, or Back Up?

### 39.1. Decision Branch

```mermaid
flowchart TD
    PURPOSE["What is the approved business purpose?"]
    AGG{"Need only cohort statistics?"}
    DETAIL{"Need specific subject-level records?"}
    DR{"Need full-fidelity recovery/migration?"}
    A["Server-side aggregate with disclosure review"]
    B["Scoped row + column projection with authz"]
    C["Controlled backup/migration process with DR plan"]
    D["Deny/review necessity and alternative"]
    G["Recipient, destination, retention and evidence gates"]
    PURPOSE --> AGG
    AGG -->|"Yes"| A --> G
    AGG -->|"No"| DETAIL
    DETAIL -->|"Yes"| B --> G
    DETAIL -->|"No"| DR
    DR -->|"Yes"| C --> G
    DR -->|"No"| D
```

Complex workflows may combine output artifacts with extra legal hold, AI, consent, or contract checks—use as a design aid alongside formal policy engines.

### 39.2. Choose Aggregates

When teams need counts, averages, or cohort trends, compute summaries inside trusted compute while auditing small cells, differencing risks, exact statistical metrics, and business utility.

### 39.3. Choose Scoped Row Projections

When authorized instructors grade rosters, query strictly assigned learners/courses and essential grading columns under verified relationships, bounded periods, approved recipients, and audits.

### 39.4. Choose Dedicated Backups/Migrations

When DR or platform cutovers demand full fidelity, run dedicated hardened jobs locking keys, IAM, snapshots, rollbacks, copy inventories, and isolated recovery drills—never lending backup files to BI or AI training.

### 39.5. When Stakeholders Vaguely Ask `"Everything"`

Push back when callers cannot justify specific fields: prototype with minimal synthetic schemas to compare utility—refusing `"just in case"` dumps without carelessly snapping undocumented critical dependencies.

### 39.6. Legacy Sources Lacking Projection Support

If a legacy appliance exports strictly full dumps, engineer architectural fixes or isolate transforms inside hardened enclaves blocking egress until projected and stripped under tight TTLs and copy proof.

### 39.7. When Policy or Scanners Drop Offline

Fail closed (`DENY` / `REVIEW_REQUIRED`) on high-risk exports rather than silently passing—logging safe codes, notifying owners, and relying solely on pre-approved time-bounded continuity designs.

### 39.8. Hallmark of a Sound Decision

Account clearly for purpose, exact fields, authorized subjects, recipients, boundaries, risks, visible/unknown copies, lifecycles, and proof—remembering `"query ran without errors"` never proves a lawful or safe export.

## 40. Summary

### 40.1. Beyond Unoptimized SQL

`SELECT *`, generic `findAll()`, and bulk extracts turn guarded database records into scattered CSVs, JSON files, Parquet stores, PDFs, and vector indexes carrying weaker ACLs, unpredictable retention, and broader recipients.

### 40.2. Core Fix

**Design outputs before writing queries.** Define data products by purpose, field allowlists, verified tenant/row boundaries, aggregation grain, actors, recipients, destinations, and expiries—computing projections/aggregates inside the DB rather than dumping everything first and trimming afterward.

### 40.3. Separate Minimization From Availability

Authorized DR backups and migrations remain essential behind strict boundaries—never mix backup mechanics with BI exports, while preserving genuinely needed scoped row workflows for authorized users.

### 40.4. Numeric Accuracy Remains Mandatory

Stripping PII while double-counting quiz attempts, crossing tenant lines, losing paginated rows, or breaking critical cohorts still produces broken software. Privacy, utility, integrity, authorization, and throughput require equal rigor.

### 40.5. Govern Outbound Lifecycles

Every export artifact carries `copyRef`, source/version, recipient, owner, audit history, classification, policies, holds/TTLs, and verified disposition—recognizing expired URLs or wiped latest objects leave historical copies behind.

### 40.6. Verify Continuously

Assert actual SQL, serialized DTOs, file formats, hidden metadata, tenant/role denials, drift gates, log canaries, CI cleanliness, vendor scopes, bucket ACLs, and disposition readbacks—surfacing blind spots candidly instead of mistaking silent broken scanners for perfection.

### 40.7. End-to-End Module Workflow

Across `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, execution follows: **inventory & classify → establish purpose/necessity → minimize fields & rows → authorize actors/tenants/recipients → enforce export contracts/projections/aggregates → test privacy/utility/integrity → stage & release safely → verify retention/deletion/backup/vendor copies → monitor, respond, and re-review**.

### 40.8. Key Takeaways & Directional References

Three enduring takeaways:

1. **Holding `SELECT` never grants authority to export or share whole tables.** Evaluate queries, purposes, and recipients independently.
2. **Minimize columns and rows at the source, not just in final output files.** Upstream staging buffers, logs, and connectors create copies that persist even after post-filtering.
3. **Authorized exports require post-condition proof.** Verify live artifacts match field contracts, permissions hold, logs/errors stay clean, expiries/ledgers track copies, and blind spots remain honestly reported.

**Directional references:** NIST Privacy Framework and information security practices; OWASP API Security, Authorization, Sensitive Data Exposure, Logging, and Injection guidance; PostgreSQL query planning, RLS, views, and `COPY` docs; Spring Data JPA, Spring Security, Jackson, JDBC streaming, and JUnit documentation; cloud object storage IAM, versioning, and lifecycle guides; DLP, data minimization, retention, and de-identification practices; plus vendor-specific data processing, storage retention, and AI terms. All SQL, Java, YAML, JSON, PromQL, Mermaid, IDs, and case studies in this lesson are **strictly illustrative for learning** rather than production-ready code, approved policy, anonymization certification, or legal advice—always verify exact software versions, tool behaviors, business purposes, permissions, contracts, data classes, live outputs, and verification evidence in context.
