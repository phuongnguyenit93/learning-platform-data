# Constraint migration: adding data constraints while preserving business safety

## 1. Migrating a constraint is a change in write-creation permissions

A system may already enforce rules in the application layer without corresponding constraints in the database. Adding a unique constraint, foreign key, check constraint, or `NOT NULL` changes the set of states that write paths are allowed to create.

For example, the rule "an approved refund request may succeed only once" might be checked by reading before inserting. Two concurrent requests can still slip past that check. Adding uniqueness on the exact business identifier makes the database reject duplicate states, even when requests arrive via workers or webhooks.

However, legacy data may already contain duplicates, older application versions may still be writing, and constraint creation itself may not be complete. An unplanned migration can cause outages or leave a window where the system appears protected yet remains exploitable.

**Constraint migration is the process of moving an invariant into database enforcement, remediating existing data, and transitioning writers to the new contract in a controlled manner.** In Business Logic Security, goals include preventing duplicate refunds, cross-tenant mismatches, invalid pricing data, and write paths bypassing business conditions.

This article belongs to Database Constraints and focuses on transition mechanics and completion evidence. SQL examples illustrate concepts; DDL syntax, locking, validation, and online execution support must be verified against the actual DBMS and version in use.

## 2. Example: moving a refund invariant into the database

Suppose the `refund` table stores only internal refunds that have executed successfully. History of failed attempts lives elsewhere. Each row must link to an approved refund request and a payment in the same tenant.

Target state to protect:

```text
tenant_id, refund_request_id, payment_id, amount_minor, currency are non-null.

amount_minor > 0.

Each pair (tenant_id, refund_request_id)
    has at most one successful refund.

A refund references only a payment in the same tenant.
```

Illustrative constraints on the appropriate tables:

```sql
CONSTRAINT uq_refund_request
    UNIQUE (tenant_id, refund_request_id)

CONSTRAINT ck_refund_amount_positive
    CHECK (amount_minor > 0)

CONSTRAINT fk_refund_payment_tenant
    FOREIGN KEY (tenant_id, payment_id)
    REFERENCES payment (tenant_id, id)
```

These are target definition fragments, not a complete migration script. Involved columns also need `NOT NULL`, appropriate data types, and value domains. The referenced key on `payment` must satisfy the database's candidate-key requirements for that exact column pair.

Uniqueness on `payment_id` would be wrong if a payment is allowed multiple partial refunds across separate requests. Uniqueness on `refund_request_id` without tenant can also be wrong if request IDs are unique only per tenant.

The foreign key to payment does not prove the amount matches approval, the actor is authorized, or total refunds do not exceed captured funds. Those conditions still require appropriate data modeling, transactions, state machines, and authorization checks.

## 3. Specify the invariant and constraint semantics first

Before choosing DDL, write down explicitly what must be rejected and what must still be allowed.

| Question | Implication for migration |
|---|---|
| Does the identifier represent a request, an attempt, or a successful effect? | Choose the right columns and right table for uniqueness |
| Is an object allowed multiple partial effects? | Avoid falsely blocking valid partial refunds |
| Is data unique per tenant or system-wide? | Design the scope of the key |
| Are `NULL`, empty strings, and indeterminate data allowed? | Combine `NOT NULL`, normalization, and checks per contract |
| Is there soft deletion or historical archiving? | Avoid accidentally allowing re-execution after hiding data |
| Is string comparison case-sensitive or specially normalized? | Determine the actual semantics of uniqueness |
| Is data partitioned or sharded? | Verify the scope over which the constraint protects |
| Do all writers follow the same identifier rules? | Transition plan required before enforcement |

Do not assume unique constraints treat `NULL` identically across all DBMSs. If an identifier column must not be missing, put that requirement into both the schema and backfill rather than guessing about unique behavior.

Similarly, checking `amount_minor > 0` does not replace non-null requirements. In SQL semantics, expressions containing `NULL` may not be rejected by a check the way ordinary invalid values are; add `NOT NULL` as needed.

For monetary effects, deleting or soft-deleting a row should not automatically free the identifier for a new execution. If data is archived elsewhere, maintain evidence or marker data aligned with the anti-duplication lifecycle.

In sharded systems, local uniqueness does not create cross-shard uniqueness. Route every execution of the same intent to an authoritative point or use an appropriate coordination mechanism. Migrating indexes per shard does not close that gap by itself.

## 4. Inventory all write paths and application contracts

A constraint affects APIs, webhooks, workers, batches, imports, operational tools, and any services sharing the table. Updating only the primary controller and turning on the constraint can cause other paths to keep generating rejected writes or run unsafe error handling.

Identify:

- Which writers insert or update the relevant columns, including deletes and archiving.
- Which application versions may still be running, including workers draining older jobs.
- How writers generate business identifiers and handle retries.
- Which transactions hold monetary effects, ledgers, states, and anti-duplication data.
- Which paths handle constraint errors properly and which might swallow errors and commit the rest.
- Whether database privileges allow any writer to disable, skip, or alter schema.

Runtime should normally hold only data privileges within its designed scope, not privileges to drop or disable constraints by default. Bulk load paths with check-skipping mechanisms, if present on the platform, must be governed as high-risk exceptions rather than treated as shortcuts to speed up migrations.

Changes must also be semantically compatible. If an older version generates a new `refund_request_id` on every retry, adding uniqueness on that ID will not prevent duplicate refunds for the original intent. Fix the identifier contract, not just column names.

## 5. Inventory legacy data using read-only queries

The queries below illustrate how to detect data needing classification. They must not be used as final proof that data stays clean after the query timestamp.

### 5.1. Missing identifiers and invalid amounts

```sql
SELECT id, tenant_id, refund_request_id, payment_id, amount_minor, currency
FROM refund
WHERE tenant_id IS NULL
   OR refund_request_id IS NULL
   OR payment_id IS NULL
   OR amount_minor IS NULL
   OR amount_minor <= 0
   OR currency IS NULL;
```

Empty strings, currency formats, or currency units must be checked further per contract. Never assume a non-`NULL` column is automatically semantically valid.

### 5.2. Duplicate business identifiers

```sql
SELECT tenant_id, refund_request_id, COUNT(*) AS row_count
FROM refund
WHERE tenant_id IS NOT NULL
  AND refund_request_id IS NOT NULL
GROUP BY tenant_id, refund_request_id
HAVING COUNT(*) > 1;
```

Each duplicate group must be reconciled against refunds, ledgers, and real-world effects. Two rows could be a technical duplication of one effect or two actual monetary disbursements. Their remediation differs.

### 5.3. Cross-tenant scope mismatches

```sql
SELECT r.id, r.tenant_id, r.payment_id
FROM refund r
LEFT JOIN payment p
  ON p.tenant_id = r.tenant_id
 AND p.id = r.payment_id
WHERE r.tenant_id IS NOT NULL
  AND r.payment_id IS NOT NULL
  AND p.id IS NULL;
```

This query finds refunds lacking a matching payment in the same tenant. A payment ID existing in another tenant does not make the link valid.

Account for archived data, deleted records, and whether lookup sources cover full scope. Never turn an observed missing-data question into an immediate decision to alter tenants or delete refunds.

## 6. Classify and remediate data without erasing business truth

### 6.1. Missing data that can be reliably derived

A missing `refund_request_id` should be backfilled only when there is a trusted link to the original request, such as a receipt, orchestration record, or clear audit trail. The new value must preserve the exact one-intent, one-execution relationship.

Never generate a random UUID for each missing row and claim uniqueness now protects refunds. Doing so may let data pass technical checks while hiding that multiple rows belong to the same original request.

Never infer tenant from the user running the migration or infer amount from current price tables. Historical values must be reconciled against authoritative data from the original effect.

### 6.2. Duplicate records do not mean money wasn't lost

If two rows are purely technical duplicates of the same effect, references may need merging under a defined procedure while preserving audit trails and checking dependent data.

If a refund was genuinely paid out twice, deleting a row or marking it failed does not recover the money. Handle financial discrepancies through authorized, audited adjustment or compensation workflows. Never rewrite history just so a unique index can be built.

### 6.3. Unresolvable data

It may be necessary to isolate a subset of objects from new executions, open reconciliation cases, or restrict affected write paths per policy. Simply moving data to another table does not resolve the invariant if the original effect still exists and can be re-executed.

A migration should not re-run refund business logic to "regenerate missing data". Backfilling repairs data from evidence; it does not execute new financial effects.

## 7. Close the gap between data scan and constraint activation

An unsafe deployment timeline:

```text
T1: Scan finds no duplicate refunds.
T2: Two old writers execute the same request concurrently.
T3: New duplicate data appears.
T4: Creating unique constraint fails or protection cannot yet be enabled.
```

A clean scan describes only what was observed at a point in time. Before final cleanup and switching to the target schema, a mechanism is needed to stop writers from creating further rule-violating state.

### 7.1. Controlled write pause

One option is restricting writes for that specific operation, draining or resolving in-flight work, inventorying and remediating data, creating the constraint, and then reopening compatible writers.

Do not merely disable a UI button; APIs, workers, webhooks, and operational tools must all be covered by coordination. Accepted but unprocessed orders or refunds must have a clear resumption path without being lost during the pause.

### 7.2. Use database online enforcement or validation features

Some platforms separate enforcing rules on new writes from validating existing data, or build unique structures concurrently while writes continue. Capabilities and limits vary by constraint type and DBMS.

Verify when new data becomes constrained, when legacy data gets validated, what locks are taken, and what state failures leave behind. Never assume mechanisms for checks or foreign keys behave identically for unique constraints.

### 7.3. Use a temporary coordination record when design permits

A guard table with uniqueness on the business identifier can force every writer to register the intent before creating the effect. Registration and effect must share a transaction or use a suitable durable protocol.

A guard protects only once it covers both historical identifiers and all relevant writers. Creating an empty guard while old writers still write outside it can miss legacy data or in-flight transactions.

A simpler way to initialize a guard is pausing the write scope, resolving in-flight work, seeding coordination rows from existing effects, and allowing only writers following the new protocol to run. If fully online initialization is required, design a dedicated correctness handoff proof; never treat a parallel backfill as proof that races are closed.

Checking "no refund exists" in the application cannot replace these atomic mechanisms.

## 8. Phased rollout: expand, migrate writers, validate, contract

A general plan:

```mermaid
flowchart TD
    A[Specify invariant and writers] --> B[Compatible schema expansion]
    B --> C[Deploy writers on new contract]
    C --> D[Establish transition-phase guard]
    D --> E[Backfill and remediate legacy data]
    E --> F[Create or complete constraint validation]
    F --> G[Verify enforcement and monitor]
    G --> H[Contract old paths when safe]
```

Detailed ordering can vary by constraint type and guard mechanism. For example, some databases can enable checking new writes earlier, while a guard requires its own initialization protocol. What must never be skipped is transition-window protection and evidence that the target constraint actually enforces rules.

### 8.1. Expand schema

You may need to add identifier columns or candidate keys before creating foreign keys. If new columns start nullable for compatibility, mark clearly that the state is not yet the final invariant.

Defaults do not automatically establish valid business links. An arbitrary default for `tenant_id` or `refund_request_id` can make data non-null yet semantically wrong.

### 8.2. Migrate writers

New writers must populate the right columns, preserve stable identifiers across retries, and handle constraint errors properly. Know which older instances, jobs, or versions can still run, including retries of work accepted prior to rollout.

In multi-version rollouts, maintain compatibility or restrict incompatible writers according to plan. "Deployed the new version" does not prove all write paths have switched.

### 8.3. Validate before contracting

Remove old columns, guards, or compatibility paths only when old writers are no longer permitted to run and the target constraint protects the intended scope. A guard might still need to stay longer if it serves as the anti-duplication marker after data archiving.

Never remove a temporary guard before an effective replacement is active; also evaluate load and lock ordering if multiple mechanisms run concurrently during transition.

## 9. Batched backfill and concurrency preservation

Large backfills in a single transaction can hold locks too long, generate heavy log volume, and spike replication lag. Batching over stable ranges with checkpoints and rate limits helps control operational impact.

When a row is updated by another writer during backfill, do not overwrite blindly. Conditional predicates like "column still unset", version checks, or suitable locking may be required, followed by re-reading on conflict.

```text
Read a batch of candidates and trusted mapping sources.

For each row:
    verify the link is still valid;
    conditionally update by state or version;
    record required backfill audit trail;
    on conflict, classify for re-read or separate handling.

Commit batch and checkpoint progress under the chosen recovery protocol.
```

This is pseudocode. Never use a backfill to bypass tenant authorization or alter finalized amounts using newer pricing data.

A single primary-key cursor pass can miss updated legacy objects or late-arriving data. A completion verification sweep with an appropriate lookback strategy is needed. Progress saying "scanned up to the last ID" does not mean every row satisfies the invariant.

Backfills must be idempotent—re-runnable without minting new IDs, triggering new monetary effects, or altering already-resolved outcomes. Rows lacking clear evidence belong on an exception list rather than receiving dummy values to reduce error counts.

## 10. Creating constraints and controlling DDL state

DDL can acquire locks, scan large datasets, or consume index-build resources. Even online mechanisms can have wait or lock phases at certain points. Never assume "online" means zero operational impact.

Plan lock wait timeouts, monitor long transactions, storage, replication lag, and resumption if interrupted. Never kick off multiple parallel rebuilds simply because the first has not returned yet.

If the DDL client times out or disconnects, inspect the actual database state before deciding the next step. Seeing a constraint or index name appear does not prove it is complete, valid, and enforcing on data.

Do not assume DDL and data updates always roll back together in one transaction across every platform. Plans must accommodate partially completed phases and resume from authoritative state.

For foreign keys, prepare properly structured target keys first; for unique constraints, verify column scope, expressions, filter predicates if any, and comparison semantics; for `NOT NULL`, obtain evidence that legacy data already complies alongside protection for new writes.

A non-unique index does not replace a unique constraint. A structure covering only a subset of states does not protect states outside it. A declared constraint without verified legacy data validation is not equivalent to a fully verified final state.

## 11. Handling constraint errors in the application

After migration, the database may reject a race where previously both requests succeeded. That is the desired protective behavior, yet the application must handle it properly.

Example of two requests executing the same refund request:

1. One transaction writes the refund, ledger, balance, and idempotency result, then commits.
2. The other request hits a uniqueness conflict or detects the operation already exists.
3. It must not proceed to credit the wallet or swap request IDs just to make the insert succeed.
4. After terminating the transaction per DBMS rules, it may look up and return the old outcome if the intent matches and the caller is authorized; if the content differs, return a conflict per contract.

Not every unique error is a valid retry. Verify target object, fingerprint, or related intent data. Same key with a different amount must never receive a success response implying the new content was executed.

Check and foreign key errors must be mapped appropriately without leaking schema details or cross-tenant data to callers. Internally, retain enough detail to distinguish bad requests, writer bugs, and missing legacy data.

If constraints are checked at commit time under system configuration, the application must never report success before commit is confirmed. Any external side effects still need an outbox, idempotency, or equivalent mechanism; an internal constraint cannot roll back an external call.

## 12. Application rollback differs from dropping constraints

If an application release fails after rollout, rolling back to an older version might no longer be compatible with the enforced schema. Determine upfront which versions still write valid invariants and which rollback paths are supported.

Dropping unique or `NOT NULL` to make errors stop immediately can reopen duplicate refunds or tenantless data. Before altering a protective layer, evaluate which invariants lose enforcement and which mechanisms continue guarding the write scope.

One option can be rolling forward a writer fix while keeping schema protection and throttling the buggy write path during remediation. If a schema phase must be undone, ensure a matching compatibility and transitional protection plan exists.

Restoring backups or deleting rows does not undo money already transferred or events already emitted. Data corrected during migration requires audit trails, reconcilability, and separate processes for handling real-world impacts.

Never treat a "down migration" script as sufficient proof of business recoverability. Once a new invariant prevents duplicate effects, removing it is a system safety change that must be evaluated under the very rule it protects.

## 13. Evidence to conclude a migration is complete

Combine data, schema, and writer checks rather than relying on a single "script succeeded" message:

| Evidence category | What must be verified |
|---|---|
| Specification | Constraint reflects the exact business identity and scope |
| Historical data | Data checked via completed validation mechanism; exceptions remediated or managed without breaking the invariant |
| Schema state | Constraint/index has exact definition, is complete, and is active per platform |
| Writers | APIs, workers, batches, and allowed running versions comply with the contract |
| Error behavior | Violations are rejected without committing partial side effects |
| Transition | No unprotected write gap remains between temporary and target layers |
| Recovery | Retries, restarts, and rollback paths preserve identifiers and rules |
| Monitoring | Observability tracks constraint errors, contention, missing data, and business discrepancies |

A single scan showing zero violations is useful evidence, but does not replace active enforcement if writers can create violations right afterward. Conversely, a constraint on new writes not yet validated on legacy data does not prove all history is clean.

After cutover, tracking errors by constraint or cause group helps uncover old writers and abnormal flows. Never use high-cardinality request IDs as metric labels; detailed logs require access controls and avoidance of sensitive data.

## 14. Migration test matrix and abuse scenarios

The scenarios below guide testing in representative environments and datasets. Check business effects, not just DDL return codes.

| Scenario | Outcome to verify |
|---|---|
| Existing valid data | Migration reaches full enforcement without altering data meaning |
| Two refunds for the same approved request | Neither deleted nor given new IDs to mask effects; properly classified and handled |
| Identifier column still has `NULL` | Do not claim unique substituted for non-null requirements |
| String IDs differing in normalization yet identical per contract | Uniqueness semantics match the chosen rule |
| Same request code in two independent tenants | Not falsely blocked when identity is unique only per tenant |
| Refund referencing another tenant's payment | Scope constraint and write paths reject the bad link |
| One payment with two valid partial refund requests | Not falsely blocked by over-broad uniqueness |
| Two concurrent requests creating the same effect during transition | No protection gap lets both commit |
| Older writer version running alongside or restarting | Compatible or restricted per plan; never silently bypasses invariant |
| Backfill contending with business updates | Does not overwrite newer data or assign wrong links |
| Backfill stopped and resumed | Creates no new identifiers or effects for the same data |
| DDL timeout or rollout process halts | Next step relies on real schema state, never blind re-creation |
| Incomplete or failed index creation | Protection is not marked active merely because an index name exists |
| Request hitting unique error after earlier uncommitted updates | No partial ledger, balance, or state changes committed |
| Old data soft-deleted or archived after migration | Cannot re-execute the same monetary request merely because row left display set |
| Rolling back to a compatible app version post-rollout | Schema still enforces invariant and writer handles errors properly |
| Writing via import or operational tools | Does not disable constraints or create unapproved exceptions |

In the refund example, reconcile final counts of executions per original request, total refunds, ledgers, and wallet movements. A successfully created unique constraint is insufficient if data was "cleaned" by erasing traces of an extra refund.

## 15. Self-check questions

1. Why can scanning for clean data before creating a unique constraint still suffer from race conditions?
2. Why does generating a new UUID for each ID-less row fail to fix the business invariant?
3. When is tenant-scoped uniqueness needed, and when is a local constraint insufficient for sharded data?
4. Why must a positive-amount check still be combined with non-null requirements?
5. Does a foreign key on payment ID automatically protect the tenant relationship?
6. If DDL times out, what must be checked before re-running?
7. Why does rolling back an application version not mean the new constraint should be dropped?

A safe migration puts the exact rule into the right enforcement scope, keeps historical data truthful, and protects writes throughout transition. Only when data, writers, and schema state are jointly verified does the new constraint become an effective business defense rather than merely a definition sitting in the database.
