# Coordinating Migrations, Production Approvals, and Rollback Paths

## Learning Objectives

After completing this lesson in the **CI/CD Integration** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Design a release flow combining database/schema migrations, application deployments, and post-deploy checks.
2. Distinguish backward-compatible migrations from breaking migrations, and apply the expand-contract strategy.
3. Sequence migration execution across multiple interdependent services.
4. Establish production approval gates with reviewers, owners, change records, and test evidence.
5. Integrate Backstage Software Catalog, Scaffolder, and TechDocs to surface release status and link operational procedures.
6. Distinguish the role of Backstage from CI/CD platforms, migration tools, and deployment controllers.
7. Execute canary, blue-green, or progressive delivery with health checks and clear halt conditions.
8. Build rollback plans covering application, traffic, feature flags, and databases.
9. Recognize when database rollback is unsafe and rolling forward is required.
10. Test pipelines, approvals, migrations, and recovery in staging before production use.

## 1. Why Coordinate Migrations, Production Approvals, and Rollbacks?

A single release often changes multiple components simultaneously: application code, database schemas, data, API contracts, configuration, feature flags, and infrastructure. If steps execute out of order, a service can suffer an outage even when every individual job succeeds.

For example, a new version of `payments-api` requires a `payment_status` column in the database. If the pipeline deploys the application before creating the column, new requests will fail. If the pipeline drops the old `status` column in the same release, the previous application version can no longer run and rolling back code becomes dangerous.

A safe release must answer:

- **Migration:** which schema or data changes must run before, during, or after deployment?
- **Approval:** who is accountable for approving production changes and based on what evidence?
- **Deployment:** how many instances or what percentage of traffic receives the release before expanding?
- **Rollback:** when health checks fail, how can we revert to the prior version?
- **Data safety:** did the migration modify data in a non-reversible way?
- **Coordination:** will dependent services remain compatible with the new version throughout the rollout?

With DEVOPS_BACKSTAGE, developers need visibility into service owners, release runs, migration status, approvals, deployment states, and runbooks from one unified entry point.

## 2. Role of Backstage in the Release Workflow

Backstage is a developer portal. The Software Catalog describes Components, owners, dependencies, and links to operational tools. Scaffolder can initiate workflows or request pipelines to perform tasks. Integrated CI/CD and deployment plugins let users track builds, releases, deployments, and related systems.

Backstage is not a migration engine or a production deployment controller. Dedicated specialized systems still execute migration commands, enforce approvals, shift traffic, and perform rollbacks.

| Component | Primary Responsibility |
| --- | --- |
| Backstage Software Catalog | Stores ownership, dependencies, metadata, and operational links |
| Backstage Scaffolder | Scaffolds repositories, opens change requests, or triggers CI/CD workflows |
| CI/CD platform | Runs builds, tests, migration jobs, approval gates, and release workflows |
| Migration tool | Manages schema versions, migration order, checksums, and migration state |
| Deployment controller | Executes canary/blue-green rollouts, monitors health, and shifts traffic |
| Observability platform | Provides metrics, logs, traces, and alerts for rollout decisions |
| Incident/change process | Records approvers, risks, timestamps, and change outcomes |

A key principle: Backstage displays and connects processes; CI/CD and deployment platforms enforce policy. Never rely solely on hiding a Deploy button in the UI to protect production.

### 2.1. Overall Release Flow

~~~mermaid
flowchart TD
    PR["Pull Request"] --> CI["Build, test, dependency checks"]
    CI --> STAGE["Deploy staging"]
    STAGE --> VERIFY["Integration, migration and smoke tests"]
    VERIFY --> READY{"Release evidence passes?"}
    READY -- "No" --> FIX["Fix issues / create new release"]
    READY -- "Yes" --> APPROVAL["Production approval"]
    APPROVAL --> EXPAND["Production expand migration"]
    EXPAND --> CANARY["Deploy canary / blue-green"]
    CANARY --> HEALTH{"Metrics and health pass?"}
    HEALTH -- "No" --> STOP["Stop rollout"]
    STOP --> ROLLBACK["Rollback app/traffic or roll-forward"]
    HEALTH -- "Yes" --> FULL["Complete rollout"]
    FULL --> CONTRACT["Contract migration in later release"]
    FULL --> CATALOG["Update release evidence in Catalog"]
~~~

The flow above is a general pattern. Not every release requires a migration or manual approval. Select gates according to risk level and organizational policy.

## 3. Classifying Migrations Before Writing Pipelines

A migration is a versioned change to schema or data. Before deciding job ordering, identify which category the migration belongs to.

| Migration Type | Examples | Primary Risks |
| --- | --- | --- |
| Schema additive | Adding nullable columns, new tables, or indexes | Locks, storage, index build duration, compatibility |
| Schema destructive | Dropping columns/tables, incompatible type changes | Old versions can no longer run |
| Data migration | Backfilling data, normalizing states | Runtime duration, corrupted data, duplicate updates |
| Permission migration | Changing roles, grants, or ownership | Service loses access or permissions widen |
| Infrastructure migration | Changing database host, storage, or network | Downtime, consistency, cutover risks |
| API/event contract migration | Changing fields or message formats | Producers/consumers out of sync on versions |

Not every schema change is safe merely because the statement is `ALTER TABLE ADD`. Adding a `NOT NULL` column without a default, building large indexes, or altering column types can lock tables or cause prolonged migrations.

### 3.1. Pre-Migration Checks

Before running a migration, determine:

- Database engine and version.
- Table sizes and write throughput.
- Lock behavior of the migration statement.
- Whether online/concurrent index builds are supported.
- Whether the migration runs inside a transaction.
- Whether it can be re-run safely.
- Whether batched backfills are needed.
- Whether it can be paused/resumed.
- Whether backup/restore and point-in-time recovery have been tested.
- Whether old and new application versions can run concurrently during the transition.

For long-running migrations, avoid holding large transactions or locks throughout execution unless your database supports it safely. Test against production-like data and measure actual duration.

## 4. Using Expand-Contract to Maintain Compatibility

Expand-contract is a strategy for evolving schemas across multiple releases so old and new application versions operate concurrently during transition.

Suppose the database has a `status` column and the application wants to transition to `payment_status`.

~~~mermaid
flowchart LR
    A["Release 1<br/>Add payment_status"] --> B["Release 2<br/>Dual write / backfill"]
    B --> C["Release 3<br/>Read payment_status"]
    C --> D["Release 4<br/>Stop using status"]
    D --> E["Release 5<br/>Drop status"]
~~~

### 4.1. Expand Phase

Add the new structure without breaking the old structure:

~~~sql
ALTER TABLE payments
ADD COLUMN payment_status VARCHAR(32);
~~~

During this phase:

- Old applications continue reading/writing `status`.
- New applications can begin writing to both columns.
- Do not drop or rename the old column yet.
- Migrations should be guarded if the pipeline can re-run.

For large databases, check how adding columns with defaults affects table rewrites or locks depending on engine/version.

### 4.2. Data Backfill

Synchronize historical data into the new column in batches:

~~~sql
UPDATE payments
SET payment_status = status
WHERE payment_status IS NULL;
~~~

This is a simplified example. On large tables, do not run a single massive `UPDATE` during peak traffic. Chunk batches by primary key or cursor, throttle throughput, and monitor replication lag.

Backfills should:

- Maintain checkpoints to resume after failures.
- Filter to update only unmigrated rows.
- Never overwrite newer data.
- Emit metrics on processed and remaining rows.
- Be re-runnable without introducing drift.
- Run row-count and consistency checks upon completion.

If the application is still writing to `status` during the backfill, use dual-writes or another synchronization strategy so new updates are not missed.

### 4.3. Switch Read Phase

Once backfills and validation pass, deploy the application reading `payment_status`.

During transition:

- Continue dual-writing both fields if appropriate.
- Monitor read errors and unexpected nulls.
- Use feature flags to enable the new behavior incrementally by cohort.
- Preserve the ability to revert to old code while the schema stays compatible.

### 4.4. Contract Phase

Only after confirming all instances and consumers have stopped using the old column should you drop it:

~~~sql
ALTER TABLE payments
DROP COLUMN status;
~~~

Contract should normally be a separate migration in a later release. Never bundle dropping a column into the first release that changes read/write code, because rolling back to the prior application will break compatibility.

### 4.5. Compatibility Matrix

| Application | Old Schema | Post-Expand Schema | Post-Contract Schema |
| --- | --- | --- | --- |
| Old version | Works | Works if change is additive | May fail |
| Transitional version | Should not deploy before Expand | Works | Incompatible if still referencing old column |
| New version | Should not assume compatibility | Works | Works once old column is unused |

Draft this matrix before building pipelines. Every release must explicitly state which application versions are compatible with the current schema.

## 5. Multi-Service Migrations and Dependency Order

A system may have `payments-api`, `billing-worker`, and `reporting-service` sharing data or event contracts. When migrations impact multiple consumers, coordinate along the dependency graph.

Example changing an event field from `payment.status` to `payment.state`:

1. Consumers are updated to read both old and new fields.
2. Producer begins emitting both fields.
3. Verify all consumers read the new field successfully.
4. Producer stops emitting the old field.
5. Consumers drop support for the old field.
6. Remove compatibility code in a subsequent release.

Never alter a producer before consumers can handle the new format. For shared database schemas, clearly identify which service owns the schema and migrations.

### 5.1. Single Migration Owner

Each schema should have a single owner empowered to decide:

- Migration versioning.
- Execution order.
- Compatibility window.
- Backfill strategy.
- Validation and cutover.
- Contract timing.
- Recovery plans.

Avoid letting multiple services independently run migration scripts against the same database without coordination. Use a dedicated migration job with scoped permissions and record versions in a migration tool.

### 5.2. Migration Dependency Graph

~~~mermaid
flowchart TD
    DB["Database schema"] --> API["payments-api"]
    API --> WORKER["billing-worker"]
    API --> REPORT["reporting-service"]
    CONTRACT["Event contract v2"] --> API
    CONTRACT --> WORKER
    CONTRACT --> REPORT
~~~

When changing schemas or event contracts, determine deployment order from the graph and check consumers outside the same release train as well.

### 5.3. Preventing Concurrent Migrations

If two pipelines run simultaneously against the same database, problems arise:

- Both attempt to apply the next migration version.
- One job holds a lock causing the other to stall.
- Backfills and applications overwrite each other's data.
- An older release executes migrations after a newer release.
- Migration history no longer reflects actual state.

Use a migration tool with version tables and locking appropriate to the database engine. If the pipeline requires an external distributed lock, use durable locks with timeouts/leases rather than an in-memory runner variable.

## 6. Migration Jobs in CI/CD

Migrations should be explicit jobs with restricted database privileges and complete logs/audits.

Example commands with Flyway:

~~~bash
export FLYWAY_URL="$DATABASE_URL"
export FLYWAY_USER="$MIGRATION_USER"
export FLYWAY_PASSWORD="$MIGRATION_PASSWORD"

flyway validate
flyway migrate
~~~

These environment variables are illustrative; in production, inject them from a secret manager or workload identity. Never echo secret values or enable shell tracing that could leak credentials. Check Flyway's configuration documentation for your exact version to confirm variable names and precedence.

### 6.1. Separating Migration and Runtime Permissions

Application runtimes typically do not need `ALTER`/`DROP` schema privileges. Separate identities:

- Migration identity: DDL/DML privileges required for migrations.
- Runtime identity: data read/write privileges needed by the application.
- Read-only verification identity: privileges to inspect schemas or data post-migration.

Never share a single database superuser across CI, applications, and developer workstations.

### 6.2. Preflight and Validation

Before running a migration:

- Confirm the target database matches the intended environment.
- Confirm the application version and release ID.
- Check the current migration version.
- Confirm backups/PITR and restore readiness.
- Check locks/replication lag and disk capacity.
- Check maintenance windows if required.
- Confirm the migration is approved.
- Abort if the target or schema version disagrees with expectations.

After migrating:

- Verify the migration version.
- Verify schemas and constraints.
- Run smoke queries.
- Check row counts, nulls, duplicates, and business invariants.
- Verify application compatibility.
- Record results and timestamps in release evidence.

### 6.3. Migrations Should Not Run in Every Replica at Startup

If each application replica runs migrations on boot, a rolling deployment can cause multiple instances to execute DDL concurrently. This creates race conditions and couples application readiness to migration execution.

Prefer a dedicated migration job in the pipeline or deployment workflow. If a framework mandates startup migrations, ensure locking and concurrency behavior are documented and tested.

## 7. Production Approvals

A production approval is a gate where an accountable person approves a change before the pipeline performs sensitive steps.

Approval is not just clicking a button. Approvers need to know:

- Which release is being deployed.
- Which source commit and image digest will run.
- Which migrations will be applied.
- Which databases/services are impacted.
- Which tests and scans passed.
- What the rollback or roll-forward plan is.
- Who the owner and on-call responder are.
- Deployment timing and incident communication channels.

### 7.1. Separating Approval Types

| Gate | Approver / Scope | Evidence |
| --- | --- | --- |
| Code review | Code owner/maintainer | PR diff, tests, and security checks |
| Migration review | Database owner/service owner | SQL, compatibility matrix, lock analysis, restore plan |
| Production change | Release manager/on-call/approver | Change record, release evidence, and rollout plan |
| Security approval | Security/platform team when policy requires | Scans, SBOM, exceptions, and risk acceptance |
| Emergency change | Incident commander or delegate | Incident ID, mitigation, and post-incident review |

Not every release needs to pass every gate if policy does not require it. Destructive migrations, permission changes, data retention changes, or multi-service impacts generally require deeper review.

### 7.2. GitHub Environments as Approval Gates

GitHub Actions can bind jobs to an Environment:

~~~yaml
jobs:
  production-release:
    name: Production release
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Run approved release
        run: ./scripts/release-production.sh
~~~

Required reviewers, wait timers, deployment branch restrictions, and environment secrets are configured in GitHub repository/environment settings subject to plan capabilities and current policies. Merely specifying `environment: production` in YAML does not create reviewer policies.

The job pauses for environment protection rules before starting. Only after approval can the job access protected environment secrets.

Do not allow approvers to self-approve their own changes if separation of duties is an organizational requirement. Audit reviewer eligibility and admin bypass permissions.

### 7.3. GitLab Protected Environments

In GitLab, protected environments and deployment approvals restrict who can deploy and require approvals before production deployments. Exact rules depend on GitLab tier/version and project/group configuration.

Check:

- Is the `production` environment protected?
- Does "Allowed to deploy" match the right group?
- Are required approval counts accurate?
- Are approvers separated from deployers?
- Are approvals tied to deployment jobs and audit events?
- Are emergency bypasses logged?

### 7.4. Approval Evidence

An approval record should store:

~~~yaml
release:
  id: payments-api-2026.12.01-rc3
  commit: 4f2c8b7
  image: registry.example.internal/payments-api@sha256:RELEASE_DIGEST
  migration:
    from: 041
    to: 043
    strategy: expand
  environment: production
  approvers:
    - group:default/platform-operations
  evidence:
    stagingRun: https://ci.example.internal/runs/4821
    migrationReport: https://artifacts.example.internal/releases/rc3/migration.json
    securityReport: https://security.example.internal/reports/payments-api
    rollbackRunbook: https://backstage.example.internal/docs/default/component/payments-api/rollback
~~~

This is an illustrative metadata structure. Never store secrets or tokens in approval records. Keep evidence immutable or audit-logged to trace decisions.

## 8. Integrating Approvals and Release Status with Backstage

### 8.1. Software Catalog as the Operational Entry Point

Component entities should declare owners and links to pipelines, dashboards, migration guides, and runbooks:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-api
  links:
    - url: https://ci.example.internal/projects/payments-api
      title: CI/CD pipeline
    - url: https://grafana.example.internal/d/payments-api
      title: Production dashboard
    - url: https://backstage.example.internal/docs/default/component/payments-api/runbook
      title: Operations runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db
~~~

Catalog links help users reach evidence. Never hardcode a "production approved" status inside entity descriptors because that state becomes stale on the next deployment.

### 8.2. Displaying Release Evidence

An entity page can display:

- Currently deployed version and image digest.
- Latest release run.
- Current migration version.
- Production approval status.
- Canary percentage and health status.
- Last successful deployment.
- Link to the rollback runbook.
- Open incidents and pending changes.

Every status needs a timestamp and source. If the CI/CD API is unresponsive, display `unknown`/`stale` rather than continuing to show an old `pass` as current status.

### 8.3. Using Scaffolder to Request Releases

Scaffolder can:

- Create release requests or Pull Requests.
- Validate metadata/owners before requesting deployment.
- Invoke allowlisted workflow dispatches or release APIs.
- Return links to pipeline runs.
- Record release metadata in the Catalog or a release record system via controlled integrations.

Scaffolder should not hold database admin credentials to execute production migrations directly. Let CI/CD identities and approval policies govern production commands.

### 8.4. Access Control and Auditing

- Only authorized groups may view or trigger production release actions.
- Backends must enforce permissions; never rely solely on hiding frontend buttons.
- Service tokens should hold permissions limited to dispatching required workflows.
- Workflows themselves must validate branches, artifact digests, and environment protections.
- Every trigger, approval, cancellation, and rollback must generate an audit record.
- Never pass secrets through template inputs or task outputs.

## 9. Progressive Delivery After Approval

Once approvals and additive migrations succeed, roll out progressively to limit blast radius.

### 9.1. Rolling Deployment

Replace old instances with new instances in batches. Both versions must remain compatible with the schema and API contracts throughout the rollout.

### 9.2. Blue-Green Deployment

Maintain two environments:

- Blue: version currently serving live traffic.
- Green: new version deployed and verified.

After Green passes health checks, shift traffic to Green. If errors occur, switch traffic back to Blue provided schemas and data remain compatible.

### 9.3. Canary Deployment

Start with a small slice of traffic:

~~~text
5% traffic → 10 minutes observation
25% traffic → 10 minutes observation
50% traffic → 15 minutes observation
100% traffic → complete
~~~

Percentages and durations are examples only. Tune them based on traffic volume, service criticality, required observation windows, and error detection speed.

### 9.4. Criteria to Proceed with Rollout

Monitor:

- Error rates and HTTP 5xx.
- Latency p95/p99.
- CPU/memory/thread-pool saturation.
- Queue lag and retry rates.
- Database connections/locks/replication lag.
- Business metrics such as payment success rate.
- Dependency errors and timeouts.
- New errors in logs/traces.

Do not rely solely on CPU or HTTP 200s. A payment service can return HTTP 200 while transaction failure rates climb.

### 9.5. Automated Rollback

Deployment controllers can automatically halt or roll back when metrics breach thresholds. Define:

- Which metrics act as gates.
- Thresholds and evaluation windows.
- How many violations trigger rollback.
- Whether known alerts are excluded.
- Who may override.
- Whether an incident must be opened post-rollback.

Avoid setting thresholds overly sensitive such that noise causes constant rollbacks. Use tested baselines and alerts.

## 10. Designing Rollback Paths

Rollback is not a single action. Distinguish four layers:

| Layer | Rollback Example | Limitations |
| --- | --- | --- |
| Application | Redeploy previous image digest | Old version must be compatible with current schema |
| Traffic | Shift load balancer back to blue or stable revision | Target version must still be healthy |
| Feature flag | Disable new feature | Does not undo already-written data |
| Database/data | Restore backup, point-in-time recovery, or compensating migration | Risk of losing recent data, downtime, and multi-service coordination |

### 10.1. Application Rollback

Retain the immutable image digest of the previous release. When a canary fails:

1. Halt the rollout.
2. Preserve evidence and logs.
3. Shift traffic back to the stable revision.
4. Verify health and business metrics.
5. Record the release as rolled back.
6. Open an incident/change record if needed.

Never reuse mutable tags like `latest` to roll back. Store the exact deployed digests.

### 10.2. Traffic Rollback

With blue-green, traffic can shift back to Blue if Blue remains schema-compatible. With canary, set the new revision's traffic share to 0 and verify the stable revision.

Traffic rollback is typically faster than database restoration. However, it does not repair data already written by the new application in a new format.

### 10.3. Feature Flag Rollback

Feature flags are effective for disabling new behavior without rebuilding/redeploying. However, flags only toggle behavior; they do not automatically revert data or external side effects already created.

Flags need:

- An owner.
- A clear default value.
- Audit logging on changes.
- A tested kill switch.
- A retirement date after rollout stabilizes.

### 10.4. Database Rollback Can Be Unsafe

Once a new application writes data into new columns, dropping those columns or restoring the database can cause data loss. Destructive migrations often lack safe reverse scripts.

Before production migrations, determine:

- Can the schema be reversed?
- Can new data map back to the old schema?
- Have other consumers already used the new data?
- Can backups be restored reliably?
- How long does point-in-time recovery take?
- Is maintenance mode or a write freeze needed?
- Is rolling forward safer?

For additive migrations, it is usually best to roll back the application while keeping the new schema. Because the new schema remains compatible with the old application, running a reverse migration immediately is unnecessary.

### 10.5. Roll-Forward Instead of Rollback

When data has changed irreversibly, safer options can include:

- Keeping the new application running while disabling the feature via flag.
- Shipping a hotfix patch.
- Running a compensating migration.
- Repairing data in audited batches.
- Pausing consumers to contain error propagation.
- Restoring from backup when data loss is acceptable and explicitly authorized.

Never automatically run down migrations after every deployment failure. Down migrations can destroy data or render schemas incompatible with running applications.

## 11. Backups, Restores, and Recovery Rehearsals

Backups are only valuable when restores are verified.

Before high-risk migrations:

- Verify the most recent backup and retention.
- Verify point-in-time recovery.
- Test restoring into an isolated environment.
- Measure actual RTO/RPO times.
- Check post-restore data consistency.
- Identify who is authorized to initiate a restore.
- Assess restore impact on other services sharing the database.

If a database is shared across multiple services, a full restore can discard data belonging to unrelated services. Consider database-level isolation, logical restores, or compensating recovery per architecture.

### 11.1. Recovery Rehearsals

Periodically rehearse scenarios:

1. Migration fails mid-execution.
2. Migration succeeds but application deployment fails.
3. Canary shows elevated error rates.
4. New schema breaks compatibility with legacy consumers.
5. Backfill runs too long and causes replication lag.
6. Application rollback succeeds but data has already mutated.
7. Primary database failover occurs during migration.
8. Approval is rejected or maintenance window expires.

Record detection time, rollout-halt time, recovery duration, and runbook steps needing updates.

## 12. Example GitHub Actions Workflow

The workflow below illustrates the sequence: build → staging → production approval → expand migration → canary → health verification → full rollout.

Required reviewers and environment protections must be configured in GitHub repository settings. Migration/deploy/verification scripts are repository-provided and must be reviewed independently.

~~~yaml
name: payments-api-release

on:
  push:
    tags:
      - "payments-api-v*"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      image_digest: ${{ steps.build.outputs.digest }}
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Install and test
        run: |
          yarn install --immutable
          yarn test
          yarn build

      - name: Build and push immutable image
        id: build
        uses: docker/build-push-action@VERIFIED_FULL_COMMIT_SHA
        with:
          context: .
          push: true
          tags: registry.example.internal/payments-api:${{ github.sha }}

  staging:
    needs: build
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Run staging migration
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/migrate.sh staging expand

      - name: Deploy staging
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/deploy.sh staging "$IMAGE_DIGEST"

      - name: Verify staging
        run: ./scripts/verify-release.sh staging

  production:
    needs: [build, staging]
    runs-on: ubuntu-latest
    environment:
      name: production
    concurrency:
      group: payments-api-production
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Verify release artifact
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/verify-artifact.sh "$IMAGE_DIGEST"

      - name: Apply additive migration
        run: ./scripts/migrate.sh production expand

      - name: Deploy canary
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/deploy-canary.sh production "$IMAGE_DIGEST"

      - name: Verify canary health
        run: ./scripts/verify-canary.sh production

      - name: Complete rollout
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/promote-release.sh production "$IMAGE_DIGEST"

      - name: Record release
        run: ./scripts/record-release.sh production
~~~

### 12.1. Items to Adapt Before Production

- Replace `VERIFIED_FULL_COMMIT_SHA` with verified full commit SHAs for each action.
- Configure `staging`/`production` Environments and required reviewers.
- Confirm the build action returns a digest and the output propagates properly.
- Scope registry and deployment permissions per job/environment.
- Use OIDC or short-lived credentials if supported by your platform.
- Confirm migration scripts check target, version, locks, and preflight rules.
- Add timeouts, retry policies, and health metric thresholds.
- Ensure workflows never run two migrations concurrently on the same database.
- Write release records only after rollout genuinely completes.
- Add failure handlers/runbooks to halt traffic or roll forward.

In this example, `concurrency` serializes production workflows in the same group within GitHub Actions. It does not replace migration tool or database locks since other pipelines might not share the same concurrency group.

### 12.2. Separating Destructive Migrations

Do not put the contract step inside the same job above. Once the new version runs stably and all consumers have stopped using the old schema, create a separate reviewed change:

~~~bash
./scripts/migrate.sh production contract
~~~

This job requires compatibility evidence and appropriate approvals. It may wait one or more release cycles depending on risk.

## 13. Linking Workflows into Software Catalog and TechDocs

### 13.1. Component Metadata

A Component should link to operational resources:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-api
  links:
    - url: https://ci.example.internal/payments-api
      title: Release pipeline
    - url: https://grafana.example.internal/d/payments-api
      title: Production dashboard
    - url: https://docs.example.internal/runbooks/payments-api
      title: Rollback runbook
    - url: https://db.example.internal/migrations/payments
      title: Migration history
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db
~~~

Catalog links help users reach evidence. Never hardcode a "production approved" status inside entity descriptors because that state becomes stale on the next deployment.

### 13.2. TechDocs Runbooks

Every critical service should maintain documentation covering:

- Release prerequisites.
- Migration inventory and dependencies.
- Compatibility matrix.
- Preflight queries.
- Approval owners.
- Rollout strategy.
- Health dashboards and alerts.
- Application/traffic rollback.
- Database recovery/roll-forward.
- Contacts and escalation paths.

Documentation needs an owner and a review cadence. Runbooks must never exist solely on personal machines or behind inaccessible links.

### 13.3. Scaffolder Release Requests

Templates can create release requests containing:

- Component entity reference.
- Image digest.
- Migration version.
- Environment.
- Change ticket.
- Test evidence.
- Rollback runbook.
- Accountable person.

Backend actions should dispatch allowlisted workflows and return the run URL. Production approval is still enforced by CI/CD environment policies or change management systems. Never let a Scaffolder form decide on its own that a user is authorized to deploy.

## 14. Approval Checklist for Approvers

Before approving production:

| Category | Questions |
| --- | --- |
| Ownership | Have the service owner, database owner, and on-call confirmed? |
| Artifact | Does the image digest match the tested and scanned artifact? |
| Tests | Have unit, integration, migration, and staging smoke tests passed? |
| Migration | Are the expand/contract strategy and compatibility matrix clear? |
| Data | Does the backfill have checkpoints, validation, and rate limits? |
| Database | Have backup/PITR, lock behavior, and replication lag been checked? |
| Rollout | Are canary/blue-green strategies and metric thresholds defined? |
| Rollback | Are app/traffic rollback and roll-forward plans executable? |
| Security | Do scans, SBOMs, signatures, and provenance meet policy? |
| Change | Are the maintenance window, change record, and notifications ready? |
| Evidence | Are links present for runbooks, dashboards, migration reports, and release notes? |

Approvals must be logged alongside approver identity and timestamp. Never treat an unaudited chat comment as sole evidence of production approval.

## 15. Testing Release Workflows

Do not wait until the first production release to discover pipeline ordering bugs.

### 15.1. Testing Migrations

- Run migrations on a disposable database or staging snapshot.
- Inspect migration history and checksums.
- Re-run the pipeline to verify behavior when migrations are already applied.
- Simulate a mid-execution migration failure.
- Test lock timeouts and retries.
- Confirm the old application continues functioning after Expand.
- Confirm the new application functions after Backfill.
- Confirm Contract only runs when completion criteria are met.

### 15.2. Testing Approval Gates

- Unauthorized users cannot approve.
- Required reviewers are enforced accurately.
- Jobs do not start prior to approval.
- Rejected approvals prevent deployment from starting.
- Expired approvals or cancelled workflows are handled cleanly.
- Bypasses leave audit records.
- Environment secrets are exposed only after the gate passes.

### 15.3. Testing Rollback

- Failing canary health halts the rollout.
- Traffic shifts back to the stable revision.
- Prior image digests remain deployable.
- Feature flag kill switches work.
- Schemas remain compatible with the previous application.
- If data is irreversible, roll-forward runbooks have been rehearsed.
- Incident and release records accurately reflect status.

### 15.4. Testing Pipelines in Safe Environments

Use staging environments, isolated databases, and scoped credentials. Never test migration failures or rollback scripts against a production database.

Ephemeral databases per Pull Request can be used if time and cost allow. For migrations impacting large datasets, also rehearse on a production-sized snapshot.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| New app fails immediately after deploy | Migration not run or ran against wrong target | Check migration job, database URL, and schema version |
| Old app fails after Expand | Additive migration has incompatible constraints/defaults | Check compatibility matrix and fix migration |
| Migration runs twice | Multiple pipelines or replicas executing concurrently | Enforce migration locks and a single migration job |
| Migration hangs | Lock contention, index build, or long transaction | Check database locks/replication lag and timeouts |
| Backfill overloads database | Batches too large or unthrottled | Shrink batches, add checkpoints, and rate-limit |
| Approved but job does not start | Another environment rule or runner/queue issue | Check deployment protection rules and workflow status |
| Wrong role able to approve | Reviewer policy too broad or admin bypass | Narrow reviewers, audit bypasses, and check branch protection |
| Canary receives no traffic | Misconfigured service routing or selectors | Check service/ingress and rollout controller |
| Canary passes but business metrics drop | Monitoring only infrastructure metrics | Add payment success rate and business metrics |
| App rollback fails | Schema already contracted or new data format written | Keep schema compatible; use roll-forward if needed |
| Backup restore affects other services | Shared database | Assess blast radius and logical/point-in-time recovery options |
| Image rollback not reproducible | Using mutable tag | Record and deploy immutable image digests |
| Catalog still displays old release | Hardcoded status or stale integration | Fetch status from CI/CD API and show timestamps/stale indicators |
| Scaffolder triggers release for wrong service | Wrong entity reference or repository mapping | Validate owner/repository and allowlist workflows |
| Contract migration runs too early | Consumers/old instances not checked | Defer contract, verify usage and compatibility evidence |
| Unknown who approved | Approval lacks audit trail | Enable environment audit/deployment history and log approvers |

## 17. Hands-On Exercise for DEVOPS_BACKSTAGE

Platform Engineering is preparing a `payments-api` release changing the database column `status` to `payment_status`. Both `billing-worker` and `reporting-service` read this data.

Build the staging workflow:

1. Write a compatibility matrix covering the old, transitional, and new applications.
2. Create an Expand migration to add `payment_status`.
3. Update the application to dual-write both columns.
4. Build a batched backfill with checkpoints.
5. Verify data and metrics after backfill.
6. Deploy the version reading `payment_status` to staging.
7. Verify `billing-worker` and `reporting-service` continue working.
8. Create a production approval checklist with service owner and database owner.
9. Configure a GitHub Environment or GitLab protected environment.
10. Create a dedicated migration job with a least-privilege identity.
11. Deploy a canary and monitor error rate, latency, and payment success rate.
12. Simulate a canary failure and halt the rollout.
13. Roll back the application/traffic while keeping the Expand schema.
14. Write a roll-forward plan for cases where data has already been written in the new format.
15. Update the Catalog entity with pipeline, migration history, dashboard, and rollback runbook links.
16. Author a TechDocs runbook for releases and recovery.
17. Create the Contract migration only after verifying no consumers use the old column.
18. Rehearse backup/PITR or compensating recovery on staging.

**Reference Hints:**

- Expand first, deploy compatible code, backfill, switch reads, then contract.
- Production approval requires evidence covering artifacts, migrations, tests, and rollback.
- GitHub Environment YAML only associates a job with an environment; required reviewers must be configured in repository settings.
- Backstage links and surfaces release evidence; CI/CD and deployment controllers enforce gates.
- Application rollback does not equate to database rollback.
- Keep schemas additive when rolling code back to an earlier version.
- Use roll-forward when migrations have mutated data irreversibly.
- Contract migrations are separate changes executed after the compatibility window.

## 18. Production Checklist

### Migrations

- [ ] Migration owner and schema owner are assigned.
- [ ] Migrations are classified as additive/destructive/data/infrastructure.
- [ ] Compatibility matrix has been reviewed.
- [ ] Expand-contract is applied where needed.
- [ ] Backfills have batching, checkpoints, and validation.
- [ ] Migrations are idempotent or protected by explicit versions/locks.
- [ ] Multiple pipelines cannot run DDL concurrently.
- [ ] Locks, runtime, replication lag, and database load have been measured.
- [ ] Backups/PITR and restore rehearsals are verified.
- [ ] Contract migrations are separated from the initial transition release.

### Production Approvals

- [ ] Service owner, database owner, and approvers are identified.
- [ ] Approval gates are enforced by the CI/CD platform.
- [ ] Required reviewers and separation of duties are configured.
- [ ] Approvals bind to a specific image digest and release ID.
- [ ] Tests, scans, SBOMs, and provenance have evidence.
- [ ] Migration plan, maintenance window, and change record are clear.
- [ ] Rollback/roll-forward runbooks are reviewed.
- [ ] Manual bypasses leave audit trails.

### Deployment and Recovery

- [ ] Staging verification is complete.
- [ ] Canary/blue-green and health thresholds are defined.
- [ ] Business metrics are monitored alongside infrastructure metrics.
- [ ] Halt conditions and accountable owners are assigned.
- [ ] Prior image digests remain deployable.
- [ ] Feature flag kill switches are tested.
- [ ] Application rollback is compatible with the current schema.
- [ ] Database rollback runs only when safe.
- [ ] A roll-forward/compensating plan exists for irreversible changes.
- [ ] Recovery rehearsals and incident escalations are documented.

### Backstage Integration

- [ ] Catalog entities have accurate owners and dependencies.
- [ ] Components link to pipelines, dashboards, migrations, and runbooks.
- [ ] Release status is sourced from origin systems with timestamps.
- [ ] Stale/unknown states are surfaced clearly.
- [ ] Scaffolder only triggers allowlisted workflows.
- [ ] Backend permissions govern production actions.
- [ ] Secrets never appear in template inputs/outputs or Catalog metadata.
- [ ] Approvals, deployments, and rollbacks have audit evidence.

## 19. Key Takeaways

- Safe releases coordinate migrations, approvals, rollouts, and recovery.
- Backstage provides ownership, the portal, and workflow entry points; CI/CD and deployment platforms enforce production policy.
- Expand-contract keeps schemas compatible across multiple application versions.
- Backfills require batching, checkpoints, validation, and load control.
- Destructive migrations should be isolated as separate changes after a compatibility window.
- Migration jobs should run independently with scoped identities and appropriate database locks.
- Production approvals must bind to release IDs, image digests, evidence, and approvers.
- GitHub/GitLab environment protections must be configured in the CI/CD platform.
- Canary/blue-green deployments limit blast radius and require health/business metrics.
- Rolling back applications or traffic does not automatically restore databases.
- For irreversible data changes, rolling forward may be safer than down migrations.
- Backups are only trustworthy when restores have been rehearsed.
- Catalog and TechDocs tie release evidence, owners, and runbooks to each Component.

## References

1. [Backstage — CI/CD Integrations](https://backstage.io/docs/integrations/cicd/) — integrating CI/CD tools and linking build/deployment status to the developer portal.
2. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/descriptor-format/) — Component metadata, owners, links, and dependencies.
3. [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/) — Scaffolder workflows and automation integrations.
4. [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/) — building and surfacing operational documentation for services.
5. [GitHub — Managing Environments for Deployment](https://docs.github.com/en/actions/deployment/targeting-different-environments/managing-environments-for-deployment) — required reviewers, protection rules, and environment secrets.
6. [GitHub — Reviewing Deployments](https://docs.github.com/en/actions/managing-workflow-runs/reviewing-deployments) — approving or rejecting pending deployments.
7. [GitHub — Concurrency](https://docs.github.com/en/actions/using-jobs/using-concurrency) — limiting concurrent workflows/jobs.
8. [GitLab — Deployment Approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/) — approval rules for protected environments.
9. [GitLab — Protected Environments](https://docs.gitlab.com/ci/environments/protected_environments/) — restricting deployment permissions to environments.
10. [Flyway — Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations) — versioned migration management.
11. [Liquibase — Changesets](https://docs.liquibase.com/concepts/basic/databasechangelog.html) — changelogs, changesets, and migration history.
12. [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) — technique for changing schemas/APIs across compatibility phases.
13. [Argo Rollouts — BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/) — blue-green deployments and traffic switching.
14. [Argo Rollouts — Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/) — canary steps, analysis, and promotion.
15. [Google SRE — Release Engineering](https://sre.google/sre-book/release-engineering/) — release automation, reproducibility, and release controls.
16. [Google SRE — Reliable Product Launches](https://sre.google/sre-book/reliable-product-launches/) — launch coordination, monitoring, and rollback planning.
