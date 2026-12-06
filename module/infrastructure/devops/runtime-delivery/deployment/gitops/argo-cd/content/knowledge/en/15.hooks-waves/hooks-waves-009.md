# Assessing Data Migrations and Compensation When a Hook Fails

## 1. A Failed Hook Does Not Tell You Where the Data Ended Up

A PreSync Job can update a database successfully and then fail on a final check. Argo CD sees the Job fail and blocks the rollout, yet the database may already contain the new schema or data. Re-running immediately under the assumption that "nothing changed" can cause duplicate writes or corrupt completed state.

Likewise, a failed PostSync smoke test does not automatically revert the database to the previous schema. Rolling back Kubernetes manifests does not mean rolling back data either.

Therefore, migration assessment must separate the Argo CD operation result, the Job execution state, and the actual state of the database or external services. This lesson covers choosing phases, designing safe re-execution, and deciding between fixing forward or compensating.

The lab uses a dedicated PostgreSQL database containing only dummy data to distinguish errors before `COMMIT` from errors after `COMMIT`. Do not run these examples against real application data and do not use a hook to automatically wipe data without verifying state.

## 2. Classify Changes Before Attaching Them to a Hook

| Migration type | Example | Questions to evaluate |
|---|---|---|
| Schema expansion | Adding an optional column or new table | Can old code continue running with the expanded schema? |
| Data backfill | Computing values for existing rows | Can it be batched, checkpointed, and verified for correctness? |
| Read/write cutover | New code uses new fields | Are old and new versions compatible when running together? |
| Schema contraction | Dropping a column or old format | Have all consumers stopped using it, and how do you recover? |
| Off-database actions | Calling APIs, modifying object storage, emitting events | Is there a shared transaction, idempotency key, or suitable compensation? |

Do not treat every migration as a short statement finishing within a rollout window. Backfilling millions of rows may require a dedicated task with progress monitoring and load throttling, rather than holding a PreSync Job open for a long time.

Do not judge reversibility simply by whether someone wrote a `down.sql` file. If a forward step merged, deleted, or irreversibly transformed information, a formal reverse script cannot restore the original data.

You must know the database engine, version, statement types, and external resources truly involved. Transactional properties of one tool cannot be extrapolated to the entire deployment pipeline.

## 3. Transactions Have a Specific Boundary

A database transaction can group supported changes into one commit/rollback unit. However, that boundary only covers operations inside the transaction with semantics guaranteed by the database.

| Situation | What can happen when the Job reports failure |
|---|---|
| Error before `COMMIT` in an uncommitted transaction | Changes in that transaction may be rolled back per database rules |
| `COMMIT` succeeded, then script failed afterward | Committed data remains |
| Each batch commits separately | Earlier batches may persist while later ones remain incomplete |
| Request sent to external service, then error | Off-database side effects may already have occurred |
| Connection lost during `COMMIT` | Client may not know the outcome; state reconciliation is required |

PostgreSQL describes transaction atomicity in [Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html). Do not assume every DDL statement works inside every transaction: for instance, `CREATE INDEX CONCURRENTLY` has specific restrictions and cannot run inside a transaction block per [CREATE INDEX](https://www.postgresql.org/docs/17/sql-createindex.html).

An uncommitted transaction rollback differs from a compensating action after data has committed. Compensation is a new task with preconditions and its own failure modes; it is not turning back time.

## 4. Choose Phases Based on Application and Data Compatibility

PreSync can fit a schema expansion step compatible with old code that must finish before the new rollout. Remember, however, that while PreSync runs, old Pods may still be serving users and writing data.

PostSync can verify that the new release reads/writes properly under the desired schema. It should not be the sole place creating a mandatory schema required for new code to start, because the workload might fail health checks before PostSync can begin.

Sync hooks and waves can further coordinate inside the deployment stage, provided ordering and conditions have a clear contract. Phases/waves do not create a distributed transaction across Kubernetes and the database. Hook mechanics are described in [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

| Intended design | Risk if compatibility is unchecked |
|---|---|
| PreSync drops a column old code still uses | Service can fail before rollout even starts |
| PostSync creates a field required by new code | Workload may never become healthy enough to reach PostSync |
| SyncFail always runs down-migration | Can corrupt data new code or requests already used |
| Immediately roll back image when smoke test fails | Old code may not be able to read the current schema/data |

For breaking migrations, design a dedicated state-transition plan, which may include write freezes, maintenance windows, or multi-release changes. Do not try to solve it merely by changing hook annotations.

## 5. Expand, Cut Over, Contract Later

A commonly useful structure breaks changes into compatible stages:

1. Add the new structure while keeping the old path functional.
2. Deploy code capable of working with the transitional state per contract.
3. Backfill data with checkpoints and verification.
4. Switch consumers to the new structure and observe all read/write paths.
5. Remove the old structure only after proving no consumers still need it.

For instance, adding a new column while retaining the old column can allow rolling back code without immediately deleting new data. Yet dual writes carry their own risks: two writes may not both succeed, requiring precedence rules, reconciliation, and handling partial state.

Do not assume adding a column is always non-disruptive. DDL, defaults, constraints, and table size can cause different locks or load depending on the database engine/version. Test with representative data and traffic, checking lock timeouts, duration, and concurrent writes.

The contraction stage should have its own criteria rather than running automatically in the same hook that just pushed new code. A rollout turning Healthy does not prove every batch worker, report job, or sibling application has stopped using the old structure.

## 6. Safe Re-Execution Needs More Than IF NOT EXISTS

A migration can be re-run by an operator, Argo CD retry, the Job controller, or another pipeline. Kubernetes likewise offers no universal guarantee that a Job program runs strictly once. See [Jobs: Handling failures](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Required components typically include:

- A stable migration identifier with controlled content/version.
- A ledger recording which steps completed and the checksum of each artifact.
- Precondition and postcondition checks on actual schema and data.
- Locking or coordination to avoid multiple runners executing concurrently by accident.
- A way to detect and resume incomplete work, or halt for investigation when safe inference is impossible.

`CREATE TABLE IF NOT EXISTS` does not prove an existing table has the right schema. `INSERT ... ON CONFLICT DO NOTHING` does not prove a conflicting row has the right content. An "already applied" message is trustworthy only when state/version was reconciled against a contract.

The ledger entry and data changes should be committed in the same transaction when possible. If the ledger records success before the main task finishes, a retry may skip an incomplete migration.

A fixed checksum detects when someone edits a deployed migration under the same ID. It does not validate all business data by itself; postconditions remain necessary.

## 7. Migration Locks Must Scope to the Data Resource Itself

An Application having a running operation does not stop another Application, another cluster, or an external tool from calling the same database. A Job name is not a distributed lock.

Use locking capabilities of the database engine or a suitable migration framework. In PostgreSQL, advisory locks carry application-defined meaning; every runner must follow the same convention for locks to coordinate them. Distinguish session-level from transaction-level locks to know when a lock releases. See [Explicit Locking](https://www.postgresql.org/docs/17/explicit-locking.html).

Bound lock wait times and statement durations. Locks must not be held indefinitely because a runner lacks a deadline. At the same time, a Job timeout must not be interpreted as confirmation that the database rolled back every request.

When a runner is interrupted or disconnected, inspect live database transactions/sessions and the ledger. A request already received by the database may take time to finish; avoid submitting a conflicting migration before knowing its status.

Do not grant the migration runner superuser privileges just to avoid permission errors. Permissions should fit the specific schema/tasks and stay separate from application runtime permissions.

## 8. SyncFail Compensation Must Be Conditional, Not Blindly Down-Migrating

A SyncFail hook can collect diagnostics or execute a designed compensating action. However, it does not inherently know which migrations committed, which requests had effects, or which data new users are already consuming.

Before any compensating action, establish:

| Condition | Example question |
|---|---|
| Identify the exact operation/resource | Was this record actually created by the run being handled? |
| Know current state | Is the item still `reserved` or already `consumed`? |
| Avoid overwriting later valid changes | Is there a version/condition check to prevent clobbering another actor? |
| Repeatable execution | Does a second compensation attempt create new side effects? |
| Completion evidence | Which ledger/status confirms the outcome? |
| Compensation failure handling | Who continues, and what data remains in an intermediate state? |

A conceptual example is releasing only a reservation matching the operation ID, `reserved` status, and expected version. If it is already `consumed`, do not reset it simply because an old hook failed.

Verify comparison conditions and affected row counts; an `UPDATE` affecting 0 rows does not always mean success. It may indicate state changed outside the contract.

Do not put `DROP COLUMN`, table resets, or namespace deletions in SyncFail to simulate a generic rollback. Those actions can destroy data or systems already serving traffic from an earlier successful deployment stage.

## 9. Compensation, Fixing Forward, and Backup Restore Serve Different Goals

| Approach | When to consider | Limitations |
|---|---|---|
| Retry same step | Transient failure and step verified repeatable | Does not fix buggy scripts or unclear data |
| Fix forward | Keep valid data and complete the new state | Must stay compatible with running code and verify missing parts |
| Compensate | Suitable business compensation exists for committed effects | Is a new action; does not magically restore prior state |
| Code/manifest rollback | Old version is compatible with current data | Does not automatically reverse migrations |
| Backup/PITR restore | Data must be recovered to a target point in time | Must assess subsequent writes and restore procedures |

Do not treat restoring an entire database as the default compensation for one migration in a shared system. Doing so can wipe unrelated valid changes. Clear data ownership, blast radius, and recovery objectives are required.

Keeping compatible structures during transitions often leaves more fix-forward or code-rollback options than dropping early. Still, you must manage transitional state and schedule removal of old structures rather than carrying migration debt forever.

If SyncFail itself fails, the operation must still be treated as failed with follow-up handling. Do not record "rolled back" merely because a compensation Job was created or partially executed.

## 10. Lab: Distinguishing Errors Inside a Transaction from Errors After COMMIT

### Prerequisites

Use a lab PostgreSQL instance compatible with the PostgreSQL 17 syntax examples, the `psql` client, a dedicated database named `argo_migration_lab`, and a lab-only account. Do not connect to a real application database or a replica containing sensitive data.

The database is assumed to be pre-provisioned per environment procedure. This lesson does not create a database cluster, grant superuser rights, or put credentials in Git. Use your existing lab connection mechanism; commands always specify `-d argo_migration_lab` and never print passwords.

Schema `argocd_migration_demo` must not exist yet. If an unknown schema already exists, choose a fresh lab schema name and update the examples consistently rather than dropping it to re-run.

The SQL files below are run standalone via `psql` against the dummy-data database. They simulate states a hook can encounter; they are not a shared production migration suite.

### Step 1: Create Baseline Data

Create `00-baseline.sql`:

```sql
DO $$
BEGIN
  IF current_database() <> 'argo_migration_lab' THEN
    RAISE EXCEPTION 'Unexpected database for this lab';
  END IF;
END
$$;

BEGIN;
CREATE SCHEMA argocd_migration_demo;
CREATE TABLE argocd_migration_demo.items (
  id integer PRIMARY KEY,
  old_value text NOT NULL,
  new_value text
);
CREATE TABLE argocd_migration_demo.applied_steps (
  version text PRIMARY KEY,
  checksum text NOT NULL,
  applied_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO argocd_migration_demo.items (id, old_value)
VALUES (1, 'alpha'), (2, 'beta');
COMMIT;
```

Run from a client environment connected to the lab host/user:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 00-baseline.sql
```

Do not add `IF NOT EXISTS` to mask an unexpected baseline schema. If the file errors because objects already exist, inspect the state before proceeding.

`-X` ignores personal/system `psql` config files; `ON_ERROR_STOP` keeps SQL errors from being skipped over as an overall script success. Usage and exit codes are described in [psql](https://www.postgresql.org/docs/17/app-psql.html).

### Step 2: Intentionally Fail Before COMMIT

Create `10-fail-before-commit.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';
UPDATE argocd_migration_demo.items
SET new_value = upper(old_value)
WHERE new_value IS NULL;
SELECT 1 / 0;
COMMIT;
```

Run:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 10-fail-before-commit.sql
```

The command is expected to exit with an error on division by zero. In this non-interactive script run, the uncommitted transaction is not retained as a completed migration. Read with a new connection:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT id, old_value, new_value FROM argocd_migration_demo.items ORDER BY id;"
```

Expect `new_value` on both rows to remain `NULL`. This conclusion is tied to the transaction and statements in this example; do not generalize it to claim every failed Job automatically rolls back all effects.

### Step 3: Intentionally Fail After COMMIT

Create `20-fail-after-commit.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';
UPDATE argocd_migration_demo.items
SET new_value = upper(old_value)
WHERE new_value IS NULL;
INSERT INTO argocd_migration_demo.applied_steps (version, checksum)
VALUES ('expand-v1', 'lab-content-v1');
COMMIT;

SELECT 1 / 0;
```

Run via `-f` as a separate script:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 20-fail-after-commit.sql
```

Do not combine the whole contents into a single `-c` string and do not pass `--single-transaction` for this step; the exercise intentionally places an explicit `COMMIT` before the final error.

The command is still expected to fail, yet a new connection should observe `ALPHA` and `BETA` in the new column and the `expand-v1` record already present. Read:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT id, old_value, new_value FROM argocd_migration_demo.items ORDER BY id;"
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT version, checksum FROM argocd_migration_demo.applied_steps;"
```

This is the "hook failed, yet migration part committed" pattern. A process exit code is insufficient to decide whether to re-run an `INSERT` or backfill from scratch.

Do not re-run file 20 verbatim to fix the error: the version record already exists, and the post-commit error is still there. Identify the state first, then use a step with a repeatable contract.

## 11. Continue with Verification Instead of Duplicate Writes

Create `30-reconcile-step.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';

DO $$
DECLARE
  stored_checksum text;
BEGIN
  IF NOT pg_try_advisory_xact_lock(24001) THEN
    RAISE EXCEPTION 'Another cooperating lab migration runner holds the lock';
  END IF;

  SELECT checksum INTO stored_checksum
  FROM argocd_migration_demo.applied_steps
  WHERE version = 'expand-v1';

  IF FOUND THEN
    IF stored_checksum <> 'lab-content-v1' THEN
      RAISE EXCEPTION 'Migration content marker mismatch';
    END IF;
  ELSE
    UPDATE argocd_migration_demo.items
    SET new_value = upper(old_value)
    WHERE new_value IS NULL;

    INSERT INTO argocd_migration_demo.applied_steps (version, checksum)
    VALUES ('expand-v1', 'lab-content-v1');
  END IF;

  IF EXISTS (
    SELECT 1
    FROM argocd_migration_demo.items
    WHERE new_value IS NULL OR new_value <> upper(old_value)
  ) THEN
    RAISE EXCEPTION 'Lab data postcondition failed';
  END IF;
END
$$;
COMMIT;
```

Run it twice separately:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 30-reconcile-step.sql
```

After each run, inspect the data and ledger using the existing verification queries. Expect the same version to still have only one record and the data to satisfy the postcondition.

`lab-content-v1` is a simple content marker for learning verification, not a cryptographic checksum computed from the file. A real workflow needs immutable artifacts and checksums matching reviewed migrations; do not use a handwritten string as proof of unchanged content.

The advisory lock in this example only coordinates runners sharing the same convention in the database. It does not block another client that ignores the lock from modifying the table. The lab has two dummy rows and no concurrent application writes; real environments need stronger contracts for concurrent writes.

The postcondition intentionally does not overwrite a different existing `new_value`. When data diverges, the script halts for investigation. That differs from blindly updating every row and declaring the state fixed.

## 12. Putting the Migration Runner into a Hook Deliberately

Once scripts and procedures have been tested independently, a hook Job can invoke a versioned packaged runner. Illustrative structure:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: app-migration-expand-v1
  namespace: migration-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 180
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrate
          image: registry.example.com/lab/migration-runner:reviewed-v1
          command: ["/app/migrate"]
          args: ["apply", "expand-v1"]
          env:
            - name: DB_CONNECTION
              valueFrom:
                secretKeyRef:
                  name: migration-lab-connection
                  key: connection
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

This is an integration skeleton, not a ready-to-run provided image/runner. `registry.example.com`, `/app/migrate`, and the environment variable contract must be replaced with real built and verified artifacts. The runner must support a non-root user, temporary directories if needed, connection/statement timeouts, and accurate exit codes.

The Namespace and Secret must exist before PreSync by design. Do not put a mandatory Secret only in the Sync phase and expect the migration to work on initial install. Credentials must not appear in source, URL args, or logs; the runner's database permissions must be scoped to migration needs.

Do not copy a lab verification shell script straight into an image and assume it suffices for large datasets. Prepare your migration framework, ledger, locking, observability, and application compatibility contract before introducing it into the release flow.

For long-running mutations, consider splitting them into a checkpointed stage and using a hook to verify the precondition before rollout. Do not let every Application sync accidentally restart an entire backfill.

## 13. Evaluating a Compensation Mechanism Using Specific State

Suppose a task creates a temporary reservation and then fails before completing the workflow. A compensation idea might be transitioning that operation's exact reservation from `reserved` to `released`.

Pseudocode should express the conditions:

```text
read record by confirmed operation_id
if already released and ledger matches: verify and finish safely idempotently
if currently reserved and version matches: update to released via compare-and-set
if already consumed or different version: stop to evaluate the new state
record compensation outcome along with traceability details
```

Do not replace this with "delete all reservations starting with deployment." Those records might belong to other operations or already be used by business flows.

If compensation involves external services, you need idempotency keys, timeouts, and reconciliation on lost responses. A request timeout does not prove the remote party never received the action; sending a counter-request blindly can scramble business ordering.

Not every compensation action has to be automated. States that cannot be safely inferred should be preserved with evidence and escalated to data owners. What matters is that the workflow knows what it did and what remains unknown, rather than faking a successful outcome.

## 14. When a Hook Fails: Gather Evidence Before Taking Action

For a real Application, start with the operation details and the Job for the specific run:

```sh
argocd app get migration-lab --argocd-context lab-argocd --show-operation
argocd app get migration-lab --argocd-context lab-argocd -o yaml
kubectl --context lab-cluster -n migration-lab get jobs,pods
```

Context and names are illustrative. Record revision, migration artifact, Job/Pod UID, failing phase, exit code, and redacted logs. Then inspect the ledger, schema/data postconditions, and session/lock states using appropriate read-only privileges.

| Evidence | Decision it supports |
|---|---|
| Migration never started due to image error | Fix runner environment before assessing data |
| Transaction rolled back with no external side effects | Evaluate retry after fixing root cause |
| Ledger/data confirm commit succeeded | Do not blindly re-run writes; address checks or subsequent steps |
| Some batches committed | Resume from checkpoint or evaluate scoped compensation |
| External request outcome unknown | Reconcile before sending more side effects |
| Code/schema incompatible | Choose a separately evaluated fix-forward or data recovery plan |

Turning off auto-sync does not cancel an already-running operation/retry. Retries may also pick up new revisions if policy allows; check the actual strategy and the source managing the Application. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If a running operation needs termination, follow an evaluated procedure and inspect tasks/databases afterward. [The terminate-op command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) is not a data rollback mechanism.

Selective sync skips hooks per Argo CD mechanics. Do not deploy the workload alone to bypass a failed migration and then report the release met all criteria. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

## 15. Completion Conditions and Takeaways from the Lab

A completed migration workflow must tie together database state, running code, and declarative source. Verification checkpoints should include schema version, ledger/checksum, transformed data, old/new code compatibility, and off-database side effects.

In the lab, both `psql` runs exited with errors yet left two different outcomes:

- Failing before `COMMIT` left none of the uncommitted transaction's `UPDATE` changes.
- Failing after `COMMIT` left both the written data and the ledger record.
- The verified continuation step recognized the completed state and checked postconditions instead of creating duplicate records.

This exercise does not claim PostgreSQL transactions solve every migration type or every other database engine. It demonstrates why a hook's `Failed` status must never be treated as the sole source of truth about data state.

There is no `DROP` schema/database step in this lesson. When cleaning up the lab, use a properly scoped dummy-data cleanup procedure; never copy a drop command into a shared database.

A final report should state clearly which migrations committed, which step failed, which compensating/fix-forward actions ran, and which data was verified. Saying "hook retry succeeded" lacks the information needed to evaluate release data safety.

## 16. Self-Check Questions

1. Does a PreSync Job failing after `COMMIT` guarantee the database remains in its pre-migration state?
2. Why does putting a down-migration into SyncFail not create a general-purpose rollback?
3. When old code is still serving traffic, what must be evaluated before a PreSync migration?
4. How should a ledger showing an existing version with a different checksum be handled?
5. How does a database advisory lock differ from a Job intended to have only one Pod?
6. If a commit request or external API call loses its response, why can you not assume the side effect did not occur?
7. What are the differences among compensation, fixing forward, and backup restore?
8. Why does schema contraction require criteria independent of a rollout merely turning Healthy?
9. What evidence is needed before re-running a migration that reported failure?

Migrations can be orchestrated by hooks, yet data safety comes from compatibility contracts, properly scoped transactions, safe re-execution, and reconcilable state. A compensation mechanism is trustworthy only when it knows exactly which side effects to address and which valid changes must be preserved.
