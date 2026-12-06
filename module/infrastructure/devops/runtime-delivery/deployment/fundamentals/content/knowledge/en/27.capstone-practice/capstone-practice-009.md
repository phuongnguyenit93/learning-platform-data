# Simulating Two Versions Sharing Data During the Transition Phase

During a rolling or canary release, old and new versions commonly operate concurrently for a period. They may accept requests together, read and write to the same database, publish messages to the same broker, or share a cache. If the two versions interpret data differently, the transition can lose data, overwrite values, create duplicate records, or render rollback unsafe.

This capstone simulates an ordering service whose two versions share a database during transition. Learners design backward- and forward-compatible schema changes, roll out the new version incrementally, observe behavior while both versions run, perform controlled fault testing, and decide between rollback and roll-forward based on evidence.

The objective is not simply getting the new version deployed. Learners must prove data stays consistent while both versions operate, traffic transitions safely, and recovery plans exist if a stage fails.

## 1. Practice Objectives

After this practice, learners will be able to:

- Describe the risks when two application versions read and write the same data source simultaneously.
- Design schema changes using the expand–migrate–contract pattern.
- Maintain compatibility between old and new versions during rollout.
- Distinguish deploying code, activating features, and shifting traffic.
- Use migration versions, checkpoints, and idempotency to control repeated effects.
- Execute a rolling or canary rollout with health gates.
- Monitor data, error rates, latency, and business behavior by release.
- Rehearse rollback while the schema remains compatible with the old version.
- Recognize when rollback becomes unsafe and roll-forward or data recovery is needed.
- Assemble evidence and timelines for release decisions.

## 2. Simulation Context

A service named `order-api` is running version 1.4.0. It stores orders in a PostgreSQL database and emits `OrderCreated` events to a billing worker. The team wants to release version 1.5.0, adding payment confirmation status tracking and normalizing shipping address storage.

Version 1.4.0 uses the following fields:

~~~text
orders
  id
  customer_id
  address_text
  total_amount
  status
  created_at
~~~

Version 1.5.0 wants structured address columns and a dedicated payment status:

~~~text
orders
  id
  customer_id
  address_text
  address_line
  city
  postal_code
  total_amount
  status
  payment_status
  created_at
~~~

During transition, versions 1.4.0 and 1.5.0 access the same database concurrently. The old version only knows `address_text`; the new version wants to read the new address columns while still serving requests when older records have not yet been backfilled.

## 3. Architecture and Simulation Scope

The lab environment includes:

- **Gateway/load balancer:** routes requests to `order-api` instances.
- **order-api v1.4.0:** current stable version.
- **order-api v1.5.0:** new version with modified data read/write behavior.
- **PostgreSQL:** database shared by both versions.
- **Message broker:** receives `OrderCreated` events.
- **billing-worker:** consumes events and creates invoice records.
- **Metrics/logging:** captures release ID, version, request ID, and business outcomes.

Main flow:

~~~text
                   +------------------+
Client ----------> | Gateway / Router |
                   +---------+--------+
                             |
                    traffic split
                       /         \
                      v           v
             +-------------+ +-------------+
             | order-api   | | order-api   |
             | v1.4.0      | | v1.5.0      |
             +------+------+ +------+------+
                    \               /
                     \             /
                      v           v
                    +---------------+
                    | Shared DB     |
                    | PostgreSQL    |
                    +-------+-------+
                            |
                     OrderCreated
                            |
                            v
                    +---------------+
                    | Billing worker|
                    +---------------+
~~~

This is a logical diagram. Learners can use containers, Kubernetes, or an equivalent simulation setup. No specific cloud provider is required.

## 4. Assumptions and Safety Boundaries

To focus on data compatibility, the lab uses these assumptions:

- Both versions use the same database and the same `orders` table.
- Never delete or rename old columns during the rollout phase.
- `address_text` is retained so version 1.4.0 keeps working.
- Version 1.5.0 can read both old and new data.
- Migrations are version-managed and only one migration runner executes at a time.
- Workers may receive duplicate messages and must handle them idempotently.
- All test order creations use a stable test run ID or idempotency key.
- Lab data is synthetic, never real customer data.

Never run destructive migrations, delete data, or inject faults on production. All steps that modify data must run in a recoverable lab environment.

## 5. Data Contract Between Versions

Before writing migrations, create a compatibility table:

| Component | v1.4.0 | v1.5.0 During Transition |
|---|---|---|
| Read address | Reads `address_text` | Reads new columns if complete; otherwise falls back to `address_text` |
| Write address | Writes `address_text` | Writes new columns and maintains `address_text` |
| Read payment status | Unused | Reads `payment_status`, handles default for legacy data |
| Write payment status | Not written | Writes status per business rules |
| OrderCreated event | Legacy payload | Preserves legacy fields or emits compatible payload |

This contract prevents the old version from breaking when the new version adds data, and lets the new version handle unbackfilled records.

A key principle: while both versions coexist, all schema and payload changes must stay compatible with active consumers. If v1.5.0 writes data that v1.4.0 cannot read, rolling back to v1.4.0 may fail even if the old image deploys cleanly.

## 6. Designing the Migration via Expand–Migrate–Contract

Split the change into three phases:

**Expand:** add new columns that can coexist alongside old columns. Do not drop or rename `address_text`. New columns should initially be nullable or carry defaults compatible with existing data.

**Migrate:** backfill existing data into new columns in batches, then deploy new code capable of reading both formats and writing compatibly. Track unbackfilled row counts and data errors.

**Contract:** only after no old instances remain, all consumers have migrated to the new contract, data is fully verified, and the rollback window has closed does the team consider dropping old columns in a separate release.

Never combine all three phases into a single migration. Adding columns, migrating data, and dropping old columns at once can immediately break running old-version instances.

## 7. Expand Phase: Adding New Structures Without Breaking Old Versions

The expand migration can add the new columns:

~~~sql
ALTER TABLE orders
  ADD COLUMN address_line text,
  ADD COLUMN city text,
  ADD COLUMN postal_code text,
  ADD COLUMN payment_status text;
~~~

This SQL is illustrative. Verify DDL behavior, locking, and execution time on your exact PostgreSQL version, table size, and lab environment. Do not add heavy constraints or defaults that trigger table rewrites without assessing impact.

After expand:

- v1.4.0 continues reading/writing `address_text`.
- v1.5.0 must not assume new columns are already populated.
- Do not enable read-new-only logic before backfill and fallback are tested.
- Migration version is recorded after verifying postconditions.

Inspect the schema via database catalogs or migration tools rather than relying solely on migration command exit codes.

## 8. Migrate Phase: Backfilling Data in Batches

Backfill moves data from `address_text` into the new columns. In reality, address string parsing can be imperfect; the lab can use cleanly formatted sample data to keep focus on the workflow.

Each batch must:

- Select a set of records using a stable identifier.
- Update only unbackfilled rows or unprocessed versions.
- Record a checkpoint after committing the batch.
- Be safe to rerun without creating duplicates.
- Track succeeded, failed, and remaining row counts.
- Avoid holding transactions open too long.

Illustrative example for pre-parsed data:

~~~sql
UPDATE orders
SET address_line = parsed_address_line,
    city = parsed_city,
    postal_code = parsed_postal_code
WHERE address_line IS NULL;
~~~

The columns `parsed_address_line`, `parsed_city`, and `parsed_postal_code` here represent values prepared by a data-parsing step; they are not default table columns. Define how unparseable addresses are handled and never fill bogus values merely to reach 100% backfill counts.

Backfill may run concurrently with incoming requests. Therefore, determine ownership of the new fields, how to avoid overwriting fresher updates, and how to handle rows created while backfill runs.

## 9. Dual-Write Rules During Compatibility

When v1.5.0 writes both new and old columns, define ordering and atomicity. Since both address formats represent the same value, updating them should occur inside the same transaction to prevent drift.

A possible write sequence:

1. Receive normalized address from request.
2. Write `address_line`, `city`, `postal_code`.
3. Construct compatible string and write `address_text`.
4. Commit within the same transaction.

If writing new columns succeeds while writing the old column fails, the transaction must roll back both. If the two operations span separate datastores, use a suitable workflow or outbox pattern.

Dual-write adds complexity and maintains two data representations. Clarify which source is authoritative in each phase and when legacy writes stop. Never leave dual-write enabled indefinitely.

## 10. Compatible Read Rules Between v1.4.0 and v1.5.0

During transition, v1.5.0 should implement fallback read logic:

~~~text
if address_line, city and postal_code are complete:
    use normalized address fields
else:
    parse or use address_text fallback
~~~

If the new version reads only the new columns on unbackfilled rows, users may receive blank addresses. While v1.4.0 continues reading the old column, v1.5.0 must maintain it until v1.4.0 is gone and the rollback window closes.

For `payment_status`, legacy records need clear interpretation. Use a default representing unknown or infer from existing transaction states if backed by evidence. Never assume all legacy orders were paid.

## 11. Deploying v1.5.0 via Canary or Rolling

Once schema expansion and minimal backfill checks pass, deploy v1.5.0 incrementally:

1. Verify artifact digest, config, and migration version.
2. Deploy v1.5.0 with one replica or a small traffic share.
3. Wait for startup and readiness.
4. Run order read/write smoke tests using synthetic data.
5. Compare error rate, latency, database errors, and address fallback ratio.
6. Increase traffic per defined steps if guardrails pass.
7. Monitor both v1.4.0 and v1.5.0 during coexistence.
8. Complete rollout only when all new instances satisfy health and business checks.

In rolling updates, both versions may receive traffic without explicit percentage splits. In canary, routing restricts the fraction reaching the new version. Under either strategy, both versions must remain compatible with the shared schema throughout the transition window.

## 12. Concurrent Writes and Conflict Handling

When two versions write to the same order, account for:

- v1.4.0 updating `address_text` after v1.5.0 already normalized the address.
- v1.5.0 updating `payment_status` while v1.4.0 updates `status`.
- Backfill reading an old value and later overwriting a fresher update from a new request.
- Two concurrent requests updating the same record.

Use transactions, optimistic locking with a version column, `updated_at`-guarded updates, or appropriate business locks. Avoid unconditional last-write-wins if two updates carry distinct meanings.

For instance, backfill should update only unprocessed records and never overwrite a row updated by v1.5.0. Test every rule under interleaved concurrency, not only sequential single requests.

## 13. Compatible Messages and Consumers Across Versions

Order API emits `OrderCreated` to `billing-worker`. If v1.5.0 renames fields or changes types in the event, old workers may break even if the database is intact.

During transition:

- Preserve legacy fields or emit compatible payloads.
- Add new fields in ways old consumers can safely ignore.
- Version events for major contract shifts.
- Have consumers validate required fields and deliberately handle unknown values.
- Use message IDs or operation IDs for deduplication.
- Acknowledge only after business side effects commit.

With multiple consumers, verify which versions are active before removing old fields. Database API changes cannot be evaluated in isolation from message schemas and downstream systems.

## 14. Feature Flags to Separate Deployment from Activation

Version 1.5.0 can be deployed with the new address logic disabled for general users. Feature flags decouple shipping code to the environment from activating behavior.

A strategy:

1. Deploy v1.5.0 with the feature flag off.
2. Verify processes, probes, and dependencies.
3. Enable for an internal cohort or test tenant.
4. Observe data and metrics by cohort.
5. Expand gradually if no regressions appear.
6. Toggle flag off if new logic fails while keeping code deployed for debugging.
7. Once stable, remove the flag and legacy compatibility code in a separate change.

Feature flags do not replace schema compatibility. If new code writes data that old code cannot parse, disabling the flag afterward does not erase already-written data. Design the data contract before enabling writes in the new format.

## 15. Observing the Transition via Version-Scoped Metrics

Do not look only at service-wide aggregates. Separate behavior per version:

- Request count by version and cohort.
- Error rate and p50/p95/p99 latency by version.
- Fraction of requests falling back to `address_text`.
- Count of records still missing new fields.
- Dual-write failures or transaction rollbacks.
- Retried or dead-lettered messages.
- Queue lag and billing processing duration.
- Database lock waits, query latency, and connection usage.
- Ready replicas and restarts by version.

Logs should include release ID, version, request ID, and non-sensitive order ID. Avoid putting personal data or full addresses into metric labels due to cardinality and privacy.

Dashboards must show whether v1.4.0 still receives traffic, how many requests v1.5.0 serves, and how far backfill has progressed. This evidence determines when the old version can be retired.

## 16. Guardrails and Rollout Stop Conditions

Define concrete guardrails beforehand. Lab example:

| Signal | Continue Condition | Stop Condition |
|---|---|---|
| v1.5.0 readiness | New replicas Ready within deadline | Pods repeatedly NotReady |
| Error rate | No significant rise vs baseline | Exceeds configured threshold in observation window |
| Address reads | Zero records returning blank address | Read error rate exceeds threshold |
| Dual-write | Zero discrepancies on inspection | Inconsistent old/new records detected |
| Billing events | Consumers process steadily | Duplicates or message loss |
| Database | Lock waits and latency within thresholds | Queries/locks degrade service |

Lab thresholds should match test data and not be treated as universal production standards. Stopping rollout may mean holding traffic at the current level, disabling a feature flag, or shifting traffic back to the stable version.

## 17. Rehearsing Rollback While Both Versions Share the Database

Simulate a bug in v1.5.0: a portion of order-creation requests writes incomplete normalized addresses. The team must:

1. Halt traffic expansion to v1.5.0.
2. Disable the feature flag if the bug resides in flag-controlled logic.
3. Check whether v1.4.0 can read records created or updated by v1.5.0.
4. Verify `address_text` remained populated and `payment_status` did not alter `status` semantics.
5. Roll back via artifact swap or routing traffic back to the v1.4.0 pool.
6. Monitor error rate, latency, successful orders, and billing queue.
7. Reconcile orders with incomplete addresses.
8. Record release ID, affected data, and recovery decision.

If v1.5.0 wrote data v1.4.0 cannot read, do not blindly shift all traffic back to v1.4.0. Hold the system in a controlled state, repair the data, or deploy a forward fix able to read both formats.

## 18. When Rollback Is No Longer Safe: Choosing Roll-Forward

Application rollback is only viable when the old version remains compatible with current data state. If the schema was contracted, data was converted to an unreadable format, or new events were processed under incompatible contracts, rollback can trigger secondary outages.

In that scenario:

- Halt change expansion and restrict traffic to faulty logic.
- Preserve original data and evidence for reconciliation.
- Deploy a fix capable of reading both old and new formats.
- Repair or backfill malformed records in checkpointed batches.
- Run consistency checks before expanding traffic.
- Contract schema only after no old consumers remain and the rollback window closes.

Roll-forward does not mean pushing ahead recklessly. It is a controlled recovery change when current state cannot safely return to the old artifact.

## 19. Contract Phase: Dropping Old Structures Only When Ready

Do not run contraction right after v1.5.0 hits 100% traffic. Before dropping `address_text`, verify:

- Zero v1.4.0 instances remain.
- Zero old workers or jobs read the old field.
- Zero event consumers depend on the old payload.
- Backfill is complete and data passed validation.
- No active requests or tasks need the old field.
- The v1.4.0 rollback window is closed with approved sign-off.
- Backups and data recovery procedures are verified.
- Dashboards show zero fallbacks or legacy field accesses.

Contraction should be a separate release. This keeps the prior release's recovery window from closing prematurely.

## 20. Staged Practice Scenario

Learners execute the lab in sequence:

**Stage A – Baseline**

1. Deploy v1.4.0.
2. Create synthetic order records using the legacy address format.
3. Record baseline request rate, error rate, latency, and database state.
4. Verify `billing-worker` receives and processes events.

**Stage B – Expand**

5. Run migration adding the new columns.
6. Inspect schema and migration history.
7. Verify v1.4.0 continues creating, reading, and updating orders normally.

**Stage C – Migrate**

8. Run batched backfill.
9. Record checkpoints and count remaining missing rows.
10. Create additional orders during backfill to test race conditions.
11. Verify no fresh updates are overwritten.

**Stage D – Deploy and Coexist**

12. Deploy v1.5.0 with the feature flag off.
13. Verify readiness and smoke tests.
14. Shift a fraction of traffic to v1.5.0.
15. Enable feature for test cohort.
16. Create and read orders across both versions.
17. Inspect database, messages, and version-scoped metrics.

**Stage E – Fault Injection and Rollback**

18. Simulate address read/write errors in v1.5.0.
19. Stop rollout and disable the feature flag.
20. Verify v1.4.0 reads all existing data cleanly.
21. Shift traffic back to v1.4.0 or redeploy old artifact.
22. Verify orders, payment states, billing events, and queue backlog.

**Stage F – Finalize**

23. Fix the bug and redeploy v1.5.0.
24. Verify zero old instances remain.
25. Wait out rollback window and check all consumers.
26. Plan separate contraction without dropping old columns in the same rollout.

## 21. Required Datasets and Test Cases

Prepare data groups:

- Legacy orders with complete addresses in `address_text`.
- Orders with non-standard address formatting.
- New orders created by v1.4.0 during backfill.
- New orders created by v1.5.0.
- Orders with undetermined payment state.
- Orders updated concurrently by two requests.
- `OrderCreated` messages redelivered multiple times.

Required test cases:

| Test Case | Expected Outcome |
|---|---|
| v1.4.0 reads pre-migration record | Reads old address accurately |
| v1.4.0 writes during backfill | Fresh updates are not lost |
| v1.5.0 reads unbackfilled record | Uses controlled fallback |
| v1.5.0 dual-write | Old and new columns consistent within transaction |
| Both versions coexist | Zero errors from missing schema |
| Worker receives duplicate message | Produces only one business effect |
| Rollback to v1.4.0 | Reads data written during new phase |
| Backfill rerun | Does not duplicate or overwrite newer data |
| Premature contract check | Gate rejects because old consumers remain |

Each test must record input, actions, expected outcome, actual outcome, and evidence such as queries, logs, or metrics.

## 22. Capstone Completion Criteria

The practice passes when learners demonstrate:

- v1.4.0 operates properly prior to changes.
- Expand migration does not break the old version.
- Backfill is checkpointed, rerunnable, and never overwrites fresher updates.
- v1.5.0 reads both old and new data.
- Both versions coexist and write without violating data contracts.
- Messages and workers handle redelivery without duplicate side effects.
- Traffic expands in stages with measurable guardrails.
- On failure, the team halts rollout and recovers via an appropriate strategy.
- Post-rollback, the stable version reads data accurately and business flows work.
- Contraction is proposed only after all old consumers are retired and the rollback window closes.

Without verified data consistency, a release cannot be marked successful even if all new Pods are Ready.

## 23. Learner Deliverables

Submit an evidence bundle containing:

1. Architecture and request/message flow diagrams.
2. Compatibility matrix between v1.4.0 and v1.5.0.
3. Expand migration and backfill plan.
4. Dual-write and read-fallback rules.
5. Rollout plan, traffic gates, and stop thresholds.
6. Version-segmented dashboards or metric tables.
7. Concurrency and message-redelivery test results.
8. Timeline of the rollback or roll-forward drill.
9. Pre- and post-recovery data verification evidence.
10. Contraction plan and rollback-window closure criteria.

Each deliverable must specify release ID, timestamp, environment, and author. Never put secrets or personal data in submission artifacts.

## 24. Evaluation Rubric

| Criterion | Weight | Evidence |
|---|---:|---|
| Data contract analysis | 20% | Compatibility matrix, read/write rules |
| Migration and backfill | 20% | Expand, checkpoints, race handling, and data validation |
| Rollout and traffic control | 15% | Canary/rolling plan and guardrails |
| Concurrent dual-version testing | 15% | Read/write and message test case outcomes |
| Rollback/roll-forward | 20% | Evidence-based decision and post-recovery verification |
| Observability and reporting | 10% | Dashboards, timeline, and release metadata |

High marks require explaining why recovery is safe under the exact data state. Listing deploy or rollback commands without proving data compatibility does not meet capstone requirements.

## 25. Self-Assessment Questions

1. Why must v1.4.0 and v1.5.0 both understand the schema during rollout?
2. What happens if `address_text` is dropped immediately after v1.5.0 deploys?
3. How do you ensure backfill does not overwrite an address just updated by a new request?
4. Why should dual-write happen inside a single transaction when fields reside in the same database?
5. If the runner times out after a migration commits, what evidence must be checked before retrying?
6. When does rolling back to v1.4.0 become unsafe?
7. Why do message consumers require idempotency despite broker acknowledgements?
8. Which metrics must be segmented by version to evaluate a canary?
9. What conditions permit starting schema contraction?
10. If the old version cannot read new data, how should the team weigh rolling forward?

## 26. Capstone Operational Checklist

Before concluding the lab, review:

- [ ] Baseline and old-version release identity recorded.
- [ ] Schema, API, and event compatibility matrix built across both versions.
- [ ] Expand phase retains old fields without breaking running code.
- [ ] Backfill uses batches, checkpoints, update guards, and error handling.
- [ ] Dual-write defines source of truth and atomicity.
- [ ] New version's read fallback is tested.
- [ ] Migrations are serialized and state is verified before retries.
- [ ] Traffic rollout has canary/rolling gates and stop thresholds.
- [ ] Metrics, logs, and traces distinguish version and release.
- [ ] Workers handle redelivery and side effects idempotently.
- [ ] Failure drill executed while both versions coexist.
- [ ] Proven that old version reads post-transition data prior to rollback.
- [ ] Roll-forward or data recovery plan exists if rollback is unsafe.
- [ ] Orders, payment states, and messages reconciled.
- [ ] Contraction separated into its own release after all old consumers retire.
- [ ] Evidence bundle includes release ID, timestamps, results, and owners.

This capstone simulates a common real-world condition: two versions coexisting and sharing data during a transition window. Expand–migrate–contract design, compatible read/write contracts, rerunnable backfills, guardrail-gated rollouts, and tested rollbacks let teams evolve applications without forcing instantaneous data cutovers. Only when applications, databases, message consumers, and traffic are all verified can a release be considered complete.
