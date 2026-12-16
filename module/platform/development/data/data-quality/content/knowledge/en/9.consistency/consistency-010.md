# Conflict Resolution Based on Source Priority and Change History

## 1. When Multiple Systems Speak About the Same Entity

A customer has email `lan@crm.example` in the customer relationship management system (CRM), yet `lan@web.example` in the WEB application. The WEB record was updated at 10:00 while the CRM record was updated at 09:00. Which email should the reporting system use?

The answer **cannot simply be "pick the latest record."** If CRM is verified by customer support and prioritized for emails, a newer WEB value does not necessarily carry higher authority. Conversely, the latest shipping address selected by the customer on WEB may be more trustworthy than a contact address in CRM.

The problem grows more complex when:

- An older event arrives **after** a newer event due to network retransmission.
- Two events from the same source share **the same business timestamp yet carry differing values**.
- The priority source sends a **field clear** command while secondary sources retain stale values.
- A record is properly formatted yet unverified, expired, or holds an invalid customer ID.
- A replay run sees more events than an earlier run.

In the **DATA_QUALITY** module, this is a **consistency** problem across multiple representations of the same entity. **Conflict resolution** is the process of detecting disagreeing values, applying approved source-priority policies and change histories, and producing a consolidated value that is **explainable, reproducible, and auditable**.

**Distinguish two conclusions:** a system can **select** a canonical value even while sources conflict. That does not erase the conflict from quality metrics. A group may have `resolution_status = RESOLVED` while still having `cross_source_consistency = FAIL`.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **source priority**, **event recency**, **ingestion time**, **effective time**, and **version history**.
2. Define priority policies **per field**, with scope, effective periods, owners, and versions.
3. Handle **missing values**, **intentional deletes**, **retries**, **late-arriving events**, and **unresolvable order ties** in a controlled way.
4. Design deterministic value-selection algorithms that log rejected candidates and selection reasons.
5. Implement with **PostgreSQL** and **Java 17**, never using `MAX` or arbitrary load order to mask conflicts.
6. Measure disagreement rates, resolvability, coverage, and integrate results into pipeline quality gates.

## 2. Choosing the Right Grain: Entity, Field, and Point in Time

A customer profile often contains many fields with different owners. Thus the reconciliation unit can be:

\[
\text{Resolution Key}
= (\text{entity\_id},\ \text{field\_name},\ \text{as\_of},\ \text{policy\_version})
\]

Where:

- `entity_id`: canonical identifier established by a separate entity-resolution rule. If it is unknown whether two IDs in CRM and WEB refer to the same customer, **never merge them merely because emails match**.
- `field_name`: the field being resolved, e.g., `contact_email`, `delivery_address`, `credit_limit`.
- `as_of`: the business point in time whose state is being reconstructed (valid-time snapshot).
- `policy_version`: approved version of the source-selection ruleset.

The system also needs a **knowledge cutoff**: up to what time events have been ingested and are visible in this run. Two reconciliations sharing `as_of` yet differing in `knowledge_cutoff` can differ due to **late-arriving events**.

### 2.1. Input Event Model

Suppose event table `customer_field_updates` has columns:

| Column | Meaning | Minimal Constraint |
|---|---|---|
| `entity_id` | Canonical customer after identity mapping. | Present, unambiguous identity. |
| `field_name` | Name of the updated field. | Within governed field catalog. |
| `source_system` | Originating source: `CRM`, `WEB`, `ERP`… | Within source catalog. |
| `event_id` | Stable logical ID supplied by source. | Used to deduplicate retries by `(source_system, event_id)`. |
| `event_at` | When the change takes effect per business. | Timestamp with explicit timezone/offset. |
| `ingested_at` | When the system received the event. | Bounds known information. |
| `operation` | `SET` or `CLEAR`. | Never infer from empty strings. |
| `value_text` | Assigned value if `SET`. | Must be null for `CLEAR` per example contract. |

This is a **per-field update** model; a PATCH message **omitting** `field_name = contact_email` means **no change to email**, distinct from an intentionally emitted `CLEAR` update.

**Never collapse these three cases:**

| Situation | Semantics | Response |
|---|---|---|
| No events ever received for this field from this source. | `NO_EVIDENCE`: source provides no current value. | May consider lower-priority source if policy permits. |
| `SET` with `value_text = NULL` or blank contrary to contract. | Malformed/missing payload, unclear intent. | `NOT_EVALUATED` or quarantine event; **never auto-treat as CLEAR**. |
| `CLEAR` with `value_text = NULL`. | Confirmed value-deletion command. | If authoritative source and policy dictate, outcome is `CLEARED`; do not revive old value from secondary source. |

In some applications, `CLEAR` carries reasons: customer deletion request, expired consent, consent withdrawal. When personal data protection applies, falling back to an older source must be weighed very carefully; **prioritize retention/privacy policies over convenience "gap-filling."**

## 3. Why Ingestion-Time Ordering Is Untrustworthy

Consider two CRM events for the same customer and email field:

| Event | `event_at` | `ingested_at` | Value |
|---|---|---|---|
| `crm-201` | 09/12, 10:00 UTC | 09/12, 10:03 UTC | `lan.new@example.vn` |
| `crm-200` | 08/12, 16:00 UTC | 10/12, 13:00 UTC | `lan.old@example.vn` |

Running at 10/12, 15:00 UTC and picking the record with `MAX(ingested_at)` **rolls the email back** to `lan.old@example.vn`, even though it occurred earlier.

Under the contract "value at `as_of` based on event time," you must:

1. Consider only events with `event_at <= as_of`.
2. Consider only events known before `knowledge_cutoff`: `ingested_at <= knowledge_cutoff`.
3. Within **each source, entity, and field**, pick the event with the largest `event_at` in the visible set.
4. **Never use `ingested_at` to break ties** if two events share `event_at` yet differ in value. Require a semantically guaranteed `source_sequence`/`source_version`, or route to manual review.
5. Only after establishing **the current state of each source**, apply priority ordering **across sources**.

Some systems emit source-provided version orders (`revision`, `LSN`, `offset`) more reliable than event clocks. When that is the actual contract, sort keys must follow **the source's logical order** rather than `event_at` alone. Never assume two systems' clocks are perfectly synchronized.

### 3.1. Two Timelines

```mermaid
flowchart TD
    A["Source emits change: event_at"] --> B["CDC/API delivers event"]
    B --> C["Pipeline ingests: ingested_at"]
    C --> D["Snapshot known up to knowledge_cutoff"]
    D --> E["Filter event_at <= as_of"]
    E --> F["Select latest state within each source"]
    F --> G["Apply field/policy-version source priority"]
    G --> H["Canonical value + reason + provenance"]
    H --> I["Cross-source consistency metric / quality gate"]
```

When an event arrives late, the system may need to **re-evaluate** history. That does not make the old record automatically "wrong": distinguish events **not yet known** at the earlier check from events **already known yet wrongly selected**.

## 4. Source Priority Should Be Defined per Field

No single source is most trustworthy for **every** attribute. An illustrative matrix:

| Field | Priority 1 | Priority 2 | Illustrative Business Rationale |
|---|---|---|---|
| `contact_email` | `CRM` | `WEB` | CRM has a contact-email verification workflow. |
| `delivery_address` | `WEB` | `CRM` | Delivery address is chosen directly by customer at checkout. |
| `credit_limit` | `ERP` | No fallback | Credit limits sit under finance authority. |
| `marketing_consent` | Source holding valid consent proof | Per legal policy | Never prioritize solely by recency or resurrect withdrawn consent. |

**These are training assumptions**, not a mandatory architecture. In reality, data owners must confirm the "source of truth" per field and period. Manage policies explicitly, e.g.:

```yaml
policy_id: customer-survivorship
policy_version: "2026-12-v1"
field_name: contact_email
entity_type: customer
scope: "business_unit = retail"
effective_from: "2026-12-01T00:00:00Z"
effective_to: null
source_priority:
  - {source: CRM, rank: 1}
  - {source: WEB, rank: 2}
tie_strategy: quarantine
clear_strategy: authoritative_clear_wins
missing_source_strategy: fallback_to_next_source
minimum_source_quality: approved
owner: "Customer Data Steward"
approval_status: APPROVED
```

This policy states three independent rules:

- **Source priority:** CRM outranks WEB when both have eligible states.
- **Temporal priority:** within CRM, pick the newest update according to trusted source order.
- **Special event handling:** `CLEAR` from the selected source **does not mean "absent data"** permitting auto-fallback; unverified ties go to quarantine.

### 4.1. Prerequisites Before Ranking

Ranking must never be used to "legitimize" corrupt data:

1. Verify **identity mapping**: exactly one canonical entity for the source key during its effective window.
2. Verify **schema and types**: valid `source_system`/`field_name`; parseable timestamps; operation in `SET/CLEAR`.
3. Check payload **completeness/validity**: `SET` carries a contract-valid value; `CLEAR` follows its representation.
4. Check **retries and uniqueness**: identical `(source_system,event_id)` must never carry two differing logical payloads.
5. Check **policy version**: single active priority order, no unresolved overlapping/competing configurations.
6. Check **source trustworthiness**: release, provenance, value verification, and freshness within SLA if contracted.

If priority-1 data is **invalid or the source is broken**, never silently pull from source 2 and call it "consistent." You need an approved fallback policy, log `SOURCE_UNAVAILABLE`/`INVALID_PRIORITY_SOURCE`, and track coverage.

## 5. Reproducible Conflict Resolution Algorithm

Standard workflow for an `(entity_id, field_name)` group:

| Step | Activity | If Unmet |
|---|---|---|
| **1. Lock versions** | Fix `run_id`, `as_of`, `knowledge_cutoff`, `policy_version`, normalization version, and entity mapping. | `NOT_EVALUATED / CONFIG_MISSING`. |
| **2. Expected set** | Pull from manifest/canonical entity list, not only keys with updates. | Without population, full coverage cannot be measured. |
| **3. Validate events** | Type, event ID, keys, `SET/CLEAR`, integrity, and retries. | Quarantine or `NOT_EVALUATED`, never drop silently. |
| **4. Bitemporal filter** | `event_at <= as_of` and `ingested_at <= knowledge_cutoff`. | Events outside cutoffs must not affect run reproduction. |
| **5. One state per source** | Select latest event per source order; handle ties with control. | `UNRESOLVED_SAME_SOURCE_TIE` if two differing values tie on order. |
| **6. Apply priority** | Rank current source states per **field** policy. | `UNRESOLVED_PRIORITY_TIE` or `POLICY_MISSING`. |
| **7. Handle deletes** | Authoritative `CLEAR` marks `CLEARED` per policy. | Never resurrect values from lower-priority sources. |
| **8. Persist evidence** | Canonical value or null, winning source, event ID, timestamp, losing candidates, reason, policy version. | Never store only the final value losing lineage. |
| **9. Post-merge checks** | Cross-field validity, uniqueness, domain bounds, business dependencies. | Quarantine merged record if composite state is invalid. |

### 5.1. Four States of a **Merge Decision**

| Resolution status | Meaning | Canonical Value Present? |
|---|---|---|
| `RESOLVED` | Selected one valid `SET` value based on policy. | **Yes**. |
| `CLEARED` | Authoritative source confirmed value deletion. | **No**, yet a valid policy decision. |
| `UNRESOLVED` | Conflict exists that policy cannot reliably resolve. | **No**, requires manual review. |
| `NOT_EVALUATED` | Missing policy, data, version, or trust conditions. | **No**, fix evaluation prerequisites. |

If no candidate exists for an expected key, use reason `NO_CANDIDATE` under `NOT_EVALUATED` or a dedicated `NO_EVIDENCE` status in detailed systems. **Never infer `CLEARED`** without an explicit CLEAR command.

### 5.2. Separating Merge Decisions from Quality Checks

A profile with `CRM.email = a@crm.example` and `WEB.email = b@web.example` can simultaneously have:

- `resolution_status = RESOLVED` because policy selects CRM;
- `cross_source_consistency = FAIL` because the two sources disagree;
- `completeness = PASS` because a canonical email is present;
- `validity` may `PASS` if the email meets format contracts;
- `accuracy` **remains unproven** without independent verification evidence.

Therefore **never** report "100% consistent" solely because the resolver always picks a value. The system must preserve **`conflict_flag`**, **`winning_source`**, **`losing_sources`**, and insufficient-evidence signals.

## 6. End-to-End Example Set

Suppose approved policy `2026-12-v1`: for `contact_email`, `CRM` is rank 1, `WEB` is rank 2; for `delivery_address`, `WEB` is rank 1, `CRM` is rank 2. Evaluation timestamps:

- `as_of = 2026-12-10 12:00:00+00`.
- `knowledge_cutoff = 2026-12-10 15:00:00+00`.
- `SET` values have passed type checking and versioned contract normalization; email examples are illustrative strings, not proof of live email verification.

| Entity/field | Visible Events | Decision |
|---|---|---|
| `C01/contact_email` | CRM `SET a@crm.example` at 08/12 08:00; WEB `SET b@web.example` at 09/12 10:00. | **RESOLVED → CRM**. WEB is newer yet lower priority; log source disagreement. |
| `C02/contact_email` | Only WEB `SET c@web.example` at 09/12. | **RESOLVED → WEB** via fallback since CRM has no candidate. |
| `C03/contact_email` | CRM sent two differing `SET`s with identical `event_at = 09/12 09:00`; WEB has one value. | **UNRESOLVED**, do not guess one CRM row or silently fall back to WEB. |
| `C04/contact_email` | CRM `SET old@crm.example` on 07/12, followed by `CLEAR` on 09/12; WEB still has `SET web@web.example`. | **CLEARED**, do not resurrect WEB value. |
| `C05/delivery_address` | CRM `SET Địa chỉ CRM`; WEB `SET Địa chỉ WEB`. | **RESOLVED → WEB** because delivery address policy prioritizes WEB. |
| `C06/contact_email` | CRM `SET recent@crm.example` with `event_at` 09/12 10:00, ingested 09/12 10:03; CRM `SET old@crm.example` with `event_at` 08/12 16:00, ingested late 10/12 13:00. | **RESOLVED → recent@crm.example** because latest event is chosen by `event_at`, not ingestion time. |

Across the six observed groups:

- **4** groups have canonical values (`C01`, `C02`, `C05`, `C06`).
- **1** group was intentionally cleared (`C04`).
- **1** group remains unresolved (`C03`).

If the expected population is exactly these six groups and preflight passed, **decision coverage = 5/6 ≈ 83.33%**, while **usable-value coverage = 4/6 ≈ 66.67%**. The two rates differ: `CLEARED` is a valid decision yet **yields no usable value**. A required email field may still fail completeness after being CLEARED, depending on business and privacy policies.

## 7. PostgreSQL: Controlled Ranking by Source and History

The example below uses a small `VALUES` set to run standalone on PostgreSQL. Column `operation` accepts only `SET/CLEAR`; `event_at` and `ingested_at` are `timestamptz`. All displayed timestamps are UTC.

**Example prerequisites:** unique `event_id` after retry deduplication; verified `entity_id` mapping; policy table has no overlapping ranks except detected cases; trustworthy source metadata; `SET` must have non-empty `value_text` and `CLEAR` must have null value.

```sql
WITH updates(
    entity_id, field_name, source_system, event_id,
    event_at, ingested_at, operation, value_text
) AS (
    VALUES
        ('C01','contact_email','CRM','crm-101',
         '2026-12-08 08:00+00'::timestamptz,
         '2026-12-08 08:05+00'::timestamptz,'SET','a@crm.example'),
        ('C01','contact_email','WEB','web-101',
         '2026-12-09 10:00+00'::timestamptz,
         '2026-12-09 10:02+00'::timestamptz,'SET','b@web.example'),
        ('C02','contact_email','WEB','web-201',
         '2026-12-09 11:00+00'::timestamptz,
         '2026-12-09 11:01+00'::timestamptz,'SET','c@web.example'),
        ('C03','contact_email','CRM','crm-301',
         '2026-12-09 09:00+00'::timestamptz,
         '2026-12-09 09:03+00'::timestamptz,'SET','first@crm.example'),
        ('C03','contact_email','CRM','crm-302',
         '2026-12-09 09:00+00'::timestamptz,
         '2026-12-09 09:04+00'::timestamptz,'SET','second@crm.example'),
        ('C03','contact_email','WEB','web-301',
         '2026-12-09 11:00+00'::timestamptz,
         '2026-12-09 11:03+00'::timestamptz,'SET','fallback@web.example'),
        ('C04','contact_email','CRM','crm-401',
         '2026-12-07 10:00+00'::timestamptz,
         '2026-12-07 10:02+00'::timestamptz,'SET','old@crm.example'),
        ('C04','contact_email','CRM','crm-402',
         '2026-12-09 08:00+00'::timestamptz,
         '2026-12-09 08:01+00'::timestamptz,'CLEAR',NULL),
        ('C04','contact_email','WEB','web-401',
         '2026-12-09 12:00+00'::timestamptz,
         '2026-12-09 12:03+00'::timestamptz,'SET','web@web.example'),
        ('C05','delivery_address','CRM','crm-501',
         '2026-12-08 11:00+00'::timestamptz,
         '2026-12-08 11:01+00'::timestamptz,'SET','Dia chi CRM'),
        ('C05','delivery_address','WEB','web-501',
         '2026-12-09 14:00+00'::timestamptz,
         '2026-12-09 14:03+00'::timestamptz,'SET','Dia chi WEB'),
        ('C06','contact_email','CRM','crm-601',
         '2026-12-09 10:00+00'::timestamptz,
         '2026-12-09 10:03+00'::timestamptz,'SET','recent@crm.example'),
        ('C06','contact_email','CRM','crm-600',
         '2026-12-08 16:00+00'::timestamptz,
         '2026-12-10 13:00+00'::timestamptz,'SET','old@crm.example')
),
policy(field_name, source_system, priority) AS (
    VALUES
        ('contact_email','CRM',1),
        ('contact_email','WEB',2),
        ('delivery_address','WEB',1),
        ('delivery_address','CRM',2)
),
visible AS (
    SELECT u.*,
        CASE
            WHEN operation = 'SET'
             AND NULLIF(BTRIM(value_text), '') IS NOT NULL THEN TRUE
            WHEN operation = 'CLEAR'
             AND value_text IS NULL THEN TRUE
            ELSE FALSE
        END AS payload_valid
    FROM updates AS u
    WHERE u.event_at <= '2026-12-10 12:00+00'::timestamptz
      AND u.ingested_at <= '2026-12-10 15:00+00'::timestamptz
),
source_ordered AS (
    SELECT v.*,
        DENSE_RANK() OVER (
            PARTITION BY entity_id, field_name, source_system
            ORDER BY event_at DESC
        ) AS recency_rank
    FROM visible AS v
),
source_state AS (
    SELECT
        entity_id, field_name, source_system,
        MIN(event_at) AS chosen_event_at,
        MIN(event_id) AS evidence_event_id,
        COUNT(*) AS events_at_latest_time,
        COUNT(DISTINCT (operation, value_text)) AS distinct_states,
        BOOL_AND(payload_valid) AS payloads_valid,
        MIN(operation) AS operation,
        MIN(value_text) AS value_text
    FROM source_ordered
    WHERE recency_rank = 1
    GROUP BY entity_id, field_name, source_system
),
priority_ordered AS (
    SELECT s.*, p.priority,
        DENSE_RANK() OVER (
            PARTITION BY s.entity_id, s.field_name
            ORDER BY p.priority
        ) AS priority_rank
    FROM source_state AS s
    JOIN policy AS p
      ON p.field_name = s.field_name
     AND p.source_system = s.source_system
),
top_source AS (
    SELECT *
    FROM priority_ordered
    WHERE priority_rank = 1
),
resolved AS (
    SELECT
        entity_id, field_name,
        COUNT(*) AS sources_at_top_priority,
        MAX(distinct_states) AS max_distinct_states,
        BOOL_AND(payloads_valid) AS all_payloads_valid,
        MIN(source_system) AS selected_source,
        MIN(evidence_event_id) AS evidence_event_id,
        MIN(operation) AS selected_operation,
        MIN(value_text) AS selected_value
    FROM top_source
    GROUP BY entity_id, field_name
)
SELECT
    entity_id, field_name,
    CASE
        WHEN sources_at_top_priority > 1
            THEN 'UNRESOLVED_PRIORITY_TIE'
        WHEN max_distinct_states > 1
            THEN 'UNRESOLVED_SAME_SOURCE_TIE'
        WHEN all_payloads_valid IS DISTINCT FROM TRUE
            THEN 'NOT_EVALUATED_INVALID_EVENT'
        WHEN selected_operation = 'CLEAR'
            THEN 'CLEARED'
        ELSE 'RESOLVED'
    END AS resolution_status,
    CASE
        WHEN sources_at_top_priority = 1
         AND max_distinct_states = 1
         AND all_payloads_valid
         AND selected_operation = 'SET'
        THEN selected_value
        ELSE NULL
    END AS canonical_value,
    selected_source, evidence_event_id
FROM resolved
ORDER BY entity_id, field_name;
```

**Expected results**: `C01` picks CRM, `C02` picks WEB, `C03` ties within same source and remains unresolved, `C04` is CLEARED, `C05` picks WEB, `C06` picks the CRM event with newer `event_at` even though ingested earlier.

### 7.1. Details Protecting Correctness

1. `DENSE_RANK` **retains all events sharing the highest `event_at`** within a source; `ROW_NUMBER` with `ORDER BY event_id` would arbitrarily pick a business meaning when a source lacks trustworthy versions.
2. `COUNT(DISTINCT (operation, value_text))` checks **differing states** at the latest timestamp. If two events share the exact same state, `MIN(event_id)` can serve as **lineage representative**, never using `MIN(value_text)` to resolve two differing values: when `distinct_states > 1`, no value is published.
3. Only after obtaining one state per source is `priority` applied **per field**; the second `DENSE_RANK` detects two sources sharing **the same priority rank**. In real systems, policies should have constraints blocking ambiguous configurations at publish time.
4. `CLEAR` from the chosen source is preserved as `CLEARED`. A `WHERE value_text IS NOT NULL` before ranking would erase the CLEAR command and potentially resurrect stale values.
5. `canonical_value` is intentionally null for `UNRESOLVED` or `NOT_EVALUATED`. **A null value does not mean data was "cleared"**; read it alongside `resolution_status` and `reason_code`.
6. The learning query emits only entity–field pairs having **at least one visible event** and a policy. For full reporting, `LEFT JOIN` against **the expected entity–field population** from a manifest to detect `NO_CANDIDATE`.
7. The query assumes event metadata passed preflight. An event with null `event_at` or an unconfigured source is omitted by some clauses; in production, **count and block/quarantine** those cases separately rather than treating remaining outputs as the whole dataset.

### 7.2. Detecting Sources Lacking Priority Configuration

With real tables `dq_field_updates` and `dq_source_priority`, run a scope check before the resolver:

```sql
SELECT
    u.field_name,
    u.source_system,
    COUNT(*) AS updates_without_policy
FROM dq_field_updates AS u
LEFT JOIN dq_source_priority AS p
  ON p.policy_version = :policy_version
 AND p.field_name = u.field_name
 AND p.source_system = u.source_system
 AND p.valid_from <= CAST(:as_of AS timestamptz)
 AND (
      p.valid_to IS NULL
      OR CAST(:as_of AS timestamptz) < p.valid_to
 )
WHERE u.run_input_id = :run_input_id
  AND u.event_at <= CAST(:as_of AS timestamptz)
  AND u.ingested_at <= CAST(:knowledge_cutoff AS timestamptz)
  AND p.policy_version IS NULL
GROUP BY u.field_name, u.source_system;
```

If rows are returned, handle `POLICY_MISSING`. Also add constraints preventing two policy rows with `(policy_version, field_name, source_system)` from **overlapping**, ensuring exactly one accepted priority order per field. Verify `valid_to > valid_from` and `APPROVED` status before activating policies.

### 7.3. Detecting Conflicting Retries

The same `(source_system, event_id)` must represent **one logical event**, even if ingested multiple times. Here is an example payload-conflict check:

```sql
SELECT
    source_system,
    event_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
        entity_id, field_name, event_at, operation, value_text
    )) AS distinct_logical_payloads
FROM dq_field_updates
WHERE run_input_id = :run_input_id
GROUP BY source_system, event_id
HAVING COUNT(DISTINCT (
    entity_id, field_name, event_at, operation, value_text
)) > 1;
```

If `distinct_logical_payloads > 1`, that is a **same-event-ID conflict** needing source or mapping inspection. If there are only identical copies, deduplicate idempotently by event ID while keeping retry logs for monitoring. Differing `ingested_at` due to retries does not make logical payloads differ; keep **first-seen time** to reproduce knowledge cutoffs accurately.

## 8. Java 17: List-Order-Independent Resolution Modeling

Java can execute the same algorithm inside ingestion/services. The example below assumes events **have been deduplicated by ID**, verifies sources and mappings, and treats blank `SET` or valued `CLEAR` as invalid payloads. Never use `List` order as a tie-breaker.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class CustomerFieldResolver {
    enum Operation { SET, CLEAR }
    enum Decision { RESOLVED, CLEARED, UNRESOLVED, NOT_EVALUATED }

    record Key(String entityId, String fieldName) {}
    record PolicyKey(String fieldName, String source) {}
    record State(Operation operation, String value) {}

    record Update(
        String entityId,
        String fieldName,
        String source,
        String eventId,
        Instant eventAt,
        Instant ingestedAt,
        Operation operation,
        String value
    ) {}

    record SourceState(
        String source,
        int priority,
        boolean ambiguous,
        boolean payloadValid,
        Operation operation,
        String value,
        String evidenceEventId
    ) {}

    record Result(
        Key key,
        Decision decision,
        String canonicalValue,
        String selectedSource,
        String evidenceEventId,
        String reasonCode
    ) {}

    private static boolean validPayload(Update u) {
        return switch (u.operation()) {
            case SET -> u.value() != null && !u.value().isBlank();
            case CLEAR -> u.value() == null;
        };
    }

    public static List<Result> resolve(
        List<Update> updates,
        Map<PolicyKey, Integer> priorities,
        Instant asOf,
        Instant knowledgeCutoff
    ) {
        Objects.requireNonNull(updates);
        Objects.requireNonNull(priorities);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(knowledgeCutoff);

        Map<Key, Map<String, List<Update>>> groups = new HashMap<>();
        Set<String> observedEventIds = new HashSet<>();

        for (Update u : updates) {
            Objects.requireNonNull(u);
            if (u.entityId() == null || u.fieldName() == null
                    || u.source() == null || u.eventId() == null
                    || u.eventAt() == null || u.ingestedAt() == null
                    || u.operation() == null) {
                throw new IllegalArgumentException(
                    "Missing event metadata: validate before resolution");
            }
            // Production: dedupe/verify event ID at ingest, including
            // equality of the logical payload across retries.
            String eventKey = u.source() + "\u0000" + u.eventId();
            if (!observedEventIds.add(eventKey)) {
                throw new IllegalArgumentException(
                    "Duplicate event ID: require upstream idempotent dedupe");
            }
            if (u.eventAt().isAfter(asOf)
                    || u.ingestedAt().isAfter(knowledgeCutoff)) {
                continue;
            }
            Key key = new Key(u.entityId(), u.fieldName());
            groups.computeIfAbsent(key, k -> new HashMap<>())
                .computeIfAbsent(u.source(), k -> new ArrayList<>()).add(u);
        }

        List<Result> results = new ArrayList<>();
        for (var entry : groups.entrySet()) {
            Key key = entry.getKey();
            List<SourceState> sourceStates = new ArrayList<>();
            boolean missingPolicy = false;

            for (var sourceEntry : entry.getValue().entrySet()) {
                String source = sourceEntry.getKey();
                Integer priority = priorities.get(
                    new PolicyKey(key.fieldName(), source));
                if (priority == null || priority < 1) {
                    missingPolicy = true;
                    continue;
                }

                List<Update> fromSource = sourceEntry.getValue();
                Instant newest = fromSource.stream()
                    .map(Update::eventAt)
                    .max(Comparator.naturalOrder()).orElseThrow();
                List<Update> latest = fromSource.stream()
                    .filter(u -> u.eventAt().equals(newest))
                    .toList();

                // Identical SET values or CLEARs with same payload do not conflict.
                Set<State> variants = new HashSet<>();
                for (Update u : latest) {
                    variants.add(new State(u.operation(), u.value()));
                }

                Update evidence = latest.stream()
                    .min(Comparator.comparing(Update::eventId))
                    .orElseThrow();
                boolean valid = latest.stream().allMatch(
                    CustomerFieldResolver::validPayload);
                sourceStates.add(new SourceState(
                    source, priority, variants.size() > 1, valid,
                    evidence.operation(), evidence.value(),
                    evidence.eventId()));
            }

            if (missingPolicy) {
                results.add(new Result(
                    key, Decision.NOT_EVALUATED, null, null, null,
                    "POLICY_MISSING"));
                continue;
            }
            int bestPriority = sourceStates.stream()
                .mapToInt(SourceState::priority).min().orElseThrow();
            List<SourceState> best = sourceStates.stream()
                .filter(s -> s.priority() == bestPriority).toList();

            if (best.size() != 1) {
                results.add(new Result(
                    key, Decision.UNRESOLVED, null, null, null,
                    "EQUAL_PRIORITY"));
                continue;
            }
            SourceState selected = best.get(0);
            if (selected.ambiguous()) {
                results.add(new Result(
                    key, Decision.UNRESOLVED, null, selected.source(),
                    null, "SAME_SOURCE_TIE"));
            } else if (!selected.payloadValid()) {
                results.add(new Result(
                    key, Decision.NOT_EVALUATED, null, selected.source(),
                    selected.evidenceEventId(), "INVALID_SOURCE_EVENT"));
            } else if (selected.operation() == Operation.CLEAR) {
                results.add(new Result(
                    key, Decision.CLEARED, null, selected.source(),
                    selected.evidenceEventId(), "AUTHORITATIVE_CLEAR"));
            } else {
                results.add(new Result(
                    key, Decision.RESOLVED, selected.value(),
                    selected.source(), selected.evidenceEventId(), "SELECTED"));
            }
        }

        results.sort(
            Comparator.comparing((Result r) -> r.key().entityId())
                .thenComparing(r -> r.key().fieldName()));
        return List.copyOf(results);
    }
}
```

**Operational notes on the Java code:**

- The input `List` is already **deduplicated and checked for event ID** before calling. The example throws if `(source,event_id)` still repeats rather than silently picking one; in production, ingestion can accept retries **with identical logical payload**, retain first-seen timestamp, and drop duplicates idempotently. If same event ID carries different content, open a source incident.
- `Map<PolicyKey, Integer>` is **the scope/effective-period-resolved policy approved for the run**, never re-fetched mid-run. Create an immutable snapshot and store `policy_version` alongside results.
- Java `String.isBlank()` recognizes a different Unicode whitespace set than PostgreSQL's default `BTRIM`. Establish **a shared normalization contract** and golden cases before claiming equivalence across all Unicode inputs.
- The code returns only groups with observed events. To produce `NO_CANDIDATE` and measure coverage over all expected customers/fields, join against **the expected entity–field list** in the orchestration layer.
- If the business permits multiple updates at the same `event_at` with a guaranteed `source_sequence`, extend tie-breaking by sequence. Never use lexicographic `eventId` to measure recency; in this example it is purely an evidence ID when states **already match**.

## 9. Handling Late Updates, Historical Corrections, and Deletions

### 9.1. Replays Must Specify Their Mode

**Reproduce:** use the same `raw/event snapshot`, `as_of`, `knowledge_cutoff`, identity mapping, and policy/normalization versions to recreate **results known during the original run**.

**Re-evaluate:** use late-arriving events, fixed source data, or a new policy to re-assess the same business point in time, persisting **a new result**. For instance, at an earlier cutoff the system did not see `crm-200`; at a newer cutoff it sees it, yet the email remains `crm-201` because `crm-200.event_at` is older. Observing a new event does not mean the canonical value must change.

An intentional **correction** to an old event differs from ordinary late arrival. The source must provide `correction_of_event_id`, `revision`, or a reliably ordered version. Relying solely on `event_at` might fail to replace the exact target historical event; design versioned supersession logic.

### 9.2. Bi-Temporal: "True as of When, Known as of When?"

Two questions must remain separate:

1. **What value was effective at 09/12 10:00?** → use valid/business time.
2. **On 10/12 08:00, what did the system know about that value?** → use knowledge/transaction time.

When auditability is required, retain history **queryable across both time axes**. Updating a current table in place without retaining events/releases destroys the ability to explain why today's dashboard differs from yesterday's.

### 9.3. When Is Fallback Permitted?

An error-prone policy is "if CRM lacks a value, use WEB." You must distinguish:

- **CRM never sent the email field:** falling back to WEB may be allowed if policy permits.
- **CRM sent `CLEAR`:** that is a **deletion decision**; illustrative policy forbids fallback.
- **CRM sent an invalid `SET`:** quarantine/`NOT_EVALUATED`, or fall back only if policy explicitly states **allowed, with alert and evidence**.
- **CRM breached freshness:** decide between **stale source quarantine** or **monitored fallback**, rather than blindly prioritizing it.
- **CRM and WEB sent differing values:** CRM may be selected as canonical, yet cross-source disagreement must still be recorded for data stewards.

If profiles contain sensitive data, consent withdrawal/data erasure rights can **override all source-priority rules**. Never run "restore from secondary source" as an unconditional automatic action.

## 10. Metrics: Measure Disagreement, Not Just Resolvability

Track at least two metric groups:

### 10.1. Resolver Outcomes

\[
\text{Decision Coverage}(\%) =
100\times
\frac{\#(\mathrm{RESOLVED})+\#(\mathrm{CLEARED})}
{\#(\mathrm{ExpectedEntityFields})}
\]

\[
\text{Usable Value Coverage}(\%) =
100\times
\frac{\#(\mathrm{RESOLVED\ with\ nonnull\ canonical\ value})}
{\#(\mathrm{ExpectedEntityFields\ requiring\ a\ value})}
\]

If policy allows optional fields to be `CLEARED`, a deletion decision is valid for resolution yet does not count toward **usable value**. For fields requiring values, run separate completeness rules. If the denominator is 0, report `N/A`, never 100%.

### 10.2. Cross-Source Quality

| Metric | Explicit Denominator Definition | Question |
|---|---|---|
| **Cross-source disagreement rate** | Entity–fields where at least two **comparable-eligible sources** provide differing states / entity–fields with two or more eligible sources. | How many groups disagree? |
| **Same-source ambiguous rate** | Groups with two differing values at the same source order / groups having events at the same order. | Are sources violating event ordering? |
| **Unresolved rate** | `UNRESOLVED` entity–fields / expected entity–fields. | How many need human resolution? |
| **Missing-policy rate** | Source/field groups lacking active policy / groups needing configuration. | Is rule coverage incomplete? |
| **Authoritative-clear count** | Groups `CLEARED` per policy in the period. | Are there abnormal spikes in deletions? |
| **Late-event rate** | Events with `ingested_at − event_at` exceeding SLA / measurable events. | Are sources/pipelines arriving late? |
| **Override/source-selection mix** | Groups choosing CRM/WEB/ERP per field / groups with a selected value. | Did source selection shares shift abruptly? |
| **Post-merge validity** | Merged entities passing cross-field constraints / evaluated entities. | Do merged values produce implausible business states? |

**There is no single "conflict rate" without defining what counts as a conflict.** Group `C03` has **intra-source** disagreement; `C01` and `C05` disagree **between two SET sources**; `C04` has one `CLEAR` and one `SET`, which is a **state difference** rather than two differing SET strings. Publish definitions and denominators before comparing dashboards.

### 10.3. Combining Rule Outcomes with Resolution

Example of two independent rules:

- `DQ-CONS-SOURCE-001`: "eligible sources sharing the same semantics must agree on value." Reliable disagreement → consistency **`FAIL`**, **even if the resolver selected a value**.
- `DQ-RESOLUTION-001`: "each expected entity–field must be resolved or validly CLEARED within SLA." If `UNRESOLVED` → **`FAIL`** once eligible and past deadline; if policy or source is unready → **`NOT_EVALUATED`** requiring quality-gate handling.

Persist `rule_id`, `rule_version`, `run_id`, `reason_code`, `source_event_id` alongside `resolution_status`. **Do not count a group with three conflicting candidates as three defective records** in group metrics; count candidate volume in a separate metric.

## 11. Quality Gates, Quarantine, and Remediation Ownership

| Situation | Risk | Recommended Action |
|---|---|---|
| CRM/WEB disagree on email, CRM policy approved. | Report can pick a value yet disagreement persists. | Select CRM, log conflict and alert by threshold; reconcile erroneous source. |
| CRM has two differing email values at same `event_at` without sequence. | No trustworthy ordering. | `UNRESOLVED`; quarantine group, require source to supply revision or fix. |
| Priority source emits `CLEAR`. | Stale secondary value risks unintended resurrection. | Keep `CLEARED`; verify data-protection policy and forbid default fallback. |
| Events share `event_id` with differing payloads. | Signal of retry/mapping bug or source defect. | Block certification of affected groups, investigate ID and provenance. |
| Priority source lost/timed out. | Cannot verify source state. | `NOT_EVALUATED`, alert freshness, and fall back only if policy permits. |
| Post-merge, `country_code` and `postal_code` are incompatible. | Individual source values present yet combination is invalid. | Run cross-field validity, block publishing invalid merged records. |
| Both sources completely absent. | Resolver might emit 0 errors due to empty groups. | Compare against expected entity/field manifest and check batch/source presence. |

Quarantine must store **group key**, candidates and provenance, applied policy, unresolvability reason, accountable owner, incident priority, and retry timestamp. For sensitive data, store only permissioned fingerprints/references in alert tables, never exposing personal values.

### 11.1. End-to-End Pipeline

```mermaid
flowchart TD
    A["Raw source events"] --> B["Profiling / normalize / validate"]
    B --> C["Entity mapping + dedupe event ID"]
    C --> D["As-of + knowledge cutoff"]
    D --> E["Latest source state (SET/CLEAR)"]
    E --> F["Field-level priority policy"]
    F --> G{"Decision?"}
    G -->|RESOLVED / CLEARED| H["Canonical view + provenance"]
    G -->|UNRESOLVED| I["Review/quarantine"]
    G -->|NOT_EVALUATED| J["Config/reference/coverage incident"]
    H --> K["Cross-source & post-merge checks"]
    K --> L{"Quality gate passed?"}
    L -->|Yes| M["Publish + metrics"]
    L -->|No| I
    I --> N["Fix upstream / approve policy / replay"]
    J --> N
    N --> D
```

A practical workflow monitors **per-source freshness**, **event volume**, **shifts in selected-source mix**, **CLEAR counts**, **overdue events**, **conflict rates**, and **manual resolution time**. Anomalies are investigation signals; never silently tweak priority policies to quiet alerts.

## 12. Common Mistakes

| Mistake | Consequence | Right Principle |
|---|---|---|
| Picking `MAX(ingested_at)` as current value. | Late old events overwrite newer events. | Use verified source order `event_at/sequence`; use `ingested_at` for knowledge cutoff. |
| Using one priority order for the entire customer profile. | Authoritative fields get wrongly overwritten. | Policy **per field and scope**. |
| Filtering out `NULL` before ranking. | CLEAR commands vanish, old values revive. | Separate absent field, malformed SET, and confirmed CLEAR. |
| Using `ROW_NUMBER ORDER BY event_id` to break ties on conflicting data. | Technically deterministic yet business-unfounded choice. | Require source sequence/version or mark UNRESOLVED. |
| Omitting change history and policy versions. | Dashboards/audits become unreproducible. | Pin run, as-of, cutoff, source release, mapping, policy/version. |
| Treating "picked winning source" as consistent data. | Masks conflict rates. | Separate `resolution_status` from `consistency_outcome`. |
| Auto-falling back when priority source sends CLEAR or errors. | Risks reviving deleted data and hiding failures. | Explicit fallback policy and deletion governance. |
| Using arbitrary regex/normalization to force sources to match. | Destroys raw data, creates false matches. | Versioned normalization, raw lineage, semantic testing. |
| Reporting metrics only on groups with events. | Data-less groups disappear. | Join expected entity–field population and track coverage. |
| Skipping post-merge relationship checks. | Multi-source field combinations can be nonsensical. | Run post-merge validity/consistency checks. |

## 13. Practice Exercise: Reproducible Resolver

Apply the policy and six groups from Section 6, assuming all updates are valid and deduplicated. Unless stated otherwise, `as_of = 2026-12-10 12:00 UTC` and `knowledge_cutoff = 2026-12-10 15:00 UTC`.

### Exercise 1 — Selecting Sources and Explaining

1. Determine `selected_source`, `canonical_value`, and `resolution_status` for `C01`–`C06`.
2. Why does `C01` not choose WEB despite WEB's update being newer? Why does `C05` choose WEB?
3. Why cannot `C03` pick the CRM value with smaller `event_id` or newer `ingested_at`?
4. If `C04` has a WEB record holding an old value, may WEB be used after CRM sent CLEAR?
5. Compute `decision coverage` and `usable-value coverage` when expected population is exactly these six groups.

### Exercise 2 — Late Events and Replays

For `C06`, suppose an early evaluation had `knowledge_cutoff = 2026-12-10 12:00 UTC`, followed by a re-evaluation at 15:00 UTC.

1. Which CRM events does each run observe?
2. Does the canonical value differ? Why?
3. If the late event had `event_at = 2026-12-10 11:00 UTC` and a different value, how might the outcome change?
4. What metadata must be retained to reproduce both evaluations?

### Exercise 3 — Policy Changes and Deleted Data

The data owner wants to change `contact_email` priority to WEB before CRM starting December 11.

1. If `as_of` remains Dec 10 and the old policy version is used, should `C01`'s result change?
2. If re-evaluating under the new policy, should a new run/version be recorded and before–after compared?
3. If a customer already requested email deletion, why can pulling WEB from old data pose risks?
4. Propose an approval, shadow-run testing, and rollback mechanism for policies.

### Exercise 4 — Writing SQL and Java

1. Extend the PostgreSQL query with a join against `expected_entity_fields` to emit `NOT_EVALUATED / NO_CANDIDATE` for groups with zero events.
2. Add a query detecting duplicate `event_id` with differing payloads, then state the quality-gate action.
3. In Java, write a test reversing the order of `List<Update>` and comparing outputs; results must not change with input order.
4. Add a rule checking `source_sequence` if the source guarantees monotonic increase, and explain why `event_id` cannot serve as a sequence on its own.
5. Construct a blank `SET` value case on the priority source; explain why it differs from `CLEAR`.

### Reference Answers

| Group | Conclusion |
|---|---|
| `C01` | `RESOLVED` → `a@crm.example` from CRM; disagreement with WEB exists. |
| `C02` | `RESOLVED` → `c@web.example` from WEB since CRM has no candidate. |
| `C03` | `UNRESOLVED_SAME_SOURCE_TIE`; two differing CRM events share the same `event_at`. |
| `C04` | `CLEARED` by CRM; **do not** use WEB value to fill the gap. |
| `C05` | `RESOLVED` → `Dia chi WEB` because `delivery_address` prioritizes WEB. |
| `C06` | `RESOLVED` → `recent@crm.example`; older event despite late ingestion does not win. |

**Decision coverage** = `(4 RESOLVED + 1 CLEARED) / 6 = 5/6 ≈ 83.33%`; **usable-value coverage** = `4/6 ≈ 66.67%`. These metrics apply strictly to the six-group population in the exercise; never extrapolate them as the consistency rate for all customers in the system.

For `C06`, the 12:00 cutoff on Dec 10 observes only `crm-601`; the 15:00 cutoff also sees `crm-600` yet still picks `crm-601` due to its newer `event_at`. If a new late event arrives with `event_at = 10/12 11:00` (without tie/sequence conflict), the as-of state can change during re-evaluation; retain raw snapshots, cutoffs, policy versions, and event lineage.

Policy changes must create **a new version with an effective date**. Never overwrite original results when running in reproduce mode. For data deleted under privacy rights, automatic fallback to older copies may violate erasure intent; block with dedicated rules. When a priority-source event has a blank `SET`, it is a **malformed payload**, not a valid CLEAR command.

## 14. Checklist for Implementing Multi-Source Conflict Resolution in Pipelines

1. **Right identity and grain:** one canonical entity, one field, one state at the business milestone; governed source mappings.
2. **Both time dimensions:** know `event_at`/valid time and `ingested_at`/knowledge cutoff; include version/sequence if source commits to it.
3. **Per-field source priority:** scope, effective periods, ranks, policy versions, data owners, approvals, and fallback rules.
4. **Clear change semantics:** separate absent events, PATCH omitting fields, malformed `SET`, and authoritative `CLEAR`.
5. **No arbitrary tie-breaking:** identical source order with differing payloads → `UNRESOLVED` unless a trustworthy version order exists.
6. **Pre- and post-merge checks:** completeness, validity, versioned normalization, identity, uniqueness, cross-field relationships.
7. **Decision evidence:** winning source/event ID, losing candidates, reason, as-of, cutoff, policy/normalization versions.
8. **Proper metric denominators:** disagreement, ambiguity, decision coverage, usable-value coverage, source freshness, and no-candidate counts.
9. **Sound quality gates:** separate resolved conflicts from unresolved ones, missing policies, reference defects, and late arrivals.
10. **Recovery and auditing:** quarantine, owners, idempotent replay, reproduce/re-evaluate modes, and before–after result history.

**Key Takeaways:** Conflict resolution is not blindly picking the "newest" value or picking the highest-priority source while erasing all evidence of disagreement. A trustworthy consistency mechanism must **lock timestamps and versions**, know **which source holds authority per field**, handle **deletions, historical corrections, and late events** per contract, and separate **canonical selection** from **quality check outcomes**. Combining SQL/Java, lineage, metrics, and quality gates enables DATA_QUALITY to maintain consolidated data that is explainable, reproducible, and sustainably monitorable.
