# Canary Rollout, JFR Monitoring, and Rollback Preparation

> **Chapter:** Build and Deployment  
> **Scope:** Releasing Java 25 applications incrementally by traffic slices, using Java Flight Recorder (JFR) for diagnostics, and keeping a ready path back to the stable version.  
> **Goal:** Design a canary rollout with explicit ramp-up/halt criteria, compare the health of the new version against the baseline, and restore service when regressions are detected.

## 1. Why not shift all traffic at once?

A release may compile cleanly yet trigger failures that only appear under real load: latency rises under high concurrency, connection pools exhaust, allocation rates climb, GC runs more frequently, or a rare business branch fails.

Shifting all traffic immediately risks a wide blast radius before the team notices an incident. Canary deployment reduces risk by routing a small slice first, observing real behavior, and only then expanding.

This workflow has three control loops:

1. **Limit blast radius:** run the new version on one or a few dedicated instances receiving only a fraction of traffic.
2. **Measure with data:** compare SLIs/SLOs, JVM metrics, logs, traces, and JFR of the new version against the stable version over the same time window.
3. **Preserve rollback capability:** retain the known-good image digest, JDK runtime, configuration, and revision; be able to reduce canary traffic or restore the pod template when needed.

Canary is a controlled release strategy, not a substitute for testing. Smoke tests, integration tests, migration compatibility, and security checks must still complete before receiving production traffic.

## 2. Pinning the exact artifact to deploy

Before creating a canary, know precisely what is changing. A deployed artifact should be identified by at least:

- Immutable image digest or checksum.
- Application version/commit and build identifier.
- JDK vendor, full version/build, and runtime image type.
- Base OS image and CPU architecture.
- Application configuration, feature flags, and secret versions.
- Schema/database migration version required by the application.
- Critical dependencies and native libraries.

Do not use mutable tags such as `latest` to represent a release. A tag can point to a different image after deployment; digests identify the exact binary running.

Example:

~~~bash
docker build -t registry.example.com/orders-api:2026.11.27 .
docker push registry.example.com/orders-api:2026.11.27
docker inspect --format='{{index .RepoDigests 0}}' \
  registry.example.com/orders-api:2026.11.27
~~~

Record the returned digest in the release record and use that digest in the deployment manifest. The `docker inspect` command above only illustrates querying the digest after pushing; real registries and pipelines can provide the digest directly.

### Separating application changes from JDK changes

If a release both changes code and upgrades the JDK, pinpointing the cause of any regression becomes harder. When possible, split into stages:

| Pass | Application | JDK | Purpose |
|---|---|---|---|
| Baseline | Current release | Current runtime | Record known-good behavior |
| Runtime canary | Same artifact | New JDK 25 update | Measure runtime impact |
| Application canary | New artifact | Chosen JDK | Measure application changes |
| Combined release | Target artifact and runtime | Target JDK | Confirm final configuration |

Not every project requires four separate passes. However, if two major changes are combined, ensure sufficient data exists to distinguish runtime, code, and configuration impacts.

### Recording the baseline

Before releasing, save:

- Request rate, error rate, and p50/p95/p99 latency.
- CPU, memory/RSS, restart count, and saturation.
- Heap occupancy, allocation rate, GC pauses/cycles.
- Thread counts, connection pools, queue depths, and dependency latency.
- Critical business flows and success rates.
- JDK version, image digest, configuration, and measurement timestamp.

The baseline must represent the same traffic mix, time of day, and dependencies that the canary will receive.

## 3. Choosing how to deploy the canary

### Canary with two separate Deployments

Create a stable Deployment and a canary Deployment, each backed by its own Service. A gateway, ingress controller, or service mesh splits traffic between the two Services.

Advantages:

- Stable replica count can remain intact while testing the new version.
- Canary traffic can be adjusted independently.
- Canary can be halted without altering the entire stable Deployment.
- Synthetic traffic or internal traffic can be routed to the canary first.

### Rolling update of a single Deployment

A Kubernetes Deployment has a RollingUpdate strategy that replaces old pods with new pods using `maxSurge` and `maxUnavailable`. This controls how many pods transition simultaneously, but Deployment itself does not provide an independent percentage-based canary traffic splitter. When precise 1%, 5%, or 10% traffic control is needed, use two separate backends and a routing mechanism supporting weighted traffic.

Do not confuse rolling updates with canary traffic splitting: rolling update decides how pods are replaced; the gateway/service mesh decides which version receives each request.

### Splitting traffic with Kubernetes Gateway API

`HTTPRoute` supports relative weights across backends. The example below routes traffic at a 99:1 ratio between stable and canary:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - orders.example.com
  rules:
    - backendRefs:
        - name: orders-stable
          port: 8080
          weight: 99
        - name: orders-canary
          port: 8080
          weight: 1
~~~

`weight` is a relative proportion: the sum of backend weights in the rule is the denominator. Values 99 and 1 yield approximately 99%/1% given enough requests; it does not guarantee every batch of 100 requests splits strictly 99/1.

This example requires a cluster with Gateway API CRDs, a Gateway controller, and matching listener configuration. Other ingress controllers or service meshes have their own configurations.

## 4. Traffic expansion stages

~~~mermaid
flowchart TD
    A["Build and verify artifact"] --> B["Deploy canary, internal traffic"]
    B --> C["Smoke test and readiness"]
    C --> D["1% traffic"]
    D --> E{"SLI and JVM stable?"}
    E -->|Yes| F["5% then 20%"]
    E -->|No| R["Stop ramp-up, roll back"]
    F --> G{"Compare JFR and SLO"}
    G -->|Pass| H["50% then 100%"]
    G -->|No| R
    H --> I["Bake time and post-release monitoring"]
    R --> J["Keep stable version, investigate"]
~~~

The 1%, 5%, 20%, 50%, and 100% milestones are illustrative only. Percentages and hold times at each step depend on traffic volume, risk level, failure manifestation time, and observability.

A practical workflow:

1. **Deploy without production traffic:** create canary pods, verify image digest, JDK, config, readiness, and startup logs.
2. **Smoke test:** call core endpoints, verify database, cache, and dependency connectivity; run synthetic tests via a dedicated route.
3. **Internal traffic:** route an internal user group or requests with a test header to the canary if supported by the gateway.
4. **Small traffic slice:** open a low percentage, record SLI and JVM metrics over a sufficiently long window.
5. **Stepwise increase:** advance only when all gates pass and request volume is sufficient for evaluation.
6. **Full expansion:** retain the old version or ability to re-instantiate it throughout the agreed bake window.
7. **Completion:** update release records, retain JFR/metrics per retention policy, and clean up canary resources after the observation window closes.

If traffic is too low for sufficient samples, raise the canary percentage or send controlled synthetic traffic. Do not declare the new version safe simply because no errors occurred over a handful of requests.

## 5. Health probes help control pods

In Kubernetes, three probe types serve distinct purposes:

| Probe | Question | Action on failure |
|---|---|---|
| Startup | Has the application finished starting? | Kubelet restarts the container when failure threshold is exceeded |
| Readiness | Can the pod receive traffic right now? | Pod is removed from traffic-serving endpoints |
| Liveness | Is the process still alive and able to make progress? | Kubelet restarts the container when failure threshold is exceeded |

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: 8080
  periodSeconds: 10
  failureThreshold: 30

readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

This is an illustrative configuration; the application must implement the corresponding endpoints and choose timeouts/failure thresholds based on startup time, load, and SLO.

- Startup probes give the application time to load configuration, warm caches, or initialize the runtime before liveness/readiness begin.
- Readiness can check mandatory dependencies required to serve requests. When a dependency is temporarily unavailable, the pod can stop receiving traffic while staying running.
- Liveness should reflect unrecoverable process states that cannot resolve by waiting or shedding load, such as deadlocks. Do not put every external dependency into liveness; if the database has an outage, restarting all pods simultaneously adds load and amplifies the incident.

Probes do not replace SLIs. A pod can return healthy readiness while latency or business error rates degrade.

## 6. Defining ramp-up and rollback criteria before deployment

Never decide to increase traffic based on intuition or a green dashboard alone. Before releasing, agree on:

- Current SLOs and remaining error budget.
- Metrics to observe and their data sources.
- Evaluation window and minimum request volume.
- Rollout halt thresholds.
- Person or system authorized to halt/increase traffic.
- Method to revert to the stable backend and verify post-rollback.

### Reference gate table

| Category | Condition to proceed | Signal to halt |
|---|---|---|
| Availability | Success rate does not drop appreciably | 5xx, timeouts, or business errors rise |
| Latency | p95/p99 within SLO and close to baseline | Tail latency rises persistently |
| Throughput | Canary handles equivalent offered load | Queues grow, dropped requests, or throughput drops |
| CPU | CPU/request and CPU saturation within limits | CPU throttling or saturation rises |
| Memory | RSS/heap stable with headroom | OOM, restarts, continuously rising heap |
| GC | Pauses and concurrent GC cost acceptable | Pause spikes, allocation pressure, or abnormal GC cycles |
| Dependencies | Pools and downstream latency stable | Connection pool exhaustion, timeouts, or retry storms |
| Business | Critical transactions succeed | Data corruption, lost events, or wrong business outcomes |

### Using relative and absolute thresholds

For example, a policy might require:

- p99 does not exceed the absolute SLO.
- Canary p99 is not higher than baseline by more than an agreed percentage across multiple consecutive windows.
- Error rate does not exceed the SLO threshold or error-budget burn rate.
- Zero OOMs, restart loops, data corruption, or critical security errors.
- Enough requests collected to avoid conclusions from tiny samples.

Exact numeric thresholds must come from the service's own SLOs and historical data. Do not apply one generic number across all APIs or traffic levels. For severe failures such as corrupting data, leaking information, or security violations, halt the rollout immediately even if overall error rates remain low.

## 7. Tracking SLIs and JVM metrics at every stage

Dashboards must separate stable and canary by version, image digest, pod, region, and endpoint. Viewing only aggregate metrics allows a small canary to be masked by the bulk of stable traffic.

### Application-layer SLIs

- Request rate and successful request count.
- HTTP 5xx rate, timeouts, and business error rate.
- p50, p95, p99, and p99.9 latency.
- Queue depth, retry rate, and in-flight requests.
- Outcomes of critical transactions such as order creation, payment, or event emission.

### JVM-layer metrics

- Heap used/committed and post-GC trend.
- Allocation rate and object promotion if metered.
- GC pause duration, collection counts, and concurrent GC activity.
- Process CPU, container CPU throttling, and RSS.
- Thread counts, thread states, monitor contention, and thread parking.
- Connection pools, direct buffers, and metaspace if used by the application.

### Fair comparisons

Canary and stable must be compared over the same time window, same request types, same region, and same dependencies. Normalize metrics per request or operation where appropriate, such as CPU/request, allocation/request, and error/request.

If the canary receives skewed traffic (for instance, only simple requests or only from one region), results do not represent the full workload. Stratify by endpoint, tenant/user group, and payload size.

## 8. Using JFR as a diagnostic layer during rollout

Java Flight Recorder captures timestamped events about the JVM and application. JFR helps explain **why** an SLI degraded, whereas metrics tell **what** is happening and where.

During canary, JFR is useful for:

- Identifying hot methods via execution samples.
- Comparing allocation pressure and allocation sites.
- Observing GC events, pauses, and concurrent work.
- Finding parked threads, monitor waits, or contention.
- Inspecting exceptions and I/O activity when corresponding events are enabled.
- Correlating spike timestamps with request latencies and logs.

JFR does not replace metrics, logs, distributed tracing, or business monitoring. Nor does JFR automatically capture all business metrics; to analyze specific requests, the application needs appropriate instrumentation without placing sensitive data into events.

### Choosing a recording configuration

JDK 25 ships two standard configurations in `JAVA_HOME/lib/jfr`:

| Configuration | Purpose | Usage |
|---|---|---|
| `default.jfc` | Low-overhead background collection suitable for continuous recording | Keep active during rollout |
| `profile.jfc` | Captures more events for deeper analysis | Use briefly when canary shows anomalies |

Continuous recording with `default.jfc` does not include all heap statistics or allocation profiling. When deeper investigation of allocations, locks, or hot methods is needed, take a short recording with `profile.jfc` or an evaluated custom JFC.

Overhead depends on workload and event settings. Measure impact in staging or a small group before enabling heavy profiling configurations in production. Do not assume every recording has zero overhead.

## 9. Enabling continuous JFR at JVM startup

A recording can be started alongside the application to avoid losing data before manual intervention:

~~~bash
java \
  '-XX:StartFlightRecording:name=rollout,settings=default,disk=true,maxage=6h,maxsize=512m,dumponexit=true,filename=/var/log/jfr/orders-%p-%t.jfr' \
  -jar orders-api.jar
~~~

Meaning of options:

- `settings=default`: uses the built-in continuous recording configuration.
- `disk=true`: writes data to a disk repository.
- `maxage=6h`: retains data within at most a six-hour window.
- `maxsize=512m`: caps recording data on disk.
- `dumponexit=true`: dumps the recording on normal JVM shutdown.
- `filename`: sets the file path; `%p` and `%t` expand to process ID and timestamp.

Six hours and 512 MB are illustrative values only. Account for pod count, recording count, volume capacity, retention, and organizational data-collection policies.

### Container considerations

- The JFR path must be writable by the user running the JVM.
- Use a volume or export mechanism so files do not vanish with the writable layer when a pod is deleted.
- Collect files before scaling canary down to 0 if investigation is needed.
- `dumponexit` helps on graceful JVM shutdown, yet does not guarantee the final file is dumped if the process is forcibly killed, the node loses power, or the container is OOM-killed.
- Monitor volume usage and retention so recordings do not fill the filesystem.

## 10. Controlling recordings with jcmd during investigation

If an already-running application lacks an appropriate recording, use `jcmd` to control the JVM. Run the command in the right container/PID namespace as a user matching the Java process.

List JVMs:

~~~bash
jcmd -l
~~~

Start a short recording for profiling:

~~~bash
jcmd <PID> JFR.start name=canary-profile settings=profile duration=2m filename=/tmp/canary-profile.jfr
~~~

Check recordings:

~~~bash
jcmd <PID> JFR.check
~~~

Dump a snapshot while continuous recording keeps running:

~~~bash
jcmd <PID> JFR.dump name=rollout filename=/tmp/rollout-snapshot.jfr
~~~

Stop a recording and write to file:

~~~bash
jcmd <PID> JFR.stop name=rollout filename=/tmp/rollout-final.jfr
~~~

`JFR.dump` writes existing data to a file while the recording keeps running. `JFR.stop` stops the recording; use `filename` to write the remaining data. The `rollout` name in the examples must match the initialized recording name.

In Kubernetes, PID is typically the PID visible inside the container process namespace. If `jcmd -l` does not see the JVM, check PID namespace, user, attach permissions, and whether `jcmd` matches the runtime JDK. Do not expose remote JMX solely to grab JFR if local diagnostic procedures suffice.

## 11. Reading and comparing stable vs. canary JFRs

After dumping recordings, inspect files before opening them in JDK Mission Control (JMC):

~~~bash
jfr summary /tmp/rollout-snapshot.jfr
jfr summary /tmp/canary-profile.jfr
~~~

Print representative events:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection,jdk.ThreadPark \
  /tmp/canary-profile.jfr
~~~

JMC helps visualize timelines, thread activity, CPU samples, allocations, GC, and lock contention over time ranges. Open stable and canary recordings separately and compare identical time windows.

### Questions during analysis

| Observation | Question to answer |
|---|---|
| Execution samples cluster in a new method | Is there a new hot path or CPU-intensive algorithm? |
| Allocation rate rises | Does the new version allocate extra DTOs, buffers, collections, or temporary objects? |
| GC pauses/cycles rise | Did object lifetime, heap headroom, or allocation bursts change? |
| Thread parking/monitor waits rise | Is there new lock contention, pool exhaustion, or synchronization? |
| Socket/I/O events change | Is downstream slower or retrying more often? |
| Exceptions rise | Is there a new error branch, retry loop, or incompatible configuration? |

Do not draw conclusions from absolute sample counts if recording durations or request volumes differ. Compare equal time windows, identical event settings, and normalize per request/operation. Execution samples are sampled data, not an exact invocation counter.

### Recordings must be tied to the exact version

Name files by service, version, pod, and timestamp, for example:

~~~text
orders-api-v2026.11.27-canary-pod-7d8f-20261127T101500Z.jfr
~~~

Store accompanying metadata:

- Git commit/build ID.
- Image digest and JDK full version.
- Pod name, namespace, node/region.
- Canary weight and traffic window.
- JFR settings, start/end timestamps.
- Links to dashboards, traces, and incident/release records.

Do not merge recordings from two versions into one file or give generic names that obscure provenance.

## 12. Protecting data and controlling JFR overhead

JFR is designed for low-overhead diagnostics, yet event settings can increase cost and data volume. Certain events or custom application events may contain sensitive operational information.

Follow these principles:

- Start with `default.jfc`; only enable `profile.jfc` for needed durations.
- Test overhead and disk usage in a representative environment.
- Bound `maxage`, `maxsize`, and concurrent recording counts.
- Store files in access-controlled locations; encrypt at rest/in transit if policy requires.
- Never write passwords, tokens, session IDs, request bodies, or personal data into custom JFR events.
- Restrict permissions to download and open recordings; enforce explicit retention and deletion procedures.
- Enable GC root-path collection or high-cost events only with a specific incident hypothesis.
- Do not treat JFR as a long-term log archive; dump and retain only the window needed for investigation.

If a heap dump is required, that is a separate diagnostic operation carrying higher memory and data-exposure risks; do not automatically take heap dumps in every canary.

## 13. Deciding to ramp up traffic, hold steady, or roll back

Each evaluation must yield one of three decisions:

**Ramp up traffic:** advance to the next rollout step when SLIs meet SLOs, JVM metrics are stable, business errors are absent, and sample size is sufficiently representative.

**Hold steady:** keep canary at its current percentage when data is insufficient, a signal warrants investigation, or an unexplained metric anomaly exists. Gather additional metrics/JFR before deciding.

**Roll back:** shift traffic back to the stable version when predefined thresholds are breached, critical errors occur, or the new version cannot be proven safe within the rollout window.

Example: canary p99 rises while 5xx does not. Do not rush to increase traffic; inspect CPU throttling, JFR execution samples, thread contention, GC, and downstream latency. If p99 breaches SLO persistently, halt expansion and execute the agreed rollback policy.

If data corruption, lost transactions, security flaws, or severe schema incompatibilities appear, do not wait for the observation window to finish. Divert traffic away from canary and trigger the incident process immediately.

## 14. Rolling back on Kubernetes and verifying afterward

### Canary with two Deployments

When canary exhibits issues:

1. Record the timestamp, traffic percentage, and failing version.
2. If the system remains stable enough, dump needed JFR/logs/metrics before scaling pods to 0.
3. Update the route to send 100% traffic to the stable Service and 0% to canary.
4. Verify the route was applied by the controller and new requests no longer hit canary.
5. Keep canary receiving zero traffic for investigation, or scale to 0 after collecting diagnostics.
6. Confirm stable SLIs have returned to baseline.

### Single Deployment using rollout history

View history:

~~~bash
kubectl rollout history deployment/orders-api
~~~

Revert to a verified revision:

~~~bash
kubectl rollout undo deployment/orders-api --to-revision=12
~~~

Wait for rollout completion:

~~~bash
kubectl rollout status deployment/orders-api --timeout=5m
~~~

`12` is illustrative only; choose a revision verified as known-good. You can use `kubectl rollout undo deployment/orders-api` to revert to the previous revision if history matches expectations.

Kubernetes Deployments store revisions via ReplicaSets and retain a default number of past revisions. Check `revisionHistoryLimit`; if set to 0, no history remains for rolling back via this mechanism.

**Important limitation:** `kubectl rollout undo` restores the Deployment's Pod template. It does not automatically revert external changes such as standalone ConfigMaps/Secrets, database schemas, written data, published messages, or Gateway configurations. Those components must have their own versioning and rollback procedures.

## 15. Database, config, and feature flags must remain rollback-compatible

Application rollback is only safe if the older version still works against the current schema and data.

Use the **expand-and-contract** strategy:

1. **Expand:** add new columns/tables/indexes or structures in a way the older version can still read/write.
2. **Deploy:** release the new application capable of working with both old and expanded schemas.
3. **Migrate data:** convert data in batches with verification and resumability.
4. **Switch:** route traffic and feature flags to the new logic after canary passes.
5. **Contract:** drop old structures only once the older version is no longer needed and the rollback window has closed.

Do not run breaking migrations right before opening a canary. If a migration is irreversible, prepare a data recovery plan and explicit business decision; rolling back a container image cannot undo altered data.

Feature flags can quickly turn off a buggy feature without swapping images. However, flags also need owners, safe defaults, audits, and cleanup plans post-release.

### When rolling back the JDK

If a release upgraded the JDK, old and new runtimes must be packaged as distinct images with explicit versions/digests. Never swap the JDK inside a running container. When rolling back, redeploy the known-good image along with compatible configuration.

Java 25 is an LTS release on Oracle's roadmap, though support timelines and patches vary by vendor/distribution. Never roll back to a JDK with known vulnerabilities solely for fast recovery without evaluating security risk. If the old build is unsafe, prefer fixing forward to a patched, compatible build.

## 16. Incident playbook and common pitfalls

### Playbook when canary degrades

| Order | Action | Desired outcome |
|---|---|---|
| 1 | Halt traffic ramp-up, hold or reduce weight | Prevent blast radius from expanding |
| 2 | Check 5xx, p95/p99, throughput, restarts, and saturation | Determine severity of impact |
| 3 | Compare canary vs. stable across same endpoints/time window | Isolate differences |
| 4 | Dump JFR and logs if safe | Preserve diagnostic data before pods are replaced |
| 5 | Check config, JDK, image digest, and database compatibility | Identify related changes |
| 6 | Shift traffic to stable or rollout undo | Restore service availability |
| 7 | Verify SLIs, data, and queues post-rollback | Confirm service has stabilized |
| 8 | Record incident details and root cause | Prevent recurrence in future releases |

### Pitfalls to avoid

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Bundling code, JDK, config, and schema changes without baseline separation | Hard to isolate regression cause | Maintain release manifests and split changes where possible |
| Using mutable image tags | Unknown which binary is running | Deploy by immutable digest |
| Treating rolling update as weighted canary | Cannot control exact request ratios | Use Gateway/service mesh with separate backends |
| Ramping traffic on too few samples | Unreliable conclusions | Enforce minimum request volume and evaluation windows |
| Looking only at aggregate metrics | Canary errors masked by stable traffic | Split by version/pod/endpoint/region |
| Relying solely on JFR | Misses overall SLOs or business errors | Combine metrics, logs, traces, and business signals |
| Running profile recording continuously on every pod | Increased overhead and storage | Continuous default, short profile when needed |
| Dumping JFR to ephemeral filesystem then deleting pod | Investigation data lost | Export recordings or use appropriate volumes |
| Checking all dependencies inside liveness probe | Restart storm on downstream outage | Liveness for process; readiness for traffic readiness |
| Rolling back image while ignoring schema | Old version cannot read new data | Expand-and-contract and compatibility tests |
| Rolling back only Deployment template | Config/routes/secrets remain on new state | Version and roll back each component |
| Reverting to a JDK with known vulnerabilities | Restores service yet introduces security risk | Use a patched build or fix forward |
| Deleting stable immediately when canary hits 100% | Loses fast rollback path | Retain artifacts and revisions per bake/retention policy |

## 17. Checklists and deployment exercise

### Pre-release checklist

- [ ] Image digest, commit, full JDK version, and config recorded.
- [ ] Baseline SLI/JVM metrics of stable version captured.
- [ ] Integration tests, smoke tests, and database compatibility verified.
- [ ] Canary has its own Service/route and can receive internal traffic.
- [ ] Startup, readiness, and liveness probes serve distinct purposes.
- [ ] Traffic splitting and rollout halt authority in place.
- [ ] SLO thresholds, minimum sample volume, and evaluation windows defined.
- [ ] Continuous JFR uses appropriate settings with size/age caps.
- [ ] Recording export path from pods tested.
- [ ] Known-good stable image/config and revision ready.
- [ ] Database migrations support the older version during the rollback window.
- [ ] Owner assigned for traffic ramp-up or rollback decisions.

### During-rollout checklist

- [ ] Verify canary receives the right traffic percentage and request group.
- [ ] Compare error rate, p95/p99, and throughput against stable.
- [ ] Monitor CPU, RSS, heap, GC, threads, queues, and connection pools.
- [ ] Inspect JFR when notable differences emerge.
- [ ] Do not ramp up traffic when samples are insufficient or any gate fails.
- [ ] Store JFR, dashboards, and release metadata tied to the exact version.

### Post-rollout checklist

- [ ] Traffic fully shifted to the target version.
- [ ] SLIs remain within bounds throughout the bake window.
- [ ] Zero abnormal restarts, OOMs, or business error increases.
- [ ] Old artifacts/revisions retained per rollback policy.
- [ ] Contract/destructive database migrations run only after the rollback window closes.
- [ ] Release record, JFR, and comparison results archived.
- [ ] Plan created to clean up canary resources and obsolete feature flags.

### Exercise: upgrading the JDK of Orders API

An Orders API service currently runs on JDK 21 and is preparing a new image using JDK 25. The goal is keeping p99 within SLO, zero error rate increase, and staying under the container memory limit.

1. Build two immutable images: stable and canary; record digests, JDK versions, and commits.
2. Run the same application artifact on the new JDK in staging to isolate runtime impact if feasible.
3. Create a canary Deployment and separate Service; send synthetic traffic first.
4. Configure startup/readiness/liveness probes.
5. Enable continuous JFR with `default.jfc` and appropriate `maxage` and `maxsize`.
6. Open canary traffic in agreed steps; at each step record request volume, error rate, p95/p99, CPU, RSS, heap, and GC.
7. When p99 rises, dump JFR, open in JMC, and compare CPU samples, allocations, GC, and thread contention against stable.
8. Rehearse a controlled failure scenario: halt rollout, shift weight back to stable, or use `kubectl rollout undo`.
9. Verify readiness, SLIs, data, and queues post-rollback.
10. Document root cause, recovery time, and required changes before the next release.

**Self-assessment questions:**

1. Why is weighted traffic across two Deployments better suited than a single RollingUpdate for a 1% canary?
2. How do readiness and liveness probes differ?
3. When should `default.jfc` be used versus `profile.jfc`?
4. Why does JFR not replace metrics and distributed tracing?
5. How does `JFR.dump` differ from `JFR.stop`?
6. Why must recordings be compared using the same event settings and time window?
7. Does `kubectl rollout undo` revert ConfigMaps and database migrations?
8. Why must schema migrations remain compatible with the stable version during the rollback window?
9. When must a rollout be halted immediately without waiting for more samples?
10. Why should you avoid reverting to a JDK with known vulnerabilities?

## 18. Official documentation

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS status and support milestones of Java 25; support timelines must be checked per vendor.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): using JFR and `jcmd` to diagnose running JVMs.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording` options, settings, max age, max size, and dump on exit.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): syntax for `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop`.
- [Oracle JDK 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): overhead, profile recordings, and performance analysis with JFR.
- [Oracle JDK 25 — Recording API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): managing recording size and data age limits.
- [Oracle JDK 25 — EventStream API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): reading event streams from JFR.
- [JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html): viewing recordings, CPU, threads, locks, and GC.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, rollout history, and Deployment rollback.
- [Kubernetes — Rolling Back a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): inspecting revisions and using `kubectl rollout undo`.
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): meaning and configuration of the three probe types.
- [Gateway API — HTTP Traffic Splitting](https://gateway-api.sigs.k8s.io/guides/user-guides/traffic-splitting/): weighted backend routing for canary deployments.

> **Remember:** Only ramp up traffic when the canary meets SLOs and data is sufficiently representative. Maintain continuous JFR with `default.jfc`, use `profile.jfc` for brief investigations, tie recordings to the exact image/JDK/pod, and store files outside the pod lifecycle. When rolling back, restore known-good traffic or images while separately verifying configs, schemas, and data because Deployment rollbacks do not automatically revert those components.
