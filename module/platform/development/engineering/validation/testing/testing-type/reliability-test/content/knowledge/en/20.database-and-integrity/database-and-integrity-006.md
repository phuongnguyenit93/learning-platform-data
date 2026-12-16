# Reconciling Counts, Checksums, and Business Invariants

After replication, failover, or restore, two systems can both report healthy while their data still mismatches. A table might be missing records, a partition might not have applied all logs, an event might have been processed twice, or a transaction might exist yet break a business balance. To verify integrity, three complementary perspectives must be combined: **counts** reveal whether data scope differs; **checksums** detect differing content; **business invariants** confirm whether the data still obeys product rules.

This lesson belongs to the **Database and Integrity** chapter within the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing through SLI/SLO, long-running soak tests, fault injection, failover, and post-incident recoverability; learners must design scenarios that measure dependency failures, overload, data consistency, and recovery evidence against RTO/RPO. This content guides scoping reconciliation, selecting a consistent snapshot, comparing counts and checksums by partition, checking business invariants, classifying discrepancies, and preserving post-recovery evidence.

After this lesson, learners will be able to:

- Explain the roles and limitations of count reconciliation, checksums, and business invariants.
- Select the same recovery point or consistent snapshot when comparing two data sources.
- Reconcile totals, grouped counts, identifiers, and record contents.
- Canonicalize data before computing checksums to avoid false mismatches.
- Design business invariants for money, inventory, orders, events, and data relationships.
- Build fault injection, SLI/SLO metrics, and recovery evidence aligned with RTO/RPO.

## 1. Three Complementary Verification Layers

No single check is sufficient to prove data has recovered properly.

| Verification Layer | Core Question | Can Detect | Cannot Prove Alone |
| --- | --- | --- | --- |
| Count | Do both sides have the same number of records in the same scope? | Missing, extra, or count discrepancies | Whether records share the same IDs and contents |
| Checksum | Are the canonicalized contents identical? | Differences in values, records, or data groups | Whether data obeys business rules |
| Business Invariant | Does the data satisfy domain rules? | Incorrect balances, negative inventory, invalid states, broken relationships | Whether every record matches the source identically |

For example, two tables may both contain 10,000 rows while one order is missing and another is duplicated. The total count remains equal. If an overall checksum is computed from an aggregation excluding IDs or lacking deterministic ordering, differences can also be masked. Conversely, an invariant like “each payment intent has at most one successful capture transaction” can catch business bugs missed by total counts.

Conversely, differing table-wide checksums only signal a discrepancy exists; they do not show which record is wrong or how to fix it. A reliable process moves from scope verification, counts, IDs, and checksums to invariants and authoritative sources.

## 2. Locking Scope and Consistency Point Before Comparing

Reconciliation is meaningful only when both sides are compared over the same logical scope. If the source keeps accepting writes while the target is being read, results can differ simply because the data was captured at different times.

Before running, define:

- **Source and target:** database, schema, table, partition, tenant, or stream to reconcile.
- **Recovery point:** snapshot ID, log sequence number (LSN), transaction position, or corresponding watermark.
- **Time range:** business interval to inspect, accounting for clock skew and late-arriving events.
- **Write state:** whether data is frozen, write-blocked, or read from a consistent snapshot.
- **Filter scope:** WHERE predicates, excluded statuses, and soft-delete rules.
- **Schema/version:** schema version, data types, collation, and normalization rules on both sides.
- **Authoritative source:** which system decides the correct value when conflicts are found.

### Consistent Snapshots

Prefer snapshots with consistent semantics on both source and target. For databases supporting snapshot isolation or consistent snapshots, record the transaction/snapshot identifier. For log-based systems, record the LSN, offset, or sequence number. If neither system can pause writes, define a shared watermark and rules for handling changes occurring after the watermark.

Do not filter by timestamp alone when clocks across nodes may drift or events are recorded asynchronously. Timestamps can help bound a window, but combine them with transaction IDs, sequence numbers, or commit positions to establish reliable ordering.

### Reconciling by Partition or Group

For large datasets, divide scope into partitions, tenants, business dates, or key ranges. This approach helps:

- Reduce the cost of computing full-table checksums.
- Isolate the exact region with discrepancies.
- Run reconciliation in bounded parallel batches.
- Resume from a failed partition without restarting the entire job.
- Track progress and store per-part evidence.

Each partition needs a stable identifier, explicit key range, and its own watermark if data is updated independently.

## 3. Reconciling Record Counts

Counts serve as a quick screen to detect scale discrepancies. Start with total records within the same snapshot and filter predicates:

    SELECT COUNT(*) AS row_count
    FROM orders
    WHERE created_at >= :window_start
      AND created_at < :window_end;

Run the equivalent query on source and target, saving the query text, parameters, snapshot, and results. Do not compare two counts taken at different points in time if data is still mutating.

### Counting by Group

If total counts differ—or even if totals match while discrepancies are still suspected—group by meaningful attributes:

    SELECT status, COUNT(*) AS row_count
    FROM orders
    WHERE created_at >= :window_start
      AND created_at < :window_end
    GROUP BY status
    ORDER BY status;

You can group by tenant, business date, transaction type, partition, currency, or status. Grouping reveals whether discrepancies cluster in a specific data slice or span widely.

### Comparing Identifiers

Equal counts do not guarantee identical ID sets. Use anti-joins or set comparisons to find:

- IDs present only on the source.
- IDs present only on the target.
- IDs appearing more than once.
- IDs present in both places but with differing versions.

Illustrative SQL example:

    SELECT s.order_id
    FROM source_orders s
    LEFT JOIN target_orders t ON t.order_id = s.order_id
    WHERE t.order_id IS NULL;

The query above finds orders present in source but missing from target. Run the reverse direction to find records present only in target. Adjust table names and syntax to the database engine.

### Checking Duplicates and NULLs

A total count misses duplicate keys if another record is missing. Check unique keys:

    SELECT order_id, COUNT(*) AS occurrences
    FROM orders
    GROUP BY order_id
    HAVING COUNT(*) > 1;

Also check mandatory non-NULL fields, missing foreign keys, and groups whose totals match while distributions differ.

### Precautions When Using Counts

- Use identical filter predicates and identical definitions of valid records.
- Distinguish soft-deleted, archived, and expired records.
- Clarify whether counts are per row or per business entity.
- Account for late-arriving data and uncommitted transactions.
- Never treat matching counts as sufficient proof of integrity.

## 4. Computing Comparable Checksums

A checksum summarizes data content into a single value for comparison. When inputs differ, checksums differ with very high probability given an appropriate hash function. However, checksums are trustworthy only when both sides use the same scope, ordering, and data representation.

### Canonicalizing Data Before Hashing

Two records with identical business meaning can have different representations:

- JSON with different property ordering.
- Decimals stored or rendered with different trailing decimal places.
- Timestamps with different timezones or sub-second precision.
- NULL, empty strings, and absent fields confused with one another.
- Unicode strings in different equivalent normalization forms.
- Strings differing in collation or case-sensitivity rules.

Therefore, define a canonical representation before hashing:

1. Select business columns to protect and fix column order.
2. Normalize data types, character encoding, and Unicode form.
3. Normalize decimals to business precision/scale.
4. Normalize timestamps to UTC and uniform precision.
5. Distinguish NULL, empty string, and default values.
6. Escape delimiters or use length-prefixed encoding to avoid ambiguity when concatenating values.
7. Sort records by a stable key before computing group checksums.

Do not concatenate strings arbitrarily without safe delimiters or field lengths. For example, pairs ("ab", "c") and ("a", "bc") produce the same string "abc" if field boundaries are not encoded.

### Per-Record Checksums

A row checksum can be computed from the primary key, version, and canonicalized business fields:

    canonical_row =
        encode(order_id, version, status, amount, currency, updated_at)

    row_hash = SHA256(canonical_row)

Including the primary key in the hash input detects cases where identical content belongs to different entities. Including version detects records not updated to the expected revision.

SHA-256 is a common choice for cryptographic hash checksums. Algorithm choice must be agreed upon across parties and documented in reports. Hashing does not replace data encryption, digital signatures, or access control.

### Partition Checksums

For large tables, compute row hashes for each record and aggregate by partition:

    partition_hash = SHA256(
        concat_in_stable_key_order(row_hashes)
    )

Both sides must use the same key set, ordering, and algorithm. If a partition checksum differs, subdivide the partition into smaller ranges to pinpoint discrepancies. Avoid hashing an entire table in a single heavy query if doing so impacts production workloads.

### Merkle Trees

For very large datasets or incremental synchronization, a Merkle tree can be used:

1. Compute hashes for each canonicalized record.
2. Combine hashes in deterministic order to form parent node hashes.
3. Continue upward until a root hash is obtained.
4. Compare root hashes between both sides.
5. If roots differ, traverse differing branches downward to locate mismatched data regions.

Merkle trees isolate discrepancies without transferring entire datasets between systems. Agree on grouping strategy, key order, hash algorithm, and empty-partition handling.

### Limitations of Checksums

- Equal hashes only prove canonicalized data matches with very high probability within the selected algorithm and input scope.
- If an important column is omitted, checksums miss differences in that column.
- If both sides share the same flawed normalization rule, checksums can still match.
- Checksums do not prove business rules are correct.
- Aggregate hashes can mask where discrepancies sit; row hashes or partition hashes are needed to investigate.
- Computing checksums over mutating data yields incomparable results.

## 5. Business Invariants Confirming Correctness

A business invariant is a condition that must always hold for valid domain state. This verification layer is crucial because source and target data might match identically while both contain corruption introduced before recovery.

### Money and Ledgers

- Total debits and credits must balance per accounting rules.
- Balances must match the sum of posted journal entries.
- A payment intent must have at most the contract-allowed number of successful captures.
- Refunds must not exceed refundable amounts.
- Currency and precision must be handled consistently.

Example:

    SELECT account_id,
           SUM(credit_amount) - SUM(debit_amount) AS calculated_balance
    FROM ledger_entries
    GROUP BY account_id;

Compare recalculated balances against balance snapshots or maintained balance tables. Clearly define how pending transactions, reversals, and adjustment entries are handled.

### Orders and Inventory

- Reserved, sold, and available quantities must reconcile with stock on hand.
- An order line must not deduct inventory twice for the same operation.
- Cancelled orders must have corresponding reservation releases.
- Every state transition must obey the order state machine.

### Relationships and References

- Every mandatory foreign key must point to an existing record.
- Child records must not remain orphaned after parent deletion per cascade or archive rules.
- Every event must link to a valid aggregate or operation.
- Unique business keys must not duplicate within a tenant scope.

### Events and Asynchronous Workflows

- Events confirmed as applied must have corresponding consumer state.
- The same event ID must not create multiple side effects.
- Aggregate sequences must not skip values outside permitted rules.
- Workflow state must align with completed steps and compensating actions.
- No critical operation may stay in an unknown state past deadline without an owner.

### Choosing Appropriate Invariants

Each invariant should specify:

- Scope of application: table, tenant, transaction type, or aggregate.
- Validity conditions and allowed exceptions.
- Data sources used in calculation.
- Time window or recovery point.
- Acceptance threshold if the invariant is statistical rather than absolute.
- Action on violation: alert, quarantine, reconcile, or controlled repair.

Do not turn an assumption into an absolute invariant if the domain permits intermediate states. For instance, negative inventory might be permitted under a backorder model; apply accurate domain rules rather than enforcing a flawed check.

## 6. End-to-End Reconciliation Workflow

A workflow can be broken into these steps:

1. **Lock scope:** define source, target, tables, partitions, tenants, time range, and recovery point.
2. **Select snapshot:** ensure both sides can be compared at the same logical point.
3. **Verify schema:** confirm data types, collation, precision, nullability, and schema versions are compatible.
4. **Compare counts:** total and grouped counts to spot suspect regions.
5. **Compare IDs:** identify missing, extra, and duplicate identifiers.
6. **Compute checksums:** row hashes or partition hashes over canonical data.
7. **Check invariants:** run business rules on both source and target.
8. **Classify discrepancies:** missing, extra, duplicate, content mismatch, invariant violation, or indeterminate.
9. **Determine authoritative source:** use transaction logs, versions, ownership, and domain rules to decide truth.
10. **Repair or replay:** execute in small scopes with idempotency and an audit trail.
11. **Re-run reconciliation:** verify counts, checksums, and invariants post-repair.
12. **Preserve evidence:** queries, snapshots, algorithms, results, exceptions, and timestamps.

### Result Matrix

| Count | Checksum | Invariant | Initial Interpretation |
| --- | --- | --- | --- |
| Match | Match | Pass | Good evidence within tested scope; still verify snapshots and schemas are sound |
| Match | Differ | Pass or not run | Differing IDs may cancel in count or content differs; isolate with IDs and row hashes |
| Differ | Differ | Violated | Clear discrepancy; classify missing/extra and inspect business logic |
| Match | Match | Violated | Both sides may hold bad data or invariant is misdefined |
| Differ | Match on some partitions | Pass on some groups | Discrepancy may be isolated by partition or filter scope |
| Indeterminate | Indeterminate | Indeterminate | Insufficient snapshots or telemetry; cannot conclude |

A PASS verdict holds only within the defined data, columns, snapshots, and invariants. Reports must explicitly state what was left unchecked.

## 7. Classifying and Handling Discrepancies

Do not immediately modify data when checksums differ. First classify the cause and determine the authoritative source.

| Discrepancy Type | Symptom | Investigation Direction |
| --- | --- | --- |
| Missing record | ID exists on source but not target | Check recovery point, replication lag, logs, and filters |
| Extra record | ID exists on target but not source | Check post-cutover writes, duplicates, or out-of-scope data |
| Duplicate | One key appears multiple times | Check unique constraints, retries, replays, and idempotency |
| Content mismatch | Same ID but differing row hashes | Compare column-by-column, version, and transaction history |
| Schema/normalization mismatch | Hashes differ while data may be equivalent | Check decimals, timestamps, collation, encoding, and NULLs |
| Invariant violation | Counts/hashes may match while domain rules fail | Inspect transactions, events, and business rules |
| Unknown | Insufficient evidence to determine state | Keep pending and query authoritative sources |

### Data Repair Principles

- Do not pick the “newest” record by timestamp alone if clocks or write order are unreliable.
- Do not overwrite target with source before confirming source is authoritative.
- Do not replay entire logs without knowing the starting watermark and deduplication capability.
- Use transactions, small batches, and checkpoints so repairs can resume or roll back.
- Every repair action requires an audit trail, before/after counts, and operator/process approval.
- After repair, re-run the exact same counts, checksums, and invariants; never verify only that an UPDATE statement succeeded.

For business operations with side effects, replay requires stable operation IDs, event IDs, or idempotency keys. If the original state is unknown, look it up before replaying.

## 8. Fault Injection Testing for Data Integrity

Fault injection must produce scenarios where data can go missing, duplicate, or diverge across components. Each test needs a known dataset, stable identifiers, an initial snapshot, and invariants to preserve.

### Testing Procedure

1. Create a representative dataset containing normal records, boundary cases, duplicate attempts, and diverse business states.
2. Capture baseline: counts, row/partition checksums, invariant results, LSN/offset, and snapshot ID.
3. Generate writes, updates, deletes, events, and long-running transactions.
4. Inject a fault at a defined boundary: break replication, kill consumers, drop ACKs, fail over, or restore to an older recovery point.
5. Capture source and target data at the defined milestone.
6. Run counts, ID comparisons, checksums, and invariants.
7. Classify discrepancies, determine the authoritative source, and scope repairs.
8. Replay or compensate in bounded batches with deduplication safeguards.
9. Re-run all reconciliation checks across the affected scope.
10. Save timelines, results, exceptions, and RTO/RPO evidence.

### Fault Injection Matrix

| Scenario | Potential Discrepancy | What to Verify |
| --- | --- | --- |
| Lagging replica at snapshot | Target misses recent records | Watermark indicates unapplied portion; counts/IDs pinpoint missing scope |
| Tail replication log lost | Transactions committed on source absent on target | Recovery point and log position define data-loss boundary |
| Same batch replayed twice | Duplicate records or side effects | Unique keys/idempotency prevent duplicate application |
| Consumer commits but ACK lost | Event redelivery | Inbox/event ID prevents duplicate effects |
| Older snapshot restored | Post-snapshot records or updates missing | Counts, checksums, and transaction logs identify scope to recover |
| Concurrent writes in two regions | Same ID has conflicting versions or content | Fencing, epoch, and authoritative source rules arbitrate |
| Schema difference across sides | Checksums differ due to representation or columns | Schema version and canonicalization verified |
| Timestamp skew | Time-filtered window misses or over-includes records | Use sequence/LSN/offset and verify clock sources |
| Accidental deletion or archive | Count drops and relationships break | Soft delete, retention, and foreign key invariants verified |
| Overload during reconciliation | Heavy queries impact production workload | Concurrency limits, batching, and resource budgets enforced |
| Late-arriving data | Counts shift after initial reconciliation | Watermarks and reconciliation windows handle late arrivals |
| Differing checksum algorithms/canonicalization | False mismatches on equivalent data | Algorithm version, encoding, and normalization unified |

A test run is invalid if fault injection failed to create the intended condition or snapshots are ineligible for comparison. Never mark PASS when source and target were captured at incompatible points.

## 9. SLI/SLO for Reconciliation and Integrity

Reconciliation is not just a one-off post-incident task. Track metrics to know whether data is converging and discrepancies are resolved on time.

| SLI | How to Measure | Meaning |
| --- | --- | --- |
| Count mismatch rate | Partitions with differing counts / total checked partitions | Measures scope of count divergence |
| Checksum mismatch rate | Partitions/row groups with differing hashes / total compared groups | Measures scope of content divergence |
| Invariant violation count | Violations per domain rule | Measures business correctness |
| Reconciliation coverage | Reconciled partitions or records / target scope | Measures completeness |
| Reconciliation duration | Time from start to final verdict | Measures verification speed |
| Unresolved mismatch backlog | Indeterminate discrepancies by age | Measures remaining risk |
| Repair/replay success rate | Repair/replay batches verified successful | Measures recovery effectiveness |
| Replication/replay lag | Difference in LSN, offset, or watermark | Measures convergence delay |
| Duplicate effect rate | Detected duplicate side effects | Measures deduplication effectiveness |

SLOs must state data scope, snapshot policy, measurement window, invariant categories, and acceptable exceptions. For example, all critical partitions must be reconciled within a defined deadline; mandatory financial invariants must have zero violations; all critical mismatches must have a verdict or owner within an age threshold. Concrete thresholds must derive from business needs and system capacity.

### Acceptance Criteria

- Source and target are compared at compatible snapshots/recovery points.
- Counts and group breakdowns fall within expected bounds.
- Missing, extra, and duplicate IDs are explained or resolved.
- Checksums use identical schemas, canonicalization, and algorithms.
- Critical invariants pass on post-recovery data.
- No critical mismatches remain unowned.
- Repairs/replays maintain audit trails and are safely re-runnable.
- Reconciliation does not overload systems into violating serving SLOs.

## 10. Verifying RTO, RPO, and Recovery Evidence

RTO measures the time to restore the service to an acceptable operating level. RPO defines allowable data loss under recovery targets. Counts, checksums, and invariants substantiate data state post-recovery rather than relying solely on the database having started.

### Verifying RPO

1. Record the chosen recovery point: snapshot ID, LSN, offset, or watermark.
2. Identify the last transaction/event durably confirmed before the incident.
3. Compare committed data scope against post-restore/failover data.
4. Use IDs and sequences to find missing, extra, or duplicate records.
5. Use checksums to verify record and partition contents.
6. Run business invariants to verify final state conforms to domain rules.
7. Report data outside RPO, replayed data, and indeterminate portions.

Timestamps alone can be inadequate if the incident involves clock issues. Prefer transaction IDs, LSNs, event IDs, sequence numbers, and commit positions.

### Verifying RTO

Do not end RTO at the moment an endpoint or database passes a health check. Agree whether the service is considered recovered only when:

- Critical business flows can be accepted and completed.
- Replication/replay lag is within limits.
- Critical counts, checksums, and invariants have been verified.
- Severe mismatches are repaired or under an accepted remediation workflow.
- Core flow SLIs/SLOs return to target.

For large systems, record two milestones: service recovery time and data reconciliation completion time. Splitting them shows when the service resumed serving and when data was fully verified.

### Evidence Record

| Evidence | Contents to Store |
| --- | --- |
| Scope | Database, schema, table, partition, tenant, and filters |
| Snapshot/recovery point | Snapshot ID, LSN, offset, watermark, and timestamp |
| Schema/canonicalization | Schema version, data types, encoding, normalization, and hash algorithm |
| Count results | Totals, grouped counts, missing/extra/duplicate lists |
| Checksum results | Row/partition hashes, root hashes, and mismatching groups |
| Invariant results | Rules, scope, outcomes, and exceptions |
| Repair/replay | Batch IDs, record counts, actions, owner/process |
| Timeline | Detection, failover/restore, service recovery, and reconciliation completion |
| SLI/SLO | Coverage, mismatch rates, unresolved backlog, and duration |
| RTO/RPO | Actual recovery point, recovery time, and confirmed missing data |

Evidence must let another engineer re-run queries or understand how conclusions were reached. Save queries, parameters, script versions, snapshots, and collection timestamps. Do not place secrets or personal data in reports; use masked IDs or synthetic test data where appropriate.

## 11. Common Mistakes

- **Comparing total counts only:** missing and duplicate records can cancel out in totals. Compare IDs and duplicates.
- **Hashing unordered data:** results change with scan order. Sort by a stable key.
- **Skipping canonicalization:** differing decimal, timestamp, or NULL formats produce false mismatches. Normalize before hashing.
- **Hashing only selected columns:** discrepancies in omitted columns go undetected. Select protected fields by domain.
- **Assuming matching checksums mean valid data:** both sides can share business corruption. Run independent invariants.
- **Comparing snapshots from different timestamps:** new writes skew counts/hashes even when replication works. Lock a consistent watermark or snapshot.
- **Using timestamps as the sole ordering key:** clock skew and late arrivals distort windows. Use LSNs, offsets, or sequences.
- **Repairing data by picking the latest timestamp:** may choose a non-authoritative source. Rely on commit logs and ownership.
- **Replaying without checkpoints:** can double-apply or skip records. Track watermarks and enforce idempotency.
- **Reconciling an entire table at once:** heavy queries can overload systems. Partition and limit concurrency.
- **Not re-running checks after repairs:** an UPDATE succeeding does not prove data is clean. Re-run counts, checksums, and invariants.
- **Ignoring unresolved mismatches:** risk lingers after closing an incident. Maintain a backlog with owners and deadlines.

## 12. Practice Exercise

A retail system fails over from Region A to Region B after a network incident. After reopening traffic, total order counts in both regions match, yet the current month's partition checksum differs. Inventory reports in Region B show negative available quantities for several SKUs; the broker also shows several redelivered events.

Design a reconciliation plan and answer:

1. Which snapshots, recovery points, and watermarks must be locked before re-comparing the two regions?
2. Why does an equal total count not prove the two order sets are identical?
3. How do you find missing IDs, extra IDs, and duplicate records in each partition?
4. Which fields belong in the canonical row checksum? How should decimals, timestamps, and NULLs be normalized?
5. Which invariants pinpoint the cause of negative inventory and detect events applied twice?
6. How do you distinguish schema/canonicalization discrepancies from real data divergence?
7. Before replaying events or adjusting inventory, which authoritative sources and evidence must be established?
8. Which milestones and metrics must be recorded to prove RTO/RPO and SLI/SLO compliance?

A sound plan combines grouped counts, ID comparisons, canonicalized checksums, and business invariants. All repairs or replays require checkpoints, idempotency, and audit trails; afterward, re-run reconciliation across the exact same scope.

## Conclusion

Reconciling counts, checksums, and business invariants provides three complementary layers of evidence. Counts expose scale discrepancies; checksums detect content divergence when data is canonicalized and compared on matching snapshots; invariants confirm state obeys domain rules. Workflows must lock recovery points, shard by partition, identify missing/duplicate IDs, classify mismatches, repair or replay under strict controls, and re-run all checks. Combined with SLIs/SLOs, timelines, and RTO/RPO evidence, the team can prove post-failover or post-restore data converged within committed bounds.
