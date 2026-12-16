# Designing Quarantine Zones and Error Handling Queues

## 1. Why Error Detection Alone Is Insufficient

A **`DATA_QUALITY`** pipeline consumes sales events from a queue, validates schema, completeness, validity, accuracy, consistency, uniqueness, and timeliness, and writes approved data to an analytics warehouse. In one batch, the following appear:

- A `SALE` with a negative amount, **violating the contract**.
- A transaction that cannot be reconciled because the **ledger service returns HTTP 503**.
- An event whose product code is not yet in the catalog because the **catalog arrived late**.
- A record where order and ledger amounts differ, yet it is unclear whether due to bad data or a valid adjustment.
- A message containing a sensitive field on a topic not yet authorized to receive that information.

If the pipeline **drops all** failing records, the system loses data and leaves no evidence for fixes. If it **retries all**, invalid records cannot fix themselves, causing congestion and unbounded cost. If it **writes everything straight to the main table**, downstream consumers ingest substandard data. If it halts the whole batch on one error, valid data flows can be delayed unnecessarily.

That is why we must simultaneously design:

1. **Quarantine zone:** safely holds data not yet permitted into consumption streams, along with reasons and evidence.
2. **Controlled retry queue:** reprocesses failures capable of self-recovery or recovery once dependencies are ready.
3. **Dead-letter queue (DLQ):** retains and routes messages that reached terminal failure or cannot be processed automatically per policy, for authorized investigation/replay.
4. **Manual review lane:** handles conflicts requiring human or authoritative source confirmation.
5. **Accepted path:** releases only data satisfying conditions and carrying durable decision records.

In the **Invalid Data Handling** chapter, the goal is not "fixing every record to look valid", but **auditable routing, preserving raw evidence, protecting sensitive data, tracking resolution progress, and never losing information**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **confirmed deterministic data defects**, **transient system errors**, **inconclusive business conflicts**, **security violations**, and **missing expected data**.
2. Choose appropriately among **quarantine, bounded retry, DLQ, review, or accepted**, rather than using one queue type for everything.
3. Design state machines, idempotency keys, retry leases, timeouts, max attempts, backoff/jitter, acknowledgments, and replays.
4. Store **reason codes, provenance, raw references, evidence, handling states, owners, cutoffs, and policy versions** for re-classification.
5. Practice routing with **PostgreSQL** and **Java 17** on a small dataset containing retry receipts, unarrived events, and multiple error types.
6. Compute metrics with accurate denominators, set SLAs/quality gates, control access/retention, and recover data after fixes.

## 2. Classify Errors Before Choosing a Handling Path

Not every rejected message is **bad data**. Before routing, ask: *Which condition failed? Is there evidence of bad data or merely an unmet dependency? Was the event received or is it absent? Can it be retried safely?*

| Type | Example | Quality state | Suggested routing |
|---|---|---|---|
| **Contract-deterministic error** | `SALE amount < 0`, missing required `customer_id`, incompatible schema. | Corresponding rule **FAIL**, with reason. | **Quarantine** and open source/mapping fix request. |
| **Recoverable dependency error** | Ledger 503, late product catalog, destination timeout. | Dependent rule **NOT_EVALUATED** if inconclusive. | **Retry queue** with limit, timeout, and backoff. |
| **Inconclusive conflict** | Order amount differs from ledger; correction/valid time unclear. | May be **consistency FAIL** under exact contract/snapshot, yet **accuracy root cause unclear**. | **Review/hold**; do not auto-edit one side. |
| **Sensitive data flow violation** | Payload carries forbidden field in topic/public sink. | **Security/policy FAIL**. | **Restricted quarantine**, block raw leaks, alert authorized roles. |
| **Envelope framing/parse failure** | Unparsable bytes; cannot extract event ID. | Ingestion/parse **FAIL**; record-level rules not run. | Raw quarantine by `receipt_id`/transport metadata; never fabricate event ID. |
| **Expected yet unarrived record** | Manifest has `e13`; source has not sent it. | Presence/timeliness may FAIL after SLA; event rules **NOT_EVALUATED**. | **Missing-event monitor**; do not create a DLQ item as if received. |
| **Verified duplicate receipt** | Transport retry with identical `event_id`, version, and payload. | Adds no logical event. | **Idempotent dedupe/ack**, keep receipt lineage. |
| **Same event ID, differing payload** | Two messages with same ID yet different amounts, without valid revision. | Unresolved identity conflict. | **Quarantine conflict**; never pick arbitrarily with `MAX(amount)`. |

**Note:** A rule may return `FAIL` decisively, yet the root cause (**producer bug, source mapping, business semantics**) still needs investigation. Conversely, HTTP 503 proves only that a dependency failed to respond; it does not prove the financial record is wrong.

### 2.1. Permanent, Transient, Ambiguous, and Security

- **Permanent until corrected:** input violates contract; retrying the exact payload under the same rule/version will not help.
- **Transient/retryable:** dependency unready, timeout, or rate limit; has recovery conditions and a deadline.
- **Ambiguous/review-required:** requires source of truth, change history, documents, or owner decision.
- **Security-sensitive:** access-control and retention rules may be stricter than ordinary quarantine.

**"Permanent" is a property of the same data and current policy**, not meaning it can never be fixed. When a producer sends a correction or a data owner approves a new rule version, the system can **re-evaluate** via a new run while keeping the old decision trail.

### 2.2. Quarantine Differs from DLQ, Retry, and Review

| Component | Primary role | Inputs | Possible outputs |
|---|---|---|---|
| **Quarantine store** | Isolates ineligible records and retains structured evidence. | Rule FAIL, parse FAIL, conflicts, safety violations. | Manual fix, correction, versioned replay, hold/reject per retention. |
| **Retry queue** | Waits for transient conditions to recover and retries. | Retryable transient errors with remaining attempts. | ACCEPTED, further retry, DLQ on exhaustion, or reclassify. |
| **DLQ** | Marks terminally failed messages for automation with evidence. | Max attempts, poison messages, unsupported delivery paths per policy. | Investigation, corrective deployment, controlled redrive. |
| **Review queue** | Requests authoritative decisions before writing canonical data. | Value conflicts, identity ambiguity, waiver requests. | VERIFIED, corrected/rejected, quarantine, replay. |
| **Accepted/outbox** | Releases only after passing gates. | Validated, idempotency locked. | Commit canonical event and controlled downstream delivery. |

An organization can use the **same storage platform** for quarantine and DLQ, provided it separates **semantics, ownership, access, TTL, reasons, and allowed actions**. In this lesson, **quarantine** is a data-quality protection state, whereas **DLQ** is the terminal lane of an automated retry workflow or transport layer. Never equate "message in DLQ" with "payload proven wrong".

## 3. End-to-End Architecture Design

```mermaid
flowchart TD
    A["Source / broker / CDC"] --> B["Durable ingress + receipt log"]
    B --> C["Preflight envelope + idempotency + schema"]
    C --> D{"Classify"}
    D -->|"Passes rules and policy"| E["ACCEPTED + transactional outbox"]
    D -->|"Data contract error"| F["QUARANTINED + evidence"]
    D -->|"Transient error"| G["RETRY_SCHEDULED"]
    D -->|"Needs business decision"| H["REVIEW_PENDING"]
    D -->|"Sensitive / violates security policy"| I["RESTRICTED_QUARANTINE"]
    G --> J["Lease / backoff / attempt audit"]
    J --> K{"Retry"}
    K -->|"Recovered"| E
    K -->|"Still retryable"| G
    K -->|"Expired / max attempts"| L["DLQ_EXHAUSTED"]
    K -->|"New deterministic error"| F
    F --> M["Owner fix / correction / approval"]
    H --> M
    I --> N["Security owner + restricted workflow"]
    L --> M
    M --> O["Versioned replay + re-evaluate"]
    O --> C
    E --> P["Consumer / canonical store"]
    B --> Q["Manifest + coverage metrics"]
    F --> Q
    G --> Q
    H --> Q
    I --> Q
    L --> Q
    E --> Q
```

### 3.1. Separating Control Plane and Data Plane

The **data plane** carries raw messages, normalized records, accepted outputs, and payload artifacts. The **control plane** records event IDs, routes, attempts, reasons, owners, deadlines, leases, evidence references, and policy versions. Separation helps:

- Keep raw PII or sensitive financial payloads out of ordinary dashboards/notification queues.
- Mutate state via a transactional control record while payloads stay in an encrypted, access-controlled object store.
- Apply distinct TTL/retention policies to payloads and metadata.
- Track statuses without decrypting every payload.

This separation does not require two distinct software products; it is a **boundary of responsibility and security**.

### 3.2. Components and Responsibilities

| Component | Responsibility | Required invariants |
|---|---|---|
| Ingress adapter | Receives receipts, inspects transport envelopes, writes durable receipts. | Never ACK success before decisions are durable. |
| Envelope parser | Extracts source, event ID/version, schema ID, payload digest, tenant. | Parse failures still preserve receipt ID and raw reference. |
| Idempotency registry | Resolves true retries; detects same ID with differing payloads. | Never auto-merge conflicts into one event. |
| Rule evaluator | Evaluates versioned completeness/validity/consistency/accuracy. | Outcomes are `PASS/FAIL/NOT_EVALUATED` with reasons. |
| Error router | Chooses quarantine, retry, review, or accepted. | Routing uses **versioned policies**, failing closed. |
| Quarantine store | Stores error manifests, evidence, and safe raw refs. | Never loses links to source/cutoff. |
| Retry scheduler/worker | Backoff, leases, attempts, and timeouts. | Bounded retries, idempotent delivery, no concurrent duplicate claims. |
| DLQ/redrive controller | Receives exhausted jobs and authorizes redrives. | No infinite loops between retry and DLQ. |
| Review service | Assigns owners, approvals, corrections, bounded waivers. | Backed by evidence and separation of approver roles when needed. |
| Transactional outbox | Publishes accepted states and downstream changes. | No lost committed events or duplicate logical emissions after crash. |
| Metrics/alerts | Coverage, backlog, retry storms, SLAs, root causes. | Clear denominators; never treat missing data as PASS. |

### 3.3. ACK, Commit, and Failures Between Two Systems

For a consumer reading a broker and writing a database:

1. Receive message with `transport_receipt_id`, headers, and raw bytes reference.
2. In **one database transaction** where possible, store receipt/idempotency marker, routing decision, and record/quarantine/retry job or outbox entry.
3. Commit successfully **before ACKing offset/message** to the broker.
4. If the process crashes **after DB commit, before ACK**, the broker may redeliver. The registry must recognize the receipt/event as already processed and **create no second logical event**.
5. If DB commit fails, do not ACK; broker redelivers and idempotency handles retry.

This design targets **at-least-once + idempotency**. Do not promise "end-to-end exactly-once" when database, broker, and external services do not share a transaction; use transactional outbox, inbox dedupe, and consumer idempotency to achieve **exactly-once logical effect** within defined boundaries. ACKing before committing risks losing data on crashes.

## 4. State Machine and Transition Contracts

Explicit states prevent an event from simultaneously being accepted and sitting uncontrolled in a retry queue.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> ACCEPTED: Rule PASS + gates
    RECEIVED --> QUARANTINED: Data contract FAIL
    RECEIVED --> REVIEW_PENDING: Unresolved conflict
    RECEIVED --> RETRY_SCHEDULED: Transient dependency
    RECEIVED --> SECURITY_QUARANTINE: Restricted data
    RETRY_SCHEDULED --> RETRY_LEASED: Worker claim
    RETRY_LEASED --> ACCEPTED: Recovery + validation
    RETRY_LEASED --> RETRY_SCHEDULED: Retryable + budget
    RETRY_LEASED --> DLQ_EXHAUSTED: Deadline/attempt limit
    RETRY_LEASED --> QUARANTINED: Deterministic rule FAIL
    QUARANTINED --> REPLAY_REQUESTED: Authorized correction
    REVIEW_PENDING --> REPLAY_REQUESTED: Approved decision
    SECURITY_QUARANTINE --> REPLAY_REQUESTED: Security-approved handling
    DLQ_EXHAUSTED --> REPLAY_REQUESTED: Authorized redrive
    REPLAY_REQUESTED --> REEVALUATING: New run/version
    REEVALUATING --> ACCEPTED: PASS + gates
    REEVALUATING --> QUARANTINED: Still invalid
    REEVALUATING --> RETRY_SCHEDULED: Transient
    REEVALUATING --> REVIEW_PENDING: Still ambiguous
    ACCEPTED --> [*]
```

**Note:** This state machine describes the state **of one decision in one run/version**. After correction or redrive, create a **new attempt/evaluation record** linked to the old decision rather than deleting history and pretending `FAIL` never happened.

### 4.1. Conditional Transition Table

| From | To | Condition | What never to do |
|---|---|---|---|
| RECEIVED | ACCEPTED | Envelope, rules, and quality gates pass. | Bypass gates still `NOT_EVALUATED` required by consumer. |
| RECEIVED | QUARANTINED | Deterministic FAIL logged with evidence. | Infinitely retry same payload/rule. |
| RECEIVED | RETRY_SCHEDULED | Retryable error, deadline/budget remaining. | Retry immediately without backoff when service is down. |
| RETRY_SCHEDULED | RETRY_LEASED | Worker holds exclusive lease with token/version. | Let two workers both mark a job "done" without idempotency. |
| RETRY_LEASED | ACCEPTED | Re-evaluated rules PASS, output commits. | Mark ACCEPTED just because API returned 200 without committing. |
| RETRY_LEASED | DLQ_EXHAUSTED | Max attempts/deadline reached or poison policy. | Delete payload/evidence after moving to DLQ. |
| REVIEW_PENDING | REPLAY_REQUESTED | Authorized decision with evidence. | Pick an arbitrary value just to close a ticket. |
| QUARANTINED | REPLAY_REQUESTED | Approved correction/contract change exists. | Overwrite raw and flip to PASS on the old run. |

### 4.2. Terminal vs. Nonterminal Is Not Identical to "Success/Failure"

`ACCEPTED` ends **successful logical processing**. `QUARANTINED` or `DLQ_EXHAUSTED` may end **automated retries temporarily**, yet still carry operational, retention, and owner-review obligations. `MISSING_EXPECTED` is not a state of a received message; it is a **manifest coverage gap** created only in the population monitoring layer.

### 4.3. Prioritizing Security and Correctness Checks

When one event exhibits multiple signals:

1. **Security policy** must stop data propagation first.
2. **Envelope/identity conflicts** must be handled so raw receipts are never mis-merged.
3. **Contract failures** must not be bypassed for downstream retry.
4. **Transient dependencies** are scheduled for retry only after the safety checks above pass.
5. **Review** requires an owner, evidence, and deadline.

Models need not share one rigid if–else order across all enterprises; priority must be declared in a **versioned routing policy**. Unknown reasons must **fail closed** to quarantine/investigation, never auto-`ACCEPTED`.

## 5. Practice Dataset: 14 Receipts, 12 Logical Events, and One Missing Event

Assume finalized batch `batch-A` has a manifest expecting **13 logical events**, `e01–e13`. The broker received **14 physical receipts** representing only **12 distinct logical events**, `e01–e12`. Event `e13` has not arrived at observation time.

All events share the same tenant/source in this example; `event_id` is verified unique within that scope. Two duplicate receipts have the **exact same event ID, payload fingerprint, and source version** as the original receipt; duplication is verified against logical payloads rather than blindly trusting a hash alone.

| Receipt | Event | Payload sig | First signal | Route at initial evaluation |
|---|---|---|---|---|
| `r01` | `e01` | `sig01` | `OK` | **ACCEPTED** |
| `r02` | `e02` | `sig02` | `OK` | **ACCEPTED** |
| `r03` | `e03` | `sig03` | `OK` | **ACCEPTED** |
| `r04` | `e04` | `sig04` | `UNSUPPORTED_SCHEMA` | **QUARANTINED** |
| `r05` | `e05` | `sig05` | `MISSING_CUSTOMER_ID` | **QUARANTINED** |
| `r06` | `e06` | `sig06` | `NEGATIVE_SALE_AMOUNT` | **QUARANTINED** |
| `r07` | `e07` | `sig07` | `PRODUCT_REFERENCE_PENDING` | **RETRY_SCHEDULED** |
| `r08` | `e08` | `sig08` | `LEDGER_UNAVAILABLE_503` | **RETRY_SCHEDULED** |
| `r09` | `e09` | `sig09` | `SINK_TIMEOUT` | **RETRY_SCHEDULED** |
| `r10` | `e10` | `sig10` | `LEDGER_AMOUNT_DISPUTED` | **REVIEW_PENDING** |
| `r11` | `e11` | `sig11` | `SENSITIVE_PAYLOAD_UNAPPROVED` | **QUARANTINED**, restricted partition |
| `r12` | `e12` | `sig12` | `OK` | **ACCEPTED** |
| `r13` | `e01` | `sig01` | Transport retry of r01 | **Creates no new logical event** |
| `r14` | `e07` | `sig07` | Transport retry of r07 | **Creates no new logical event** |
| *No receipt* | `e13` | — | Expected by manifest yet unreceived | **MISSING_EXPECTED**, no fake message |

### 5.1. Why Do Similar Errors Take Different Routes?

- `e04` has an unreadable schema under the active contract: **quarantine** keeping raw and reason. If caused by a schema rollout, deploy the matching parser or approve schema evolution **before replaying**, rather than retrying endlessly.
- `e05` lacks a mandatory customer ID: **quarantine**, requesting correction from an authoritative source; never assign a random ID.
- `e06` is a `SALE` with negative amount: **quarantine**, verify whether the source meant `SALE` or `REFUND`; never auto-clean with `ABS(amount)`.
- `e07` references a product catalog not yet past watermark: **bounded retry** past watermark; if the product ID genuinely does not exist in the finalized catalog per policy, reclassify as a **deterministic referential failure**.
- `e08` ledger 503: **bounded retry** with circuit breaker/backoff; never assume amounts match.
- `e09` sink timeout: downstream **may have succeeded while the response was lost**. Retries must use an **idempotency key** to prevent double writes.
- `e10` order amount differs from ledger: at the finalized snapshot this may be a consistency FAIL, yet **which side is right** is unclear; route to **review** with evidence from both sides.
- `e11` must not enter shared DLQ or public logs with raw payloads: route to **security quarantine** with strict access controls and minimal alert metadata.
- `e13` has no message to queue. The source must be monitored by manifest/presence rules, possibly alerting **`MISSING_AFTER_SLA`**.

### 5.2. Accurate Aggregation Across Three Grains

**Physical receipt grain**

```text
14 physical receipts
 ├─ 12 primary receipts for 12 received logical events
 └─  2 verified duplicate redelivery receipts (r13, r14)
```

**Received logical event & initial routing grain**

```text
12 received logical events
 ├─ 4 ACCEPTED: e01,e02,e03,e12
 ├─ 4 QUARANTINED: e04,e05,e06,e11
 ├─ 3 RETRY_SCHEDULED: e07,e08,e09
 └─ 1 REVIEW_PENDING: e10
```

**Expected manifest grain**

```text
13 expected logical events
 ├─ 12 received with initial routing decision
 └─  1 MISSING_EXPECTED: e13
```

This is a **snapshot at initial routing**, before `e07/e08/e09` retry recovery or `e10` reviewer resolution. Subsequent retry attempts must never be added as new events.

### 5.3. Rates You Can Compute Without Conflating States

| Metric | Formula | Result | Meaning |
|---|---|---:|---|
| Initial routing coverage vs manifest | `12/13` | **≈ 92.31%** | How many expected events received a decision? |
| Accepted over routed logical events | `4/12` | **≈ 33.33%** | Accepted on first pass. **Not end-of-period valid data rate**. |
| Quarantine rate over routed logical events | `4/12` | **≈ 33.33%** | Inputs isolated and barred from publishing. |
| Retry scheduled rate over routed logical events | `3/12` | **25.00%** | Recoverable failures per policy. |
| Review pending rate over routed logical events | `1/12` | **≈ 8.33%** | Conflicts awaiting approval. |
| Missing expected rate | `1/13` | **≈ 7.69%** | Manifest events not yet received. |
| Redelivery receipt surplus | `2/14` | **≈ 14.29%** | Two redundant receipts at physical receipt grain. |

**Do not add `33.33% quarantine` and `25% retry` into "58.33% data errors"**. Retries may be transient service outages; reviews may confirm data valid; security quarantine does not imply wrong monetary amounts. Similarly, `4/12 ACCEPTED` at initial pass is not the accuracy or reliability score for all 13 expected events.

## 6. PostgreSQL: Reproducing Routing Without Dropping Missing Events

The following SQL runs standalone on PostgreSQL **without external tables**. `detected_reason` fields simulate output from a preflight/rule evaluator; in real systems, validity is never inferred solely from a label string.

### 6.1. Complete Query for All 14 Receipts

```sql
WITH
raw_receipts(
    receipt_id, event_id, payload_signature, detected_reason
) AS (
    VALUES
        ('r01'::text,'e01'::text,'sig01'::text,'OK'::text),
        ('r02','e02','sig02','OK'),
        ('r03','e03','sig03','OK'),
        ('r04','e04','sig04','UNSUPPORTED_SCHEMA'),
        ('r05','e05','sig05','MISSING_CUSTOMER_ID'),
        ('r06','e06','sig06','NEGATIVE_SALE_AMOUNT'),
        ('r07','e07','sig07','PRODUCT_REFERENCE_PENDING'),
        ('r08','e08','sig08','LEDGER_UNAVAILABLE_503'),
        ('r09','e09','sig09','SINK_TIMEOUT'),
        ('r10','e10','sig10','LEDGER_AMOUNT_DISPUTED'),
        ('r11','e11','sig11','SENSITIVE_PAYLOAD_UNAPPROVED'),
        ('r12','e12','sig12','OK'),
        ('r13','e01','sig01','OK'),
        ('r14','e07','sig07','PRODUCT_REFERENCE_PENDING')
),
expected_events(event_id) AS (
    VALUES
        ('e01'::text), ('e02'), ('e03'), ('e04'),
        ('e05'), ('e06'), ('e07'), ('e08'),
        ('e09'), ('e10'), ('e11'), ('e12'), ('e13')
),
event_profile AS (
    SELECT
        event_id,
        COUNT(*) AS raw_receipts,
        COUNT(DISTINCT (
            payload_signature, detected_reason
        )) AS payload_variants,
        MIN(receipt_id) AS representative_receipt
    FROM raw_receipts
    GROUP BY event_id
),
logical_events AS (
    -- One representative ONLY when the same event_id has one payload
    -- and one detected outcome per demo policy.
    SELECT
        r.event_id, r.receipt_id,
        r.payload_signature, r.detected_reason
    FROM raw_receipts AS r
    JOIN event_profile AS p
      ON p.event_id = r.event_id
     AND p.representative_receipt = r.receipt_id
    WHERE p.payload_variants = 1
),
decisions AS (
    SELECT
        e.event_id,
        COALESCE(p.raw_receipts, 0) AS receipt_count,
        l.receipt_id AS representative_receipt,
        CASE
            WHEN p.event_id IS NULL THEN 'NOT_RECEIVED'
            WHEN p.payload_variants > 1
                THEN 'CONFLICTING_DELIVERY'
            ELSE l.detected_reason
        END AS reason_code,
        CASE
            WHEN p.event_id IS NULL THEN 'MISSING_EXPECTED'
            WHEN p.payload_variants > 1 THEN 'QUARANTINED'
            WHEN l.detected_reason = 'OK'
                THEN 'ACCEPTED'
            WHEN l.detected_reason IN (
                'SENSITIVE_PAYLOAD_UNAPPROVED',
                'UNSUPPORTED_SCHEMA',
                'MISSING_CUSTOMER_ID',
                'NEGATIVE_SALE_AMOUNT'
            ) THEN 'QUARANTINED'
            WHEN l.detected_reason IN (
                'PRODUCT_REFERENCE_PENDING',
                'LEDGER_UNAVAILABLE_503',
                'SINK_TIMEOUT'
            ) THEN 'RETRY_SCHEDULED'
            WHEN l.detected_reason = 'LEDGER_AMOUNT_DISPUTED'
                THEN 'REVIEW_PENDING'
            ELSE 'QUARANTINED'  -- fail closed
        END AS route,
        CASE
            WHEN p.payload_variants > 1
                THEN 'RESTRICTED'
            WHEN l.detected_reason =
                 'SENSITIVE_PAYLOAD_UNAPPROVED'
                THEN 'RESTRICTED'
            WHEN l.detected_reason IS NOT NULL
              AND l.detected_reason NOT IN (
                  'OK',
                  'UNSUPPORTED_SCHEMA',
                  'MISSING_CUSTOMER_ID',
                  'NEGATIVE_SALE_AMOUNT',
                  'PRODUCT_REFERENCE_PENDING',
                  'LEDGER_UNAVAILABLE_503',
                  'SINK_TIMEOUT',
                  'LEDGER_AMOUNT_DISPUTED',
                  'SENSITIVE_PAYLOAD_UNAPPROVED'
              ) THEN 'RESTRICTED'
            ELSE 'NORMAL'
        END AS access_class
    FROM expected_events AS e
    LEFT JOIN event_profile AS p
      ON p.event_id = e.event_id
    LEFT JOIN logical_events AS l
      ON l.event_id = e.event_id
)
SELECT
    event_id, receipt_count, representative_receipt,
    reason_code, route, access_class
FROM decisions
ORDER BY event_id;
```

### 6.2. Expected Event-Level Output

| Event | Receipts | Route | Reason |
|---|---:|---|---|
| e01 | 2 | ACCEPTED | OK |
| e02 | 1 | ACCEPTED | OK |
| e03 | 1 | ACCEPTED | OK |
| e04 | 1 | QUARANTINED | UNSUPPORTED_SCHEMA |
| e05 | 1 | QUARANTINED | MISSING_CUSTOMER_ID |
| e06 | 1 | QUARANTINED | NEGATIVE_SALE_AMOUNT |
| e07 | 2 | RETRY_SCHEDULED | PRODUCT_REFERENCE_PENDING |
| e08 | 1 | RETRY_SCHEDULED | LEDGER_UNAVAILABLE_503 |
| e09 | 1 | RETRY_SCHEDULED | SINK_TIMEOUT |
| e10 | 1 | REVIEW_PENDING | LEDGER_AMOUNT_DISPUTED |
| e11 | 1 | QUARANTINED | SENSITIVE_PAYLOAD_UNAPPROVED (**RESTRICTED**) |
| e12 | 1 | ACCEPTED | OK |
| e13 | 0 | MISSING_EXPECTED | NOT_RECEIVED |

Out of 13 rows, **12** have receipts; **1** is missing. Using `INNER JOIN` from expected to raw drops `e13` from the denominator and can falsely report 100% routing coverage. Reading raw and counting rows double-counts `e01` and `e07` despite being redeliveries of the same events.

### 6.3. Important Warning About `MIN(receipt_id)`

`MIN(receipt_id)` is used **only after verifying `payload_variants=1`** to pick a technical representative receipt for the example. Never use `MIN`/`MAX` to pick a "winning" version when payloads conflict. In production, compare **event versions, payload canonicalization, schema IDs, source sequences, valid/knowledge times, and fingerprints**; if the same ID/version has differing payloads, keep **all raw** and quarantine the conflicting group.

`payload_signature` is an illustrative symbol. Use policy-backed signatures/hashes and business-level logical payload comparison rather than trusting two matching hash strings blindly; collisions or flawed canonicalization can mis-merge events. `source_system` and `tenant_id` must belong to the idempotency scope whenever event IDs are not globally unique.

### 6.4. Manifest-Based Metric Query on Committed Results

Assume the system has two tables:

- `dq_expected_events(run_id, source_system, tenant_id, event_id)`: one row per expected event.
- `dq_initial_route_decisions(run_id, source_system, tenant_id, event_id, routing_policy_version, route, reason_code)`: exactly one versioned **initial routing** decision per received event.

```sql
WITH expected AS (
    SELECT source_system, tenant_id, event_id
    FROM dq_expected_events
    WHERE run_id = :run_id
),
initial AS (
    SELECT source_system, tenant_id, event_id, route
    FROM dq_initial_route_decisions
    WHERE run_id = :run_id
      AND routing_policy_version = :policy_version
),
joined AS (
    SELECT e.event_id, i.route
    FROM expected AS e
    LEFT JOIN initial AS i
      ON i.source_system = e.source_system
     AND i.tenant_id = e.tenant_id
     AND i.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(route) AS initially_routed_events,
    COUNT(*) FILTER (WHERE route = 'ACCEPTED')
        AS accepted_events,
    COUNT(*) FILTER (WHERE route = 'QUARANTINED')
        AS quarantined_events,
    COUNT(*) FILTER (WHERE route = 'RETRY_SCHEDULED')
        AS retry_scheduled_events,
    COUNT(*) FILTER (WHERE route = 'REVIEW_PENDING')
        AS review_pending_events,
    COUNT(*) FILTER (WHERE route IS NULL)
        AS missing_initial_decisions,
    ROUND(
        100.0 * COUNT(route) /
        NULLIF(COUNT(*), 0), 2
    ) AS initial_routing_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE route = 'QUARANTINED')
        / NULLIF(COUNT(route), 0), 2
    ) AS quarantine_pct_of_routed
FROM joined;
```

**Required condition:** `expected` is unique by `(run,source,tenant,event)`; `decisions` is unique by **that key + `policy_version`**. If a final table stores attempts, select the **initial decision** or separate history so the `LEFT JOIN` does not multiply the denominator. To detect decisions outside the manifest, use a reverse **anti-join** from decisions to expected. When `expected_events=0`, never report 100% pass/coverage automatically; check batch presence.

**Multiple routes for one event over time do not mean duplicates:** an initial `RETRY_SCHEDULED` may later become `ACCEPTED`. Summary tables must state whether they report **initial routes** or **current/final dispositions** and at what cutoff; never mix the two when computing backlog or recovery rate.

## 7. Storage Schema: Raw Receipts, Event State, Quarantine, and Retry Are Distinct Tables

Data design must avoid a single `errors` table with ambiguous grain. At minimum separate:

1. **Receipt:** one physical message delivery, possibly a transport retry.
2. **Logical event:** an identified source event at a version/snapshot.
3. **Evaluation/route:** one decision under a rule/policy version at a point in time.
4. **Quarantine case:** an isolated incident, possibly tied to multiple receipts.
5. **Retry job/attempt:** retry schedule and individual attempt outcomes.
6. **Review task:** manual decision or authoritative reconciliation.
7. **Outbox event:** committed signal for downstream processing.

### 7.1. Keyed Schema Sketch

This is **illustrative PostgreSQL DDL**, omitting full production permissions, retention, migrations, partitioning, and foreign keys. It expresses required invariants rather than asking learners to deploy these tables into a production database.

```sql
CREATE TABLE dq_ingest_receipts (
    receipt_id             text PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,         -- NULL if envelope parse fails
    source_event_version   text,
    payload_digest         text,
    raw_object_ref         text NOT NULL,
    ingested_at            timestamptz NOT NULL,
    transport_message_ref  text,
    parser_status          text NOT NULL
);

CREATE TABLE dq_event_state (
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text NOT NULL,
    source_event_version   text NOT NULL,
    payload_digest         text NOT NULL,
    routing_policy_version text NOT NULL,
    current_status         text NOT NULL,
    current_reason         text,
    row_version            bigint NOT NULL DEFAULT 0,
    updated_at             timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, source_system, tenant_id,
        source_event_id, source_event_version
    )
);

CREATE TABLE dq_quarantine_cases (
    case_id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,  -- may be NULL if framing fails
    receipt_id             text NOT NULL,
    reason_code            text NOT NULL,
    access_class           text NOT NULL,
    raw_object_ref         text NOT NULL,
    evidence_ref           text,
    routing_policy_version text NOT NULL,
    case_status            text NOT NULL,
    owner_team             text NOT NULL,
    created_at             timestamptz NOT NULL,
    next_review_at         timestamptz,
    CHECK (access_class IN ('NORMAL','RESTRICTED'))
);

CREATE TABLE dq_retry_jobs (
    job_id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text NOT NULL,
    processing_stage       text NOT NULL,
    retry_policy_version   text NOT NULL,
    status                 text NOT NULL,
    attempt_count          integer NOT NULL DEFAULT 0,
    max_attempts           integer NOT NULL,
    next_attempt_at        timestamptz NOT NULL,
    deadline_at            timestamptz NOT NULL,
    leased_until           timestamptz,
    lease_version          bigint NOT NULL DEFAULT 0,
    last_error_code        text,
    updated_at             timestamptz NOT NULL,
    UNIQUE (
        run_id, source_system, tenant_id,
        source_event_id, processing_stage,
        retry_policy_version
    ),
    CHECK (status IN (
        'READY','LEASED','SUCCEEDED',
        'DLQ_EXHAUSTED','CANCELLED'
    )),
    CHECK (attempt_count >= 0),
    CHECK (max_attempts > 0),
    CHECK (attempt_count <= max_attempts)
);

CREATE INDEX dq_retry_due_idx
ON dq_retry_jobs (next_attempt_at, job_id)
WHERE status = 'READY';

CREATE TABLE dq_route_history (
    history_id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,
    receipt_id             text,
    old_status             text,
    new_status             text NOT NULL,
    reason_code            text,
    policy_version         text NOT NULL,
    evidence_ref           text,
    actor_type             text NOT NULL,
    event_at               timestamptz NOT NULL
);

CREATE TABLE dq_outbox (
    outbox_id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    idempotency_key        text NOT NULL UNIQUE,
    event_type             text NOT NULL,
    event_reference        text NOT NULL,
    created_at             timestamptz NOT NULL,
    published_at           timestamptz
);
```

**Never place raw sensitive PII inside `dq_quarantine_cases`.** `raw_object_ref` points to an encrypted object with ACLs; metadata tables also need access segregation by tenant/security class. `dq_ingest_receipts` can receive receipts where `source_event_id` failed parsing, whereas `dq_event_state` holds only events with verified identities. Those two states must never be forced onto the same fake key.

### 7.2. Logical Relationship Diagram

```mermaid
flowchart LR
    A["Expected manifest"] --> B["Event state + route history"]
    C["Ingress receipt / raw reference"] --> D["Identity & dedupe"]
    D --> B
    B --> E["Quarantine cases"]
    B --> F["Retry jobs + attempt log"]
    B --> G["Review tasks"]
    B --> H["Accepted outbox"]
    E --> I["Evidence registry / secure object store"]
    F --> J["DLQ status + controlled redrive"]
    G --> I
    H --> K["Broker publisher / canonical consumer"]
    B --> L["SLA, coverage, routing metrics"]
    E --> L
    F --> L
```

### 7.3. What Must Be Invariant?

**Receipt key** is unique per delivery. **Logical-effect idempotency key** must include `source_system, tenant_id, source_event_id, source_event_version`, and optionally `processing_stage` or `operation_type`. Never merge two transactions from different tenants just because they share an ID.

Within one run:

- **One accepted logical output** per effect idempotency key of the same version.
- **One current state** per logical event/version; every transition has history.
- **One active retry job** per event/stage/policy version; retry attempts go in a separate append-only table.
- **One final decision** per review round/version; historical proposals and decisions are never lost.
- **Quarantine** maintains immutable raw/evidence references and proper access control.

If a new source revision truly replaces an older value, that is a **governed event version or correction chain**; never treat differing payloads sharing `event_id` as a transport retry.

### 7.4. Design Keys by Grain, Not Convenience

Consider two messages:

```text
(tenant=T1, source=ERP, event_id=AB12, version=1, amount=100)
(tenant=T2, source=ERP, event_id=AB12, version=1, amount=200)
```

They are not duplicates if IDs are unique only within a tenant. Similarly:

```text
(T1, ERP, AB12, version=1, amount=100)
(T1, ERP, AB12, version=2, amount=105)
```

This can be a valid correction if the source contract permits version 2 with clear effective validity and ordering. Using bare `source_event_id` as the dedupe key drops corrections; using bare `payload_hash` treats two different-ID records that happen to match in content as the same event. Keys and policies must reflect **source identity**.

## 8. Proper Retries: Bounded, Leased, Idempotent, and Time-Bounded

### 8.1. An Operational Retry Policy

Example for `LEDGER_UNAVAILABLE_503`:

| Property | Illustrative value | Purpose |
|---|---|---|
| `retryable_reasons` | 503, classified timeouts, reference pending | Never retry data contract FAILs. |
| `max_attempts` | 4 **claims from retry queue** | Prevent infinite loops. |
| `base_delay` | 20 seconds | Avoid immediate hammering. |
| `delay_cap` | 5 minutes | Avoid unbounded backoff. |
| `backoff` | Exponential + bounded jitter | Mitigate retry storms. |
| `total_deadline` | 30 minutes from initial failure | Prevent hanging past SLA. |
| `lease_duration` | 2 minutes | Crashed workers do not lock jobs forever. |
| `dependency_timeout` | Per ledger SLA, e.g., 10 seconds | Prevent hung calls. |
| `circuit_breaker` | Open on mass dependency errors | Shed load and protect upstream. |
| `on_exhaustion` | `DLQ_EXHAUSTED` + owner alert | Never auto-return to READY. |

**Distinguish counts:** `attempt_count` in `dq_retry_jobs` counts **claims by workers from the retry queue**, **excluding the initial evaluation** that created the job. Broker deliveries (`raw_receipt_count`) also differ from business retry attempts. Always state the denominator when reporting KPIs.

### 8.2. Exponential Backoff and Jitter

For retry `k=1,2,...`:

\[
d_k=\min(d_{\max},\,d_{\mathrm{base}}\cdot 2^{k-1}).
\]

If base is 20 seconds and cap is 300 seconds, four retries have nominal delays **20, 40, 80, 160 seconds**. Jitter can be added:

\[
d'_k=\min(d_{\max},\, d_k\cdot (1+u)),\quad
u\sim U(0,0.2).
\]

The actual `next_attempt_at` must be persisted so the run can be explained; never re-roll randomness when inspecting history. For authoritative `Retry-After`/rate limits, policy may require waiting **at least** that duration while still enforcing deadlines/budgets.

**Never schedule 10,000 retries in the exact same second** when a dependency recovers. Jitter, per-source/tenant rate limits, bulkheads, concurrency caps, and circuit breakers prevent thundering herds. A deep retry queue does not prove many **data errors** exist; it may stem from a single broad ledger outage.

### 8.3. PostgreSQL Job Claiming with `FOR UPDATE SKIP LOCKED`

Example query using `dq_retry_jobs` from Section 7. Workers run it inside a short transaction, **committing the lease before calling external APIs**; never hold a transaction open across network calls.

```sql
WITH candidates AS (
    SELECT job_id
    FROM dq_retry_jobs
    WHERE (
        (status = 'READY' AND next_attempt_at <= now())
        OR (
            status = 'LEASED'
            AND leased_until <= now()
        )
    )
      AND attempt_count < max_attempts
      AND deadline_at > now()
    ORDER BY next_attempt_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE dq_retry_jobs AS j
SET
    status = 'LEASED',
    attempt_count = j.attempt_count + 1,
    lease_version = j.lease_version + 1,
    leased_until = now() + interval '2 minutes',
    updated_at = now()
FROM candidates AS c
WHERE j.job_id = c.job_id
RETURNING
    j.job_id, j.run_id, j.source_event_id,
    j.processing_stage, j.attempt_count,
    j.lease_version, j.leased_until;
```

**Explanation:**

1. `FOR UPDATE SKIP LOCKED` lets multiple workers claim distinct rows without blocking each other on the same job.
2. Expired leases can be reclaimed; incrementing `lease_version` creates a **fencing token** for state writes.
3. `attempt_count` increments immediately upon claiming. If a worker crashes before calling the API, that claim still consumes budget; this aligns if policy defines attempts as claims. If counting actual invocations is desired, track separate invocation states/audit records with distinct rules.
4. Having a lease **does not make external side effects exactly-once**. A stale worker may have already succeeded on the API call before losing its lease; the new worker must use a stable idempotency key.
5. Jobs with `attempt_count=max_attempts` or past deadline **can no longer be claimed**, yet still need a **sweeper** to move them to DLQ after lease expiration; otherwise jobs stay stuck in READY/LEASED.

### 8.4. Safely Completing a Job with a Fencing Token

Suppose a worker verified the downstream operation succeeded and wants to mark `SUCCEEDED` plus emit an outbox record in **one transaction**:

```sql
BEGIN;

WITH committed AS (
    UPDATE dq_retry_jobs
    SET status = 'SUCCEEDED',
        leased_until = NULL,
        updated_at = now()
    WHERE job_id = :job_id
      AND status = 'LEASED'
      AND lease_version = :lease_version
      AND leased_until > now()
    RETURNING
        run_id, source_system, tenant_id,
        source_event_id, processing_stage
)
INSERT INTO dq_outbox (
    idempotency_key, event_type,
    event_reference, created_at
)
SELECT
    run_id || ':' || source_system || ':' ||
        tenant_id || ':' || source_event_id ||
        ':' || processing_stage,
    'RETRY_STAGE_COMPLETED',
    source_event_id,
    now()
FROM committed
ON CONFLICT (idempotency_key) DO NOTHING;

COMMIT;
```

If the `UPDATE` matches nothing due to expired lease or stale token, CTE `committed` is empty and no outbox row is written. Workers must verify the transitioned row count via `RETURNING`/audit before declaring success. In production, **never concatenate keys with `:` if components might contain `:`**; use typed columns with a unique constraint or collision-safe canonical encoding. String concatenation above only illustrates the outbox mechanism; real systems must ensure collision-safe keys.

**Guarantee boundary:** The DB transaction ensures retry state and outbox commit atomically. Outbox publishers delivering to brokers can still emit duplicates after crashes; consumers must be idempotent. An external service that executed a side effect before DB commit could also be called again after a timeout: pass a **stable operation idempotency key** if the service supports it.

### 8.5. When a Retry Fails Again

For errors that remain **retryable**, the worker holding a valid lease updates `status='READY'` and `next_attempt_at=:computed_backoff_time`, provided budget/deadline remains. If max attempts or total timeout is just reached, transition to `DLQ_EXHAUSTED`. If re-evaluated rules produce a **deterministic FAIL**, route to quarantine — do not keep retrying a 503 while the record violates the data contract.

```sql
-- Worker already verified remaining budget, computed next_attempt_at
-- in application per retry policy version, and logged to attempt history.
UPDATE dq_retry_jobs
SET status = 'READY',
    next_attempt_at = :next_attempt_at,
    leased_until = NULL,
    last_error_code = :retryable_reason,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'LEASED'
  AND lease_version = :lease_version
  AND leased_until > now()
  AND attempt_count < max_attempts
  AND deadline_at > :next_attempt_at
RETURNING job_id, attempt_count, next_attempt_at;
```

If zero rows are updated, the worker **must not** arbitrarily resend messages. Inspect lease, policy, and transition to DLQ. Updating current state + attempt audit + DLQ outbox should belong to one cohesive transactional workflow; updating `dq_retry_jobs` alone is only **one part** of the lifecycle.

### 8.6. Sweeper Moving Expired Jobs to DLQ

```sql
WITH exhausted AS (
    UPDATE dq_retry_jobs
    SET status = 'DLQ_EXHAUSTED',
        leased_until = NULL,
        updated_at = now()
    WHERE status IN ('READY','LEASED')
      AND (
          attempt_count >= max_attempts
          OR deadline_at <= now()
      )
      AND (
          status = 'READY'
          OR leased_until <= now()
      )
    RETURNING
        job_id, run_id, source_system,
        tenant_id, source_event_id, processing_stage
)
INSERT INTO dq_outbox (
    idempotency_key, event_type,
    event_reference, created_at
)
SELECT
    'DLQ:' || job_id::text,
    'RETRY_EXHAUSTED',
    source_event_id,
    now()
FROM exhausted
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING outbox_id, event_reference;
```

A `DLQ_EXHAUSTED` entry must record **`last_reason`, retry history, owner, DLQ reason, payload ref, and replay eligibility** in the same transaction/state history. These DDL and SQL snippets are illustrative fragments; production needs cohesive transactional updates across `dq_retry_jobs`, `dq_event_state`, `dq_route_history`, and `dq_outbox`, plus handling for misconfigured `LEASED` jobs with null leases.

**Never let the DLQ auto-push straight back to retry.** Redrives require authenticated authorization, confirmation that the root cause is fixed, rate limiting, bumping `replay_version`, and retaining links to the prior dead-letter state.

## 9. Java 17: Stateful Router That Rejects Conflicts

The Java example below uses the exact same 14-receipt dataset, **without a broker/database**. It focuses on the **pure routing layer**: reading expected events, grouping receipts by event ID, detecting payload-identical redeliveries, identifying same-ID differing payloads, and returning one decision per expected event.

Code assumptions:

- Every receipt already has a **parsable envelope** with `receiptId, eventId, payloadSignature, reasonCode`.
- `eventId` is unique within **one tenant, source, event version, and run**; the demo assumes pre-filtered scope.
- `payloadSignature` and `reasonCode` are verified by a trusted evaluator; they **are not upstream self-declared bypass labels**.
- Missing-event decisions come from the manifest, not fake messages.
- Any new source event outside the manifest is flagged **unexpected** in preflight; the demo throws to avoid silently dropping it.

### 9.1. Complete Router

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class InvalidEventRouter {
    public enum Route {
        ACCEPTED,
        QUARANTINED,
        RETRY_SCHEDULED,
        REVIEW_PENDING,
        MISSING_EXPECTED
    }

    public record Receipt(
        String receiptId,
        String eventId,
        String payloadSignature,
        String detectedReason
    ) {}

    public record Decision(
        String eventId,
        String representativeReceiptId,
        int receiptCount,
        Route route,
        String reasonCode,
        String accessClass
    ) {}

    public record Summary(
        int expectedEvents,
        int receivedLogicalEvents,
        int physicalReceipts,
        int duplicateReceiptSurplus,
        long accepted,
        long quarantined,
        long retryScheduled,
        long reviewPending,
        long missingExpected
    ) {}

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static Route classify(String reason) {
        return switch (reason) {
            case "OK" -> Route.ACCEPTED;
            case "UNSUPPORTED_SCHEMA",
                 "MISSING_CUSTOMER_ID",
                 "NEGATIVE_SALE_AMOUNT",
                 "SENSITIVE_PAYLOAD_UNAPPROVED" ->
                Route.QUARANTINED;
            case "PRODUCT_REFERENCE_PENDING",
                 "LEDGER_UNAVAILABLE_503",
                 "SINK_TIMEOUT" ->
                Route.RETRY_SCHEDULED;
            case "LEDGER_AMOUNT_DISPUTED" ->
                Route.REVIEW_PENDING;
            default -> Route.QUARANTINED; // fail closed
        };
    }

    public static List<Decision> route(
        List<String> expectedEventIds,
        List<Receipt> receipts
    ) {
        Objects.requireNonNull(expectedEventIds);
        Objects.requireNonNull(receipts);
        if (expectedEventIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Expected manifest empty, cannot certify");
        }

        Set<String> expected = new TreeSet<>();
        for (String eventId : expectedEventIds) {
            if (!present(eventId) || !expected.add(eventId)) {
                throw new IllegalArgumentException(
                    "Duplicate or missing expected event ID");
            }
        }

        Set<String> seenReceipts = new HashSet<>();
        Map<String, List<Receipt>> grouped = new HashMap<>();
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!present(receipt.receiptId())
                    || !present(receipt.eventId())
                    || !present(receipt.payloadSignature())
                    || !present(receipt.detectedReason())) {
                throw new IllegalArgumentException(
                    "Malformed envelope: route to receipt quarantine");
            }
            if (!seenReceipts.add(receipt.receiptId())) {
                throw new IllegalArgumentException(
                    "Duplicate technical receipt ID");
            }
            if (!expected.contains(receipt.eventId())) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_RECEIVED_EVENT: "
                    + receipt.eventId());
            }
            grouped.computeIfAbsent(
                receipt.eventId(), id -> new ArrayList<>())
                .add(receipt);
        }

        List<Decision> output = new ArrayList<>();
        for (String eventId : expected) {
            List<Receipt> group = grouped.get(eventId);
            if (group == null) {
                output.add(new Decision(
                    eventId, null, 0,
                    Route.MISSING_EXPECTED,
                    "NOT_RECEIVED", "NORMAL"));
                continue;
            }

            Receipt sample = group.get(0);
            boolean conflict = group.stream().anyMatch(r ->
                !sample.payloadSignature().equals(
                    r.payloadSignature())
                || !sample.detectedReason().equals(
                    r.detectedReason()));

            // Representative used for trace; does not select a "correct" one.
            String representative = group.stream()
                .map(Receipt::receiptId)
                .min(Comparator.naturalOrder())
                .orElseThrow();

            if (conflict) {
                output.add(new Decision(
                    eventId, representative, group.size(),
                    Route.QUARANTINED,
                    "CONFLICTING_DELIVERY",
                    "RESTRICTED"));
                continue;
            }

            Route destination = classify(sample.detectedReason());
            String accessClass =
                "SENSITIVE_PAYLOAD_UNAPPROVED".equals(
                    sample.detectedReason())
                || (destination == Route.QUARANTINED
                    && !List.of(
                        "UNSUPPORTED_SCHEMA",
                        "MISSING_CUSTOMER_ID",
                        "NEGATIVE_SALE_AMOUNT"
                    ).contains(sample.detectedReason()))
                ? "RESTRICTED" : "NORMAL";
            output.add(new Decision(
                eventId, representative, group.size(),
                destination,
                sample.detectedReason(), accessClass));
        }
        return List.copyOf(output);
    }

    public static Summary summarize(
        List<Decision> decisions, int physicalReceipts
    ) {
        long received = decisions.stream().filter(
            d -> d.route() != Route.MISSING_EXPECTED).count();
        if (physicalReceipts < received) {
            throw new IllegalArgumentException("Inconsistent receipt count");
        }
        return new Summary(
            decisions.size(), Math.toIntExact(received),
            physicalReceipts,
            physicalReceipts - Math.toIntExact(received),
            decisions.stream().filter(
                d -> d.route() == Route.ACCEPTED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.QUARANTINED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.RETRY_SCHEDULED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.REVIEW_PENDING).count(),
            decisions.stream().filter(
                d -> d.route() == Route.MISSING_EXPECTED).count()
        );
    }
}
```

### 9.2. Rerunning the Dataset and Matching PostgreSQL

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

class InvalidEventRoutingDemo {
    static InvalidEventRouter.Receipt item(
        String receipt, String event,
        String signature, String reason
    ) {
        return new InvalidEventRouter.Receipt(
            receipt, event, signature, reason);
    }

    public static void main(String[] args) {
        List<String> expected = new ArrayList<>();
        for (int n = 1; n <= 13; n++) {
            expected.add(String.format(Locale.ROOT, "e%02d", n));
        }

        List<InvalidEventRouter.Receipt> receipts = List.of(
            item("r01","e01","sig01","OK"),
            item("r02","e02","sig02","OK"),
            item("r03","e03","sig03","OK"),
            item("r04","e04","sig04","UNSUPPORTED_SCHEMA"),
            item("r05","e05","sig05","MISSING_CUSTOMER_ID"),
            item("r06","e06","sig06","NEGATIVE_SALE_AMOUNT"),
            item("r07","e07","sig07","PRODUCT_REFERENCE_PENDING"),
            item("r08","e08","sig08","LEDGER_UNAVAILABLE_503"),
            item("r09","e09","sig09","SINK_TIMEOUT"),
            item("r10","e10","sig10","LEDGER_AMOUNT_DISPUTED"),
            item("r11","e11","sig11","SENSITIVE_PAYLOAD_UNAPPROVED"),
            item("r12","e12","sig12","OK"),
            item("r13","e01","sig01","OK"),
            item("r14","e07","sig07","PRODUCT_REFERENCE_PENDING")
        );

        List<InvalidEventRouter.Decision> decisions =
            InvalidEventRouter.route(expected, receipts);
        decisions.forEach(System.out::println);

        var summary = InvalidEventRouter.summarize(
            decisions, receipts.size());
        System.out.println(summary);
        // expectedEvents=13, receivedLogicalEvents=12
        // physicalReceipts=14, duplicateReceiptSurplus=2
        // accepted=4, quarantined=4, retryScheduled=3
        // reviewPending=1, missingExpected=1
    }
}
```

### 9.3. Java Does Not Execute Database Transactions Itself

`InvalidEventRouter.route` computes only **logical decisions**, with no authority to ACK messages or write raw data. In production:

- Save receipts and check idempotency at a **transactional boundary**.
- Reconcile expected manifests and event versions at the exact cutoff.
- Persist state, evidence, retry jobs/quarantine cases, and outbox entries via durable transactions.
- Attach `run_id, policy_version, rule_version, source_event_version` to decisions.
- Route out-of-catalog (unknown) reasons to quarantine with alerts, never auto-accept.
- For unparsable event IDs or out-of-manifest events, provide **receipt-level quarantine/manifest reconciliation** before logical-event evaluation; Java exceptions here illustrate fail-fast at the domain layer only.
- On conflicts, keep **all receipts**, never treating the min representative as the true version.

In the code, comparing `payloadSignature` is a shorthand for simulated data; production requires **version-appropriate canonical payload comparison**, tenant/source scoping, and digest integrity guarantees to prevent mis-merging.

### 9.4. Pure Retry Schedule Calculation in Java

Example bounded backoff calculation. `jitterUnit` is a random number in `[0,1]` provided by the caller and stored in attempt history for reproducibility. This code **creates no scheduled tasks**, only returning seconds.

```java
public final class RetryBackoff {
    private RetryBackoff() {}

    public static long delaySeconds(
        int retryClaimNumber,
        long baseSeconds,
        long capSeconds,
        double jitterUnit
    ) {
        if (retryClaimNumber < 1 || baseSeconds < 1
                || capSeconds < baseSeconds
                || !Double.isFinite(jitterUnit)
                || jitterUnit < 0.0 || jitterUnit > 1.0) {
            throw new IllegalArgumentException("Bad retry policy");
        }
        long delay = baseSeconds;
        for (int k = 1; k < retryClaimNumber; k++) {
            delay = delay >= capSeconds / 2
                ? capSeconds : delay * 2;
        }
        long jitter = Math.round(delay * 0.2 * jitterUnit);
        return Math.min(capSeconds, delay + jitter);
    }

    public static void main(String[] args) {
        for (int attempt = 1; attempt <= 4; attempt++) {
            System.out.println(
                delaySeconds(attempt, 20, 300, 0.0));
        }
        // 20, 40, 80, 160
    }
}
```

**Caution:** If `capSeconds` is huge, `delay * 2` must avoid overflow; the check above uses `delay >= capSeconds/2`, yet boundary tests remain essential when configs change. Production should validate `baseSeconds` and `capSeconds` within safe bounds, enforce deadlines/`Retry-After`, and compute `next_attempt_at` from a trusted clock. Retry jitter is not DQ evidence about the payload.

### 9.5. Golden Tests

| Test | Expected result |
|---|---|
| Shuffle the 14 receipts. | Same 13 decisions by event ID and same routes. |
| Add receipt `r15` with e01/sig01/OK. | 15 receipts, still 12 logical events; 3 duplicate receipts. |
| Change `r13` to e01/sig99/OK. | e01 **QUARANTINED/CONFLICTING_DELIVERY**, never pick one. |
| Change e09 reason to `UNKNOWN_ERROR_CODE`. | **QUARANTINED** fail-closed, never ACCEPTED. |
| Change e07 reason from `PRODUCT_REFERENCE_PENDING` to `PRODUCT_ID_INVALID_CONFIRMED`. | Quarantine/reclassify, stop retrying. |
| Remove `r11` while keeping e11 in manifest. | e11 becomes `MISSING_EXPECTED`; needs presence incident, do not delete expected. |
| Add e13 to receipts with `OK`. | 13 received logical events, missing drops to 0. |
| Add event `e99` absent from manifest. | Preflight rejects, reports unexpected event; never silently ignored. |
| Reuse same receiptId for two payloads. | Reject technical receipt ID collision. |
| `RetryBackoff` for attempts 1–4, base 20, cap 300, jitter 0. | 20, 40, 80, 160 seconds. |
| Downstream committed yet HTTP timed out. | Replay with the **same idempotency key** causes no second business effect. |

**Never test Java code by "experimenting randomly" in production.** Examples are standalone programs for learners to compile in a lab environment; workers only author lesson content at STEP 4 rather than performing dedicated QA rounds at this stage.

## 10. Designing a Quarantine That Is Fixable, Traceable, and Leak-Free

A useful quarantine zone answers: *Which record failed? Why was it isolated? Which source and version? Which consumers were impacted? Who can view it? What conditions allow reprocessing?*

### 10.1. Minimum Metadata for a Quarantine Case

```text
case_id / run_id / batch_id / source_system / tenant_id
receipt_id / source_event_id / source_event_version
event_time / ingested_at / evaluated_at / knowledge_cutoff
raw_object_ref / payload_digest / schema_id
rule_id / rule_version / routing_policy_version
detected_reason / data_contract_outcome / security_class
first_detected_at / last_seen_at / case_status
source_snapshot_id / reference_snapshot_id
evidence_ref / correlation_id / trace_id
owner_team / severity / next_review_at / escalation_policy
correction_ref / approved_by / approval_scope / approval_expiry
replay_request_id / replay_parent_run / resolved_at
```

**Never pretend `source_event_id` exists when the parser failed to read the envelope.** Isolate using `receipt_id`, transport offset/partition, raw reference, and parser error; only after fixing the parser should logical identity be linked via approval. Quarantine does not mandate "having a valid record ID".

### 10.2. Quarantine Case States

| Case state | When | Allowed actions |
|---|---|---|
| `OPEN` | Error detected; raw/evidence and owner recorded. | Triage, classify, claim work. |
| `INVESTIGATING` | Person/process verifying. | Add evidence, identify source of truth. |
| `WAITING_SOURCE_CORRECTION` | Producer needs to fix value/contract. | Track SLA and source release. |
| `READY_FOR_REPLAY` | Correction or parser/rule version approved. | Dry run, verify dependencies and scope. |
| `REPLAY_IN_PROGRESS` | Authorized redrive running. | Monitor attempts, idempotency, and impact. |
| `RESOLVED` | New record met conditions or final decision reached. | Retain audit, link new outcomes. |
| `REJECTED_WITH_REASON` | Owner confirmed unusable/should not use. | Close per retention/record lifecycle. |

**Never allow `OPEN → RESOLVED` just because an analyst closed a ticket**, without evidenced fixes or authorized rejection. A quarantined record may pass raw retention; metadata must reflect `PAYLOAD_EXPIRED` and replay limits rather than pretending raw still exists.

### 10.3. Evidence Example for `e06`

```json
{
  "case_id": "q-case-e06",
  "run_id": "batch-A",
  "source_system": "POS",
  "tenant_id": "training",
  "source_event_id": "e06",
  "receipt_id": "r06",
  "rule_id": "SALE_AMOUNT_VALIDITY",
  "rule_version": "v1",
  "reason_code": "NEGATIVE_SALE_AMOUNT",
  "outcome": "FAIL",
  "observed_amount": "-20",
  "currency": "VND",
  "event_type": "SALE",
  "contract": "amount >= 0",
  "evidence_ref": "ev-e06-rule-v1",
  "raw_object_ref": "secure-object-e06",
  "access_class": "NORMAL",
  "case_status": "OPEN",
  "correction_ref": null
}
```

This is **mock training data**, not a mandatory schema. Negative amount **proves validity rule FAIL**, yet does not prove **root cause**—whether producer flipped the sign, mislabeled event type, or sent a correction history. Never auto-set `ABS(-20)=20` or change `SALE` to `REFUND` to pass the rule without an authoritative source.

### 10.4. Security Quarantine Must Have Separate Boundaries

Case `e11`:

- Never copy sensitive payloads into shared retry queues, dashboard screenshots, stack trace logs, or support emails.
- Store raw in an **encrypted** store with tenant/role ACLs and audited access; display only safe metadata in tickets.
- Use `reason_code=SENSITIVE_PAYLOAD_UNAPPROVED`, PII-free event IDs or trace tokens, source, and severity.
- Enforce retention windows, deletion workflows, legal holds, and internal retention policies.
- Require **security owner** or authorized sign-off before opening raw, copying, altering routing, or redriving.
- After fixing producer/sink policy, re-score under approved schema/security controls; never downgrade restricted quarantine data blindly into ordinary quarantine.

A shared DLQ **is not inherently secure** simply because it is named "dead-letter". DLQs hold real data; retention, ACLs, encryption, and payload limits must be assessed like any other datastore.

### 10.5. Untrusted Data Is Input Data, Never Control Instructions

Raw messages, `reason_detail`, ticket comments, and log text can contain HTML, malformed JSON, shell-like text, or upstream-injected strings. When displaying or replaying:

- Never execute scripts/URLs/commands from payloads or reason details.
- Never concatenate unvalidated filenames, object keys, or tenant IDs directly into storage paths.
- Validate size, content type, encoding, schema version, and bounds so oversized payloads cannot choke workers.
- Sanitize/escape in UIs while preserving **access-controlled original raw** for forensics.
- Keep **accepting data** separate from **trusting instructions embedded in data**.

## 11. Redrive/Replay After Fixes: Not Just "Re-pushing Messages"

A corrected record can affect many downstream consumers and older DQ metrics. Replay processes must govern **scope, versions, ordering, and business impact**.

### 11.1. Pre-Redrive Checklist

1. **Why did the error occur?** Distinguish data defects, dependency outages, schema mismatches, policy/taxonomy updates, source corrections, or timing races.
2. **Is evidence sufficient?** Source documents, approved mappings, correction events, parser releases, or review decisions?
3. **What exact scope to replay?** `case_id`, event/version, batch, partition, effective time, and tenant; never redrive the whole DLQ with an unconditional button.
4. **Which idempotency keys?** Define operations to re-run and prevent double effects on ledgers/payments or table upserts.
5. **Are dependencies ready?** Have reference sources reached the right knowledge cutoff, with catalog and ledger snapshots finalized?
6. **Can a dry run/canary execute?** Test a few records, diff before/after, and monitor fanout and outcomes.
7. **Who approves?** Owner, reviewer/security when required, scope, and expiration.
8. **How is history preserved?** Attach `replay_request_id`, `replay_parent_run`, rule/policy versions, and new outputs.
9. **What is the downstream impact?** Needs backfill, versioned upsert, rollback, or correction/retraction?
10. **What if replay still fails?** Re-quarantine or schedule under a **new approved budget**, avoiding infinite loops.

### 11.2. Scenario: Fixing `e06` and Replaying

Initially:

```text
Run A / e06 / SALE / amount=-20
  -> validity FAIL
  -> QUARANTINED / q-case-e06
```

Later, the business confirms the source inverted a sign on an adjustment, and the producer emits **correction version 2** with a valid amount and supporting record. Produce:

```text
Source correction: e06 / version=2 / amount=20
Approval: correction-reviewed / evidence-ref=...
Run B / replay_parent_run=A
  -> parse + schema validation
  -> validity/referential/consistency checks
  -> ACCEPTED (if all gates pass)
  -> outbox canonical correction/upsert
```

**Never alter raw version 1.** The old version keeps its FAIL decision and evidence; the new version carries matching identity/version/cutoff. If event version 2 supersedes a previously published transaction, downstream needs contract-defined **correction semantics** (update/retract), rather than emitting a new transaction that doubles revenue.

### 11.3. Reproduce vs. Re-evaluate

**Reproduce** re-runs the exact snapshot, raw bytes/version, parser, rule policy, reference snapshot, cutoff, retry/routing configs, and known-at-time facts to replicate the original decision.

**Re-evaluate** re-scores when sources issue fixes, reference data arrives late, or policies change. Re-evaluation can legitimately move `RETRY_SCHEDULED`/`QUARANTINED` to `ACCEPTED` in a **new run**. Retain before/after states, approvals, and consumer impacts; never wipe history just to make dashboards look cleaner.

### 11.4. Preventing "Dirty" Replays from Duplicating Data

An order `e09` sent to a sink times out; the API succeeded yet the response dropped. If the worker mints a fresh key on each retry, the sink may record two payments. Use a **stable operation key** such as:

```text
(tenant, source_system, event_id, source_event_version,
 destination, business_operation)
```

and verify how the sink enforces idempotency. If the sink **does not support idempotent requests**, build transactional reconciliation/dedupe on the consumer side or a ledger operation registry. Never use per-delivery `receipt_id` as the idempotency key because receipts differ across retries of the same event.

## 12. Operational Metrics: Right Grain and Denominator

Quarantine/DLQ metrics span at least four grains: **physical receipts**, **logical events**, **retry attempts**, and **expected population**. Dashboards mixing grains misreport error rates.

### 12.1. Initial Routing Cohort

From Section 5's dataset:

| Metric | Numerator | Denominator | Result |
|---|---|---|---:|
| Source/event presence | 12 received logical events | 13 expected logical events | **92.31%** |
| Receipt redelivery surplus | 2 duplicate physical receipts | 14 raw receipts | **14.29%** |
| Initial accepted share | 4 accepted | 12 routed logical events | **33.33%** |
| Initial quarantine share | 4 quarantined | 12 routed logical events | **33.33%** |
| Initial retry-scheduled share | 3 retryable | 12 routed logical events | **25.00%** |
| Initial review share | 1 pending manual | 12 routed logical events | **8.33%** |
| Missing expected share | 1 missing | 13 expected logical events | **7.69%** |

Across the 12 routed events, `4+4+3+1=12`. `e13` does not belong to the four **received** message routes. This partition excludes **in-flight** messages because we examine a committed post-initial-routing snapshot.

### 12.2. Retry Cohort at a Later Time

Consider only the three events initially routed to retry:

| Event | Retry queue claims | Final outcome |
|---|---:|---|
| e07 | 1 | **RECOVERED/ACCEPTED** |
| e08 | 2 | **RECOVERED/ACCEPTED** |
| e09 | 4 | **DLQ_EXHAUSTED** |
| **Total** | **7 claims** | **2 recovered / 1 exhausted** |

**Event-level** metrics, not attempt-level:

\[
\mathrm{RetryRecoveryRate}
=\frac{2\text{ recovered events}}{3\text{ retry-eligible events}}
=66.67\%.
\]

\[
\mathrm{RetryExhaustionRate}
=\frac{1}{3}=33.33\%.
\]

Computing `2/7 ≈ 28.57%` yields **successes per 7 retry claims**, not the event recovery rate. That `e08` took two attempts or `e09` burned four attempts should be tracked separately for **cost, latency, and dependency stability**.

After this cohort, holding all else constant, current status across **12 received logical events** is:

```text
6 ACCEPTED           (e01,e02,e03,e07,e08,e12)
4 QUARANTINED        (e04,e05,e06,e11)
1 REVIEW_PENDING     (e10)
1 DLQ_EXHAUSTED      (e09)
0 RETRY_SCHEDULED
```

`e13` remains missing per manifest. This is **current disposition post-retry**, **never** merged with the initial routing table to sum `6+4+1+1+4+4+3+1` as if 24 events existed. Snapshots/versions/cutoffs must stay distinct.

### 12.3. Metrics Needed in Real Systems

| Metric | Grain / denominator | Interpretation |
|---|---|---|
| `expected_event_presence` | Received logical events / expected manifest events | Source data completeness/timeliness. |
| `initial_route_rate_by_reason` | Events with reason / all initially routed events | Input workload breakdown. |
| `quarantine_open_count` | Open cases, sliced by access class/owner | Backlog, not sole error rate. |
| `quarantine_age_p95` | Age of open cases | Are resolution SLAs breached? |
| `retry_job_ready_depth` | `READY` jobs by source/stage | Queue depth and worker capacity. |
| `retry_oldest_due_age` | Age of most overdue due job | Detects scheduler stalls/congestion. |
| `retry_claim_count` | Attempts/claims, not events | Retry load and efficiency. |
| `retry_recovery_event_rate` | Recovered events / retry-eligible events in cohort | Recovery effectiveness. |
| `retry_exhaustion_event_rate` | DLQ exhausted events / retry-eligible events in cohort | Long-term automation failure rate. |
| `dlq_depth_and_age` | DLQ items by owner and age | Backlog risk; DLQ is not automatically a data defect. |
| `review_pending_age` | Review cases and SLA | Bottlenecks waiting on humans/sources. |
| `redrive_success_rate` | Approved successful redrives / valid redrive attempts | Remediation quality; track replay version. |
| `post_replay_regression_count` | Fixed events failing the same rule again | Detects incomplete fixes. |
| `evidence_completeness` | Cases with valid reason/evidence / cases needing evidence | Auditability/investigability. |
| `source_coverage_pct` | Computed from manifest before routing | Prevents "0 errors" when sources send nothing. |

### 12.4. Four Distinct Alerts That Look Alike as "Pipeline Errors"

1. **Quarantine rate rises**, especially after schema changes: suspect data contract/parser regression.
2. **Retry backlog rises while input validity holds steady**: suspect dependency outage, rate limits, or under-provisioned workers.
3. **DLQ exhaustion rises after a long outage**: deadline/attempt policy may be too tight or service unrecovered; redrive by cohort once root cause is fixed.
4. **Missing expected rises while quarantine/retry drop**: source may **not be sending data**, not a cleaner pipeline.

Analyze alerts across **source, tenant, event type, schema version, partition, error class, processing stage, and time window**. High quarantine on one new channel may be a schema migration; a retry spike across all sources points to a shared sink.

### 12.5. Quality Gates Combining Severity and Coverage

Illustrative policy:

- **HOLD/BLOCK affected partition** on security violations, confirmed critical financial FAILs, or unresolved payload conflicts on an event ID.
- **Do not CERTIFY batch** if manifest/source completeness falls below SLA or critical rules remain `NOT_EVALUATED`.
- **Allow valid events forward** when policy permits per-event processing and ensures non-passing events stay in quarantine/retry/review with provenance.
- **Never delete quarantine via uncontrolled TTL**; retention and destruction follow policy, keeping metadata that raw expired and cannot replay.
- **Never mark ACCEPTED based on high aggregate quality score** if the specific record fails a critical rule.

Gates must persist **rejection reason, impact scope, and owner**, not just `BLOCK=true`.

## 13. Operational Runbook: From Alert to Evidenced Conclusion

When dashboards show rising `retry_depth`, `quarantine_open_count`, or `DLQ_EXHAUSTED`, operations should not "hit replay all". Workflows must restore throughput while preserving quality, security, and reconcilability.

### 13.1. First-Minutes Triage

| Question | Check | When to prioritize |
|---|---|---|
| Did the source send everything? | Expected manifest, source batch/offset, watermark, and freshness. | When event counts drop or a partition is absent. |
| One source or many? | `source_system`, tenant, schema version, processing stage. | Separate producer bugs from shared dependency outages. |
| Data leak risk? | Restricted reason codes, unexpected payload fields, ACLs. | Security takes priority over throughput. |
| Deterministic errors? | `UNSUPPORTED_SCHEMA`, `NEGATIVE_SALE_AMOUNT`, payload conflicts. | Stop futile retries, quarantine, seek source correction. |
| Transient incident? | 503/timeouts/rate limits, service health, queue lag. | Trip circuit breaker, space out retries. |
| Can independent PASS events ship? | Transaction isolation, consumer contract, quality gates. | Reduce blast radius without bypassing bad data. |
| Retry jobs stuck on leases? | `leased_until`, `lease_version`, worker heartbeat, attempt history. | Crash/timeout or hung worker. |
| Should DLQ redrive immediately? | Root cause fixed? Idempotency? Deadline? Approval? | Only after proving safety. |

**Investigation rule:** keep a **fixed run/cutoff** when reporting causes; late arrivals may update later totals without erasing incident history.

### 13.2. Route-Specific Playbooks

**Deterministic quarantine:**

1. Inspect reason, rule/contract version, and access-controlled raw reference.
2. Check if errors cluster by producer release/schema version.
3. Reconcile source and verify rules apply properly to event type/time.
4. Produce correction or parser fix under change control; assign owner.
5. Run a small re-evaluation dry run, compare outcomes, check downstream.
6. Replay with version; close case with evidence or reject with reason.

**Transient retry:**

1. Inspect dependency health, circuit breaker, queue lag, rate limits.
2. Do not crank up concurrency while a shared dependency is down.
3. Watch retry budget/deadlines, lease expirations, and recovery rate.
4. On recovery, let the scheduler drain via backoff rather than flushing the whole queue at once.
5. On exhaustion, retain in DLQ and plan cohort/versioned redrives.

**Ambiguous review:**

1. Pull evidence from **both sides** at matching snapshot/currency/valid time.
2. Identify authoritative source of truth and owner.
3. Record final decision: verified, corrected, rejected, or still pending.
4. Never let reviewers edit historical raw traces.
5. Monitor review age and escalate past SLA.

**Restricted/security:**

1. Contain further propagation of payload.
2. Restrict access strictly to security owner/authorized group.
3. Audit everywhere raw appeared: topics, logs, object stores, downstream.
4. Execute remediation/retention per security policy.
5. Reprocess only after security conditions are approved.

### 13.3. Incident Postmortems Do Not Just Count Errors

A summary should include:

```text
incident_id / owner / severity / timeline
affected_sources / tenants / event_types / partitions
expected_events / received_events / routed_events
quarantine_count / retry_cohort_count / DLQ_count
critical_rule_fail_count / security_case_count
first_bad_event / last_bad_event / detection_time
source_watermark / processing_cutoff / routing_policy_version
root_cause_evidence / upstream_releases / dependency_events
downstream_consumers_affected / missing_data_window
mitigation / correction / replay_run_id
backfill_verification / recurrence_prevention
```

**Notable indicator:** `retry_depth` can hit 0 because all jobs moved to DLQ, **not because the system recovered**. Read accepted throughput, DLQ backlog, coverage, and wait times together.

## 14. Anti-Patterns Where Error Handling Creates More Errors

| Anti-pattern | Consequence | Proper design |
|---|---|---|
| Retrying every `FAIL` with identical payload infinitely. | Retry storms without fixing bad data. | Separate deterministic/transient/review; bound attempts and deadlines. |
| ACKing broker before persisting decisions durably. | Crashes lose messages without trace. | Commit receipt/route/outbox before ACK. |
| Writing accepted and sending to broker without outbox. | Crash between steps drops or duplicates. | Transactional outbox + consumer idempotency. |
| Treating broker delivery ID as business event ID. | Redeliveries create duplicate transactions. | Identity keys by source/tenant/event/version. |
| Deduping with `DISTINCT` or `MAX(amount)`. | Hides event ID conflicts and silently alters data. | Dedupe verified retries only; quarantine conflicts. |
| Retrying after timeout with a new idempotency key. | Sink can execute side effect twice. | Stable key by business operation. |
| No lease/fencing. | Two workers race on state updates. | Atomic claim, `lease_version`, and CAS/conditional updates. |
| Treating a DB lease as external API exactly-once. | Stale worker can still complete side effect. | External idempotency/ledger reconciliation. |
| No sweeper for max attempts. | Jobs stuck in READY/LEASED forever. | Exhaustion sweeper + owner alert + DLQ outbox. |
| DLQ auto-draining back to retry every minute. | Infinite poison-message loop. | Approved redrives with version/budget. |
| Public quarantine table holding raw PII. | Data leak/access violation. | Secure object references, restricted ACLs, and retention. |
| Deleting raw immediately on rule FAIL. | Impossible to fix, audit, or prove cause. | Retain evidence per policy without overwriting. |
| Replacing negative amounts with 0 to pass gate. | Turns bad data into plausible-looking numbers. | Correction from authoritative source. |
| Putting unarrived messages in DLQ. | Fake DLQs; hides real source presence alert. | Manifest-based missing monitor. |
| Reporting only `COUNT(errors)=0`. | Completely silent missing source shows 0 errors. | Expected population, batch presence, coverage, timeliness. |
| Counting raw receipts as logical event counts. | Retries skew error rates. | Grain-accurate metrics; dedupe before routing. |
| Reporting retry success = successes/attempts when event recovery needed. | Misrepresents fraction of events recovered. | Event-cohort recovery numerator/denominator. |
| Changing a rule and overwriting old `FAIL` to `PASS`. | Destroys provenance and decision timestamps. | New run/version, before–after diff. |
| One queue for all errors with identical ACLs. | Sensitive events leak into general queues. | Security classification and segregated queues/stores. |
| Treating payloads/descriptions as executable instructions. | Untrusted content execution risk. | Treat as data, escape/validate, sandbox review. |

### 14.1. Distinguishing Retry Storms from Data Drift

Sometimes real source traffic grows, raising error receipts while the **logical-event error rate** stays constant. Other times raw receipts spike due to a retry storm while logical events stay flat. These differ:

- **Traffic growth:** check unique events, throughput, source mix.
- **Transport retry spike:** check `raw_receipts − distinct_verified_events` and ACK/consumer lag.
- **Data quality regression:** check rule FAILs over **evaluated population** alongside coverage.
- **Dependency outage:** increases transient retries/latency without necessarily increasing deterministic data FAILs.

A single raw error count chart cannot separate these four phenomena, risking misguided remediation.

### 14.2. Do Not Treat Routing Ratios as Quality Scores

In the example, initial accepted rate `4/12 ≈ 33.33%` answers only **how many events passed immediately**. It **does not** prove `66.67%` of data is wrong; the three retried events may be completely valid, `e10` may be a valid adjustment, and `e11` is policy/security. Dataset quality scoring requires explicit **rule outcomes, applicability, expected denominators, severity, weights, and coverage**.

For **batch certification**, a single `SECURITY_QUARANTINE` event can block release even if most events are accepted; conversely, individual `ACCEPTED` events may be released under a consumer contract while the overall batch stays `HOLD`. Never let one percentage erase safety boundaries.

## 15. Practice Exercises

Exercises use the **14 receipts / 12 received logical events / 13 expected events** dataset from Section 5. Initial observation occurs **after initial decisions commit**, before retry workers or reviewers resolve cases. Event and error codes are illustrative training values, not production recommendations.

### Exercise 1 — Choosing the Right Route per Scenario

1. Classify `e04, e05, e06, e07, e08, e09, e10, e11` into `QUARANTINED`, `RETRY_SCHEDULED`, `REVIEW_PENDING`, and the restricted flow.
2. For `e07/PRODUCT_REFERENCE_PENDING`, what condition makes retrying reasonable? When must it become a confirmed referential integrity failure?
3. For `e09/SINK_TIMEOUT`, why could retries cause duplicate side effects? Give an appropriate idempotency key.
4. For `e10/LEDGER_AMOUNT_DISPUTED`, may you automatically pick the ledger amount or the larger amount?
5. For `e11` with a sensitive payload, why must raw not be copied into the shared DLQ?
6. For `e13` existing only in the manifest, should a fake Kafka message be synthesized and sent to the DLQ?
7. If a received message fails envelope parsing and no `event_id` can be extracted, what key isolates it?
8. If the same ID/version has two differing payloads, why is `MIN(receipt_id)` not proof of the right version?

### Exercise 2 — Computing by Exact Grain

1. Count total physical receipts, received logical events, and expected events.
2. Compute redundant receipts from transport redelivery and surplus rate over raw receipts.
3. Compute accepted, quarantine, retry-scheduled, and review-pending shares **over 12 initially routed logical events**.
4. Compute initial routing coverage and missing expected rate **over 13 expected events**.
5. Can all groups including `e13` be summed and divided by 14 receipts to form an error rate?
6. Why are `2 duplicate receipts` not automatically **two duplicate sales orders**?
7. Suppose a source sends 0 records while the manifest expects 100. If dashboards rely only on raw FAIL counts, what will they show and what metric is missing?

### Exercise 3 — Modifying the PostgreSQL Dataset

1. Run the `WITH raw_receipts(...)` query in Section 6.1; verify all 13 rows and per-event routes.
2. Change `r14` from `e07/sig07` to `e07/sig99`, keeping the reason. What happens to `e07` and why?
3. Add receipt `r15` for `e13` with reason `OK`. Recompute receipts, logical events, accepted, and missing.
4. Add a receipt with `event_id=e02` yet `detected_reason=NEGATIVE_SALE_AMOUNT`. Can one PASS and one FAIL yield accepted?
5. Change `e11` to `reason=UNKNOWN_NEW_REASON`. Under the default `CASE`, what is the route? Should it be published?
6. Change `LEFT JOIN expected→decisions` to `INNER JOIN`. Which event disappears and which coverage metric becomes misleading?
7. If `source_system` and `tenant_id` are added to the data, how must `GROUP BY` and `JOIN` keys change to avoid merging colliding IDs across two tenants?

### Exercise 4 — Retry Policy, Leases, and Idempotency

1. With `base_delay=20 seconds`, `cap=300 seconds`, `max_attempts=4`, compute the four delays without jitter.
2. If HTTP 503 persists past the 30-minute deadline, what state must the job enter once lease/budget expires?
3. Two workers A and B compete to claim a job; what prevents duplicate claims and what prevents worker A from writing stale state after B takes over the lease?
4. Worker A succeeds against the sink, times out, and crashes before DB commit. Which **key** must Worker B use on retry? Why not a new receipt ID?
5. In `dq_retry_jobs`, `attempt_count` increments at claim time. If a worker crashes right after claiming, does that mean the backend actually called the API? Which metrics distinguish this?
6. A job has `attempt_count=max_attempts` yet `status=READY`; without a sweeper, what happens?
7. Why not hold a database transaction open across network calls?
8. If an API returns `Retry-After=120s` while backoff computes 20s, which schedule should policy apply?

### Exercise 5 — Routing Over Time and Recovery Cohorts

Suppose the three retry-eligible events produce these outcomes:

```text
e07: 1 retry claim -> ACCEPTED
e08: 2 retry claims -> ACCEPTED
e09: 4 retry claims -> DLQ_EXHAUSTED
```

1. Compute **event-level** recovery rate and **event-level** exhaustion rate.
2. Compute total retry claims and `successes/claims`, then explain why it differs from event recovery.
3. Count current statuses of the 12 received events **post-retry**, keeping four quarantined and one in review.
4. Why must initial accepted count 4 not be added to current accepted count 6 to make 10 events?
5. If `e07` retries successfully yet against the wrong product catalog version, does `ACCEPTED` automatically prove referential accuracy?
6. If `e09` goes to DLQ on max attempts, can we conclude `e09`'s amount data is wrong?
7. If the entire retry queue empties after moving three jobs to DLQ, should dashboards report the incident recovered?

### Exercise 6 — Designing Quarantine and Evidence

1. List at least ten metadata fields of `dq_quarantine_cases`, distinguishing `receipt_id` and `source_event_id`.
2. Design a case for `e06` with reason `NEGATIVE_SALE_AMOUNT`, policy version, evidence ref, and owner.
3. If the schema parser cannot read an event ID, where does evidence come from? Can a shared `event_id='UNKNOWN'` be assigned to all of them?
4. For `e11`, specify how access, storage, notifications, and redrive approvals differ from `e06`.
5. If an analyst closes a ticket before any correction runs, may the event be marked `ACCEPTED`?
6. When raw quarantine expires under retention, what must the system record? Can a secret raw copy be kept indefinitely?
7. If evidence contains a real account number, what should public dashboards show?

### Exercise 7 — Redrive and Conflicting Errors

1. `e06` initially has `amount=-20` on `SALE`, then gets correction version 2 with `amount=20`. Describe the states and IDs/versions to store.
2. If `e09` committed at the sink yet lost the response, what problem occurs if replaying with a new operation key?
3. If `e04` fails parsing because the producer rolled out schema v2 while the consumer supports only v1, should it retry every 5 seconds? What steps are needed instead?
4. `e10` has order amount differing from ledger: what evidence must be reconciled before picking a source of truth?
5. A new run returns `PASS`. May the old run's `FAIL` be deleted from audit?
6. A reviewer approves a waiver only for tenant T1 on Dec 10: does it apply to all tenants/future dates?
7. If a replay produces two outputs for the same logical event downstream, which controls were missing?

### Exercise 8 — System Architecture and Quality Gates

Propose a pipeline with these components:

```text
ingress receipt / expected manifest / idempotency registry
rule evaluator / quarantine store / retry scheduler
retry workers / DLQ / review queue / secure evidence
accepted outbox / downstream consumer / observability
```

Answer:

1. Choose **transaction boundaries** for ACK, routing decision, retry job, and outbox. Describe a crash between DB commit and ACK.
2. A retry job has a 2-minute lease while the worker API call takes 3 minutes. What happens if B reclaims it? Explain how to block stale state writes and protect external side effects.
3. Which tables need unique constraints? Explain keys containing `source/tenant/event/version/stage`.
4. If the batch aggregate score hits 99% yet there is one security violation, how should the gate behave?
5. If the manifest expects 1,000 events yet 600 arrive with `quarantine=0, retry=0, accepted=600`, can the batch be CERTIFIED?
6. If the source changes event codes and the parser emits `UNKNOWN_REASON` for all, why must the router fail closed?
7. A user asks to "replay the whole DLQ right now". What checks are required beforehand?

### Exercise 9 — Operational KPIs and Management Reporting

1. Draft a dashboard table showing **source presence**, **initial route breakdown**, **retry event recovery**, **DLQ backlog**, **quarantine open/age**, **review SLA**, and **security critical count**.
2. State separate denominators for `retry recovery`, `quarantine rate`, `retry claims`, and `missing expected rate`.
3. Using `e07/e08/e09`, draft a status notice that does not equate three transient errors with three data defects.
4. Explain why falling quarantine counts alongside falling coverage do not prove improving data quality.
5. List at least five metadata fields required to **reproduce** an old decision after a new rule is approved.

## 16. Practical Answers and Solutions

### 16.1. Exercise 1 — Routing Must Reflect Root Cause

| Event | Route | Why |
|---|---|---|
| e04 | QUARANTINED | Unsupported parser/schema; needs source/schema fix or approved evolution. |
| e05 | QUARANTINED | Missing customer ID violates active contract. |
| e06 | QUARANTINED | Negative SALE amount violates validity; never auto-ABS. |
| e07 | RETRY_SCHEDULED | Product catalog behind watermark; wait bounded time. |
| e08 | RETRY_SCHEDULED | Ledger 503 is a transient dependency error. |
| e09 | RETRY_SCHEDULED | Destination timeout; needs idempotent side effect. |
| e10 | REVIEW_PENDING | Order/ledger amount conflict without verified source of truth. |
| e11 | QUARANTINED / RESTRICTED | Payload disallowed on standard storage/streams. |

`e07` retries only while policy states the reference is **incomplete yet expected within deadline**. Once the catalog finalizes on the same snapshot and the ID is still absent, reclassify as a referential integrity FAIL and quarantine. `e09` needs a stable operation key containing tenant/source/event/version/destination/operation; never use receipt ID. `e10` needs evidence from both sides, valid time, and source-precedence policy, rather than arbitrarily taking the larger/smaller/latest value.

`e11` goes to a restricted store with ACLs and a security owner; never copy raw to a shared DLQ. `e13` **has no message**, so presence monitoring tracks and alerts after SLA. For envelopes lacking an event ID, use **`receipt_id` + transport metadata/raw ref** as the temporary quarantine key; a shared `event_id='UNKNOWN'` risks merging unrelated messages. `MIN(receipt_id)` only selects a representative once payloads are proven identical for the same logical event, never proving which conflicting payload is right.

### 16.2. Exercise 2 — Three Denominators

| Quantity | Calculation | Result |
|---|---|---:|
| Raw receipts | Count `r01–r14` | **14** |
| Received logical events | Distinct `e01–e12` after identity check | **12** |
| Expected events | Manifest `e01–e13` | **13** |
| Duplicate receipt surplus | `14 − 12 = 2` | **2** |
| Duplicate receipt surplus rate | `2/14` | **14.29%** |
| Initially accepted | `4/12` | **33.33%** |
| Initially quarantined | `4/12` | **33.33%** |
| Initially retry scheduled | `3/12` | **25%** |
| Initially review pending | `1/12` | **8.33%** |
| Initial routing coverage | `12/13` | **92.31%** |
| Missing expected rate | `1/13` | **7.69%** |

Never lump missing expected into the 12-message routes and divide by 14 receipts; that **mixes grains**. Two physical redeliveries are **two redundant deliveries of verified events**, not two duplicate sales. With manifest expecting 100 yet receiving 0, `COUNT(raw failures)=0` happens simply because **there is no data to evaluate**; presence coverage `0/100=0%` and source timeliness must alert instead of declaring 100% quality.

### 16.3. Exercise 3 — PostgreSQL Checks

The original query returns **13 rows** across `e01–e13`. Changing `r14` to `e07/sig99` gives `e07` two payload signatures: `payload_variants=2`, `route=QUARANTINED`, `reason=CONFLICTING_DELIVERY`. At that snapshot: ACCEPTED **4**, QUARANTINED **5**, RETRY **2**, REVIEW **1**, MISSING **1**; **12** events remain received.

Adding `r15/e13/sig13/OK` yields **15 receipts**, **13 received logical events**, **5 ACCEPTED**, **4 QUARANTINED**, **3 RETRY**, **1 REVIEW**, **0 MISSING_EXPECTED**. Duplicate receipt surplus stays **2** assuming no other redelivery.

If `e02` has one `OK` receipt and one `NEGATIVE_SALE_AMOUNT` receipt, never arbitrarily pick `PASS`; this is a **conflicting delivery/decision**, requiring both pieces of evidence and source event version verification. If `e11` gets an unknown error code, the sample router must **QUARANTINE fail-closed** and check payload safety before allowing raw viewing; an unknown reason is never automatically valid.

Switching `LEFT JOIN` to `INNER JOIN` drops `e13` from the output. Computing coverage over remaining rows easily misreports **12/12 = 100%** instead of **12/13 ≈ 92.31%**. In multi-tenant/multi-source deployments, `GROUP BY` and `JOIN` keys must include `source_system,tenant_id,event_id,version` with proper scope, never merging `e01` of T1 and T2.

### 16.4. Exercise 4 — Retries and Leases

With no jitter: `d1=20s, d2=40s, d3=80s, d4=160s`. Each retry claim is counted **separately** from initial processing and physical receipts. When deadline/max attempts expire and leases expire, the sweeper transitions jobs to `DLQ_EXHAUSTED` with history, stopping claims.

`FOR UPDATE SKIP LOCKED` + transaction prevents two workers from claiming the same DB row concurrently. `lease_version` acts as a fencing token stopping stale workers from writing DB state after a new worker claims the lease. Yet an already-invoked external API may still execute — requiring a **stable idempotency key** and consumer/server-side protection. Never use receipt ID because transport redeliveries mint new IDs.

`attempt_count` increments on claim, so a crash right after claiming **does not prove the API was called**. To distinguish, record `attempt_started_at`, `external_call_started_at`, response/timeout, and completion status separately in audit logs. Never hold DB transactions open during network calls due to lock contention, deadlocks, and timeout risks; claim and commit, call API with timeout, then finalize using the fencing token.

A `READY` job at max attempts is skipped by the claim query and sits idle without a **sweeper**. With `Retry-After=120s`, policy typically requires waiting **at least 120s** (unless exceeding deadline/DLQ decision), never overriding early with 20s just from backoff math.

### 16.5. Exercise 5 — Recovery Cohort

\[
\mathrm{RecoveryByEvent}=\frac{2}{3}=66.67\%.
\]

\[
\mathrm{ExhaustionByEvent}=\frac{1}{3}=33.33\%.
\]

There are **7 retry claims**; `2/7 ≈ 28.57%` is the ratio of **claims resulting in success** assuming one successful claim per recovered event. That is an attempt-level metric distinct from event recovery.

Current statuses across the 12 received events post-retry:

```text
6 ACCEPTED + 4 QUARANTINED
+ 1 REVIEW_PENDING + 1 DLQ_EXHAUSTED = 12
```

Never add initial accepted **4** and current accepted **6** because `e01/e02/e03/e12` are counted twice. `e07` becoming `ACCEPTED` is valid only if rechecked against the right catalog/source version; `e09` going to DLQ due to sink timeout does not mean its amount was invalid. An empty retry queue because jobs moved to DLQ **does not mean the outage resolved**; inspect accepted throughput, DLQ backlog, coverage, and root cause.

### 16.6. Exercise 6 — Safe Quarantine

Minimum metadata can include `case_id,run_id,batch_id,source,tenant,receipt_id,source_event_id,source_version,reason_code,rule_version,raw_object_ref,evidence_ref,access_class,owner,created_at,status,next_review_at`. `receipt_id` is the delivery receipt ID; `source_event_id` is the business identity extracted from a parsed envelope, which may be null.

Case `e06` records `SALE_AMOUNT_VALIDITY FAIL`, reason `NEGATIVE_SALE_AMOUNT`, raw ref, event/ingest timestamps, policy version, owner, and evidence. When event ID is missing, keep receipt/transport ID; never use a shared dummy ID and dedupe on it. For `e11`, use restricted quarantine, tight ACLs, safe-metadata notifications, and require security approval before replay.

A closed ticket alone does not prove data PASSED. When raw expires under retention, record an unreplayable-raw or retention-decision status; never keep secret copies indefinitely outside policy. When evidence contains PII, public dashboards should show only **reasons/categories/counts/controlled opaque evidence references**, never plaintext account numbers.

### 16.7. Exercise 7 — Corrections and Redrive

Preserve:

```text
Run A / e06 version 1 / amount=-20 / FAIL / QUARANTINED
Correction evidence / reviewer / approved at ...
Run B / e06 version 2 / amount=20 / reevaluation
Run B / ACCEPTED if all quality gates pass
Outbox correction/upsert with stable operation key
```

Never use a redelivery's receipt ID as a new business operation key. If the sink already committed yet lost the response, blind replay can double the effect. For unsupported schema v2, update the parser/schema registry or use an approved transformation before reprocessing; do not retry every 5 seconds with the same payload like a transient network glitch.

Case `e10` requires comparing order–ledger at matching `as_of/knowledge_cutoff`, currency, tax, refunds, valid time, correction versions, and source of truth. A new passing run **must never delete** the old failing run. Waivers apply strictly to the approved tenant, date, rule, approval, and expiration window—never system-wide automatically. Downstream duplicates for the same logical event typically point to missing controls among: inbox/outbox dedupe, stable operation keys, unique constraints, idempotent sinks, or correction semantics.

### 16.8. Exercise 8 — Architecture and Gates

In a broker + database system, a sound pattern is:

1. **Receive** broker message.
2. **Commit** receipt/idempotency + routing state + quarantine/retry/outbox in one local transaction.
3. **ACK** broker after commit. On crash post-commit, redelivery is deduped with no extra logical effect.
4. Retry workers claim short-lived leases; call APIs outside transactions; finalize with lease version and outbox.
5. Accepted/outbox consumers also enforce idempotency keys against duplicate delivery.

A 2-minute lease with a 3-minute API call lets B reclaim once A's lease expires. DB needs fencing tokens/conditional updates to reject stale state writes; external APIs need idempotency or well-designed lease/heartbeat/deadline bounds. Never infer external exactly-once from a DB lock.

Unique constraints are needed on technical receipt IDs, logical source events/versions per run, final routing decisions, one active retry job per event/stage/policy, attempt IDs, and outbox idempotency keys. A 99% score does not erase a security violation: critical gates can **BLOCK** the affected scope. Receiving 600/1,000 events with zero errors is **60% presence**, insufficient to certify the batch. Unknown reasons fail closed. DLQ redrives need root-cause fixes, scope, owner/security approval, stable idempotency, dry runs, replay budgets, cutoffs, and audits.

### 16.9. Exercise 9 — Dashboards and Notices

A proper dashboard includes:

| KPI group | Example display |
|---|---|
| Source coverage | `12/13 expected events received = 92.31%` |
| Initial routing | `4 accepted, 4 quarantine, 3 retry, 1 review` |
| Receipt idempotency | `14 receipts, 2 verified redelivery surplus` |
| Retry recovery | `2/3 retry-eligible events recovered` in subsequent cohort |
| DLQ | `1 event exhausted`, case age, owner, and stage |
| Quarantine backlog | `4 cases` initial, open age, and access class |
| Review SLA | `e10 pending`, age, and owner |
| Security | `1 restricted case (e11)`, alert without raw exposure |

**Denominators:** initial quarantine rate over **routed logical events**; event recovery over **retry-eligible logical events** in the same cohort; retry claims are total **attempts**, never event counts; missing expected rate over **expected manifest events**.

Appropriate notice:

> "At batch A cutoff, the system received 12/13 expected logical events (92.31%). Four events were accepted immediately, four quarantined under contract/security policies, three scheduled for retry due to transient dependencies, and one awaits reconciliation. Two receipts were verified transport redeliveries, not new orders. In the subsequent retry cohort, two of three events recovered and one exhausted its budget to DLQ. Batch quality cannot yet be certified complete; missing `e13` and open quarantine/review/DLQ items must be resolved per owner/SLA."

Falling quarantine alongside falling presence/coverage **may indicate data stopped arriving to fail**. To reproduce, retain at least `run_id,raw_snapshot_ref,source_event_version,expected_manifest_version,routing_policy_version,rule_version,knowledge_cutoff,reference_snapshot_id,attempt_history` and evidence. When sources or policies change, create a new re-evaluation run linked to history.

## 17. Production Readiness Checklist for Quarantine and Error Queues

### 17.1. Inputs, Population, and Identity

1. **Accurate grain:** distinguish physical receipts, logical events, evaluations, retry attempts, and expected manifests.
2. **Envelope preflight:** validate source, tenant, event ID/version, schema ID, payload size, timestamp, and digest.
3. **Never drop unparsable messages:** retain receipt-level raw references even when event IDs cannot be extracted.
4. **Evidenced dedupe:** merge only transport redeliveries sharing identity/version/payload; keep both on conflict.
5. **Independent manifest tracking:** do not observe only what the broker delivers; measure source presence, watermarks, and overdue partitions.
6. **Never mix tenants/sources:** idempotency keys, joins, and storage ACLs must respect ID scope.

### 17.2. Routing and Lifecycle

7. **Cause-based routing:** deterministic FAIL → quarantine, transient → bounded retry, ambiguous → review, security → restricted quarantine.
8. **Never turn `NOT_EVALUATED` into PASS or data FAIL:** keep reasons, cutoffs, and unready dependencies explicit.
9. **Never auto-ACCEPT unknown reasons:** fail closed; check safety before exposing raw.
10. **Versioned state machine:** every transition controlled and audited, preserving prior decisions.
11. **Owned quarantine with SLAs:** explicit case states, evidence, corrections, and retention.
12. **Approved reviews:** authoritative sources of truth, scope, validity windows, and evidenced final decisions.
13. **DLQ is not a trash bin:** backlog monitoring, redrive approvals, retention, and automated termination conditions.

### 17.3. Retries, Outbox, and Durability

14. **ACK after durable commit:** receipts/routes/retries/outbox must never vanish on process crash.
15. **Budgeted retries:** max attempts, deadlines, exponential backoff, jitter, `Retry-After`, and circuit breakers.
16. **Fenced leases:** atomic claims via row lock/`SKIP LOCKED`; stale workers cannot mutate DB state.
17. **Idempotent external side effects:** stable operation keys, sink dedupe, or reconciliation after ambiguous timeouts.
18. **Keep network calls out of transactions:** claim and commit, call API with timeout, update with conditional version.
19. **Sweeper for DLQ transitions:** expired/attempt-exhausted jobs must transition and alert.
20. **Outbox/inbox dedupe:** accepted/replay events neither lost nor logically duplicated after crashes.

### 17.4. Evidence, Security, Recovery, and Observability

21. **Sufficient investigation evidence:** reason code, rule/version, raw ref, source, cutoff, reference snapshot, owner, and check timestamp.
22. **Keep raw out of dashboards:** encryption, ACLs, tenant isolation, restricted quarantine, and access auditing.
23. **Govern retention:** TTL/expiry, legal holds where applicable, deletion workflows, and payload-expired statuses.
24. **Never auto-edit amounts/IDs:** corrections come from sources/contracts, never clamping/casting/`COALESCE` fake cleanup.
25. **Authorized, scoped replays:** dry runs, approvals, replay versions, stable idempotency, and rollback/compensation if needed.
26. **Monitor with exact denominators:** never mix raw receipts, received events, expected events, route cohorts, and retry attempts.
27. **Track aging/SLAs:** quarantine, DLQ, review, and retry backlogs by source/tenant/severity.
28. **Never rely on queue depth alone:** combine coverage, accepted throughput, critical FAILs, and dependency availability.
29. **Pin policy versions:** retry, parser, routing, data rules, retention, and scoring models carry effective windows.
30. **Clear reproduce vs. re-evaluate:** preserve history and before–after links on late data, source fixes, or policy changes.

### 17.5. Four Final Self-Check Questions

Before marking an error-handling pipeline **ready**, operators must be able to answer:

1. If a broker redelivers an event after a crash, **is the business event recorded twice?**
2. If zero messages arrive yet the manifest expects data, **do dashboards report the missing source?**
3. If a payload carries sensitive data or unexplained conflicts, **is propagation blocked with evidence securely preserved?**
4. If a job enters the DLQ and is later replayed successfully, **can you view the full failure history, fix rationale, approver, and new outcome?**

If any question lacks a verifiable answer, do not rely on the `ACCEPTED` rate alone to declare the entire pipeline safe or high-quality.

**Key Takeaway:** **Quarantine** shields downstream from ineligible data while enabling fixes; **retry queues** handle transient failures with budgets and idempotency; **DLQs** hold automation-halted failures; **review** provides authoritative resolution for conflicts; **manifests** surface events that never arrived. With accurate grain, access-controlled evidence, no premature ACKs, fenced leases/backoff, independent quality gates, and coverage-aware SQL/Java checks, `DATA_QUALITY` systems recover invalid data without losing, duplicating, or silently legitimizing bad records.
