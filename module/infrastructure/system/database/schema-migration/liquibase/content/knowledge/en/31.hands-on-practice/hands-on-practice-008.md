# Building a Migration Testing and Deployment Pipeline

## 1. Objectives and Expected Outcomes

In real projects, writing a Liquibase changeset is not enough to ship database changes to production. You need an automated workflow to catch errors before merging, test migrations against a representative database, preview expected SQL, control privileges and deployment order, and verify actual post-update state. Running commands manually from a developer's laptop leaves the team unsure who deployed what, which changelog ran, in which environment, and what state the database ended up in after a failure.

This hands-on practice builds a pipeline comprising **CI migration testing** on ephemeral PostgreSQL and **CD migration deployment** to staging or production with approvals. The pipeline uses the exact same artifact/changelog while isolating credentials and connection targets per environment. Examples use Liquibase CLI and GitHub Actions; the principles apply equally to GitLab CI, Jenkins, or other orchestrators.

This lesson belongs to the **Hands-on Practice** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The focus here is turning that knowledge into a verifiable, operable pipeline.

After this lesson, you will be able to:

1. Organize changelogs and assertions for CI.
2. Run Liquibase on ephemeral PostgreSQL, verifying schema, history, and safe re-runs.
3. Generate SQL previews and explain the limitations of previewing.
4. Create deployment jobs with environment secrets, target database verification, and approvals.
5. Coordinate schema migrations with Spring Boot, rolling deployments, and expand–contract.
6. Rehearse failures, rollbacks/forward-fixes, audit logging, and runbooks.

**Scope:** files and commands in this lesson are templates for learners to adapt to their repositories. Never execute against a production database without replacing placeholders, pinning versions, verifying privileges, and obtaining organizational approval.

## 2. Workflow Diagram

~~~text
Pull request
    |
    v
Lint / validate changelog
    |
    v
Ephemeral PostgreSQL in CI
    |
    v
Preview SQL + run update
    |
    v
Assert schema / data / DATABASECHANGELOG
    |
    v
Run update a second time, verify idempotence
    |
  PASS
    |
    v
Review and merge
    |
    v
Plan migration on staging
    |
    v
Approval + run staging + verify
    |
    v
Plan migration on production
    |
    v
Review SQL / backup / compatibility
    |
    v
Approval + update production
    |
    v
Verify schema / data / history
    |
    v
Roll out compatible app + smoke test
~~~

Distinguish three gates: the **CI gate** proves the changelog is valid and runs on a test database; the **migration gate** proves the right target, privileges, artifact, expected SQL, and execution preconditions; and the **application gate** proves the new application is compatible and ready to serve traffic. Passing CI does not mean production is safe, because production has legacy data, concurrent load, locks, replication lag, or different DBMS/versions.

## 3. Prerequisites and Repository Structure

The lab environment requires Git, Docker on a Linux runner, a Liquibase CLI image containing the PostgreSQL JDBC driver, PostgreSQL for testing, and GitHub Actions. For Spring Boot applications, add integration tests using the same schema.

Example structure:

~~~text
orders-service/
├── db/
│   └── changelog/
│       ├── db.changelog-master.yaml
│       └── changes/
│           ├── 001-create-orders.yaml
│           └── 002-add-order-status.yaml
├── src/
│   └── main/
│       └── resources/
│           └── application.yaml
└── .github/
    └── workflows/
        └── liquibase.yml
~~~

In this example, changelogs live in the application repository so code and schema are reviewed together per commit. In a monorepo or dedicated migration repository, still bind the changelog artifact to the deployed application version. Liquibase file paths are part of changeset identity by default, so never arbitrarily rename or move released changelogs.

### 3.1. Toolchain Versions

Pin the Liquibase image, JDBC driver, and PostgreSQL test image to verified versions. In production, pin image digests and action commit SHAs rather than using `latest` tags. The Docker commands below use Linux runner host networking; if using Docker Desktop or another runner, substitute an appropriate network service. Never assume an arbitrary Liquibase image bundles your required JDBC driver.

## 4. Creating the Changelog and First Two Changesets

File <code>db/changelog/db.changelog-master.yaml</code>:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-order-status.yaml
      relativeToChangelogFile: true
~~~

File <code>db/changelog/changes/001-create-orders.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-orders
      author: orders-team
      comment: Create initial orders table
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_orders
                    nullable: false
              - column:
                  name: customer_ref
                  type: VARCHAR(64)
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: orders
~~~

File <code>db/changelog/changes/002-add-order-status.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-order-status
      author: orders-team
      comment: Add nullable status for compatible rollout
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - not:
            - columnExists:
                tableName: orders
                columnName: status_code
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: status_code
~~~

Changeset 002 adds a nullable column so older app instances can still write while the new version rolls out. Enforcing NOT NULL immediately would break older writers that omit the new field. Stricter constraints belong only after backfilling and verifying all writers.

### 4.1. Reviewing the Changelog

| Component | What to Verify |
|---|---|
| `id`, `author`, and file path | Unique, stable changeset identity |
| Include order | Table created before `ALTER` |
| `preConditions` | Halts if database state violates assumptions |
| `changes` | DDL matches DBMS and application contract |
| `rollback` | Whether inverse DDL is practical; potential data loss |
| Checksum | Detects modifications to historical changeset contents |

Only new changes should be represented by new changesets. Never edit an executed changeset to force Liquibase to reapply it; that skews checksums/historical state across environments.

## 5. Liquibase Commands Used in the Pipeline

| Command | Meaning | Limitation |
|---|---|---|
| <code>validate</code> | Validates changelog structure per Liquibase rules | Does not check locks or execute SQL |
| <code>status --verbose</code> | Lists pending changesets on the target | Does not verify physical objects were not manually altered |
| <code>update-sql</code> | Generates expected SQL | Does not execute or prove production safety |
| <code>update</code> | Applies eligible changesets | May fail mid-way depending on transactions/DBMS |
| <code>rollback-count-sql</code> | Previews SQL to roll back specified changeset count | Does not recover all lost data |
| <code>rollback-count</code> | Rolls back a count of changesets | Test first only on disposable databases |

Command names may vary slightly across versions (for instance `update-sql` vs. `updateSQL`). Pin the Liquibase version and inspect CLI help for your exact toolchain.

Once the CLI receives URL, username, and password securely via environment variables:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml validate
liquibase --changelog-file=db/changelog/db.changelog-master.yaml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update-sql
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

Never pass production passwords directly on the command line; they can leak into shell history, process lists, or CI logs. SQL previews can also contain sensitive literals from `INSERT`/`UPDATE`/raw SQL and must be protected.

## 6. Designing the CI Test Suite

A worthwhile pipeline goes beyond checking whether YAML parses. Verify:

1. **Static review:** filenames, `id`/`author`/path, include order, secret scanning.
2. **Validate:** Liquibase parses and validates the changelog.
3. **Preview:** SQL generates for the right DBMS/driver; review destructive DDL.
4. **Apply:** an ephemeral database from a clean state upgrades via the changelog.
5. **Schema assertions:** tables, columns, keys, and constraints exist accurately.
6. **History assertions:** DATABASECHANGELOG records the exact changesets.
7. **Idempotence:** a second `update` produces no duplicate history.
8. **Integration:** the application can read/write against the migrated schema.
9. **Negative tests:** invalid preconditions or SQL cause controlled failure.
10. **Rollback rehearsal:** on disposable databases only; inspect SQL and verify effects.

With the two sample changesets, the expected outcome is `public.orders` having `status_code`, two DATABASECHANGELOG rows with exact identities, zero pending changesets, and the lock released after update. Running `update` a second time must keep the changeset count unchanged because both are standard changesets; `runAlways`/`runOnChange` have different semantics.

Never use a production dump containing personal data as a test fixture. If staging requires realistic data, apply data masking and enforce access/retention policies.

## 7. Creating a Sample GitHub Actions Workflow

The workflow below illustrates **CI on ephemeral PostgreSQL** and **manual deployment** to protected environments. This is a learning template whose image digests, runners, private networking, credentials, and SQL review steps must be hardened before real production use.

~~~yaml
name: liquibase-migrations

on:
  pull_request:
    paths:
      - "db/**"
      - ".github/workflows/liquibase.yml"
  workflow_dispatch:
    inputs:
      target:
        description: Deployment environment
        required: true
        type: choice
        options:
          - staging
          - production

permissions:
  contents: read

env:
  LIQUIBASE_IMAGE: liquibase/liquibase:4.29.2
  CHANGELOG_FILE: db/changelog/db.changelog-master.yaml

jobs:
  migration-test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: lb_ci
          POSTGRES_USER: lb_ci
          POSTGRES_PASSWORD: ci_ephemeral_only
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U lb_ci -d lb_ci"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 10
    env:
      LIQUIBASE_COMMAND_URL: jdbc:postgresql://127.0.0.1:5432/lb_ci
      LIQUIBASE_COMMAND_USERNAME: lb_ci
      LIQUIBASE_COMMAND_PASSWORD: ci_ephemeral_only
      PGPASSWORD: ci_ephemeral_only
    steps:
      - uses: actions/checkout@v4

      - name: Validate, preview and test update
        shell: bash
        run: |
          set -euo pipefail
          run_lb() {
            docker run --rm --network host \
              -v "$GITHUB_WORKSPACE:/workspace:ro" \
              -w /workspace \
              -e LIQUIBASE_COMMAND_URL \
              -e LIQUIBASE_COMMAND_USERNAME \
              -e LIQUIBASE_COMMAND_PASSWORD \
              "$LIQUIBASE_IMAGE" \
              --changelog-file="$CHANGELOG_FILE" "$@"
          }

          run_lb validate
          run_lb status --verbose
          mkdir -p "$RUNNER_TEMP/liquibase-preview"
          chmod 700 "$RUNNER_TEMP/liquibase-preview"
          run_lb update-sql > "$RUNNER_TEMP/liquibase-preview/plan.sql"
          chmod 600 "$RUNNER_TEMP/liquibase-preview/plan.sql"

          run_lb update

          row_count() {
            docker run --rm --network host \
              -e PGPASSWORD postgres:16 \
              psql -h 127.0.0.1 -U lb_ci -d lb_ci \
              -tA -v ON_ERROR_STOP=1 -c \
              "SELECT COUNT(*) FROM public.databasechangelog"
          }
          before="$(row_count)"
          run_lb update
          after="$(row_count)"
          test "$before" = "2"
          test "$after" = "$before"

          column_count="$(docker run --rm --network host \
            -e PGPASSWORD postgres:16 \
            psql -h 127.0.0.1 -U lb_ci -d lb_ci \
            -tA -v ON_ERROR_STOP=1 -c \
            "SELECT COUNT(*) FROM information_schema.columns
             WHERE table_schema='public'
               AND table_name='orders'
               AND column_name='status_code'")"
          test "$column_count" = "1"

  deploy:
    if: github.event_name == 'workflow_dispatch'
    needs: migration-test
    runs-on: [self-hosted, linux, db-network]
    environment: ${{ inputs.target }}
    steps:
      - uses: actions/checkout@v4

      - name: Apply approved migration
        shell: bash
        env:
          DEPLOY_TARGET: ${{ inputs.target }}
          LIQUIBASE_COMMAND_URL: ${{ vars.DB_JDBC_URL }}
          LIQUIBASE_COMMAND_USERNAME: ${{ secrets.DB_MIGRATION_USERNAME }}
          LIQUIBASE_COMMAND_PASSWORD: ${{ secrets.DB_MIGRATION_PASSWORD }}
        run: |
          set -euo pipefail
          : "${LIQUIBASE_COMMAND_URL:?Missing JDBC URL}"
          : "${LIQUIBASE_COMMAND_USERNAME:?Missing DB username}"
          : "${LIQUIBASE_COMMAND_PASSWORD:?Missing DB secret}"

          case "$DEPLOY_TARGET:$LIQUIBASE_COMMAND_URL" in
            staging:jdbc:postgresql://staging-db.internal:5432/orders) ;;
            production:jdbc:postgresql://prod-db.internal:5432/orders) ;;
            *) echo "Unexpected database target"; exit 1 ;;
          esac

          run_lb() {
            docker run --rm --network host \
              -v "$GITHUB_WORKSPACE:/workspace:ro" \
              -w /workspace \
              -e LIQUIBASE_COMMAND_URL \
              -e LIQUIBASE_COMMAND_USERNAME \
              -e LIQUIBASE_COMMAND_PASSWORD \
              "$LIQUIBASE_IMAGE" \
              --changelog-file="$CHANGELOG_FILE" "$@"
          }
          run_lb validate
          run_lb status --verbose
          run_lb update
~~~

The example sets <code>ci_ephemeral_only</code> solely for the **ephemeral test database destroyed after the job**. Never use this password for staging or production. In the deploy job, secrets are injected only into the migration step; PR jobs never receive production credentials.

### 7.1. External Settings Required Outside the Workflow

- Create protected environments <code>staging</code> and <code>production</code> in GitHub with appropriate allowed branches and required reviewers.
- Define environment variable `DB_JDBC_URL` and secrets `DB_MIGRATION_USERNAME`, `DB_MIGRATION_PASSWORD` per environment.
- Provision self-hosted runners labeled `db-network` with private connectivity to the database. Never expose database ports to the public Internet just for CI.
- Verify Docker works on the runner, the Liquibase image includes the PostgreSQL JDBC driver, and CLI commands match the pinned version.
- Replace sample hostnames `staging-db.internal`/`prod-db.internal` with your approved target allowlist. Enforce strict matching, including TLS parameters if present in the URL.
- Pin images by digest and actions by reviewed commit SHA; tags in this lesson are for readability.
- Add separate plan/review/approval stages if your organization requires previewing SQL on the exact target database before applying.

### 7.2. Why Does Docker Pass Variables by Name?

Flags like <code>-e LIQUIBASE_COMMAND_PASSWORD</code> pull values from the job environment into the container rather than embedding literal passwords on the command line. This reduces exposure via command echo and process arguments, **but does not make environment variables completely secret storage**. Runners, process diagnostics, crash dumps, and logs still need protection. Verify exact environment variable names supported by your pinned Liquibase CLI version.

### 7.3. Why Store the Plan Under RUNNER_TEMP?

SQL previews can contain literals from `INSERT`, `UPDATE`, `loadData`, or property substitution. Storing them in a restricted temporary directory avoids uploading them as public artifacts. If review/auditing requires retention, use an artifact store with encryption, access controls, auditing, and retention policies. Never print full sensitive SQL to consoles simply for convenience.

### 7.4. Warning About the Approval Gate

In the example, the protected environment gates execution **before the deploy job starts**. The workflow does not yet include a separate stage for a reviewer to inspect a production SQL preview before approving the `update` command. For risky migrations, split into two jobs or workflows: `plan-production` generates SQL from the real target, followed by approval and `apply-production`. Never claim an approval gate exists between preview and update if both run back-to-back in one step.

## 8. Reading Workflow Test Results

### 8.1. Validate and Status

<code>validate</code> checks the changelog per Liquibase rules. <code>status --verbose</code> reports pending changesets on the CI database. Without a valid JDBC URL, both may error or read the wrong history. Never treat a `validate` exit code as proof that production has the right state.

### 8.2. Preview and Execution

<code>update-sql</code> generates expected statements; <code>update</code> performs the migration. SQL preview from a clean CI database does not equal the preview on production across multiple prior releases and legacy data. CI previews serve testing; production previews must target production's actual state close to execution time.

### 8.3. Changeset History

After `update` succeeds, inspect:

~~~sql
SELECT id, author, filename, exectype, md5sum, orderexecuted
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

In this lab, the database holds exactly two changesets. <code>FILENAME</code> forms part of changeset identity alongside `id` and `author`. <code>MD5SUM</code> is the checksum Liquibase stores to detect edits per tool rules. Never manually edit DATABASECHANGELOG or run `clearCheckSums` to conceal uncontrolled changeset edits.

### 8.4. Idempotence (Non-Re-execution)

The workflow runs `update` twice and checks history row counts before and after. For two ordinary changesets, row counts stay constant. This differs from changesets intentionally using <code>runAlways</code> or <code>runOnChange</code>, whose semantics must be tested separately.

Safe re-execution of `update` does not mean every manual SQL statement is idempotent. Unmanaged SQL `INSERT` statements can still duplicate data if re-executed.

### 8.5. Deeper Structural Assertions

Counting columns is the bare minimum. Verify types, nullability, and constraints:

~~~sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

~~~sql
SELECT constraint_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'public'
  AND table_name = 'orders';
~~~

Never conclude a migration succeeded just because the process exited 0. Verify the schema and data conditions the application truly relies on.

## 9. Integrating Spring Boot Tests

If the application uses Spring JDBC, Spring Data JPA, or native SQL, CI should run integration tests against the Liquibase-migrated schema.

Workflow:

1. Start ephemeral PostgreSQL.
2. Run Liquibase from the release changelog.
3. Boot the Spring Boot test context against that datasource.
4. Exercise repository/API reads and writes on test records.
5. Verify entity mappings, constraints, and required indexes.
6. Test both old and new read/write paths while the schema is expanded.

In tests where the CLI already migrated the database, disable Liquibase auto-run in the Spring Boot test profile:

~~~yaml
spring:
  liquibase:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Use this setting only when the CLI or a setup step already built the schema. Disabling Liquibase on an empty database leaves the app without tables. Maintain a separate test with Spring Boot auto-run enabled if production intends to run migrations on startup.

Avoid setting Hibernate <code>ddl-auto=update</code> to auto-create missing columns when Liquibase owns the schema: tests might pass even though the changelog is incomplete.

## 10. Testing Failure Scenarios

### 10.1. Invalid Changelog Syntax

On a lab branch, deliberately break YAML indentation in **a new, undeployed changeset**. `validate` must fail and deployment must be blocked. Restore the file after testing. Never edit historical changesets on released branches.

### 10.2. Failed Precondition

Create a test changeset with <code>onFail: HALT</code> requiring a nonexistent table. Expected results:

- `update` exits non-zero with a message clear enough to identify the cause.
- The pipeline stops without continuing to deploy.
- The failed changeset is not marked as succeeded in DATABASECHANGELOG.

Never choose <code>MARK_RAN</code> just to turn red CI green when the database does not meet expected state.

### 10.3. Killed or Timed-Out Job

Test only on a disposable database. After intentionally interrupting the process, inspect history and physical objects. The DBMS may have committed DDL partially or exhibit distinct transaction/implicit-commit behavior; never assume everything rolled back based on exit code alone.

Inspect DATABASECHANGELOGLOCK and active sessions. Never drop the lock table or manually flip the `locked` flag in production to bypass a timeout.

## 11. Separating Environments, Config, and Credentials

Pipelines usually span multiple environment tiers:

| Environment | Database | Credentials | Role |
|---|---|---|---|
| Ephemeral CI | Fresh database per job | Test-only credential | Validate, apply, and assert |
| Development | Dev database | Development identity | Test changes |
| Staging | Production-like database | Staging migration identity | Rehearsal and integration |
| Production | Live serving database | Production migration identity | Controlled deployment |

Principles:

- Each environment has its own URL/target alias and secrets.
- Production credentials are exposed only to jobs targeting the protected environment after approval.
- Never allow untrusted pull requests to read production secrets.
- Separate runtime accounts from migration accounts where architecture permits.
- Migration identities need only DDL/DML and Liquibase metadata rights within the service's scope—not default superuser.
- Never store passwords in changelogs, Dockerfiles, images, command lines, debug logs, or SQL previews.
- Where the platform supports OIDC/workload identity, consider short-lived, tightly scoped credentials.

### 11.1. Verifying the Target Database Before Update

Do not merely check that a connection succeeds. PostgreSQL example:

~~~sql
SELECT current_database(), current_user, current_schema();
~~~

Cross-check against the release manifest and allowlist. If URL, database, principal, or schema mismatches expectations, halt before running DDL. Database names, hostnames, and schemas can also be internal metadata, so classify log outputs appropriately.

### 11.2. Never Bake Secrets into Build Images

Application/Liquibase images are promoted across environments; credentials are supplied at job runtime. Never build an image containing staging passwords and promote it to production. Artifact digests and changelogs stay identical across plan/apply, while secrets follow each environment's identity.

### 11.3. Secret Masking Is Not Sufficient

CI secret masking typically redacts exact literal matches, yet can miss values after encoding, string splitting, or exception printing. Therefore never echo secrets, run <code>env</code> or <code>printenv</code>, enable shell tracing around secret-handling steps, or upload workspaces holding defaults files with credentials.

## 12. Orchestrating Staging and Production

A safe release progresses through these steps:

1. Merge a CI-passing, reviewed commit.
2. Lock down image digest, root changelog, and Liquibase/JDBC driver versions.
3. Run staging preflight: connectivity, database, schema, credentials, privileges, and history.
4. Generate SQL preview from **current staging** state, review, and run staging update.
5. Verify staging schema, DATABASECHANGELOG, data, and application.
6. Run smoke/integration tests, including legacy read/write paths during rolling deployments.
7. Generate production SQL preview using the exact artifact, target, and parameters.
8. Review lock risk, backfills, data impact, backups, and abort thresholds.
9. Obtain release/environment approvals.
10. Execute production update using the approved artifact/configuration.
11. Verify and roll out the compatible application while monitoring metrics.

### 12.1. Putting a Gate Between Plan and Apply

~~~text
plan-production
       |
       v
Verify target + generate SQL preview
       |
       v
Store plan in access-restricted artifact store
       |
       v
Review SQL, lock impact, backup, and compatibility
       |
       v
Approval bound to release + plan digest
       |
       v
apply-production
       |
       v
Recheck target + update
       |
       v
Verify history/schema/data + release report
~~~

GitHub protected environments gate execution **before the job starts**. To let reviewers inspect production-generated SQL prior to approving `update`, split plan and apply into two jobs or workflows. A single job that previews and immediately updates has no approval gate between them, even if that job began after an environment approval.

### 12.2. Production Runners Must Be Isolated

Production databases typically reside on private networks. Self-hosted runners must be governed as high-privilege infrastructure:

- Never run untrusted pull request code on runners with access to production databases.
- Restrict egress/network access and Docker/host permissions.
- Patch regularly, audit access, and protect temporary filesystems.
- Isolate runners per environment if risk warrants it.
- Purge temporary secret files post-job and never cache credentials.

Never open public database ports merely to simplify connectivity for cloud CI runners.

### 12.3. Post-Migration Application Gate

Completing schema migration does not mean the app is ready for traffic. For Spring Boot, check startup/readiness, queries, repositories, APIs, and connection pool health. When a dedicated migration job owns DDL, runtime applications typically disable Liquibase auto-run so individual replicas do not trigger concurrent migrations.

## 13. Ensuring Preview and Update Use the Same Artifact

A classic mistake is reviewing SQL from commit A while the pipeline executes changelogs from commit B or under different contexts.

Maintain a release manifest:

| Field | Content |
|---|---|
| Release id | e.g. `orders-2026.11.19-1` |
| Git commit | Full commit SHA |
| Changelog | Master changelog path |
| Artifact | Image digest containing changelog and CLI |
| Toolchain | Liquibase version, JDBC driver, DBMS/version |
| Target | Environment and target alias |
| Schema | Default schema, Liquibase metadata schema |
| Filters | Non-secret contexts/labels/parameters |
| Plan | Restricted-access SQL preview URI and hash |
| Approval | Reviewer, timestamp, change/release ticket |

A hash detects post-review plan tampering, though it does not prove the SQL is safe, free of secrets, or guaranteed identical at runtime if database state shifted. After approval, re-run preflight/status before `update` to catch drift or concurrent DBA changes.

If target, artifact, DBMS, parameters, or changelog change, return to review instead of reusing stale approvals. Never place raw JDBC URLs containing credentials into manifests.

### 13.1. Never Edit Deployed Changesets

Liquibase stores checksums in DATABASECHANGELOG. When an old mapping or SQL statement turns out flawed, create a new corrective changeset or verified data job. Editing historical changeset contents causes checksum mismatches across environments and breaks alignment between preview and deployed state.

### 13.2. Review SQL Per Environment

SQL previews from a clean database can differ from expected SQL in production when objects, contexts/labels, DBMS/versions, or changeset history differ. Especially for changesets with preconditions and live data checks, evaluate previews against production-like state.

## 14. Observing Migrations and Archiving Evidence

Logs should capture enough detail for investigation:

- Service, release ID, environment/target alias.
- Root changelog, image digest, and Liquibase version.
- Changeset id/author, status, and duration.
- Pending changesets before update and post-update outcome.
- Approval reference, verification results, and incident reference on failure.

Never print passwords/tokens, full environment dumps, datasource objects, or raw SQL containing sensitive data literals onto widely accessible consoles.

### 14.1. Metrics to Monitor

| Category | Useful Metrics |
|---|---|
| Liquibase | Migration duration, pending changesets, lock wait |
| Database | Blocked queries, deadlocks, DDL lock duration |
| Resources | CPU, I/O, WAL/redo/binlog, storage |
| Replication | Lag and replica recovery health |
| Application | Error rate, timeouts, p95/p99 latency, connection pool |
| Backfill | Batch throughput, checkpoints, remaining rows, mismatches |

Define pause/abort thresholds upfront based on SLOs and representative data. A tiny lab index reveals nothing about index-build time on a table with hundreds of millions of rows.

### 14.2. Interpreting Job Outcomes

| Job Outcome | Interpretation | Next Step |
|---|---|---|
| Exit 0 | CLI reported success | Still verify schema, data, history, and app contract |
| Exit non-zero | Error detected | Halt release; inspect actual state |
| Timeout/kill | Uncertain whether final transaction completed | Never retry blindly; inspect objects and history |

Never mark a deployment complete based solely on HTTP 200 from the app or Liquibase exit code 0.

## 15. Rolling Deployment and Expand–Contract

During rolling deployments, app V1 and V2 can run simultaneously. Migrations must uphold the contract with every active writer and reader.

Example:

1. **Expand:** add nullable <code>status_code</code>; app V1 continues running.
2. **Deploy V2:** dual-write code, fallback reads, and comparison metrics.
3. **Backfill:** populate legacy rows in batches with checkpoints, retries, and throttling.
4. **Verify:** check NULL/mismatch counts and resolve unmapped values.
5. **Switch read:** shift reads to the new column via feature flag/canary.
6. **Enforce:** add NOT NULL/CHECK once all writers comply.
7. **Contract:** drop the old column in a later release after all dependent pods/jobs/consumers are gone.

If V1 still writes the old column while backfill runs, the new column goes stale right after batches pass. Drain old writers, use tested bridges/triggers, or reconcile before switching the read path.

Liquibase locks coordinate Liquibase history updates; they do not stop old applications from reading or writing. Never bundle breaking `dropColumn` or incompatible constraints into the initial release merely because SQL validated.

### 15.1. Startup Migration vs. Dedicated Job?

For local development and tiny changes, Spring Boot auto-run is convenient. Production services with multiple replicas or long DDL typically benefit from a dedicated migration job separating DDL privileges, approvals, and execution timing from individual pod startups.

When a separate job owns migrations, the runtime application can configure:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Disable auto-run only once the pipeline has a clear schema update owner. Never disable both paths and then deploy code expecting uncreated objects.

## 16. Concurrency, Locks, and Timeouts

Liquibase uses DATABASECHANGELOGLOCK to coordinate processes sharing a history scope. Across multiple runners/jobs:

- One job holds the lock while others wait or time out.
- The lock does not replace deployment approvals or leader selection.
- Out-of-band DDL outside Liquibase can still conflict.
- DBMSs vary in transactional DDL and implicit-commit behavior.
- Retrying after a timeout must rely on physical state and history, not exit codes alone.

Assign one clear migration owner per target and restrict concurrent runs. Conceptual concurrency guard for production:

~~~yaml
concurrency:
  group: liquibase-production-orders
  cancel-in-progress: false
~~~

In multi-environment workflows, the concurrency group must distinguish actual targets. Avoid <code>cancel-in-progress: true</code> if it could interrupt running DDL mid-flight.

### 16.1. When a Lock Appears Stuck

1. Check whether the lock-holding process is still running.
2. Inspect its logs and corresponding database session.
3. Determine how far DDL progressed and inspect current objects.
4. Release the lock only with proof the old process stopped, following an approved runbook.
5. Check DATABASECHANGELOG before retrying.

Never drop the lock table or manually update the `locked` flag just to turn a pipeline green.

## 17. Rollback, Forward Fix, and Recovery

Do not automatically roll back the entire database when a pipeline fails. Distinguish failures occurring before update, during update, and after update.

| Timing | Possible State | Remediation |
|---|---|---|
| Validate/preview failed | No DDL from update executed | Fix changelog/config and re-run CI |
| Wrong target/credentials | Not run or connected to wrong target | Halt and audit actual target |
| Failed mid-update | Some DDL/DML may have committed | Reconcile objects, history, and transactions |
| Job timeout/kill | Uncertain if final statement finished | Never retry blindly; inspect state |
| Update succeeded, verify failed | Schema changed but data/app contract unmet | Stop app rollout and investigate |
| App rollout failed post-migration | Database updated; old app may still run | Roll back app if compatible; consider keeping expanded schema |

### 17.1. Rehearsing Rollback on a Disposable Database

With the two sample changesets, on a disposable lab database only:

1. Generate or inspect rollback SQL for the latest changeset using the right command for your Liquibase version.
2. Confirm the planned rollback drops <code>status_code</code>.
3. Roll back one changeset.
4. Verify the column disappeared and rollback history recorded cleanly.
5. Re-run `update` and verify the column is recreated.

Never treat `dropColumn` as a data-preserving rollback. If records already populated `status_code`, dropping the column destroys those values.

### 17.2. Forward Fix Is Often Safer

When a changeset transformed data destructively or the DBMS cannot fully roll back DDL, forward-fixing via a new changeset is often safer. Restoring from backup requires planning around data-loss windows and halting application writes.

A Liquibase tag is not a database snapshot; rolling back an application image does not automatically roll back the schema. Recovery plans must consider application version, schema version, and newly created data together.

### 17.3. Runbook for Migration Failures

A practical runbook should specify:

- Who is the incident owner and who is authorized to approve retries.
- How to locate the job, release ID, target, changeset ID, and logs.
- Queries to inspect catalogs, DATABASECHANGELOG, and DATABASECHANGELOGLOCK.
- Checks for transactions, DDL locks, replication lag, and active writers.
- Criteria to halt rollout and roll back the application.
- When to use forward fix vs. restore.
- How to archive evidence and write post-remediation reports.

Never edit DATABASECHANGELOG manually to make things look completed.

## 18. Scaling to Multiple Databases and Tenants

When one release updates multiple databases/tenants, track state independently per target:

~~~text
Release orders-v2
    |
    +--- Tenant A --> validate/update/verify --> PASS
    |
    +--- Tenant B --> validate/update/verify --> PASS
    |
    +--- Tenant C --> validate/update/verify --> FAIL
    |
    +--- Tenant D --> not yet run
~~~

Never mark an entire release successful when tenants C/D have not passed. The pipeline needs:

- A target tenant registry/allowlist.
- Correct credentials and schema scope per target.
- History and locks scoped appropriately to the migration unit.
- Per-database/tenant checkpoints, status, SQL previews, and verification.
- Concurrency limits to avoid overloading shared infrastructure.
- Resumption from failed targets without blindly re-running completed ones.
- Application compatibility across both upgraded and un-upgraded tenants during rollout.

A single shared DATABASECHANGELOG is unsuitable if multiple tenant schemas must apply the same changesets independently; a changeset recorded in shared history would be skipped for other tenants. Design history scoping before scaling the pipeline.

### 18.1. Partial Failure

When tenant C fails:

1. Record which changeset C reached and which objects changed.
2. Check DBMS transactions and C's individual history state.
3. Never collapse all tenants into a single detail-less pass/fail flag.
4. Decide on retry, global pause, or forward fix per application contract.
5. Confirm A/B do not need and do not receive unintended re-runs.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running only `validate` | Real SQL or constraints can still fail | Apply on ephemeral DB and assert |
| Testing only on clean DBs | Misses legacy data, locks, and large backfills | Rehearse on staging with representative data |
| Skipping history checks | Missed changesets or wrong target | Assert DATABASECHANGELOG and `status` |
| Skipping second `update` test | Re-run behavior unverified | Add idempotence test |
| Using `latest` image tag | Toolchain shifts between runs | Pin versions/digests and drivers |
| Printing SQL preview to public console | Exposes literals and metadata | Use restricted-access, retention-controlled artifacts |
| Passing production secrets to PR jobs | Untrusted PRs could read credentials | Separate ephemeral CI from protected deployments |
| Not verifying JDBC target | Migration hits wrong database | Allowlist, identity check, and approval |
| Opening public DB ports for runners | Expands attack surface | Use private runners/networks |
| Previewing artifact A, updating artifact B | Reviewed SQL differs from executed SQL | Bind commits/digests and parameters |
| Deploying app before migration | App crashes on missing tables/columns | Enforce migration gate before app rollout |
| Contracting right when V2 deploys | Breaks live V1 instances | Multi-release expand–migrate–contract |
| Retrying right after timeout | Objects may already be partially created | Reconcile catalog/history before retrying |
| Manually editing checksums/history | Hides drift and hampers recovery | Author new changesets and fix root cause |
| Blindly rolling back destructive DDL | Destroys data written post-migration | Review rollback or forward fix |
| Ignoring replication lag | Replicas overload during backfills | Throttle, monitor metrics, set stop criteria |
| Using superuser everywhere for migrations | Enlarges blast radius on secret leak | Least privilege, scoped per service |

## 20. Extension Exercises

### Exercise A — Validate Failure

On a lab branch, introduce invalid YAML indentation into a new, undeployed changeset. Run CI, confirm `validate` fails, and verify the deploy job is blocked. Restore the file and confirm CI passes.

### Exercise B — Precondition Failure

Create a test changeset with <code>onFail: HALT</code> requiring a nonexistent column. Verify `update` halts and does not record the changeset as succeeded. Never use production to induce failures.

### Exercise C — Idempotence

Run `update` twice on a clean database. Compare history, objects, and checksums. Explain why outcomes would differ with `runAlways`/`runOnChange` changesets.

### Exercise D — Rollback Rehearsal

On a disposable database, inspect rollback SQL, roll back the last changeset, and run `update` again. Verify the column, history, and data-loss risks of `dropColumn`.

### Exercise E — Wrong Target

Set the URL of a second lab database while leaving an mismatched target alias. Preflight must halt before `update`. Disallow silent fallback to a default JDBC URL when config is missing.

### Exercise F — Approvals and Secrets

Create a test staging environment and simulated production environment. Restrict production secrets to deployment jobs with required reviewers. Confirm untrusted PRs cannot access these credentials.

### Exercise G — Rolling Deployment

Add a nullable column and simulate V1 and V2 running concurrently. Practice dual-write, fallback reads, and backfill, then enforce constraints in a separate release. Identify up to which release the old app can still safely roll back.

## 21. Pipeline Acceptance Checklist

- [ ] Root changelog and included files are version-controlled.
- [ ] Each changeset has a stable `id`/`author`/path.
- [ ] Liquibase CLI, JDBC driver, and container image versions are pinned.
- [ ] CI runs against ephemeral PostgreSQL without production secrets.
- [ ] `validate` and `status` target the right database.
- [ ] SQL previews are generated and access-protected.
- [ ] `update` on ephemeral DB builds the schema accurately.
- [ ] Assertions verify tables, columns, constraints, and relevant data.
- [ ] DATABASECHANGELOG records expected changesets and checksums.
- [ ] Second `update` does not re-execute ordinary changesets.
- [ ] Spring Boot integration tests run when changes affect repositories/APIs.
- [ ] Negative tests and rollback rehearsals run on lab databases.
- [ ] Staging has isolated secrets and verification results.
- [ ] Production enforces target allowlists, environment approvals, and private networking.
- [ ] Preview and update use the exact same commit/image digest and parameters.
- [ ] SQL preview is reviewed against current target database state.
- [ ] Runtime and migration users follow least-privilege separation.
- [ ] No passwords, tokens, full environments, or sensitive data appear in logs.
- [ ] No automatic retries occur when migration state is uncertain.
- [ ] Schema changes maintain compatibility during rolling deployments.
- [ ] Monitoring tracks locks, replication lag, latency, and error rates.
- [ ] Runbooks for app rollback, forward fix, and restore have been rehearsed.
- [ ] Postflight checks verify schema, data, history, and smoke tests.
- [ ] Clear owner and auditable release evidence exist.

## 22. Conclusion

A reliable Liquibase pipeline requires far more than a single `update` command. CI must validate, generate SQL previews, execute migrations on ephemeral databases, verify schema and history, and confirm idempotency. CD must verify target identity, isolate credentials per environment, review SQL against target state, obtain approvals, apply the exact same artifact, and verify actual outcomes.

DATABASECHANGELOG and DATABASECHANGELOGLOCK manage history and coordinate Liquibase processes, yet they do not replace data testing, coordination of out-of-band DDL, or compatible application design. For contract-breaking changes, use multi-release expand–migrate–contract; for failed migrations, inspect physical state before retrying, rolling back, or forward-fixing. Combining changelogs, changesets, preconditions, checksums, least privilege, auditing, and CI/CD gates makes migrations repeatable, observable, and far safer across environments.
