# Ranking and Handling Tied Values

> **Chapter:** Sorting and Selection  
> **Module:** DATA_PROCESSING — Designing data processing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed execution while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sorting**, **ranking**, **Top-K selection**, and **tie handling**.
2. Compute `ROW_NUMBER`, `RANK`, and `DENSE_RANK` accurately when multiple records share the same ranking value.
3. Design **ranking keys**, **tie-breaking keys**, sort directions, group scopes, and tie policies aligned with the business contract.
4. Distinguish Top-K **exact K rows**, Top-K **including boundary ties**, and Top-K **covering K distinct score levels**.
5. Use Java 17, Collections/Stream API, and SQL to produce reproducible outputs while validating duplicate IDs, invalid numbers, nulls, and updates.
6. Select algorithms suited to batch, micro-batch, streaming, and distributed systems with bounded memory, state, time windows, and checkpoints.

## 2. The Problem: A Leaderboard with Tied Scores

A learning platform needs to rank learners by **confirmed score** within each study group. Suppose group `JAVA-A` has six learners:

| Learner | Score | Display order after sort |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 3 |
| A04 | 300 | 4 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

Two learners scored **400**, and two scored **300**. For display, we pick `score DESC, learnerId ASC`: highest score first; on ties, ascending learner ID. However, display order is **not automatically business rank**.

The contract must answer:

- Do two learners with equal scores **share the same rank**?
- When scores tie, is the ID used solely for **stable display**, or is it an official **tie-breaker affecting awards**?
- Does "Top 2" mean **two people**, or everyone **tied with the score in second place**?
- Are ranks computed **across the entire dataset**, **per class**, or **per time window**?
- Are scores valid integers representing the **current version** after deduplicating repeated submissions?

Those answers dictate how comparators, SQL window functions, Top-K, and reconciliation are written.

### 2.1. Sorting, Ranking, and Selection Differ

| Operation | Question answered | Example |
| --- | --- | --- |
| **Sort** | In what sequence do records appear? | 500, 400, 400, 300, 300, 100 |
| **Rank** | What rank does each record receive? | Both 400-score learners share rank 2 |
| **Select / Top-K** | Which records are kept from the evaluated set? | Top 2 rows or Top 2 with ties |
| **Group / partition** | Which subsets are ranked independently? | Each class has its own leaderboard |
| **Tie-break** | How are equal-value entries handled? | Share rank or apply a published secondary criterion |

Sorting **does not assign ranks on its own**, and `limit(K)` **does not automatically decide** whether tied entries at the K boundary are kept.

## 3. Three Ways to Assign Rank Numbers

### 3.1. `ROW_NUMBER`: One Sequential Number per Row

`ROW_NUMBER` assigns `1, 2, 3, ...` to each row in the chosen order, regardless of tied scores:

| Learner | Score | ROW_NUMBER |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 3 |
| A04 | 300 | 4 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

For row 2 to always be A02, you need `ORDER BY score DESC, learnerId ASC`. With `score DESC` alone, the two 400-score learners can swap places if input order, indexes, partitions, or query plans change.

A **total order** has enough keys to distinguish distinct rows within the sorted scope. A stable, unique ID can serve as the final key to guarantee reproducibility. If IDs are not unique, add a record key or resolve duplicates first.

### 3.2. `RANK`: Shared Rank with Gaps

`RANK` assigns the same rank to **tied** entries, while the next rank jumps to the position after the entire tied group:

| Learner | Score | RANK |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 2 |
| A04 | 300 | 4 |
| A05 | 300 | 4 |
| A06 | 100 | 6 |

Formula when higher scores are better:

\[
\operatorname{RANK}(x) =
1 + \#\{y\mid score(y)>score(x)\}.
\]

A04 has three higher-scoring learners—A01, A02, and A03—so A04 gets `RANK = 4`. There is no rank 3 because two learners occupy tied rank 2.

### 3.3. `DENSE_RANK`: Shared Rank Without Gaps

`DENSE_RANK` also assigns the same rank to tied entries, without skipping rank numbers:

| Learner | Score | DENSE_RANK |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 2 |
| A04 | 300 | 3 |
| A05 | 300 | 3 |
| A06 | 100 | 4 |

Formula:

\[
\operatorname{DENSE\_RANK}(x) =
1 + \#\{\text{distinct score levels greater than }score(x)\}.
\]

A04 has two **distinct score levels** above it (500 and 400), so A04 gets `DENSE_RANK = 3`.

### 3.4. Comparing the Results

| Learner | Score | ROW_NUMBER | RANK | DENSE_RANK |
| --- | ---: | ---: | ---: | ---: |
| A01 | 500 | 1 | 1 | 1 |
| A02 | 400 | 2 | 2 | 2 |
| A03 | 400 | 3 | 2 | 2 |
| A04 | 300 | 4 | 4 | 3 |
| A05 | 300 | 5 | 4 | 3 |
| A06 | 100 | 6 | 6 | 4 |

`ROW_NUMBER` fits when every row needs its own unique position; `RANK` fits competition-style rankings with gaps; `DENSE_RANK` fits consecutive tier numbers across score levels.

**Important note:** these ties are based **solely on `score`**. If business rules also include completion time as a ranking criterion, two learners with equal scores yet different completion times **may no longer tie**. Define that in the contract before writing queries.

## 4. Ranking Keys, Tie-Breaking Keys, and Stable Order

### 4.1. Separate Business Criteria from Display Criteria

In this example, a clean design is:

~~~text
businessRankKey = (score DESC)
displaySortKey  = (score DESC, learnerId ASC)
scope           = groupId
~~~

A02 and A03 both have `score=400`, so they **tie for rank 2**. The learner ID only ensures the UI displays A02 before A03; it **does not give A02 a better achievement**.

Another policy might state "on equal score, whoever finished earlier ranks higher." If `completedAt` is officially published to **determine rank**, `businessRankKey` becomes `(score DESC, completedAt ASC)`. Two learners with the same score and different completion times are no longer in the same peer group. That is a **change in leaderboard semantics**, not just swapping a technical comparator.

### 4.2. Common Tie-Breaking Policies

| Policy | Outcome on equal values | When appropriate |
| --- | --- | --- |
| **Preserve ties** | Same rank; sort display by stable ID | Equal achievement or tier |
| **Official secondary criterion** | Can separate ranks | Rules specify an approved tie-breaker |
| **Stable display key** | Deterministic display order without altering rank | Paginated APIs, dashboards, report exports |
| **Allow extra rows in Top-K** | May exceed K rows | Never drop someone tied at the cutoff |
| **Exact K rows** | Select under a total order | Fixed number of slots with a transparent selection rule |

Never use broker arrival order, file line number, or thread completion order as a **business criterion** if those factors are outside the contract. They can shift on replay, parallel execution, or infrastructure changes.

### 4.3. Java Comparator: Avoid Integer Overflow

Prefer:

~~~java
Comparator<ScoreEntry> displayOrder =
    Comparator.comparingLong(ScoreEntry::score)
        .reversed()
        .thenComparing(ScoreEntry::learnerId);
~~~

Avoid `(a, b) -> (int)(b.score() - a.score())` because integer subtraction can overflow, narrowing to `int` can lose bits, and the comparator can violate transitivity. For `long` scores, use `Long.compare` or `comparingLong`.

Records matching across all comparator criteria must be **checked for uniqueness** per contract. In real source data, two rows for the same learner could be duplicate deliveries, updated scores with a `revision`, or two separate test attempts; never pick one arbitrarily.

## 5. Top-K: Keep Everyone Tied at the Boundary?

"Top 2" has at least three interpretations:

| Policy | Equivalent condition | Result on example | Row count |
| --- | --- | --- | ---: |
| **Exactly 2 rows** | `ROW_NUMBER <= 2` | A01, A02 | 2 |
| **Top 2 positions, including boundary ties** | `RANK <= 2` | A01, A02, A03 | 3 |
| **Top 2 distinct score levels** | `DENSE_RANK <= 2` | A01, A02, A03 | 3 |

With "Top 3," the differences stand out more clearly:

- `ROW_NUMBER <= 3`: A01, A02, A03.
- `RANK <= 3`: A01, A02, A03 because **there is no rank 3**.
- `DENSE_RANK <= 3`: A01, A02, A03, A04, A05 — spanning all three score levels 500, 400, and 300.

**Top K rows with boundary ties** means: find the score of the record at position K, then take everyone whose score is **equal to or higher than that threshold**, under normalized inputs. `RANK <= K` expresses this conveniently when ranking strictly by the same score key.

**Top K score levels** is a different policy: take the K highest distinct score values. Use `DENSE_RANK <= K` for that policy. Never treat `DENSE_RANK <= K` as a generic formula for "Top K people."

### 5.1. Boundary Conditions Must Be Defined

The contract must specify:

1. Does K count **people**, **competition positions**, or **score levels**?
2. Can K be **0** or exceed the number of records? If so, what is the result?
3. Does K apply **system-wide** or **per group/window**?
4. On boundary ties, can the output contain **more than K rows**?
5. If there are strictly K slots despite ties, how is the tie broken fairly?
6. For late data or score updates, is the output **provisional** or **finalized**?

A query using `LIMIT K` only constrains row count; it does not answer fairness or tie semantics.

### 5.2. Large Ties Can Push Output Past K

A **K-sized min-heap** finds exactly the K best rows under a total order while buffering roughly \(O(K)\) records. Yet if a million people tie at the Kth threshold and the requirement is to return **all tied entries**, the output can contain a million rows.

You cannot simultaneously guarantee **storing at most K people** and **returning every tied entry accurately** in all cases without a replayable source or additional state storage. You may need a pass to determine the threshold first, followed by rescanning/streaming qualifying records or spilling state to disk.

## 6. Java 17: Computing `ROW_NUMBER`, `RANK`, and `DENSE_RANK`

The example below runs in a single JVM on Java 17. Input is one validated group where each `learnerId` has exactly one score. Display order is descending score then ascending ID; **tied groups depend solely on `score`**.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RankingWithTiesExample {

    record ScoreEntry(String learnerId, String groupId, long score) {
        ScoreEntry {
            if (learnerId == null || learnerId.isBlank()
                    || groupId == null || groupId.isBlank()
                    || score < 0) {
                throw new IllegalArgumentException("Invalid entry");
            }
        }
    }

    record Ranked(
        String learnerId, long score,
        int rowNumber, int rank, int denseRank
    ) {}

    private static final Comparator<ScoreEntry> ORDER =
        Comparator.comparingLong(ScoreEntry::score)
            .reversed()
            .thenComparing(ScoreEntry::learnerId);

    static List<Ranked> rankOneGroup(List<ScoreEntry> input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing group");
        }
        Set<String> uniqueIds = new HashSet<>();
        String group = null;
        for (ScoreEntry entry : input) {
            if (entry == null || !uniqueIds.add(entry.learnerId())) {
                throw new IllegalArgumentException(
                    "Duplicate or null learner"
                );
            }
            if (group == null) {
                group = entry.groupId();
            } else if (!group.equals(entry.groupId())) {
                throw new IllegalArgumentException("Mixed groups");
            }
        }

        List<ScoreEntry> sorted = input.stream()
            .sorted(ORDER)
            .toList();

        List<Ranked> result = new ArrayList<>(sorted.size());
        Long previousScore = null;
        int currentRank = 0;
        int currentDenseRank = 0;

        for (int i = 0; i < sorted.size(); i++) {
            ScoreEntry entry = sorted.get(i);
            int rowNumber = i + 1;

            if (previousScore == null
                    || entry.score() != previousScore.longValue()) {
                currentRank = rowNumber;  // Skip occupied positions
                currentDenseRank++;      // Increment by 1 on each new score
                previousScore = entry.score();
            }

            result.add(new Ranked(
                entry.learnerId(), entry.score(), rowNumber,
                currentRank, currentDenseRank
            ));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<ScoreEntry> input = List.of(
            new ScoreEntry("A05", "JAVA-A", 300),
            new ScoreEntry("A03", "JAVA-A", 400),
            new ScoreEntry("A01", "JAVA-A", 500),
            new ScoreEntry("A06", "JAVA-A", 100),
            new ScoreEntry("A04", "JAVA-A", 300),
            new ScoreEntry("A02", "JAVA-A", 400)
        );

        List<Ranked> ranked = rankOneGroup(input);

        System.out.println("id score row rank dense");
        ranked.forEach(r -> System.out.printf(
            "%s %d %d %d %d%n",
            r.learnerId(), r.score(), r.rowNumber(),
            r.rank(), r.denseRank()
        ));

        int k = 2;
        List<String> topKRows = ranked.stream()
            .filter(r -> r.rowNumber() <= k)
            .map(Ranked::learnerId)
            .toList();

        List<String> topKWithTies = ranked.stream()
            .filter(r -> r.rank() <= k)
            .map(Ranked::learnerId)
            .toList();

        List<String> topKDistinctScores = ranked.stream()
            .filter(r -> r.denseRank() <= k)
            .map(Ranked::learnerId)
            .toList();

        System.out.println("Top 2 rows: " + topKRows);
        System.out.println("Top 2 with ties: " + topKWithTies);
        System.out.println(
            "Top 2 distinct scores: " + topKDistinctScores
        );
    }
}
~~~

Sample output:

~~~text
id score row rank dense
A01 500 1 1 1
A02 400 2 2 2
A03 400 3 2 2
A04 300 4 4 3
A05 300 5 4 3
A06 100 6 6 4
Top 2 rows: [A01, A02]
Top 2 with ties: [A01, A02, A03]
Top 2 distinct scores: [A01, A02, A03]
~~~

### 6.1. Explaining the Algorithm

- `ORDER` ensures reproducible display, while **tie comparison** checks only `score`.
- `rowNumber` increments on every row; A02 and A03 have distinct row numbers.
- When a new score appears, `currentRank = rowNumber`. Because score 400 occupies positions 2 and 3, score 300 starts at **rank 4**.
- `currentDenseRank++` increments only when a **new score level** appears, so score 300 gets dense rank 3.
- `HashSet` checks duplicate IDs within **one defined group**. With real multi-version data, picking the final valid record by business key/revision must happen **before** ranking.
- `List.copyOf` returns an unmodifiable list; computed results cannot be altered accidentally via list mutations.

`rankOneGroup` is designed for **a single group**; it rejects mixed `groupId` values. For "Top-K per group," group/partition first and apply the logic independently to each group.

### 6.2. Complexity and Scope

Sorting `N` records takes roughly \(O(N\log N)\) time. The example retains the input list, sorted list, ID set, and output, so memory grows as \(O(N)\). It fits educational and small/medium batches, **not inputs exceeding RAM**.

If input arrives already **sorted by ranking key and display key**, you can stream sequentially, track the previous score, current rank, and current dense rank, and emit incrementally. Numbering state stays near \(O(1)\) per row (beyond buffers and the current record), provided **input order is guaranteed and verified**.

## 7. SQL: Three Window Functions and Top-K Selection

### 7.1. Per-Group Ranking

Assuming table `learner_scores` already holds **one valid current record** per `(group_id, learner_id)`:

~~~sql
SELECT
    group_id,
    learner_id,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY group_id
        ORDER BY score DESC, learner_id ASC
    ) AS row_number,
    RANK() OVER (
        PARTITION BY group_id
        ORDER BY score DESC
    ) AS rank_value,
    DENSE_RANK() OVER (
        PARTITION BY group_id
        ORDER BY score DESC
    ) AS dense_rank_value
FROM learner_scores
WHERE score IS NOT NULL;
~~~

**Why don't all three windows use the same `ORDER BY`?**

In SQL, rows are **peers** if all expressions in **that window function's `ORDER BY`** are equal.

- `ROW_NUMBER` adds `learner_id` for reproducible row numbering.
- `RANK` and `DENSE_RANK` use only `score` because **ties are defined by score**.

Writing `RANK() OVER (ORDER BY score DESC, learner_id ASC)` causes A02 and A03 to **stop tying**, because tuple `(400, A02)` differs from `(400, A03)`. That is a common bug when trying to share one `ORDER BY` across every ranking style.

`PARTITION BY group_id` resets ranks from 1 for each group. Omitting it computes rankings **across all classes combined**.

### 7.2. Top 2 Including Tied Scorers

~~~sql
WITH ranked AS (
    SELECT
        group_id,
        learner_id,
        score,
        RANK() OVER (
            PARTITION BY group_id
            ORDER BY score DESC
        ) AS rank_value
    FROM learner_scores
    WHERE score IS NOT NULL
)
SELECT group_id, learner_id, score, rank_value
FROM ranked
WHERE rank_value <= 2
ORDER BY group_id, score DESC, learner_id ASC;
~~~

Group JAVA-A outputs A01, A02, A03. For **exact two rows**, filter `ROW_NUMBER <= 2` under a total order; for **two score levels**, filter `DENSE_RANK <= 2`.

Some SQL dialects provide dedicated Top-K with ties clauses, yet you must check **the database's peer-tie semantics for `ORDER BY`**. Adding an ID to that clause's sort list breaks score-level ties.

### 7.3. Nulls, Decimal Data, and Pagination

Default `NULL` ordering varies across databases. Here we filter `score IS NOT NULL` because the leaderboard covers only scored learners. If unscored learners must be ranked, define explicitly whether nulls sit last, go to a separate list, or are excluded.

With `double` or `float`, score comparison can suffer from floating-point inaccuracy, `NaN`, or infinities. If two-decimal precision is required, consider **integer minor-unit scores** or `BigDecimal` with unified rounding and comparison rules. Never use an arbitrary `epsilon` inside a comparator if it breaks transitivity.

Pagination requires a total order at output time. `LIMIT/OFFSET` on changing data can shift rows across pages; for consistency, use a **snapshot/version** or cursor/keyset pagination on stable sort keys.

## 8. Redeliveries, Updates, and Streaming Ranking

### 8.1. Deduplicate by the Right Key Before Ranking

If an event "A02 scored 400" is redelivered after a network glitch, that is not a seventh learner. Separate:

- **`eventId`:** identifies a single event emission, supporting duplicate-delivery handling.
- **`(groupId, learnerId, assessmentId)`:** business key for a learner's score on an assessment.
- **`revision`:** update version of that entity/score per source policy.

Two records with the same business key and different revisions may be a **valid update**. Never drop a newer revision merely because the learner ID was already seen. If the same key and revision arrive with different scores, raise a conflict or reconcile with the source rather than picking randomly.

For a current leaderboard, rank over the **latest valid state snapshot** of each person rather than ranking raw log events directly.

### 8.2. One Score Update Can Shift Many Ranks

Suppose A04 rises from 300 to 450:

| Learner | Updated score | New RANK |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A04 | 450 | 2 |
| A02 | 400 | 3 |
| A03 | 400 | 3 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

A04 changes rank, while A02, A03, and A05 also shift rank numbers even though their scores did not change. If streaming emits only A04's update and leaves others at stale ranks, the table becomes **inconsistent**.

You can maintain stateful ordered structures, recompute affected groups, or emit **versioned ranking snapshots**. Document clearly whether consumers receive **upserts, deletes/retractions, snapshot replacements**, or correction notices.

### 8.3. Event Time, Watermarks, and Windows

Another requirement: "Top 10 transactions by amount within **each occurrence hour**." The grouping key and order are then:

~~~text
windowKey = (accountId, eventTimeWindow)
rankKey   = (amountVnd DESC)
display   = (amountVnd DESC, transactionId ASC)
~~~

A transaction occurring at 10:59 yet arriving at 11:03 belongs to window **[10:00, 11:00)** under **event time**, if late-data policy permits admission. Processing by **processing time** misassigns it to the 11:00 hour.

In streaming:

1. **Window definition:** tumbling/sliding/session, duration, and timezone.
2. **Watermark:** estimates event-time progress to emit or close windows per rule; does not prove all older events have arrived.
3. **Allowed lateness:** window within which late updates are accepted per contract.
4. **State retention:** when keys, provisional results, or finalized records can be evicted.
5. **Correction:** when late events change Top-K, write a versioned correction and handle prior ranks.
6. **Replay:** identical input snapshot, rule version, and state must reproduce the exact output.

If a leaderboard awards prizes, deciding whether an emission is "provisional" or "final" is a **business decision**, not purely a watermark setting.

### 8.4. Top-K with Updates/Deletes Is Harder Than Append-Only

A K-sized heap fits **append-only Top-K** where records appear once and never change. If an entry in Top-K drops in score or is deleted, someone outside Top-K may need to be promoted. If the processor retains only the current K entries with no way to look up outside candidates, it cannot tell who replaces the dropped entry.

Therefore, clarify whether inputs are **append-only**, **revision-based upserts**, **deletes/retractions**, or **sliding windows**. Mutable cases need extra state, ordered indexes, source replayability, or group/window recomputation.

## 9. Memory Cost, Distributed Execution, and Checkpoints

### 9.1. Comparing Algorithms

| Problem | Approach | Typical memory | Limitations |
| --- | --- | --- | --- |
| Sort all N records | In-memory sort | \(O(N)\) | Data exceeding heap needs external sort |
| Exact Top-K append-only | Min-heap of size K | \(O(K)\) | Keeps strictly K under comparator |
| Rank pre-sorted data | Sequential scan and write to sink | Near \(O(1)\) numbering state | Requires verified source order |
| Top-K including all ties | Determine threshold, emit all qualifying rows | May need source replay or spill | Output can far exceed K |
| Multi-group ranking | Partition by `groupId` then rank | Scales with retained groups/state | Hot groups cause load skew |
| Ranking with updates, deletes, late events | Keyed/versioned state or index | Scales with cardinality and retention | Must update affected ranks |

An exact-K min-heap typically takes \(O(N\log K)\) time on append-only data when K is smaller than N. Full sorting takes \(O(N\log N)\), while ranking a pre-sorted set takes an \(O(N)\) scan.

When input exceeds RAM, use **external merge sort**: read memory-sized chunks, sort each chunk, write runs to disk, merge within bounded buffers/file descriptors, and assign ranks while streaming the sorted output. Never load everything into a `List` and call `sorted` if memory is insufficient.

### 9.2. Distributed Ranking and Global Results

When workers hold input partitions, they can pick **local Top-K** candidates and merge into a global Top-K for **exact K rows under a total comparator**. Yet with **boundary ties**, sending strictly K local records can drop tied threshold candidates that belong in the final result. You then need **threshold broadcasting, data re-reads, or retaining extra tie candidates**.

For "Top-K per class," partitioning by `groupId` collocates related records before ranking. Still, a class with millions of learners can overload one worker; handle via multi-stage processing, external sort, or partial aggregation.

All workers must align on **schema/contract version, rounding rules, comparator, identifier keys, and effective timestamps**; otherwise merged results diverge from single-machine execution.

### 9.3. Backpressure, Checkpoints, and Sink Writes

If score updates arrive at 20,000 events/sec while the pipeline processes 12,000 events/sec, backlog grows by **8,000 events/sec** while the rate persists. Unbounded RAM queues escalate memory pressure. Mitigations include **bounded queues, rate control, disk-backed state backends, repartitioning, and hot-group mitigation**.

To prevent duplicate outputs on restart:

- Write by **stable keys**, such as `(groupId, windowStart, learnerId)` plus a snapshot `rankingVersion`.
- Use **upserts or snapshot replacement** instead of unconditional appends on every replay.
- Align **checkpoints/state and sinks** per system capabilities; an engine claiming internal exactly-once state does not guarantee an external API is called exactly once.
- Monitor **input/processing rates, lag, state size, correction counts, checkpoint duration, large-tie counts, spills, and sink errors**.

For dynamic rankings, you may need **retractions** for stale ranks or mark prior snapshots superseded. Consumers must know this contract so stale and fresh ranks are never mixed on screen.

## 10. Testing and Reconciliation

### 10.1. Scenario Matrix

| Scenario | Expectation | Typical bug |
| --- | --- | --- |
| Scores [500,400,400,300,300,100] | RANK [1,2,2,4,4,6], DENSE [1,2,2,3,3,4] | Wrong next-rank numbering |
| A02 and A03 both at 400 | Tied at rank 2, distinct row numbers | Putting `learnerId` in `RANK`'s `ORDER BY` |
| Top 2 exact 2 people | A01, A02 per display order | Result flips when input reverses |
| Top 2 with boundary ties | A01, A02, A03 | `limit(2)` drops A03 |
| Top 3 score levels | A01, A02, A03, A04, A05 | Confusing `DENSE_RANK` with `RANK` |
| Two classes sharing scores | Ranked independently per class | Forgetting `PARTITION BY groupId` |
| Redelivered event | Does not create a new learner | Ranking raw un-deduplicated event log |
| Learner gets new revision | Select valid version, recompute ranks | Keeping stale version or double-counting |
| Same revision with conflicting score | Raise error and reconcile source | Arbitrarily taking first or last seen |
| Null, NaN, or wrong score type | Reject/exclude per contract | Undefined order or rank |
| A04 increases from 300 to 450 | Update ranks of everyone affected | Updating only A04's rank |
| Late data after publish | Correction per event-time policy | Reassigning by processing time |
| Many entries tied at K cutoff | Output may exceed K | K-heap drops tied entries |
| Crash after writing output | Replay does not emit duplicate false snapshots | Non-idempotent append |

### 10.2. Invariants to Assert

**Invariant 1 — Row-count conservation.** Pure sorting/ranking neither creates nor drops records. Given N valid inputs with no filter/dedup/explode, output has N rows.

**Invariant 2 — Non-increasing score in descending order.** Once sorted descending by score, `score[i] >= score[i+1]` for every adjacent pair.

**Invariant 3 — Unique `ROW_NUMBER`.** Within each group of N rows, row numbers run from 1 to N, each appearing exactly once.

**Invariant 4 — Equal scores share rank.** Two records with the same score in the same group must have identical `RANK` and `DENSE_RANK` if `businessRankKey` contains only score.

**Invariant 5 — Gap-skipping rank.** If a score group at rank r contains m people, the next lower score group starts at `RANK = r+m`; `DENSE_RANK` increments by only 1.

**Invariant 6 — Reproducibility.** The same snapshot, contract version, and tie policy produce identical rankings regardless of read order, partitions, or worker count.

**Invariant 7 — Top-K adheres to contract.** Exact K rows never exceeds K rows; Top-K with ties can exceed K; Top-K distinct levels never skips a higher score level to include a lower one.

### 10.3. Reconciling the Example Set

~~~text
Learners:                  6
Total score:               2000
Distinct score levels:     500, 400, 300, 100

ROW_NUMBER:                1, 2, 3, 4, 5, 6
RANK:                      1, 2, 2, 4, 4, 6
DENSE_RANK:                1, 2, 2, 3, 3, 4

Top 2 rows:                A01, A02
Top 2 with ties:           A01, A02, A03
Top 3 score levels:        A01, A02, A03, A04, A05
~~~

When validating, compare **ID + score + rank + version**, not just the rank array. If two learners swap IDs while sharing the same score, inspecting only rank numbers misses display or attribution bugs.

## 11. Practice Exercises

**Exercise 1 — Computing Three Rank Types.** Given descending scores `[100,90,90,80,70,70]`, compute all three rank sequences.

**Answer:** `ROW_NUMBER = [1,2,3,4,5,6]`; `RANK = [1,2,2,4,5,5]`; `DENSE_RANK = [1,2,2,3,4,4]`.

**Exercise 2 — Top-K.** Given A=100, B=95, C=95, D=90, how do Top 2 **exact two people** and Top 2 **including boundary ties** differ?

**Answer:** Exact two people: A and B via ID tie-break; including boundary ties: A, B, and C.

**Exercise 3 — SQL.** Why can `RANK() OVER (ORDER BY score DESC, learner_id ASC)` give B and C different ranks when both score 95?

**Answer:** Because the window's `ORDER BY` compares the tuple `(score, learner_id)`; differing IDs exclude B and C from the same peer group. Use `ORDER BY score DESC` to rank by score; use ID to sort output display or compute `ROW_NUMBER` separately.

**Exercise 4 — State Updates.** One learner rises from 70 to 110 points. Is updating only their rank sufficient?

**Answer:** Not necessarily. Others can change rank without their scores changing. Recompute affected ranks or publish a newly versioned snapshot.

**Exercise 5 — Grouping.** To find Top 5 per class across multiple workers, can you compute a system-wide Top 5 and split by class afterward?

**Answer:** No. Global truncation can eliminate all valid candidates of a class. Partition ranking by `groupId` or aggregate candidates per class.

**Exercise 6 — Memory.** Using a min-heap with K=10 while promising to return everyone tied with the 10th person, can you always keep at most 10 items in memory and remain complete?

**Answer:** Not in all cases. The number of threshold-tied entries can be large; you need source re-reads, spill, extra state, or threshold-based streaming emission.

**Exercise 7 — Streaming.** An event-time Top 10 leaderboard was emitted, and then a high-value event arrives belonging to that older window. What must the design cover?

**Hint:** Watermarks/allowed lateness, state to recompute rankings, output versioning or retractions/upserts, idempotency on replay, and consumer handling for updating published results.

---

**Key takeaway:** Accurate ranking requires pinning **score unit, group scope, equality semantics, and tie-breaking policy**. `ROW_NUMBER` numbers every row, `RANK` ties with gaps, and `DENSE_RANK` ties without gaps. Top-K must state explicitly whether boundary ties are kept. In DATA_PROCESSING, trustworthy outputs also rely on **deduplication/revisions, event time, determinism, state management, memory bounds, checkpoints, and reconciliation**.
