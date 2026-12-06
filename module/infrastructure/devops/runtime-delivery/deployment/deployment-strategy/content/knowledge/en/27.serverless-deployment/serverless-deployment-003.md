# Evaluating the Impact of Cold Starts, Concurrency, and Execution Limits

## 1. Three Factors Determining Serverless Latency and Load Capacity

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

Serverless enables teams to deploy code or containers without managing all underlying servers themselves. The platform provisions execution environments automatically, scales instance counts based on demand, and reclaims resources when load drops. However, scaling behavior and billing models introduce three problem areas that must be designed for from the start:

- **Cold start:** additional time spent when the platform must create or restore an execution environment before handling an invocation.
- **Concurrency:** the number of invocations/requests processed simultaneously. Concurrency directly affects serving capacity, dependency connection counts, and cost.
- **Execution limits and quotas:** limits on execution duration, memory, CPU, payloads, storage, execution environment counts, and account/region quotas.

These three factors are tightly coupled. Cold starts increase duration and can drive concurrency up. High concurrency can hit quotas or open too many database connections. Low limits can cause invocations to be throttled, retried, or queued; retries in turn increase load further.

After this lesson, learners can:

1. Explain the invocation lifecycle and causes of cold starts.
2. Distinguish between cold starts, warm invocations, and scale-out.
3. Evaluate the impact of package size, runtime, initialization, and dependencies.
4. Estimate concurrency from request rate and duration.
5. Distinguish reserved concurrency, provisioned concurrency, and scaling limits.
6. Design backpressure, queues, retries, timeouts, and dead-letter handling.
7. Identify execution limits and quotas to verify before a release.
8. Evaluate impacts on database connections, downstream services, and cost.
9. Measure cold starts, throttling, duration, and queue age per version.
10. Design Canary/Blue-Green deployments and rollbacks for functions or serverless services.

## 2. Execution Environments and the Invocation Lifecycle

### 2.1. What Is an Execution Environment?

An execution environment is the runtime unit the platform uses to execute a function or container. It typically includes:

- The runtime or process launching the application.
- Code/package or container image.
- Allocated memory, CPU, and resource limits.
- Environment variables and configuration.
- Network identity and access permissions.
- Runtime state that persists across the environment's lifecycle.

The platform may reuse an environment across multiple invocations, though retention duration and reuse policies are not guaranteed. As load rises, the platform can create additional environments; as load drops, environments may be reclaimed.

For serverless functions, an environment typically handles one invocation at a time, though some platforms and runtime models support concurrency within a single instance. For serverless containers or managed container services, one instance may process multiple requests concurrently depending on configuration. Do not apply a single concurrency assumption across all providers.

### 2.2. Cold and Warm Invocation Lifecycle

~~~mermaid
flowchart TD
    A["Request / event arrives"] --> B{"Reusable environment available?"}
    B -->|Yes| C["Warm invocation"]
    B -->|No| D["Allocate execution environment"]
    D --> E["Download / mount code or image"]
    E --> F["Start runtime and extensions"]
    F --> G["Run initialization code"]
    G --> H["Initialize clients and dependencies"]
    H --> I["Cold invocation starts handler"]
    C --> J["Run handler"]
    I --> J
    J --> K["Return result / acknowledge event"]
    K --> L{"Environment retained?"}
    L -->|Yes| M["May serve later invocation"]
    L -->|No| N["Environment reclaimed"]
~~~

A cold invocation can include multiple steps:

1. The scheduler selects capacity and allocates an execution environment.
2. The runtime or container is started.
3. The code package, layers, or image are downloaded/mounted if needed.
4. Runtime extensions and agents start up.
5. Module initialization and static initialization run.
6. Clients to databases, caches, or APIs are created.
7. The handler begins processing the request.

Warm invocations typically skip most allocation and initialization steps, yet still incur handler execution time, network latency, and dependency calls.

### 2.3. Cold Starts Are Not Just the First Call After Deploy

Cold starts can occur when:

- A function is newly created or a new version is deployed.
- The platform scales from zero.
- Load increases and additional environments are needed.
- Old environments have been reclaimed.
- A zone or instance pool is expanded.
- A runtime or container image needs to be re-initialized.
- Provisioned capacity is insufficient for actual concurrency.

Thus, a function running stably for hours can still experience cold starts during traffic bursts or scale-out.

### 2.4. Cold Starts and Warm Invocations Are Distributions, Not Fixed Numbers

A service may have mostly warm requests yet still suffer high tail latency due to cold starts. Observe:

- p50, p95, and p99 durations.
- Initialization duration or equivalent cold-start metric.
- Cold invocation ratio.
- Ratio of requests hitting deadlines.
- Number of newly created environments.
- Dependency load and latency during scale-out.

Do not look solely at average duration. Users notice p95/p99 requests, especially in synchronous APIs and checkout flows.

## 3. Causes That Increase Cold Starts

### 3.1. Runtime and Framework

Runtimes need time to initialize processes, load libraries, and run bootstrap code. A large framework may scan packages, build dependency graphs, initialize reflection, or compile code before the handler executes.

Contributing factors:

- Runtime language and version.
- Framework size.
- Number of imported modules.
- Static initialization.
- Reflection or dependency injection containers.
- Runtime extensions and telemetry agents.
- JIT compilation or class loading.

Optimization should start by measuring each part of initialization. Switching to another runtime based on a single benchmark can add migration costs and operational risk.

### 3.2. Packages, Layers, and Container Images

Large artifacts can increase download, mount, extraction, or startup times. Common sources:

- Unused dependencies.
- Large SDKs imported globally.
- Large model files or reference datasets.
- Debug symbols and test fixtures.
- Layers containing duplicate packages.
- Container images with too many unnecessary layers.

Ways to improve:

- Remove unused dependencies.
- Import only required modules.
- Separate large assets from code packages if they can be loaded on demand.
- Use optimized builds and clean layering.
- Reduce synchronous tasks during initialization.
- Track image/package size and initialization time across releases.

Do not mechanically convert all initialization to lazy loading. If the first request must load excessive data, cold start drops while first-request latency rises instead.

### 3.3. Initialization Code and Dependencies

Code running outside the handler may execute when the environment initializes. Tasks that commonly prolong cold starts:

- Creating database connections.
- Reading secrets from a remote secret manager.
- Calling external APIs for metadata.
- Loading caches or models.
- Loading large configurations.
- Running migrations.
- Synchronously initializing clients for many services.

Classifying initialization:

| Task Type | Typically Suitable Handling |
|---|---|
| Local config validation | Perform during initialization |
| Creating lightweight, reusable clients | Initialize once per environment |
| Fetching secrets needed for every request | Use caching with an appropriate TTL and rotation policy |
| Loading large data | Load on demand or use versioned snapshots/caches |
| Database migrations | Use a separate release/migration job, not on every cold start |
| Heavy dependency checks | Use appropriate health/readiness logic and circuit breakers |

Do not let every environment simultaneously run a migration or a bootstrap task writing shared data. Scale-out can spin up many environments at once.

### 3.4. Network and VPC Integration

Some platforms need to set up network interfaces, routes, or tunnels before a function can access a private network. Duration depends on the provider, network integration type, and capacity state.

Measure cold starts separately for:

- Functions accessing the public internet.
- Functions accessing a private database.
- Functions calling services via VPC/private endpoints.
- Functions with network extensions or proxies.

Do not assume VPCs always add the same overhead. Network architectures and integration mechanisms change across providers and platform generations.

### 3.5. Runtime Extensions and Observability Agents

Extensions can collect logs, traces, metrics, secrets, or security signals. They are useful but also require startup time and resources.

Check:

- Number of extensions.
- Initialization duration of each extension.
- CPU/memory overhead.
- Retries when a collector is unavailable.
- Whether extensions block handler startup.
- Whether tasks can be moved to asynchronous flushing.

Do not turn off observability to improve cold starts without evaluating the impact on fault detection. Optimizing initialization and data transmission is usually better than dropping telemetry.

## 4. Measuring and Analyzing Cold Starts

### 4.1. Separating Initialization Duration from Handler Duration

Total request time can include:

~~~text
end_to_end_latency =
  gateway_or_ingress_time
  + queue_or_dispatch_delay
  + environment_initialization_time
  + handler_execution_time
  + downstream_network_time
  + response_serialization_time
~~~

Components may overlap or be measured differently depending on the platform. Use provider-supplied traces and metrics to determine actual boundaries.

Do not attribute all high latency to cold starts if the handler is waiting on a database or external API.

### 4.2. Metrics to Collect

| Metric | Meaning | How to Use |
|---|---|---|
| Initialization duration | Time to initialize the environment | Measure cold-start overhead |
| Handler duration | Time spent executing handler code | Analyze logic and dependencies |
| Invocation count | Number of executions | Contextualize traffic |
| Concurrent executions | Number of simultaneous invocations | Compare against quotas/capacity |
| Throttles | Invocations rejected or delayed due to limits | Detect concurrency/quota shortages |
| Error count/rate | Execution failures | Distinguish code errors from infrastructure errors |
| Timeout count | Invocations exceeding time limit | Check deadlines and dependencies |
| Queue age/iterator age | Age of events waiting to be processed | Detect backlogs |
| Memory utilization | Memory consumption | Find OOMs or over-allocation |
| Downstream connection count | Number of connections to dependencies | Detect scale-out pressure |

Metric names vary by provider. Map concepts to the official metrics of the platform in use.

### 4.3. Segmenting by Version and Traffic Type

A candidate's cold start may differ from stable because of:

- Larger package size.
- New runtime version.
- Initialization adding a new client.
- Feature flags enabling new tasks.
- Provisioned capacity not yet allocated to the new version.
- Canary receiving only part of traffic and having a different scaling pattern.

Attach release ID/version to logs and traces. Metric labels must control cardinality; do not put user ID, request ID, or tokens into labels.

### 4.4. Designing a Sound Benchmark

A cold-start measurement should include:

1. Production-like environment and configuration.
2. Sufficiently large number of iterations.
3. Separating invocations after scale-to-zero from warm invocations.
4. Testing both burst and steady traffic.
5. Measuring p50/p95/p99.
6. Recording runtime, memory, package size, and network mode.
7. Measuring downstream latency separately.
8. Repeating for both stable and candidate.

Do not draw conclusions from a single call after deploy. Environments may be retained or reused unexpectedly, making the measurement unrepresentative of cold starts.

## 5. Reducing Cold Starts

### 5.1. Optimizing Initialization

- Keep initialization short and ordered.
- Avoid unnecessary external API calls during module load.
- Use per-environment client singletons when safe.
- Reuse connections over the environment lifecycle while handling stale connections.
- Lazy-load modules used only in specific code paths.
- Cache metadata with TTL and version.
- Do not run migrations or backfills inside handler initialization.
- Remove non-essential work from the critical path.

### 5.2. Reducing Artifact Size

- Tree-shaking or removing unused dependencies.
- Reducing layer/package counts.
- Using small base images that still receive security patches.
- Separating large models/datasets.
- Avoiding copying test data/debug tools into production artifacts.
- Checking image pull and registry latency.

### 5.3. Provisioned or Pre-Warmed Capacity

Some platforms offer provisioned concurrency, pre-initialized environments, minimum instances, or equivalent mechanisms. The platform keeps a set of initialized environments ready to reduce cold starts for that capacity.

Benefits:

- Reduces initialization latency for requests within provisioned capacity.
- Makes tail latency more predictable.
- Useful for latency-sensitive APIs or known peak hours.

Trade-offs:

- Can incur costs even when capacity has no traffic.
- Requires sizing the number of environments to keep warm.
- Provisioned capacity may need updating per version/alias.
- Requests exceeding capacity may still need to scale out and cold start.
- Does not replace quota and concurrency planning.

Provisioned capacity does not guarantee all requests are warm if traffic exceeds the allocated level or the alias/version is misconfigured.

### 5.4. Scheduled Warm-Up

Calling a function periodically to keep environments alive may reduce cold starts under some conditions, but it is not a guarantee. The platform can reclaim environments at any time; scheduled pings do not guarantee a specific environment will be reused for real requests.

Warm-up traffic can also incur cost, cause side effects if the handler does not distinguish such invocations, and skew traffic metrics.

If latency SLOs require always-ready capacity, use platform-supported and verified provisioned/minimum capacity mechanisms. Do not rely on synthetic pings as an availability contract.

### 5.5. Snapshot/Restore and Runtime Optimization

Some runtimes/providers support snapshotting initialized state or optimizing restore. These mechanisms can reduce initialization time but come with specific requirements:

- Do not snapshot short-lived secrets or credentials unsafely.
- Refresh entropy, connections, and tokens after restore when necessary.
- Do not assume sockets or database connections remain valid.
- Check threads, timers, and background tasks.
- Measure restore latency and correctness on the actual runtime.

This is a platform-dependent feature, not universal serverless behavior.

## 6. Concurrency: Simultaneous Invocations

### 6.1. Concept

Concurrency is the number of invocations executing at the same time. If a function receives more requests while previous invocations have not finished, the platform needs more execution environments or concurrency slots.

Concurrency affects:

- Request processing capacity.
- Number of active instances/runtimes.
- Database and downstream connection counts.
- Total memory and CPU.
- Queue backlogs and wait times.
- Request/duration/capacity costs.
- Likelihood of hitting concurrency quotas.

### 6.2. Estimating Concurrency Using Request Rate and Duration

A basic estimate based on Little’s Law:

~~~text
average_concurrency ≈
  arrival_rate_per_second × average_duration_seconds
~~~

Example:

- Average traffic: 80 requests/second.
- Average duration: 0.25 seconds.

Estimated average concurrency:

~~~text
80 × 0.25 = 20 concurrent invocations
~~~

If duration rises to 1 second due to a slow database:

~~~text
80 × 1 = 80 concurrent invocations
~~~

Traffic is unchanged yet concurrency quadruples. Thus, slow dependencies can increase concurrency, hit quotas, and trigger cascading throttling.

This is an average estimate. Capacity planning must account for peak arrival rates, duration distributions, bursts, retries, and scaling times.

### 6.3. Peak Calculation Example

Suppose peak traffic is 300 requests/second and average duration during peak is 0.4 seconds:

~~~text
300 × 0.4 = 120 concurrent invocations
~~~

If a 30% safety margin is needed, preliminary target capacity is:

~~~text
120 × 1.3 = 156 concurrent invocations
~~~

The margin must be based on bursts, p95/p99 duration, retries, and real headroom. Do not treat 156 as a fixed quota for every service.

### 6.4. Rising Duration Creates an Amplification Loop

A slow downstream database causes invocations to hold slots longer. When slots are held longer:

1. Concurrency increases.
2. The platform spawns more environments if quota remains.
3. Each environment may open new connections.
4. The database receives more concurrent connections and queries.
5. The database becomes even slower.
6. Invocations hold slots even longer.

This is an amplification loop. Concurrency limits, connection pooling, timeouts, circuit breakers, and backpressure are required to protect dependencies.

## 7. Types of Concurrency Limits

### 7.1. Account/Region Concurrency Quotas

Providers typically enforce an aggregate concurrency quota per account/project/region. Multiple functions or services may share this quota.

Check:

- Current quota.
- Peak usage.
- Capacity reserved for other services.
- Burst scaling behavior.
- Quota increase requests and lead times.
- Functions that may spike simultaneously.

An individual function may not hit its configured cap while the overall account still runs out of quota.

### 7.2. Reserved Concurrency

Reserved concurrency typically dedicates a portion of concurrency to a function while also capping the maximum it can use. It isolates resources between functions.

Use when:

- A critical function needs guaranteed capacity.
- Batch functions must not consume the entire quota.
- Pressure on a database needs to be bounded.
- A kill switch is needed by setting concurrency to 0 if the provider supports this semantic.

Reserved concurrency does not create warm environments by itself. It is a quota/capacity allocation or cap, not provisioned concurrency.

### 7.3. Provisioned Concurrency

Provisioned concurrency keeps a set number of initialized execution environments ready for a version or alias per the provider's model. It aims to reduce cold starts for the prepared capacity.

Verify:

- Which version or alias the capacity is attached to.
- Whether the alias points to the right version.
- Whether provisioned capacity has reached ready state.
- How requests exceeding provisioned capacity are handled.
- Whether enough account concurrency quota remains for this capacity.
- Idle costs and scaling policies.

### 7.4. Per-Function or Per-Service Maximums

Some platforms allow setting max instances or max concurrency on a service. This protects downstream systems from uncontrolled scale-out.

For example, if a database is only safe with 250 connections from one service, max instances and connection pool size can be set so total connections stay within that budget.

Account for connections from jobs, admin tools, migrations, and other services; do not allocate the entire database connection budget to this function.

### 7.5. Comparing Mechanisms

| Mechanism | Goal | Reduces Cold Starts? | Caps Load? |
|---|---|---|---|
| Account concurrency quota | Aggregate limit per account/region | Not directly | Yes |
| Reserved concurrency | Dedicate and/or cap concurrency for a function | Not directly | Yes |
| Provisioned concurrency | Keep initialized environments ready | Yes, for prepared capacity | Not an overall cap |
| Max instances | Limit instances/service | Excess load may wait/throttle | Yes |
| Queue buffering | Decouple arrival rate from processing rate | Not directly | Yes, via consumer concurrency |

Exact names and semantics vary by provider. Always verify quotas and throttling behavior on the platform in use.

## 8. Throttling, Backpressure, and Queues

### 8.1. What Is Throttling?

Throttling occurs when the platform cannot or is not permitted to accept more invocations at the current concurrency/throughput.

Symptoms may include:

- Synchronous requests receiving 429/5xx or equivalent provider errors.
- Asynchronous events being retained and retried per policy.
- Queue consumers slowing down polling.
- Requests being delayed or rejected.
- The provider emitting corresponding throttle metrics and logs.

Not every trigger shares the same semantics. API Gateway, event source mappings, queues, and direct invocations may react differently.

### 8.2. Backpressure

Backpressure slows down senders when consumers lack capacity to process. The goal is keeping the system within safe boundaries rather than accepting every request and letting latency and errors grow unchecked.

Mechanisms can include:

- Concurrency limits.
- Queues or stream buffers.
- Rate limits at the API gateway.
- Producer throttling.
- Batch size and polling control.
- Retries with backoff.
- Circuit breakers.
- Load shedding for non-critical requests.

### 8.3. Queues Absorb Bursts

With asynchronous processing:

1. The API receives the request and writes an event to a queue.
2. Workers process at the allowed concurrency.
3. If traffic spikes, the queue holds the backlog.
4. Consumers scale within capacity limits.
5. Queue age indicates how long events have waited.

Queues decouple bursts from processing speed, but they do not eliminate throughput limits. If sustained arrival rates exceed processing rates, the backlog continues to grow.

Example:

- Producer emits 500 events/second.
- Consumer processes 400 events/second.
- Backlog grows by roughly 100 events/second during that load period.

You must scale consumers, reduce producer rate, or increase downstream throughput. Do not merely raise concurrency if the database is already saturated.

### 8.4. Dead-Letter Queues and Poison Messages

An event may fail repeatedly due to malformed payloads or bugs. Infinite retries waste money and consume capacity.

Design needs:

- Maximum receive/retry attempts.
- Backoff.
- Dead-letter queue.
- Alerts when the DLQ grows.
- Controlled replay tooling.
- Idempotency and deduplication.
- Process to fix payloads or code before replay.

A DLQ does not solve errors by itself; it holds messages for investigation and deliberate handling.

## 9. Retries and Idempotency as Concurrency Rises

### 9.1. Retries Can Multiply Load

If a downstream service is slow, invocations time out, and triggers retry, the same task can run multiple times. Concurrency rises further while the dependency is already struggling.

Avoid aggressive synchronous retries. Use:

- Exponential backoff.
- Jitter.
- Maximum attempts.
- Overall deadline.
- Retry budget.
- Circuit breaker.
- Queues/DLQs for asynchronous processing.

### 9.2. Idempotency

An event can be redelivered due to timeouts or failed acknowledgements. Handlers must ensure repeated execution does not produce duplicate side effects.

Examples:

- Use an idempotency key per business operation.
- Store processing state in durable storage.
- Use conditional writes/unique constraints.
- Record processed event IDs.
- Design outbox/inbox patterns when coordinating transactions and events.

Do not rely on in-memory state inside an execution environment to prevent duplicates, because the environment may be reclaimed or a retry may land on a different environment.

### 9.3. Limiting Concurrency Based on Dependencies

If a function calls a database:

~~~text
maximum_database_connections ≈
  maximum_execution_environments × connections_per_environment
~~~

For example, 150 environments each opening a pool of 4 connections can create up to roughly 600 connections from that service alone. Actual counts also depend on lazy connections, reuse, and runtime concurrency.

Solutions:

- Use a connection pooler or database proxy.
- Reduce pool size per environment.
- Cap function concurrency.
- Reduce connection hold times.
- Use async jobs for tasks not requiring synchronous responses.
- Monitor connection counts and query latency.

## 10. Execution Limits and Quotas to Check

### 10.1. Timeout / Execution Duration

Functions usually have a maximum execution duration limit. If a handler exceeds timeout:

- The invocation is terminated.
- Synchronous requests may return errors.
- Async events may retry.
- Partially executed side effects may persist.
- Clients may time out before or after the function.

Set timeouts according to the full request deadline:

~~~text
client_deadline >
  gateway_timeout >
  function_timeout >
  downstream_timeout_budget
~~~

This is an illustrative ordering; in practice, allocate time budgets so inner layers finish before outer deadlines with time left to return errors or clean up. If the gateway timeout is shorter than the function timeout, clients may receive errors while the function keeps running or completes side effects, depending on the platform.

### 10.2. Memory and CPU

In many FaaS platforms, memory settings also affect CPU or compute allocation. Low memory can restrict CPU, increasing duration and concurrency. Overly high memory can raise costs.

Benchmark across memory/duration/cost combinations:

- Run the same workload.
- Measure p50/p95 duration.
- Measure peak memory.
- Check for OOMs.
- Compare total cost.
- Check cold initialization.

Do not size memory based solely on average utilization.

### 10.3. Ephemeral Storage

Execution environments usually have temporary storage with a quota. It can be used for:

- Temporary files.
- Unzipping packages.
- Model caches.
- Temporary databases/exports.
- Scratch space.

Do not use ephemeral storage as durable data storage. Environments can be reclaimed; temp files are not backups. Verify quotas, cleanup, and concurrent execution of multiple requests/jobs.

### 10.4. Payload and Response Sizes

Limits can apply to:

- Synchronous request payloads.
- Async event payloads.
- Queue messages.
- Response bodies.
- Streaming responses.
- Headers and URLs.
- API gateway integrations.

For large payloads, consider storing files/objects in object storage and passing controlled references instead of sending all data directly in the invocation. Verify access permissions, TTL, and object integrity.

### 10.5. Package and Image Sizes

Providers may enforce quotas on:

- Deployment packages.
- Uncompressed packages.
- Layer counts/sizes.
- Container images.
- Environment variables.
- Extension counts.
- Number of versions/aliases.

Size also impacts cold starts. Verify quotas before deployment and track package growth across releases.

### 10.6. File Descriptor, Process, and Connection Limits

Runtimes can limit:

- File descriptors.
- Processes/threads.
- Open sockets.
- Connection pools.
- Temporary files.
- Runtime extension resources.

As concurrency rises, per-environment limits multiply or are hit locally. Close resources properly and avoid creating new clients/connections per request when safe reuse is possible.

### 10.7. Regional Quotas and Scaling Rates

Beyond concurrency, providers may limit:

- Invocation/request rates.
- Burst scaling.
- Instance creation rates.
- Network bandwidth.
- Subnet IPs.
- Control-plane API rates.
- Provisioned capacity allocations.

A service may have a large concurrency quota yet be unable to scale to it instantaneously. Check ramp rates, burst behavior, and regional quotas.

### 10.8. Quota Checklist

| Category | Pre-Release Question |
|---|---|
| Concurrency | Do peaks and bursts exceed account/function limits? |
| Provisioned capacity | Are enough warm environments ready for latency-sensitive traffic? |
| Duration | Can the handler complete within timeout? |
| Memory/CPU | Do peak memory and CPU have sufficient headroom? |
| Payload | Do requests/events/responses exceed limits? |
| Storage | Do temp files/models exceed ephemeral quotas? |
| Package/image | Does the artifact exceed size/layer/version limits? |
| Network | Are subnet IPs, connections, and bandwidth sufficient? |
| Trigger | Do queues, streams, or gateways have separate limits? |
| Observability | Does log/trace volume create cost or quota pressure? |

Exact values depend on provider, region, runtime, trigger type, and account. Pull figures from the current quotas/limits of the actual environment rather than copying values from another cloud.

## 11. Scale-Out and Cold Starts During Releases

### 11.1. New Versions Can Trigger Fresh Cold Starts

When deploying a new version, old execution environments cannot be reused for the new version. Traffic shifting to the new version spins up new environments and induces cold starts.

Measure cold starts separately for:

- Stable version.
- Candidate version.
- Versions with provisioned capacity.
- Versions running in each region.
- First requests after traffic shifts.
- Scale-out under bursts.

### 11.2. Canary Can Alter Concurrency

A Canary receives only a portion of traffic, yet the candidate's environment count does not necessarily equal the traffic percentage. If candidate request durations are longer, candidate concurrency can grow rapidly.

Example:

- Stable receives 90 requests/second, 200 ms duration → roughly 18 concurrency.
- Candidate receives 10 requests/second, 1 second duration → roughly 10 concurrency.

The candidate handles only 10% of requests yet consumes over a third of total concurrency in this example. Track request share alongside concurrency and duration by version.

### 11.3. Provisioned Capacity Must Attach to the Right Version/Alias

When using aliases to shift traffic, verify that provisioned concurrency is attached to the proper alias or version per provider rules. If an alias switches to a version without warm capacity, initial requests can still cold start.

Promotion gates should confirm:

- Candidate version is published.
- Alias points to the right version.
- Provisioned capacity has reached ready state.
- Reserved/account quota remains sufficient.
- Behavior when candidate exceeds expected capacity is clear.
- Rollback alias still retains appropriate capacity if needed.

### 11.4. Traffic Shifts and Bursts

Shifting 100% of traffic instantaneously can force the candidate to scale abruptly and cause simultaneous cold starts. Progressive rollout can smooth bursts, but ensure stable keeps enough capacity while the candidate ramps up.

Evaluate all of the following:

- Request rate over time.
- Concurrency by version.
- Initialization duration.
- Scale-out time.
- Throttles and errors.
- Downstream connections.
- Queue age.

## 12. Serverless Deployment Strategies

### 12.1. Versions and Aliases

Many function platforms support publishing immutable versions and aliases pointing to versions. An alias can represent an environment or traffic channel, decoupling deployment from code artifacts.

Conceptual example:

~~~text
orders-api:version-41  <- stable
orders-api:version-42  <- candidate

production alias:
  version 41: 90%
  version 42: 10%
~~~

Weighted alias syntax and features depend on the provider. If the platform lacks direct traffic splitting, use an API gateway, router, or service mesh.

### 12.2. Canary

Workflow:

1. Publish a new version.
2. Configure the candidate alias/route.
3. Allocate provisioned capacity if needed.
4. Route a small percentage of traffic.
5. Measure cold starts, duration, errors, throttles, and business metrics.
6. Ensure sample size is sufficient.
7. Increase percentage in steps.
8. Promote fully or reset weight to 0.

Do not look solely at error rate. Increased cold starts can push p99 above SLOs even when most requests succeed.

### 12.3. Blue-Green

Blue-Green on serverless can use two versions/aliases or two service endpoints:

- Blue points to the stable version.
- Green points to the candidate version.
- Green is tested and capacity is warmed.
- Router switches traffic to Green.
- Blue is kept during the rollback window.
- If errors occur, route back to Blue.

If in the same account/region, both versions may share concurrency quotas. Provisioned capacity for both may also consume quota and budget simultaneously.

### 12.4. Recreate and Rolling Update

New function versions are typically published independently, so Recreate/rolling can be expressed at the alias/traffic layer or across instances of a serverless container.

For serverless container services:

- Rolling updates replace instances in batches.
- Recreate can replace all instances.
- Blue-Green uses two revisions/services.
- Canary uses traffic splitting.

Even though the runtime model differs from VMs/Kubernetes, health, capacity, traffic gates, and rollback principles must still be upheld.

### 12.5. Rollback

Rollback can consist of:

- Pointing the alias back to the previous version.
- Setting candidate route weight to 0.
- Restoring the previous service revision.
- Disabling a feature flag.
- Restoring the config version.

Before rolling back, check database schemas, events, sessions, and side effects. Switching an alias back to old code does not undo data written by the new version.

## 13. Timeouts, Deadlines, and Cancellation

### 13.1. Timeout Budgeting

A request may traverse clients, gateways, functions, and multiple downstream services. Total timeouts should be designed around an end-to-end deadline.

Illustrative example:

| Component | Budget |
|---|---:|
| Client deadline | 8 seconds |
| API gateway | 7 seconds |
| Function timeout | 6 seconds |
| Database call | 2 seconds |
| External API call | 2 seconds |
| Cleanup/response margin | 1 second |

Budgets must be summed and coordinated around the actual flow, which may include parallel parts. Do not sum mechanically if downstream calls run concurrently. The goal is for the function to finish early enough to return a response before outer deadlines expire.

### 13.2. Timeouts Do Not Guarantee Side Effects Stop

A client or gateway timeout does not mean the function stopped running. Possible outcomes:

- The client retries while the old invocation is still running.
- The function writes to the database after the client already timed out.
- The external API finishes processing, but the response is lost.
- An event is redelivered due to a failed acknowledgement.

Use idempotency keys and state transitions to avoid duplicates.

### 13.3. Cancellation and Cleanup

When the runtime/provider supports cancellation signals:

- Stop work that is no longer needed.
- Cancel downstream requests.
- Close or roll back uncommitted transactions.
- Flush logs within a bounded window.
- Do not start new side effects past the deadline.
- Set a separate timeout for cleanup.

Do not rely on shutdown hooks to save critical data, because environments can be terminated abruptly.

## 14. Observability and SLOs for Serverless

### 14.1. Technical Metrics

Track by function, version, alias, region, and trigger:

- Invocation count.
- Cold-start count/rate.
- Initialization duration.
- Handler duration.
- p50/p95/p99 latency.
- Concurrent executions.
- Throttles.
- Errors and timeouts.
- Peak memory.
- Queue age/iterator age.
- Retry count and DLQ depth.
- Downstream connection count.

### 14.2. Business Metrics

Examples:

- Checkout success rate.
- Payment success rate.
- Accurate order creation rate.
- Workflow completion rate.
- Rate of events processed within SLA.
- Duplicate transaction count.
- Rate of requests rejected due to quotas.

A function may have a low error rate while queue age climbs or business workflows finish too slowly.

### 14.3. Tail Latency Analysis

Cold starts usually impact tail latency more than the median. Set appropriate SLOs:

- Availability/success rate.
- p95 or p99 latency.
- Event processing age.
- Business completion time.
- Throttle rate.

Canary gates should compare candidate and stable on the same traffic type. If the candidate has a different cold-start rate, analyze warm and cold latency separately when telemetry allows.

### 14.4. Alerts

Alerts should detect:

- Sudden spikes in throttles.
- Concurrent executions approaching quota.
- Rising p95/p99 cold starts.
- Increasing initialization duration by version.
- Rising timeouts/errors.
- Growing queue age/DLQ.
- Downstream connections nearing limits.
- Provisioned capacity failing to reach ready state.
- Abnormal cost spikes per invocation/duration.

## 15. Cost Models and Trade-Offs

### 15.1. Invocation Costs

Depending on the provider, costs can depend on:

- Request/invocation counts.
- Duration.
- Memory/CPU allocation.
- Provisioned concurrency or minimum instances.
- Network transfer.
- Logs/traces.
- Queue/event services.
- Storage and secret retrieval.

Cold starts lengthen duration and can increase costs, though the impact depends on how the provider calculates billable time. Verify specific billing semantics.

### 15.2. Provisioned Capacity

Provisioned capacity reduces cold starts but can incur charges even with zero requests. Balance:

- Latency SLOs.
- Traffic forecasts.
- Peak schedules.
- Capacity utilization.
- Idle cost.
- Scale-out beyond provisioned amounts.

You may retain provisioned capacity only for critical aliases/routes or peak hours if provider and policy support it.

### 15.3. Optimizing Concurrency Is Not Just About Cost

Lowering concurrency can protect the database, yet increases queue age and latency. Raising concurrency can clear backlogs, yet overload the database.

The goal is finding a safe operating point across the entire dependency chain rather than optimizing a single metric in isolation.

## 16. Diagnostic Matrix

| Symptom | Possible Cause | Investigation Action |
|---|---|---|
| High p99 with stable p50 | Cold starts or downstream tail latency | Separate init duration and handler traces |
| Throttles spike during traffic bursts | Concurrency quota or scale rate | Compare quota, concurrent executions, and bursts |
| Duration rises and concurrency also rises | Slow dependency or low CPU | Check DB/APIs and memory allocation |
| DB connections spike suddenly | Scale-out creates many environments/pools | Cap concurrency, pool size, and use a proxy |
| Queue age climbs continuously | Arrival rate exceeds processing rate | Calculate throughput and consumer capacity |
| Timeouts occur yet business writes succeed | Client deadline shorter than function completion | Idempotency and reconciliation |
| Candidate cold starts more than stable | Different package/runtime/init/provisioned config | Compare artifacts and alias capacity |
| Function fails under high load | Memory/CPU, file descriptor, or downstream limits | Check peak resources and quotas |
| Cost increases after release | Duration, retries, memory, or provisioned capacity | Compare cost per successful operation |
| Warm-up pings fail to reduce p99 | Environments not reused or scale-out occurring | Use provisioned/minimum capacity if SLO requires it |

## 17. Hands-On Exercise: Cold Starts, Concurrency, and Quotas

### Objective

Deploy a function processing order events. Learners measure cold/warm invocations, estimate concurrency, simulate throttling, protect the database, and design a canary for a new version.

### Preparation

- Test function runtime or serverless container.
- A handler with an endpoint/invocation creating test orders.
- Stable version V1 and candidate V2.
- Queue or load generator.
- Test database.
- Version-segmented metrics dashboard.
- Provider quota/concurrency inspection tool.
- Sample idempotency key and DLQ.

### Step 1 — Measure Cold Starts

1. Deploy V1.
2. Record package size, runtime, and initialization work.
3. Send an initial invocation after environments are no longer warm using a provider-supported testing method.
4. Record initialization duration and handler duration.
5. Send a batch of warm invocations.
6. Compare p50/p95/p99.
7. Repeat enough times and document environmental conditions.

Do not assume merely waiting a fixed interval forces the provider to reclaim an environment. Use platform-supported test methods or telemetry.

### Step 2 — Estimate Concurrency

1. Generate steady traffic at a known request rate.
2. Measure average handler duration.
3. Calculate preliminary concurrency by multiplying arrival rate by duration.
4. Increase traffic to create peaks/bursts.
5. Compare measured concurrency against estimates.
6. Record throttles, latency, and errors.

### Step 3 — Simulate Slow Downstream

1. Slow down the test database/API.
2. Observe rising duration and concurrency.
3. Set a safe concurrency cap.
4. Monitor queue age and throttles.
5. Add connection pooling/proxy or reduce pool size.
6. Verify the database stays within its connection budget.

### Step 4 — Simulate Quotas and Retries

1. Set a low concurrency limit in the lab environment.
2. Send a burst of requests.
3. Observe throttled requests or queue backlogs.
4. Enable retries with backoff policy.
5. Check for duplicate events.
6. Use idempotency keys to prevent repeated side effects.
7. Send poison messages to the DLQ and practice replaying after fixing.

### Step 5 — Canary the New Version

1. Publish V2.
2. Confirm alias/version and provisioned capacity if applicable.
3. Shift a portion of traffic to V2.
4. Monitor cold starts, duration, concurrency, throttles, and business metrics.
5. Wait for sufficient samples.
6. Promote if gates pass.
7. Return weight to V1 if hard thresholds fail.
8. Verify schema/event/session compatibility before rollback.

### Results Log

| Scenario | Request Rate | Duration | Estimated Concurrency | Measured Concurrency | Throttles | p95/p99 |
|---|---:|---:|---:|---:|---:|---|
| Cold start |  |  |  |  |  |  |
| Warm steady |  |  |  |  |  |  |
| Burst |  |  |  |  |  |  |
| Downstream slow |  |  |  |  |  |  |
| Candidate V2 |  |  |  |  |  |  |

### Analysis Questions

- Why do cold starts still occur after a function has been running for a long time?
- Which parts of initialization increase cold starts?
- Why does rising duration increase concurrency even when request rate is constant?
- How does reserved concurrency differ from provisioned concurrency?
- If provisioned capacity is smaller than peak concurrency, what happens to the remaining requests?
- Why can raising concurrency make the database slower?
- When should tasks be moved to a queue?
- How do retries require idempotency?
- How should gateway and function timeouts be coordinated?
- Why does rolling back an alias not undo database migrations?
- Which quotas must be checked before a campaign with burst traffic?
- How do you distinguish cold starts from downstream latency?

### Completion Criteria

- Measured cold and warm invocations across multiple iterations.
- Separated initialization and handler duration.
- Calculated concurrency from request rate and duration.
- Explained reserved vs. provisioned concurrency.
- Identified execution limits and account quotas.
- Simulated throttling and queue backlogs.
- Implemented backpressure, retries, DLQ, and idempotency.
- Controlled database connections during scale-out.
- Built a Canary with cold start, duration, throttle, and business outcome guardrails.
- Prepared a rollback/forward-fix plan for the new version.

## 18. Pre-Release Checklist for Serverless

- [ ] Cold starts and warm durations measured per runtime/version.
- [ ] Measured p95/p99 instead of averages alone.
- [ ] Package/image size is within quotas and tracked over time.
- [ ] Initialization runs no migrations or shared side effects.
- [ ] Secret retrieval and connection initialization have timeout/cache policies.
- [ ] Traffic peaks, bursts, and expected concurrency identified.
- [ ] Account/region concurrency quotas checked.
- [ ] Reserved concurrency or max instances protect downstream services.
- [ ] Provisioned capacity attached to the right version/alias if needed.
- [ ] Connection pools multiplied by execution environment counts calculated.
- [ ] Queues/backpressure in place for asynchronous workloads.
- [ ] Retries have backoff, jitter, max attempts, and a DLQ.
- [ ] Handlers are idempotent or have deduplication.
- [ ] Function timeout fits end-to-end deadlines.
- [ ] Memory/CPU are sufficient for the workload and benchmarked.
- [ ] Ephemeral storage holds no data requiring long-term persistence.
- [ ] Request/response/event payloads are within limits.
- [ ] Network, subnet IPs, bandwidth, and downstream quotas are sufficient.
- [ ] Dashboards track cold starts, duration, concurrency, throttles, and queue age.
- [ ] Canary compares metrics per version with sufficient samples.
- [ ] Alias/route rollback and data compatibility verified.
- [ ] Costs for provisioned capacity, retries, and logs estimated.

## 19. Self-Assessment

Learners complete this lesson when they can explain where cold starts come from, calculate expected concurrency, identify quotas that might be hit, and design mechanisms to protect dependencies. Learners should demonstrate with metrics and lab work how a runtime/package change affects initialization, tail latency, concurrency, throttling, and cost.

**Mistakes to avoid:** assuming warm environments will always be retained; treating periodic pings as a zero-cold-start guarantee; raising concurrency without checking databases; using reserved concurrency as provisioned warm capacity; retrying infinitely; storing critical state in memory or ephemeral disk; and concluding a release is healthy merely because invocations return no errors.

The end result is a serverless service with measured and controlled cold starts, concurrency capped to match dependency capacity, execution limits verified pre-release, and progressive deployment gated on latency, throttling, and business outcomes. Specific quota figures must be verified on the actual provider, region, and account before deployment.
