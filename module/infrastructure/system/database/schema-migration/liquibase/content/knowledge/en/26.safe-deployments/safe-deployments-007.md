
# Coordinating Migrations with Feature Flags and Application Versions

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When applications release continuously, the database and application cannot always be updated at the exact same moment. During a rolling deployment, old and new versions can run simultaneously; a portion of traffic may already hit new code while other instances still use the old schema.

A **feature flag** toggles behavior at runtime by user group, tenant, traffic percentage, or operational condition. A **database migration** changes structures and data to support that behavior. Both mechanisms must be coordinated through a compatibility plan: the schema must support all running application versions, the feature flag is enabled only once data and contracts are ready, and old structures are removed only once no version depends on them.

This lesson in the **Safe Deployments** chapter explains how to coordinate migrations with feature flags and application versions. It covers compatibility matrices, the expand–migrate–contract strategy, rolling deployments, dual read/write, backfills, readiness gates, percentage rollouts, kill switches, rollbacks, and flag cleanup. Examples apply to Spring Boot, Liquibase, and CI/CD pipelines.

The lesson scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Must Schema, Application, and Feature Flags Be Coordinated?

A product change typically has three parts:

- **Schema/data migration:** adding columns, tables, indexes, constraints, or transforming data.
- **Application version:** new code reading/writing the schema or applying new business logic.
- **Feature flag:** deciding when and for whom the new behavior activates.

If these three parts are uncoordinated, issues can arise:

- New code reads a column not yet created.
- Old code fails to understand new data written by new code.
- Feature flag turns on for users before backfill completes.
- An old pod writes data in the old format while new pods have switched to the new format.
- Application rolls back, but the database already dropped a column the old version needs.
- Disabling the feature flag does not automatically revert already-converted data or emitted side effects.

Therefore, do not treat migration, application deployment, and flag activation as one single action. They are distinct steps with their own states and completion criteria.

## 2. Three Mechanisms with Distinct Responsibilities

| Mechanism | Responsibility | Does Not Solve on Its Own |
|---|---|---|
| Liquibase changeset | Moves schema/data to a defined state and records history | Deciding which users get the feature enabled |
| Application version | Deploys read/write code and handles data contracts | Guaranteeing all old instances have vanished |
| Feature flag | Toggles runtime behavior branches per policy | Creating columns, backfilling data, or restoring schema |

A feature flag can flip quickly without redeploying the application if the flag platform supports dynamic updates. However, it cannot make a nonexistent column appear. Similarly, a successful Liquibase update does not mean new code is ready or users should be routed to the new feature.

Clearly define separate owners and sources of truth for each mechanism: changelog for the database, release/artifact for the application, and flag service or managed config for feature flags.

## 3. Compatibility Matrix Between Application Versions and Schema

Before releasing, build a matrix for versions that may coexist:

| Database Schema | Old App | New Compatible App | New-Schema-Only App |
|---|---|---|---|
| Old schema | Supported | Only if fallback exists | Not supported |
| Expanded schema | Must remain supported | Supported | May be supported |
| Migrated schema | May be supported if legacy data remains | Supports both forms | Supported if backfill passes |
| Contracted schema | Usually not supported | May no longer be supported | Supported |

The goal of the rolling phase is for the expanded schema to serve both old and new apps. Move to contract only after all old instances stop, related consumers migrate, and the rollback window is evaluated.

Do not rely on a single version number to infer compatibility. Two versions may read the same schema yet differ in data semantics, transactions, or write behavior. Test the exact app/schema pairs permitted to coexist.

## 4. Expand–Migrate–Contract as the Core Coordination Framework

The **expand–migrate–contract** strategy breaks a breaking change into multiple compatible releases.

<box />

~~~text
EXPAND
  Add new structures, keep old structures
       |
       v
MIGRATE
  Deploy compatible code, migrate data,
  gradually enable flags, and verify
       |
       v
CONTRACT
  Stop using old structures, remove once
  zero dependent consumers remain
~~~

**Expand:** add columns/tables/indexes without breaking running versions. New structures are typically nullable or carry compatible defaults; old fields remain intact.

**Migrate:** deploy code able to handle both old and new states, backfill data, switch read paths via feature flags, observe, and expand rollout gradually.

**Contract:** after confirming zero old apps/consumers remain, remove temporary compatibility code and drop old structures in a separate changeset.

Never combine expand and contract into the same changeset/release if the system uses rolling deployments or needs rollback capability to older application versions.

## 5. Example: Migrating from email to email_normalized

Suppose the customer table currently has an \`email\` column. Product wants normalized email addresses for consistent search using a new \`email_normalized\` column.

A direct rename:

~~~sql
ALTER TABLE customer RENAME COLUMN email TO email_normalized;
~~~

can break old code immediately during rolling deployments. Instead, split into phases:

1. Add nullable \`email_normalized\`.
2. Deploy an application version writing both \`email\` and \`email_normalized\`.
3. Wait for all instances writing only old \`email\` to drain.
4. Backfill new values for missing or out-of-sync rows.
5. Verify data and enable the read flag for a small cohort.
6. Ramp rollout as metrics pass.
7. After a stabilization window, stop writing/reading old \`email\`.
8. Drop the old column in a separate contract release.

Throughout all phases, the schema must support all running versions and the feature flag must remain off until data satisfies invariants.

## 6. Expand Phase with Liquibase

Example YAML changeset adding the new column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-customer-email-normalized
      author: customer-team
      comment: Expand schema to support normalized email.
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email_normalized
                  type: varchar(320)
                  constraints:
                    nullable: true
~~~

Making the new column nullable lets older versions continue inserting customers without knowing about it. Before applying, verify DBMS, table size, locks, defaults, and online column-addition capabilities.

Do not set NOT NULL in the expand step if old apps do not write this column yet. Do not drop the old email column in the same release. Indexes can be created in a separate changeset after evaluating data size and the DBMS's online/concurrent capabilities.

Automatic rollback of addColumn may execute dropColumn on supported DBMSs, which will delete newly written data. In production, application rollbacks should usually preserve the expanded schema; never auto-run DDL rollback simply because a code rollout failed.

## 7. Compatibility Version: Read Old, Write Both

After schema expand, deploy an intermediate release called the **compatibility version**. This version:

- Continues reading the old column for compatibility with existing data.
- Writes the old column as before.
- Simultaneously writes the new column within the same transaction whenever possible.
- Does not yet require the feature flag reading the new column.
- Emits metrics to detect inconsistencies between the two values.

Illustrative Java example:

~~~java
@Transactional
public void updateEmail(long customerId, String email) {
    String normalized = normalizeEmail(email);

    customerRepository.updateEmail(customerId, email);
    customerRepository.updateNormalizedEmail(customerId, normalized);
}
~~~

This is pseudocode; repository updates and transactions depend on ORM/JDBC and domain design. If both columns reside in the same database, updating in a single transaction preserves consistency better. If writing across two separate databases/services, use appropriate distributed patterns such as outbox/events and reconciliation rather than assuming one local transaction spans multiple databases.

During rolling deployments, old apps may keep writing the old column without updating the new column. Therefore, do not enable the read flag for all traffic until old writers have drained and data is backfilled/reconciled.

## 8. Feature Flag Controlling the Read Path

Once the compatibility version runs stably, a feature flag can control the read branch:

~~~java
public CustomerEmail getEmail(Customer customer, FlagContext context) {
    if (featureFlags.isEnabled("customer-email-normalized-read", context)) {
        return CustomerEmail.fromNormalized(customer.getEmailNormalized());
    }
    return CustomerEmail.fromLegacy(customer.getEmail());
}
~~~

Flags can be evaluated by user, tenant, region, or cohort. Define a safe default when the flag service is unreachable; for example, continue using the old read path while the old column still exists and remains trustworthy.

Never use flags to bypass authorization, validation, or security controls. Feature flags only decide which feature/processing branch runs; they do not replace business access controls.

Flag names should describe behavior and have an owner, creation date, purpose, removal condition, and default state. Avoid vague flags like \`new-feature\` or reusing the same key for a different behavior after an old flag was deleted.

## 9. A Feature Flag Is Not a Migration Flag

A **feature flag** controls application behavior. A **migration flag** or migration state tracks data conversion progress. The two may relate but should not be conflated.

For example:

- Feature flag \`customer-email-normalized-read\`: chooses reading old vs new column.
- Migration progress: number of customers backfilled.
- Readiness condition: zero rows missing values or mismatches exceeding threshold.
- Release state: compatibility version deployed across all instances.

Flipping a feature flag without checking backfill progress can make the app read NULLs or wrong data. Marking migration complete without checking code versions lets old apps keep writing the old format.

Migration status should come from verifiable sources such as jobs, progress tables, metrics, or queries; the feature flag service should not be the sole record of data progress.

## 10. Backfilling Before Switching the Read Path

After compatible writers are deployed and old writers have drained, backfill missing rows:

~~~sql
UPDATE customer
SET email_normalized = LOWER(TRIM(email))
WHERE email_normalized IS NULL;
~~~

This illustrative statement assumes normalization means trim and lowercase; real email rules must align with business logic, Unicode, domains, local-parts, and identity policies. Do not blindly assume lowercasing the entire email is always right for every system.

For large tables, run batches by a stable key with checkpoints and metrics instead of one full-table UPDATE in a single changeset. Conceptual example:

~~~text
Read batch of customer_id from watermark
        |
        v
Compute normalized value per approved rules
        |
        v
Write value if record is not yet processed
        |
        v
Reconcile row counts / mismatches
        |
        v
Save checkpoint and continue to next batch
~~~

Backfill jobs must be idempotent or resumable after errors. If the application continues writing during backfill, ensure newer values are never overwritten with stale data; use conditional updates, versions/timestamps, or appropriate transactions.

## 11. Readiness Gate Before Enabling the Flag

Never enable the read flag simply because a migration job exited with code 0. A gate can verify:

- New column exists with the right type and schema.
- Compatibility version is deployed across all instances.
- Zero old writers lacking support for the new column remain.
- Backfill reached required count and completion ratio.
- Zero mismatches above threshold between old and new columns.
- Queries reading the new column use expected indexes/plans.
- Database latency, lock waits, and error rates are stable.
- Feature flag has a safe default and tested kill switch.
- An owner is on-call to monitor the rollout.

Example read-only query:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN email_normalized IS NULL THEN 1 ELSE 0 END) AS missing_rows
FROM customer;
~~~

Aggregate syntax may vary across DBMSs. On large datasets, evaluate query cost and rely on verified progress tables or metrics when appropriate. Never log raw emails or personal data to prove readiness.

## 12. Rollout by Cohort or Traffic Percentage

Once gates pass, ramp the feature flag incrementally:

| Phase | Suggested Scope | Goal |
|---|---|---|
| Internal | Employees/test tenants | Verify behavior on controlled live data |
| Canary | Small group or low percentage | Catch errors early |
| Limited | Selected tenants/regions | Check load and data variations |
| Broad | Gradually ramp majority of traffic | Evaluate stability at scale |
| Full | Entire intended scope | Complete feature rollout |

Specific percentages depend on product and risk tolerance; there is no universal default for all systems. Ramp based on metrics—never follow a fixed schedule blindly if the system is throwing errors.

Ensure sticky cohorts if users perform multiple related requests; avoid the same user unpredictably bouncing between old and new schemas. Flag evaluation can hash by user/tenant key to maintain consistent bucketing.

## 13. Observing During Rollout

Monitor at least two metric groups:

**Application metrics:**

- Error rate, timeouts, and exceptions on the new branch.
- p50/p95/p99 latency.
- Fallback rate to the old read path.
- Rate of missing or invalid data.
- Business outcomes such as search, login, or order creation.
- Error breakdown by cohort/tenant/app version.

**Database metrics:**

- Query latency and execution plans.
- CPU, I/O, connection count.
- Lock waits, deadlocks, and replication lag.
- NULL/mismatch ratios.
- Index usage and index size.
- Backfill progress and batch duration.

Dashboards should slice by app version and flag state to reveal whether errors affect only the new cohort or the whole system. Do not watch aggregate error rate alone, as severe errors in a small cohort can be masked by remaining traffic.

## 14. Kill Switch: Disabling New Behavior Rapidly

An operational feature flag can serve as a kill switch if new behavior causes errors. When disabled:

- The application reverts to the old read/write branch if still supported by code.
- The pipeline halts further rollout or contract steps.
- The team keeps the expanded schema intact to investigate.
- Inspect data written while the flag was enabled.
- Decide on forward-fix or retry later.

**Disabling a flag does not roll back the database.** If new code already wrote data to the new column, that data remains. If the system already emitted events, sent emails, processed charges, or created external records, turning off the flag cannot recall those side effects.

A good kill switch must be tested pre-release, have a clear owner, and not depend on the broken code branch itself. If the flag service is unavailable, the application needs a safely designed default fallback.

## 15. Dual Read and Dual Write: Use Only with Clear Justification

Dual write updates both old and new structures. Dual read queries both or falls back between them. These patterns allow gradual transition but add complexity.

Risks:

- One write succeeds while the other fails if not in the same transaction.
- Columns drift due to older app versions.
- Retries create duplicate side effects.
- Read fallbacks mask incomplete data migrations.
- Multiple writers apply inconsistent normalization rules.

If both columns sit in the same database, update them in one transaction and add invariant checks/metrics. If data spans separate services/databases, consider outboxes, event versioning, idempotency keys, and reconciliation jobs.

Do not keep dual write running longer than necessary. Once read/write paths have switched and data is verified, schedule removing compatibility logic in a subsequent release.

## 16. Old and New Versions Running Together in Rolling Deployments

Suppose a deployment has 6 replicas:

- 2 pods run app v1, knowing only the email column.
- 4 pods run app v2, knowing both email and email_normalized.

During this overlap, v1 can still write email without updating email_normalized. Therefore:

1. Schema expand must run before v2 rolls out.
2. v2 must continue working with legacy data.
3. Do not enable the read flag globally while v1 is still running.
4. Once v1 drains, verify no old workers/consumers remain.
5. Run final backfill or reconciliation.
6. Verify invariants before enabling the flag by cohort.

Do not check only Deployment desired replicas. Verify which versions actually serve traffic, background workers, scheduled jobs, queue consumers, and integrated applications have also upgraded.

## 17. Background Jobs and Consumers Are Also Application Versions

A system may roll out API server v2 while queue workers remain on v1. Old workers can continue writing data in the old schema while the feature flag is already active on the API.

Consumer inventory checklist:

- API/web applications.
- Background workers and schedulers.
- Kafka/RabbitMQ consumers.
- ETL/CDC connectors.
- Reports, BI tools, and export jobs.
- Operational scripts or external integrations.
- Mobile/desktop clients if API contracts change.

Before contracting the schema, identify every writer/reader of the modified object. A column no longer used by the API may still be read nightly by a report or batch job.

## 18. Feature Flag State and Schema Migrations Should Deploy Independently

Avoid creating a Liquibase changeset that both ALTERs a table and flips a feature flag in one run. Both operations have different lifecycles and recovery models:

- DDL may need locks, transactions, and execution time.
- Flags need rapid runtime toggling, targeting, and auditing.
- DDL rollback can destroy data.
- Flags may need instant shutdown without waiting for a database deployment.

Liquibase records processed changesets in **DATABASECHANGELOG**; **DATABASECHANGELOGLOCK** coordinates Liquibase processes sharing that lock table. Neither table manages feature flag state or coordinates other databases. If a changeset uses `runInTransaction: false`, or the DBMS implicitly commits DDL, a failed run can leave partial changes behind. Before retrying, reconcile Liquibase history against the actual schema and data of that exact database; never rely solely on job exit codes.

An appropriate workflow:

1. Liquibase expands the schema.
2. Compatibility application version deploys with the flag off.
3. Backfill and readiness checks complete.
4. Flag turns on according to rollout policy.
5. Once stable, deploy app removing legacy code.
6. Liquibase contracts the schema in a separate release.

Even if flag configuration lives in a database, maintain a dedicated owner and update API/process. Never let a schema migration auto-enable a feature flag without readiness gates and approvals.

## 19. Spring Boot Configuration and Feature Flags

Spring Boot can enable Liquibase on startup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

If CI/CD owns migrations, runtime instances can disable auto-run:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Feature flags are typically read from a provider/configuration service:

~~~java
if (featureFlagService.isEnabled("customer-email-normalized-read", context)) {
    return repository.findByNormalizedEmail(email);
}
return repository.findByLegacyEmail(email);
~~~

Class/method names are illustrative. Handle provider errors, caching, timeouts, and default states. Never call a feature flag service in a way that blocks critical requests indefinitely. Cache flag states with defined TTLs and fallbacks.

Never use the \`spring.liquibase.enabled\` property as a business feature flag. That property controls startup migration execution, whereas business flags control application behavior.

## 20. Testing the App/Schema/Flag Matrix

Testing one code branch against one schema is insufficient. At minimum verify permitted combinations:

| Schema | App Version | Flag | Outcome to Verify |
|---|---|---|---|
| Old | Old | Off | Existing flows keep working |
| Expanded | Old | Off | Old app does not fail on new column |
| Expanded | New compatibility | Off | Compatible writes; old reads |
| Expanded + backfilled | New compatibility | Canary on | New reads accurate for cohort |
| Expanded + backfilled | New compatibility | Off | Kill switch reverts to old branch |
| Expanded | Post-rollout new app | On | No missing/mismatch values above threshold |
| Contracted | New app with old code removed | On | Runs only after zero old consumers remain |

If multiple app versions coexist, test rolling overlap. If flags target by tenant/region, also test mixed flag states simultaneously.

Do not test only flag-on; test flag-off, unreachable flag provider, missing config, incomplete data, and application rollback.

## 21. Preconditions and Migration Readiness

Liquibase preconditions can confirm local state before a changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-customer-email-index
      author: customer-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - columnExists:
            tableName: customer
            columnName: email_normalized
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email_normalized
            columns:
              - column:
                  name: email_normalized
~~~

This precondition checks the column on the database Liquibase connects to. It does not prove app v2 is rolled out, old workers have stopped, or feature flags are configured.

Application/flag conditions must be checked by orchestration or release gates. Do not stuff complex runtime state checks into SQL preconditions just to turn Liquibase into a feature flag coordinator.

## 22. Contract: Remove Old Structures Only When Criteria Are Met

Once the feature flag has been enabled stably, new code uses only the new column, and all legacy consumers are gone, you can plan the contract phase.

Before dropping the old email column:

- Confirmed zero app versions read/write that column.
- Background workers, reports, ETL, and integrations have migrated.
- Old flags are cleaned up or their states are clear.
- Legacy data is archived/retained if required.
- Dual write and legacy read fallbacks are removed.
- Backups/PITR and forward-fix plans exist.
- Dependencies such as views, triggers, indexes, and procedures checked.
- Post-rollout observation period matched risk level.

Contract changeset should be separate:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-drop-legacy-customer-email
      author: customer-team
      comment: Run only after all consumers have migrated to email_normalized.
      changes:
        - dropColumn:
            tableName: customer
            columnName: email
~~~

This destroys data in the old column. Never bundle it into the same release as initial flag enablement. If reverting to the old app remains possible, keep the column longer and defer contract.

## 23. Application Rollback, Flag Toggle, and Database Rollback Are Three Separate Decisions

When a canary fails, the typical response sequence is:

1. Disable the flag or reduce rollout to halt the new behavior branch.
2. Halt further application rollout.
3. If needed, roll back the application to the compatibility version.
4. Keep the expanded schema intact to avoid losing new data.
5. Inspect written data and side effects.
6. Choose forward-fix, reconciliation, or backup restore.
7. Roll back database DDL only if reversal SQL is safe and verified.

| Action | What It Does | What It Does Not Do |
|---|---|---|
| Disable feature flag | Stops new behavior branch | Does not delete written data |
| Roll back app | Reverts code to older version | Does not automatically revert schema |
| Liquibase rollback | Runs reverse changesets within selected scope | Does not replace backups; may not revert DML |
| Forward-fix | Creates new change to repair current state | Does not rewind history to prior point |
| Restore/PITR | Recovers data from recovery point | May lose transactions after that point |

Never treat "flag off" as a complete rollback. If the new branch already emitted events, sent emails, billed accounts, or created external records, run dedicated compensating actions.

## 24. Avoid Enabling Flags Before Migration and Backfill Are Ready

A common mistake is deploying the app with the flag off, running an add-column migration, and turning the flag on immediately once Liquibase finishes. If the new column requires backfill, the application can read NULLs or unnormalized data.

Readiness gates should check at minimum:

- New schema exists with expected definition.
- Compatible writers rolled out and old writers drained.
- Backfill complete or missing ratio within approved tolerance.
- New and old data match defined rules.
- Queries/indexes achieve acceptable performance.
- Flag provider healthy and kill switch tested.
- Metrics/alerts configured.
- Owner ready to monitor rollout.

If data keeps changing, readiness may require checking watermarks or continuous reconciliation rather than a single COUNT. Gates must measure real business invariants.

## 25. Feature Flag Lifecycle Management

Feature flags accumulate technical debt without a cleanup plan. Every flag should track metadata:

| Field | Content |
|---|---|
| Key | Unique name describing behavior |
| Owner | Accountable team/individual |
| Purpose | Reason for existence |
| Created/review date | Creation timestamp and review date |
| Default | Behavior on provider failure or missing config |
| Rollout policy | Cohort, tenant, percentage, or condition |
| Kill switch | Rapid disable procedure |
| Removal condition | Criteria to delete flag and old code branch |
| Related release | Associated migration/app version |

Once the feature stabilizes:

1. Set the flag to its final approved state.
2. Confirm rollback via the old branch is no longer needed.
3. Remove dead code branches.
4. Remove the flag from the provider/configuration.
5. Remove compatibility code and dual write.
6. Only then contract the schema if safe.

Do not leave an old flag controlling untested behavior. Also avoid reusing a deleted flag key for another feature if caches/audits or stale clients still hold old values.

## 26. Security and Consistency with Feature Flags

Feature flags are not authorization mechanisms. Never gate access to sensitive data solely behind a flag modifiable by operators or config services.

Principles:

- Authorization checks remain enforced independently in server-side code.
- Flag targeting omits PII unless strictly needed.
- Only authorized personnel can modify production flags.
- Audit who toggled flags, when, scope, and reason.
- Caches and fallbacks must never fail open into unintended access.
- Never let clients supply flag values blindly trusted by the server.
- Ensure new flag branches do not alter transaction semantics or bypass data invariants.
- Across multiple services, version contracts and roll out flags consistently with dependencies.

If the flag service fails, the system needs explicit default behavior. For features affecting data integrity or billing, defaults should typically select the proven stable branch and avoid creating new side effects.

## 27. Observability and Auditing During a Rollout

A release record should link three timelines:

1. **Database:** which changesets ran, target, revision, and post-check outcomes.
2. **Application:** which versions rolled out, instances still running old versions, drain time.
3. **Feature flag:** state change timestamps, cohorts/percentages, operator, and before/after metrics.

A dashboard can display:

| Time | Schema | App | Flag | Decision |
|---|---|---|---|---|
| T0 | Expand complete | v1 | Off | Proceed |
| T1 | Expand | v1 + v2 compatibility | Off | Wait for v1 drain |
| T2 | Backfill passes | v2 | Off | Canary |
| T3 | Backfill passes | v2 | 5% on | Monitor |
| T4 | Backfill passes | v2 | 50% on | Ramp if metrics pass |
| T5 | Stable | v2 | 100% on | Wait for contract window |
| T6 | Contract | v3 | On | Drop old structure |

This table illustrates sequencing, not a mandatory schedule. Keep logs free of secrets/PII and linked to release ID, commit SHA, target ID, and change request.

## 28. Common Mistakes Coordinating Migrations and Feature Flags

| Symptom | Possible Cause | Remediation |
|---|---|---|
| New app fails with missing column | App rolled out before expand migration | Run prerequisite migration and verify target |
| Old app fails after expand | Non-backwards-compatible change or breaking default/constraint | Design compatible expand and test old app |
| Flag on but new data is NULL | Backfill incomplete or old writers still active | Turn flag off, drain old writers, backfill/reconcile |
| Two columns hold divergent values | Dual write outside same transaction or old writers remain | Identify source of truth, fix write path, reconcile |
| Canary fails and app rollback is insufficient | DB already contracted or new data incompatible | Keep expanded schema, forward-fix/restore per runbook |
| Flag off yet side effects continue | Events/jobs already queued or workers ignore flag | Stop producers/consumers and run compensating actions |
| Flag service outage stalls requests | Missing cache/default/fallback | Design timeouts and safe default states |
| Old pod still writes old schema | Background worker or instance not drained | Inventory all writers, not just API replicas |
| Contract drop column breaks reports | ETL/reports/BI still reading old column | Inventory consumers and readiness before contract |
| Liquibase rollback deletes new data | Used dropColumn after app wrote data | Never auto-rollback DDL; backup/forward-fix |
| Feature flag forgotten long-term | No owner or removal condition | Assign lifecycle, deadline, and cleanup task |
| Staging succeeds while production fails | Different data volume/locks/flag targeting | Rehearse with representative data and config |

## 29. Practice Exercise: Migrating a Column with a Feature Flag

Perform on a disposable database, never in production.

### Step 1 — Create Legacy Schema

Create a customer table with an email column and representative synthetic data. Record row counts, NULLs, and consumers reading this column.

### Step 2 — Expand with Liquibase

Use an addColumn changeset to add nullable email_normalized. Run validate, status, updateSQL, review, and update. Confirm the old app still works against the expanded schema.

### Step 3 — Deploy Compatibility Version

Deploy code writing both email and email_normalized while still reading email. In a simulated rolling setup, keep one old writer running to demonstrate how the new column can still miss updates.

### Step 4 — Drain Old Writers and Backfill

Confirm all old APIs/workers have stopped. Run batched backfill if dataset size warrants it. Check NULLs, mismatches, and normalization rules. Interrupt the job mid-run and resume to verify idempotency.

### Step 5 — Canary Flag

Enable customer-email-normalized-read for a test cohort. Monitor latency, error rate, fallbacks, and mismatches. If errors occur, disable the flag and confirm the app reverts to the old branch while the expanded schema stays intact.

### Step 6 — Ramp Rollout and Clean Up

Expand the flag once gates pass. After stabilization, deploy a version removing dual write/legacy reads. Verify all consumers have switched before creating the contract changeset dropping legacy email.

### Step 7 — Test Rollback by Layer

Test separately:
- Disabling the flag.
- Rolling back the application to the compatibility version.
- Evaluating SQL rollback of the expand changeset.
- Restoring from backup or forward-fixing when new data has been written.

Document which actions alter behavior only, which alter schema, and which risk losing data.

## 30. Checklist Before Coordinating Migrations with Feature Flags

- [ ] Old/new schemas and concurrently runnable application versions are identified.
- [ ] Expand migration is backwards-compatible with running apps.
- [ ] Liquibase changesets have stable id/author, preconditions, and evaluated rollbacks.
- [ ] New columns/tables lack constraints that break old writers.
- [ ] Compatibility version read/write behavior is tested.
- [ ] APIs, workers, schedulers, queue consumers, ETL, and reports are inventoried.
- [ ] Source of truth during dual write is defined.
- [ ] Backfill includes batching/checkpointing/resume where needed.
- [ ] Invariants and readiness gates exist before enabling the flag.
- [ ] Feature flag has owner, default state, targeting, kill switch, and removal condition.
- [ ] Flag does not replace authorization or validation.
- [ ] Cohort/percentage rollout has metrics and alerts.
- [ ] Flag-off, provider failure, and app rollback have been tested.
- [ ] Plan exists to handle emitted side effects.
- [ ] Expanded schema retained through rollback window if old apps need it.
- [ ] Contract runs only after all legacy consumers have migrated.
- [ ] SQL preview and DDL lock/transaction impacts evaluated.
- [ ] Release record links migration revision, app version, and flag changes.
- [ ] Rehearsed on database with representative data.
- [ ] On-call owner, approvals, and recovery runbook in place.
- [ ] Temporary feature flag has scheduled cleanup and code removal.

**Key takeaway:** Liquibase prepares schema and data; application versions deliver compatible code; feature flags control when behavior activates. Expand first, deploy a compatibility version, drain old writers, backfill and verify invariants, and only then enable the flag by cohort. Contract old structures only when zero dependent consumers remain and the rollback window is settled. Disabling a flag does not restore a database, rolling back an app does not revert schema, and rolling back DDL can delete new data. Coordinating all three layers via readiness gates, metrics, release records, and forward-fix plans enables safe deployments through Spring Boot or CI/CD.
