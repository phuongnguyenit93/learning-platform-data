# Handling Slow-Starting Applications or Cache Warm-Up

## Why Design Health Checks for the Startup Phase?

A container may already be created while the application inside is still not ready to serve. The application might need to load configuration, connect to a database, build indexes, load models, decrypt data, or warm up caches. If a Service sends requests to a Pod as soon as the container starts, users can experience errors or very high latency. If a liveness probe treats a long startup as a failure, kubelet may restart the container repeatedly and prevent the application from ever finishing startup.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, health checks are signals Kubernetes uses to coordinate workload lifecycles. Operators must distinguish when an application has started, when it can accept traffic, and when it is operating normally. These three states are related but distinct:

- **Startup:** the application has completed required initialization steps.
- **Readiness:** the application can currently accept and handle new requests.
- **Liveness:** the process is alive and has not entered a state requiring restart.

For slow-starting applications or those needing cache warmup, proper design gives the application enough time to start, keeps the Pod out of Service endpoints until it can serve, and avoids restarts merely because a dependency or cache is not ready yet.

## 1. Distinguishing a Running Container from a Ready Application

Kubernetes can create a Pod, launch containers, and display Running status while the application is still performing initialization work. Running status only indicates the container is running; it does not prove the application can process requests.

For example, an API may have startup steps:

1. Process is created and reads arguments.
2. Application loads configuration, certificates, and schemas.
3. Connects to database or message broker.
4. Loads reference datasets into memory.
5. Builds caches, indexes, or search structures.
6. Opens normal request-handling mode.

Some steps may run in parallel. Completion time can vary with data size, node load, network latency, and dependency state. Therefore, a fixed initialDelaySeconds value does not always reflect actual startup time.

Pods can be in the following states:

| Observed state | Meaning |
|---|---|
| Pending | Pod has not yet been scheduled to a node or finished required preparation |
| ContainerCreating | Kubelet is preparing containers, networking, or volumes |
| Running, Ready=false | Container is running, but the Pod is not yet considered ready |
| Running, Ready=true | Pod is considered ready per probes and readiness gates |
| CrashLoopBackOff | Container exits repeatedly and kubelet is increasing wait time before the next restart |

Slow-starting applications often need to separate the process boot phase from the cache warmup phase. If the process cannot operate until warmup completes, warmup is part of startup. If the process is already running and can serve some functions while caches load in the background, warmup can be represented via readiness.

## 2. Startup Probe, Readiness Probe, and Liveness Probe

Kubernetes provides three probe types with distinct goals:

| Probe | Question | On failure |
|---|---|---|
| **startupProbe** | Has the application finished its startup phase? | When consecutive failures reach failureThreshold, kubelet restarts the container |
| **readinessProbe** | Can the container accept new traffic? | Container/Pod is marked unready; no restart solely for readiness failure |
| **livenessProbe** | Is the container still operating properly or does it need a restart? | Kubelet restarts the container when consecutive failures exceed threshold |

When a Pod declares startupProbe, kubelet does not run liveness and readiness probes for that container until the startup probe succeeds. This mechanism protects slow-starting applications from being mistakenly judged as hung by liveness probes.

Readiness and liveness continue running independently after the startup probe succeeds. Readiness can fail temporarily while caches are warming, while liveness succeeds because the process is still operating normally.

### Choosing probes based on actual state

- Use a startup probe to protect initialization phases with long or unpredictable durations.
- Use a readiness probe to keep the Pod out of traffic flows while caches, configuration, or required components are not yet ready.
- Use a liveness probe to detect deadlocked processes or processes without self-recovery capability.

Do not use a liveness probe to check every external dependency. If a database is briefly slow and liveness fails, kubelet can restart replicas en masse; extra connections and warmups can overload the database further. A temporarily failing dependency should generally affect readiness or the ability to handle a specific feature, without necessarily restarting the process.

## 3. Designing a startupProbe for Long Startup Times

A startup probe lets you specify a sufficiently wide startup time budget. Example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 30
~~~

With a 10-second period and 30 consecutive failures, the application has roughly 5 minutes for the startup endpoint to return success, excluding minor effects from first-probe timing and per-check timeouts. This is an approximate budget; measure on real workloads and inspect kubelet events.

Commonly used fields:

| Field | Meaning | Considerations |
|---|---|---|
| initialDelaySeconds | Wait before the first probe | Use when needed to avoid probing too early; do not set overly long if startup probe already has a large budget |
| periodSeconds | Interval between probes | Short periods detect faster but generate more health check requests |
| timeoutSeconds | Maximum time for one probe | Must exceed normal response time of the health endpoint |
| failureThreshold | Consecutive failures before concluding failure | Determines tolerance during the startup phase |
| successThreshold | Consecutive successes for the probe to turn successful | For startup and liveness, must be 1 |

If the startup probe budget is too short, the container can restart before finishing data loading. If the budget is too long, a genuinely hung application can occupy resources for a long time before restarting. Base it on startup time distributions under realistic load, including busy nodes or slow dependencies.

Avoid stacking a very long initialDelaySeconds on top of a very large failureThreshold * periodSeconds without calculating total wait time. When already using a startup probe, you can usually keep initial delay small or zero and control the budget via period and failure threshold.

## 4. Readiness While the Application Is Warming Caches

Cache warmup can happen in several ways:

- Loading all required data before serving requests.
- Loading a critical subset of data first, with the rest loaded in the background.
- Loading on demand when the first request accesses each key.
- Pulling data from a shared cache or external system.

Readiness should reflect serving capability according to application goals. If the cache is required to meet SLAs, the Pod should only become Ready when critical data is present. If the cache only optimizes performance, the application can become Ready sooner and accept a controlled period of cache misses.

For example, a search application might mark itself Ready once it has loaded a minimum index for popular queries. Secondary data can load gradually after starting to receive traffic. This shortens the time to bring a Pod into service, though it requires bounding latency and cache miss rates during warmup.

### Avoiding two extremes

**Marking Ready too early:** The Service can send traffic to a Pod missing critical data. Initial requests can trigger massive cache misses, database query bursts, or incomplete results.

**Waiting for the entire cache before Ready:** If the cache is huge and some data is rarely used, startup time can drag out unnecessarily. Rollouts or scale-outs slow down, while old replicas carry traffic longer.

Define the readiness threshold based on the mandatory portion of data needed to fulfill the application contract. You can use the count of loaded partitions, percentage of critical keys, version sync state, or an application-managed warmup flag.

## 5. Designing Health Endpoints

Applications should provide endpoints with distinct semantics rather than using a single endpoint for startup, readiness, and liveness.

| Illustrative endpoint | Succeeds when | Should not check |
|---|---|---|
| /health/startup | Core initialization steps are done; process can enter operational phase | Every optional dependency or minor caches |
| /health/ready | Instance can accept requests per business criteria; critical cache is warm enough | Only checking whether the process exists or port is open |
| /health/live | Main event loop/worker is progressing; process is not deadlocked | Databases, external APIs, or cache warmups that can recover independently |

Health endpoints should be lightweight, have stable response times, and create negligible load. Avoid running heavy database queries, scanning the entire cache, or calling multiple external APIs on every probe.

If the readiness endpoint depends on an external service, weigh the consequences when that service is disrupted. If all replicas turn NotReady together, the Service may have no backends left. Only include a dependency in readiness when the application genuinely cannot process core functionality without it.

Health endpoints should not return sensitive data like connection strings, tokens, stack traces, or detailed internal state. Kubelet only needs to know whether the probe succeeded or failed; detailed diagnostics belong in controlled logs/metrics.

## 6. Deployment Example for an Application Requiring Cache Warmup

Suppose a catalog application needs about 2–4 minutes to load configuration and build its initial cache. After bootstrap, the application continues warming popular keys in the background. It only becomes ready for traffic once the critical cache reaches threshold.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 900
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: example/catalog:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1536Mi
~~~

Meaning of the configuration:

1. The startup probe gives the application about 5 minutes to complete bootstrap. During this time, readiness and liveness are not executed.
2. After startup succeeds, readiness checks whether the critical cache is warm enough. Two consecutive successes prevent becoming Ready from a single transient check.
3. Liveness only checks whether the process is still running; an insufficiently warm cache does not restart the process.
4. minReadySeconds: 10 requires the Pod to stay Ready for that duration before being counted as Available by the Deployment.
5. maxUnavailable: 0 allows rollouts to keep old replicas while new replicas start up and achieve readiness, if the cluster has enough resources for the surge Pod.
6. progressDeadlineSeconds: 900 sets a rollout progress tracking limit longer than the expected startup budget. If exceeded, the Deployment is marked as not progressing; Kubernetes does not automatically roll back solely for this condition.
7. Requests are sized to provide enough CPU and memory for the warmup phase, which can consume more resources than steady state.

The endpoints in the example are implemented by the application itself. Measure actual durations to choose appropriate probe thresholds, rollout deadlines, and resources. Do not copy these numbers verbatim for every workload.

## 7. When Is Cache Warmup Part of Startup?

Two patterns are common.

### Mandatory warmup before process can serve

The application cannot properly handle any request until the cache or index is complete. In this case:

- The startup endpoint only returns success after mandatory warmup finishes.
- The startup probe is given a sufficiently long budget.
- The readiness probe can check additional serving conditions after startup.
- Liveness only checks process liveliness after startup completes.

If warmup fails due to bad data or invalid config, the application should log the cause clearly and have an appropriate exit or status-reporting policy. Avoid letting startup probes fail repeatedly forever without diagnostic signals.

### Background warmup after bootstrap

The application can already handle some requests, though critical caches are still loading. In this case:

- The startup endpoint returns success once the process and basic structures are ready to run.
- The readiness endpoint keeps NotReady until the cache reaches the serving threshold.
- Liveness continues succeeding as long as the process makes normal progress.
- The application can throttle concurrency or prioritize warmup so it does not compete excessively with requests.

This model distinguishes a started process from an instance with sufficient quality to receive traffic.

## 8. Choosing a Cache Warmup Strategy

| Strategy | How it works | Suitable when | Risks to manage |
|---|---|---|---|
| Eager warmup | Loads all data before Ready | Moderate dataset; every key is important | Long startup; high CPU/memory and bandwidth usage |
| Critical-set warmup | Loads critical subset first; rest runs in background | Essential keys/partitions can be identified | Needs a clear Ready threshold definition |
| Lazy loading | Loads when a request accesses a missing key | Large dataset; uneven access distribution | First cache misses cause latency spikes |
| Shared cache | Multiple replicas use an out-of-process cache | Large cache or data sharing needed across replicas | External dependency, network latency, and access permissions |
| Snapshot/precomputed cache | Initializes from prepared snapshot or artifact | Data changes by version and can be pre-built | Stale snapshots, version compatibility, and update process |

No single strategy fits every workload. Measure warmup time, cache hit rate, request latency, and resource consumption. With critical-set warmup, readiness can rely on the load state of essential partitions or key groups instead of waiting for the entire dataset.

### Avoiding simultaneous warmup overloading dependencies

When rolling out multiple replicas or when an autoscaler scales up Pods rapidly, every new Pod may load the same dataset simultaneously. This creates a spike of queries to databases or object storage.

Load can be reduced by:

- Limiting warmup concurrency and rate per Pod.
- Using jitter or queues to spread out data loading times.
- Reusing shared caches or snapshots where appropriate.
- Limiting scale-out rate or rollout surge.
- Using backoff when dependencies return errors or are overloaded.
- Ensuring warmup is safely repeatable without creating duplicate side effects.

Readiness should keep the Pod from receiving traffic until warmup reaches threshold, but probes should not be used to trigger warmup load. Warmup is the job of the application or controller; probes merely observe state.

## 9. Role of Init Containers and Their Limitations

An init container runs to completion before application containers start. It fits sequential preparation steps such as checking config, creating files, downloading artifacts into a shared volume, or waiting on a dependency under a bounded policy.

Example:

~~~yaml
spec:
  initContainers:
    - name: prepare-index
      image: example/catalog-tools:v1
      command:
        - sh
        - -c
        - /opt/tools/prepare-index --output /work/index
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: app
      image: example/catalog:v2
      volumeMounts:
        - name: work
          mountPath: /var/lib/catalog
  volumes:
    - name: work
      emptyDir: {}
~~~

This example builds index data in an emptyDir for the application container to use. The init container and app container share a volume, but do not share processes or memory heaps.

An init container cannot directly warm a cache residing in the application process's private memory, because the init container exits before the app container runs and each container has its own process/memory. If the cache lives in the application's RAM, the application itself must load the cache during startup or background warmup. Init containers are only suitable when warmup data can be materialized as files in a shared volume or loaded into an external cache service.

If multiple Pods run the same init job to populate a shared cache, idempotency, locking, or coordination is needed to prevent all Pods from reloading large datasets simultaneously.

## 10. Impact on Rolling Updates and StatefulSets

In a Deployment RollingUpdate, readiness decides when a new replica is considered ready so the controller can proceed with scaling down old replicas. If cache warmup takes several minutes, the rollout can take correspondingly long.

Several fields to consider:

- maxSurge: extra Pods created during rollout. High surge speeds up rollouts but triggers multiple simultaneous warmups.
- maxUnavailable: maximum Pods allowed to be unavailable during rollout. Value 0 preserves old replicas but requires sufficient resources for new Pods.
- minReadySeconds: duration a Pod must remain Ready before being counted as Available.
- progressDeadlineSeconds: time the Deployment waits for progress; when exceeded, the rollout is marked ProgressDeadlineExceeded without automatic rollback.

With a StatefulSet using OrderedReady (default), sequential Pod creation waits for the preceding Pod to become Ready. If each replica takes a long time to warm up, sequential scale-up will take a long time. StatefulSet podManagementPolicy: Parallel can create or delete Pods in parallel during certain operations, though it does not change individual replica data or readiness requirements; use it only when the application tolerates a different startup order.

Do not raise maxSurge or switch to parallel Pod creation if databases, registries, or cache backends cannot withstand the increased number of concurrent warmups.

## 11. Impact on Autoscaling and Resources

Cache warmup can push Pod CPU and memory usage higher than normal steady state. If requests are too low, the scheduler may pack too many Pods onto nodes lacking actual capacity; if requests are too high, new Pods may stay Pending even when nodes have low instantaneous utilization.

When using Horizontal Pod Autoscaler:

- Account for CPU and memory during startup and warmup when sizing requests.
- Avoid letting warmups of many replicas create heavy load spikes on databases or cache backends.
- Track Ready Pods alongside desired Pods, not just total Running Pods.
- Check HPA behavior while new Pods are unready and while startup metrics are not yet stable.
- Consider stabilization windows and scale behavior to dampen oscillation during rapid load swings.

HPA acts on metrics and scaling settings; it does not guarantee new replicas serve traffic immediately. If warmup duration is long, monitor the gap between desired replicas and available replicas to spot capacity not yet brought into service.

## 12. Diagnosing Slow-Starting or Unready Applications

Start by inspecting Pod status, probes, and events:

~~~bash
# View Pods, nodes, and Ready status
kubectl get pods -n store -o wide

# View probes, conditions, and Events
kubectl describe pod <pod-name> -n store

# View current container logs
kubectl logs <pod-name> -n store -c app --since=15m

# If the container restarted, view previous run logs
kubectl logs <pod-name> -n store -c app --previous

# Monitor rollout
kubectl rollout status deployment/catalog -n store
kubectl describe deployment catalog -n store

# View ReplicaSets and namespace events
kubectl get replicasets -n store
kubectl get events -n store --sort-by=.lastTimestamp
~~~

Common symptoms:

| Symptom | Possible cause | Action |
|---|---|---|
| Startup probe failed | Startup budget too short, endpoint not open, or bootstrap errored | Measure startup time, inspect logs, and check startup endpoint |
| CrashLoopBackOff during warmup | Liveness ran too early or startup probe budget insufficient | Add/adjust startup probe; investigate restart cause |
| Pod Running but Ready=false | Cache has not reached threshold or readiness endpoint failed | Check warmup progress, critical keys/partitions, and logs |
| New Pod slow to join Service | Readiness not yet succeeding or selector/endpoint issue | Check Pod conditions, Service selector, and EndpointSlices |
| Rollout stuck on a new replica | New Pod not Ready, resource shortage, or startup too slow | Check probes, events, requests, surge capacity, and progress deadline |
| Warmup overloads database | Many replicas loading data simultaneously or lacking concurrency cap | Limit warmup concurrency, add jitter, use shared cache, and control scaling |
| Liveness restarts repeatedly on dependency error | Liveness depends on database/external API | Only check process health; use readiness for essential dependencies |
| New Pod starts slower when node is busy | Low requests or node CPU/memory contention | Measure peak warmup and adjust requests/limits and capacity |

### Distinguishing probe errors from application errors

A failing probe is a symptom. Check what status code the endpoint returns, response time, port, path, scheme, and application state. If the endpoint returns an error because the cache is not yet warm enough by design, readiness is working properly. If the startup endpoint never succeeds because the application cannot connect to a required dependency, inspect logs and retry policies rather than merely raising the failure threshold.

## 13. Common Design Mistakes

| Mistake | Consequence | Better design |
|---|---|---|
| Using liveness for all health checks | Slow dependency causes continuous container restarts | Separate startup, readiness, and liveness by semantics |
| Readiness returning success as soon as port opens | Pod receives traffic before cache or critical data is ready | Check actual serving conditions |
| Startup probe budget too short | Container restarted before bootstrap finishes | Measure startup duration and set suitable budget |
| Startup probe budget too long without observability | Hung process occupies resources for a long time | Track startup duration, logs, and alerts |
| Health endpoint querying heavy dependencies | Probe adds extra load and slows the system | Use lightweight internal state; cache check results when appropriate |
| Waiting unnecessarily for the entire cache | Rollouts and scale-outs drag on | Identify critical set and run background warmup |
| Using init container to populate app RAM | Data disappears when init container exits | Load in app process or use shared volume/external cache |
| Raising maxSurge without accounting for warmup load | Dependencies overloaded during rollouts | Cap surge and warmup concurrency |
| Monitoring only Running | Misses replicas not yet receiving traffic | Track Ready, Available, startup duration, and endpoint count |

## 14. Metrics Worth Observing

To evaluate startup and warmup quality, monitor:

- Time from container start to startup probe success.
- Time from startup success to readiness success.
- Number of startup probe or liveness probe failures.
- Counts of Running, Ready, and Available Pods per Deployment.
- Warmup progress: partitions/keys loaded, percentage of critical data, or cache version.
- Cache hit ratio, miss rate, and latency during post-rollout periods.
- CPU, memory, network, and I/O during warmup compared to steady state.
- Load generated on databases, object storage, or cache backends.

Distinguish startup duration from warmup duration. If startup duration increases, look at image, bootstrap, node resources, or dependencies. If startup is stable yet warmup duration rises, inspect data sources, concurrency, cache backends, and dataset size.

## 15. Self-Check of Understanding

1. Does a Running container mean the application is Ready? **No.** The process may be initializing or warming up; readiness reflects ability to receive traffic.
2. When a startup probe succeeds, when do readiness and liveness start running? **After the startup probe succeeds, kubelet begins executing the remaining probes as configured.**
3. Does a failing readiness probe restart the container? **No.** The Pod is marked unready; only liveness or startup probes lead to restarts.
4. Why avoid querying the database continuously in a liveness probe? **A slow database can make many containers restart simultaneously, increasing load and prolonging outages.**
5. If cache warmup runs in the background after bootstrap, which probe keeps the Pod out of traffic? **Readiness probe; startup probe only protects the bootstrap phase, while liveness checks the process.**
6. Can an init container directly warm an application's heap memory? **No.** Init containers and app containers have separate processes/memory; they can only share data through volumes or external systems.
7. Why can a high maxSurge cause overload during a rollout? **Many new Pods can warm up simultaneously and hit databases/cache backends at once.**

Slow-starting applications need a wide enough startup budget to avoid mistaken restarts. Cache warmup must be modeled around serving capability: if it is a mandatory prerequisite to run, place it in the startup phase; if it runs in the background after bootstrap, use readiness to hold the Pod out of traffic until threshold is met. Liveness should check process health, not turn every dependency outage into a restart. Combining semantically accurate probes with proper resources, rollouts, autoscaling, and warmup observability brings workloads into service under control.
