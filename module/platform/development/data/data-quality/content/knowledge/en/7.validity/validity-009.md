# Validating Business States and State Transitions

## Learning Objectives

In the **Validity** chapter of the **DATA_QUALITY** module, business states must not only belong to an allowed value list—they must also **be reached in the right sequence and under valid conditions**. An order state of **PAID** is lexically valid; yet if the order was just **CREATED** and never confirmed, jumping straight to **PAID** may violate workflow rules.

This lesson explains how to evaluate both **state/domain validity** and **transition validity**. It forms part of holistic data quality assessment across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners will practice data profiling, rule and metric design, anomaly detection, defect handling, and pipeline monitoring with SQL/Java.

After completing this lesson, learners can:

1. Distinguish states that are **valid by type/enumeration** from state transitions that are **valid by sequence, authority, and business guards**.
2. Model an entity's lifecycle using a **state machine**, transition edge table, and initial/terminal states.
3. Analyze event logs to detect **disallowed jumps**, duplicate events, missing history, out-of-order arrivals, and unsatisfied guards.
4. Design **numerators, denominators, and eligible populations** for state validity and transition validity metrics; classify PASS, FAIL, and UNKNOWN.
5. Use **PostgreSQL** to profile state sequences and **Java 17** to reconstruct accepted states.
6. Propose quarantine strategies, monitoring, idempotent replay, and protections for business decisions.

> **Core takeaway:** **Every state in a sequence can be valid individually while the sequence as a whole is invalid.** Domain validation is necessary; validating transitions and business preconditions is what safeguards the entity lifecycle.

## 1. Why Checking an Allowed State List Is Not Enough

An `order_snapshot` table has an **`order_state`** column taking values CREATED, CONFIRMED, PAID, FULFILLING, DELIVERED, COMPLETED, CANCELLED, REFUND_REQUESTED, REFUNDED.

The query below verifies only **whether the current value belongs to the allowed set**:

~~~sql
SELECT order_id, order_state
FROM order_snapshot
WHERE order_state IS NULL
   OR order_state NOT IN (
       'CREATED', 'CONFIRMED', 'PAID', 'FULFILLING',
       'DELIVERED', 'COMPLETED', 'CANCELLED',
       'REFUND_REQUESTED', 'REFUNDED'
   );
~~~

Suppose this query returns zero rows. That **does not prove** orders followed a valid workflow. For example:

| Sequence | Each State Valid? | Transition Valid? |
|---|---|---|
| CREATED → CONFIRMED → PAID | Yes | Yes, under lesson rules |
| CREATED → PAID | Yes | **No**, skipped CONFIRMED |
| CREATED → CANCELLED → CONFIRMED | Yes | **No**, left terminal state CANCELLED |
| CREATED → CONFIRMED → PAID → PAID | Yes | **No**, if the log records distinct state *changes* |
| CREATED → CONFIRMED → PAID → REFUND_REQUESTED → REFUNDED | Yes | Yes, if refund conditions are satisfied |

These cases illustrate a **hypothetical business contract**. Real systems might permit CREATED → PAID directly, allow reopening CANCELLED orders, or emit self-transitions in snapshot logs. Never **infer workflow rules from examples or observed frequency alone**; business owners must confirm the effective state machine version.

### 1.1. Distinguishing States from Events

- **State:** current attribute of an entity at a moment in time, e.g., order is currently PAID.
- **Transition:** action/occurrence changing prior state to next state, e.g., CONFIRMED → PAID.
- **Event:** record of a change or change intent; should carry `event_id`, `order_id`, timestamp, sequence/version, and source metadata.
- **Command:** request to change state; may **be rejected** for failing guards or permissions.
- **Snapshot:** point-in-time state image; the final state alone is **insufficient to reconstruct full history**.

For example, a client sends a payment command **twice**. The system may handle the second command idempotently without **emitting another state transition**, even though the user sent duplicate requests. That differs from two distinct `event_id`s in a state-change log both claiming PAID → PAID.

## 2. Designing a Business State Machine

A state machine is defined by:

- **S:** set of accepted states.
- **S₀:** valid initial state; CREATED in this example.
- **T:** set of directed transitions **(from_state, to_state)** allowed.
- **F:** set of terminal states, e.g., COMPLETED, CANCELLED, REFUNDED.
- **Guard:** additional preconditions, e.g., verified payment evidence, actor authorization, or approved refund request.
- **Action / side effect:** work triggered only after a valid transition, e.g., dispatching shipment, posting payment, issuing refund.

### 2.1. Example Order State Machine

~~~mermaid
flowchart LR
    A["CREATED"] --> B["CONFIRMED"]
    A --> X["CANCELLED"]
    B --> C["PAID"]
    B --> X
    C --> D["FULFILLING"]
    D --> E["DELIVERED"]
    E --> F["COMPLETED"]
    C --> R["REFUND_REQUESTED"]
    E --> R
    R --> Z["REFUNDED"]
~~~

In this illustrative model, **COMPLETED, CANCELLED, and REFUNDED are terminal states** with no outgoing edges. There is no PAID → PAID edge; repeated identical states are valid only if the feed is a **snapshot/heartbeat** or duplicate events are handled per a dedicated contract.

| From | Valid To | Business Guards Typically Required |
|---|---|---|
| CREATED | CONFIRMED, CANCELLED | Order exists, unprocessed, and actor is authorized |
| CONFIRMED | PAID, CANCELLED | Verified payment evidence when moving to PAID |
| PAID | FULFILLING, REFUND_REQUESTED | Payment settled; fulfillment or refund rules met |
| FULFILLING | DELIVERED | Reliable delivery confirmation |
| DELIVERED | COMPLETED, REFUND_REQUESTED | Valid closure or return/refund initiation |
| REFUND_REQUESTED | REFUNDED | Verified refund execution |
| CANCELLED, COMPLETED, REFUNDED | None | End of lifecycle in this rule version |

This table is **lesson rule v1**, not a universal e-commerce specification. Systems with partial returns, delivery failures, post-payment cancellation, order edits, or split shipments need distinct states, guards, and rules.

### 2.2. A Valid Edge Can Still Lack Guard Preconditions

CONFIRMED → PAID appears in the graph yet is **insufficient alone to declare the transition valid**. You may need to verify:

- Does the payment transaction have **evidence from a trusted source**, with matching amount, currency, and `order_id`?
- Is the calling user or service authorized to act on this entity?
- Was the current state still CONFIRMED when the command executed?
- Is the event replayed or sent by an outdated source?
- Were time deadlines or transition timing windows satisfied?

**Edge validity**, **guard validity**, **payment evidence accuracy**, and **timeliness** are interrelated yet distinct checks. Never treat `status = PAID` or `verified=true` self-reported inside an untrusted payload as proof of payment capture.

## 3. Data Required to Validate History

An event table must provide enough information to identify **"prior state"** and **"next state,"** or enough data to reconstruct them.

| Field | Meaning | Why Needed? |
|---|---|---|
| `order_id` | Business entity identifier | Partition history per order |
| `event_id` | Unique event identifier | Detect and deduplicate replayed events |
| `sequence_no` / `aggregate_version` | Monotonically increasing per-entity version | Establish logical order and detect gaps |
| `from_state`, `to_state` | Prior/next state if supplied by source | Cross-check declared precondition against actual state |
| `event_at` | Time event occurred | Analyze latency and chronological order |
| `ingested_at` | Time system received event | Spot late or out-of-order arrivals |
| `command_id` / `correlation_id` | Request or workflow correlation ID | Distinguish retries, new actions, and related chains |
| `actor`, `source_service` | Who/which service requested the change | Verify permissions, trusted source, and accountability |
| `rule_version` | Effective state-machine version | Evaluate rules valid at event time |
| `evidence_reference` | Link to verified receipt/transaction | Enforce guards and investigate incidents |

A system storing only **current status** usually **lacks evidence** to validate past transitions. You cannot interpolate "passed through CONFIRMED" merely from seeing current state PAID. When history is incomplete, emit **UNKNOWN_HISTORY** or inspect the authoritative source rather than assuming everything passed.

### 3.1. Event Ordering and Late Arrivals

Never blindly sort sequences by **`ingested_at`**: event 3 can arrive over the network before event 2. When a reliable monotonic **`sequence_no`** or version exists, use it to establish logical order, then compare `event_at` to spot clock defects or temporal violations.

- **Missing sequence:** e.g., 1, 2, 4 suggests event 3 may be missing. Never immediately declare 2 → 4 an invalid jump if the intermediate event simply hasn't arrived; emit **UNKNOWN_GAP**.
- **Duplicate `event_id`:** may be legitimate redelivery; deduplicate by key and idempotency before checking edges. If the same `event_id` carries differing payloads, raise a conflict for investigation.
- **Duplicate sequence with different `event_id`:** indicates version contention or broken source emission; never arbitrarily pick one.
- **Late events:** wait up to watermark/grace period per policy; pre-cutoff verdicts may be PROVISIONAL.
- **Correction events:** require effective-version chains and audit trails; never silently delete history.
- **Workflow version changes:** apply the state machine effective for each event or execute an approved migration.

## 4. Defining Validity Metrics for States and Transitions

A DQ metric must declare **counting unit, scope, eligible population, numerator, denominator, and insufficient-evidence cohorts**.

### 4.1. State/Domain Validity

The counting unit is an **event or snapshot** requiring a state, not automatically an order.

~~~text
E_state = events/snapshots in period and rule version obligated to carry a state
D_state = count of elements in E_state
P_state = count of elements whose state belongs to S under that version

State validity = 100 × P_state / D_state
~~~

NULL or out-of-list states fail if state is required. Records lacking scope metadata should be separated as **UNKNOWN_SCOPE** rather than dropped from reports.

### 4.2. Initial-State Validity

Assuming history starts at entity creation with complete events:

~~~text
E_initial = entities with complete initial history in the period
D_initial = count of entities in E_initial
P_initial = count of entities whose first event enters CREATED

Initial-state pass rate = 100 × P_initial / D_initial
~~~

If consumption starts mid-lifecycle or initial events are missing, **never treat the first observed state as a confirmed invalid initialization**. Place those entities in **UNKNOWN_HISTORY** and check baseline snapshots or earlier source logs.

### 4.3. Transition Validity

Evaluate each pair of **consecutive state-changing events for the same entity** with complete logical order:

~~~text
E_transition = pairs (prior state, next state) with complete history
D_transition = count of pairs in E_transition
P_transition = pairs in edge table T with verified guards
F_transition = pairs with confirmed violations
Q_transition = pairs lacking sufficient evidence (history gap, missing guard, missing version)

Once E is established:
D_transition = P_transition + F_transition + Q_transition
Strict pass rate = 100 × P_transition / D_transition
Unknown rate     = 100 × Q_transition / D_transition
~~~

Distinguish two metrics in reporting:

- **Graph transition validity:** does the edge exist in T for the observed state pair and rule version?
- **Business transition validity:** is the edge valid **and the guard independently verified**? Without guard evidence, never mark business transition as PASS.

Some items are **not applicable**: repeated-state snapshot rows when no transition event occurred, or events outside the measured state flow. Never count them automatically as PASS transitions.

### 4.4. Per-Entity vs. Per-Event Rates

| Metric | Denominator | When to Use? |
|---|---|---|
| **Valid transition pair** rate | Eligible transition pairs | Monitor event-stream quality |
| **Fully valid lifecycle order** rate | Orders with sufficient history | Measure share of completely clean entities |
| **Orders with ≥ 1 violation** rate | Orders with sufficient history | Estimate number of entities needing investigation |
| **Events with in-domain state** rate | Events requiring a state | Detect bad enum values or unmapped codes |

An order undergoing 100 transitions should not carry 50× weight when measuring **affected-order rate**; conversely, when measuring **transition quality**, each transition pair counts once. Name metrics accurately—never call them simply "99% valid statuses."

## 5. PostgreSQL Practice: Finding Anomalous State Transitions

This example uses **PostgreSQL** with temporary tables. Data simulates a **complete event log from order creation**, not snapshots, where **`event_id`** distinguishes distinct events from redeliveries.

### 5.1. Creating the State Catalog and Allowed Edge Table

~~~sql
CREATE TEMP TABLE state_catalog (
    state_code  text PRIMARY KEY,
    is_terminal boolean NOT NULL
);

INSERT INTO state_catalog VALUES
('CREATED', false),
('CONFIRMED', false),
('PAID', false),
('FULFILLING', false),
('DELIVERED', false),
('REFUND_REQUESTED', false),
('COMPLETED', true),
('CANCELLED', true),
('REFUNDED', true);

CREATE TEMP TABLE allowed_transitions (
    from_state text NOT NULL REFERENCES state_catalog (state_code),
    to_state   text NOT NULL REFERENCES state_catalog (state_code),
    PRIMARY KEY (from_state, to_state)
);

INSERT INTO allowed_transitions VALUES
('CREATED', 'CONFIRMED'),
('CREATED', 'CANCELLED'),
('CONFIRMED', 'PAID'),
('CONFIRMED', 'CANCELLED'),
('PAID', 'FULFILLING'),
('PAID', 'REFUND_REQUESTED'),
('FULFILLING', 'DELIVERED'),
('DELIVERED', 'COMPLETED'),
('DELIVERED', 'REFUND_REQUESTED'),
('REFUND_REQUESTED', 'REFUNDED');
~~~

Terminal states have no outgoing edges in this table. To change production workflows, **approve and version the edge table**—never add edges merely because bad data appears frequently.

### 5.2. Creating the Simulated Event Log

~~~sql
CREATE TEMP TABLE order_state_events (
    order_id    text NOT NULL,
    event_id    text PRIMARY KEY,
    sequence_no integer NOT NULL,
    to_state    text,
    event_at    timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    UNIQUE (order_id, sequence_no)
);

INSERT INTO order_state_events (
    order_id, event_id, sequence_no,
    to_state, event_at, ingested_at
)
SELECT
    v.order_id,
    v.event_id,
    v.sequence_no,
    v.to_state,
    TIMESTAMPTZ '2026-11-05 08:00:00+07'
        + v.sequence_no * interval '1 minute',
    TIMESTAMPTZ '2026-11-05 08:00:00+07'
        + v.sequence_no * interval '1 minute'
        + interval '30 seconds'
FROM (VALUES
    ('O101', 'O101-1', 1, 'CREATED'),
    ('O101', 'O101-2', 2, 'CONFIRMED'),
    ('O101', 'O101-3', 3, 'PAID'),
    ('O101', 'O101-4', 4, 'FULFILLING'),
    ('O101', 'O101-5', 5, 'DELIVERED'),
    ('O101', 'O101-6', 6, 'COMPLETED'),

    ('O102', 'O102-1', 1, 'CREATED'),
    ('O102', 'O102-2', 2, 'PAID'),

    ('O103', 'O103-1', 1, 'CREATED'),
    ('O103', 'O103-2', 2, 'CANCELLED'),
    ('O103', 'O103-3', 3, 'CONFIRMED'),

    ('O104', 'O104-1', 1, 'CREATED'),
    ('O104', 'O104-2', 2, 'CONFIRMED'),
    ('O104', 'O104-3', 3, 'PAID'),
    ('O104', 'O104-4', 4, 'PAID'),

    ('O105', 'O105-1', 1, 'CREATED'),
    ('O105', 'O105-2', 2, 'CONFIRMED'),
    ('O105', 'O105-3', 3, 'PAID'),
    ('O105', 'O105-4', 4, 'REFUND_REQUESTED'),
    ('O105', 'O105-5', 5, 'REFUNDED'),

    ('O106', 'O106-1', 1, 'PAID'),

    ('O107', 'O107-1', 1, 'CREATED'),
    ('O107', 'O107-2', 2, 'CONFIRMED'),
    ('O107', 'O107-3', 3, 'PAID'),
    ('O107', 'O107-4', 4, 'REFUND_REQUESTED'),
    ('O107', 'O107-5', 5, 'COMPLETED')
) AS v(order_id, event_id, sequence_no, to_state);
~~~

Total **26 events across 7 orders**. Every `to_state` in this sample belongs to `state_catalog`, yet several transitions are disallowed.

The temporary table uses unique constraints for clarity. In real pipelines, **raw landing must retain duplicates/conflicts** for profiling rather than testing only tables where DB constraints already dropped bad rows. Enforce uniqueness only when building the canonical event set after source verification.

### 5.3. Checking State Domain

~~~sql
SELECT
    count(*) AS total_events,
    count(c.state_code) AS known_state_events,
    count(*) - count(c.state_code) AS invalid_or_null_state_events,
    round(
        100.0 * count(c.state_code) / nullif(count(*), 0), 2
    ) AS state_domain_validity_pct
FROM order_state_events AS e
LEFT JOIN state_catalog AS c
  ON c.state_code = e.to_state;
~~~

Result: **26/26 = 100%**. That number proves only that recorded states belong to the **domain**, not that transition paths were valid.

### 5.4. Comparing Each Event with Its Prior State

Create a classification view ordering each order's history by **`sequence_no`**. **`LAG`** retrieves the immediately preceding observed state; **`ROW_NUMBER`** identifies the first event.

~~~sql
CREATE TEMP VIEW assessed_event_transitions AS
WITH ordered AS (
    SELECT
        e.*,
        lag(e.to_state) OVER (
            PARTITION BY e.order_id
            ORDER BY e.sequence_no
        ) AS from_state,
        row_number() OVER (
            PARTITION BY e.order_id
            ORDER BY e.sequence_no
        ) AS row_no
    FROM order_state_events AS e
)
SELECT
    e.order_id,
    e.event_id,
    e.sequence_no,
    e.row_no,
    e.from_state,
    e.to_state,
    CASE
        WHEN e.row_no = 1 AND e.to_state = 'CREATED'
            THEN 'PASS_INITIAL'
        WHEN e.row_no = 1
            THEN 'FAIL_INITIAL'
        WHEN next_state.state_code IS NULL
            THEN 'FAIL_UNKNOWN_TARGET'
        WHEN prev_state.state_code IS NULL
            THEN 'UNKNOWN_PREVIOUS_STATE'
        WHEN t.to_state IS NOT NULL
            THEN 'PASS_TRANSITION'
        ELSE 'FAIL_TRANSITION'
    END AS verdict
FROM ordered AS e
LEFT JOIN state_catalog AS next_state
  ON next_state.state_code = e.to_state
LEFT JOIN state_catalog AS prev_state
  ON prev_state.state_code = e.from_state
LEFT JOIN allowed_transitions AS t
  ON t.from_state = e.from_state
 AND t.to_state = e.to_state;
~~~

Inspect cases needing investigation:

~~~sql
SELECT order_id, event_id, from_state, to_state, verdict
FROM assessed_event_transitions
WHERE verdict NOT IN ('PASS_INITIAL', 'PASS_TRANSITION')
ORDER BY order_id, sequence_no;
~~~

Expected output:

| Order | Event | From | To | Finding |
|---|---|---|---|---|
| O102 | O102-2 | CREATED | PAID | FAIL_TRANSITION: skipped CONFIRMED |
| O103 | O103-3 | CANCELLED | CONFIRMED | FAIL_TRANSITION: exited terminal state |
| O104 | O104-4 | PAID | PAID | FAIL_TRANSITION: self-transition when log tracks state changes |
| O106 | O106-1 | None | PAID | FAIL_INITIAL: did not start at CREATED under **assumed complete history** |
| O107 | O107-5 | REFUND_REQUESTED | COMPLETED | FAIL_TRANSITION: no valid edge |

**Interpreting O106 properly:** Emit `FAIL_INITIAL` only when the source guarantees **complete history from order creation**. If this were a CDC stream starting mid-lifecycle or missing pre-window events, emit **UNKNOWN_HISTORY** instead of applying a full-history rule to a partial slice.

### 5.5. Computing Separate Rates for Initial States and Transitions

~~~sql
SELECT
    count(*) AS total_events,
    count(*) FILTER (WHERE row_no = 1) AS initial_checks,
    count(*) FILTER (
        WHERE verdict = 'PASS_INITIAL'
    ) AS initial_pass,
    count(*) FILTER (WHERE row_no > 1) AS transition_checks,
    count(*) FILTER (
        WHERE verdict = 'PASS_TRANSITION'
    ) AS transition_pass,
    count(*) FILTER (
        WHERE verdict = 'FAIL_TRANSITION'
    ) AS transition_fail,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_INITIAL'
        )
        / nullif(count(*) FILTER (WHERE row_no = 1), 0), 2
    ) AS initial_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_TRANSITION'
        )
        / nullif(count(*) FILTER (WHERE row_no > 1), 0), 2
    ) AS transition_pass_pct
FROM assessed_event_transitions;
~~~

Results on the sample dataset:

| Total Events | Initial Checks | Initial Pass | Transition Checks | Transition Pass | Transition Fail |
|---:|---:|---:|---:|---:|---:|
| 26 | 7 | 6 | 19 | 15 | 4 |

**Initial pass = 6/7 = 85.71%**; **graph transition pass = 15/19 = 78.95%**. Meanwhile, state/domain validity is **100%**. That is why both levels of validation are essential.

This sample has no sequence gaps, unknown target states, or missing guards; the query measures **graph edges** only. On real data, separate insufficient-evidence cases as UNKNOWN and compute **D = PASS + FAIL + UNKNOWN** to avoid inflating rates by dropping inconclusive events.

### 5.6. Detecting History Gaps and Timestamp Anomalies

~~~sql
WITH ordered AS (
    SELECT
        e.*,
        lag(sequence_no) OVER (
            PARTITION BY order_id ORDER BY sequence_no
        ) AS previous_sequence,
        lag(event_at) OVER (
            PARTITION BY order_id ORDER BY sequence_no
        ) AS previous_event_at
    FROM order_state_events AS e
)
SELECT
    order_id, event_id, sequence_no, previous_sequence,
    event_at, previous_event_at,
    CASE
        WHEN previous_sequence IS NULL AND sequence_no <> 1
            THEN 'MISSING_INITIAL_SEQUENCE'
        WHEN previous_sequence IS NOT NULL
         AND sequence_no <> previous_sequence + 1
            THEN 'SEQUENCE_GAP'
        WHEN previous_event_at IS NOT NULL
         AND event_at < previous_event_at
            THEN 'EVENT_TIME_REVERSAL'
    END AS anomaly
FROM ordered
WHERE (previous_sequence IS NULL AND sequence_no <> 1)
   OR (previous_sequence IS NOT NULL
       AND sequence_no <> previous_sequence + 1)
   OR (previous_event_at IS NOT NULL
       AND event_at < previous_event_at)
ORDER BY order_id, sequence_no;
~~~

On the simulated data, this query returns **zero rows**. In reality, reversed `event_at` may indicate clock skew or corrective events requiring investigation; never silently re-sort by ingestion time. When gaps exist, verify source and watermarks before evaluating pairs straddling the gap.

**Technical limitation of this SQL pattern:** This profiles **adjacent observed states in a log**, not an active workflow engine. If an invalid event was logged, the next event might match an edge out of that invalid state, whereas a stateful workflow engine would have **rejected the bad event without advancing true state**. To protect systems, validate **before committing** against accepted state and guards; the Java code below illustrates that model.

## 6. Controlling State Transitions in Java 17

When processing commands or events, applications must distinguish **the accepted current state** from **the `to_state` claimed by an incoming event**. The example below walks events ordered by `sequenceNo`, rejects disallowed edges without mutating accepted state, and refuses to guess across sequence gaps.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class OrderTransitionInspector {
    enum State {
        CREATED, CONFIRMED, PAID, FULFILLING, DELIVERED,
        COMPLETED, CANCELLED, REFUND_REQUESTED, REFUNDED
    }

    private static final Map<State, Set<State>> EDGES = Map.of(
        State.CREATED, Set.of(State.CONFIRMED, State.CANCELLED),
        State.CONFIRMED, Set.of(State.PAID, State.CANCELLED),
        State.PAID, Set.of(State.FULFILLING, State.REFUND_REQUESTED),
        State.FULFILLING, Set.of(State.DELIVERED),
        State.DELIVERED, Set.of(State.COMPLETED, State.REFUND_REQUESTED),
        State.REFUND_REQUESTED, Set.of(State.REFUNDED)
    );

    public record Event(
        String orderId,
        String eventId,
        int sequenceNo,
        String toState,
        boolean trustedPaymentVerified
    ) {}

    public record Finding(
        String eventId,
        String acceptedFromState,
        String requestedToState,
        String result
    ) {}

    // Call with all events for a single order_id from lifecycle start.
    public static List<Finding> inspectOrder(List<Event> events) {
        List<Event> ordered = new ArrayList<>(events);
        ordered.sort(Comparator.comparingInt(Event::sequenceNo));

        List<Finding> findings = new ArrayList<>();
        Set<String> processedEventIds = new HashSet<>();
        State accepted = null;
        int expectedSequence = 1;
        boolean completeHistory = true;

        for (Event event : ordered) {
            String from = accepted == null ? null : accepted.name();

            // Redelivered event_id: record and skip during replay.
            // Production must also verify payload matches original event.
            if (event.eventId() == null
                    || !processedEventIds.add(event.eventId())) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "DUPLICATE_OR_MISSING_EVENT_ID"));
                continue;
            }

            if (event.sequenceNo() != expectedSequence) {
                completeHistory = false;
                expectedSequence = event.sequenceNo() + 1;
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "UNKNOWN_SEQUENCE_GAP"));
                continue;
            }
            expectedSequence++;

            if (!completeHistory) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "UNKNOWN_HISTORY"));
                continue;
            }

            State requested;
            try {
                requested = State.valueOf(event.toState());
            } catch (IllegalArgumentException | NullPointerException ex) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_UNKNOWN_STATE"));
                continue;
            }

            if (accepted == null) {
                if (requested == State.CREATED) {
                    accepted = requested;
                    findings.add(new Finding(event.eventId(), null,
                            event.toState(), "PASS_INITIAL"));
                } else {
                    completeHistory = false;
                    findings.add(new Finding(event.eventId(), null,
                            event.toState(), "FAIL_INITIAL"));
                }
                continue;
            }

            if (!EDGES.getOrDefault(accepted, Set.of())
                    .contains(requested)) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_TRANSITION"));
                continue; // Do not mutate accepted state.
            }

            // Guard example: value must come from trusted payment verification.
            if (requested == State.PAID
                    && !event.trustedPaymentVerified()) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_PAYMENT_GUARD"));
                continue;
            }

            accepted = requested;
            findings.add(new Finding(event.eventId(), from,
                    event.toState(), "PASS_TRANSITION"));
        }
        return findings;
    }
}
~~~

**Important considerations when using this example:**

- This method assumes input contains **events for exactly one `order_id`**, collected completely from creation. Validate `order_id`, `event_id`, `sequence_no`, and version upstream before invoking it.
- **`trustedPaymentVerified`** must come from a trusted component inspecting **independent payment evidence**, not from a raw boolean self-reported by the client. The code models only the output of that verification step.
- A rejected event **does not update `accepted` state**. Subsequent events evaluate against the last accepted state. If analyzing a **broken historical log** without knowing whether the system actually rejected bad events, compare against authoritative state snapshots rather than asserting current reality.
- When history hits a gap, the code returns UNKNOWN for remaining events rather than skipping across missing steps. If a **verified baseline snapshot** with version exists, you can re-anchor from that point and replay.
- Redeliveries sharing `event_id` should be idempotent; if **two copies with the same `event_id` carry different payloads**, flag a conflict instead of silently dropping.
- In production, state-change commands require **atomic transactions / optimistic locking**, especially under concurrent requests. Example version check on update:

~~~sql
-- Illustrative update against current-state table in production.
-- Succeeds only if order is still CONFIRMED and version is still 7.
UPDATE order_current_state
SET order_state = 'PAID',
    version = version + 1
WHERE order_id = 'O101'
  AND order_state = 'CONFIRMED'
  AND version = 7
RETURNING order_id, order_state, version;
~~~

This `UPDATE` is only the **conditional write step**—it does not verify payment or authorization by itself. Application workflows must verify guards first, append the event, and update state atomically (or via a transactional outbox). If `UPDATE` returns zero rows, state/version changed or the key is missing; re-read and handle conflict rather than **blindly overwriting**.

## 7. Anomaly Detection and Handling Defective Data

### 7.1. Classifying Error Codes by Cause

| Error Code | Symptom | Suggested Handling |
|---|---|---|
| INVALID_STATE_DOMAIN | State is NULL or outside catalog | Quarantine payload; check mapping or version |
| INVALID_INITIAL_STATE | First event under verified complete history is not initial state | Block transition; inspect order-creation source |
| INVALID_TRANSITION | `from → to` edge absent from table T | Keep accepted state unchanged; log incident |
| GUARD_NOT_VERIFIED | Edge allowed, but payment/authorization check missing | Hold request for verification; withhold side effects |
| UNKNOWN_HISTORY | Incomplete history or unknown prior state | Reconcile against source snapshots/logs; do not force FAIL |
| SEQUENCE_GAP | Missing event or version between steps | Request replay from source; await watermark within SLA |
| DUPLICATE_EVENT_ID | Event redelivered | Handle idempotently; verify payload consistency |
| SEQUENCE_CONFLICT | Two distinct events share one version | Quarantine and resolve producer contention |
| TERMINAL_STATE_REOPEN | Command attempts to leave a terminal state without rule | Block or route to a separate workflow version |
| EVENT_TIME_REVERSAL | Event timestamp moves backward relative to version | Investigate clock skew, time zones, and source |

**Quarantining never means erasing events from quality metrics.** Pipelines may prevent bad events from mutating business state while keeping **error counts, reason codes, versions, sources, timestamps**, and raw references for lineage. Avoid writing sensitive fields into unrestricted logs.

### 7.2. Responding by Business Impact

- **Order ready for dispatch while PAID state lacks verification:** hold fulfillment, reconcile with payment verifier and operations owner; never force PAID.
- **CANCELLED order receives CONFIRMED event:** alert workflow team; do not reopen unless current policy explicitly allows it.
- **Event sequence 4 arrives before sequence 3:** buffer/wait up to approved watermark; if still missing after deadline, emit UNKNOWN_HISTORY and request replay.
- **Retry with already-processed `event_id`:** return idempotent response without re-triggering shipment or refund side effects.
- **Workflow update effective on a specific date:** apply `rule_version` per effective window; do not retroactively mark older valid history as failing when rules change.

### 7.3. Preserving Auditability

Never delete "bad" events just to inflate transition validity rates. Instead:

1. Preserve raw events and provenance (source, version, `event_id`, timestamps, payload hash).
2. Record check outcomes and authorized disposition: accepted, rejected, quarantined, duplicate, pending verification.
3. Maintain canonical accepted state per rules with change history.
4. When fixing source issues, emit identified, versioned correction/replay events linked to the incident.
5. Recompute window metrics after backfill while keeping both initial and restated snapshots.

## 8. Monitoring Lifecycle Validity in Pipelines

A Data Quality dashboard needs independent metrics rather than one composite "99% validity" score.

| Metric | Numerator / Denominator | Purpose |
|---|---|---|
| **State/domain pass rate** | Events with `to_state` in catalog / events requiring state | Catch bad values or unknown mappings |
| **Graph transition pass rate** | Transition pairs on allowed edges / eligible pairs | Detect out-of-sequence transitions |
| **Business transition pass rate** | Pairs with allowed edge and verified guard / pairs requiring verification | Catch broken workflows, missing permissions/evidence |
| **Initial-state pass rate** | Entities starting validly / entities with complete initial history | Detect broken creation events |
| **Unknown-history rate** | Entities or pairs lacking sufficient history / total requiring evaluation | Flag degraded evaluability |
| **Duplicate/conflict event count** | Repeated `event_id`s, competing versions | Monitor idempotency and uniqueness |
| **Late/out-of-order count** | Events past SLA or arriving out of order | Diagnose timeliness issues |
| **Affected order count** | Distinct `order_id`s with ≥ 1 error / eligible `order_id`s | Measure business-entity impact |

Segment by **`source_service`, `order_type`, `workflow_version`, channel, time window, and transition pair (`from → to`)**. A sudden spike in `FAIL_TRANSITION` from one service often indicates a new workflow rollout whose consumer mapping wasn't updated.

Alert thresholds should consider **failure rate, absolute error count, and severity**. One unauthorized refund transition may warrant blocking immediately even at low global rates. If a batch has zero events, report **N/A** for zero denominators—never "100% valid."

### 8.1. Retaining History for Fair Comparisons

Each evaluation run should store at least:

- **`metric_id`, `metric_version`, `workflow_rule_version`**, data product, and source.
- **Window `[start, end)`, time zone, `snapshot_id`, watermark, evaluation timestamp**.
- **Grain, scope, eligible set, PASS/FAIL/UNKNOWN/N/A**, and quarantine/replay counts.
- **Impact:** affected orders, severity, blocked or deferred decisions.
- **Publication status:** PROVISIONAL/FINAL and revision number if restated.

If rule v1 allowed only CREATED → CONFIRMED while rule v2 permits CREATED → PAID with new verification, do not splice the two transition-validity rates into an unannotated trendline. Either restate prior periods under one version **when data and business owners approve**, or plot separate versioned series.

### 8.2. Example Rule Contract

~~~yaml
metric_id: ORDER_TRANSITION_VALIDITY
metric_version: 1
workflow_rule_version: 1
data_product: order_state_events
grain: "one accepted state-change event per order_id and sequence_no"
initial_state: CREATED
terminal_states: [COMPLETED, CANCELLED, REFUNDED]
eligible: "adjacent events in complete ordered histories"
pass_condition: "allowed edge and independently verified guards"
failure: "invalid edge or violated guard with sufficient evidence"
unknown: "history gap, missing baseline, or unavailable guard evidence"
action_on_failure: "reject state mutation, quarantine, notify owner"
owner: "Order Operations and Data Platform"
~~~

This is a **lesson rule-specification example**; thresholds, state lists, and handling authority must be confirmed for real systems. Never store a bare `"valid=true"` flag without version, prior/next state, or verification evidence.

## 9. Scenario Exercises

### Exercise 1. Valid Domain but Invalid Transition Path

Allowed edges: CREATED → CONFIRMED, CREATED → CANCELLED, CONFIRMED → PAID, CONFIRMED → CANCELLED, PAID → FULFILLING. Evaluate:

1. CREATED → PAID.
2. CREATED → CANCELLED → CONFIRMED.
3. CREATED → CONFIRMED → PAID → FULFILLING.
4. CREATED → CONFIRMED → PAID → PAID if this is a **state-change event** log with distinct `event_id`s.

Explain why an **`IN (...)`** check on each state fails to catch all four issues.

### Exercise 2. Analyzing Sample Metrics

Using the event table in Section 5, compute:

1. In-domain state rate.
2. Initial-state validity rate assuming complete history.
3. Transition-pair allowed-edge rate.
4. List of anomalous events and count of **`order_id`s** with at least one error.

### Exercise 3. Incomplete History

A consumer receives only events with `sequence_no` **11, 12, 13**: 11 is PAID, 12 is FULFILLING, 13 is DELIVERED. Should initialization be flagged invalid just because the first observed event is PAID? What additional evidence is needed?

### Exercise 4. Duplicate vs. Conflicting Events

`event_id` E100 arrives twice with **identical payload**. One day later, another message arrives with `event_id` E100 yet a **different `to_state`**. How must handling differ between the two cases?

### Exercise 5. Guards and Accuracy

An event requests CONFIRMED → PAID with client payload field **`paymentVerified=true`**. Is that sufficient for transition? Identify a trusted evidence source and the workflow when verification is not yet available.

### Exercise 6. Designing Concurrency Control

Two parallel requests both read `order_state = CONFIRMED`, `version = 7`, and attempt to move to PAID. Show how versioning/atomic updates prevent two transitions and duplicate payment side effects.

### Suggested Answers

1. Cases **1, 2, 4** violate the given graph; **3** follows allowed edges. `IN` inspects individual values with no awareness of prior state or workflow order.
2. Domain: **26/26 = 100%**. Initial: **6/7 = 85.71%**. Transition pairs: **15/19 = 78.95%**. Failing events: **O102-2, O103-3, O104-4, O106-1, O107-5**; **5 orders** are affected. Results exclude guard verification.
3. **No.** History starts mid-lifecycle; check prior logs, a versioned baseline snapshot, or source completeness evidence—otherwise mark **UNKNOWN_HISTORY**.
4. Duplicate `event_id` with identical payload: handle idempotently without re-applying state or side effects. Duplicate `event_id` with differing payload: **data conflict**, quarantine and investigate the producer.
5. **Insufficient.** Reconcile against trusted payment systems/receipts checking amount, `order_id`, and confirmation status. Without evidence, **do not dispatch fulfillment or record PAID**; hold for verification.
6. Use a conditional update **`WHERE order_state='CONFIRMED' AND version=7`** incrementing version atomically; only one request succeeds. The other re-reads state, handles retry/idempotency, and emits no duplicate side effects.

## 10. Project Implementation Checklist

- [ ] Identified **consumers, decisions, workflow version, and business rule owner**.
- [ ] Approved state catalog, **initial/terminal states**, and transition edge table.
- [ ] Specified **guards, actor permissions, temporal conditions, and independent evidence**.
- [ ] Separated **snapshot, command, event, and accepted state**.
- [ ] Captured **`order_id`, `event_id`, sequence/version, `event_at`, `ingested_at`, source, and version**.
- [ ] Checked **domain**, **initial state**, **edges**, **guards**, and isolated UNKNOWN groups.
- [ ] Addressed **sequence gaps, late arrivals, duplicates, version conflicts, and missing history** before concluding.
- [ ] Defined **numerator, denominator, grain, scope, PASS/FAIL/UNKNOWN/NOT_APPLICABLE**.
- [ ] Enforced **no state mutation on rejection**, concurrency control, and idempotent side effects.
- [ ] Implemented **quarantine, error codes, raw retention, owner alerts, replay/recovery, and audit trails**.
- [ ] Monitored **error rates by edge/source, affected order counts, and rule-version history**.
- [ ] Confirmed **valid states alone do not prove accuracy, consistency, or timeliness**.

**Conclusion:** A validity rule for stateful data must answer both **"Is this value in the catalog?"** and **"May the entity transition from its prior state to the next state under current conditions?"** Combining state machines, complete event logs, SQL/Java checks, monitoring, and defect handling enables DATA_QUALITY to catch lifecycle violations missed by format checks alone, keeping business decisions grounded in trustworthy state.
