# Running Multiple Replicas: Evaluating Scheduler, Tasks, and Login Sessions

> **Chapter: Deployment.** In **DEVOPS_BACKSTAGE**, scaling replica counts helps the portal handle higher load and remain available when a pod restarts or fails. Multiple backend processes operate as a unified system only when they properly share state, databases, scheduler coordination, task storage, and authentication configuration. This lesson designs a multi-replica Backstage deployment, explains multi-node scheduler behavior, Scaffolder task recovery, login session consistency, and failover drills required before moving to production.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish horizontal scaling from splitting the backend into multiple services.
2. Design multiple Backstage replicas behind a load balancer.
3. Identify which state stays per-process and which state must be shared.
4. Configure replicas to share PostgreSQL and required storage services.
5. Estimate total connection pools when scaling replicas.
6. Choose `global` or `local` scope for the Scheduler Service.
7. Set cadence, timeouts, and idempotency for scheduled tasks.
8. Understand how Scaffolder workers share task queues and recover tasks.
9. Configure a workspace provider when tasks must survive restarts.
10. Keep Backstage JWT signing keys and auth configuration consistent across replicas.
11. Distinguish browser OAuth refresh cookies from CLI/MCP offline sessions.
12. Configure load balancers, readiness/liveness probes, and rolling updates.
13. Monitor backlogs, task durations, scheduler states, and database pools.
14. Rehearse pod failures, rolling deployments, and session refreshes across multiple replicas.

## 2. Multi-replica deployment model

Backstage is designed so the backend runs as a stateless application backed by an external PostgreSQL database. The most common horizontal scaling approach is running multiple identical replicas behind a load balancer. Backend plugins coordinate through the shared database to store state and distribute work.

```mermaid
flowchart TD
  USER["Developer browser / API client"] --> LB["Ingress / Load balancer"]
  LB --> P1["Backstage replica A"]
  LB --> P2["Backstage replica B"]
  LB --> P3["Backstage replica C"]
  P1 --> DB[("Shared PostgreSQL")]
  P2 --> DB
  P3 --> DB
  P1 --> CACHE[("Shared cache / search, when used")]
  P2 --> CACHE
  P3 --> CACHE
  P1 --> OBJ[("External workspace / artifact storage")]
  P2 --> OBJ
  P3 --> OBJ
  P1 --> SCM["SCM / CI / Cloud providers"]
  P2 --> SCM
  P3 --> SCM
```

Each replica runs the same image, plugin set, and runtime configuration. The load balancer distributes HTTP requests to ready replicas. The shared database coordinates state across instances; caches, search services, and object storage are shared when required by plugins or features.

For example, a Kubernetes Deployment with three replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/devops-backstage:1.0.0
          ports:
            - name: backend
              containerPort: 7007
```

Here, three replicas are three independent backend processes. One request may hit replica A, the next replica B. Therefore, never rely on in-memory variables inside one process to hold data needed by subsequent requests or other replicas.

## 3. Horizontal scaling or splitting the backend into multiple deployments?

There are two primary strategies:

| Strategy | Description | When to use |
|---|---|---|
| Horizontal scaling | Multiple identical replicas running the same backend plugins | First choice for most systems |
| Backend splitting | Multiple backend deployments, each running a subset of plugins | When workloads or isolation requirements differ sharply |

### 3.1 Horizontal scaling

For example, three replicas all run Catalog, Scaffolder, TechDocs, Auth, Search, and internal plugins. The load balancer sends requests to any replica. Plugins coordinate via the shared database.

Advantages:

- Simple deployment model.
- Scale replicas up or down with load.
- One failed pod does not take down the entire portal.
- No custom per-plugin routing required.

This is the option to try before splitting the backend into multiple services.

### 3.2 Backend splitting

When Catalog ingestion consumes heavy CPU and database I/O, Catalog and Scaffolder can be split into two backend deployments. This is an advanced architecture requiring separate backend packages, ingress routing by plugin ID, internal backend-to-backend routing, and a custom `DiscoveryService` to locate the right backend URLs. Each deployment's database, cache, credentials, and trust boundaries must be clearly defined.

Do not split the backend just to increase replicas. Split only when load metrics, security requirements, or ownership clearly justify the added routing and operational complexity.

This lesson assumes replicas reside in the same deployment/region sharing external resources. Backstage does not provide an out-of-the-box general multi-region replication model; multi-region active-active requires dedicated design and testing per plugin, database, and consistency requirement.

## 4. Classifying state before scaling

Inventory every piece of data used by a request, task, or scheduled job.

| State | Examples | Appropriate storage |
|---|---|---|
| Request-local | Temporary variables in an HTTP handler | Process RAM for the request duration |
| Rebuildable cache | Catalog lookup cache, provider query results | Shared cache if replicas must share it; rebuildable |
| Business data | Deployment operations, metadata, user settings | Durable database |
| Scheduler state | Task registration, schedules, worker state | Shared scheduler backend store |
| Scaffolder task state | Task parameters, events, outputs, status | Scaffolder database |
| Scaffolder workspace | Source files generated during template execution | Workspace provider if needed across restarts |
| Authentication keys | Backstage token signing key | Secret/key store provisioned uniformly to replicas |
| Provider session | OAuth refresh cookie or provider-dependent session state | Client cookies and provider-supported session mechanisms |
| Files/artifacts | Workspace snapshots, TechDocs artifacts | Shared object storage or storage provider |

### 4.1 Common mistakes when scaling

- Using in-memory SQLite in production: each process has its own database and data vanishes on restart.
- Storing task queues in an in-process array or `Map`.
- Running local timers in every replica to execute the same data-updating job.
- Storing session or refresh state in one pod's RAM and expecting subsequent requests to hit that same pod.
- Writing workspaces to ephemeral container filesystems while expecting tasks to resume after pod replacement.
- Generating random signing keys separately per replica.

Each replica may retain local temporary caches or state only if the data is rebuildable and logic does not require replicas to see identical values. Any state that must survive requests, restarts, or worker handoffs must live in durable storage accessible to relevant replicas.

## 5. Shared database and connection pools

The Backstage Database Service provides a Knex client per plugin. Each plugin receives its own logical database to avoid table conflicts and manage migrations independently. In production, PostgreSQL is Backstage's primary recommended and tested option.

Configuration example:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${DB_HOST}
      port: ${DB_PORT}
      user: ${DB_USER}
      password: ${DB_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

All replicas must receive the same connection details for the shared database service. Credentials should be injected from a secret manager or runtime secret store.

### 5.1 Estimating total connections

Each plugin calling `database.getClient()` gets its own Knex connection pool. Thus, potential total connections scale with both replica count and the number of database-backed plugins.

Simple estimation formula:

\[
C_{\max} \approx R \times \sum_{p=1}^{N} P_{p,\max} + C_{\text{other}}
\]

Where:

- \(R\): number of Backstage replicas.
- \(P_{p,\max}\): max pool size of plugin \(p\).
- \(C_{\text{other}}\): connections reserved for migrations, operators, monitoring, and other applications.

For example, with 3 replicas and 5 plugins each having a max pool of 5:

\[
3 \times 5 \times 5 = 75
\]

This is a theoretical ceiling if every pool is fully utilized. Check against PostgreSQL's connection limit, other workloads, and incident headroom.

You can reduce pools per plugin:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
    plugin:
      catalog:
        knexConfig:
          pool:
            max: 8
      scaffolder:
        knexConfig:
          pool:
            max: 4
```

Values are illustrative only. Measure query latency, pool saturation, and active connections before setting production limits.

### 5.2 Do not use in-memory databases for multiple replicas

If `backend.database` is omitted, Backstage may use simple in-memory SQLite for plugins. Data is lost on service restarts. Across multiple replicas, each process has a separate database, causing inconsistent tasks, Catalog state, or plugin data.

### 5.3 Migrations and rolling deployments

Database schemas are managed per plugin. The framework does not govern all migrations for custom plugins; plugins usually use Knex migrations or custom mechanisms.

When deploying a new version:

1. Review migrations across all plugins in the release.
2. Confirm whether the new schema is compatible with old code running during a rolling update.
3. For breaking changes, split migrations into expansion and removal of old columns/APIs.
4. Monitor migration logs and database locks.
5. Never allow incompatible application versions to write to the same schema for extended periods.

Ensure backups and tested restore procedures exist. Database snapshots are only useful if they can be restored within acceptable timeframes.

## 6. Scheduler across multiple replicas

The Scheduler Service is designed to distribute scheduled tasks across backend instances. Plugins register tasks via `coreServices.scheduler`. When multiple replicas run, the `scope` field controls execution coordination.

### 6.1 Using global scope for shared work

Example plugin registering a Catalog refresh:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        await scheduler.scheduleTask({
          id: 'deployment-status-refresh',
          frequency: { minutes: 5 },
          timeout: { minutes: 3 },
          scope: 'global',
          fn: async () => {
            logger.info('Refreshing deployment status');
            await refreshDeploymentStatus();
          },
        });
      },
    });
  },
});
```

Every replica registers the same task ID and schedule definition. With `global`, the Scheduler strives to ensure only one worker machine runs the task at a time per cadence. Scaling up workers does not multiply task frequency by replica count; execution distributes across nodes.

This fits Catalog ingestion or refreshes from a shared source, syncing deployment statuses into a shared database, cleaning shared data, and polling rate-limited providers.

### 6.2 When to use local scope?

`local` has no cross-host concurrency control. Every replica runs the task on its own cadence; the runtime only prevents overlapping runs on the same host.

| Scope | Behavior with 3 replicas | Use case |
|---|---|---|
| `global` | One replica runs at a time | Catalog sync, shared status refresh |
| `local` | All three replicas run the task | Warming local caches, checking per-process resources |

Never use `local` for tasks sending system-wide notifications, provisioning cloud resources, or updating a shared record unless idempotency or deduplication is explicitly implemented.

### 6.3 Timeout, cadence, and idempotency

- `frequency` sets the schedule interval.
- `timeout` sets the maximum duration of a single run before it is considered timed out and eligible to be claimed by another worker.
- `initialDelay` can give the backend time to stabilize after startup before picking up tasks.
- Task IDs must be stable and unique within a plugin.

If `timeout` is shorter than actual execution time, another worker may claim the task while the previous run is still executing. Choose timeouts with headroom and design tasks to be idempotent.

For instance, instead of inserting a new deployment record on every refresh, upsert by `entityRef` and `environment` or record an operation ID to identify the execution.

### 6.4 Observing the Scheduler

The Scheduler exposes an endpoint to inspect a plugin's task states:

```bash
curl https://backstage.example.com/api/catalog/.backstage/scheduler/v1/tasks
```

Notable fields:

| Field | Meaning |
|---|---|
| `taskId` | Unique task ID within the plugin |
| `scope` | `global` or `local` |
| `taskState.status` | `running` or `idle` |
| `taskState.startedAt` | Timestamp when the current run began |
| `taskState.timesOutAt` | Timestamp when the task will be considered timed out |
| `taskState.lastRunError` | Error from the most recent run |
| `taskState.startsAt` | Next scheduled run timestamp |
| `workerState.status` | `initial-wait`, `running`, or `idle` |

You can trigger a task immediately via `/api/{pluginId}/.backstage/scheduler/v1/tasks/{taskId}/trigger`. Replace placeholders with the real plugin ID and task ID; URL-encode the task ID if necessary. Protect these administrative endpoints with appropriate authentication and network policies.

## 7. Scaffolder tasks across multiple replicas

Scaffolder treats each template execution as a task with a unique ID. Task state, events, parameters, and outputs must be stored persistently so users can track progress and other workers can resume execution if a replica fails.

When scaling Scaffolder:

- Replicas must share the same Scaffolder database.
- Workers across replicas can concurrently pull from the task queue.
- Never keep task state solely in process RAM.
- Tune concurrent tasks based on CPU, memory, database capacity, and SCM/cloud provider rate limits.
- Monitor task queue age and task duration to detect insufficient worker capacity.

### 7.1 Enabling task recovery

Current configuration:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 60 }
```

When recovery is enabled:

- Tasks in `processing` with a stale heartbeat can be returned to `open`.
- Tasks resume from the incomplete step.
- Already completed steps are skipped.
- Step outputs are restored for subsequent steps.
- Secrets are retained until the task reaches a terminal `completed` or `failed` state.

Setting `staleTimeout` too low can misclassify long-running tasks as stale. Choose a value based on heartbeat behavior and actual worker durations, then test by killing pods or simulating database disconnects.

### 7.2 Actions must be idempotent

Task recovery does not guarantee an action executes strictly once. For example, an action might succeed in calling a Git provider, yet the process dies before step completion is persisted. Upon recovery, the action may run again.

For custom actions with side effects:

- Use idempotency keys derived from task ID and step ID.
- Check whether the resource already exists before creating it.
- Use upserts or operation IDs to avoid duplicates.
- Record checkpoints if the action performs long multi-step work.
- Distinguish safe retries from retries requiring manual confirmation.

Do not assume task recovery provides exactly-once execution against external systems.

### 7.3 Workspaces are not persisted automatically

Task recovery does not automatically save filesystem workspaces. If tasks depend on files generated by previous steps, configure a separate workspace provider.

Example using GCS:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 60 }
    workspaceProvider: gcpBucket
    gcsBucket:
      name: backstage-scaffolder-workspaces
```

Install and register the corresponding workspace provider module in the backend:

```ts
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-gcp'),
);
```

The database workspace provider has a 50 MB limit and Backstage docs do not recommend it for production. In production, use an external storage provider aligned with your cloud platform and workload identity.

If tasks do not need workspaces preserved across restarts, do not blindly enable serialization. If tasks do need files, test mid-workflow restarts to confirm files recover properly.

### 7.4 Worker capacity and backpressure

Increasing replicas usually raises total task throughput, yet also increases load on the PostgreSQL task store, SCM APIs and provider rate limits, CPU/memory from template generation, object storage during workspace uploads/downloads, and downstream deployment/cloud APIs called by actions.

Cap concurrency per pod and provider limits. If the Scaffolder task backlog grows, inspect task durations, worker errors, database connection pools, and rate limits before simply adding replicas.

## 8. Keeping login sessions consistent across replicas

Two parts must be distinguished:

1. Backstage user tokens issued after sign-in.
2. OAuth provider sessions/refresh tokens used to request fresh tokens from GitHub, Google, or other identity providers.

These parts have different lifecycles and storage mechanisms.

### 8.1 Backstage JWT signing keys

By default, the Backstage auth backend generates and manages token signing keys automatically. Default keys have short lifetimes and do not survive instance restarts.

If each replica generates its own keys, a token signed by replica A cannot be verified by replica B unless B holds the matching public key. When a pod restarts, newly generated keys can also invalidate prior tokens.

With multiple replicas, configure a stable key store and distribute the same key set to relevant instances:

```yaml
auth:
  keyStore:
    provider: static
    static:
      keys:
        - keyId: primary
          publicKeyFile: /var/run/backstage-auth/public.key
          privateKeyFile: /var/run/backstage-auth/private.key
          algorithm: ES256
```

- All replicas share the same public key set to verify tokens.
- Private keys are granted only to auth backend instances responsible for signing tokens.
- Mount keys from a secret manager or secret volume; never commit private keys to Git.
- Key IDs must be stable and unique.
- Use identical token issuer configuration across replicas in an auth deployment.

Backstage documentation requires private keys in PKCS#8 format and public keys in SPKI format. You can generate an ES256 pair with OpenSSL:

```bash
openssl ecparam -name prime256v1 -genkey -out private.ec.key
openssl pkcs8 -topk8 -inform PEM -outform PEM -nocrypt -in private.ec.key -out private.key
openssl ec -inform PEM -outform PEM -pubout -in private.key -out public.key
```

This illustrates key generation in a controlled environment. In production, generate and manage keys per your organization's secrets/key management procedures.

### 8.2 Rotating signing keys

When rotating keys, verifiers must know the new public key before tokens are signed with it.

A safe rotation sequence:

1. Distribute the new public key to all replicas/verifiers in the key list while keeping the old key as the active signing key.
2. Confirm all replicas have loaded the new key.
3. Move the new key to the top of the list to begin signing new tokens.
4. Keep the old public key in the list while old tokens remain valid.
5. Once old tokens expire and no consumers depend on the old key, remove it from the key set.

Never rotate keys by generating a distinct new pair per pod.

### 8.3 OAuth refresh cookies and auth provider configuration

In the default OAuth flow, the auth backend can store provider refresh tokens in HTTP-only cookies scoped per provider. The browser sends the cookie when calling the corresponding refresh endpoint.

Because the load balancer can route refresh requests to any replica, auth backend replicas must share the same:

- `auth.environment`.
- Provider ID and provider configuration.
- Client ID, client secret, and callback URL.
- Public origin/base URL configured for the provider.
- Backstage token signing key set.
- Session secrets required by the provider.

Some providers use `auth.session.secret` to sign or encrypt session cookies. If the active provider requires this setting, supply the exact same secret across all replicas participating in the flow.

Example:

```yaml
auth:
  environment: production
  session:
    secret: ${AUTH_SESSION_SECRET}
  providers:
    auth0:
      production:
        clientId: ${AUTH_AUTH0_CLIENT_ID}
        clientSecret: ${AUTH_AUTH0_CLIENT_SECRET}
        domain: ${AUTH_AUTH0_DOMAIN}
```

Not every provider uses Express session middleware or `auth.session.secret`. Read the specific provider's documentation to determine whether it needs a shared session store or callback affinity. A cookie-signing secret does not automatically turn an in-memory session store into shared storage.

### 8.4 Are sticky sessions required?

With a stateless backend, consistent JWT signing keys, and required state placed in shared services, load balancers can normally distribute requests across replicas without sticky sessions.

Session affinity should only be added if a specific component genuinely holds local state and its documentation/implementation requires it. Sticky sessions do not fix:

- Different signing keys per pod.
- Scaffolder task state kept in RAM.
- Schedulers not coordinating via a shared store.
- Workspaces existing only on one pod's filesystem.
- Inconsistent auth configuration.

If a custom auth provider uses server-side sessions, inspect its session store, cookie signing secret, and callback flow when consecutive requests hit different pods.

### 8.5 Offline sessions are a separate feature

Backstage offers offline access for clients such as the Backstage CLI and MCP clients. When a client requests `offline_access` and the feature is enabled, refresh tokens for an offline session are stored in the auth backend database.

This feature is disabled by default:

```yaml
auth:
  experimentalRefreshToken:
    enabled: true
    tokenLifetime: 30 days
    maxRotationLifetime: 1 year
    maxTokensPerUser: 20
```

When enabled, all auth backend replicas must share the same auth database to read and update session state. Revocation prevents clients from requesting new tokens; already-issued access tokens remain valid until expiration.

Do not confuse CLI/MCP offline sessions with browser OAuth provider refresh token cookies. They are two distinct mechanisms.

## 9. Load balancers, ingress, and health probes

The load balancer must distribute traffic only to ready pods. Keep starting or terminating pods out of the active request pool.

Backstage exposes two health endpoints:

- `/.backstage/health/v1/readiness`: backend is ready to serve traffic.
- `/.backstage/health/v1/liveness`: backend process is alive.

Example Kubernetes probes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: backstage
          image: registry.example.com/devops-backstage:1.0.0
          ports:
            - name: backend
              containerPort: 7007
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: backend
            periodSeconds: 10
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: backend
            periodSeconds: 20
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
            limits:
              cpu: "2"
              memory: 2Gi
```

CPU, memory, timeouts, and termination grace settings here are illustrative only. Measure actual consumption from Catalog processing, Scaffolder actions, and installed plugins before setting production limits.

An internal Service can distribute traffic across pods matching `app: backstage`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: backend
```

### 9.1 Rolling updates

During rolling updates:

- Readiness probes must report healthy only when the backend is genuinely ready.
- Old pods need enough time to finish in-flight requests or shut down cleanly.
- Long tasks need recovery or interruption handling.
- Database schemas must remain compatible with both old and new code throughout rollout.
- All pods must receive identical config and key material before traffic shifts to them.

Do not use liveness probes to restart pods merely because the database is briefly slow if that triggers a cluster-wide restart storm. Readiness and liveness serve distinct purposes.

### 9.2 Pod disruption budget

A `PodDisruptionBudget` can limit concurrent pod disruptions:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: backstage
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: backstage
```

PDBs protect against voluntary disruptions such as node drains. They do not replace database fault tolerance or availability-zone redundancy.

## 10. Configuration consistency across replicas

A deployment may span multiple pods, yet all must represent the same backend version and logical configuration.

| Component | Requirement |
|---|---|
| Container image | Same build/version within a rollout |
| Plugin set | Same plugin IDs and module registrations |
| Static config | Same provider URLs, feature flags, and backend settings |
| Database | Same PostgreSQL cluster/logical plugin databases |
| Scheduler | Same task IDs, frequency, timeout, and scope |
| Scaffolder | Same action registry, task recovery, and workspace provider |
| Auth | Same provider IDs, `auth.environment`, key sets, and required session secrets |
| External storage | Same bucket/container and matching access permissions |

Never incorporate pod hostnames or replica indexes into scheduler task IDs. If each pod registers a different task ID, the framework treats them as separate tasks.

If you need to run a subset of plugins in a different backend, adopt the backend splitting model and configure routing explicitly. Never let some replicas accidentally lack plugins or run different versions than sibling replicas.

## 11. Scaling and monitoring by workload

Adding replicas helps only when the bottleneck lies in backend processing capacity. Watch these signals:

| Signal | Likely meaning | Action |
|---|---|---|
| Rising API latency | Slow backend CPU, database, or provider | Inspect traces and query latency |
| Catalog processing backlog | Ingestion falling behind source updates | Check providers, scheduler, and database |
| Growing Scaffolder queue age | Insufficient workers or slow actions | Inspect task durations, worker errors, and provider rate limits |
| PostgreSQL connections near limit | Combined pools across replicas too large | Lower pool sizes or increase DB capacity |
| Scheduled tasks frequently timing out | Timeout too short or blocked task | Check runtime, timeout, and providers |
| Continuous pod restarts | Startup failure, memory limit, or overly sensitive liveness | Read logs, events, and probe results |
| Login lost after restart | Unstable signing keys or provider session config | Inspect key store and auth provider settings |

Backstage provides metrics such as:

- `catalog.processed.entities.count`.
- `catalog.processing.duration`.
- `scaffolder.task.count`.
- `scaffolder.task.duration`.

Exact metric names can vary by plugin and version. Monitor metrics alongside structured logs, traces, and PostgreSQL connection/pool metrics.

## 12. Testing consistency across replicas

Simply sending repeated requests through a load balancer is insufficient. Actively prove that state is shared and failover works.

### 12.1 Testing database and Catalog

1. Register or update an entity via replica A.
2. Read that entity via replica B.
3. Restart replica A.
4. Re-read the entity via replica C.
5. Verify identical results and no duplicate records.

### 12.2 Testing the scheduler

1. Run three replicas.
2. Register a `global` scheduled task.
3. Observe logs with replica ID or instance ID.
4. Wait across multiple cycles and verify one execution per cadence.
5. Switch the task to `local` in a separate test.
6. Verify every replica executes the `local` task.
7. Kill the replica running the `global` task and observe another worker take over after the appropriate timeout/recovery.

### 12.3 Testing Scaffolder recovery

1. Run a template with at least three steps.
2. Have the first step create an external resource using an idempotency key.
3. Stop the pod processing the task after the first step completes.
4. Wait for the configured stale heartbeat timeout.
5. Observe the task recover on a remaining replica.
6. Verify the completed step does not cause duplicate side effects.
7. If the workflow needs files, verify the workspace recovers from the workspace provider.
8. Inspect task logs, outputs, and final status.

### 12.4 Testing login sessions

1. Sign in through the auth provider.
2. Send a request so a token is issued via replica A.
3. Send the next request to replica B.
4. Refresh the token via replica C.
5. Restart one auth replica.
6. Refresh again and verify the user is not unexpectedly signed out.
7. Verify tokens are validated by backend plugins.
8. Test key rotation with both old and new tokens.

If a custom auth provider uses server-side sessions, test callbacks and refreshes when two consecutive requests hit different pods.

## 13. Rollout process for a new version

A controlled rollout sequence:

1. Build an immutable container image and tag the version.
2. Validate app config, plugin registrations, and secret references.
3. Prepare database migrations compatible with the rollout.
4. Distribute required auth key sets and session secrets to replicas.
5. Deploy a canary replica or small batch.
6. Verify readiness, database connectivity, scheduler registration, and Scaffolder queue.
7. Test sign-in, refresh, and API requests.
8. Expand rollout to remaining replicas.
9. Monitor error rates, latency, task failures, and database connections.
10. Retain image rollback capability; roll back code only if the new schema remains compatible.

For signing key changes, follow the dedicated key rotation workflow. For plugin schema changes, never roll back new code to old code if migrations already dropped data or columns needed by the old code.

## 14. Troubleshooting multi-replica deployments

| Symptom | Possible cause | Resolution |
|---|---|---|
| Token valid on pod A but rejected on pod B | Inconsistent signing keys | Use a shared key store and verify public key sets |
| Users signed out on restart | Auto-generated keys rotated or provider session state lost | Configure static key store and inspect session provider |
| Intermittent OAuth callback failures | Provider session/config differs across pods or unshared custom session store | Standardize config; check provider-specific session requirements |
| Scaffolder task stuck in `processing` | Worker died, stale timeout, or DB unavailable | Enable task recovery and monitor heartbeats |
| Retried task creates duplicate resources | Non-idempotent action | Add idempotency keys/checkpoints |
| Resumed task missing files | Workspace not persisted | Install and configure a workspace provider |
| Scheduled job runs multiple times | Configured as `local` or distinct task IDs registered | Use `global` and a stable task ID |
| Scheduled job never runs | Task timing out, worker failing, or task unregistered | Inspect scheduler endpoint and logs |
| Database connections exhausted | Total pools exceed PostgreSQL limit | Size pools for replica and plugin counts |
| New pod receives no traffic | Readiness not healthy | Check startup, database, and health endpoints |
| Rolling update breaks tasks | Pod shut down mid-task or task lacks recovery | Graceful shutdown, idempotency, and recovery |
| Each replica sees a different Catalog | Database not shared or differing plugin config | Verify DB endpoint, schema, and image |
| One pod processes too many tasks | Unbalanced concurrency or workload | Tune capacity, replicas, and provider limits |

## 15. Hands-on exercise: running DEVOPS_BACKSTAGE with three replicas

### Scenario

An internal portal includes Catalog, Scaffolder, TechDocs, Auth, and a deployment plugin. The goal is to run three replicas on Kubernetes, tolerate a pod restart, run only one global Catalog refresh per cycle, recover Scaffolder tasks, and preserve login sessions when requests hit different replicas.

### Part A — Prepare shared state

1. Provision production PostgreSQL outside the Backstage Deployment.
2. Configure all replicas to use the same database host and credentials.
3. Calculate the connection budget across replicas and plugin pools.
4. Create a shared bucket for Scaffolder workspaces if templates need files across restarts.
5. Prepare secret manager entries for database, auth provider, and signing keys.

### Part B — Configure the scheduler

1. Register Catalog refresh using `coreServices.scheduler`.
2. Use a stable task ID.
3. Set `scope: 'global'`.
4. Choose `frequency` and `timeout` from observed execution times.
5. Inspect the scheduler tasks endpoint.
6. Confirm no duplicate runs occur while three replicas operate concurrently.

### Part C — Configure Scaffolder

1. Enable `scaffolder.taskRecovery.enabled`.
2. Set `staleTimeout`.
3. Install an external workspace provider if templates require files after restarts.
4. Design idempotent actions.
5. Cap concurrency per CPU, database, and SCM rate limits.
6. Kill one pod while a task is running and verify the task continues.

### Part D — Configure authentication

1. Generate a signing key pair per key management procedures.
2. Configure a static `auth.keyStore` across auth replicas.
3. Supply identical provider configuration to every replica.
4. If the provider requires `auth.session.secret`, supply the same secret.
5. Test callbacks and refreshes across different pods.
6. Test key rotation with active tokens.

### Part E — Configure Kubernetes

1. Create a Deployment with `replicas: 3`.
2. Create a Service routing traffic to ready pods.
3. Add readiness and liveness probes.
4. Configure rolling updates.
5. Add resource requests/limits.
6. Add a PDB to support node maintenance.
7. Inspect logs, metrics, and database pools after rollout.

### Part F — Rehearse failover

1. Sign in and save test state.
2. Send requests across multiple replicas.
3. Terminate one pod.
4. Verify the load balancer stops sending new requests to that pod.
5. Verify Catalog and task states remain readable.
6. Verify scheduled tasks continue executing.
7. Verify any active Scaffolder task recovers.
8. Verify login sessions still refresh.
9. Restore the pod and confirm it rejoins the pool after passing readiness.

### Completion criteria

- Three replicas run identical images and configurations.
- All replicas share PostgreSQL.
- Database connection pools stay within limits.
- Global scheduler tasks run only one invocation at a time.
- Local tasks are explicitly understood to run on every replica.
- Scaffolder task recovery works after pod restarts.
- Workspaces persist if workflows depend on files.
- Custom actions are safe under retries.
- Auth JWT signing keys are consistent across replicas.
- Provider session configuration is consistent.
- Load balancer sends traffic only to ready pods.
- Rolling updates and pod failures do not lose persisted data.
- Dashboards and alerts cover Catalog, Scaffolder, Scheduler, database, and auth.

### Self-check questions

1. Why does multi-replica Backstage require a shared database?
2. Why is in-memory SQLite unsuitable for multi-replica production?
3. What is the difference between Scheduler `global` and `local` scopes?
4. Why must task IDs be identical across replicas?
5. What problems can an overly short scheduler timeout cause?
6. Which states does Scaffolder task recovery restore?
7. Why must custom actions be idempotent?
8. Why is the workspace provider configured separately?
9. Why does each replica need the same Backstage JWT signing key set?
10. How do browser OAuth refresh cookies differ from CLI/MCP offline sessions?
11. When must `auth.session.secret` be identical across pods?
12. Why cannot sticky sessions fix inconsistent signing keys?
13. How does a readiness probe differ from a liveness probe?
14. How do you estimate total PostgreSQL connections when scaling replicas?
15. When should Catalog and Scaffolder be split into separate backend deployments?

## 16. References

- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/)
- [Backstage — Scaling Backstage Deployments](https://backstage.io/docs/deployment/scaling/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage — Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authentication in Backstage and token issuers](https://backstage.io/docs/auth/)
- [Backstage — Auth0 provider and session configuration](https://backstage.io/docs/auth/auth0/provider/)
- [Backstage — OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/)
- [Backstage — Offline Access](https://backstage.io/docs/auth/offline-access/)
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)

> **Version note:** Scheduler APIs, Scaffolder task recovery/workspace providers, auth key stores, and health endpoints may change across releases. Cross-check package versions and active provider configurations. Kubernetes examples here serve as design baselines and do not replace load testing, database failover tests, provider session store verification, and recovery drills. This lesson focuses on multi-replica operational design; a dedicated Content QA pass has not yet been performed.
