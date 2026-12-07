# Cluster Checks, Endpoint Checks, and Collection Workload Distribution

## 1. Learning Objectives

A Kubernetes Service has multiple backends. Calling the Service address observes the shared access path, yet does not guarantee every backend was checked. Conversely, running the exact same check against a shared database from every node creates redundant load without adding useful visibility.

Cluster checks and endpoint checks address two different observation units. The Cluster Agent manages configurations and dispatch; node Agents or Cluster Check Runners execute them based on check type, locality, and supported configuration.

After this lesson, you will be able to:

- Choose a cluster check or endpoint check based on the measurement goal.
- Distinguish template configurations from resolved check instances.
- Explain Cluster Agent coordination and the role of the runner pool.
- Configure both a shared check and per-endpoint checks without misaggregating results.
- Estimate collection load by cardinality, interval, and execution time.
- Verify discovery, assignment, execution, tags, and data across rollout/failover.

Examples must be cross-checked against your Agent, Cluster Agent, chart/Operator, and integration versions. The goal is architecture and verification methodology; do not treat one short manifest as sufficient for every production topology.

## 2. Choose the Unit to Observe First

Start with the question, not the feature name:

| Question | Appropriate Unit of Observation |
|---|---|
| Can metrics be collected from this managed database? | One database target per integration scope |
| Does the Service address respond from where the check runs? | Service access path |
| Does every backend Pod expose working metrics/health endpoints? | Individual endpoints |
| How much resource is a process using on each node? | Local per-node/container sources |
| What error rate do users experience? | Requests/transactions, requiring suitable metrics/APM |

A periodic health check does not automatically equal the error rate of all user requests. Scraping an endpoint's metrics also does not create distributed traces.

Without a clear unit, you risk creating one check per node when only one target is needed, or checking only the Service when visibility into every replica is required.

## 3. What Is a Cluster Check?

A cluster check is for a single configuration observing a shared resource, such as an in-cluster service or an external endpoint. The Cluster Agent holds the configuration and dispatches it to an eligible executing Agent, rather than letting every node Agent run the same config independently.

This mechanism aims for per-instance ownership and can reassign work if an executor leaves the pool. See [Cluster Checks](https://docs.datadoghq.com/containers/cluster_agent/clusterchecks/).

"One check instance" does not mean a service can only have one measurement. An integration can have multiple instances for different targets or settings. What to avoid is unintended duplicate executions targeting the exact same subject.

A cluster check targeting a Service URL may still be load-balanced to one backend per call. It observes the Service path from the executor rather than scraping every backend at once.

## 4. What Is an Endpoint Check?

Endpoint checks generate instances for each endpoint of a Kubernetes Service. For Pod-backed endpoints under the standard mechanism, checks are assigned to the node Agent on the same node as each Pod, enabling appropriate metadata/tagging. [Endpoint Checks with Autodiscovery](https://docs.datadoghq.com/containers/cluster_agent/endpointschecks/).

Example:

```text
Service health-lab
    Endpoint A: Pod A on node-a
    Endpoint B: Pod B on node-b
    Endpoint C: Pod C on node-b
```

One endpoint check config can spawn three matching instances within discovered endpoints and active policy. `node-b` running two instances makes sense because two backends reside there; that is not misdistribution.

Instance count fluctuates with scaling, rollouts, readiness, lifecycle, and supported discovery sources. Do not equate Deployment replica count with running endpoint checks at every instant.

## 5. What Does the Cluster Agent Coordinate?

```mermaid
flowchart TD
    CFG[Supported config files annotations or CRs] --> DCA[Cluster Agent]
    API[Service and endpoints metadata] --> DCA
    DCA --> C[Cluster check instances]
    DCA --> E[Endpoint check instances]
    C --> POOL[Node Agent or runner pool per config]
    E --> LOCAL[Node Agents by Pod locality]
    POOL --> TARGET[Shared or external target]
    LOCAL --> POD[Each endpoint Pod]
    POOL --> DD[Datadog]
    LOCAL --> DD
```

This is a logical flow. The Cluster Agent dispatches check configurations; it does not schedule application Pods like the Kubernetes scheduler. Nor does it proxy all telemetry results through itself by default.

Separate five steps:

```text
Configuration source is read.
Target and template are resolved.
Instance is assigned.
Executor runs the integration.
Data is sent and queried.
```

One step succeeding does not guarantee later steps. Assignment may succeed while the target is unreachable; a backend query may use the wrong scope even when the check produced data.

## 6. Cluster Check Runners Are an Optional Pool

Cluster Check Runners are a group of Agents configured specifically to run dispatched cluster checks. They offload shared integrations from node-local duties.

In the standard model, Pod-backed endpoint checks still use node Agents for locality. Runners do not replace local CPU, memory, log, or metric collection on every node. [Cluster Check Runners](https://docs.datadoghq.com/containers/guide/clustercheckrunners/).

When using runners, confirm:

- The Cluster Agent recognizes the execution pool properly.
- Runners contain integration code and dependencies.
- Target network, credentials, and certificates work from runners.
- Scheduling, resources, and distribution constraints are suitable.
- No other config source is unintentionally running the same target.

Do not enable runners just to fix check failures. A wrong password or non-listening endpoint still fails regardless of executor count.

## 7. Locality and Special Cases

The co-located Pod-backed endpoint rule binds data to the right Pod/container. It is not a mechanical rule for every address inside every Service.

Cases requiring separate verification:

```text
Endpoints without Pod backing.
Static Pods or control-plane endpoints.
External targets represented through a Service.
Workloads on platforms lacking standard node Agents.
Endpoints not yet ready or terminating.
```

Some cases convert into cluster checks or follow dedicated resolution/dispatch rules. Do not fabricate Pod identities just to give every endpoint identical tags.

If no node Agent runs on the node needing locality, a runner pool does not automatically restore all locality mechanisms. Verify coverage and platform-supported options.

## 8. Cluster Check Example for a Shared URL

Lab check configuration content:

```yaml
cluster_check: true
init_config: {}
instances:
  - name: shared-lab-health
    url: https://status.lab.example/health
    timeout: 2
    tags:
      - env:lab
      - observation_scope:shared-target
```

The URL is a placeholder for your lab target. This is an `http_check` integration config, not a Kubernetes manifest to apply directly.

Place the config into the Cluster Agent source per your deployment method, such as `clusterAgent.confd` in a chart with matching schema. Config placed under the node Agent section may be pushed to every node, creating different ownership.

Do not attach the runner's hostname as if the shared URL belonged to that host. Add service, team, or target tags meaningful to the observed object and inspect resolved tags.

For database or authenticated checks, supply integration config and supported secret mechanisms; keep real credentials out of public examples.

## 9. Example Service with Two Perspectives

Suppose lab Pods carry `app:health-lab` and serve `/health` on port 8080. The Service exposes port 80 forwarding to backend port 8080.

Service fragment using AD annotations v2 on a supported environment:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: health-lab
  namespace: lab-observability
  annotations:
    ad.datadoghq.com/service.checks: |
      {
        "http_check": {
          "init_config": {},
          "instances": [
            {
              "name": "lab-service-path",
              "url": "http://%%host%%:80/health",
              "timeout": 2,
              "tags": ["observation_scope:service"]
            }
          ]
        }
      }
    ad.datadoghq.com/endpoints.checks: |
      {
        "http_check": {
          "init_config": {},
          "instances": [
            {
              "name": "lab-endpoint-path",
              "url": "http://%%host%%:8080/health",
              "timeout": 2,
              "tags": ["observation_scope:endpoint"]
            }
          ]
        }
      }
spec:
  selector:
    app: health-lab
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The two annotation keys target different scopes: `service` resolves the Service address per its mechanism, while `endpoints` resolves each endpoint address. Ports also differ in the example, so do not copy one URL onto the other while ignoring `targetPort`.

This is an intentional two-view design. Separate instance names and scope tags so they are not mistakenly aggregated as trials of a single unit.

## 10. What the Two Perspectives Prove

| Observation | Likely Explanation | Additional Evidence Needed |
|---|---|---|
| Service check OK, one endpoint failing | Shared path responds yet a specific backend has an issue | Traffic routing, readiness, Pod logs, and other endpoint checks |
| Service check failing, endpoints OK | Issue with Service path, routing, or reachability from executor | DNS/Service/NetworkPolicy and where the check runs |
| All endpoints failing | Application, shared config, or access path has an issue | Pod health, listener, credentials, and network |
| Endpoint checks failing on one node only | Node condition or differing Agent/locality | Coverage, node network, and executor status |

A passing Service check does not guarantee every user request succeeds. It is one observation from one location using one configured request. Low frequency may miss a failing backend depending on routing or conditions.

Endpoint checks add per-backend resolution; they also do not replace end-to-end tests or real user traffic measurements.

## 11. DatadogInstrumentation for Services When Supported

Stacks supporting `DatadogInstrumentation` can target a Service to configure endpoint checks. This avoids embedding configs in Service annotations, provided compatible CRDs/controllers and versions exist.

Example:

```yaml
apiVersion: datadoghq.com/v1alpha1
kind: DatadogInstrumentation
metadata:
  name: health-lab-endpoints
  namespace: lab-observability
spec:
  targetRef:
    apiVersion: v1
    kind: Service
    name: health-lab
  config:
    checks:
      - integration: http_check
        initConfig: {}
        instances:
          - name: lab-endpoint-path
            url: "http://%%host%%:8080/health"
            timeout: 2
            tags:
              - observation_scope:endpoint
```

Service targets do not use `containerName` like workload targets. Use the CR instead of endpoint annotations during the exercise so higher-precedence annotations do not mask results and look like the CR failed to run.

Target, namespace, version, and precedence prerequisites are detailed in [DatadogInstrumentation CRD](https://docs.datadoghq.com/containers/guide/configure-autodiscovery-with-the-datadoginstrumentation-crd/).

## 12. Configuring Dispatch and Receivers

For the complete flow, the Cluster Agent must read/discover config types, enable dispatch, and communicate with executors. Receiving Agents need providers matching those check types.

Illustrative Helm fragment:

```yaml
datadog:
  clusterName: lab-cluster
  clusterChecks:
    enabled: true

clusterAgent:
  enabled: true

clusterChecksRunner:
  enabled: true
  replicas: 2
```

This example shows roles only; credentials, network, resources, scheduling, and chart versions must be configured separately. Do not treat both runner Pods being Running as proof that checks are assigned.

For manual installs, config providers/listeners and endpoint/cluster check settings must match documentation. Do not copy a provider variable that overwrites other active providers.

Choose one management source for the resource set. Installing an extra Helm chart alongside an Operator owning Agents can create two collector sets without fixing dispatch.

## 13. Every Instance Needs an Ownership Profile

For each check, document:

```text
Config source and integration.
Logical target or specific endpoint.
Resolved instance identity.
Type: cluster or endpoint.
Assigned executor.
Locality or pool eligibility rationale.
Tags and collection interval.
```

One template with two instances and ten endpoints generates far more work than "one config file." Two Services selecting the same Pods can also cause duplicate endpoint collection if both are configured.

Do not equate file count, Service count, Pod count, and check instance count. Inventory using resolved configs and actual assignments.

When ownership moves, match by instance/target and timestamp. A new executor Pod name does not mean the target service moved hosts.

## 14. Credentials, Code, and Network Belong to the Executor

The Cluster Agent holding or dispatching config does not mean secrets/files automatically exist where the check runs. The executing runner or node Agent needs the integration code, dependencies, and access data.

| Requirement | Question |
|---|---|
| Code | Is the integration/custom package present on all eligible executors? |
| Credentials | Do passwords/tokens reach the process using them? |
| Certificates/files | Do paths exist and stay readable from the executor? |
| Network | Do DNS, routes, ports, TLS, and policies permit access? |
| Target permissions | Does the check account have read permissions for the right data? |

A custom check depending on a file located only on `node-a` is not suitable for arbitrary dispatch to `node-b`. If locality is genuinely required, design check type and executor scope within supported capabilities.

Do not infer a runner has database access from the Cluster Agent's Kubernetes API permissions. Those are two separate access layers.

## 15. Tags: Target Differs from Check Host

Cluster checks represent shared resources and do not default to attaching the executor's hostname or inheriting all of its host tags. Checking an external database from `node-b` does not make the database a resource of `node-b`.

Pod-backed endpoint checks carry corresponding context and metadata via their collection path. Verify tags like cluster, namespace, service, and endpoint identity in live data before using group-by.

Add purposeful custom tags:

```text
observation_scope:service or endpoint.
target_role:shared-cache if meaningful.
team or env per management contract.
```

Do not attach ephemeral endpoint IPs to every custom metric out of habit. They help drill-down yet have different cardinality/lifecycles than workload identity.

A runner's version tag should not be used as the target's version. Target version needs an accurate metadata source or should be left unset/unknown.

## 16. Sizing by Work Rather Than Check Count Alone

Two checks can differ vastly in elapsed time, CPU, and emitted samples. A check waiting 2 seconds on network I/O is not equivalent to a check spending 2 seconds of CPU parsing a large payload.

Illustrative occupancy model:

```text
200 instances
average 0.6 seconds elapsed per run
desired interval around 15 seconds

200 × 0.6 / 15 = 8 equivalent execution slots in an idealized model
```

The number 8 does not mean 8 CPU cores. It represents time-occupancy pressure, excluding skew, bursts, timeouts, and real scheduler mechanics.

Monitor:

- Duration and errors/timeouts per integration instance.
- Assigned job count and whether cadence stays on schedule.
- Executor CPU, memory, and GC where applicable.
- Metric samples, payloads, and submission rate.
- Backend data latency.

Increasing runner Pods does not split a single instance. Internal worker/check runners inside one Agent also differ from Cluster Check Runner Pod count.

## 17. Cost Scales with Endpoints and Metric Dimensions

Suppose 60 endpoints, each producing 500 points in a simplified model on a 15-second interval:

```text
60 × 500 / 15 = 2,000 nominal points/second
```

This estimates pipeline load assuming each series emits one point per interval. Histograms, mappings, retries, filtering, and run duration change real totals. It is not a billing forecast.

Scaling to 120 endpoints while keeping everything else constant doubles nominal load. Adding high-cardinality labels multiplies series per endpoint as well.

Select metrics/dimensions purposefully, pick appropriate intervals, and avoid uninventoried wildcard configs. Shortening intervals to spot incidents faster also increases connections and work at the target.

Do not optimize only the Collector/Agent side while forgetting that monitoring queries themselves can add load to the database or endpoint.

## 18. Balancing and Advanced Dispatching

Equal check counts do not imply equal load. One executor holding a few slow or sample-heavy checks can be heavier than one holding dozens of lightweight checks.

The Cluster Agent provides advanced dispatching depending on capabilities/versions, using execution time and sample volume stats to guide distribution. Verify feature availability, stats collection status, and installation defaults rather than copying flags from old examples unchecked.

Constraints remain:

- Endpoint locality is not bypassed just to balance all work.
- Single instances may not be splittable.
- Network or target latency may be the bottleneck outside runners.
- Runner pool scheduling/anti-affinity must stay intact per supported architecture.

Evaluate balance by load, check latency, and data quality—not merely a table showing identical check counts per Pod.

## 19. Failover Is Not an Exactly-Once Transaction

When an executor stops reporting, the Cluster Agent can reassign checks via the dispatch mechanism. Even so, do not treat this as a system-wide exactly-once transaction across every network partition or handover window.

During verification, observe:

```text
When the old executor stops operating.
When assignment transfers.
When the new executor succeeds.
Any missing data gap or overlap.
Changes in target tags/instance identity.
```

A gap should not be replaced with zero and interpreted as healthy or idle. A brief overlap must also be distinguished from a persistent duplicate config.

If a check performs actions with side effects on the target, understand rerun conditions; monitoring integrations should ordinarily be configured for read-only observation. Do not rely on monitoring dispatch as a strict transactional business job scheduler.

## 20. Verifying Discovery, Dispatch, and Execution

Illustrative read commands:

```sh
kubectl -n lab-observability get service health-lab -o yaml

kubectl -n lab-observability get endpointslices \
  -l kubernetes.io/service-name=health-lab -o wide

kubectl -n <AGENT_NS> exec <CLUSTER_AGENT_POD> -- agent configcheck

kubectl -n <AGENT_NS> exec <CLUSTER_AGENT_POD> -- agent clusterchecks

kubectl -n <AGENT_NS> exec <EXECUTOR_POD> -c <AGENT_CONTAINER> -- agent status
```

Actual discovery APIs/resources depend on implementation; EndpointSlice inspection checks backing endpoints in the live cluster without proving the provider received the same data.

Look for config source, instance ID, resolved URL/host, executor, and run outcomes. Finally, verify data in Datadog using cluster/target/scope tags and the right timeframe. [Troubleshooting Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster_and_endpoint_checks/).

Config output may contain target info or credentials; save/share only appropriate redacted parts. Do not treat Pod Running status as a substitute for check instance status.

## 21. Troubleshooting Table

| Symptom | Check First |
|---|---|
| Config missing in Cluster Agent | Config source, annotations/CR, provider, and parsing |
| Config present yet not dispatched | Executor pool, token/network, target type, and capabilities |
| Endpoint checks missing some backends | Live endpoints, readiness/policy, Pod association, and node coverage |
| Assigned yet execution fails | Integration code, secrets, network, certificates, and target permissions |
| Runner idle yet node Agent heavy | Endpoint/locality work or other tasks outside runner pool |
| Check count rises after app scale | Likely expected as endpoints increase; check designed unit |
| Target load grows with node count | Static config deployed to all nodes or duplicate check sources |
| Metrics lack host tags | Expected semantics for cluster checks; verify target tags |
| Switching runner breaks queries | Query tied to executor hostname or instance metadata? |
| Data latency grows | Duration, backlog, sample volume, export errors, and backend query |
| Switched to CR yet old config persists | Preceding annotations and other config sources |
| Service OK yet backend failing | Two observation scopes; check individual endpoints and live traffic |

Pick the first unverified layer. Do not scale runners to fix invalid JSON, and do not edit labels to fix a TLS error.

## 22. Controlled Distribution Lab Exercise

Use a lab Service with a few backends and mock data, without heavy load:

1. Record cluster/Agent versions, node coverage, and config source.
2. Create one Service observation and one endpoints observation as shown, using distinct scope tags.
3. Reconcile Service ports/`targetPort`s against real endpoints.
4. Locate the single cluster-check instance and resolved endpoint instances.
5. Verify the executor for each type, especially Pod locality on standard nodes.
6. If using runners, verify cluster checks actually run on the intended pool; do not infer endpoint behavior from pool name.
7. Scale or roll out the lab workload in a planned way, observing endpoint/check counts and lifecycle changes.
8. If testing failover, keep within lab scope, recording handover time and data quality.
9. Remove unneeded lab config sources and confirm no stray checks linger.

Recording template:

```text
Observation question and unit:
Cluster / namespace / target:
Agent / Cluster Agent / chart or Operator versions:

Config source:
Type cluster / endpoint / local:
Service ports and backend ports:
Template and resolved instances:
Executor/pool/locality:
Code/secrets/network on executor:
Tags and interval:

Results:
Config discovered:
Assignments:
Execution duration/errors/samples:
Backend data and query:
Target/executor load:
Scale/rollout/failover and gaps/overlaps:
Checked for duplicate sources:
Remaining limitations:
```

The template separates config distribution from collection workload distribution instead of just counting Agent Pods.

## 23. Self-Check Questions

1. How does a cluster check targeting a Service URL differ from endpoint checks?
2. Does a passing Service check prove every backend is healthy?
3. Why might desired replica count not equal running endpoint check count?
4. Is Cluster Agent check dispatching the same as Kubernetes scheduling application Pods?
5. Which duties does a runner pool offload, and which node-local duties does it not replace?
6. Why might a check assigned to a runner still lack a secret even when the Cluster Agent has it?
7. How do differing Service ports and `targetPort`s affect check URLs?
8. When a Service target uses `DatadogInstrumentation`, does `containerName` play the same role as with a workload target?
9. How does a template with multiple instances multiplied across endpoints increase load?
10. Can total elapsed time divided by interval be used as an exact CPU core count?
11. Why should cluster-check metrics not treat the runner host as the target host?
12. What evidence separates a failover gap from a persistent duplicate-collection configuration?

Choose the right target unit, keep check ownership clear, and verify execution location after configuration resolves. When cluster checks, endpoint checks, and runner pools are scoped properly, you can scale Kubernetes collection while keeping generated load, attached metadata, and per-observation limits clear.
