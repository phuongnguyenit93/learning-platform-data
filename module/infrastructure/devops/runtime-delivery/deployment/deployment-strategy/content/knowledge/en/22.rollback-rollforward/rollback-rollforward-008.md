# Verifying Service Recovery Instead of Only Checking Command Completion

**Chapter: Rollback and Roll-forward**

This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, where learners compare Recreate, Rolling Update, Blue-Green, and Canary, and practice traffic shifting, health checks, release observation, data compatibility, and rolling back on Kubernetes or cloud.

When a deployment fails, the pipeline might report that the rollback command exited cleanly, the Deployment might show rollout complete, or the load balancer might mark the old targets Healthy. Those signals confirm only part of the orchestration step. They do not prove users can reach the service, transactions complete accurately, data is intact, queues are draining normally, or all regions have converged.

**Rollback command completed does not mean service recovered.** Recovery must be verified across multiple layers: release and routing state, actual traffic, SLIs/SLOs, synthetic transactions, data correctness, dependencies, background jobs, and regional behavior. Close an incident only with sufficiently fresh, broad-coverage evidence holding steady over a defined observation window.

## 1. Distinguishing rollback execution from recovery outcome

Rollback is the action of reverting code, configuration, images, routing, or workloads to a prior state. Roll-forward is the action of releasing a fix or compatible change to bring the system back to proper operation.

Either action can finish at the control plane while the service remains broken:

- Pipeline returns exit code 0, yet traffic still hits the Candidate.
- Deployment runs the old image, yet some Pods are not Ready or still handle requests on old connections.
- Blue receives traffic again, yet the database was mutated by Green.
- Canary weight is set to 0, yet Candidate workers keep consuming messages.
- Pods are Ready, yet the payment provider or database is still failing.
- Error rate drops only because traffic is blocked, not because requests succeed.
- Queue depth drops because messages were purged or dead-lettered erroneously, not processed successfully.
- One region rolled back while another still runs the faulty release.

Therefore, track each layer separately:

| Layer | Verification question |
|---|---|
| Command/pipeline | Did the operation execute and finish cleanly? |
| Control plane | Have desired release, config, and rollout state reverted to target? |
| Data plane | Have proxies, Services, LBs, and worker ownership switched properly? |
| User-facing service | Can users complete business workflows successfully? |
| Data integrity | Are transactions, schemas, and records consistent? |
| Dependencies | Are databases, caches, brokers, and providers within thresholds? |
| Regional state | Have all mandatory regions/clusters converged? |
| Stability | Do metrics hold steady long enough? |

## 2. Defining a Recovery Contract before rolling back

A Recovery Contract is the set of evidence and criteria required to declare a service recovered. Define it per service, criticality, and incident type.

A contract should specify:

| Property | What to define |
|---|---|
| Service scope | Affected service, environment, regions, clusters, and routes |
| Target release | Release ID, image digest, and config revision to restore |
| Traffic owner | Which version or pool is permitted to take production traffic |
| User-facing SLIs | Availability, latency, transaction success, or business metrics |
| Data invariants | Mandatory data correctness conditions |
| Dependency health | Databases, brokers, caches, and external providers to inspect |
| Async processing | Queue lag, oldest message age, retries, and DLQs |
| Coverage | Mandatory regions, routes, tenants/cohorts, or partitions |
| Freshness | Maximum acceptable age of evidence |
| Sample/window | Minimum samples and stability duration |
| Thresholds | Absolute limits and baseline comparisons |
| Owner | Accountable verifier |
| Stop condition | Criteria to halt, roll back further, or keep incident open |
| Audit | Timestamps, results, queries, and decisions |

Never apply the exact same recovery contract to a catalog read API, a payment system, and an invoicing worker. A read API may recover once availability/latency stabilize; payments also require transaction correctness, zero duplicate charges, and reconciliation.

## 3. Recovery states to distinguish

A useful state model:

| State | Meaning | Action |
|---|---|---|
| `ROLLBACK_REQUESTED` | Decision made to roll back | Begin execution |
| `ROLLBACK_IN_PROGRESS` | Workloads or routing shifting to target | Monitor controllers and traffic |
| `CONTROL_PLANE_RESTORED` | Desired release/config back at target | Continue verifying data plane |
| `TRAFFIC_RESTORED` | New traffic flows to intended target | Check user-facing SLIs |
| `FUNCTIONALLY_RECOVERED` | Critical business flows succeed | Verify data integrity and async work |
| `STABILIZING` | Metrics observed over recovery window | Do not close incident yet |
| `RECOVERED` | All mandatory criteria met and stable | Can conclude recovery |
| `INCONCLUSIVE` | Evidence missing, stale, or undersampled | Keep incident open and gather more |
| `RECOVERY_FAILED` | Target fails to recover or guardrails fail | Escalate, roll forward, or invoke DR |

Do not jump straight from `ROLLBACK_IN_PROGRESS` to `RECOVERED` just because a command succeeded. Some states may be combined in practice, yet evidence from every layer must still be checked.

~~~mermaid
stateDiagram-v2
    [*] --> ROLLBACK_REQUESTED
    ROLLBACK_REQUESTED --> ROLLBACK_IN_PROGRESS
    ROLLBACK_IN_PROGRESS --> CONTROL_PLANE_RESTORED
    CONTROL_PLANE_RESTORED --> TRAFFIC_RESTORED
    TRAFFIC_RESTORED --> FUNCTIONALLY_RECOVERED
    FUNCTIONALLY_RECOVERED --> STABILIZING
    STABILIZING --> RECOVERED: Gates pass for recovery window
    STABILIZING --> INCONCLUSIVE: Evidence missing or too little
    INCONCLUSIVE --> STABILIZING: Evidence restored
    STABILIZING --> RECOVERY_FAILED: Guardrail violated
    RECOVERY_FAILED --> ROLLBACK_IN_PROGRESS: Retry or change recovery plan
    RECOVERY_FAILED --> [*]
    RECOVERED --> [*]
~~~

## 4. Is the control plane right?

First confirm orchestration systems reached desired state:

- Deployments/StatefulSets/DaemonSets reference the target image and config revision.
- Desired, updated, ready, and available replica counts align.
- No older rollout is still progressing or being overwritten by another controller.
- New Pods passed startup and readiness probes.
- No CrashLoopBackOff, ImagePullBackOff, or abnormal restarts.
- ConfigMaps, Secret references, and feature flags match the intended revision.
- Autoscalers are not thrashing due to insufficient capacity.
- GitOps controllers are not reapplying the Candidate.
- Migration jobs or release hooks are in the expected state.

Kubernetes examples:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl get deployment catalog-api -n production -o wide
kubectl get rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
kubectl describe deployment catalog-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

These commands confirm workload status. They do not prove actual requests hit the right version or business flows work. Record image digests, revisions, and observation timestamps; never rely solely on mutable tags.

## 5. Have the data plane and traffic shifted to the intended target?

Once the control plane converges, inspect the components actually routing traffic:

- Service selectors and EndpointSlices.
- Ingress routes, Gateway API, or service mesh destinations.
- Cloud load balancer target health and listeners/rules.
- Canary weights, header routing, cookie affinity, or feature flags.
- DNS/global traffic managers if applicable.
- Connection pools, keep-alives, HTTP/2, and existing WebSocket connections.
- Consumer groups, queue subscriptions, and partition ownership for workers.

A routing config displaying Candidate weight 0 does not prove zero requests reach the Candidate. Open connections, cached routes, sticky sessions, retries, or standalone workers may still send work there.

Inspect both configuration and live telemetry:

~~~bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o yaml
kubectl get pods -n production -l app=catalog-api -o 'custom-columns=NAME:.metadata.name,IMAGE:.spec.containers[*].image,READY:.status.containerStatuses[*].ready'
~~~

Cross-check access logs/traces tagged with release IDs to verify new requests truly land on the target. For global traffic, inspect every region and relevant resolver/routing layer.

## 6. Verifying via user-facing SLIs

A service can have plenty of Healthy Pods and targets yet still fail users. Recovery must evaluate SLIs reflecting real user outcomes.

Common SLI categories:

| SLI | How measured | Question |
|---|---|---|
| Availability | Successful requests / valid requests | Can users reach the service? |
| Latency | p50/p95/p99 by route | Do requests finish fast enough? |
| Correctness | Valid business outcomes / verified transactions | Are results accurate? |
| Freshness | Age of served data | Do users receive sufficiently fresh data? |
| Throughput | Work completed per unit time | Does the system handle demand? |
| Durability | Committed transactions still present on readback | Is data durably stored? |
| Queue health | Lag and oldest message age | Is background work keeping up? |

Evaluate by route and business flow. A 200 health endpoint does not prove checkout, login, or export works. Synthetic transactions should traverse user-like paths and verify end outcomes using isolated test data and accounts.

### 6.1. Comparing against baseline and SLOs

Do not just check if current metrics look green. Compare:

- Pre-incident baseline.
- During the faulty release.
- After rollback/roll-forward.
- Stable cohort vs. Candidate cohort if both still exist.
- Affected regions/routes vs. unaffected ones.

Use both absolute and relative thresholds. For example, p95 must stay below SLO and within allowable drift from baseline. Error rate can sit below threshold while business success drops due to logic failures returning HTTP 200.

## 7. Using synthetic transactions to verify critical flows

Synthetic checks should validate end-to-end business outcomes rather than hitting only a health endpoint.

Checkout check example:

1. Create a cart with test data.
2. Add a test product.
3. Compute totals and verify currency/tax.
4. Submit checkout to a sandbox or test payment provider.
5. Confirm exactly one order is created.
6. Read back the order and payment status.
7. Verify required events are emitted.
8. Clean up test data per policy.

For login, verify tokens are issued and grant access to a test resource. For catalog, confirm updated records are readable via the real serving path.

Synthetic checks must enforce timeouts, bounded retries, and idempotency. Never allow checks to create real transactions or irreversible side effects.

## 8. Verifying data and side effects post-rollback

Code rollback does not automatically reverse data mutations. If the faulty release wrote data, published events, sent emails, or called payment providers, restoring the old image does not erase those side effects.

Check:

- Database schema and migration version.
- Counts of created, updated, canceled, or duplicate transactions.
- Unique constraints and referential integrity.
- Records written by the Candidate during the incident window.
- Published events and consumer processing status.
- Payments/refunds or external side effects needing reconciliation.
- Cache invalidation and materialized views.
- CDC/replication lag and cross-region consistency.
- Required backups, snapshots, or audit records.

Example invariant check:

~~~sql
SELECT order_id, COUNT(*) AS payment_count
FROM payments
WHERE environment = 'recovery-test'
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

This query illustrates finding duplicate payment records per order in test data. In production, use proper business keys, distinguish valid retries from true duplicates, and avoid heavy full-table queries during active recovery.

If a migration contracted the schema or new data is incompatible with old code, application rollback may be unsafe. Choose roll-forward, an adapter, backfill/compensation, or a vetted restore plan. Never run automated down migrations without verifying data-loss risks.

## 9. Checking queues and background workers

API endpoints may return to normal while background backlogs keep climbing. Inspect workers separately:

- Consumers run the target release/version.
- Workers are not unexpectedly picking up jobs from Candidate code.
- Queue depth and oldest message age are shrinking or within SLO.
- Consumer lag by group/partition is steady.
- Retry rates and DLQs are not spiking abnormally.
- Messages are acked/committed only after side effects complete.
- Jobs started prior to rollback completed or checkpointed cleanly.
- No duplicate business operations occur upon redelivery.
- Producers and consumers agree on message schemas.

Dropping queue depth alone does not prove recovery: messages might be dropped, expired, or dead-lettered. Inspect completion counts, failure counts, DLQs, and business outcomes.

For Kafka, inspect offsets by group and partition. For RabbitMQ, inspect unacked counts, redeliveries, and DLQs. For SQS, inspect visible/in-flight counts, oldest message age, and redrive/DLQ state.

## 10. Have dependencies and capacity recovered?

Rollback can relieve load on dependencies, yet can also trigger fresh load from reconnects, cold caches, or retry storms.

Check:

- Database latency, connection counts, lock waits, and replication.
- Cache hit ratios, miss rates, and evictions.
- Message broker throughput, lag, and connections.
- External API latency, errors, timeouts, and rate limits.
- DNS/TLS/connectivity.
- CPU throttling, memory pressure, OOMs, and node capacity.
- Connection pool saturation.
- Retry volume and circuit breaker states.

If the Candidate opened extra connections or triggered retries, old connections may linger post-rollback. Do not conclude dependencies are healthy simply because CPU fell.

## 11. Sessions and long-lived connections

Sessions established prior to rollback may stay pinned to old instances or routes:

- HTTP keep-alive connections.
- HTTP/2/gRPC streams.
- WebSockets.
- Sticky sessions/cookies.
- Client caches or DNS caches.
- Connection pools in service-to-service traffic.

Verify:

- New requests route to the target.
- Old connections drain or close per policy.
- Client reconnects do not trigger a reconnect storm.
- Session/token formats work with the restored version.
- No session state existed solely in Candidate memory.
- WebSocket/gRPC clients reconnect/resume cleanly.

If session state is unshared or incompatible, rollback may force users to re-authenticate or lose active sessions. Measure and communicate that impact per incident policy.

## 12. Verifying per region and cluster

A multi-region release is recovered only when every mandatory scope meets target or has an approved exception.

Tracking table:

| Region | Target release | Traffic owner | Ready capacity | SLI | Data/queue | Result |
|---|---|---|---|---|---|---|
| ap-southeast-1 | stable-4.8.1 | Stable | Sufficient | Pass | Pass | PASS |
| ap-northeast-1 | stable-4.8.1 | Stable | Sufficient | Pass | Pass | PASS |
| eu-west-1 | candidate-4.8.2 | Candidate | Sufficient | Unknown | Unknown | UNKNOWN |

This example shows two regions rolled back while a third still runs Candidate. Global status cannot be `PASS` while a mandatory region remains outside target.

Verify DNS/global load balancing, failover routing, replication lag, and traffic shifts. If one region is intentionally held degraded, document scope, owner, user impact, and exception closure criteria.

## 13. Defining the recovery window and stability criteria

A healthy snapshot at one instant does not prove sustained stability. The recovery window is the interval during which recovery gates must keep passing.

Choose the recovery window based on:

- Traffic patterns and business workload cycles.
- SLO evaluation windows.
- Queue retry/visibility timeouts.
- Batch or scheduled job completion times.
- Latency until business outcomes finalize.
- Minimum sample size required.
- Cache warm-up and autoscaling dynamics.

Illustrative policy example:

| Criterion | Example threshold |
|---|---|
| Availability | Meets SLO across the entire recovery window |
| p95 latency | Below route-specific limit |
| Error rate | Below hard threshold and near baseline |
| Synthetic transaction | Succeeds consecutively on schedule |
| Ready capacity | Sufficient capacity, no abnormal restarts |
| Queue oldest age | Not growing continuously and below SLO |
| Data invariants | No unresolved discrepancies detected |
| Dependencies | No sustained saturation or timeouts |
| Evidence freshness | Data within freshness limit |
| Coverage | All mandatory regions/routes have evidence |

Do not copy a fixed 5- or 10-minute window for every service. Adjust to each service's SLO and business settlement lag. Payments need time to reconcile outcomes; read APIs may use shorter windows if traffic volume and SLOs permit.

## 14. Recovery gates: PASS, FAIL, INCONCLUSIVE, and UNKNOWN

Each recovery check should yield an explicit status:

| Status | Meaning | Action |
|---|---|---|
| `PASS` | Fresh evidence, full coverage, criterion met | Proceed verifying other gates |
| `FAIL` | Valid evidence shows service is unsafe | Keep incident open; fix further or roll back/roll forward |
| `INCONCLUSIVE` | Data exists, but sample size or duration is insufficient | Keep observing within defined bounds |
| `UNKNOWN` | Evidence missing or unverifiable | Do not declare recovered; restore telemetry source |
| `STALE` | Evidence is too old | Collect fresh data |

Never coerce `UNKNOWN` into `PASS`. If the metrics pipeline is broken, repair telemetry or use a policy-approved secondary source. A 200 health check does not substitute for business transaction or data integrity gates.

Aggregating recovery status:

~~~text
if any critical recovery gate == FAIL:
    recovery = FAIL
elif any required gate == FAIL:
    recovery = RECOVERY_FAILED
elif any required gate in [UNKNOWN, STALE, INCONCLUSIVE]:
    recovery = NOT_CONFIRMED
elif all required gates == PASS:
    recovery = RECOVERED
else:
    recovery = NOT_CONFIRMED
~~~

Verified hard safety evidence such as a duplicate charge triggers `FAIL` even before aggregate metrics reach statistical sample thresholds. Conversely, a 0% error rate with denominator 0 can never yield `PASS`.

## 15. Rollback vs. roll-forward: which path to recover?

Rollback fits when the old target remains compatible with current schema, data, and dependencies, and traffic can be shifted safely.

Roll-forward fits when:

- The schema changed such that old code cannot run against it.
- New data cannot be safely downgraded.
- The bug can be fixed via a smaller release.
- Rollback would lose updates or break workflows.
- A config/feature flag fix cuts risk faster.

Hybrid approaches work too: reduce Candidate traffic, retain the expanded schema, deploy a compatible hotfix, and gradually reopen traffic. Never treat roll-forward as an excuse to skip recovery verification; the fixed version must clear the exact same evidence gates.

Before choosing, evaluate:

- Code/schema compatibility.
- Side effects already executed.
- Data recoverability.
- Traffic ownership.
- Deployment time and blast radius.
- Ability to recover again if the hotfix also fails.

## 16. Post-rollback recovery verification runbook

**Step 1 – Record target and scope**

- Record incident ID, faulty release, and target release.
- Record image digest, config revision, and feature flag state.
- List affected regions, clusters, routes, workers, and dependencies.
- Assign recovery owner and verifier.

**Step 2 – Verify control plane**

- Check Deployment/StatefulSet revisions and image digests.
- Check desired/ready/available replica counts.
- Check Pod restarts, events, and readiness.
- Confirm GitOps or other controllers are not reapplying the faulty release.

**Step 3 – Verify data plane**

- Inspect Services/EndpointSlices.
- Inspect Ingress/Gateway/service mesh routes.
- Inspect cloud LB target health and traffic weights.
- Inspect access logs/traces to confirm new requests hit the intended version.
- Inspect worker/consumer ownership and partition assignments.

**Step 4 – Verify user-facing behavior**

- Run synthetic transactions for critical flows.
- Track availability, latency, and errors per route.
- Compare against baseline and SLOs.
- Check client/session reconnects if applicable.

**Step 5 – Verify data integrity**

- Reconcile transactions inside the incident window.
- Check duplicate/missing records and business invariants.
- Verify schema and migration compatibility.
- Inspect events/outbox/CDC and replication.
- Execute compensation or reconciliation if needed.

**Step 6 – Verify async workloads and dependencies**

- Check queue lag, oldest age, retries, unacked messages, and DLQs.
- Check databases/caches/providers and connection pools.
- Confirm running jobs finished or checkpointed cleanly.
- Check capacity and autoscaling.

**Step 7 – Run the recovery window**

- Wait for adequate samples and business cycles.
- Confirm evidence freshness/completeness.
- Monitor all mandatory gates continuously.
- If any gate is `FAIL`, keep remediating; if `UNKNOWN`/`INCONCLUSIVE`, keep incident open.

**Step 8 – Document and close incident**

- Save queries, dashboards, traces, and synthetic test results.
- Record explicit PASS/FAIL/UNKNOWN gate outcomes and exceptions.
- Confirm every region in scope.
- Record recovery confirmation timestamp and approver.
- Close incident only when the recovery contract is satisfied.

## 17. Common false-recovery signals

| Misleading signal | Why insufficient | Required additional evidence |
|---|---|---|
| Rollback command exits 0 | Confirms only the command returned without error | Desired state, traffic, and user-facing SLIs |
| `kubectl rollout status` succeeds | Controller saw Pod rollout finish | Synthetic transactions and per-release requests |
| Pod Ready | Probe may only check process liveness | Business paths, dependencies, and data correctness |
| LB target Healthy | Health path may not represent real routes | End-to-end requests and traffic share |
| Error rate is 0 | May indicate zero traffic or lost telemetry | Denominator, freshness, and synthetic checks |
| CPU dropped | Traffic may be blocked or queues stalled | Throughput, completions, and user success |
| Queue depth dropped | Messages may be dropped/expired/DLQed | Completed jobs, DLQs, and business reconciliation |
| Candidate weight is 0 | Existing connections or workers still run | Access traces, connection state, consumer ownership |
| Primary region stabilized | Other regions still run faulty release | Per-region releases, routes, and SLIs |
| No active alerts | Alerting/telemetry may be broken or muted | Alert pipeline health and evidence sources |

## 18. Sample recovery report

A recovery report should present outcomes alongside evidence:

~~~yaml
recovery:
  incidentId: INC-2026-1042
  service: catalog-api
  failedRelease: 4.8.2
  targetRelease: 4.8.1
  targetImageDigest: sha256:example
  configRevision: catalog-config-184
  scope:
    regions:
      - ap-southeast-1
      - ap-northeast-1
  gates:
    controlPlane:
      status: PASS
      evidence: deployment revision and ready replicas
    traffic:
      status: PASS
      evidence: route weights and observed release labels
    availability:
      status: PASS
      evidence: SLI within target during recovery window
    syntheticCheckout:
      status: PASS
      evidence: test transaction completed in sandbox
    dataIntegrity:
      status: INCONCLUSIVE
      evidence: reconciliation still running
    queueHealth:
      status: PASS
      evidence: oldest age and retry rate within target
  overall: NOT_CONFIRMED
  reason: required dataIntegrity gate is inconclusive
~~~

This is an illustrative report schema, not a standard Kubernetes resource. Replace image digests and evidence with real values; never use placeholders to declare completion. In the example, most gates are `PASS`, yet `dataIntegrity` remains inconclusive so overall status stays `NOT_CONFIRMED`.

## 19. Lab exercise: proving a service has recovered

Perform in a lab or staging environment with an API, test database, queue, and Stable/Candidate releases. Use synthetic data and sandboxed side effects.

**Step 1 – Establish pre-incident baseline**

- Deploy Stable and record image digest/config revision.
- Record baseline availability, p95, error rate, and throughput.
- Run a successful synthetic transaction.
- Record queue lag and data invariants.

**Step 2 – Simulate faulty release**

- Deploy Candidate containing a controlled bug on one route.
- Route a fraction of synthetic traffic to Candidate.
- Record release labels, errors, latency, and business outcomes.
- Emit test messages to observe worker behavior.

**Step 3 – Execute rollback**

- Shift routing or workloads back to Stable.
- Record command output and controller status.
- Do not mark the service recovered at this step.

**Step 4 – Verify control plane and data plane**

- Check target image/config.
- Check Pod Ready/Available and EndpointSlices.
- Check LB/Ingress routes and traffic shares.
- Confirm no new requests reach Candidate.

**Step 5 – Verify business flows and data**

- Run synthetic transactions along the lab's real path.
- Read back created records and confirm status.
- Check for duplicate/missing side effects.
- Reconcile events and queue completions.

**Step 6 – Monitor recovery window**

- Collect sufficient requests and samples.
- Track availability, p95, errors, dependencies, and queue lag.
- Check telemetry freshness/completeness.
- Intentionally hold one gate as `INCONCLUSIVE` to verify overall cannot become `PASS`.

**Step 7 – Finalize**

- Restore the missing evidence.
- Re-run the recovery window.
- Mark `RECOVERED` only once all mandatory gates are `PASS`.
- Save recovery report, dashboard queries, and audit records.

### Record sheet

| Section | Result to record |
|---|---|
| Incident/release | Incident ID, failed release, target release |
| Artifact/config | Image digest, config revision, feature flag |
| Control plane | Revision, desired/ready/available replicas |
| Data plane | EndpointSlices, routes, LB health, traffic share |
| User-facing | Availability, latency, errors, synthetic results |
| Data integrity | Duplicate/missing records, transaction reconciliation |
| Async work | Queue lag, oldest age, retries, DLQs, completions |
| Dependencies | DB, cache, broker, providers |
| Region coverage | Target release and gate results per region |
| Recovery window | Duration, samples, evidence freshness |
| Decision | RECOVERED / NOT_CONFIRMED / RECOVERY_FAILED |
| Sign-off | Recovery owner, approver, timestamp |

## 20. Completion criteria

A service is confirmed recovered only when operations proves:

- Target release, image digest, and config revision are accurate across all mandatory scopes.
- Control plane converged without unintended controller overwrites.
- Endpoints, routes, load balancers, and worker ownership shifted accurately.
- New requests actually land on the intended target.
- User-facing SLIs meet SLOs or defined recovery thresholds.
- Synthetic transactions complete end-to-end business flows.
- Data integrity, schema compatibility, and side effects are verified.
- Queues, workers, retries, and DLQs are not hiding lost work.
- Databases, caches, and external dependencies have healthy capacity and latency.
- Old sessions/connections are drained or handled per policy.
- All regions/clusters in scope have fresh, complete evidence.
- Recovery window ran for sufficient duration and samples.
- No mandatory gate sits in `UNKNOWN`, `STALE`, or `INCONCLUSIVE`.
- Recovery report, evidence, and sign-off are archived.

Rollback and roll-forward are operations that restore deployment state. Service recovery is an outcome proven by live behavior, data correctness, and stability over an observation window. Only by verifying control plane, data plane, user-facing SLIs, dependencies, queues, and every region can operations confirm users are safely served again.
