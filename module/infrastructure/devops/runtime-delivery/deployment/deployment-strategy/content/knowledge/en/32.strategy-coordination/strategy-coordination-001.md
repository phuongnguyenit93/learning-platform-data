# Combining Blue-Green with Canary Before Full Traffic Cutover

> **Lesson scope:** Deployment strategy coordination in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides using Blue-Green to prepare two independent environments and using Canary to shift traffic incrementally to the Green environment before a full cutover. Learners practice preparing a candidate, running isolated checks, routing by percentage, observing health/business metrics, ramping traffic by gates, keeping Blue as a fallback path, and executing safe rollback/roll-forward on Kubernetes or cloud.

## 1. Why combine Blue-Green with Canary?

Blue-Green and Canary solve two different aspects of a release:

- **Blue-Green** organizes two environments or two pools capable of serving the same application. Blue is the current stable version; Green is the new version prepared in parallel.
- **Canary** defines how to expose the new version to production traffic in small steps, observe the results, and only then increase the percentage.

When combined, Green is deployed and tested first while Blue continues serving. Then the routing layer sends a small percentage of requests to Green, for example 5%. If the gates pass, the percentage increases gradually to 10%, 25%, 50%, and finally 100%. Blue is still retained during the rollback window so it can receive traffic again if Green exhibits a regression.

~~~text
                    Production traffic
                           |
                           v
                  Load Balancer / Gateway
                           |
                   Weighted routing
                     /           \
                    /             \
             Blue environment   Green environment
              stable version    candidate version
                  95%                 5%
                    |                 |
                    +--------+--------+
                             |
                     Versioned telemetry
                             |
                 Health + business guardrails
                             |
                  Hold / Promote / Roll back
~~~

Combining both strategies reduces the blast radius in the initial phase while keeping a stable environment ready for failback. In return, the organization must operate two pools in parallel, manage routing intentionally, and ensure data compatibility between versions.

## 2. Distinguishing Blue-Green topology and Canary policy

Blue-Green and Canary should not be treated as two names for the same technique.

| Aspect | Blue-Green | Canary |
| --- | --- | --- |
| Primary question | Which environments are ready to serve? | How much traffic does the new version receive, and when does it increase? |
| Components | Blue pool and Green pool | Stable and candidate traffic share |
| Testing timing | Green can be tested separately before production traffic | Candidate is observed while receiving a portion of traffic |
| Routing | Cutover between two pools | Stepwise weighted routing |
| Rollback | Route back to the retained Blue pool | Reduce candidate weight to 0 or a safe level |
| Cost | May require two environments coexisting | Depends on candidate placement and capacity |
| Primary risk | Two environments incompatible in state/config | Small candidate sample or unrepresentative routing |

Blue-Green can use a single cutover from Blue to Green. Canary can use the same pool and a routing policy without needing two full environments. When combined, Blue-Green provides the two pools; Canary is the method for shifting traffic from Blue to Green.

To place this choice within the full set of deployment strategies:

| Strategy | Downtime | Resources | Blast radius and rollback |
| --- | --- | --- | --- |
| Recreate | May incur downtime while replacing all instances | Lower because two application pools are not kept | Simple, but recovery time depends on restart; rollback may require redeploying the old version |
| Rolling Update | Often reduces downtime if enough healthy replicas remain | Requires surge/headroom while two versions coexist | Replaced in batches; rollback via rollout revision, requires mixed-version compatibility |
| Blue-Green cutover | Low if Green is ready and routing switches quickly | Higher due to preparing two environments | Fast cutover, Blue can be kept as a failback target; larger blast radius if switching 100% immediately |
| Blue-Green + Canary | Reduces initial risk by increasing traffic in increments | High due to two pools and overlap/rollback window | Candidate receives only a portion of traffic initially; requires clear routing, metrics, and rollback window |

### 2.1. Conceptual sequence

1. Blue continues receiving all traffic.
2. Provision Green from the new artifact/config.
3. Verify Green via a private route, tagged URL, or test endpoint.
4. Shift a portion of production traffic to Green.
5. Observe and increase weight according to quality gates.
6. Shift 100% of traffic to Green.
7. Keep Blue during the rollback window.
8. Retire Blue when completion criteria are met.

### 2.2. When is combining not necessary?

If a release is very small, low-risk, and easy to roll back, a Rolling Update or Blue-Green cutover may suffice. If two pools cannot be maintained due to cost/capacity, Canary on a single fleet with surge capacity or version-based routing can be used. Choose the approach based on availability, blast radius, data, RTO, and observability capabilities.

## 3. Dual-environment model and traffic flow

A basic design has the following components:

- **Blue:** currently serving version, with health and baseline metrics.
- **Green:** candidate provisioned from an immutable artifact.
- **Routing layer:** Load Balancer, API Gateway, service mesh, or edge proxy.
- **Release controller/pipeline:** sets traffic weight and checks gates.
- **Observability:** distinguishes requests handled by Blue versus Green.
- **Shared state:** database, cache, queue, object storage, and external services.
- **Rollback plan:** conditions for returning traffic to Blue and how to handle generated state.

~~~text
                         Release pipeline
                                |
                       Deploy Green candidate
                                |
                   Preflight / warm-up / smoke
                                |
                                v
Client ---> Gateway / Load Balancer <--- Metrics
                    |
             +------+------+
             |             |
          Blue pool     Green pool
          release A     release B
             |             |
             +------+------+
                    |
           Shared DB / Cache / Queue
                    |
           Events / audit / side effects
~~~

The two pools can share a database or use separate state with replication. Sharing avoids duplicating stateful infrastructure but requires schema/event compatibility. Separating increases isolation but introduces synchronization, consistency, write ownership, and cost challenges.

### 3.1. Define ownership for each component

Before release, document clearly:

- Who manages Blue/Green resources?
- Is routing weight controlled at the gateway, service mesh, or provider?
- Which pipeline has permission to change weight?
- Is database migration executed by a separate job or at application startup?
- Which workers/queue consumers are active?
- Who has authority to decide promote, hold, or roll back?
- Who confirms the conditions to retire Blue are met?

Do not allow two pipelines or operators to change the traffic weight of the same service concurrently without concurrency control.

## 4. End-to-end combined release process

A release is typically divided into phases:

### Phase A — Preparation

- Lock the commit and build the artifact.
- Scan/test, record the image digest or package checksum.
- Prepare config revisions and secret references.
- Verify schema, event, and cache compatibility.
- Define traffic steps, sample size, observation window, and stop conditions.
- Confirm capacity, quota, and rollback target.

### Phase B — Create Green

- Provision the Green pool.
- Bootstrap runtime and agents.
- Deploy the exact artifact digest.
- Run preflight, readiness, and warm-up.
- Verify dependencies and safe synthetic transactions.
- Confirm Green can handle the expected traffic.

### Phase C — Canary

- Set a small initial weight.
- Monitor candidate compared to Blue.
- Hold the percentage if time or sample size is insufficient.
- Increase weight when operational and business gates pass.
- Stop immediately when a safety guardrail fails.

### Phase D — Cutover and rollback retention

- Set Green to 100%, Blue to 0% for new traffic.
- Wait for old connections/requests to drain per policy.
- Verify new requests are routed to Green.
- Keep Blue for the duration of the rollback window.
- Retire Blue only after sufficient evidence and approval.

~~~text
Build / scan / approve
          |
          v
Provision Green (0% production)
          |
          v
Preflight + warm-up + smoke
          |
          v
Canary 1-5%
          |
          v
Observe health + business signals
          |
       +--+--------------------+
       |                       |
     Gate fail              Gate pass
       |                       |
       v                       v
Blue 100% / Green 0%       Increase weight
       |                       |
   Investigate             10% -> 25%
                               |
                           Observe
                               |
                           50% -> 100%
                               |
                         Keep Blue reserve
                               |
                         Retire after window
~~~

Percentages are illustrative examples. A payment service may require smaller steps and stricter gates; a mostly stateless service may ramp faster once sufficient evidence is gathered.

## 5. Choosing the traffic routing layer

Traffic can be split at multiple layers. You must identify the exact layer deciding whether a request goes to Blue or Green.

| Layer | Implementation | What to verify |
| --- | --- | --- |
| Cloud Load Balancer | Weighted target groups/backends | Weight semantics, health checks, connection draining |
| API Gateway | Stage/route canary or integration weight | Request ratio, retries, auth, and caching |
| Service mesh | Weighted route between subsets/versions | Sidecar, subset labels, mTLS, and telemetry |
| Kubernetes Gateway/Ingress | Controller-specific traffic policy | Capabilities depend on implementation |
| DNS | Weighted records | DNS cache/TTL, resolver behavior; unsuitable for instant cutover |
| Application router | Header/cookie/cohort routing | Session affinity, trust boundary, and fallback |

Do not assume a standard Kubernetes Service natively supports weighted traffic between two Deployments. A standard Service selector matches a set of Pods by label; splitting traffic by version requires controller/gateway/service mesh support or a separate routing layer.

### 5.1. Choose a primary control layer

If the API Gateway splits 10% of traffic to Green and the internal service mesh splits another 10% to a different subset, the actual ratio may not be what operators expect. Diagram the full path and record weights at each layer.

### 5.2. Request-based or connection-based routing?

Some systems apply weights per HTTP request; others decide at the connection, session, or backend selection level. For WebSocket, gRPC streams, and long-lived connections, changing weight may only affect new connections. Drain old connections and check propagation time before evaluating the traffic split.

## 6. Weighted routing example on Kubernetes with Istio

The example below assumes the cluster has Istio installed, workloads have appropriate sidecars, and a shared Kubernetes Service named `checkout` selects Pods from both Blue and Green. The `track` label distinguishes the two subsets.

DestinationRule declares the two subsets:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout.production.svc.cluster.local
  subsets:
    - name: blue
      labels:
        track: blue
    - name: green
      labels:
        track: green
~~~

VirtualService starts with Blue 95% and Green 5%:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout.example.com
  gateways:
    - checkout-gateway
  http:
    - route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: blue
            port:
              number: 8080
          weight: 95
        - destination:
            host: checkout.production.svc.cluster.local
            subset: green
            port:
              number: 8080
          weight: 5
~~~

The Pod template of the Blue Deployment needs label `track: blue`; Green needs `track: green`. The Kubernetes Service selects both pools using label `app: checkout`. Istio uses DestinationRule subsets to select the version. Gateway, host, port, namespace, and mTLS configuration must match the actual cluster.

### 6.1. Increasing weight

When gates pass, update the VirtualService in increments:

| Phase | Blue | Green |
| --- | ---: | ---: |
| Isolated candidate testing | 100% | 0% |
| Canary 1 | 95% | 5% |
| Canary 2 | 90% | 10% |
| Canary 3 | 75% | 25% |
| Canary 4 | 50% | 50% |
| Cutover | 0% | 100% |

After each update, read back the routing state applied by the controller and verify actual requests per version. Do not rely solely on the committed YAML file.

### 6.2. Limitations of the example

Istio is one illustrative option. If using Gateway API, an Ingress controller, a cloud load balancer, or another service mesh, configuration and semantics may differ. Check the implementation documentation and test routing behavior before production. A Kubernetes Service does not natively understand the weights above.

## 7. Preparing Green before receiving production traffic

Green must be deployed as an independently verifiable candidate:

- Artifact digest/version matches the release record.
- Config and secret references match the environment.
- IAM/workload identity has only necessary permissions.
- Network, DNS, TLS, and dependencies work properly.
- Database/event/cache contracts are compatible with Blue.
- Startup, readiness, and warm-up are complete.
- Synthetic tests without real side effects pass.
- Metrics/logs/traces include release and track metadata.
- Capacity is sufficient for the traffic expected in the next step.

Do not place Green into routing merely because the process opened a port. Readiness must reflect the ability to serve real requests.

### 7.1. Testing the candidate via a private route

Before production canary, you can use an internal hostname, tagged revision URL, or test-only route. Run smoke tests across the same network path and auth policy that production will use, but do not allow test requests to create real orders or payments.

### 7.2. Warm-up and cold start

If Green scales from zero or was just created, initial requests may be slow due to image pull, runtime initialization, caches, and connection pools. Warm up before canary or maintain an appropriate minimum capacity. Account for warm instance cost and quota.

## 8. Choosing traffic steps and observation windows

Small traffic percentages reduce blast radius, but samples accumulate slowly. Larger percentages gather evidence faster but increase impact if the candidate fails.

Example of a service receiving 10,000 requests per hour:

| Green weight | Expected requests per hour |
| ---: | ---: |
| 1% | 100 |
| 5% | 500 |
| 10% | 1,000 |
| 25% | 2,500 |
| 50% | 5,000 |

These are expectations, not exact request counts. Traffic varies by route, region, peak hours, and connection reuse.

### 8.1. Two conditions before promoting

- **Minimum observation time:** long enough to cover startup, cache warm-up, traffic peaks, batch/cron jobs, or business journeys that must be verified.
- **Minimum sample size:** enough valid requests/transactions to evaluate errors, latency, and business outcomes.

Do not promote simply because 10 minutes have passed if Green has only received 15 requests. Do not promote simply because the sample is large if the required batch cycle has not yet occurred.

### 8.2. Choosing steps by risk level

- Stateless changes with minimal behavior change: larger steps may be used after preflight.
- Auth/payment/data path: start small with strict guardrails.
- Low traffic: hold canary longer or supplement with synthetic/load tests.
- Heavy requests: evaluate concurrency and downstream load, not just request percentage.
- Multi-region: can canary per cell/region before expanding further.

### 8.3. Zero samples does not mean zero errors

If Green has not received requests, an error metric of 0 is not a PASS. The status must be no-data/inconclusive. Hold the weight, generate appropriate test traffic, or wait for sufficient samples.

## 9. Quality gates comparing Green to Blue

Define gates before release to avoid subjective decisions.

| Signal | Comparison method | Action on regression |
| --- | --- | --- |
| HTTP 5xx/error ratio | Green vs. Blue and baseline | Hold or set Green to 0% |
| p95/p99 latency | Same route, region, and time window | Stop increasing weight |
| Timeout/retry | By version and dependency | Investigate retry amplification |
| CPU/memory/concurrency | Per pool | Scale or reduce traffic |
| Database errors/pool | By version and total DB load | Stop if impacting dependency |
| Queue lag/DLQ | By consumer version | Pause consumer or roll back per contract |
| Authentication/authorization | By route and version | Stop immediately on any bypass |
| Business success | Checkout/order/payment outcome | Stop if invariant is violated |
| Duplicate side effects | Order, payment, reservation, event | Stop immediately and reconcile |
| Security signal | Relevant detection/advisory | Escalate per incident policy |

### 9.1. Compare candidate with stable in the same time window

Do not compare Green during off-peak hours with Blue during peak hours. Use the same time window, route, region, request mix, and client type. Distinguish changes caused by traffic composition from version regressions.

### 9.2. Use numerator and denominator

Dashboards must show request counts and error counts alongside rates. 0% errors across 20 requests does not carry the same meaning as 0% across 20,000 requests. For business metrics, use the proper unit of analysis such as order, payment intent, or tenant.

### 9.3. Safety guardrails have authority to stop immediately

Duplicate payments, authorization bypass, data corruption, or data exposure require stopping the canary immediately. Do not wait for sufficient samples or observation windows when there is evidence of a severe incident.

## 10. Observing the right pool and version

Every log/metric/trace must indicate whether the request was handled by Blue or Green.

Suggested metadata:

- service;
- release ID;
- application version;
- artifact digest reference;
- deployment color/track;
- environment;
- region/cell;
- route/operation;
- tenant cohort or experiment variant when appropriate.

Metrics to monitor:

- request count per track;
- errors/timeouts/retries;
- p50/p95/p99 latency;
- CPU/memory/network/disk;
- active connections and concurrency;
- database pool usage;
- cache hit/miss;
- queue lag/retry/DLQ;
- business success/failure;
- cost per pool.

Do not use user ID, session ID, request ID, or trace ID as high-cardinality metric labels. Keep detailed identifiers in logs/traces per policy.

### 10.1. Avoid aggregate metrics hiding Green errors

If Blue takes 95% of traffic and is stable, the overall error rate may still look good even while Green is failing heavily. Dashboards need to split by track and display stable/candidate side by side. Alerts must be based on candidate metrics alongside safety thresholds.

### 10.2. Monitor actual routing

Compare configured weights with actual request counts. If configured at 5% but Green receives 20%, check connection affinity, overlapping route rules, retries, traffic sources, and how the provider defines weights.

## 11. Capacity planning and dual-pool cost

Blue-Green combined with Canary requires calculating capacity for both pools. Green must be able to handle the current step's traffic and have a plan to scale to 100% upon promotion.

Before starting, verify:

- Blue is handling current production load.
- Green has minimum capacity to receive canary traffic.
- Green can scale to full traffic at cutover.
- Database/cache/queue can withstand the combined load of both versions.
- Max replicas/instances, quota, and IP capacity are sufficient.
- There is headroom for retries, bursts, and failback.
- Autoscaling policies do not introduce cold-start/scale lag exceeding RTO.

### 11.1. Do not infer CPU from traffic weight

5% of requests does not necessarily mean 5% CPU. Green may handle heavier routes or generate more downstream calls. Monitor request mix, duration, payload, concurrency, and dependency amplification.

### 11.2. Blue after cutover

After Green reaches 100%, Blue can be kept as:

- **Hot reserve:** maintain near/full capacity for fast failback.
- **Warm reserve:** maintain partial capacity and prove scale-up meets RTO.
- **Cold reserve:** retain necessary artifacts/config/data while compute scales to 0; longer RTO.

Choose based on RTO, quota, cold-start, warm-up, and cost. Do not retire Blue immediately after cutover if the rollback window has not ended.

### 11.3. Calculate cost by phase

Incremental cost comes from Green during overlap, Blue reserve after cutover, routing, telemetry, network, database headroom, and stateful dependencies. Do not assume every component doubles; distinguish shared resources from duplicated resources.

## 12. Database compatibility when two pools run concurrently

During Canary, both Blue and Green serve requests and may read/write the database simultaneously. If Green introduces incompatible schema changes, routing traffic back to Blue may cause the old version to fail.

Use the Expand–Migrate–Contract strategy:

1. **Expand:** add new columns/tables/indexes in a backward-compatible manner.
2. **Deploy compatible code:** both Blue and Green can read the transitional schema state.
3. **Migrate/backfill:** migrate data in checkpointed batches.
4. **Switch behavior:** Green uses the new schema/fields after verification.
5. **Observe:** verify data and queries.
6. **Contract:** drop old fields only after Blue is no longer a rollback target and the retention window has closed.

Do not run destructive migrations before confirming no old version still needs to access the data.

### 12.1. Blue-Green does not automatically create database isolation

Two application pools can share one database. If separate databases are needed, you must design replication, write ownership, consistency, conflict resolution, and cutover. Do not assume two independent write sets can be merged.

### 12.2. Application rollback is not data rollback

Shifting traffic back to Blue does not delete records written by Green. Do not run down migrations blindly. Reconcile data, events, and external side effects before deciding on compensation or forward migration.

## 13. Queues, background jobs, and external side effects

HTTP routing can set Green to 0%, yet Green workers may still run queues or cron jobs. Manage separately:

- Consumer groups and worker versions.
- Event schema backward compatibility.
- Idempotency keys and inbox/deduplication.
- Outbox event IDs and replay behavior.
- Job ownership/leases.
- Scheduled job leader or singleton locks.
- Retry/DLQ and message visibility timeouts.
- Payment, email, webhook, and provisioning side effects.

If Blue and Green consume from the same queue, determine whether this is intentional active-active or if only one pool is allowed to consume. On rollback, pause/drain Green consumers per policy and ensure Blue can read events already emitted.

### 13.1. Cross-version idempotency

An initial request may be handled by Green, while its retry goes to Blue. Both versions need to use the same business operation ID and idempotency store/contract. Do not embed color/version into keys in a way that turns the same operation into two distinct keys.

### 13.2. Do not roll back side effects by changing routes

A captured payment or sent webhook does not disappear when Green goes to 0%. Reconcile with providers/consumers and use audited compensation if necessary.

## 14. Session affinity and long-lived connections

Weighted routing may distribute by request or by connection. If a user sends multiple requests, they may hit both Blue and Green. This affects:

- Sessions stored in local memory.
- Cache formats.
- Token/cookie schemas.
- WebSocket/gRPC streams.
- Multipart uploads and long-running requests.
- Multi-step stateful workflows.

Prefer a shared session store and backward-compatible formats. If sticky routing is needed, define the assignment unit, TTL, failover behavior, and risk of uneven distribution. Sticky sessions do not replace compatibility.

During cutover or rollback, use connection draining so in-flight requests complete within a grace period. Monitor connection resets and retried requests.

## 15. Rolling back from Green to Blue

Traffic rollback is the action of routing new requests back to the stable pool. Basic procedure:

1. Stop increasing weights and preserve release evidence.
2. Confirm Blue is still healthy and has capacity.
3. Set Green weight to 0% and Blue to 100% per routing policy.
4. Read back routing state at the provider/controller.
5. Verify new requests reach Blue.
6. Drain connections/in-flight requests on Green.
7. Pause Green workers/cron jobs if they create side effects.
8. Reconcile database, queues, and external operations.
9. Keep Green for investigation; do not delete evidence.
10. Open an incident/change record and decide on a forward fix.

### 15.1. Rollback time

RTO must include detection, decision, route update, propagation, connection drain, and business flow verification. If Blue was scaled down, add scale-up, startup, and warm-up time.

### 15.2. When routing back to Blue is not possible

Do not route back to Blue if:

- Blue has an unmitigated security vulnerability.
- Green has written schemas/events that Blue cannot read.
- Blue config/secrets/certificates have expired.
- Blue capacity is insufficient and cannot scale within RTO.
- Blue has a similar regression or failing dependency.

In that case, keep traffic on a safe path, disable features, deploy a forward fix, or apply an adapter. Do not choose rollback merely because the routing operation is easy to execute.

## 16. RTO, RPO, and rollback window

Set clear recovery objectives:

- **RTO:** maximum time to return the service to a safe serving state, including detection, decision, routing/scaling, warm-up, draining, and verification.
- **RPO:** acceptable business data loss. For committed writes, prefer retaining and reconciling rather than deleting.
- **Rollback window:** duration Blue is kept after cutover to detect delayed failures and retain failback capability.

The rollback window must cover peak traffic, batch/cron jobs, queue processing, billing/reconciliation, and relevant business journeys. Combine minimum observation time with minimum sample size.

If Green has received 100% for only 5 minutes and has not yet passed the nightly batch job, it may not yet qualify to retire Blue. If the service is stateless, samples are large, and peak has passed, the window can be shorter per policy.

## 17. Automating traffic progression

A release controller can drive the weight steps:

~~~text
weights = [5, 10, 25, 50, 100]

for each weight:
    set_green_weight(weight)
    verify_routing_config_applied()
    wait_for_minimum_observation_window()

    if critical_safety_guardrail_failed:
        set_green_weight(0)
        set_blue_weight(100)
        verify_blue_serving()
        stop_release()

    if sample_size_is_insufficient:
        hold_current_weight()
        continue_observing()

    if operational_and_business_gates_pass:
        continue_to_next_weight()
    else:
        hold_or_rollback()
        stop_release()
~~~

This is illustrative pseudocode. Real integration must handle provider API timeouts, eventual consistency, operation IDs, retries, and the `UNKNOWN` state.

### 17.1. Set absolute weights

Use commands like "Green = 10%" rather than "increase by 5%". If the pipeline retries, setting absolute values is easily idempotent and avoids unintentionally increasing weight multiple times.

### 17.2. Serialize releases

Only one release controller may control weights for the same service/environment at a time. Use a concurrency lock/lease and record the release ID. If the runner loses connection, reconcile routing state before continuing.

### 17.3. Pause/resume

You can pause at a weight when samples are insufficient or awaiting approval. Resuming must verify candidate digest, config revision, approval, Blue health, routing state, and the concurrency lock before increasing further.

## 18. Security and access control across two environments

Blue and Green require clear identity/config controls:

- Workload identity and IAM roles with least privilege.
- Environment-specific secret references with a rotation policy.
- Do not copy production secrets into a test pool unnecessarily.
- Network policies and firewalls restrict access paths.
- Green has the same security baseline as Blue.
- Artifact digest/signature/provenance are verified.
- Management endpoints and debug routes are not public.
- Audit who changes routing weights, promotes, rolls back, or retires a pool.
- Do not let Green access production data beyond required permissions.

During dual-run, both versions can create side effects. Apply the same idempotency, audit, and data access policies.

## 19. Multi-region and multi-cell

For multi-region/cell systems, you do not need to enable canary globally all at once. You can:

1. Deploy Green in a low-risk cell/region.
2. Verify the candidate via a private route.
3. Canary a portion of traffic in that cell.
4. Observe dependencies and cross-region behavior.
5. Expand to the next cell.
6. Finally, increase traffic in remaining regions.

Determine database replication, session routing, regional quotas, data residency, and failover. A healthy Green in region A does not prove it works properly in region B with different networks/dependencies.

If a region fails, whether to route back to Blue in the same region or shift to Blue in another region must be defined upfront. Do not assume Blue-Green within one region automatically provides multi-region disaster recovery.

## 20. Combined Blue-Green and Canary runbook

### Before release

- Lock release ID, commit, artifact digest, and config revision.
- Identify stable Blue and candidate Green.
- Verify database/event/cache/session compatibility.
- Select the routing layer and verify weight semantics.
- Define traffic steps, minimum time/sample, and guardrails.
- Confirm Green capacity and Blue rollback reserve.
- Check quotas, connection limits, and downstream capacity.
- Confirm worker/cron ownership.
- Document rollback/forward plan, RTO/RPO, and owner.

### During candidate preparation

1. Provision Green.
2. Bootstrap and deploy artifact.
3. Preflight config, secrets, network, and dependencies.
4. Warm up caches, pools, and runtime.
5. Run smoke/synthetic tests via private route.
6. Confirm target health is stable.
7. Verify telemetry by release/track.

### During Canary

1. Set the initial Green weight.
2. Verify routing has been applied.
3. Monitor Blue and Green separately.
4. Check numerator/denominator, samples, and business metrics.
5. Hold when evidence is insufficient.
6. Stop immediately when a safety guardrail fails.
7. Promote according to approved increments.

### After cutover

- Set Green to 100%, Blue to 0% for new traffic.
- Drain connections and in-flight requests.
- Monitor async worker/event paths.
- Keep Blue for the rollback window.
- Verify SLIs, business invariants, and data reconciliation.
- Retire Blue once gates and owner approval are met.

### On rollback

- Stop traffic progression.
- Verify Blue health/capacity/compatibility.
- Set Blue to 100%, Green to 0%.
- Verify routes and actual requests.
- Drain Green and handle background work.
- Reconcile side effects/data.
- Preserve Green evidence for investigation.
- Choose a forward fix if Blue is no longer safe.

## 21. Lab exercise: Canary on Green before full cutover

### Objectives

- Create stable Blue and candidate Green.
- Verify Green separately before production traffic.
- Split traffic by weight.
- Compare metrics by version.
- Increase weight when quality gates pass.
- Roll back traffic and check side effects.
- Determine when Blue can be retired.

### Lab prerequisites

- Kubernetes sandbox with Istio or a cloud Load Balancer supporting weighted routing.
- Two `checkout` Deployments: Blue and Green.
- Service/gateway routing to both pools.
- Sandbox database/cache/queue with compatible schema.
- Metrics/logs dashboard broken down by track.
- Synthetic tests capable of generating safe requests.
- Do not use production credentials or real customer data.

### Lab A — Prepare both pools

1. Deploy Blue from the stable release.
2. Record artifact digest, config revision, and Pod/instance count.
3. Deploy Green from the candidate digest.
4. Check readiness, dependencies, and warm-up.
5. Run smoke tests via private route.
6. Confirm Green is not yet receiving production traffic.
7. Verify Green capacity can scale to expected levels.

### Lab B — Canary 5%

1. Set Blue 95%, Green 5%.
2. Send representative traffic by route/region.
3. Observe request counts, errors, p95/p99, and resources.
4. Compare Green against Blue in the same time window.
5. Verify sample size and business success.
6. If samples are insufficient, hold weight; do not promote.

### Lab C — Promote by gates

1. Increase Green to 10%.
2. Wait out the observation window and check gates.
3. Increase to 25%, then 50% when passing.
4. Verify routing state and actual traffic at each step.
5. Increase to 100% after final gates pass.
6. Keep Blue in reserve for the rollback window.

### Lab D — Rollback drill

1. While at Green 25%, simulate latency or errors exceeding thresholds.
2. Trigger the stop condition.
3. Set Green 0%, Blue 100%.
4. Verify new requests return to Blue.
5. Drain Green connections.
6. Pause Green workers if present.
7. Reconcile database, events, and side effects.
8. Record time from alert to recovery.

### Lab E — Data compatibility and retirement

1. Have Green write a record compatible with Blue.
2. Route retries to Blue and verify Blue can read the record.
3. Simulate an incompatible schema change in the lab.
4. Confirm rollback is not performed blindly.
5. Apply an adapter/forward fix or compatible migration.
6. Check batch/queue and business metrics.
7. Retire Blue only after rollback window and approval pass.

### Lab log

| Phase | Blue weight | Green weight | Gate | Decision |
| --- | ---: | ---: | --- | --- |
| Candidate test | 100% | 0% | Preflight/smoke | Ready |
| Canary 1 | 95% | 5% | Sample + health | Hold/continue |
| Canary 2 | 90% | 10% | Operational metrics | Continue |
| Canary 3 | 75% | 25% | Business guardrails | Continue |
| Canary 4 | 50% | 50% | Capacity + data | Continue |
| Cutover | 0% | 100% | All gates | Keep Blue reserve |
| Rollback drill | 100% | 0% | Recovery verification | Stable |
| Retire | 0% | 100% | Window + approval | Remove Blue |

Percentages and outcomes in the table are examples. Record release ID, digest, config revision, routing config, request counts, metric window, provider/controller operation ID, and timestamp.

## 22. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating Blue-Green and Canary as the same concept | Fails to clearly define topology and traffic policy | Separate environments from exposure strategy |
| Sending traffic to Green before preflight | Startup/config errors impact users | Private smoke, readiness, and warm-up |
| Using default Kubernetes Service to split weights | Routing does not behave as expected | Use a controller/gateway/mesh supporting weighted routing |
| Not identifying the primary routing layer | Multiple weight layers produce unpredictable ratios | Map the request path and measure at each layer |
| Looking only at aggregate metrics | Blue hides Green errors | Segment by track/version |
| Promoting with too small a sample | Conclusions lack evidence | Minimum time and sample gates |
| 5% traffic but candidate lacks capacity | Throttling/latency and downstream overload | Capacity plan based on request mix |
| Routing 100% and deleting Blue immediately | Loss of failback path | Keep Blue during rollback window |
| Blue cannot read data written by Green | Application rollback causes data errors | Expand–Migrate–Contract and compatibility tests |
| HTTP traffic at 0% but Green workers keep running | Side effects continue after rollback | Pause/drain consumers, cron, and jobs |
| Sticky sessions keep traffic on Green longer | Canary weight does not reflect actual requests | Verify affinity and connection semantics |
| Two pipelines changing weight simultaneously | Releases overwrite routing | Concurrency lock and absolute weight setting |
| Treating 0 errors with no traffic as PASS | False confidence | No-data/inconclusive state |
| Ignoring quotas/connection limits | Green or Blue fails to scale in time | Preflight quotas and dependency headroom |
| Retiring Blue before the batch/queue window | Misses delayed errors or loses consumers | Rollback window aligned with business cycles |
| Rolling back to Blue even when Blue is no longer safe | Reintroduces vulnerability or bad config | Forward fix/containment when needed |

## 23. Knowledge self-check

1. Which two different aspects do Blue-Green and Canary solve?
2. Why does Green need to be provisioned and checked before receiving production traffic?
3. At which layer must traffic splitting be implemented, and what needs to be verified?
4. Why does a default Kubernetes Service not automatically provide weighted routing?
5. How does minimum observation time differ from minimum sample size?
6. Why must metrics be segmented by Blue/Green?
7. Why does 5% traffic not equal 5% CPU or capacity?
8. Why does Blue need to be retained during a rollback window after Green reaches 100%?
9. What can happen if Green writes a schema that Blue cannot read?
10. Why does routing Green to 0% not stop workers or queue consumers?
11. How do session affinity and long-lived connections affect Canary?
12. What conditions make rolling back to Blue impossible?
13. What steps must RTO include during failback?
14. When is it safe to retire Blue?
15. Why is a concurrency lock needed when automatically increasing traffic weights?

**Reference answers:** (1) Blue-Green is a dual-environment topology, Canary is an incremental exposure policy; (2) to catch config/dependency/startup errors before user traffic; (3) LB/gateway/mesh/provider supporting weighted routing, verifying semantics and actual traffic; (4) Service selectors pick Pods by label and lack per-version weights; (5) one is observation duration, the other is valid sample count; (6) aggregates can mask regressions in the candidate; (7) request mix, duration, and downstream calls differ; (8) a failback path is needed when delayed errors appear; (9) Blue may fail to read state and rollback will break; (10) worker/event paths are independent of HTTP routing; (11) requests from the same user may split across versions or old connections retain old weights; (12) vulnerable Blue, incompatible data/config, expired secrets, or insufficient capacity; (13) detect, decide, route/scale, startup/warm-up, drain, and verify; (14) rollback window elapsed, sufficient sample/time, data/queues reconciled, and owner approval; (15) to avoid two release controllers overwriting routing state.

---

**Operational principle:** use Blue-Green to keep a stable environment and a Green candidate ready; use Canary to limit and gradually ramp traffic to Green based on evidence. Only promote when health, business, capacity, and data compatibility gates pass; keep Blue according to RTO/rollback window; and retire only after verifying all required requests, workers, data, and side effects.
