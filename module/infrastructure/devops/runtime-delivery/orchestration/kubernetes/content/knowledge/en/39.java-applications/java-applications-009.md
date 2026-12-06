# Running Migrations and Background Tasks Without Accidental Duplicate Execution Across Replicas

## 1. Why Do Multi-Replica Java Applications Easily Execute Tasks Twice?

Kubernetes manages workloads by **desired state**. With a Deployment at `replicas: 4`, the controller creates four Pods running the exact same image and configuration. Each Pod starts an independent Java process. If the program runs tasks at startup or embeds an internal scheduler, **all four processes have an opportunity to run that task**.

Common scenarios:

- **Spring Boot running Flyway/Liquibase automatically on startup:** every replica initializes the migration runner, competing for migration locks or database connections. Flyway/Liquibase track applied migrations and coordinate via database locks in supported setups, yet that should not be used as a default excuse to have every Pod run migrations whenever scaling.
- **In-app `@Scheduled`:** every instance maintains its own scheduler; a 02:00 reporting task can execute four times.
- **`CommandLineRunner`, `ApplicationRunner`, `@PostConstruct`, startup listeners:** callbacks fire in every Java process.
- **`initContainer` mutating the database:** initContainers run **per Pod**; rollouts, restarts, and scale-outs trigger extra runs.
- **Deployment `RollingUpdate`:** old and new version Pods overlap, and **surge** Pods may run simultaneously. Background tasks from both versions can execute at the same time.

For instance, suppose `orders-api` runs three replicas with HPA scaling up to six and `maxSurge: 1`. Putting daily invoice generation inside an `@Scheduled` method in that app does not create "one shared scheduler"—multiple processes can invoke the same logic in the same time window.

**Lesson goal:** choose the right mechanism for schema migrations, one-off tasks, periodic jobs, and continuous workers; structure safe release pipelines; use Jobs/CronJobs or leader coordination where appropriate; and design **idempotency, locking, retries, observability, and access controls** so duplicate triggers never corrupt data.

## 2. Classify the Workload Before Choosing a Solution

| Workload Type | Java Example | Usually Appropriate Mechanism | Guarantees Still Required |
| --- | --- | --- | --- |
| **Release-tied migration** | Flyway/Liquibase schema changes. | Dedicated pre-rollout Job, or controlled migration pipeline outside the cluster. | Schema versioning, migration locks, backward compatibility, validation, and backups. |
| **Release-tied one-off task** | Data backfill, record format migration. | Release-named Job; optionally split into small chunks. | Checkpoints, idempotency, rate/load limits, resume/retry. |
| **Periodic scheduled task** | Daily closing, emailing daily reports. | CronJob or centralized scheduler. | Prevent duplicate business writes on overlapping schedules/retries; missed-run & timezone handling. |
| **Continuous worker** | Consuming Kafka/RabbitMQ/SQS, processing orders. | Multi-replica Deployment with consumer groups/queues. | Clean ACKs/offsets, idempotent consumers, retries, dead-letter queues. |
| **Single active instance at a time** | External polling coordinator, controller leader. | Kubernetes Lease/leader election, DB locks, or dedicated coordinator. | Lease expiry, fencing, takeover, handling stale leaders still running. |

**The key design question** is: do you need "one work object requested", "at most one process holding execution rights", or "each business unit recorded at most once"? Those three **are not equivalent**.

Kubernetes `Job` and `CronJob` manage Pod lifecycles and retries, yet **do not guarantee exactly-once side effects in databases or external APIs**. If a Pod dies after committing to the database but before Kubernetes records Job completion, the Job may retry. Tasks must remain safe under re-execution.

## 3. Common Duplication Traps in Spring Boot

### 3.1. Automatic Startup Migrations

In Spring Boot apps bundling Flyway or Liquibase, auto-running migrations during application context creation is handy in simple setups. Across multiple replicas, however, it couples schema changes to Pod creation. Consequences:

1. New Pods stay unready waiting on migration locks or long migrations.
2. Rollouts stall or time out while old Pods keep serving.
3. If a migration breaks backward compatibility with the old version, existing Pods serving live traffic fail immediately before new Pods even turn Ready.
4. On failed or interrupted migrations, multiple Pods retry startup simultaneously, obscuring root causes.
5. HPA scale-ups or node replacements re-trigger startup logic unnecessarily.

In a workflow that **separates migrations from app runtime**, disable auto-migration in web Pods. Example Spring Boot env vars (apply only for the libraries actually present):

~~~yaml
env:
  - name: SPRING_FLYWAY_ENABLED
    value: "false"
  - name: SPRING_LIQUIBASE_ENABLED
    value: "false"
~~~

Check Flyway settings if using Flyway, or Liquibase settings if using Liquibase. Avoid running both against the same schema without an explicit plan. A dedicated process running a migration image/artifact executes during an approved deployment step.

**Never rely solely on `replicas: 1`** to avoid duplicates: Deployments replace Pods, old Pods linger while terminating, Jobs retry, or two pipelines can trigger concurrently.

### 3.2. `@Scheduled` Is a Local JVM Scheduler

Example configuration:

~~~java
@Configuration
@EnableScheduling
class SchedulingConfiguration {
}

@Component
class DailyBillingTask {
    @Scheduled(cron = "0 0 2 * * *", zone = "Asia/Ho_Chi_Minh")
    public void closeDailyBooks() {
        // Run daily closing logic.
    }
}
~~~

Every Spring instance with scheduling enabled runs the method independently. With four replicas, four daily closing attempts can fire on the same day. Adding `synchronized`, `ReentrantLock`, or `AtomicBoolean` in Java **locks only inside one process**, not across Pods.

Once a task moves to a CronJob or dedicated worker, remove or disable the `@Scheduled` path in API Pods. You can gate scheduling intentionally via configuration:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "app.jobs",
    name = "enabled",
    havingValue = "true"
)
@EnableScheduling
class SchedulingConfiguration {
}
~~~

This works only if **this is the sole class enabling `@EnableScheduling`** and tasks are managed through that setup. Setting `APP_JOBS_ENABLED=false` on web Pods will not disable schedulers enabled elsewhere. Even if enabled on only one Pod, coordination and idempotency are still necessary if Pods restart or two instances are misconfigured.

### 3.3. `initContainer` Does Not Mean "Run Once Per Deployment"

An `initContainer` executes before app containers **on every Pod**. Putting `ALTER TABLE` or data backfills inside an initContainer causes every rollout, scale-out, and Pod restart to run it again. InitContainers suit **Pod-local prep**, such as validating dependencies, generating local temp configs, or waiting on prerequisites with bounded timeouts.

For database-wide migrations, use a dedicated deployment step or migration Job with an explicit contract, verifying success before starting the app rollout.

## 4. Designing Safe Database Migrations Alongside Rolling Updates

Migrations must do more than "avoid duplicate runs": **old and new app versions must coexist safely during transitions**. Desired-state rolling updates commonly keep both API versions live simultaneously.

### 4.1. Expand -> Migrate Data -> Contract

Suppose table `orders` has column `customer_name`, and a new release splits it into `first_name` and `last_name`.

| Phase | Work Performed | Safety Condition |
| --- | --- | --- |
| **Expand** | Add new columns, tables, or indexes; keep old columns intact. | Old-version Pods still read and write using the old schema. |
| **App transition** | Roll out code reading/writing compatibly across transition. | Analyze dual-writes, fallback reads, and pre-existing rows. |
| **Backfill** | Migrate historical data in batches with checkpoints and rate limits. | Safely re-runnable and progress-tracked. |
| **Switch reads** | Point new app version exclusively to new columns/tables once verified. | Verify data parity and ensure no consumers rely on old columns. |
| **Contract** | Drop old columns/fields in a subsequent release. | Zero old Pods or downstream consumers remain; backups/restores tested. |

**Never drop or rename columns still used by old Pods** in a pre-deploy migration. DDL statements can acquire locks, rewrite tables, or spike latency depending on DB engine/version; test on production-sized clones and plan rollout timing carefully.

### 4.2. What Do Flyway and Liquibase Handle?

Flyway tracks migration history and serializes execution via database-appropriate locking. Liquibase maintains a changelog table and changelog lock. Both help prevent multiple processes from applying the same migration simultaneously, yet **neither automatically makes custom business migrations idempotent**, replaces expand-contract design, or rescues breaking schema changes while old Pods still run.

Rules for migration scripts:

- Give every migration a **stable ID/version**, peer review it, and test against realistic data.
- Never edit an already-applied migration; create a new migration for subsequent changes.
- Set lock/statement timeouts on long DDL/DML, monitor locks, and prepare interruption plans.
- For backfills, paginate by stable keys, record checkpoints, handle retries, and cap batch sizes to avoid saturating the DB.
- Take verified DB backups/snapshots and maintain recovery procedures for irreversible scripts.
- Never rely on `kubectl rollout undo` to undo schema changes: it only rolls back workload manifests, not database migrations.

### 4.3. Dedicated Migration Entry Point

Illustrative Java entry point using the Flyway API (requires packaging Flyway, JDBC driver, SQL scripts, and connection config into a migration image):

~~~java
public final class MigrationMain {
    public static void main(String[] args) {
        String jdbcUrl = required("DB_URL");
        String username = required("DB_USER");
        String password = required("DB_PASSWORD");

        org.flywaydb.core.Flyway flyway =
            org.flywaydb.core.Flyway.configure()
                .dataSource(jdbcUrl, username, password)
                .locations("classpath:db/migration")
                .load();

        flyway.migrate();
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

Never log passwords or JDBC URLs containing credentials. Grant only minimal DB privileges needed for migrations, separate from the API's runtime DB user. Where DDL privileges are required, scope them to the target schema under change control.

## 5. Kubernetes Jobs for Release-Tied Migrations

A **Job** creates Pods to execute finite work until reaching desired completions. `completions: 1` and `parallelism: 1` request one completion without parallel Pods, yet **do not guarantee exactly-once execution**: retries, Pod eviction, or controller failures can trigger re-runs. Migration logic must tolerate retries.

Example standalone Job assuming namespace `orders`, Secret `orders-db-migration`, and image `orders-migrator` with a dedicated JAR exist:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-migrate-r018
  namespace: orders
  labels:
    app.kubernetes.io/name: orders-migrator
    app.kubernetes.io/version: "r018"
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 1200
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app: orders-migrator
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrator
          image: registry.example.com/orders-migrator@sha256:REPLACE_WITH_VALID_DIGEST
          command: ["java", "-jar", "/app/migrator.jar"]
          env:
            - name: DB_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: jdbc-url
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: password
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

**Before running:** replace the placeholder digest with a valid SHA-256 digest and verify the packaged JAR, Secret, and DB permissions. This is an **illustrative manifest** and will not run as-is without those prerequisites.

Notable fields:

| Field | Meaning |
| --- | --- |
| `completions: 1`, `parallelism: 1` | Controller targets one completion without parallel Pods. |
| `backoffLimit: 1` | Caps controller retries on failure; tune or set `0` for migrations needing manual investigation before retry. |
| `activeDeadlineSeconds: 1200` | Gives the Job a ~20-minute max runtime budget before termination as failed. |
| `restartPolicy: Never` | Failed Pods trigger replacement Pods per Job policy rather than restarting containers in place. |
| `ttlSecondsAfterFinished: 86400` | Auto-cleans finished/failed Jobs after ~24 hours; ship logs/metrics before expiry. |
| `automountServiceAccountToken: false` | Omits Kubernetes API tokens for DB-only tasks; DB access uses Secrets separately. |
| Name `orders-migrate-r018` | Identifies this release's migration step. Because Job fields are immutable, use a fresh name per approved release. |

Even with one desired Pod, the Pod can die **after SQL commits** yet **before reporting success**. On retry, the SQL step may run again. Flyway/Liquibase history tables guard applied migrations; custom backfills/SQL need explicit checkpoints or idempotent transactions.

Never embed plaintext DB credentials in manifests or shell commands. When using an external secret controller, ensure Secrets sync before the Job starts.

## 6. Pipeline: Completing Migrations Before App Rollout

A release flow can follow:

~~~mermaid
flowchart TD
    A["Build/test, pin image digest"] --> B["Verify schema compatibility + backup"]
    B --> C["Create release migration Job"]
    C --> D{"Job Complete?"}
    D -->|"No"| E["Halt rollout; check logs, locks, SQL, DB health"]
    D -->|"Yes"| F["Server dry-run/apply new Deployment"]
    F --> G["Monitor rollout, readiness, canary"]
    G --> H{"App meets SLOs?"}
    H -->|"No"| I["Roll back compatible app version, inspect data"]
    H -->|"Yes"| J["Record revision and migration result"]
~~~

Example intentional commands in namespace `orders` (when the Job does not yet exist and the environment is approved for changes):

~~~bash
kubectl config current-context

# Create once per release; if AlreadyExists, verify identity/revision.
kubectl -n orders create -f migration-job-r018.yaml

# Wait for completion; timeouts or failures do not mean the DB stayed untouched—
# inspect logs and DB state.
kubectl -n orders wait --for=condition=complete   job/orders-migrate-r018 --timeout=20m

kubectl -n orders get job orders-migrate-r018 -o wide
kubectl -n orders logs job/orders-migrate-r018

# Apply the new Deployment only after Job and schema are verified.
kubectl -n orders apply --dry-run=server -f orders-deployment-r018.yaml
kubectl -n orders apply -f orders-deployment-r018.yaml
kubectl -n orders rollout status deployment/orders-api --timeout=10m
~~~

**Essential pipeline safeguards:**

1. **Block concurrent releases:** use CI concurrency locks/gates per app and database. Two differently named Jobs still hit the same DB.
2. **Enforce release identity:** track migration artifact digests, manifests, and commit SHAs. If a Job already exists, verify it matches the exact release before accepting `Complete`—never let an older release's Job satisfy the gate.
3. **Never blindly delete and recreate Jobs** just to work around immutable Job template errors. Determine how far the Job mutated the DB first; decide retries from migration history and idempotency.
4. **Gate rollouts on migration success:** if `kubectl wait` fails, abort immediately without ignoring exit codes.
5. **Verify business/schema state post-Job:** Job `Complete` only means process exit 0; verify schema version, locks, checkpoints, and DB metrics.
6. **Separate app and schema rollbacks:** confirm old app versions still work with the expanded schema; otherwise follow a dedicated data-recovery runbook.
7. **Provision Job resources:** ensure sufficient CPU/memory, quotas, DB slots, NetworkPolicies, registry access, and Secrets; `Pending`/`ImagePullBackOff` stalls pipelines before SQL even runs.

If using **Helm hooks** (`pre-install`, `pre-upgrade`) or **GitOps hooks/waves**, they can sequence Jobs ahead of workloads. Still, hooks can re-fire on upgrades, retries, or manual syncs; understand hook deletion policies, lifecycles, and timeouts, and ensure migrations remain safe on re-execution. Hooks do not replace idempotency.

## 7. Kubernetes CronJobs for Periodic Tasks

CronJobs create Jobs on a schedule. Use them for standalone periodic work such as invoice aggregation, cache cleanup, daily reporting, or batch settlements.

Example running at 02:00 daily in Vietnam time, assuming app and DB prerequisites are ready:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: orders-daily-report
  namespace: orders
spec:
  schedule: "0 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: report
              image: registry.example.com/orders-batch@sha256:REPLACE_WITH_VALID_DIGEST
              command: ["java", "-jar", "/app/batch.jar", "daily-report"]
              env:
                - name: REPORT_DATE_ZONE
                  value: Asia/Ho_Chi_Minh
              resources:
                requests:
                  cpu: 200m
                  memory: 256Mi
~~~

Notes:

- `spec.timeZone` is supported in modern Kubernetes (stable since **v1.27**); on older clusters, verify API support or adapt scheduling logic. **CronJob schedule timezone** and how Java computes `businessDate` must stay aligned.
- `concurrencyPolicy: Forbid` stops the CronJob controller from creating a new Job while **the previous Job from this same CronJob** is still active. If a run spans past the next trigger, that schedule slot may be skipped; never assume slow Jobs automatically catch up missed runs cleanly.
- `Replace` terminates the old Job to launch a new one, risking incomplete side effects. `Allow` permits overlapping Jobs. None of the three acts as a system-wide business lock.
- `startingDeadlineSeconds` bounds how late a Job can start after its scheduled time; if the controller misses the deadline, the run counts as missed. CronJob scheduling is **best-effort**—rare edge cases can miss a schedule or trigger twice.
- Concurrency policy applies **only within one CronJob**. Other CronJobs, manual Jobs, external schedulers, and in-app `@Scheduled` methods can still execute the same logic.
- Setting `suspend: true` halts creating future Jobs, **without stopping already-running Jobs**. When unsuspending, review missed schedules and `startingDeadlineSeconds` behavior for your cluster version.
- Image digests and JAR paths are placeholders; wire Secrets/identity, timeouts, and dependency readiness checks as needed.

A daily closing job should compute `businessDate` consistently and enforce a **business key** like `daily-report:2026-11-29`. Never use "Pod start timestamp" alone to decide which day to process, since retries or controller delays can cross midnight.

## 8. Preventing Duplicates at the Data Layer

### 8.1. Why JVM Locks, Single Replicas, and Jobs Are Not Enough

Suppose a worker consumes message `evt-879` from a queue:

1. Worker A reads the message and commits changes to the database.
2. Worker A crashes before sending an ACK to the broker.
3. Broker redelivers the message to Worker B.
4. Without idempotency, Worker B applies the mutation a second time.

Setting `replicas: 1` cannot prevent this. **At-least-once delivery** and retries are the norm across distributed systems, whereas **exactly-once side effects across multiple systems** must be engineered deliberately rather than assumed from schedulers or queues.

### 8.2. Transactions and Idempotency Keys

A common pattern stores an `event_id` or `operation_key` guarded by a **UNIQUE constraint** inside the exact same transaction as the business write.

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE processed_events (
    event_id text PRIMARY KEY,
    processed_at timestamptz NOT NULL DEFAULT now()
);
~~~

In Java, both operations must run inside **one database transaction**:

~~~java
@Service
public class PaymentEventHandler {
    private final ProcessedEventRepository processed;
    private final AccountRepository accounts;

    public PaymentEventHandler(
            ProcessedEventRepository processed,
            AccountRepository accounts) {
        this.processed = processed;
        this.accounts = accounts;
    }

    @Transactional
    public void handle(PaymentEvent event) {
        // PostgreSQL: INSERT ... ON CONFLICT DO NOTHING.
        // Returns 1 if inserted, 0 if event_id already exists.
        int inserted = processed.insertIfAbsent(event.id());
        if (inserted == 0) {
            return; // Duplicate delivery/request: do not reapply business logic.
        }

        accounts.applyPayment(event.accountId(), event.amount());
        // Both processed_events and account balance commit atomically.
    }
}
~~~

Example SQL for `insertIfAbsent` (implement accordingly in your repository):

~~~sql
INSERT INTO processed_events (event_id)
VALUES (:event_id)
ON CONFLICT (event_id) DO NOTHING;
~~~

If the transaction rolls back, both the marker and business write roll back so retries succeed. If commit succeeds yet the broker misses the ACK, redelivery hits the marker and exits cleanly. Send the broker ACK only after transaction commit confirms per consumer contract.

**Limitation:** this protects mutations inside **one database transaction**; it does not cover sending emails, external HTTP calls, or writing to a second database. For external side effects, use a **transactional outbox**, message keys, downstream idempotency keys, and reconciliation. Never mark `DONE` before calling an external API and assume retries are safe: crashing mid-flight could leave the external action unexecuted forever.

### 8.3. Long-Running Tasks: Claim, Lease, Checkpoint, and Fencing

Multi-million-row backfills or long jobs should not hold a giant lock for hours. Use a coordination table:

| Field | Role |
| --- | --- |
| Unique `job_key` | Identifies work by period/release/entity, independent of Pod name. |
| `state` | `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` per contract. |
| `owner_id` | Worker currently holding the active session. |
| `lease_expires_at` | Lease deadline; another worker may take over upon expiry. |
| `fencing_token` or `version` | Monotonically incremented per claim; blocks stale workers from writing after losing ownership. |
| `checkpoint` | Last safely processed record/partition/range for resumption. |

Workers claim rows via **conditional atomic updates** in the DB (e.g., `UPDATE ... WHERE state = 'PENDING' OR lease_expires_at < now()` with locking/version checks), obtain a fencing token, and renew leases periodically. Sensitive writes verify the latest token so that if Worker A pauses past lease expiry and Worker B takes over, A's late writes are rejected.

Leases alone **cannot stop two processes from overlapping** due to clock skew, network lag, and JVM pauses. Fencing or conditional writes at the destination store provide the hard safety boundary.

## 9. Leader Election and Distributed Locks for In-Deployment Schedulers

Some architectures keep schedulers inside the app due to deep service coupling. Options include:

- **Kubernetes Lease** (`coordination.k8s.io/v1`) with an appropriate leader-election library so only the elected leader triggers work.
- **Database locks** or advisory locks, subject to DB engine and connection/transaction lifetimes.
- **Centralized clustered schedulers** like Quartz with a persistent job store, if already adopted and proven operationally.

Relationship diagram:

~~~mermaid
flowchart LR
    A["API Pod A"] --> L["Lease / DB lock"]
    B["API Pod B"] --> L
    C["API Pod C"] --> L
    L -->|"Temporary active holder"| W["Job coordinator"]
    W --> K["Idempotency key + transaction / outbox"]
    K --> D["Database / external system"]
~~~

**Limitation warning:** leader election minimizes active contention yet never guarantees exactly-once side effects. An old leader can pause, lose its lease, and resume writing after a new leader takes over—creating duplicates unless backed by fencing and idempotency. Even acquiring a lock cleanly does not ensure a transaction ran once if the Pod dies mid-flight.

When using Kubernetes Leases, grant the ServiceAccount scoped permissions on Leases in that namespace only, and monitor renewals and leader liveness. Never grant `cluster-admin` just for leader election. Libraries vary in needing `create`, `get`, `update`, or `patch` on Leases; match RBAC to actual API calls (pre-creating the Lease object can avoid needing `create`).

**Rule of thumb:** if a task can run as a finite process, **CronJob/Job** usually simplifies operations. For continuous message processing, use a **worker Deployment** with consumer groups and idempotency. Keep multi-replica embedded schedulers only when strictly needed and paired with reliable coordination.

## 10. What Job Scheduling and Retries Mean for Java

If a Java process finishes business logic yet exits non-zero due to a log-flush failure, shutdown error, or Pod kill, Kubernetes marks the run failed and may spawn a retry Pod per `backoffLimit`. Build in:

1. **Clear exit codes:** exit `0` only after confirming transactions/side effects; exit non-zero on failure.
2. **Multi-layer timeouts:** JDBC/query timeouts, HTTP timeouts, batch limits, and Job `activeDeadlineSeconds` with cleanup margin.
3. **SIGTERM and graceful shutdown:** on node drain, deadline, or `Replace`, stop new intake and finish small steps or write checkpoints before grace expires.
4. **Separate transient vs. config errors:** retry `429`, deadlocks, and connection timeouts with backoff; fail loudly on bad schemas, missing privileges, or invalid migrations without spamming retries.
5. **Concurrency caps:** Job `parallelism` and CronJob policy control Pod count, while Java code must cap DB/API/storage concurrency internally.
6. **Idempotent retries:** every restarted Job or redelivered message checks idempotency keys and checkpoints before mutating state.
7. **Structured logging & metrics:** log to stdout/stderr with `job_key`, `release`, `attempt`, and `checkpoint`, never secrets or sensitive payloads.

In Java, `terminationGracePeriodSeconds` defines the Pod's cleanup window. Coordinate it with datasource/HTTP timeouts and `activeDeadlineSeconds`. Calling `Thread.sleep` inside a shutdown hook or `preStop` **never ensures a transaction committed**.

## 11. RBAC and Secrets for Migration and Batch Tasks

Migration tasks need **database schema/data privileges**, rarely **Kubernetes API privileges**. Use a dedicated ServiceAccount or `automountServiceAccountToken: false`; pull DB credentials via Secrets or an audited secret manager—never inside images, plaintext YAML, or CI logs.

Privilege boundaries:

| Actor | Permissions to Grant | Do NOT Grant by Default |
| --- | --- | --- |
| **CI/CD deployer** | `create/get/watch` Jobs and read status in target namespace; `apply` Deployment post-migration. | `cluster-admin`, unrelated Secret/CRD/RBAC edits. |
| **Migration Job** | DB login/DDL scoped to target schema, egress to DB/registry, needed Secret. | Kubernetes API tokens, cloud account admin, DB superuser. |
| **Web/API Pod** | Runtime DB read/write for app logic, app APIs. | High-privilege DDL, migration execution, system-wide batch startup. |
| **CronJob / worker** | Data writes and external APIs specific to that job. | Cluster admin rights or Secrets of unrelated workloads. |
| **Leader-election controller** | Scoped Lease operations if using Kubernetes API. | Cluster-wide mutation permissions. |

Reading Secrets with `kubectl get secrets -o yaml` or printing env vars in debug logs risks leaks; never diagnose that way. Use TLS for DB connections where supported, enforce egress NetworkPolicies, rotate credentials, and cap pools so multiple Jobs cannot overwhelm the database.

**Permission to create a Job YAML allows running arbitrary container code.** When granting pipelines `create jobs`, pair RBAC with admission policies restricting images, ServiceAccounts, namespaces, Pod security, and artifact provenance. RBAC alone never constrains container payloads.

## 12. Operating and Troubleshooting Jobs and CronJobs

Assume resources live in namespace `orders`.

~~~bash
# Inspect Jobs, Pods, and completion status
kubectl -n orders get jobs
kubectl -n orders get pods -l job-name=orders-migrate-r018
kubectl -n orders describe job orders-migrate-r018
kubectl -n orders logs job/orders-migrate-r018
kubectl -n orders get events --sort-by=.lastTimestamp

# Inspect CronJob schedules, policies, and spawned Jobs
kubectl -n orders get cronjobs
kubectl -n orders describe cronjob orders-daily-report
kubectl -n orders get jobs -l app=orders-daily-report

# Inspect live Job status and controller conditions
kubectl -n orders get job orders-migrate-r018 -o yaml
~~~

CronJob versions and manifests differ in labels applied to spawned Pods/Jobs; filtering by `-l app=orders-daily-report` returns results only if that label is set in the template. If no Jobs appear, check `kubectl describe cronjob` and actual Job `ownerReferences`/labels rather than assuming schedules failed merely because a label selector returned empty.

Symptom guide:

| Symptom | Common Causes | What to Verify |
| --- | --- | --- |
| Job `Pending` | Quota, requests exceed node capacity, taints, admission, PVC. | `describe pod`, scheduler events, quotas, capacity. |
| `ImagePullBackOff` | Bad/missing digest, registry auth, egress block. | Pod events, `imagePullSecret`, registry permissions. |
| `CrashLoopBackOff` in Job Pod | Container restarts in place with `restartPolicy: OnFailure` or config issue. | Exit codes, logs, Pod spec; `Never` creates separate failed Pods per retry. |
| `BackoffLimitExceeded` | Job failed more times than allowed retries. | Logs per Pod, SQL/permission/connection errors, backoff config. |
| `DeadlineExceeded` | Exceeded `activeDeadlineSeconds`. | Blocking queries/locks, migration runtime, termination behavior. |
| CronJob skips scheduled runs | `suspend`, `startingDeadlineSeconds`, controller lag, schedule/timeZone. | `describe cronjob`, `lastScheduleTime`, events, cluster version. |
| Multiple Jobs run same task | Overlapping CronJobs/triggers/manual runs, `Allow`, retries, missing business lock. | Job `ownerReferences`, schedules, `job_key`, DB unique constraints. |
| Job Complete yet wrong data | Process exited 0 before committing work, wrong business date/schema. | Checkpoints, row counts, reconciliation reports, DB transactions. |

Jobs and Pods get cleaned up by TTL and history limits; ship logs and metrics centrally for post-mortem access. For sensitive batches, **persist business state and checkpoints in durable storage**, never solely in Pod logs.

## 13. Practice Scenario: API Rollout and Daily Closing

**Scenario:** A Java Spring Boot service runs three replicas, HPA max 8, and `maxSurge: 1`. A migration adds column `invoice_status`; currently the app runs Flyway at startup and uses `@Scheduled` daily at 02:00 to close invoices. During a rollout, closed invoice counts jump abnormally, and logs reveal multiple Pods executing the same job.

**Tasks:**

1. **Identify all duplicate triggers:** per-Pod startup, rollout surge, any CronJobs/manual runs, queue retries, and pipeline/hook re-runs.
2. **Separate migrations:** package a dedicated migration artifact; disable auto-migration in API Pods, run a release-named Job, and verify Job completion and schema version before deploying.
3. **Design schema rollout:** follow expand-contract so old and new Pods coexist cleanly, test on a production-like clone, and prepare backups.
4. **Extract daily closing:** configure a CronJob with timezone and `Forbid`; disable `@Scheduled` across all API Pods—or if retained internally, prove leader election/locking plus fencing.
5. **Guard business writes:** enforce a `job_key` tied to business date, unique constraints or transactional idempotency, checkpoints for long tasks, and outbox/idempotency keys for emails/APIs.
6. **Test failure modes:** kill a batch worker after DB commit before ACK; force a Job retry; trigger two releases close together; verify zero double-writes in final data.
7. **Enforce rollout gates:** block deployment if the migration Job fails, scrub Secrets from logs, check DB latency/readiness, protect SLOs, and keep a schema-compatible rollback plan.

### 13.1. A Flawed Solution and the Right Fix

> "Just change the Deployment to `replicas: 1` and set `concurrencyPolicy: Forbid` on the CronJob so it runs once."

This fails because `replicas: 1` does not prevent Pod replacement or retries, and `Forbid` only governs Jobs created by **that single CronJob**. Manual runs or startup migrations can still double-execute, and crashing after DB commit before ACK still causes retries to repeat side effects.

**Right direction:** one dedicated migration release path; one deliberate batch trigger mechanism; every operation guarded by a **business key** and idempotent writes; explicit concurrency/retry controls; and verification of both data integrity and app health after every change.

### 13.2. Measurable Acceptance Criteria

| Verification | Expected Result |
| --- | --- |
| Scale API from 3 to 8 replicas | Zero automatic migrations or daily closings execute inside API Pods. |
| Run migration Job once and test retry | Schema reaches target version; no duplicate objects/data; clear status logs. |
| Two CronJobs/manual triggers target same business date | Dedupe/locking ensures business records are written only once. |
| Kill worker after DB commit before ACK | Retry occurs safely; idempotency blocks duplicate writes. |
| New Deployment fails Ready | Pipeline halts at validation gate; old version keeps serving per availability design. |
| Migration fails | Schema-dependent release is blocked from rollout; clear recovery path exists. |

## 14. Pre-Production Checklist for Migrations and Batch Workloads

- [ ] Classified every task as release migration, one-off backfill, periodic job, or continuous worker.
- [ ] Removed accidental cluster-wide migrations/batch runs from API Pod startups.
- [ ] Audited startup callbacks, `@Scheduled`, `initContainer`, Helm/GitOps hooks, and manual triggers for overlap.
- [ ] Configured appropriate Job/CronJob manifests with pinned digests and proper identities/namespaces.
- [ ] Verified migration history/locks, expand-contract compatibility, and restorable backups.
- [ ] Enforced idempotency keys, unique constraints, or checkpoints against retries and duplicate deliveries.
- [ ] Protected external side effects using outbox, idempotency keys, and reconciliation.
- [ ] Implemented claims/leases with expiry, fencing, and checkpoints for long tasks under bounded timeouts.
- [ ] Tested CronJob timezones, missed runs, `concurrencyPolicy`, history/TTL, and overlapping schedules.
- [ ] Scoped leader-election Lease RBAC and handled stale leaders safely.
- [ ] Restricted Job Secrets and DB/API rights to least privilege without `cluster-admin`.
- [ ] Configured pipelines to serialize competing releases, block deploys on migration failures, and verify schema versions.
- [ ] Shipped logs, events, metrics, Job conditions, and long-term **business state** telemetry.
- [ ] Prepared runbooks for Pending Jobs, stuck migration locks, DB overload, and safe retry/rollback.
- [ ] Tested Pod restarts, replica scaling, overlapping old/new rollouts, and post-commit crashes.

**Key takeaway:** Kubernetes enforces **desired Pod or Job counts**, yet cannot automatically make a Java operation execute **exactly once**. Separate migrations from per-replica startups, adopt Jobs/CronJobs or explicit coordination where appropriate, and protect data with **idempotency, transactions, ownership fencing, checkpoints, and recovery plans**. That keeps Java workloads safe as clusters scale, update, and self-heal.
