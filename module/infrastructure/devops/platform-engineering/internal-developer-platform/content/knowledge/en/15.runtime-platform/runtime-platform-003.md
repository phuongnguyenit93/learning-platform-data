# Packaging Defaults for Resources, Networking, Health, and Graceful Termination

## 1. Why Package Defaults for a Runtime Platform?

An **Internal Developer Platform (IDP)** does more than provision Kubernetes, virtual machines, or managed application services. For developers, the greater value lies in choosing a **golden path**, scaffolding a service, requesting resources, and deploying with trustworthy starting configurations, rather than having to know CPU requests, memory limits, network policies, readiness probes, or process shutdown signals on their own.

Suppose `team-checkout` creates three workloads:

- `orders-api`: serves HTTP requests, must be ready for new traffic, and must finish in-flight requests during rollouts.
- `payment-events-worker`: consumes messages asynchronously, must stop pulling new messages, and finish or hand off active tasks when stopped.
- `daily-reconciliation`: runs reconciliation on a schedule, needs bounded runtime and concurrency, and must avoid duplicate results on retry.

If templates leave all operational values blank, each team picks its own, easily leading to missing resource limits, overly permissive networks, misconfigured liveness probes, or abrupt shutdowns that cut off work. If the platform **hard-codes one fixed set of values for every app**, short-lived APIs and heavy batch jobs get forced into identical limits, causing failures or waste.

The solution is to **package defaults into versioned workload profiles**, paired with validation and runtime guardrails. Developers declare intent; the platform manages most operational details; legitimate differences are tuned through bounded extension points.

**Good defaults are not a universal set of magic numbers.** They are a contract backed by rationale, support scope, safety bounds, measurement methods, override rules, and an upgrade lifecycle.

### Learning objectives

After this lesson, you will be able to:

1. Design a **runtime defaults package** for resources, networking, health, and graceful shutdown.
2. Distinguish recommended configs, mandatory configs, and non-overridable policy limits.
3. Apply appropriate defaults for HTTP services, background workers, and scheduled jobs.
4. Understand CPU/memory requests/limits, autoscaling, quotas, ingress/egress, probes, and termination.
5. Build versioned profile structures, self-service APIs, previews, and operational evidence.
6. Test, roll out, monitor, and tune defaults without breaking running workloads.

## 2. "Defaults" Are a Contract, Not a Sample YAML File

There are at least four distinct layers of configuration:

| Layer | Examples | Change authority | Enforcement mechanism |
| --- | --- | --- | --- |
| **Platform-recommended defaults** | `profile=web-small`, CPU request, readiness path | Teams may select a different profile | Renderer/controller generates config |
| **Application-supplied requirements** | Port, request duration, worker concurrency, health path | Service owner declares within valid bounds | Schema validation / contract tests |
| **Mandatory guardrails** | No privileged mode, namespace quotas, deny non-compliant public ingress | Caller cannot bypass arbitrarily | Self-service API, policy engine, admission/provider |
| **Observed infrastructure state** | Ready replicas, CPU throttling, OOM, policy effects, request draining | Cannot be "written" declaratively | Provider readback and telemetry |

A template containing `runAsNonRoot: true` starts a repo off well, but developers can still edit the manifest afterward. Mandatory controls must therefore not rely solely on templates; they must be checked at **enforcement points** such as CI, provisioning APIs, admission controllers, or IAM depending on architecture.

Conversely, CPU requests and termination grace periods often need tuning based on workload type and measurements. Forcing one grace period on every application and labeling it a security standard reduces reliability.

### Anatomy of a "defaults package"

A runtime package can include:

- **Profile metadata:** ID, version, owner, workload kinds, environments, and support status.
- **Resource defaults:** CPU/memory requests, policy-aligned limits, storage, replicas, autoscale boundaries.
- **Network defaults:** ingress exposure, namespace/identity boundaries, egress policy, and DNS/TLS.
- **Health contract:** startup/readiness/liveness or workload-appropriate progress/run status.
- **Lifecycle contract:** startup budget, shutdown signaling, graceful timeout, retries, and draining.
- **Policy constraints:** min/max values, permissions, data rules, and enforcement points.
- **Telemetry:** dashboards, logs, alerts, and SLIs for verification.
- **Override contract:** which fields may be edited, valid ranges, rationale, and exception paths.
- **Compatibility and tests:** runtime versions, provider capabilities, acceptance tests, and migration guidance.

**Sample YAML without tested contracts and support is not yet a platform capability.**

## 3. Distinguishing Workload Intent, Runtime Profile, and Resolved Configuration

Separate three objects:

1. **Workload intent:** the developer specifies what needs to run, which team owns it, which environment, and any special needs.
2. **Runtime profile:** the platform defines defaults and valid ranges, e.g., `http-standard@3` or `worker-queue@2`.
3. **Resolved deployment plan:** the system merges inputs, policies, provider capabilities, and versions to produce a concrete, reviewable configuration.

~~~mermaid
flowchart LR
    D[Developer: workload intent] --> R[Resolver]
    P[Approved runtime profile@version] --> R
    G[Policy: identity, quota, environment] --> R
    C[Provider capability registry] --> R
    R --> V[Validation + diff/preview]
    V --> E[Versioned deployment plan]
    E --> A[GitOps / Provisioning / Provider]
    A --> O[Observed state + telemetry]
    O -.->|Feedback and profile tuning| P
~~~

Crucially, **the final configuration must be explainable**: did a 45-second termination grace come from a default, an explicit override, or a policy? If an OOM occurs due to a bad profile, the platform team needs to know how many services use that profile.

### Configuration merging principle

A simple rule is: **valid explicit application values** override **adjustable defaults**; whereas **mandatory policies** reject invalid values rather than silently rewriting them.

For example, if a developer requests 2 GiB memory while profile `small` allows up to 1 GiB, the system should return a clear error and suggest profile `medium` or an approval workflow. Do not silently cap at 1 GiB and report success, as that change can cause OOMs.

## 4. Start with Small, Meaningful, Versioned Profiles

A concise set of understandable profiles usually works better than a form exposing hundreds of Kubernetes fields. For instance:

| Illustrative profile | Intended for | Purpose | Measure before expanding |
| --- | --- | --- | --- |
| `http-standard` | Typical stateless APIs | Readiness, request draining, private-by-default | Latency, traffic, memory, termination |
| `http-burst` | APIs with sharp traffic spikes | Clear autoscale bounds and tuned startup | Scale-up delay, cold start, DB connections |
| `queue-worker` | Queue/stream consumers | Concurrency/backpressure, DLQ, drain | Throughput, redelivery, lag |
| `batch-scheduled` | Scheduled jobs | Deadlines, bounded retries, per-run status | Duration, missed runs, overlap |
| `vm-legacy` | Apps needing custom OS/drivers | Standard images, agents, firewalls, shutdown hooks | Patching, restart recovery, backups |
| `high-memory-exception` | Specialized memory needs | Controlled capacity/quota and review | OOM history, cost, scheduling |

These names are not standardized by Kubernetes or cloud providers. Organizations define their own and publish only profiles they can actually operate.

### Environment defaults are not simply "prod = 2x bigger"

A test environment might need only one replica while production needs fault tolerance; however, replica counts, zone spread, and resources must be driven by SLOs, failure domains, and traffic. Never mandate 3 replicas for every production service if a workload is single-leader, license-bound, or incapable of parallel execution.

**Numbers in this article are illustrative for discussion, not universal recommendations or performance guarantees.** Measure load, quotas, and environment provisioning capacity before publishing real profiles.

## 5. Compute Resources: CPU Requests, CPU Limits, and Scheduling

In Kubernetes, **CPU request** is a signal used by the scheduler for pod placement and typically governs CPU sharing weights. **CPU limit** caps CPU consumption via runtime/cgroup mechanisms and can trigger throttling. The two properties do not have the same effect.

| Case | What can happen | Lesson for setting defaults |
| --- | --- | --- |
| Request too low | Scheduler packs too many pods; workloads contend for CPU | Measure real CPU usage under load plus overhead |
| Request too high | Pods fail to schedule, capacity wasted, inefficient autoscaling | Size from utilization and SLOs, not "just in case" buffers |
| CPU limit too low | Throttling and elevated latency even when the node has spare CPU | Evaluate policy on using/omitting CPU limits per environment |
| No proper quotas/bounds | One team can starve shared capacity | Enforce namespace/project quotas and profile bounds |
| HPA on CPU request | Utilization % skews if request is misconfigured | Tune profiles together with autoscaling |

For example, an HTTP service with a CPU request of `250m` requests 0.25 CPU in Kubernetes units; it does **not** mean the app only runs at 0.25 CPU at all times if limits and available node CPU permit more.

### Do not hard-code CPU limits as a universal "best practice"

Some platforms enforce CPU limits to isolate tenants; others avoid throttling risk via quotas/requests without hard CPU limits on eligible workloads. The choice depends on contention, scheduling, cgroups, multi-tenancy, and current policy. The runtime package should explicitly document the decision and track signals such as CPU saturation and throttling.

### Designing a benchmark

Ramp up traffic on `orders-api` while recording request latency, CPU usage, CPU throttling, and error rate across request/limit tiers. If p99 spikes alongside heavy throttling, adjust the profile in a sandbox. Do not conclude "out of CPU" solely from seeing "80% CPU" if the actual bottleneck is the database or a thread pool.

## 6. Memory: Requests, Limits, OOMs, and Runtime Language Traits

Memory requests guide scheduler placement. Memory limits cap how much memory a pod/container may use per runtime mechanics; exceeding the limit can trigger an **OOM kill**. Unlike CPU throttling, an OOM abruptly kills the process and drops in-flight work.

### Factors when picking memory defaults

- **Working set vs. peak:** separate steady baseline, startup spikes, batch bursts, and high-concurrency peaks.
- **Heap and native memory:** JVM/Node.js/Go/Python manage heaps, stacks, and native buffers differently.
- **Sidecars/agents:** telemetry collectors, proxies, or agents add overhead; pod totals are not solely the app container.
- **Caches:** in-memory caches that grow over time make steady-state peaks differ from post-startup usage.
- **Restart behavior:** repeated OOMs degrade API availability, cause duplicate worker processing, and fail jobs.
- **Node memory pressure:** eviction, scheduling, and pod QoS signals must be monitored appropriately.

A good memory default includes an **adjustment range and review workflow**, not just a single fixed number.

### Illustrative experimental resource configuration

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    memory: 768Mi
~~~

This is a **structural example** for a container, not a guaranteed sizing for `orders-api`. Omitting a CPU limit can be deliberate **when policy allows**; in environments requiring mandatory CPU limits, the profile resolver must apply the corresponding rule. Memory limits are validated against real peaks and tolerances.

### Reading failure signals accurately

- `OOMKilled`: inspect memory metrics, heap, concurrency, and configured limits.
- `Pending/Unschedulable`: inspect requests, node capacity, quotas, affinity, and storage.
- `CrashLoopBackOff`: this is a downstream symptom requiring investigation of logs, probes, startup, app crashes, or OOMs; do not blindly increase CPU/memory.

## 7. Ephemeral Storage, Filesystems, and Resource Limits Beyond CPU/RAM

Resource defaults should not cover CPU and memory alone. An app can fill disks by logging to the local filesystem, downloading large files, or failing to clean up temp files. A batch job can produce output exceeding allocated space.

| Resource | Default to consider | Why |
| --- | --- | --- |
| Ephemeral storage | Request/limit or quota per runtime support | Prevents disk pressure and node evictions |
| Persistent volumes | Declared only when data requirements exist | Never attach durable volumes unconditionally to stateless APIs |
| File descriptors/processes | Bounds and configs aligned with provider | Prevents exhausting connection/process slots |
| Network connections | Connection pools, timeouts, concurrency | Protects downstreams |
| Registry pulls | Image size, pull policy, digest pinning | Startup latency and reproducibility |
| Log output | Write to stdout/stderr or standard logging agent | Avoids using local disk as long-term log storage |

**Ephemeral filesystems are not for data that must survive restarts.** If a workload holds persistent state, establish a separate contract for databases, object storage, or persistent volumes covering ownership, encryption, backups, RPO/RTO, retention, and decommissioning.

### Storage profiles must differentiate workload types

HTTP APIs should generally keep state external to the process. Workers may need a temporary directory for message processing, while core state and idempotency markers remain durable. Batch jobs may need large scratch storage before writing outputs to managed stores. VMs separate OS disks from data disks with distinct lifecycles/backups; never treat a VM image as an application data backup.

## 8. Replicas, Scaling, Quotas, and Fault Tolerance

Setting resources is only the beginning. **Replicas, autoscaling, disruption handling, and quotas** must be designed together so defaults do not create risks during traffic surges or node maintenance.

### Key questions

1. If one instance fails, must service continue uninterrupted?
2. If the app scales by 10 replicas, can the database or broker handle the added connections/consumers?
3. If every new pod starts slowly, will the autoscaler trigger an overload loop?
4. Does the workload require leader election, sticky sessions, or concurrency of 1?
5. Which workloads may scale to zero, and at what cold-start trade-off?
6. Are owner/environment quotas tight enough that one service cannot starve shared resources?
7. Do minimum replica counts align with failure domains, topology, and actual SLOs?

### Distinguishing three guardrail scopes

| Guardrail | Examples | Enforcement level |
| --- | --- | --- |
| **Per workload** | Max replicas, max concurrency, deadlines | Runtime controller or scaler |
| **Per team/environment** | CPU/memory quotas, object counts, budgets | Namespace/project/cloud account policy |
| **Shared dependency** | DB max connections, API rate limits, broker quotas | Application behavior, gateways, and providers |

Autoscaling capacity at the worker/API layer **does not automatically scale downstream capacity**. Enforce concurrency limits, backpressure, and saturation alerts.

### Do not mistake a PDB for an availability guarantee

In Kubernetes, a **PodDisruptionBudget (PDB)** helps limit certain *voluntary evictions* per controller mechanics. A PDB does not prevent node crashes, OOMs, application bugs, or all disruption types. Combine it with rolling update strategies, readiness, topology constraints, capacity reserves, and runbooks; never treat a PDB object as proof of meeting an SLO.

## 9. Network Defaults: Private-by-Default and Exposure Semantics

Networking is one of the highest-risk surfaces when templates "generate everything out of the box." An internal API must not appear on the public Internet just because it declares port 8080. Workers and scheduled jobs usually **need no inbound traffic** from outside.

### Distinguishing traffic directions

- **Ingress to workload:** permitted requests reaching the service from namespaces/teams, ingress controllers, gateways, or external networks.
- **Egress from workload:** outbound connections to databases, queues, partner APIs, object storage, DNS, or observability collectors.
- **East-west:** internal service-to-service communication within or across namespaces.
- **North-south:** traffic entering or leaving the cluster or trust boundary.

A runtime package should ask developers to choose **exposure intent**: `none`, `internal`, or `public-approved` (illustrative names). The platform maps this to the corresponding Service/Gateway/LoadBalancer/firewall while enforcing data policies and permissions.

### Defaults table by workload type

| Workload | Default inbound | Default outbound | Special conditions |
| --- | --- | --- | --- |
| Internal HTTP API | Private route; authorized callers only | Identity-scoped access to dependencies | TLS/mTLS, gateway/auth where required |
| Queue worker | No public endpoint | Broker, data stores, telemetry | Long-lived connections and broker policies |
| Scheduled job | No public endpoint | Approved data/queue/report destinations | Backfills and output data classification |
| Approved public API | Ingress via gateway/WAF/TLS/rate limit | Dependency-scoped egress | Authn/authz, abuse protection, logging |
| Legacy VM | Standard private network/management plane | Allowlist per requirement | No public SSH by default |

**Kubernetes NetworkPolicy depends on the CNI and provider configuration.** Not every environment enforces policies identically; run actual tests and account for node traffic, DNS, and ingress/gateway implementations.

## 10. Egress, DNS, TLS, and Dependency Connectivity Must Be Designed Together

Blocking public ingress alone **is not enough**. A compromised workload can exfiltrate data to unintended destinations if egress is wide open.

### Building a controlled outbound model

1. Inventory required application dependencies: queues, DBs, internal APIs, third-party endpoints.
2. Verify the owner has permission to access each binding/secret.
3. Grant egress scopes using service identity, namespaces, network policies, or gateways as appropriate.
4. Permit DNS resolution matching the cluster's DNS architecture; do not blindly block UDP/TCP 53 and then blame the app.
5. Define TLS and upstream authentication: trust anchors, certificate rotation, timeouts, and connection pooling.
6. Monitor denied connections, DNS errors, network latency, and quotas.
7. Provide an audited exception path for new dependencies.

**Do not assume hostname allowlists are equally enforceable at every network layer.** Some NetworkPolicies operate on IP/CIDR while DNS names rotate IPs; when FQDN-based policies are needed, select an egress gateway/mechanism that supports them and test actual limits. Never let developers "fix" network issues by opening `0.0.0.0/0` egress for an entire namespace.

### Why DNS and telemetry should be "platform dependencies"

Default-deny egress that forgets DNS or telemetry endpoints disconnects APIs/workers/jobs and hampers diagnostics. The set of platform dependencies must be explicitly published with owners, network paths, credentials, SLOs, and versioning rules; avoid hardcoding individual IP addresses in every project template.

## 11. Example NetworkPolicy Package for an HTTP Service

Kubernetes NetworkPolicy can restrict traffic **by pod selector, namespace selector, port, and direction**. Below is an example **illustrating only ingress isolation** for `orders-api`, not a complete production network configuration:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: checkout-dev
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/network-zone: internal-gateway
          podSelector:
            matchLabels:
              app.kubernetes.io/component: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Preconditions for this example to work:** the gateway namespace actually carries the contracted label, gateway pods carry the matching label, and the CNI enforces NetworkPolicy. In addition, Service/Gateway/Route, TLS, and authentication at the appropriate layer are still needed. This rule alone does not protect the endpoint if traffic arrives along a path outside NetworkPolicy scope or if the platform does not enforce policies as expected.

### A common pitfall: selectors mean AND when placed in the same list item

Under `from`, a single item containing both `namespaceSelector` and `podSelector` selects matching pods **within matching namespaces**. Splitting them into two separate list items under `from` becomes an **OR**, potentially opening access much wider than intended. That is why generated outputs need policy tests, not just visual inspection of "reasonable-looking" YAML.

### Egress should be a separate policy package

Never mix an illustrative ingress rule with a claim of "egress denied." If `policyTypes` lists only `Ingress`, this policy **does not isolate egress**. The platform must apply separate default-deny/allow rules per the chosen model, tested for DNS, metrics, identity/provider enforcement, and exceptions.

## 12. Health Defaults: Never Equate "Process Alive" with "Service Healthy"

The **health contract** must reflect workload behavior and operational decisions. For HTTP services on Kubernetes, three probes typically serve distinct goals:

| Probe | Actual question | Consequence of failure |
| --- | --- | --- |
| **Startup** | Has the app finished starting up so normal checks can begin? | Container may restart if startup threshold is exceeded |
| **Readiness** | Can this instance accept new requests right now? | Typically removed from ready endpoints/routing |
| **Liveness** | Is the process in a state requiring a restart to recover? | May be restarted after repeated failures |

Critically, **readiness failure does not restart a container**, and **liveness failure does not merely pause traffic**. If probes are misconfigured for the wrong purpose, a brief dependency outage can trigger a restart storm or send traffic to unready instances.

In Kubernetes, when a startup probe is configured, liveness and readiness probes are held off until the startup probe succeeds. Choose thresholds by understanding `periodSeconds`, `failureThreshold`, `timeoutSeconds`, and controller behavior rather than copy-pasting from sample manifests.

### A practical health endpoint design

- `/healthz` (liveness): responds fast, checks that the process remains functional; avoid calling dependency chains from this endpoint.
- `/readyz` (readiness): responds fast, confirms config is loaded, initialized, and capacity exists to serve; may check conditions **that genuinely prevent accepting requests**.
- `/startupz` or equivalent startup probe: permits controlled extended startup without premature liveness kills.
- Dedicated business SLIs: request success/latency, worker completion/lag, batch deadlines; do not force health endpoints to validate every business flow.

These paths are example conventions, not mandatory across all frameworks. Never expose stack traces, credentials, or sensitive data in health response bodies. Health endpoints often sit on the app port and still require runtime-appropriate exposure controls.

## 13. Why Readiness and Liveness Should Not Share Every Dependency

Suppose `orders-api` needs a database for most requests. When the database loses connectivity:

- If readiness reflects "cannot serve essential requests," it may flip to not-ready to shed load; however, if **all replicas** become not-ready simultaneously, users still have nowhere to go. Root-cause visibility, fallbacks, and SLO tracking are still needed.
- If liveness depends directly on the database, the entire fleet can restart continuously during a DB outage, creating a thundering herd when the DB recovers.
- If the app can still serve non-DB endpoints, a single global readiness boolean may be too coarse. Consider routing/segmentation, degraded modes, or per-route SLIs.

Separate **conditions under the app's control** (blocked event loop, deadlocks, memory corruption, startup state) from **external dependencies** (DBs, brokers, provider APIs). Liveness should target situations where restarting actually helps recover, not every unreachable dependency.

### States worth distinguishing

| State | What the runtime can do | What the app team should do |
| --- | --- | --- |
| Not started | Wait within startup budget; restart if exceeded | Diagnose init/config/migrations |
| Alive but not ready | Keep process running, stop routing new requests | Investigate dependencies, config, or drain |
| Ready but degraded | Continue accepting eligible requests per contract | Report error budget and apply fallbacks |
| Not alive | Restart under bounded policy | Analyze crash loop/root cause |
| Business SLO violated | Alert on SLI; does not equal probe failure | Investigate latency/errors and user impact |

These are **operational semantics**, not automatic Kubernetes enums. Map them accurately into providers and dashboards.

## 14. Implementing Health Endpoints Deliberately

TypeScript pseudocode example for an HTTP server:

~~~typescript
// Pseudocode: illustrates state transitions, not a full production library.
let started = false;
let draining = false;

async function initialize() {
  await loadRequiredConfiguration();
  await initializeCriticalResources();
  started = true;
}

function getLiveness() {
  // Do not ping all external dependencies on every probe.
  return { statusCode: 200, body: "alive" };
}

function getReadiness() {
  if (!started || draining) {
    return { statusCode: 503, body: "not ready" };
  }
  if (!localCapacityAvailable()) {
    return { statusCode: 503, body: "temporarily unavailable" };
  }
  return { statusCode: 200, body: "ready" };
}
~~~

In real applications, ensure health handlers respond quickly without being delayed by heavy authentication middleware or business logic unless intentionally designed. `localCapacityAvailable()` checks also need hysteresis or smoothing so minor fluctuations do not flap readiness continuously.

### A useful design rule

**Probes serve runtime decisions; telemetry serves diagnostics and SLO management.** Never use probes as a replacement for monitoring. A service reporting readiness 200 while corrupting data is still an application incident.

## 15. Graceful Termination as Part of the Runtime Contract

Graceful termination does not mean "wait a few seconds and kill." It is a **coordinated sequence** among the controller, routing layer, application, and downstream systems to reduce errors during deployments, scale-downs, or maintenance.

### Lifecycle for an HTTP service

1. **Begin drain:** the app/controller stops accepting new work; readiness flips to not ready.
2. **Account for propagation:** routers, load balancers, endpoints, and open connections may not update instantaneously.
3. **Stop accepting new requests:** listeners or servers enter shutdown cleanly; account for keep-alive and long-lived connections.
4. **Finish in-flight work:** within the published deadline, complete requests that can finish safely.
5. **Close resources:** flush logs/traces as much as possible, close DB pools, message producers, and connections.
6. **Controlled exit:** process exits with a clear status code; once grace expires, the runtime may force-kill.

~~~mermaid
sequenceDiagram
    participant C as Controller/Runtime
    participant R as Router/Endpoints
    participant A as HTTP Application
    participant Q as Downstream/Telemetry
    C->>A: Termination signal / drain request
    A->>A: draining=true
    A-->>R: Readiness becomes false
    Note over R,A: Propagation delays and late-arriving requests can occur
    A->>A: Stop accepting new requests
    A->>Q: Finish in-flight within deadline
    Q-->>A: Completion / timeout
    A->>Q: Flush telemetry & close connections
    A-->>C: Exit
~~~

**Important behavior:** receiving `SIGTERM` in Kubernetes does not guarantee ingress immediately stops sending requests. Controllers/endpoints and networking experience propagation delays; the application must handle requests arriving during the transition window (via routing/draining/connection policy) in a tested manner.

### Grace period is a budget

Setting `terminationGracePeriodSeconds: 45` gives Kubernetes a 45-second budget for termination steps before force-killing. If a `preStop` hook is used, hook execution **consumes part of that same grace budget**; do not assume the application still gets 45 seconds after a 15-second hook sleep.

## 16. Designing a Shutdown Time Budget

A conceptual way to think about it:

~~~text
termination budget >= propagation allowance
                   + longest permitted in-flight completion
                   + resource/telemetry closing allowance
                   + safety margin
~~~

This is not a magic formula that yields exact timeouts. It guides testing across the factors involved:

| Component | Example questions |
| --- | --- |
| Routing propagation | How long can gateways/callers continue sending new requests? |
| Request deadline | What is the longest supported request duration? |
| Dependency timeout | When DB/downstream HTTP slows down, do handlers have finite timeouts? |
| WebSockets/streams | Is there a drain protocol or reconnect requirement? |
| Worker messages | What is the max task duration, and can broker leases be renewed? |
| Telemetry flush | How long do collectors/log clients need to flush? |
| Runtime force-stop | What kills the process when grace expires? |

Never set excessively long grace periods just to mask unbounded requests, as deployments can stall and tie up capacity. Conversely, too short a grace period cuts off writes and drives retries. **Derive budgets from request/task contracts and verify with fault injection.**

### HTTP shutdown pseudocode

~~~typescript
// Pseudocode: frameworks/runtimes differ in close APIs and signal handling.
let draining = false;
let shutdownStarted = false;

async function gracefulShutdown(signal: string) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  draining = true;                 // readiness flips to 503

  try {
    await stopAcceptingConnections();
    await awaitInFlightRequests({ deadlineMs: 30000 });
    await closeDependencies({ deadlineMs: 8000 });
    await flushTelemetry({ deadlineMs: 3000 });
    markShutdownComplete(signal);
  } catch (error) {
    recordShutdownFailure(error);
    // Let process supervisor enforce actual exit policy and deadline.
  } finally {
    exitProcessWithExplicitResult();
  }
}

registerSignalHandler("SIGTERM", () => gracefulShutdown("SIGTERM"));
registerSignalHandler("SIGINT", () => gracefulShutdown("SIGINT"));
~~~

These functions are **illustrative interfaces**, not built-in Node.js APIs. Real implementations must enforce total time bounds, avoid hanging indefinitely on promises, and exit with status codes reflecting outcomes. If the process is PID 1 inside a container, entrypoints/supervisors must forward signals to the app; a shell wrapper that fails to `exec` properly can swallow signals before they reach the program.

## 17. Graceful Termination for Workers: Stop Polling, Drain, and Redelivery

Workers typically have no HTTP readiness hooked into a gateway. Their contract must express **stopping new task intake, finishing or handing off active tasks, and preserving broker semantics**.

### A reference drain sequence

1. Upon receiving a shutdown request, mark the instance `DRAINING` and stop polling/subscribing to new messages.
2. Track in-flight messages and remaining deadline.
3. Let short messages finish and **ack after business side effects commit**.
4. For tasks that cannot complete within grace, checkpoint or nack/requeue/let visibility expire according to broker semantics.
5. Close consumers, release partitions/leases, and flush telemetry.
6. Exit so the orchestrator can scale down or swap versions.

**Brokers can redeliver after crashes or lease expirations.** Business idempotency therefore remains mandatory even when workers shut down cleanly.

### Differences to include in profiles

| Worker type | Shutdown behavior to address |
| --- | --- |
| Queue with short messages | Bounded in-flight count, ack/nack, and visibility timeouts |
| Partitioned streams / consumer groups | Rebalancing, offset commits, ordered per-partition processing |
| Long tasks with checkpoints | Durable progress persistence, resume/retry, and lease renewal |
| Workers with non-DB side effects | Outbox, idempotency keys, reconciliation on uncertain outcomes |
| Workers calling rate-limited APIs | Throttle concurrency before shutdown and avoid retry storms |

Do not set a default `terminationGracePeriodSeconds: 15` for a worker handling 2-minute transactions without designing checkpointing/requeuing. Equally, do not force every worker to hang indefinitely over a single stuck message.

## 18. Scheduled Jobs: Execution Bounds and Safe Run Cancellation

Scheduled jobs do not need liveness/readiness like always-on APIs. They need **run identity, timeouts, retries, success/failure outcomes, schedules, and business deadlines**.

### Defaults worth publishing

- Runs have an **active deadline** or finite timeout per profile.
- Retries have bounded counts and backoff, never restarting infinitely.
- Concurrency has an explicit policy: allow, forbid, or replace if supported by the scheduler.
- Schedules specify time zone, missed-run rules, deadlines, and a business period key.
- Re-running the same period must not duplicate business outcomes.
- Old runs retain logs/results for a defined window while temporary resources are cleaned up.
- Canceling an active run must follow data/side-effect policies, not just kill the container.

For instance, suppose `daily-reconciliation` wrote half its output and got terminated. If the job restarts from scratch without checkpoints or idempotent writes, duplicate reconciliation rows may appear. Runtime restarts only solve **process execution**; correctness still belongs to the application.

### Do not fake "healthy" for cron jobs

Between scheduled runs, having zero active pods is completely normal. Instead of liveness probes, the catalog/monitoring should show `lastSuccessfulBusinessPeriod`, `nextScheduledTime`, `lastRunStatus`, `deadlineMissed`, and `runDuration`. A registered cron schedule **does not prove** the first run succeeded.

## 19. Sample Kubernetes Deployment Packaging Resources, Health, and Lifecycle

The example below targets an HTTP service with an approved image digest. Numeric values and endpoints **only illustrate structure**, not universal choices for every workload.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: checkout-dev
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

### Interpreting the manifest accurately

- `replicas: 2` and `maxUnavailable: 0` express rollout intent; the controller still depends on capacity, image availability, working readiness, and provider limits. Absolute "zero downtime" is not guaranteed.
- `startupProbe` assumes the app provides `/startupz`; omit it from templates if the app does not implement that endpoint.
- `readinessProbe` governs adding/removing pods from ready endpoints, not authentication or network policy.
- `livenessProbe` restarts containers on repeated failures, which can worsen outages if misconfigured.
- `terminationGracePeriodSeconds` must match real shutdown handlers.
- CPU limit is omitted in this example; check organizational policy before applying.
- This snippet omits `Service`, Gateway, secrets, service accounts, NetworkPolicy, PodDisruptionBudget, and autoscalers. Provide those in their proper manifest/policy layers.

**Do not copy straight into production.** Real image digests, runtime identities, quotas, image-compatible security contexts, health handlers, networking, and golden-path tests are required.

## 20. HPA, Rollouts, and Disruption Must Align with Resource Defaults

An API profile can include autoscaling and rolling updates, but must avoid controller conflicts or wrong resource assumptions.

### Reference HPA example

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: checkout-dev
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

When HPA uses **CPU utilization**, usage is compared against the container/pod **CPU request** per controller semantics. Misconfigured requests cause HPA to scale poorly; the metrics server must also be available. Thus, CPU requests and HPA targets cannot be chosen independently without real performance testing.

### Impact when multiple layers adjust replicas

If GitOps continuously enforces `replicas: 2` while HPA manages scaling, desired-state conflicts can arise depending on how GitOps/controllers are configured. The golden path must define **who owns the replicas field** when autoscaling is enabled and manage drift properly.

### PDBs, capacity, and rollouts

A PDB helps limit voluntary evictions but does not guarantee spare capacity for rollouts. Profiles need appropriate topology/capacity policies, especially when `maxSurge: 1` requires room for extra pods. If a cluster lacks quota, rollouts can stall even with valid manifests.

## 21. Packaging in VMs and Managed Runtimes: Preserve Semantics, Not Syntax

The same principles of resources, networking, health, and shutdown apply outside Kubernetes, though **specific mechanisms vary**.

| Aspect | Container orchestrator | VM | Managed container/application runtime |
| --- | --- | --- | --- |
| Resources | Requests/limits, replicas, quotas | VM size, CPU/RAM/disk, process limits, scale groups | Provider instance sizes/concurrency/scaling/quotas |
| Networking | Services, Gateways, NetworkPolicy/CNI | Firewalls/security groups, host firewalls, proxies/LBs | Private ingress/egress connectors, provider IAM |
| Health | Startup/readiness/liveness + SLIs | Process supervisors, LB health, agents, synthetic tests | Provider health/readiness/routing per capability |
| Shutdown | Signals, grace periods, lifecycle hooks | Service managers, stop scripts, reboot/drain | Provider termination events, timeouts, and retries |
| State | PVs/data services, workload identity | Local/data disks, guest OS patches | Ephemeral storage/managed data contracts |
| Observability | Collectors/sidecars/metrics | VM agents + application metrics | Native logs/metrics + app telemetry |

### What VMs specifically need

On VMs, a process supervisor (such as systemd on appropriate Linux hosts) needs restart policies and stop timeouts; load balancers must know when an instance leaves rotation; OS patching/reboots require draining and backups. Being "able to SSH into a VM" does not prove the runtime contract is met.

### What managed runtimes specifically need

Verify whether the provider supports required health endpoints, graceful termination signals, request timeouts, concurrency limits, private egress, workload identity, scaling, and deadlines. Never assume every managed runtime delivers `SIGTERM` like Kubernetes or always provides 45 seconds of grace.

**A provider-neutral profile should capture semantic requirements, leaving each provider adapter to implement them or reject unsupported combinations.** Never silently drop an unsupported field in production.

## 22. Designing Profile Schemas and Precedence in Self-Service APIs

Example organization-defined schema:

~~~yaml
# runtime-profile.yaml - internal example, not a built-in Kubernetes CRD
apiVersion: idp.example/v1
kind: RuntimeProfile
metadata:
  id: http-standard
  version: 3.1.0
  ownerRef: group:default/platform-team
spec:
  workloadKinds: [onlineService]
  supportedEnvironments: [dev, staging, production]
  resources:
    cpuRequestDefault: 250m
    memoryRequestDefault: 256Mi
    memoryLimitDefault: 768Mi
    overrides:
      cpuRequest:
        min: 100m
        max: 2000m
      memoryLimit:
        min: 256Mi
        max: 4Gi
  networking:
    exposureDefault: internal
    allowedExposure: [none, internal]
    egressPolicyRef: standard-approved-dependencies
  health:
    startupPathDefault: /startupz
    readinessPathDefault: /readyz
    livenessPathDefault: /healthz
  lifecycle:
    terminationGraceSecondsDefault: 45
    terminationGraceSecondsRange: [15, 180]
  observability:
    telemetryProfile: standard-http
~~~

Numbers, profile IDs, and YAML fields are **design examples**. A real schema must specify resource unit parsing, validation against runtimes/providers, per-environment precedence, and version compatibility.

### Developer input

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  kind: onlineService
  environment: dev
  profileRef: http-standard@3.1.0
  artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
  app:
    port: 8080
    readinessPath: /readyz
  overrides:
    resources:
      memoryLimit: 1Gi
    lifecycle:
      terminationGraceSeconds: 60
~~~

The API must verify the caller is authorized to deploy for the owner, the profile supports the workload and environment, overrides stay in bounds, image provenance is valid, and policies permit the request. If a team asks for public exposure when the profile only permits `internal`, the backend must return **deny with instructions for requesting approval** or selecting another profile, rather than quietly altering the field behind the user's back.

### Inheritance and order of precedence

Publish an explicit order: **profile defaults → permitted workload intent → approved environment adjustments → policy constraints**. Policies may reject a request, and the resolver must output the final values along with their origins. Avoid multiple templates writing the same field without a clear ownership contract.

## 23. Previews and Output Contracts: Making Defaults Understandable

A developer should not have to read 500 lines of manifest to learn what permissions an API has, how much CPU it uses, or whether shutdown drops in-flight requests.

### What a preview should return

| Category | Examples | What needs explanation |
| --- | --- | --- |
| Resources | CPU request, memory limit, replicas/HPA | Default vs. override, quota/cost |
| Networking | Internal exposure, ingress sources, egress bindings | Who can call the service and whom it can call |
| Health | Startup/readiness/liveness contract | Endpoints, thresholds, failure behavior |
| Lifecycle | Grace period, drain strategy, request deadlines | What happens on deploy/scale-down |
| Identity | Workload identity and secret references | Granted permissions, without exposing secret values |
| Deployment | Artifact digest, rollout strategy | Whether canary/rollback or approvals apply |
| Verification | Smoke tests, SLIs, provider readback | Criteria required to declare READY |

An illustrative JSON response:

~~~json
{
  "operationId": "op-runtime-320",
  "workloadRef": "component:default/orders-api",
  "profile": {"id": "http-standard", "version": "3.1.0"},
  "resolved": {
    "cpuRequest": {"value": "250m", "origin": "profile-default"},
    "memoryLimit": {"value": "1Gi", "origin": "validated-override"},
    "exposure": {"value": "internal", "origin": "policy-approved"},
    "terminationGraceSeconds": {"value": 60, "origin": "validated-override"}
  },
  "status": "VALIDATED"
}
~~~

This is not a live response from a built API. `VALIDATED` **does not mean** pods are running. Subsequent operation states like `PROVISIONING`, `CONFIGURED`, `RUNTIME_VERIFIED`, `READY`, or `PARTIAL_FAILURE` are required per the output contract.

### Distinguishing source, desired, and observed

When Git specifies a new 1 GiB memory limit while the cluster still runs 768 MiB, the portal must display the gap. A versioned runtime package should attach **source revision, profile version, generated plan version, and observed deployment revision** to diagnose drift.

## 24. Testing Defaults Across Four Layers

Checking valid YAML does not prove a service will run safely. Runtime defaults need testing across **schema, rendering, provider enforcement, and application behavior**.

| Layer | Tests | Evidence |
| --- | --- | --- |
| **Schema/profile** | Data types, units, ranges, kind/environment, overrides | Invalid inputs rejected clearly |
| **Template/render** | Render manifests from fixtures; preserve owner/identity, secret refs | Valid parseable manifests with no leftover invalid placeholders |
| **Policy/provider** | Quotas, admission, NetworkPolicy, auth, desired/observed revisions | Real resources created or properly denied |
| **Behavior/chaos** | Request draining, OOM/CPU pressure, queue requeues, cron deadlines | Verified logs/metrics/traces and business outcomes |

### Mandatory test matrix

| Scenario | Expectation |
| --- | --- |
| Default API profile rendered | CPU/memory, private ingress, probes, grace match output contract |
| In-bounds memory override | Accepted with value origin recorded |
| Override exceeding policy | Rejected, never silently clamped |
| Deployment missing approved image digest | Blocked by artifact policy |
| Unapproved public ingress | Blocked at API/provider, not merely a CI warning |
| NetworkPolicy ingress with matching selector | Authorized sources succeed, others blocked in test environment |
| Default-deny egress | DNS and platform dependencies still work via proper allow rules |
| Readiness failure | Pod receives no new traffic per active routing mechanics |
| Repeated liveness failures | Restarts per policy; no crash loop caused by brief dependency outage |
| Slow but valid startup | Not killed by liveness before startup budget |
| Terminate mid-HTTP request | Drains; in-flight requests protected within deadline |
| Terminate worker after side effect, before ack | Redelivery produces no duplicate business effect |
| Job exceeds deadline | Marks run failed/timed out and supports controlled retries |
| Heavy CPU throttling | Metrics/alerts support profile review; SLOs not bypassed |
| OOMKilled | Root cause surfaced, rollback/tuning triggered without infinite retries |
| Multi-tenant quota exhausted | Rejected or queued cleanly with status; other tenants unaffected |
| Profile version retired | New deployments blocked per policy; consumers inventoried |
| Provider lacks field support | Rejected or flagged for assessment; never falsely reported as applied |

Run networking/quota tests inside a **sandbox tenant** or test environment with real policies. Do not run destructive fault injection in production just to prove a template works.

## 25. BDD: Health, Graceful Shutdown, and Resource Protection

### HTTP termination scenario

~~~text
Given: orders-api is serving a long HTTP request within its deadline
And:   the service has readiness/liveness and a graceful shutdown handler
When:  the controller starts terminating an instance during a rolling update
Then:  the instance stops accepting new work after an appropriate propagation delay
And:   already accepted requests complete or terminate safely per contract
And:   the process exits before runtime force-kill under test conditions
And:   metrics record drain duration, interrupted requests, and the new revision
~~~

### Worker termination scenario

~~~text
Given: payment-events-worker processes message E with business key K
When:  the worker receives a shutdown request after committing side effects
And:   the connection closes before ack is confirmed
Then:  the broker may redeliver E according to real semantics
And:   the handler processes E idempotently without duplicating side effects for K
And:   retry/lag data are observed and the worker polls no new messages
~~~

### Resource quota scenario

~~~text
Given: workload intent chooses http-standard and owner team-checkout
And:   the team has partial remaining quota in dev
When:  the request asks for 10Gi memory exceeding the profile range
Then:  the self-service API rejects or suggests another profile/approval
And:   no out-of-policy resources are provisioned
And:   the response explains the range, policy, and valid remediation steps
~~~

**These scenarios become valuable when wired into automated test suites and provider integration**, rather than staying solely as documentation.

## 26. Operating Profiles Across the Platform Product Lifecycle

Runtime defaults will evolve: new security policies, a new CNI, shifting dependency health, rising peak memory for a workload class, or developer feedback about short startup budgets. Manage profiles as versioned products.

### A profile release cycle

1. **Collect signals:** OOMs, startup failures, CPU throttling, networking denials, drain errors, and developer feedback.
2. **Design changes:** state the problem, affected workload group, impacted defaults, and guardrails.
3. **Version release:** classify compatible vs. breaking changes, support windows, and migrations.
4. **Test fixtures:** API/worker/job, environments, in-bounds/out-of-bounds overrides, provider capabilities.
5. **Sandbox load/failure tests:** check both false positives and cost impacts.
6. **Canary:** roll out the profile to an opting-in group, tracking restarts/latency/lag and rollback readiness.
7. **Publish:** changelog, contract, migration guide, owner, and support route.
8. **Inventory consumers:** separate new workloads picking the latest profile from existing workloads on older versions.
9. **Measure & refine:** compare errors, time-to-ready, incidents, support tickets, and SLOs before vs. after.

**Updating a source template does not automatically update all running workloads.** Generated repos, merged manifests, image digests, and runtime deployments have distinct lifecycles. If an old profile contains a critical flaw, run a migration/backport campaign with clear owners and runtime verification of the fix.

### Never change defaults silently

If `http-standard@3.1.0` is attached to existing workloads, changing its memory limit under the exact same version breaks auditability. Use immutable versions or explicit revisions alongside an approved upgrade policy; notify developers when a new version ships and route updates through PRs/reconciliation appropriately.

## 27. Platform and Application Team Responsibilities

| Item | Platform Team | Service Owner | Security/Policy | SRE/Ops (if present) |
| --- | --- | --- | --- | --- |
| Designing defaults/profiles | Leads, operates, and measures | Contributes requirements and tests workloads | Reviews guardrails | Advises on SLOs/incidents |
| Quota/resource enforcement | Establishes mechanisms and policy limits | Picks profiles, optimizes app | Approves exceptions | Capacity planning |
| Ingress/egress controls | Provides network policies/gateways | Declares valid dependencies | Sets data/security exposure rules | Operates network |
| Health handlers | Publishes contracts/tests | Implements and maintains endpoints/logic | Advises on data exposure | Monitoring and runbooks |
| Graceful shutdown | Runtime grace, routing/drain capability | Implements signals/drain/ack/idempotency | Reviews when sensitive data involved | Safe rollouts |
| Profile upgrades | Releases, migration tools, inventory | Reviews/merges/deploys workloads | Enforces mandatory policies | Tracks canary/rollback |
| Capacity shortage incidents | Investigates quotas/nodes/providers | Investigates usage, concurrency, memory leaks | Consulted | Incident coordination |
| Dropped request incidents | Checks LBs, controllers, grace mechanics | Checks handlers/request deadlines | I | Coordinates recovery |

This table is a **reference allocation model**. In smaller organizations, several roles may sit with the same group, yet every incident needs a clear final decision maker and escalation path. Not every runtime failure can be blamed on the platform if the application ignores `SIGTERM` or acks messages before committing.

## 28. Measuring Default Effectiveness and Developer Experience

An IDP should measure effectiveness from two perspectives: **safety/operations** and **developer experience**.

| Metric | Scope | Interpretation |
| --- | --- | --- |
| First deployment success rate | Template/profile version | Do defaults yield working workloads right away? |
| Time to first ready/service run | By workload kind | Time to a meaningful result for developers |
| Startup probe failures | By runtime/profile | Are startup budgets or app init logic misconfigured? |
| OOM/restart rate | By profile and environment | Do memory defaults or app behavior need tuning? |
| CPU throttling + latency | By workload | Do limits/requests suit the traffic? |
| Network deny/error rate | By policy rule | Are default egress/ingress blocking legitimate dependencies? |
| Graceful termination success | Deploys/scale-downs | Are requests/tasks interrupted outside contract? |
| Worker redelivery/DLQ | Worker workloads | Are draining, idempotency, and broker semantics holding? |
| Job deadline miss rate | Scheduled jobs | Are timeouts/concurrency/resource profiles adequate? |
| Override adoption/denial | By field and team | Are defaults realistic or forcing exception requests? |
| Cost per successful workload | By profile, environment | Do defaults use resources efficiently? |
| Support tickets per deployment | DX | Can developers understand and self-resolve issues? |

Never attach request IDs, user emails, random resource IDs, or secrets to **metric labels**. Use cardinality-bounded identifiers (profile ID/version, workload kind, environment, reason code) and link details via access-controlled logs/traces.

### Use metrics to drive changes, not just build dashboards

If 70% of workloads on `http-standard` override memory upward, the current default may be undersized or the profile may need tiers. Yet before raising it across the board, check for memory leaks, sidecar overhead, or apps outside the original target group.

If termination failures climb after a rollout without OOMs, inspect shutdown handlers, grace budgets, gateway propagation, and connection draining. Increasing grace indefinitely is not the fix.

## 29. Comprehensive Scenario: Packaging Defaults for Checkout

**Context:** the Checkout team deploys `orders-api` and `payment-events-worker`, while Finance operates `daily-reconciliation`. The platform team wants developers to simply choose a workload type and a profile while preserving safety nets and proper shutdown behavior.

### A. `orders-api` – HTTP service

**Intent:** internal API, approved image digest, port 8080, supports finite-deadline requests.

**Profile defaults (illustrative):** private exposure, profile-based CPU/memory requests, 2 replicas where environment requires, readiness/liveness/startup probes, tunable termination grace, observability, and least-privilege identity.

**Handoff evidence:** image digest matches observed revision; smoke requests pass; authorized sources route cleanly while out-of-scope sources are blocked; startup and drain tests pass; dashboard shows latency/errors and termination signals.

**Exception path:** if a streaming endpoint keeps connections open longer, developers can request a different grace/traffic policy backed by load tests and review.

### B. `payment-events-worker` – queue consumer

**Intent:** read `checkout-payment-events` from an approved binding, process up to agreed concurrent messages; at-least-once delivery, idempotency by business event.

**Defaults:** no public ingress, network egress restricted to broker/downstreams/telemetry, bounded retries and DLQ, worker scaling capped by max concurrency, shutdown stops polling before draining, metrics for lag/oldest age/retries.

**Handoff evidence:** accurate queue permissions; commit-then-crash test proves redelivery does not duplicate business results; scale-down stops polling; DLQ alerts have an owner.

**Exception path:** tasks exceeding grace require checkpointing/lease renewal or suitable worker orchestration, not just larger timeouts.

### C. `daily-reconciliation` – scheduled job

**Intent:** process a daily UTC business period, prevent overlapping periods per policy, meet deadlines.

**Defaults:** finite run timeout, bounded retries, dedicated job identity, no inbound traffic, approved egress, ephemeral scratch space and durable output storage, telemetry for last success and missed runs.

**Handoff evidence:** schedule registered in the right time zone; test run succeeds on sandbox data with logical period key preserved across retries; overdue jobs alert with zero duplicate results.

### D. Self-service model integrated with the catalog

The portal displays **profile version, resolved resource values, exposure, allowed dependencies, health/shutdown contract, and preliminary cost**. Post-deploy, the catalog links owner, artifact digest, desired/observed revisions, logs/metrics, runbooks, and support routes.

**If a provisioning step fails**, the API preserves operation/resource IDs and supports properly scoped retries/reconciliation. Never delete already adopted workloads or data simply because catalog registration failed; distinguish pre-handoff cleanup from post-handoff decommissioning.

## 30. Acceptance Checklist for a Runtime Defaults Package

### Profile design

- [ ] Profile has ID, owner, version, workload kind, supported environments, and changelog.
- [ ] Defaults, overrides, and guardrails are separated; schemas/ranges and precedence are explicit.
- [ ] CPU/memory values are grounded in load assumptions rather than copied across all workloads.
- [ ] Quotas, replicas, scaling, placement, and disruption are designed together.
- [ ] Ephemeral storage and persistent data have distinct lifecycles/ownership.

### Networking and security

- [ ] Default exposure is private or none matching the workload; public requires policy approval.
- [ ] Ingress/egress are declared per dependency and scope, verified with real tests.
- [ ] DNS, TLS, telemetry, and provider dependencies are included in the egress model.
- [ ] Workload identity, secrets, image provenance, and permission limits are enforced at execution points.
- [ ] NetworkPolicy/managed network features are verified per provider/CNI, not just YAML validation.

### Health and graceful termination

- [ ] Startup, readiness, and liveness serve distinct roles; liveness does not replace business SLOs.
- [ ] Health handlers have timeouts, respond quickly, and leak no sensitive data.
- [ ] HTTP services implement drain, stop-accept, in-flight deadlines, and sensible telemetry flushing.
- [ ] Workers implement stop polling, broker-aligned ack/requeue, idempotency, and bounded retries.
- [ ] Scheduled jobs have timeouts, concurrency policies, business period keys, and missed-deadline alerts.
- [ ] Termination grace reflects real timing including preStop/propagation; tested with fault injection.

### Integration and operations

- [ ] Self-service API returns explainable previews and rejects invalid overrides.
- [ ] Deployments carry artifact digests, profile versions, policy decisions, and provider readback.
- [ ] Catalog distinguishes desired/observed and includes owner and support route.
- [ ] CI, integration/sandbox, and canary rollouts test behavior, not syntax alone.
- [ ] Metrics cover OOMs, throttling, network denials, readiness, drain, lag/DLQ, and job deadlines.
- [ ] Profile upgrades provide support windows, consumer inventories, and migration plans.
- [ ] Exceptions record approver, reason, scope, review date, and compensating controls.

**Conclusion:** packaging defaults for resources, networking, health, and graceful termination is how runtime infrastructure turns into **a contract-backed self-service capability**. Defaults help developers start fast; guardrails protect shared environments; health and shutdown ensure applications cooperate with the runtime; telemetry and testing allow evidence-based tuning. When versioned and connected to project templates, self-service APIs, and the service catalog, a defaults package lets an IDP scale golden paths without sacrificing team autonomy or reliability.
