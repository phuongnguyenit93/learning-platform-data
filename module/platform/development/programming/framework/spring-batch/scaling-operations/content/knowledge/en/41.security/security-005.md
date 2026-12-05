# Secret Rotation Without Stopping Jobs in Spring Batch

## 1. The Problem: A Batch Job Can Outlive a Password

**Secret rotation** is the process of replacing old credentials with new ones, distributing the new version to applications, verifying operation, and revoking the old version. Common secrets in Spring Batch include `JobRepository` database passwords, business database passwords, broker credentials for remote chunking/partitioning, API keys, TLS certificates, and object storage access tokens.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch can process large workloads via **multi-threaded steps**, **parallel steps**, **partitioning**, or multiple distributed workers. A job can run for 4–8 hours, while secrets rotate every few hours or must be replaced immediately upon suspected exposure. If an old credential expires mid-write or mid-`StepExecution` update, the job may fail, lose the ability to persist checkpoints, retry endlessly, or get stuck in `STARTED`.

For example: a reconciliation job runs for 6 hours, split into 12 partitions, committing every 500 transactions. After hour three, the DB rotates its password. Existing connections may stay usable or be dropped depending on the database engine, proxy, and security policy; new connections opened from the pool with the old password will fail login once the old password is disabled. If the code only reads secrets at application startup, failures may surface later when the pool needs a new connection, even though the job progressed earlier.

The goal of **"Secret Rotation Without Stopping Jobs"** is to keep active executions running smoothly across routine credential changes, while always having a controlled stop/recovery mechanism when an emergency secret revocation is mandatory. Both availability and data integrity must be protected:

- Do not lose accepted job execution requests; state in `JobRepository` remains queryable.
- Do not allow the old password to be revoked while workers still need it to open connections.
- Do not let two workers simultaneously process the same partition merely because of a disconnect and retry.
- Do not write duplicate data when transactions or external system replies are interrupted.
- Never store secrets in `JobParameters`, `ExecutionContext`, logs, or metrics.

**Important limitation:** no Spring Batch or Kubernetes configuration automatically guarantees zero downtime if the provider only permits a single valid credential and immediately revokes the old one. In that scenario, you must choose an equivalent approach: supporting two credentials in parallel, refreshing tokens at runtime, using an identity/credential broker with lease renewal, or accepting a stop at a checkpoint followed by restart. Rotation after a secret leak may also prioritize immediate revocation over continuity.

## 2. Secrets Have Multiple Distinct Lifecycles

Do not conflate these three concepts:

| Concept | Examples | Impact During Rotation |
| --- | --- | --- |
| **Secret material** | Password, bearer token, private key | Value must be re-supplied and destroyed/revoked after transition |
| **Authentication/connection session** | JDBC connection, broker connection, HTTP client session | May use credentials only at session open or re-authenticate periodically; never assume identical behavior across providers |
| **Business task** | `JobExecution`, chunk transaction, partition ownership | Must complete, checkpoint, or retry idempotently independently of credential changes |

For example, a JDBC pool has 20 active connections. Changing the password in Secret Manager **does not** automatically inform the pool of the new version. If the pool still holds the old credential, new connections will fail as soon as the backend rejects the old password. A few surviving old connections do not prove the entire job is safe across a rotation.

Minimum inventory before designing:

| Component | Secret Used | Where Current Version Lives | Reload Point |
| --- | --- | --- | --- |
| Spring Batch `JobRepository` | Metadata DB credentials | `DataSource` / connection pool | Opening connections for execution updates, checkpoints, metadata |
| JDBC `ItemReader` / `ItemWriter` | Source/target DB credentials | Pool, `StepScope` bean, or custom client | Usually at transaction/chunk boundaries or when borrowing a new connection |
| Remote chunking/partitioning | Broker username/password, TLS cert | Producer, consumer, listener container | When clients reconnect or are safely reinitialized |
| HTTP/object storage | Token or access key | HTTP client/SDK, token provider | Before new requests; may need retry if token expires |
| Kubernetes workload | Secret from environment, mounted file, CSI | Environment variables or files inside pod | Depends on distribution mechanism and application reload capability |

Prefer **workload identity** or short-lived tokens with an official refresh mechanism if the provider supports them. Whichever option you choose, measure credential lifetime, behavior of already-open sessions, and revocation grace periods.

## 3. Recommended Architecture: Versioned Rotation with an Overlap Window

A safe routine rotation keeps two credentials valid simultaneously during the transition window:

```mermaid
flowchart LR
    A["Secret Manager<br/>versions A and B"] --> B["Rotation Controller<br/>publish / verify / revoke"]
    B --> C["Credential Provider<br/>fetch version"]
    C --> D["Stable DataSource facade<br/>active pool generation"]
    D --> E["Pool A<br/>retiring"]
    D --> F["Pool B<br/>serving new connections"]
    E --> G["Database"]
    F --> G
    D --> H["Spring Batch<br/>JobRepository / Step"]
    B --> I["Metrics + audit"]
```

Operationally meaningful states:

```text
A ACTIVE
    |
    | create B while A remains valid
    v
B CANDIDATE  -> verify login + actual permissions + health
    |
    | route new connections to B
    v
B ACTIVE / A DRAINING
    |
    | no remaining connections/consumers on A, rollback window elapsed
    v
A REVOKED / B ACTIVE
```

Never jump straight from "update value in vault" to "revoke old credential." To keep the **change reversible**, the controller marks B active only after B passes verification; A stays usable for rollback during the observation phase. Revoke A after all applications and workers confirm cutover, including workers on temporarily disconnected nodes.

If both username and password must change, two principals `batch_login_a`/`batch_login_b` sharing the same least-privilege permission set make creating an overlap window straightforward. If the DB only permits updating the password of a single account, **do not assume** A and B can coexist: verify DB/proxy auth features and design an alternative before promising zero-disruption rotation.

## 4. Rotation Strategies and Selection Criteria

| Strategy | How It Works | Best Suited For | Risks to Control |
| --- | --- | --- | --- |
| **Two users / two valid credentials** | Issue B, switch pools/clients to B, wait for A to drain, then revoke A | JDBC, brokers, or providers supporting multiple identities | Managing equivalent permissions and overlap window |
| **Self-refreshing credential provider** | SDK fetches fresh tokens before expiry and applies them to new requests/connections | Cloud IAM, OAuth, cloud database proxies | TTL, clock skew, caching, and refresh resilience on network errors |
| **Two pool/client generations** | Create pool B, verify, route new borrows to B, keep A for in-flight transactions | JobRepository, JDBC readers/writers | Never close A while transactions still hold connections; temporary connection spike |
| **Runtime client configuration reload** | Supported client recreates authentication context and reconnects | Brokers, HTTP clients | In-flight messages, ACK/replies, re-subscription, and ordering |
| **Wait for old job to finish then switch image/secret** | Pin secret version for running executions; new jobs use B | Standalone Kubernetes Jobs, runtimes lacking reload support | Lifetime of A must exceed old job runtime + restart time; may miss strict revocation deadlines |
| **Controlled checkpoint and restart** | Stop at a safe point, update credentials, then restart same `JobInstance` | Providers lacking overlap or runtimes unable to hot-swap | Introduces downtime window; must test idempotency and `ExecutionContext` |

Choose the strategy based on **the capabilities of the authentication system and the job lifecycle**, not solely on the secret management library. Rotation without stopping the job may mean *zero job restarts* with generational pool switching; in other cases it means *no lost logical job* even if an execution pauses and restarts.

## 5. How Are Kubernetes Secrets Updated?

Kubernetes has two common ways to inject Secrets into containers:

1. **Environment variables** (`env`, `envFrom`): resolved at container startup; when the Secret object changes, environment variables inside running processes **do not update automatically**. A `rollout restart` spawns new pods but can interrupt long-running jobs inside a Deployment.
2. **Projected Secret volume**: file contents are updated by kubelet **after a propagation delay**, depending on sync/caching. The application must re-read or watch file versions; Spring/Hikari do not automatically reload new passwords just because a file changed. Mounting a key via `subPath` does not receive projected volume Secret updates.

Example Secret volume mount for a worker **that already includes reload code**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: batch-worker
  template:
    metadata:
      labels:
        app: batch-worker
    spec:
      containers:
        - name: worker
          image: example.invalid/batch-worker:1.4.0
          volumeMounts:
            - name: db-credential
              mountPath: /var/run/credentials/batch
              readOnly: true
      volumes:
        - name: db-credential
          secret:
            secretName: batch-db-active
            defaultMode: 0400
```

This example only illustrates **how to mount**; `batch-db-active` must be created and distributed through an appropriate secrets workflow. When the secret file changes, the application must still validate the new config, create client/pool B, and drain client/pool A. Never embed passwords directly in manifests or images; never print secret values when logging version changes. Base64-encoded Secret values in manifests **are not encryption**; combine least-privilege RBAC, cluster encryption at rest, and auditing.

With the Secrets Store CSI Driver or external secret sync systems, distinguish between **when the secret changes in the backend**, **when the file/Secret object updates**, and **when the process actually uses the new credential**. These systems have their own sync intervals and rollout behaviors; never assume a file update means the JDBC or Kafka driver has reloaded.

## 6. Database Rotation: Protecting Both `JobRepository` and Business Data

In Spring Batch, `JobRepository` persists `JobExecution`, `StepExecution`, and `ExecutionContext` to support restarts. If the repository's DB credential is revoked while a job continues writing business data, a chunk may commit business data yet fail to update its checkpoint as expected, depending on transaction boundaries. On restart, part of the work might therefore be re-read.

**Safe pool-switching flow:**

1. Fetch B from the secret provider over an authenticated channel; retain `version` and expiration metadata, never logging the password.
2. Create a **new pool B** with permissions matching A.
3. Open test connections with B and verify required read/write permissions on metadata/target schemas, not just `SELECT 1`.
4. Route **new connection borrows** to pool B through a stable `DataSource` facade used by Spring beans.
5. Allow transactions already started on pool A to commit/rollback and return their connections; never close pool A while connections remain borrowed.
6. Once no tasks use A and B is stable, close A and then revoke credential A per policy.

Algorithm sketch (pseudocode, **not** a production copy-paste class):

```java
void rotate(CredentialVersion next) {
    // CredentialVersion holds version/secret fetched from a secure provider.
    PoolGeneration candidate = createPool(next);

    try {
        verifyConnectivity(candidate);
        verifyBatchMetadataPermissions(candidate);
        verifyBusinessPermissionsIfApplicable(candidate);
    } catch (Exception failure) {
        candidate.closeWhenIdle();
        alertRotationFailed(next.version());
        return; // keep pool A active; A has not been revoked
    }

    PoolGeneration old = activePool.getAndSet(candidate);
    old.stopAcceptingNewBorrows(); // must synchronize with the router
    retireAfterAllLeasesReturn(old); // never close in-use connections
    reportActiveVersion(candidate.version());
}
```

In real code, `activePool` must be wrapped by a stable `DataSource` and a **lease/ref-count or draining** mechanism. Selecting a generation, marking `retiring`, and borrowing a connection must be synchronized so no thread acquires a closing pool. Caller `Connection.close()` must return the connection and release the lease; close the pool only when lease count reaches 0 and no new borrows can happen. Also handle connection timeouts, exceptions, and rollbacks. A standalone `getAndSet` **is not enough** to prevent all race conditions.

Example snippet configuring a JDBC pool per credential version:

```java
HikariDataSource buildPool(CredentialVersion credential) {
    HikariConfig config = new HikariConfig();
    config.setJdbcUrl("jdbc:postgresql://batch-db:5432/batch");
    config.setUsername(credential.username());
    config.setPassword(credential.password());
    config.setPoolName("batch-meta-" + credential.version());
    config.setMaximumPoolSize(12);
    config.setMinimumIdle(1);
    config.setConnectionTimeout(5_000);
    config.setMaxLifetime(30 * 60_000L);
    return new HikariDataSource(config);
}
```

This snippet illustrates *initializing* a Hikari pool; `CredentialVersion` and the rotation controller are application abstractions not built into Spring Batch. Pool B is verified before publishing; timeouts and pool sizes are starting points to measure against workload. Never assume updating `spring.datasource.password` or triggering a configuration refresh makes Hikari switch existing connections to new credentials.

If `JobRepository` and readers/writers use **two separate DataSources**, rotate **both** on independent schedules and permissions. Even when sharing a DB, never switch pools in a way that breaks active transactions. Spring Batch holds connections via `TransactionManager`; the stable facade must remain compatible with Spring's connection-bound transaction management. For distributed transactions, also inspect commit boundaries between metadata and business systems.

### Chunk Boundaries, Checkpoints, and Idempotency

Rotation works best at **connection borrow / chunk boundaries**. A chunk already in progress should keep a consistent transaction session until commit or rollback; the next chunk can borrow connections from pool B. Never force credential swaps inside an open transaction.

A scenario to test: the writer writes successfully to an external API, then the repository loses its connection before saving the checkpoint. On restart, the item may be read again. Unique business keys, UPSERTs, idempotency keys, or transactional outboxes protect outcomes; **rotation does not replace Spring Batch's restart-safe principles**.

Never write passwords/tokens into `ExecutionContext` or `JobParameters` to "assist restarts": metadata can be persisted long-term, queried operationally, or exported to logs. Store non-sensitive references such as `sourceObjectId` or `credentialProfileId`, and retrieve the active credential when the execution reconnects.

## 7. Remote Partitioning and Remote Chunking When Secrets Change

Distributed scaling complicates rotation because **the manager and each worker** have independent lifecycles, connection pools, and secret caches. Verifying that one replica adopted B is insufficient.

### Remote Partitioning

- Manager and workers may use different broker and database credentials; build a matrix showing who uses which secret.
- Each partition is tied to a `StepExecution`, claim/lease, and output data. A worker losing its connection due to an expired credential can lead the manager to think the partition died even while the worker is still processing.
- Reassign a partition only after **fencing** the old owner or confirming the old worker can no longer write. Lease timeout alone can be insufficient if a worker is network-partitioned yet still connected to the DB.
- When restarting a partition, source data must be stable, checkpoints readable with the new credential, and writers idempotent.

### Remote Chunking

- Producers/consumers need a flow to change authentication context or establish new connections **without losing unacknowledged messages**.
- Use durable queues and unique message IDs; acknowledge only according to safe processing contracts with retry/replay mechanisms.
- Distinguish **message sent**, **worker committed**, and **manager received reply**. Broker reconnects during rotation can cause delayed replies or duplicate messages; deduplication is required.
- Test version B against existing in-flight message types; secret rotation must not silently alter serializers or partition identifiers simultaneously.

### Multi-Threaded Steps and Parallel Steps

An executor can have dozens of chunks borrowing connections concurrently. Thus, drain time for pool A depends on **the slowest still-open chunk**, not just pool `maxLifetime`. `maxLifetime` does not forcibly terminate borrowed connections; do not treat it as a timer guaranteeing all A transactions have finished.

Creating pool B also temporarily raises total DB connection counts. For example: 8 workers, each with pool A max 12 connections and pool B max 12 connections; the theoretical peak during overlap is **192 connections** if both pools reach max simultaneously. Calculate DB/proxy limits, shrink pool sizes during transition or stagger across worker groups, and monitor actual pool usage.

## 8. Short-Lived Tokens and Dynamic Credentials

With TTL-bound tokens or leases, periodic Secret object updates alone are insufficient. A 7-hour job using 1-hour tokens requires **proactive refresh**.

A credential provider should exhibit these properties:

- Track `expiresAt`, `version`, and refresh state; schedule pre-expiry refreshes with safety margin for clock skew, retries, and slow networks.
- Implement **single-flight refresh**: multiple threads needing a fresh token concurrently must not stampede the provider simultaneously.
- Never hand out expired credentials for new connections; handle transient failures when the secret provider is unavailable.
- Retry authentication errors only by proper classification; never infinitely retry `401`, `403`, or `SQLInvalidAuthorizationSpecException`, which may indicate permission changes or misconfiguration.
- Distinguish **renewing an existing lease** from **issuing a new secret**; provider APIs and limits can differ.

Illustrative hypothetical timeline:

```text
10:00  Token A valid, expires 11:00
10:35  Credential provider requests B
10:36  B verified, client uses B for new requests
10:40  In-flight transactions/requests on A finish
10:45  Confirmed no sessions still require A
11:00  A expires per provider; job continues using B
```

This timeline succeeds only if the target system genuinely accepts B before A expires and no thread holds A past expiration. Tokens can be revoked unexpectedly, APIs can return permission errors, or providers can drop off the network; use circuit breakers and retry policies that avoid request storms.

**Workload identity** eliminates static passwords in pods but does not eliminate rotation concerns: STS/OIDC tokens still have TTLs, SDKs/clients still must refresh, and connection sessions still have lifecycles. Test with low-TTL tokens in staging to expose hard caches inside workers.

## 9. Designing the Overlap Window and Revocation Timing

Let:

- `T_publish`: time for secret B to appear at the provider and reach pods.
- `T_apply`: time for apps to verify B and switch all required clients.
- `T_drain`: time for transactions, chunks, messages, and connections using A to finish.
- `T_observe`: monitoring time to confirm no A owners remain and rollback readiness holds.
- `T_margin`: buffer for network latency, clock skew, and transient errors.

Fundamental design condition:

\[
T_{\text{overlap}} > T_{\text{publish}} + T_{\text{apply}}
               + T_{\text{drain}} + T_{\text{observe}} + T_{\text{margin}}
\]

This is an **engineering budget to measure**, not a platform guarantee. `T_drain` must reflect p99/p999 chunk and request durations, including slow workers, stalled transactions, and backpressure. If `T_drain` cannot be bounded, rotation must enforce **blocking new A connections**, fencing, explicit timeouts/rollbacks, or stopping executions at checkpoints prior to revocation.

For example, if propagation takes up to 2 minutes, verification/cutover 1 minute, draining 7 minutes, observation 3 minutes, and margin 5 minutes, a 10-minute window is inadequate; the budget must be **greater than 18 minutes**. Measure test results from the slowest worker, not just the launcher.

Do not treat Kubernetes `terminationGracePeriodSeconds` as `T_overlap`: a pod may run far longer than its grace period, and the grace period applies only while terminating.

## 10. Step-by-Step Rotation Workflow Without Stopping Jobs

Suppose a reconciliation job handles 20 million transactions on Kubernetes with 1 manager and 6 workers. The DB supports two login accounts A/B with identical least-privilege business permissions; Secret Manager issues versions and audits accesses. Each worker maintains its own connection pool.

### Phase A — Preparation

1. Inventory every client using credential A: `JobRepository`, readers, writers, manager, workers, broker, and operational tools.
2. Verify B's permissions, A's expiration time, and rollback capability. Keep schemas/`ExecutionContext`/message protocols stable; secret rotation is not the time to change job structure.
3. Identify worker groups to transition, pool limits, and maximum chunk durations. Set up metrics for `activeCredentialVersion`, in-flight A connections, auth failures, and stale executions.
4. Provision **B in parallel**; never revoke A without evidence every consumer can use B.

### Phase B — Observed Cutover

5. Update the secret provider, track delivery of B to every replica; verify each application **actually activated B**, not merely read a new file version.
6. Use a canary worker/launcher or small group to open new connections with B; verify metadata writes and transactions on the target DB.
7. Route new connection borrows to B. Monitor chunks still running on A; never terminate workers just to force a reload.
8. Stagger remaining worker groups to avoid connection pool spikes. For brokers, reconnect controllably and watch ACK/reply/queue lag.

### Phase C — Verification and Revocation

9. Confirm all replicas use B; pool A has zero borrowed connections; chunk/partition counts and outputs still match. Treat unreachable workers as incomplete, never assuming they switched.
10. Keep A through the policy-defined observation/rollback window; once evidence confirms zero dependencies remain, revoke A and monitor post-revocation authentication failures.
11. Record audit metadata including `rotationId`, secret reference/version (never the secret value), workload list, apply/drain/revoke timestamps, outcome status, and approving person/system.

**If B fails before A is revoked:** keep A active or route new borrows back to A, closing B once in-flight work drains; fix permissions/config and retry. **If A was already revoked:** do not attempt to roll back to A; resolve the issue with B or provision a fresh credential C. **If A is discovered compromised:** follow incident response—immediate revocation plus checkpoint/restart may be required to cut credential abuse time.

## 11. Failure Scenarios and Recovery

| Incident | Symptom | Resolution |
| --- | --- | --- |
| Secret backend updated but worker reads env var | Job runs until pool opens a new connection, then fails login | Switch to runtime/provider reload, or pin valid job-scoped credentials lasting long enough |
| Mounted file changed, JDBC pool still uses old password | Authentication failure logged when opening connections | Inspect pool/client reload mechanism and actual active version; don't just check the file |
| Candidate B can log in but lacks metadata write access | `JobRepository` fails while `SELECT 1` succeeds | Test real permissions before activation; enforce uniform grants |
| A revoked too early | Slow workers fail to open connections; `STARTED` execution may hang | Pause revocation, keep adequate overlap; if already revoked, recover via checkpoints and fencing |
| Worker dies mid-chunk during broker re-auth | Unacked messages, duplicate replies, or manager disconnect | Durable messages, deduplication, StepExecution reconciliation, and safe retry |
| Pool A closed while transactions still active | Abrupt I/O errors and rollbacks | Lease/ref-counting, drain, and close only when borrowed count hits zero |
| Secret Manager temporarily unavailable | Token refresh fails prior to expiry | Retry with backoff/jitter, cache valid current version per policy, alert before expiry |
| Rollout spikes load across both pool A and B | DB runs out of connections, rising timeouts | Cap total connections and stagger/canary the transition |
| Metadata stuck `STARTED` after crash | Cannot restart directly while job appears running | Verify old owner is dead/fenced, reconcile data, and perform audited stale-execution recovery |

When Spring Batch restarts after an interruption, use the **same identifying `JobParameters`** for the same logical job if framework and design permit. Generating a new `run.id` just to bypass `STARTED` errors can reprocess data from scratch. Especially in remote partitioning, verify no old owner remains before reassigning partition ownership.

`JobOperator.stop(...)` is a cooperative stop request, not a guarantee of immediate process termination. In an expired-secret incident, updating credentials alone may not let a failed job self-heal; affected executions must be evaluated, transitioned per supported runbooks, and restarted under control. Never manually edit metadata tables to force all `STARTED` rows to `FAILED`.

## 12. Metrics, Alerting, and Testing

### Observability Without Secret Leakage

Metrics/audits should record service names, **credential versions classified as non-sensitive metadata**, rotation phase, and connection counts; avoid logging usernames if usernames are also considered sensitive in your environment.

| Signal | Purpose |
| --- | --- |
| `secret_rotation_phase` and `last_successful_rotation` | Know whether rotation is pending, transitioning, completed, or failed |
| `credential_seconds_until_expiry` | Alert when remaining lifetime drops below refresh + drain budget |
| `credential_version_applied` by workload | Spot workers that have not applied the new version |
| `pool_borrowed_connections` by generation | Confirm whether the old pool has drained |
| `db_auth_failures_total`, `broker_auth_failures_total` | Detect invalid credentials or premature revocation |
| `batch_job_execution` by `BatchStatus`, chunk retry/rollback | Detect jobs moving to `FAILED`/`STOPPING` or rollback spikes after rotation |
| `partition_owner_count`, queue lag, duplicate-reply | Catch anomalies as remote workers reconnect |

Keep secrets, access tokens, JWTs, `Authorization` headers, JDBC URLs with embedded passwords, or full `CredentialVersion.toString()` outputs out of logs and traces. Restrict dashboard/audit access and bound label cardinality—never use per-request `requestId` as an unbounded metric label.

### Fault Injection in Staging

| Test | How to Simulate | Pass Criteria |
| --- | --- | --- |
| Mid-chunk rotation | Run a slow writer and publish B | In-flight chunk commits/rolls back cleanly; new chunk uses B, no missing/duplicate outputs |
| Candidate B wrong permissions | Grant B lacking Batch schema update rights | Validation catches failure before activation; A remains operational |
| Worker holds A long | Intentionally stall one transaction | Pool A stays open/unrevoked until policy handles it safely |
| Slow secret propagation | Block secret update on one replica | Controller does not report completion and does not revoke A prematurely |
| Broker disconnect | Drop broker while worker sends ACK/reply | Chunk/partition reconciled; no lost messages or duplicate side effects |
| Secret provider down | Cut network to provider before refresh | Retries and alerts fire before expiry; job does not silently hang |
| Kill pod during rotation | `SIGKILL` worker bypassing graceful shutdown | Request/partition recovers from checkpoint; at most one owner writes |
| Resource peak | Switch pools concurrently under full load | Within DB connection budget; timeouts and throughput stay within bounds |
| Revoke A after confirmation | Actively disable A | All new connections use B; zero auth failure spikes |

To validate **"without stopping the job,"** monitor continuously via `JobExecution` and output data: no healthy execution is forced to stop solely due to rotation, no gaps/duplicates appear in outputs, and `FAILED`/`STOPPING` durations do not spike abnormally. `readiness=UP` or an updated Secret file is only a secondary signal.

## 13. Pre-Rotation Operational Checklist

- [ ] Cataloged all secrets for `JobRepository`, sources/targets, brokers, object storage, and distributed workers.
- [ ] Provider supports A/B overlap, runtime token refresh, or an accepted checkpoint/restart strategy.
- [ ] New secret tested against **real permissions** and required transactions before becoming active.
- [ ] Update path verified for each connection pool/client; exact behavior of env vars, mounted files, CSI, and secret caches understood.
- [ ] `DataSource` facade and `TransactionManager` tested for generational cutover without closing borrowed connections.
- [ ] Overlap window calculated from propagation, apply, slowest chunk/transaction, observation, and error margin.
- [ ] Combined connection count across both pools stays within DB limits; canary/staggered rollout ready if needed.
- [ ] Remote workers implement ACKs, retries, idempotency, leases/fencing, and late-reply reconciliation.
- [ ] Secrets absent from `JobParameters`, `ExecutionContext`, Git, static manifests, logs, traces, and metrics.
- [ ] Alerts configured for approaching expiry, workers lagging on version B, auth failures, and stalled `JobExecution`s.
- [ ] Tested rollback **before** revocation, recovery **after** revocation, and emergency revocation procedures.
- [ ] Revoke A only once every critical consumer has transitioned and evidence confirms no dependencies remain.

## 14. Conclusion

Rotating secrets while **Spring Batch Jobs keep running** requires separating **credential lifecycles** from **transaction, chunk, step, and job lifecycles**. The core pattern is provisioning the new credential with a sufficient overlap window, verifying real access permissions, routing new borrows to the new client/pool, draining old tasks, and only then revoking the old secret. For multi-threaded and distributed workloads, enforce this across **every worker**, controlling ownership, ACK/retry handling, and restartable data sources.

Secret rotation succeeds only when it both **closes the window on the old secret** and **preserves the job's data invariants**. Verify both through fault injection, Spring Batch metadata, and business counts; a successful update inside Secret Manager alone is never proof that the job remained intact.
