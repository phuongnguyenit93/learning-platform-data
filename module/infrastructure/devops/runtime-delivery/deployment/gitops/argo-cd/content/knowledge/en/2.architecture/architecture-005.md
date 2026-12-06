# The Role of Redis and Cached Data in the System

Redis helps Argo CD avoid repeating expensive tasks such as rendering manifests and re-transmitting precomputed application data. It is an important part of the processing path, but it is neither the place where desired state is defined nor the sole store for application resources.

In the **Architecture** chapter of the `DEVOPS_ARGO_CD` module, this lesson distinguishes Redis from Git, Kubernetes, and other cache layers. You will learn why cache is rebuildable yet Redis incidents still require resolution, when refresh helps, and what evidence to collect before tuning cache configuration.

## 1. Source-of-Truth Data and Derived Data

Argo CD documentation describes durable system data as being stored as Kubernetes objects; Redis is used as a disposable cache that can be dropped and rebuilt. This is an architectural principle—it does not mean Redis has no impact on latency or that every request succeeds when Redis loses connectivity. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/)

Separate four questions:

| Question | Where to Check First |
|---|---|
| Which configuration does the team intend to deploy? | Git/chart sources and `Application` configuration |
| How are `Application`, `AppProject`, and Argo CD settings currently declared? | Kubernetes objects in the Argo CD management cluster |
| How do workload resources exist and operate? | Kubernetes API of the target cluster |
| Which results have been computed and can be reused? | Cache layers, including Redis |

For example, an `Application` `catalog-dev` points to commit A. `repo-server` renders manifests from A and stores the result in cache. The rendered manifests are derived data: they can be recomputed given source A, the right inputs, and required rendering tools. Losing that cache entry does not mean commit A or the running `Deployment` was deleted.

Similarly, taking a Redis snapshot does not replace backing up Kubernetes objects, credentials/configuration needed for recovery, deployment sources, and application data.

## 2. Why Does Argo CD Need Redis?

A single manifest render may have to read a repository, resolve a revision, download charts/dependencies, run Helm/Kustomize or a plugin, and process a large set of resources. If every UI view and reconciliation pass repeated all those steps, growing application counts would cause substantial duplicate work.

Caching allows reusing results while corresponding inputs remain valid. A simplified model:

```text
Data request
    |
    v
Matching cache entry exists?
    | Yes                        | No
    v                            v
Read existing result         Read source / recompute
                                 |
                                 v
                           Write result to cache
                                 |
                                 v
                            Return data
```

This is a general principle and does not describe every error-handling branch or internal optimization. A cache miss is a normal event for a cache; a Redis connection failure is a different category of error.

An illustrative estimate to understand cost: if 100 independent requests each had to re-render and each took 3 seconds of work, total rendering work would be 300 seconds. Reusing results reduces that recomputation. These numbers are purely illustrative, not benchmarks or response-time guarantees for Argo CD.

## 3. Which Data Groups Can Pass Through Redis?

### 3.1. Source- and Manifest-Related Results

`repo-server` caches manifest rendering results, application information within sources, and revision metadata. Source code also shows support for caching manifest generation error results to avoid continuously repeating failing work. Key names and structural details are internal and should be read per version during deep investigations. [Argo CD repo-server cache](https://raw.githubusercontent.com/argoproj/argo-cd/master/reposerver/cache/cache.go)

For example:

| Input / Scenario | Reusable Result |
|---|---|
| Specific chart, revision, and values | Rendered YAML set |
| A revision whose metadata was queried | Revision info |
| A render pass encountering a recorded error | Error result per active cache/retry mechanism |

Therefore, seeing the same render error reappear does not prove the process just re-ran the full rendering command. Check logs, revisions, and refresh behavior for the version in use.

### 3.2. Application Data Computed by the Controller

The `app-state` cache layer in Argo CD's source code stores and retrieves managed resources, resource trees, and cluster info. This data supports exchanging and reading observed application results; it does not turn Redis into a replacement for the Kubernetes API. [Argo CD app-state cache](https://raw.githubusercontent.com/argoproj/argo-cd/master/util/cache/appstate/cache.go)

For example, the UI needs to build the `Application → Deployment → ReplicaSet → Pod` tree. Reusing the computed resource tree reduces work on each read, yet that tree still reflects an observation process with lag. When in doubt, cross-check against source and cluster state at the relevant timestamp.

### 3.3. Do Not Use Redis Structures as a Stable Administrative Interface

Internal keys may change across versions, be sharded, compressed, or tied to multiple inputs. Do not build operational procedures around directly editing cache values to alter deployment configuration.

To change desired state, edit managed sources or configuration. To inspect or request reconciliation, use the supported API/CLI. Redis is not the place to manually edit image tags, mark `Synced`, or change `Application` permissions.

## 4. Redis Is Not the Entire Caching System

A common misconception is calling all temporary Argo CD data "the Redis cache." In reality, there are distinct layers:

| Layer | Typical Storage Location | Work Reduced |
|---|---|---|
| Git clone / working copy | `repo-server` disk | Re-downloading and preparing the repo from scratch |
| Manifest render results and shared app data | Redis, along with related internal cache layers | Re-rendering/recomputing/re-transmitting results |
| Live cluster cache | Application controller memory, updated via Kubernetes watch | Re-querying entire cluster state on every reconcile pass |
| State on user screen | Observed UI/API data | Rendering display at a point in time |

`repo-server` keeps local clones; the application controller uses watches to maintain the cluster cache. Therefore, refreshing manifests does not mean deleting Git clones or rebuilding the entire live cache. [Argo CD Scaling Up](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#scaling-up)

Match symptoms to the right data layer:

- `repo-server` runs out of disk space due to large repos: inspect disk and clones, not just Redis RAM.
- Controller runs out of memory due to resource scale: inspect the live cluster cache and controller load.
- Resource tree reads slowly alongside Redis errors: investigate the relevant cache read/write path.
- UI has not updated after a commit: also check revision, refresh/reconcile, and source connectivity before blaming Redis.

## 5. Cache Keys, Expiration, and Data Freshness

### 5.1. Cache Must Bind to Meaningful Inputs

A render result does not depend solely on the repository name. Two `Application`s at the same commit with different values can generate different manifests. When analyzing cache behavior, always identify the resolved revision, path/chart, parameters, and rendering context.

Learning model:

```text
Manifest result = Render(source, revision, path/chart, config inputs)
```

This is not Argo CD's internal key formula. It explains why "two applications share the same repo" is insufficient to conclude they must share the same cached result.

### 5.2. TTL and Eviction Are Two Different Mechanisms

**TTL** is the remaining time before a key expires. In Redis, the `TTL` command returns the remaining lifetime, or special values when the key does not exist or has no expiration. [Redis TTL](https://redis.io/docs/latest/commands/ttl/)

**Eviction** removes keys according to policy when memory limits are exceeded. Depending on policy, Redis may evict keys or reject writes when memory cannot be freed appropriately. Redis memory limits must also be designed alongside container resource limits. [Redis Key Eviction](https://redis.io/docs/latest/develop/reference/eviction/)

A cache entry can disappear before its TTL due to eviction or application-driven invalidation. Conversely, a key still existing does not prove the data reflects the latest state a user desires; inputs and observation progress must also be checked.

### 5.3. Cache Expiration Differs from Reconcile Interval

Flags such as `--repo-cache-expiration` and `--revision-cache-expiration` govern different data groups. They do not mean the same thing as how often the application controller checks or reconciles sources. The `repo-server` command documentation clearly details these cache groups. [argocd-repo-server Command](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-repo-server/)

Lowering TTL too far forces the system to render, read Git, and recompute more frequently. Setting it too long in a workflow with unpinned external inputs makes target data harder to predict. A more durable approach is managing revisions/dependencies explicitly, then tuning cache based on measurements.

For example, a remote base or chart whose content changes without bumping its reference or version makes cache reuse difficult to interpret. Before changing TTL, identify which actual sources can mutate without `Application` configuration showing a new revision.

## 6. How Do Refresh, Hard Refresh, and Sync Relate to Cache?

| Action | Purpose to Remember | Do Not Infer |
|---|---|---|
| Refresh `Application` | Updates observed/reconciled data | Every cache across the system is wiped |
| Hard refresh `Application` | Refreshes both application data and target manifest cache | `Deployment`/`PVC`/`Pod` will be recreated |
| Sync | Applies changes to bring resources to target | Must flush Redis or bypass all caches |

The CLI supports:

```bash
argocd app get catalog-dev --refresh
argocd app get catalog-dev --hard-refresh
```

`--hard-refresh` includes refreshing the target manifests cache. It is a data-refresh mechanism, not a forced deployment mode. [argocd app get Command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

However, in an auto-sync environment, a new diff after refresh may trigger the controller to start a sync per policy. Therefore, to observe while controlling deployment timing in a lab, configure appropriate policies beforehand.

Hard refresh can be helpful after fixing an external cause while still seeing cached render output, or when verifying rebuilt output. If the root cause remains DNS, repo permissions, broken templates, or wrong dependencies, refreshing cache will not fix that root cause.

## 7. Distinguishing Cache Misses from Redis Unavailability

These two scenarios are often conflated:

| Scenario | What Happens in Principle | Direction to Handle |
|---|---|---|
| Redis works, but a key is gone | Cache miss; the system can fetch/recompute from source per processing flow | Observe recomputation cost; do not treat every miss as an infrastructure outage |
| Clients cannot connect/read/write to Redis | Dependency error; affected processing paths may slow down or fail | Check endpoints, network, auth/TLS, and Redis health |

Cache rebuildability does not guarantee every feature still operates normally when the Redis service is unreachable. Exact behavior depends on the component, request type, and version; read actual errors rather than relying on the slogan "cache is disposable."

### Consequences to Separate

- **Deployed workloads:** `Pod`s/`Service`s remain managed by Kubernetes; Argo CD's Redis is not the application's business database.
- **Argo CD control plane:** viewing data, reconciling, rendering, or syncing may be impacted in steps that use Redis.
- **After cache recovery:** bursts of recomputation can raise load on `repo-server`, Git/chart registries, and the controller initially.

For example, Redis just recovered, while the source repository lost connectivity. Missing cached entries cannot be successfully rebuilt solely because Redis is healthy. Both the source and corresponding computation dependencies must be restored.

## 8. Standalone Redis, HA, and Availability Goals

An Argo CD installation can use standalone Redis or a high-availability Redis setup depending on the environment. HA aims to reduce cache-access disruption when one component fails; it does not substitute for Git correctness, Kubernetes permissions, or rendering capability.

Redis Sentinel provides monitoring, failure detection, and failover orchestration for non-Cluster Redis; clients must use matching discovery/connection mechanisms. Sentinel and Redis Cluster are distinct mechanisms. [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)

When taking over a system, answer:

1. Is Redis managed by Argo CD manifests/charts or an external service?
2. Do clients point directly to a `Service`/proxy or use Sentinel?
3. Are auth, CA/TLS, and compression settings consistent across all clients?
4. How are Redis and its replicas distributed across nodes/failure domains?
5. During failover, do clients recover connections properly, and has disruption duration been measured?

Merely increasing replicas on a Redis `Deployment` does not constitute complete failover. Topology, replication, discovery, and client configuration must align. Installation values must be read from the system's active charts/manifests and version.

## 9. Investigating Redis Through an Evidence Chain

### 9.1. Start from the User-Visible Error

Record the `Application`, timestamp, failing API/CLI call, and full message after redacting sensitive info. Determine whether the issue affects a single application, one repo, one cluster, or multiple flows simultaneously.

For example, if a single chart reports a YAML parse error while other applications behave normally, that is weak evidence for a system-wide Redis outage.

### 9.2. Inspect Underlying Resources

If the installation namespace is `argocd`:

```bash
kubectl -n argocd get pods,services
kubectl -n argocd get endpointslices
kubectl -n argocd get events --sort-by=.metadata.creationTimestamp
```

Identify the exact Redis `Pod`/`Service` names used by your installation; check Ready status, restarts, `OOMKilled`, scheduling, and endpoints. Then inspect `describe` and logs for the relevant `Pod`s. Do not assume every environment has a `Pod` named `argocd-redis`.

### 9.3. Inspect from Affected Clients

Read logs from `argocd-server`, `argocd-repo-server`, or `argocd-application-controller` as applicable. Use timestamps and messages to distinguish:

| Symptom | Hypothesis to Verify |
|---|---|
| DNS fails to resolve endpoint | Service name, namespace, DNS, and client configuration |
| Timeout/refused | Service/endpoints, network, listener, or load |
| Auth mismatch | Whether clients use matching credentials and authentication mode |
| TLS/certificate error | Whether client/server TLS mode, CA, and hostname match |
| Write/memory errors | Memory policy, Redis and container limits, eviction/data pressure |
| Errors after failover | Endpoint/discovery and client connection recovery |

Testing from a random `Pod` may not represent the network path from the actual client. When using diagnostic tools permitted by your organization, test from the same network scope and identity being verified.

### 9.4. Read Metrics Together

Argo CD metrics such as `argocd_redis_request_duration` and `argocd_redis_request_total` help track latency and errors by client and command. Combine them with reconcile durations and `repo-server` metrics to see where impact spreads. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

On Redis itself, also monitor memory, connections, CPU, eviction, and replication/failover status depending on topology. Do not rule out Redis as a bottleneck based solely on low Redis CPU or one successful connection check.

### 9.5. Recover by Root Cause

Fix the exact endpoint, network policy, credentials/TLS, or resources first. Once connectivity stabilizes, watch caches rebuild, rendering load, and `Application`s returning to fresh observed status. If errors persist, retrace the chain from source → render → cache → controller/API.

Do not flush all keys as a first troubleshooting attempt. Mass cache loss can trigger heavy recomputation spikes and destroy evidence. If a cache operation is needed per runbook, know the scope, affected data, and recovery conditions before executing it.

## 10. Rebuildable Cache Can Still Hold Sensitive Data

"Disposable" refers to rebuildability, not whether data is safe to expose publicly. Argo CD caches rendered manifests in Redis; if a plugin injects `Secret`s during rendering, decrypted contents can enter the cache. The Secret Management docs explicitly describe risks of direct Redis/`repo-server` access in this case. [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/)

Design implications:

- Restrict who can connect directly to Redis and `repo-server`.
- Verify auth/TLS per topology; do not assume UI HTTPS means Redis is similarly protected.
- Do not export keys/values or dump cache into tickets, shared logs, or Git repos for convenience.
- Compression reduces size; compression is not security encryption.
- When designing `Secret` delivery, know whether `Secret`s are created in the target cluster or injected into manifests prior to caching.

`repo-server` documentation provides options for Redis endpoint, TLS, CA, and compression; configure them consistently across cache-using components and verify against the live installation. [Argo CD repo-server Options](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-repo-server/)

## 11. Practice: Observing Cache Without Flushing Redis

Use lab `Application` `catalog-dev` with a stable source and no `Secret`s in the observed contents. Set manual sync and ensure no concurrent changes occur so you can focus on read behavior.

### Step 1 — Record Inputs and State

```bash
argocd app get catalog-dev -o yaml
argocd app get catalog-dev --show-operation
```

Record source/revision, path, Helm/Kustomize inputs, sync status, and health. Do not share configuration sections containing sensitive access data.

### Step 2 — Standard Refresh

```bash
argocd app get catalog-dev --refresh
```

Inspect `repo-server` and controller logs/metrics around that timestamp. Determine whether a new render occurred or a cached result was reused if current logs/metrics provide evidence. Short command duration alone is not enough to prove a cache hit.

### Step 3 — Hard Refresh an Application

```bash
argocd app get catalog-dev --hard-refresh
```

Inspect target manifests and rendering details. With stable sources/inputs, configuration output should be equivalent after rebuilding. Do not expect hard refresh to recreate `Pod`s or delete resources.

### Step 4 — Analyze Results

| Observation | Interpretation to Verify |
|---|---|
| Hard refresh is slower | Was extra computation/source reading performed, or was there other network latency? |
| Both runs have similar durations | Are small app size, cache state, and system load sufficient to explain it? |
| Manifests changed despite unchanged Git revision | Are external dependencies, parameters, plugins, or build inputs stable? |
| Both fail with Redis connection error | This is a dependency outage, not just a cache miss |

The exercise requires explaining results using logs, revisions, and output data. You do not need to stop Redis or delete keys to demonstrate the value of caching.

## 12. Backup, Recovery, and Understanding Checkpoints

Redis snapshots may serve certain operational goals, but an Argo CD recovery strategy must protect management data and required deployment sources. Argo CD provides export/import mechanisms for recovery data; scope selection, versioning, and credential protection must be defined in runbooks. [Argo CD Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/)

Separate workload business data and PVC backups: Argo CD's cache does not replace those mechanisms.

You should be able to answer for yourself:

- How does losing a cache entry differ from Redis being unreachable?
- Why can application `Pod`s continue running when Argo CD's Redis fails?
- How do Git disk caches, manifest caches, and controller live caches differ?
- How does manifest TTL differ from the reconcile interval and refresh operations?
- Why can hard refresh increase rendering work without being a redeploy command?
- Why must rebuildable cached data still be protected like sensitive data?

Redis reduces repetitive work and shares derived data in Argo CD. During investigations, clearly identify the data type, cache layer, client, and source dependency; then choose refresh, recovery, or tuning actions with evidence.
