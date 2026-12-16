# Deploying Specifications, Preflight Validation, and Rollback Capability

A declarative system typically stores intent in SQL, DSLs, schemas, rule sets, or desired-state documents. When those changes reach a live environment, the engine interprets the specification and may read data, write outputs, provision resources, or alter running configurations. Deploying a specification therefore requires preflight validation, version control, observable rollout, and recovery mechanisms.

Safe deployment starts before sending a specification to the runtime. Syntax, schemas, semantics, permissions, dependencies, resources, and compatibility must be verified first. Only then should an execution plan or dry-run be generated to preview intended changes. During rollout, scope deployments by environment, tenant, partition, or resource group; observe live outcomes and halt if metrics breach thresholds. If errors arise, choose between rollback and roll-forward based on the change type and data reversibility.

This lesson presents specification versioning, preflight validation, dry-runs, rollouts, migrations, rollbacks, and recovery across SQL, Java pipelines, logic/constraints, DSLs, and desired-state controllers.

## 1. Specifications Are Artifacts Requiring Version Control

A declarative specification may look like a small config file, yet it can govern:

- Which data sources are read.
- Which predicates filter or transform data.
- Which business rules apply.
- Which schemas or contracts are published.
- Which resources are created, modified, or deleted.
- Which permissions and runtime limits apply.

Therefore, specifications must be managed like source code and deployable artifacts:

- Clear versions or revisions.
- Change history and accountable owners.
- Appropriate review and approval.
- Automated validation.
- Visibility into which artifact is deployed per environment.
- Ability to restore previous content.
- Links to builds, dependencies, policies, and execution results.

Never manually edit live production specifications without creating an auditable revision. During an incident, operations teams must know the exact version applied.

### Desired State vs. Deployed State

Distinguish:

- **Source specification:** content stored in a repository or catalog.
- **Approved specification:** revision that passed review and validation.
- **Desired state:** revision requested for deployment in an environment.
- **Observed state:** runtime state observed by the controller or engine.
- **Effective state:** actual configuration and behavior after the engine resolves defaults, dependencies, policies, and runtime options.

These states can diverge. A new commit does not mean production has converged to it; a controller accepting desired state does not mean every resource updated successfully.

## 2. Versioning Specifications and Contracts

Versioning lets engines, producers, and consumers agree on which contract they use.

### Document Version

Metadata can live inside the file:

~~~yaml
apiVersion: declarative.example/v2
kind: RevenueReport
metadata:
  name: daily-revenue
  revision: 17
spec:
  source: reporting.orders
  groupBy:
    - region
  measures:
    - name: revenue
      expression: sum(total)
~~~

This example only illustrates structure. Engines must explicitly define `apiVersion`, `kind`, `revision`, defaults, and validation rules.

### Schema Version Differs from Content Revision

- API/schema version describes the contract's structure and semantics.
- Revision/commit describes a specific content change.
- Engine version describes the runtime interpreting the specification.
- Dependency version describes functions, connectors, plugins, or libraries used.

Do not collapse all of these into one version number if they have independent lifecycles.

### Semantic Versioning and Compatibility

For public contracts, rules akin to semantic versioning can apply:

- Patch: bug fixes preserving the expected contract.
- Minor: backward-compatible additions.
- Major: changes that may break legacy consumers.

However, version numbers alone do not prove compatibility. Inspect schema diffs, behavior diffs, and consumer usage. Adding a field with a default can still break strict consumers; changing how a measure is computed can be a breaking change even without schema edits.

### Immutable Revisions

Once a revision is approved or deployed, do not modify its content in place. Create a new revision for changes. Immutable revisions support:

- Reproducible deployments.
- Comparing plans and behavior across runs.
- Incident traceability.
- Signature/provenance verification.
- Restoring prior content.

## 3. Dependencies and Deployment Environments

A specification may reference many components:

- Schemas/tables/views.
- Functions or DSL modules.
- Connectors and source endpoints.
- Policies and roles.
- Secret references.
- Runtime engines/plugins.
- External APIs or resource providers.

Before deploying, know which dependencies resolve to pinned versions and which resolve dynamically.

### Pin Versions When Reproducibility Matters

If a DSL calls `normalizeAddress`, changing that function's implementation alters outcomes even if the specification itself is unchanged. Pin function package versions or record dependency lockfiles to keep deployments reproducible.

### Separating Configuration and Secrets

Specifications should reference secrets by name/identity or managed secret version:

~~~yaml
source:
  connector: warehouse-reader
  credentialRef: secret://production/warehouse-reader
~~~

Never embed secret values in repositories, execution plans, logs, or artifacts. Clarify whether secret references resolve at validation time or runtime and which principal is authorized to read them.

### Promoting Across Environments

A built and validated artifact should promote through development, staging, and production without altering specification content. Environment differences should be passed through controlled parameters or environment bindings.

If each environment runs hand-edited specification files, staging outcomes no longer serve as reliable evidence for production.

## 4. Preflight: Validation Before Deployment

Preflight is the set of checks run before mutating runtime state. Its goal is catching bugs early and giving clear reasons to reject unsafe deployments.

### Validation Layers

| Layer | Checks | Example Failure |
|---|---|---|
| Syntax | Valid DSL/YAML/SQL syntax | Missing parenthesis or wrong field type |
| Schema | Required fields, types, enums, versions | Missing `apiVersion` |
| Semantic | Expressions and relations make sense | Invalid aggregate |
| Dependency | Resources/functions/connectors exist | Source table missing |
| Compatibility | Engine and consumers support the contract | Runtime does not recognize API version |
| Authorization | Principal has permission to run the plan | Lacks write access to sink |
| Resource budget | Sufficient capacity and quota | Exceeds memory limit |
| Policy | Security, compliance, naming rules | Public resource violates policy |
| Operational | Timeouts, retries, owner, rollback plan | Missing owner or health gate |

Not every error is detectable at compile time. Connectors can lose connectivity after preflight; live data may shift; resource providers may reject operations. Preflight lowers risk rather than guaranteeing deployment success.

### Validation Must Fail Closed

If the engine does not recognize a version or cannot verify required permissions, it must not default to allowing execution. Distinguish:

- Valid: all mandatory checks passed.
- Invalid: definite failure detected.
- Unknown/unverified: insufficient information to conclude.

Unknown must never be treated as valid. Non-critical warnings may be permitted, while security and data-safety checks require strict policies.

## 5. Schema and Semantic Validation

A document that parses cleanly can still be semantically wrong.

### Schema Validation

Verify:

- Supported `apiVersion` and `kind`.
- Presence of required fields.
- Valid types, ranges, enums, and formats.
- Unknown fields rejected or handled under published policy.
- Consistent application of defaults.
- Valid reference formats.
- No ambiguous duplicate keys in YAML/JSON.

### Semantic Validation

Example query:

~~~sql
SELECT region, SUM(total) AS revenue
FROM orders
GROUP BY region;
~~~

The parser accepts the syntax, while the semantic checker must also confirm:

- Source exists with compatible schema.
- `total` has a type supporting `SUM`.
- `region` is a valid grouping expression.
- Functions resolve to the right versions.
- Principal is authorized to read the source.
- The plan does not produce output exceeding quotas.

### Static Analysis for Specifications

Before execution, static checks can catch:

- Unsatisfiable predicates.
- Unused fields.
- Incompatible join keys.
- Unreachable or conflicting rules.
- Trivially `UNSAT` constraints.
- Duplicate resource identities.
- Sinks lacking schemas or write permissions.

Static analysis can have false positives and false negatives. Classify severity and provide clear explanations rather than returning a bare "validation failed."

## 6. Dry-Runs and Execution Plans

A dry-run previews what the engine intends to do if the specification is applied. It is essential for reviewing changes before side effects occur.

### What Should a Dry-Run Show?

- Resources to create, update, keep unchanged, or delete.
- Sources and sinks accessed.
- Schema diffs and field diffs.
- Logical/physical query plans.
- Policy decisions and applied scopes.
- Resolved dependencies.
- Estimated row counts, costs, or resource usage.
- Actions requiring approval.
- Steps that could not be verified upfront.

### Example Desired-State Plan

~~~text
Plan: deployment/api

  replicas: 3 -> 4
  image: registry.example/api:v12 -> registry.example/api:v13
  cpu request: unchanged
  secret reference: unchanged

Actions:
  UPDATE deployment/api
  WAIT rollout health

No delete actions.
~~~

The plan must make diffs and expected consequences clear enough for reviewers to spot unintended changes.

### Dry-Runs Are Not Transactions

Between dry-run and apply, live state can change. Another actor may edit a resource or revoke permissions. Therefore, apply must revalidate sensitive conditions and handle conflicts.

### Can Dry-Runs Have Side Effects?

Some systems call external providers to validate or resolve metadata. Ensure dry-runs never create resources, send messages, write data, or invoke side-effecting functions. Read-only lookups that consume heavy resources must still be budget-bounded.

## 7. Review and Approval Before Apply

Not every change requires the same level of approval.

### Risk Classification

| Level | Examples | Controls |
|---|---|---|
| Low | Label edits with no runtime impact | Automated validation |
| Medium | Query filter or internal output schema edits | Peer review and staging |
| High | Write path, migration, or permission edits | Owner approval, canary, and recovery plan |
| Very high | Data deletion, identity changes, or cluster policies | Explicit approval, staged execution, and audit |

### Reviewing Content and Plans

Reviewers should inspect:

- Source diff.
- Schema/API version diff.
- Resolved execution plan.
- Read/write/delete scope.
- Resource budgets.
- Compatibility impacts.
- Migration ordering.
- Rollback/roll-forward strategy.
- Owner and deployment window.

A tiny source diff can yield a massive physical plan. Reviewing the plan reveals real impact after defaults and dependencies resolve.

### Separation of Duties

The specification author does not necessarily hold authority to approve production permissions or execute apply. For sensitive changes, separating author, reviewer, and operator reduces errors and privilege misuse.

## 8. Deploying Across Environments

A typical pipeline:

~~~mermaid
flowchart LR
    A[Commit specification] --> B[Syntax and schema validation]
    B --> C[Semantic, dependency and policy checks]
    C --> D[Dry-run and plan review]
    D --> E[Development]
    E --> F[Staging / integration]
    F --> G[Canary or limited scope]
    G --> H[Production rollout]
    H --> I[Observe convergence and SLO]
~~~

### Development

Fast checks for syntax, unit tests, schemas, and core logic. Data is typically small and environments can be reset.

### Staging

Tests integration, permissions, connectors, migrations, and production-like workloads. Use production-identical artifacts and properly sanitized representative data.

### Canary

Apply to a small share of traffic, tenants, partitions, or resources. Compare new behavior against baseline.

### Production Rollout

Expand in stages gated by health checks. Halt if errors, latency, data quality, or drift exceed configured thresholds.

### Promote Rather Than Rebuild

Promote the exact validated artifact. Bind environment-specific values via versioned, independently validated configuration.

## 9. Rollout Strategies

No single rollout strategy fits every change.

### Rolling Update

Replace instances or workers in batches while serving live requests. Old and new versions must operate compatibly side by side during transition.

### Blue-Green Deployment

Stand up the new environment alongside the old one, verify it, and switch traffic. Account for shared datastores, sessions, queues, and side effects; switching traffic does not reverse already-written data.

### Canary Release

Expose the new version to a small share of traffic or resources. Expand scope once metrics look healthy. Pick representative canaries rather than easy, low-traffic tenants.

### Feature Flags

Decouple artifact deployment from behavior activation. Flags require owners, defaults, scopes, expiration dates, and audits. Clean up old flags to prevent permanent branching complexity.

### Batch Rollout

Apply by partition, tenant, namespace, or record group. Cap batch sizes and rates to limit load and failure scope.

### Choosing a Strategy by Change Characteristics

| Change Characteristics | Strategy to Consider |
|---|---|
| Stateless service | Rolling, canary, or blue-green |
| Read-only query | Traffic/tenant canary |
| Stateful stream processor | Rolling with state compatibility or parallel consumer |
| Schema migration | Expand-contract and ordered rollout |
| Desired-state resources | Reconcile by namespace/batch |
| Rule set | Shadow evaluation before enabling actions |
| Permission policy | Deny/allow testing and staged enforcement |

## 10. Pre-Deploy and Post-Deploy Verification

Preflight and post-deploy validation complement each other.

### Pre-Deploy

- Syntax/schema/semantic validation.
- Dependency and version compatibility.
- Authorization and secret references.
- Dry-run diffs and execution plans.
- Resource budgets.
- Test suites and migration checks.
- Rollback/roll-forward plans.
- Baseline metrics and health criteria.

### Post-Deploy

- Runtime version matches the intended artifact.
- Controllers converged to desired state.
- Query results or data quality invariants hold.
- Error rates, latency, and resource usage stay within bounds.
- No deletes/writes outside the plan.
- Legacy consumers continue functioning if a compatibility window applies.
- Audit events and deployment records are complete.

### Health Gates

Define concrete thresholds before rolling out, such as:

- Error rate increase stays below the allowed cap.
- p95 latency stays within SLO.
- Data quality checks pass.
- Reconciliation backlog does not grow unboundedly.
- No unexpected permission denials occur.
- No critical resource drift emerges.

Thresholds must reflect system baselines and SLOs—never picked retroactively after seeing results.

## 11. Data and Schema Migrations

Schema and data migrations are harder to roll back than application code because new data may already have been written and other consumers may already depend on the new schema.

### Expand-Contract Pattern

A safe schema deployment workflow:

1. **Expand:** add new fields/tables/indexes while old code keeps working.
2. **Dual compatibility:** new code reads both old and new schemas; writes compatibly.
3. **Backfill:** populate old records in retryable batches.
4. **Switch:** move consumers to the new fields/schema.
5. **Verify:** check completeness and consistency.
6. **Contract:** remove old fields in a separate release once all consumers have moved.

Never drop old fields immediately when adding new ones. Old consumers may still be running or deploying slowly.

### Migrations Must Be Idempotent

If a backfill job retries after a timeout, it must not duplicate records or corrupt outputs. Use stable keys, upserts, checkpoints, or batch markers.

### Backward and Forward Compatibility

- Backward compatibility: new versions read/understand old data or contracts.
- Forward compatibility: old versions can safely ignore or process new data/fields.

Specify clearly which consumers must maintain compatibility in which direction during rollout.

### Locks and Concurrency

Prevent concurrent duplicate migrations or conflicts with application writes. Use migration locks, advisory locks, maintenance windows, or batch coordination as appropriate. Check lock timeouts and failure resumption.

## 12. Rollback and Roll-Forward

Rollback restores a prior revision or behavior. Roll-forward creates a new revision to repair current state.

These serve different situations:

| Situation | Typically Appropriate Action |
|---|---|
| Incompatible app release, data unchanged | Roll back app/spec |
| Faulty feature flag | Disable flag or roll back behavior |
| Slow new query plan | Revert spec/optimizer settings |
| Expanded schema not yet contracted | Roll back app while keeping expanded schema |
| Backfill wrote bad data | Stop, scope damage, and repair/compensate |
| Data deleted or overwritten | Restore/point-in-time recovery or roll forward from authoritative source |
| API/resource already caused side effects | Reconcile/compensate per contract; do not assume automatic revert |

### Rollback Does Not Always Reverse Data

Suppose a new version sent payment requests or emitted events to external systems. Reverting the application binary does not recall payments or delete events already processed by consumers.

For irreversible side effects, you need:

- Idempotency keys.
- Outboxes and event versions.
- Controlled compensating actions.
- Reconciliation from an authoritative source of truth.
- Audits and traceability.

### Roll-Forward When Data Has Evolved

Once consumers depend on a new schema, reverting to an old schema can lose data or break newer consumers. Shipping a forward migration to fix bad data can be safer. Treat roll-forwards with the same planning, validation, and backups as any fresh deployment.

## 13. Designing a Rollback Plan

Write the rollback plan before deploying—never improvise during an incident.

Include:

- Trigger: metrics or conditions requiring pause/rollback.
- Owner: who holds decision authority.
- Target revision: version to restore.
- Scope: global vs. canary/tenant/partition.
- State compatibility: can the old version read current data?
- Side effects: which actions occurred and cannot auto-revert?
- Recovery: backups, restores, replays, or compensations.
- Verification: checks confirming rollback succeeded.
- Communication/audit: recording decisions and outcomes.

### Rollback Must Verify Dependencies

Reverting the application version while keeping a newer connector, schema, or function package can break compatibility. Pin or check the entire dependency graph, not just the application version.

### Retain Old Artifacts

Retain artifacts, specifications, dependency lockfiles, migrations, and policy revisions long enough to recover under retention policy. A single Git tag does not guarantee old container images, plugins, or external dependencies remain fetchable.

## 14. Rollback for SQL and Query Specifications

Declarative queries typically have fewer side effects than write pipelines, yet can still mutate state when creating tables, writing outputs, or running DML.

### Read-Only Queries

For reporting queries:

- Store SQL revisions and parameter schemas.
- Compare logical/physical plans.
- Canary a slice of traffic.
- Monitor latency, scan volumes, and output correctness.
- Revert the query revision if plans or semantics miss targets.

### DML and Materialized Outputs

For `INSERT`, `UPDATE`, `MERGE`, or materialized table refreshes:

- Record a batch/run ID.
- Define transaction boundaries.
- Verify row counts and invariants before committing if possible.
- Store checkpoints or source snapshots.
- Design deletes/compensations keyed by run ID if needed.
- Never delete old outputs before verifying new outputs.

Example writing to a versioned run table:

~~~sql
INSERT INTO reporting.daily_revenue_runs
    (run_id, report_date, region, revenue)
SELECT
    :run_id,
    :report_date,
    region,
    SUM(total)
FROM sales.orders
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY region;
~~~

Recording `run_id` aids traceability and enables cleaning up a specific run under policy. By itself it does not make operations safe; you still need unique constraints, transactions, and duplicate checks.

### Plan Regressions

A SQL revision may preserve results while executing a slower physical plan. Compare estimated/actual rows, join orders, spills, scan volumes, and latencies on representative data before full rollout.

## 15. Rollback for Java Streams and Pipelines

Java Stream pipelines typically ship inside application releases, yet batch/event pipelines may already have written outputs or checkpoints.

### Application Rollback

Maintain immutable build artifacts, compatible configs, and migration contracts so old versions can run again.

### Batch Processing

Record:

- Input ranges or snapshot IDs.
- Job version.
- Output partition/run IDs.
- Checkpoints and progress.
- Idempotency keys.
- Output schema version.

If a job fails midway, resume from checkpoints or re-run batches with idempotent semantics. Never re-run everything blindly when side effects are unprotected.

### Stream Processing

Stateful stream processors must check state schema compatibility. A new version may change keys, windows, aggregation state, or serialization formats. Rolling back old binaries fails if they cannot read new state.

You may need:

- Pre-rollout savepoints/checkpoints.
- Dual-run or shadow processing.
- Versioned state serializers.
- Replay from durable logs.
- State migrations.
- Controlled draining and handoff.

## 16. Rollback for Logic, Constraints, and Rule Engines

Rule sets or constraint models can alter decisions across many downstream systems.

### Shadow Evaluation

Run the new rule version alongside the current version without executing actions. Compare:

- Rule match counts.
- Classification outcomes.
- Solution counts/types.
- Records with differing decisions.
- Execution time and resource budgets.

Shadow mode must ensure invoked functions produce no side effects. If the rule engine triggers actions, separate evaluation from action execution.

### Versioning Rules and Models

Attach revisions to rule sets, models, solver configs, and input schemas. Store decision traces sufficient to reproduce outcomes without over-retaining sensitive data.

### When Rules Have Already Triggered Side Effects

If new rules already sent messages or updated resources, rolling back the rule set only stops future actions. Handle past actions via compensation or reconciliation. Never assume the old rule version will automatically undo state.

## 17. Rollback for Desired-State Controllers

Desired-state controllers continuously compare desired and observed states. Reverting a manifest to a prior revision causes the controller to converge back toward the prior state according to resource semantics.

### Procedure

1. Retain the current and previous desired revisions.
2. Run diff/plan on the target revision.
3. Check whether resources changed outside owner scope.
4. Apply by batch/namespace.
5. Monitor reconciliation status and health.
6. On failure, revert desired revision or create a corrective revision.
7. Observe controller convergence and verify side effects.

### Not Every Field Rolls Back Safely

Examples:

- Replicas can usually scale back down.
- Image tags can revert if the old image still exists.
- Secret rotations may require retaining old credentials during overlap.
- PVCs/data volumes do not automatically revert contents when manifests revert.
- Deleting resources can destroy out-of-cluster state.

### Ownership and Drift

Other controllers or operators may edit resources during rollback. Check field ownership, conflicts, and sources of truth. Never overwrite fields outside the controller's ownership.

## 18. Safe Database Migrations and Rollbacks

Schema migrations require caution because DDL may not be transactional and locking/behavior varies by database.

### Classifying Migrations

- Additive: adding columns/tables/indexes.
- Transformative: backfilling or converting values.
- Destructive: dropping/renaming fields, deleting data.
- Constraint tightening: adding `NOT NULL`, `UNIQUE`, foreign keys, or checks.

Additive changes are far easier to keep compatible than destructive ones. Before destructive changes, confirm zero consumers rely on the old schema.

### Migration Rollbacks

A migration having a down script does not mean the down script restores lost data. Once a column is dropped or a lossy transform runs, down migrations cannot recreate old data without backups/snapshots.

Before risky migrations:

- Verify backups/point-in-time recovery.
- Take required snapshots or exports.
- Document restore steps and expected recovery time.
- Assign an accountable owner.
- Run pre/post validations.
- Handle writes occurring during the migration.

### Migration Locks and Version Tables

Use migration history tables to track applied scripts. Prevent two deployments from running migrations concurrently. If a migration fails, record clear state so operators know whether to retry, resume, or repair manually.

## 19. Data Contracts and Consumer Compatibility

One specification can serve multiple consumers. Schema or semantic changes must account for every dependent consumer.

### Consumer-Driven Contract Tests

Consumers publish the fields, types, ordering, and behaviors they depend on. Producers run contract tests before releasing changes.

### Schema Evolution

Changes typically needing review:

- Adding optional fields.
- Adding required fields.
- Changing types or precision.
- Changing enum values.
- Changing nullability.
- Changing timezones/formats.
- Changing field semantics without changing names.
- Changing ordering or duplicate behavior.

Even adding an optional field can break strict deserializers. Widening a type from integer to decimal can fail if old consumers cast to integer.

### Deprecation Windows

When removing fields/APIs:

1. Mark deprecated.
2. Notify owners and consumers.
3. Collect usage telemetry.
4. Provide replacements.
5. Wait for consumers to migrate.
6. Remove only after deadlines pass and valid usage reaches zero.

## 20. Rollout Policies and Feature Flags

Feature flags separate artifact deployment from behavior activation.

### Required Flag Metadata

- Owner.
- Purpose.
- Default value.
- Scope/targeting.
- Expiration date.
- Rollback behavior.
- Audit history.

### Flags Do Not Replace Authorization

Hiding a feature behind a flag does not remove caller permissions on the API. Authorization must still be enforced at runtime.

### Avoid Flag Interactions

Multiple interacting flags create exponential behavioral combinations that are hard to test. Limit related flags, track dependencies, and clean up flags once rollouts finish.

## 21. Observability and Rollout Halt Decisions

Rollouts must be data-driven:

- Deployment revision and stage.
- Updated vs. total resources.
- Reconciliation successes/failures.
- Error/timeout rates.
- p50/p95/p99 latency.
- CPU, memory, I/O, and network.
- Data quality and result diffs.
- Unexpected permission denials.
- Queue depth, lag, and retries.
- Actions outside the plan.

### Comparing Against Baseline

Canaries must compare the new cohort against the control cohort over the same time window, traffic mix, and conditions. If load or data differs substantially, metric differences may not stem from the new version.

### Automated Pause/Rollback

Auto-pause when:

- Error rate exceeds threshold.
- Consecutive health checks fail.
- Data invariants are violated.
- Reconciliation backlog grows unchecked.
- Resource usage breaches budget.
- Unexpected deletes or writes occur outside the plan.

Enable automated rollback only when the rollback path has been tested and is safe for current data state. When uncertain, auto-pause and require an explicit decision.

## 22. Recovery: Backup, Restore, Replay, and Compensation

Reverting a revision is only one part of recovery.

### Backup and Restore

Backups must be tested for restore integrity, consistency, and restore duration. An untested backup file does not prove recoverability.

### Point-in-Time Recovery

For databases supporting PITR, restore to just before the failure. Decide how to handle valid transactions that occurred afterward and how to cut traffic over to the restored instance.

### Replay

With durable event logs, replay from an offset/checkpoint. Consumers must be idempotent or deduplicate so side effects do not repeat.

### Compensation

Operations that cannot revert by resetting state may require compensating operations—for example, refunding a captured payment or emitting a correction event. Compensation is a new business operation requiring authorization, auditing, and idempotency.

### Reconciliation

For desired state, restore the desired spec or publish a corrective spec so the controller converges resources back to intended state. Distinguish drift repairable automatically from stateful data needing restore/compensation.

## 23. Rehearsing Rollback and Recovery

Never wait for a production incident to test rollback.

### Game Days

Pick a controlled change and rehearse:

- A canary causing elevated latency.
- A migration failing mid-run.
- Revoked connector credentials.
- A controller failing to converge.
- A consumer failing to parse a new schema.
- A stream processor failing to load a checkpoint.

Measure detection time, decision time, recovery time, and affected data.

### Verifying Runbooks

Runbooks should include:

- Triggers and severity levels.
- Incident coordinator.
- Artifacts/revisions to restore.
- Tested commands or actions.
- Dependency checks.
- How to pause traffic/jobs/controllers.
- Restore/replay/compensation steps.
- Post-recovery validation.

### RTO and RPO

- RTO: target time to restore service.
- RPO: maximum acceptable data loss measured in time.

Rollback strategies and backup cadences must align with RTO/RPO. You cannot promise recovery in minutes if database restores take hours.

## 24. Example Controlled Deployment

Suppose a revenue reporting specification changes:

### New Revision

~~~yaml
apiVersion: reports.example/v2
kind: RevenueReport
metadata:
  name: daily-revenue
  revision: 18
spec:
  source: reporting.orders_v2
  groupBy: [region]
  measure:
    name: revenue
    expression: sum(net_total)
  output: reporting.daily_revenue_v2
~~~

### Preflight

- `orders_v2` schema exists.
- `net_total` has an appropriate numeric type.
- Principal has `SELECT` on source columns.
- Principal has `INSERT` on output.
- Function/dependency versions are pinned.
- Query plan stays within scan budget.
- Output schema is compatible with consumers.
- Dry-run shows no delete actions.

### Rollout

1. Run unit/integration/contract tests.
2. Run query in shadow mode to compare against revision 17.
3. Write outputs to a new versioned table.
4. Compare aggregates by region and date.
5. Canary a small group of report consumers.
6. Monitor latency, errors, and data quality.
7. Move consumers to v2 once gates pass.
8. Retain v1 through the deprecation window.

### Recovery

If query v2 produces wrong results while v1 output remains intact:

- Stop the v2 job.
- Halt migrating remaining consumers.
- Point consumers back to v1.
- Record `run_id` and delete/flag bad v2 output per policy.
- Fix the specification as revision 19 and re-run validation.

If v2 outputs already triggered downstream side effects, trace consumers and perform compensation or correction. Reverting the YAML file alone cannot undo propagated data.

## 25. Common Mistakes

**Checking syntax only.** Documents parse cleanly while dependencies, permissions, or semantics fail. Add semantic, authorization, and compatibility checks.

**Dry-run then apply without revalidation.** State can shift between steps. Re-check conflicts and permissions on apply.

**Deploying different content across environments.** Staging ceases to represent production. Promote identical artifacts and bind configs cleanly.

**Reviewing source without reviewing plans.** Small source edits can create many resources or huge scans. Inspect resolved diffs and plans.

**Using one rollout strategy for all changes.** Stateful pipelines, schemas, and stateless services have different needs. Choose by compatibility and side effects.

**Rolling back binaries and assuming data reverted.** Side effects and migrations persist. Maintain separate data recovery/compensation plans.

**Writing down migrations without checking data loss.** Down scripts cannot restore dropped columns. Keep backups and use expand-contract.

**Not pinning dependencies.** Old specs run against new functions/connectors and yield different results. Pin or record dependency versions.

**Picking only easy canary cohorts.** Misses hot tenants or skewed data. Choose representative cohorts including heavy-user profiles.

**Auto-rolling back every error.** Some rollbacks cause further data loss. Auto-pause first; enable auto-rollback only for thoroughly rehearsed safe actions.

**Not retaining old artifacts.** Revisions exist while images/plugins/dependencies are deleted. Retain artifacts per retention policy.

## 26. Safe Specification Deployment Workflow

1. Create an immutable revision with an owner.
2. Pin required schema, engine, and dependency versions.
3. Validate syntax, schemas, semantics, and references.
4. Check authorization, secret references, and resource budgets.
5. Generate dry-runs/plans and archive diffs.
6. Review risks, compatibility, migrations, and recovery plans.
7. Run unit, integration, contract, and data validation tests.
8. Promote artifacts through development and staging.
9. Roll out via canary or batches with health gates.
10. Monitor convergence, SLOs, and side effects.
11. Expand rollout when thresholds hold.
12. Pause/roll back/roll forward depending on error type and created state.
13. Verify outcomes, record audits, and update deployment records.
14. Clean up feature flags, compatibility shims, and legacy revisions per deprecation policy.

## 27. Pre-Production Deployment Checklist

- Does the specification have a version, owner, and immutable revision?
- Is engine/schema/dependency compatibility verified?
- Are secrets referenced safely without embedding them in artifacts?
- Did syntax, schema, and semantic validations pass?
- Are dependencies and authorizations verified?
- Do dry-runs/plans reveal all reads, writes, deletes, and resource changes?
- Are unknown/unverified checks handled per policy?
- Does the staging artifact match the production artifact?
- Do contract tests cover key consumers?
- Do migrations follow expand-contract or an equivalent strategy?
- Does rollout use canary/batching and health gates?
- Are baseline metrics and rollback triggers defined upfront?
- Does the rollback plan address application, schema, data, and external side effects?
- Have backups/restores/replays/compensations been verified where required?
- Are old artifacts and dependencies needed for recovery still available?
- Do audits capture revision, actor, approvals, plans, and outcomes?

## 28. Self-Check Questions

1. Why must declarative specifications be versioned like source code?
2. Distinguish source specification, desired state, observed state, and effective state.
3. Which validation layers beyond syntax must preflight checks cover?
4. How does a dry-run differ from a transaction and an apply?
5. Why should resolved plans be reviewed rather than only source diffs?
6. When should canary, rolling, blue-green, or batch rollouts be used?
7. How does expand-contract keep schema migrations compatible?
8. Why does rolling back an application not automatically revert data or side effects?
9. When is roll-forward safer than rollback?
10. What must a stateful stream processor prepare before rollback?
11. Which resources can a desired-state controller restore, and what cannot it automatically restore?
12. How do RTO and RPO shape recovery strategy?
13. Why rehearse rollbacks and restores before incidents occur?

Safe specification deployment is a chain of controls spanning versioning, validation, dry-run, review, rollout, observability, and recovery. Rollback is trustworthy only when you know exactly which data, schemas, dependencies, and side effects changed. Design reversibility when authoring the specification, use canaries and health gates to bound failures, and prepare roll-forward, restore, replay, or compensation for changes that cannot be undone by switching a version number alone.
