# Preparing Runbooks for API Server or Watcher Outages

## Objectives and Scope

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson builds incident response procedures for when an application can no longer read/watch the Kubernetes API or when Configuration Watcher fails to deliver configuration changes to the Spring application.

The goal is to keep the portion of the service that can still run safely operational, pinpoint the exact failing path, and return each Pod to an accepted revision. Restarting a Deployment or seeing the watcher `Ready` is not enough to declare recovery complete.

After this lesson, you will be able to:

- Distinguish control-plane failures, connectivity failures, and watcher/refresh-specific failures.
- Evaluate running Pods differently from newly starting Pods.
- Prepare metadata, degraded-serving criteria, and independent observability paths before an incident.
- Execute time-bounded isolation steps without triggering mass restarts or synchronized retries.
- Reconcile configuration sources, distributed data, and active revisions after recovery.
- Design watcher-stoppage drills and API-disconnect drills in controlled environments.

Prerequisites: ConfigMaps/Secrets, ServiceAccounts/RBAC, DiscoveryClient, probes, and Configuration Watcher. Spring Cloud Kubernetes configuration points use **3.3.x** as a baseline; Actuator/probe parts reference Spring Boot **3.5.x** and Spring Cloud Commons **4.3.x**. Match against the exact versions, client types, and deployment setups in your real environment.

Resource names, durations, and revisions below are examples. This lesson does not ask you to intentionally disrupt a production control plane and contains no real credentials.

## 1. Pinpointing the Exact Disrupted Component

### 1.1. Two Related but Distinct Planes

The Kubernetes control plane manages cluster state and serves the API. Workloads running on worker nodes have their own traffic-handling paths. Thus, losing the API server does not automatically fail every business request immediately, though state updates, orchestration, and resource changes may be affected. See [Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/).

```mermaid
flowchart LR
    U[Business client] --> A[Spring app Pod]
    A --> B[Business downstream]
    A -->|Direct config read or discovery| K[Kubernetes API]
    K --> W[Configuration Watcher]
    W -->|HTTP refresh| A
    W --> M[Spring Cloud Bus and broker if used]
    M --> A
    K --> P[ConfigMap or Secret delivery to Pod]
    P --> A
```

The diagram is a logical model: Watcher opens API watch connections, whereas kubelet participates in volume projection. Each arrow can fail due to its own networking, authentication, permissions, or update mechanics.

### 1.2. Three Incident Categories to Separate

| Incident type | Possible symptoms | What not to conclude immediately |
| --- | --- | --- |
| API/control plane unavailable | Multiple independent clients hit timeouts or API errors | All business Pods are dead |
| Only one client group cannot reach API | Pods fail while admin workstations succeed | The cluster-wide API server is down |
| API healthy but watcher/refresh failing | ConfigMap reads succeed while app config stays unchanged | New data is effective merely because API returned success |

`401`, `403`, CA/hostname errors, and timeouts are distinct evidence. An RBAC error does not prove the server is down; a DNS failure in one namespace does not prove the whole cluster lost DNS.

### 1.3. The Update Chain Has Multiple Breakpoints

For Configuration Watcher, separate these steps:

```text
Source changes
  → watcher observes change
  → watcher selects the right target application
  → notification reaches application
  → application re-reads the right source
  → required beans/clients apply the values
  → business logic uses the verified revision
```

Watcher's process may stay alive yet lose its watch; receive events yet pick the wrong app; or send HTTP successfully while a bean fails only upon next invocation. Runbooks need checks at every stage, not just a watcher restart command.

## 2. Impact Matrix by Spring Cloud Kubernetes Usage Pattern

| Usage pattern | Already-running Pods with loaded config | New Pods or restarted processes |
| --- | --- | --- |
| Startup-only config loading | Can continue using loaded values if still valid | May fail to load sources or fail config validation |
| API config with dynamic refresh | Can retain current values while missing updates; failed-refresh behavior must be tested | Depends on connectivity, required sources, and startup policy |
| Mounted ConfigMap/Secret volumes | Existing files may remain usable; new values not guaranteed | Pod creation/startup depends on projection state and resource fetchability |
| Env vars from ConfigMap/Secret | Values inside running processes do not change | Must resolve exact values when Pod is created/started |
| Discovery using locally synced state | Can read stale list, risking outdated endpoints | Missing initial cache can leave startup/discovery unready |
| Discovery calling API or Discovery Server | New calls may fail immediately or once upper caches expire | Requires the corresponding access path to work |

Do not treat this as a guarantee that every implementation has a fallback. Document the exact starter, client, supplier, and caches in use; [DiscoveryClient 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html) describes client types and discovery scopes.

A running process using old configuration does not mean that configuration is persisted across restarts. In-memory informer caches, Spring Environment, and mounted data have different lifecycles.

For ConfigMaps, volumes update via convergence, environment variables do not auto-update, and `subPath` mounts have specific limits; see [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/). Never restart healthy serving Pods assuming new Pods will definitely start from data already cached on the node.

For Secrets, beyond distribution sources, also consider whether credentials expired or were revoked at the target system. A Secret file still existing on disk does not prove the credential is still accepted; see [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 3. Preparing Runbooks Before Incidents Occur

### 3.1. Store Non-Secret Operational Metadata

| Information group | Details to know upfront |
| --- | --- |
| Scope | Cluster ID/context, namespace, Deployment, affected applications |
| Configuration sources | Source names/kinds, profiles, selection logic, approved revision |
| API integration | Client type, version, endpoint, CA source, ServiceAccount |
| Watcher | Namespace, Deployment, label selector, HTTP vs. Bus transport |
| Refresh targets | How each replica is discovered, management port/path, auth mechanism |
| Startup | Required sources, fail-fast, retries, initial sync, and probe budgets |
| Recovery | Known-good config version, per-cohort rollout/refresh method, owners |
| Observability | Dashboards/logs and access paths usable when Kubernetes API fails |

Never store tokens, private keys, full kubeconfigs, or Secret values in runbooks. Pointers to managed credential provisioning are far better than copied credentials that silently expire.

Example pre-filled environment record (replace with real values):

```text
cluster-context: staging-cluster
application-namespace: shop
application-deployment: orders
config-source: ConfigMap shop/orders-runtime
approved-revision: R042
watcher-namespace: platform
watcher-deployment: configuration-watcher
watcher-selector: app=configuration-watcher
watcher-service-account: configuration-watcher
notification-mode: HTTP
configuration-owner: orders owning team
control-plane-owner: platform team
```

### 3.2. Have Observability Paths That Do Not Rely Solely on the Failing API

`kubectl get`, `logs`, `exec`, and opening a new port-forward session all require a working API path in their own ways. If the API is down, they cannot be your sole observability path.

Prepare centralized logs/metrics and a protected diagnostic path usable during expected outage modes. If relying on out-of-cluster control tools or platform status dashboards, document the exact scope they can observe.

An already-open port-forward session can also drop when connections break; never treat it as a guaranteed independent recovery channel. Escape/recovery paths in a drill must lie outside the connectivity intentionally blocked by the drill.

### 3.3. Know Who Holds Permissions and Decision Ownership

The application team decides which revisions remain eligible to serve and how to verify business behavior. The platform team handles control plane, networking, and credential provisioning within its ownership scope. The incident commander keeps action ordering and timelines clear so multiple teams do not edit the same source concurrently.

Provision required diagnostic permissions in advance. Never use `cluster-admin`, trust-all TLS, or unauthenticated public refresh endpoints as default shortcuts during investigations.

## 4. Pre-Defining Continued Serving with Old Configuration

### 4.1. No Single Expiry Limit Fits Every Property

For each configuration group, define the last known good value, validity checks, conditions requiring feature shutdown, and who can authorize extending degraded mode.

| Illustrative config group | Policy to design |
| --- | --- |
| Display options not affecting data contracts | May allow current revision within an agreed window |
| Addresses/metadata selecting downstreams | Must evaluate endpoint churn and actual connection errors, not just config age |
| Time-bound credentials | Use only while valid; never mask expiry errors behind a "healthy" cache state |
| Rules requiring online verification | Related features may need to reject requests when verification is unavailable |

These are discussion categories, not universal Spring Cloud Kubernetes timeouts. The library does not inherently know which properties are safe to use stale for your business logic.

If an application lacks consistent valid-snapshot retention and failed-refresh handling, do not write "always use last known good" in the runbook. Build and test that capability first, or choose an appropriate static-config/rollout model.

### 4.2. Distinguish Value Age from Freshness Confidence

A configuration unchanged for 30 days can still be completely accurate if its source continues to be verified. Conversely, a value loaded minutes ago may already be stale after a change the client missed.

Track separately:

- Most recent successful authoritative source read/reconciliation.
- Observed source revision and applied revision.
- Most recent successful application and most recent application error.
- Whether evidence comes from API, local file, or previously stored snapshot.

Re-reading the same local file every few seconds does not prove that file reflects the latest API state. Reading from a cache also must not be logged as a direct source verification unless it genuinely is one.

Similarly, seeing zero new watch events in a quiet namespace does not prove the watch is dead. Combine connection error telemetry, reconnect metrics, client status, or controlled functional checks.

### 4.3. Defining Conventional Serving States

```text
NORMAL
  → DEGRADED: lost update capability, still eligible to serve with current state
  → RECONCILING: access restored, reconciling revision
  → NORMAL: data and functionality verified

DEGRADED or RECONCILING
  → RESTRICTED: no longer eligible to serve affected features
```

These states are custom system conventions, not default states built into Spring Cloud Kubernetes. Map them to concrete HTTP/business behaviors and telemetry.

## 5. Probes and Retries Must Not Amplify the Outage

### 5.1. Liveness Should Not Measure Every Dependency's Health

If every Pod's liveness depends on an unavailable API, kubelet can trigger mass restarts across the application. Processes that still hold valid in-memory configuration lose their state and attempt to start up while the dependency is still broken.

Spring Boot recommends excluding external system checks from liveness; readiness should reflect the application's ability to serve traffic. See [Actuator Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Example clearly separating basic probe groups:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

The configuration above does not automatically check revisions or stale-config policies. If you need a custom configuration safety check in readiness, implement it explicitly with clear conditions.

Startup probes grant initialization time before liveness takes effect; probe semantics are described in [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/). Never inflate probe timeouts just to hide a startup missing required configuration.

During control-plane disconnects, readiness state changes may also fail to propagate promptly to all routing paths. If a feature becomes unsafe, the application must enforce rejection directly in the request handler rather than relying solely on endpoint list updates.

### 5.2. Calculating Startup and Recovery Budgets

Hypothetical example: a read step has a 6-second max timeout, 5 attempts, and waits of 1, 2, 4, and 8 seconds. That single step's budget can reach roughly `5 × 6 + 1 + 2 + 4 + 8 = 45` seconds, excluding other steps. Probes, rollout deadlines, and operational expectations must account for this budget together.

In Spring Cloud Kubernetes 3.3.x, retries when loading ConfigMaps via API have specific settings/dependencies; see [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html). Never assume startup config-load retries also govern informer reconnects or Watcher HTTP notification retries.

Discovery cache wait properties such as `wait-cache-ready` and `cache-loading-timeout-seconds` apply only to implementations that use them; see [Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html). They do not provide a global config TTL and cannot populate a valid cache when the API has never been reachable.

When many replicas recover simultaneously, bound concurrency, apply backoff/jitter where supported, and roll out in cohorts. Never wrap clients in unbounded retry loops simply because logs show connection errors.

## 6. Initial Response Workflow When Alerted

### 6.1. Capture Context and Preserve Remaining Capacity

In the first triage pass:

1. Record detection time, cluster, application, namespace, and impacted business signals.
2. Determine whether this is solely lost config updates or active user-facing errors.
3. Reconcile running Pods, new Pods, current revisions, and latest changes.
4. Pause unnecessary config changes/rollouts using available management workflows.
5. Assign an application diagnostic track and a platform track when scope warrants.

Pausing pipelines must have an executable path prepared; a command requiring the cluster API will not help if the API is completely unreachable. Never count an unexecuted action as having isolated the incident.

### 6.2. Actions to Avoid Before Forming a Hypothesis

- Deleting or restarting healthy serving Pods en masse.
- Disabling TLS verification to test real credentials.
- Broadening cluster-wide API permissions without matching authorization errors.
- Changing multiple config sources, dependencies, and images simultaneously.
- Forcing all Pods to refresh the moment the API returns before reviewing the target revision.

Every intervention needs a clear purpose, expected outcome, observation deadline, and stop condition. If an intervention fails, record it and move to the appropriate root-cause branch.

## 7. Branch A: Verifying the API/Control Plane and Connectivity

### 7.1. Checking from an Authorized Context

PowerShell example using a verified context:

```powershell
$clusterContext = 'staging-cluster'

kubectl --context $clusterContext --request-timeout=5s get --raw='/livez'
kubectl --context $clusterContext --request-timeout=5s get --raw='/readyz?verbose'
kubectl --context $clusterContext --request-timeout=5s -n shop get configmap orders-runtime -o 'jsonpath={.metadata.resourceVersion}'
```

`/livez` and `/readyz` have distinct meanings on the API server; HTTP codes serve automated checks, while verbose output aids diagnostics. See [Kubernetes API health endpoints](https://kubernetes.io/docs/reference/using-api/health-checks/). Never exclude failed checks from measurements and conclude the system is healthy.

An admin context may lack permission for non-resource URLs or reading this ConfigMap. `403` must be interpreted in terms of permissions and identity; it does not prove the API server is unavailable.

A single response via a load balancer also does not prove every API replica or every path from Pods is healthy. Compare results from authorized locations representative of the failing path; never use admin workstation permissions to infer application ServiceAccount permissions.

`--request-timeout` bounds kubectl's diagnostic request; it does not configure JVM timeouts. Keep diagnostic check counts bounded so you do not add heavy load while the control plane recovers.

### 7.2. Classifying Evidence

| Evidence | Next branch to inspect |
| --- | --- |
| Multiple independent locations fail to reach API | Endpoint/LB, control plane, shared network; escalate to platform team |
| Admin workstation succeeds while one Pod group times out | Routes, DNS, proxies, NetworkPolicies, affected nodes, or namespace |
| Server certificate error | CA, hostname, clock skew, certificate rotation; keep TLS verification enabled |
| `401` | Credentials, expiration, issuer/audience, or identity provisioning |
| `403` on LIST/WATCH | Roles/bindings, namespace, actual resources/verbs |
| `429` or transient errors during recovery | API load, client rate limits, and server retry guidance |

Permission checks must separate GET, LIST, and WATCH. When using `kubectl auth can-i --as ...`, the executing account also needs impersonation permissions. Permission check results do not replace testing network connectivity from the Pod cohort itself; see [RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 7.3. Maintaining Service During Mitigation

Evaluate eligibility to keep serving with the current revision per prepared policy. Watch downstream errors, freshness evidence age, and credential validity. For discovery, cached endpoints may become stale during backend rollouts; adding infinite business retries will not fix a stale endpoint list.

Keep healthy serving Pods running unless a safety reason forces replacement. Avoid intentionally triggering extra startups that depend on the failing API. If a feature must be restricted, use designed mechanisms with real enforcement paths; consider keeping independent features running.

Fixing the control plane, etcd, or load balancers belongs to the corresponding platform runbooks. Application runbooks must supply evidence and verification criteria, not a generic instruction to restart API servers across every cluster.

## 8. Branch B: API Is Healthy, but Watcher or Refresh Is Failing

### 8.1. Checking Watcher Process and Lifecycle

Example using names/selectors recorded in the runbook:

```powershell
kubectl --context $clusterContext --request-timeout=5s -n platform get deployment configuration-watcher
kubectl --context $clusterContext --request-timeout=5s -n platform get pods -l app=configuration-watcher -o wide
kubectl --context $clusterContext --request-timeout=5s -n platform logs deployment/configuration-watcher --since=10m --tail=200
```

If multiple Pods exist, Deployment-level logs may not return logs from every replica needing investigation. Select specific Pods/containers and fetch previous-run logs when needed and still retained. Never print entire environments or Secrets to hunt for causes.

Distinguish between Watcher stopped/CrashLooping, started without syncing the API, or watching without sending proper notifications. A green HTTP readiness probe only checks whatever that endpoint actually tests.

Do not scale up Watcher replicas assuming built-in leader election and exactly-once processing. HA mechanics depend on version/deployment; if multiple instances process events concurrently, consider duplicate notifications and refresh safety.

### 8.2. Checking from Source to Application

| Stage | Question to answer |
| --- | --- |
| Source | Are cluster, namespace, name, and approved revision correct? |
| Watching | Does Watcher hold permissions on the right resources and succeed at LIST/WATCH? |
| Source selection | Do labels/selectors cause the source to be ignored? |
| Target selection | Does ConfigMap/Secret name match the application or have valid mapping? |
| HTTP delivery | Are DNS, Service/endpoints, path, port, auth, and refresh permissions right? |
| Bus delivery | Are broker, connectivity, routing/consumers, and delivery latency healthy? |
| Application | Did the app re-read the right source, rebind/recreate needed components, and verify revision? |

In the 3.3.x baseline, Watcher uses source labels and supports annotations mapping to target apps, for example:

```yaml
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
```

This is merely illustrative metadata for a matching source, not a complete ConfigMap. Match property names and informer filtering per [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html). Never edit source labels before confirming they are the root cause.

### 8.3. Choosing the Minimal Evidence-Backed Intervention

If RBAC is wrong, fix the exact resource/verb/namespace via permission management workflows. If HTTP returns `401`/`403`, fix authentication/authorization on the management endpoint. If the broker is failing, fix transport rather than restarting all applications.

Restart Watcher only with a clear hypothesis, preserved diagnostic evidence, and confirmation that current startup configuration remains usable. Watcher being down for several minutes does not mean missed events will replay like a durable queue.

## 9. Recovery: Reconcile Live State Rather Than Just Waiting for Green Connections

### 9.1. Pick the Target Revision Before Triggering Refresh

During an outage, sources may have changed multiple times. The latest stored version is not necessarily approved or compatible with the running image.

Confirm cluster, source UID/name, target revision, and related source bundles. For Secrets, check validity through an authorized mechanism without logging values. If the current source is faulty, execute a workflow to return to a known-good version or release a fix before expanding application.

Do not treat replaying every intermediate change as a default goal. For stateful configuration, the goal is usually converging to the currently accepted snapshot. If business logic must process every state transition, do not use a configuration watch as a durable business event queue.

### 9.2. Confirm Client Sync and Control Load

Watches may need to reconnect or relist state when an old `resourceVersion` is no longer retained. Kubernetes explains `410 Gone` handling in [API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/). Never manually forge a guessed resourceVersion or flush all running caches at once.

Recover in cohorts while watching GET/LIST/WATCH counts, API errors, CPU/heap, and initial sync durations. Rolling out or restarting everything simultaneously as soon as the API returns can cause clients to reload full state together and prolong the outage.

### 9.3. Verify Three Data Layers

| Layer | Required evidence |
| --- | --- |
| Source | Accepted revision actually resides in the source the app selects |
| Distribution | Pod's client/file sees the corresponding data |
| Effective | Beans/clients and behavioral checks on each Pod use that revision |

With volumes, notifications can arrive before files update. Watcher delay must be tuned per environment rather than promising every mount converges in the same fixed number of seconds.

With Spring, `/actuator/refresh` succeeding does not prove every object was recreated or that lazy initialization errors have surfaced. Check components actually consuming the config; see [Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

### 9.4. If Manual Refresh Is Required

Use a protected management endpoint, target one replica/cohort first, and verify revision afterward. The example below assumes an authorized management path to the exact Pod and valid credentials per lab/ops mechanics:

```powershell
$refreshUri = 'http://127.0.0.1:18081/actuator/refresh'
$refreshResult = Invoke-RestMethod -Method Post -Uri $refreshUri -ContentType 'application/json' -Body '{}' -TimeoutSec 10
```

The local port in the example must be established via an authorized access path; the command does not supply credentials on its own. If the endpoint requires auth, use an environment-managed client/session. Never disable Spring Security or TLS just to make a command work.

The response may reflect only keys detected as changed. Read effective state and run appropriate functional checks afterward. Calling a load-balanced Service once does not guarantee every replica refreshed; target specific replicas and avoid uncontrolled fan-out bursts.

### 9.5. When Rollout Is Needed Instead of Refresh

If bean/client mechanics do not support safe refresh, rolling out from an explicit configuration set may be the right recovery path. Before starting, verify new Pod startup readiness, required sources, quotas, and remaining capacity; roll out in cohorts while keeping healthy serving capacity if possible.

Rolling back a Pod template or image does not automatically restore mutable ConfigMaps or revoked credentials. Include images, source references, config versions, and external system states in the plan.

## 10. Preparing Observability to Support Decisions

### 10.1. Minimum Per-Pod Status

The application can expose an internal record with an allowlisted field set:

```json
{
  "application": "orders",
  "podUid": "illustrative-pod-uid",
  "loadedRevision": "R042",
  "lastAppliedAt": "2026-11-25T04:00:00Z",
  "lastSuccessfulAuthoritativeReadAt": "2026-11-25T04:03:00Z",
  "sourceObservation": "API",
  "configurationState": "DEGRADED"
}
```

This is an **application-defined** schema, not a default JSON endpoint from Spring Boot/Spring Cloud Kubernetes. Update the "authoritative read" timestamp only when an action genuinely has that meaning; never reset it on a GET to the local status endpoint.

Information must come from applied state, not desired annotations from the Deployment. Protect the endpoint, and never return Secret values, the full Environment, or kubeconfigs.

### 10.2. Metrics and Logs Should Separate Concerns

If building custom metrics, you can track authoritative source reconciliation successes/failures, reconciliation duration, failed refresh counts, and replicas not yet at target revision. These are measurement needs, not claims that the library already exports metrics with those names.

Never place errors, full URIs, constantly changing UIDs, or Secret values into metric labels. For revisions, bound version counts and series lifecycles; detailed IDs usually belong in structured logs.

Logs should distinguish disconnects, permission errors, invalid sources, notification receipt, and successful application. Enable debug logging strictly within scoped/time-bounded limits and sanitize contents before sharing. Missing telemetry during an incident must be recorded as an evidence gap.

## 11. Watcher-Stoppage Drill in a Lab Cluster

### 11.1. Preparation Prerequisites

Use an isolated cluster/namespace for drills without affecting other workloads. Have ready:

- Application `orders` with at least two replicas, reading mock source `orders-runtime` and supporting verified refresh.
- Configuration Watcher scoped strictly to the lab, with no HPA/GitOps controller auto-changing replica counts during the test.
- Non-secret config source with property `demo.revision`, baseline `R001`.
- Lab-deployed internal endpoint, such as `/internal/config-state`, returning the **active** revision and Pod UID.
- Permissions to view/scale the lab watcher, edit the lab ConfigMap, and prepared recovery paths.

Never use a real Secret source for fault drills. If the application has other reload/polling/controllers, document or exclude them from the test design; stopping Watcher does not mean every update mechanism has stopped.

### 11.2. Record Baseline and Recovery Commands Before Injecting Fault

```powershell
$labContext = 'training-cluster'
$labNamespace = 'config-outage-lab'
$watcherDeployment = 'configuration-watcher'

$watcherJson = kubectl --context $labContext -n $labNamespace get deployment $watcherDeployment -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read lab watcher Deployment.' }
$watcherBefore = $watcherJson | ConvertFrom-Json
$watcherReplicasBefore = [int]$watcherBefore.spec.replicas
if ($watcherReplicasBefore -lt 1) { throw 'An active watcher baseline is required.' }
```

Record the initial replica count in the drill log and prepare the recovery commands in the next section before scaling to 0. Confirm both `orders` Pods use `R001` and basic business calls succeed.

### 11.3. Stop Watcher Then Edit the Mock Source

```powershell
kubectl --context $labContext -n $labNamespace scale deployment/$watcherDeployment --replicas=0
if ($LASTEXITCODE -ne 0) { throw 'Failed to stop lab watcher.' }
kubectl --context $labContext -n $labNamespace get pods -l app=configuration-watcher
```

The selector above must match the lab manifest. Wait to confirm no test Watcher Pods remain active; setting desired replicas to 0 does not prove all Pods have terminated yet.

Update the mock source to `R002`:

```powershell
@'
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: config-outage-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
data:
  demo.revision: R002
  demo.message: mock-value-r002
'@ | kubectl --context $labContext apply -f -
if ($LASTEXITCODE -ne 0) { throw 'Failed to update lab mock source.' }
```

This must be a lab-dedicated ConfigMap with a controlled key set like the example. Never apply an abbreviated manifest over a shared or production source and wipe out other settings.

Observe the source, each Pod's revision, business errors, and restart counts. Do not manually call refresh at this stage. If a Pod is replaced or another mechanism reloads configuration, record what happened instead of forcing results to match expectations.

### 11.4. Restore Watcher and Reconcile

```powershell
kubectl --context $labContext -n $labNamespace scale deployment/$watcherDeployment --replicas=$watcherReplicasBefore
if ($LASTEXITCODE -ne 0) { throw 'Failed to restore watcher replica count.' }
kubectl --context $labContext -n $labNamespace rollout status deployment/$watcherDeployment --timeout=120s
```

If an error occurs mid-drill, immediately invoke the prepared recovery path per drill stop conditions; do not pile on further changes. Once Watcher is running again, do not mark the drill passed solely from rollout status.

Inspect watch/source, notification path, and per-Pod revisions in sequence. Depending on implementation, a restarted informer can observe current state, but do not treat that as a guarantee it replays every missed notification. When needed, use the controlled refresh/rollout workflow from recovery to converge to `R002`.

### 11.5. Drill Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Watcher stoppage detected | Operational signals and functional checks with timestamps |
| No mass application restarts | Restart counts / Pod UIDs before and after |
| Clear visibility into source and every Pod's state | API revision, effective revision, and replica list |
| Initial replica count restored | Desired/current counts and healthy watcher status |
| All serving Pods converge to accepted version | Effective state endpoint/evidence plus business checks |
| Controlled drill conclusion | Zero leftover fault injections or unplanned changes |

Maximum durations per step are set by the team for its lab and goals; `120s` in the command is only an example wait timeout, not an RTO guaranteed by the library.

## 12. API-Disconnect Drills Require a Different Design

### 12.1. Bound Scope Before Testing

Prefer isolating the API path for a test Pod group using the environment's fault-injection mechanisms. Keep management/recovery paths independent and avoid accidentally blocking DNS or business downstreams if the goal is solely API loss.

No single sample NetworkPolicy fits every CNI, Service IP, API address, and NAT setup. NetworkPolicies are additive for allow rules and implementation-dependent; see [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/). Adding a new policy may not block traffic if another policy still allows it.

Never stop a shared API server/etcd merely to simulate one client losing API access. Real control-plane outages in dedicated environments must follow corresponding platform procedures and recovery gates.

### 12.2. Drill Matrix

| Drill | Fault scope | What to observe |
| --- | --- | --- |
| A | Running Pod cannot reach API | Ability to serve with current state, read/watch errors, degradation bounds |
| B | Newly starting Pod cannot reach API | Fail-fast/initial sync, readiness, retry duration, and stop behavior |
| C | Watcher cannot reach API while app still can | Detecting watcher failure, source reconciliation, and controlled refresh |
| D | API path recovers | Reconnect/relist, load spike, effective revision of each Pod |

Each drill should vary only one primary condition and start from a recorded baseline. Use only non-sensitive mock revisions. If DNS/downstreams are also blocked, results do not isolate API-loss behavior.

### 12.3. Stop Conditions Must Be Executable

Prepare time limits, error thresholds, fault-injection operators, and recovery commands/paths outside the fault blast radius. Abort if recovery capability is lost, impact leaks outside the lab, or functionality breaches agreed limits.

After clearing the fault, verify both new connections and existing watch connections. A successful GET does not prove informers have synced or Watcher has sent all required notifications.

## 13. Short Runbook Template to Fill In per Service

| Step | Concrete actions to fill in | Gate to advance |
| --- | --- | --- |
| Identify | Record cluster, Pod scope, timestamp, revision, and impact | Incident commander assigned and initial hypothesis formed |
| Preserve service | Halt unnecessary changes, evaluate eligibility to use current state | Decision on which features continue/restrict |
| Isolate | Compare API from multiple points, check watcher and refresh stages | Pinpointed control plane, network, auth/RBAC, or refresh branch |
| Intervene | Choose one purposeful fix, timeout, and rollback path | Observable result obtained |
| Reconcile | Verify target source, distributed data, per-Pod revisions | All serving replicas meet set criteria |
| Reopen changes | Deploy a non-sensitive canary/test change if appropriate | End-to-end update path working |
| Close | Remove temporary mitigations, update evidence and follow-up fixes | No hidden errors or unrecorded operational exceptions remain |

Do not close an incident simply because connectivity alerts cleared. Before reopening rollouts, confirm new Pods can start, current sources are valid, update paths work, and serving replicas no longer diverge outside design.

## 14. Scenario: Reconstructing an Incident Timeline

Hypothetical example:

```text
10:00  orders runs R042 across 3 Pods.
10:02  watcher loses API connection; business requests still succeed.
10:04  source is updated to R043 while changes were not paused.
10:06  team notices one Pod restarted and booted with R043.
10:08  watcher connectivity is restored.
```

Checking only Watcher at 10:08 misses two issues: the outage produced heterogeneous state across replicas, and the latest revision may not yet be verified for the running cohort.

The right procedure is confirming whether `R043` is an accepted target, listing revisions across all three Pods, verifying load/refresh mechanics, and bringing every cohort intentionally into one state. If selecting `R042` to recover, clarify which source/references must change and verify compatibility remains intact.

The operational lesson here is that losing update capability does not merely produce stale data: it can create mixed old/new data because Pods experience different lifetimes.

## 15. Self-Check

- Does an unreachable API server mean every business request fails immediately? **No; check actual dependencies and remaining healthy serving paths.**
- Does an old Pod running fine prove restarting it will succeed? **No; startup may require sources/APIs the old Pod loaded earlier.**
- Does Watcher `Ready` prove every Pod applied missed changes? **No; reconcile revisions and the end-to-end update path.**
- Is seeing zero new watch events enough to conclude the watch is broken? **No; the source may simply not have changed.**
- Should the API server be placed in every application's liveness probe? **Not by default; a shared dependency failure can cause cascading restarts.**
- Should every Pod be refreshed immediately when the API recovers? **Only after confirming the target revision and selecting bounded concurrency.**
- Does scaling Watcher replicas automatically create true HA? **No; verify version mechanics, duplicate-handling safety, and role handoff if any.**
- Is stopping Watcher equivalent to simulating a full API server outage? **No; those are two distinct failure scopes requiring separate drills.**

A complete runbook states remaining serving capacity, evidence used to classify failures, bounded interventions, and criteria confirming every Pod has returned to an accepted state.
