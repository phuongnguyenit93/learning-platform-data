# The Relationship Between Application Version, Configuration, Data, and Runtime Environment

## 1. Why Is a Deployment Not Just Swapping Application Versions?

In software operations, the **application version** is only one part of the system state. A release can pass in staging yet fail in production if configuration differs, data is incompatible, or the runtime infrastructure lacks prerequisites. Therefore, a successful deployment must evaluate four components together:

1. **Application (A):** source code built into an image or specific deployment package; includes APIs, business logic, and data read/write behavior.
2. **Configuration (C):** environment variables, feature flags, service endpoints, timeouts, connection limits, certificates, and secret references.
3. **Data (D):** database structure, record contents, event formats, cache state, and persistent state spanning releases.
4. **Runtime (R):** Kubernetes cluster or cloud service, runtime version, nodes, CPU/memory, networking, load balancers, IAM, storage, and dependent services.

A release state can be described as **S = (A, C, D, R)**. Transitioning from S1 to S2 usually happens across multiple steps; for a period, old and new application Pods serve requests simultaneously and access **shared data**. Compatibility during this overlap determines whether the system can achieve low-downtime deployment and safe rollback.

Example: version 2 of an ordering service needs to read a new database column. If image v2 rolls out before the column is added, the new app fails. If the old column is dropped right as v2 deploys, surviving v1 Pods during a Rolling Update fail. If v2's config points to an endpoint lacking network permissions, Pods may start up yet fail to process orders. Risk cannot be assessed merely by inspecting the v2 image.

| Component | What Must Be Identified | Example Change | Consequence If Out of Sync |
| --- | --- | --- | --- |
| Application | Image digest, build ID, commit, release version | v1.8.0 → v1.9.0 | v2 logic does not understand old data or APIs |
| Configuration | ConfigMap/Secret revision, feature flag set, environment params | Enable new payment flow, change timeout | Two Pods with the same image behave differently |
| Data | Schema version, data contract, migration state | Add column or change enum | Old/new apps read or write incorrectly |
| Runtime | Cluster, namespace, platform version, permissions, and resources | Change node pool, ingress, IAM policy | Pods fail to schedule, receive no traffic, or fail connections |

**Core principle:** manage a **compatible set of versions able to run together**, rather than treating every manifest or image as an isolated release.

## 2. How Do the Four Components Interact?

### 2.1. Application Version Defines the Contract with Everything Else

An artifact should be built once, tested, and promoted across environments using an **immutable digest**. Tags like v2.4.0 are readable but can be reassigned if a registry does not lock tags; a digest pinpoints exact image contents. Release metadata should record commit, digest, build timestamp, and supported configuration/schema versions.

The application establishes contracts: required parameters, APIs provided/consumed, tables/columns read/written, message formats, resource profiles, and health endpoints. Changes to these contracts may mandate a specific rollout order. For example, adding an optional API field is typically far easier to keep compatible than renaming a required field without a transition phase.

### 2.2. Configuration Dictates Behavior of the Same Artifact

The same image can behave differently when timeouts, endpoints, log levels, or feature flags change. Configuration allows redeploying the exact same artifact across dev, staging, and production, yet it is also a **source of version drift** if edited in-place without tracking revisions.

On Kubernetes:

- **ConfigMap** holds non-sensitive config; **Secret** holds or references sensitive data and requires proper access control, encryption, and lifecycle management.
- When values are injected via **environment variables**, running Pods **do not automatically pick up** new values; a new Pod rollout is required.
- When a ConfigMap/Secret is mounted as a volume, contents can update after a delay, but the app must support reloading; mounting via **subPath** does not receive automatic updates this way.
- Config changes can alter behavior without changing the image. Use revisioned ConfigMap/Secret names or update an annotation in the Pod template to trigger a trackable rollout.

Feature flags decouple **putting code into production** from **turning functionality on for users**. Still, if enabling a flag requires a new schema or new permissions, those prerequisites must already be in place before flipping the flag.

### 2.3. Data Outlives Pods and Application Versions

Pods can be replaced in seconds, whereas databases and messages persist across deployments. Migrations, enum value changes, records created by a new version, or events sitting in queues can prevent a code rollback from restoring old behavior.

Distinguish two compatibility layers:

- **Schema compatibility:** are the columns, tables, types, constraints, and indexes read/written by the app still valid?
- **Data compatibility:** can actual values written by v2 be understood by v1? For example, adding a new order status can break v1 even when the schema is unchanged.

Beyond databases, verify contracts for Kafka/queues, REST/gRPC, background jobs, cache keys, sessions, and file formats. During rolling deployments, old and new producers and consumers may run concurrently; new events must be designed not to break old consumers or must be appropriately routed/isolated.

### 2.4. Runtime Environment Governs Execution and Traffic Serving

Application manifests do not guarantee every cluster is configured identically. Differences in CPU architecture, JVM/Node versions, network policies, service accounts/IAM, quotas, DNS, ingress, certificates, storage classes, or availability zones can make an image succeed in staging yet fail in production.

Readiness, liveness, and startup probes must accurately reflect real behavior:

- **Startup probe** gives slow-starting apps time before liveness begins evaluating.
- **Readiness probe** decides whether a Pod enters the Service's active endpoint list. It should verify essential serving capability while avoiding overly broad dependencies that pull the whole fleet out of rotation if a minor dependency blips.
- **Liveness probe** detects a wedged app requiring restart; poor design can trigger restart loops.
- **Graceful shutdown** stops accepting new requests, finishes in-flight requests, closes connections, and stops workers before the Pod is deleted.

When v1 and v2 must run side-by-side, the runtime needs adequate quota, capacity, and routing rules; otherwise a strategy's zero-downtime goal can fail even with a flawless image.

## 3. Transitional State Matters More Than End State

In the diagram below, both old and new apps access a shared, compatibly expanded schema. The Gateway determines traffic split per Pod group; configs can vary by revision, and everything runs on a platform with concrete resource limits.

~~~mermaid
flowchart TB
    U[Users] --> G[Ingress / Gateway]
    G -->|Traffic v1| O[Pod v1 + Config C1]
    G -->|Traffic v2| N[Pod v2 + Config C2]
    O --> D[(Database: expanded schema)]
    N --> D
    R[Cluster / cloud runtime] -.-> O
    R -.-> N
    Q[Queue / dependent services] <--> O
    Q <--> N
~~~

During deployment, answer these simultaneously:

1. **Can v1 run against the post-migration schema?** Because an image rollback may bring v1 back.
2. **Can v2 tolerate data currently written by v1?** Because transition-window requests may still be served by v1.
3. **Are Config C1 and C2 both valid on runtime R?** Because new config may demand new permissions, endpoints, or secrets.
4. **Can both versions process data concurrently?** Check idempotency, locks, transactions, sessions, and queue consumers.
5. **Can telemetry distinguish errors by version?** Without tagging version/config revision in telemetry, deciding to proceed or roll back Canary is difficult.

A simple pre-deployment compatibility matrix:

| Scenario | v1 + old schema | v1 + expanded schema | v2 + expanded schema | v1 + schema with old column dropped |
| --- | --- | --- | --- | --- |
| Run old flow | Pass | Needs testing, expected pass | Needs testing | May fail |
| Read/write new field | Not supported | Can ignore optional field | Supported | N/A for v1 |
| Roll back to v1 | Initial state | Possible if data remains compatible | Possible if data written by v2 is understood by v1 | Unsafe |

The “needs testing” cells emphasize that compatibility does not happen automatically just because a migration looks small. For instance, old code using `SELECT *` with positional column mapping can break when a schema changes.

## 4. Applying the Four Deployment Strategies to A–C–D–R Relationships

| Strategy | Expected Downtime | Extra Resources | Typical Risk | Data and Config Conditions |
| --- | --- | --- | --- | --- |
| **Recreate** | Often has an interruption window stopping old and starting new | Low; usually does not need two Pod groups at once | All traffic impacted if new version fails | Can avoid v1/v2 overlap, yet migration must still ensure data recovery |
| **Rolling Update** | Can be non-disruptive with enough replicas, capacity, probes, and graceful shutdown | Needs headroom per `maxSurge` and minimum availability | v1/v2 coexist; compatibility bugs may affect a subset of requests | Requires bidirectional compatibility testing during overlap |
| **Blue-Green** | Usually very low when shifting via Service/gateway, though not strictly instantaneous | High; typically runs two serving environments concurrently | Cuts all traffic to new version at once; session, shared data, and open connection issues | Both fleets use revisioned configs; shared schema must support both until rollback window ends |
| **Canary** | Usually low if traffic shifts gradually and health gates work | Needs at least a canary fleet and matching spare capacity | Only a fraction of requests test the new version, yet data/side-effect bugs can affect the whole system | Track telemetry per version; ensure canary-written data does not break stable |

Risk depends on the problem; no strategy is universally best. Recreate can make sense for internal services tolerating downtime with hard-to-overlap migrations. Rolling Update is straightforward for stateless services supporting compatible schemas. Blue-Green helps when validating a full environment prior to switching traffic. Canary fits when real-traffic impact must be measured by ratio and higher orchestration complexity is acceptable.

**Important note:** creating two Pod sets does not mean creating two independent datasets. Blue-Green and Canary still commonly connect to one shared database. Bad writes from the new version can persist after traffic shifts back to the old version.

## 5. End-to-End Example: Releasing Orders API from v1 to v2

Suppose the **orders** service runs v1.8, using an `orders` table with column `shipping_address`. Version v2.0 needs to store `delivery_note` and use updated timeout config. The goal is non-disruptive deployment with rollback capability back to v1.

### Step 1 – Prepare Schema via Expand–Migrate–Contract

**Expand:** add the optional column without removing the old one.

~~~sql
ALTER TABLE orders
ADD COLUMN delivery_note TEXT NULL;
~~~

After this migration, v1 keeps reading/writing `shipping_address`; v2 can read/write both `shipping_address` and `delivery_note`. Still inspect ad-hoc queries, ORMs, triggers, indexes, permissions, and schema-dependent clients. Before production migration, evaluate database engine, table size, locking, execution time, and rollback/forward options.

**Migrate:** roll out v2 step-by-step; if rows need conversion, run idempotent batched backfills, monitor DB load, and validate results. Read old and new data compatibly until migration completes. If adding a new business status or enum, define how v1 handles that status before enabling writes of the new value.

**Contract:** drop `shipping_address` or enforce new constraints only after no v1 instances, legacy consumers/jobs, old rollback paths, or dependents rely on it. Contract is usually a separate release, not bundled with v2's initial production rollout.

A typical safe deployment order:

~~~text
Verify dependencies and backup/restore capability
    → Expand schema
    → Test v1 against new schema
    → Roll out Config C2 (risky features still off)
    → Deploy partial v2 Pods
    → Check health and versioned telemetry
    → Ramp v2 traffic, monitor errors and data
    → Complete data transition
    → Hold rollback window
    → Contract schema in a later release
~~~

### Step 2 – Bind Application to Specific Config and Runtime

The condensed manifest below illustrates Rolling Update on Kubernetes. Image, ConfigMap, and Secret names are **examples**; substitute real artifacts/digests and resources in practice.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 4
  revisionHistoryLimit: 10
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
        app-version: v2
      annotations:
        config-revision: "orders-config-2026-11-30-a"
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders
          image: registry.example.com/orders:2.0.0
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-v2
            - secretRef:
                name: orders-secret-v2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
~~~

In production, use verified **image digests** to avoid mutable tag content changes. Probes must actually be implemented by the app. With four replicas, `maxSurge = 1` permits up to one extra Pod during rollout; `maxUnavailable = 0` requires maintaining target available Pods per Deployment rules. This minimizes downtime but **does not strictly guarantee zero downtime**: adequate resources, accurate Pod readiness, Service routing, connection drain times, and healthy networking are still necessary.

Ensure a Service selects the matching Pod labels. Do not let the Deployment selector drift from template labels. When changing config, create a new revision or update the Pod template so Pods start with the new environment variables; mutating a ConfigMap in place does not refresh env vars on running Pods.

### Step 3 – Verify the Running Release

Commands below assume Deployment `orders` in namespace `prod`:

~~~bash
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod rollout history deployment/orders
kubectl -n prod get deployment orders
kubectl -n prod get pods -l app=orders -o wide
kubectl -n prod describe deployment orders
~~~

These verify Kubernetes progress and state, **not** business success. You must also test live requests through Service/Ingress, 5xx rates, p95/p99 latency, order processing times, queue lag, DB connection errors, replica skew, and logs/traces tagged with `app-version` + `config-revision`. Record build ID, image digest, migration revision, and region/cluster to correlate failures with the exact A–C–D–R tuple.

### Step 4 – Shift Traffic with Blue-Green or Canary When Needed

**Blue-Green:** run two Pod groups labeled `track=blue` and `track=green`; initially Service `orders` points to `blue`. Switch the Service selector to `green` only after `green` is ready, passes smoke tests, and shared schema compatibility with `blue` is confirmed. Illustrative selector states:

~~~yaml
# Before switch
spec:
  selector:
    app: orders
    track: blue

# After switch
spec:
  selector:
    app: orders
    track: green
~~~

These are two **illustrative Service spec snippets**, not full manifests to apply directly. After switching the selector, check EndpointSlices/endpoints, live requests, and connection draining; do not assume all long-lived connections move instantly. Keep the blue fleet for the rollback window; do not rush to delete it right as v2 starts taking traffic.

**Canary:** a standard selector-based Kubernetes Service **does not guarantee an exact 95%/5% traffic split**. For weighted splitting, use an ingress controller, service mesh, or cloud load balancer supporting weighted routing. The Istio example below requires a `DestinationRule` defining subsets by `track` label and a `VirtualService` setting weights:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders
  namespace: prod
spec:
  host: orders
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 95
        - destination:
            host: orders
            subset: canary
          weight: 5
~~~

This example requires Istio to be installed, traffic flowing through the appropriate mesh/gateway, Service `orders` present, Pods labeled with matching `track`, and sufficient capacity in each group. Weights can increase 5% → 25% → 50% → 100% as measurements pass criteria; ratios and observation windows must fit real traffic rather than fixed rules of thumb.

Canary only bounds **requests reaching the new version**. If the new version writes corrupt data to a shared database, calls an external payment provider, or emits incompatible messages, damage can impact the entire system even at 5% Canary traffic.

## 6. Design Rollback per Layer, Not Just by Image

Application rollback on Kubernetes can be executed via:

~~~bash
kubectl -n prod rollout undo deployment/orders
kubectl -n prod rollout status deployment/orders --timeout=5m
~~~

This reverts the Deployment's **Pod template revision** if revision history is retained; it does not automatically undo database migrations, emitted messages, external data changes, or independently edited configs. In GitOps systems, declared state in Git must also be updated accordingly, otherwise the controller may reconcile back to the newer state.

| Layer | Common Rollback Approach | Limits to Remember |
| --- | --- | --- |
| Application | Roll back Deployment, switch Service/gateway to stable | v1 must understand current data and contracts |
| Configuration | Restore config revision/feature flag; re-roll Pods if needed | Env vars do not hot-update; secrets and endpoints may have changed |
| Data | Prefer compatible migrations and roll forward to fix; use planned data recovery when needed | Restoring DB can lose or conflict with post-backup writes; external side effects cannot be undone by restore alone |
| Runtime | Restore policies, routes, node configs, or infra versions per plan | Must check permissions, traffic, sessions, storage, and actual resource state |

Distinguish:

- **Rollback:** return to previous artifact/route/config if compatibility still holds.
- **Roll forward:** ship a new fix when irreversible data changes have occurred.
- **Disable feature flag:** quickly turn off faulty behavior if both old and new code support the off state.
- **Data recovery:** separate operation requiring assessment of data loss, consistency, and external side effects.

Rollback requires a **tested feasibility condition**: v1 works with current schema and data contents, old config remains usable, secrets/credentials have not been revoked, runtime has capacity, and old traffic routes remain intact. If any condition fails, the right call may be pausing traffic expansion and fixing forward rather than reverting.

## 7. Release Observability and Defining Stop Thresholds

A deployment process needs stage gates rather than relying on “Pod Running”. **Illustrative** Canary criteria for the `orders` API:

| Signal | Check | Sample Decision |
| --- | --- | --- |
| Pod health | Ready/desired replicas, startup errors, restarts | Halt traffic ramp if Pods are unstable |
| Requests | 5xx rate, timeouts, p95/p99 latency by version | Compare canary vs. stable in the same load window; stop if SLO thresholds breached |
| Business | Order creation success rate, duplicate transactions, failed orders | Roll back/disable feature on significant business divergence |
| Data | Migration state, DB locks, slow queries, schema/enum errors | Halt rollout if incompatibility or abnormal DB pressure appears |
| Infrastructure | CPU/memory, throttling, HPA, connection count, ingress errors | Do not increase traffic share when capacity is insufficient |
| Integration | Queue lag, dead-letter queue, downstream errors, retries | Remediate when canary triggers cascading failures |

For example, ops might set thresholds so canary 5xx does not rise more than 0.5 percentage points over stable, p95 does not increase over 20%, and order creation still meets SLO over an adequately sampled window. **This illustrates how to define a gate, not a universal threshold for all services.** Low-traffic services need longer observation windows for meaningful conclusions. Metrics must slice by version, environment, config revision, and route while also watching system-wide totals since shared data errors do not stay isolated to canary.

When errors occur:

1. **Freeze traffic expansion** and capture snapshots of metrics, logs, traces, version manifests, and migration revisions.
2. **Reduce or shift traffic away from the new version** if routing/feature flags support it and data remains compatible.
3. **Evaluate written data** from while v2 was active, especially new values or irreversible side effects.
4. **Choose rollback or roll forward** via the compatibility matrix, then verify end-to-end afterward.
5. **Document root cause** to add tests or guardrails before the next deployment.

## 8. Common Mistakes When Looking at Only One Component

| Symptom | Frequently Missed Root Cause | Prevention |
| --- | --- | --- |
| Image works in staging, crashes in production | Missing secret, different IAM, quota, or CPU architecture | Check per-environment release contracts, policies, and capacity before rollout |
| New version runs yet some Pods behave differently | ConfigMap edited in place, Pods not restarted, uneven feature flag delivery | Manage config revisions and roll out uniformly; log revision tags |
| Rolling Update has intermittent errors | v1/v2 coexisting with incompatible DB/API/messages | Expand–Migrate–Contract; contract-test both versions |
| Pods Ready yet users get errors | Shallow readiness check, app missing essential connections, or misconfigured LB/drain | Semantically accurate health endpoints; smoke-test over real traffic path |
| Blue-Green switched back to blue yet errors persist | Green wrote data that blue does not understand | Check data compatibility before opening green; design compatible values and schemas |
| 5% Canary yet entire service slows down | v2 query locks tables, heavy migration, or shared side effect | Monitor DB, queues, shared dependencies, and bound canary impact |
| Deployment rollback succeeds yet config is wrong | Config/secret updated independently without linked history | Store release manifests binding image digest, config revision, migration, and environment |

## 9. Suggested Practice on Kubernetes or Cloud

**Scenario:** a simulated API with v1/v2 versions, a shared data table, revisioned ConfigMaps/Secrets, and a `/health/ready` endpoint. Can be run in a lab Kubernetes namespace or an equivalent cloud load balancer setup supporting weighted target groups.

**Setup:** seed sample order data, deploy v1 with at least two replicas, configure versioned monitoring/logging. Record baseline image digest, config revision, schema version, Pod states, and response times. Prepare the fallback path before touching traffic.

**Step-by-step practice:**

1. Run an **Expand** migration adding an optional column; verify v1 API still creates/reads orders normally.
2. Deploy v2 using **Rolling Update** with `maxUnavailable = 0`. Observe old/new Pods coexisting, readiness, available Pod count, and traffic via Service.
3. Create two **Blue-Green** or stable/canary groups. Test the new group with targeted direct requests; then switch routing or ramp traffic percentage via ingress/mesh/load balancer.
4. Simulate a config fault in the new group (e.g., unreachable dependency endpoint). Check whether readiness, logs, and alerts reflect the fault; disable the feature or shift traffic back to the old version.
5. Simulate an **incompatible data change** in the lab, such as having v2 emit an order status unknown to v1. Analyze why reverting the image to v1 is insufficient; design a forward fix or compatible data approach.
6. Re-verify request success, queue/database, Pod health, telemetry, and logs after recovery; run Contract only after v1 support is no longer required.

**Expected proof:** learners identify the active `(app image, config revision, data/schema, runtime)` tuple at each step; explain downtime/resource/risk trade-offs per strategy; validate health and traffic shifts with observed metrics; and explain which rollbacks remain viable once data has changed.

## 10. Deployment Checklist and Takeaways

**Pre-release**

- [ ] Artifact identified by digest; release tracks commit/build ID, config revision, and accompanying migrations.
- [ ] v1/v2 contracts tested against schemas, records, APIs, queues, and consumers.
- [ ] Target runtime satisfies permissions, networking, storage, quotas, capacity, and parallel execution.
- [ ] Database migrations reviewed for locks, load, ordering, and recovery; Expand separated from Contract.
- [ ] Probes, connection draining, Service/gateway, and telemetry are verifiable in practice.
- [ ] Rollout stop gates, decision owner, and rollback/roll-forward plans are pre-tested.

**During and post-release**

- [ ] Monitor infrastructure, application, business metrics, and shared data impact.
- [ ] Compare stable and new versions over equal windows, load, and release labels.
- [ ] Do not run Contract or tear down the old environment before the defined rollback window expires.
- [ ] Record exact released state: A, C, D, R and traffic-shifting decisions.

**Key takeaway:** Recreate, Rolling Update, Blue-Green, and Canary differ in how Pods are replaced and traffic is steered. Yet the safety of any strategy still depends on **compatibility across application, configuration, data, and runtime**. Good design proves both the transitional state and the recovery path, not just the final state when every Pod is on the new version.
