# Verifying Platform Limits Before Applying the Same Strategy to Every Service

> **Chapter:** Serverless Deployment  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime, resources, and risk level. Learners practice shifting traffic, health checking, observing releases, ensuring data compatibility, and rolling back on Kubernetes or the cloud.

## Learning Objectives

After this lesson, learners can:

1. Explain why you cannot apply the exact same Recreate, Rolling Update, Blue-Green, or Canary strategy to every serverless service.
2. Distinguish versions, revisions, aliases, deployment slots, routes, and triggers across serverless models.
3. Verify whether a platform supports traffic splitting, warm-up, health gates, rollback, and promotion for a given workload type.
4. Assess quotas, concurrency, timeouts, memory, CPU, storage, payloads, networking, and scaling before release.
5. Distinguish HTTP request traffic from event/message traffic, batch invocations, and scheduled executions.
6. Design rollouts for HTTP functions, asynchronous workers, scheduled jobs, and serverless container services.
7. Recognize cold starts, scale-to-zero, connection storms, retries, duplicate delivery, and state compatibility issues.
8. Verify actual traffic-splitting behavior rather than inferring from configured weights.
9. Plan rollbacks accounting for data, side effects, emitted events, and credentials.
10. Build a platform capability matrix, preflight checklist, and per-service runbook.

## 1. Why Can't One Deployment Strategy Fit Every Serverless Service?

Serverless is not a single runtime model. An application can run as an HTTP-triggered function, an event consumer, a scheduled function, a serverless container, or an edge worker. Platforms expose different primitives for releasing and shifting traffic.

Some platforms build immutable versions and let you switch aliases or routes. Some create new revisions and support traffic splitting across revisions. Some offer deployment slots for environment swaps. Some functions are triggered solely via event sources and have no HTTP endpoint for percentage request splitting.

Thus, even though all are called Canary, execution differs:

- For an HTTP service, requests can be split toward a new revision.
- For a function invoked via an alias, a share of invocations can shift to the new version if the invocation type and routing primitive support it.
- For a queue consumer, you must coordinate consumer versions, subscriptions, concurrency, offsets/checkpoints, and retries.
- For a scheduled job, you can run a parallel test against isolated inputs or switch schedule ownership; there is no request traffic to split 5%.
- For an edge worker, limits on CPU, execution time, streaming, and propagation may differ from regional functions.

**Deployment strategies must rest on actual platform capabilities and workload semantics.** A traffic-weight feature may exist in one product yet not apply to a different trigger, region, or generation.

## 2. Distinguishing Deployment Strategies from Platform Primitives

### 2.1. Recreate

Recreate stops the active version and introduces the new version. In serverless, this does not necessarily mean operators manually terminate and recreate instances; the platform may manage instance lifecycles.

Recreate can suit cases where:
- A scheduled task or singleton consumer must guarantee a single owner.
- Two versions cannot run concurrently due to side effects or protocols.
- A maintenance window and downtime are acceptable.
- Checkpoints and safe stop/start procedures exist.

Risks:
- Processing gaps for events/requests.
- Events accumulating in queues.
- In-flight jobs interrupted mid-execution.
- Retries producing duplicate side effects.
- No data rollback simply by running the old version again.

### 2.2. Rolling Update

Rolling Update gradually replaces old instances or workload slices with new ones. Many serverless platforms hide instance replacement behind a new revision; users cannot directly tune `maxSurge`/`maxUnavailable` as in a Kubernetes Deployment.

Some platforms simply ensure a new revision is deployed and shift traffic via platform mechanics. Therefore, distinguish:
- Platform instance rollout: platform replaces instances of the same revision.
- Application revision rollout: shifting traffic between two revisions/versions.
- Consumer rollout: replacing worker pools reading queues or streams.

Do not equate "deploy succeeded" with achieving a percentage-based rolling rollout as intended.

### 2.3. Blue-Green

Blue-Green maintains two separate environments or versions:
- Blue continues serving.
- Green is deployed, verified, and warmed up.
- Traffic or triggers cut over to Green.
- Blue is retained during the rollback window.

In serverless, Blue and Green may be:
- Two function versions.
- Two aliases or route targets.
- Two service revisions.
- Two deployment slots.
- Two worker deployments/subscriptions.
- Two schedules or job runners.

A critical prerequisite is data and side-effect compatibility. If both write to the same database or process the same messages, a single-writer, deduplication, or replication strategy is required.

### 2.4. Canary

Canary directs a portion of workload to the new version, observes it, and gradually increases exposure. Canary is viable only when a mechanism exists to isolate and control that workload slice.

Forms include:
- Percentage of HTTP requests.
- Percentage of invocations via an alias.
- Routing by header/cookie/tenant.
- Subsets of events/partitions/consumers.
- Subsets of users or accounts.
- A slice of batch inputs.
- A group of regions or edge locations.

Not every trigger supports percentage splitting. For queue consumers, the message share processed by each version depends on subscriptions, consumer groups, partition assignments, visibility timeouts, and retry semantics.

## 3. Platform Capability Matrix Before Designing a Rollout

Before picking a strategy, build a capability matrix for the exact product, generation, region, and trigger.

| Capability | Verification Question | Impact on Strategy |
|---|---|---|
| Immutable version/revision | Can a new version be created without altering the running one? | Needed for clean Blue-Green/Canary rollbacks |
| Traffic splitting | Can requests be split across versions/revisions? | Prerequisite for HTTP Canary |
| Split granularity | Do weights apply per request, connection, session, or instance? | Determines precision of exposure |
| Trigger support | Do aliases/routes support HTTP, queues, streams, and schedules equally? | Prevents assuming uniform behavior |
| Warm-up | Can candidate initialize before receiving traffic? | Lowers cold-start risk |
| Health gate | Are readiness/startup/health checks and deployment gates available? | Determines promotion eligibility |
| Rollback | Can traffic point back to the previous version/revision? | Required for Blue-Green and Canary |
| Scale limits | Min/max instances, concurrency, and burst quotas? | Candidate capacity |
| Execution limits | Timeout, CPU, memory, payload, storage? | Workload feasibility |
| Network | VPC, egress, private endpoints, IP allowlists? | Whether candidate reaches dependencies |
| Observability | Are metrics/logs/traces tagged by version/revision? | Ability to evaluate Canary |
| State | How long do local disk, memory, sessions, and checkpoints last? | Determines compatibility/rollback |
| Event retry | At-least-once, retries, DLQ, ordering? | Prevents duplicates and dropped events |
| Cost | Are idle/min instances or duplicate environments billed? | Blue-Green cost |
| Region availability | Are capabilities/quotas identical across regions? | Multi-region promotion |

The matrix must be populated from current documentation and verified in the actual account/region. A documented feature may not be enabled for your subscription, plan, runtime version, or region.

## 4. Distinguishing Types of Platform Limits

### 4.1. Hard Limits, Quotas, and Configured Limits

Three commonly confused concepts:

- **Hard/service limits:** limits enforced by the product or runtime.
- **Quotas:** allowances granted per account, project, subscription, or region; sometimes increasable upon request.
- **Configured limits:** limits set by operators, such as max instances, concurrency, or timeouts lower than platform maximums.

Record all three. Even if a service is configured to scale to 1,000 instances, if the account quota permits only 100 concurrent executions, a rollout can still throttle.

### 4.2. Limits by Region and Account

Quotas can be scoped by:
- Account/project/subscription.
- Region.
- Function/service.
- Runtime or SKU/plan.
- Concurrent executions.
- Requests per second.
- Provisioned/reserved capacity.
- Network, IP, storage, or API resources.

Never extrapolate staging quotas to conclude production has matching capacity. Verify quotas in the exact target account, region, plan, and workload.

### 4.3. Limits Change Over Time

Quotas, SKUs, runtime generations, and routing features evolve. Learning materials should teach the verification process rather than hardcoding static numbers without product/version context.

When exact numbers are needed, document:
- Product and generation.
- Region.
- Plan/SKU.
- Verification date.
- Current hard limit and granted quota.
- Official doc link or quota console reference.
- Approver and load-test results.

## 5. Traffic Splitting: Knowing Where Weights Apply

### 5.1. Request Weight Is Not Necessarily User Weight

A gateway may split requests by weight. If the same user sends multiple requests, they may hit both versions unless affinity or stable assignment exists.

When a consistent experience is required:
- Choose the assignment unit: user, tenant, session, or request.
- Use deterministic hashing/consistent assignment if supported.
- Record cohorts for comparison.
- Never put raw tokens/PII into routing keys.
- Define behavior when users reconnect or switch regions.

### 5.2. Connections and Streaming

With HTTP keep-alive, HTTP/2, WebSockets, or gRPC streams, gateways may choose a backend upon establishing the connection. Subsequent requests/messages reuse that backend.

Verify whether weights apply per:
- Request.
- Connection.
- Session.
- Client/user.
- Instance.

Do not equate 10% of connections or 10% of instances with 10% of requests. Measure actual request/message shares per version.

### 5.3. Traffic Propagation

When updating weights:
1. Record the current route/revision.
2. Update weights with the release ID.
3. Wait for control plane and data plane convergence.
4. Check accepted/ready/programmed status if exposed.
5. Measure actual requests by version.
6. Proceed only once routes converge and telemetry suffices.

If route updates have propagation delays, never push consecutive weight changes before confirming the previous update took effect.

## 6. HTTP Functions and Serverless Containers

### 6.1. HTTP Functions

HTTP functions are typically invoked via URLs or gateways. Check:
- Are separate version/alias/revision endpoints available?
- Can traffic route by weight to each version?
- Can candidate stay off public traffic while allowing internal tests?
- What are timeout and response streaming limits?
- Are there request/response body size limits?
- Do cold starts occur on scale-from-zero?
- Is there a per-instance concurrency limit?
- Are minimum instances or provisioned capacity available?
- Are startup/health checks available to drop unhealthy instances?

Without native traffic splitting, an upstream gateway or router can be added, though adding a routing tier introduces extra failure modes and latency.

### 6.2. Serverless Containers

A serverless container platform may create a new revision whenever configuration or images change. Revisions are typically immutable once created; traffic can shift between revisions if supported.

Check:
- Can a revision receive traffic via a dedicated URL/tag?
- Can weights split across multiple revisions?
- Can an old revision remain deployed with zero traffic?
- Do minimum instances apply per service or per revision?
- Is per-instance concurrency configurable?
- Are startup probes and request timeouts appropriate?
- Can revisions scale to zero when receiving no traffic?
- Does traffic splitting preserve session affinity?

Do not confuse revision traffic splitting with instance-level rolling updates. Users can control traffic percentages across revisions without controlling exact old/new instance counts.

### 6.3. Cloud Run-Style Revision Routing Example

Conceptual model:

```yaml
service: catalog-api
revisions:
  - name: catalog-v17
    traffic_percent: 95
  - name: catalog-v18
    traffic_percent: 5
promotion:
  next_step: 10
  require:
    - sufficient_samples
    - error_rate_within_guardrail
    - latency_within_slo
    - dependency_capacity_ok
```

This is illustrative pseudoconfiguration, not a standard manifest for any specific provider. Syntax and semantics must be pulled from documentation for the product in use.

### 6.4. Function Versions and Aliases

Some function platforms support publishing immutable versions and pointing aliases to versions. Weighted alias routing can shift a fraction of invocations to another version.

Verify:
- Which invocation types support weighted routing?
- Do triggers call a function version, alias, or specific ARN/resource ID?
- Can one or multiple candidate versions be added?
- Do weights apply per invocation or differently?
- Does provisioned concurrency bind to aliases or versions?
- Can event source mappings point to aliases, and with what restrictions?
- Does rolling back an alias affect running invocations?

Never assume every trigger follows aliases automatically. HTTP APIs, event source mappings, schedules, and direct invocations can maintain independent targets.

## 7. Event-Driven Functions and Queue Consumers

### 7.1. Event Traffic Differs from HTTP Traffic

Queues or streams usually lack a request router where you can set a 95/5 weight. Event sources distribute by:
- Consumer group.
- Partition assignment.
- Batch size.
- Poller concurrency.
- Subscription/filter.
- Visibility timeout.
- Offset/checkpoint.
- Retry/DLQ.

Splitting consumer or instance counts does not guarantee exact message ratios. A hot partition can dominate the workload.

### 7.2. Two Consumer Versions Reading the Same Queue

If stable and candidate read the same queue without explicit partitioning/consumer groups:
- Messages may be processed by either version arbitrarily.
- Both may process the same logical event if the source permits redelivery.
- Ordering can break.
- Candidate may produce incompatible side effects.
- Code rollback cannot recall processed events.

Design consumer ownership, idempotency keys, deduplication, and output versioning.

### 7.3. Canary for Queue Workers

Options include:

**Shadow processing:** candidate receives copies of events and writes comparison outputs in isolation; never produces production side effects.

**Dedicated canary subscription:** a subset of events routes/copies to a dedicated subscription. Ensure it does not inadvertently consume or acknowledge production messages ahead of stable.

**Partition canary:** dedicate specific partitions or shards to the candidate if the system supports explicit assignment.

**Controlled consumer rollout:** step up candidate concurrency or consumer share when protocols and ordering permit.

Select an approach matching the broker's and event source's semantics. Never assume a queue supports percentage routing like an HTTP gateway.

### 7.4. Retries, Duplicates, and Dead-Letters

Event-driven rollouts must verify:
- Delivery semantics: at-most-once, at-least-once, or source-specific guarantees.
- Retry policies and maximum attempts.
- Visibility timeouts/ack deadlines.
- DLQ routing and redrives.
- Ordering guarantees.
- Batch failure behavior.
- Partial batch responses.
- Idempotency/deduplication.
- Poison message handling.

A failing candidate can trigger repeated retries, inflate queue age, and overload downstream dependencies. Canaries need guardrails on queue lag, retry counts, DLQ growth, and processing duration—not solely function error rates.

## 8. Scheduled Functions and Batch Workloads

### 8.1. No Traffic Percentage to Split

An hourly cron job has no 5% of requests to route. Alternatives include:
- Running the candidate against sample inputs.
- Running dry-runs and comparing outputs.
- Creating a separate candidate schedule that emits no side effects.
- Using feature gates for a subset of tenants/data partitions.
- Switching schedule ownership at a controlled boundary.

### 8.2. Avoiding Duplicate Runs

If both stable and candidate run on the same schedule, both could simultaneously:
- Send invoices.
- Compute payroll.
- Send notifications.
- Delete data.
- Finalize settlements.
- Generate reports or exports.

Require single-run locks, run IDs, idempotency keys, and output publishing gates. A scheduled run must have a clear single owner per business window.

### 8.3. Batch Canary

Example: candidate processes 1% of inputs or a single partition:
1. Snapshot an immutable input manifest.
2. Pick a representative sample.
3. Run candidate writing to isolated staging output.
4. Compare row counts, checksums, and business invariants.
5. Verify runtime, memory, retries, and dependency load.
6. Publish only after validation passes.
7. Expand input batch by batch.
8. Store run IDs and checkpoints for resumability.

Never let two versions write official output for the same inputs without deduplication and ownership controls.

## 9. Cold Starts, Warm-Up, and Capacity

### 9.1. Cold Starts Are Part of Rollout Risk

A new candidate may lack warm instances. First invocations may need to:
- Download packages/images.
- Initialize runtimes.
- Load dependencies.
- Set up networking.
- Build connection pools.
- Load models/caches.
- Execute initialization code.

Light canary traffic may hit mostly cold instances, yielding higher latency than baseline. If min instances/provisioned capacity are supported, warm the candidate before ramping traffic.

### 9.2. Warm-Up Must Not Cause Side Effects

Warm-up endpoints or initialization invocations must:
- Never create orders/payments.
- Never emit real events.
- Never write unintended production data.
- Never trigger scheduled jobs.
- Never consume real messages without a plan.
- Never bypass authorization.

Use safe health/readiness paths or explicitly tagged test events.

### 9.3. Concurrency and Scale-Out

Per-instance concurrency affects required instance counts and per-instance load.

Examples:
- Excessive concurrency causes memory pressure, connection pool contention, or high latency.
- Insufficient concurrency spawns many instances and raises cold starts/costs.
- Max instances set too low causes throttling.
- Max instances set too high risks database connection storms.
- Scale-to-zero lowers costs yet increases cold-start latency.

Capacity planning must evaluate both function concurrency and downstream limits—databases, caches, APIs, NAT gateways, connection caps, and message brokers.

### 9.4. Dedicated Candidate Capacity

Blue-Green typically requires capacity for both environments during overlap. Canary requires sufficient capacity for the candidate at target traffic shares plus sufficient stable capacity if rolling back.

Calculate:
- Baseline peak RPS/invocations.
- Candidate traffic share.
- Concurrency and duration.
- Instance CPU/memory.
- Connection pools per instance.
- Dependency request rates.
- Burst/scale-up rates.
- Min/max instances and quotas.
- Capacity needed for rollback if candidate fails.

Do not simply multiply traffic percentage by instance counts. Execution duration and concurrency can shift resource requirements nonlinearly.

## 10. Time, Resource, and Payload Limits

### 10.1. Execution Timeouts

Some serverless runtimes have fixed or plan-bounded execution timeouts. If workloads run longer:
- Requests may be terminated.
- Events may retry.
- Jobs may require checkpoint/resume.
- Clients may time out before the runtime.
- Side effects may commit even though responses are lost.

Check timeouts across function, gateway, client, event source, and downstream dependencies. End-to-end deadlines must span the entire chain, not just runtime limits.

### 10.2. CPU and Memory

CPU may scale with memory or plan settings. Some runtimes throttle CPU bursts or account CPU time separately from wall-clock time.

Check:
- Memory limits and OOM behavior.
- CPU allocation.
- CPU throttling/bursts.
- Initialization time.
- Local ephemeral storage.
- Temporary file limits.
- File descriptor/process/thread limits.
- Package/image sizes.
- Architecture/runtime compatibility.

### 10.3. Payloads and Streaming

Serverless endpoints may cap:
- Request bodies.
- Response bodies.
- Event payloads.
- Header sizes.
- Batch sizes.
- Streaming durations.
- WebSocket/session lifetimes.
- Message sizes.

If a release enlarges payloads or enables streaming, verify every intermediary: gateway, function runtime, event source, proxies, clients, and downstream services.

### 10.4. Local Filesystems and Memory Are Not Durable State

Instances can be terminated or scaled to zero. Local filesystems are usually ephemeral and bounded; memory lasts only for the instance's lifetime.

Never store:
- Sole copies of session state.
- Sole copies of checkpoints.
- Durable queue offsets.
- Files needed after an invocation completes.
- Critical locks lacking an external coordinator.

Move durable state into databases, object storage, queues, or managed state stores. If using local caches, provide clear fallbacks and invalidation.

## 11. Network, Identity, and Security Constraints

A new revision may run yet fail to reach dependencies due to differing network/identity configuration.

Preflight checks must cover:
- VPC/VNet attachments and subnets.
- NAT/egress capacity.
- Private endpoint/DNS resolution.
- Security groups/firewalls/network policies.
- Static egress IPs if downstream services use allowlists.
- Managed identities/service accounts.
- IAM permissions for secrets, databases, queues, and object storage.
- TLS trust stores and certificates.
- Regions and data residency.
- Secret versions and rotation.
- Cross-account/project access.

A candidate can be Ready in staging yet fail in production due to differing IAM roles, private DNS, or network quotas. Health gates must verify real dependencies in the target environment.

## 12. Rollback Semantics: Changing Routes Does Not Reverse State

### 12.1. Code/Revision Rollback

When platforms keep immutable versions/revisions, rollback can be:
- Pointing an alias back to the previous version.
- Setting candidate traffic weight to 0.
- Switching service traffic back to the previous revision.
- Swapping slots back.
- Re-enabling the old consumer version.
- Restoring schedule ownership.

These actions only redirect new workloads. Running invocations, acknowledged events, open streams, or committed side effects are not reversed.

### 12.2. State Rollback

Assess:
- Are database schemas backward-compatible?
- Did the candidate write data in a new format?
- Can the old consumer read emitted events?
- Can acknowledged messages be replayed?
- Did a job already publish outputs?
- Did cache keys/serialization change?
- Did a feature flag trigger an irreversible workflow?
- Are old credentials still valid?
- Are compensations or forward fixes needed?

### 12.3. Rollback Windows

Keep old versions, configs, and required permissions available for a reasonable rollback window. However, do not retain expired secrets indefinitely or maintain unnecessary resources.

Define:
- Version retention periods.
- Criteria for deleting old revisions.
- Retention for outputs/checkpoints.
- When to contract schemas.
- When to revoke credentials.
- Who approves closing the rollback window.

## 13. Platform Group Capability Examples

The following table guides preflight questions rather than claiming all products or plans share identical capabilities.

| Platform Group | Common Primitives | What Must Be Verified |
|---|---|---|
| Function platform with versions/aliases | Published versions, aliases, weighted routing | Which triggers support aliases/weights, provisioned capacity, concurrency, and rollback |
| Serverless containers with revisions | Immutable revisions, traffic allocation, min/max instances | Route semantics, session affinity, startup/readiness, request timeouts |
| Platforms with deployment slots | Dedicated slots and swaps | Slot availability per plan, warm-up, swap behavior, sticky settings, and external state |
| Event-driven functions | Event source mappings, consumers/subscriptions, retries | Concurrency, partitioning, ordering, batch retries, DLQ, and duplicates |
| Edge/serverless workers | Version/route propagation, isolate runtimes | CPU/time limits, global propagation, storage, streaming, and regional behavior |
| Scheduled/batch services | Job versions, schedules, run IDs | Concurrency policies, overlaps, checkpoints, retries, and output promotion |

### 13.1. AWS Lambda-Style Versions and Aliases

Some function platforms provide immutable versions and aliases pointing to versions. Verify routing configurations, invocation types, event source mappings, concurrency, and provisioned capacity for the exact way triggers call the function.

Do not assume every event source or schedule uses weighted alias routing like HTTP/API Gateway. Inspect actual resource targets and failure behavior.

### 13.2. Azure Functions-Style Deployment Slots and Plans

Some Azure Functions hosting plans support deployment slots; capabilities, slot counts, and semantics can vary by plan/runtime/generation. Verify available slots, which settings are slot-sticky, whether connections/secrets swap, and how trigger listeners behave during swaps.

Do not treat a slot swap as a transaction spanning databases, queues, or external side effects.

### 13.3. Google Cloud Run-Style Revisions and Function Generations

Cloud Run services use a revision and traffic-allocation model. However, function products/generations, triggers, and service exposure methods can differ. Verify revision traffic splitting, tagged URLs, min instances, concurrency, timeouts, startup behavior, and event integrations for your exact product.

Do not infer that every function trigger accepts percentage traffic splitting merely because the underlying container platform supports splitting traffic across revisions.

### 13.4. Edge Runtimes

Edge runtimes typically prioritize latency and broad code distribution, yet impose different constraints on CPU time, memory, local storage, network APIs, streaming, and rollout propagation.

Check:
- Version propagation to edge locations.
- Whether region/cohort traffic splitting exists.
- How quickly global rollbacks propagate.
- Whether an eventual propagation window exists.
- Whether logs/traces resolve by version and location.
- Whether candidates can stay confined to a subset of locations.

## 14. Decision Matrix for Selecting a Serverless Strategy

| Condition | Recreate | Rolling / Gradual Instance Update | Blue-Green | Canary |
|---|---|---|---|---|
| Stateless HTTP with revision routing | Less preferred | Platform may manage instances automatically | Appropriate | Ideal when weights exist |
| Function with aliases/versions | Direct alias switch possible if downtime planned | Platform-dependent | Appropriate | Appropriate when triggers support weighted routing |
| Queue consumer | Only with controlled stop/start | Replace consumers by group/partition | Two isolated consumer groups | Canary by partition/subscription |
| Scheduled job | Switch owner at boundary | Replace run version | Two runs/staging outputs | Input/sample canary |
| Stateful workflow | High risk without checkpoints | Only if mixed-version compatible | Requires state replication/ownership | By cohort or workflow stage |
| Edge worker | Depends on route/version support | Platform-managed propagation | Can retain old version | Needs rollout scope/traffic split support |

### 14.1. Choose Recreate When

- Workloads cannot run two versions concurrently.
- Clean stop/run boundaries exist, such as batch schedules.
- Downtime or backlogs are acceptable.
- Checkpoints, retries, and idempotency exist.
- Side effects are controlled.

### 14.2. Choose Gradual/Rolling When

- The platform manages instance replacement and health.
- The application is mixed-version compatible.
- Revision/instance rollouts are observable.
- Per-request traffic shares do not require explicit control.
- The runtime exposes suitable rollout semantics.

### 14.3. Choose Blue-Green When

- Separate revisions/slots/versions exist.
- Candidate can warm up and test independently.
- Clean route/alias/trigger cutovers exist.
- Capacity suffices for two environments.
- State/data are compatible or replicated.
- Fast route rollback is required.

### 14.4. Choose Canary When

- Cohorts or traffic shares can be controlled.
- Per-version metrics exist.
- Samples suffice to detect regressions.
- Guardrails and promotion steps are defined.
- Candidate has matching capacity.
- Rollback can cut exposure without corrupting state.

If native traffic splitting does not exist, a routing layer can be built, though added latency, availability, security, propagation, and operational overhead must be factored in. When event triggers lack routing splits, design canaries around partitions/subscriptions or samples instead of simulating HTTP percentages.

## 15. Practical Examples: Three Services, Three Deployment Approaches

### 15.1. Service A — HTTP Image Metadata Function

Characteristics:
- Handles short HTTP requests.
- Holds no per-instance state.
- Has dedicated revisions/versions.
- Gateway supports weighted routing.
- Metrics carry version labels.

Deployment approach:
1. Publish candidate revision.
2. Warm candidate with safe health/test requests.
3. Verify quotas and min/max capacity.
4. Shift 1% traffic.
5. Monitor errors, p95/p99, CPU/memory, and dependencies.
6. Ramp 5%, 10%, 25%, 50% per gates.
7. Reach 100% when passing.
8. Retain old revision through rollback window.

### 15.2. Service B — Queue-Based Invoice Worker

Characteristics:
- Consumes queue messages.
- Has invoice-writing side effects.
- Messages can redeliver.
- Ordering per account/partition matters.

Do not naively split 95/5 via HTTP weights. Deployment approach:
1. Verify idempotency and invoice uniqueness.
2. Create a separate candidate consumer group/subscription or partition canary if broker supports it.
3. Shadow a sample if possible without publishing invoices.
4. Compare computed results and business invariants.
5. Shift a bounded partition/cohort to the candidate.
6. Monitor queue age, retries, DLQ, duplicates, and processing duration.
7. Expand across partitions once gates pass.
8. Roll back consumer ownership; resolve already-acked messages/side effects via compensation if needed.

### 15.3. Service C — Daily Settlement Job

Characteristics:
- Runs once per day.
- Reads large inputs and writes financial outputs.
- No HTTP request traffic.
- Long-running, requiring checkpoints.

Deployment approach:
1. Pin input manifest and run ID.
2. Run candidate on a sample or isolated partition.
3. Write staging output.
4. Compare checksums, row counts, and business totals against baseline.
5. Verify runtime, memory, retries, and dependency quotas.
6. Expand partition by partition.
7. Publish outputs only after validation and approval.
8. On failure, halt publishing, preserve checkpoints, and execute compensation/forward recovery.

### 15.4. Lessons from the Three Services

One module can contain an HTTP function, a queue consumer, and a scheduled job. All three are serverless yet use distinct rollout primitives. Choose strategies based on trigger type, state, side effects, and measurability.

## 16. Preflight Checklist Before Every Serverless Release

| Category | Verification Question | Evidence to Save |
|---|---|---|
| Product identity | Right product, generation, runtime, plan/SKU? | Platform inventory |
| Region/account | Right region and account/project/subscription? | Deployment target |
| Versioning | Immutable versions/revisions/slots available? | Release metadata |
| Routing | Does trigger support traffic splitting? | Capability test |
| Split semantics | Weight by request, connection, session, or event? | Routing test |
| Health | Startup/readiness/health gates present? | Health report |
| Warm-up | Can candidate warm safely? | Warm-up result |
| Quotas | Concurrency, instance, and request quotas sufficient? | Quota snapshot |
| Scaling | Min/max instances and scale-to-zero appropriate? | Capacity plan |
| Runtime | Timeout, CPU, memory, and storage sufficient? | Load test |
| Payload | Body/event/batch/streaming limits met? | Contract test |
| Network | VPC, DNS, egress, NAT, and private endpoints work? | Connectivity test |
| Identity | IAM/service accounts scoped properly? | Permission test |
| Secrets | Versions and rotation compatible? | Secret reference/audit |
| State | Sessions, local disk, caches, and checkpoints handled? | State design |
| Events | Retries, ordering, DLQ, duplicates, and replays handled? | Event contract |
| Observability | Metrics/logs/traces tagged with version labels? | Dashboard |
| Sample | Enough traffic/events to evaluate? | Observation plan |
| Rollback | Can traffic route back? Is state compatible? | Rollback rehearsal |
| Cost | Overlap/min instances/egress within budget? | Cost estimate |
| Compliance | Regions/data residency and retention accurate? | Compliance check |
| Concurrency | Locks/owners exist for side-effecting triggers/jobs? | Coordination policy |
| Audit | Who promoted, when, and on what evidence? | Release record |

## 17. Runbook: Verify Capabilities Before Picking a Rollout

### Step 1 — Characterize the Workload

Document:
- HTTP, event, queue, stream, schedule, or batch.
- Request/message duration.
- State and side effects.
- Ordering/deduplication requirements.
- Peak rates and concurrency.
- Dependencies and data sensitivity.

### Step 2 — Verify the Platform

Within the actual account/region/plan:
- Create a candidate revision/version.
- Check routing primitives and trigger targets.
- Check quotas/concurrency.
- Check timeouts, payloads, memory, and storage.
- Check warm-up and health gates.
- Check route/version rollback.
- Check event retries/ordering if applicable.

### Step 3 — Test Failure Modes

- Candidate cold starts.
- Candidate scale-out.
- Quota exhaustion/throttling.
- Unavailable dependencies.
- Route propagation delays.
- Event redelivery.
- Function timeouts.
- Rollback during in-flight invocations.
- Secret/config revision mismatches.

### Step 4 — Select Strategy

Document clearly:
- Strategy and rationale.
- Scope.
- Promotion steps.
- Samples/windows.
- Capacity headroom.
- Guardrails.
- Rollback triggers.
- Data/side-effect recovery.

### Step 5 — Release and Record Evidence

- Pin artifact digests/versions.
- Record config/secret reference revisions.
- Save quota snapshots and test results.
- Record actual traffic/event shares.
- Record promote/pause/rollback decisions.
- Retain release lineage and audits.

## 18. Common Mistakes

1. **Assuming every serverless service supports percentage Canary.** Event triggers or scheduled jobs may lack request routers; use partitions, subscriptions, or samples.
2. **Confusing version/revision with traffic splitting.** Having immutable versions does not guarantee routing weights; verify primitives separately.
3. **Assuming alias routing covers all triggers.** HTTP and event sources may point to different resources; inspect actual targets.
4. **Treating platform-managed instance rollouts as user-controlled RollingUpdates.** Platforms may hide `maxSurge`/`maxUnavailable`; claim only the control actually exposed.
5. **Failing to verify production quotas.** Staging works yet production throttles; check account, region, and plan.
6. **Ramping candidate traffic without capacity.** Candidate throttles or overloads dependencies; load test and set appropriate max instances.
7. **Ignoring cold starts.** Candidate hits high latency on initial requests; warm up and measure cold-start distributions.
8. **Letting min instances cause unexpected costs.** Blue-Green keeps two revisions warm; calculate overlap costs.
9. **Confusing instance share with request share.** Connection reuse and session affinity skew ratios; measure requests by version.
10. **Letting stable and candidate consume the same queue without ownership.** Duplicates or broken ordering; use consumer groups/partitions and idempotency.
11. **Using shadow processing that still emits side effects.** Duplicate invoices/events; isolate outputs and disable publishing.
12. **Retrying events without idempotency.** Repeated side effects; enforce keys and deduplication.
13. **Rolling back routes without checking state.** Candidate-written data may be incompatible; verify schemas/events/outputs.
14. **Skipping network/IAM checks on new revisions.** Candidate starts yet cannot reach private dependencies; run connectivity and permission tests.
15. **Leaving config/secrets out of sync across revisions.** New version boots with unexpected config/secrets; pin revisions and check applied state.
16. **Treating warm-up invocations as harmless requests.** They can mutate production data; use safe health paths/test events.
17. **Running a scheduled candidate on the same production schedule.** Duplicate side effects; enforce run locks and staging outputs.
18. **Ignoring payload/timeout/streaming limits.** Releases fail only on large inputs or long requests; test boundaries.
19. **Lacking metrics by version or revision.** Cannot evaluate Canary; attach versions to logs, traces, and metrics.
20. **Promoting repeatedly before routes converge.** Unclear which weights are active; wait for propagation and confirm actual shares.
21. **Keeping old versions too long or deleting too early.** One wastes money, the other loses rollback; define retention and rollback windows.
22. **Using one runbook across functions, workers, and batches.** Differing trigger/state semantics; create runbooks per workload class.

## 19. Self-Check Questions

**Question 1.** Why is having versions/revisions insufficient to conclude a platform supports Canary?

*Answer hint:* Versions only create immutable artifacts/revisions. Canary also requires route/alias/trigger primitives capable of distributing a portion of the workload to the candidate and observing outcomes.

**Question 2.** Why can't you assume splitting 5% of messages works like splitting 5% of HTTP requests?

*Answer hint:* Queues/streams use consumer groups, partitions, offsets, batching, and retries. Message distribution depends on broker assignments and semantics rather than necessarily having a weighted router.

**Question 3.** How does a quota differ from a configured limit?

*Answer hint:* A quota is the allowance granted to an account/project/region/plan; a configured limit is a cap set by operators. A hard limit is an upper bound imposed by the product/runtime.

**Question 4.** Why must a candidate warm up before traffic increases?

*Answer hint:* Fresh instances may need to download code/images, initialize runtimes, and connect to dependencies. Warm-up measures cold starts and prevents initial user requests from bearing the full initialization cost.

**Question 5.** When can Blue-Green trigger a connection storm?

*Answer hint:* When both revisions maintain warm capacity and simultaneously open connection pools to databases or downstream services. Calculate total instances and connections across both environments.

**Question 6.** Why is rolling back routes insufficient for event-driven functions?

*Answer hint:* Already-acknowledged events or committed side effects do not automatically revert. Replay/compensation, idempotency, and event/data compatibility are required.

**Question 7.** How should a scheduled job perform Canary without request traffic?

*Answer hint:* Run against samples/partitions or dry-runs writing staging outputs, compare invariants, then expand inputs and publish per gates.

**Question 8.** What must be verified before using weighted routing?

*Answer hint:* Whether triggers support weights, whether weights apply per request/connection/session, route propagation, sticky behavior, retries, health, capacity, and per-version metrics.

## Conclusion

Serverless does not eliminate deployment constraints; it shifts part of instance and routing control to the platform. Before selecting Recreate, Rolling Update, Blue-Green, or Canary, verify product/generation, triggers, versioning, traffic splitting, health gates, quotas, concurrency, timeouts, resources, networking, state, and rollback semantics in your exact account, region, and plan.

HTTP services can use weighted revision routing, whereas queue workers require consumer/partition strategies and scheduled jobs require input samples, checkpoints, and output staging. Separate capacity from exposure, measure actual workload per version, and inspect side effects before promoting. A strategy is valid only when platform primitives support it, the workload is compatible, and operators have sufficient evidence to halt or roll back safely.
