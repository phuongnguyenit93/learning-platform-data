# Checking Data Compatibility Before Running an Old Version

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, application rollback is typically understood as moving a workload from a new version back to a previously running artifact. However, re-running an old binary is only safe when current data remains within the bounds that the old version can read, write, and interpret correctly. A deployment may roll back cleanly at the Kubernetes level while the old application still fails because the schema changed, new data contains values the old code does not understand, or a migration altered business semantics.

Pre-rollback data compatibility verification is the process of confirming that the target version can operate against the current data state and changes made while the new version served traffic. This includes schemas, data values, constraints, message formats, caches, sessions, events, and side effects already triggered in external systems.

This lesson explains how to define data contracts between versions, inspect data written by the new version, test the old artifact against a production-like snapshot, evaluate migration reversibility, and decide when code rollback is safe versus when roll-forward is needed. The focus is on verifying before shifting traffic, rather than assuming an old image is always compatible with the current database.

After this lesson, learners can:

- Explain why rolling back code does not equate to rolling back schemas or data.
- Distinguish backward compatibility, forward compatibility, and semantic compatibility.
- Build a compatibility matrix across application versions, schemas, and written data.
- Identify changes that can prevent an old version from reading or writing data.
- Test an old artifact against a snapshot reflecting the current production schema and data.
- Evaluate migrations, events, queues, caches, and side effects before rolling back.
- Choose rollback, roll-forward, compatibility fixes, or data recovery based on evidence.

## 1. Why Check Data Before Rolling Back?

A new application version can alter the database in many ways. It may add columns, write new status values, change storage units, encrypt data with a new key, emit messages under a new schema, or produce side effects in payment systems. When the old version starts up again, it may not understand those changes.

For example, version V1 only knows order statuses `PENDING`, `PAID`, and `CANCELLED`. V2 adds `REFUND_PENDING` and `REFUNDED`. Once V2 has written these new statuses, V1 may fail during deserialization, return wrong results, or execute an unsafe default branch. Switching the image back to V1 does not make the new records disappear.

Common failure modes:

- Old code queries a column that was renamed or dropped.
- Inserts from old code omit a new column marked `NOT NULL`.
- ORMs or enum parsers fail to recognize new values.
- Old code misinterprets units or data meaning.
- Old workers read messages with a new schema and fail to deserialize them.
- Caches or sessions contain structures the old version cannot parse.
- Migrations deleted or transformed data such that the prior state cannot be reconstructed.
- External systems received commands or events from the new version; application rollback does not undo those side effects.

Rollback is only safe when the target version can function properly with the current state, or when a verified data transformation brings data back into a compatible form.

## 2. Distinguishing Application, Schema, and Data Rollback

Rollback layers must be separated because they differ in reversibility and risk.

| Layer | What Is Reverted | Question to Answer |
|---|---|---|
| Application rollback | Old binary/image or package | Can the old version read and write current data? |
| Configuration rollback | Previous config revision or feature flags | Are old values compatible with current code and data? |
| Schema rollback | Previous database structure | Can DDL be reversed without losing data or locking the system? |
| Data rollback | Previous record values or dataset | Can accurate data be restored without losing new transactions? |
| Infrastructure rollback | Previous infrastructure or routing | Do old resources still exist and remain workload-compatible? |

Rolling back an image normally changes only the application layer. If the database has already run migrations, the schema remains in the new state unless separate action is taken. If V2 has already written new data, swapping images cannot automatically restore the old data.

Also distinguish rollback from restore. Restoring a backup or performing point-in-time recovery can revert the database to an earlier timestamp, but typically loses writes made afterward. It can create discrepancies with queues, payment providers, emails, object storage, and other systems that already received side effects.

## 3. Backward, Forward, and Semantic Compatibility

These three concepts describe dimensions of compatibility:

- **Backward compatibility:** the new version can read or process data created by the old version.
- **Forward compatibility:** the old version can safely ignore or process data created by the new version.
- **Semantic compatibility:** different versions interpret the same value with the same business meaning, even when schemas and data types remain valid.

For example, adding a nullable column is often backward-compatible with new code and harmless to old code, though this depends on queries and ORMs. Conversely, adding a new enum value can break forward compatibility if old code uses an exhaustive switch or a strict parser that rejects unknown values.

Semantic compatibility is especially critical. An `amount` field may remain a `decimal` type in both versions, yet V2 changes its interpretation from USD to cents. Old code may parse it without error while displaying amounts off by a factor of 100.

Compatibility cannot be concluded simply because a migration succeeded or queries do not error. You must inspect how the application reads, writes, and interprets data.

## 4. Building a Version and Data-State Compatibility Matrix

Before releasing, document which application versions are compatible with each schema and data state. During rollback, use this matrix to determine if the old version remains a valid option.

| Component | Pre-Release State | Current State After V2 | Requirement for V1 on Rollback |
|---|---|---|---|
| Schema | Schema S1 | Schema S2 after migration | V1 must be able to access S2 or needs a compatibility migration |
| New columns | Not present | New columns exist | V1 inserts/updates must not be blocked by new constraints |
| Enum/status | Old value set | New values added | V1 must understand or never encounter the new values |
| Existing data | Format D1 | Partially or fully converted to D2 | V1 must read D2 or have a safe reverse conversion |
| Events/messages | Schema E1 | Producer emits E2 | V1 consumer must handle E2 or queue needs an adapter |
| Cache/session | Structure C1 | May contain C2 | V1 must read it or cache needs safe invalidation |
| External side effects | Not yet occurred | New payments, notifications, or workflows | Must not assume code rollback undoes side effects |

The matrix must cover every component running in the environment: APIs, workers, scheduled jobs, consumers, reports, ETLs, admin tools, and integration services. An old web version might be database-compatible while an old background worker is incompatible with new messages.

## 5. Gathering Evidence on What the New Version Changed

Before evaluating rollback, determine exactly what the current release did. Do not read only the changelog; inspect migrations, enabled code paths, execution logs, and actual data.

Collect at minimum:

1. Artifact digests and versions running on each workload.
2. Target rollback artifact, including its digest and matching config.
3. Migration IDs, schema versions, and order of applied migrations.
4. Feature flags or release configs enabled during that period.
5. Fields, enums, constraints, and tables written by the new version.
6. New messages/events published and which consumers received them.
7. Altered cache, session, and object storage formats.
8. Side effects in payments, emails, webhooks, or external systems.
9. Timestamps and counts of created or transformed records.
10. Manual operations or hotfixes that modified data.

Distinguish between new code *potentially* writing a data type and that data *actually* appearing. If a code path was never enabled and no new records exist, risk may be lower; however, prove this using logs, queries, and telemetry rather than assumptions.

## 6. Checking Schema Compatibility

Schema compatibility verifies whether the old version can execute queries and write operations against the current database structure.

Changes to watch closely:

| Schema Change | Risk to Old Code | How to Check |
|---|---|---|
| Add nullable column | Usually low, though strict ORMs/queries may break | Run V1 queries and inserts against the new schema |
| Add NOT NULL column without compatible default | Old inserts may fail | Test inserts using exact V1 statements |
| Rename or drop column | Old queries may fail immediately | Inspect V1's read/write set |
| Change data type | Parsing, casting, or comparisons may fail | Test boundary data and query plans |
| Add constraint | Writes from V1 may be rejected | Re-run V1 write scenarios |
| Add index | Usually low logic impact, may affect locks/performance | Inspect queries and DDL duration |
| Change partition or key | May affect queries and routing | Check queries, transactions, and partition keys |

Retrieve migration history and actual schema directly from the target database. Do not rely solely on migration files in the repository, as an environment may have received hotfixes or manual migrations.

Tests must mimic the exact SQL or ORM behavior of the old version. Pay particular attention to inserts/updates, as many errors only surface when old code writes new records after rollback.

## 7. Checking New Data and Semantic Compatibility

Even when the schema remains compatible, new data may fall outside the old code's assumptions.

Common cases:

- New enums or statuses.
- `null` instead of empty strings, or vice versa.
- Numeric values changing units, precision, or rounding rules.
- Timestamps changing timezones or precision.
- Identifiers changing format or collation.
- Data normalized, tokenized, or encrypted under a new key.
- Records split across multiple tables or merged from multiple sources.
- New values altering business state transition ordering.

Verify both the value domain and data meaning. For instance, old code might parse `REFUNDED` as a string while only understanding `PAID` and `CANCELLED`. It could treat unknown statuses as `PENDING`, leading to wrong displays or permitting invalid actions.

Do not map a new value back to an old value merely to stop parser errors if the two statuses carry different meanings. Any data conversion must preserve business invariants and must not obscure essential information.

## 8. Checking Producers, Consumers, Events, and Queues

Data does not live solely in the database. Applications emit events, enqueue messages, store objects, or trigger webhooks that other components process asynchronously.

Check:

- Which new schemas or fields producer V2 emitted.
- Whether consumer V1 ignores unknown fields or rejects the payload.
- Whether old consumers understand new enums.
- Whether messages sitting in queues can be processed after rollback.
- Whether event replay could cause duplicate side effects.
- Whether the schema registry enforces an appropriate compatibility policy.
- Whether dead-letter queues hold new messages needing an adapter.
- Whether mobile apps or external clients might send new payloads to the old backend.

For example, V2 publishes an `OrderRefunded` event. Consumer V1 only knows `OrderPaid` and `OrderCancelled`. After rolling back the consumer to V1, `OrderRefunded` messages remain in the queue. The consumer may crash repeatedly or route messages to the dead-letter queue. Rolling back the producer does not erase already-published events.

Versioned event schemas, tolerant readers, adapters, or pausing consumers until a compatible version exists can help. Never purge a queue or discard messages just to make a rollout look green without evaluating business impact.

## 9. Checking Caches, Sessions, and Off-Database Data

A new version may alter cache key structures, serialized objects, session cookies, or object storage files. Such data can outlive a deployment.

Determine:

- Whether cache keys include a version prefix.
- Whether values are in a format V1 can deserialize.
- Whether session cookies are signed with a new key or format.
- Whether a shared cache is used concurrently by V1 and V2.
- Whether object storage contains new manifest or metadata schemas.
- Whether search indexes or analytics tables changed mappings.
- Whether files created by V2 can be read by old tools.

Clearing caches is sometimes a valid recovery measure, but it can trigger a cache stampede or spike database load. Invalidating sessions may force users to log in again. Deleting objects or indexes can cause data loss. Every action needs pre-assessed scope and impact.

## 10. Testing the Old Artifact on a Current Snapshot

The strongest evidence comes from running the exact old artifact against a schema and dataset representative of the current state in an isolated environment.

A testing workflow:

1. Select a database snapshot or clone taken after V2 has written data.
2. Preserve the exact schema version and migration history from production.
3. Pull the exact artifact digest of V1.
4. Use V1-compatible configs without automatically re-enabling untested old flags.
5. Run startup, health checks, and primary read queries.
6. Run safe write scenarios against the clone.
7. Test workers, queue consumers, and event replay if applicable.
8. Verify business invariants and generated data.
9. Compare results against expected behavior.
10. Save logs, test results, and snapshot references linked to the rollback plan.

The snapshot must reflect real new values and transitional states. A seed database containing only legacy data will not uncover compatibility failures with records V2 has already written.

Do not run write tests in production if they could create real transactions, emit events, or cause actual side effects. Use clones, sandboxes, or transaction tests with verified rollback mechanisms.

## 11. Verifying Old Version Read and Write Paths

Testing must cover both read and write paths. An application may start up and render dashboards successfully yet fail when creating new records because the schema added a constraint.

Suggested test matrix:

| Category | Scenario | Criteria |
|---|---|---|
| Startup | Start V1 against current schema | No config, migration-check, or deserialization errors |
| Read | Read old records and records created by V2 | Reads accurately and preserves meaning |
| Write | Create new records using V1 | Inserts/updates succeed under current constraints |
| Update | Update records transformed by V2 | Does not overwrite or drop new fields |
| State transition | Perform business state changes | Does not produce invalid transitions or skip states |
| Background job | Run V1 workers | Processes current data and messages |
| Retry | Retry after timeout or redelivery | Produces no duplicate side effects |
| Reporting | Run old reporting queries | Counts and aggregates remain accurate |

Test along critical business flows rather than just individual endpoints. For payment systems, verify idempotency, transaction statuses, callbacks, and reconciliation. For order systems, verify inventory, fulfillment, and refund states.

## 12. Assessing Whether Migrations Are Reversible

Migrations fall into three categories:

- **Reversible:** a reverse transformation exists that preserves data under defined conditions.
- **Conditionally reversible:** reversible only if certain data types or side effects have not yet occurred.
- **Irreversible:** old information has been deleted or transformed such that it cannot be fully reconstructed.

Examples:

| Migration | Reversibility | Conditions / Risks |
|---|---|---|
| Add nullable column | Usually easy | V1 must ignore the new column; avoid deleting data worth keeping |
| Add index | Usually easy | DDL drop index may require locks or time |
| Add enum value | Conditional | Cannot drop the value if records actively use it |
| Rename column | Conditional | Must keep alias or copy data during transition |
| Drop column | Usually not directly reversible | Requires backup or another data source |
| Unit/rounding change | Potentially lossy | Cannot reverse accurately if rounding occurred |
| Encrypt with new key | Conditional | Must keep old key or have a re-encryption process |
| Merge multiple records | Potentially loses relationships | Requires full mapping to split back |

A migration script having a down migration does not prove data is reversible. An `ADD COLUMN` script may have a `DROP COLUMN` down migration, but if V2 wrote valuable data into that new column, running down destroys that data.

Before rolling back, check whether a down migration truly preserves data or merely restores the old schema shape.

## 13. Checking Feature Flags and Config Rollback

Feature flags can disable new code paths, but they do not automatically convert already-written data back to the old format. Distinguish behavior-controlling flags from migrations that altered stored state.

Check:

- Which cohorts had the new flag enabled and for how long.
- What kinds of data the new code path wrote.
- Whether turning off the flag stops new writes or only hides UI.
- Whether old configs contain endpoints, enums, or formats V1 does not understand.
- Whether the flag service caches states, leaving some instances on the new state.
- Whether new writers can be turned off before rolling back the app.
- Whether compatible readers can be retained while writers revert to old mode.

If a flag controls dual-writes, determine the shutoff order. Disabling dual-writes too early can leave old data stale while V1 still needs to read it. If a flag controls payment states, disabling it must not break reconciliation of in-progress transactions.

Config rollback must also be tested alongside the old artifact. An old config revision might point to a revoked secret or a deleted endpoint.

## 14. Preflight Process Before Deciding on Rollback

A structured preflight avoids gut-feel rollbacks.

1. **Identify target:** record exact artifact digest, version, config revision, and workloads to revert.
2. **Identify current state:** schema version, applied migrations, new data, and feature flags.
3. **Inventory consumers:** APIs, workers, schedulers, queue consumers, reports, and external clients.
4. **Build read/write map:** fields, tables, enums, events, and object formats used by V1.
5. **Check schema:** whether V1 queries and writes run against the current schema.
6. **Check data domain:** whether new values or semantic changes exist that V1 does not understand.
7. **Check side effects:** payments, webhooks, notifications, events, and background tasks already triggered.
8. **Run compatibility tests:** test artifact V1 against a snapshot of current data.
9. **Evaluate recovery:** decide if compatibility adapters, data transforms, restores, or roll-forward are needed.
10. **Set gate:** proceed with rollback only when all mandatory checks pass and the data owner confirms.

If evidence is missing for a critical component, mark the result as unknown. Never treat missing logs or zero found records as proof that new data was never written.

## 15. Deciding Between Rollback, Compatibility Fix, or Roll-Forward

Not every failure should be handled by running the old version again. Decisions must weigh incident severity, data state, and compatibility.

| Situation | Typically Appropriate Action | Condition |
|---|---|---|
| V2 fails without writing new data; schema remains compatible | Roll back to V1 | Compatibility tests pass |
| V2 wrote new data, but V1 understands it | Controlled rollback | Read/write and business tests pass |
| V1 does not understand new enums or formats | Roll-forward or adapter | Cannot safely route traffic to V1 |
| Schema dropped/renamed columns causing V1 query errors | Roll-forward or compatibility migration | Safely restore structure before running V1 |
| Lossy data transformation occurred | Controlled restore/PITR or business repair | Assess lost writes and side effects |
| Error isolated to one feature path | Disable flag or compatibility fix | Remaining flows operate stably |
| New artifact fails while expanded schema is compatible | Roll back code, keep new schema | V1 tested against current schema |

**Roll-forward** is often the better option when new data cannot be converted back while preserving meaning. A bug-fix release compatible with the current schema can be deployed instead of forcing the database back to an old state.

## 16. Example: Rolling Back Orders API After Adding Refund Statuses

Suppose V1 of Orders API supports only `PENDING`, `PAID`, and `CANCELLED`. V2 adds `REFUND_PENDING` and `REFUNDED`. V2 is deployed and real transactions have passed through the refund flow.

**Step 1 — Identify target:** artifact V1 has its digest saved in the release record. The team finds that V1 uses a fixed enum with a default branch for unrecognized statuses.

**Step 2 — Inspect data:** query the database to count records with new statuses:

~~~sql
SELECT status, COUNT(*)
FROM orders
GROUP BY status
ORDER BY status;
~~~

Results show orders in `REFUND_PENDING` and `REFUNDED`. This proves V2 wrote data unknown to V1.

**Step 3 — Check semantics:** `REFUNDED` cannot be mapped to `CANCELLED` because they differ regarding refunded funds and transaction history. Incorrect mapping can corrupt reporting and customer support handling.

**Step 4 — Test V1:** run V1 against the current snapshot. Tests show the API errors when reading orders with new statuses and V1 workers cannot process `OrderRefunded` events.

**Step 5 — Decide:** direct rollback to V1 fails the compatibility gate. The team keeps traffic on a version capable of handling refund statuses or deploys a tested compatibility release. If the error lies in a sub-feature, the new feature path can be disabled after ensuring in-progress transactions remain reconcilable.

**Step 6 — Verify:** inspect APIs, workers, queue lag, payment reconciliation, and business invariants. Document the decision not to roll back to V1 alongside the evidence of new data.

This example shows why counts of records using new statuses are critical evidence. Even a single record with a business meaning V1 cannot understand can render rollback unsafe.

## 17. Data Recovery, Backups, and Point-in-Time Recovery

If current data is incompatible and no safe reverse conversion exists, restore or point-in-time recovery (PITR) may be considered. This is a high-impact operation because the database reverts to a timestamp prior to valid recorded transactions.

Before restoring, answer:

- Which recovery timestamp is chosen and why?
- Which transactions will be lost by reverting to that timestamp?
- What happened with events, queues, and external systems after that timestamp?
- Can events be safely replayed to reconstruct state?
- Must payments, emails, webhooks, or inventory be reconciled?
- Can the restore be run into a new environment for verification before cutover?
- Is there a plan to switch traffic, retain the current database, and revert if the restore fails?

Backups are only valuable if restore capability has been tested. PITR is not a precise undo for a migration if off-database data changed. A reconciliation plan between the database and dependent systems is required.

Never restore production merely to make the schema match an old version without evaluating data loss and side effects. For many systems, roll-forward or a compatibility release preserves far more valid transactions.

## 18. Observability and Compatibility Evidence

Compatibility gates must rely on auditable evidence. A pre-rollback report should store:

- Target artifact digest and version.
- Current schema version and migration IDs.
- List of schema/data changes from the new release.
- Count of records containing new or unconverted values.
- Results of old-version query/read/write checks.
- Test results for workers, event consumers, queues, and caches.
- Business invariants and reconciliation results.
- Snapshot test results.
- Side effects occurred and their handling status.
- Rollback/roll-forward decision, approver, and rationale.

Useful operational signals:

| Signal | Meaning |
|---|---|
| Schema version | Which migration level the database is currently at |
| Unsupported value count | Records containing enums/formats the old version does not understand |
| Legacy read/write test | Whether the old version can read and write |
| Backfill/reconciliation status | Whether data transformation is complete |
| Queue schema/consumer errors | Whether old consumers can process current messages |
| Cache/session decode errors | Whether off-DB data is compatible |
| Business invariant failures | Whether rollback corrupts business state |
| External side-effect reconciliation | Whether external systems match data state |

A dashboard showing the old deployment as Ready is not enough. Monitor read/write errors, deserialization errors, queue lag, business transactions, and data created after rollback.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Assuming image rollback rolls back the database | Old code runs on new schema/data and fails | Check compatibility before shifting traffic |
| Checking only schema while ignoring data values | Enum or semantic changes cause old code to misbehave | Check data domains and business invariants |
| Testing only startup and health endpoints | Errors only surface when reading/writing new records | Run business flows and write scenarios on snapshot |
| Running down migrations without inspecting data | May delete data written by V2 | Evaluate reversibility conditions and backups |
| Arbitrarily mapping new statuses to old ones | Loses business meaning or skews reports | Use mappings approved by data owners |
| Ignoring workers and queue consumers | New messages get stuck or misprocessed | Inventory all producers/consumers |
| Purging queues to avoid deserialization errors | Loses valid events and work | Use adapters, replay, or compatible handling |
| Restoring backups without accounting for side effects | Database diverges from payments, emails, or external systems | Reconcile and perform controlled replay |
| Assuming disabling a feature flag reverses data | Already-written records and side effects remain | Inspect data state separately |
| Failing to test old artifact on a fresh snapshot | Incompatibilities go undetected until production | Create rollback compatibility tests |
| Relying on a single query returning 0 records | May miss other partitions, queues, or data stores | Inventory and query across full scope |
| Not documenting why rollback was skipped | Later teams might retry an unsafe option | Store compatibility evidence and decision records |

## 20. Pre-Run Checklist for Old Versions

### Artifact and Current State

- [ ] Target artifact has an immutable digest and clear release record.
- [ ] Target config revision and feature flags are identified.
- [ ] Schema version and all applied migrations are documented.
- [ ] APIs, workers, schedulers, consumers, and external integrations are inventoried.

### Schema and Data

- [ ] Old version queries and writes are compatible with current schema.
- [ ] No columns, constraints, or data types unsupported by the old version remain.
- [ ] New enums, statuses, and formats checked against data domain.
- [ ] Semantic compatibility and business invariants verified.
- [ ] Data written by V2 inspected across all relevant scope.
- [ ] Caches, sessions, objects, and search indexes evaluated.

### Events and Side Effects

- [ ] Old consumers handle current messages or an adapter exists.
- [ ] Queues, dead-letter queues, and event replay have a plan.
- [ ] Payments, webhooks, notifications, and side effects reconciled.
- [ ] Retries and idempotency do not produce duplicate impacts.

### Testing and Decision

- [ ] Old artifact run against a snapshot of current schema/data.
- [ ] Read, write, update, worker, and business-flow tests executed.
- [ ] Migration rollback classified as reversible/conditional/irreversible.
- [ ] Restore/PITR weighed regarding data loss and external state.
- [ ] Compatibility gate passed with evidence saved.
- [ ] If incompatible, roll-forward or compatibility release plan ready.
- [ ] Data owner and release owner confirmed decision per policy.

## 21. Conclusion

Re-running an old version is only safe when current data remains compatible with how that version reads, writes, and interprets data. Checks must cover schemas, value domains, business semantics, events, queues, caches, sessions, and external side effects. A migration having a down script does not mean data is reversible; workload health checks do not prove legacy business flows work properly.

A reliable rollback plan identifies the target artifact, gathers applied migrations and generated data, tests the old version on a current snapshot, verifies reads/writes along with business invariants, and shifts traffic only when compatibility gates pass. If new data cannot be safely converted back, roll-forward or a compatibility release is usually more appropriate. Basing decisions on data evidence rather than deployment status alone reduces the risk of losing transactions, corrupting business states, and triggering secondary incidents during recovery.
