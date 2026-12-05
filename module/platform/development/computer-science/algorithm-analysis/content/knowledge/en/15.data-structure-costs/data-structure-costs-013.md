# Combining multiple structures and summing index update costs

An application often stores the same dataset in multiple ways to support different query types. For example, user profiles may be stored in a primary table by ID, while simultaneously having a hash table to look up by email, a search tree to iterate by creation time, and an inverted index to search by tag. Each structure solves a specific query need, yet when the underlying data changes, the relevant auxiliary structures must also be updated.

Therefore, the cost of an update operation is not merely the cost of modifying the primary record. One must add the cost of maintaining all affected indices, plus the coordination cost to ensure they all reflect a valid version of the data. If a record is updated in \(k\) indices, the operation's time is usually the sum of those update costs, not merely the cost of the slowest structure.

This lesson belongs to the **Data Structure Costs** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on combining base data with multiple indices, summing update costs, maintaining consistency, and trading off query speed against write cost.

## 1. Why does one dataset need multiple structures?

A data structure is usually optimal for a specific group of operations:

- A hash table supports key lookup in expected \(O(1)\) time when hashing and load factor assumptions hold.
- A balanced search tree supports search, insertion, deletion, and ordered traversal in \(O(\log n)\).
- An array or vector supports fast index access, yet middle insert/delete may have to shift many elements.
- A heap supports fast retrieval of highest- or lowest-priority elements, yet does not replace a general search index.
- An inverted index maps a word or tag to a list of documents/records containing it.
- A spatial tree supports range or location queries.

A system may need multiple structures simultaneously because no single structure is optimal for every query.

### 1.1. Example: managing user profiles

Suppose a system stores \(n\) profiles:

\[
\text{User}=(id,email,createdAt,displayName,tags).
\]

We can maintain:

1. **Primary table** mapping \(id\) to profile.
2. **Email index** to look up users by email.
3. **Time index** to list users by \(createdAt\).
4. **Tag inverted index** to find users with a tag.
5. **Normalized name index** to support searching by name.

An email query can use the hash table; a time-range query uses the ordered tree; a tag query uses the inverted index. Auxiliary structures speed up queries, yet add work when records are inserted, modified, or deleted.

### 1.2. Base data and indices

We distinguish:

- **Base data:** the authoritative content of the record.
- **Index:** an auxiliary structure storing enough information to locate or filter records.
- **Derived data:** results computed from one or more fields, such as a normalized name, composite key, or keyword set.

An index is usually not an independent source of truth. It must reflect the base data according to a deterministic rule. If an index is not updated when data changes, queries can return stale results, miss records, or point to records that no longer exist.

## 2. Cost model of an update operation

Suppose there is a base data structure \(D\) and \(k\) indices:

\[
I_1,I_2,\ldots,I_k.
\]

An update operation \(u\) can affect a subset of indices. Let \(A(u)\) be the set of indices needing modification.

Total cost can be modeled as:

\[
C_{\text{update}}(u)
=
C_D(u)
+\sum_{i\in A(u)}C_{I_i}(u)
+C_{\text{coord}}(u),
\]

where:

- \(C_D(u)\): cost of updating base data.
- \(C_{I_i}(u)\): cost of updating the \(i\)-th index.
- \(C_{\text{coord}}(u)\): coordination cost such as constraint checking, logging, locking, committing, or emitting events.

If every update affects all \(k\) indices, the formula becomes:

\[
C_{\text{update}}
=
C_D+\sum_{i=1}^{k}C_{I_i}+C_{\text{coord}}.
\]

This is the total work that must complete for system state to remain consistent after an update.

### 2.1. Why sum instead of taking the maximum?

If the system sequentially updates base data, email index, time index, and tag index, it must perform all of those tasks. If costs are respectively:

\[
O(1),\quad O(1),\quad O(\log n),\quad O(t),
\]

then the total is:

\[
O(1+1+\log n+t)=O(\log n+t).
\]

One cannot write only \(O(\log n)\) if the operation also must traverse or modify \(t\) entries in the tag index.

With a fixed number of structures and costs having clear growth orders, the sum can simplify to the largest term. Yet writing the sum first helps avoid missing components, especially when index count \(k\) grows with system scale or when costs depend on different parameters.

### 2.2. Number of indices is a problem parameter

If each index has update cost \(O(\log n)\), and a record must be updated across \(k\) indices, total cost is:

\[
O(k\log n).
\]

If \(k\) is constant, it can simplify to \(O(\log n)\) in \(n\). If the system lets index count grow with \(n\), parameter \(k\) must not be dropped.

This matters when comparing a small program to a service letting administrators create many custom indices.

## 3. Updating a record may require deleting an old key and inserting a new key

Suppose a profile has old email \(e_{\text{old}}\) and is changed to \(e_{\text{new}}\). The email index stores the mapping:

\[
email\longrightarrow id.
\]

To maintain the index, one must:

1. Delete the mapping for the old email.
2. Check the uniqueness constraint for the new email.
3. Add the mapping from the new email to the same \(id\).
4. Update the primary record.

If the new email is written into the index without deleting the old email, both emails could point to the same user. Queries by the old email would return results no longer matching the base data.

### 3.1. Index update pseudocode

~~~text
UPDATE_USER(id, new_record):
    old_record = primary_store[id]

    affected = DETERMINE_AFFECTED_INDEXES(old_record, new_record)

    VALIDATE(new_record, affected)

    BEGIN_TRANSACTION()

    primary_store[id] = new_record

    for each index in affected:
        REMOVE_OLD_ENTRY(index, old_record, id)
        ADD_NEW_ENTRY(index, new_record, id)

    COMMIT_TRANSACTION()
~~~

The pseudocode shows that update cost depends on which indices are actually affected. If only displayName changes and the time index is based solely on createdAt, the time index may need no changes. If a name index uses displayName, that index must remove the old key and add the new key.

### 3.2. Composite indices

An index can use multiple fields as a key, such as:

\[
(createdAt,email).
\]

If any component of the composite key changes, the record's position in the index can change. The old composite key must be removed and the new composite key inserted.

If only a field outside the key changes, the index may not need to move the element, unless that field is also stored in leaf nodes or used for filtering.

### 3.3. Conditional indices

An index may store only records satisfying a condition, for example:

\[
status=\text{ACTIVE}.
\]

When status changes from ACTIVE to DISABLED, the record must be removed from the index. When changing from DISABLED to ACTIVE, the record must be added.

Therefore, the set of affected indices depends not only on which fields changed, but also on each index's membership condition before and after the update.

## 4. Example of summing costs across multiple index types

Suppose there are \(n\) profiles and three indices:

- Email hash table: lookup and deletion by email take expected \(O(1)\) time.
- Balanced tree by time: search, delete, insert \(O(\log n)\).
- Inverted index by tag: a profile has \(t\) tags; adding or removing a tag–id link has cost depending on list representation.

When updating email, expected time can be:

\[
O(1)_{\text{base}}+O(1)_{\text{email}}=O(1)
\]

if time and tag fields are unchanged and those indices are unaffected.

When updating creation time (assuming the system allows modifying this field), the key must be deleted and reinserted in the tree:

\[
O(1)_{\text{base}}+O(\log n)_{\text{time}}
=O(\log n).
\]

When replacing the entire tag set, \(t_{\text{old}}\) old links may need removal and \(t_{\text{new}}\) new links added:

\[
O(t_{\text{old}}+t_{\text{new}})
\]

if each link is added/removed in expected constant time. If posting lists require linear search or element removal, the corresponding search cost must be added.

The key takeaway is not assigning a single generic complexity to “updating a profile” when different kinds of edits affect different sets of indices.

## 5. Summing costs for an entire update sequence

Suppose a system receives \(q\) update operations. Let \(A(u_j)\) be the set of indices affected by the \(j\)-th operation. Total work:

\[
W(q)=
\sum_{j=1}^{q}
\left(
C_D(u_j)
+\sum_{i\in A(u_j)}C_{I_i}(u_j)
+C_{\text{coord}}(u_j)
\right).
\]

If every operation affects \(k\) indices and each index has the same cost \(C_I(n)\), a simple model is:

\[
W(q)=O(q(C_D+kC_I+C_{\text{coord}})).
\]

If each index's cost differs, keep the sum:

\[
W(q)=O\left(
qC_D+q\sum_{i=1}^{k}C_{I_i}+qC_{\text{coord}}
\right)
\]

when upper bounds do not vary across operations.

If only a fraction of operations affect each index, one can use \(q_i\) as the number of times index \(i\) is actually updated:

\[
W(q)=O\left(qC_D+\sum_{i=1}^{k}q_iC_{I_i}+qC_{\text{coord}}\right)
\]

plus corresponding coordination cost. This formulation avoids overcounting cost for unaffected indices.

## 6. Quantitative example in Big-O

Suppose a record is updated across:

- Primary table: \(O(1)\).
- One hash index: expected \(O(1)\).
- Two balanced trees: \(O(\log n)\) each.
- One inverted index needing \(t\) link edits: \(O(t)\) under a posting-list model with constant-time link add/remove.

Total cost:

\[
\begin{aligned}
C_{\text{update}}(n,t)
&=O(1)+O(1)+O(\log n)\\
&\quad+O(\log n)+O(t)\\
&=O(\log n+t).
\end{aligned}
\]

If \(t=O(1)\), the result is \(O(\log n)\). If a record can carry \(O(n)\) tags and all links must update, cost can grow to \(O(n)\).

An operation that outwardly looks like “edit one profile” can have costs growing with derived attributes or maintained indices.

## 7. Consistency between base data and indices

Combining multiple structures is not only a timing question. The structures must satisfy a set of invariants.

For example:

- Each unique email maps to exactly one id.
- Every id in the time index exists in the primary table.
- Keys in an index must match the corresponding field of the record.
- Each tag of a record must have a corresponding link in the inverted index.
- Deleted records must not appear in indices used for exact queries.

An update operation completes validly only when the required invariants are restored.

### 7.1. Partial updates can create invalid states

Suppose a record is modified in the primary table, yet the process stops before updating the email index. Then:

- The primary table holds the new email.
- The email index still holds the old email.
- Querying via the primary table and querying via the index can yield conflicting results.

This is a consistency bug. Coordination cost must account for mechanisms ensuring multi-structure updates succeed together or can recover.

### 7.2. Transactions and logs

A system can use transactions to group changes:

1. Begin transaction.
2. Check conditions and constraints.
3. Write base data changes.
4. Update all affected indices.
5. Write necessary logs.
6. Commit when all steps succeed.
7. Rollback or recover if an error occurs.

Transactions add logging, locking, conflict-checking, and commit costs. Therefore, the general model should include the \(C_{\text{coord}}\) term instead of assuming index updates are free.

### 7.3. Synchronous versus asynchronous updates

**Synchronous:** returns success only after base data and required indices have been updated. Post-commit queries can rely on consistent state as promised by the system.

**Asynchronous:** writes base data first, then emits events for workers to update indices. This reduces write latency on the critical path yet indices may temporarily be stale.

If using asynchronous updates, the specification must state clearly whether queries tolerate stale results, target lag time, and how duplicate or out-of-order events are handled.

## 8. Updating multiple indices sequentially or in parallel?

If indices are independent and the system can update in parallel, total work remains the sum of costs:

\[
W=\sum_{i=1}^{k}C_{I_i}.
\]

Yet completion time (latency) can differ.

### 8.1. Sequential updates

If updating each index one after another:

\[
T_{\text{serial}}
\approx
C_D+\sum_{i=1}^{k}C_{I_i}+C_{\text{coord}}.
\]

Latency is approximately the sum of step durations, ignoring overlap.

### 8.2. Parallel updates

If indices can be updated independently and sufficient resources exist:

\[
T_{\text{parallel}}
\approx
C_D+\max_i C_{I_i}+C_{\text{coord}}.
\]

This is an ideal model for completion time, not total work. In practice, lock contention, memory bandwidth, I/O, and thread limits can make actual time larger.

Parallel algorithm analysis must distinguish:

- **Work:** total amount of work across all tasks.
- **Span or critical path:** length of the longest dependent execution path.
- **Latency:** actual wall-clock time under bounded processors and resources.

Parallel updates can reduce latency yet do not erase the work of maintaining indices.

### 8.3. Ordering and conflicts

Two updates may modify the same index or the same key simultaneously. Then locks, data partitioning, or synchronization mechanisms are needed to avoid overwriting each other.

If an index depends on the result of another index, they cannot be updated fully in parallel. The dependency graph determines which steps can run concurrently.

## 9. Write amplification: one small change creates many writes

When one record changes, the system may write:

- The record in the primary data store.
- Entries in one or more indices.
- Affected tree pages or buckets.
- Transaction logs.
- Replicas or derived data.

Physical write counts can exceed logical update counts. This phenomenon is commonly called **write amplification**.

If each logical operation generates on average \(w\) physical writes and there are \(q\) updates:

\[
W_{\text{physical}}=O(qw).
\]

The value \(w\) depends on structures, page size, logging, copy-on-write mechanisms, and batching. One should not assume one logical record corresponds to one disk write.

### 9.1. I/O cost differs from CPU cost

A tree operation may perform \(O(\log n)\) comparisons, yet if the tree resides on disk, page read/write counts are what matter. Updating multiple indices can generate heavy random I/O.

When data exceeds RAM, one must model:

\[
T_{\text{total}}
=
T_{\text{CPU}}
+
T_{\text{I/O}}
+
T_{\text{coord}}.
\]

An index that makes queries faster yet increases disk writes can slow down the overall system if write load dominates.

## 10. Incremental updates versus rebuilding an index

There are two ways to maintain an index:

**Incremental update:** each data change immediately modifies the relevant entries. Suitable when the index must stay fresh and change volume is not overly large.

**Rebuild:** gather base data and recreate the index from scratch. Suitable when changes are massive, the index is fragmented, or accumulated per-entry edit cost is too high.

### 10.1. Cost comparison

Suppose there are \(n\) records and a tree index has per-record update cost \(O(\log n)\).

Updating \(q\) records individually costs:

\[
O(q\log n).
\]

Rebuilding by sorting keys and constructing the index can cost:

\[
O(n\log n)
\]

under general construction; some trees support balanced construction from sorted data in \(O(n)\) after sorting or when input is already ordered.

If \(q\) is close to \(n\), rebuilding can compete with per-record updating. If \(q\) is small, incremental updates usually take less work. One must compare using the actual index-building algorithm rather than assuming rebuilding is always linear.

### 10.2. Batch updates

If there are many updates, the system can group them into a batch:

1. Collect changes.
2. Normalize and deduplicate changes.
3. Sort keys to update if the structure benefits from order.
4. Apply in bulk or merge with the existing index.
5. Publish the new index version once finished.

Batching can reduce coordination, locking, and I/O costs, yet increases latency before changes appear in the index.

## 11. Number of indices and read–write trade-off

Each additional index can reduce the cost of one query type, yet increases:

- Memory to store entries.
- Insertion and deletion time.
- Update cost when indexed fields change.
- Build and recovery cost.
- Lock contention and I/O likelihood.
- Complexity of consistency checks.

A simple model for total cost over a period:

\[
C_{\text{system}}
=
q_r C_{\text{read}}
+
q_w C_{\text{write}}
+
C_{\text{build}}
+
C_{\text{maintenance}},
\]

where \(q_r\) is the number of read queries and \(q_w\) is the number of write updates.

Adding an index can lower \(C_{\text{read}}\), yet usually raises \(C_{\text{write}}\), \(C_{\text{build}}\), and memory. Decisions should be based on the actual read/write ratio and query types.

### 11.1. Read-heavy and write-heavy workload examples

- Read-mostly analytics systems updated in batches: many indices can make sense because write cost is paid infrequently.
- Continuous event-ingestion systems: many synchronous indices can turn the write path into a bottleneck.
- Balanced read/write transactional systems: choose indices for critical queries with acceptable maintenance cost.

There is no universal optimal number of indices for every system.

## 12. Memory when combining multiple structures

If base data needs \(S_D(n)\) memory and indices need \(S_{I_i}(n)\), total memory is:

\[
S_{\text{total}}(n)
=
S_D(n)+\sum_{i=1}^{k}S_{I_i}(n)+S_{\text{coord}}(n).
\]

For example:

- Primary table storing \(n\) records: \(O(n)\).
- Hash index with \(n\) entries: \(O(n)\).
- Ordered tree with \(n\) nodes: \(O(n)\).
- Inverted index with \(p\) total posting links: \(O(p)\).

Total memory:

\[
O(n+n+n+p)=O(n+p).
\]

If each record has on average \(t\) tags, posting link count can be \(p=O(nt)\), so memory can be \(O(n+nt)\).

One should not treat each index as a constant amount of memory. Some indices store key copies, pointers, metadata, or posting lists of substantial size.

## 13. Safe updates with unique keys and constraints

Suppose a record changes its email. Before adding the new email, the system must verify that the email does not already belong to another record.

If checking via the email index, lookup cost can be expected \(O(1)\). Yet the operation must still ensure two concurrent updates cannot both claim the same email.

A conceptual sequence:

~~~text
CHANGE_EMAIL(id, new_email):
    old_email = primary_store[id].email

    BEGIN_TRANSACTION()

    owner = email_index.find(new_email)

    if owner exists and owner != id:
        ROLLBACK()
        return DUPLICATE_EMAIL

    email_index.remove(old_email)
    primary_store[id].email = new_email
    email_index.insert(new_email, id)

    COMMIT()
~~~

In concurrent systems, check-then-insert must be protected by unique constraints or equivalent synchronization. Checking beforehand without an atomic guarantee can create a race condition.

Cost analysis must account for the validation query, removing the old entry, inserting the new entry, and transaction cost.

## 14. Cost when an index stores multiple references

A record can appear in multiple groups or posting lists. For example, an article has 20 tags. When deleting the article, the system must remove the article's id from all 20 posting lists.

If each link removal is expected \(O(1)\) or \(O(1)\) once a pointer to the entry is available, total cost is \(O(t)\), where \(t\) is tag count. If searching for the id in each list of length \(p_i\) is required, cost can be:

\[
O\left(\sum_{i=1}^{t}p_i\right).
\]

Therefore, one must examine the internal structure of the inverted index. Merely saying “update an inverted index” is not enough to know the cost.

### 14.1. Maintaining auxiliary counts

If an index additionally stores the record count per tag, adding or removing a link requires updating both the posting list and the counter. Counter cost is usually \(O(1)\), yet it is a separate component that must stay accurate.

If counts can be recomputed from posting lists, update work can be reduced by recomputing in batches, at the trade-off of slower count queries or temporarily stale data.

## 15. Updates can trigger rebalancing or resizing

Updating a tree index can trigger tree rotations or rebalancing. Inserting into a hash table can trigger resizing and rehashing. Updating a dynamic array can trigger allocating a new region and copying data.

Therefore, distinguish:

- **Typical cost of an update:** e.g., \(O(\log n)\) on a balanced tree.
- **Worst-case cost of a single isolated update:** can be larger due to rebuild or resize.
- **Amortized cost:** total cost of an update sequence divided by operation count.

If one of several indices resizes, the system-wide update operation's cost can spike sharply on that call. Amortized analyses of individual structures can be summed if assumptions over the operation sequence match.

For example, if \(k\) hash tables all grow capacity geometrically, each table has \(O(1)\) amortized insertion cost, so total insertion cost across all tables is \(O(k)\) amortized, plus base data and coordination costs.

## 16. Empirically measuring multi-index update cost

Asymptotic analysis should be cross-checked with measurements. A useful benchmark should record separately:

- Time to update base data.
- Time to update each index.
- Number of entries deleted and inserted.
- Number of rehashes, splits, or rebalancings.
- Bytes or pages written.
- Lock wait and commit time.
- Total operation latency.
- Total throughput under concurrent updates.

A measurement table can be used:

| Record count | Affected index count | Modified entries | CPU time | I/O writes | Latency |
|---:|---:|---:|---:|---:|---:|
| \(n_1\) | \(k_1\) | \(r_1\) | ... | ... | ... |
| \(n_2\) | \(k_2\) | \(r_2\) | ... | ... | ... |
| \(n_3\) | \(k_3\) | \(r_3\) | ... | ... | ... |

Normal operations and resize/rebuild-triggering operations should be measured separately. Taking only averages without recording spikes can hide high tail latency even when average time is low.

## 17. Procedure for analyzing a multi-index design

When evaluating an update operation in a system with multiple structures, follow these steps:

1. **Identify the base data source.** Where does the primary record reside and which fields are updated?
2. **List the indices.** Which queries does each index serve and from which fields is it built?
3. **Determine the affected index set.** Do changed fields belong to the key, condition, or payload of each index?
4. **Determine work on each index.** Must old entries be removed, new entries inserted, postings updated, or derived keys recomputed?
5. **Analyze each cost separately.** Use expected, worst-case, or amortized suited to the structure.
6. **Sum costs.** Use total \(C_D+\sum C_{I_i}+C_{\text{coord}}\).
7. **Check invariants.** After updating, every index must accurately reflect base data per consistency guarantees.
8. **Consider concurrency.** Identify steps that can run in parallel and points needing locks or commits.
9. **Account for memory and I/O.** Sum per-structure memory, write counts, and page access costs.
10. **Evaluate against read/write load.** Check whether query gains outweigh update and storage costs.
11. **Measure empirically.** Record per-index times and resize/rebuild events separately.
12. **Compare alternatives.** Consider dropping rarely used indices, updating asynchronously, or batch rebuilding if specifications allow.

## 18. Common mistakes

- **Counting only base data cost.** Index updates can account for most of the work.
- **Taking the maximum cost instead of the sum.** If all indices must be updated sequentially, their costs must be summed.
- **Omitting the index count parameter \(k\).** If \(k\) grows with system scale, it directly impacts total cost.
- **Updating the new key while forgetting to delete the old key.** Indices can return stale or duplicate results.
- **Updating every index even when unaffected.** Identifying the exact affected index set avoids redundant work.
- **Ignoring composite and conditional indices.** A field change can move a record or cause it to enter/leave an index.
- **Confusing total work with latency.** Parallel updates can lower latency yet total work remains the sum of tasks.
- **Ignoring transactions and consistency.** Base data and indices can diverge on partial updates.
- **Not counting write amplification.** One logical update can cause multiple physical writes.
- **Assuming rebuilding is always cheaper than incremental updates.** One must compare \(q\) updates against actual full rebuild cost.
- **Ignoring lock and commit costs.** Coordinating multiple structures can create contention.
- **Benchmarking only the average path.** Resizes, splits, or rebuilds can cause latency spikes.

## 19. Self-practice exercises

1. A record is updated in a primary table \(O(1)\), an expected \(O(1)\) hash index, and two balanced trees \(O(\log n)\) each. What is the total update cost?
2. Why cannot one take only the balanced tree's cost when the operation also has to modify the hash index?
3. A record has \(t\) tags and each tag–id link is added/removed in \(O(1)\). What is the cost of replacing the entire tag set?
4. When email changes, why must the old email entry be deleted before or within the same transaction as adding the new entry?
5. If a field participates in neither the key, condition, nor payload of an index, must that index necessarily be updated?
6. Distinguish total work and latency when updating \(k\) indices in parallel.
7. If \(q\) records need updating in a tree costing \(O(\log n)\) per entry, what is the total incremental update cost?
8. When can rebuilding an index compete with incremental updates?
9. Why can tombstones, resizes, or splits make a single isolated update slower than the amortized bound?
10. Name three invariants that may need to be maintained between base data and indices.

**Suggested answers**

1. \(O(1)+O(1)+O(\log n)+O(\log n)=O(\log n)\).
2. Because updating the hash index is also mandatory work; the total must include both costs.
3. \(O(t_{\text{old}}+t_{\text{new}})\), if old links must be removed and new links added.
4. Without deleting the old key, queries by the old email could still find the record after the email changed; transactions help prevent partial-update states.
5. No. An index not depending on that field usually needs no changes.
6. Total work remains \(\sum_i C_i\); ideal latency can approach \(\max_i C_i\) plus coordination cost.
7. \(O(q\log n)\), if each entry is updated independently and tree size is roughly \(n\).
8. When change counts are large, near data size, or the current structure is fragmented; one must compare against actual rebuild cost.
9. Because one operation can trigger moving many entries, even though total cost of the operation sequence remains amortized.
10. Each unique email maps to the right id; every id in indices exists in the primary table; keys in indices match corresponding record fields.

## 20. Takeaways

A system using multiple data structures to serve multiple query types must pay the cost of maintaining all affected structures when data changes. The basic model is:

\[
C_{\text{update}}
=
C_D+\sum_{i\in A(u)}C_{I_i}+C_{\text{coord}}.
\]

Accurately identify the affected index set, include deleting old keys and inserting new keys, and sum costs across each structure. Distinguish total work from latency, expected from worst-case and amortized; also account for memory, I/O, write amplification, and transaction costs.

Adding indices can make queries faster, yet also increases write time, memory, and consistency complexity. A good design chooses indices according to actual read/write workloads and has an update workflow ensuring every structure reflects base data per system commitments.
