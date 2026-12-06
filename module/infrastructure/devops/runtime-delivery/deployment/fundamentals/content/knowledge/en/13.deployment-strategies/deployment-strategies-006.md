# Conditions for Shifting Traffic and Retiring the Old Environment in Blue-Green

Blue-green deployment maintains two environments capable of running the same application: the currently serving environment (blue) and the new environment prepared to replace it (green). Once green is deployed and verified, the system shifts traffic to green. The blue environment can be kept for a period to support rollback before being retired or returned to standby.

The hardest part of this strategy lies not in provisioning a second environment, but in deciding **when it is eligible to shift traffic**, **how traffic should be shifted**, and **when the old environment can be safely retired**. Switching too early can expose defects to all users; deleting blue too soon eliminates the rollback path; keeping blue too long increases cost and the risk of stale configuration causing unintended impact.

## 1. The Two Environments and Transition States

Blue is the current environment serving traffic. Green is the new environment built from the prepared artifact, configuration, and infrastructure for the release. The colors are merely naming conventions; the roles of the two environments can swap after each release.

A blue-green lifecycle typically spans these states:

1. **Blue serving:** blue receives production traffic; green is undeployed or idle.
2. **Green provisioning:** create or update green with the new artifact and configuration.
3. **Green validation:** verify startup, readiness, dependency connectivity, security, and business behavior on green.
4. **Ready to switch:** mandatory criteria pass, and traffic-shift and rollback plans are confirmed.
5. **Traffic cutover:** shift all or part of traffic from blue to green.
6. **Green serving / blue standby:** green serves production; blue is kept during the rollback window.
7. **Retirement:** after verifying stability and once retention requirements expire, blue is drained, reclaimed, and cleaned up per plan.

```mermaid
flowchart TD
    A[Blue serving] --> B[Provision green]
    B --> C[Validate green]
    C --> D{All mandatory gates pass?}
    D -->|No| E[Fix or cancel green]
    E --> B
    D -->|Yes| F[Shift traffic to green]
    F --> G[Monitor after cutover]
    G --> H{System stable and rollback window ended?}
    H -->|No| I[Rollback to blue if needed]
    I --> G
    H -->|Yes| J[Drain and retire blue]
    J --> K[Green serving]
```

In some systems, green is built completely in parallel; in others, both environments share resources such as databases, queues, or object storage. The degree of independence between the two environments directly affects rollback feasibility and blue retirement conditions.

## 2. Prerequisites Before Shifting Traffic

Traffic should not be shifted simply because green is running or the load balancer marks targets healthy. Release gates appropriate to the risk of the change must be defined.

Common criteria include:

- **Correct artifact:** green runs the exact tested and approved image digest or artifact version.
- **Correct configuration:** config revision, secret references, feature flags, endpoints, and deployment region belong to production.
- **Runtime health:** startup completed, readiness passed, no abnormal restarts, and resources within bounds.
- **Dependency connectivity:** green reaches databases, caches, queues, identity providers, and required services with least privilege.
- **Data compatibility:** the new application version is compatible with existing schemas, message formats, and data; migrations are completed or in a compatible state.
- **Business checks:** smoke tests and critical journeys produce accurate results on green.
- **Security:** policies, certificates, identities, network rules, and secrets are verified.
- **Serving capacity:** green has enough replicas and capacity to handle expected load, including peak load and ramp-up phases.
- **Observability:** dashboards, alerts, logs, and traces are ready; stop/rollback thresholds are defined beforehand.
- **Recovery plan:** the path back to blue, decision authority, and rollback limits are agreed upon.

Gates must be checked in a logical order. For example, do not run production order-creation smoke tests before confirming test accounts, data, and safe cleanup mechanisms. Do not shift traffic if green is missing secrets or unintentionally pointing at sandbox endpoints.

## 3. Verifying Green Before Opening Production Traffic

Green must be checked from multiple perspectives. Internal health checks confirm only part of system status; network paths, configuration, and business outcomes must also be verified.

A validation workflow may include:

1. Confirm artifact digest, build provenance, and config revision.
2. Check that all replicas have started and passed readiness.
3. Call endpoints via a network path resembling the production load balancer or ingress.
4. Verify TLS, certificates, hostnames, internal DNS, and dependency connections.
5. Run smoke tests with controlled test data.
6. Inspect logs, error rate, latency, CPU, memory, connection pools, and queue lag.
7. Verify schema compatibility and message consumers/producers.
8. Confirm no production traffic accidentally hits green prior to cutover.

Where possible, use synthetic requests or limited test traffic to confirm actual processing paths. Avoid creating real transactions, emails, or notifications during validation unless planned and approved for that impact.

## 4. Choosing How to Shift Traffic

Traffic cutover can happen at multiple layers. The right method depends on architecture, routing control, propagation delay, and connection types.

| Switching Method | Mechanism | Advantages | Considerations |
|---|---|---|---|
| Load balancer target switch | Replace blue backend/target group with green | Usually short switchover time; controllable at one point | Understand connection draining, target health, and sessions |
| Reverse proxy/ingress routing | Update upstream or service selector | Centralized route changes; supports host/path rules | Check config reload, propagation, and caching |
| DNS switch | Update records to point domain to green endpoint | Easy to understand; fits some independent architectures | DNS caching and TTL make shifts non-simultaneous; rollback also lags |
| Service discovery | Update endpoint lists or service registration | Integrates with dynamic discovery systems | Consumers have their own caches or refresh intervals |
| Global traffic manager | Adjust weights or policies across regions/environments | Supports gradual shifts and geo-routing | Monitor policies, health, and global propagation |

If the load balancer supports atomic target group swaps, this is usually easier to control than changing DNS. However, no mechanism guarantees that every open connection automatically migrates to the new environment. Connection draining, WebSockets, gRPC streams, sticky sessions, and client retries must be designed explicitly.

## 5. Full Traffic Switch or Gradual Percentage Shift?

Blue-green is often described as switching all traffic in a single cutover. However, it can be combined with weighted routing to shift a small percentage first and ramp up gradually.

- **Full cutover:** shift 100% of traffic to green once all gates pass. Simple routing state, but broad blast radius if an undetected bug exists.
- **Weighted cutover:** start with a small share such as 5% or 10%, monitor metrics, then increase to 25%, 50%, and 100%. Creates an opportunity to detect defects under real load, though it requires managing both environments concurrently.
- **Segmented traffic:** shift by tenant, region, user cohort, or request type. Useful when groups can be clearly identified and isolated.

Weighted cutover shares traits with canary releases. If chosen, predefine each increment step, minimum observation window, continuation criteria, and stop conditions. Do not raise the percentage merely because the first few requests succeed.

## 6. Monitoring Metrics and Stop Criteria After Cutover

Once traffic starts flowing to green, monitor signals reflecting real-world quality. Compare green against blue's pre-cutover baseline and service SLOs.

Common signals include:

- Request success rate and error rate by status code.
- p50, p95, and p99 latencies and timeouts.
- Request rate and traffic distribution between blue/green.
- CPU, memory, network, thread/worker pools, and connection pools.
- Database query latency, connection errors, and lock contention.
- Queue lag, retries, dead-letter counts, and job processing duration.
- Transaction success rate, orders created, payments, or critical business operations.
- Exception logs, error traces, and dependency-related alerts.

Rollback criteria should be quantified wherever possible. For instance: error rate exceeds an agreed threshold for a sustained duration, p95 latency breaches the SLO, transaction failure rates jump abnormally, or emitted data violates invariants. Define the observation window, noise filtering, and who is authorized to halt the rollout.

Do not watch only CPU and memory. Green may show normal resource usage while returning wrong business results; or health checks may pass while payment integration fails. Technical and business metrics must be evaluated together.

## 7. Shared Data and Rollback Feasibility

Blue-green is easiest to roll back when the two environments are independent and traffic can flip back and forth without altering shared data incompatibly. In practice, both environments often share a database or message broker. This is the single most critical risk to assess.

Before cutover, determine:

- Do blue and green read/write the same schema?
- Does green run any migration that prevents blue from reading written data?
- Are messages emitted by green compatible with old consumers?
- Can both environments process the same job or message simultaneously?
- Could dual writes, duplicate processing, or race conditions occur when both receive traffic?
- If reverting to blue, will blue correctly understand data created by green?

Prefer backward-compatible migrations via expand-and-contract: add new structures, deploy compatible code, transition reads/writes, verify, and drop old structures only after the rollback window. If green creates data blue cannot parse, shifting traffic back to blue can break service availability even though blue itself is intact.

If both environments run workers, prevent both from processing the same message or scheduled job. Use consumer groups, leases, leader election, or appropriate locks. Clarify which environment is permitted to produce side effects in each phase.

## 8. Sessions, Caches, and Long-Lived Connections

A traffic switch can affect user state and existing connections:

- **Sessions:** if sessions reside solely in blue's RAM, users routed to green may get logged out or lose state. Use a shared session store, stateless tokens, or an appropriate session migration mechanism.
- **Sticky sessions:** cookies or affinity may pin clients to blue even after cutover if policies are not updated. Define how affinity expires or transitions.
- **Caches:** blue and green may have separate or shared caches. Cache keys, formats, and invalidation must be compatible; avoid old data overwriting new data.
- **Connections:** keep-alive, HTTP/2, gRPC streams, WebSockets, and TCP connections do not automatically move to green. Drain connections on blue and support client reconnection.
- **DNS:** clients or resolvers may hold old addresses per TTL and local caches; do not treat DNS updates as instant cutover.

For applications with long-lived connections, set drain windows and wait times based on maximum connection age or reconnect policies. If clients do not support reconnect, plan controlled disconnections and appropriate notifications.

## 9. Rolling Back from Green to Blue

Rollback in blue-green typically means shifting routing back to blue. Before doing so, however, verify that blue is still running, has sufficient capacity, and is compatible with current data state.

A rollback procedure can include:

1. Stop increasing green's traffic share or halt the cutover.
2. Assess impact and determine whether the fault lies in green, a dependency, or the routing layer.
3. Verify blue is still healthy, has enough replicas, and can handle current traffic.
4. Confirm schemas, messages, and data written by green are compatible with blue.
5. Shift traffic back to blue via the prepared mechanism.
6. Drain green to complete in-flight requests and messages, or retain it for investigation if needed.
7. Verify error rate, latency, traffic, and business flows after rollback.
8. Record the release/incident, artifacts, timestamps, and actual state.

Do not delete green immediately after rollback if it holds logs, data, or state needed for investigation. You can isolate green from production traffic while keeping it in read-only or forensic mode per operational procedures.

## 10. Defining the Rollback Window

The rollback window is how long blue is kept ready to receive traffic back. Its duration should reflect change risk, traffic volume, business cycles, migrations, and fault detection time.

Factors for sizing the window:

- Time needed to observe metrics and error rates under real load.
- Periodic job, reconciliation, batch, or reporting cycles that may run only every few hours or days.
- Risk level of schema/data migrations and backward compatibility.
- Response latency of external dependencies or partners.
- Capacity and cost feasibility of keeping blue on standby.
- Operational, audit, and evidence-retention requirements.

There is no universal duration for all applications. A low-dependency API may need a shorter window than a payment or batch-processing system. If a critical business cycle has not yet been verified, do not retire blue merely because initial metrics look steady.

## 11. Conditions for Retiring the Blue Environment

Retiring blue is a separate decision, not an automatic step right after green reaches 100% traffic. Before cleanup, confirm:

- **Green is stable:** post-cutover release gates pass throughout the defined observation window.
- **Rollback window ended:** blue is no longer required for planned traffic reversal.
- **Data is compatible:** migrations and data changes have passed the rollback phase; backups/restores or recovery paths are verified.
- **No remaining traffic:** logs, metrics, connections, and access records show no clients or systems still using blue.
- **No remaining jobs:** schedulers, workers, consumers, or crons are no longer producing side effects on blue.
- **Dependencies shifted:** DNS, service discovery, callback URLs, allowlists, and integrations no longer point to blue.
- **Sessions/connections drained:** no active requests, streams, or sessions need to remain on blue.
- **Evidence recorded:** release record, logs, metrics, artifact/config revisions, and the retirement decision are logged.
- **Owner approved:** the service owner confirms the old environment can be reclaimed.

If any condition is unmet, keep blue in standby, scale it to minimal levels, or disable side-effecting components while waiting. Document the status and review deadline so old environments do not linger indefinitely.

## 12. Sequence for Draining and Retiring the Old Environment

Once retirement conditions are satisfied, proceed in a controlled sequence:

1. Mark blue to stop receiving new traffic at the load balancer, ingress, or traffic manager.
2. Wait for propagation and connection draining; monitor active requests/streams.
3. Stop picking up new messages and jobs; finish or hand off in-flight work.
4. Verify no remaining traffic, consumers, scheduled tasks, or dependent callbacks exist.
5. Stop blue workloads or scale them down to zero per procedure.
6. Revoke credentials, certificates, network rules, and permissions specific to the old environment once no valid consumers remain.
7. Clean up compute and storage resources per retention policy; retain required backups or evidence.
8. Update inventory, DNS/service discovery, monitoring, and operational docs.
9. Record retirement outcome and approver.

Do not delete databases, buckets, volumes, or backups simply because they were created alongside blue. Some resources may be shared or subject to retention policies. Verify ownership and dependencies of each resource before destroying it.

## 13. Example: Shifting an Order Service from Blue to Green

Suppose `orders-api` version `2.4.1` is running on blue. The team deploys `2.5.0` onto green with a compatible schema and prepares to shift traffic.

| Stage | Blue | Green | Decision |
|---|---|---|---|
| Pre-deployment | 100% traffic | Inactive | Blue is the serving environment |
| Validation | 100% traffic | 0% traffic, running smoke tests | Shift only once green passes gates |
| Initial cutover | 90% traffic | 10% traffic | Observe errors, latency, and business metrics |
| Traffic ramp | 50% traffic | 50% traffic | Proceed if metrics pass |
| Cutover complete | 0% new traffic, draining old connections | 100% traffic | Green serves; blue on standby |
| Rollback window | Ready to take traffic back | Serving | Maintain sufficient capacity and data compatibility |
| Retirement | Drained, stopped, and cleaned per policy | 100% traffic | Execute only after all conditions pass |

During the 10% traffic phase, if green's error rate crosses the threshold, the team halts the ramp and shifts traffic back to blue after confirming data compatibility. If green remains steady through required business flows and batch cycles, the team closes the rollback window, drains blue, and reclaims resources per inventory.

This example uses weighted routing for illustration. If the system only supports atomic cutover, the team can switch 100% after validation and keep blue on standby; all data, rollback, and retirement checks still apply.

## 14. Common Mistakes

- **Shifting traffic as soon as green starts:** processes may be alive yet unready, under-provisioned, or unverified for business logic.
- **Relying solely on health checks:** a passing endpoint does not prove payments, data, or background jobs work properly.
- **No defined rollback criteria:** stop decisions become delayed or subjective when metrics degrade.
- **Letting blue and green write data uncontrollably:** causes dual writes, race conditions, or duplicate message processing.
- **Assuming DNS switches instantaneously:** resolvers and clients may continue hitting the old endpoint.
- **Ignoring sessions and long-lived connections:** users get disconnected or stay pinned to the old environment after cutover.
- **Deleting blue right after green takes traffic:** removes rollback capability for faults appearing in late jobs or business cycles.
- **Keeping blue indefinitely:** wastes cost and leaves stale credentials, endpoints, or jobs active.
- **Deleting all resources tagged to blue:** risks accidentally deleting shared data, backups, or retained resources.
- **Failing to store cutover/retirement evidence:** makes it hard to verify when traffic shifted and who approved retiring the old environment.

## 15. Checklist for Shifting Traffic and Retiring Blue

**Before Cutover**

- [ ] Green runs the exact approved artifact digest and config revision.
- [ ] Startup/readiness, dependencies, TLS, and network paths are verified.
- [ ] Smoke tests and critical business flows pass.
- [ ] Green capacity suffices for expected load.
- [ ] Schemas, messages, and data are compatible with blue during the rollback window.
- [ ] Plans exist for sessions, caches, connections, and sticky routing.
- [ ] Dashboards, alerts, stop thresholds, and rollback decision-makers are ready.
- [ ] Cutover mechanism and path back to blue have been tested.

**After Cutover**

- [ ] Production traffic flows at the expected ratio to the right environment.
- [ ] Error rate, latency, saturation, and business metrics are within thresholds.
- [ ] No messages/jobs are duplicated or missed.
- [ ] Old connections have drained per policy.
- [ ] Blue remains capable of serving during the rollback window.
- [ ] Release record and actual state are updated.

**Before Retirement**

- [ ] Rollback window has ended and the owner confirms blue is no longer needed.
- [ ] No traffic, sessions, consumers, jobs, or callbacks point to blue.
- [ ] Data and migrations are verified; backups/retention are in order.
- [ ] Shared resources vs. blue-specific resources are identified.
- [ ] Workloads drained/stopped and credentials/network access revoked in order.
- [ ] Required logs, metrics, audits, and evidence are retained.
- [ ] Inventory, monitoring, and operational documentation are updated.
- [ ] Retirement is logged and approved by the appropriate owner.

Blue-green delivers value only when both environments are managed as two states of a single release. Shift traffic when green passes technical and business gates, retain blue long enough to recover under compatible data conditions, and retire blue only after traffic, sessions, jobs, and dependencies have left it. This sequence reduces cutover risk and prevents removing the recovery path before system stability is verified.
