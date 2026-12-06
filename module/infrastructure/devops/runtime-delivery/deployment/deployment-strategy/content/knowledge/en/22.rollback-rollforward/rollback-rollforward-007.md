# Handling Partial Rollbacks in Multi-Service or Multi-Region Systems

In a distributed system, a release often updates multiple services, workers, gateways, and databases at different times. When a bug is found, reverting the entire system to a single uniform older version may be infeasible: some services already wrote data under a new schema, one region already processed transactions, consumers already received new events, or another dependency still relies on the newly upgraded API. Consequently, operations teams sometimes must perform a **partial rollback**—reverting only one service, one workload group, or one region to a prior state while the rest keep running.

This lesson belongs to the **Rollback and Roll-forward** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. It covers scoping rollbacks across multi-service/multi-region systems, analyzing dependencies and version skew, ensuring API/schema/event compatibility, controlling traffic and state, choosing rollback vs. roll-forward, and coordinating recovery in a verifiable sequence.

## 1. Why is partial rollback often necessary?

A distributed release is rarely an atomic operation. For example, a checkout change might span:

- API Gateway changing routes or headers.
- `checkout-api` changing order creation logic.
- `pricing-service` changing tax calculation.
- `inventory-service` changing reservation events.
- `payment-worker` changing how payment providers are called.
- Database migrations adding schemas and running backfills.
- Some regions rolling out ahead of other regions.

If errors occur in `payment-worker` while the rest operate normally, stopping only the candidate worker or shifting payment traffic back to a stable version may suffice. Rolling back everything introduces unnecessary churn and can heighten risk.

Common triggers for partial rollback include:

- One microservice experiences elevated error rates or latency post-deploy.
- A Canary candidate fails while the stable version serves normally.
- One region hits network, dependency, or configuration issues.
- A new consumer fails to parse events emitted under a new producer schema.
- A new service wrote data that older versions can no longer read.
- A Gateway misroutes to a specific backend or region.
- One tenant/cohort group is impacted while others remain stable.
- Multi-cluster rollouts progress at uneven speeds and must halt in certain clusters.

Partial rollback shrinks the scope of change, yet increases the likelihood of multiple versions coexisting. Understanding dependencies, contracts, and data state is therefore a prerequisite.

## 2. Distinguishing full rollback and partial rollback

| Scope | Meaning | Example |
|---|---|---|
| Artifact rollback | Revert one workload to a previous image/package | `checkout-api` v2 back to v1 |
| Service rollback | Revert one service and its config to a stable release | `pricing-service` candidate back to stable |
| Component rollback | Roll back only a worker, gateway route, or single component | `payment-consumer` v4 back to v3 |
| Region rollback | Switch one region back to a stable version/serving path | Region B routes back to old backend |
| Cohort rollback | Move one tenant/client group off the candidate | Enterprise tenants pinned to stable |
| Traffic rollback | Revert routing weights/selectors to old backends | Canary 20% back to 0% |
| Data recovery | Restore or repair altered state | PITR, compensating migration, or roll-forward |
| System-wide rollback | Coordinate reverting multiple components to a prior release | Entire stack reverts to a compatible release |

These scopes can be combined. For instance, roll back traffic in one region to the old backend while keeping the new database schema because it was expanded and supports both versions.

**Partial rollback does not mean merely running undo on a single Deployment.** You must examine how requests, events, data, and side effects flowed through that component.

## 3. Multi-service systems and version skew

Version skew occurs when communicating components run different versions simultaneously. It arises naturally in Rolling Update, Canary, Blue-Green, multi-cluster, and multi-region deployments.

Example:

~~~text
                    Global Traffic Manager
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
             Region A                 Region B
             Gateway v3              Gateway v2
                 |                       |
          +------+-----+           +-----+------+
          |            |           |            |
          v            v           v            v
       Orders v3   Pricing v2   Orders v2   Pricing v2
          |            |           |            |
          +------+-----+           +-----+------+
                 |                       |
                 +------ Shared data ----+
                             |
                         Events/DB
~~~

This diagram illustrates one mixed-version topology; real architectures may use per-region databases, replication, or separate event backbones. The key takeaway is that versions coexist and must honor the contracts exchanged between them.

### Compatibility dimensions to verify

- Old clients calling new gateways and vice versa.
- Old gateways routing to new services and new gateways routing to old services.
- New Service A calling old Service B.
- Old Service A receiving responses/events from new Service B.
- Old workers processing messages produced by new producers.
- New workers processing pre-release backlogged messages.
- Old regions reading data written by new regions.
- New regions consuming events emitted by old regions.

Never assume versions N and N-1 are automatically compatible. Maintain contract policies and compatibility matrices for every critical dependency.

## 4. Mapping the dependency graph before rolling back

Before rolling back a service, map its dependency graph to see what calls it, what it calls, and what state is shared.

Checkout example:

~~~text
Web / Mobile
     |
     v
API Gateway
     |
     v
Checkout API -------> Pricing Service
     |                       |
     v                       v
Orders DB                Tax Rules
     |
     +-------> Inventory Service
     |
     +-------> Payment Worker -------> Payment Provider
     |
     +-------> Order Events ---------> Notification Worker
~~~

When rolling back Checkout API, verify:

- Can the Gateway route to the old checkout version?
- Can old checkout call current pricing/inventory/payment APIs?
- Does the Orders DB schema remain compatible with old code?
- Do old consumers understand events emitted by new checkout?
- Which side effects has the payment worker already executed?
- How will in-flight requests or uncommitted transactions be handled?

### Minimum dependency table

| Component | Role | Current version | Dependent contracts | Independently rollbackable? |
|---|---|---|---|---|
| API Gateway | Entry point/routing | v3 | Routes, headers, auth, timeouts | Conditional |
| Checkout API | Order orchestration | v2 | Pricing, inventory, orders schema | Conditional |
| Pricing Service | Price/tax calculation | v2 | Pricing request/response | Depends on consumers |
| Payment Worker | Calls payment provider | v4 | Payment API, event schema | Conditional |
| Orders DB | Order state | Schema v7 | Data model | Not an artifact |
| Event consumer | Processes order events | v3 | Event schema/version | Conditional |

Fill in explicit owners, endpoints, schema/event versions, shared state, and recovery paths. Without knowing which callers rely on which contract, rolling back can break uninventoried consumers.

## 5. Scoping blast radius and the smallest safe rollback

Blast radius is the scope of affected users, data, services, or regions. Partial rollback should narrow blast radius without creating incompatible states.

Evaluate:

1. Does the failure occur in one Pod, one release, one service, one region, or system-wide?
2. Which requests, tenants, and workflows are impacted?
3. Has the candidate written data or emitted events?
4. Which components call the candidate?
5. Does a stable backend have capacity to absorb returning traffic?
6. Will shifting traffic overload stable abruptly?
7. Do other regions depend on the failing region's data/contracts?
8. Must new side effects be stopped before rolling back?

### Example scope selection

| Symptom | Potentially appropriate scope | Mandatory checks |
|---|---|---|
| One Pod fails due to node issue | Reschedule Pod/replace replica | Confirm fault is not in shared release/config |
| Candidate checkout returns 5xx | Traffic rollback for candidate checkout | Schema/API state remains compatible with stable |
| New payment worker sends bad charges | Halt candidate worker and new side effects | Audit sent payments, in-flight items, and idempotency |
| One region has high latency from local dependency | Route that region's traffic to a healthy region | Capacity, data residency, replication lag, and sessions |
| One tenant hits a config bug | Roll back tenant config/cohort only | No impact on other tenants; config recoverable |
| New event schema breaks old consumers | Pause producer/consumer or roll forward adapter | Already-published events, backlog, and replay policy |

Do not roll back wider than necessary if doing so increases moving parts. Yet if errors propagated through shared data/events, recovery scope may have to extend beyond the initial service.

## 6. API compatibility during partial rollback

During version skew, API contracts must allow active versions to communicate safely.

Practices:

- Make changes additively before removing old fields.
- Maintain old endpoints/versions throughout the rollback window.
- Clients ignore unknown optional fields and unknown enums gracefully.
- Do not change field semantics while keeping the same field name.
- Keep status codes/error codes and retry semantics stable.
- Gateways route via explicit contracts rather than guessing versions from incomplete signals.
- Emit API version, client version, and backend release into telemetry.

Example of service v2 adding a response field:

~~~json
{
  "order_id": "ord_123",
  "status": "confirmed",
  "delivery_window": {
    "start": "2026-12-01T09:00:00Z",
    "end": "2026-12-01T12:00:00Z"
  }
}
~~~

If a v1 consumer uses strict deserialization and rejects unknown fields, even adding a field breaks compatibility. Test real consumers and parser behavior instead of assuming every client ignores unknown fields.

### Gateways can assist, but do not replace contracts

Gateways can route by path/header, apply simple adapters, or translate well-defined formats. However, gateways should not infer business semantics, synthesize missing values, or mask backend errors. Any adapter needs an owner, version, metrics, and a retirement deadline.

## 7. Shared database schemas and data

Databases are a primary reason independent service rollback gets difficult. Multiple services/regions may share schemas or read data created by a new release.

Before rolling back code, confirm:

- Does the current schema still support the old version?
- Did the migration add columns/tables, or drop/alter structures?
- Has the candidate written new values, enums, or formats?
- Do other regions/services read those values?
- Was any data lossily transformed?
- Have transactions or side effects already committed?
- Is roll-forward or a compensating migration needed instead of schema rollback?

### Expand–migrate–contract

To enable partial rollback:

1. **Expand:** add new schema structures while keeping old ones.
2. **Migrate:** new code reads/writes compatibly; backfill with checkpoints while monitoring consumers.
3. **Contract:** drop old structures only after no version/region needs them and the rollback window closes.

Do not run contract migrations alongside initial promotion if reverting to old services may be needed. Keeping schemas compatible does not require indefinite dual-writes; define an authoritative source, track mismatch metrics, and set a clear sunset plan.

### Example

If checkout v2 adds `delivery_address` while retaining `shipping_address`, one region can revert to checkout v1 as long as old code reads the old column and new writes do not corrupt business rules. If v2 already dropped the old column or wrote values v1 cannot understand, artifact rollback may be unsafe.

## 8. Events and messages when rolling back only a consumer or producer

In event-driven systems, rolling back a producer does not recall published messages; rolling back a consumer does not undo executed side effects.

Example:

1. Orders v3 emits `OrderCreatedV3`.
2. Payment worker v4 already consumed part of the stream.
3. Notification worker v3 understands only the old schema.
4. The team rolls Orders back to v2.

Queues may still hold v3 events. Old consumers can keep failing if they cannot parse those payloads. Check:

- Schema version and event IDs.
- Producer version that emitted the events.
- Consumer groups/offsets or ack state.
- Processed vs. newly received/in-flight messages.
- Side effects already executed.
- DLQ, retry, and replay policies.
- Whether old consumers ignore new fields or require an adapter/roll-forward.

### Safe strategies

- Keep event schemas backward compatible within the support window.
- Deploy consumers supporting both old and new schemas before producers emit the new schema.
- Version events and use schema registries/contract tests where appropriate.
- Use idempotency/deduplication so replays never duplicate side effects.
- Pause consumers or quarantine malformed payloads when errors occur.
- Replay in batches only after fixing consumers and verifying business rules.

Never purge queues or arbitrarily reset offsets to "go back." Doing so drops work or re-executes completed transactions.

## 9. Impact of partial rollback on distributed transactions

A workflow may span multiple services and regions without a single ACID transaction covering all side effects. Rolling back a service changes only future code paths; it does not revert already-advanced workflow state.

Order flow example:

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    v
Authorize Payment
    |
    v
Confirm Order
    |
    v
Send Notification
~~~

If failure strikes after authorizing payment but before confirming the order, rolling back checkout does not release inventory or void authorization. You need workflow state machines, idempotency, and compensating actions.

### Sagas and compensation

Sagas break workflows into steps paired with compensating actions:

| Completed step | Possible compensating action | Limitations |
|---|---|---|
| Reserve inventory | Release reservation | Reservation may expire or stock may already be picked |
| Authorize payment | Void authorization | Depends on provider and transaction status |
| Capture payment | Refund | Does not erase charge history; may incur fees/delay |
| Create shipment | Cancel shipment | May be impossible once parcel is dispatched |
| Send email | Cannot recall email | May send corrective notice |

Compensation is a new business transaction, not a physical undo. Execute it only based on verified state and business rules; never blanket-refund/cancel transactions simply because a service rolled back.

## 10. Rolling back a single region in multi-region systems

Multi-region architectures may run active-active, active-passive, tenant home-region, or region-isolated models. Rollback mechanics depend on routing and data ownership.

Questions before shifting traffic out of a region:

- Is that region writing authoritative data?
- What is the current replication lag and consistency state?
- Do remaining regions have capacity for extra traffic?
- Are sessions, tokens, caches, and sticky routing region-bound?
- Do data residency or locality requirements apply?
- Are background jobs/consumers running concurrently across regions?
- How long do DNS/global load balancers take to converge?
- Is there split-brain risk or two regions taking authoritative writes simultaneously?

### Active-passive

In active-passive, the primary region serves traffic while standby receives replication. Rolling back workloads in the primary region can be simpler if database authority stays put. However, failing traffic over to passive requires verifying replication caught up to the target point and coordinating database promotion properly.

### Active-active

In active-active, multiple regions serve traffic and write data concurrently. Reverting one region creates version skew against others. Ensure API/event/schema compatibility, conflict resolution, and idempotency. If the failing region keeps emitting bad events or writes, isolate its writers before shifting routes.

### Home-region / tenant affinity

If each tenant has a home region, you can roll back the service in that region or migrate tenants elsewhere. Moving tenants requires accounting for data, sessions, keys, encryption, jobs, and write authority—never just DNS changes.

## 11. Coordinating traffic during partial rollback

Routing is the common lever to isolate a failing candidate or region. Pinpoint the exact traffic control layer.

| Mechanism | Scope | What to verify |
|---|---|---|
| Kubernetes Service selector | Pods within one cluster | Labels/endpoints and readiness |
| Ingress/Gateway route | Host/path/header/backend | Route accepted, backend health, caches |
| Service mesh | Service-to-service, subsets/weights | Destination rules, retries, timeouts, mTLS, endpoints |
| Regional load balancer | Backends/zones/regions | Health, weights, connection draining |
| Global traffic manager/DNS | Regions or origins | TTL, propagation, health policies, client caches |
| Feature flag/cohort routing | Tenants/clients/features | Flag consistency, fallbacks, audit |

### Route rollback sequence

1. Determine which candidate receives traffic and actual percentages.
2. Stop ramping traffic and freeze rollouts.
3. Confirm stable backends are healthy, have capacity, and are state-compatible.
4. Shift traffic stepwise or drop candidate to 0% depending on severity.
5. Watch route convergence, in-flight requests, and errors/latency.
6. Keep the candidate isolated for investigation rather than deleting before capturing evidence.
7. Reconcile requests that entered the candidate without completing.

Never assume DNS or load balancer edits take effect instantaneously. Keep-alives, connection pools, DNS caches, and session affinity can keep sending requests to the old backend for a while.

## 12. Rollback ordering across a dependency graph

No single ordering fits every architecture. Still, a sound guiding principle is **stop further bad mutations first, route traffic back to compatible paths next, and only then swap artifacts/state**.

Reference sequence:

1. Pause promotion and block subsequent rollouts.
2. Disable features or halt producers generating bad data/events if they are the fault source.
3. Pause consumers/workers risking wrong side effects; preserve messages safely.
4. Confirm stable backends and dependencies have capacity.
5. Shift traffic/routes away from failing candidates or regions.
6. Roll back independent services if state and contracts allow.
7. Handle backlogged messages, in-flight transactions, and started workflows.
8. Evaluate data repair, compensation, or roll-forward.
9. Reconcile across regions/services and reopen traffic in stages.
10. Confirm SLOs and business invariants before closing the incident.

Sometimes consumers must roll back before producers; other times producers must stop first to avoid emitting more incompatible events. Base ordering on the dependency graph, queue state, and side effects—never apply a blind checklist.

## 13. Choosing rollback or roll-forward for part of a system

| Dimension | Partial rollback fits when | Roll-forward usually fits when |
|---|---|---|
| Artifact | Old version runs cleanly and has capacity | Old code is incompatible with current state |
| API/events | Old contracts remain supported | New events/schemas emitted and consumers need new handling |
| Database | Schema kept backward compatibility | Destructive migration or irreversible data transformation ran |
| Side effects | None occurred or handling is clear | Transactions happened and downstream logic must fix forward |
| Region | Another region can absorb traffic safely | Data/authority not ready to fail over |
| Shared dependency | Stable is not overloaded | Rollback increases load or creates version conflicts |
| Verifiability | Traffic/state post-rollback can be clearly measured | A new fix is needed to align components to valid state |

### Cases where blind rollback must be avoided

- Old service cannot parse new schemas/events.
- A migration deleted data needed by old code.
- Producers emitted events old consumers cannot deserialize.
- Payments or side effects committed and rolling back risks duplicates.
- Backup region lacks replication up to the needed point.
- Stable backend lacks capacity for returning traffic.
- Old version contains security vulnerabilities or is decommissioned.

In these cases, prioritize containment, preserve state, roll forward, or execute controlled compensating migrations.

## 14. Orchestration and release management across services/regions

A multi-component release should have a release manifest/record capturing desired versions, dependencies, and actual state everywhere.

Information to track:

- Release ID and artifact digest per service.
- Cluster/region/namespace and rollout status.
- API contracts, schemas, and event versions.
- Dependency graph and rollout ordering.
- Traffic weights/cohort routing.
- Migration IDs and data backfill progress.
- Feature flags/config versions.
- Gates, soak windows, and promote/rollback decisions.
- Service, region, and data owners.

### Do not equate a release ID with a single uniform version number

An overall release can legitimately comprise heterogeneous service versions. Example:

| Component | Stable | Candidate | State after partial rollback |
|---|---|---|---|
| Gateway | v2 | v3 | v2 |
| Checkout | v4 | v5 | v4 |
| Pricing | v2 | v3 | v3 (kept) |
| Payment worker | v3 | v4 | v3 |
| Orders schema | v6 | v7 | v7 (expanded schema kept) |

This can be a completely valid state if Checkout v4 works with Pricing v3 and Orders schema v7. There is no need to force every component back to the same version number. Document verified combinations for operations and investigation.

### Orchestrator guardrails

- Allow promotion only when dependency contracts pass.
- Block contract migrations while old consumers remain active.
- Prevent rolling back a service if state compatibility is unverified.
- Use locks/leases so two pipelines cannot mutate routes concurrently.
- Audit-log traffic weights and release states.
- Support per-service or per-region pause/hold.
- Enforce clear health gates and timeouts.
- Surface partial rollout/partial rollback states rather than a single coarse pass/fail label.

## 15. Observability during partial rollback

After a partial rollback, dashboards must show which versions serve where and which version combinations requests/events traverse.

Required telemetry dimensions:

- Service name, service version, release ID, and artifact digest.
- Region, cluster, namespace, zone, and route/backend.
- API version, event schema version, and client version.
- Stable/candidate subsets or traffic cohorts.
- Error rate, latency percentiles, traffic share, and saturation.
- Dependency call targets/versions and timeouts/retries.
- Queue lag, oldest message age, DLQs, consumer groups/offsets.
- Data replication lag, conflicts, and reconciliation status.
- Workflow/transaction states and side-effect statuses.

### Before-and-after rollback checks

| Signal | Before rollback | To confirm after rollback |
|---|---|---|
| Candidate traffic | Share hitting faulty version | Drops to 0 or approved cap |
| Stable traffic | Load on stable backends | Rises within capacity without saturation |
| Errors | Errors by service/region/version | Returns to baseline |
| Latency | p95/p99 by route and region | Recovers within SLO |
| Dependencies | Pool, DB, cache, downstream load | Not overloaded by shifted traffic |
| Queues/events | Lag, retries, DLQs, in-flight | Consumers progress cleanly without loss/duplicates |
| Data | Mismatches, schema version, replication lag | Invariants verified and recovery owner assigned |

Never look solely at global aggregate metrics. One small region can stay broken while the global error rate drops.

## 16. Controlling sessions, caches, and long-lived connections

Partial rollback can cause a client to hit different versions or regions across requests. Evaluate:

- Are sessions shared across versions/regions?
- Do cookies/tokens encode versions, key IDs, or region affinity?
- Are cache keys namespaced by schema/version?
- Do connection pools or keep-alives hold connections to old backends?
- Do WebSocket/gRPC streams require draining or reconnection?
- Do sticky sessions keep pinning users to a faulty candidate?
- Do distributed locks/leases have owners in the rolled-back region?

If session formats changed, preserve old-session reading within the rollback window. If cache schemas changed, use versioned namespaces or controlled dual-reads. Never wipe shared caches solely to force reloads if doing so risks a cache stampede.

## 17. Region-specific rollback risks

| Risk | Scenario | Control |
|---|---|---|
| Data loss | Target region has not replicated latest writes | Check replication position/lag and RPO before failover |
| Split-brain | Two regions accept authoritative writes simultaneously | Fencing tokens, leader/leases, explicit promotion procedures |
| Duplicate processing | Two regions run consumers/jobs concurrently | Idempotency, partition ownership, distributed coordination |
| Session loss | Local sessions/caches missing in receiving region | Shared sessions or re-auth/recovery flows |
| Data residency | Tenant shifted to region barred from storing its data | Residency-aware routing policies and legal boundaries |
| Capacity overload | Healthy region receives full traffic from failed region | Load testing, headroom, staged traffic shifts, admission control |
| DNS convergence | Clients keep hitting old origin | TTLs, health-based routing, connection draining, verification |
| Event ordering | Replication/replay delivers events out of order | Sequences/versions, idempotency, reconciliation |

Regional failover and regional rollback are related yet distinct. Failover shifts serving to another region; rollback reverts a subset of artifacts/configs to a prior version. Sometimes failover comes first to cut impact before rolling back services in the broken region.

## 18. Partial rollback runbook

Runbooks must specify scope, compatibility checks, and action order. A template:

### A. Declare and contain

1. Confirm incident, release ID, and affected services/regions/cohorts.
2. Assign incident commander and service/data owners.
3. Pause rollouts/promotions and lock other pipelines off shared dependencies.
4. Halt producers/workers/features emitting bad side effects if needed.
5. Preserve logs, traces, event IDs, release state, and evidence.

### B. Assess compatibility

1. Map the dependency graph of the failing component.
2. Identify active caller/provider versions.
3. Check API, schema, event, and cache compatibility.
4. Inventory completed and in-flight transactions, messages, and side effects.
5. Verify stable backends/regions have sufficient capacity.
6. Decide on rollback, roll-forward, compensation, or isolation.

### C. Execute scoped rollback

1. Pick the smallest scope meeting impact-reduction goals.
2. Shift traffic/weights or routes per plan.
3. Roll back artifacts/configs only when state is compatible.
4. Pause/replay queues per policy and verify idempotency.
5. Do not alter database/region authority without data owner approval.
6. Monitor each step and halt if metrics/data gates fail.

### D. Reconcile and verify

1. Reconcile requests, transactions, events, and side effects.
2. Check replication lag, conflicts, and per-region consistency.
3. Confirm actual stable/candidate version maps match intent.
4. Run critical journeys and contract tests.
5. Monitor SLOs, queues, and dependencies after traffic shifts.
6. Document residual risks, owners, deadlines, and closure criteria.

## 19. Decision example: rolling back Checkout in one region

**Context:** An e-commerce platform runs Region A and Region B. Checkout v5 rolled out to both regions. Region A is healthy; Region B fails order creation because v5 sends a new `delivery_window` field to Pricing v2, which in Region B does not support that field yet. Orders schema v7 was expanded and is compatible with both checkout v4 and v5. Some test orders were created, with no payment captures yet.

### Part A — Assess

1. Confirm failures occur only in Region B and identify affected routes/requests.
2. Check compatibility between Pricing v2 and Checkout v4.
3. Confirm schema v7 still supports Checkout v4.
4. Inspect queues/events emitted by Checkout v5 and whether consumers understand them.
5. Check test orders, idempotency, and payment state.
6. Confirm Region A does not depend on Region B's failing routes.

### Part B — Choose approach

If Checkout v4 can read/write schema v7 and works with Pricing v2, route Region B exclusively back to Checkout v4. Keep Region A on v5 and keep schema v7. If Checkout v4 cannot parse emitted events, retain a consumer adapter/roll-forward to drain old/new events before completing rollback.

### Part C — Execute

1. Pause v5 rollout in Region B.
2. Leave Region A untouched.
3. Shift Region B traffic back to Checkout v4 stepwise.
4. Verify gateways/load balancers route properly.
5. Monitor Checkout v4 errors/latency and capacity.
6. Handle in-flight requests and v5 events per contracts.
7. Reconcile test orders and sandbox payments.

### Part D — Verify

1. Region B receives zero Checkout v5 requests outside investigation scope.
2. Checkout v4 succeeds with Pricing v2 and Orders schema v7.
3. Region A continues serving v5 normally.
4. Queues/consumers show no DLQ spikes or abnormal lag.
5. Data consistency and SLOs pass.
6. Record the actual version map and plan Pricing/Checkout fixes before the next rollout.

### Result log sheet

| Item | Evidence to retain |
|---|---|
| Scope | Affected services, regions, tenants/cohorts, and releases |
| Dependency | Caller/provider graph and running versions |
| Compatibility | API/schema/event/cache matrix for remaining versions |
| Traffic | Before/after routes/weights, backend health, convergence |
| Data | Migration versions, record/event/transaction state |
| Side effects | Executed payments, inventory, notifications, and jobs |
| Recovery | Artifact rollback, route rollback, roll-forward, or compensation |
| Observability | Errors, latency, traffic, saturation, queues, replication |
| Verification | Critical journeys, data reconciliation, SLOs |
| Follow-up | Owners, known risks, deadlines, verified release combination |

## 20. Lab completion criteria

Learners complete the lesson when they can:

1. Explain why distributed systems often require partial rollbacks.
2. Distinguish artifact, service, component, traffic, region, and data rollbacks.
3. Build dependency graphs and compatibility matrices for version skew.
4. Assess blast radius and select the smallest safe rollback scope.
5. Verify API, database schema, event, and cache compatibility prior to rollback.
6. Handle distributed transactions, queues, side effects, and saga compensation.
7. Analyze differences across active-passive, active-active, and tenant/home-region regional rollbacks.
8. Orchestrate traffic via Services, Gateways, meshes, regional/global load balancers, or feature flags.
9. Choose rollback vs. roll-forward based on state and compatibility.
10. Build runbooks, orchestration guardrails, and telemetry for partial rollbacks.
11. Reconcile data and verify SLOs while services/regions run heterogeneous versions.

In multi-service or multi-region systems, a valid recovered state does not necessarily mean every component reverted to the same release number. What matters is that the remaining combination of services, APIs, schemas, events, and regions is compatible, traffic flows to the right targets, data matches business invariants, and side effects are accounted for. When dependency graphs, compatibility matrices, and runbooks are prepared ahead of time, partial rollback shrinks blast radius without creating a distributed state harder to control than the original incident.
