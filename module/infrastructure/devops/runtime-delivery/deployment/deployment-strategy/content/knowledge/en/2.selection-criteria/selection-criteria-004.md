# Evaluating Multi-Version Coexistence Capabilities

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, multi-version coexistence capability is a key criterion when selecting a deployment strategy. This criterion indicates whether a system can keep the currently serving version running while introducing a new version, to what extent traffic can be distributed between them, and whether both versions can operate safely on shared data and dependent services.

This is the core difference among Recreate, Rolling Update, Blue-Green, and Canary. A strategy can reduce downtime yet still create risk if two versions have incompatible data models. Conversely, merely keeping two versions running is not enough to call a release Canary: to limit blast radius, the system must also control traffic ratios and observe the new version's behavior.

After this lesson, learners will be able to determine the duration and scope of version coexistence, read Kubernetes rollout configurations, evaluate resource consumption, check data compatibility, and choose appropriate traffic shifting or rollback mechanisms.

## 1. What Does "Multi-Version Coexistence" Mean?

Two versions are considered to be running concurrently when processes of both the old and new versions exist together for a meaningful duration in the deployment environment. For example, some Pods run `v1` while other Pods already run `v2`. With Blue-Green, two full environments may operate concurrently. With Canary, the new version runs alongside the stable version and receives only a fraction of traffic.

When evaluating this capability, break it down into four questions:

1. **Runtime coexistence:** Can both versions start up, claim resources, and run concurrently in the cluster or cloud?
2. **Traffic coexistence:** Can the router send requests to both versions? Can percentages be controlled, or is traffic simply distributed across ready endpoints?
3. **Data and contract coexistence:** Can both versions read/write the same database, call the same APIs, or process the same messages without corrupting data?
4. **Operational coexistence:** Can the operations team monitor per-version health, halt a rollout, and revert to the old version while the system continues serving?

A deployment is only truly safe when all four dimensions are addressed. For instance, two versions might coexist cleanly at the Pod level yet have incompatible schemas; in that case, an application rollback can fail even while the old image remains available.

## 2. Comparing the Four Strategies on Coexistence

| Strategy | Do Two Versions Run Concurrently? | How Traffic Shifts | Typical Additional Resources | Downtime | Typical Release Risks |
|---|---|---|---|---|---|
| Recreate | Not during replacement of the same workload: the old version stops before the new version is created | Shifts to the new version once the new workload is ready | Lower, as two Pod groups do not run concurrently | Incurs a service gap | **High if continuous service is required:** entire workload is impacted during swap; rollback requires restarting the old version |
| Rolling Update | Yes, during the rollout window if configuration and replica count create overlap | Service or load balancer sends requests to ready endpoints of both versions | Increases per `maxSurge` and concurrent new Pods | Usually avoids downtime if enough healthy endpoints remain | **Medium:** bugs in the new version affect requests routed to new Pods; data compatibility is required during overlap |
| Blue-Green | Yes; both Blue and Green environments are maintained concurrently | Switches Service, ingress, load balancer, or route from old to new environment | High; typically requires nearly two full sets of serving capacity while keeping both environments | Can shift quickly with minimal disruption if routes and new environment are ready | **Medium:** allows fast rollback, but cutting over 100% of traffic creates a large blast radius if undetected bugs exist |
| Canary | Yes; stable and experimental versions run concurrently | Splits traffic by percentage, gradually increasing the share sent to the new version | Typically low to medium, depending on canary Pod count and overlap duration | Usually no downtime needed while stable continues serving | **Lower initial blast radius:** only a fraction of traffic hits the new version; higher operational complexity and observability demands |

The table above describes typical characteristics. Risk labels primarily reflect blast radius when a release has bugs; overall risk also depends on data compatibility, testing quality, and rollback capability. Actual downtime and cost depend on replica counts, rollout settings, startup times, routing mechanics, resource limits, workload types, and data management.

## 3. Coexistence Characteristics of Each Strategy

### 3.1. Recreate: Sequential Replacement Without Keeping the Old Version

Recreate terminates instances of the current version first, then creates instances of the new version. In a Kubernetes Deployment, you can declare:

```yaml
spec:
  strategy:
    type: Recreate
```

Within a single Deployment, the controller waits for old Pods to terminate before creating new Pods. Thus, the two versions do not have an overlapping serving window the way Rolling Update, Blue-Green, or Canary provide. The Service may temporarily have zero ready endpoints, resulting in downtime.

Recreate fits when an application cannot run two versions concurrently, when only one version may hold write access to a shared resource, or when downtime inside a maintenance window is already approved. This strategy can also reduce peak resource demand because two Pod sets are not kept alive simultaneously.

In return, rollback requires recreating the old version after the new version has been stopped. Recovery time depends on startup speed, image pulls, health checks, and post-upgrade data compatibility. If the new version already ran a destructive migration or wrote data in a format the old version cannot parse, reverting the image may not restore service.

### 3.2. Rolling Update: Coexistence During a Transition Window

Rolling Update replaces old Pods with new Pods in batches. During rollout, some `v1` Pods continue serving requests while `v2` Pods become ready. Coexistence behavior depends on replica count and two main parameters:

- `maxSurge`: number of Pods allowed above the desired replica count during an update.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable during an update.

Example with six replicas:

```yaml
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
```

In this configuration, the rollout can create up to two Pods above the desired count and allow at most one Pod to be unavailable per rollout limits. Once a new Pod passes its readiness probe, it joins the serving endpoints while the controller scales down old Pods. Consequently, both versions typically coexist during the transition window.

A standard Kubernetes Service distributes requests across ready endpoints. If `v1` and `v2` endpoints both sit behind one Service, both versions can receive requests. Actual request ratios are not guaranteed to match a fixed percentage: they are affected by endpoint count, persistent connections, session affinity, request duration, and client behavior. Rolling Update by itself is not a weighted-routing Canary mechanism.

Rolling Update generally balances downtime and resources well. It fits when the application supports backward compatibility during the transition and the cluster has enough headroom for extra Pods. If `maxSurge` is set to 0, the controller must free a slot before creating a new Pod; the two versions can still overlap depending on `maxUnavailable` and rollout progress, though concurrency is constrained. Extreme configurations that terminate all old Pods before new Pods are ready can cause significant disruption.

For stable rollouts, pair readiness probes to admit only healthy Pods into the Service, `minReadySeconds` to require Pods to stay Ready long enough before counting as progressing steadily, and active rollout monitoring. Liveness probes should only verify whether a process needs restarting; never use them in place of readiness to control traffic admission.

### 3.3. Blue-Green: Maintaining Two Complete Environments

Blue-Green maintains two environments capable of running the application: the live serving environment (e.g., Blue) and the new environment (Green). The new version is deployed, health-checked, and tested on Green while Blue continues handling all production traffic. Once Green meets release criteria, the router switches traffic to Green.

A straightforward Kubernetes implementation creates two Deployments with distinct labels and has a Service select the active environment. Example Service currently pointing to Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

When Green is ready, update the `track` selector to `green` to point the Service endpoints to the new Pod group. In real systems, cutover can happen via ingress, load balancer, DNS, or rollout tooling. Routing propagation times and open connections must be accounted for; updating a selector does not instantaneously move all in-flight requests to the new environment.

The biggest advantage is keeping Blue intact for fast rollback: point routing back to Blue if Green fails. This model also facilitates testing Green before exposing users. On the flip side, during the parallel window, the system typically must budget nearly double the application capacity, not counting databases, caches, queues, and auxiliary services if those are duplicated too. If both environments share a database, schema compatibility requirements still apply.

Blue-Green fits when shifting all traffic in a single controlled operation is desired, resources suffice for two environments, and keeping the old version warm for fallback is needed. This strategy does not automatically cap blast radius like Canary: after cutover, most or all traffic immediately hits Green.

### 3.4. Canary: Coexisting While Gradually Increasing Exposure

Canary deploys the new version alongside the stable version, then routes only a small portion of traffic to the new version. Operations monitors errors, latency, resource usage, and business metrics. If results look good, traffic percentages increase in steps; if results degrade, stop ramping or route traffic back to stable.

An illustrative progression might be 1%, 5%, 10%, 25%, 50%, then 100%. These are strictly examples; percentages and hold times at each step must reflect live traffic, risk levels, and the time needed to gather enough data. Under low traffic, 1% may not generate enough samples to draw conclusions.

Canary requires a routing mechanism capable of splitting traffic by weight or condition, such as an ingress controller supporting weighted routing, a service mesh, or a deployment controller like Argo Rollouts or Flagger. Built-in Kubernetes Deployments only provide `Recreate` and `RollingUpdate`; they do not natively provide weighted Canary workflows. Merely placing canary and stable Pods behind one standard Service may approximate endpoint ratios, yet offers no accurate guarantee.

Canary limits initial blast radius and lets you compare the new version against stable under identical live conditions. However, it demands routing, version labels, dashboards, and clear stop thresholds. Without per-version metrics or knowing which requests hit the canary, operations struggles to pinpoint causes when quality degrades.

## 4. Data Compatibility Decides Whether Coexistence Is Safe

When two versions run concurrently, they typically share access to databases, caches, message brokers, object storage, or internal APIs. Therefore, check compatibility in both directions:

- **Backward compatibility:** can the new version continue reading and processing data created by the old version?
- **Forward compatibility:** can the old version continue operating when new data or messages have already been created by the new version?

During Rolling Update, Blue-Green, or Canary, the practical question is usually: can `v1` and `v2` concurrently read/write the existing schema? If `v2` adds a new field `v1` does not know about, writes from `v2` must not break `v1` when reading records. If `v2` changes a data type or drops a column `v1` still needs, concurrent execution can fail even while Pod health checks stay green.

A safe migration workflow typically uses the **Expand-Migrate-Contract** pattern:

1. **Expand:** extend the schema in a compatible way, e.g., adding nullable columns or new tables; leave structures `v1` relies on intact.
2. **Compatible deploy:** release a version capable of reading old and new data, or dual-writing per designed rules. During this phase, both `v1` and `v2` must operate cleanly on the expanded schema.
3. **Migrate:** convert existing data in batches, with record count checks, integrity verification, and safe re-runnability.
4. **Full switchover:** only stop writing in the old format once no old instances, workers, or consumers remain.
5. **Contract:** drop old columns, tables, or APIs in a subsequent release after confirming zero dependent clients remain.

Not every migration can be rolled back by running reverse SQL statements. Separately evaluate data recoverability, backups, migration duration, and handling mid-rollout halts. Rolling back an image only restores application code; it does not automatically revert written data changes.

Beyond the database, inspect other contracts:

- **APIs:** does the new version maintain compatibility with older clients or callers? Renaming fields, changing data types, error codes, or auth rules can break un-upgraded clients.
- **Messages and events:** can old consumers safely ignore unknown fields? Does the new producer emit messages old consumers cannot decode? Consider schema versioning and producer/consumer upgrade ordering.
- **Caches and sessions:** do both versions understand the same cache, session, or token structures? Format changes can log users out or return corrupt data.
- **Background workers and cron jobs:** can old workers continue processing jobs created by new workers? Avoid letting both versions execute non-idempotent tasks concurrently.
- **Files and stored artifacts:** can the old version still read new file formats during the rollback window?

Feature flags can decouple code deployment from feature activation. However, flags do not replace compatible schema design; both versions must still handle data states safely throughout the transition.

## 5. Evaluating Resources and Health During Parallel Operation

Coexistence capability must be validated against peak resource budgets, not steady-state consumption after rollout finishes.

| Strategy | How to Estimate Application Resource Share | What to Verify |
|---|---|---|
| Recreate | Primarily serves one version group at a time | Serving gap during stop/start; startup resource spikes |
| Rolling Update | Current capacity plus surge Pods from `maxSurge` | CPU, memory, quotas, node limits, and ability to schedule new Pods |
| Blue-Green | Blue capacity plus Green capacity while keeping both | Cluster quotas, cloud costs, database connections, caches, and auxiliary resources |
| Canary | Stable capacity plus canary capacity | Whether test load is representative without exhausting resources; whether autoscaling reacts accurately per version |

For workloads with tight CPU or memory limits, new Pods can get stuck `Pending` due to resource shortages, stalling rollouts. Account for `requests`, `limits`, replica counts, `maxSurge`, autoscale headroom, node capacity, and cloud quotas. If both versions access the same database, adding Pods can also spike connections or query load even when application CPU has headroom.

Readiness probes are essential to avoid sending requests to unready Pods. Add startup probes for slow-starting applications. Liveness probes detect hung processes to trigger restarts; overly sensitive liveness settings can cause restart loops under load. Health checks must reflect actual serving capability without tightly coupling to an external service in a way that ejects all Pods from the Service during a wide dependency outage.

## 6. Monitoring and Rolling Back When Multiple Versions Coexist

Before rollout, record the baseline of the stable version. During and after traffic shifts, monitor at minimum:

- Request success and error rates by version, endpoint, or canary group.
- p50, p95, and p99 latency, especially on critical business flows.
- CPU, memory, restart counts, Ready/NotReady Pods, and resource allocation errors.
- Database connections, query durations, queue lag, retry rates, and dead-letter messages.
- Business metrics such as payment success rate, order creation rate, or on-time job processing.

Do not rely solely on Pod `Running` or `Ready` status to conclude a release is healthy. Pods can be healthy at the process level while still returning business errors, increasing latency, or writing bad data.

Rollback capabilities differ by strategy:

- **Recreate:** redeploy the old image and wait for old Pods to start, pass checks, and take traffic. Plan for additional downtime and verify the current schema remains compatible with old code.
- **Rolling Update:** halt the rollout or revert the Deployment to a prior revision. Kubernetes supports `kubectl rollout undo deployment/<deployment-name>` while old revisions remain retained. Undoing does not restore data destroyed by migrations.
- **Blue-Green:** switch routes or selectors back to the retained old environment. Confirm the old environment stays healthy, has sufficient capacity, and has not had state altered incompatibly.
- **Canary:** stop ramping percentages, shift weights back to stable, or drain all traffic off the canary; then investigate and only delete canary resources once diagnostic data is no longer needed.

Define stop and rollback conditions upfront—such as error rates breaching thresholds over an observation window, significant p95 spikes over baseline, sustained queue lag growth, or drops in business metrics. Thresholds must align with SLOs and live traffic patterns; avoid applying one rigid number across all services. With Canary, compare the canary cohort against the stable cohort over the same time window to isolate background load fluctuations.

## 7. Evaluation Workflow Before Selecting a Strategy

Follow this sequence during a deployment design session:

1. **List versions that must coexist.** Identify which apps, APIs, workers, consumers, and jobs will run in parallel; define how long the old version must be retained.
2. **Build a compatibility matrix.** Check each application version pair against database schemas, messages, caches, APIs, and file formats. Explicitly flag incompatible read/write operations.
3. **Determine traffic control granularity.** If gradually swapping Pods suffices, Rolling Update may work. If switching completely between two environments is required, consider Blue-Green. If capping the percentage of users hitting the new version is needed, Canary plus a weighted router is required.
4. **Calculate peak resources.** Estimate concurrent Pods or environments, CPU, memory, quotas, database connections, and cost across the entire rollout window.
5. **Define health and observability.** Select suitable readiness/startup/liveness probes; standardize per-version metrics; set stop thresholds and monitoring ownership.
6. **Rehearse rollback.** Test reverting to the old version against data written by the new version. Measure recovery time and verify post-rollback data integrity.

A brief decision table can help finalize the choice:

| Priority Condition | Strategy to Consider | Mandatory Prerequisites |
|---|---|---|
| Downtime acceptable and two versions cannot coexist | Recreate | Maintenance window and clear recovery procedure |
| Incremental updates desired, low downtime, moderate cost | Rolling Update | Both versions compatible during transition; sufficient surge headroom |
| Isolated testing of new environment and fast switchover desired | Blue-Green | Resources for two environments; shared data compatible |
| Blast radius limitation and staged traffic ramps desired | Canary | Weighted routing, per-version metrics, and rollback thresholds |

There is no single best strategy for every workload. Your choice must reflect application and data compatibility, downtime requirements, available resource budgets, routing precision, and target recovery times.

## 8. Hands-On Example: Verifying `v1` and `v2` Coexistence

Suppose a service runs six `v1` replicas, shares a database, and sits behind a Kubernetes Service. The team is preparing to release `v2`, which adds a `delivery_status` field.

**Step 1 — Check data contracts.** Before releasing, verify `v1` can still read records containing `delivery_status` without overwriting or stripping the field. The migration adds the new column compatibly; do not drop old columns or change types currently used by `v1`.

**Step 2 — Choose rollout shape.** If replacing the six replicas incrementally is acceptable and letting the Service route across endpoints of both versions during transition works, use Rolling Update. Setting `maxSurge: 2` allows creating up to two Pods above desired replicas; `maxUnavailable: 1` caps unavailable Pods per rollout policy. If strict 5% traffic routing to `v2` is required, add weighted routing or a Canary controller; plain Rolling Update settings do not guarantee that ratio.

**Step 3 — Verify health.** Wait for `v2` Pods to pass startup and readiness probes. Monitor error rates, latency, database queries, and business metrics while labeling metrics to distinguish `v1` from `v2`.

**Step 4 — Decide to proceed or roll back.** If `v2` meets defined thresholds, continue replacing remaining Pods. If errors spike, halt the rollout and revert to the `v1` revision; confirm `v1` still reads data written by `v2`. If data is incompatible, rolling back the image will not suffice to restore service.

**Step 5 — Finalize migration post-release.** Drop old structures only in a subsequent release once no Pods, workers, consumers, or clients rely on them. This is what makes version coexistence and rollback truly safe.

## 9. Evaluation Checklist

Before approving a deployment strategy, answer the following:

- [ ] Do two versions need to run concurrently? If so, what is the maximum coexistence duration?
- [ ] Which workloads will run concurrently: web/API, workers, consumers, cron jobs, or background tasks?
- [ ] Can old and new versions safely read/write the current schema, messages, caches, sessions, and APIs?
- [ ] Does the routing mechanism support the required control level: gradual endpoint swap, full cutover, or weighted traffic splitting?
- [ ] Does the cluster or cloud have sufficient peak resources, including surge or two full environments?
- [ ] Do readiness and health checks prevent unready Pods from receiving requests?
- [ ] Do dashboards segment metrics by version and compare against baseline?
- [ ] Are rollout stop conditions, rollback procedures, and decision owners defined?
- [ ] Has rollback been tested after the new version wrote data, and does recovery time meet requirements?

Until data compatibility and rollback questions are answered, never assume concurrent execution is safe—even if Kubernetes reports a successful rollout.
