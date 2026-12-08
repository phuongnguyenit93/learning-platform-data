# Verifying Migrations, Configurations, and Compatibility During Deployment

**Chapter:** Release and Operations  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A release can pass unit tests, integration tests, and regression testing yet still cause an outage during deployment. Causes often lie in conditions that only appear when a new application version meets an existing data schema, target environment configuration, dependent services, or concurrently running application versions. An unsafe migration can cause data loss; a misconfiguration can point a service to the wrong endpoint; an incompatible contract change can break un-updated consumers.

Verifying migrations, configurations, and compatibility is deliberate testing before, during, and after deployment. Teams must prove that data can transform safely, the application receives the right configuration, old and new versions can coexist during transition periods, and the system has suitable recovery options if deployment fails to meet requirements.

This lesson covers analyzing migration risks, designing phased schema changes, checking configurations and secrets, verifying compatibility between application versions and data, selecting deployment strategies, validating post-deployment behavior, and preparing rollback or roll-forward plans. The content emphasizes test evidence and decisions that must be made prior to release.

After completing this lesson, learners will be able to:

- Identify risks when changing schemas, data, configurations, and integration contracts.
- Design migrations that are testable, observable, and recoverable.
- Verify compatibility between old and new application versions and schemas during deployment.
- Check environment configurations, feature flags, secrets, and access permissions.
- Build a test matrix for rolling, blue-green, or canary deployments.
- Distinguish application rollback from data rollback and choose roll-forward when necessary.
- Design pre-/post-deployment checks, stop criteria, and release acceptance conditions.
- Record traceable evidence, residual risks, and operational decisions.

## 1. Why Verify Migrations, Configurations, and Compatibility?

Deployment is the moment when multiple components change or interact simultaneously. A new version may run alongside an old version for a period; the database may be on the old schema or partially migrated; configuration may update before or after the application starts; consumers and providers may release on different schedules.

These situations create risks distinct from isolated logic bugs:

- The new application reads a field that does not yet exist or interprets data under new rules.
- Migration holds long table locks, exceeds the deployment window, or causes heavy load.
- Backfill updates only part of the data, causing two application versions to observe inconsistent state.
- Missing or wrong configuration causes the application to connect to the wrong environment, service, or tenant.
- Secrets rotate out of sync between the application and provider.
- API or event schemas change before all consumers are ready.
- Rolling back the application is incompatible with the new schema or transformed data.
- Deployment succeeds technically while business journeys still fail.

Pre-deployment testing must cover intermediate states, not just the final state after every component is updated. Post-deployment checks must verify live behavior in the target environment and detect deviations early.

## 2. Mapping Changes and Deployment Risks

Before selecting tests, determine what is changing and which components may be impacted.

### 2.1. Classifying Changes

| Change Type | Examples | Risks to Verify |
|---|---|---|
| Database schema | Add column, change type, index, constraint, table | Version compatibility, locks, query performance, integrity |
| Data | Backfill, normalization, re-encoding, record merging | Data loss, wrong mapping, duplication, completeness |
| Configuration | Endpoint, timeout, pool size, feature flag | Wrong environment, default values, missing or drifted config |
| Secrets and identity | API key rotation, certificates, service account permissions | Auth failures, overly broad permissions, transition windows |
| API/event | Add or change fields, status codes, versions | Incompatible old consumers, unreadable events |
| Runtime/infrastructure | JDK, image, broker, database version | Runtime differences, protocols, resources, and operations |
| Deployment strategy | Rolling, blue-green, canary | Version coexistence, routing, rollback, and observability |

### 2.2. Identifying Pre-, During-, and Post-Deployment States

For each change, specify:

- Current state of application, schema, data, and configuration.
- Target state after deployment.
- Intermediate states that may arise.
- Which versions may run concurrently.
- Deployment order and dependency conditions.
- Irreversible operations or operations with side effects.
- How to verify and recover if each step fails.

For example, when adding a `delivery_zone` field to an orders table, intermediate states may include the schema having the column while the old application does not write it yet; backfill running; and the new application reading the field while older records remain incomplete. Testing only on a fully backfilled database misses those critical states.

### 2.3. Impact Analysis and Ownership

Link changes to services, data tables, APIs, events, background jobs, reports, consumers, and operations teams. Every high-risk change needs a technical owner and a release decision-maker. If consumers or dependencies cannot be identified, expand review before approving.

## 3. Designing Safe Database Migrations

A migration is a controlled change to schema or data. A sound migration must be pre-testable, ordered in execution, observable in progress, and equipped with a failure handling plan.

### 3.1. Distinguishing Schema Migrations from Data Migrations

- **Schema migration:** structural changes such as tables, columns, data types, indexes, constraints, or views.
- **Data migration:** transforming values, normalizing data, backfilling new fields, merging, or splitting records.

Both may deploy together yet carry different risks. Adding a nullable column may be fast; updating millions of rows or building an index on a large table can cause load, locks, or long execution times.

### 3.2. Prefer Additive Changes First (Expand-Contract)

For systems requiring continuous deployment or concurrent versions, an expand-contract approach reduces reliance on a monolithic single-step release.

1. **Expand:** add new structures in a backward-compatible way, e.g., adding a nullable column or optional new API field.
2. **Deploy compatible code:** release application code that works with both old and new structures.
3. **Backfill:** migrate old data in batches safely, idempotently, and with progress tracking.
4. **Switch reads/writes:** gradually shift the application to use the new structure; verify data and behavior.
5. **Enforce:** add constraints or remove old write paths after confirming all consumers have switched.
6. **Contract:** drop old columns, endpoints, or legacy logic in a later deployment once no version needs them.

Not every change needs all six steps. However, for breaking changes, proactively phase steps and verify each state.

### 3.3. Avoid Renaming or Dropping Fields in a Single Release

If the old application still reads `customer_name` and the new application switches to `full_name`, renaming or dropping the column immediately can break the old version during a rolling deployment.

A safer sequence:

- Add `full_name` while keeping `customer_name`.
- Deploy application code able to read old and new data and write according to transition rules.
- Backfill `full_name` from legacy data and verify completeness.
- Migrate consumers to the new field.
- Monitor reads/writes on the old field; remove it only after all consumers stop using it.

### 3.4. Designing Idempotent Migrations

Migrations or backfills can be interrupted midway. Define behavior on rerun:

- Check current state before modifying.
- Use conditional updates to avoid overwriting correctly processed data.
- Split into bounded batches and save checkpoints where appropriate.
- Prevent duplicate records when a job reruns.
- Verify counts and consistency after each batch.
- Log errors per record or batch so execution can resume cleanly.

Idempotency does not mean ignoring every error. If input data is invalid, the migration should halt or route records to a quarantine/exception list rather than silently marking completion.

### 3.5. Managing Locks, Duration, and Load

Migrations can lock tables, spike I/O, slow queries, or impact replicas. Check:

- Runtime on a representative data volume.
- Lock types and lock hold durations.
- Impact on concurrent active queries.
- Batch size and pause intervals between batches.
- Disk capacity, transaction logs, and replication lag.
- Ability to pause, resume, or cancel safely.

Do not assume a migration that runs fast on a small database behaves identically on production data. Migration performance tests must use synthetic data matching production scale and distribution in an approved environment.

## 4. Testing Migrations Prior to Deployment

Migrations must be tested across multiple data states and schema versions. Running migrations solely on a fresh, empty database is rarely sufficient.

### 4.1. Testing Fresh Installation Paths

Initialize a database from scratch, apply all migrations in order, and verify:

- Final schema matches expectations.
- Required constraints, indexes, defaults, triggers, and views exist.
- Seeds or initial data have valid structure.
- The application starts and performs basic operations.

### 4.2. Testing Upgrade Paths from Supported Versions

Build databases from one or more representative legacy schemas, populate records covering key states, and run the migration sequence. Test upgrade paths the product commits to supporting, not just the immediately preceding version if customers can upgrade from older releases.

### 4.3. Testing Edge and Anomalous Data

Prepare datasets containing:

- Null, empty, or missing values.
- Long strings, Unicode characters, and non-standard formats.
- Duplicate values or broken referential relationships.
- Negative numbers, large numbers, decimals, and data-type boundary values.
- Legacy records violating current rules.
- Records created or updated concurrently during backfill.

Do not arbitrarily alter or delete anomalous data just to make a migration pass. Define transformation rules, report exceptions, and obtain data owner approval.

### 4.4. Checking Completeness and Accuracy

After migration, verify:

- Before and after record counts per transformation rules.
- Aggregated counts by status or key categories.
- Foreign key relationships and uniqueness.
- Values transformed against an independent expected mapping.
- No unexpected record loss or duplicate creation.
- Exceptions logged with a handling plan.

For large datasets, use checksums, aggregates, or partition/batch reconciliation. Understand the limits of checks: matching total row counts does not prove every field value is accurate.

### 4.5. Testing Interruption and Rerun

Intentionally stop the migration at controllable checkpoints, restart it, and verify:

- No unintended inconsistent data states exist.
- Completed batches are not misapplied a second time.
- Incomplete batches can resume.
- Checkpoints and logs accurately reflect progress.
- The job leaves no unexpected locks or hanging transactions.

Simulate interruptions only in suitable test environments. Never run destructive tests on live data without a dedicated plan and approval.

## 5. Verifying Application-to-Schema Compatibility

During rolling deployments, old and new application code may access the same database simultaneously. Thus, test a version matrix rather than only pairing new application with new schema.

### 5.1. Compatibility Matrix

For schema changes, consider these combinations:

| Application | Old Schema | Expanding New Schema | Post-Contract Schema |
|---|---|---|---|
| Old version | Current state must work | Must continue working if rolling requires | Must not run if still dependent on dropped fields |
| Transition version | May need support for ordered rollout | Target state usually verified | Compatible only if code stopped using legacy structures |
| New version | May need compatibility during transition | Must work | Works after contract completes |

The actual matrix depends on architecture and release strategy. Identify which combinations can coexist and test them in a suitable environment.

### 5.2. Backward and Forward Compatibility

- **Backward compatibility:** the new version can work with old data or old contracts within the supported scope.
- **Forward compatibility:** the old version can keep working when encountering new data or contracts under designed rules.

Not every system must support both directions indefinitely. However, during transitions, know which direction is mandatory and collect evidence.

### 5.3. Testing Dual-Read/Dual-Write Behavior

If a transition version writes both old and new fields, verify:

- Both values update consistently.
- Failures between the two operations are handled cleanly.
- Old-version overwrites do not lose new data.
- Backfill does not overwrite newer changes.
- Reconciliation and drift detection exist.

Dual-write can create inconsistent states if the two writes are not atomic or one fails. Design ordering, retries, reconciliation, and observability carefully.

### 5.4. Verifying Consumers Still Using Old Structures

Before dropping old columns or endpoints, obtain evidence that:

- No running application version needs the old structure.
- Background jobs, reports, operational scripts, and support tools are updated.
- External consumers have migrated or have clear support deadlines.
- Access logs/metrics for the old structure show zero activity over an adequate observation window.

Do not rely solely on searching source code in one repository if external consumers or independently deployed jobs exist.

## 6. Verifying Deployment Configuration

Configuration directly controls application behavior. The same artifact can behave differently when endpoints, timeouts, pool sizes, feature flags, or profiles change.

### 6.1. Categorizing Configuration

- **Environment config:** endpoints, database names, brokers, regions, or storage buckets.
- **Behavioral config:** timeouts, retries, batch sizes, connection limits, and concurrency.
- **Feature flags:** toggling features or routing execution paths.
- **Security config:** issuer, audience, certificate references, permissions, and auth policies.
- **Secrets:** passwords, tokens, API keys, private keys, or credentials.
- **Operational config:** log levels, health checks, sampling, alerts, and telemetry.

### 6.2. Verifying Required Config and Default Values

Applications should validate required configurations at startup or prior to feature use. Missing endpoints or credentials should produce clear errors rather than silently falling back to defaults that might point to the wrong environment.

Verify:

- Variable names or config keys are accurate.
- Data types and valid value ranges.
- Whether defaults are safe.
- How duplicate or conflicting configs are resolved.
- Whether configs apply to the right processes and instances.
- Validation errors are clear without leaking secrets.

### 6.3. Checking Cross-Environment Consistency

Not every value should match across dev, test, staging, and production. Endpoints, credentials, and resources normally differ. What must align is config structure, data types, validation rules, and parameters affecting tested behavior.

Manage configurations with versioning or record sanitized snapshots so you know which config an instance runs. Never place secret values into snapshots or logs.

### 6.4. Checking Feature Flags

For each critical flag, establish:

- Default value and per-environment values.
- Who holds authority to change it.
- Scope: global, tenant, user group, or traffic percentage.
- Behavior when the flag cannot be read.
- How to roll back via the flag and the limits of doing so.
- When the flag will be removed after stabilization.

Test both branches while both are supported. For flags altering data or contracts, check compatibility across versions and data states.

### 6.5. Checking Secrets and Credential Rotation

Secrets must be provisioned via an approved secret manager, never stored in repositories or images. During rotation:

1. Issue the new credential via the supported mechanism.
2. Verify the application can use the new credential.
3. If transition is required, maintain dual validity for both credentials temporarily.
4. Update relevant instances and jobs.
5. Verify the old credential is no longer used.
6. Revoke the old credential per procedure.

Tests must verify auth errors, least-privilege permissions, and expired-credential behavior. Never print secrets or auth payloads in logs.

### 6.6. Detecting Configuration Drift

Live configuration can diverge from managed configuration due to manual edits, out-of-sync updates, or stale secret references. Compare declared config against running instance config while stripping sensitive values. Investigate any out-of-band changes and restore the canonical managed source.

## 7. Testing API, Event, and Data-Exchange Compatibility

Compatibility extends beyond the database. Services deploy independently, so communication contracts must support transition windows.

### 7.1. Adding and Changing Fields

Adding optional fields is usually less risky than renaming or removing fields, yet you must verify whether consumers handle unknown fields. Some consumers reject payloads with new fields if schemas or parsers are strict.

Verify:

- Does the new field have a default value or missing-field rule?
- Do older consumers safely ignore unknown fields?
- Does the provider continue returning legacy fields during transition?
- Have data types, formats, and nullability changed?
- Do new enum values break older consumers?

### 7.2. Event and Message Schemas

For asynchronous events, test new producers with old consumers and old producers with new consumers if both versions can coexist. Examine ordering, duplication, replay, dead-letter queues, and reading backlogged messages after deployment.

Do not remove or repurpose event fields while legacy messages remain in queues or may be replayed. Maintain clear versioning and compatibility policies.

### 7.3. Contract Tests and Consumer Verification

Contract tests verify that providers and consumers agree on requests, responses, schemas, and errors. Run contract verification before release when contracts change. However, contract tests alone do not prove full runtime behavior, load handling, or network config; pair them with appropriate integration tests.

### 7.4. API Versioning and Deprecation Windows

If a breaking change is needed, use a new version or transition phase per product policy. Notify consumers, track old-version usage, and retire it only when deprecation criteria are met.

## 8. Testing Deployment Strategies

The deployment strategy dictates which versions run together and how traffic shifts. Tests must simulate the exact sequence and intermediate states.

### 8.1. Rolling Deployment

Rolling deployment replaces instances in batches. For a period, old and new versions serve requests concurrently.

Verify:

- Are both versions compatible with schemas and contracts during overlap?
- Can requests hit either version and still process consistently?
- Are sessions, caches, and shared data compatible?
- Do new instances pass readiness checks before receiving traffic?
- Do old instances drain requests and terminate gracefully?
- If rollout pauses midway, is the system in a clear operational state?

### 8.2. Blue-Green Deployment

Blue-green maintains two environments or instance groups: the active serving one and the newly prepared one. Once verified, traffic cuts over to the new group.

Verify:

- Does the new environment have correct config, secrets, and connectivity?
- Are data or schemas shared and compatible?
- Do health checks and smoke tests run before shifting traffic?
- Does traffic switching preserve sessions and in-flight requests?
- Can traffic switch back to the old environment?
- Is the old environment still compatible with data written by the new environment?

Blue-green does not automatically make rollback safe if the new version wrote data the old version cannot understand.

### 8.3. Canary Deployment

Canary routes a portion of traffic or a user group to the new version before expanding.

Verify:

- Canary selection criteria and accurate routing.
- Monitored error rates, latency, throughput, and business metrics.
- Ability to distinguish traffic between new and old versions.
- Predefined conditions to expand or stop rollout.
- Ability to route traffic back to the stable version when thresholds breach.
- Compatibility of canary-written data with the old version.

Canary requires representative thresholds and observation windows. Shifting a tiny slice of traffic for a few seconds may miss defects that appear only over longer business cycles.

### 8.4. Strategy Comparison

| Strategy | Characteristics | Risks to Verify |
|---|---|---|
| Rolling | Old and new versions run concurrently while replacing instances | Cross-version compatibility, draining, readiness, and mid-rollout states |
| Blue-green | Prepare new group then switch traffic | Data sync, traffic cutover, sessions, and rollback |
| Canary | Gradually shift part of traffic | Routing, per-version metrics, stop thresholds, and data impact |
| Recreate/downtime | Stop old version then deploy new version | Downtime duration, backups, startup, and recovery |

No single strategy fits every system. Selection must consider architecture, availability requirements, data compatibility, and operational maturity.

## 9. Rollback, Roll-Forward, and Data Recovery

Application rollback and data rollback are distinct operations. A deployment can revert to older code, yet cannot simply undo migrations or transformed data.

### 9.1. Identifying Reversibility

For each step, classify:

- Directly reversible.
- Restorable from backup or snapshot.
- Requires a compensating migration.
- Not fully reversible due to side effects or new data generated.

State conditions and recovery time needed. Do not treat the mere existence of a `down` migration file as proof of safe rollback; reversing operations can lose data or fail to restore business semantics.

### 9.2. Application Rollback

Before reverting to an older version, verify:

- Is the current schema still compatible with old code?
- Was new data written in a format old code understands?
- Do new events or messages still exist in queues?
- Are configs and secrets still valid for the old version?
- Must traffic shift, workers stop, or queues drain first?

Without verified compatibility, rolling back code can worsen the incident.

### 9.3. Roll-Forward

Roll-forward deploys a follow-up fix to bring the system to a valid state. It can be safer when schemas or data changed in ways that cannot be reversed.

A roll-forward plan requires:

- Prepared and tested fix or compensating migration.
- Deployment conditions and dependency order.
- Post-fix data and behavior verification.
- Stop criteria if the fix also fails.
- Owner and coordination channel.

### 9.4. Backup and Restore

If recovery relies on backups, test recoverability rather than merely confirming the backup job ran. Verify:

- Does the backup cover the right scope and point in time?
- Can it restore into a test environment?
- Is restored data complete and consistent?
- Does restore duration meet recovery objectives?
- How are changes occurring after the backup point handled?

Never perform destructive restore tests on production as routine validation. Use approved rehearsal environments and procedures.

### 9.5. Rollback Trigger Criteria

Predefine measurable conditions, such as:

- Error rate exceeding threshold over an observation window.
- Severe data or transaction errors.
- Health check or dependency readiness failures.
- Canary latency or error rate breaching agreed thresholds.
- Migration failing to finish within the allowed window.
- Inability to verify data integrity.

Thresholds must fit the system and be set upfront, not invented ad hoc mid-incident.

## 10. Pre-Deployment Checks

Pre-deployment validation catches missing prerequisites before altering a live environment.

### 10.1. Verifying Artifacts and Provenance

- Matches approved commit, build, and version.
- Artifact unaltered after testing.
- Dependencies and images at exact expected versions.
- Signatures or checksums verified per process where applicable.
- Release notes and change lists match the artifact.

### 10.2. Verifying Migrations

- Migrations reviewed and tested on representative data.
- Migration order correct without skipping required intermediate versions.
- Duration, locks, and resources within limits.
- Backfill includes checkpoints, logging, and rerun capability.
- Post-migration data checks defined.
- Backup/restore or roll-forward plan prepared according to risk.

### 10.3. Verifying Configuration

- Required configs complete and valid.
- Endpoints point to the target environment.
- Secret references and access permissions work.
- Feature flags have correct values and clear owners.
- Timeouts, retries, pools, and resource limits are appropriate.
- No debug settings or unintended broad permissions exist.

### 10.4. Verifying Compatibility

- Old and new versions can coexist under the chosen strategy.
- APIs/events/schemas compatible with supported consumers.
- Background jobs and workers compatible with new data.
- Migrations do not drop fields still in use.
- Tests exist for critical transition states.

### 10.5. Verifying Operations

- Health checks, readiness, and liveness configured.
- Logs, metrics, traces, and alerts observable.
- Runbooks and release on-call ready.
- Deployment window and dependencies confirmed.
- Stop, rollback, or roll-forward criteria agreed upon.

## 11. Post-Deployment Checks

Deployment success does not guarantee the application works correctly. Post-deployment validation must verify both technical health and business behavior.

### 11.1. Health Checks and Readiness

Verify processes, database connections, brokers, and required services. Readiness must reflect whether an instance can serve requests, not merely whether the process is alive.

### 11.2. Post-Deployment Smoke Tests

Run a short but representative set of checks:

- Basic login or authentication.
- Safe test-data read/write.
- Key API calls.
- Minimal business flow within safe boundaries.
- Dependency connectivity and migration status checks.

Smoke tests must avoid side effects on real data or customers. If side-effect operations are unavoidable, use dedicated accounts and data designed for operational testing.

### 11.3. Post-Migration Data Verification

Check row counts, aggregates, constraints, exception records, and application read/write flows. For long backfills, track progress and anomalies per batch until completion.

### 11.4. Per-Version Metric Monitoring

Observe:

- Error rates and error types.
- Latency percentiles.
- Throughput and request counts.
- Timeout, retry, and dependency error rates.
- Success rates of critical business behaviors.
- Failed record counts, queue backlogs, or dead-letter counts.
- Migration status, backfill progress, and replication lag.

Segment by version, instance, or canary group to catch defects unique to the new release.

### 11.5. Checks After Traffic Shift

With blue-green or canary, verify traffic actually reaches the intended group, old instances drain cleanly, and requests are not double-processed. Check sessions, caches, and data written during the transition.

### 11.6. Ending Enhanced Observation

Only end enhanced monitoring when stability criteria hold over an adequate observation window, migrations finish, alerts are clear, and the responsible owner confirms. Do not conclude merely because the deployment job reported success.

## 12. Example: Migration Changing Shipping Address Structure

Suppose a system currently stores `shipping_address` as a single string. The new version needs separate `street`, `ward_code`, and `province_code` fields to support routing.

### 12.1. Risk Analysis

- Old application still reads and writes `shipping_address`.
- New application requires separated fields.
- Legacy data may lack ward or province codes.
- Backfill may fail to parse some free-form addresses.
- Reporting jobs and shipping services may still read the legacy field.
- Code rollback must preserve ability to read converted data.

### 12.2. Change Sequence

1. Add new columns as nullable.
2. Deploy code that reads new data if present, otherwise falling back to the legacy field per transition rules.
3. Write new data via dual-write or a designed, tested single write path.
4. Run batched backfill on legacy data.
5. Reconcile record counts, parsed fields, and exception lists.
6. Switch consumers to new fields and monitor reads on the legacy field.
7. After the support window and verifying no legacy consumers remain, enforce suitable constraints.
8. Remove the legacy field in a separate deployment.

### 12.3. Required Tests

- Migration from an empty database and from legacy schemas.
- Complete, missing, malformed, and Unicode address data.
- Backfill rerun after mid-batch interruption.
- Old application operating after new columns are added.
- New application reading old and new data per transition rules.
- Dual-write causing no divergence when one operation fails.
- Shipping and reporting consumers reading the right fields.
- Code rollback during the expanded schema phase.
- Contract migration after legacy field consumers are gone.

### 12.4. Completion Criteria

The migration is complete only when data is processed or exceptions are intentionally accepted, consumers are verified, operational metrics are stable, and conditions for removing legacy structures are met. Do not rely solely on the backfill script exiting with a zero status code.

## 13. Example: Checking Configuration and Secret Rotation

Suppose an order service switches from partner API `partner-v1` to `partner-v2` and the provider requires API key rotation.

### 13.1. Risks

- New endpoint may target the wrong environment.
- New API key not yet provisioned to all instances.
- Some instances still use the old key during rolling deployment.
- New response schema has different fields or error codes.
- Different timeouts or retries may generate duplicate requests.

### 13.2. Pre-Deployment Checks

- Verify test endpoint and new credentials in sandbox.
- Run contract tests against v2 schema.
- Check application handling of new responses and errors.
- Verify new key permissions match required scope.
- Determine overlap window where both keys are valid if supported by provider.
- Verify timeout and idempotency settings.

### 13.3. During-Deployment Checks

- Update secret references and confirm instances pick up new config.
- Monitor auth errors by version/instance.
- Verify requests actually hit the v2 endpoint.
- Retain ability to revert to old endpoint/key during the approved transition window.
- Revoke the old key only after confirming zero usage.

### 13.4. Post-Deployment Checks

Run safe smoke tests via sandbox or approved test transactions, inspect sanitized requests/responses, monitor errors, and verify no duplicate side effects occur. If auth errors spike, halt rollout at defined thresholds and execute recovery.

## 14. Release Verification Matrix

A matrix helps the team see which conditions are tested and which evidence is still missing.

| Phase | Migration/Schema | Config/Secrets | Compatibility | Operations |
|---|---|---|---|---|
| Pre-deployment | Upgrade paths, edge data, runtime and locks | Validation, endpoints, flags, permissions | Contracts, old/new versions | Artifacts, backups, runbooks, stop thresholds |
| During deployment | Migration status, backfill, consistency | Instance config and secret rotation | Rolling/blue-green/canary compatibility | Readiness, traffic, error rate, progress |
| Post-deployment | Data reconciliation and exceptions | Live config, drift | Consumers, API/events, background jobs | Smoke, SLIs, alerts, rollback/roll-forward readiness |

### 14.1. Result Classification

For each check, use clear statuses:

- `PASS`: executed and met criteria.
- `FAIL`: executed and detected a deviation.
- `BLOCKED`: unable to run due to missing prerequisites.
- `NOT RUN`: not yet executed.
- `INCONCLUSIVE`: executed, but evidence is insufficient to conclude.

Never collapse `BLOCKED`, `NOT RUN`, or `INCONCLUSIVE` into `PASS`. If release must proceed despite exceptions, record the risk, mitigations, and authorized acceptor.

## 15. Stop, Rollback, and Roll-Forward Criteria

Recovery decisions must be prepared before deployment. During an incident, operators need to know who holds stop authority, which thresholds trigger action, and how to verify post-recovery state.

### 15.1. Example Rollout Stop Criteria

- Migration errors or schema enters an indeterminate state.
- Backfill creates data discrepancies exceeding approved thresholds.
- New-version error rate or latency exceeds thresholds during observation window.
- Auth errors or dependency connection failures spike abnormally.
- Critical business flows fail.
- Signs of data loss, duplicate transactions, or permission violations appear.

Exact numerical thresholds must come from system baselines and SLOs. Never apply a single universal ratio to every service.

### 15.2. Recovery Decision Table

| Scenario | Potentially Suitable Action | Mandatory Verification |
|---|---|---|
| New code buggy; expanded schema still compatible with old code | Roll back code or shift traffic to old version | Verify new data remains readable by old code |
| Migration fails before modifying data | Stop, fix root cause, and rerun per procedure | Schema and transactions in deterministic state |
| Backfill partially completed | Resume or rerun from checkpoint | Idempotency, counts, and consistency |
| Data already converted to new format | May need roll-forward or compensating migration | Target version's ability to read data |
| Misconfiguration/wrong secret | Restore verified config or reissue secret | Connections, permissions, and instance state |
| Incompatible consumer | Stop rollout expansion, restore contract, or deploy compatible consumer | Queues, backlogged messages, and written data |

### 15.3. Post-Recovery Verification

After rollback or roll-forward, recheck health, business flows, data, queues, migration state, and metrics. Record the impact window, actions taken, and data requiring reconciliation.

## 16. Release Evidence and Records

Every release decision must trace back to versions, migrations, configurations, and check results.

Records should include:

- Commits, builds, artifacts, and image versions/digests per policy.
- List of migrations and execution order.
- Migration test results on representative schemas/data.
- Data completeness and accuracy verification reports.
- Non-sensitive configuration or sanitized fingerprints/snapshots.
- Contract/API versions and compatibility test results.
- Deployment strategy, canary percentages, or rolling order.
- Pre-deployment and post-deployment check results.
- Relevant logs, metrics, traces, and test run IDs.
- Go/no-go decision, exceptions, and risk acceptors.
- Rollback/roll-forward plans and rehearsal results if available.

Never store secrets, tokens, or sensitive data in release artifacts. Apply access controls and retention periods matching organizational policy.

## 17. End-to-End Deployment Verification Process

A reference process:

1. **Intake release candidate:** identify artifact, commit, scope, and owner.
2. **Analyze changes:** list schema, data, config, secrets, API/events, and dependencies.
3. **Assess risks:** determine consequences, intermediate states, and coexisting versions.
4. **Design tests:** choose upgrade paths, data validation, compatibility, config, and operational checks.
5. **Test migrations:** use representative data, measure locks/runtime, and verify rerun safety.
6. **Verify configuration:** check endpoints, secrets, flags, permissions, and defaults.
7. **Verify compatibility:** test consumer/provider contracts, schemas, and version combinations.
8. **Rehearse deployment:** execute under planned strategy, including intermediate states and recovery.
9. **Pre-deployment gate:** confirm artifacts, backups, runbooks, observability, and stop criteria.
10. **Controlled deployment:** monitor migrations, instances, traffic, and errors.
11. **Post-deployment validation:** run smoke tests, reconcile data, and track per-version metrics.
12. **Decide to proceed or recover:** based on agreed thresholds and evidence.
13. **Conclude observation:** confirm stability, archive records, and log improvement items.

## 18. Common Mistakes

### 18.1. Testing Migrations Only on Empty Databases

Fresh databases fail to represent legacy data, edge-case anomalies, or production scale. Test upgrade paths and data with realistic distributions.

### 18.2. Adding Constraints Before Data Is Ready

New constraints can fail or block writes if legacy data is not backfilled. Audit data, handle exceptions, and enforce constraints in phases.

### 18.3. Removing Old Structures in the Same Release

Rolling deployments may still have instances or consumers reading old fields. Use expand-contract and confirm zero remaining consumers before contracting.

### 18.4. Assuming Migrations Can Auto-Rollback

Data transformations can lose information or be irreversible. Verify backups, restores, compensating migrations, and roll-forward instead of relying solely on down scripts.

### 18.5. Checking Configuration by Printing the Entire Environment

Logs can expose credentials and sensitive data. Log only key names, validation statuses, and approved non-sensitive values.

### 18.6. Skipping Coexistence Version Testing

Testing only the new version after all instances update misses defects during rolling deployments. Test real coexisting version and schema combinations.

### 18.7. Treating Deployment Job Success as Release Success

Jobs can finish while business behavior, data, or dependencies remain broken. Require smoke tests, post-deployment checks, and metric monitoring.

### 18.8. Skipping Post-Backfill Data Verification

A script finishing cleanly does not prove every row transformed accurately. Reconcile counts, mappings, exceptions, and consistency.

### 18.9. Running Canary Without Segmented Metrics

Without separating new and old version traffic, canary errors are masked by aggregate metrics. Tag telemetry with version/instance and define stop thresholds.

### 18.10. Rolling Back Code While Forgetting Data and Messages

Old code may fail to read new data or emitted new messages. Evaluate schemas, payloads, queues, and side effects before reverting to an older version.

## 19. Pre- and Post-Deployment Review Checklist

### 19.1. Pre-Deployment

- [ ] Change scope and dependencies are mapped.
- [ ] Schema and data migrations are reviewed, tested, and clearly ordered.
- [ ] Upgrade paths from supported versions have been tested.
- [ ] Edge data, anomalous data, and completeness are verified.
- [ ] Migrations have appropriate runtime, lock, and resource bounds.
- [ ] Backfills have checkpoints, rerun safety, and exception reporting.
- [ ] Old/new applications are compatible during coexistence.
- [ ] APIs, events, and consumers are verified against contracts.
- [ ] Configuration, endpoints, feature flags, and secrets are safely verified.
- [ ] Artifacts and images match exact versions with traceable provenance.
- [ ] Backup/restore or roll-forward plans match risk levels.
- [ ] Health checks, telemetry, runbooks, and owners are ready.
- [ ] Go/no-go and rollout stop criteria are agreed upon.

### 19.2. During and Post-Deployment

- [ ] Migration and deployment order matches plan.
- [ ] Schema state and backfill progress are monitored.
- [ ] New instances pass readiness before receiving traffic.
- [ ] Old/new versions function properly during transition.
- [ ] Configs and secrets are effective across instances.
- [ ] Smoke tests and critical business flows pass.
- [ ] Post-migration data is reconciled.
- [ ] Error rates, latency, dependencies, and business metrics are within thresholds.
- [ ] Traffic shifts cleanly and old instances drain safely.
- [ ] No unexpected duplicate messages, transactions, or side effects occur.
- [ ] Exceptions and residual risks are recorded with assigned acceptors.
- [ ] Release records and evidence are stored securely.

## 20. Conclusion

Verifying migrations, configurations, and compatibility is an essential component of a release testing strategy. Migrations must be tested on representative data and schemas, ordered clearly for deployment, safe to rerun, and verifiable for completeness. Configurations require validation, environment separation, and secure secret handling. Compatibility must be evaluated across application versions, schemas, APIs, and consumers that may coexist during transitions.

Teams must verify before, during, and after deployment; prepare stop, rollback, or roll-forward criteria; and monitor both technical health and business behavior. A deployment job succeeding is only one piece of evidence. Reliable release decisions must rest on data state, live configuration, compatibility, smoke/regression results, and predefined operational metrics. When all conditions and exceptions are recorded transparently, teams can deploy changes more safely and recover under control when conditions are not met.
