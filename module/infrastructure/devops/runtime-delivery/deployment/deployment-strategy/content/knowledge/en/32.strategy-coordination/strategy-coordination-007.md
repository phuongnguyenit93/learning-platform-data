# Designing Service-Specific Strategies for Dependent Multi-Service Systems

In a multi-service system, a single release can affect APIs, databases, events, queues, caches, and shared workflows. If every service changes versions on a single rigid schedule, one incompatible change in a service can break multiple business flows. Conversely, if each team deploys completely independently without managing contracts and dependency order, a new version of one service may be incompatible with an older version of another.

This lesson belongs to the **Strategy Coordination** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners will design tailored deployment strategies for dependent multi-service systems, build dependency graphs, determine provider/consumer rollout order, manage compatibility windows for APIs/events/schemas, orchestrate releases per service, establish workflow-wide gates, and plan cross-service rollback/roll-forward on Kubernetes or cloud.

## 1. Why do multi-service systems require deployment coordination?

A user workflow typically traverses multiple services:

~~~text
Web / Mobile
    |
    v
API Gateway
    |
    v
Checkout Service
    |              \
    v               v
Pricing Service   Inventory Service
    |               |
    +-------+-------+
            |
            v
        Order DB
            |
            v
       Event Broker
            |
      +-----+------+
      |            |
      v            v
 Payment       Notification
 Service       Service
~~~

A change in Checkout may require a new API from Pricing, a new field in Order DB, and a new event for Notification. Each service may have its own owning team, release schedule, and deployment approach. You cannot assume all components upgrade simultaneously.

Common causes of cross-service failures:

- A new consumer calls an API not yet supported by the provider.
- A producer emits a new event schema that old consumers cannot parse.
- A new service writes a database field that old services do not understand.
- A migration drops a field while another service still reads it.
- A feature flag is enabled on service A before service B is deployed compatibly.
- One region has moved to the new version while another region remains on the old version.
- Autoscaling one service overloads a shared dependency.
- Rolling back a single service returns a workflow to an incompatible version skew state.

Therefore, coordinate by dependencies and compatibility, not merely by a list of services.

## 2. Build a dependency graph before creating a release plan

A dependency graph describes which service calls, reads, writes, or emits data to which other service. Distinguish dependency types because they dictate different deployment orders.

### Dependency types

| Type | Example | What to verify when deploying |
| --- | --- | --- |
| Synchronous API | Checkout calls Pricing | API contracts, timeouts, retries, auth, and version compatibility |
| Database/shared schema | Order and Reporting read the same schema | Migration order, read/write compatibility, and rollback |
| Event producer/consumer | Order emits `OrderCreated` | Schema evolution, ordering, replay, and consumer support |
| Queue/job | Checkout enqueues fulfillment jobs | Payload compatibility, idempotency, and retries |
| Cache/shared state | Multiple services use Redis | Key format, TTL, invalidation, and namespaces |
| Identity/security | Multiple services verify tokens | Issuer, audience, signing keys, and claim compatibility |
| Infrastructure | Multiple services share gateway/mesh | Routes, certificates, quotas, policies, and capacity |

### Example dependency graph

~~~text
                  API Gateway
                       |
                       v
                  Checkout API
                  /        \
                 v          v
             Pricing     Inventory
                 \          /
                  \        /
                   v      v
                   Order DB
                       |
                       v
                  Event Broker
                  /          \
                 v            v
             Payment      Notification
~~~

If a service is both a provider and a consumer, identify both inbound and outbound edges. For instance, Checkout calls Pricing while also emitting `OrderSubmitted` to Payment. Changing Checkout's contract may require coordinating with both Pricing and Payment.

### What should a dependency graph record?

Each edge should record:

- Provider and consumer.
- Protocol: HTTP/gRPC, SQL, event, queue, or cache.
- Current contract/schema version.
- Verified backward/forward compatibility bounds.
- Criticality and affected business flows.
- Owners on both ends.
- Timeouts, retries, and failure behavior.
- Region, shard, or tenant scope.
- Test/monitoring evidence.

Do not rely solely on static architecture diagrams. Use service catalogs, tracing, API gateway logs, event registries, and repository references to verify actual dependencies. Dynamic dependencies may shift by feature flag or tenant routing.

## 3. Distinguish provider-first and consumer-first

Deployment order depends on whether the change resides in the provider or the consumer.

### When the provider expands an API

If a provider adds an endpoint/field without breaking the old contract:

1. Deploy the provider supporting both old and new contracts.
2. Verify the new provider still serves old consumers.
3. Deploy consumers to start using the new capability.
4. Observe consumer/provider metrics.
5. Remove the old contract only after zero consumers use it and the compatibility window closes.

This is typically safe for additive changes.

### When a consumer needs a new capability

A consumer must not be deployed calling a capability that does not yet exist on the provider. Either the provider supports the capability first, or the consumer uses a feature flag enabled only after the provider is ready.

### When a change is breaking

Changing deployment order alone cannot solve a breaking change. A compatibility phase is required:

- The provider supports both v1 and v2.
- Consumers gradually migrate from v1 to v2.
- Telemetry confirms zero remaining v1 traffic.
- Only after the compatibility window closes is v1 retired.

If two contracts cannot be maintained simultaneously, an approved downtime migration/cutover or maintenance window is required.

### Deployment order matrix

| Change | Recommended order | Condition before next step |
| --- | --- | --- |
| Provider adds optional field | Provider → Consumer | Old consumers continue working |
| Provider adds new endpoint | Provider → Consumer enables feature | Endpoint health/auth/quotas pass |
| Consumer switches to new API | Provider supports new API → Consumer | Contract tests and fallbacks ready |
| Producer emits new event schema | Consumers read new schema → Producer switches format | Both old and new consumers supported during overlap |
| Database adds column | Expand schema → New app → Backfill → Contract last | Old/new apps read and write compatibly |
| Remove old API/field | Migrate all consumers → confirm zero usage → remove | Zero callers within defined window |
| Change token claims/keys | Verifier supports new keys/claims → issuer switches → retire old keys | Rotation window and token lifetimes accounted for |

## 4. Designing compatibility windows

A compatibility window is the period during which different versions or contracts coexist. It can outlast the deployment itself because queues, caches, sessions, and older clients persist.

Example for an API:

~~~text
Time -------------------------------------------------------->

Provider:   v1 + v2 supported ---------------------- retire v1
Consumer A: v1 -------- deploy -------- v2
Consumer B: v1 ---------------- deploy -------- v2
Mobile:     old clients -------------------------- expire
Queue:      old events ---------------------------- drain
~~~

During the window, the provider must continue supporting un-upgraded consumers. Never retire API v1 simply because internal services are on v2 if mobile clients or partners still call v1.

### Determining window length

Account for:

- Rollout duration across all services and regions.
- Rollback window duration.
- Cache/session/token TTLs.
- Queue retention and oldest message age.
- Offline or scheduled consumers.
- Mobile/web client update cadence.
- Partner integration release cycles.
- Data backfill and reconciliation.
- Contract deprecation notices if applicable.

Compatibility windows should have an owner, start date, exit criteria, and metrics proving the old contract can be retired.

## 5. Expand–migrate–contract for shared databases

Database migrations are common failure points when multiple services read/write the same schema. Never deploy destructive changes in the same step as new code while old services remain active.

### Process

1. **Expand:** add new columns/tables/indexes without breaking old code.
2. **Deploy compatible code:** new code reads/writes old and new schemas per plan.
3. **Migrate/backfill:** migrate data with checkpoints, rate limits, and reconciliation.
4. **Switch reads/writes:** transition services to the new fields/formats.
5. **Observe:** confirm zero reads/writes against legacy structures.
6. **Contract:** drop legacy fields/tables only after compatibility and rollback windows close.

### Example renaming `customer_name` to `display_name`

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

After expansion:

- Old code continues reading/writing `customer_name`.
- New compatible code can read both, preferring `display_name` when present.
- Batch-backfill `display_name` from `customer_name`.
- Switch writers to the new field and observe.
- Only after all old consumers stop, consider dropping `customer_name`.

Never drop old fields right after deploying one new service. A nightly reporting job might still read the old field hours later.

### Caution with dual-write

Writing both fields preserves compatibility, yet risks inconsistency if one write succeeds and the other fails. Prefer single-database transactions, controlled triggers/CDC, or a migration state machine. Define the authoritative data source and reconciliation.

## 6. Event and queue compatibility between producers and consumers

Producers and consumers typically deploy independently. Messages can outlive releases, be retried, or be replayed from a DLQ. Hence, new consumers must read old events as long as needed, and new producers must emit events active consumers can understand.

### Safe sequence

1. Extend consumers to read both old and new schemas.
2. Deploy new consumers and verify old events still process cleanly.
3. Switch producers to emit the new schema.
4. Monitor parse errors, retries, lag, and DLQ.
5. Wait for old messages to finish processing or prepare a replay plan.
6. Retire the old schema only when queues/streams/DLQs hold no remaining events requiring support.

### Schema evolution

- Add optional fields before making them required.
- Provide sensible defaults for old consumers.
- Never alter the meaning of existing fields without versioning.
- Consumers ignore unknown fields when contracts permit.
- Keep event IDs stable for idempotency.
- Preserve ordering and partition keys.
- Include producer/schema versions in metadata.

### Poison messages and replay

If a new event breaks old consumers, messages may retry and land in a DLQ. Before replaying, verify whether side effects already occurred. Replay using a consumer version with schema support and idempotency; never blindly resend all events.

## 7. API compatibility between services and clients

API contracts must be managed across providers, internal consumers, and external clients.

Typically safer changes:

- Adding a new endpoint.
- Adding an optional response field.
- Adding a query parameter with a compatible default.
- Extending an enum if consumers handle unknown values.

Riskier changes:

- Removing/renaming fields.
- Changing data types.
- Altering field semantics or units.
- Changing auth scopes or token claims.
- Changing status codes/error behaviors.
- Reducing timeouts or payload limits.

### Contract testing

Consumer-driven contract tests verify the provider meets consumer expectations. Provider contract tests catch breaking changes before promotion.

A release gate may require:

- Contract tests for all registered consumers.
- Backward-compatibility tests against prior versions.
- Unknown/optional field tests.
- Error semantics and timeout tests.
- Auth/scope/tenant context tests.
- Payload size and rate limit tests.

Do not check syntax alone; check behavior and semantics. For example, keeping `amount` as a number while changing units from dollars/dong to cents is still a breaking change.

## 8. Choosing a tailored deployment strategy per service

Not every service in a business flow must use the same deployment strategy. Choose based on criticality, statefulness, traffic, dependencies, and rollback capability.

| Service type | Potentially suitable strategy | Rationale and conditions |
| --- | --- | --- |
| Stateless API gateway | Rolling Update or Blue-Green | Needs high availability and controlled route switching |
| Pricing API | Canary | Easy to measure latency/price correctness by route and cohort |
| Inventory writer | Rolling Update with compatibility gate | Must prevent duplicate writes and preserve consistency |
| Payment service | Canary/Blue-Green with strict gates | Financial side effects; needs idempotency and reconciliation |
| Notification worker | Rolling Update or consumer cohort | Needs schema compatibility, retries, and duplicate prevention |
| Batch job | Recreate with maintenance or versioned job | May need a single active writer and checkpointing |
| Stateful service | Rolling/Blue-Green per state migration plan | Requires session/data compatibility and draining |
| Low-risk internal tool | Recreate | Can accept a maintenance window |

These are guidelines, not rigid rules. A stateless service with non-idempotent side effects still carries high risk; a stateful service with well-externalized state can support Rolling Updates.

### Assigning strategies per service

Example:

- API Gateway uses Rolling Update with low `maxUnavailable`.
- Pricing uses Canary by region and route.
- Inventory uses Rolling Update after contracts/schemas are compatible.
- Payment uses Blue-Green with sandbox smoke tests and business gates.
- Notification worker uses consumer rollout with controlled concurrency and DLQ monitoring.

The release coordinator tracks cross-service gates without forcing every service to swap versions simultaneously.

## 9. Coordinating releases along the dependency graph

A multi-service release should follow structured phases:

### Phase 1 — Prepare

- Freeze dependency graph and contract changes.
- Assign owners, release ID, and risk tiers.
- Run contract tests, integration tests, and data migration reviews.
- Verify capacity of shared dependencies.
- Prepare dashboards, rollbacks, and feature flags.

### Phase 2 — Expand compatibility

- Expand provider APIs.
- Expand consumers to read new events/schemas.
- Expand database schemas.
- Deploy compatible versions without turning on new behavior yet.

### Phase 3 — Enable capability

- Turn on feature flags by cohort.
- Switch producers to emit new events.
- Switch consumers to call new APIs.
- Ramp traffic in increments behind gates.

### Phase 4 — Observe and promote

- Evaluate end-to-end business flows.
- Check errors/latency per service/version/region.
- Check queue lag, retries, data correctness, and dependency capacity.
- Promote or pause/roll back on evidence.

### Phase 5 — Contract and cleanup

- Confirm zero old consumers remain.
- Drain queue/session/cache compatibility windows.
- Remove legacy APIs/schemas in a separate release.
- Retire feature flags/temporary adapters.
- Close rollback windows and archive evidence.

Never fold contract cleanup into the same release that shifts traffic if rollback to old versions remains possible.

## 10. Orchestration and choreography

There are two ways to organize coordination:

### Orchestration

A release coordinator or pipeline drives steps along the dependency graph:

- Checks preconditions.
- Invokes each service's pipeline.
- Waits for health/contract gates.
- Opens the next step.
- Pauses or runs recovery when a gate fails.

The advantage is full workflow and state visibility. The downside is the coordinator can become complex or a bottleneck if overloaded with logic.

### Choreography

Services/pipelines emit state events and other services react per contract:

- Provider publishes `CapabilityReady`.
- Consumers deploy when conditions are met.
- A release controller observes events and aggregates state.

The advantage is higher team autonomy. The downside is difficulty reconstructing global ordering and state if events lack correlation IDs, schemas, or owners.

### Hybrid

Use an orchestrator for critical gates and choreography for inter-team status/notifications. Regardless of approach, you need:

- A shared Release ID.
- A versioned dependency graph.
- A state machine and timeouts.
- Retries/idempotency for pipeline actions.
- An audit trail.
- Pause/cancel semantics.
- A manual intervention path.

## 11. State machine for a multi-service release

A release coordinator can manage states:

~~~text
PLANNED
   |
   v
VALIDATED
   |
   v
COMPATIBILITY_EXPANDED
   |
   v
CANDIDATE_DEPLOYED
   |
   v
INTEGRATION_VERIFIED
   |
   v
TRAFFIC_PROMOTION
   |
   v
SOAKING
   |
   +-------> ROLLBACK / ROLL_FORWARD
   |
   v
PROMOTED
   |
   v
CONTRACT_CLEANUP
   |
   v
CLOSED
~~~

Each transition requires:

- Preconditions.
- Actor/automation identity.
- Timeout/deadline.
- Evidence.
- Retry behavior.
- Failure state.
- Recovery action.
- Owner.

If a service fails a gate, the coordinator must know which services have deployed and which contracts have expanded. Never assume reversing everything in strict backward order is safe, because database/event side effects may be irreversible.

## 12. Release trains vs. independent deployments

A release train groups changes onto a periodic release schedule. It helps when coordinating tightly coupled changes or integration test windows. However, release trains should not turn independent services back into a deployment monolith.

Independent deployment fits when:

- Contracts are backward/forward compatible.
- New features can be gated behind flags until dependencies are ready.
- Each service has sufficiently independent tests and telemetry.
- Per-service rollback/roll-forward is manageable.

Release trains fit when:

- Breaking changes require a coordinated cutover.
- Data migrations span multiple services.
- Protocol/identity changes require synchronization.
- Integration requires an end-to-end window.

You can release artifacts independently while using a shared release campaign to coordinate compatibility—often the right balance between team autonomy and cross-service safety.

## 13. System-wide traffic management

A Canary for one service is not necessarily a Canary for the entire workflow. If Checkout v2 calls Pricing v1 and Inventory v2, requests may traverse multiple version combinations.

### Version matrix

| Checkout | Pricing | Inventory | Outcome to verify |
| --- | --- | --- | --- |
| v1 | v1 | v1 | Current baseline |
| v2 | v1 | v1 | Is the new consumer compatible with old providers? |
| v2 | v2 | v1 | Is the new Pricing contract compatible with Inventory/Checkout? |
| v2 | v2 | v2 | Full workflow post-promotion |
| v1 | v2 | v1 | Is the new provider backward compatible with old consumers? |

Testing every permutation is not always necessary. Use the dependency graph and compatibility contracts to select combinations that can exist during rollout/rollback windows.

### Canary cohorts by business flow

When feasible, select cohorts by end-to-end request or tenant segment so steps of a workflow traverse compatible versions. However, avoid forcing all services onto the same version if they lack a shared release lifecycle.

Attach participating service release IDs to traces to identify actual version combinations. Monitor business success rates per workflow, not solely individual service health.

## 14. Capacity and shared dependencies during concurrent rollouts

Multiple services scaling up simultaneously can trigger a thundering herd against:

- Clusters/node pools.
- Container registries.
- Databases.
- Redis/caches.
- Message brokers.
- External API quotas.
- Network/NAT/load balancers.

### Build a total capacity budget

For each service, calculate:

- Desired replicas.
- Surge/overlap replicas.
- Startup/warm-up concurrency.
- Connection pool per instance.
- Request/queue rates.
- Shared dependency consumption.

Total database connections:

\[
C_{db,total} = \sum_{s=1}^{n} (N_s \times P_s) + C_{other}
\]

Where \(N_s\) is the maximum concurrent instances of service \(s\) and \(P_s\) is the maximum pool size per instance.

### Avoid simultaneous mass rollouts

- Stagger rollouts by dependency layer.
- Cap concurrent deployment campaigns.
- Rate-limit image pulls and warm-ups.
- Pre-scale node pools ahead of releases.
- Budget aggregate connections/queues/API quotas.
- Set autoscaling caps and environment quotas.
- Do not ramp traffic on multiple services simultaneously without knowing aggregate impact.

A candidate service may perform fine in isolation yet overload a shared database when other candidates warm up at the same time.

## 15. Cross-service observability

Per-service dashboards are necessary but insufficient. You need end-to-end views by business workflow and release campaign.

### Telemetry dimensions

- Release campaign ID.
- Service name and service version.
- Config/feature flag revision.
- Region/zone.
- Route/operation.
- Dependency name/version.
- Approved tenant cohort.
- Trace/correlation ID.
- Business operation ID.

### Signals to monitor

| Group | Metrics/signals |
| --- | --- |
| Service health | Error rate, p95/p99, saturation, readiness |
| Dependencies | Call latency, timeouts, retries, circuit breakers |
| Workflows | End-to-end completion, state transitions, and business failures |
| Messaging | Queue lag, oldest age, retries, DLQ, and schema errors |
| Data | Migration progress, replication lag, reconciliation mismatches |
| Routing | Version mix, traffic share, region/tenant cohorts |
| Capacity | Desired/Ready replicas, connection pools, quotas |
| Security | Auth failures, permission drift, certificate/key status |

### Tracing by release campaign

A trace can capture different service versions:

~~~text
Trace: checkout-flow-901
  API Gateway v8
    Checkout v5
      Pricing v3
      Inventory v4
      Order v6
        Event Broker
          Payment Consumer v2
          Notification Consumer v7
~~~

When a business flow breaks, knowing the exact version combination isolates the fault much faster than inspecting individual deployment dashboards.

Never put raw customer data or secrets into trace attributes. Use correlation references and proper access controls.

## 16. Quality gates at service and workflow levels

Both gate layers must coexist:

### Service-level gates

- Unit/integration/contract tests pass.
- Readiness and health pass.
- Errors/latency/capacity within thresholds.
- Security/policy gates pass.
- Artifact/config match the release.

### Workflow-level gates

- End-to-end business journeys complete.
- Cross-service state is consistent.
- Events/queues show no abnormal backlogs.
- Zero duplicate side effects.
- Data reconciliation passes.
- Critical region/tenant cohorts show no regressions.

A service can pass health checks while the workflow still fails due to contracts or business state. Never promote an entire campaign based solely on individual services returning HTTP 200.

### Promotion decisions

| Outcome | Action |
| --- | --- |
| All service and workflow gates pass | Proceed to next step |
| One service lacks capacity, code is healthy | Pause traffic and scale/pre-warm |
| Contract test fails | Halt dependent rollouts and fix contract |
| Workflow business failure | Hold traffic, isolate failing service/state |
| Data mismatch | Halt promotion, protect write paths, and reconcile |
| Security gate fails | Block promotion per policy |
| Shared dependency saturation | Stagger rollouts, cap concurrency, or shed load |

## 17. Cross-service rollback: not always reverse order

Rolling back one service can break another if contracts or state have already shifted.

Example:

1. Payment v2 emits event `PaymentAuthorizedV2`.
2. Order v2 stores new fields.
3. Notification v2 consumes the new event.
4. Rolling back Order to v1 fails because v1 cannot understand the new fields/events.

Reverting an image to an old version does not automatically revert data, events, or side effects. Assess compatibility and state prior to rolling back.

### Recovery options

- **Traffic rollback:** route requests back to the old version if state is compatible.
- **Config rollback:** restore config/feature flag revisions.
- **Roll-forward:** release a compatible fix when schemas/state cannot be reverted.
- **Adapters:** translate contracts/events for old versions.
- **Compensation:** handle business side effects that already executed.
- **Data repair:** repair data via checkpointed, audited runbooks.
- **Pause/containment:** stop consumers/traffic to avoid creating further drift.

### Rollback order considerations

- Which service is calling which service?
- Which consumers already received the new event schema?
- Which database fields were written?
- Which queues still contain new messages?
- Which caches/sessions changed formats?
- Which side effects are irreversible?
- Can the new provider remain backward-compatible while rolling back consumers?

Sometimes the safest path is keeping the new provider supporting both contracts, rolling back consumers to old behavior, and fixing the provider in a subsequent release. Rolling back every service at once is not always required.

## 18. Feature flags to separate deployment from releasing behavior

Feature flags enable deploying code first and activating behavior once dependencies are ready.

Example:

1. Deploy Pricing API supporting endpoint v2 before any consumer calls it.
2. Deploy Checkout with code calling endpoint v2 behind an off flag.
3. Verify both versions function.
4. Enable the flag for internal tenants.
5. Gradually expand cohorts and monitor.
6. Once stable, enable more broadly.
7. After the compatibility window, retire the old endpoint and remove the flag.

### Flag governance

- Assigned owner.
- Defined purpose and release reference.
- Cohort/region scope.
- Safe default value.
- Audit events on changes.
- Expiry/removal date.
- Never use flags to replace authorization.
- Avoid letting flags create an untested combinatorial explosion of versions.

Feature flags can become technical debt. Put flag removal in release cleanup and archive evidence.

## 19. Rollouts by region and tenant

Partitioned systems can roll out by region or tenant cohort to bound blast radius, provided data residency, replication, and routing semantics are understood.

### Region-by-region

1. Pick a lower-risk or staging-like region with representative traffic.
2. Verify local capacity and dependencies.
3. Deploy compatible providers/consumers.
4. Execute business journeys and check replication.
5. Promote to the next region.
6. Keep a stable region as a control if architecture allows.

Never extrapolate peak-load performance from a low-traffic region if traffic mixes differ.

### Tenant cohorts

- Start with internal or test tenants.
- Then choose a small cohort with representative data and traffic.
- Ensure routing keeps workflows consistent.
- Monitor tenant-specific business SLIs.
- Have a way to revert tenants to old behavior.

Never leave a tenant on a different data schema or feature flag undocumented; that can cause bugs confined to a single cohort.

## 20. Release coordination example for a Checkout workflow

**Context:** The system includes Checkout, Pricing, Inventory, Order, Payment, and Notification. The new release adds `delivery_window`, updates pricing calculations, and emits `OrderSubmitted` v2.

### Dependencies and changes

| Service | Change | Dependencies to coordinate |
| --- | --- | --- |
| Pricing | Add `quote` v2 endpoint | Checkout |
| Inventory | Return reservation token | Checkout, Order |
| Order | Add `delivery_window` and event v2 | Checkout, Payment, Notification |
| Payment | Read `OrderSubmitted` v2 | Order |
| Notification | Display delivery window | Order |
| Checkout | Call Pricing v2, Inventory reservation v2 | Pricing, Inventory, Order |

### Phased plan

**Phase A — Contract expansion**

1. Expand Order DB with nullable `delivery_window`.
2. Deploy Order consumer/provider able to read old and new schemas.
3. Deploy Payment and Notification able to read `OrderSubmitted` v1/v2.
4. Deploy Pricing supporting `quote` v1/v2.
5. Deploy Inventory supporting reservation tokens without requiring consumers to use them yet.

**Phase B — Compatible applications**

1. Deploy Checkout code capable of calling Pricing/Inventory v2 with the feature flag off.
2. Deploy Order code capable of writing `delivery_window` when provided.
3. Run contract and end-to-end tests across existing version combinations.
4. Check queue consumers, retries, idempotency, and DLQs.

**Phase C — Enable behavior**

1. Enable feature flag for internal tenants.
2. Verify quote, reservation, order, payment, and notification.
3. Open 5% tenant cohort.
4. Monitor business completion, duplicate payments, reservation expiry, and queue lag.
5. Expand cohorts by gates.

**Phase D — Promote and clean up**

1. Expand feature to remaining tenants/regions.
2. Backfill `delivery_window` and reconcile.
3. Confirm zero v1 consumers/producers remain in the compatibility window.
4. Retire API/event v1 in a separate release.
5. Contract obsolete database fields if any.
6. Remove feature flag and close the campaign.

### Rollback conditions

- If Pricing v2 fails, turn off the flag so Checkout reverts to `quote` v1.
- If Payment consumer v2 fails after event v2 was emitted, retain a compatible adapter/consumer and drain queues before rolling back Order.
- If Order DB contains new data, ensure old code ignores new fields or reads defaults.
- If payment side effects are uncertain, reconcile before replaying.
- If a region fails, pause regional promotion and verify replication/routing before failing over.

## 21. Practice: building a multi-service deployment campaign

### Part A — Draw the dependency graph

1. List services, databases, queues, events, and external APIs.
2. Record providers/consumers and owners.
3. Tag contract/schema versions.
4. Identify synchronous and asynchronous dependencies.
5. Mark critical business flows and data boundaries.

### Part B — Define compatibility

1. List breaking/additive changes.
2. Create a version compatibility matrix.
3. Choose provider/consumer order.
4. Build expand–migrate–contract for databases.
5. Define event retention/DLQ replay support.
6. Define feature flags and compatibility windows.

### Part C — Choose strategies per service

1. Select Recreate/Rolling/Blue-Green/Canary by state, risk, and SLO.
2. Set dedicated capacity, traffic, and health gates.
3. Identify which services need canary cohorts.
4. Check shared dependencies when multiple services roll out.
5. Build the release coordinator state machine.

### Part D — Execution and recovery

1. Deploy compatible providers/consumers.
2. Run end-to-end tests across version combinations.
3. Enable features by cohort.
4. Monitor service-level and workflow-level metrics.
5. Simulate a dependency failure.
6. Pause/roll back/roll forward based on compatibility and data state.
7. Reconcile data and close the compatibility window.

### Result log sheet

| Item | Evidence to retain |
| --- | --- |
| Dependency graph | Services, providers/consumers, protocols, and owners |
| Contracts | API/event/schema versions and compatibility matrix |
| Release campaign | Campaign ID, phases, dependency order, and timeline |
| Strategy | Strategy per service and selection rationale |
| Capacity | Replicas/instances, surge, shared dependency budgets |
| Gates | Contract, health, SLO, business, and data gates |
| Traffic | Region/tenant cohorts, weights, and observed shares |
| Compatibility | API/schema/event/session windows and deprecations |
| Recovery | Rollback/roll-forward/adapter/compensation plans |
| Data | Migrations, backfills, reconciliation, and side effects |
| Observability | Trace version matrix, queue lag, business SLIs |
| Closure | Cleanup, flag removal, contract retirement, and owner |

## 22. Common coordination mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Deploying consumer before provider | Consumer calls nonexistent API | Provider expands capability first |
| Producer emits new event before consumer | Message parsing fails and hits DLQ | Consumers support new schema before producer |
| Dropping DB fields right after deploy | Older services/jobs break | Expand–migrate–contract |
| Assuming all services run the same version | Version skew breaks workflows | Compatibility matrix and versioned traces |
| Rolling back everything in reverse order | State/events cannot revert | Inspect state and pick per-service recovery |
| Testing each service only in isolation | End-to-end contracts fail | Workflow-level integration gates |
| Canary measuring only service metrics | Broken business flows go unseen | Business SLIs and data reconciliation |
| Multiple services warming up simultaneously | Shared DB/cache/broker overloaded | Stagger rollouts and capacity budgets |
| Feature flags lacking owners/expiry | Untested behavior combinations accumulate | Flag lifecycle and cleanup |
| Retiring APIs on internal deploy schedules | Mobile/partners/queues still have old callers | Usage telemetry and compatibility windows |
| Release coordinator missing timeouts/state | Pipelines hang or execute wrong steps | State machines, deadlines, and recovery actions |
| Missing release campaign ID | Hard to correlate events across pipelines | Shared correlation ID and audit trail |

## 23. Practice completion criteria

Learners complete this lesson when they can:

1. Build a dependency graph for a multi-service system.
2. Distinguish synchronous, database, event, queue, cache, and infrastructure dependencies.
3. Identify providers/consumers and determine proper rollout order.
4. Design compatibility windows for APIs, events, schemas, tokens, and clients.
5. Apply expand–migrate–contract to databases.
6. Maintain producer/consumer compatibility when events retry or replay.
7. Select tailored deployment strategies per service by risk/state/SLO.
8. Coordinate releases via orchestrator, choreography, or hybrid models.
9. Establish service-level and workflow-level quality gates.
10. Coordinate traffic ramping, capacity, and shared dependencies.
11. Observe version matrices, business flows, and data correctness.
12. Choose rollback, roll-forward, adapters, compensation, or containment based on state.
13. Manage feature flags, region/tenant cohorts, and deprecations.
14. Build a deployment campaign with evidence and cleanup criteria.

In a multi-service system, deployment safety comes from compatible contracts and intentional transition ordering. Each service can use a different strategy, provided versions can coexist during the compatibility window and end-to-end workflows are verified. When the dependency graph, release campaign, capacity, health/business gates, and recovery plan are linked by a single release ID, teams can deploy independently while still controlling cross-service impact.
