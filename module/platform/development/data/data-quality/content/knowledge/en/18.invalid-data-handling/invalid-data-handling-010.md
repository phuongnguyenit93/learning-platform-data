# Ensuring Idempotency and Preventing Duplicate Records

**Chapter:** Invalid Data Handling  
**Module:** `DATA_QUALITY`

A source `ORDER_API` emits an event "order O-1001 paid" into the pipeline. The system receives and persists the data successfully, yet before returning an acknowledgment to the producer, the network connection drops. The producer **resends the exact same event**. If the pipeline only executes an `INSERT`, that single order can show up as two rows in summary tables. Worse, if a consumer calls a payout service, the same event can trigger **two financial transfers** even though every message is syntactically valid.

Conversely, a source may **deliberately emit a correction** to order O-1001's amount: that is a new business revision, not a "duplicate row to drop." If the system aggressively applies `DISTINCT` or picks the first arrival, it can lose valid corrections and skew reports.

In `DATA_QUALITY`, invalid data handling cannot stop at spotting two identical rows. You must ensure:

- **Receiving the same logical request again causes no extra business effects** beyond the original intent.
- **Physical delivery attempts are accurately logged** when needed for reconciliation, while serving layers materialize only the **right logical event unit**.
- **Conflicts are never dropped or ignored** when the same idempotency key arrives with differing contents.
- **Valid corrections are accepted under justified versions and ordering**, rather than being mistaken for identical retries.
- Operations like `REJECT`, `QUARANTINE`, `REVALIDATE`, `RELEASE`, and `BACKFILL` also create zero extra records or side effects on retry.

This lesson focuses on **idempotency** across data quality pipelines using PostgreSQL and Java 17+. It connects directly to all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—with special emphasis on **uniqueness** and sound defect remediation.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **physical delivery**, **logical event**, **business entity**, **business operation**, **source revision**, and **processing attempt**.
2. Explain idempotency via the invariant \(f(f(x))=f(x)\) over **observable business outcomes**, along with the limits of "exactly once."
3. Design **idempotency keys** namespaced by `tenant/source`, at the right grain and retention window, rather than relying solely on content fingerprints.
4. Classify **exact retry**, **key–payload conflict**, **correction**, **out-of-order delivery**, **legitimate repeated activity**, and **duplicate business side effect**.
5. Use **UNIQUE/PRIMARY KEY constraints and transactions** to defeat race conditions instead of unsafe `SELECT before INSERT`.
6. Persist and verify **canonical fingerprints**, processing states, and attempt audits; stop `ON CONFLICT DO NOTHING` from hiding payload conflicts.
7. Design **inboxes/outboxes, consumer idempotency, side-effect deduplication**, and safe retry/replay/backfill workflows.
8. Implement `ACCEPT / WARN / REJECT / QUARANTINE` policies for duplicate-related failures, separating `CHECK_ERROR/PENDING` from confirmed data defects.
9. Measure retry rates, conflicts, duplicate business rows, incomplete items, and processing latency against **proper denominators**.
10. Test concurrency, crash/retry, late corrections, tenant isolation, erasure rights, and policy-version updates without corrupting history.

## 1. What Is Idempotency?

### 1.1. Definition in Data Processing

An operation \(f\) is **idempotent** when, given a valid input state and consistent execution semantics:

\[
f(f(x))=f(x).
\]

For message processing, this requires: **reprocessing the same logical request changes business outcomes no further**. For example:

~~~text
First run:  process(event-123) -> creates exactly 1 payment transaction
Second run: process(event-123) -> returns prior result / creates no 2nd transaction
Third run:  process(event-123) -> creates no 3rd transaction
~~~

**This does not mean** the pipeline cannot log redeliveries or increment `delivery_attempt_count`. What must stay invariant are the **observable business side effects**. Retries may update `last_seen_at` or delivery audits, provided auxiliary metadata **never breaks invariants on logical transaction counts or side effects**.

### 1.2. One Operation Has Multiple Result Layers

| Layer | Can occur on retry? | What must never be duplicated |
| --- | --- | --- |
| **Transport/receiver** | New raw receipt, new broker delivery attempt. | Never treat every receipt as a new order. |
| **Staging/inbox** | Audit `seen_again`, retry count, receipt timestamp. | Never create multiple **logical event identities** for one event. |
| **Curated table** | Re-check state or version audit. | Never add extra business rows sharing the same logical key. |
| **Quarantine** | Increment retry count, attach new evidence. | Never spawn unbounded quarantine items for one event/version. |
| **Decision ledger** | Read back the stored decision outcome. | Never issue two publication decisions for one identity/version. |
| **Outbox/bus** | Same outbox event may be republished. | Consumers must not execute the business operation a second time. |
| **External payment/notification** | Query prior status or safely retry. | Never double-transfer funds or send unauthorized duplicate emails. |

**Idempotency does not live at a single layer.** Idempotent DB writes do not automatically make outbound HTTP calls idempotent; conversely, a payment provider's idempotency key does not prove internal analytics tables lack duplicates.

### 1.3. "Exactly Once" Must Be Scoped Explicitly

Networks often deliver messages **at least once**, making duplicate delivery normal. Broker configurations may offer "exactly once" guarantees within **a narrow boundary** (such as broker-internal transactions), yet cannot by themselves prove outcomes across:

- Separate databases or tables lacking unique constraints.
- Third-party HTTP APIs, email providers, or payment gateways.
- Retries after a service committed yet lost the response.
- Backfill jobs rerun months later.
- Consumers ingesting from multiple streams or regions.

The practical engineering target is **effectively-once business outcome**: regardless of how many times a message arrives, **each valid business operation applies exactly once**, backed by reconciliation whenever external side-effect completion is uncertain.

## 2. Six Identities That Must Never Be Mixed

### 2.1. From Raw Message to Real Transaction

| Identity/grain | Example | Changes on redelivery? | Purpose |
| --- | --- | --- | --- |
| **Physical receipt ID** | `rcpt-551`, `rcpt-552`. | Usually **yes**. | Audit delivery counts, investigate broker retries. |
| **Source event ID** | `event-123`. | **No**, if producer obeys contract. | Deduplicate the same event from one source. |
| **Source revision** | Event `event-123` revision `1` and `2`. | **Changes** on versioned corrections. | Permit legitimate revisions. |
| **Business entity ID** | `order-1001`. | Constant across order lifecycle. | Upsert/current state, entity joins. |
| **Business operation key** | `payment-authorize-1001`. | Constant when retrying the **exact command**. | Prevent duplicate money movement/captures. |
| **Processing run/decision ID** | `run-20261210-A`. | May change on backfill or new policy. | Audit check runs without inventing duplicate business events. |

For instance, one order emits **CREATED**, **PAID**, and **SHIPPED**. They share `order_id` yet are **three distinct business events**, not three duplicates. Making `order_id` the unique key of an **event log** erases history. Making `receipt_id` the unique key of a **payment operation** causes retries to charge again.

### 2.2. Choosing Keys by Purpose

| Goal | Appropriate key | Common wrong key |
| --- | --- | --- |
| Block ingesting duplicate identical logical events | `(tenant_id, source_system, source_event_id, source_revision)`. | `received_at` alone or auto-increment ID. |
| Maintain one current order state per source | `(tenant_id, source_system, order_id)` + revision check. | One current row per message. |
| Prevent duplicate payment side effects | `(tenant_id, operation_type, business_operation_id)`. | `receipt_id` or request timestamp. |
| Prevent duplicate outbox messages | Deterministic `outbox_event_id` tied to decision/version. | Fresh random UUID generated on every retry. |
| Prevent a consumer applying an outbox event twice | `(consumer_id, outbox_event_id)` or business effect key. | Partition-local offset when replays change topics/offsets. |
| Quarantine per record/revision | `(tenant, source, event_id, source_revision, policy_version)` or decision version. | Standalone random quarantine ID lacking business uniqueness. |

Key definitions must be **approved in the data contract**. Some sources **do not guarantee stable event IDs** across retries; you cannot assume event-ID dedup works there. Require producers to supply grounded idempotency keys/identities, or run bounded reconciliation and flag `KEY_UNTRUSTED`.

### 2.3. Tenant and Source Namespaces Matter Greatly

Two tenants can both emit `event_id='123'`. Two systems `POS` and `APP` can also emit that same string for unrelated events. Therefore:

\[
\operatorname{EventKey}
=(\text{tenant},\text{source},\text{event ID},\text{revision}).
\]

Using `event_id` without namespaces causes **false duplicates** and drops valid data. Conversely, for cross-source shared side effects, you need a **verified unified operation identity** so APP and POS cannot execute the same payment twice independently. Those are **two separate problems**; never widen event keys casually.

### 2.4. Idempotency Key TTL Must Not Be Shorter Than the Replay Window

A cache keeping keys for 24 hours covers short retries, yet **a backfill job three months later** will have forgotten every key. Where payment history forbids re-execution, rely on **durable uniqueness/ledgers** or provider reconciliation rather than short TTL caches.

Retention policy must balance:

- Maximum duration of **producer retries and backfills**.
- Business history retention mandates.
- Erasure/restriction rights and data minimization rules.
- External providers' idempotency-token retention windows.
- Restore resilience across snapshots/migrations so dedup state is not wiped.

No single default TTL fits every asset.

## 3. Distinguishing Things That "Look Similar"

### 3.1. Classification Matrix

| Situation | Observation | Initial conclusion | Safe action |
| --- | --- | --- | --- |
| **Exact retry** | Same event key/revision, identical canonical payload fingerprint. | Repeated delivery of one logical event. | Do not create new curated rows or side effects; return prior result, audit retry. |
| **Key–payload conflict** | Same event key/revision, **different fingerprint**. | Two conflicting claims under one identity. | `QUARANTINE/CONFLICT_REVIEW`; never silent `DO NOTHING`. |
| **Versioned correction** | Same entity, revision advances per contract with proof. | Potential valid update. | Persist new version, validate, update current conditionally by version. |
| **Out-of-order event** | Revision 3 arrives before revision 2 arrives. | Delayed delivery, not necessarily invalid. | Keep historical event; never overwrite current revision 3 with revision 2. |
| **Two distinct operations** | Same customer/amount, different operation keys and independent proof. | Likely two genuine transactions. | Do not dedup by amount + day. |
| **Two sources reflecting one payment** | APP and POS carry different event IDs mapping to the same operation. | Needs operation reconciliation. | Deduplicate at operation level once identity mapping is verified. |
| **Transport retry with new receipt ID** | Two receipts, one source event key. | Transport redelivery, not two orders. | Audit both receipts, keep one logical event. |
| **Missing event ID** | Cannot establish logical identity. | `INVALID_IDENTITY/CHECK_ERROR` per source contract. | Reject/quarantine per contract; never synthesize keys from timestamps. |
| **Bad source clock** | Event timestamp lags by hours while key/payload hold steady. | Clock skew or delayed delivery. | Never use arrival time as event ID; check time validity separately. |
| **Privacy suppression/erasure** | Data subject requested restriction/deletion. | Must not be "resurrected" on replay. | Access restrictions take precedence; check before release/backfill. |

**Two records with identical field values are not automatically duplicates.** Two customers buying identical tickets at the exact same timestamp are two real purchases; conversely, two differing payloads sharing one operation key represent a **serious conflict**.

### 3.2. Content Duplicates vs. Identity Duplicates

Suppose:

~~~text
row A: order_id=O-1001, amount=500000, event_id=E-7
row B: order_id=O-1001, amount=500000, event_id=E-7
row C: order_id=O-1002, amount=500000, event_id=E-8
row D: order_id=O-1001, amount=550000, event_id=E-7
~~~

- A/B: if tenant/source/revision and canonical payloads match → **exact retry**.
- C: same amount, yet order and event IDs differ → **never drop simply for matching amount**.
- D: if **same E-7 and same revision** as A yet different amount → **key–payload conflict**; do not pick whichever arrived later by timestamp.
- If D carries **revision 2 under a valid correction contract**, it is a new version; keep history and follow current-update rules.

### 3.3. "Duplicates" Sometimes Mask Join Bugs

An `orders` table has one row/order; `order_items` has five rows/order. This query:

~~~sql
SELECT o.order_id, o.total_amount
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id;
~~~

returns **five rows with the same `order_id`** for that order. This is **join fanout**, not necessarily an ingestion duplicate. Fix the grain or pre-aggregate items before joining; `SELECT DISTINCT` hides the root bug and fails to fix broken aggregates if `SUM(o.total_amount)` already ran post-join.

## 4. Four Core Invariants to Protect

### 4.1. One Logical Event Identity Has One Valid Content

Within a given `tenant/source/event ID/revision`, at most **one canonical fingerprint** is accepted. Divergent fingerprints indicate an auditable conflict—**never blindly pick the latest by `received_at`**.

### 4.2. One Business Current Key Has At Most One Current Row

\[
\forall\,(\text{tenant},\text{source},\text{entity ID}),\quad
\operatorname{COUNT}(\text{current row})\le1.
\]

Only **monotonically advancing revisions** may replace current state; late arrival of an older version must never revert state backward. Where stronger causal ordering is needed, enforce sequence or valid-time contracts rather than `MAX(updated_at)`.

### 4.3. One Business Operation Has At Most One Confirmed Side Effect

For instance, a single `payment_capture_id` must never capture twice. This invariant belongs to the **business ledger/external service**, not solely event-log uniqueness.

**If a provider times out mid-execution**, transition to `UNKNOWN_EFFECT/RECONCILIATION_REQUIRED`; never generate a fresh idempotency key and retry blindly.

### 4.4. One Decision Version Emits Semantically Once

`ACCEPT/REJECT/QUARANTINE` outcomes require explicit decision keys and provenance. Re-running the same snapshot/policy may return **the prior decision**; corrections or new policies mint a **new decision version**. Derive outbox/idempotency keys from **deterministic identifiers**, never current timestamps generating fresh business events on every retry.

## 5. Connecting Idempotency to the Six Quality Dimensions

| `DATA_QUALITY` dimension | Link to duplicate and retry handling |
| --- | --- |
| **Completeness** | Over-aggressive deduplication **drops valid events**; expected manifests catch sources missing whole batches. |
| **Validity** | Missing/malformed event keys or invalid revisions must be validated before deduplication. |
| **Accuracy** | Same key with conflicting payloads demands source proof; picking the "newest" never guarantees truth. |
| **Consistency** | Curated, ledgers, and sources must align per business key/snapshot; outbox/inbox and reconciliation prevent drift. |
| **Uniqueness** | Multiple **physical attempts** collapse to one **logical event**, one **current row**, and one side effect per contract. |
| **Timeliness** | Retries/late corrections never turn a late record into on-time; event time and processing time stay distinct. |

Idempotency protects uniqueness, yet **does not guarantee overall accuracy**. If a producer submits a wrong amount and retries the exact same wrong amount, idempotency ensures you only store the error **once**; accuracy checks still remain essential.

## 6. Idempotency Keys and Fingerprints Are Not the Same Thing

### 6.1. Keys Answer "Is This the Same Logical Request?"

Example:

~~~text
event key:
  tenant=A
  source=ORDER_API
  source_event_id=E-9001
  source_revision=1

business effect key:
  tenant=A
  operation_type=CAPTURE_PAYMENT
  payment_operation_id=PAY-4001
~~~

Event keys can differ across systems yet point to the same `PAY-4001` via a verified identity mapping. If a source lacks stable operation keys, upgrade the contract or run specialized reconciliation—never fabricate keys from `amount + customer + minute`, which merges distinct real transactions.

### 6.2. Fingerprints Answer "Is the Semantic Content Identical?"

A `payload_fingerprint` computes over the **canonical business payload**:

~~~text
schema_mapping_version = canonical-payment-v2
event_type             = PAYMENT_CAPTURED
payment_operation_id   = PAY-4001
amount_minor_units     = 500000
currency               = VND
occurred_at_utc        = 2026-12-10T01:00:00Z
~~~

Never hash raw JSON strings directly as business equivalence:

~~~json
{"amount":500000,"currency":"VND"}
~~~

and

~~~json
{"currency":"VND","amount":500000}
~~~

express identical facts with different key ordering. Conversely, **500,000 VND** and **500,000 USD** are utterly different despite matching numeric amounts.

Version your canonicalization rules:

- Types and units: money in **explicit minor units**, timestamps in UTC instants, controlled uppercase currency codes.
- Unicode/whitespace/case: normalize **only when business semantics permit**. Never strip diacritics or lowercase proper nouns or case-sensitive codes.
- Distinguish `NULL`, `NOT_APPLICABLE`, `EXPLICITLY_CLEARED`, and absent fields whenever semantics differ.
- Transport fields irrelevant to business identity (`transport_retry_count`) normally stay outside the canonical body; **operation-critical fields** (amount, currency, destination account) must be included.
- Enforce deterministic field ordering using **length prefixes** or unambiguous canonical encoding.
- Store `canonicalization_version` so comparisons stay within the same hash policy; never compare digests across different algorithms/versions directly.

### 6.3. Hashes Do Not Replace Proof Records

SHA-256 or strong cryptographic digests verify sameness efficiently, yet:

- Theoretical collisions exist; high-stakes checks may compare canonical fields/evidence directly.
- **Never use digests as business IDs** when stable identities exist; two independent transactions with identical payloads produce identical hashes.
- Hashing low-entropy fields (phone, email, area code) **does not anonymize them**—dictionary attacks succeed easily. Never dump PII digests into public logs.
- Keyed HMAC digests can aid private lookups in certain designs, provided key rotation, access governance, and erasure policies apply.
- When canonicalization versions change, run approved migrations/dual-reads rather than dismissing mismatches as "old vs. new hash differences."

### 6.4. Why Timestamps Fail as Idempotency Keys

Two retries arrive at 01:00 and 01:02. Keying by `received_at` turns them into two distinct events. Conversely, two legitimate transactions by the same customer can occur inside **the same second**, breaking `(customer_id, amount, second)`.

Timestamps distinguish **event time, source commit, ingest, and ready time**, measuring timeliness and ordering **when contracted**—never proving uniqueness on their own.

## 7. Layer-by-Layer Strategy Selection

| Layer | Recommended key & mechanism | Common failure mode |
| --- | --- | --- |
| **Landing/raw** | Distinct raw receipt ID, immutable ref; audit every delivery. | Dropping raw retries before logging evidence prevents source debugging. |
| **Inbox/dedupe** | Unique `tenant/source/event/revision` + fingerprint; atomic transaction. | `SELECT EXISTS` followed by `INSERT` races. |
| **Record validation** | Score each event identity/revision per run/policy; version rule outcomes. | Retries append extra rule-result rows, inflating failure counts falsely. |
| **Curated current** | Unique business entity key, conditional upsert advancing revisions. | Stale revision arrives late and overwrites newer state. |
| **Quarantine** | Unique quarantine identity per event/revision/policy; audited transitions. | One poison message spawns thousands of quarantine rows. |
| **Decision/outbox** | Deterministic decision ID and outbox ID; atomic commit. | Commit decision, crash pre-publish; retry invents a brand-new message ID. |
| **Consumer/external effect** | Consumer inbox or unique business operation ledger + provider token. | Broker redelivery causes double transfers / double emails. |
| **Backfill** | Preserve **exact logical identity** and source revision; version the run. | Baking backfill run ID into business keys duplicates history. |

### 7.1. Never Rely on `SELECT before INSERT` as Primary Deduplication

Anti-pattern:

~~~sql
-- UNSAFE with two concurrent workers:
SELECT COUNT(*)
FROM curated_orders
WHERE tenant_id = 'A' AND order_id = 'O-1001';

-- Both workers can observe 0.
INSERT INTO curated_orders(tenant_id, order_id, ...)
VALUES ('A', 'O-1001', ...);
~~~

Without a unique constraint, **both insert**. Even with in-process mutexes, separate pods/regions race. You need **unique constraints in the authoritative store**, transactions, and conflict handling.

### 7.2. `ON CONFLICT DO NOTHING` Needs Explicit Classification

`INSERT ... ON CONFLICT DO NOTHING` blocks duplicate rows, yet **never explains why a conflict happened**:

- Exact retry matching fingerprint → return prior outcome.
- Same key, different payload → `KEY_PAYLOAD_CONFLICT`, quarantine/incident.
- Stale revision → preserve history without overwriting current.
- Missing/invalid source key → `INVALID_IDENTITY`.

**Never treat "0 rows inserted" as uniform success.** Read back the existing row under an appropriate lock and compare hashes/semantics.

## 8. Designing Duplicate-Handling Policies

### 8.1. Illustrative Decision Matrix

| Comparison outcome | Rule verdict | Action/state | Output |
| --- | --- | --- | --- |
| Valid unseen key | `FIRST_SEEN` | `ACCEPT_FOR_VALIDATION` | Run mandatory rules; do not auto-publish yet. |
| Same key/revision and matching fingerprint | `EXACT_RETRY` | `ACK_REPLAY / RETURN_PREVIOUS_DECISION` | Emit no extra logical row or outbox side effect. |
| Same key/revision, differing fingerprint | `KEY_PAYLOAD_CONFLICT` | `QUARANTINE_CONFLICT` | Block curated; retain both evidence refs. |
| Newer revision per contract | `NEW_REVISION` | `REVALIDATE` | Apply if rules and ordering pass; retain history. |
| Revision older than current | `STALE_REVISION` | `STORE_HISTORY_NO_CURRENT_OVERWRITE` | Leave current state untouched. |
| Null event ID or untrusted namespace | `INVALID_IDENTITY` | `REJECT/QUARANTINE` | Never fuzzy-merge by hash. |
| New event mapping to already-run operation | `DUPLICATE_OPERATION` | `BLOCK_EFFECT/RECONCILE` | Execute no new side effect. |
| Unknown external effect after timeout | `UNKNOWN_EFFECT` | `HOLD_AND_RECONCILE` | Query provider state; issue no fresh command. |
| Approved privacy erasure | `SUPPRESSED` | `BLOCK_PROCESSING` | Never restore from replay/backfill. |
| Checker/ledger unreachable | `CHECK_ERROR` | `HOLD_FOR_RETRY` | Never infer PASS/FAIL on data. |

Define strict precedence in policy: **privacy/security > confirmed critical side effect > mandatory CHECK_ERROR/PENDING > key conflict > correction/revalidation > exact retry/first seen**. When multiple issues coexist, **preserve all reason codes** and choose the severest verdict—e.g., a confirmed double-charge alongside an outage becomes **BLOCKED_WITH_GAPS**, never downgrading to mere `CHECK_ERROR`.

### 8.2. Keep One Active Quarantine Item Per Identity

In a clean design, enforce a unique quarantine key:

~~~text
(tenant_id, source_system, source_event_id,
 source_revision, quarantine_policy_version)
~~~

An event retried five times updates **one active quarantine case** (`attempt_count=5`) with attached evidence refs. A **correction at revision 2** creates a new case or links back without duplicating revision 1.

Releasing requires **revalidation on the fresh snapshot/version**, optional review, and re-checking suppression/consent right before release.

### 8.3. Separate Producer Acknowledgment from Data Decisions

An API may **ACK receipt persistence into landing**, while downstream validation outputs `QUARANTINE`. Producers must never interpret HTTP 200 as proof a business event reached curated tables.

~~~text
transport_receipt_status = RECEIVED
event_dedupe_state       = EXACT_RETRY
data_decision_state      = QUARANTINE
curated_published        = FALSE
business_effect_applied  = FALSE
~~~

For poison messages, endlessly `NACK`ing makes brokers redeliver forever and clogs pipelines. Acknowledge transport delivery only after **durably persisting quarantine state and producer feedback**, never claiming "record passed."

## 9. Numerical Example: Counting Physical, Logical, and Business Effects Accurately

A batch records **1,006 physical deliveries**:

| Category | Physical deliveries | New logical events | Handling |
| --- | ---: | ---: | --- |
| Valid new events | 1,000 | 1,000 | Validate and publish per policy. |
| Exact retries of 4 seen events | 4 | 0 | Audit retries; add zero curated rows. |
| Same key/revision, differing payload | 1 | 0 | Quarantine conflict; keep original intact. |
| One valid correction revision 2 | 1 | 1 new version | Revalidate and update current if valid. |
| **Total** | **1,006** | **1,001 distinct versions** | Never infer 1,006 business entities. |

If the correction updates one of the 1,000 orders, **current business entities can stay 1,000**. Events/versions differ from current rows; programs comparing raw `COUNT(*)` without grain trigger false alarms or miss duplicates.

Key metrics:

\[
\operatorname{ExactRetryRate}
=\frac{4}{1,006}\approx0.398\%
\quad\text{(over physical deliveries)};
\]

\[
\operatorname{PayloadConflictRate}
=\frac{1}{1,006}\approx0.099\%
\quad\text{(over physical deliveries)}.
\]

**Never** cite these rates to imply **double-charge** frequency. That is a separate metric over real side-effect operations:

\[
\operatorname{DoubleSideEffectRate}
=\frac{\#\text{business operations executed more than once}}
{\#\text{reconcilable eligible business operations}}.
\]

Even if double-charges happen once per million, **critical gates** trigger on business severity—small percentages do not excuse financial errors.

## 10. PostgreSQL Schema Design: Attempts, Inbox, and Current State

### 10.1. Example Assumptions

Tables below assume structurally valid identity keys, stable producer `source_event_id`, and valid advancing `source_revision`. `business_entity_revision` advances per **entity** (e.g., order version) and does not have to match event revision.

When contracts lack monotonically advancing revisions, **never auto-upsert by max revision**; require approved valid-time or causal ordering rules.

### 10.2. Storing Physical Deliveries and Logical Inbox

~~~sql
CREATE TABLE dq_raw_delivery_attempts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT,
    source_revision BIGINT,
    payload_fingerprint TEXT,
    canonicalization_version TEXT,
    raw_object_ref TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    CHECK (source_revision IS NULL OR source_revision >= 1)
);

CREATE TABLE dq_event_inbox (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL CHECK (
        source_revision >= 1
    ),
    canonicalization_version TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    business_entity_id TEXT NOT NULL,
    business_entity_revision BIGINT NOT NULL CHECK (
        business_entity_revision >= 1
    ),
    first_receipt_id TEXT NOT NULL,
    first_received_at TIMESTAMPTZ NOT NULL,
    last_received_at TIMESTAMPTZ NOT NULL,
    duplicate_receipt_count BIGINT NOT NULL DEFAULT 0
        CHECK (duplicate_receipt_count >= 0),
    processing_state TEXT NOT NULL CHECK (
        processing_state IN (
            'PENDING', 'VALIDATING', 'ACCEPTED',
            'QUARANTINED', 'REJECTED', 'CHECK_ERROR'
        )
    ),
    PRIMARY KEY (
        tenant_id, source_system,
        source_event_id, source_revision
    )
);
~~~

**Key constraint:** `dq_event_inbox`'s primary key guarantees two workers **cannot commit two logical inbox rows for the same identity/revision** inside a constrained PostgreSQL database, while `dq_raw_delivery_attempts` preserves all physical receipt IDs for audit.

Raw receipts with `source_event_id=NULL` should still be persisted for investigation; **never insert them into the inbox** under a shared fake ID like `UNKNOWN`.

### 10.3. Current State Separated from Event History

~~~sql
CREATE TABLE dq_order_current (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_entity_id TEXT NOT NULL,
    business_entity_revision BIGINT NOT NULL CHECK (
        business_entity_revision >= 1
    ),
    last_source_event_id TEXT NOT NULL,
    last_source_revision BIGINT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency TEXT NOT NULL,
    business_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, business_entity_id
    )
);
~~~

**Never erase event history** when upserting `current`: inbox/audit keep revisions for reconciliation while current holds **one row per entity**. Multi-source merges need explicit entity-matching and survivorship contracts rather than assuming identical `business_entity_id` across systems denotes the same entity.

### 10.4. Unique Constraints Do Not Replace Validators

Constraints establish **whether duplicate rows share a key**, yet cannot prove:

- `source_event_id` is a trustworthy producer key.
- Amount/currency matches authoritative truth.
- `business_entity_revision` incremented validly.
- Consent/privacy rules allow processing.
- Source manifest covers the entire day.

Thus **successful deduplication** does not equal `DATA_QUALITY=PASS` across the six dimensions.

## 11. PostgreSQL: Idempotent Ingestion Under Concurrency

### 11.1. Two-Phase Transaction Protocol: Insert, Lock, Compare

Recommended flow:

1. Normalize identity, validate revision, and compute canonical fingerprint **before calling** decision logic. Never invent event IDs from hashes.
2. Persist the **raw receipt** under a unique receipt ID; if that receipt ID already exists, compare content/source rather than silently ignoring payload conflicts.
3. Attempt inserting into **event inbox**; on conflict, PostgreSQL enforces uniqueness.
4. Read the inbox row under **`SELECT ... FOR UPDATE`** inside the same transaction to separate **first seen**, **exact retry**, **same-key conflict**, and **in-progress**.
5. Increment retry counters and return prior outcomes **only after confirming identical payloads**; on conflict, record quarantine/evidence **without overwriting the original logical event's hash**.
6. Decision/outbox creation uses a **separate unique key** and commits atomically with state updates.

Literal values in the SQL below illustrate structure; production apps must **bind via prepared parameters** rather than interpolating untrusted strings.

~~~sql
BEGIN;

-- Physical receipt: each receipt ID occurs once.
INSERT INTO dq_raw_delivery_attempts (
    receipt_id, tenant_id, source_system,
    source_event_id, source_revision,
    payload_fingerprint, canonicalization_version,
    raw_object_ref, received_at
)
VALUES (
    'rcpt-551', 'A', 'ORDER_API',
    'E-9001', 1,
    'sha256:illustrative-canonical-digest',
    'PAYLOAD-CANON-v1',
    'secure-raw-ref:551', CURRENT_TIMESTAMP
)
ON CONFLICT (receipt_id) DO NOTHING;

-- If receipt_id conflicted, MUST read back the existing receipt
-- and verify identity, hash, and raw reference per contract.
-- Never treat rowCount=0 as a business success ACK.

INSERT INTO dq_event_inbox (
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version, payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, first_received_at,
    last_received_at, processing_state
)
VALUES (
    'A', 'ORDER_API',
    'E-9001', 1,
    'PAYLOAD-CANON-v1',
    'sha256:illustrative-canonical-digest',
    'O-1001', 1,
    'rcpt-551', CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP, 'PENDING'
)
ON CONFLICT (
    tenant_id, source_system,
    source_event_id, source_revision
) DO NOTHING;

-- Lock inbox row inside the SAME transaction.
SELECT
    canonicalization_version,
    payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, processing_state,
    duplicate_receipt_count
FROM dq_event_inbox
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
FOR UPDATE;

-- Application compares against validated canonical payload:
-- A. inserted inbox row = 1 : FIRST_SEEN, proceed to validation.
-- B. inbox existed, identical fingerprint/version/identity :
--    EXACT_RETRY, emit zero duplicate side effects.
-- C. inbox existed, differing hash/identity :
--    KEY_PAYLOAD_CONFLICT, open case/evidence and quarantine.
-- D. inbox still unfinished :
--    inspect state / controlled resume; never assume ACCEPT.

COMMIT;
~~~

**Important atomicity note:** this snippet outlines **transaction structure and lock steps**, not self-contained business branching in pure SQL. Applications must perform comparisons **before COMMIT**, branch cleanly into decisions/quarantine, and roll back on error. If an already-seen receipt ID arrives with altered payload, check **receipt `rowCount = 0`** explicitly—never treat inbox insertion as excusing a receipt ID collision. Only increment retry counters when **a new receipt was accepted and the existing inbox row shares the identical fingerprint**.

### 11.2. Incrementing Retry Counters Without Duplicating Logical Events

Execute **only after** classifying `EXACT_RETRY` under lock and confirming a fresh receipt:

~~~sql
UPDATE dq_event_inbox
SET
    duplicate_receipt_count = duplicate_receipt_count + 1,
    last_received_at = GREATEST(
        last_received_at, CURRENT_TIMESTAMP
    )
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
  AND canonicalization_version = 'PAYLOAD-CANON-v1'
  AND payload_fingerprint = 'sha256:illustrative-canonical-digest'
RETURNING
    duplicate_receipt_count, processing_state;
~~~

If `UPDATE` returns **0 rows**, never assume "deduplicated"—canonicalization versions or hashes may differ, or the event may be missing. Emit `KEY_PAYLOAD_CONFLICT` or `CHECK_ERROR` per evidence. Never increment retry counts twice for the same receipt ID on ambiguous retries.

### 11.3. Why Are Both Transactions and Unique Constraints Required?

Suppose workers W1 and W2 receive `E-9001` simultaneously:

~~~text
W1: INSERT inbox key E-9001/rev1 -> succeeds
W2: INSERT inbox key E-9001/rev1 -> waits / hits UNIQUE
W1: finishes checks and COMMITs
W2: ON CONFLICT DO NOTHING, SELECT FOR UPDATE
W2: compares hash/version -> exact retry or conflict
~~~

No table-wide lock is required if event keys align properly; **unique constraints** act as the final defense line. If an application queries a lagging read replica after conflict instead of the primary, it may miss the row; enforce consistent reads.

If W1 **ROLLBACKs**, W2 can proceed cleanly as first-seen. This is why **in-process memory locks** cannot serve as the source of truth.

### 11.4. Common Production Anti-Pattern

~~~sql
-- ANTI-PATTERN: unsafe when same key arrives with different payload.
INSERT INTO dq_event_inbox (
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version, payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, first_received_at,
    last_received_at, processing_state
)
VALUES (
    'A', 'ORDER_API', 'E-9001', 1,
    'PAYLOAD-CANON-v1', 'sha256:DIFFERENT',
    'O-1001', 1, 'rcpt-552',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'PENDING'
)
ON CONFLICT DO NOTHING;

-- 0 rows affected does NOT mean identical payloads.
~~~

Logging `insert_affected_rows=0` and ACKing **silently hides payload conflicts**. Split into three metrics: `exact_retry_count`, `same_key_payload_conflict_count`, and `idempotency_store_error_count`.

## 12. PostgreSQL: Quarantining Conflicts Once Without Spawning Thousands of Cases

### 12.1. One Case Per Contested Logical Identity/Revision

~~~sql
CREATE TABLE dq_event_conflict_cases (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL,
    first_fingerprint TEXT NOT NULL,
    last_conflicting_fingerprint TEXT NOT NULL,
    conflict_attempt_count BIGINT NOT NULL DEFAULT 1
        CHECK (conflict_attempt_count >= 1),
    first_evidence_ref TEXT NOT NULL,
    last_evidence_ref TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    quarantine_state TEXT NOT NULL CHECK (
        quarantine_state IN (
            'OPEN', 'UNDER_REVIEW', 'REVALIDATING',
            'RELEASED', 'REJECTED', 'ERASED_BY_POLICY'
        )
    ),
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_detected_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system,
        source_event_id, source_revision, policy_version
    )
);
~~~

**Never store sensitive raw payloads inside case tables.** `first_evidence_ref` and `last_evidence_ref` must be opaque references into access-controlled, retention-managed storage. Maintain separate attempt logs to capture **all** conflicts rather than only the first and last refs.

### 12.2. Upserting Conflict Cases Idempotently Per Receipt

At case level, `ON CONFLICT` guarantees **one case**, yet retrying the exact same conflicting receipt **must not increment `conflict_attempt_count` twice**. Run this upsert **only after** persisting a new unique receipt ID and confirming it is an un-audited conflict:

~~~sql
INSERT INTO dq_event_conflict_cases (
    tenant_id, source_system,
    source_event_id, source_revision,
    first_fingerprint, last_conflicting_fingerprint,
    first_evidence_ref, last_evidence_ref,
    policy_version, quarantine_state,
    first_detected_at, last_detected_at
)
VALUES (
    'A', 'ORDER_API', 'E-9001', 1,
    'sha256:original', 'sha256:conflict',
    'secure-raw-ref:551', 'secure-raw-ref:552',
    'IH-DEDUP-v1', 'OPEN',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (
    tenant_id, source_system,
    source_event_id, source_revision, policy_version
) DO UPDATE SET
    last_conflicting_fingerprint =
        EXCLUDED.last_conflicting_fingerprint,
    last_evidence_ref = EXCLUDED.last_evidence_ref,
    last_detected_at = EXCLUDED.last_detected_at,
    conflict_attempt_count =
        dq_event_conflict_cases.conflict_attempt_count + 1
RETURNING
    quarantine_state, conflict_attempt_count;
~~~

**Standalone execution is unsafe.** Pair this inside a transaction **proving the receipt is new**, or use a `conflict_receipt_ledger` keyed by unique receipt ID driving counter updates. Otherwise application retries falsely inflate `conflict_attempt_count`. Never auto-flip `QUARANTINE→RELEASED` simply because a later delivery happens to match the original hash.

### 12.3. Quarantine Follows a Lifecycle

~~~text
OPEN
  -> UNDER_REVIEW
  -> CORRECTION_RECEIVED
  -> REVALIDATING
  -> RELEASED (only when all mandatory rules/gates pass)
  -> CLOSED / audit retained under policy

OPEN / UNDER_REVIEW
  -> REJECTED (confirmed irreconcilable conflict)
  -> ERASED_BY_POLICY (when authorized erasure applies)
~~~

`CORRECTION_RECEIVED` is an **operational event** rather than one of the simple table CHECK states; production may track dedicated transition events. **Never open quarantined records to consumers** simply upon receiving a correction; verify fresh snapshots, side-effect ledgers, permissions, idempotency keys, and reconciliation first.

## 13. PostgreSQL: Upserting Current State Without Version Regressions

### 13.1. Advance Current Only Under Strictly Higher Versions

Suppose policy allows **monotonically increasing revisions (not required to be contiguous)**. A validated event with `business_entity_revision=3` arrives:

~~~sql
INSERT INTO dq_order_current (
    tenant_id, source_system, business_entity_id,
    business_entity_revision,
    last_source_event_id, last_source_revision,
    payload_fingerprint, amount_minor,
    currency, business_status,
    source_snapshot_id, changed_at
)
VALUES (
    'A', 'ORDER_API', 'O-1001',
    3, 'E-9003', 1,
    'sha256:canonical-rev3', 550000,
    'VND', 'PAID', 'DQ-SNAP-20261210',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    tenant_id, source_system, business_entity_id
) DO UPDATE SET
    business_entity_revision =
        EXCLUDED.business_entity_revision,
    last_source_event_id = EXCLUDED.last_source_event_id,
    last_source_revision = EXCLUDED.last_source_revision,
    payload_fingerprint = EXCLUDED.payload_fingerprint,
    amount_minor = EXCLUDED.amount_minor,
    currency = EXCLUDED.currency,
    business_status = EXCLUDED.business_status,
    source_snapshot_id = EXCLUDED.source_snapshot_id,
    changed_at = EXCLUDED.changed_at
WHERE dq_order_current.business_entity_revision <
      EXCLUDED.business_entity_revision
RETURNING
    business_entity_id,
    business_entity_revision,
    payload_fingerprint;
~~~

PostgreSQL serializes concurrent writers on the PK and evaluates `WHERE` against the latest committed row. Older revisions **never overwrite** higher revisions.

### 13.2. Zero Rows Returned Does Not Automatically Mean Success

`RETURNING` returns 0 rows when:

- **Incoming revision** < current → `STALE_REVISION`; keep audit/history without overwriting.
- **Incoming revision** == current, **matching** fingerprint → exact current replay/no-op.
- **Incoming revision** == current, **differing** fingerprint → `ENTITY_REVISION_CONFLICT`, must quarantine.
- Policy disallows mutation or snapshot context mismatches → never run the upsert initially.

After zero rows return, **read the current row under lock/transaction** to classify rather than ACKing blindly. If contracts mandate **contiguous** revisions, detect **`GAP_IN_REVISION`** and hold revision 3 pending until revision 2 arrives.

### 13.3. A Current Row Does Not Replace an Event History Table

Suppose revision 1 is 500,000 VND and revision 2 corrects to 550,000 VND:

~~~text
event_history:
  O-1001 rev1 = 500000 (preserves provenance)
  O-1001 rev2 = 550000 (evidenced correction)

order_current:
  O-1001 rev2 = 550000 (single active row)
~~~

Never default to `SELECT MAX(updated_at)` under clock skew, batch replays, or valid-time rules. `source_revision`/sequences work only when producers **guarantee monotonic version consistency**; multi-stream event sourcing or concurrent writers require specialized ordering architectures.

## 14. PostgreSQL: Decisions and Transactional Outbox

### 14.1. Decisions Carry Distinct Keys

~~~sql
CREATE TABLE dq_event_decisions (
    decision_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    canonicalization_version TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'CHECK_ERROR', 'PENDING', 'SUPPRESSED'
        )
    ),
    decided_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id, source_system, source_event_id,
        source_revision, source_snapshot_id, policy_version
    )
);

CREATE TABLE dq_decision_outbox (
    outbox_event_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL REFERENCES
        dq_event_decisions(decision_id),
    tenant_id TEXT NOT NULL,
    business_operation_id TEXT,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ,
    UNIQUE (decision_id, event_type)
);
~~~

**Distinguishing keys:** `decision_id` identifies **an evaluation outcome for an event/revision/snapshot/policy**. `outbox_event_id` identifies **a specific outbound business command/notification derived from that decision**. Replaying the same decision must reuse the deterministic outbox ID rather than minting random IDs.

**Usage rights take priority:** before emitting `CURATED_RECORD_READY` or payment commands into the outbox, check suppression/consent/security gates for that tenant/purpose. A stale snapshot's `ACCEPT` cannot bypass an effective erasure directive.

### 14.2. Decisions and Outbox Must Share the Same Transaction

~~~sql
BEGIN;

INSERT INTO dq_event_decisions (
    decision_id, tenant_id, source_system,
    source_event_id, source_revision,
    source_snapshot_id, policy_version,
    canonicalization_version, payload_fingerprint,
    decision_state, decided_at
)
VALUES (
    'decision-A-E9001-v1-IH1',
    'A', 'ORDER_API', 'E-9001', 1,
    'DQ-SNAP-20261210', 'IH-DEDUP-v1',
    'PAYLOAD-CANON-v1',
    'sha256:illustrative-canonical-digest',
    'ACCEPT', CURRENT_TIMESTAMP
)
ON CONFLICT (decision_id) DO NOTHING;

-- MUST read back decision to verify:
-- source key/revision, snapshot, policy, fingerprint, action.
-- If same decision ID holds differing data -> CONFLICT,
-- halt without publishing.

INSERT INTO dq_decision_outbox (
    outbox_event_id, decision_id, tenant_id,
    business_operation_id, event_type, created_at
)
SELECT
    'outbox-A-E9001-v1-curated',
    d.decision_id, d.tenant_id,
    NULL, 'CURATED_RECORD_READY', CURRENT_TIMESTAMP
FROM dq_event_decisions AS d
WHERE d.decision_id = 'decision-A-E9001-v1-IH1'
  AND d.decision_state IN ('ACCEPT', 'WARN')
  AND d.source_snapshot_id = 'DQ-SNAP-20261210'
  AND d.policy_version = 'IH-DEDUP-v1'
  AND d.payload_fingerprint =
      'sha256:illustrative-canonical-digest'
ON CONFLICT (outbox_event_id) DO NOTHING;

COMMIT;
~~~

This illustrates **transactional structure**, not proof that SQL alone checks every gate. Applications must verify **source/identity/suppression guards, batch gates, and conflicts inside the same transaction or via atomic versioned publishing**. If `decision_id` already exists with a different fingerprint or action, roll back, route to conflict handling, and emit no outbox row.

If the transaction rolls back, no outbox row leaks out as if committed. If commit succeeds yet the publisher crashes, it reads the outbox later and **re-emits the exact same `outbox_event_id`**; consumers must handle idempotency.

### 14.3. What Outbox Solves—and What It Does Not

~~~text
DB transaction:
  VALIDATION_DECISION + OUTBOX_EVENT = atomic local commit

Outbox publisher:
  poll undelivered events
  send event keeping SAME outbox_event_id
  mark delivered_at or retry with cap

Consumer:
  check consumer inbox / business effect ledger
  apply only if unseen
  commit within local transaction
~~~

Outbox eliminates the "DB committed without publishing message" gap, **not end-to-end exactly-once**. Publishers can send and crash before updating `delivered_at`, triggering redelivery. External providers still require idempotency at the **business operation key/provider** plus reconciliation.

## 15. PostgreSQL: Consumer Inbox and Business-Effect Ledger

### 15.1. Preventing Double Application Within One Database

~~~sql
CREATE TABLE dq_consumer_inbox (
    consumer_name TEXT NOT NULL,
    outbox_event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, outbox_event_id)
);

CREATE TABLE dq_business_event_totals (
    tenant_id TEXT PRIMARY KEY,
    processed_events BIGINT NOT NULL DEFAULT 0
        CHECK (processed_events >= 0)
);
~~~

A consumer increments totals **only upon claiming a fresh inbox key** inside the **same transaction**:

~~~sql
BEGIN;

WITH claimed AS (
    INSERT INTO dq_consumer_inbox (
        consumer_name, outbox_event_id, processed_at
    )
    VALUES (
        'DQ-ANALYTICS', 'outbox-A-E9001-v1-curated',
        CURRENT_TIMESTAMP
    )
    ON CONFLICT (
        consumer_name, outbox_event_id
    ) DO NOTHING
    RETURNING outbox_event_id
)
INSERT INTO dq_business_event_totals (
    tenant_id, processed_events
)
SELECT 'A', 1
FROM claimed
ON CONFLICT (tenant_id) DO UPDATE
SET processed_events =
    dq_business_event_totals.processed_events
    + EXCLUDED.processed_events;

COMMIT;
~~~

On outbox redelivery, `claimed` yields zero rows so `processed_events` **stays unchanged**. On rollback, both inbox claim and total increment revert together. Retain inbox keys at least across your full replay horizon.

**Limitation:** this covers **one single PostgreSQL transaction**. If the business effect occurs in an external system or replays mint different event IDs, this alone is insufficient. Two distinct events targeting the same payment operation still require an operation ledger.

### 15.2. Deduplicate by Operation, Not Just by Message

~~~sql
CREATE TABLE dq_business_effect_ledger (
    tenant_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    business_operation_id TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    effect_state TEXT NOT NULL CHECK (
        effect_state IN (
            'NEW', 'IN_FLIGHT', 'UNKNOWN_EFFECT',
            'CONFIRMED', 'FAILED_FINAL', 'RECONCILE'
        )
    ),
    external_provider_ref TEXT,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (
        tenant_id, operation_type, business_operation_id
    )
);
~~~

For example, `CAPTURE_PAYMENT` might arrive under two different outbox IDs due to upstream retries or two sources. The **unique operation key** forces both to map to **one business effect**. If two requests sharing an operation key carry **different amounts/currencies/destinations**, fail with `OPERATION_PAYLOAD_CONFLICT` instead of reusing the prior result.

### 15.3. When an External Provider Call Times Out

~~~text
T0: persist operation ledger PAY-4001 with fingerprint F
T1: call provider passing idempotency token PAY-4001
T2: provider may have captured; network times out
T3: mark local ledger = UNKNOWN_EFFECT, never FAILED_FINAL
T4: query provider by token/ref and reconcile outcome
T5: if provider confirms capture -> CONFIRMED
    if confirmed never applied and retry permitted ->
       retry with SAME token per provider contract
    if unclear -> RECONCILE/ESCALATE, never mint a new token
~~~

**Never blindly retry with a fresh key** assuming a timeout meant non-execution. Providers may retain tokens for limited windows; high-stakes financial calls require explicit contract reconciliation.

### 15.4. Consumers Can Crash at Any Step

| Crash point | State | Recovery |
| --- | --- | --- |
| Before inserting consumer inbox | Zero local side effects. | Retry event cleanly. |
| After inbox insert, **before local business update** inside transaction | Transaction rolls back uncommitted work. | Retry and reclaim. |
| After local DB commit, before broker ACK | Local outcome persisted. | Redelivery hits unique inbox; becomes a no-op. |
| After external provider execution, before local confirmation | `UNKNOWN_EFFECT`. | Reconcile with provider; never issue a new command blindly. |
| After outbox publish, before marking `delivered_at` | Publisher may re-emit. | Stable consumer idempotency key absorbs duplicate. |
| Post-restore where dedup store vanished while business ledger survived | History mismatch risk. | Reconcile/migrate before enabling blind replay. |

## 16. PostgreSQL: Profiling and Finding True Duplicates

### 16.1. Physical Deliveries vs. Logical Event Keys

~~~sql
SELECT
    tenant_id, source_system,
    source_event_id, source_revision,
    COUNT(*) AS physical_receipt_count,
    COUNT(DISTINCT payload_fingerprint)
        AS distinct_payload_fingerprints,
    COUNT(*) FILTER (
        WHERE source_event_id IS NULL
           OR source_revision IS NULL
           OR payload_fingerprint IS NULL
    ) AS receipts_missing_identity_or_fingerprint,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM dq_raw_delivery_attempts
WHERE received_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-12-11 00:00:00+07'
GROUP BY
    tenant_id, source_system,
    source_event_id, source_revision
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT payload_fingerprint) > 1
    OR COUNT(*) FILTER (
        WHERE source_event_id IS NULL
           OR source_revision IS NULL
           OR payload_fingerprint IS NULL
    ) > 0
ORDER BY physical_receipt_count DESC;
~~~

**Results surface receipt groups needing inspection**, not automatic "business duplicates." Rows with `source_event_id=NULL` group together by NULL; **never treat them as one logical event**. Report `INVALID_IDENTITY` per individual receipt ID.

`COUNT(DISTINCT payload_fingerprint)` ignores NULLs, which is why **receipts_missing_identity_or_fingerprint** stands separately. Digests differing solely because **`canonicalization_version` changed** are not automatically business conflicts; normalize to the same canonicalization contract first.

### 16.2. Checking Business Current Uniqueness

~~~sql
-- Useful on serving warehouses lacking enforced PRIMARY KEYs,
-- or as post-migration verification. The demo table enforces PK so
-- duplicates under that key cannot persist while PostgreSQL checks hold.
SELECT
    tenant_id, source_system, business_entity_id,
    COUNT(*) AS current_rows
FROM dq_order_current
GROUP BY tenant_id, source_system, business_entity_id
HAVING COUNT(*) > 1;
~~~

Returning zero rows proves only **no multiple current rows share that chosen PK**; you could still have **two different entity IDs pointing to the same real customer/order**, or duplicate side effects from another source. Run separate entity matching and operation reconciliation.

### 16.3. Querying Retry Rate with an Explicit Denominator

When `duplicate_receipt_count` in the inbox accurately increments per **unique newly arrived retry receipt**, compute:

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS distinct_event_versions,
    SUM(duplicate_receipt_count)
        AS exact_retry_receipts_recorded,
    ROUND(
        100.0 * SUM(duplicate_receipt_count)
        / NULLIF(
            COUNT(*) + SUM(duplicate_receipt_count), 0
        ), 3
    ) AS exact_retry_pct_of_accepted_inbox_deliveries
FROM dq_event_inbox
GROUP BY tenant_id, source_system;
~~~

**This denominator reflects only inbox event versions and recorded exact retries.** It excludes invalid-identity receipts or payload conflicts routed to quarantine prior to inbox counting. To measure **retries over all transport receipts**, query from `dq_raw_delivery_attempts` classifying every receipt post-dedup; never conflate the two ratios.

### 16.4. Detecting Revision Gaps and Late Updates

~~~sql
WITH ordered_versions AS (
    SELECT
        tenant_id, source_system, business_entity_id,
        business_entity_revision,
        LAG(business_entity_revision) OVER (
            PARTITION BY
                tenant_id, source_system, business_entity_id
            ORDER BY business_entity_revision
        ) AS previous_revision
    FROM dq_event_inbox
)
SELECT
    tenant_id, source_system, business_entity_id,
    previous_revision, business_entity_revision
FROM ordered_versions
WHERE previous_revision IS NOT NULL
  AND business_entity_revision > previous_revision + 1;
~~~

This is strictly a **heuristic for sequence gaps** across received event versions. It helps **when contracts require contiguous revisions**; if sources skip numbers or emit only on selected field edits, gaps may be normal. Also, if multiple events share one entity revision, apply `DISTINCT` revisions before `LAG`.

## 17. Fail-Safe Decisions When Checkers Break

### 17.1. Missing Check Results Do Not Mean "No Duplicates"

A database-backed idempotency store can time out. When you cannot confirm whether an event key exists:

~~~text
event_identity_state = UNVERIFIED
idempotency_checker  = CHECK_ERROR
validation_result    = UNKNOWN
curated_publish      = HOLD
business_effect      = DO_NOT_EXECUTE_UNTIL_RECONCILED
~~~

Never do this:

~~~text
try lookup key
catch timeout -> assume absent -> INSERT + CAPTURE_PAYMENT
~~~

That is **dangerous fail-open behavior**. For monetary or irreversible operations, when the idempotency store is unreachable, **hold/retry with limits/escalate** rather than assuming the event is unseen.

### 17.2. Separating `CHECK_ERROR` from `KEY_PAYLOAD_CONFLICT`

| State | Evidence observed | Illustrative action |
| --- | --- | --- |
| `FIRST_SEEN` | Inbox key absent; insert/constraint succeeds. | Run mandatory validation. |
| `EXACT_RETRY` | Inbox key present and canonical payload matches. | Return prior outcome; add no business row. |
| `KEY_PAYLOAD_CONFLICT` | Key present, canonical payloads disagree. | Quarantine, attach evidence, alert producer. |
| `CHECK_ERROR` | Cannot read/write store or verify hash. | Hold; never assume absent. |
| `PENDING` | Inbox row exists yet initial check never finished. | Resume idempotently or apply lease/timeout policy. |
| `STALE_REVISION` | Valid event carrying older revision than current. | Retain history; do not overwrite. |
| `SUPPRESSED` | Valid usage/erasure restriction active. | Never re-materialize during replay/backfill. |

**Key conflicts are not checker outages.** Confirmed differing hashes under one key represent a **data contract violation** requiring record-level resolution. An unreachable checker is an **observability/infrastructure outage** leaving payload quality unknown.

### 17.3. Never Count `PENDING` Inside `PASS`

When inbox rows linger in `VALIDATING` or the outbox publisher lags badly, dashboards must **never** compute failure rates over completed rows alone and declare full completeness. Also expose:

- Count and max/p95 age of `PENDING/VALIDATING` events.
- Count of expected sources **missing manifests** even when inbox has zero rows.
- Decision/outbox coverage percentage.
- Count of external operations stuck in `UNKNOWN_EFFECT/RECONCILE`.

For incomplete periods, **never default metrics to 0 errors or 100% pass**; keep as-of states explicit.

## 18. Java 17+: Producing Deterministic Canonical Fingerprints

Parse JSON inputs **strictly by schema** and hash semantically meaningful fields rather than raw JSON strings sensitive to key order or whitespace.

In this example:

- Monetary amounts use **long minor units** (never floating-point numbers).
- Timestamps parse into normalized UTC `Instant`s instead of zoneless local strings.
- Currency codes match three uppercase letters; valid-currency whitelists belong to domain rules.
- Fingerprints carry **`canonicalizationVersion`** so algorithm versions never collide silently.
- Strings encode with **explicit byte length prefixes** rather than delimiters like `|` that can appear inside data.
- Exclude `receipt_id`, `ingested_at`, and retry counts that legitimately vary across redeliveries.

### 18.1. Java SHA-256 Implementation Over Canonical Fields

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;

record CanonicalOrderEvent(
        String canonicalizationVersion,
        String eventType,
        String businessEntityId,
        long businessEntityRevision,
        long amountMinor,
        String currency,
        Instant occurredAt) {}

final class CanonicalPayloadHasher {
    private static void writeField(
            DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static String fingerprint(CanonicalOrderEvent event) {
        if (event == null
                || event.canonicalizationVersion() == null
                || event.canonicalizationVersion().isBlank()
                || event.eventType() == null
                || event.eventType().isBlank()
                || event.businessEntityId() == null
                || event.businessEntityId().isBlank()
                || event.businessEntityRevision() < 1
                || event.amountMinor() < 0
                || event.currency() == null
                || !event.currency().matches("[A-Z]{3}")
                || event.occurredAt() == null) {
            throw new IllegalArgumentException(
                    "Invalid canonical event input");
        }

        try {
            ByteArrayOutputStream buffer =
                    new ByteArrayOutputStream();
            try (DataOutputStream out =
                    new DataOutputStream(buffer)) {
                writeField(
                    out, event.canonicalizationVersion());
                writeField(out, event.eventType());
                writeField(out, event.businessEntityId());
                out.writeLong(event.businessEntityRevision());
                out.writeLong(event.amountMinor());
                writeField(out, event.currency());
                // Instant.toString() emits canonical UTC ISO-8601
                // independent of session timezone.
                writeField(out, event.occurredAt().toString());
                out.flush();
            }
            MessageDigest digest =
                    MessageDigest.getInstance("SHA-256");
            return "sha256:" + HexFormat.of().formatHex(
                    digest.digest(buffer.toByteArray()));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Required SHA-256 implementation missing", e);
        }
    }
}
~~~

### 18.2. Reusing Canonical Hashing Across Retries

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;

CanonicalOrderEvent p1 = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    2,
    550_000L,
    "VND",
    Instant.parse("2026-12-10T01:00:00Z")
);

CanonicalOrderEvent p2 = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    2,
    550_000L,
    "VND",
    OffsetDateTime.parse(
        "2026-12-10T08:00:00+07:00").toInstant()
);

String h1 = CanonicalPayloadHasher.fingerprint(p1);
String h2 = CanonicalPayloadHasher.fingerprint(p2);
// h1.equals(h2) == true:
// identical UTC instant, identical canonical fields.

CanonicalOrderEvent correction = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    3,
    600_000L,
    "VND",
    Instant.parse("2026-12-10T01:00:00Z")
);
// Fingerprint differs for correction, and revision 3 advances.
~~~

**Boundaries of this example:**

1. Never allow untrusted sources to pick `canonicalizationVersion`; mappers pin the system-approved version.
2. `occurredAt` stays in the hash when contracted as business event time. If producers alter timestamps between retries of the same operation, policy must decide whether timestamp is semantic—**never strip it casually** just to reduce conflict counts.
3. Length-prefixed UTF-8 prevents delimiter collisions yet does not cover every Unicode normalization, casing, or nullability nuance; build cross-language **canonical schema** tests when needed.
4. Hashing **never proves** payment accuracy, consent, or unique business identity; enforce separate domain rules.
5. Do not log values/hashes linked to PII without access and retention controls.
6. With `BigDecimal` sources, enforce currency-specific rounding and minor-unit scaling—never hash `double` amounts.

## 19. Java 17+: Classifying Retries, Conflicts, and Corrections

The function below is **pure classification logic**, making zero DB edits. Persistence layers must follow section 11's locking + transaction protocol and pass consistently read state here.

### 19.1. Defining Reasoned Decisions

~~~java
import java.util.Objects;

record EventIdentity(
        String tenantId,
        String sourceSystem,
        String sourceEventId,
        long sourceRevision) {}

record IncomingEnvelope(
        EventIdentity key,
        String canonicalizationVersion,
        String payloadFingerprint,
        String businessEntityId,
        long businessEntityRevision) {}

record ExistingInboxEvent(
        EventIdentity key,
        String canonicalizationVersion,
        String payloadFingerprint,
        String businessEntityId,
        long businessEntityRevision,
        String processingState) {}

record CurrentEntity(
        String tenantId,
        String sourceSystem,
        String businessEntityId,
        long businessEntityRevision,
        String payloadFingerprint) {}

enum IdempotencyVerdict {
    FIRST_SEEN,
    NEW_ENTITY_REVISION,
    EXACT_RETRY,
    RETRY_IN_PROGRESS,
    KEY_PAYLOAD_CONFLICT,
    ENTITY_REVISION_CONFLICT,
    ENTITY_REVISION_REPLAY,
    STALE_REVISION,
    SUPPRESSED
}

record IdempotencyDecision(
        IdempotencyVerdict verdict,
        boolean mayContinueToValidation,
        boolean mustHold,
        String reasonCode) {}

final class EventDedupePolicy {
    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    static IdempotencyDecision classify(
            IncomingEnvelope incoming,
            ExistingInboxEvent alreadyInInbox,
            CurrentEntity currentEntity,
            boolean approvedSuppression) {

        if (incoming == null || incoming.key() == null) {
            throw new IllegalArgumentException(
                    "Event identity is required");
        }
        EventIdentity key = incoming.key();
        if (!present(key.tenantId())
                || !present(key.sourceSystem())
                || !present(key.sourceEventId())
                || key.sourceRevision() < 1
                || !present(incoming.canonicalizationVersion())
                || !present(incoming.payloadFingerprint())
                || !present(incoming.businessEntityId())
                || incoming.businessEntityRevision() < 1) {
            throw new IllegalArgumentException(
                    "Invalid identity or canonical fingerprint");
        }

        // approvedSuppression comes from a verified governance registry,
        // never from a boolean inside the producer payload.
        if (approvedSuppression) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.SUPPRESSED,
                    false, true, "APPROVED_SUPPRESSION");
        }

        if (alreadyInInbox != null) {
            if (!key.equals(alreadyInInbox.key())) {
                throw new IllegalArgumentException(
                        "Inbox entry belongs to another event");
            }
            boolean samePayload =
                    Objects.equals(
                        incoming.canonicalizationVersion(),
                        alreadyInInbox.canonicalizationVersion())
                    && Objects.equals(
                        incoming.payloadFingerprint(),
                        alreadyInInbox.payloadFingerprint())
                    && Objects.equals(
                        incoming.businessEntityId(),
                        alreadyInInbox.businessEntityId())
                    && incoming.businessEntityRevision()
                        == alreadyInInbox.businessEntityRevision();

            if (!samePayload) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.KEY_PAYLOAD_CONFLICT,
                        false, true, "SAME_EVENT_KEY_DIFFERENT_BODY");
            }
            String state = alreadyInInbox.processingState();
            if ("PENDING".equals(state)
                    || "VALIDATING".equals(state)
                    || "CHECK_ERROR".equals(state)) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.RETRY_IN_PROGRESS,
                        false, true, "PREVIOUS_DECISION_NOT_FINAL");
            }
            if (!"ACCEPTED".equals(state)
                    && !"QUARANTINED".equals(state)
                    && !"REJECTED".equals(state)) {
                throw new IllegalArgumentException(
                        "Invalid stored inbox state");
            }
            return new IdempotencyDecision(
                    IdempotencyVerdict.EXACT_RETRY,
                    false, "QUARANTINED".equals(state),
                    "RETURN_STORED_RESULT");
        }

        if (currentEntity == null) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.FIRST_SEEN,
                    true, false, "NO_EXISTING_INBOX_OR_ENTITY");
        }
        if (!Objects.equals(
                    key.tenantId(), currentEntity.tenantId())
                || !Objects.equals(
                    key.sourceSystem(),
                    currentEntity.sourceSystem())
                || !Objects.equals(
                    incoming.businessEntityId(),
                    currentEntity.businessEntityId())) {
            throw new IllegalArgumentException(
                    "Current entity belongs to another scope");
        }

        long version = incoming.businessEntityRevision();
        long currentVersion =
                currentEntity.businessEntityRevision();
        if (version < currentVersion) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.STALE_REVISION,
                    false, false, "KEEP_HISTORY_NO_CURRENT_OVERWRITE");
        }
        if (version == currentVersion) {
            if (Objects.equals(
                    incoming.payloadFingerprint(),
                    currentEntity.payloadFingerprint())) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.ENTITY_REVISION_REPLAY,
                        false, false, "CURRENT_ENTITY_ALREADY_SAME");
            }
            return new IdempotencyDecision(
                    IdempotencyVerdict.ENTITY_REVISION_CONFLICT,
                    false, true, "SAME_ENTITY_REVISION_DIFFERENT_BODY");
        }
        return new IdempotencyDecision(
                IdempotencyVerdict.NEW_ENTITY_REVISION,
                true, false, "VALIDATE_NEWER_ENTITY_REVISION");
    }
}
~~~

**What this function does not replace:**

- `mayContinueToValidation=true` **does not mean ACCEPT to publish**. Run all mandatory rules, verify manifests/gates, and persist decisions transactionally.
- `EXACT_RETRY` must return **the stored decision** (including QUARANTINED/REJECTED), never turning it into ACCEPT.
- `RETRY_IN_PROGRESS` is not a data failure; checkers may resume idempotently per timeout/lease policy using fencing tokens so two workers never double-fire side effects.
- This omits the **business operation ledger**; a brand-new event ID reusing an old payment operation ID can still cause duplicate financial impact without enterprise operation keys.
- `ENTITY_REVISION_REPLAY` compares only current fingerprints. Two distinct event IDs carrying identical current revision and body may still need separate history records—never drop receipts blindly.
- `STALE_REVISION` does not imply invalid data; delayed valid events still need time-based correction rules and retention.
- `approvedSuppression` overrides every verdict so reprocessing never restores restricted data.

### 19.2. Exercising Main Branches

~~~java
EventIdentity identity =
    new EventIdentity("A", "ORDER_API", "E-9001", 1);
IncomingEnvelope incoming = new IncomingEnvelope(
    identity, "PAYLOAD-CANON-v1", "sha256:abc",
    "O-1001", 1);

IdempotencyDecision first = EventDedupePolicy.classify(
    incoming, null, null, false);
// FIRST_SEEN, mayContinueToValidation=true.

ExistingInboxEvent same = new ExistingInboxEvent(
    identity, "PAYLOAD-CANON-v1", "sha256:abc",
    "O-1001", 1, "ACCEPTED");
IdempotencyDecision retry = EventDedupePolicy.classify(
    incoming, same, null, false);
// EXACT_RETRY: emit no duplicate outbox or side effect.

ExistingInboxEvent conflicting = new ExistingInboxEvent(
    identity, "PAYLOAD-CANON-v1", "sha256:xyz",
    "O-1001", 1, "ACCEPTED");
IdempotencyDecision conflict = EventDedupePolicy.classify(
    incoming, conflicting, null, false);
// KEY_PAYLOAD_CONFLICT: hold for reconciliation.

CurrentEntity newerCurrent = new CurrentEntity(
    "A", "ORDER_API", "O-1001", 3, "sha256:rev3");
IdempotencyDecision stale = EventDedupePolicy.classify(
    incoming, null, newerCurrent, false);
// STALE_REVISION: retain history, keep current at rev3.
~~~

**Testing note:** this pure classifier creates no storage and cannot stop races in RAM. Integration tests must run **two concurrent database connections** proving UNIQUE constraints and transactions hold.

## 20. Concurrency Design: Worker Leases, Fencing, and Backoff

### 20.1. Two Workers Observing `PENDING` in the Inbox

Worker W1 creates an inbox row and crashes during validation. W2 polls a retry, sees `processing_state='PENDING'`, and immediately executes side effects—colliding with a waking W1.

Safer coordination:

~~~text
event_key                 = A/ORDER_API/E-9001/rev1
processing_state          = VALIDATING
lease_owner               = worker-17
lease_expires_at          = 2026-12-10T03:00:30Z
fencing_token             = 42
~~~

- **Bounded leases** allow takeover only once the prior owner's lease expires.
- **Monotonic fencing tokens** accompany every state transition/publish so stale zombies fail guards.
- **Lease timeouts never prove external side effects did not execute.** Payments still require operation keys and provider reconciliation.
- Never rely on **worker wall-clocks** under clock skew; use server-managed DB timestamps and conditional predicates.
- Bound retries with backoff; route persistent poison messages to owned quarantine/DLQ instead of infinite retry loops.

### 20.2. ABA Risks and Lost Updates

Worker A reads `PENDING`, worker B commits `ACCEPTED`, and stalled A overwrites back to `PENDING`. Guard transitions:

~~~sql
-- Conditional state transition example:
UPDATE dq_event_inbox
SET processing_state = 'ACCEPTED'
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
  AND processing_state = 'VALIDATING'
RETURNING processing_state;
~~~

If `RETURNING` comes back empty, state changed concurrently—abort rather than forcing an unguarded write. Contended production workers also need **fencing/version tokens** rather than status equality alone.

### 20.3. Enforcing Idempotency at the Side-Effect Boundary

A job with safe DB `UPSERT`s can still **send duplicate emails** if:

~~~text
upsert order succeeds
send confirmation email
crash before recording sent flag
retry: upsert no-ops
send confirmation email again
~~~

Enforce a durable **notification business operation key**, deterministic outbox, consumer inbox or provider idempotency, and per-effect reconciliation. Never treat an idempotent DB upsert as proof that downstream external calls ran once.

## 21. End-to-End `DATA_QUALITY` Pipeline Flow

### 21.1. Decision Flowchart

~~~mermaid
flowchart TD
    A[Receive raw receipt with tenant/source] --> B[Check security, suppression, and identity contract]
    B --> C{Authorized and valid key?}
    C -->|Privacy block| D[SUPPRESSED: do not release]
    C -->|Invalid key| E[REJECT or QUARANTINE identity]
    C -->|Valid| F[Store receipt idempotently, compute fingerprint]
    F --> G{Inbox store reachable?}
    G -->|No| H[CHECK_ERROR: HOLD, execute no effects]
    G -->|Yes| I[Unique event inbox + SELECT FOR UPDATE]
    I --> J{Key/revision exists?}
    J -->|Yes, matching fingerprint| K[EXACT_RETRY: return prior outcome]
    J -->|Yes, differing fingerprint| L[KEY_PAYLOAD_CONFLICT: quarantine]
    J -->|No| M[Check entity revision and business operation]
    M --> N{Valid revision and operation?}
    N -->|Stale| O[Keep history, never overwrite current]
    N -->|Conflict/unknown| P[QUARANTINE or RECONCILE]
    N -->|Valid| Q[Run mandatory DQ rules]
    Q --> R{Rule outcomes complete?}
    R -->|PENDING/CHECK_ERROR| H
    R -->|Critical/conflict FAIL| P
    R -->|ACCEPT/WARN per purpose| S[Commit Decision + Outbox together]
    S --> T{Batch, source manifest, and security gates pass?}
    T -->|No| U[Hold unpublished, keep evidence]
    T -->|Yes| V[Publish deterministic outbox ID]
    V --> W[Consumer inbox + effect ledger]
    W --> X{External effect status clear?}
    X -->|UNKNOWN_EFFECT| Y[Reconcile provider, mint no new token]
    X -->|CONFIRMED| Z[Complete, audit, and monitor]
    K --> Z
    H --> AA[Bounded checker retries, never fail-open]
    L --> AB[Correction/review and revalidate under new version]
    P --> AB
    AB --> B
~~~

The diagram depicts **control logic**. Rule-level `ACCEPT` advances to publication only when **batch/product gates** pass, no usage blocks apply, and the outbox stems from a fresh authorized decision. `EXACT_RETRY` returns the prior verdict **without minting new decisions or commands**.

### 21.2. Control Checkpoints

| Stage | Mandatory control | Evidence to persist |
| --- | --- | --- |
| Pre-ingestion | Auth/tenant checks, usage rights, key syntax, namespaces. | Producer, receipt ID, source contract version. |
| Raw receipt | Unique receipt identity, secure raw ref, source/ingest timestamps. | Receipt ledger and raw hash where appropriate. |
| Pre-logical inbox | Canonical mapping, event/revision key, fingerprint. | Canonicalization version and event identity. |
| Inbox conflict | DB UNIQUE, locks/transactions, canonical field diff. | First payload ref, conflicting ref, reason code. |
| Pre-current upsert | Source/entity revision, mandatory DQ rules, suppression. | Rule verdicts, source snapshot, prior version. |
| Pre-publish | Expected source manifest, record decision, product gates. | Run manifest, decision ID, approvals. |
| Pre-external effect | Business operation ledger, provider token, usage rights. | Stable effect key, fingerprint, external reference. |
| On retry/backfill | Replay scope, policy version, source identity, erasure checks. | Backfill run, old/new snapshots, audit trail. |

### 21.3. Retrying Bad Data Does Not Improve Quality

If a defective payload `currency='??'` is redelivered 100 identical times:

~~~text
100 physical delivery attempts
1 logical event identity
1 payload fingerprint
1 validation decision REJECT / QUARANTINE
0 curated records released
0 payment side effects
~~~

Do not inflate `invalid_business_records` to 100 when the metric grain is **logical events**. You may increment `invalid_delivery_attempts` to 100 to alert that the producer is hammering a poison message—just keep the **two denominators separate**.

If the producer switches to `currency='VND'` yet reuses **the exact same event ID and revision** against contract, classify **key–payload conflict**, not "retry fixed the error." Require a new source revision or approved correction flow.

## 22. Backfill, Replay, and Late-Arriving Data

### 22.1. Three Distinct Reruns

| Operation | Example | May business identity change? | What must stay intact |
| --- | --- | --- | --- |
| **Retry** | Broker resends `E-9001/rev1` post-timeout. | **No**. | Same event ID/revision, fingerprint, effect key. |
| **Replay/backfill** | Reprocess October raw after pipeline fix. | **No** for old events. | Same identity/revision, new run ID, zero new side effects. |
| **Correction** | Source confirms true amount is 600,000 not 550,000. | Entity ID stays; **revision increments** per contract. | Provenance of both versions, revalidation, restatement. |

**Run ID is never a business event ID.** A backfill tagged `run_id='BACKFILL-DEC'` must never append that tag to **`logical_event_key`** and trick pipelines into treating historical events as brand-new events.

### 22.2. Out-of-Order Delivery Is Not Automatically a Duplicate

~~~text
10:01 receive entity revision 1
10:02 receive entity revision 3
10:04 receive entity revision 2
~~~

Under a "monotonic, possibly non-contiguous revisions" contract, current state after 10:02 is revision 3. Revision 2 arriving at 10:04 persists in history for source auditing, **without overwriting current state**.

Under a **strict contiguous revision** contract, revision 3 arriving ahead of revision 2 holds in `PENDING_GAP` depending on risk policy. Separate:

- **Valid-time corrections**: updates effective at a distinct business timestamp.
- **Processing-time arrivals**: when the pipeline merely observed the event.
- **Source commits/sequences**: authoritative order guarantees if promised by the source.

Never pick `MAX(received_at)` as "latest truth"—late historical replays would clobber newer data.

### 22.3. Preserving As-Of Evaluations

Suppose Dec 09's report finalized at 08:00. A source sends a fix at 11:00:

~~~text
old_decision:
  as_of = 2026-12-10 08:00 Asia/Ho_Chi_Minh
  completeness_state = MISSING_AT_DEADLINE

new_decision:
  as_of = 2026-12-10 11:30 Asia/Ho_Chi_Minh
  completeness_state = CORRECTED_AFTER_DEADLINE
  current_entity_revision = 2
~~~

Never overwrite `MISSING_AT_DEADLINE` to `ON_TIME` inside the old run. Newer snapshots reflect **improved completeness**, leaving historical **timeliness at deadline** intact.

### 22.4. Backfill and Erasure/Suppression

An older backup may hold emails users later asked to erase or restrict. During replay/backfill:

1. Check the **active suppression registry**, even post-backup restore.
2. Never re-materialize restricted records into curated tables, caches, search indices, or standard quarantine queues.
3. Where policies allow tombstones, store **minimum metadata necessary** to block resurrection under strict access controls.
4. Never cite "idempotency hashes" as justification to retain raw PII forever.
5. Audit erasure/restriction actions and reconcile downstream compliance.

**Idempotency must respect privacy rights**: technically clean replays must never violate erasure mandates.

## 23. Should You Deduplicate with SQL `DISTINCT`?

### 23.1. `DISTINCT` Works Only Within Exact Scope

`SELECT DISTINCT` aids profiling identical copies in **intermediate datasets**. Using it blindly at ingestion fails:

~~~sql
-- ANTI-PATTERN: separate valid orders can share amount and currency.
SELECT DISTINCT customer_id, amount_minor, currency
FROM raw_payment_events;
~~~

Two legitimate payments by the same customer for the exact same amount get **dropped into one row**. Nor does it solve:

- Conflicting payloads under the same event key.
- Newer correction revisions.
- Business operations double-sent to external providers.
- Join fanout.
- Missing source manifests.

### 23.2. Window-Function Dedup Requires Explicit Ordering Rules

Example for **profiling candidates**:

~~~sql
WITH ranked AS (
    SELECT
        receipt_id, tenant_id, source_system,
        source_event_id, source_revision,
        payload_fingerprint, received_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id, source_system,
                source_event_id, source_revision
            ORDER BY received_at, receipt_id
        ) AS receipt_rank
    FROM dq_raw_delivery_attempts
    WHERE source_event_id IS NOT NULL
      AND source_revision IS NOT NULL
)
SELECT *
FROM ranked
WHERE receipt_rank > 1
ORDER BY tenant_id, source_system,
         source_event_id, source_revision, receipt_rank;
~~~

**This lists only the 2nd+ receipts per key**, proving neither exact retry equivalence nor error status. Before discarding, compare **`payload_fingerprint` and `canonicalization_version`**, flag conflicts, and identify corrections. Ordering by `received_at` never proves the first arrival was right.

### 23.3. Why Avoid `MAX(updated_at)` Everywhere?

If a producer clock runs 10 minutes fast, an older version carries a higher `source_updated_at` than the true newer fix. During backfill, old events also receive newer `ingested_at` stamps. Unverified timestamp "last-write-wins" **breaks accuracy and consistency**.

Rely on timestamps only when contracts guarantee clock trust and conflict rules. When unsure, route to **`CONFLICT_REVIEW`** instead of guessing a survivor.

## 24. Monitoring Duplicates and Idempotency Health

### 24.1. Metrics Table

| Metric | Numerator/denominator or unit | What it alerts on |
| --- | --- | --- |
| `physical_delivery_count` | Receipt IDs in window. | True transport volume including retries. |
| `distinct_logical_event_versions` | Valid `tenant/source/event ID/revision` tuples. | Distinct ingested event versions. |
| `exact_retry_receipt_rate` | Exact retry receipts / classified physical receipts. | Producer/broker redelivery spikes. |
| `key_payload_conflict_count` | Event identities with >1 conflicting canonical payload. | Idempotency contract breaches. |
| `invalid_identity_count` | Receipts missing/malformed keys per contract. | Untrusted producer identity supply. |
| `duplicate_business_effect_count` | Operations confirmed executing side effects >1 time. | Critical severity; never hide inside retry rates. |
| `event_inbox_check_error_count` | Attempts unable to reach/verify inbox store. | Fail-open exposure; track circuit breakers/holds. |
| `pending_inbox_age_p95` | p95 age of `PENDING/VALIDATING` events. | Stuck workers, stale leases, backlogs. |
| `quarantine_unique_cases` | Open cases per event identity/version. | Owned conflict backlog. |
| `quarantine_retry_attempts` | Redeliveries exceeding retry caps. | Poison messages or producer loops. |
| `current_row_uniqueness_violations` | Business keys with >1 current row in serving layer. | Broken uniqueness in serving data. |
| `stale_revision_count` | Arrivals older than current entity revision. | Out-of-order/late deliveries; not auto-errors. |
| `entity_revision_conflict_count` | Same entity revision with conflicting payloads. | Source ordering/contract defects. |
| `consumer_inbox_duplicate_count` | Already-seen outbox messages at consumers. | Redeliveries or publisher retries. |
| `unknown_external_effect_age` | Age of `UNKNOWN_EFFECT` operations. | Unconfirmed money/effect uncertainty. |
| `decision_coverage_pct` | Logical event versions with decisions / expected logical event versions. | Ensures unprocessed items never vanish. |
| `required_source_manifest_coverage` | Complete sources / expected registered sources. | Catches completely silent sources. |
| `replay_side_effect_violation_count` | Verified extra side effects spawned during replays. | Measures idempotency invariant breaches. |
| `timeliness_breach_count` | Events missing readiness SLAs. | Retries/backfills must never rewrite past SLAs. |

Never publish a grainless "duplicate rate." Always state whether you measure:

- **duplicate deliveries** over physical receipts;
- **logical duplicates/conflicts** over event identities;
- **duplicate current rows** over business entity keys;
- **duplicate side effects** over business operations.

These rates **cannot substitute for one another**.

### 24.2. Materiality-Aware Thresholds

- Even **one confirmed `double-charge`** triggers an immediate **critical incident**.
- A 5% jump in exact retries may point to broker/network flakiness—investigate reliability **without deleting raw history**.
- Same-key payload conflicts spiking post-deploy indicate schema/revision drift—inspect deployments and proof.
- Spikes in inbox `CHECK_ERROR` signal measurement blindness—never confuse falling rejection numbers with healthier data.
- Growing quarantine backlogs plus retry counts signal **poison-message loops**, even when `ACCEPT` counts remain high.
- Silent mandatory sources must trigger expected-manifest alerts.

Thresholds require **owner approval** calibrated to source criticality, observation window, sample size, false-alarm cost, and business consequences.

### 24.3. SQL: Surfacing Completely Silent Sources

Suppose `ORDER_API` and `BANK_SETTLEMENT` are **mandatory** in this window. The CTE below illustrates an expected-source registry; production should read a versioned schedule contract:

~~~sql
WITH expected_sources(tenant_id, source_system) AS (
    VALUES
        ('A', 'ORDER_API'),
        ('A', 'BANK_SETTLEMENT')
),
received AS (
    SELECT
        tenant_id, source_system,
        COUNT(*) AS physical_receipts
    FROM dq_raw_delivery_attempts
    WHERE received_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND received_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
    GROUP BY tenant_id, source_system
)
SELECT
    e.tenant_id, e.source_system,
    r.physical_receipts,
    CASE
        WHEN r.source_system IS NULL
            THEN 'NO_RECEIPTS_OBSERVED'
        ELSE 'RECEIPTS_OBSERVED_NOT_NECESSARILY_COMPLETE'
    END AS preliminary_state
FROM expected_sources AS e
LEFT JOIN received AS r
  ON r.tenant_id = e.tenant_id
 AND r.source_system = e.source_system;
~~~

**Never call `NO_RECEIPTS_OBSERVED` "0 invalid events."** Expecting sources with no arrivals may mean `PENDING` before deadline, `MISSING_MANIFEST` after deadline, or legitimately **0 events** certified by an explicit empty manifest. Check manifests/watermarks/business calendars before concluding.

### 24.4. Deduplication Bugs Can Inflate DQ Scores

If a producer drops 100 events yet resends 100 older events, **raw receipt count still reaches 1,000**. Comparing raw receipts to expected count falsely claims 100% completeness, while **logical unique event count** actually lacks 100 events.

Conversely, removing duplicate receipts drops curated rows **down to true grain**—not a completeness failure. Measure against **expected logical IDs/manifests**, never raw delivery counts.

## 25. Operational and Security Risks

### 25.1. Who Issues Idempotency Keys?

Clients often send an `Idempotency-Key` API header. Blindly trusting arbitrary keys risks:

- Client A accidentally/maliciously reusing Client B's key and hijacking B's outcome.
- Attackers flooding millions of random keys to exhaust storage.
- Leaking PII/secrets embedded inside keys into logs.
- Returning cached responses when different payloads arrive under the same key.

Enforce tenant/principal namespacing, authentication, rate/quota limits, character/length validation, bounded TTLs, payload binding/fingerprints, and audits. Never trust payload `tenant_id` over authenticated credentials.

### 25.2. Recovering Deduplication State Cleanly After Restores

If backups restore curated tables while losing inbox/outbox/operation ledgers, replays can:

- Re-emit outbox events for already-completed operations.
- Lose track of whether external payments already executed.
- Forget already-reviewed conflict cases.
- Overwrite current state with stale revisions.

Disaster recovery drills must verify **cross-store consistency**, reconcile durable business ledgers, and test sample replays safely. **Restoring a DB backup does not automatically preserve idempotency invariants.**

### 25.3. Tension Between Idempotency Retention and Privacy Erasure

Retaining fingerprints forever creates privacy/compliance risks; purging keys too early lets replays duplicate side effects. Design **minimum legally compliant retention/tombstones**, blocking PII reappearance while monitoring key expiry horizons.

No universal "keep every hash forever" rule fits every domain.

## 26. Boundary and Concurrency Test Suite

For idempotency, **unit tests alone are insufficient**. Run transactional tests against a real database with **multiple concurrent workers**, inject crashes at varied steps, and verify **business outcomes** rather than HTTP status codes.

| Case | Input/scenario | Expected outcome |
| --- | --- | --- |
| **T01** | First arrival of valid `E1/rev1`. | Single inbox identity persisted; runs mandatory checks. |
| **T02** | Redelivery of `E1/rev1` with new receipt ID, same fingerprint. | `EXACT_RETRY`; zero extra logical rows/side effects. |
| **T03** | Same existing receipt ID resent with different fingerprint. | `RECEIPT_ID_CONFLICT`; never ignored by `ON CONFLICT`. |
| **T04** | Same `E1/rev1` with changed amount and different canonical fingerprint. | `KEY_PAYLOAD_CONFLICT`; quarantined keeping both refs. |
| **T05** | Same order receives valid revision 1 → 2 advance. | `NEW_REVISION`, revalidated; not treated as retry. |
| **T06** | Entity revision 3 already current when revision 2 arrives. | `STALE_REVISION`; retain history, hold current at rev3. |
| **T07** | Two distinct event IDs claim the same entity revision with different payloads. | `ENTITY_REVISION_CONFLICT`; never pick last received. |
| **T08** | Contiguous revisions required; rev3 arrives while rev2 missing. | `PENDING_GAP` per contract; never skip rev2. |
| **T09** | Same order receives CREATED, PAID, SHIPPED. | Three distinct valid event types; never dedup by order ID. |
| **T10** | Same customer places two independent orders of equal amount. | Two valid operations; never `DISTINCT` by customer/amount. |
| **T11** | Tenants A and B both emit `event_id='123'`. | Isolated namespaces; tenant B preserved intact. |
| **T12** | POS and APP both emit event ID `'123'` for unrelated events. | Source namespace prevents false duplicates. |
| **T13** | Source sends NULL event ID. | `INVALID_IDENTITY`; never collapse all NULLs into one event. |
| **T14** | JSON objects share exact semantics with differing whitespace/key order. | Canonical fingerprints match. |
| **T15** | Equal numeric amounts in VND vs. USD. | Fingerprints differ; never merged as equivalent payloads. |
| **T16** | Timestamps `01:00Z` and `08:00+07` representing identical instants. | Canonical UTC fingerprints match when semantics align. |
| **T17** | Absent field vs. explicitly cleared field. | Distinguished per schema; different fingerprints when meanings differ. |
| **T18** | Canonicalization v1 vs. v2 yield differing digests. | Never call conflict without reconciling versions. |
| **T19** | Email hashes surfaced on public dashboards. | Blocked under PII/dictionary-attack policy. |
| **T20** | Two workers concurrently insert the same event key. | UNIQUE yields 1 inbox row; loser compares fingerprint under lock. |
| **T21** | First worker inserts then rolls back while second blocks on conflict. | Second worker proceeds cleanly as first-seen; no lost event. |
| **T22** | DB commits local effect, then broker ACK fails. | Redelivery hits consumer inbox UNIQUE; side effect stays singular. |
| **T23** | Outbox publishes then crashes pre-mark `delivered`. | Re-emits identical outbox ID; consumer absorbs cleanly. |
| **T24** | Payment provider times out on capture call. | `UNKNOWN_EFFECT`; reconcile rather than assuming failure. |
| **T25** | Payment retry mints a fresh idempotency token. | Test catches double-charge risk; policy forbids token rotation. |
| **T26** | Two distinct message IDs target the same business operation key. | Operation ledger flags duplicate-effect risk. |
| **T27** | 1-day cache TTL vs. 90-day historical backfill. | Durable ledger/UNIQUE still blocks duplicate business effects. |
| **T28** | Curated restored without consumer inbox. | Reconciliation mandatory pre-replay; never trust partial state blindly. |
| **T29** | One event received physically 10 times. | Receipt audit = 10; logical event = 1; exact retries = 9. |
| **T30** | Mandatory source sends zero messages. | Expected registry alerts missing/pending; never "0 defects." |
| **T31** | COMPLETE source submits explicit empty manifest. | Valid 0 events; avoid false `0/0` rate noise. |
| **T32** | Poison message retries 100 times with same id/revision. | One quarantine case with attempt history, not 100 cases. |
| **T33** | Reviewed conflict sees another conflicting payload arrive. | Reopen/attach evidence cleanly instead of auto-releasing. |
| **T34** | Approved user erasure vs. old backup replay. | Suppression holds; PII never resurrects. |
| **T35** | Valid correction bumps revision alongside changed active policy. | New run/snapshot/policy decision; retain old decision. |
| **T36** | Backfill run ID differs while source event keys stay identical. | Deduplicate by event key without cloning logical events. |
| **T37** | Old event ingested late carries fresh receive timestamp. | Current state stays un-reverted; timeliness logs late arrival accurately. |
| **T38** | Amount shifts via currency scale fix without bumping revision. | Flag payload conflict/contract violation; never overwrite by `updated_at`. |
| **T39** | `orders × order_items` join produces multiple rows per order. | Diagnose join fanout and fix grain; never mislabel as event retries. |
| **T40** | `COUNT(DISTINCT fingerprint)` over NULL fingerprints. | Track missing identities/fingerprints separately; never treat NULLs as matches. |
| **T41** | Verified 1-in-1,000,000 duplicate business side effect. | Critical consequence gate triggers regardless of tiny rate. |
| **T42** | Inbox store hits `CHECK_ERROR` and code tries to fail-open. | Block publish/effects; retry checker and escalate if persistent. |
| **T43** | Duplicate receipt ID arrives carrying altered payload. | Check existing receipt identity/fingerprint; never ACK blindly. |
| **T44** | Same key/hash sees inbox stuck in `VALIDATING`. | `RETRY_IN_PROGRESS`/lease takeover without firing side effects. |
| **T45** | Worker clock drifts 10 minutes while checking local `lease_expires_at`. | Enforce DB time/fencing tokens to stop split ownership. |
| **T46** | `ON CONFLICT DO NOTHING` swallows differing payload. | 0 rows inserted must never return exact retry; raise conflict. |
| **T47** | Existing quarantine case receives same conflicting receipt on retry. | Counter stays unchanged via unique receipt ledger. |
| **T48** | Current PK holds while flawed entity matching yields two entity IDs. | Audit business equivalence/reconciliation; PKs alone do not prove business uniqueness. |
| **T49** | Curated upsert no-ops yet outbound email still fires. | Notification operation ledger/outbox prevents double sending. |
| **T50** | Suppression arrives between ACCEPT decision and outbox publish. | Re-verify rights at publish boundary; hold restricted output. |

### 26.1. Minimum Concurrency Tests

**Test 1 — same key/same payload, two transactions**

~~~text
T1: begin, insert inbox E-9001/rev1 (uncommitted)
T2: begin, attempt insert inbox E-9001/rev1
T1: commit
T2: hits conflict, locks/reads existing, sees matching fingerprint
EXPECTED:
  COUNT(inbox keyed E-9001/rev1) = 1
  business current row count advances by at most 1
  outbox command count for that decision = 1
~~~

**Test 2 — same key/different payload**

~~~text
T1: insert E-9001/rev1 hash F1, commit
T2: insert E-9001/rev1 hash F2, ON CONFLICT zero rows
T2: SELECT FOR UPDATE -> F1 != F2
EXPECTED:
  inbox preserves F1
  payload F2 routes to conflict evidence/quarantine
  current never overwritten by F2
  zero extra side effects
~~~

**Test 3 — duplicate external operation**

~~~text
Message A: event E-9001, operation PAY-4001
Message B: event E-9002, operation PAY-4001
EXPECTED:
  2 distinct event inbox identities may exist
  business-effect ledger holds at most 1 PAY-4001
  if payloads diverge -> OPERATION_PAYLOAD_CONFLICT
  if provider times out -> UNKNOWN_EFFECT then RECONCILE
~~~

**Test 4 — crash/restart**

~~~text
FIRST ATTEMPT: commit decision + outbox, crash pre-broker ACK
RESTART: same event re-read
EXPECTED:
  event inbox returns prior state
  outbox ID stays identical
  consumer inbox absorbs redelivery with zero duplicate effects
~~~

**Test 5 — out-of-order and backfill**

~~~text
CURRENT rev3
REPLAY rev1 and rev2 in a new backfill run
EXPECTED:
  full history/provenance intact
  current remains rev3
  no stale payment operations triggered
  historical as-of SLAs never rewritten to ON_TIME
~~~

### 26.2. Evidence to Assert on Passing Tests

- **Data constraints:** exact row counts per PK/unique keys, retained fingerprints, and quarantine case counts.
- **Conservation:** \(physical\_receipts = first\_seen + exact\_retries + conflicts + invalid\_identity + \dots\) once classification partitions deliveries mutually exclusively.
- **Side effects:** exact counts of payment captures, emails, or business ledger entries per operation key.
- **Workflow state:** decision verdicts, retry counts, backoff, and safe resumption.
- **Reproducibility:** identical inputs/policies/snapshots yield identical decision and outbox event IDs.
- **Safety:** tenant isolation, suppression precedence, raw/quarantine ACLs, and zero PII leaks in logs.

Never assert HTTP 200/201 alone; APIs can return success while double-firing side effects or dropping source records.

## 27. Hands-On Scenarios

### Scenario A — Counting Duplicates at the Right Grain

A batch records these deliveries:

| Group | Physical deliveries | Characteristics |
| --- | ---: | --- |
| A | 1,000 | 1,000 valid new event identities. |
| B | 4 | Redeliveries of 4 identities from A, unchanged fingerprints. |
| C | 1 | Same key/revision as an event in A, differing fingerprint. |
| D | 1 | Valid correction revision 2 for an order in A. |

**Questions:**

1. How many physical deliveries occurred?
2. How many **event identities/versions** exist assuming the correction verifies valid?
3. If the correction updates one order in A, how many current business order rows may exist?
4. Calculate exact retry rate and payload conflict rate over **physical deliveries**.
5. Can you use \(\#\mathrm{physical}\) as paid order count to sum revenue?
6. If a business payment captures twice via two different event IDs, does event inbox uniqueness catch it?
7. If current row count equals 1,000, does that prove zero double-charges occurred?

### Scenario B — Two Workers and Same-Key Payload Conflict

Two workers process `(A, ORDER_API, E-9001, rev1)`:

~~~text
W1 receives hash H1; begins transaction, INSERTs inbox
W2 receives hash H2; also INSERTs inbox
W1 COMMITs
W2 hits UNIQUE conflict
~~~

**Questions:**

1. If H1=H2, what must W2 do? May it INSERT into curated again?
2. If H1≠H2, how should it classify? May it run `ON CONFLICT DO UPDATE SET payload_hash=H2`?
3. Why is `SELECT EXISTS` outside a transaction insufficient?
4. If W1 ROLLBACKs pre-commit, can W2 become first-seen?
5. If W1 committed the inbox row yet had not finished validation, what distinction must W2 handle?
6. Name at least five invariants integration tests must assert.
7. If a raw receipt ID already exists yet a retry arrives with a different payload, what check is missing?

### Scenario C — Payment Provider Timeout

Producer sends `CAPTURE_PAYMENT` for operation `PAY-4001`, amount **500,000 VND**. Local ledger entry persists, the provider receives the command, and the HTTP response times out. Later, two retry messages arrive from other services carrying **different event IDs** yet all representing `PAY-4001`.

**Questions:**

1. Should local state move to `FAILED_FINAL` or `UNKNOWN_EFFECT`?
2. May you call the provider immediately with a **fresh idempotency key**?
3. What unique key is needed on the **business-effect ledger**?
4. If two requests share an operation key yet one says 500,000 VND and the other 600,000 VND, what must happen?
5. What do outbox and consumer inbox solve, and what do they leave unsolved?
6. If a provider expires idempotency tokens quickly, what safe recovery pattern works?
7. When a payment genuinely captured twice, does deleting one duplicate event row resolve the impact?

### Scenario D — Corrections and Backfill Days Later

An order receives revisions:

~~~text
2026-12-08 09:00: receive O-1001 rev1 amount=500000
2026-12-09 10:00: receive O-1001 rev3 amount=600000
2026-12-10 11:00: receive O-1001 rev2 amount=550000
2026-12-20 08:00: historical backfill job replays rev1, rev2, rev3
~~~

**Questions:**

1. After Dec 09, which revision holds current state if the source permits skipping gaps?
2. When revision 2 arrives on Dec 10, may it overwrite current?
3. May the backfill job alter event IDs by prepending `BACKFILL-RUN-ID`?
4. If revisions 2 and 3 carry distinct `source_event_id`s yet target the same payment operation, what control applies?
5. If the source contract mandates contiguous revisions, how does receiving rev3 before rev2 change handling?
6. If a user requested data erasure prior to Dec 20, what must the replay do?
7. If rev2 arrived past deadline, may historical snapshots rewrite its timeliness to `ON_TIME`?

### Scenario E — Architecting a 24/7 Pipeline

A platform spans 30 tenants and 10+ sources across streaming and backfill—handling broker retries, corrections, multiple replicas, and customer notification APIs. Some sources lack stable event IDs, and several transactions carry high legal stakes.

**Questions:**

1. Propose **keys** (with explicit namespaces) for receipts, logical events, current business rows, decisions, outbox, and external operations.
2. How do you handle producers lacking stable retry identities?
3. Where do UNIQUE constraints, transactions, `FOR UPDATE`, and consumer inboxes belong?
4. Define policies for exact retry, same-key conflict, new revision, checker outage, provider timeout, and suppression.
5. Propose eight metrics with **explicitly defined denominators**.
6. Design at least six concurrency/crash/replay test scenarios.
7. Explain why saving an inbox row once **still fails** to guarantee an email sends only once.
8. How do you detect completely silent sources even when every received event passes (`ACCEPT`)?
9. How do you prevent spawning duplicate quarantine cases when a poison message retries endlessly?

## 28. Suggested Answers and Self-Check Guide

### Answers A — Separating Physical and Logical Counts

1. **1,006 physical deliveries**.
2. **1,001 event identities/versions**: 1,000 new events + 1 new correction revision. Four exact retries and one same-key payload conflict create **zero** newly accepted event identities.
3. Since A holds 1,000 distinct orders and D merely updates one of them, current rows can remain **1,000 business rows**.
4. Exact retry rate \(=4/1,006\approx\mathbf{0.398\%}\). Payload conflict rate \(=1/1,006\approx\mathbf{0.099\%}\). Both measure **over physical deliveries**, not business operation defect rates.
5. **No.** Physical counts double-count retries/conflicts; revenue must aggregate valid business entities/payments, never raw receipts.
6. **Insufficient.** Two different event IDs can still trigger the same business operation. Maintain a ledger keyed by `(tenant, operation_type, operation_id)` with fingerprints and reconciliation.
7. **No.** Uniqueness in current tables cannot verify an external provider charged only once; reconcile the business-effect ledger and authoritative provider reports.

### Answers B — Unique Constraints and Locks

1. If H1=H2, W2 sees `EXACT_RETRY`; return prior outcome or in-progress status **without inserting curated rows or new outbox side effects**.
2. If H1≠H2, classify **`KEY_PAYLOAD_CONFLICT`**. Never overwrite the inbox hash with the late arrival; quarantine and keep both evidence refs.
3. Two workers both read "not found" before either writes; enforce DB UNIQUE constraints inside transactions rather than `SELECT EXISTS` alone.
4. **Yes.** If W1 rolls back, W2 can cleanly become first-seen per database semantics.
5. W2 must separate `VALIDATING/PENDING/CHECK_ERROR` from finalized `ACCEPTED/REJECTED/QUARANTINED` rather than mistaking row existence for completed validation.
6. Examples: one inbox row/key, one accepted canonical fingerprint, one decision/version, at most one curated current row/key, one outbox event/decision, zero duplicate side effects, complete physical receipt audit.
7. Compare existing receipt's **identity, fingerprint, and raw reference** against the incoming payload; differing payloads sharing a receipt ID signal a conflict, never a silent ACK.

### Answers C — Unknown External Effects

1. **`UNKNOWN_EFFECT`** pending provider proof; timeouts never prove non-execution.
2. **No.** New keys risk executing a second charge. Poll provider status by operation/token and reconcile.
3. Example `PRIMARY KEY(tenant_id, operation_type, business_operation_id)`, paired with request fingerprint and external provider reference.
4. **`OPERATION_PAYLOAD_CONFLICT`**, hold/quarantine and investigate source; forbid reusing one payment operation across differing amounts.
5. Outbox guarantees atomic **local decision + event**, and consumer inbox stops applying **the same event ID** twice locally; neither automatically protects against two distinct event IDs sharing one business operation or resolves external `UNKNOWN_EFFECT`.
6. Reconcile against authoritative provider settlement/capture/refund reports, using audited manual resolution when uncertain—never auto-retry with fresh tokens.
7. **No.** Double charges require financial investigation/refunds/adjustments plus downstream cleanup; deleting a duplicate row merely hides evidence.

### Answers D — Valid Corrections and Data Rights

1. Under non-contiguous monotonic revision rules, current post-Dec 09 is **rev3**.
2. **No**. Late rev2 persists in history/time audits without reverting current rev3.
3. **No.** Backfill run ID is **processing metadata**, never mutating original event identities.
4. Enforcing a business operation ledger/idempotency token keyed by **operation ID** distinguishes event revisions from real payment executions.
5. Flag `PENDING_GAP`/reconcile whenever rev3 arrives ahead of missing rev2 per contract rather than skipping rev2 blindly.
6. Query the active suppression/erasure registry so replay never restores PII from raw/backups into curated state or side effects; keep minimal permitted tombstones if needed.
7. **No.** Late corrections raise completeness on newer snapshots without falsifying historical deadline/as-of timeliness metrics.

### Answers E — End-to-End Architecture

1. Examples: receipt `receipt_id`; event `(tenant, source, event_id, revision)`; current `(tenant, source, business_entity_id)`; decision `(event identity, snapshot, policy_version)`; outbox `(decision_id, command_type)`; external operation `(tenant, operation_type, operation_id)`.
2. Require producers to adopt stable IDs. Meanwhile use grounded registry/source reconciliation and route unverifiable inputs to `KEY_UNTRUSTED/QUARANTINE` rather than fuzzy-deduping high-stakes transactions by amount/timestamp.
3. Put UNIQUE/PK on inbox, current, quarantine cases, decision/outbox, consumer inbox, and effect ledgers; use transactions/`FOR UPDATE` for same-key payload checks; write outbox atomically with decisions; pair local consumer effects atomically with inbox claims.
4. Exact retry returns prior verdict; same-key conflict quarantines; new revision revalidates/upserts by version; checker outage yields `CHECK_ERROR/HOLD`; provider timeout enters `UNKNOWN_EFFECT/RECONCILE`; suppression blocks reprocessing/release.
5. Examples: `physical_delivery_count`, `exact_retry_count / classified physical receipts`, `conflicting_event_identities / evaluated identities`, `invalid_identity_count`, `current_duplicate_keys`, `duplicate_side_effect_operations / verified operations`, `pending_inbox_age_p95`, `unknown_external_effect_count`, `required_source_manifest_coverage`, and `decision_coverage`, declaring cohort/grain/as-of.
6. Test concurrent same-key inserts; same-key conflicting payloads; post-commit lost broker ACK; outbox publisher crash; provider timeout; stale revision arrival; replay/backfill; privacy erasure; partial backup restore; poison-message retry loops.
7. Emailing crosses **an external database boundary**. Workers can crash between sending mail and marking `sent`. Enforce notification operation keys, deterministic outboxes, consumer/provider idempotency, and reconciliation.
8. Join **expected sources/windows** from an approved registry outward via `LEFT JOIN` to manifests and arrival states—never start solely from received events.
9. Key quarantine cases uniquely by event identity/revision/policy; audit each receipt once; cap retries with backoff, owners, and SLAs—never auto-release.

## 29. Pre-Production Checklist

### Identity and Contracts

- [ ] Producer provides retry-stable source event IDs with clear tenant/source namespaces.
- [ ] Source revisions and business entity revisions follow clear ordering semantics.
- [ ] Business operation keys **stay distinct** from event IDs whenever one operation spans multiple events.
- [ ] Canonical fields, NULL semantics, UTC/units, and canonicalization versions are approved.
- [ ] Keys/tables handle corrections, replays, new sources, multi-tenancy, and right-to-erasure.

### Persistence and Concurrency

- [ ] UNIQUE/PK constraints live in authoritative storage, not just pre-insert application checks.
- [ ] Same-key conflicts read back existing records and compare fingerprints under lock/transaction.
- [ ] Receipt attempts and logical events stay counted at distinct grains.
- [ ] State machines block lost updates via leases/fencing tokens under multi-worker load.
- [ ] Quarantine, decisions, and outbox preserve stable identities and audits.
- [ ] Consumer/business-effect ledgers guard side effects rather than relying on one inbox alone.

### Observability and Recovery

- [ ] Expected source registries catch completely silent sources with zero receipts.
- [ ] `PENDING/CHECK_ERROR/NO_DATA` never count as PASS or zero defects.
- [ ] Metrics specify exact grain, numerator/denominator, as-of time, and policy version.
- [ ] Backfills reuse original event identities while keeping old/new snapshots distinct.
- [ ] Provider timeouts enter `UNKNOWN_EFFECT` pending reconciliation.
- [ ] Privacy/suppression checks run at replay and publish boundaries.
- [ ] Concurrency/crash/restore drills verify real business effects end-to-end.

## Takeaways

- **Idempotency is never "deduplicating rows with `DISTINCT`."** It guarantees **reprocessing the exact same logical request produces zero extra business outcomes or side effects**.
- **Receipt ID, event ID/revision, entity ID, operation ID, decision ID, and outbox ID serve distinct purposes.** Mixing grains simultaneously risks double payments and dropping valid corrections.
- **Same key + same canonical fingerprint** means exact retry; **same key + differing fingerprint** signals a conflict whose proof must be retained. **New revisions** enter versioned correction flows rather than dropping as duplicates.
- **PostgreSQL UNIQUE/PK constraints and transactions** guard concurrency; `SELECT before INSERT` and raw `ON CONFLICT DO NOTHING` miss conflicts and fail to verify truth.
- **Current upserts must never regress revisions**, yet one current row never replaces full event history or business-identity reconciliation.
- **Outbox/inbox provide effectively-once guarantees within local boundaries**, not external provider exactly-once. Payments and emails still require **business operation keys, idempotency tokens, and `UNKNOWN_EFFECT` reconciliation**.
- **`CHECK_ERROR/PENDING` never means PASS.** Silent sources must surface via expected registries/manifests—never turn "zero rows" into "zero errors."
- **Retries, replays, backfills, and corrections carry distinct semantics.** Never mint identities from run IDs or ingest timestamps, and never erase historical as-of SLAs.
- **Quarantines must stay idempotent with owners, evidence, versions, and revalidation**, avoiding one case per delivery or expiry-based auto-releases.
- In `DATA_QUALITY`, uniqueness ties directly to **completeness, validity, accuracy, consistency, and timeliness**, guarded through business keys, constraints, traceable decisions, concurrent worker tests, and data-usage policies.
