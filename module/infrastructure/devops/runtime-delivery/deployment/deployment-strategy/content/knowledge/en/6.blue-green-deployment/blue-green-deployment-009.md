# Determining How Long to Retain the Old Environment Before Reclaiming Resources

> **Lesson scope:** Blue-Green Deployment in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson helps determine when it is safe to retain, scale down, or decommission the Blue environment after Green receives traffic. The focus is on rollback retention periods, observation windows, connection draining, data compatibility, background tasks, resource costs, and evidence required before releasing the old environment on Kubernetes or cloud platforms.

## 1. Why Should Blue Not Be Decommissioned Immediately After Switching Traffic?

In Blue-Green, two environments are maintained in parallel. Blue is the version serving prior to the release; Green is the new version provisioned and verified separately. When Green meets criteria, the routing layer shifts new requests from Blue to Green.

A successful route switch only confirms the new destination has changed. It does not prove all requests, long-lived connections, background jobs, messages, or business tasks have left Blue; nor does it prove Green is stable across critical load and business cycles.

Example checkout service shifting from Blue `v1` to Green `v2`:

~~~text
Before switchover:
Client ──> Gateway / Service ──> Blue v1 (3 Pods)
                                Green v2 (3 Pods, tested separately)

Right after switchover:
Client ──> Gateway / Service ──> Green v2 (3 Pods)
                                Blue v1 (3 Pods, kept for rollback)

After draining:
Client ──> Gateway / Service ──> Green v2
                                Blue v1 (no new requests,
                                         remaining connections/jobs finished)

After rollback retention and criteria met:
Client ──> Gateway / Service ──> Green v2
                                Blue v1 (scaled down or decommissioned)
~~~

Deleting Blue too early means a bug that only surfaces during peak traffic, batch jobs, reconciliation, or a business cycle may leave the team without a fast fallback path. Keeping Blue indefinitely forces the organization to pay ongoing costs for compute, IPs, load balancers, caches, storage, licenses, and operating two environments.

The challenge is picking a **retention duration long enough to detect and handle faults**, while defining **technical and data conditions** that must pass before freeing resources.

## 2. Distinguishing Four Frequently Confused Windows

Do not use a single number for every post-switch activity. There are at least four distinct periods:

| Period | Start and end | Purpose |
| --- | --- | --- |
| **Traffic switch / propagation** | From initiating route change until routing components and clients apply it | Verify new requests reach Green, understand sync latency and old connections |
| **Drain window** | From Blue stopping new requests until required requests/connections/jobs finish or hand off | Ensure active work is not cut off mid-flight |
| **Soak / observation window** | After Green takes traffic, while monitoring metrics and business flows | Detect runtime, real-load, data, or business-cycle faults |
| **Rollback retention window** | Period during which Blue and related artifacts/configs must remain available for fallback | Maintain recovery path when faults appear late |

These windows can overlap, but do not replace each other. For example, draining Blue might finish in minutes, soak might last hours, while rollback retention may need to span a batch or reconciliation cycle.

Also distinguish **retaining the Blue environment** from **retaining release artifacts and evidence**. Even after deleting Blue Pods or VMs, keep image digests, manifests, versioned configs, logs, traces, migration records, and release metadata per retention policy. Keeping an image does not equal fast rollback if capacity, secrets, networking, or configs needed to rebuild the environment are gone.

## 3. Models for Retaining Blue After Shifting to Green

Post-switch phases can be structured into operational stages:

~~~text
                     TRAFFIC SWITCH
                           |
                           v
              Green receives target traffic
                           |
                           v
                      WARM PHASE
        Blue stays running, Ready, off public route
                           |
                  drain criteria met
                           v
                     DRAINED PHASE
       No new requests; connections/jobs finished
                           |
               soak + guardrails passed
                           v
                      COLD PHASE
        Blue scaled down, artifacts/configs kept
                           |
             rollback retention expired
                           v
                     DECOMMISSION
       Reclaim compute/network/storage per plan
~~~

### 3.1. Warm Standby — Keeping Blue Warm

Blue stays running with required replicas, passing health checks, able to take traffic quickly if rollback is needed.

**Advantages:**

- Fast recovery time because the environment does not need a full cold restart.
- Route can shift back to Blue after confirming data compatibility.
- Easy to verify Blue remains healthy with sufficient capacity.
- Suits services with short rollback RTOs or high criticality.

**Costs and limitations:**

- Continues incurring compute, memory, network, and partial supporting costs.
- Must prevent Blue from still running workers or schedulers causing side effects.
- Blue can still go stale in configuration, certificates, or dependencies if kept too long without checks.

Warm does not mean Blue continues executing business work. Some components may need background jobs, consumers, or data writes disabled while keeping API Pods ready for rollback. Design explicitly per workload type.

### 3.2. Cold Standby — Scaled Down While Retaining Rebuild Capability

Blue is scaled to 0 or its VMs/instances stopped after draining. Artifacts, manifests, configs, and required data remain stored so it can be re-created.

**Advantages:**

- Reduces compute cost while waiting.
- Lowers the risk of both versions running jobs or triggering side effects simultaneously.
- Still recoverable if artifacts and supporting environments remain available.

**Costs and limitations:**

- Longer rollback due to provisioning resources, scheduling, pulling images, booting, and waiting for readiness.
- Nodes/clusters may lack capacity when scaling back up.
- Certificates, secrets, IPs, or dependencies may have changed.
- Unsuitable if RTO demands near-instant route switching.

Cold standby requires periodic recovery testing. A Deployment scaled to 0 that has never been re-initialized in the current environment is weak evidence that rollback will succeed.

### 3.3. Decommission — Full Reclamation

After the rollback window expires and gates pass, delete Blue Deployments/VMs, network rules, load balancer targets, temporary caches, temporary storage, or related resources per plan.

Before deleting, confirm:

- Blue no longer receives required requests, connections, queue messages, or jobs.
- No crons, workers, schedulers, or webhooks still point to Blue.
- No consumers/producers or integrations depend on Blue's hostnames, IPs, or certificates.
- Data worth keeping has been synced, backed up, or stored in an authoritative system.
- Artifacts, manifests, configs, image digests, and release records are archived.
- Service owner approves closing the fast rollback path.
- Alternative recovery plans are confirmed if an incident occurs after Blue is deleted.

## 4. Determining Blue Retention Duration by Risk

There is no universal retention period valid for every service. Milestones like 15 minutes, 1 hour, 24 hours, or 7 days only make sense when tied to load, business cycles, fault-detection time, and system RTO.

### 4.1. Deciding Factors

**Service criticality**

- Payment, ordering, authentication, or core data services usually need fast rollback capability and thorough observation windows.
- Low-traffic internal services may accept longer recovery times if downtime is approved.
- Systems with financial impact or irreversible data must retain recovery capabilities proportional to business risk.

**Fault detection time**

A bug may only appear at peak load, when a particular tenant uses a new feature, when caches expire, or when a batch job runs. Retention must cover the period likely to reveal those critical failures.

**Business cycles**

- Continuous-traffic services: need enough requests and a representative peak period.
- Hourly batch services: need to observe at least one relevant batch cycle.
- End-of-day reconciliation services: need to wait for reconciliation results.
- Weekly/monthly systems: may need an extra gate or longer rollback retention.
- Slow message consumers: need to wait for queue backlogs and retry windows to clear.

**Data compatibility**

If Green writes data Blue cannot read, keeping Blue warm still does not create a safe rollback. Retention has value only when falling back is proven or an approved forward-fix/restore strategy exists.

**RTO and cost**

If RTO demands recovery within minutes, warm standby may need full capacity kept. If RTO allows hours, cold standby may fit better. The decision must include time for detection, approval, startup, readiness, route switching, and business verification.

### 4.2. Structuring the Retention Period

Use the following model for planning:

```
Minimum Blue retention period =
max(
  required observation window,
  critical business cycle to verify,
  known late-fault detection time,
  rollback window approved by service owner
)
```

Then choose the resource retention level (warm or cold) based on RTO and cost.

This is a decision model, not an automated mathematical formula. For instance, if soak needs 2 hours yet end-of-day reconciliation runs at night, completing a 2-hour soak is insufficient to declare the release past critical business cycles. You might keep Blue warm past reconciliation, or run a post-batch gate while reducing Blue compute under an approved recovery plan.

### 4.3. Sample Policy by Service Type

| Service type | Suggested planning observation window | Blue retention option to consider | Conditions before decommission |
| --- | --- | --- | --- |
| Stateless API, steady traffic | Covers peak and enough representative requests | Short warm, then cold | SLIs stable, no per-version errors, cold rollback tested |
| Checkout / payments | Covers peak, transaction flows, and related reconciliation | Warm matching RTO | Transactions accurate, reconciliation passes, data compatible |
| Workers / queue consumers | Through backlog, retries, and at least the relevant processing cycle | Keep images/configs; stop Blue workers if unneeded | Queue lag normal, no failed messages or unhandled side effects |
| Daily batch | Through at least one critical batch cycle | Compute can go cold while keeping artifacts and recovery data | Batch completes, output reconciled, owner confirms |
| Low-criticality, maintenance allowed | Per approved verification duration | Cold standby | RTO acceptable, rebuild tested, no dependencies on Blue |

Durations in release policies must be grounded in actual service data. Do not mechanically apply hour counts from a table to production.

## 5. Defining When Retention Starts

The starting milestone must be documented explicitly so everyone measures consistently. You can choose **when Green receives 100% of new traffic** or **when the release is confirmed switched over**. Do not start counting from when Green deployment begins, because Green is not yet serving live requests then.

A clear convention:

- **T0 — Route switch initiated:** route change begins.
- **T1 — Traffic converged:** Gateway/Service/load balancer applied the new route and observed new requests reaching Green.
- **T2 — Drain complete:** Blue has no remaining requests/connections/jobs to finish.
- **T3 — Soak passed:** Green passes the observation window and business gates.
- **T4 — Rollback retention expired:** approved rollback retention period ends.
- **T5 — Decommission approved:** owner approves reclaiming Blue.

~~~text
T0              T1              T2              T3              T4          T5
|---------------|---------------|---------------|---------------|-----------|
Route switch    Traffic         Drain           Soak passed     Retention   Decommission
initiated       converged       complete                        expired     approved
                    <--- Blue warm / rollback-ready --->
                                                    <--- warm or cold --->
~~~

In practice, `T1` does not necessarily coincide with a successful `patch` command. EndpointSlices, proxies, load balancers, DNS caches, connection pools, and clients update on different timelines. Use telemetry and live requests to verify traffic has converged.

If multiple regions or tenants switch routes in waves, you may need separate `T1` milestones per cohort and only begin global retention once the last cohort switches, or manage retention per cohort.

## 6. Draining Blue Before Scaling Down or Deleting

### 6.1. Stop Receiving New Requests

After routing shifts to Green, verify Blue is no longer a backend receiving new requests. Check access logs, per-version request rate metrics, EndpointSlices, target group health, and proxy telemetry.

Do not rely solely on selector or route status. Keep-alive connections, WebSockets, gRPC streams, sticky sessions, and client caches can still keep paths open to Blue.

### 6.2. Handle Open Connections

- Set drain duration to match timeouts and maximum request duration.
- Let in-flight requests finish when safe.
- Close or migrate long-lived connections per application protocol.
- Monitor active connections and in-flight requests.
- On timeout, define how clients retry to avoid creating duplicate transactions.

Do not stop Pods or VMs merely because request-rate metrics look near zero over a brief interval. A long connection or infrequent task may still be active.

### 6.3. Stop Workers and Schedulers

Blue may receive zero HTTP traffic yet still run background workers, crons, or schedulers. If Blue and Green both execute side effects, you can see:

- Emails or webhooks sent twice.
- The same message processed twice.
- Duplicate transactions or state updates.
- The same batch job running in both environments.
- Data overwritten by two versions with differing logic.

Use one of these mechanisms: leader election, distributed locks, queue consumer ownership, idempotency, scheduler singletons, or a workflow stopping old workers before starting new ones. Check actual status and logs, not merely whether Pods are Running.

### 6.4. Verify Dependencies No Longer Point to Blue

Check DNS, callback URLs, webhook targets, service discovery, firewall rules, allowlists, database connections, object storage, and external systems. A dependency might call an old IP/hostname directly without passing through the public Gateway.

## 7. Data Determines Whether Rollback Remains Safe

Keeping Blue is useful when requests can return to the old version. Yet while Green serves, data may change under new schemas or logic.

### 7.1. Compatibility Matrix

| Component | Question before retaining rollback | Condition to move Blue to cold/decommission |
| --- | --- | --- |
| Database schema | Can Blue read/write the current schema? | No longer need to revert to Blue or alternative recovery exists |
| New data | Has Green written values Blue cannot understand? | Compatibility verified, converted, or forward-fix accepted |
| API/events | Can new messages be processed by Blue consumers? | No messages or producers depend on Blue |
| Cache/sessions | Does Blue understand new keys, serialization, and tokens? | State expired/converted or safe re-initialization exists |
| Queues/jobs | Can Blue resume partially processed messages? | No dependent jobs remain and side effects are reconciled |
| Files/objects | Can Blue read file formats created by Green? | Files converted or Blue no longer needs access |
| External side effects | Can emitted transactions, emails, webhooks be compensated? | Impacts reconciled and owner approves |

### 7.2. Expand – Migrate – Contract

Example: Green alters the structure of column `account_status`:

1. **Expand:** add new structures without removing old columns; Blue keeps running.
2. **Migrate:** Green reads/writes under compatible rules; backfills use checkpoints and are re-runnable.
3. **Observe:** verify Blue still reads new data in a test environment or appropriate data copy.
4. **Contract:** drop old columns only after the rollback window closes and all consumers have migrated.

If Green writes data incompatible with Blue, never claim rollback is safe merely because Blue is still running. You may need a forward-fix, data repair, compensation, or restore per plan. Switching the route back to Blue without checking data can trigger errors or corrupt more data.

### 7.3. When Is Blue Alive Yet No Longer a Valid Rollback?

Suppose Green completed a destructive migration and began writing the new schema. Blue is still Ready and the route can switch back, yet Blue's code cannot read the new schema. At that point, Blue is only a legacy environment for reference or investigation, not a safe production recovery path.

Update release/runbook status: application rollback is no longer supported; if a fault occurs, use forward-fix or an approved data-recovery procedure.

## 8. Implementing Blue-Green on Kubernetes

Kubernetes Deployments do not have a built-in `strategy.type: BlueGreen` field. A common pattern uses two separate Deployments and one Service or Gateway route to shift traffic.

### 8.1. Two Deployments and One Service

The example below assumes namespace `demo-bg`, with Blue `v1` and Green `v2` each running three Pods. The `checkout` Service initially selects Blue. Images are placeholders and must be replaced with real artifacts.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
  namespace: demo-bg
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: blue
  template:
    metadata:
      labels:
        app: checkout
        color: blue
        version: v1
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
  namespace: demo-bg
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: green
  template:
    metadata:
      labels:
        app: checkout
        color: green
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-green-test
  namespace: demo-bg
spec:
  type: ClusterIP
  selector:
    app: checkout
    color: green
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo-bg
spec:
  selector:
    app: checkout
    color: blue
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Blue and Green have distinct Deployment selectors so controllers do not manage Pods from the opposite color. The public Service selects exactly one color at a time. The manifest also creates a `ClusterIP` Service `checkout-green-test` to verify Green inside the cluster before switching routes; if you need to restrict which Pods can call this Service, add an appropriate `NetworkPolicy`.

### 8.2. Switching the Route to Green

Once Green is Ready and smoke tests pass:

~~~bash
kubectl -n demo-bg get deployments
kubectl -n demo-bg get pods -l app=checkout,color=green
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout-green-test

# Switch public Service to Green
kubectl -n demo-bg patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"green"}}}'

# Verify endpoints after changing selector
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout
~~~

After switching, verify live requests return version `v2` and error rates and latency are normal. The Service selector updates in the Kubernetes API; EndpointSlices and the dataplane take time to sync. Open connections may still use the old backend, so Blue must be drained.

### 8.3. Retaining Blue for Rollback

During the rollback retention window, keep the Blue Deployment at sufficient capacity for the chosen RTO. For warm standby, keep replicas and health checks running; to save cost, scale down only after gates pass and when accepting longer rebuild times.

Do not scale Blue to 0 the moment the Service patch succeeds. First confirm Green truly receives traffic, Blue has drained, and the warm/cold decision is approved by the owner.

### 8.4. Rolling Back the Route to Blue

If Green fails and Blue remains data-compatible:

~~~bash
# Ensure Blue has enough Ready Pods before switching routes
kubectl -n demo-bg get deployment checkout-blue
kubectl -n demo-bg get pods -l app=checkout,color=blue

# Switch Service back to Blue
kubectl -n demo-bg patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"blue"}}}'

# Verify EndpointSlice and live requests
kubectl -n demo-bg get endpointslices \
  -l kubernetes.io/service-name=checkout
~~~

If Blue was scaled to 0, scale up and wait for readiness before changing the selector:

~~~bash
kubectl -n demo-bg scale deployment/checkout-blue --replicas=3
kubectl -n demo-bg rollout status deployment/checkout-blue --timeout=300s
~~~

Switch routes only after Blue is Ready, adequately sized, and data-compatible. Otherwise, hold in maintenance or apply a forward-fix per the incident runbook.

### 8.5. Scaling Down Blue After Warm Retention Expires

Once draining is complete, soak passes, and the owner agrees to transition to cold standby:

~~~bash
kubectl -n demo-bg scale deployment/checkout-blue --replicas=0
kubectl -n demo-bg get deployment checkout-blue
~~~

Scaling to 0 retains the Deployment, Pod template, and configured ReplicaSet history. This step is reversible by scaling back up if artifacts, configs, capacity, and data remain ready. However, rollback time will exceed warm standby.

Delete the Blue Deployment only after the rollback retention window expires and decommission approval is granted. Before deleting, archive the release manifest, image digest, versioned configs, and required verification evidence.

Example reclamation commands after the decommission gate is approved:

~~~bash
# Re-verify public Service still selects Green
kubectl -n demo-bg get service checkout -o yaml
kubectl -n demo-bg get endpointslices -l kubernetes.io/service-name=checkout

# Delete only Blue Deployment and Green's dedicated test Service
kubectl -n demo-bg delete deployment checkout-blue
kubectl -n demo-bg delete service checkout-green-test

# Confirm Green continues serving
kubectl -n demo-bg get deployment checkout-green
kubectl -n demo-bg get endpointslices -l kubernetes.io/service-name=checkout
~~~

This is a lab example. Before running in production, review all dependent resources and verify commands target only approved Blue/candidate resources. Do not delete the namespace or shared public Service in this step.

## 9. Reclaiming Resources on Cloud Platforms

With cloud load balancers, VM scale sets, container services, or managed deployments, exact steps vary by platform. General principles:

- Verify Blue targets no longer receive new requests.
- Wait for connection draining or deregistration delay to finish.
- Check session affinity, long-lived connections, and client retries.
- Stop background workers/schedulers per runbook.
- Retain Blue target groups, instances, or services at needed levels during the retention window.
- When moving to cold, lower desired capacity or stop compute while retaining images, configs, and rebuild specs.
- At decommission, delete targets, VMs/instances, network rules, IPs, temporary volumes, and auxiliary resources per a reviewed list.

Do not delete load balancer target groups or network rules before confirming no DNS records, webhooks, callbacks, or clients call Blue directly. If IPs or hostnames appear on partner allowlists, update and verify them before reclaiming.

## 10. Criteria for Moving from Warm to Cold

Do not scale down Blue based solely on elapsed time. Require concurrent technical and operational conditions.

### Warm-to-Cold Gate

| Gate | Required evidence | If unmet |
| --- | --- | --- |
| Traffic | New requests converged to Green; Blue receives no unexpected traffic | Keep Blue warm, investigate routes/clients |
| Drain | Active requests/connections/jobs finished or handed off | Continue draining |
| Green health | Replicas/targets Ready, no abnormal restarts | Hold and remediate faults |
| SLIs | Error rate, latency, saturation within thresholds throughout soak | HOLD, do not scale down |
| Business | Critical flows, batch/reconciliation, and data pass | Retain rollback capacity |
| Data compatibility | Rollback to Blue remains safe or forward-fix-only accepted | Do not claim rollback-ready; decide separately |
| Background work | Blue has no workers/schedulers causing side effects | Stop or transfer ownership |
| Observability | Dashboards, alerts, logs, and traces functioning | Restore observability first |
| Recovery | Blue can rebuild within RTO if moved to cold | Keep warm or add capacity |
| Approval | Service owner / release owner approves | Do not scale down |

If a mandatory gate fails, keep Blue at its selected resource level. If only certain Blue functions remain needed for reconciliation or data access, separate them from API-serving compute and document their purpose clearly.

## 11. Criteria for Full Decommission

Once Blue is cold and the retention window expires, require a final gate before deletion:

1. Green served stably across the observation window and required business cycles.
2. No open errors or incidents requiring Blue for investigation/recovery.
3. No traffic, connections, workers, schedulers, or integrations depend on Blue.
4. Data owner confirms migrations, backfills, and reconciliations passed.
5. Post-decommission backup/restore and recovery plans are defined.
6. Artifacts, image digests, manifests, configs, secret references, and release metadata are archived per policy.
7. Owner accepts that fast rollback to Blue is closed; alternative plans are clear.
8. Resource deletion list reviewed to avoid deleting shared data or shared resources.

### Resource Checklist to Review

| Resource group | Examples | Check before reclaiming |
| --- | --- | --- |
| Compute | Deployments, Pods, VMs, instance groups, autoscaling groups | No remaining requests/jobs; rebuild path known if needed |
| Routing | Services, target groups, listener rules, Ingress/Gateway routes | No dependent consumers or routes |
| Network | IPs, security groups, firewalls, DNS records | No allowlists/callbacks using old addresses |
| Storage | Volumes, caches, temporary object buckets | Required data backed up/migrated and owner confirmed |
| Identity | Service accounts, IAM roles, certificates, secrets | Do not delete permissions/secrets still used by Green or other systems |
| Observability | Dashboards, alerts, log streams, trace labels | Release evidence archived and needed monitoring kept |
| Automation | CronJobs, schedulers, pipelines, webhooks | No jobs that auto-restart Blue |

Not every resource carrying "Blue" in its name serves only Blue. Check dependencies and ownership before deleting; avoid deleting shared networking, secrets, or storage.

## 12. Sample Retention Policy for a Release

Policy can be recorded at the service level as follows:

| Field | Example value | Meaning |
| --- | --- | --- |
| Release ID | checkout-2026.11.30 | Release identifier |
| Blue version | v1 / old digest | Previous version |
| Green version | v2 / new digest | New version |
| T0 | 09:00 | Route switch initiated |
| T1 | 09:05 | Traffic converged on Green |
| T2 | 09:12 | Blue drain complete |
| Soak | 2 hours | Example minimum observation window |
| Business gate | End-of-day reconciliation | Business cycle that must pass |
| Warm retention | Until soak and business gate pass | Keep Blue running at sufficient capacity |
| Cold retention | Per service owner policy | Keep artifacts/configs, scale compute down |
| Decommission | After approval and retention expiry | Reclaim Blue |
| Rollback RTO | e.g., 10 minutes while warm | Recovery target |
| Owner | Service owner / release owner | Approver |

The timestamps in the table only illustrate how to record them. If reconciliation batch runs at end of day, 2 hours is insufficient to pass the business gate; Blue may need to remain warm until reconciliation passes or have a tested and approved cold-rollback plan.

### Decision Example

The checkout service switched to Green at 09:05. After 2 hours, error rate and latency are stable, yet transaction reconciliation runs at 23:00. The team evaluates three options:

- Keep Blue warm past reconciliation for fast rollback.
- Scale Blue to cold after proving rebuild within acceptable RTO, keeping artifacts/configs and ensuring data compatibility.
- If a migration rendered Blue incompatible, record that rollback to Blue is no longer available and require a forward-fix/restore plan prior to decommission.

The decision must rest on RTO, cost, data, and owner-accepted risk—not merely because a fixed number of hours elapsed.

## 13. Kubernetes Practice Lab: Switch to Green, Retain Blue, Then Reclaim

### Objective

- Deploy Blue and Green in parallel.
- Switch the Service to Green.
- Monitor traffic and drain Blue.
- Simulate rollback during the retention window.
- Transition Blue to cold standby and test scaling back up.
- Decommission only once gates pass.

### Lab Prerequisites

- Test Kubernetes cluster and `kubectl`.
- Namespace `demo-bg`.
- `v1`/`v2` images of a demo application.
- Two Deployments `checkout-blue` and `checkout-green`.
- Public Service `checkout` and internal Green-testing Service.
- `/readyz`, `/version` endpoints and per-version dashboards/logs.
- Never test deleting resources in production.

### Exercise A — Switch Traffic and Keep Blue Warm

1. Apply both Deployments and the Services from Section 8.
2. Confirm both Blue and Green have three Ready Pods.
3. Send requests via the public Service and confirm version `v1`.
4. Test Green via the internal test Service, confirm version `v2` and passing smoke tests.
5. Patch the public Service selector to Green.
6. Observe EndpointSlices, request logs, and metrics to confirm new traffic arrives at Green.
7. Confirm Blue receives no new requests; wait for required connections and tasks to drain.
8. Retain Blue at three replicas during the warm retention window.
9. Simulate a Green fault and switch the route back to Blue; confirm Blue is Ready and test data is compatible.

### Exercise B — Transition Blue to Cold Standby

1. Switch the route back to Green after confirming the lab rollback.
2. Monitor soak and record error rate, p95, restarts, and business checks.
3. Simulate a job or batch cycle; confirm Green results are accurate and Blue does not duplicate runs.
4. Once the warm-to-cold gate passes, scale Blue to 0.
5. Measure time to scale Blue back up, pull images if needed, wait for Ready, and smoke-test.
6. Compare cold RTO against the defined target.
7. Scale Blue back to 0 if the lab proceeds to test decommission.

### Exercise C — Controlled Decommission

1. Confirm retention expired and no errors require rollback.
2. Archive manifests, image digests, config versions, logs, and the release record.
3. Verify no routes, DNS, jobs, webhooks, or dependencies point to Blue.
4. Obtain simulated owner approval in the lab.
5. Delete the Blue Deployment and test Service only when no longer needed.
6. Confirm the public Service still selects Green and live requests work.
7. Record timestamps, reclaimed resources, and the post-decommission recovery plan.

### Lab Log

| Milestone | Blue replicas | Green replicas | Route | Outcome |
| --- | ---: | ---: | --- | --- |
| Baseline | 3 | 3 | Blue | v1 serving |
| Green validated | 3 | 3 | Blue | v2 tests pass |
| Switched | 3 | 3 | Green | Traffic converged |
| Drain complete | 3 | 3 | Green | Blue has zero requests/jobs |
| Warm retention | 3 | 3 | Green | Monitoring soak |
| Cold standby | 0 | 3 | Green | Rollback tested |
| Decommission | 0 / deleted | 3 | Green | Owner approved, route stable |

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Deleting Blue right when Service patch succeeds | Losing rollback path when late errors appear or connections are undrained | Verify traffic, drain, soak, and retention |
| Picking a fixed retention for all services | Missing batch/peak cycles or over-retaining resources | Tie duration to SLOs, RTO, and business cycles |
| Treating Blue Ready as safe rollback | Green schemas or data may be incompatible with Blue | Verify data compatibility and side effects |
| Keeping Blue workers/schedulers running | Duplicate jobs or message processing | Separate API from workers, enforce ownership and idempotency |
| Scaling Blue to 0 without testing rebuild | Cold rollback may exceed RTO or fail from lack of capacity | Rehearse scale-up and smoke tests |
| Relying on aggregated metrics | Green errors masked by historical data or other groups | Split metrics by version/cohort |
| Cutting Blue connections right after route switch | Long requests or transactions interrupted | Drain per timeouts and protocols |
| Reclaiming DNS/IPs/secrets without checking dependencies | Callbacks or external systems break | Review integrations, allowlists, and ownership |
| Deleting every resource named Blue | May delete shared storage/network/secrets | Review resource list and dependency graph |
| Confusing soak with rollback retention | Observation ends while lacking recovery capability | Manage the two milestones separately |

## 15. Knowledge Self-Check

1. Why is successfully switching a Service to Green insufficient reason to delete Blue?
2. Distinguish traffic propagation, drain window, soak window, and rollback retention window.
3. An API passed a 2-hour soak, yet daily reconciliation runs once a day. Can Blue be decommissioned immediately? What extra evidence is needed?
4. How do warm standby and cold standby differ in cost and RTO?
5. Why can Blue be Ready yet no longer be a valid rollback?
6. Which connections and tasks must drain or hand off before scaling down Blue?
7. If Green wrote a new schema Blue cannot read, which action fits better: routing back to Blue or forward-fix?
8. When should the rollback retention window start counting?
9. Before scaling Blue to 0, which gates must be checked?
10. Before deleting Blue completely, which resource groups must be reviewed?

**Reference check:** (1) remaining connections, jobs, late faults, and data compatibility; (2) route convergence, finishing active work, observing behavior, and keeping recovery capability respectively; (3) no, must pass reconciliation or have an alternative gate/recovery plan; (4) warm has ready capacity and fast rollback at higher cost, cold saves money but needs rebuild time; (5) new data/schema/events may be incompatible; (6) long requests, WebSockets/gRPC, queue consumers, crons, workers, schedulers; (7) forward-fix or an approved data-recovery plan; (8) from the defined and recorded traffic-convergence milestone; (9) traffic, drain, SLIs, business checks, data, background work, observability, recovery, and approval; (10) compute, routing, network, storage, identity, observability, and automation.

---

**Operational principle:** retain Blue long enough based on risk and RTO, not a default fixed number. Scale down only once Green is stable, old traffic and tasks have drained, data and business cycles are verified, and cold rollback has been evaluated. Decommission only after retention expires, artifacts/evidence are archived, and the owner approves closing the Blue rollback path.
