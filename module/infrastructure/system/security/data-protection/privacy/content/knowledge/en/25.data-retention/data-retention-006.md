# Storage in Databases

> **Chapter:** Storage and Retention  
> **Scope:** Designing personal data storage in **databases** so only necessary data is retained, for valid purposes, with defined retention limits, proper access permissions, and enforceable deletion or restriction when required. This lesson links database design with Privacy by Design/Default, purpose limitation, minimization, data subject rights, sharing, retention, deletion, security, and privacy risk assessment.
>
> **Note:** Illustrative durations in code and scenarios are not default statutory periods. Real retention periods, exceptions, processing grounds, and storage obligations must be verified by **Data/Processing Owners, Privacy/Legal, and Records Management** per data category, purpose, and applicable law. SQL/Java snippets are architectural illustrations with documented limitations, not complete production systems.

## Learning Objectives

After completing this lesson, learners can:

1. Explain why **data remaining in a database** means the organization still governs permissions, purposes, retention, and risks—even if tables are hidden from UIs.
2. Build a **data inventory** down to tables, columns, records, copies, and purposes; distinguish direct identifiers, indirect identifiers, inferred data, sensitive data, and assessed non-personal data.
3. Design **retention policies** with start events, durations/end conditions, owners, dispositions, exceptions, and evidence; avoid assigning one blanket period to the entire database.
4. Translate retention policies into metadata, schemas, constraints, indexes, jobs, and PostgreSQL-aligned queries.
5. Compare **hard delete**, **soft delete**, **anonymization**, and **cryptographic erasure**; understand boundaries between logical deletion, DBMS deletion, and physical copy removal.
6. Identify data paths outside primary tables: foreign keys, audit/history, materialized views, CDC, caches, search indexes, read replicas, backups, object storage, queues, and analytics.
7. Design least-privilege access via **RBAC/ABAC, tenant isolation, Row-Level Security, DTOs, encryption, key management**, and audits that avoid copying excess personal info.
8. Safely execute and test retention batches: **idempotency, transactions, concurrency, `FOR UPDATE SKIP LOCKED`**, legal hold checks, and error handling.
9. Orchestrate deletion/restriction from **DSARs**, purpose completion, account closure, business requests, and retention schedules without wrongly wiping obligated records.
10. Build post-deletion verification, restores, vendor/subprocessor checks, and useful KPIs without creating a new personal data repository.

## 1. Why “It Saves to the Database” Is Not Good Design

A learning application stores:

```text
learner_id
email
phone
full_name
date_of_birth
course_progress
quiz_answers
support_notes
login_ip
device_id
newsletter_preference
```

The database may run smoothly, back up automatically, and serve APIs quickly. Yet when asked:

- Is `date_of_birth` genuinely needed for the defined learning purpose?
- Is `support_notes` copied into logs, indexes, and the data warehouse?
- When a learner stops using the service, which data stays, which deletes, and which event starts the clock?
- When a learner opts out of newsletters, does marketing stop even if the email remains needed for the account?
- If the profile deletes, do foreign-key tables, search indexes, and backups keep copies?
- Who may read plaintext, query across all tenants, or export whole tables?
- Could restoring an old snapshot accidentally **resurrect deleted data**?

—answers like “the database is encrypted” or “we have `deleted=true`” fall short.

**Design goal:** personal data carries **purpose, scope, owner, lifecycle, access rules, and evidence**. The database must support these across schemas, queries, services, operations, and downstream systems.

### 1.1. The Database Is One Stage, Not the Entire Lifecycle

```mermaid
flowchart TD
    C[Collected from learner] --> V[Validate purpose and needed fields]
    V --> W[Store in DB per tenant / purpose]
    W --> U[Use via scoped queries]
    U --> S{Share?}
    S -->|Approved| R[Recipient + field allowlist]
    S -->|No| X[Do not export]
    W --> E[Retention policy + expires_at]
    W --> D[DSAR and applicable rights]
    E --> H{Valid legal hold / exception?}
    H -->|Yes, scoped| L[Retain with controls and hold review]
    H -->|No| P[Disposition: delete / transform appropriately]
    D --> P
    P --> O[Outbox / purge cache, index, copies]
    O --> B[Backup lifecycle / restore reconciliation]
    B --> A[Minimal audit + verification]
```

The lifecycle is rarely strictly linear: purposes can change, individual rights can trigger early, and obligations to keep a subset may outlast other ended purposes.

## 2. Before Creating Tables: Classify Data and Purposes

No single “PII” attribute suffices for every system. Document:

- **Data categories:** email, name, phone, progress, quiz answers, behavioral history, device ID, IP address, free-text notes, inferences.
- **Subject groups:** learners, instructors, guardians, staff, partners.
- **Purpose:** account management, course delivery, support, abuse prevention, reporting, optional marketing.
- **Source:** forms, SDKs, user input, model inferences, vendors.
- **Necessity:** which exact fields are truly required for each purpose?
- **Contextual sensitivity:** a support note may contain health or personal details even if the schema column is just `TEXT`.
- **Data flows:** source tables, secondary columns, indexes, warehouses, logs, backups, recipients.
- **Owner:** who decides content and retention, who operates, who monitors?
- **Lifecycle:** creation, active use, end conditions, deletion/restriction, exceptions.

### 2.1. Data–Purpose–Storage Matrix

| Data Type | Typical Purposes to Assess | Where Stored? | Common Pitfalls |
| --- | --- | --- | --- |
| Account email | Login, service notices | Identity/profile DB | Reused for marketing without purpose check |
| Display name | Rendering learning UI | Profile DB | Exposed publicly or sent to partners |
| Learning progress | Resuming courses, instruction | Learning DB | Kept forever, exported to AI out of scope |
| Quiz answers | Grading/assessment | Assessment DB | Overbroad sharing, storing sensitive text |
| Support tickets | Resolving specific requests | Support DB | Free text collects excess info; logged in full |
| IP/device | Security or ops when justified | Event/log store | Used for ad profiling, missing TTL |
| Consent/choice evidence | Proving choices when relevant | Preference/evidence store | One global flag; withdrawal ignored |
| Transaction records | Transactional/accounting duties per law | Financial/records DB | Wrongly deleted with account or abused for ads |
| Aggregated data | Outcome reporting | Reporting DB | Small cohorts allow re-identification |
| Deletion/hold audits | Proving rights and retention | Governance DB | Creates new PII copy kept too long |

This table is a **design example**, not blanket authorization to collect or retain any category. Some data should never be stored upfront if purpose and conditions are unclear.

### 2.2. Free Text and JSONB Can Hide Uninventoried Data

A `support_note TEXT` or `metadata JSONB` column frequently receives unforeseen info: ID numbers, health details, relatives' names, tokenized URLs, or third-party data.

Recommended practices:

1. Constrain forms to avoid unnecessary input and guide users appropriately.
2. Prefer typed columns where feasible rather than using “miscellaneous JSON” as permanent storage.
3. Classify and restrict free-form columns more tightly than status columns.
4. Set distinct retention rules for attachments, metadata, and tickets.
5. Never stuff raw PII-laden requests/responses into `debug_payload` columns.
6. Audit copies created via logs, indexing, history tables, and analytics.
7. Treat inferred or AI-generated fields as data with their own lifecycle.

## 3. Separate Storage by Purpose, Not Just Entity Type

One learner can simultaneously hold:

- An account profile for login.
- Active course progress.
- Transaction receipts potentially under separate retention duties.
- Optional marketing preferences.
- Closed support tickets.
- Security event logs with separate limits.

Never apply one `retention_days=365` across the entire learner or keep every table until account deletion.

### 3.1. Why Purpose Governs Retention

Practical question:

> “Until when is this data category kept, to serve **which verified purpose or obligation**? What condition ends the need to retain it?”

An email address needed for an active account cannot automatically be used for newsletters without an active condition. Meanwhile, transaction records may carry independent retention duties yet must be blocked from unrelated uses.

### 3.2. Avoid a Single `isDeleted` Flag Across All Purposes

```text
learner:
  account_status: ACTIVE | CLOSED
  marketing_allowed: subject-specific rule
  support_ticket_status: OPEN | CLOSED
  transaction_record: retained under applicable obligation
  security_event: expires per security purpose
```

When an account closes, handling must inspect **each dataset, purpose, and retention obligation**, rather than firing an unconditional cascade or setting one `deleted` flag on profiles.

## 4. Retention Policy: Seven Minimum Components

A policy can be represented as a tuple:

```text
(data_category, purpose, start_event,
 duration_or_condition, disposition_action,
 exceptions, owner_and_evidence)
```

Where:

1. **Data category/purpose:** distinguishes transaction records, support, security events, marketing.
2. **Start event:** collection, ticket closure, account closure, transaction end, obligation expiry.
3. **Duration/end condition:** days/months/years **if approved**, or verified business condition.
4. **Disposition:** delete, transform to genuinely non-identifiable data when met, restrict under obligation, move to governed store.
5. **Exceptions/holds:** legal holds, disputes, active duties, strictly **scoped**.
6. **Owner/approval/version:** who verifies and approves policy changes.
7. **Evidence:** jobs, minimal audits, tests, backlog reports, downstream coordination outcomes.

### 4.1. Distinct Clock Start Points

| Dataset | Start Event to Consider | Anti-Pattern |
| --- | --- | --- |
| Security logs | Event time, or investigation closure under valid hold | Using user `last_login` to keep all logs |
| Support tickets | `resolved_at` or `closed_at` per policy | Resetting TTL whenever an agent opens to read |
| Learning accounts | Status change / account closure / other legal milestone | Deleting all data N days after account creation |
| Vouchers | Milestone starting/ending duty per applicable law | Using account closure date to delete vouchers |
| Optional events | Collection/event time and choice/purpose rules | Keeping forever for “future analytics” |
| Consent evidence | Retention suited to proof purpose and law | Merging all choices into one permanent flag |
| AI training records | Training purpose/cycle and real conditions | Using one day count ignoring model artifacts/copies |

Updating `updated_at` for a typo fix must not **restart the retention clock**. Bind clocks to purpose-meaningful events.

### 4.2. Retention Expiry Does Not Mean Instantaneous Deletion

Real systems distinguish:

- **Policy expiry milestone** (`expires_at`) marking when storage/use ceases to be permitted.
- **Disposition execution time** driven by job schedules and system capacity.
- **Verification milestone** confirming data no longer remains in required downstream systems.
- **Backup lifecycle milestone** governed independently.
- **Statutory rights response deadlines** when individuals submit requests.

Nightly batches need **controlled latency**, backlog alerts, and expedited paths when rights or duties demand faster action. Never substitute unmonitored crons for statutory timeframes.

## 5. Lifecycle States and Reasons Not to Delete

```mermaid
stateDiagram-v2
    [*] --> Active: Data needed for permitted purpose
    Active --> Restricted: Purpose paused / processing restricted
    Active --> Eligible: Need and corresponding limit ended
    Restricted --> Eligible: No remaining basis to keep subset
    Active --> Held: Scoped legal hold
    Restricted --> Held: Valid hold
    Held --> Restricted: Hold ended yet other duty remains
    Held --> Eligible: No remaining retention duty
    Eligible --> Disposing: Policy check and scope lock
    Disposing --> LocallyDeleted: Deleted/restricted in source DB
    LocallyDeleted --> Propagating: Syncing to replicas/recipients
    Propagating --> Verified: Appropriate evidence recorded
    Verified --> [*]
```

This is a **mental model**, not a rigid state machine for every row. Backup copies cannot be deleted instantaneously; they require separate states and safe restore controls.

### 5.1. Restricting Use Differs from Deletion

If a receipt must stay under a verified duty, confine it to a **records store** accessible only to authorized roles. Never use it for marketing merely because it was not deleted.

**Legal holds** may delay deletion within grounded scope, yet:

- They are never a “keep all customer data forever” flag.
- They require case references, data scope, authority, review dates, and release conditions.
- Access must be audited and blocked for unrelated purposes.
- Preserved records must not be improperly edited/deleted.
- Upon hold termination, recalculate retention/disposition instead of keeping forever.

## 6. Designing Schemas Linking Data and Policies

Practical designs separate:

- **Operational data:** profiles, course progress, tickets, transactions.
- **Policy catalogue:** purposes, data classes, versions, retention rules, approvals.
- **Disposition ledger:** deletion/restriction tasks and minimal evidence.
- **Legal holds:** scoped holds by dataset/subject/case.
- **Outbox:** cleanup requests for external copies.
- **Rights workflow:** DSARs, rectification/erasure/restriction, responses.

### 6.1. PostgreSQL: Hypothetical Operational Tables

```sql
CREATE TABLE learner_profile (
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    contact_email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    account_closed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, learner_id)
);

CREATE TABLE support_ticket (
    tenant_id UUID NOT NULL,
    ticket_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    case_state TEXT NOT NULL CHECK (
        case_state IN ('OPEN', 'RESOLVED', 'CLOSED')
    ),
    note_body TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, ticket_id),
    FOREIGN KEY (tenant_id, learner_id)
      REFERENCES learner_profile(tenant_id, learner_id)
);

CREATE INDEX support_ticket_retention_idx
ON support_ticket (expires_at, tenant_id, ticket_id)
WHERE expires_at IS NOT NULL;
```

**`expires_at` is a policy-computed outcome, not an arbitrary hardcoded day count.** `NULL` does not mean “keep forever”: it may reflect an open ticket or unverified metadata; detect records missing retention rules.

**FK Note:** The example links tickets to profiles. When deleting a profile, an unexpired ticket still under obligation may block deletion—which **may be right**. Design identifier separation, grounded retention, or multi-step workflows rather than forcing FK drops or unchecked `CASCADE` deletes.

### 6.2. Policy Catalogue Without PII Content

```sql
CREATE TABLE privacy_retention_policy (
    policy_id TEXT PRIMARY KEY,
    data_category TEXT NOT NULL,
    processing_purpose TEXT NOT NULL,
    start_event TEXT NOT NULL,
    retention_rule_ref TEXT NOT NULL,
    disposition_action TEXT NOT NULL CHECK (
      disposition_action IN (
        'DELETE', 'ANONYMIZE_AFTER_VALIDATION',
        'RESTRICT_AND_REVIEW'
      )
    ),
    legal_review_ref TEXT,
    owner_id TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVED', 'RETIRED'
      )
    ),
    policy_version TEXT NOT NULL,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);
```

Never treat an `APPROVED` row as legal proof if edit access to the policy table is unrestricted or lacks review trails.

### 6.3. Scoped Legal Holds

```sql
CREATE TABLE privacy_legal_hold (
    hold_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    subject_ref UUID,
    data_category TEXT NOT NULL,
    case_reference TEXT NOT NULL,
    legal_review_ref TEXT NOT NULL,
    scope_description TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    effective_from TIMESTAMPTZ NOT NULL,
    released_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE INDEX privacy_legal_hold_active_idx
ON privacy_legal_hold (
    tenant_id, subject_ref, data_category
) WHERE active;
```

This is hypothetical metadata; cases spanning multiple subjects, resources, or records need a **dedicated scope join table**. `subject_ref IS NULL` in this example **must not silently mean tenant-wide hold**: dataset/tenant holds require explicit policy and validation so a missing ID never freezes everything.

### 6.4. Ledger and Outbox for Disposition Tasks

```sql
CREATE TABLE privacy_disposition_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    record_type TEXT NOT NULL,
    record_reference UUID,
    policy_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN (
        'PLANNED', 'LOCAL_DONE', 'PROPAGATING',
        'VERIFIED', 'FAILED', 'EXCEPTION_REVIEW'
      )
    ),
    reason_code TEXT,
    occurred_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ
);

CREATE TABLE privacy_cleanup_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    record_type TEXT NOT NULL,
    record_reference UUID NOT NULL,
    operation TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    dispatched_at TIMESTAMPTZ,
    processing_attempts INTEGER NOT NULL DEFAULT 0
);
```

Because `record_reference` can still constitute personal data if linkable, **ledgers and outboxes also need retention, access limits, and unlinking/deletion rules**. In production, avoid permanent foreign keys from audit tables pointing at records meant to be deleted.

### 6.5. Data and Policy Flow Diagram

```mermaid
flowchart LR
    POLICY[Approved retention policy] --> CLOCK[Purpose-specific expiry calculation]
    CLOCK --> DB[(Operational DB)]
    HOLD[Scoped legal hold] -.-> CLOCK
    RIGHTS[Rights/request workflow] --> CLOCK
    DB --> JOB[Disposition worker]
    JOB --> LEDGER[(Minimal disposition ledger)]
    JOB --> OUTBOX[(Cleanup outbox)]
    OUTBOX --> CACHE[Cache / search]
    OUTBOX --> DW[Warehouse / downstream]
    OUTBOX --> VENDOR[Recipient / vendor]
    DB --> REPLICA[Read replica / CDC]
    DB --> BACKUP[Backup / PITR]
    BACKUP --> RESTORE[Restore + rights/policy replay]
    RESTORE --> JOB
```

## 7. Calculating `expires_at` Requires Purpose-Bound Logic

Never write a blanket “default period” on every record:

```sql
-- Anti-example: keep every new record 365 days regardless of purpose or law.
INSERT INTO support_ticket (..., expires_at)
VALUES (..., CURRENT_TIMESTAMP + INTERVAL '365 days');
```

A sounder approach:

1. Identify the rule **approved for the data category and purpose**.
2. Identify the **clock-start event**.
3. Compute expiry per business/legal rules.
4. Record `retention_policy_id`, `policy_version`, or equivalent reference.
5. Handle policy changes, open records, and legal holds.
6. Run jobs detecting data **lacking a defined expiry** when one should exist.

### 7.1. Example: Ticket Closure Starts the Clock

```sql
-- :closed_at and :approved_retention_interval must come from
-- verified backend state and the policy catalogue.
UPDATE support_ticket
SET case_state = 'CLOSED',
    closed_at = :closed_at,
    expires_at = :closed_at + :approved_retention_interval
WHERE tenant_id = :trusted_tenant_id
  AND ticket_id = :authorized_ticket_id
  AND case_state IN ('OPEN', 'RESOLVED');
```

**Warning:** Accepting raw `INTERVAL` values from clients is wrong. The backend must map a **fixed policy ID** to an approved duration, handling timezones, calendar months/years, and edge cases. PostgreSQL stores `TIMESTAMPTZ` as instants; formatted output depends on session timezone. Retention defined by local calendar days or business days requires explicit rules to avoid off-by-one drift.

### 7.2. Calendar Duration vs. Fixed Intervals

“12 months from closure” can differ from “365 days from closure” across leap years or local timezone cutoffs. “After contract termination” also differs from “after account creation”.

If deadlines derive from statutes, verify **duration calculation and start dates**. The database only enforces the correctly computed timestamp—it never infers statutory rules from `INTERVAL`.

## 8. Data Minimization at Schema, Query, and Response Levels

### 8.1. Never Store Fields “In Case We Need Them Later”

Anti-pattern:

```sql
CREATE TABLE learner_profile_everything (
    learner_id UUID,
    email TEXT,
    phone TEXT,
    birth_date DATE,
    identity_document TEXT,
    location_history JSONB,
    health_notes TEXT,
    all_clicks JSONB
);
```

An “everything” table mixes purposes with conflicting retention limits, access controls, and risks. Any `SELECT *` easily leaks unneeded fields.

### 8.2. Split by Purpose and Access Boundaries

- Account profiles and preferences have different scopes from support tickets.
- Obligated vouchers should not share `DELETE CASCADE` with marketing data.
- Sensitive fields can live in separate schemas/tables with field-level encryption and stricter access if truly needed.
- Analytics should read views/aggregates rather than raw source PII.
- Job metadata should use minimal references, never full payload copies.
- Queries should return **DTOs/projections**, never serializing full ORM entities.

Example:

```sql
SELECT lesson_id, completion_status
FROM learner_progress
WHERE tenant_id = :trusted_tenant
  AND learner_id = :authenticated_learner
  AND lesson_id = :authorized_lesson;
```

Even with proper SQL filters, check **object permissions, purpose, and tenant** at the service and boundary layers. Scoped queries alone do not satisfy all duties.

### 8.3. Indexes Can Contain Personal Data

An index on `email` or `support_note` holds potentially identifying values. Search indexes and materialized views also duplicate data. **Never treat the primary table as the only place to manage.**

Watch closely for:

- Full-text indexes and external search engines.
- GIN indexes on JSONB holding user data.
- Slow-query logs recording literal PII.
- Materialized views or CDC consumers retaining records after source deletion.
- Temporary tables, DB dumps, and notebook query outputs.

## 9. Access Control, Tenant Isolation, and Least Privilege

Data with accurate retention can still suffer improper access while retained. Enforce:

- Strong identities for human users and service accounts.
- RBAC by role; ABAC/ReBAC by ticket, class, tenant, and active relationship.
- **Object-level authorization** preventing IDOR/BOLA: read only in-scope records.
- **Field-level restrictions** for sensitive attributes; treat exports as distinct operations.
- Per-service DB roles; never run applications as superuser.
- Parameterized queries preventing SQL injection.
- JIT access, audits, and prompt revocation for internal/vendor support.
- Protections across logs, monitoring, backups, and staging, not just production UI.

### 9.1. Illustrative PostgreSQL Row-Level Security (RLS)

```sql
ALTER TABLE support_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_ticket FORCE ROW LEVEL SECURITY;

CREATE POLICY support_ticket_tenant_policy
ON support_ticket FOR SELECT
USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Critical limitations:**

- `app.tenant_id` is a session setting, **not proof of tenant authentication**. Set it only from trusted principals/memberships inside transactions.
- With connection pooling, prevent context bleed across requests using transaction-local settings and tests.
- Superusers and `BYPASSRLS` roles bypass RLS. `FORCE ROW LEVEL SECURITY` does not block all privileged roles.
- Tenant RLS **does not replace** ticket, purpose, and field authorization; a Support Agent in the same tenant still should not read every ticket.
- Evaluate `SELECT/INSERT/UPDATE/DELETE` policies appropriately; deletion workers may run under a separate tightly controlled role.

### 9.2. Least Privilege for Bulk Actions and Retention Jobs

Retention workers need **minimal scoped reads and deletions of due data**, without needing bulk plaintext exports. Restrict `DELETE` privileges by table, purpose, tenant, and run identity; monitor role modifications and anomalies.

Never share the `postgres` account across app runtime, migrations, and manual developer deletions.

## 10. Database Encryption: Protects Access, Does Not Replace Retention

### 10.1. Different Layers

| Layer | What It Helps | What It Does Not Solve |
| --- | --- | --- |
| TLS/mTLS | Protects data in transit | Wrong SQL/query permissions |
| Disk/TDE/volume encryption | Reduces physical/disk-image theft risk | Users/apps authorized to read plaintext |
| DB column/field encryption | Reduces exposure to some DB roles | App holds keys; leaks via cache/logs |
| Application-side envelope encryption | Clean separation of data and key custody | Bad KMS policies; importers reading plaintext |
| HSM/KMS, rotation/audit | Key governance and auditing | Retaining expired data or wrong purposes |
| Proper password hashing | Avoids plaintext passwords; protects auth | Do not hash emails and claim anonymity |

Encryption **does not waive purpose limitation, deletion, or subject rights**. Encrypted records that remain readable still require retention policies.

### 10.2. Cryptographic Erasure Is Conditional

“Destroying keys so ciphertext cannot be decrypted” can be useful when:

- Data is encrypted with keys scoped narrowly enough.
- No plaintext copies, key backups, or unmanaged recovery paths exist.
- Key destruction does not destroy other data requiring retention.
- Mechanisms prove key destruction and copy handling.
- The method satisfies retention/erasure requirements under law and risk assessment.

If the whole database shares **one key**, destroying that key to erase one profile destroys everyone else's data—unusable. If vendors keep plaintext in logs, destroying DB keys does not erase those copies.

## 11. Deletion Semantics: Hard Delete, Soft Delete, Anonymize

| Approach | Action | Best Used When | Risks / Limitations |
| --- | --- | --- | --- |
| **Hard delete** | Removes logical row from table | Data expired with no active hold | WAL, MVCC, replicas, backups, and copies still need governance |
| **Soft delete** | Sets `deleted_at` or status | Short-term recovery / access restriction workflows | Data stays queryable; not automatically “erased” |
| **Anonymization** | Transforms beyond identification per applicable criteria | Long-term non-personal statistics needed | Re-identification depends on context; hashes/UUIDs fall short |
| **Pseudonymization** | Replaces identifiers with linkable references | Reducing direct exposure or sharing risk | Still personal data; still requires retention limits |
| **Cryptographic erasure** | Destroys decryption capability via keys | Isolated key hierarchy and verifiable custody | Plaintext copies, key backups, shared keys |
| **Restricted retention** | Keeps in narrow scope for duty/hold | Partial retention required by conditions | Must block reuse for other purposes |

### 11.1. Soft Delete Is a Transition State, Not an End State

```sql
ALTER TABLE learner_profile
ADD COLUMN deleted_at TIMESTAMPTZ;
```

Adding a column **does not delete data**. If `SELECT` queries, backups, indexes, analytics, or AI jobs still read rows, the data persists and remains processed.

Responsible soft-delete designs must:

- Distinguish product state from retention state.
- Block use for purposes lacking valid conditions.
- Enforce triggers/deadlines for hard deletion or final disposition.
- Ensure queries never leak marked rows.
- Restrict staff/workers from resurrecting rows.
- Audit backfills, caches, search, and backups.

### 11.2. PostgreSQL MVCC: `DELETE` Is Not “Instant Erasure of Every Byte”

In PostgreSQL, `DELETE` hides rows from new transactions under MVCC once committed, yet tuple versions/dead tuples, WAL, replicas, backups, and snapshots can retain bytes or traces for varying windows. `VACUUM` reclaims reusable space—**it is not an instant cryptographic wipe of every byte**.

State accurately:

> “The record has been logically deleted from the source database, and downstream copy cleanup tasks are being tracked.”

Never claim “vanished instantly from every storage medium” after a single SQL `DELETE`.

## 12. Designing Conditional `DELETE`: Never Delete Held Records

This example batches expired tickets under a sample policy when no active hold covers the subject/category. It selects **closed** rows with expiry and uses `SKIP LOCKED` for concurrent workers. This is a technical demo, not a legal determination.

```sql
BEGIN;

WITH due AS (
    SELECT t.tenant_id, t.ticket_id
    FROM support_ticket AS t
    WHERE t.case_state = 'CLOSED'
      AND t.expires_at IS NOT NULL
      AND t.expires_at <= CURRENT_TIMESTAMP
      AND NOT EXISTS (
          SELECT 1
          FROM privacy_legal_hold AS h
          WHERE h.active = TRUE
            AND h.tenant_id = t.tenant_id
            AND h.subject_ref = t.learner_id
            AND h.data_category = 'SUPPORT_TICKET'
      )
    ORDER BY t.expires_at, t.ticket_id
    LIMIT 100
    FOR UPDATE OF t SKIP LOCKED
)
DELETE FROM support_ticket AS target
USING due
WHERE target.tenant_id = due.tenant_id
  AND target.ticket_id = due.ticket_id
RETURNING target.tenant_id, target.ticket_id;

COMMIT;
```

**Verify before production use:**

- `NOT EXISTS` checks only **one hold shape by subject/category**. Holds scoped by ticket, case, tenant, or dataset require exact joins/policies; never treat `NULL` as a global hold.
- Synchronize **hold creation and deletion**. If a hold activates after the check yet before commit, races can cause wrongful deletion. Production requires locking or governance-layer serialization/guards.
- `FOR UPDATE SKIP LOCKED` does not replace authorization or guarantee fairness across workers.
- `LIMIT 100` is an illustrative batch size, not an SLA.
- Inspect `ON DELETE` foreign keys, triggers, history/audit tables, and outboxes; never add `CASCADE` just to silence errors.
- IDs returned by `RETURNING` may be personal data; avoid printing to public logs. Emit cleanup events via a safe **transactional outbox** in the same transaction.
- Deletion requires **an approved policy** and verified purpose/tenant scope, never client-supplied `expires_at`.
- A successful `DELETE` does not prove external copies were processed.

### 12.1. Dry-Run via Counts, Not PII Dumps

```sql
SELECT COUNT(*) AS due_ticket_count
FROM support_ticket AS t
WHERE t.case_state = 'CLOSED'
  AND t.expires_at IS NOT NULL
  AND t.expires_at <= CURRENT_TIMESTAMP;
```

This count **does not exclude holds**, so it serves only as a rough signal rather than the true deletion volume. Dashboards should aggregate by purpose and lag; never dump names/emails to “inspect retention”.

## 13. Referential Integrity and `ON DELETE CASCADE`: Use Deliberately

Suppose:

```text
learner_profile
  ├── learning_progress
  ├── assessment_answer
  ├── support_ticket
  ├── financial_receipt
  └── consent_evidence
```

A `DELETE FROM learner_profile WHERE learner_id=?` may:

- Fail due to foreign keys.
- Wipe multiple tables if `ON DELETE CASCADE` is configured.
- Leave orphan rows if constraints are dropped carelessly.
- Leave search, caches, warehouses, and vendors untouched outside the DB.

### 13.1. Never Cascade Across Entity Trees with Different Retentions

`financial_receipt` may require independent retention; `support_ticket` has its own limit; `consent_evidence` serves accountability. Cascading everything on account closure can destroy obligated records or needed proof.

Options to evaluate:

1. Separate **direct identifiers** from records requiring retention.
2. Keep only fields needed for independent retention purposes.
3. Use governed surrogate keys/mappings and purge mappings at expiry.
4. Use `SET NULL` foreign keys only when business semantics and integrity permit.
5. Build dependency-ordered deletion workflows with tests.
6. Define explicit policies for history, shadow, audit, and attachment tables.
7. Treat remaining indirectly identifiable records as personal data.

### 13.2. Never Create `orphan` Rows to Fake Anonymization

Removing `learner_id` while leaving `course_id + timestamp + rare_score` can still identify the learner, especially in a one-student class. Assess **re-identification via auxiliary fields** in downstream stores.

### 13.3. Tenant Keys Are Part of Correctness

In multi-tenant systems, composite keys `(tenant_id, learner_id)` and `tenant_id` filters prevent cross-tenant collisions or logic bugs. Never rely on unguessable UUIDs as authorization or cross-tenant protection.

## 14. Partitioning and TTL Mechanisms: Performance Tools, Not Policy Makers

On huge event tables, row-by-row deletes strain indexes, WAL, autovacuum, I/O, and replication lag. Time-based **partitioning** helps manage data expiring together, yet only when **every row in the partition shares identical disposition rules** with no holds/exceptions.

### 14.1. Example: Partition by `expires_at`, Not Creation Date

```sql
CREATE TABLE privacy_event (
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    subject_ref UUID,
    event_type TEXT NOT NULL,
    event_metadata JSONB,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (event_id, expires_at)
) PARTITION BY RANGE (expires_at);

CREATE TABLE privacy_event_2026_12
PARTITION OF privacy_event
FOR VALUES FROM (
    '2026-12-01 00:00:00+00'
) TO (
    '2027-01-01 00:00:00+00'
);
```

**Key points:**

- This partition holds events whose `expires_at` falls in Dec 2026, **not necessarily events created in Dec**.
- Boundaries use `TIMESTAMPTZ` instants; calculate expiry accurately per policy.
- PostgreSQL partitioned tables require unique/primary keys to include the partition key; `(event_id, expires_at)` here illustrates structure, not necessarily the optimal business key.
- Changing expiry can move rows across partitions; assess performance, logic, and constraints.
- Missing future partitions cause out-of-range `INSERT` failures unless handled; automate partition creation.
- JSONB metadata may hold PII, requiring schema contracts and access controls.

### 14.2. Should You `DROP` Expired Partitions?

Only after proving **no row needs retention for law, holds, or other activities** and dropping aligns with approved disposition.

Verification steps:

1. Confirm policy version and partition expiry window.
2. Check for legal holds, case exceptions, or pending DSARs.
3. Check for rows with miscalculated/wrongly edited expiries.
4. Check referential integrity or rows needing migration to governed stores.
5. Plan reconciliation for downstream copies, replicas, and backups.
6. Ensure lawful/protected recovery options if needed.
7. Verify owner approval and pre/post-drop evidence.
8. Check impact on replication, read queries, maintenance, and monitoring.

**Never auto-run** `DROP TABLE privacy_event_2026_12` simply because the clock enters Jan 2027. Especially when exceptions or holds exist, **extract held rows to protected storage** under lawful workflows before dropping, or use row-level deletion.

### 14.3. Database TTLs Do Not Mean Instant Deletion

Some databases support native TTLs or TTL indexes, yet execution may:

- Delete asynchronously rather than on the exact expiry second.
- Create tombstones before reclaiming disk.
- Affect replicas, snapshots, and backups on separate schedules.
- Carry precision, index, field-type, throughput, and batch limits.
- Ignore legal holds or data subject erasure requests.

Read documentation for your **exact DBMS version**; never treat `TTL=30d` as proof copies vanished at day 30. Alert on **deletion lag** and test restores.

## 15. Different Databases Need Different Strategies

This lesson uses PostgreSQL examples, yet real architectures span multiple engines.

| System | Typical Retention Risks | Required Controls |
| --- | --- | --- |
| **Relational DB** | FKs, history, soft deletes, MVCC, WAL, replicas | Scoped queries, transactions, indexes, cascade reviews |
| **Document DB** | One document holds multiple purposes; TTL ignores exceptions | Document/field design and proper TTL/hold handling |
| **Key–value / cache** | Keys outlive DB deletes; TTL resets | Namespaced keys, TTLs, subject-scoped invalidation |
| **Search engine** | Indexes and snapshots copy sensitive fields | Reindex/delete requests, versions, snapshot lifecycles |
| **Graph DB** | Relationship edges still reveal identities after node deletion | Remove/anonymize relationships in scope |
| **Time-series DB** | High-volume raw events, long retention, identifying tags | Partitions/rollups, drop identifying tags, TTLs, logs |
| **Data warehouse/lake** | Raw/curated copies, snapshots/table versions | Lineage, per-layer policies, engine-appropriate delete/compaction |
| **Data science notebook** | Ad-hoc extracts on workstations | Owners, access, expiry, block free production copies |
| **Object storage** | PDFs/images tied to DB rows; versioning | Lifecycles per object/version and links |
| **Backup system** | Historical snapshots holding deleted records | Backup retention, restore replay, access controls |

Never just flip `user_deleted=true` in the app DB while vector stores, analytics warehouses, and search indexes keep serving identifiable records for that user.

### 15.1. Sync Semantics from Source Data

Every downstream system should know:

- **Source of truth** and dataset owner.
- Approved purposes and permitted fields.
- Record/reference mapping and tenant scope.
- How update, correction, deletion, and restriction events arrive.
- Its own retention policy and relationship to source.
- How to report success, failure, and offline states.
- Audit source and reconciliation method.

If a consumer cannot receive and enforce deletion events, **re-evaluate authorizing further personal data sync** to it.

## 16. CDC, Event Sourcing, Materialized Views, and Search Indexes

### 16.1. Change Data Capture (CDC) Can Spawn New Copies

A source DB `DELETE` propagates via replication/CDC, yet downstream systems do not automatically purge immediately:

```text
PostgreSQL source
  ├── WAL / physical read replica
  ├── logical CDC connector
  │    ├── Event bus
  │    ├── Search index
  │    ├── Analytics warehouse
  │    └── Materialized view / BI
  └── Backup / PITR
```

Some pipelines consume **tombstones** and delete targets; others append immutable history enabling reconstruction. Never assume uniform behavior. Define **event schemas, consumer contracts, access, retention, and verification**.

### 16.2. Event Sourcing Does Not Exempt Deletion

Event sourcing stores immutable streams to rebuild state. If events hold raw PII, erasure requests or ended purposes create hard challenges:

- Separate identifiers from event streams using bounded-life references.
- Minimize event payloads; avoid serializing whole profiles into every event.
- Consider per-dataset encryption/key boundaries.
- Some events may stay under other duties, yet must block further routine use.
- Replays must never reinstate validly disposed permissions, choices, or data.

“Immutable” is an architectural trait—**it never waives personal data duties**. Design for deletion and restriction before collecting.

### 16.3. Materialized Views, Cached Reports, and Indexes

When a source row is deleted:

- Materialized views may remain unrefreshed.
- Search indexes may still return stale hits.
- Caches/CDNs may serve stale responses.
- Downloaded BI extracts may persist.
- Backfills from old raw sets may recreate records.

Run event/disposition workflows to **every location actually holding data**, backed by update/delete/restriction evidence and contractual terms.

## 17. Transactional Outbox to Avoid “DB Deleted Yet Event Never Sent”

An anti-pattern:

```text
1. DELETE from database
2. Publish event to message broker
3. Report success once sent
```

If the process crashes between steps 1 and 2, the DB deleted while search/warehouse never knew. Publishing before commit risks consumers acting on a transaction that later rolls back.

### 17.1. Write Changes and Outbox in One Transaction

Inside one transaction:

1. Select due records after checking holds.
2. Execute source disposition.
3. Insert outbox entries per target system, or a logical event mapped to consumers.
4. Commit **both**.
5. An async outbox publisher emits events with **at-least-once semantics** or equivalent guarantees.
6. Consumers process **idempotently** with retry/backoff and verification tracking.
7. Mark complete only when defined verification conditions pass.

```mermaid
sequenceDiagram
    participant Job as Retention Worker
    participant DB as Operational DB
    participant Out as Transactional Outbox
    participant Bus as Broker
    participant Search as Search/Cache
    participant DW as Analytics
    participant Verify as Disposition Tracker
    Job->>DB: Check scope, expiry, hold; DELETE
    Job->>Out: INSERT cleanup event in same transaction
    DB-->>Job: COMMIT succeeded
    Out->>Bus: Publish idempotent event
    Bus->>Search: Remove/restrict by resource
    Bus->>DW: Remove/recompute by dataset
    Search-->>Verify: Consumer outcome + evidence
    DW-->>Verify: Consumer outcome + evidence
    Verify-->>Job: Verified / Partial / Retry
```

**Limitation:** A local DB transaction does not turn the broker and vendors into one atomic distributed transaction. Outbox prevents losing events between DB commit and publish, yet still requires handling duplicates, consumer downtime, ordering, DLQs, poison pills, authorization, and event security.

### 17.2. Never Emit Full PII in Cleanup Events

An event may need only:

```json
{
  "eventId": "event-ref-001",
  "tenantReference": "tenant-ref",
  "dataset": "SUPPORT_TICKET",
  "recordReference": "ticket-ref",
  "operation": "DELETE_OR_RESTRICT",
  "policyReference": "approved-policy-ref"
}
```

References remain personal data while linkable. Limit event retention, consumer groups, read permissions, and vendor forwarding. When consumers need only an ID, never attach full `support_note` text to delete events.

### 17.3. Ordering and Races Between Writes and Deletes

If downstream handles `DELETE` and then receives an older `UPDATE`, it can **resurrect data**. Implement:

- Monotonic per-resource sequences/versions or versioned tombstones.
- Consumers ignoring stale updates older than deletion markers.
- Policies for legitimately creating new resources without confusing them with resurrected old ones.
- Replay, out-of-order, and snapshot restore tests.
- Bounded TTLs for tombstones/metadata to avoid keeping IDs forever.

Never trust untrusted client timestamps as final ordering authority.

## 18. Backups, Snapshots, WAL, and Recoverability

Backups support availability and resilience, holding **point-in-time states**. A record deleted today may sit in last week's backup.

### 18.1. Separate Three Questions

1. **Live database:** is the record still accessible via queries/APIs?
2. **Backups:** do snapshots still contain it, and who can decrypt/restore?
3. **Restore:** if restoring an old snapshot, how does the system avoid reusing expired or validly deleted data?

No single `DELETE` or `VACUUM` answers all three.

### 18.2. Backup Retention Controls

- Define backup/DR purposes, durations, and separate duties.
- Minimize unnecessary copies and storage regions.
- Encrypt, govern keys, and separate backup/restore privileges from plaintext reading where feasible.
- Manage versions, snapshots, and WAL per lifecycles.
- Keep backups out of dev environments or personal laptops.
- Audit access granted to cloud support and vendors/subprocessors.
- Log expiry/destruction evidence for snapshots per policy, not just button clicks.
- Maintain recovery plans meeting ops needs **without bypassing data rights**.
- Never promise instant per-record erasure from immutable backups if technology cannot support it; assess real safeguards and statutory duties.

### 18.3. Restore Reconciliation: Never Skip This Step

```mermaid
flowchart TD
    RESTORE[Restore snapshot per BCP] --> QUARANTINE[Block risky egress/workers before traffic]
    QUARANTINE --> REPLAY[Reapply post-snapshot decisions]
    REPLAY --> RIGHTS[Erasure / restriction / withdrawal rights]
    REPLAY --> POLICY[Current retention & legal hold state]
    REPLAY --> ACCESS[Tokens, roles, vendor/recipient suspension]
    RIGHTS --> VERIFY[Reconcile source + downstream]
    POLICY --> VERIFY
    ACCESS --> VERIFY
    VERIFY --> CHECK{Data, rights, and flows consistent?}
    CHECK -->|No| FIX[Remediate and retry]
    FIX --> VERIFY
    CHECK -->|Yes| RESUME[Resume with approval and monitoring]
```

Example: on day 10 a learner opts out of newsletters; on day 11 preferences update; on day 12 the server restores day 9's snapshot. Without replaying newer decisions, workers read stale preferences and send unauthorized emails.

**A good restore recovers data integrity and current privacy policy, not just an online database.**

## 19. DSARs: Erasure, Rectification, Access, and Restriction in Databases

Personal data may fall under data subject rights within applicable law. Not every request mandates instant blanket deletion; apply **proportionate identity verification, rights triage, purpose scoping, exceptions, and coverage**.

### 19.1. Erasure Request Flow

```text
RECEIVED
 → IDENTITY_VERIFIED
 → DATASETS_AND_PURPOSES_SCOPED
 → EXCEPTIONS_REVIEWED
 → SOURCE_DISPOSITION
 → DOWNSTREAM_PROPAGATION
 → VENDOR_ACKNOWLEDGED / PENDING
 → VERIFIED / PARTIAL / EXCEPTION
 → SUBJECT_RESPONSE_FINALIZED
```

- `IDENTITY_VERIFIED`: proportionate check without collecting needless ID documents.
- `DATASETS_AND_PURPOSES_SCOPED`: search across systems, not just `learner_profile`.
- `EXCEPTIONS_REVIEWED`: identify retention duties per data category, never `hold_all=true`.
- `SOURCE_DISPOSITION`: delete or restrict exact scope.
- `DOWNSTREAM_PROPAGATION`: dispatch to indexes, warehouses, caches, vendors; track outcomes.
- `VENDOR_ACKNOWLEDGED`: vendor received request—**not necessarily deleted**.
- `VERIFIED`: evidenced within real feasibility and scope.
- `PARTIAL/EXCEPTION`: remaining steps, duties, or limits with assigned owners.

### 19.2. One Record Serving Multiple Purposes

When a learner withdraws marketing consent while keeping their account active:

- **Stop using email for marketing once its legal condition ends.**
- Do not delete email from the identity DB if needed for an independent valid purpose.
- Review/delete/restrict secondary marketing lists, segments, and recipient copies per scope.
- Preference/withdrawal evidence keeps its own lifecycle to prove compliance.
- Newsletter retry queues must re-check live status at send time.

Conversely, closing an account neither justifies deleting obligated vouchers nor permits continuing marketing emails.

### 19.3. Never Report Completion When Merely Queued

`job_id` or `status=QUEUED` does not prove erasure. Inform users **accurately per applicable rules**, stating verified conditions/exceptions without fabricating universal timeframes.

## 20. Java 17 / Spring Boot: Per-Record Retention Evaluator

Examples are **illustrative code slices**: full classes, repositories, schedulers, Spring configs, and infrastructure are omitted. Policies/durations require independent approval—never treat code logic as legal authority.

### 20.1. State Evaluation Model

```java
import java.time.Instant;

public enum DispositionDecision {
    DELETE_DUE,
    KEEP_NOT_DUE,
    KEEP_ACTIVE_TASK,
    KEEP_LEGAL_HOLD,
    REVIEW_MISSING_EXPIRY
}

public record RetentionCandidate(
    Instant expiresAt,
    boolean taskClosed,
    boolean legalHoldActive
) {}

public final class RetentionDecisionService {

    public DispositionDecision evaluate(
            RetentionCandidate candidate,
            Instant now) {

        if (candidate == null || now == null) {
            throw new IllegalArgumentException(
                "Candidate and time are required");
        }
        if (candidate.legalHoldActive()) {
            return DispositionDecision.KEEP_LEGAL_HOLD;
        }
        if (!candidate.taskClosed()) {
            return DispositionDecision.KEEP_ACTIVE_TASK;
        }
        if (candidate.expiresAt() == null) {
            return DispositionDecision.REVIEW_MISSING_EXPIRY;
        }
        if (candidate.expiresAt().isAfter(now)) {
            return DispositionDecision.KEEP_NOT_DUE;
        }
        return DispositionDecision.DELETE_DUE;
    }
}
```

**Never trust a client-sent `legalHoldActive` boolean.** Production must verify hold status by resource/case/subject and time, plus data category policies, legal reviews, permissions, and source systems.

`!expiresAt.isAfter(now)` illustrates inclusive expiry, not a universal legal interpretation of deadlines across datasets.

### 20.2. Boundary Unit Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetentionDecisionServiceTest {

    private final RetentionDecisionService service =
        new RetentionDecisionService();

    private final Instant now =
        Instant.parse("2026-12-01T00:00:00Z");

    @Test
    void deletesOnlyWhenClosedAndDueWithoutHold() {
        var c = new RetentionCandidate(now, true, false);

        assertEquals(
            DispositionDecision.DELETE_DUE,
            service.evaluate(c, now));
    }

    @Test
    void holdPreventsDispositionEvenWhenExpired() {
        var c = new RetentionCandidate(
            now.minusSeconds(60), true, true);

        assertEquals(
            DispositionDecision.KEEP_LEGAL_HOLD,
            service.evaluate(c, now));
    }

    @Test
    void openTaskDoesNotGetDeleted() {
        var c = new RetentionCandidate(
            now.minusSeconds(60), false, false);

        assertEquals(
            DispositionDecision.KEEP_ACTIVE_TASK,
            service.evaluate(c, now));
    }

    @Test
    void missingExpiryRequiresReview() {
        var c = new RetentionCandidate(null, true, false);

        assertEquals(
            DispositionDecision.REVIEW_MISSING_EXPIRY,
            service.evaluate(c, now));
    }

    @Test
    void futureExpiryIsKept() {
        var c = new RetentionCandidate(
            now.plusSeconds(1), true, false);

        assertEquals(
            DispositionDecision.KEEP_NOT_DUE,
            service.evaluate(c, now));
    }
}
```

These tests verify decision logic only; **they do not prove SQL deletes the right rows**, holds are race-free, clocks are authoritative, or copies are purged. Pair with real integration tests against PostgreSQL, queues, search, and backups.

## 21. Java / Spring Boot: Transactional Batch Retention Job

### 21.1. Repository Claiming Due Rows

This adapter uses `JdbcTemplate` inside a **service transaction**, matching the earlier `support_ticket` and `privacy_cleanup_outbox` schema.

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

public record DeletedTicketRef(
    UUID tenantId, UUID ticketId
) {}

@Repository
public class SupportTicketDeletionRepository {
    private final JdbcTemplate jdbc;

    public SupportTicketDeletionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<DeletedTicketRef> deleteNextDueBatch(
            int batchSize) {
        if (batchSize < 1 || batchSize > 500) {
            throw new IllegalArgumentException(
                "Unapproved batch size");
        }

        String sql = """
            WITH due AS (
                SELECT t.tenant_id, t.ticket_id
                FROM support_ticket AS t
                WHERE t.case_state = 'CLOSED'
                  AND t.expires_at IS NOT NULL
                  AND t.expires_at <= CURRENT_TIMESTAMP
                  AND NOT EXISTS (
                    SELECT 1
                    FROM privacy_legal_hold AS h
                    WHERE h.active = TRUE
                      AND h.tenant_id = t.tenant_id
                      AND h.subject_ref = t.learner_id
                      AND h.data_category = 'SUPPORT_TICKET'
                  )
                ORDER BY t.expires_at, t.ticket_id
                LIMIT ?
                FOR UPDATE OF t SKIP LOCKED
            )
            DELETE FROM support_ticket AS t
            USING due
            WHERE t.tenant_id = due.tenant_id
              AND t.ticket_id = due.ticket_id
            RETURNING t.tenant_id, t.ticket_id
            """;

        return jdbc.query(
            sql,
            (rs, row) -> new DeletedTicketRef(
                rs.getObject("tenant_id", UUID.class),
                rs.getObject("ticket_id", UUID.class)),
            batchSize
        );
    }
}
```

Critical limitation: the SQL checks **one hold scope type**, without protecting against async concurrent hold creation. Production needs **locking/transaction protocols or serialization** so holds and disposition cannot race; also check other holds, FKs, triggers, policy revisions, and time sources.

### 21.2. Writing the Outbox in the Same Transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SupportTicketRetentionProcessor {
    private final SupportTicketDeletionRepository deletion;
    private final JdbcTemplate jdbc;

    public SupportTicketRetentionProcessor(
            SupportTicketDeletionRepository deletion,
            JdbcTemplate jdbc) {
        this.deletion = deletion;
        this.jdbc = jdbc;
    }

    @Transactional
    public int runOneBatch(int batchSize) {
        var deleted = deletion.deleteNextDueBatch(batchSize);

        for (DeletedTicketRef ref : deleted) {
            jdbc.update("""
                INSERT INTO privacy_cleanup_outbox(
                    event_id, tenant_id, record_type,
                    record_reference, operation, created_at
                )
                VALUES (?, ?, 'SUPPORT_TICKET',
                        ?, 'DELETE', CURRENT_TIMESTAMP)
                """,
                UUID.randomUUID(),
                ref.tenantId(),
                ref.ticketId()
            );
        }

        // If outbox INSERT fails, the transaction must roll back
        // the preceding DELETE as well.
        return deleted.size();
    }
}
```

With Spring `@Transactional`, ensure **shared datasource/transaction manager**, Spring-proxied invocation, and proper rollback rules. A local transaction never commits atomically to Kafka or vendors; outbox publishers/consumers handle the distributed leg.

This snippet omits writing `privacy_disposition_event`, policy-version approval gates, request IDs, error handling, retries, event signatures, and metrics—add all for production. Avoid logging raw `DeletedTicketRef` needlessly.

### 21.3. Illustrative Scheduler

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class RetentionScheduler {
    private final SupportTicketRetentionProcessor processor;

    public RetentionScheduler(
            SupportTicketRetentionProcessor processor) {
        this.processor = processor;
    }

    @Scheduled(cron = "0 5 * * * *", zone = "UTC")
    public void sweep() {
        processor.runOneBatch(100);
    }
}
```

Enable scheduling as needed and handle **single/multi-instance leadership**, capacity, retries, rate limits, lag alerts, and run histories. Hourly crons here **are not legal SLAs**. With millions of due rows, 100 rows/hour builds huge backlogs—measure throughput and size appropriately.

### 21.4. Never Check `expires_at` Using Arbitrary Client Input

If a client sends:

```json
{
  "learnerId": "another-learner",
  "expiresAt": "1900-01-01T00:00:00Z",
  "legalHold": false
}
```

and the server trusts those fields to delete records, unauthorized data destruction occurs. Jobs must read **policy metadata and identity/record scopes only from trusted sources**, never external request payloads.

## 22. Integration Testing PostgreSQL and Transactions

Unit tests on deletion decisions are insufficient. Test against a real database (e.g., isolated PostgreSQL integration tests with synthetic data) covering:

| Scenario | Expected Outcome |
| --- | --- |
| Ticket `CLOSED`, expired, no hold | Eligible and deleted per policy |
| Ticket `OPEN` despite old expiry | Not deleted |
| Ticket `CLOSED`, future expiry | Not deleted |
| `expires_at IS NULL` | Not auto-deleted; routed to review as needed |
| Active hold matching subject/category | Not deleted |
| Hold on different subject | Does not wrongly block target |
| Hold scoped by case/ticket | Additional policy covers exact scope |
| Hold created concurrently while job runs | No race losing held records |
| Two workers claim batches concurrently | No duplicate deletion; `SKIP LOCKED` works |
| Outbox insert fails | `DELETE` rolls back in same transaction |
| Consumer receives duplicate cleanup event | Idempotent; does not resurrect record |
| Cleanup event arrives after stale update | Ordering/version protection holds |
| FK to another-purpose record | Does not cascade wrongly or break integrity |
| Rows in Tenant A and Tenant B share IDs | No cross-tenant deletion |
| Batch size exceeds limit | Rejected / bounded |
| Policy changes mid-run | Lock/version/re-review controls apply |
| Worker role overly broad | Review catches and restricts |
| Slow DB replica | Lag monitored; no premature global verification |
| Backup restored from before deletion | Replay decisions and cleanup before traffic |
| Search index/warehouse offline | Partial/retry/alert tracking |
| Job logs | No leaked emails, notes, or secrets |

### 22.1. Testing `DELETE` Is Not Testing Physical Erasure

An assertion:

```sql
SELECT COUNT(*)
FROM support_ticket
WHERE tenant_id = :tenant_id
  AND ticket_id = :ticket_id;
```

returning `0` checks **no logical row remains** at source in the current transaction/view. It **does not prove** data vanished from WAL, heap pages, backups, read replicas, logs, object storage, or recipients.

Run appropriate verification steps wherever data actually lives within feasible scope—never claim “deleted everywhere” without sufficient evidence.

### 22.2. Negative Authorization Tests

Test **who may invoke retention APIs** (if any), modify `expires_at`, create/release legal holds, edit policies/owners, and read ledgers. Never let a service account execute `UPDATE privacy_retention_policy SET ...` to alter retention arbitrarily.

## 23. Observability: Monitor the Right Signals Without Storing Extra PII

Useful operational metrics:

| Metric | Objective | How to Avoid New Risk |
| --- | --- | --- |
| Due records by dataset/policy | Detect backlogs | Aggregate by category, no full IDs |
| Age of oldest overdue record | Detect retention lag | Do not expose user-identifying dashboards broadly |
| Source deletion success rate | Measure technical execution | Separate row counts from full pipeline |
| Cleanup consumer completion rate | Measure cache/search/warehouse | Minimal event status evidence |
| Holds overdue for review | Prevent infinite retention | Restrict case details to assigned staff |
| Records missing `expires_at` | Mapping or clock bugs | Separate active records and special purposes |
| DSAR completion per stage | Track rights | ACK ≠ verified |
| Backup retention compliance | Snapshots past expiry? | Policy-based destruction evidence |
| Restore drills with rights replay | Guard against resurrection | Do not use real production data arbitrarily |
| Unmapped new schema fields | Prevent field creep | Inventory and review |
| Job failure/rollback rate | Detect incidents | Never log raw SQL parameters containing PII |
| Purposes/recipients missing copy owners | Traceability | Data lineage checks |

### 23.1. Do Not Measure the Wrong Indicator

**“99% of source DB rows deleted”** does not mean **“99% of deletion requests completed”** if downstream copies stay. Separate:

- Source disposition completion.
- Downstream propagation completion.
- Vendor acknowledgement.
- Verified deletion/restriction per scope.
- Backup lifecycle state.
- Legal hold/exception resolution.
- Subject response completion per obligation.

### 23.2. Logging Sensitive Data: An Overlooked Mistake

Statements like these turn logs into a new personal database:

```java
// Avoid logging full DTOs containing personal data.
log.info("deleting ticket {}", ticketEntity);

// Avoid logging SQL parameters containing email/phone.
log.debug("retention payload={}", requestBody);
```

Prefer `jobId`, `policyId`, `dataset`, counts, `resultCode`, `duration`, `policyVersion`, and **assessed correlation references**. References remain identifiable while linkable, needing protection, owners, and TTLs.

## 24. Typical Operational Incidents and Responses

### 24.1. Deletion Job Runs with Wrong Rule

**Scenario:** a deploy alters `retention_rule_ref`, shifting many tickets' `expires_at` into the past.

Response:

1. Pause the affected disposition scope.
2. Identify policy version, deployment, record count, and scope.
3. Preserve minimal evidence without dumping PII onto laptops.
4. Assess deleted data, backup/restore options, user impact, and integrity.
5. Privacy/Legal/Data Owners evaluate obligations and grounded recovery options.
6. Fix clock/config sources and add validation, rollback/checks.
7. Verify recovery does not resurrect data **that legitimately had to be deleted**.
8. Run RCA/CAPA and review rule-editing permissions.

### 24.2. Deletion Job Fails to Run for Weeks

**Scenario:** scheduler disabled; overdue rows accumulate.

Response:

- Measure backlog **by policy/dataset**.
- Check processing-delay obligations and open rights requests.
- Plan batches bounded for I/O, WAL, and replica lag.
- Never run unconditional `DELETE FROM table`.
- Track every pipeline stage, not just shrinking row counts.
- Fix scheduler alerting, capacity, and failover.

### 24.3. Vendor or Search Index Misses Deletion Events

**Scenario:** outbox emits events, yet vendor or consumer is disconnected.

Response:

- Keep status `PARTIAL/PENDING`; never mark complete.
- Retry with backoff and idempotency per policy; cap and alert above thresholds.
- Never send extra personal payloads during debugging.
- If a consumer cannot honor rights or retention, reassess ongoing data sharing.
- Verify actions via evidence, not HTTP 200 or ACKs.

### 24.4. Backup Restores Deleted Data

**Scenario:** old snapshot restored after an infrastructure outage.

Response:

- Run deletion/choice/hold/revocation reconciliation before opening outbound flows.
- Verify checksums/integrity, source vs. downstream, and old jobs.
- Recompute search/warehouse from current valid records.
- Ensure users receive no notices or recommendations from ended data.
- Capture lessons learned for backup retention and restore runbooks.

## 25. Modeling Retention Policies in YAML

This template is **unapproved** and clarifies structure only:

```yaml
policy_id: support-ticket-retention-v1
module_scope: privacy/data-retention
status: DRAFT
data_category: SUPPORT_TICKET
processing_purpose: resolve_customer_support_request
owner:
  data_owner: customer-support-data-owner
  processing_owner: support-operations
  privacy_owner: privacy-program
  technical_custodian: application-platform
lifecycle:
  start_event: ticket_closed
  duration_rule_ref: PENDING_APPROVED_RULE
  expiry_field: expires_at
  terminal_action: DELETE
  active_task_action: KEEP
exceptions:
  legal_hold_policy_ref: PENDING_LEGAL_REVIEW
  other_retention_obligations: PENDING_REVIEW
  required_hold_scope: ticket_or_subject_dataset
  hold_review_schedule: PENDING
data_scope:
  tenant_scope: authenticated_tenant
  allowed_fields:
    - ticket_id
    - learner_id
    - case_state
    - note_body
    - closed_at
  related_stores:
    - support_ticket
    - support_attachment_store
    - search_index
    - analytics_copy
    - relevant_backups
execution:
  max_batch_size: 100
  require_approved_policy: true
  require_current_hold_check: true
  require_transactional_outbox: true
  verify_downstream_completion: true
  audit_full_payload: false
approval:
  state: NOT_APPROVED
  legal_review_ref: PENDING
  privacy_review_ref: PENDING
  data_owner_approval_ref: PENDING
  effective_from: null
  effective_until: null
review_triggers:
  - changed_purpose
  - new_data_field_or_store
  - law_or_hold_change
  - changed_retention_rule
  - new_analytics_or_ai_recipient
  - rights_request_workflow_change
  - failed_deletion_or_restore_test
```

`PENDING` values highlight **unresolved decisions**; never deploy to production or treat `status: DRAFT` as executable. `max_batch_size: 100` is illustrative only, not a statutory limit or SLA.

### 25.1. One Policy Can Have Multiple Branches

For example, `SUPPORT_TICKET` may include attachments and logs for different purposes, or subsets obligated separately. When multiple policies apply to an entity:

- Split data categories/fields/records enough for scoped disposition.
- Avoid a single row holding all purposes without distinct clocks.
- Clarify precedence for **valid retention duties**, rights, and ended purposes.
- Never keep all data on the longest rule when separation is feasible.
- Never delete obligated records using the shortest rule.
- Establish governance for conflicts, evidence, and architectural choices.

## 26. Privacy by Design in Schema Migrations and Releases

A tiny DB change can introduce large risks. For example:

```sql
ALTER TABLE learner_profile
ADD COLUMN birth_date DATE;
```

A successful migration does not answer:

- Is collecting birth date valid and necessary?
- Should exact birth date or only an age bracket be stored?
- Who may read or export the field?
- Does the field flow into responses, events, search, logs, backups, and AI?
- What is this field's retention clock and deletion condition?
- Do notices, preferences, PIA/DPIA, or rights flows need updates?
- Are schema/data-contract, masking, and delete/restore tests in place?

### 26.1. Definition of Done for a Personal Data Column

- Has an owner and purpose mapping.
- Necessity and lower-data alternatives reviewed.
- Data classified and access controls designed.
- Has a retention/disposition rule or documented review reason.
- Migration and backfill avoid collecting excess data.
- DTO/API/event/ETL/warehouse contracts updated under control.
- Object/tenant/field authorization tests exist.
- Deletion, update, rights, and backup/restore tests exist where relevant.
- Logs/metrics do not automatically emit the new field.
- If shared externally, recipients and conditions are reviewed.
- Privacy risk and legal compliance reviewed where required.
- Rollback plan avoids losing or resurrecting out-of-scope data.

### 26.2. Metadata and Migration History Can Leak Data

A migration containing `UPDATE ... SET field = 'example@email'` can embed literal PII in Git or database logs. A staging snapshot may hold real profiles.

Prefer **synthetic test data**, verified masked datasets, and controlled access when production data is strictly needed. Never treat “non-production” as exempt from privacy protection.

## 27. RACI for Database Storage and Retention

| Task | Processing Owner | Data Owner | Privacy Owner | Legal/Records | Engineering/DBA | Security |
| --- | --- | --- | --- | --- | --- | --- |
| Define purpose and retention need | **A/R** | R | C | C | C | I |
| Classify fields, copies, sensitive data | C | **A/R** | C | C | R mapping | C |
| Verify periods, duties, and exceptions | C | R facts | R coordination | **A/C domain** per authority | C | I |
| Design schemas, FKs, indexes, partitions | C | C | C | C if relevant | **A/R** | C |
| Design DB permissions/RLS/encryption | C | C | C | I | **R** | **A/R** security |
| Run retention jobs/outbox | I | R scope | C | I | **A/R** | C |
| Approve/release legal holds | C | R data scope | R workflow | **A/R** review authority | R implementation | C |
| Coordinate DSARs and exceptions | C | R datasets | **A/R** workflow | C obligations | R systems | C |
| Delete copies at vendors/downstream | R purpose | **A** scope | R rights | C | R technical | C |
| Backup/restore and stale permissions | C | C | R privacy checks | C | **A/R** | R validation |
| Test against wrong delete/over-retention | C | R outcome | R privacy | C | **A/R** | R access |
| Incidents and RCA | I | R data impact | R privacy impact | C | **R** | **A/R** response |
| Review policies, backlogs, and KPIs | R purpose | **A/R** datasets | R monitoring | C | R evidence | C |

This RACI is **illustrative** and does not alter statutory accountability. Notably, risk-acceptance roles cannot legalize unlawful processing, and oversight roles may require independence from conflicts of interest.

### 27.1. When Roles Disagree

Suppose Product wants unlimited clickstreams for future AI training; Data Owner sees no clear use case; Engineering says storage is cheap; Privacy proposes a TTL.

Process:

1. Document concrete purposes and affected data subjects.
2. Assess necessity and aggregate or sampling alternatives.
3. Verify laws, notices, rights, retention, and any recipients.
4. Record an owned, time-bounded decision.
5. Never default to “keep forever” when uses are unknown.
6. Build deletion jobs and tests before pushing the new dataset to production.
7. Re-review when the use case actually arrives; never inherit old approvals for unreviewed training.

## 28. Warning Signs in Database Design

| Anti-Pattern | Why It Is Dangerous | Change to Make |
| --- | --- | --- |
| `SELECT *` across services | Excess data; new fields auto-leak | DTOs/projections and field allowlists |
| Missing data owner/purpose | Unknown retention boundary | Data catalog and policy mapping |
| One period for every table | Ignores distinct purposes and duties | Retention per data category/purpose |
| Clock uses `updated_at` everywhere | Every edit extends retention baselessly | Business-meaningful start events |
| `NULL expires_at` = keep forever | Unruled records fall through cracks | Review queue, never silent forever |
| Soft delete without purge | PII stays in DB indefinitely | State transitions and final disposition |
| Profile delete wipes all receipts | Can destroy obligated records | Segregate by obligations, FK reviews |
| One `ON DELETE CASCADE` across purposes | Uncontrolled deletion scope | Disposition graph and tests |
| `DELETE` without cleanup events | Caches/search/warehouse keep copies | Transactional outbox + retries |
| Delete events carry full PII | Creates new disclosure | Minimal refs, TTL, access control |
| Unmonitored cron jobs | Retention backlogs grow silently | Alerts, capacity, lag KPIs |
| Dropping partitions by creation month | Prematurely wipes unexpired rows | Partition by expiry/policy and check holds |
| Dropping partitions ignoring holds | Loses obligated evidence | Scope review before partition disposal |
| Treating DB TTL as hard deadline | Async TTLs; backups/replicas differ | Track execution and verify |
| DB `DELETE` = “every byte gone” | MVCC/WAL/backups | Separate logical delete from storage lifecycle |
| App DB runtime uses superuser | Huge exposure/deletion blast radius | Segregated roles, least privilege |
| RLS trusts arbitrary tenant header | Callers spoof other tenants | Trusted identity and DB context |
| Whole DB encrypted with one key | Hard to delete within scope | Key separation where appropriate |
| Backup restore skips deletion replay | Deleted data resurrects | Rights/policy reconciliation |
| Checking only primary DB | Indexes, caches, vendors, analytics remain | Lineage and downstream verification |
| Consent stored in one global flag | Mixes purposes, misuses data | Choices per subject/purpose |
| Audits store raw JSON | Creates new personal data store | Minimal metadata with retention |
| Retention worker logs full rows | Data leaks during deletion | Structured counts/reasons, access limits |
| Infinite data in staging | Exposes production PII | Synthetic/masked test data |
| Vendor ACK = deleted | Lacks execution evidence | Partial/verified states |
| `VACUUM` treated as secure wipe | Doesn't wipe all copies/bytes | Storage lifecycles and threat model |
| Out-of-order messages untested | Resurrects data | Versioned tombstones/idempotency |
| Risk acceptance used to bypass law | Violates mandatory conditions | Legal/privacy review |

## 29. Scenario Exercises

### Exercise 1 — Choosing Retention per Table

**Context:** A learning app has tables for accounts, progress, receipts, support, login events, and marketing choices. The team wants to delete everything one year after account creation.

**Task:** Build a matrix of purpose, clock start, end condition, owner, and needed legal review; explain why one year count fails.

*Hint:* Real durations require checking purpose and law rather than guessing from DB age.

### Exercise 2 — `expires_at` Based on `updated_at`

**Context:** Support tickets retain “from closure”, yet developers update `expires_at = updated_at + interval` on every note typo fix.

**Task:** Identify the business bug; propose `closed_at`, policy references, and verification migrations/backfills.

*Hint:* Fixing a typo does not alter the start event.

### Exercise 3 — Profile Deletion Blocked by Foreign Keys

**Context:** User requests erasure. `financial_receipt` has an FK to `learner_profile`, while `support_ticket` has expired.

**Task:** Design per-dataset disposition, receipt retention scope, identifier handling if permitted, FK behavior, and tests against wrongful deletion.

*Hint:* Never turn on `ON DELETE CASCADE` just to silence FK errors.

### Exercise 4 — Endless Soft Deletes

**Context:** `deleted_at` was set on an account three years ago. Search and analytics still hold identifiable data.

**Task:** Distinguish UI hiding from logical deletion, and design purge/propagation and evidence.

*Hint:* Soft delete fits temporary workflows; it does not fulfill erasure rights.

### Exercise 5 — Vague Legal Hold

**Context:** Legal requests keeping 10 transaction records; a developer sets `hold_all=true` across the entire tenant.

**Task:** Analyze over-retention risk; design a scoped hold table, case references, permissions, reviews, and safe release.

*Hint:* Holds are bounded and never unlock held records for marketing.

### Exercise 6 — Concurrent Batch Deletion

**Context:** Two workers run retention SQL simultaneously while an operator creates a hold at the exact same moment.

**Task:** Design concurrency protocols, transactions, tests, and race prevention; explain `SKIP LOCKED`'s limits.

*Hint:* Locking a ticket row may not serialize against a hold inserted in another table.

### Exercise 7 — Partition-Based Retention

**Context:** An event table partitions by `created_at`, whereas retention depends on `closed_at` and legal holds.

**Task:** Explain why dropping creation-month partitions causes wrong deletions. Compare row deletion, expiry partitioning, or segregating held rows.

*Hint:* Partition boundaries must align with disposition criteria for every row inside.

### Exercise 8 — CDC Misses Downstream Erasure

**Context:** Source PostgreSQL deletes tickets, yet warehouse and search ignore `DELETE` events.

**Task:** Design outbox, consumers, idempotency, lag metrics, and verified/partial states.

*Hint:* Never report “fully deleted” merely because `DELETE RETURNING` returned IDs.

### Exercise 9 — Restore Resurrects Preferences

**Context:** A user opted out of marketing yesterday. Today the DB restores last week's snapshot.

**Task:** Write a runbook with outbound quarantine, decision replay, consent/rights revalidation, queue checks, and reopening criteria.

*Hint:* Backups do not know rights updated after the snapshot.

### Exercise 10 — Minimizing Data Inside JSONB

**Context:** Debug API logs stored in `metadata` JSONB can capture email, GPS, health notes, and tokens.

**Task:** Design schema/validation, log scrubbing, purpose-based retention, and tests blocking PII leaks.

*Hint:* One `JSONB` column can hide multiple data classes needing separate policies.

### Exercise 11 — Designing a Java Retention Service

**Context:** A developer proposes `@Scheduled` calling `DELETE ... WHERE created_at < now()-365d` with no holds, outbox, or metrics.

**Task:** Propose `RetentionDecisionService`, scoped repository, transactions, outbox, states, and at least 8 negative/integration tests.

*Hint:* Code enforces approved policies rather than inventing day counts.

### Exercise 12 — Vendor and Backup Deletion

**Context:** A user requests deletion of unneeded data; primary DB is done, vendor only ACKed, backups retain snapshots.

**Task:** Distinguish source deleted, vendor acknowledged, action verified, backup lifecycle, and subject response.

*Hint:* Never promise “deleted everywhere” without evidence.

### Exercise 13 — Designing a Retention Dashboard

**Context:** SRE proposes displaying email, name, and ticket text for every overdue record on a dashboard for convenience.

**Task:** Design privacy-preserving metrics and permissions; define drill-down rules, audits, and dashboard retention.

*Hint:* Measure backlogs with counts, ages, datasets, and policies instead of full PII.

### Exercise 14 — Multi-Purpose Data

**Context:** Learner emails live in the account DB, marketing DB, and receipts; they close their account while verified retention duties remain.

**Task:** Build a per-purpose disposition matrix, design secondary-use restrictions, and check FKs/DSARs.

*Hint:* No single `deleteAllUserData()` works across every law and activity.

## 30. Database Storage and Retention Design & Operations Checklist

### Before Storing

- [ ] Every personal data item has a defined purpose, Data Owner, and storage location.
- [ ] Necessity of each field, granularity, and persistent identifier verified.
- [ ] Free text/JSONB/attachments controlled against unexpected sensitive content.
- [ ] Schemas avoid mixing purposes with conflicting limits and permissions where possible.
- [ ] Tenant/object/field authorization enforced rather than relying on login or unguessable IDs.
- [ ] App/runtime DB roles hold least privilege; never default to superuser/`BYPASSRLS`.
- [ ] Encryption and key custody match threat models; never treated as retention substitutes.
- [ ] Data flows mapped across indexes, caches, logs, queues, warehouses, recipients, and backups.
- [ ] Retention/notice/rights reviewed per law where applicable; durations never self-invented.

### Retention Design

- [ ] Every data category/purpose has a clear start event and appropriate duration/end condition.
- [ ] `expires_at` derives from policies and trusted facts, never client inputs.
- [ ] Timezones, calendars, leap years, and contract terms handled where relevant.
- [ ] Retention never auto-extends on arbitrary `updated_at` changes.
- [ ] `expires_at IS NULL` has explicit semantics and data-quality checks.
- [ ] Legal holds define case/scope/authority/review/release without holding whole tenants baselessly.
- [ ] Subject erasure rights and independent retention duties coordinated per purpose.
- [ ] Source logical deletion, downstream cleanup, and backup lifecycles separated.
- [ ] Valid disposition actions defined: delete, restrict, validated anonymization, etc.
- [ ] Pseudonymization/hashes/UUIDs never treated as proof of anonymization.

### Database Enforcement

- [ ] Delete queries filter by tenant, resource, status, expiry, and scoped holds.
- [ ] Foreign keys, cascades, triggers, audits, and history checked prior to enabling.
- [ ] Batch sizes, indexes, transactions, locks, and capacity benchmarked on synthetic data.
- [ ] Concurrency/races between legal holds and deletions handled.
- [ ] Jobs are idempotent with retries/backoff and error classification.
- [ ] Outbox and source deletion share transactions in event-driven cleanup designs.
- [ ] Cleanup consumers support idempotency, version/ordering, and verification.
- [ ] Partitions/TTLs align with expiry semantics and skip held rows.
- [ ] `DROP PARTITION` checks entire partition and copies rather than relying on calendar dates alone.
- [ ] `VACUUM` or `DELETE` never presented as physical erasure across all copies.

### Copies, Backups, and Rights

- [ ] Caches, search, materialized views, CDC, BI/warehouses, and object storage have owners/disposition.
- [ ] Vendors/subprocessors have retention, rights, deletion workflows, and appropriate evidence.
- [ ] Backups/snapshots/WAL have purposes, limits, encryption, access rules, and expiry.
- [ ] Restore runbooks replay deletion/restriction/withdrawal decisions and current policies.
- [ ] DSARs enforce verification, triage, exceptions, honest status, and realistic responses.
- [ ] Vendor ACKs never equated with verified actions.
- [ ] Audits and deletion logs use minimal metadata with dedicated permissions and retention.
- [ ] Full production PII never copied to staging/dev to debug retention.
- [ ] Incident plans handle wrong deletions, lagging deletes, and leaked copies.

### Verification and Governance

- [ ] Unit tests cover expiry, holds, active tasks, and missing expiries.
- [ ] Integration tests cover transactions, `SKIP LOCKED`, FKs, cross-tenant, and outbox rollback.
- [ ] E2E tests cover caches, search, vendors, and backup restores.
- [ ] Metrics track backlogs, oldest overdue items, partial downstream states, and stale holds.
- [ ] Permissions to alter policies, start events, expiries, and holds restricted and audited.
- [ ] Adding fields, recipients, AI uses, retention rules, or new laws triggers reviews.
- [ ] Owners, approvers, evidence, and policy versions documented.
- [ ] No permanent `APPROVED` flag bypasses checking live conditions.
- [ ] Unclear cases marked `REVIEW_REQUIRED`, never kept forever silently or wiped arbitrarily.

## 31. Summary

1. **Database storage is a personal data processing decision**, not just column types and query tuning; every dataset needs purpose, access controls, retention, and an owner.
2. **Retention starts from events matching purpose and duties**, not necessarily `created_at` or `updated_at`. No single day count fits an entire database.
3. **Schemas and relationships dictate privacy enforceability**: separate purposes, minimize fields, enforce tenant/FK boundaries, and avoid cascading across obligated data.
4. **Permission to read is not permission to export**; RLS, DB roles, DTOs, encryption, and minimal audits limit risk while data persists.
5. **Hard delete, soft delete, anonymization, and cryptographic erasure carry distinct semantics**; never equate UI hiding, hashing, or `DELETE` with erasing all copies.
6. **Databases never stand alone**: WAL, replicas, CDC, caches, search, logs, warehouses, queues, object storage, vendors, and backups need matching workflows.
7. **Retention workers must be safe and verifiable**: approved policies, expiries, holds, transactions, concurrency, outboxes, idempotent consumers, and tests; bad deletions may be unrecoverable.
8. **Subject rights and retention duties coexist**: triage by purpose, restrict reuse, track exceptions, and report honest status.
9. **Restores must restore current policy too**, never resurrecting expired data, withdrawn consents, or revoked permissions.
10. **Evidence beats slogans**: monitor backlogs, test source and copy deletions, verify narrow retention, run post-incident CAPAs, and review on data or purpose changes.

> **Final reflection:** “For every personal field or record in the database, can we answer **why it must be stored, who may use it, which event starts its clock, what permits keeping it longer, everywhere it must be deleted/restricted, and what evidence proves it is no longer used out of scope**—even after restoring a backup?”
