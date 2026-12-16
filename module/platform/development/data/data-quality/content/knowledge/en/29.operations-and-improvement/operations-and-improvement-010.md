# Using Consumer Feedback to Improve Quality at the Source

**Chapter:** Operations and Improvement  
**Module:** `DATA_QUALITY`  
**Audience:** Data engineers, data stewards, analysts, domain owners, platform operators, and data consumers.

A table can pass every formatting rule and still cause users to make wrong decisions: a revenue report omits recently refunded transactions, one customer gets entered twice as two different people, inventory counts have the right numeric type yet diverge from the physical warehouse, or a dashboard refreshes after the morning meeting. Issues like these are frequently caught **first by data consumers** — the people who know which business behavior the numbers must represent. If an organization only logs complaints, patches reports manually, and closes tickets, the underlying bug at the source or inside the data contract will keep recurring.

This lesson builds the closed feedback loop **from consumer → signal verification → root cause identification → fixing and preventing errors at the source → effectiveness measurement → communicating back to reporters → recurrence monitoring**, within the scope of `DATA_QUALITY`: assessing **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than stopping at format checks. We will practice data profiling, rule and metric design, SQL queries, Java 17+ code, anomaly detection, quarantine/backfill, pipeline controls, and improvement prioritization.

**Boundary:** user feedback is an **initial signal or hypothesis**, never automatically a proven data defect. A dashboard metric differing from expectations can stem from filters, business semantics, contractual latency, access permissions, reference snapshots, or presentation models rather than faulty producer writes. To fix **at the source**, separate where the defect originated from where it was first observed, preserve traces/audits, and work with the accountable owner. All datasets, identifiers, and metrics in the examples are **synthetic**, not production data.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why consumer feedback adds information that automated rules fail to detect.
2. Distinguish `feedback`, `complaint`, `incident`, `confirmed DQ defect`, `false positive`, `feature/definition request`, and `source improvement proposal`.
3. Design a structured intake channel keyed by asset, business key/scope, snapshot, timestamp, expected semantics, impact, and access permissions.
4. Standardize feedback signals into **triage states** with evidence and deduplication, without neglecting quieter consumer groups.
5. Trace lineage from dashboards/APIs back to curated tables, transforms, pipelines, and authoritative producer/source contracts.
6. Categorize root causes across source, transform, reference, consumption, infrastructure, and policy; confirm root causes via tests.
7. Select changes that stop defect recurrence **at the data-creation boundary**: validation, UI/producer controls, schema contracts, event semantics, reconciliation, canonical IDs, and ownership.
8. Design `DATA_QUALITY` rules across the six dimensions, defining grain, denominators, thresholds, applicability, versions, and expected source populations.
9. Use SQL to catch missing/extra business keys, duplicate revisions, wrong values, and stale partitions, and measure before/after defect rates.
10. Use Java 17+ to design typed feedback intake and routing classifiers with idempotency, authorization, and zero PII logging.
11. Distinguish patching symptoms (dashboard fixes) from permanent corrective/preventive action (CAPA) and backfills/historical repairs.
12. Handle late arrivals, corrections/replays, conflicts, historical SLAs, and retrospective verification.
13. Measure improvement effectiveness with leading indicators and lagging outcomes while accounting for selection bias and volume/mix shifts.
14. Operate closed-loop statuses, SLOs/SLIs, risk-based prioritization, owner sign-offs, and reporter notifications.
15. Design boundary tests and exercises so silent missing sources, zero complaints, and missing checkers are never mistaken for passing quality.

## 1. Why Are Consumers an Essential Quality Sensor?

### 1.1. Machines Know Rules; Consumers Know Impact

A pipeline can verify:

~~~text
amount_minor IS NOT NULL
amount_minor >= 0 for PAID
currency IN approved enum
event_time parses to timestamp
unique(operation_id, source_revision) within scope
source-to-usable lag <= SLO
~~~

Yet if the producer sends `amount = 900` instead of `990` because of a data-entry form bug, every single constraint above still PASSes. Only consumers cross-checking against original invoices uncover the **accuracy defect**. Conversely, an analyst may say "the dashboard is missing 30% of orders" while the dashboard intentionally filters `status = 'SETTLED'` per contract whereas the analyst expected all `ORDERED` records — a **semantic mismatch**, not a source defect.

**Separate two questions:** "What are users experiencing?" and "Does the data deviate from the approved contract?" Only after answering the second question can we classify the DQ defect and plan corrective action.

### 1.2. Strong vs. Weak Feedback Signals

| Signal | Value | What is still missing |
| --- | --- | --- |
| Analyst provides order ID and independent invoice | High accuracy verifiability. | Still check source/reference snapshots, sharing permissions, and effective time. |
| User says "revenue looks lower than normal today" | May point to drift or a missing feed. | Could reflect seasonality, real demand shifts, or filters. |
| 50 tickets on duplicate product naming | Helpful for uniqueness/matching. | Multiple users may report one defect, not 50 broken entities. |
| Alert: dashboard stale for 4 hours | Suggests timeliness issue. | Sometimes the source contract only publishes daily. |
| 0 complaints all month | Zero active signals. | Never proves data PASSes; low-voice channels may go unobserved. |
| Consumer "hand-patches" Excel | May hold domain knowledge. | Never ground truth by default; verify authority/traces. |
| Product owner reports definition changed | Suggests contract drift. | Needs policy versions, effective dates, and migration plans. |

### 1.3. Six DQ Dimensions and Feedback Examples

| Dimension | Typical consumer report | Verification question |
| --- | --- | --- |
| **Completeness** | "Missing store B transactions for the 9th." | Which expected source scope and business keys are final? |
| **Validity** | "Order status shows strange `DELIVRD`." | Does it violate enum/schema/effective rule versions? |
| **Accuracy** | "Invoice total is 990; system shows 900." | Which reference is authoritative under the same currency/tax basis/as-of? |
| **Consistency** | "Order has customer ID, yet CRM cannot find them." | Is the parent reference final and the temporal join correct? |
| **Uniqueness** | "One order appears twice." | Duplicate business operation or two receipts/revisions/visual join fanout? |
| **Timeliness** | "Prior-day data wasn't ready by 08:00." | What are contractual deadline, event/ingest/usable times, and timezone? |

**Never force every report into one dimension automatically.** One duplicate operation can simultaneously cause accuracy errors in totals, consistency join fanout, and phantom completeness. An incident records primary dimension, secondary impacts, and root-cause category separately.

## 2. The Closed-Loop Improvement Framework

### 2.1. End-to-End Flow From Evidence to Prevention

~~~mermaid
flowchart TD
    U[User reports observation and impact] --> I[Structured intake with access control]
    I --> D{Duplicate ticket or needs info?}
    D -->|Duplicate| M[Merge signals, retain distinct affected users]
    D -->|Missing evidence| Q[Request evidence safely]
    D -->|Sufficient| T[Triage, scope, severity, and owner]
    M --> T
    Q --> T
    T --> V[Verify against source/reference snapshots]
    V --> C{Defect confirmed?}
    C -->|No| N[Explain definition/consumer behavior; close with evidence]
    C -->|Insufficient| P[PENDING evidence; track dependency]
    C -->|Yes| R[Lineage + RCA with source owner]
    R --> A[Containment and downstream impact]
    A --> F[Fix at source/contract plus guardrails]
    F --> B[Backfill and re-verify via SQL/Java]
    B --> G{Acceptance gates met?}
    G -->|No| R
    G -->|Yes| S[Owner confirms; notify reporters]
    S --> O[Monitor recurrence, metrics, postmortem]
    O --> T
~~~

A loop truly **closes** only with proof that the fix addressed the root cause, affected records reconciled, reporters received proper updates, and recurrence controls deployed. `Ticket CLOSED` never equals `DQ issue RESOLVED` while the source producer keeps emitting defects.

### 2.2. Separating Four Kinds of Work

| Type | Example | Purpose |
| --- | --- | --- |
| **Containment** | Temporarily badge report "provisional", quarantine source conflicts, retain last-known-good. | Limit blast radius before fixes ship. |
| **Correction** | Fix 120 miswritten rows at the source with audit trail and resync. | Restore accuracy for specific existing data. |
| **Corrective action** | Fix quantity calculation logic in the producer. | Eliminate the mechanism creating defects. |
| **Preventive action** | Add contract tests, source UI validation, thresholds, and ownership. | Lower the likelihood of similar or recurring defects. |

"Patching the dashboard with `COALESCE(amount, 0)`" can be harmful: it turns required NULLs into zeros and erases evidence. Sometimes the right remediation modifies the consumer contract rather than the producer; complete RCA before defaulting to "fix the source".

### 2.3. Actors and Decision Authority

| Role | Primary accountability | Must NOT decide unilaterally |
| --- | --- | --- |
| **Consumer** | Describe expected behavior, impact, verify recovery for their use case. | Edit authoritative sources or set domain-wide rules. |
| **Data steward** | Standardize cases, classify DQ, trace quality/lineage, coordinate. | Override source owners on business truth. |
| **Source / domain owner** | Certify ground truth, revision semantics, design producer fixes. | Declare downstream ready before mandatory checks finish. |
| **Data / platform engineer** | SQL/Java checks, instrumentation, backfills, idempotency, pipeline controls. | Change metric meanings without domain approval. |
| **Product / business owner** | Rank impact, approve semantics/SLAs and risk tolerance. | Bypass security, privacy, or critical legal controls. |
| **Security / privacy owner** | Define permission scope, retention, masking, evidence access. | Redefine business validity. |

During major incidents, an incident coordinator owns timeline and updates; engineering fixes code, domain owners validate truth, and consumers verify use cases. **Splitting ownership is not passing tickets in circles**: every state needs one accountable owner and explicit next action.

## 3. Designing an Auditable Feedback Intake Form

### 3.1. Fields Needed Right at Intake

| Field | Meaning | Synthetic example |
| --- | --- | --- |
| `feedback_id` | Technical ID of a feedback submission. | `F-001`. |
| `consumer_team / contact_ref` | Who is impacted and can verify. | `finance-analytics`, opaque contact ref. |
| `asset_id` | Consumed data product / report / API. | `sales_daily_v4`. |
| `observed_at` | When the user saw the issue (instant with timezone). | `2026-12-09T08:20:00+07:00`. |
| `business_period` | Affected date/period under calendar contract. | `2026-12-08`. |
| `scope_ref` | Tenant/source/site/region the user is authorized to report. | `store-A/ORDERS`. |
| `observed_behavior` | What was observed without guessing root cause. | "O108 does not appear." |
| `expected_behavior` | What was expected and on what authority. | "Manifest lists O108." |
| `evidence_ref` | Restricted pointer to supporting proof. | `EV-981`. |
| `reproduction_steps` | Queries/filters, dashboard version, as-of time. | `report=v4; status=PAID`. |
| `impact` | Financial exposure, users, decisions, blast radius, deadline. | "Blocking daily reconciliation." |
| `severity_claim` | Reporter's suggested severity (not final). | `HIGH`. |
| `source_snapshot_hint` | Dataset snapshot ID visible to user, if known. | `S1`. |
| `privacy_classification` | Do attachments contain PII or confidential fields? | `RESTRICTED`. |
| `reporter_consent / permitted_use` | Authorization to use feedback/evidence for investigation. | `approved_purpose`. |

In UX design, never require consumers to know source systems, revisions, or SQL schemas to file feedback. Start with asset, timestamp, what looks wrong vs. right, and impact; data stewards enrich scope/evidence later. Unknown fields stay **UNKNOWN** — never guess "all tenants", "UTC", "0 rows", or infer source snapshots automatically.

### 3.2. Structure Free-Text Feedback Without Distorting Intent

Example raw statement:

> "This morning's report is missing order O108, and O102 revenue is lower than the invoice. A colleague says O101 shows up twice."

Split into **three linked observations** under one submission, coded `OBS-MISSING-ID`, `OBS-AMOUNT-MISMATCH`, and `OBS-APPARENT-DUPLICATE`. Never lump all three into one generic `BAD_DATA` ticket and patch a count via SQL. Retain raw quotes inside restricted evidence where lawful; summaries use codes avoiding customer PII.

### 3.3. Minimum Evidence to Reproduce

1. **What:** asset/version, field/metric, observed vs. expected behavior, and business key/grain if known.
2. **Where:** tenant/site/source, business date/window, segment, filters, and viewer role.
3. **When:** observed instant, source/reference snapshot or as-of, original deadline.
4. **Why expected is trusted:** invoice, contract, source manifest, or domain owner plus version.
5. **Impact:** which decisions failed or stalled, breadth, and urgency.
6. **Secure evidence:** restricted pointer — never paste raw PII into public chat threads.

Without enough proof, triage as `NEEDS_EVIDENCE` with a secure upload path. Never close as "no issue" merely because the reporter lacks SQL skills or cannot paste restricted records into a ticket.

### 3.4. Multiple Intake Channels, One Ledger

Signals arrive via help desks, in-app "Report data issue" buttons, observability portals, analyst reviews, business reconciliations, user interviews, and automated alerts. Funnel all of them into one **feedback ledger** with provenance, state, visibility controls, and deduplication. Never auto-mirror Slack/email threads containing PII into public trackers. Bots/AI may suggest categories, yet owners verify before modifying truth or critical rules.

## 4. Feedback Lifecycle and Classification

### 4.1. Proposed States

~~~text
RECEIVED
  -> NEEDS_EVIDENCE / TRIAGED
  -> INVESTIGATING
  -> CONFIRMED_DQ / EXPECTED_BEHAVIOR / NON_DQ / DUPLICATE
  -> SOURCE_FIX_PLANNED / CONSUMER_FIX_PLANNED / POLICY_CHANGE
  -> FIX_IMPLEMENTED
  -> BACKFILL_OR_REPROCESSING
  -> VERIFYING
  -> RESOLVED_VERIFIED
  -> COMMUNICATED
  -> MONITORED / REOPENED

PENDING_REFERENCE / BLOCKED_BY_DEPENDENCY
  may interrupt investigation or verification
~~~

Do not force every ticket linearly. In high-severity incidents, **containment** starts while `INVESTIGATING`, yet verification/release still demands complete proof. `DUPLICATE` links to a canonical case while retaining affected reporter counts rather than erasing individual reports.

### 4.2. Separate Classification From Root Cause

| Attribute | Example |
| --- | --- |
| `feedback_status` | `INVESTIGATING`. |
| `issue_type` | `SUSPECTED_ACCURACY`. |
| `confirmation` | `NOT_YET_CONFIRMED`, `CONFIRMED`, `NOT_DQ_DEFECT`. |
| `root_cause_layer` | `SOURCE_PRODUCER`, `TRANSFORM`, `REFERENCE`, `CONSUMER`, `CONTRACT`, `UNKNOWN`. |
| `primary_dq_dimension` | `ACCURACY`. |
| `secondary_dimensions` | `COMPLETENESS, TIMELINESS` where backed by proof. |
| `containment_state` | `ACTIVE` or `NOT_NEEDED`. |
| `fix_state` | `PLANNED`, `DEPLOYED`, `VERIFIED`. |
| `consumer_confirmation_state` | `PENDING_ACK`, `ACKNOWLEDGED`. |

A case can sit at `CONFIRMED_DQ` with `root_cause_layer = UNKNOWN` while RCA proceeds. Never assume seeing a bug in a dashboard means the data warehouse caused it.

### 4.3. Rules Against Premature Ticket Closure

Prior to `RESOLVED_VERIFIED`, require at minimum:

- Reproduction traced to dataset + business scope + version.
- Corrective action with owner, change ID, deployment/effective time, and rollback path.
- Repair/backfill plan covering historical affected IDs/periods, not just tomorrow's batch.
- Post-fix DQ checks and expected-keyset reconciliations complete with zero `CHECK_ERROR/MISSING_RESULT` on mandatory rules.
- Domain/owner sign-off respecting privacy and purpose-limitation constraints.
- Consumer update confirmation or documented communication/ACK policy.
- Active recurrence monitoring and explicit reopen criteria.

Even when policy allows closing as "explained / not a defect", record **justification**: definition version, reproduction query, consumer explanation, and approver — never ignore users or purge logs.

## 5. Deduplicate Feedback Without Losing Impact Magnitude

### 5.1. One Defect Can Have Many Reporters

Suppose 70 tickets report "Store A revenue off on the 8th". Sharing asset, scope, snapshot, and root cause allows consolidating into canonical incident `INC-42`, yet **70 reporters** quantifies blast radius and communication scope. Deduplication must never turn into "1 incident = 1 impacted user".

| Identity | Purpose |
| --- | --- |
| `feedback_id` | Unique per submission; drives separate audits/replies. |
| `observation_id` | One concrete problem raised within a submission. |
| `incident_id` | Canonical incident grouping related confirmed observations. |
| `root_cause_id` | Root cause potentially spanning multiple incidents/assets. |
| `correction_id` | Remediation/rollback/repair unit (may span multiple code changes). |
| `source_business_key` | Business entity/event — **never** a feedback ID. |

Never deduplicate blindly via text similarity: "O101 shown twice" might be dashboard join fanout or a real double side effect. Group deliberately while preserving raw submission identities and privacy.

### 5.2. Idempotency on Intake APIs

Browsers retry `POST` calls after timeouts. When the idempotency key and canonical payload match identically, return the canonical feedback record instead of inserting duplicates; if the same key arrives with a different payload, raise a conflict for review rather than overwriting silently. Scope idempotency keys by tenant, caller, purpose, bounded retention, and version. HTTP retries must never inflate "affected reporter" metrics.

### 5.3. Guarding Against Reporting Bias

Zero tickets from a small region **never proves** that region enjoys high quality: it may have fewer users, no report button, language friction, or teams manually fixing Excel sheets. Track **adoption, reporting coverage, active users/transactions, and exposure**, supplemented by proactive audits and user interviews to catch blind spots. Never rank source owners by raw ticket counts across differing volumes and reporting channels.

## 6. Running Case Study: Feedback on Order Data

### 6.1. Context and Illustrative Contract

An e-commerce platform publishes `daily_paid_orders`. Finance users report:

- `F-001`: "Order O108 is missing from the 12/08 report."
- `F-002`: "Order O102 totals 900, yet the signed invoice says 990."
- `F-003`: "Order O101 displays twice; customer might have been double-charged."
- `F-004`: "O107 only appeared after report cutoff."
- `F-005`: "O105's amount changed after close; which version is authoritative?"
- `F-006`: "Users need all ORDERED orders, yet the dashboard shows only PAID."

**Synthetic policy:** source `ORDERS` emits each logical `order_id` with increasing `source_revision`; exact retries can send multiple receipts with matching revision/fingerprint; matching ID/revision with differing fingerprints is a conflict. `PAID` requires non-null, non-negative `amount_minor`; an independent authoritative invoice reference holds ground truth per currency/as-of. Business day uses `Asia/Ho_Chi_Minh`; original usable deadline is `08:00` the next day. Producers emit a `COMPLETE` manifest verifying expected source keys. **Never treat a ticket as verified truth before verification.**

### 6.2. Distinguish Business Grain From Physical Transport

| Entity | Identity | Meaning |
| --- | --- | --- |
| Physical receipt | `receipt_id` | Each ingestion arrival attempt. |
| Logical order | `tenant_id/source/business_date/order_id` | One business entity in scope. |
| Revision | `order_id, revision` | Authoritative version published by producer. |
| Exact retry | Same business revision + identical canonical payload | Delivery retry, not a new order. |
| Conflict | Same business revision + different payload | Never pick latest arbitrarily. |
| Invoice reference | `order_id, reference_snapshot` | Independent accuracy oracle. |
| Feedback | `feedback_id / observation_id` | Signal/report, not order identity. |
| Improvement | `action_id / change_version` | Tracked control change. |

**Duplicate rows on a dashboard do not prove a customer was charged twice.** Inspect operation side-effect / payment ledgers, idempotency tokens, and payment-provider proof rather than inferring from raw receipt counts.

### 6.3. Golden Expected Set

In synthetic snapshot `S1`, the manifest locks **8 expected logical orders** `O101...O108` for tenant A / source ORDERS / business date 2026-12-08. Raw ingestion received **10 physical receipts** covering only **7 observed logical IDs**:

| Order | Receipt(s) | Source revision | Issue to distinguish |
| --- | --- | --- | --- |
| O101 | 1, 2 | r1 identical | Exact retry; raw source did not break business identity. |
| O102 | 3 | r1 amount 900 | Authoritative invoice 990 → accuracy candidate. |
| O103 | 4 | r1 amount NULL | Required value missing. |
| O104 | 5 | r1 amount -20 | Invalid PAID amount. |
| O105 | 6, 7 | r1=700, r2=750 | Valid correction if revision contract permits. |
| O106 | 8, 9 | same r1 yet 350 / 351 | Same-revision conflicting payload. |
| O107 | 10 | r1 amount 200 | Late arrival past deadline. |
| O108 | none | expected, unobserved | Source completeness failure once S1 is final. |

After quarantining O106 and selecting the latest revision for O105, **6 current nonconflicted candidates** remain: O101/O102/O103/O104/O105/O107. **Never** label all 6 "accepted" while O102 fails accuracy, O103 is missing amount, O104 is invalid, and O107 is late. Raw business-key coverage is `7/8 = 87.5%`; verified usable coverage is lower depending on policy — never `10/8 = 125%` from physical receipts.

## 7. PostgreSQL Lab: Reproducible Dataset

### 7.1. Create the Raw Receipts Table

~~~sql
-- PostgreSQL; execute in an isolated lab database/session.
CREATE TEMP TABLE dq_order_receipt (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT,
  source_revision INT,
  fingerprint TEXT,
  status TEXT,
  amount_minor BIGINT,
  currency TEXT,
  event_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_order_receipt VALUES
 (1,'A','ORDERS',DATE '2026-12-08','O101',1,
  'fp101','PAID',500,'VND',
  TIMESTAMPTZ '2026-12-08 09:00:00+07',
  TIMESTAMPTZ '2026-12-08 09:00:02+07'),
 (2,'A','ORDERS',DATE '2026-12-08','O101',1,
  'fp101','PAID',500,'VND',
  TIMESTAMPTZ '2026-12-08 09:00:00+07',
  TIMESTAMPTZ '2026-12-08 09:01:00+07'),
 (3,'A','ORDERS',DATE '2026-12-08','O102',1,
  'fp102','PAID',900,'VND',
  TIMESTAMPTZ '2026-12-08 09:03:00+07',
  TIMESTAMPTZ '2026-12-08 09:03:02+07'),
 (4,'A','ORDERS',DATE '2026-12-08','O103',1,
  'fp103','PAID',NULL,'VND',
  TIMESTAMPTZ '2026-12-08 09:04:00+07',
  TIMESTAMPTZ '2026-12-08 09:04:01+07'),
 (5,'A','ORDERS',DATE '2026-12-08','O104',1,
  'fp104','PAID',-20,'VND',
  TIMESTAMPTZ '2026-12-08 09:05:00+07',
  TIMESTAMPTZ '2026-12-08 09:05:02+07'),
 (6,'A','ORDERS',DATE '2026-12-08','O105',1,
  'fp105r1','PAID',700,'VND',
  TIMESTAMPTZ '2026-12-08 09:06:00+07',
  TIMESTAMPTZ '2026-12-08 09:06:02+07'),
 (7,'A','ORDERS',DATE '2026-12-08','O105',2,
  'fp105r2','PAID',750,'VND',
  TIMESTAMPTZ '2026-12-08 09:06:00+07',
  TIMESTAMPTZ '2026-12-08 10:06:00+07'),
 (8,'A','ORDERS',DATE '2026-12-08','O106',1,
  'fp106a','PAID',350,'VND',
  TIMESTAMPTZ '2026-12-08 09:07:00+07',
  TIMESTAMPTZ '2026-12-08 09:07:02+07'),
 (9,'A','ORDERS',DATE '2026-12-08','O106',1,
  'fp106b','PAID',351,'VND',
  TIMESTAMPTZ '2026-12-08 09:07:00+07',
  TIMESTAMPTZ '2026-12-08 09:07:03+07'),
 (10,'A','ORDERS',DATE '2026-12-08','O107',1,
  'fp107','PAID',200,'VND',
  TIMESTAMPTZ '2026-12-08 09:08:00+07',
  TIMESTAMPTZ '2026-12-09 09:30:00+07');
~~~

`fingerprint` in this lab is a simple label; production requires canonical serialization, hashing/version/collision policies, and access controls. The raw receipts table **deliberately omits `UNIQUE(order_id)`** to preserve retries and revisions in audit evidence. `amount_minor` reflects domain-defined minor units; the VND example places values directly in synthetic units without assuming universal currency decimals.

### 7.2. Expected Registry and Source Manifest

~~~sql
CREATE TEMP TABLE dq_required_scope (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_required_scope VALUES
 ('A','ORDERS',DATE '2026-12-08',TRUE),
 ('B','ORDERS',DATE '2026-12-08',TRUE),
 ('C','ORDERS',DATE '2026-12-08',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  source_snapshot_id TEXT,
  state TEXT NOT NULL,
  expected_keys BIGINT,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','ORDERS',DATE '2026-12-08','S1','COMPLETE',8),
 ('B','ORDERS',DATE '2026-12-08',NULL,'PENDING',NULL);

CREATE TEMP TABLE dq_expected_order (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date,order_id)
);

INSERT INTO dq_expected_order VALUES
 ('A','ORDERS',DATE '2026-12-08','O101'),
 ('A','ORDERS',DATE '2026-12-08','O102'),
 ('A','ORDERS',DATE '2026-12-08','O103'),
 ('A','ORDERS',DATE '2026-12-08','O104'),
 ('A','ORDERS',DATE '2026-12-08','O105'),
 ('A','ORDERS',DATE '2026-12-08','O106'),
 ('A','ORDERS',DATE '2026-12-08','O107'),
 ('A','ORDERS',DATE '2026-12-08','O108');
~~~

Tenant `B` is required yet has a `PENDING` manifest with zero raw rows; tenant `C` is required yet lacks both manifest and raw rows. Querying strictly `FROM dq_order_receipt` **makes B and C vanish invisibly**. A manifest saying `COMPLETE expected=0` differs fundamentally from a silent source or missing manifest; accept `expected=0` only when authoritative evidence is final.

### 7.3. Independent Invoice Reference and Feedback Records

~~~sql
CREATE TEMP TABLE dq_invoice_ref (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT NOT NULL,
  expected_amount_minor BIGINT NOT NULL,
  currency TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,order_id,
    reference_snapshot_id
  )
);

INSERT INTO dq_invoice_ref VALUES
 ('A','ORDERS',DATE '2026-12-08','O101',500,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O102',990,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O103',600,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O104',20,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O105',750,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O106',350,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O107',200,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O108',400,'VND','R1');

CREATE TEMP TABLE dq_feedback (
  feedback_id TEXT PRIMARY KEY,
  canonical_incident_id TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT,
  category_claim TEXT NOT NULL,
  intake_at TIMESTAMPTZ NOT NULL,
  evidence_ref TEXT,
  triage_state TEXT NOT NULL
);

INSERT INTO dq_feedback VALUES
 ('F-001','INC-1','daily_paid_orders','A',
  DATE '2026-12-08','O108','MISSING_ORDER',
  TIMESTAMPTZ '2026-12-09 08:20+07','EV-1','TRIAGED'),
 ('F-002','INC-2','daily_paid_orders','A',
  DATE '2026-12-08','O102','WRONG_AMOUNT',
  TIMESTAMPTZ '2026-12-09 08:22+07','EV-2','TRIAGED'),
 ('F-003','INC-3','daily_paid_orders','A',
  DATE '2026-12-08','O101','DUPLICATE_DISPLAY',
  TIMESTAMPTZ '2026-12-09 08:25+07','EV-3','TRIAGED'),
 ('F-004','INC-4','daily_paid_orders','A',
  DATE '2026-12-08','O107','LATE_DATA',
  TIMESTAMPTZ '2026-12-09 09:40+07','EV-4','TRIAGED'),
 ('F-005','INC-5','daily_paid_orders','A',
  DATE '2026-12-08','O105','CHANGED_AMOUNT',
  TIMESTAMPTZ '2026-12-09 10:10+07','EV-5','TRIAGED'),
 ('F-006','INC-6','daily_paid_orders','A',
  DATE '2026-12-08',NULL,'DEFINITION_REQUEST',
  TIMESTAMPTZ '2026-12-09 10:15+07',NULL,'TRIAGED');
~~~

**Production:** `tenant/order/feedback` codes in SQL are synthetic; never log real payloads or sensitive identifiers. `evidence_ref` points to a restricted store whose permissions must be validated independently. `triage_state = 'TRIAGED'` confirms intake only, not a confirmed DQ defect.

## 8. SQL Profiling: Verify Observations Before Declaring Root Cause

### 8.1. Count Across Three Distinct Grains

~~~sql
-- PostgreSQL, assuming raw source snapshot S1 is pinned.
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT order_id) AS distinct_order_ids,
       COUNT(DISTINCT (order_id,source_revision))
           AS distinct_order_revisions,
       COUNT(*) FILTER (WHERE order_id IS NULL)
           AS null_business_key_receipts
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08';
~~~

Expected: `physical_receipts = 10`, `distinct_order_ids = 7`, `distinct_order_revisions = 8`, `null_business_key_receipts = 0`. PostgreSQL's `COUNT(DISTINCT (order_id, source_revision))` uses row-constructor semantics and is not portable verbatim to every SQL dialect. **Never compute completeness as `10/8 = 125%`**: the denominator is 8 expected **logical IDs**, with 7 raw observed.

### 8.2. Bidirectional Exact Source Keyset Diff

~~~sql
WITH actual_keys AS (
  SELECT DISTINCT tenant_id,source_system,business_date,order_id
  FROM dq_order_receipt
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
    AND order_id IS NOT NULL
),
expected_keys AS (
  SELECT tenant_id,source_system,business_date,order_id
  FROM dq_expected_order
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
),
missing AS (
  SELECT * FROM expected_keys
  EXCEPT SELECT * FROM actual_keys
),
extra AS (
  SELECT * FROM actual_keys
  EXCEPT SELECT * FROM expected_keys
)
SELECT 'MISSING' AS finding,order_id FROM missing
UNION ALL
SELECT 'EXTRA',order_id FROM extra
ORDER BY finding,order_id;
~~~

Expected strictly **`MISSING O108`** with zero extra keys. Because S1's manifest is final, this raw completeness defect is **CONFIRMED**. If S1 were non-final or the expected registry lacked provenance, record `PENDING_REFERENCE / UNKNOWN` instead of claiming the producer dropped O108.

### 8.3. Check Expected Sources That Went Completely Silent

~~~sql
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT order_id) AS observed_ids
  FROM dq_order_receipt
  GROUP BY tenant_id,source_system,business_date
)
SELECT e.tenant_id,e.source_system,e.business_date,
       m.state,m.source_snapshot_id,m.expected_keys,
       COALESCE(o.physical_receipts,0) AS physical_receipts,
       COALESCE(o.observed_ids,0) AS observed_ids,
       CASE
         WHEN m.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN m.state <> 'COMPLETE' THEN 'PENDING_SOURCE'
         WHEN m.expected_keys IS NULL THEN 'UNKNOWN_EXPECTED'
         WHEN COALESCE(o.observed_ids,0)=m.expected_keys
           THEN 'COUNT_MATCH_REQUIRES_KEYSET_AND_RULES'
         ELSE 'COUNT_MISMATCH'
       END AS coverage_stage
FROM dq_required_scope AS e
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.source_system=e.source_system
 AND m.business_date=e.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.business_date=e.business_date
WHERE e.required
ORDER BY e.tenant_id;
~~~

Expected: A = `COUNT_MISMATCH` (`7/8`), B = `PENDING_SOURCE`, C = `MISSING_MANIFEST`. Both B and C have 0 observed rows yet **are not** error-free batches. Even `COUNT_MATCH` is not PASS if expected vs. actual IDs swap while matching counts, or if records fail downstream usability rules.

### 8.4. Check Exact Retries and Same-Revision Conflicts

~~~sql
SELECT tenant_id,source_system,business_date,
       order_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT fingerprint) AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE fingerprint IS NULL
       ) AS missing_fingerprint_rows
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08'
GROUP BY tenant_id,source_system,business_date,
         order_id,source_revision
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT fingerprint) <> 1
    OR COUNT(*) FILTER (
         WHERE fingerprint IS NULL
       ) > 0
ORDER BY order_id,source_revision;
~~~

Expected: `O101/r1` has two receipts with the same fingerprint, while `O106/r1` has two **distinct** fingerprints. Exact retries are a **physical delivery property**, not automatically a DQ violation if consumers deduplicate by business grain. O106 conflicts are source consistency/uniqueness issues requiring source-owner resolution. If `fingerprint` is NULL, never conclude "identical payloads" just because `COUNT(DISTINCT fingerprint)` returns 0.

### 8.5. Select Current Candidates Without "Last Receipt Wins"

~~~sql
-- PostgreSQL. Exclude business IDs with any source-revision
-- conflict or missing key prior to choosing the current revision.
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         order_id,source_revision,
         COUNT(DISTINCT fingerprint) AS fingerprints,
         COUNT(*) FILTER (
           WHERE fingerprint IS NULL
         ) AS missing_fingerprints
  FROM dq_order_receipt
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
  GROUP BY tenant_id,source_system,business_date,
           order_id,source_revision
),
bad_order AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         order_id
  FROM per_revision
  WHERE order_id IS NULL
     OR source_revision IS NULL
     OR fingerprints <> 1
     OR missing_fingerprints > 0
),
good_raw AS (
  SELECT r.*
  FROM dq_order_receipt AS r
  WHERE r.tenant_id='A'
    AND r.source_system='ORDERS'
    AND r.business_date=DATE '2026-12-08'
    AND r.order_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1 FROM bad_order AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.order_id=r.order_id
    )
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,order_id
)
  order_id,source_revision,receipt_id,status,
  amount_minor,currency,event_at,ingested_at
FROM good_raw
ORDER BY tenant_id,source_system,business_date,
         order_id,source_revision DESC,receipt_id DESC;
~~~

Expected: 6 current nonconflicted candidates (`O101/O102/O103/O104/O105/O107`); O106 is excluded from **candidate selection** while remaining in the expected business population and incident evidence. `DISTINCT ON` is PostgreSQL-specific; "highest revision" is valid only when the contract defines monotonic revisions and source finality. O102/O103/O104 remain invalid/inaccurate, so never call these six candidates "six accepted orders".

### 8.6. Prove Consumer Join Fanout Differs From Source Duplicates

~~~sql
-- A dashboard joining raw physical receipts directly can return two O101 rows.
-- On the same source data, deduplicating by business grain returns one O101.
SELECT order_id,COUNT(*) AS raw_display_rows
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08'
  AND order_id='O101'
GROUP BY order_id;
~~~

Result `O101 = 2 raw rows` **does not** prove a double charge. Root cause may simply be a dashboard reading the wrong abstraction (raw receipts). Fix by **publishing a curated current-order contract** or fixing the report join rather than banning valid producer retries needed for delivery reliability.

## 9. Verifying Accuracy, Validity, and Timeliness From Feedback

### 9.1. Required/Valid Amount Differs From Accurate Amount

~~~sql
-- PostgreSQL: current-candidate fixture after holding O106.
WITH current_order(order_id,amount_minor,currency,status) AS (
  VALUES ('O101',500::BIGINT,'VND','PAID'),
         ('O102',900::BIGINT,'VND','PAID'),
         ('O103',NULL::BIGINT,'VND','PAID'),
         ('O104',-20::BIGINT,'VND','PAID'),
         ('O105',750::BIGINT,'VND','PAID'),
         ('O107',200::BIGINT,'VND','PAID')
)
SELECT order_id,
       CASE
         WHEN status IS NULL THEN 'MISSING_STATUS'
         WHEN status='PAID' AND amount_minor IS NULL
           THEN 'MISSING_PAID_AMOUNT'
         WHEN status='PAID' AND amount_minor < 0
           THEN 'INVALID_PAID_AMOUNT'
         ELSE 'PASS_VALIDITY'
       END AS validity_outcome
FROM current_order
ORDER BY order_id;
~~~

Expected: O103 `MISSING_PAID_AMOUNT`, O104 `INVALID_PAID_AMOUNT`; O102 (`900`) is non-negative so it **PASSes validity** here yet still **FAILs accuracy** against the invoice.

### 9.2. Reconcile Against Authoritative Reference at Full Grain

~~~sql
WITH current_order(order_id,amount_minor,currency) AS (
  VALUES ('O101',500::BIGINT,'VND'),
         ('O102',900::BIGINT,'VND'),
         ('O103',NULL::BIGINT,'VND'),
         ('O104',-20::BIGINT,'VND'),
         ('O105',750::BIGINT,'VND'),
         ('O107',200::BIGINT,'VND')
),
reference AS (
  SELECT order_id,expected_amount_minor,currency
  FROM dq_invoice_ref
  WHERE tenant_id='A' AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
    AND reference_snapshot_id='R1'
)
SELECT c.order_id,c.amount_minor,
       r.expected_amount_minor,
       CASE
         WHEN r.order_id IS NULL THEN 'PENDING_REFERENCE'
         WHEN c.amount_minor IS NULL THEN 'MISSING_REQUIRED_AMOUNT'
         WHEN c.currency IS DISTINCT FROM r.currency
           THEN 'CURRENCY_MISMATCH'
         WHEN c.amount_minor
             IS DISTINCT FROM r.expected_amount_minor
           THEN 'AMOUNT_MISMATCH'
         ELSE 'PASS_ACCURACY'
       END AS accuracy_state
FROM current_order AS c
LEFT JOIN reference AS r ON r.order_id=c.order_id
ORDER BY c.order_id;
~~~

Expected: `O102 AMOUNT_MISMATCH` (`900` vs. `990`), `O103 MISSING_REQUIRED_AMOUNT`, `O104 AMOUNT_MISMATCH` (`-20` vs. `20`). O105's corrected `750` matches R1. This query deliberately checks **only current nonconflicted candidates**; held O106 and missing O108 require separate ledger verdicts and must never count as passing accuracy merely because the join omitted them. Production joins require full `tenant/source/date/ID` and approved as-of semantics; here the CTE scopes a single tenant/day and reference `R1`.

### 9.3. Compute Delay Against the Original Deadline

~~~sql
WITH policy AS (
  SELECT TIMESTAMPTZ '2026-12-09 08:00:00+07'
           AS original_deadline
)
SELECT r.order_id,r.event_at,r.ingested_at,
       EXTRACT(EPOCH FROM (
         r.ingested_at-r.event_at
       )) AS ingestion_lag_seconds,
       EXTRACT(EPOCH FROM (
         r.ingested_at-p.original_deadline
       )) AS seconds_after_deadline
FROM dq_order_receipt AS r
CROSS JOIN policy AS p
WHERE r.tenant_id='A' AND r.source_system='ORDERS'
  AND r.business_date=DATE '2026-12-08'
  AND r.order_id='O107';
~~~

Expected: O107 ingestion lag `87,720 seconds` (24 hours 22 minutes), arriving `5,400 seconds` (1 hour 30 minutes) past deadline. Note this measures **ingestion lateness**, not `usable_ready_at` after validation/reconciliation. Data-product timeliness must measure **source-to-verified-usable deadline** separately, which lags behind ingestion. Even if a backfill repairs data past cutoff, **historical on-time stays FAIL** while current validity/completeness update upon revalidation.

### 9.4. When Users Report an Anomaly Without Keys

A report stating "today's total dropped 25%" calls for profiling:

~~~sql
-- Inspect daily distribution of RAW physical receipts
-- for scoping only; this is not a revenue business metric.
SELECT business_date,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT order_id) AS distinct_ids,
       COUNT(*) FILTER (
         WHERE amount_minor IS NULL
       ) AS missing_amount_receipts,
       COUNT(*) FILTER (
         WHERE amount_minor < 0
       ) AS negative_amount_receipts
FROM dq_order_receipt
WHERE tenant_id='A' AND source_system='ORDERS'
GROUP BY business_date
ORDER BY business_date;
~~~

Compare against historical baselines for the same weekday/season/promo, source volumes, and contract cohorts; never declare a DQ incident merely because one day looks low. True business volume can dip; obtain **authoritative source expectations** before declaring missing data. Distinguish anomaly detection (**investigation triggers**) from hard gates grounded in authoritative expectations.

### 9.5. Read Feedback by Incident, Not Just Ticket Count

~~~sql
SELECT category_claim,
       COUNT(*) AS submissions,
       COUNT(DISTINCT canonical_incident_id)
           AS incident_groups,
       COUNT(*) FILTER (
         WHERE evidence_ref IS NULL
       ) AS submissions_without_evidence_ref
FROM dq_feedback
WHERE tenant_id='A'
  AND business_date=DATE '2026-12-08'
GROUP BY category_claim
ORDER BY category_claim;
~~~

In this fixture with one submission per category, counts match. When duplicates merge, preserve `submissions`, `distinct reporters / affected users` (only where authorized and deduplicated properly), and `confirmed incident count`. **Fewer tickets** after moving or hiding a feedback button proves nothing about improved source quality.

## 10. From Feedback to RCA: Finding Where Defects Actually Originate

### 10.1. Multi-Node Lineage Means Many Possible Failure Boundaries

~~~text
User view/report
  ├─ dashboard filters, aggregation and permissions
  ↓
Data product / semantic model
  ├─ version, metric definition, join grain
  ↓
Serving curated table / API
  ├─ snapshots, cache freshness, schema
  ↓
SQL/Java transformations
  ├─ coercion, dedup, CDC revisions, currency/date join
  ↓
Ingestion pipeline
  ├─ expected source manifest, offsets, late arrivals
  ↓
Source producer/API/form
  ├─ validation, race conditions, business operation rules
  ↓
Authoritative business system/reference
  └─ invoice, payment ledger, master data, policy owner
~~~

Root cause is not always at the final node. When a dashboard joins raw receipts twice (`F-003`), the producer may be fully honoring retry contracts, so the proper fix sits in the **consumer semantic model**. For `O102`, if the raw producer payload already reads 900 vs. the invoice and transforms copied it verbatim, fix the producer or source mapping. For late `O107`, pinpoint whether latency happened in producer queues, network, connectors, backpressure, or DQ verification — never blame the producer blindly.

### 10.2. Boundary-by-Boundary Verification Method

For an authorized business key under investigation:

1. Pin the **observed consumer output** along with report version, filters, cache time, and viewer role.
2. Pin the **candidate serving snapshot**, tracing materialization run and source/reference snapshots.
3. Compare output against transform-stage rows using **full business keys** and canonical serialization.
4. Compare transform-stage rows against raw ingestion receipts and source manifest: missing, extra, duplicate, revision conflicts.
5. Compare raw ingestion against producer authoritative export/event ledgers over exact snapshot/offset ranges.
6. Compare producer state against original business facts/references such as invoices, order ledgers, and event provenance.
7. Locate the **earliest boundary** with mismatched evidence and an aligned change timeline; run a controlled reproduction or synthetic fixture.
8. Close RCA with causal mechanism proof, not mere correlation: identify the exact code/config/contract revision and why existing guardrails missed it.

Never guess root cause from a single SQL query when source/reference timestamps differ in as-of time. Comparing source snapshot `S1` against a retrospectively updated reference `R2` produces false mismatches; align temporal versions or hold `PENDING_REFERENCE`.

### 10.3. Triage Matrix for the Six Sample Feedback Items

| Feedback | Verification | Confirmed / plausible RCA | Appropriate action |
| --- | --- | --- | --- |
| F-001 O108 missing | S1 COMPLETE, key O108 expected, absent in raw | Producer/connector dropped event or scope mismatch; trace boundary further. | Reconcile, upstream replay/repair; add source-manifest anti-join gate. |
| F-002 O102 900 vs. 990 | Raw O102 = 900, R1 invoice = 990 | If producer emitted 900 and invoice is authoritative, mapping/capture bug. | Fix producer mapping; add pre-publish accuracy reconciliation. |
| F-003 O101 duplicate display | Two receipts, same revision/fingerprint, one logical order | Dashboard queries physical receipts or suffers join fanout. | Fix curated grain/report; keep legitimate retries intact. |
| F-004 O107 late | Ingest past 08:00 + source trace | Row timestamps alone cannot distinguish producer, queue, or ingest lag. | Instrument per-stage lag, fix real bottleneck, enforce timeliness gate. |
| F-005 O105 changed | r1/r2 valid per revision policy; latest 750 = R1 | Likely valid correction; consumer lacks as-of revision visibility. | Expose as-of/source revisions; alter source only if policy violated. |
| F-006 report PAID-only | Contract specifies PAID vs. user asking ORDERED | Definition/requirement mismatch, not yet a DQ defect. | Versioned contract/product update and consumer education. |

**Never insist "every piece of feedback must patch the source".** Feedback serves to tighten quality controls **at origin** whenever RCA implicates the source, while fixing consumption/contracts whenever those are actually at fault.

## 11. Evidence-Backed RCA Instead of Just "5 Whys" Meetings

### 11.1. Anatomy of a Solid RCA Record

~~~text
incident_id / confirmed problem statement
affected consumer asset, use cases and business scopes
first wrong boundary in versioned lineage
source/reference/policy snapshots and evidence links
trigger event / code or configuration change
causal mechanism and reproducible synthetic test
why existing preventive/detective controls missed it
impact: affected business keys, outcomes, SLA
containment, correction, corrective/preventive actions
owner, reviewers, target version/deployment window
verification tests and rollback condition
residual risk, follow-up date and recurrence signal
~~~

Ban vague conclusions like "human error", "dirty data", or "careless upstream team". They specify no **testable, fixable mechanism**. Prefer: "Import service allowed `PAID.amount_minor=NULL` because Java mapping used nullable types without commit-boundary required-field checks; downstream rules ran after 08:00; added producer validation + contract test + pre-publish hard gate."

### 11.2. Five Whys on O102 — *Hypotheses* Requiring Verification

| Question | Hypothesis | Evidence to check |
| --- | --- | --- |
| Why did the dashboard show 900 for O102? | Curated table stored 900. | Serving snapshot and query. |
| Why did curated store 900? | Transform copied raw 900 verbatim. | Transform SQL/Java run version. |
| Why was raw event 900? | Producer emitted 900. | Signed source event / CDC payload. |
| Why did producer emit 900? | Mapping dropped a required discount/tax component. | Producer diff, verified invoice, synthetic reproduction. |
| Why wasn't it blocked? | Checks verified only non-negativity, not invoice parity. | Source contract, rule inventory, change tests. |

Do not stop at step 4 if invoice R1 is not authoritative for that currency or effective time. If mapping followed an older policy while definitions changed unannounced, the root cause is **unversioned contract drift**, not arithmetic.

### 11.3. Event Timelines Identify Triggers, Not Proof by Coincidence

~~~text
2026-12-07 18:00  Producer deploys mapping v12
2026-12-08 09:03  Source emits O102 amount 900
2026-12-08 09:03  Ingest receipt 3 stores amount 900
2026-12-09 07:50  Curated S1 published
2026-12-09 08:22  Analyst reports invoice expected 990
2026-12-09 10:00  Investigation begins
~~~

Deploying `v12` right before the defect is a strong clue, **not causal proof**: reference invoices or upstream payloads could have shifted simultaneously. Run `v11` vs. `v12` against identical synthetic inputs and inspect source values, lineage, and code/config diffs.

### 11.4. Fishbone Taxonomy to Avoid Prematurely Blaming the Source

| Root-cause category | Example |
| --- | --- |
| **Contract / semantics** | `PAID` defined differently between Finance and Commerce. |
| **Producer implementation** | Rounding/discount errors, key generation, omitted required fields. |
| **Input process** | Permissive UI inputs, unvalidated manual imports, outdated API clients. |
| **Transport / ingest** | Dropped queues, wrong partitions, skipped offsets, connector lag. |
| **Transform / reference** | Join fanout, timezone casts, stale dimensions, CDC revision ordering bugs. |
| **Consumer / caching** | Stale dashboards, filter mismatches, cache stuck on S0 instead of S1. |
| **Observability / gating** | Unregistered expected sources, missing mandatory rule runs. |
| **Governance** | Ambiguous ownership, unversioned policies, overly loose thresholds, missing approvals. |

An incident often carries a **primary root cause** at the producer alongside **contributing factors** in observability that failed to catch it early. CAPA should address both: fix the origin and harden pre-consumer detection.

### 11.5. RCA Confidence Levels

| Level | Interpretation |
| --- | --- |
| `SUSPECTED` | Incomplete correlation or logs only. |
| `SUPPORTED` | Consistent evidence plus at least one reproduction test. |
| `CONFIRMED` | Proven causal mechanism + independent evidence + owner validation. |
| `DISPUTED` | Conflicting source, reference, or consumer evidence. |
| `UNDETERMINED` | Insufficient evidence; never invent a cause just to close. |

Never let ticket counts or automated heuristics turn `SUSPECTED` into `CONFIRMED`. Record exact changes and approvers, particularly for financial or regulatory impact.

## 12. Choosing True "Fix at the Source" Actions

### 12.1. Find the Optimal Control Boundary

Practical rule: **stop defects at the earliest boundary that holds complete facts, change authority, and avoids breaking legitimate events.** Examples:

| Confirmed defect | Corrective control at origin | Downstream detective control |
| --- | --- | --- |
| Producer emits `PAID.amount_minor = NULL` | Validate required amount before business commit / publish. | Completeness rule at ingestion and pre-serving. |
| `PAID.amount_minor = -20` | Business-state/type validator rejecting or quarantining bad inputs. | Validity check across every expected scope. |
| O102 amount 900 vs. invoice 990 | Compute using authoritative pricing components; producer-invoice reconciliation. | Full ID/currency/as-of accuracy diff. |
| O106 conflicting payloads for same revision | Atomic revision assignment / optimistic concurrency; idempotent producer keys. | Same-revision fingerprint-conflict hard gate. |
| O108 expected yet unemitted | Transactional outbox/CDC with completeness watermark/manifest and replay repair. | Expected-keyset anti-join and missing-source alert. |
| Late O107 | Producer queue/connector tuning, retry/DLQ recovery, source deadlines. | Source-to-usable SLA and per-stage lag alerts. |
| O101 duplicate report | Retries are often legitimate; **do not ban retries**. | Curated business-grain views and consumer join-grain tests. |

**Fixing at the source never means erasing raw history.** Correcting bad entries emits new versioned revisions with lineage and audit trails rather than editing append-only event ledgers in place. Transactional outboxes alone still do not guarantee exactly-once consumer side effects without idempotent consumers and end-to-end operation reconciliations.

### 12.2. Producer Validation Should Emit Structured Findings

~~~text
rule_id = PAID_AMOUNT_REQUIRED
rule_version = 3
business_key_scope = tenant/source/date/order_id
source_system_version = producer-v13
observed_kind = SQL_NULL
finding = MISSING_REQUIRED_AMOUNT
decision = REJECT_OR_QUARANTINE
event_revision = 1
evidence_ref = restricted-pointer
~~~

Unlike throwing `new Exception("Bad row")` and silently dropping messages, producers need **explicit rejection/quarantine policies** matching severity, retryability, ownership, and caller feedback. Validations may reject commits, quarantine with reason codes, or queue corrections — **never silently discard** records and leave downstream blind.

### 12.3. Layered Preventive Controls

~~~text
Input UI/API schema validation
     ↓
Source business transaction invariants
     ↓
Outbox/CDC manifest + completeness
     ↓
Ingestion schema and semantic contract tests
     ↓
Transformation exact reconciliation
     ↓
Serving DQ quality gate
     ↓
Consumer discrepancy feedback + recurrence monitoring
~~~

Never rely strictly on client-side form checks: batch imports and APIs bypass UIs. Server-side commit invariants are essential. Yet not all checks fit inside producers — e.g., cross-system accuracy against accounting references finalizing minutes later belongs at the **earliest boundary with complete truth**, blocking serving until verified.

### 12.4. Rule Ownership and Versioning

A rule update tightening `PAID` from `amount_minor >= 0` to `amount_minor > 0` (for example) must record:

~~~text
rule_id / rule_version
owner, steward, impacted consumers
eligibility and business-grain definition
source contract and schema version
effective_from / effective_to
source/reference snapshot as-of requirement
NULL / zero / correction semantics
severity and release decision
exceptions/waivers with expiry and approver
rollback and historical re-evaluation policy
~~~

When business policy evolves, **never retroactively re-score last year's data with v3 as if v3 applied back then** unless authorized specifically for retrospective re-evaluation. Keep historical policy versions and effective dates alongside any separate current-policy re-evaluations.

### 12.5. Do Not Blindly "Fix" Data With `COALESCE`/`CAST`/`LOWER`

`COALESCE(amount_minor, 0)` hides required NULLs; `LOWER(customer_id)` merges distinct case-sensitive IDs; `CAST(raw_time AS timestamp)` strips timezones; `DISTINCT` hides duplicate side effects. Transform rules are valid only when **confirmed by business contracts** and covered by golden tests — otherwise record findings, quarantine, or preserve raw payloads for RCA.

## 13. Deploying Source Changes Safely

### 13.1. Ticket-Linked Change Management Workflow

~~~text
feedback F-002
  -> incident INC-2 (confirmed accuracy mismatch)
  -> root cause RCA-2 (producer amount component)
  -> change CHG-22 (source mapping + source validator)
  -> rule DQ-ACC-07/v2
  -> deployment producer-v13
  -> correction backfill B-22 (affected source snapshot)
  -> verification RUN-22 (source/accepted key parity, R1 compare)
  -> consumer confirmation ACK-2
  -> recurrence monitor MON-22
~~~

IDs are synthetic. Maintain **bidirectional traceability** from feedback to code change and from deploy to affected source/consumer assets so regressions immediately identify which rollout to revert.

### 13.2. Pre-Deploy Contract Tests

Never stop at one "happy path"; cover:

- Required NULLs, negative values, integer overflow, and currency mismatches.
- Duplicate retries, revision conflicts, and out-of-order corrections.
- Idempotent producer retries, `expected = 0` manifests, and missing sources.
- Tenant isolation, invalid auth, malformed payloads, and backward compatibility.
- Source/reference snapshot mismatches and effective-time/timezone handling.
- Pipeline crashes, rollbacks, replays, and dead-letter handling.
- Golden case `O102` (`900` vs. invoice `990`) must fail accuracy rather than passing merely because `900 >= 0`.

Separate **producer commit acceptance tests** (reject bad raw inputs) from **downstream DQ outcome tests** (catch and block bypasses); never let one layer substitute for all others.

### 13.3. Canary and Shadow Evaluation

Safe rollout sequence:

1. Run `producer-v13` on an approved synthetic/canary tenant slice.
2. Shadow-evaluate candidate events with updated rules without triggering duplicate external side effects.
3. Compare exact business keys, current revisions, invoice totals, error rates, and timeliness against the old version over identical scopes.
4. Check security/privacy, backward schema compatibility, DB/queue throughput, and consumer parsing.
5. Ramp traffic per risk policy while preserving rollback paths and last-known-good snapshots.
6. Mark the fix "verified" only once affected historical scopes pass re-verification **and** regression tests find zero critical faults.

**Canary PASS proves only the canary scope.** Never extrapolate from one small tenant across all tenants when data mix and permissions differ.

### 13.4. Feature Flags Cannot Maintain Two Truths Forever

When `v12` and `v13` run concurrently, every event carries explicit schema/policy versions or deterministic routing. Emitting different amounts for the same `order_id/r1` creates same-revision conflicts like O106 — never rely on arbitrary "last writer wins". Deployments require source revision fencing, idempotent publishes, and consumer migration plans.

## 14. Historical Repair, Replay, and Backfill Are Not "Already Solved"

### 14.1. Code Fixes Only Affect Future Data

Even after `producer-v13` fixes future O102 emissions, bad `amount = 900` records linger in raw logs, curated tables, dashboard caches, and CSV exports. Never close `F-002` solely because `v13` unit tests pass. Execute:

~~~text
identify affected source snapshots and business keys
approve authoritative correction/revision
replay affected transformations with versioned inputs
invalidate stale caches and downstream exports as approved
run mandatory DQ rules and exact expected-keyset reconciliation
retain original history, source lineage and incident audit
notify affected consumers of corrected verified snapshot
~~~

Never overwrite raw audit logs when lineage must stay intact. Fixing downstream payment or tax effects also requires source-owner-approved reconciliations or compensating transactions rather than merely updating BI views.

### 14.2. Keep Current and Historical States Independent

Suppose `S1` recorded `O102 = 900`, `S2` corrects `O102 revision 2 = 990`, and reference `R1` expects `990`:

| Snapshot / as-of | Amount | Accuracy | Conclusion |
| --- | ---: | --- | --- |
| S1 | 900 | FAIL | Original defect confirmed. |
| S2 | 990 | PASS current | Corrected value post-revalidation. |
| S1 reported at 08:00 deadline | 900 | FAIL | Not rewritten by S2. |
| S2 verified at 11:00 | 990 | PASS current, late historical | Two distinct evaluations. |

**Never overwrite S1's historical FAIL with S2's PASS**, nor pretend clean current data means earlier users never acted on faulty reports.

### 14.3. Idempotent Correction and Replay

Reruns trigger from source retransmissions, pipeline retries, API retries, and manual triggers. Key idempotency on domain attributes `(tenant, source, logical_id, revision, source_snapshot)` and operation purpose. Matching keys with differing payloads must raise conflicts instead of overwriting. Serving cutovers require versioned candidate pointers or atomic swaps alongside duplicate suppression for findings and notifications. Never promise exactly-once external effects purely from local DB transactions.

### 14.4. Containment First, Repair Second, Long-Term Prevention

1. **Contain:** tag data products `PROVISIONAL / HOLD`, hold last-known-good per contract, advise consumers which actions to pause.
2. **Isolate:** pin affected source/reference snapshots, business keysets, and impacted consumers.
3. **Repair:** execute approved corrections, replays, and backfills with audit trails.
4. **Verify:** validate all six DQ dimensions, exact IDs, matched as-of references, and original deadlines.
5. **Prevent:** ship producer validations/outboxes, contract tests, and recurrence alerts.
6. **Communicate:** disclose visible data changes, caveats, consumer ACK state, and reopen paths.

### 14.5. Late Arrivals Require Re-Evaluating Historical Windows

O107 has `business_date = 2026-12-08` yet ingested on the 9th. Filtering `WHERE DATE(ingested_at) = business_date` makes O107 disappear. When late corrections arrive:

~~~text
identify impacted original business-day scopes
invalidate affected candidate snapshot and stale PASS
create a new versioned evaluation, not rewrite old run
reconcile expected/raw/current/accepted logical keysets
re-evaluate dependent rule/ref and propagation to consumers
retain original business deadline and late verdict
~~~

Arrivals beyond retention or source finality require incident/timeliness logging or documented exception policies — never silently discard events because "the window closed".

## 15. Verify the Fix Before Closing Feedback

### 15.1. Acceptance Criteria by Defect Class

| Defect / fix | Post-fix evidence | Hard gate |
| --- | --- | --- |
| Missing O108 | O108 present in new source/accepted keysets, zero extras, final manifest. | Exact keyset reconciliation. |
| Wrong O102 | Latest approved source revision amount 990 matches R1. | Amount/currency/as-of accuracy. |
| Missing O103 amount | Required amount present or approved not-applicable policy. | Completeness field rule. |
| Invalid negative PAID O104 | Producer fixes or rejects per state-specific rules without silent drops. | Source validity and output eligibility. |
| Conflicted O106 | Source establishes one authorized payload per revision with conflict audit. | Same-revision fingerprint hard gate. |
| Late O107 | Future events meet SLO while preserving historical breach. | Timeliness and recurrence monitoring. |
| Duplicate display O101 | Dashboard renders one logical order while retaining raw retry audit. | Consumer business-grain contract. |
| F-006 definition request | Approved versioned metric with consumer explanation. | Contract compatibility/change review. |

Never declare fixes successful solely because "tickets dropped". Run SQL/Java tests on the **exact affected keyset, snapshot, reference, and rule version** alongside future preventive guardrails.

### 15.2. Distinguish Three Coverage Metrics

~~~text
expected raw business IDs for A             = 8
observed distinct raw IDs                   = 7
raw business-key coverage                   = 7/8 = 87.5%

current nonconflicted candidates            = 6
current-candidate coverage                  = 6/8 = 75%
verified usable data                        = separately measured
~~~

`75%` is **not** usable coverage: O102/O103/O104 still carry findings, and O107 arrived late. State grain/denominator, eligibility, exclusions, snapshot, and measurement state alongside every rate. Non-final scopes `B` and `C` must **never** be omitted or merged unverified to project false certainty without the expected registry.

### 15.3. Use an Expected Registry so Mandatory Checks Cannot Disappear

~~~sql
-- PostgreSQL lab: mandatory check inventory.
CREATE TEMP TABLE dq_required_check (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,rule_id,rule_version
  )
);

INSERT INTO dq_required_check VALUES
 ('A','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1),
 ('A','ORDERS',DATE '2026-12-08','PAID_AMOUNT',1),
 ('A','ORDERS',DATE '2026-12-08','INVOICE_ACCURACY',1),
 ('A','ORDERS',DATE '2026-12-08','SOURCE_TIMELINESS',1),
 ('B','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1),
 ('C','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1);

CREATE TEMP TABLE dq_check_result (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  input_snapshot_id TEXT,
  state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_keys BIGINT,
  invalid_keys BIGINT,
  PRIMARY KEY (
    tenant_id,source_system,business_date,rule_id,rule_version
  )
);

INSERT INTO dq_check_result VALUES
 ('A','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1,
  'S1','COMPLETE','FAIL',8,1),
 ('A','ORDERS',DATE '2026-12-08','PAID_AMOUNT',1,
  'S1','COMPLETE','FAIL',6,2),
 ('A','ORDERS',DATE '2026-12-08','INVOICE_ACCURACY',1,
  'S1','COMPLETE','FAIL',6,3),
 ('B','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1,
  NULL,'PENDING','UNKNOWN',NULL,NULL);
~~~

Figures represent **illustrative evaluation metrics** over rule-specific eligible scopes; never mark held O106 accurate simply because current candidates omit it. Both A `SOURCE_TIMELINESS` and C `SOURCE_KEYSET` lack results and must emit `MISSING_RESULT`.

~~~sql
SELECT e.tenant_id,e.rule_id,
       COALESCE(r.state,'MISSING_RESULT') AS state,
       COALESCE(r.outcome,'UNKNOWN') AS outcome
FROM dq_required_check AS e
LEFT JOIN dq_check_result AS r
  ON r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.business_date=e.business_date
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
ORDER BY e.tenant_id,e.rule_id;
~~~

Expected: **6 mandatory instances, 4 stored result rows, 2 MISSING_RESULT** (A timeliness, C keyset). Only **3/6 = 50% COMPLETE** (A's 3 rows), as B's `PENDING` never counts complete — never call `4/6 = 66.7%` verified coverage. Partial source/rule states trigger `HOLD/BLOCK` per risk policy.

### 15.4. Checklist for Verified Resolution

~~~text
authoritative source/tenant/day manifest is final
input/reference/policy snapshots match candidate
expected business keys reconciled both directions
no unresolved revision conflicts or required NULL keys
all mandatory rule instances have COMPLETE results
critical outcomes pass approved release policy
historical SLA retained separately from current readiness
consumer use case reproduced on verified output
source preventive tests and monitoring are deployed
owner reviews outcome, communications and evidence
~~~

Querying only observed rows misses completeness failures when tenant C sends zero rows. `PASS` requires **verified presence of expected work**, not merely green outcomes on whichever checks happened to execute.

## 16. Measure the Feedback Loop With Proper Denominators

### 16.1. Never Use Raw Complaint Counts as a Quality Metric

After launching an awareness campaign ("report issues!"), tickets can jump from 20 to 100 even as true defect rates decline, simply from higher adoption. Conversely, falling tickets can signal users abandoned the dashboard or returned to manual Excel workarounds.

Track **three independent metric groups**:

1. **Signal capture:** submissions, distinct reporter teams, active users, evidence completeness, and intake latency.
2. **Confirmed DQ defects:** distinct business IDs with confirmed findings over eligible/expected populations across all six dimensions.
3. **Prevention outcomes:** invalid producer emissions, recurrence, first-pass source quality, source-to-usable timeliness, and post-fix user impact.

One ticket can report several defects; one defect can generate many user tickets. Counting raw tickets never counts affected entities accurately.

### 16.2. Metrics and Denominators Requiring Explicit Definitions

| Metric | Formula / unit | Caveat |
| --- | --- | --- |
| **Feedback intake coverage** | Active reporter teams / eligible target teams. | Zero reports never proves PASS. |
| **Evidence completeness** | Cases with minimum evidence / cases needing triage. | Reference restricted pointers for PII; never demand public leaks. |
| **Triage time** | `triaged_at - received_at`. | Bind SLA to severity and working calendars. |
| **Time to confirmation** | `confirmed_at - received_at`. | Keep PENDING cases visible in coverage. |
| **Time to containment** | `contained_at - detected_at`. | Containment is not a source fix. |
| **Time to verified resolution** | `verified_at - received_at`. | `CLOSED` tickets alone do not qualify. |
| **Confirmed defect rate** | Distinct confirmed bad keys / distinct eligible keys. | One key can carry multiple findings. |
| **Source escape rate** | Confirmed escaped bad keys / verified served eligible keys. | Sensitive to reporting coverage. |
| **First-pass source quality** | Keys passing producer gates on first try / eligible source keys. | Retries/corrections must not double-count. |
| **Recurrence rate** | Re-emerging RCA categories / resolved RCA cohorts. | Lock window and rule version. |
| **Fix verification coverage** | Actions fully verified / actions past verify deadline. | PENDING/CHECK_ERROR never counts COMPLETE. |
| **Historical readiness SLA** | On-time verified snapshots / scheduled expected snapshots. | Never rewrite history on backfill. |
| **Consumer recovery** | Affected users/teams receiving verified corrections / total needing notice. | Respect permissions and consent. |

Store cohort/source, window, grain/denominator, policy version, measurement state, and snapshot IDs alongside every metric. Never publish rates when either numerator or denominator is UNKNOWN.

### 16.3. Grain of Business Defect Rates

\[
\text{Confirmed source defect rate}
=
\frac{\#\{\text{distinct eligible IDs with confirmed source defect}\}}
     {\#\{\text{distinct eligible IDs in authoritative scope}\}}.
\]

In our defect-heavy fixture, counting O102 wrong, O103 missing amount, O104 invalid, O106 conflict, O107 late, and O108 missing yields six **distinct** affected IDs out of 8 expected → `6/8 = 75%`. This is an illustration, **not production reality**. Never treat O101 raw retries as source defects when permitted by contract, nor double-count an ID failing multiple dimensions. Keep confirmed DQ incidents distinct from **confirmed root-cause-at-source**.

### 16.4. Pre/Post Comparisons Demand Identical Semantics

| Period | Eligible IDs | Confirmed defective IDs | Rate |
| --- | ---: | ---: | ---: |
| Before (28 days) | 100,000 | 1,200 | 1.20% |
| After (28 days) | 120,000 | 360 | 0.30% |

Rate fell 0.90 percentage points (75% relative reduction). Claiming "source fix cut defects by 75%" still requires verifying **identical rule/version, source mix, time windows, reporting coverage, seasonality, and reference finality**. If fewer records got scanned or checkers timed out post-deploy, rates fall artificially. Use matched cohorts, controls/shadow runs, or interrupted time series where appropriate — never treat raw correlation as causal proof.

### 16.5. Never Optimize One Metric by Breaking Another

If producer validation blocks bad events by silently discarding them, "invalid rows observed downstream" drops to zero while **completeness collapses**. Track jointly:

~~~text
submitted logical operations
accepted valid operations
rejected and quarantined operations with reason
corrected/retried operations
final expected/observed keyset coverage
source-to-usable on-time at original deadline
confirmed consumer-escaped defects
~~~

Rejected items require caller feedback and remediation — never mistake silent drops for prevention. Measuring strictly on accepted populations introduces **denominator bias** hiding rejected source defects.

## 17. Prioritize Improvements by Risk and Blast Radius, Not Who Shouts Loudest

### 17.1. Decision Factors

- **Severity:** risk of financial loss, wrong decisions, or privacy/legal/safety breaches?
- **Affected scope:** distinct business keys, impacted users/tenants, downstream dependencies.
- **Frequency / recurrence:** one-off, chronic, multi-product, or historical.
- **Evidence confidence:** confirmed, suspected, or disputed; uncertainty never erases critical risk.
- **Time sensitivity:** business deadlines, regulatory cutoffs, exposure duration.
- **Effort / dependencies:** producer deploys, contract compatibility, repair cost, rollback risk.
- **Side-effect risk:** can the fix drop source events, duplicate effects, or break consumers?
- **Equity / observability:** quiet user groups, poorly instrumented assets, high-stakes workflows.

Weighted scoring / RICE supports ordinary backlogs only; **weighted scores never override critical hard gates**. Confirmed severe financial bugs trigger immediate incident escalation regardless of low ticket counts.

### 17.2. Decision Matrix for the Sample Case

| Case | Risk if confirmed | Still-needed evidence | Priority action |
| --- | --- | --- | --- |
| O102 wrong amount | High if used in reconciliation. | Producer/invoice provenance and mapping. | Contain, independent accuracy verify, source fix. |
| O108 missing | High if required order and S1 final. | Producer event/outbox/offset trace. | HOLD incomplete batch, repair missing key. |
| O106 conflict | Critical if risking double/wrong operations. | Revision authority and side-effect ledger. | Quarantine, fencing/idempotency fix. |
| O107 late | Driven by original SLA / consumer cutoff. | Per-stage lag metrics. | Open SLO incident, fix queue/source bottleneck. |
| O101 duplicate display | Misleading view; does not prove double charge. | Curated join + operation ledger. | Fix consumer grain and verify payments separately. |
| F-006 definition | Product/contract change request. | Owner-approved expected semantics. | Versioned semantic contract change. |

### 17.3. Avoid Perverse Metric Incentives

Rewarding "tickets closed per day" incentivizes merging wildly unrelated complaints, rushing `CANNOT_REPRODUCE`, or patching dashboards while producers stay broken. Pair time-to-useful-response with evidence quality, **verified source fixes**, consumer recovery, recurrence/reopen rates, and confirmed escaped defects. Report raw counts when sample sizes are small; never tout "100% durable reduction" from one incident dropping to zero.

### 17.4. Give Quiet Consumers Equal Priority

A small domain with regulatory obligations can outweigh a high-traffic internal dashboard. Adjust reporting metrics for access permissions, active usage, language, timezones, and upload barriers. Auth and rate limits stop abuse without shutting out valid reporters or forcing them to paste sensitive records into public chats.

## 18. Java 17+: Structured Feedback Intake

### 18.1. Separate Observation, Expectation, and Evidence

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;

public record DqFeedbackIntake(
    String feedbackId,
    String assetId,
    String tenantId,
    LocalDate businessDate,
    String restrictedBusinessKeyRef,
    String observedSummary,
    String expectedSummary,
    String restrictedEvidenceRef,
    Instant observedAt,
    String reporterContactRef) {

    public DqFeedbackIntake {
        requireNonblank(feedbackId,"feedbackId");
        requireNonblank(assetId,"assetId");
        requireNonblank(tenantId,"tenantId");
        Objects.requireNonNull(businessDate,"businessDate");
        requireNonblank(observedSummary,"observedSummary");
        Objects.requireNonNull(observedAt,"observedAt");
        requireNonblank(reporterContactRef,"reporterContactRef");
        // Expected/evidence may be absent at intake:
        // route to NEEDS_EVIDENCE rather than inventing them.
    }

    private static void requireNonblank(
            String value,String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                name + " is required");
        }
    }
}
~~~

In the order-day use case, `businessDate` is required for granular triage. If a user does not yet know the business period, use a separate intake draft DTO with nullable fields and enrich during triage — **never guess "today"** as the source scope. `restrictedBusinessKeyRef` should be an opaque handle resolved only inside trusted authorization boundaries. Free-text summaries can contain PII and must not go straight into logs or public search indices.

### 18.2. Domain Enums

~~~java
public enum FeedbackState {
    RECEIVED,
    NEEDS_EVIDENCE,
    TRIAGED,
    INVESTIGATING,
    CONFIRMED_DQ,
    EXPECTED_BEHAVIOR,
    NOT_DQ_DEFECT,
    SOURCE_FIX_PLANNED,
    CONSUMER_FIX_PLANNED,
    FIX_IMPLEMENTED,
    VERIFYING,
    RESOLVED_VERIFIED,
    COMMUNICATED,
    MONITORED,
    REOPENED
}

public enum DqDimension {
    COMPLETENESS,
    VALIDITY,
    ACCURACY,
    CONSISTENCY,
    UNIQUENESS,
    TIMELINESS
}

public enum RootCauseLayer {
    SOURCE_PRODUCER,
    INGESTION,
    TRANSFORMATION,
    REFERENCE,
    CONSUMER,
    CONTRACT,
    UNKNOWN
}

public enum MeasurementState {
    COMPLETE,
    PARTIAL_WITH_CONFIRMED_FAIL,
    PENDING,
    MISSING_RESULT,
    CHECK_ERROR
}

public enum RuleOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}
~~~

Illustrative enums represent domain types for learners; production requires persistent schema migrations and approved transitions. Never reuse a generic `CLOSED` literal for both `EXPECTED_BEHAVIOR` and `RESOLVED_VERIFIED`.

### 18.3. Triage by Evidence State Without Auto-Editing Sources

~~~java
import java.util.Objects;

public final class FeedbackRouting {
    private FeedbackRouting() {}

    public enum EvidenceStatus {
        SUFFICIENT,
        INSUFFICIENT,
        DISPUTED
    }

    public record TriageDecision(
            FeedbackState nextState,
            String reasonCode) {
        public TriageDecision {
            Objects.requireNonNull(nextState);
            Objects.requireNonNull(reasonCode);
        }
    }

    public static TriageDecision triage(
            DqFeedbackIntake feedback,
            EvidenceStatus evidence) {
        Objects.requireNonNull(feedback);
        Objects.requireNonNull(evidence);
        return switch (evidence) {
            case SUFFICIENT -> new TriageDecision(
                FeedbackState.TRIAGED,
                "EVIDENCE_READY_FOR_VALIDATION");
            case INSUFFICIENT -> new TriageDecision(
                FeedbackState.NEEDS_EVIDENCE,
                "REQUEST_SECURE_SOURCE_OR_REFERENCE_EVIDENCE");
            case DISPUTED -> new TriageDecision(
                FeedbackState.INVESTIGATING,
                "REQUIRES_DOMAIN_OWNER_RESOLUTION");
        };
    }
}
~~~

`SUFFICIENT` authorizes starting verification, never confirming a data defect automatically. Never implement `if (userSaysWrong) source.update(...)` or let an automated model generate SQL `UPDATE` statements from free-text feedback. Every source fix demands lineage proof, owner sign-off, canarying, and auditing.

### 18.4. Independent Authorization and Error Classification

Receiving `tenantId="A"` in a DTO does not authorize viewing tenant A. Trusted boundaries authenticate callers, verify `tenant + asset + purpose`, validate evidence pointers, enforce redaction and retention, and write audit logs. If a constructor throws `IllegalArgumentException` on missing input fields, that is an **invalid intake request**, not a source DQ FAIL. If an SQL checker times out, record `CHECK_ERROR/UNKNOWN`; confirm data defects only with complete rule, reference, and snapshot evidence.

## 19. Java 17+: Multi-Gate Verified Resolution Decisions

### 19.1. Typed Summary Preserving Unknown Counts

~~~java
import java.util.Objects;

public record DqEvaluationSummary(
    String inputSnapshotId,
    String referenceSnapshotId,
    String policyVersion,
    MeasurementState measurementState,
    RuleOutcome ruleOutcome,
    Long eligibleKeys,
    Long invalidKeys) {

    public DqEvaluationSummary {
        Objects.requireNonNull(inputSnapshotId);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(measurementState);
        Objects.requireNonNull(ruleOutcome);
        if (eligibleKeys != null && eligibleKeys < 0L) {
            throw new IllegalArgumentException(
                "Negative eligible count");
        }
        if (invalidKeys != null && invalidKeys < 0L) {
            throw new IllegalArgumentException(
                "Negative invalid count");
        }
        if (measurementState == MeasurementState.COMPLETE) {
            if (eligibleKeys == null || invalidKeys == null) {
                throw new IllegalArgumentException(
                    "COMPLETE requires measured counts");
            }
            if (invalidKeys > eligibleKeys) {
                throw new IllegalArgumentException(
                    "Invalid count exceeds eligible count");
            }
        }
    }
}
~~~

Nullable `Long` separates SQL `NULL / UNKNOWN` from measured `0`. A checker timing out after 7 of 8 orders must **never** emit `COMPLETE` with `invalidKeys = 0`. Nor does this record alone prove finalized source manifests or full expected rule coverage — orchestration must verify those explicitly.

### 19.2. Gate Blocking Premature Closure

~~~java
import java.util.List;
import java.util.Objects;

public final class VerifiedResolutionGate {
    private VerifiedResolutionGate() {}

    public enum Decision {
        VERIFIED_READY,
        CONFIRMED_BLOCKER,
        INSUFFICIENT_EVIDENCE
    }

    public record RequiredEvidence(
            boolean sourceManifestFinal,
            boolean snapshotsMatchCandidate,
            boolean exactExpectedKeysetMatches,
            boolean allRequiredRuleResultsPresent,
            boolean preventiveControlDeployed,
            boolean impactedConsumersRevalidated,
            List<DqEvaluationSummary> mandatoryResults) {
        public RequiredEvidence {
            Objects.requireNonNull(mandatoryResults);
            mandatoryResults = List.copyOf(mandatoryResults);
        }
    }

    public static Decision decide(RequiredEvidence e) {
        Objects.requireNonNull(e);
        if (e.mandatoryResults().stream().anyMatch(
                r -> r.ruleOutcome() == RuleOutcome.FAIL)) {
            return Decision.CONFIRMED_BLOCKER;
        }
        if (!e.sourceManifestFinal()
                || !e.snapshotsMatchCandidate()
                || !e.exactExpectedKeysetMatches()
                || !e.allRequiredRuleResultsPresent()
                || !e.preventiveControlDeployed()
                || !e.impactedConsumersRevalidated()) {
            return Decision.INSUFFICIENT_EVIDENCE;
        }
        boolean completePass = e.mandatoryResults().stream()
            .allMatch(r ->
                r.measurementState() == MeasurementState.COMPLETE
                && r.ruleOutcome() == RuleOutcome.PASS);
        return completePass
            ? Decision.VERIFIED_READY
            : Decision.INSUFFICIENT_EVIDENCE;
    }
}
~~~

**Limitations:** this helper does not independently verify `mandatoryResults` against expected IDs/versions, duplicates, or empty-list vacuous truth. Callers must reconcile against the exact expected rule registry before setting `allRequiredRuleResultsPresent = true` (since Java `allMatch` returns true on empty lists, enforce non-empty required registries). `NOT_APPLICABLE` requires explicit applicability policy rather than coercing to PASS. `VERIFIED_READY` supports owner sign-off, not automatic production publishing.

### 19.3. Critical FAILs and Missing Checks Cannot Be Averaged Away

99 rules passing plus one critical FAIL equals `CONFIRMED_BLOCKER`. 99 passing plus one missing result equals `INSUFFICIENT_EVIDENCE`, never `99/99 = 100%`. Never construct a default `DqEvaluationSummary` with count 0 when results fail to arrive; `MISSING_RESULT` represents unknown quality.

### 19.4. Never Automate Consequential Actions Directly

Java classifiers and gates support evidence-backed routing, yet must never automatically delete data, lock user accounts, issue charges, rewrite authoritative facts, or email PII. State mutations require owner approvals, authorization scopes, transactional safeguards, and audit trails.

## 20. SQL Ledger for Feedback, RCA, and Remediation Actions

### 20.1. Separate Identities Need Separate Tables/Relations

~~~text
feedback submission (raw observation, permissioned evidence)
  -> incident (canonical issue)
  -> RCA (confirmed cause and owner)
  -> corrective/preventive action (change/rollback)
  -> verification run (source/reference/policy snapshot)
  -> communication/acknowledgment (per reporter rights)
~~~

One incident spans many submissions; one RCA spans many incidents. Separate relations let you prove whether the source was actually repaired or only the ticket got closed. Below is a **PostgreSQL lab schema**, not mandated production DDL.

### 20.2. Versioned Incident and Action Records

~~~sql
CREATE TEMP TABLE dq_incident (
  incident_id TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  source_system TEXT,
  business_date DATE,
  primary_dimension TEXT,
  confirmation_state TEXT NOT NULL,
  root_cause_layer TEXT NOT NULL,
  severity TEXT NOT NULL,
  accountable_owner TEXT NOT NULL,
  source_snapshot_id TEXT,
  reference_snapshot_id TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  last_changed_at TIMESTAMPTZ NOT NULL,
  CHECK (last_changed_at >= created_at)
);

CREATE TEMP TABLE dq_source_action (
  action_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL REFERENCES dq_incident(incident_id),
  action_kind TEXT NOT NULL,
  target_boundary TEXT NOT NULL,
  owner_ref TEXT NOT NULL,
  approved_change_ref TEXT,
  target_policy_version TEXT,
  deployment_state TEXT NOT NULL,
  verification_state TEXT NOT NULL,
  prevention_rule_id TEXT,
  evidence_ref TEXT
);
~~~

Production ledgers typically add many-to-many incident–action links, immutable status transition logs, access controls, and legal retention. Keep customer names, emails, and raw invoice images out of shared dashboard tables (`evidence_ref` points to protected storage). A string in `approved_change_ref` never grants deployment privileges by itself.

### 20.3. Preserve `UNKNOWN` Root Cause Until Proof Arrives

~~~sql
INSERT INTO dq_incident VALUES
 ('INC-1','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','COMPLETENESS',
  'CONFIRMED','UNKNOWN','HIGH','source-steward',
  'S1',NULL,
  TIMESTAMPTZ '2026-12-09 08:20+07',
  TIMESTAMPTZ '2026-12-09 09:00+07'),
 ('INC-2','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','ACCURACY',
  'CONFIRMED','SOURCE_PRODUCER','HIGH','orders-owner',
  'S1','R1',
  TIMESTAMPTZ '2026-12-09 08:22+07',
  TIMESTAMPTZ '2026-12-09 10:00+07'),
 ('INC-3','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','UNIQUENESS',
  'NOT_SOURCE_DQ','CONSUMER','MEDIUM','analytics-owner',
  'S1',NULL,
  TIMESTAMPTZ '2026-12-09 08:25+07',
  TIMESTAMPTZ '2026-12-09 10:30+07');

INSERT INTO dq_source_action VALUES
 ('ACT-21','INC-2','CORRECTIVE','SOURCE_PRODUCER',
  'orders-owner','CHG-22','producer-v13',
  'PLANNED','NOT_VERIFIED',
  'INVOICE_AMOUNT_RECONCILIATION',NULL),
 ('ACT-22','INC-3','CORRECTIVE','CONSUMER_SEMANTIC_MODEL',
  'analytics-owner','CHG-23','report-v5',
  'PLANNED','NOT_VERIFIED',
  'LOGICAL_ORDER_GRAIN_CONTRACT',NULL);
~~~

INC-1's missing source key O108 is confirmed, yet **the earliest wrong boundary remains undetermined**, keeping `root_cause_layer = UNKNOWN`. INC-3 reflects duplicate UI display rather than automatic double-charge/source corruption, targeting the consumer model. Marking `NOT_SOURCE_DQ` must never dismiss reporter impact.

### 20.4. SQL Distinguishing Registered Actions From Verified Actions

~~~sql
SELECT i.incident_id,i.confirmation_state,
       i.root_cause_layer,
       COUNT(a.action_id) AS linked_actions,
       COUNT(*) FILTER (
         WHERE a.verification_state='VERIFIED'
       ) AS verified_actions
FROM dq_incident AS i
LEFT JOIN dq_source_action AS a
  ON a.incident_id=i.incident_id
GROUP BY i.incident_id,i.confirmation_state,
         i.root_cause_layer
ORDER BY i.incident_id;
~~~

Expected: INC-1 has 0 linked actions; INC-2 and INC-3 each have 1 linked action and 0 verified. Remember `COUNT(*)` after a `LEFT JOIN` returns 1 even on unmatched rows — **always use `COUNT(a.action_id)`** to count actual actions. Linking a code ticket never marks an issue fixed.

### 20.5. Pre-Screening Before Owner Sign-Off

~~~sql
SELECT a.action_id,i.incident_id,
       CASE
         WHEN a.deployment_state <> 'DEPLOYED'
           THEN 'PENDING_DEPLOYMENT'
         WHEN a.verification_state <> 'VERIFIED'
           THEN 'PENDING_VERIFICATION'
         WHEN a.approved_change_ref IS NULL
           THEN 'MISSING_CHANGE_APPROVAL'
         ELSE 'READY_FOR_OWNER_REVIEW'
       END AS action_stage
FROM dq_source_action AS a
JOIN dq_incident AS i
  ON i.incident_id=a.incident_id;
~~~

`READY_FOR_OWNER_REVIEW` is still not `RESOLVED_VERIFIED`. Owners must review run/version/evidence provenance, source/reference snapshots, accepted-keyset parity, mandatory checks, downstream impact, and communications. An action can verify clean in source tables while consumer caches remain stale; closure still awaits consumer revalidation.

## 21. Source Validation Must Preserve Completeness Reconciliation

### 21.1. False Success From Counting Only Accepted Invalid Rows

Before fix:

~~~text
submitted distinct operations=1000
accepted into ingestion=1000
invalid PAID amount cases=20
~~~

After fix:

~~~text
submitted distinct operations=1000
accepted into ingestion=980
invalid PAID amount cases in accepted=0
rejected at producer=20
~~~

Monitoring solely "invalid rows observed downstream" shows 0 and looks clean while 20 business operations remain unhandled. Producers must return structured rejection reasons/correction paths, preserve expected source registries, and route quarantine/retries per policy. `0 invalid / 980 accepted` **never** equals full readiness (`1,000 / 1,000`).

### 21.2. Terminal-State Balance Invariant

When the contract enforces exactly one terminal status per logical operation:

\[
\text{submitted IDs} =
\text{accepted IDs}+\text{rejected IDs}+
\text{quarantined IDs}+\text{pending IDs}
\]

given **mutually exclusive sets** over the exact same source snapshot and grain. Across multiple revisions per ID, resolve current terminal states per contract first rather than summing physical retries.

~~~sql
-- PostgreSQL, standalone fixture illustrating state conservation.
WITH current_status(logical_id,status) AS (
  VALUES ('X1','ACCEPTED'),
         ('X2','ACCEPTED'),
         ('X3','REJECTED'),
         ('X4','QUARANTINED'),
         ('X5','PENDING')
)
SELECT COUNT(DISTINCT logical_id) AS submitted_ids,
       COUNT(*) FILTER (
         WHERE status='ACCEPTED'
       ) AS accepted_ids,
       COUNT(*) FILTER (
         WHERE status='REJECTED'
       ) AS rejected_ids,
       COUNT(*) FILTER (
         WHERE status='QUARANTINED'
       ) AS quarantined_ids,
       COUNT(*) FILTER (
         WHERE status='PENDING'
       ) AS pending_ids
FROM current_status;
~~~

Expected: `5 = 2 + 1 + 1 + 1`. Production requires unique current state per business key, valid status enums, source manifest finality, and idempotent replays. Duplicate IDs would make `COUNT(*) FILTER` double-count statuses; this SQL **illustrates the invariant** rather than enforcing uniqueness on its own.

### 21.3. Validate Performance and Side Effects Too

Calling a synchronous remote invoice API for every producer event may curb accuracy errors while breaking latency SLAs or causing timeout outages. Where references finalize later, emit `PENDING_REFERENCE` rather than stalling upstream indefinitely, letting serving gates verify once evidence settles. Track source-to-usable latency, accepted/rejected completeness, external side effects, schema compatibility, and privacy — never trade an accuracy bug for a larger completeness or timeliness outage.

### 21.4. Never Erase Historical On-Time Records

When those 20 rejected operations get fixed and replayed the next day, current completeness may PASS under S2 while original deadlines and consumer impacts remain. Never substitute correction `updated_at` for `event_at` to report "all events arrived on time".

## 22. Communicating Back to Reporters Is an Engineering Step

### 22.1. What Belongs in a Useful Update?

~~~text
feedback and incident reference
status: confirmed / not a DQ defect / investigating / verified
observed cause and consumer-visible explanation
affected asset, business scope and report version
what source/reference/policy version was verified
whether earlier reports/decisions may be impacted
corrected data snapshot and available as-of time
whether historical figures were restated
remaining limitations, pending dependencies
safe self-service verification link within user rights
contact/channel to dispute or reopen
~~~

If earlier financial reports were wrong, downstream consumers need an explicit **restatement notice** specifying impacted snapshots — replying solely to the ticket author is inadequate. Never expose raw invoices or PII to unauthorized recipients; drive updates from impacted consumer inventories governed by role/purpose ACLs.

### 22.2. Even "Root Cause Unknown Yet" Is Actionable

Example for `F-001`:

> We confirmed O108 belongs to expected source snapshot S1 yet has zero raw receipts within the inspected scope. Evidence is not yet sufficient to tell whether the producer never emitted it or a connector dropped it. The reporting window is on HOLD due to the missing expected key. The source team is reconciling outboxes against ingestion offsets. Verification findings, the corrected snapshot, and release status will follow in the incident record.

State clearly what is known vs. unknown, current impact, and next steps — **never** invent a root cause or promise an arbitrary ETA without evidence.

### 22.3. Provide Safe Self-Service Verification Paths

~~~text
data product/report version = sales_daily_v5
verified source snapshot = S2
verified reference snapshot = R1
business period = 2026-12-08
expected result = corrected O102 amount matches invoice
historical affected snapshot = S1
revalidation = approved business report comparison
~~~

Never paste full raw SQL or PII into emails or public tickets. Expose rule outcomes, snapshot freshness, incident links, and metric definitions via role-scoped status pages.

### 22.4. Consumer Acknowledgment Differs From Technical Proof

A reporter saying "dashboard looks fine now" neither executes mandatory source checks nor resolves O106 conflicts. Conversely, if SQL DQ passes while users still see stale caches or broken filters, reopen consumer validation. `verified source readiness`, `consumer-observed recovery`, and `communication acknowledgment` are **three separate states**.

### 22.5. Never Force Reporters to Violate Privacy

An analyst may hold aggregate view permissions without raw invoice access. Data stewards and source owners must fetch proof through trusted channels, attach restricted pointers, and update triage — never demand that reporters paste accounts, emails, or customer PII into public chats to "prove the bug".

## 23. Monitoring Post-Fix Recurrence

### 23.1. Monitor Root Causes, Not Merely Ticket Volumes

| Root cause | Leading indicator | Lagging outcome |
| --- | --- | --- |
| O102 wrong amount mapping | Producer–invoice reconciliation failures. | Confirmed amount mismatches escaping to serving. |
| O108 missing event | Source outbox/offset gaps and manifest anti-joins. | Consumer missing orders past deadline. |
| O106 revision collision | Same ID/revision emitting 2 fingerprints. | Conflict quarantines and double-effect audits. |
| O103 required NULL | Producer validation/rejection counts and coverage. | Missing required PAID amounts in serving. |
| O107 late event | Queue age, oldest pending offset, per-stage lag. | Verified usable deadline breaches. |
| O101 duplicate display | Curated join fanout / business-grain tests. | Consumer duplicate display reports. |

**Principle:** instrument producer boundaries, ingestion, transforms/serving, and escaped defects simultaneously. Zero complaints while source guardrails are down equals **UNKNOWN**, never quality PASS.

### 23.2. Define Recurrence by Causal Signature and Effective Window

Two "wrong revenue" tickets may stem from currency rounding vs. a missing manifest — they are not one recurrence. `same causal signature` needs owner taxonomy and evidence. Post-fix recurrence applies only to source defects **occurring after the fix's verified effective time** within the rolled-out cohort; a user complaining post-deploy about an **old historical row** is not a post-fix recurrence.

~~~sql
-- PostgreSQL: standalone recurrence fixture.
WITH incidents(
  incident_id,root_cause_code,opened_at,case_state
) AS (
  VALUES
    ('I1','PRODUCER_AMOUNT_MAPPING',
     TIMESTAMPTZ '2026-11-01 10:00+07','VERIFIED'),
    ('I2','PRODUCER_AMOUNT_MAPPING',
     TIMESTAMPTZ '2026-12-01 09:00+07','CONFIRMED'),
    ('I3','CURATED_JOIN_FANOUT',
     TIMESTAMPTZ '2026-12-02 09:00+07','CONFIRMED'),
    ('I4','SOURCE_OUTBOX_GAP',
     TIMESTAMPTZ '2026-12-03 09:00+07','CONFIRMED')
)
SELECT root_cause_code,COUNT(*) AS incident_count,
       MIN(opened_at) AS first_seen,
       MAX(opened_at) AS last_seen
FROM incidents
GROUP BY root_cause_code
ORDER BY incident_count DESC,root_cause_code;
~~~

`PRODUCER_AMOUNT_MAPPING` shows 2 incidents, yet that alone cannot prove "the fix failed" if I1 had not shipped before I2 occurred. Check `fix_verified_at`, rolled-out cohorts, source snapshots, and rule versions to verify post-fix recurrence.

### 23.3. Java 17+: Distinguish Defect Occurrence Time From Feedback Time

~~~java
import java.time.Instant;
import java.util.Objects;

public record RecurrenceEvidence(
    String causalSignature,
    Instant fixVerifiedAt,
    Instant newDefectOccurredAt,
    boolean sameSourceScope,
    boolean sourceDefectConfirmed) {

    public RecurrenceEvidence {
        Objects.requireNonNull(causalSignature);
        Objects.requireNonNull(fixVerifiedAt);
        Objects.requireNonNull(newDefectOccurredAt);
    }

    public boolean isConfirmedPostFixRecurrence() {
        return sourceDefectConfirmed
            && sameSourceScope
            && newDefectOccurredAt.isAfter(fixVerifiedAt);
    }
}
~~~

This small predicate requires owner-verified causal signatures and scoped rollout tracking (an event could stem from an unmigrated legacy producer cohort even after global deployment). Never plug `feedback_intake_at` into `newDefectOccurredAt` since users often report historical bugs late.

### 23.4. Alert Storms and Controlled Deduplication

One source outage can fire 20,000 record alerts and hundreds of tickets. Group into canonical incidents/RCAs while retaining **distinct affected keys/reporters, severities, and business scopes**. Throttle duplicate notifications post-acknowledgment without silencing genuinely new critical dimensions sharing the same asset.

### 23.5. Proactive Verification When Reporting Channels Are Weak

When user adoption is low or portals go down, zero tickets never measures escape rates. Schedule independent source-to-reference reconciliations, synthetic golden checks, profiling, drift detection, and domain walkthroughs. Combine **automated baselines + consumer intelligence**, never treating user complaints as the sole sensor.

## 24. Verifying Effectiveness and Change Governance

### 24.1. Valid Experiments Require Comparable Conditions

If defect rates drop from `1.2%` to `0.3%` after week 2's rollout, rule out:

- Rule version or eligibility shifts.
- Cohort mix shifting toward cleaner tenants post-rollout.
- Reference snapshot shifts or missing source finality.
- Volume, seasonality, or business mix swings.
- Missing DQ runs, checker timeouts, or throttled sampling.
- Locked or less-used consumer reporting channels.
- Partial rollout leaving older producer versions emitting errors elsewhere.
- Silent drops replacing quarantines/repairs.

Compare **matched tenant cohorts** across aligned 28-day windows preserving weekdays, rule versions, and source snapshots; use control cohorts for DiD only after validating assumptions. Never intentionally withhold critical fixes from live customers just to run an A/B test; use **shadow/dry-runs** or safe historical replays instead.

### 24.2. Difference-in-Differences Is a Method, Not Automatic Causal Proof

Synthetic illustration:

| Cohort | Before defect rate | After defect rate | Change |
| --- | ---: | ---: | ---: |
| Treated (v13) | 1.2% | 0.3% | −0.9 pp |
| Control (v12) | 1.0% | 0.8% | −0.2 pp |

DiD estimate = `−0.9 − (−0.2) = −0.7 percentage points`. Valid causality still hinges on **parallel trends**, consistent measurement, zero spillovers, matched source mix, and stable policies. If v13 simultaneously changed which events get accepted/rejected, "defect rate among accepted" is incomparable without full source accounting.

### 24.3. Confidence and Sample Size

On a tiny feed going from 2 cases to 0 cases, claiming "100% reduction" is pure noise. Always show raw counts, eligible denominators, uncertainty context, and observation windows. Never use wide confidence intervals as an excuse to ignore confirmed critical financial bugs; confidence bounds guide population-level effectiveness claims.

### 24.4. Change Logs Are First-Class Data

Every change record captures:

~~~text
change_id, parent_incident_id, root_cause_id
source component/version before and after
schema/rule/contract versions and effective date
deployment cohort + rollout window
source/reference snapshot and test evidence
owner approvals, privacy/security review
pre-change baseline metrics and post-change metrics
affected historical scope and correction IDs
rollback instructions and last-known-good
communication and recurrence-monitor references
~~~

If a rule shifts `PAID` from non-negative to strictly positive, amounts of 0 pass before and fail after — **never** call that delta sudden producer degradation without checking rule versions.

### 24.5. When Is a Source Improvement Actually Done?

**Four independent pillars of evidence:**

1. **Fix mechanism:** code/contract change matches causal root cause, passed review, deployed to protected cohorts.
2. **Data repair:** affected historical and current keys hold authoritative corrections or documented quarantine/exceptions.
3. **Quality verification:** mandatory DQ rules executed fully, exact expected keysets match, zero unaddressed conflicts, timeliness/privacy controls clear.
4. **Consumer outcome:** downstream reports/APIs restored, affected users notified, recurrence monitors active, rollback ready.

One pillar can sit PENDING while another finishes; track them separately instead of lumping into "done".

## 25. Operational Runbook for Anomalous Consumer Feedback

### 25.1. Ten Role-Bound Execution Steps

1. **Log:** ingest feedback, verify permissions/scope, generate feedback/observation IDs.
2. **Acknowledge:** reply with safe incident ref and preliminary impact triage.
3. **Classify:** separate observation, expectation, source/reference snapshots, and rule dimension.
4. **Contain:** for potential critical harm, enforce HOLD / last-known-good / warning banners as policy dictates.
5. **Reproduce:** inspect report filters/version, cache state, and expected source keys via scoped SQL.
6. **Locate:** walk versioned lineage to the earliest mismatched boundary.
7. **Confirm:** domain owner certifies truth and causal evidence; keep `UNKNOWN` until proven.
8. **Correct / prevent:** execute RCA-targeted source or consumer actions with approvals and regression tests.
9. **Verify / communicate:** re-evaluate affected scopes, exact keysets, mandatory DQ rules, and original SLAs; notify impacted users.
10. **Learn:** compare pre/post metrics, track recurrence/reopens, harden contracts and monitoring.

**If any mandatory SQL/Java checker fails or misses execution, never default to PASS.** Where user feedback contradicts approved policy, explain definitions, restatement rules, and contract-change options — never tamper with source data just to "match expectations".

### 25.2. Ticket Reopen Conditions

Reopen whenever the same causal signature recurs post-rollout, affected business keys stay uncorrected, source/consumer snapshots drift, regressions drop rows, consumers observe stale/wrong outputs again, or mandatory verifications invalidate. Unrelated new root causes open linked new incidents rather than rewriting old incident history.

### 25.3. Separate Ticket Response SLAs From Business Readiness SLAs

| SLI / SLO | Start | End |
| --- | --- | --- |
| First-response | Feedback received | Helpful acknowledgment sent to reporter. |
| Triage | Feedback received | Category, scope, and owner assigned. |
| Containment | Confirmed / credible detection | Consumer exposure mitigated. |
| Source fix | RCA confirmed | Approved source mechanism deployed. |
| Verified resolution | Feedback received | Data backfilled + mandatory DQ + owner verified. |
| Business readiness | Original contractual deadline baseline | Verified usable snapshot available. |

Answering tickets in 10 minutes while usable data arrives 6 hours late gives strong **first-response SLA** yet broken **data timeliness** — always report both independently.

### 25.4. Incident Severity and "Missing Source" on Critical Products

When a required source scope lacks a manifest, zero observed rows can mean "feed not delivered yet", "source certified expected = 0", or "checker never ran" — three completely different realities. Near legal/financial cutoffs, escalating owners must never treat `PENDING` as `PASS`. Issue explicit next actions, source-evidence requests, and stakeholder advisories.

### 25.5. Encode Lessons Back Into Source Contracts

After `F-002`, do not stop at `amount >= 0` — the old rule already existed and missed `900` vs. `990`. Encode **invoice reconciliation matched on currency and effective reference** where full evidence exists. After `F-003`, document **raw receipts vs. logical order grain** explicitly in contracts and BI semantic layers so physical receipts never masquerade as revenue.

## 26. Sixty Boundary Tests for the Feedback Improvement Loop

Every test defines `test_case_id`, fixture/scope, expected incident/feedback states, actual result, evidence source, mandatory rule count, and `executed = true/false`. **Not every test fits in one SQL SELECT**: combine API/Java unit tests, SQL integration tests, canary/contract tests, authorization checks, and user acceptance testing. All lab datasets are synthetic.

### 26.1. Group A — Intake, Scope, and Evidence (T01–T15)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T01** | User reports wrong amount on O102 with independent invoice R1. | Valid intake; verify reference/snapshot before `CONFIRMED`. |
| **T02** | User submits only "data wrong" with no asset/date. | `NEEDS_EVIDENCE`; never fabricate source fields. |
| **T03** | Reporter lacks raw-ID permissions and sees aggregates only. | Accept intake; steward gathers proof via restricted channel. |
| **T04** | Public feedback includes screenshot with PII. | Privacy block/quarantine; route via secure evidence store. |
| **T05** | Authenticated tenant B user queries tenant A scope. | Deny lookup; leak zero existence hints. |
| **T06** | Reporter retries identical idempotency key and payload twice. | One canonical submission; keep retry audit. |
| **T07** | Matching idempotency key arrives with different payload. | Raise conflict/review; never overwrite first submission. |
| **T08** | Single feedback reports missing O108 and wrong O102. | Create two linked observations under one submission. |
| **T09** | 70 reporters report the same incident. | Deduplicate to one incident while tracking 70 impacted refs per privacy. |
| **T10** | Two tickets share text yet have distinct source root causes. | Never auto-merge blindly on text similarity. |
| **T11** | Zero feedback from a low-user region. | Mark user-report coverage UNKNOWN; trigger proactive sampling. |
| **T12** | Reported `observed_at` lacks timezone. | Require offset/zone policy before SLA math. |
| **T13** | User cites snapshot S0 while owner holds only S2. | `PENDING_SOURCE_VERSION`; never compare mismatched as-ofs. |
| **T14** | Source key contains PII forbidden in shared logs. | Opaque handle, redaction, ACL enforcement. |
| **T15** | Reporter requests ORDERED metric instead of PAID. | Definition request, not automatic source DQ FAIL. |

### 26.2. Group B — Reproduction, Lineage, and Root Cause (T16–T30)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T16** | Manifest A/S1 expects 8; raw observes 7. | Missing O108; completeness FAIL once final. |
| **T17** | Source B PENDING, 0 observed. | `PENDING / UNKNOWN`, never PASS. |
| **T18** | Required Source C lacks manifest and raw rows. | `MISSING_MANIFEST / MISSING_RESULT`; never invisible. |
| **T19** | Final manifest COMPLETE with `expected = 0`, `actual = 0`. | Verified empty scope; `0/0` rate N/A. |
| **T20** | O101 receives two identical receipts. | Exact retry; do not infer double charge. |
| **T21** | O106 same revision carries conflicting fingerprints. | Conflict/quarantine; never last-writer-wins. |
| **T22** | O105 r1=700, r2=750 under approved monotonic revisions. | Current candidate 750; retain r1 history. |
| **T23** | O102 amount 900 vs. authoritative 990. | Accuracy FAIL despite non-negative validity PASS. |
| **T24** | O103 PAID amount NULL. | Required completeness FAIL; never `COALESCE` to 0. |
| **T25** | O104 PAID amount -20. | Validity FAIL per domain policy. |
| **T26** | O107 ingested next day past 08:00 deadline. | Late by 5,400s (ingest); historical SLA FAIL. |
| **T27** | Dashboard joins raw O101 receipts. | Consumer grain bug; do not break valid retries. |
| **T28** | Source r1 corrected after consumer viewed earlier report. | Snapshot/as-of delta, not automatic corruption. |
| **T29** | Invoice reference R2 changed while source pinned to S1. | Explicit as-of alignment review; avoid false mismatches. |
| **T30** | v13 deployed same day as bug, yet synthetic repro fails. | RCA stays `SUSPECTED`, never `CONFIRMED` by correlation. |

### 26.3. Group C — Corrective Actions, Replay, and Source Controls (T31–T45)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T31** | Producer rejects 20/1,000; downstream accepted shows 0 invalid. | Full source balance and completeness checked; no fake PASS. |
| **T32** | Producer silently drops invalid events. | Missing source keys caught; prevention FAIL. |
| **T33** | Mapping fixed in v13 while historical O102/S1 stays 900. | Backfill/correction required; S1 stays FAIL. |
| **T34** | Corrected O102/S2 = 990. | Current accuracy PASSes vs. R1 if as-of matches; S1 stays historical FAIL. |
| **T35** | Correction retried with same ID/revision/fingerprint. | Idempotent no-op; zero duplicate side effects. |
| **T36** | Retry hits same revision with altered payload. | Conflict; never overwrite or `DO NOTHING` quietly. |
| **T37** | Concurrent producer v12/v13 emit different payloads on same ID/r1. | Flag revision-fencing / rollout breach. |
| **T38** | Late correction hits period closed 72h earlier. | Versioned historical re-evaluation/exception; keep original deadline. |
| **T39** | Source fix cuts bad rows while breaching usable latency. | Flag timeliness/perf regression; not all-green. |
| **T40** | Backfill repairs current tables while dashboard caches S1. | Consumer recovery verification still pending. |
| **T41** | Canary succeeds on tenant A before reaching tenant B. | Canary PASS never certifies global rollout. |
| **T42** | Action planned yet undeployed. | `PENDING_DEPLOYMENT`, never `RESOLVED_VERIFIED`. |
| **T43** | Fix deployed yet mandatory DQ checks never ran. | `PENDING_VERIFICATION / HOLD`. |
| **T44** | Fix verified yet consumer still views stale report. | Trigger consumer revalidation/reopen; block end-to-end close. |
| **T45** | Source change rolled back after external side effects fired. | Require compensating/reconciliation plan; DB rollback insufficient. |

### 26.4. Group D — Metrics, Governance, and Resilience (T46–T60)

| Test | Scenario | Expected |
| --- | --- | --- |
| **T46** | Tickets jump 20→100 after reporting adoption drive. | Do not claim DQ degraded from ticket count alone. |
| **T47** | Ticket count drops to 0 during portal outage. | Reporting coverage UNKNOWN; rely on independent DQ checks. |
| **T48** | 10 physical receipts vs. 8 expected logical orders. | Never compute 125% completeness. |
| **T49** | 7 raw IDs, 8 expected, 6 nonconflicted candidates. | Raw 87.5%; candidate 75%; track usable separately. |
| **T50** | One order violates 3 rules. | Distinct defective entities = 1; never triple-count. |
| **T51** | 6 mandatory: 3 COMPLETE, 1 PENDING, 2 MISSING. | Verified coverage 50%; hold release. |
| **T52** | SQL accuracy checker times out. | `CHECK_ERROR / UNKNOWN`, never 0 invalid. |
| **T53** | Java nullable `Long` metric absent. | UNKNOWN differs from 0; no default pass. |
| **T54** | Ticket filed post-fix regarding a pre-fix defect. | Historical report, not post-fix recurrence. |
| **T55** | Defect rate falls because low-quality tenants were filtered out. | Catch mix/coverage bias. |
| **T56** | Producer fix verified on accepted IDs while dropped IDs vanish. | Source accounting invariant FAIL. |
| **T57** | High weighted score alongside one critical O106 conflict. | Hard gate BLOCK; weighted scores cannot override. |
| **T58** | Rule change alters pre/post denominator. | Comparability FAIL until rebaselined. |
| **T59** | Test runner executes zero mandatory checks and reports "0 defects". | Missing executions FAIL; zero vacuous PASS. |
| **T60** | Attempt closing incident pre-notice and pre-owner review. | Closure gate FAIL; keep pending state. |

### 26.5. Five Combined Mutation Drills

**Drill A — Consumer ticket on valid source behavior**

~~~text
input: O101 raw has two identical retries
mutation: dashboard does SUM(amount) over receipts
expected: RCA consumer-grain issue
  no source "reject retry" fix
  corrected curated view + business operation check
~~~

**Drill B — Source drop masked by absence of observed rows**

~~~text
input: source manifest expected O108
mutation: producer silently drops O108 after validation
expected: exact expected-minus-actual finds O108
  source manifest and operational gates fail
~~~

**Drill C — Data fixed yet historical SLA overwritten**

~~~text
input: O102 wrong at original deadline, corrected in S2
mutation: report overwrites S1 PASS and on_time flag
expected: historical accuracy/timeliness preserved;
  current S2 evaluation separate
~~~

**Drill D — Missing mandatory checker**

~~~text
input: required rule instances=6
mutation: only 3 COMPLETE + 1 PENDING, two omitted
expected: completed coverage=50%, two MISSING_RESULT
  release not READY
~~~

**Drill E — Ticket KPI turned into Goodhart target**

~~~text
input: 100 tickets, 15 confirmed source defects
mutation: close 80 tickets without verifying source actions
expected: tickets_closed rises but verified source fix not
  recurrence and consumer recovery indicators unchanged
~~~

Never run mutations or chaos drills in production. Confirm every test actually **executed** — skipping due to missing permissions or snapshots is never a PASS. Even on synthetic non-PII fixtures, verify ACLs and retention before using shared feedback/incident tools.

## 27. Practical Exercises

### Exercise A — Triaging Feedback With Evidence

Users submit:

~~~text
report1: "Order O102 shows 900, signed invoice says 990"
report2: "Revenue looks weird today"
report3: "O101 appears twice"
report4: "I need ORDERED, dashboard filters PAID"
~~~

**Tasks:**

1. Which minimum intake fields verify report1?
2. Which state suits report2 given missing scope/as-of?
3. Does report3 confirm a double charge? Why or why not?
4. Is report4 a source DQ defect or a semantic requirement?
5. When can report1 be confirmed as `accuracy FAIL`?
6. Reporter cannot share invoices in public tickets: how do you gather evidence?
7. Report1 arrives five times via HTTP retries: which identity deduplicates it?
8. Distinguish feedback status, confirmation, root-cause layer, and source corrective action.

### Exercise B — SQL Expected Population and Silent Sources

~~~text
A expected order IDs = O101..O108 = 8
A observed raw distinct IDs = O101..O107 = 7
A physical receipts = 10
A current nonconflicted candidates = 6
B required manifest PENDING, raw 0
C required manifest absent, raw 0
~~~

**Tasks:**

1. Compute A's raw keyset coverage and current candidate coverage.
2. Why is `10/8` not completeness percentage?
3. Write `source-minus-actual` and `actual-minus-source` SQL over full business keys.
4. Which key is A missing?
5. Can B or C report `0 rows complete`?
6. If A legitimately had `expected = 0` under a `COMPLETE` manifest, what should `0/0` be?
7. Why does `GROUP BY` over raw receipts drop B and C?
8. While source manifest S1 is non-final, what measurement state applies to O108?

### Exercise C — RCA and Selecting the Right Control Boundary

~~~text
O101 identical physical receipts=2, display rows=2
O102 producer raw=900, invoice R1=990
O105 revisions r1=700, r2=750, reference R1=750
O106 same revision r1 payloads 350 and 351
O107 ingested 09:30, original deadline next day 08:00
~~~

**Tasks:**

1. Is O101 necessarily a producer bug?
2. What evidence proves O102 originated in the producer?
3. Is O105 a duplicate business order?
4. Should O106 be quarantined or resolved by last-writer-wins?
5. By how many seconds did O107 miss its deadline?
6. Propose two preventive controls and one detective control for O102.
7. Distinguish `SUSPECTED` vs. `CONFIRMED` RCA if `v13` deployed that day.
8. If the dashboard read cache S0 instead of serving S1, which boundary needs fixing?

### Exercise D — Source Fixes Without Silent Data Loss

~~~text
before: submitted=1000, accepted=1000, invalid=20
after:  submitted=1000, accepted=980,
        rejected=20, invalid among accepted=0
~~~

**Tasks:**

1. Why is "DQ defect rate dropped to 0" insufficient?
2. Write the terminal-state balance invariant.
3. What happens if upstream never receives notice of the 20 rejections?
4. How must source fixes treat rejected/quarantined events?
5. Contrast guardrail detection success with business completeness.
6. Does backfilling those 20 operations the next day change historical on-time status?
7. What risk arises from patching with `COALESCE(NULL, 0)` in the producer?
8. Propose four hard gates for release.

### Exercise E — Java Feedback Routing and Quality Gates

~~~text
feedback F-002:
  expected behavior present, invoice pointer restricted
source manifest A final, source candidate S2
6 mandatory rule instances
3 COMPLETE results, 1 PENDING, 2 MISSING_RESULT
1 of 3 COMPLETE outcomes = FAIL
~~~

**Tasks:**

1. What does `FeedbackRouting.triage` return when evidence is insufficient?
2. When evidence is sufficient, may code automatically edit source records?
3. Why does `DqEvaluationSummary` use nullable `Long`?
4. How does `VerifiedResolutionGate` decide given one confirmed FAIL?
5. With zero FAILs yet remaining PENDING/MISSING_RESULT, which decision returns?
6. Why is `Stream.allMatch` dangerous on an empty list?
7. Name at least six fields of a versioned evaluation ledger.
8. How do you block cross-tenant feedback lookups?

### Exercise F — Pre/Post Metrics and Recurrence

~~~text
Before 28 days: 100000 eligible IDs, 1200 defective
After 28 days:  120000 eligible IDs, 360 defective
Control cohort before 1.0%, after 0.8%
Treated cohort before 1.2%, after 0.3%
Tickets before=20, after=100
Reporting adoption rose after new feedback button
~~~

**Tasks:**

1. Compute raw pre/post source defect rates.
2. Compute absolute percentage-point drop and relative reduction.
3. What is the difference-in-differences estimate?
4. Why does a 5× jump in tickets not prove source degradation?
5. List at least four confounders to check.
6. Is a defect reported post-fix whose `event_at` preceded the fix a recurrence?
7. What fails if post-period metrics omit rejected source operations?
8. Propose three leading indicators and three lagging outcomes.

### Exercise G — Operating End-to-End DATA_QUALITY Improvement

~~~text
100 required tenant/source/day scopes
96 authoritative source manifests final
2000 expected mandatory DQ evaluations
1920 COMPLETE, 50 CHECK_ERROR, 30 MISSING_RESULT
400 feedback submissions, 250 deduplicated incidents
40 confirmed source defects
20 confirmed consumer/definition issues
15 source actions deployed, 9 verified
user reporting coverage estimated 60%
~~~

**Tasks:**

1. Compute source manifest coverage and mandatory check coverage.
2. Compute action verification coverage over deployed actions.
3. Can we equate 400 tickets to 400 source defects?
4. Do 40 confirmed source defects give the source defect rate? What is missing?
5. May the data product be declared overall `READY`?
6. Propose prioritization and owner accountability for a critical incident.
7. Define at least 5 metrics for a feedback-to-source improvement dashboard.
8. Outline a runbook for missing/inaccurate source fixes and backfills.
9. How do you reduce reporting bias under 60% reporting coverage?
10. Draft an honest executive summary without conflating deployed actions with verified fixes.

## 28. Solutions and Practical Reasoning

### Answers A — Triaging Feedback

1. For `report1`, capture asset/report version, business period/timezone, tenant/source scope, `order_id` or restricted handle, observed `900`, expected `990`, invoice R1 / effective as-of, `observed_at`, business impact, reporter role, and `evidence_ref`. Never require reporters to query raw SQL without permission.
2. `report2` lacks scope/date/filters/snapshot, so assign `NEEDS_EVIDENCE` (or `TRIAGED/INVESTIGATING` with missing evidence flagged if severe anomaly suspected — never assert source defect prematurely).
3. No. Two identical `O101` raw receipts indicate an exact retry; inspect logical current-order grain, dashboard joins, and the **independent payment operation ledger** to test for double charging.
4. `ORDERED` vs. `PAID` is typically a semantic definition / feature request, not a producer data defect unless the committed contract guaranteed `ORDERED` — in which case it is a consumer contract breach requiring owner review.
5. Once invoice snapshot `R1` is certified authoritative for exact business key, currency, and as-of, and raw/candidate `S1` holds `900` unchanged by transforms, `ACCURACY_FAIL` is confirmed. Pinning the exact producer boundary still needs trace proof.
6. Attach restricted evidence pointers or let an authorized data steward retrieve invoices securely, redacting screenshots under retention rules — never paste invoices/PII into public chats.
7. Deduplicate HTTP retries using tenant/caller-scoped idempotency keys plus canonical payload hash/version, returning the canonical `feedback_id`. Never merge independent user tickets purely by text similarity.
8. `feedback_status` tracks workflow (`TRIAGED`); `confirmation` tracks truth (`CONFIRMED/UNKNOWN/NOT_DQ`); `root_cause_layer` locates origin (`SOURCE/CONSUMER/...`); `corrective_action` tracks deployed and verified code/contract changes.

### Answers B — Source Keysets and Expected Scopes

1. Raw A coverage = `7/8 = 87.5%`; current nonconflicted candidates = `6/8 = 75%`. `75%` is still not usable coverage because O102/O103/O104 remain defective.
2. `10` counts physical receipts while `8` counts expected logical orders — mismatched grains. Valid retries and revisions push physical rows above business IDs.
3. Illustrative SQL:

   ~~~sql
   WITH expected AS (
     SELECT tenant_id,source_system,business_date,order_id
     FROM dq_expected_order
     WHERE tenant_id='A'
       AND source_system='ORDERS'
       AND business_date=DATE '2026-12-08'
   ),
   actual AS (
     SELECT DISTINCT tenant_id,source_system,business_date,order_id
     FROM dq_order_receipt
     WHERE tenant_id='A'
       AND source_system='ORDERS'
       AND business_date=DATE '2026-12-08'
       AND order_id IS NOT NULL
   ),
   missing AS (
     SELECT * FROM expected EXCEPT SELECT * FROM actual
   ),
   extra AS (
     SELECT * FROM actual EXCEPT SELECT * FROM expected
   )
   SELECT 'MISSING' AS finding,order_id FROM missing
   UNION ALL
   SELECT 'EXTRA',order_id FROM extra;
   ~~~

   Production requires pinning source/reference snapshots, checking null business keys separately, and checking multiplicity beyond set semantics.
4. **`MISSING O108`** once manifest `S1` is `COMPLETE` and expected registry is verified.
5. No. B is `PENDING` and C is `MISSING_MANIFEST`; zero observed rows never proves zero expected rows.
6. Given an authoritative `COMPLETE` manifest with `expected = 0`, `0/0` is undefined / `N/A`; policy may PASS empty-scope presence explicitly without dividing to a fake `100%`.
7. `FROM raw GROUP BY source` generates rows only for sources present in raw receipts, silencing absent B and C completely. Always start from `required_scope LEFT JOIN manifest/observed`.
8. While source `S1` stays non-final, O108 holds `PENDING / UNKNOWN` or `PENDING_SOURCE_FINALITY`; do not confirm missing until watermarks/manifests finalize.

### Answers C — RCA and Boundaries

1. No. Raw `O101` reflects identical exact retries allowed by delivery contracts while the consumer model appears to query physical receipts.
2. Trace serving → transform → raw → producer event → authoritative invoice under matching full keys, reference R1, currency, effective dates, and source snapshots. Confirming producer RCA demands reproducing the mapping bug or inspecting signed producer payloads/code paths.
3. No, when source contracts permit monotonic revisions where `r2` supersedes `r1`. Store revisions and as-of views rather than counting them as two orders.
4. O106's conflicting `r1` fingerprints require **`CONFLICT / QUARANTINE`**, letting the source owner issue an authorized resolution rather than "last receipt wins".
5. O107 ingested 09:30 vs. 08:00+07 next-day deadline → **`90 minutes = 5,400 seconds`** late (`ingest-after-deadline`); verified usable time can lag even further.
6. Preventive: fix producer pricing-component mapping plus atomic invoice-reconciliation contract tests; detective: pre-serving independent invoice accuracy join by order/currency/as-of with alerting.
7. Same-day deploy is a `SUSPECTED` correlation only. `CONFIRMED` demands reproduction, code/config diffs, unchanged inputs, and independent truth checks rather than blaming a deploy solely by timestamp.
8. Consumer cache / report serving boundary: fix cache invalidation and snapshot pointers rather than touching a healthy producer.

### Answers D — Source Validation and Completeness

1. `0 invalid / 980 accepted` dropped the 20 rejections out of the denominator. Source contracts must account for all 1,000 submitted keys and rejection paths; never treat accepted-only zero errors as complete readiness.
2. Across mutually exclusive terminal states over one snapshot: `submitted = accepted + rejected + quarantined + pending`. For example `1000 = 980 + 20 + 0 + 0`, though rejected items remain non-usable.
3. Silent upstream ignorance loses operations invisibly, breaking financial reconciliation, customers, and business SLAs. Emit durable rejection reasons, quarantine records, and caller responses.
4. Persist finding, identity, reason, and snapshot; notify caller/source owner; enforce idempotent correction/retry workflows and replay approvals without deleting raw audit logs.
5. Guardrail success measures stopping bad inputs at boundaries; business completeness measures accounting for and making usable all expected operations. Track both jointly.
6. No. Next-day replays make current completeness/validity PASS while preserving historical `on_time_at_deadline = FAIL`.
7. `COALESCE(NULL, 0)` turns missing required values into valid-looking zero amounts, masking defects and risking monetary misstatement without truth authority.
8. Example four hard gates: finalized expected source manifest and keyset parity, all mandatory rules `COMPLETE`, zero unapproved critical FAILs/conflicts, matched source/reference/policy snapshots plus historical SLA retention — alongside privacy/auth sign-offs.

### Answers E — Java Routing and Closure Gates

1. `EvidenceStatus.INSUFFICIENT` returns `NEEDS_EVIDENCE` with reason `REQUEST_SECURE_SOURCE_OR_REFERENCE_EVIDENCE`, never `CONFIRMED_DQ`.
2. No. Sufficient evidence merely authorizes verification/investigation. Source changes require confirmed RCA, permissions, owner sign-off, rollout/rollback plans, and downstream checks.
3. Nullable `Long` preserves `UNKNOWN` when SQL checks time out or references stay pending, unlike primitive `long = 0` which blurs missing checks with zero defects.
4. Given any mandatory `RuleOutcome.FAIL`, the gate returns `CONFIRMED_BLOCKER`; weighted scores cannot override critical defects, and execution/partial errors must stay explicitly tracked.
5. With zero FAILs yet lingering `PENDING`/`MISSING_RESULT`, return `INSUFFICIENT_EVIDENCE` and HOLD — never `VERIFIED_READY`.
6. `Stream.allMatch` returns `true` vacuously on empty lists. Reconcile non-empty required registries across expected rule IDs, versions, tenants, and deduplication before setting `allRequiredRuleResultsPresent`.
7. At least: tenant/source/business period, `inputSnapshotId`, `referenceSnapshotId`, `policy/ruleVersion`, `eligibleCount`, `invalidCount`, `measurementState`, `outcome`, check-run ID, `checkedAt`, and `evidenceRef`. Never treat actual result count as expected count.
8. Authenticate callers, authorize `tenant + asset + purpose` independently of DTO fields, use opaque handles, query-scope filters, RLS / least privilege, auditing, redaction, and non-leaking denial responses.

### Answers F — Pre/Post Metrics, DiD, and Recurrence

1. Before: `1,200 / 100,000 = 1.2%`; after: `360 / 120,000 = 0.3%`.
2. Absolute drop: `−0.9 percentage points`; relative drop: `(1.2 − 0.3) / 1.2 = 75%`.
3. Treated delta `−0.9pp`; control delta `−0.2pp`; DiD = `−0.7pp` — an assumption-bound estimate, not automatic causal proof.
4. Launching a prominent feedback button lifts adoption and ticket counts even while real source defects shrink; ticket counts confound quality with reporting behavior.
5. Confounders: rule version/denominator shifts, tenant/source mix, seasonality, promos, reporting coverage, checker execution coverage, reference finality, partial rollout cohorts, dropped rejections.
6. Not automatically. Reporting post-fix on a source event created pre-fix is a **late report of a historical defect**; confirmed post-fix recurrence requires `occurred_at` inside rolled-out effective cohorts plus matching causal proof.
7. Measuring strictly over accepted IDs drops rejected submissions from numerator and denominator, fabricating an improved defect rate while harming completeness. Track submitted/accepted/rejected/quarantined/pending balance.
8. Leading: producer validation failures by cause, outbox/manifest gaps, same-revision conflicts, queue lag. Lagging: confirmed consumer-escaped defective IDs/eligible IDs, historical SLA breaches, post-fix recurrence/reopens, consumer recovery rate.

### Answers G — Governance and Product-Level Decision

1. Source manifest coverage = `96/100 = 96%`; mandatory rule completion = `1,920/2,000 = 96%` (4 missing source scopes, 50 checker errors, 30 missing mandatory checks).
2. Deployed-action verification = `9/15 = 60%`; 6 deployed actions remain unverified without overdue/risk breakdown yet.
3. No. `400` counts submissions mapped to `250` canonical incidents (`40` confirmed source defects, `20` consumer/definition issues); single incidents span multiple keys and submissions.
4. No. Source defect rates require distinct eligible source keys, distinct confirmed affected keys over identical scopes/snapshots, detection/exposure coverage, and rule versions — `40` incident tickets yield no percentage.
5. No. 96% source manifests, 96% mandatory checks, 50 `CHECK_ERROR`, 30 `MISSING_RESULT`, and unverified fixes force **`HOLD / UNKNOWN`**, not `READY`.
6. Follow severity/risk policies with an incident commander, accountable domain owner, steward triage, source engineer RCA/fix, DQ verifier, and privacy lead — escalate and contain immediately, releasing only on owner sign-off.
7. Metrics: source manifest coverage, mandatory rule completion, confirmed bad IDs per eligible source keys, time to confirmed RCA, verified source fix rate, consumer recovery, post-fix recurrence, source-to-usable lag, evidence completeness, reporting adoption coverage.
8. Runbook: intake feedback → pin scope/`S1`/`R1` → reproduce missing/accuracy deltas → trace producer/connector/transform → contain serving → confirm RCA → deploy versioned source fix → backfill/replay affected keys → verify 6-dim DQ + exact keysets → owner sign-off → notify consumers → track recurrence.
9. Lower friction via in-product low-friction channels (with privacy guards), proactive steward interviews, accessible UX/localization, stratified audits across low-voice tenants, and automated source/reference checks benchmarked against active usage — never treat silence across the uninstrumented 40% as zero defects.
10. Illustrative executive summary:

    > We received 400 feedback submissions consolidated into 250 incidents, confirming 40 source defects and 20 consumer/definition discrepancies. Only 96 of 100 required source manifests are final (96%) and 1,920 of 2,000 mandatory evaluations are complete (96%), leaving 50 checker errors and 30 missing results. Of 15 deployed actions, 9 carry verified evidence (60%). Because mandatory checks and required scopes remain incomplete, this data product is not READY and stays on HOLD per policy. Next actions complete missing source/check coverage, quantify impacted business IDs, verify the remaining 6 fixes, remediate confirmed root causes at owner boundaries, reprocess impacted snapshots, confirm user recovery, and expand reporting coverage beyond the current estimated 60%.

True progress means **verified remediation**, never closing tickets quickly. Only complete evidence paired with source and consumer verification closes the loop.

## 29. Checklists for Closing the Feedback-to-Source Loop

### 29.1. Intake and Classification

- [ ] Accessible feedback channel with role permissions and acknowledgments.
- [ ] Captures `feedback_id`, asset, observed/expected behavior, business scope/time, and impact.
- [ ] Reporters never forced to expose raw PII/invoices; restricted evidence pointers used.
- [ ] Submission, observation, incident, RCA, and action IDs kept strictly distinct.
- [ ] Idempotent HTTP retries create zero phantom incidents; payload conflicts flagged.
- [ ] Deduplication preserves reporter/impact counts without merging unrelated root causes.
- [ ] Under-evidenced intakes route to `NEEDS_EVIDENCE`, never dismissed as "no bug".
- [ ] Feedback workflow state separated from DQ confirmation and primary dimension.
- [ ] User expectations checked against versioned contracts rather than assumed truth.
- [ ] Source defects vs. consumer/definition mismatches routed to the right boundaries.

### 29.2. Profiling, SQL, and RCA

- [ ] Required-scope/source registries sit independently from raw observed rows.
- [ ] Authoritative manifests, finality, and input/reference/policy snapshots pinned.
- [ ] Business ID grain distinguished cleanly from physical receipts, revisions, and fingerprints.
- [ ] SQL checks both `expected - observed` and `observed - expected` over full business keys.
- [ ] Null business IDs never masked inside `COUNT(DISTINCT ...)`.
- [ ] Conflicting same-revision payloads held; exact retries never counted as double operations.
- [ ] Accuracy verified against independent truth sources sharing currency, effective dates, and snapshots.
- [ ] All six dimensions preserve separate rules and eligible denominators.
- [ ] Timezones, event time, ingest time, usable time, and original deadlines tracked distinctly.
- [ ] Pending/missing-manifest sources (`B`, `C`) never disappear invisibly from reports.
- [ ] RCA traces versioned lineage to the earliest failing boundary with causal tests.
- [ ] Root cause stays `UNKNOWN/SUSPECTED` until proof completes, with owner review logged.
- [ ] Domain owners confirm authoritative truth and revision semantics.
- [ ] Observability/gating contributors fixed alongside producer bugs.

### 29.3. Source Corrective and Preventive Controls

- [ ] Containment logs impacted consumers plus last-known-good / HOLD rules.
- [ ] Corrective actions target exact RCA-proven boundaries (producer, ingest, transform, or consumer).
- [ ] Producer validation never silently drops required business operations.
- [ ] Terminal state invariant reconciles `submitted = accepted + rejected + quarantined + pending`.
- [ ] Revision ordering, unique operation keys, and idempotent replay governed by contract.
- [ ] Outbox/offset/manifest gap detectors covered by regression suites.
- [ ] New schemas, rules, and contracts carry effective dates, compatibility rules, and rollbacks.
- [ ] Source fixes clear owner/security sign-offs, code reviews, canaries, and golden suites.
- [ ] Historical affected keys carry explicit correction, replay, and reconciliation plans.
- [ ] External side effects tracked via ledgers and compensating actions rather than DB rollbacks alone.
- [ ] Original deadlines and historical DQ FAILs remain preserved post-backfill.
- [ ] Pre-serving DQ gates and upstream preventive controls deployed together.

### 29.4. Verification, Monitoring, and Communication

- [ ] Mandatory rule inventories reconcile expected vs. executed checks, not just logged rows.
- [ ] `CHECK_ERROR`, `MISSING_RESULT`, and `PENDING` never converted into zero or PASS.
- [ ] Critical findings BLOCK regardless of weighted composite scores.
- [ ] Exact keysets, rule outcomes, reference snapshots, and privacy rules verified.
- [ ] Consumer-visible reports verified post-fix on exact snapshot/version pointers.
- [ ] Reporters and affected users notified of causes, corrected snapshots, limitations, and reopen paths.
- [ ] `RESOLVED_VERIFIED` backed by evidence; `CLOSED` tickets alone stay insufficient.
- [ ] Recurrence monitors key on causal signatures and rollout cohorts, not raw ticket titles.
- [ ] Reporting coverage, adoption, and selection bias reported alongside defect rates.
- [ ] Pre/post comparisons align denominators, rule versions, source mix, and observation windows.
- [ ] Dropping invalid producer emissions verified without breaking completeness or timeliness.
- [ ] Audits, transitions, and restricted evidence enforce least privilege and retention.
- [ ] Canarying, rollback/last-known-good, owner sign-offs, and historical re-evaluations documented.

### 29.5. Issue Approval Evidence Matrix

| Criterion | Question owners must answer | Evidence |
| --- | --- | --- |
| **Truth** | Is the issue real per contract? | Rule, version, and reference as-of. |
| **Scope** | How many expected keys, tenants, periods? | Source manifest and exact keysets. |
| **Cause** | Earliest failing boundary and causal mechanism? | Lineage trace and reproducible test. |
| **Change** | Which component/version carries the fix? | Change approval and deploy record. |
| **Repair** | How was affected historical data fixed? | Correction/replay and reconciliation. |
| **DQ verification** | Did all mandatory rules complete and what passed? | Versioned evaluation ledger. |
| **Timeliness** | Was the original deadline missed? | Historical on-time record. |
| **Consumer** | Do users see right outputs and understand deltas? | Scoped acknowledgment. |
| **Prevention** | Can this fault still be emitted? | Source guardrails and recurrence monitors. |

Leave unverified cells marked **`PENDING / UNKNOWN`** with owner and next action — never fill `YES` merely because things look quiet.

## 30. Mini-Project: Closing the Feedback-to-Source Loop With `DATA_QUALITY`

### 30.1. Scenario

You operate as data platform engineers, data stewards, and domain owners for `daily_paid_orders`. Six feedback items `F-001...F-006` arrived after `2026-12-08`, while source `S1` expected 8 logical orders yet observed 7 IDs, 10 raw receipts, one source-revision conflict, and invoice reference `R1`. Prove **which errors originated at the source**, design corrective/preventive controls, and certify resolution only once full DQ proof holds.

Touch zero production tables or real PII. The tables `dq_order_receipt`, `dq_expected_order`, `dq_invoice_ref`, `dq_feedback`, `dq_required_check`, `dq_incident`, and `dq_source_action` are defined earlier in this lesson as **PostgreSQL TEMP tables**, so run them inside one scoped lab DB session (separate pooled JDBC connections will not share TEMP tables).

### 30.2. Steps

1. **Initialize contract:** define business-key grain, source revision semantics, `PAID` validity, authoritative invoice references, business-day timezone, and original deadline.
2. **Load source fixture:** verify 10 raw receipts, 7 distinct observed order IDs, 8 distinct order revisions, 8 expected IDs, plus absent/pending scopes B and C.
3. **Load feedback:** ingest `F-001...F-006` with observations, scopes, restricted evidence refs, and owners without automatically marking them confirmed defects.
4. **Build case ledger:** separate `feedback_id / incident_id / RCA_id / action_id / verification_run_id` with audit links.
5. **Run SQL profiling:** physical counts, missing amounts, negative `PAID` amounts, fingerprint conflicts, and late ingestions; version query revisions.
6. **Run exact expected keyset diff:** confirm missing `O108` with zero extra source keys on S1.
7. **Distinguish duplicates:** `O101` exact retry/consumer fanout, `O105` valid revision correction, `O106` same-revision payload conflict.
8. **Verify accuracy:** `O102` 900 vs. invoice 990, `O103` missing required, `O104` invalid negative — never confuse non-negativity with accuracy.
9. **Measure timeliness:** `O107` ingested 90 minutes past the 08:00 deadline while tracking current readiness separately.
10. **Lineage RCA:** trace each feedback item dashboard → curated → transform → ingest → producer → reference, recording earliest wrong boundary and `SUSPECTED / SUPPORTED / CONFIRMED`.
11. **Design CAPA:** `O102` producer mapping/contract validation, `O108` outbox/completeness manifest checks, `O106` revision fencing, `O101` consumer grain fix — with owners and rollbacks.
12. **Implement Java intake:** use `DqFeedbackIntake`, `FeedbackRouting`, evidence handles, and authorization; write tests for missing/disputed evidence and cross-tenant denials.
13. **Implement Java gate:** use `DqEvaluationSummary` and `VerifiedResolutionGate`; test confirmed FAIL, PENDING, MISSING_RESULT, and full verified pass.
14. **Enforce source state balance:** `submitted = accepted + rejected + quarantined + pending`, blocking silent producer drops that fake lower complaint rates.
15. **Simulate candidate source fix S2:** apply authorized correction `O102 revision 2 = 990`, replay `O108`, resolve `O106`, while preserving historical S1 intact.
16. **Re-run six-dimensional mandatory checks** on `S2 / R1 / policy v2`: verify exact source↔accepted keysets, field truth, parent links, duplicates, and preserved historical timeliness.
17. **Inject failures:** drop one mandatory check from results (gate blocks `READY`); inject SQL timeout (output `CHECK_ERROR / UNKNOWN`).
18. **Compare pre/post:** evaluate identical cohorts and rule versions while tracking adoption/denominators — never infer causal success purely from fewer tickets.
19. **Communicate to users:** share versioned corrected reports, affected periods, historical caveats, and scoped self-service verification steps.
20. **Monitor recurrence:** instrument `O102` mapping, `O108` outbox gaps, `O106` revision collisions, and consumer fanout with owners, thresholds, and runbooks.

### 30.3. Pre-Fix Golden Results

~~~text
S1/A expected distinct orders:            8
S1/A observed distinct orders:            7
S1/A physical receipts:                  10
S1/A distinct order revisions:            8
S1/A raw key coverage:                    7/8 = 87.5%
S1/A current nonconflicted candidates:     6
S1/A current-candidate coverage:           6/8 = 75%

missing order:                             O108
exact retry:                               O101
legitimate correction candidate:          O105 r2
same-revision payload conflict:           O106
PAID required amount missing:             O103
PAID invalid negative amount:             O104
amount accuracy mismatch:                 O102 (900 vs R1=990)
late ingestion:                            O107 (5400s after deadline)
source B:                                  PENDING / UNKNOWN
source C:                                  MISSING_MANIFEST / UNKNOWN
definition request:                        F-006, not automatic source FAIL

mandatory evaluations expected:            6
stored results:                            4
COMPLETE results:                          3
PENDING results:                           1
MISSING_RESULT results:                    2
mandatory completion coverage:            50%
release:                                   HOLD / BLOCKED by policy
~~~

"Source fixes deployed" cannot certify `S2 PASS` until source manifest S2 proves final, reference R1 aligns on effective time, and mandatory checks complete cleanly. Therefore **post-fix golden numbers are criteria to verify in the lab**, not pre-existing actual metrics. This lesson never requires creating 20 production files or running against another person's environment.

### 30.4. Learner Deliverables

~~~text
feedback intake contract and authorization model
incident/RCA/action/verification evidence schema
source->report lineage and first-wrong-boundary matrix
PostgreSQL fixture and exact source keyset queries
Java 17+ feedback triage and verified resolution gate
producer corrective/preventive action design
replay/backfill, current vs historical outcome policy
recurrence metrics and before/after comparison
consumer notification and restricted evidence plan
60 test-case outcomes and failure-injection report
rollout, rollback, owner responsibility and checklist
~~~

### 30.5. Grading Rubric

| Criterion | Points |
| --- | ---: |
| Intake, evidence-backed triage, privacy, authorization | 15 |
| SQL fixture, expected population, six-dimensional DQ | 20 |
| RCA, earliest failing boundary, source contract | 20 |
| Corrective/preventive source fixes, replay, auditing | 15 |
| Mandatory rule gates, Java 17+, failure tests | 15 |
| Verified consumer recovery and recurrence metrics | 10 |
| Runbook, owner accountability, rollback plan | 5 |
| **Total** | **100** |

This rubric supports training; 95/100 points never excuses a missing critical source key, a privacy breach, or a checker timeout disguised as PASS.

## 31. Summary

**Consumer feedback is a semantic and impact sensor**, not permission to patch data directly. A mature `DATA_QUALITY` pipeline turns that sensor into **evidence, verification, root cause, boundary-appropriate fixes, re-verification, and prevention**:

- **Structured feedback intake:** capture asset, business scope, observed/expected behavior, as-of, restricted proof, and impact without forcing reporters to write SQL or expose PII publicly.
- **Honest classification:** distinguish source DQ defects, downstream transform/consumer bugs, contract definition requests, pending evidence, and expected/false-positive behavior.
- **Start from expected populations:** silent sources must never vanish from reports. Reconcile authoritative manifests/keysets, source snapshots, and mandatory checks; observed-only `COUNT(*)` never proves completeness.
- **Separate business grain from physical transport:** exact retries (`O101`) are not double charges; valid revisions (`O105`) differ from conflicts (`O106`). Ban arbitrary "last-writer-wins" or blind `DISTINCT`.
- **Trace to the earliest failing boundary:** dashboards, curated layers, transforms, ingest, producers, and references can each fail. Fix the producer on causal proof; fix semantic models/consumers when those caused the discrepancy.
- **Source fixes demand guardrails:** enforce server-side validation, canonical operation keys, revision fencing, outbox/manifest reconciliation, contract tests, and owner reviews without silently dropping bad inputs.
- **Historical repair differs from future prevention:** new code does not repair past snapshots. Backfills/corrections need idempotency, audits, exact-keyset checks, and preserved original deadlines/FAILs.
- **Quality gates never convert unknown to zero:** `PENDING`, `CHECK_ERROR`, `MISSING_RESULT`, and confirmed critical `FAIL` force `HOLD/BLOCK` per policy regardless of 99 passing rules or high weighted scores.
- **Measure true impact and progress:** track source defect rates on eligible keys, manifest/check execution coverage, producer rejections, source-to-usable timeliness, verified fixes, consumer recovery, and recurrence alongside reporting adoption/bias.
- **Close the loop with reporters:** share corrected products/snapshots, proven facts vs. remaining unknowns, historical restatements, safe verification steps, and reopen channels. `Ticket CLOSED` never substitutes for `RESOLVED_VERIFIED`.

In `DATA_QUALITY`, **improving quality at the source** is not counting patched tables or closed tickets, but achieving **verified defect reduction at the origin boundary** while preserving **completeness, validity, accuracy, consistency, uniqueness, and timeliness** across every business dataset committed to consumers.
