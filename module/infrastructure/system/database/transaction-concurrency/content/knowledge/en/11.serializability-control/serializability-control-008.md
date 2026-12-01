# Cost of Read-Set Tracking, Conflict Detection, and Re-Execution

In Optimistic Concurrency Control (OCC), a transaction is allowed to perform most of its work without locking every piece of data it reads up front. The system records the data the transaction has read, the data it intends to modify, and then checks these sets before publishing the results. If another transaction modified data in a way that invalidates the current transaction, the system aborts the transaction and may require it to run again.

This approach reduces lock-waiting overhead when conflicts are rare, but introduces its own costs. The system must record reads and writes, maintain version or snapshot metadata, compare data sets during validation, coordinate multiple concurrently validating transactions, and absorb wasted work when transactions must re-execute.

An OCC system performs well when tracking and validation costs are lower than the lock/wait costs it avoids, and the abort rate remains sufficiently low. When many transactions continuously read and write the same data, validation and retry costs can rise to the point of degrading throughput and increasing latency.

## 1. Data Sets OCC Must Track

An OCC transaction typically has three conceptual phases:

1. **Read phase:** the transaction reads data and performs computations. The system records what the transaction read.
2. **Validation phase:** before publishing results, the system checks whether the transaction can be arranged into a valid serial execution schedule.
3. **Write phase:** if validation succeeds, changes are published atomically; if it fails, the transaction is aborted.

During execution, the system typically needs at least two information sets:

- **Read set (RS):** data or predicates on which the transaction's outcome depends.
- **Write set (WS):** data that the transaction has changed or intends to change.

For example, a transfer transaction reads the balances of two accounts and updates both:

~~~sql
BEGIN;

SELECT balance FROM account WHERE id = 10;
SELECT balance FROM account WHERE id = 20;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

UPDATE account
SET balance = balance + 100
WHERE id = 20;

COMMIT;
~~~

Conceptually, the read set contains the two account rows with ids 10 and 20; the write set also contains those two rows. The DBMS may record row keys, versions, timestamps, pages, or another internal representation. Read sets and write sets are not necessarily literal SQL lists.

A transaction may read hundreds of thousands of rows while writing only one row. Conversely, a transaction may read very little while writing a large number of rows. These two shapes have very different tracking and validation costs.

### 1.1. What Does the Read Set Record?

The read set must reflect the data on which the transaction's outcome depends. Depending on the OCC model, a read entry may store:

- Row identifier, key, or data object.
- Version read, such as version number, transaction ID, or timestamp.
- Lock range or query condition if the transaction depends on a set of rows.
- Snapshot metadata or time boundary needed for validation.
- Whether the read has already been validated or still needs checking.

For example, an application reads a product row to calculate price:

~~~sql
SELECT price, discount
FROM product
WHERE id = 501;
~~~

If the transaction only remembers that it read product 501 without recording a version or enough info to validate, the system can hardly determine whether another transaction changed price or discount after the read time.

In a simple OCC implementation, each read may record a `(item_id, version)` pair. At validation, the system confirms the current version still matches the version the transaction read. More sophisticated implementations may use timestamps, commit sequences, dependency tracking, or predicate tracking.

### 1.2. What Does the Write Set Record?

The write set describes changes the transaction intends to publish. It may include:

- Modified row identifier or key.
- New value or reference to a buffer holding the new value.
- Old version the transaction relied upon.
- Change type: INSERT, UPDATE, or DELETE.
- Indexes and constraints that must be updated.

Example:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'BOOK-01';
~~~

The write set may contain the inventory row for BOOK-01 and affected index entries. A row change may also trigger work on related tables, unique indexes, foreign keys, or triggers.

Not every DBMS stores all new values directly inside a structure named write set. Some systems use private workspaces, version chains, or log records. What matters is that the system knows which changes the transaction intends to publish so it can validate and apply them properly.

### 1.3. Re-Reading the Same Row

A transaction may read the same row multiple times. The system can deduplicate entries in the read set and retain only one version or one representative marker.

However, deduplication must preserve semantics. If a transaction reads two different versions permitted by its isolation level, or one read is a locking/current read while another is a snapshot read, they cannot be arbitrarily merged into a single entry.

Tracking cost does not depend solely on the number of SELECT statements. It depends on the number of data items and conditions actually tracked.

## 2. Cost of Tracking Reads and Writes

### 2.1. Memory Cost

Suppose each read-set entry must store an identifier and a version. A transaction reading 100,000 rows may have to store 100,000 metadata entries, even if it only updates one row.

Memory used by one transaction can be approximated as:

\[
M_T \approx |RS_T| \times m_r + |WS_T| \times m_w + M_{base}
\]

Where:

- \(|RS_T|\) is the number of entries in the read set.
- \(|WS_T|\) is the number of entries in the write set.
- \(m_r\) and \(m_w\) are the average metadata costs per read/write entry.
- \(M_{base}\) is the fixed memory for transaction state, snapshot, pointers, and management structures.

This is only an estimation model. Actual cost depends on data structures, deduplication, key length, allocator, internal indexes, and whether the system retains new values in a private workspace.

With N concurrent transactions, total tracking memory is approximately the sum across active transactions:

\[
M_{total} \approx \sum_{T=1}^{N} M_T
\]

A few broad-reading, long-lived transactions can consume more memory than thousands of short transactions. Therefore, transaction lifetime matters just as much as the number of rows read.

### 2.2. CPU Cost of Recording Each Read

Each read may require the system to:

1. Identify the data item or range being read.
2. Fetch the corresponding version or timestamp.
3. Check whether the item is already in the read set.
4. Insert metadata if this is a new read.
5. Maintain a data structure for fast lookup during validation.

If a hash set is used, average insertion and lookup can approach O(1), though hashing, allocation, collisions, and table resizing still carry overhead. If an ordered tree is used, update cost is typically near O(log n), in exchange for supporting range queries or ordered traversal.

For queries reading millions of records, recording overhead can become a noticeable fraction of total query time. A SELECT statement may be very fast when merely reading data, yet incur extra CPU and memory when recording the entire read set for validation.

### 2.3. Cost of Tracking Ranges and Predicates

Row-level tracking is insufficient if a transaction depends on a query condition.

Example:

~~~sql
SELECT *
FROM reservation
WHERE room_id = 10
  AND start_time < '2026-12-01 11:00:00'
  AND end_time > '2026-12-01 10:00:00';
~~~

The transaction might receive 0 rows. Yet an empty result is still a result on which business logic depends. If another transaction inserts an appointment matching the condition, the original query would have returned a row.

If the read set holds only returned rows, an empty result leaves nothing to validate. The system must record the predicate or range that could contain matching rows.

Possible representations include:

- Query predicate or condition.
- Key interval in an index.
- Page range or value interval.
- Predicate lock or SIREAD metadata.
- Bloom filter or summary structure that may produce false positives.
- Version of a representative guard row protecting the entire dataset.

Predicate tracking is more complex than single-row tracking. A condition can combine multiple columns, joins, expressions, collations, and functions. The system must decide which scope to protect to avoid missing conflicts.

### 2.4. Large Read Sets from Broad Queries

Some query patterns cause the read set to grow rapidly:

~~~sql
SELECT *
FROM event
WHERE created_at >= '2026-01-01';
~~~

If the table has millions of events, the transaction may read a huge dataset. When only an event count is needed, fetching all columns and all rows increases I/O, application memory, and tracking metadata.

Costs can be reduced by:

- Reading only the columns actually needed.
- Narrowing the WHERE condition.
- Using indexes matching the filter condition.
- Avoiding keeping transactions open while processing data that does not require atomicity.
- Moving long analytical queries to an appropriate path or read mechanism if business logic does not need to join a write transaction.
- Considering aggregating data via a representative row if business rules permit.

Narrowing query results does not always narrow the predicate that must be protected. If the outcome depends on a condition across the entire range, the system must still track that range or an equivalent mechanism.

### 2.5. Cost When Transactions Live Long

A transaction that reads data early and stays open for minutes before validating can force the system to retain metadata longer.

Long-lived transactions can:

- Hold the read set in memory.
- Pin required snapshots or timestamps.
- Force the system to retain old versions to serve the transaction.
- Increase the number of other transactions that must be inspected during validation.
- Increase the probability that another transaction modifies data already read.
- Increase the chance of aborting after substantial work has already been done.

In MVCC systems, old snapshots can also slow down old-version cleanup. This is a cost tied to version management, even though not every OCC implementation uses the same versioning scheme.

A long transaction can be expensive at both ends: it pays higher marker maintenance cost and faces a higher conflict probability.

## 3. Granularity of Read Sets and Write Sets

Systems can track conflicts at multiple granularities. This choice directly affects memory, CPU, and transaction abort rates.

### 3.1. Row-Level Tracking

Tracking individual rows distinguishes transactions that read or write different rows.

For example, T1 reads account 10, and T2 updates account 20. If the two rows are independent with no cross-row constraint, the system can allow both transactions to proceed.

Advantages:

- More accurate conflict detection at the row level.
- Fewer false aborts of unrelated transactions.
- Easy to relate to business entities.

Disadvantages:

- Many rows mean high metadata volume.
- Requires stable identifiers or version management.
- Does not automatically solve phantoms if only existing rows are recorded.

### 3.2. Page- or Range-Level Tracking

Instead of recording individual rows, the system can track pages, blocks, index intervals, or data ranges.

This reduces the number of metadata entries while widening the conflict scope. Two transactions touching two different rows on the same page may be treated as conflicting if the system only distinguishes at the page level.

This is a trade-off between tracking cost and precision:

| Granularity | Metadata Cost | False Abort Likelihood |
|---|---|---|
| Row level | Higher when many rows | Lower |
| Page level | Moderate | Potentially higher |
| Table level | Low | Potentially very high |
| Predicate/range | Depends on condition complexity | Depends on range approximation |

A system can combine multiple granularities—such as tracking rows when feasible and escalating to coarser scopes when metadata exceeds a threshold.

### 3.3. False Positives and False Negatives

A **false positive** occurs when the system treats two transactions as conflicting even though their changes do not actually invalidate each other's correctness. For example, two transactions edit different rows that happen to fall within an overly broad tracking region.

False positives increase aborts and retries. They are usually a consequence of choosing coarse granularity to reduce metadata cost.

A **false negative** occurs when the system misses a real dependency. For example, the read set records only returned rows without predicates, allowing an inserting transaction to introduce an undetected phantom.

False negatives are more dangerous because they can permit schedules that violate serializability. A correct implementation must prioritize not missing dependencies required by the isolation model.

### 3.4. Application-Layer Version Tracking

Some applications implement optimistic version checking themselves using a version field:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

If zero rows are updated, the version changed since the application read it. This is a way to detect concurrent updates at the row level.

However, checking individual entity versions does not automatically protect every condition a transaction read. If a transaction reads a set of rows to compute a sum, yet checks only one row's version when writing, changes to the remaining rows may go undetected.

In particular, a predicate returning 0 rows has no row version to check. To protect range rules, you need predicate tracking, appropriate constraints, guard rows, or a sufficiently strong isolation level.

## 4. Conflict Detection at the Validation Step

Validation determines whether a transaction can publish its changes while still preserving serializability rules.

A common view is comparing read sets and write sets of temporally related transactions. If one transaction read data that another modified in an order that cannot be arranged into a valid serial schedule, one transaction must abort or wait.

### 4.1. Read-Write Conflicts

Suppose T1 reads account 10. While T1 is computing, T2 updates account 10 and executes COMMIT.

~~~text
T1: reads account 10 at version V1
T2: writes account 10 to V2
T2: COMMIT
T1: prepares to COMMIT
~~~

If T1 publishes results based on V1 without validation, the outcome may not be equivalent to the serial execution order required by the system.

A basic detection check is testing whether the write set of transactions committed after T1's snapshot intersects T1's read set:

\[
RS(T1) \cap WS(T2) \ne \varnothing
\]

If they intersect within the relevant interval, T1 read a modified item and may have to abort. This illustrates backward validation; the exact condition depends on the algorithm, timestamps, and serial order chosen by the protocol.

### 4.2. Write-Write Conflicts

If two transactions write the same item, the system must determine publication order and how concurrent updates are handled.

\[
WS(T1) \cap WS(T2) \ne \varnothing
\]

Intersection may mean two transactions intend to modify the same row, key, or index entry. Some OCC protocols detect this and abort one transaction; some systems use version checks or short-lived locks during the write phase to serialize publication.

Not every intersection of write sets mandates an abort. For instance, a protocol may allow transactions to write the same object in a well-defined order if semantics allow. However, it must have a deterministic rule for the final state rather than arbitrary overwriting.

### 4.3. Reverse-Direction Read-Write Conflicts

A validating transaction may write an item that another active transaction has read. If the writer publishes first, the reader may have relied on a stale version.

\[
WS(T_{new}) \cap RS(T_{active}) \ne \varnothing
\]

This scenario is commonly examined in forward validation. The system may abort the reading transaction, abort the validating transaction, or apply another ordering rule depending on the protocol.

Choosing which transaction to abort affects cost. Aborting a nearly finished transaction wastes more work; aborting a newly started transaction reduces lost work but can cause starvation for certain transactions.

### 4.4. Read-Read Usually Creates No Write Conflict

Two transactions merely reading the same version can normally coexist. By itself:

\[
RS(T1) \cap RS(T2) \ne \varnothing
\]

is not enough to conclude a serializability conflict exists. Conflicts typically arise when read-write or write-write relationships exist, or when business constraints create other dependencies.

Even so, read-read still consumes resources because both transactions must record the same data set independently.

## 5. Common Validation Approaches

OCC is a family of protocols. There is no single validation algorithm used by all DBMSs. Two common presentations are backward validation and forward validation.

### 5.1. Backward Validation

Backward validation examines transactions that completed during the interval while the current transaction was executing.

For a transaction T undergoing validation, the system finds transactions U that committed after T started and before T validates. It then compares:

\[
RS(T) \cap WS(U)
\]

If there is an intersection, U modified data that T read during the relevant window. T may have to abort because its outcome relied on stale data.

Example:

~~~text
Time ---------------------------------------------------->

T1: START ---- READ(A) ------------------------- VALIDATE
T2:             START ---- WRITE(A) ---- COMMIT
                                      ^
                         T1 detects A was modified
~~~

An advantage of backward validation is comparing against committed transactions—changes whose outcomes are already settled. However, the system must locate the relevant write sets of transactions within the check window.

If many transactions committed between T's start and T's validation, the number of objects to inspect can be large. Metadata indexes by key or timestamp help avoid scanning every set completely.

Exact conditions still depend on the OCC algorithm. Some protocols use start, validation, and finish timestamps to determine which transactions can be ordered before or after T. Do not treat a simple set-intersection formula as a complete specification for every system.

### 5.2. Forward Validation

Forward validation compares the validating transaction's write set against the read sets of other transactions that are still active:

\[
WS(T_{validating}) \cap RS(U_{active})
\]

If U read data that T is about to write, U's results may become stale once T publishes its changes. The protocol must decide how to handle the conflict.

Options may include:

- Abort U so T can commit.
- Abort T so U can continue.
- Serialize validation and publication to determine which transaction gets priority.
- Use dependency information to determine whether the schedule remains serializable.

Forward validation can avoid some comparisons against long commit histories, but it requires accessing metadata of active transactions. If many transactions are active concurrently, managing and searching read sets remains costly.

### 5.3. Comparing the Two Approaches

| Criterion | Backward Validation | Forward Validation |
|---|---|---|
| Transactions inspected | Transactions committed in the relevant window | Currently active transactions |
| Illustrative comparison | T's RS against prior transactions' WS | T's WS against active transactions' RS |
| Risk detected | T read modified data | T is about to write data another transaction read |
| Notable overhead | Locating relevant historical write sets | Looking up read sets of active transactions |
| Abort decision | Typically aborts the validating transaction upon detecting stale reads | Can choose to abort the current or active transaction per protocol |

These two approaches are explanatory models. A real implementation may combine timestamps, version validation, dependency tracking, and commit coordination mechanisms.

### 5.4. Validation Must Be Coordinated Atomically

Suppose T1 and T2 validate nearly simultaneously. Both read an old state and want to write different items with cross read-write dependencies.

If each transaction validates independently against the same un-updated state, both could conclude they are valid and both commit. The result could violate serializability.

Therefore, validation and change publication must be coordinated. The system may use:

- An explicit validation/commit order.
- Atomically assigned timestamps or commit sequences.
- Short locks or critical sections at the publication point.
- Dependency graphs or conflict-tracking structures.
- A confirmation protocol capable of handling multiple concurrent validators.

This coordination point can become a bottleneck if all transactions must contend for a central coordinator. Parallelizing validation must preserve the correctness of commit ordering.

## 6. Cost of Conflict Detection

### 6.1. Number of Transactions to Inspect

Suppose transaction T has a read set of r items and must inspect c rival transactions. Directly comparing each item of T against the write set of each rival transaction can scale with item count and transaction count.

A naive comparison can approach:

\[
O(r \times c)
\]

This is not a mandatory complexity for every algorithm. Using hash sets, bitmaps, key-based indexes, timestamps, or summary structures can lower costs substantially. Yet as both read-item counts and concurrent transactions grow, validation still requires resources.

### 6.2. Metadata Indexing for Validation

To avoid scanning the full transaction history, systems can organize metadata by:

- Transaction ID or commit timestamp.
- Row/key identifier.
- Index mapping from item to writing transactions.
- Active transaction list.
- Time intervals or predicate scopes.
- Version chains or commit sequences.

These structures speed up locating relevant transactions, but themselves consume memory, CPU for updates, and cleanup logic. Finer metadata improves validation accuracy while increasing maintenance overhead.

### 6.3. Set Comparison Costs

Read sets and write sets can be stored as hash sets, sorted lists, bitmaps, or specialized structures.

- **Hash set:** fast average intersection lookup, but requires hash table memory and collision handling.
- **Sorted list:** two sorted sets can be compared via linear scan, but incurs sorting or order-maintenance cost.
- **Bitmap:** efficient when the identifier space is small or mapped to stable indices; can consume excessive memory on sparse domains.
- **Bloom filter:** memory-efficient for testing potential intersection, but has false positives. Positive results usually require an exact verification step unless many false aborts are acceptable.

No single structure is best for all workloads. Item counts, data sparsity, range-query support, and memory limits all shape the choice.

### 6.4. Predicate Validation Cost

Predicate tracking is usually more expensive than checking a specific key. Conditions may contain ranges, expressions, multiple columns, or joins.

One approximation is promoting predicates to coarser scopes. For example, a query for room_id = 10 and a time interval can be tracked via a corresponding index range. If the system can only track at the table level, transactions on completely different rooms may be treated as conflicting even though their business logic does not overlap.

Reducing metadata cost can shift into abort cost. This is why both tracking memory and false-conflict rates must be measured.

### 6.5. Contention at the Validation Point

Even if individual comparisons are fast, many transactions arriving at validation simultaneously can create contention on:

- The commit timestamp allocator.
- The commit queue.
- The active transaction metadata table.
- Conflict index structures.
- Short locks protecting change publication.

A system can exhibit very low read/write phase execution times yet high commit latency because transactions queue up to validate and publish.

## 7. Cost of Aborts and Re-Execution

If validation detects a conflict, a transaction may have to abort. Work already performed beforehand becomes wasted cost.

### 7.1. What Is Wasted?

An aborted transaction may have already consumed:

- CPU running business logic.
- I/O reading rows and indexes.
- Memory storing read set, write set, and workspace.
- Time calling internal services or processing intermediate data.
- Serialization/deserialization overhead.
- Computation of results that are never published.

If a transaction aborts near the end, lost work can nearly equal the entire cost of a run.

### 7.2. Estimating Expected Number of Attempts

Suppose each attempt has abort probability p, roughly constant across retries. The probability an attempt succeeds is 1-p.

The expected number of attempts for one successful transaction is:

\[
E[A] = \frac{1}{1-p}
\]

The expected number of failed attempts before success is:

\[
E[F] = \frac{p}{1-p}
\]

Examples:

| Abort Probability per Attempt | Expected Attempts |
|---:|---:|
| 1% | 1.01 |
| 10% | 1.11 |
| 25% | 1.33 |
| 50% | 2.00 |
| 75% | 4.00 |
| 90% | 10.00 |

As abort rates climb, re-executions grow rapidly. The table assumes independent attempts and constant abort probability. In real systems, conflicts correlate with time, hot keys, and load; synchronized retries can further amplify abort probabilities.

### 7.3. Estimating Expected Work

Let:

- \(C_e\): execution cost of one attempt, including reading, computing, and tracking.
- \(C_v\): validation cost for one attempt.
- \(C_c\): publication cost upon success.

If every attempt pays \(C_e + C_v\), abort probability is p, and only the successful attempt pays \(C_c\), approximate expected cost is:

\[
E[C] \approx \frac{C_e + C_v}{1-p} + C_c
\]

This model highlights two sources making OCC expensive:

1. \(C_v\) rises due to large read sets or validation inspecting many transactions.
2. p rises due to frequent conflicts, causing work to be repeated.

In practice, retries may cost differently from the first attempt, transactions may fail repeatedly, and backoff adds latency. Thus, the formula is a directional model rather than an exact predictor for every system.

### 7.4. Retries Can Amplify Load

When many transactions conflict simultaneously, they may abort almost together and immediately retry. Those retries read the same hot data and collide again.

This cycle creates a retry storm:

~~~text
Load increases
  |
  v
Many transactions read the same data
  |
  v
Validation detects many conflicts
  |
  v
Many transactions abort
  |
  v
Transactions retry simultaneously
  |
  v
Load and conflicts continue rising
~~~

Backoff, jitter, and retry limits help desynchronize attempts. However, if the root cause is a hot key with many writers, adding backoff alone may not suffice; the data model or update distribution must change.

### 7.5. Starvation

A long or low-priority transaction can be repeatedly aborted by shorter transactions completing ahead of it. Without a fairness policy, that transaction can suffer starvation.

Helpful strategies include:

- Prioritizing transactions that have retried multiple times.
- Bounding consecutive aborts.
- Switching high-contention transactions to explicit locking.
- Splitting large transactions into smaller units if business rules allow.
- Using a serialized queue for a hot resource.

Prioritization must be designed together with the validation mechanism. If a transaction can still be continuously invalidated by newer transactions, application-layer prioritization alone may not resolve starvation.

## 8. Example: Two Booking Transactions Reading the Same Range

Suppose room 10 cannot have two overlapping appointments. Two transactions both check the 10:00–11:00 interval:

~~~sql
-- Transaction T1
BEGIN;

SELECT COUNT(*)
FROM reservation
WHERE room_id = 10
  AND start_time < '2026-12-01 11:00:00'
  AND end_time > '2026-12-01 10:00:00';

-- Result: 0
~~~

~~~sql
-- Transaction T2
BEGIN;

SELECT COUNT(*)
FROM reservation
WHERE room_id = 10
  AND start_time < '2026-12-01 11:00:00'
  AND end_time > '2026-12-01 10:00:00';

-- Result: 0
~~~

Both transactions then insert an appointment:

~~~sql
INSERT INTO reservation (room_id, start_time, end_time)
VALUES (10, '2026-12-01 10:00:00', '2026-12-01 11:00:00');
~~~

If only returned rows are tracked, the read sets of both queries could be empty. Yet both transactions depend on the condition "no overlapping appointment exists". The system must track the predicate or use another mechanism to protect the rule.

If the predicate is recorded accurately, validation can detect that one transaction inserted a row altering the result the other relied on. One transaction aborts, and upon retry sees the confirmed appointment and rejects the booking.

If the system uses overly coarse range tracking—such as tracking the entire reservation table instead of room 10 and the specific time interval—bookings in room 11 might also trigger aborts. That is a false positive caused by coarse tracking granularity.

This example shows that read-set cost is not merely the count of rows read. A query returning 0 rows may still need predicate markers to detect phantoms.

## 9. Measuring OCC Costs in Real Systems

OCC cannot be evaluated solely by committed transaction rates. Tracking, validation, abort, and retry costs must all be observed.

### 9.1. Metrics to Collect

| Category | Metric | Meaning |
|---|---|---|
| Tracking | Average and p95/p99 read-set size | How broadly transactions read |
| Tracking | Write-set size | Write volume and publication scope |
| Memory | Metadata bytes per transaction | Tracking overhead |
| Validation | Average and p95/p99 validation time | Validation bottleneck |
| Validation | Number of transactions or items compared | Checking workload |
| Conflicts | Abort rate by cause | Contention and false-positive levels |
| Retries | Average attempts per successful commit | Repeated work |
| Latency | Commit latency p95/p99 | Time spent in validation/publication |
| Resources | CPU, memory, and I/O | Overall cost |
| Distribution | Hot keys/hot ranges | Data regions causing conflicts |

Distinguish aborts from genuine conflicts, aborts from serialization failures, business errors like UNIQUE violations, and timeout errors. Lumping everything into one number hides the information needed to optimize.

### 9.2. Measure by Transaction Type

System-wide abort rates can mask a single problematic transaction type. Group metrics by:

- Business operation type.
- Table or data group.
- Query pattern.
- Transaction duration.
- Read/write set size.
- Caller or execution path.
- Hot key or data range.

For example, 99% of read transactions may complete quickly while 1% of inventory-update transactions continuously abort. System-wide averages may look healthy while inventory operations suffer very high p99 latency.

### 9.3. Measure Retry Costs Separately

Record attempt counts per business transaction, not only SQL call counts. A single request may execute many statements before aborting.

Useful metrics to track:

- Retries per request.
- Total time lost in failed attempts.
- Rate of requests exceeding retry limits.
- Concurrent retries within the same time window.
- First-attempt success rate versus subsequent attempts.

If retry counts climb with load, the system may be entering a regime where OCC is no longer effective for the current workload.

### 9.4. Benchmark with Realistic Contention

A benchmark that only reads or writes uniformly scattered random keys can look overly optimistic. Also simulate:

- Multiple transactions updating the same hot key.
- Transactions reading a wide range and writing one row.
- Predicates returning 0 rows while another transaction inserts a phantom.
- Long transactions interleaved with short transactions.
- Many transactions reaching validation and commit simultaneously.
- Retries with backoff as load rises.

Measure throughput and p95/p99 latency across contention levels. Compare OCC against explicit locking or another isolation level on the exact same workload and data conditions.

## 10. Reducing Tracking and Validation Costs

### 10.1. Narrow the Read Set

Read only the data required for the business decision. Avoid SELECT * when only a few columns are needed. Use specific filter conditions and appropriate indexes.

However, never omit a condition solely to shrink the read set if that condition is required to protect a data invariant. The goal is eliminating unnecessary reads, not dropping markers for data that influences outcomes.

### 10.2. Shorten Transaction Duration

Perform computations that do not require a snapshot or atomicity before opening the transaction when possible. Read needed data, apply changes, and commit within a short window.

Short transactions reduce:

- How long metadata must be retained.
- The number of rival transactions appearing in the validation window.
- The probability that the read set is modified.
- Wasted work upon abort.

### 10.3. Choose Appropriate Tracking Granularity

Row-level tracking can reduce false positives but costs metadata. Page- or table-level tracking reduces metadata but can raise aborts.

Measure the workload to pick the right granularity. If a few queries have huge read sets, dedicated range tracking or summaries can be used for those queries, provided necessary dependencies are not missed.

### 10.4. Optimize Metadata Structures

Implementation techniques can include:

- Hash sets for looking up read/write identifiers.
- Bitmaps when identifiers occupy a small, dense domain.
- Key-based indexes to locate conflicting transactions.
- Timestamps/commit sequences to skip irrelevant history.
- Deduplicating read entries.
- Compressing or grouping contiguous ranges.
- Reclaiming metadata as soon as no active transaction needs to reference it.

Metadata optimizations must preserve atomicity and commit ordering. A stale cache or summary structure can lead to missed conflicts.

### 10.5. Use Database Constraints for Suitable Rules

When a rule can be expressed via UNIQUE, FOREIGN KEY, CHECK, or exclusion constraints, letting the database enforce it is typically clearer and safer than an application-layer SELECT-then-INSERT sequence.

Constraints can leverage specialized index mechanisms and detect conflicts where data is written. Still, constraints also have checking overhead and can cause lock waits; design indexes and error handling accordingly.

### 10.6. Reduce Contention on Hot Keys

If a specific inventory row, counter, or account is updated continuously, all transactions may contend on a single point.

Design options include:

- Batching updates into queues and processing sequentially by business key.
- Splitting counters into multiple buckets if they can be aggregated accurately.
- Using conditional atomic updates to shorten the read-then-write window.
- Sharding hot data by business partition.
- Using explicit locks for hot resources if controlled waiting is cheaper than continuous aborts.

Sharding is not always suitable. If the business requires a single balance or global stock cap, splitting data requires clear aggregation rules and consistency controls.

## 11. When Are OCC Costs Justified?

OCC is generally suitable when:

- Write conflicts are relatively rare.
- Transactions are short.
- Read/write sets are small or moderate.
- Data access is well distributed.
- Lock-waiting cost exceeds validation cost.
- The application can safely retry the entire transaction.

OCC may be poorly suited when:

- Many transactions write the same hot key.
- Transactions read very large ranges before writing.
- Transactions run long with many opportunities for read sets to change.
- Pre-commit computation cost is very high.
- Retries carry hard-to-reverse side effects.
- Validation must inspect a large number of concurrent transactions.
- The commit/validation point becomes a bottleneck.

Under high contention, explicit locking can be better because transactions wait early before burning CPU on work that will be aborted. Another option is partitioning or serializing operations on hot resources.

Never conclude OCC is better or worse than locking from the algorithm name alone. Compare total cost: tracking + validation + commit + abort/retry for OCC versus locking + waiting + deadlock/retry for pessimistic control.

## 12. Example: Choosing Between OCC and Explicit Locking

A profile management service has many transactions reading customer info and only occasionally updating it. Transactions typically read a few rows and run quickly. Here, read-set tracking and validation costs may be lower than locking rows up front and blocking other reads.

Conversely, a ticketing service has thousands of requests competing for the last ticket of an event. If every transaction reads ticket availability and discovers conflicts only at validation, many transactions waste work and abort. A short-locked guard row, an atomic conditional update, or a per-event serial queue can be more effective.

| Workload Characteristic | OCC | Explicit / Pessimistic Locking |
|---|---|---|
| Read-heavy, few writes | Usually favorable | May cause unnecessary waiting |
| Distributed writes, low overlap | Usually favorable | Lock overhead still exists |
| Many transactions writing the same row | Aborts/retries can spike sharply | Waiting can be more predictable |
| Very wide read transactions | Read sets and validation are costly | Range locks may also be costly |
| Long transactions | Easily raises conflict probability | Long-held locks cause blocking |
| Safely retryable | Favorable | Still must handle deadlocks/timeouts |
| Hot resource with clear ordering | Can waste retry work | Locks/queues may be more suitable |

## 13. Investigation Workflow When OCC Is Slow or Aborts Frequently

When validation slows down or abort rates rise, investigate in sequence:

1. **Group transactions:** identify which business operations have large read sets, write sets, or runtimes.
2. **Measure set sizes:** gather mean and p95/p99 of RS/WS, number of predicates, or tracked ranges.
3. **Measure validation:** check validation duration, number of rival transactions, and items compared.
4. **Classify conflicts:** read-write, write-write, phantom/predicate, UNIQUE/FK, or serialization failure.
5. **Find hot keys/ranges:** identify data accessed concurrently by many transactions.
6. **Measure retry cost:** calculate attempts per successful commit and total wasted CPU/I/O.
7. **Test adjustments:** narrow read sets, shorten transactions, change tracking granularity, add constraints, or lock hot resources.
8. **Re-benchmark:** check throughput, p95/p99, abort rate, memory, and CPU under the same load.

If validation is slow yet aborts are low, the bottleneck may be metadata structures or the number of items compared. If validation is fast yet aborts are high, look for contention or overly coarse tracking. If both validation and retries rise, the workload may have moved outside OCC's effective regime.

## 14. Common Misconceptions

**"The transaction reads only one row, so its read set is always small."**

Not necessarily. One query can read many rows via joins, subqueries, triggers, or constraint checks. Inspect actual data accessed, not just SELECT count.

**"A query returning 0 rows needs no read tracking."**

False when an empty result affects business decisions. The system must track predicates or an equivalent mechanism to detect newly matching rows.

**"More accurate read sets always make OCC faster."**

Not necessarily. Fine-grained tracking lowers false positives but increases memory and CPU. Balance metadata cost against abort cost from coarse scopes.

**"Checking only the version of the updated row is enough to guarantee serializability."**

False for rules depending on multiple rows or predicates. One row's version does not represent all data the transaction read.

**"Validation is just comparing two key lists."**

That is a simplified model. Real validation must also consider timestamps, snapshots, predicates, commit order, active transactions, and the protocol's serializability conditions.

**"Retries always help the system recover better."**

Unbounded retries can amplify load and cause starvation. Use limits, backoff, jitter, and safe side-effect designs.

**"A high commit rate proves OCC is working efficiently."**

Insufficient. A system may succeed in committing while burning excessive CPU, memory, and failed attempts. Measure cost per successful transaction and p95/p99 latency.

## 15. Guiding Questions When Designing OCC

When choosing or tuning an OCC mechanism, answer:

- How many rows and ranges does the transaction read?
- Which data actually influences the business outcome?
- Does the read set need to record predicates to avoid phantoms?
- Does the system track by row, page, table, or range?
- How long is metadata retained and when is it cleaned up?
- How many concurrent transactions must validation inspect?
- How are multiple validators coordinated at commit?
- Which conflicts most frequently cause aborts?
- What are the retry rate and wasted work?
- Should any hot keys or hot ranges move to a lock/queue mechanism?
- Are external database side effects safe upon retry?

OCC costs do not live solely in the validation step. They begin at the first read when the system records data markers, persist throughout the transaction's lifetime, grow when comparing competing transactions, and can repeat multiple times if a transaction aborts. Good design keeps read sets accurate enough to protect rules, lean enough for efficient validation, and paired with retry policies matched to data contention levels.
