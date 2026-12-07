# Node Agent, Cluster Agent, and Cluster Check Runner Architecture

## 1. Learning Objectives

In a Kubernetes cluster, you should not let every node Agent query all metadata and run the same check against a shared service. Nor can you remove node Agents and expect a single central component to see the full CPU, memory, and local logs of every node.

The Datadog architecture on Kubernetes separates responsibilities: the node Agent observes the node/workload scope, the Cluster Agent centralizes certain data and cluster-level coordination, and the Cluster Check Runner is a group of Agents dedicated to running cluster checks when load separation is needed.

After this lesson, you will be able to:

- Distinguish the three components and their common deployment forms.
- Separate the metadata/configuration path from the observability data path.
- Choose a node check, cluster check, or endpoint check based on the target to measure.
- Explain when to use Cluster Check Runners and which functions they do not replace.
- Identify RBAC, token, network, secrets, and execution capacity requirements.
- Verify the full chain from discovered configuration and assigned check to data received in Datadog.

Default behavior and configuration schemas depend on the Agent, Cluster Agent, Helm chart, or Datadog Operator. Examples serve as a foundation for reading the architecture, not complete production manifests for every environment.

## 2. The Big Picture

```mermaid
flowchart TD
    API[Kubernetes API server] --> DCA[Cluster Agent]
    DCA -->|Assigned metadata and configs| NA[Node Agents]
    DCA -->|Cluster check configs if runners are used| CCR[Cluster Check Runners]
    LOCAL[Kubelet runtime cgroup and node sources] --> NA
    APP[Application Pod on node] -->|Logs traces metrics per config| NA
    NA -->|Assigned checks| TARGET[Service or endpoint to observe]
    CCR -->|Assigned cluster checks| TARGET
    NA --> DD[Datadog]
    CCR --> DD
    DCA -->|Cluster-level or self data per config| DD
```

Arrows represent logical roles, not every connection, port, or a single topology. An application may use a different trace path depending on the chosen architecture.

The key point is that the Cluster Agent does not by default become a proxy transporting every log/span from node Agents. It helps centralize metadata interactions and cluster-level functions; each executing component still has its corresponding data export path.

Datadog describes the Cluster Agent as a central layer between the API server and node Agents to reduce query load and provide cluster-level metadata. [Cluster Agent for Kubernetes](https://docs.datadoghq.com/containers/cluster_agent/).

## 3. Comparing the Three Components

| Component | Primary Scope | Common Deployment | Should Not Expect |
|---|---|---|---|
| Node Agent | Node, containers, local sources, and assigned checks | DaemonSet on eligible nodes | Seeing every host completely from a single Pod |
| Cluster Agent | Metadata/coordination and configured cluster-level functions | Deployment with replicas and suitable Service | Running every integration or forwarding all telemetry |
| Cluster Check Runner | Executing a dedicated pool of cluster checks | Agent Deployment configured in the runner role | Replacing node Agents for per-node resource collection |

The names Cluster Agent and Cluster Check Runner are easy to confuse. The Cluster Agent decides and distributes configurations via the dispatch mechanism; the runner is where the check actually executes when assigned.

A runner is still a type of Agent deployment with a dedicated role, not an application Kubernetes controller. It does not schedule application Pods or modify the Deployment being measured.

## 4. Node Agent and Locality

The Node Agent needs data sources close to the node: kubelet, runtime, cgroup/proc, or log paths depending on the platform and features. It can also run integrations for containers discovered by Autodiscovery.

A DaemonSet helps maintain a Pod on nodes within the selected scope. An Agent is not guaranteed on every physical node simply because a DaemonSet exists: selectors, affinity, taints/tolerations, OS, or managed environments can alter that scope. [Kubernetes DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/).

When a node is missing data, check whether the Agent is actually running on that node, has sufficient read sources, and can send data. A healthy Cluster Agent does not compensate for missing local mounts or permissions.

Features such as logs, APM receiver, process, or kernel/network may require separate configuration. Having Node Agent CPU metrics does not prove all of those features are enabled.

## 5. Cluster Agent and Cluster-Level Metadata

The Kubernetes API holds relationships among Pods, namespaces, Services, workloads, and control configurations. That metadata helps turn a container measurement into information that can be filtered by workload or owner.

If every node Agent independently fetches the same set of cluster-level metadata, query cost and permission management can scale with the number of nodes. The Cluster Agent helps centralize supported responsibilities and pass the needed information to node Agents.

However, you must distinguish:

```text
Resource state in the Kubernetes API.
Actual usage measured by the node/runtime.
Endpoint health observed by an integration check.
Business results produced by the application.
```

For example, a Deployment desiring 5 replicas is state/configuration. Container CPU is usage. An HTTP endpoint returning errors is a connectivity/application observation. No single layer replaces all the others.

Some features such as external metrics for autoscaling or admission/instrumentation may involve the Cluster Agent when enabled. Do not assume every cluster uses those features just because the component is installed.

## 6. From Autodiscovery to Where the Check Runs

A check can be configured from a static source or a suitable Autodiscovery mechanism. You should know four separate steps:

```text
Configuration is discovered.
Target and template variables are resolved.
Check is assigned to a suitable execution location.
Check runs and data is sent.
```

A ConfigMap with valid contents does not prove the Cluster Agent has read it. A dispatched check does not prove the runner can reach the target. A check running successfully also does not prove the Datadog query is filtering the right tags.

Therefore, verify step by step. Do not use the Running Pod status of the components as the sole proof for the entire chain.

## 7. Node Check, Cluster Check, and Endpoint Check

| Type | Typical Target | Reason to Choose |
|---|---|---|
| Local/node check | Source tied to a specific node or container | Requires locality and local sources |
| Cluster check | Shared service in the cluster or external endpoint | Avoid every node running equivalent check copies |
| Endpoint check | Each endpoint behind a Kubernetes Service | Need visibility into each backend, not just a load-balanced address |

A cluster check is suitable for a managed database or a shared Service endpoint. The Cluster Agent holds the configuration and dispatches it to an executing Agent, rather than letting every node run the same check. [Cluster Checks](https://docs.datadoghq.com/containers/cluster_agent/clusterchecks/).

An HTTP check against a Service address may only observe whichever backend is selected on that call. It does not automatically scrape every Pod behind it. If the question is whether each backend returns valid metrics, you need an appropriate collection type at the endpoint or container level.

Decide based on the unit you need to measure, not solely on whether the address contains `.svc`.

## 8. Endpoint Checks and Locality

For Pod-backed endpoints, the standard mechanism dispatches an endpoint check to the node Agent on the same node as the corresponding Pod. This supports associating Pod/container metadata where appropriate. Non-Pod-backed endpoints or special cases may follow different documented mechanisms. [Endpoint Checks with Autodiscovery](https://docs.datadoghq.com/containers/cluster_agent/endpointschecks/).

For example, a Service with three Pods:

```text
Service URL: a logical address for access.
Pod A endpoint: may need separate observation.
Pod B endpoint: may need separate observation.
Pod C endpoint: may need separate observation.
```

Three endpoint checks are not duplicate errors of a single cluster check if the true target is three backends. Conversely, a cluster check duplicated across every node is a different problem.

Do not automatically move every endpoint check to runners just because runners are enabled. Understand the check type, Pod association, and what the runtime/version supports.

## 9. What Does a Cluster Check Runner Add?

If node Agents both collect local data and run many cluster checks, integration load can compete with node duties. A pool of Cluster Check Runners helps offload cluster check execution to a dedicated pool.

Runners are optional. They are useful when you need clearer management of capacity and scope for cluster checks; standard endpoint checks still stay tied to node Agents per their respective mechanism. [Cluster Check Runners](https://docs.datadoghq.com/containers/guide/clustercheckrunners/).

What is separated is where the check runs, not moving the target or database itself. The runner must be able to reach the target and have the required integration code, configuration, certificates, and credentials.

Increasing the number of runners will not automatically fix a check failing on SQL, missing secrets, or timeouts caused by a network policy. Before scaling, determine whether the bottleneck is check duration, job count, runner resources, or the endpoint itself.

## 10. A Three-Node Example

Suppose a cluster has:

```text
node-a: checkout Pods
node-b: payment Pods
node-c: consumer Pods

An external managed database.
A shared metrics Service.
A group of endpoints needing per-Pod observation.
```

A design could be:

- Node Agents collect per-node usage/logs and local integrations as needed.
- Cluster Agent provides metadata, discovery, and dispatches check configurations.
- Cluster checks for the managed database and shared Service run on an assigned node Agent or the runner pool if present.
- Endpoint checks requiring locality run on the node matching the Pods per the verified mechanism.

Do not assume "there are 3 nodes" means there must be 3 Cluster Agents or 3 runner Pods. Node Agent count depends on node scope; Cluster Agent and runner replicas are based on availability requirements, coordination capacity, and workload volume.

Nor should you treat the node hosting a runner as the host of the managed database. Where the check executes and the resource being observed are two distinct entities.

## 11. Two Paths to Check Independently

### Coordination and Metadata Path

```text
Kubernetes API → Cluster Agent
Cluster Agent ↔ node Agents/runners via supported protocol
```

### Execution and Data Path

```text
Executor Agent/runner → integration target
Executor → Datadog via configured submission path
Node Agent → local sources and Datadog
```

A runner that receives configuration but cannot route to the database still produces no results. A node that can send metrics but cannot communicate with the Cluster Agent may lack cluster-level metadata or related configurations.

The Cluster Agent also has an export path for features running on it. Do not design firewall rules assuming all data flows solely through one central Pod if the actual architecture does not work that way.

## 12. RBAC, Tokens, and Credentials

Three layers usually need to be distinguished:

| Layer | Purpose |
|---|---|
| Kubernetes ServiceAccount/RBAC | Allows reading or performing required Kubernetes operations per feature |
| Token between Agents and Cluster Agent | Secures internal component communication per configuration |
| API key and integration credentials | Sends data to Datadog or connects to the check target |

Cluster Agent setup uses a shared token via a Secret so related components can communicate, along with appropriate RBAC. [Set Up the Datadog Cluster Agent](https://docs.datadoghq.com/containers/cluster_agent/setup/).

The internal token does not replace the Datadog API key. Nor does the API key replace the database password or certificate required by a check. If a check is moved to a runner, a secret present only on the Cluster Agent might not reach the actual execution site.

Do not dump the entire resolved configuration or Secret for investigation. Only verify the reference source and the non-sensitive parts needed. Base64 in a Secret is not a mechanism that makes values safe to share publicly.

## 13. Network Edge by Edge

Map connections according to the environment:

| Caller | Reachable Target | Purpose |
|---|---|---|
| Cluster Agent | Kubernetes API | Metadata and cluster-level functions |
| Node Agent | Kubelet/runtime or node sources | Local metrics and data |
| Node Agent/runner | Cluster Agent Service | Receive metadata/configs per role |
| Check executor | Database/HTTP endpoint/device | Execute integration |
| Data-sending component | Datadog site/intake or proxy | Export telemetry |

Ports, TLS, DNS, and NetworkPolicy must follow the actual version/features. Do not open all ports between all Pods just so one check can run.

Distinguish successful DNS resolution, successful TCP connection, successful TLS/authentication, and successful query/check. They are different levels of evidence.

In managed Kubernetes, the control-plane endpoint or external services may have specific restrictions. Placing a check under the right type does not automatically create network paths or access permissions to the target data.

## 14. Role-Based Helm Configuration Example

The following fragment illustrates enabling the Cluster Agent, cluster checks, and runners in a chart with the corresponding schema:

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

This is not a complete values file yet. Credentials via Secret, site, resources, scheduling, and desired collection features are still required. Verify the chart version and rendered manifests before deploying.

If using the Operator, use the CRD schema of that Operator version; do not paste Helm keys into the `DatadogAgent` spec and assume they take effect. Choose a single management source for the same set of Agent resources to avoid two installations collecting simultaneously.

Runner replicas need eligible nodes according to the installation's scheduling/anti-affinity rules. Keep the documented constraints; do not delete them just to get every Pod Running without understanding check identity and distribution.

## 15. Check Configuration Must Go to the Right Place

A check configured for the Cluster Agent to dispatch differs from an integration file deployed directly to every node Agent.

Example lab HTTP check content:

```yaml
cluster_check: true
init_config: {}
instances:
  - name: lab-service-health
    url: http://health-lab.default.svc.cluster.local/health
    timeout: 2
    tags:
      - env:lab
      - service:health-lab
```

The DNS name is an example for a cluster using the corresponding domain where the lab Service already exists. This is a check configuration, not a Kubernetes manifest to apply directly.

Place the content according to the installation's cluster-check config mechanism, such as the Cluster Agent configuration section in the chart or a supported Autodiscovery source. Do not simply put the same content in node Agent config and expect the Cluster Agent to manage ownership automatically.

If a custom check requires specific code or packages, they must be present on all executors that could be assigned. A configuration file does not automatically carry every execution dependency to the runner.

## 16. Check Metadata and Tags

A cluster check measuring a shared resource typically does not tie metrics to the executor's hostname. A check running on node-b does not mean the external database belongs to node-b.

Therefore, do not assume cluster check metrics will inherit all host tags of the execution site. Use cluster identity and configured tags per the supported mechanism; inspect resolved tags before writing queries or alerts.

Endpoint checks have endpoint locality and metadata according to their own semantics. The same integration can produce different tag scopes when run as a cluster check, endpoint check, or local check.

Important values include:

```text
Stable cluster name.
Namespace/workload or appropriate target identity.
Service/env/version if meaningful for the data.
Integration instance name.
```

Do not attach the runner's version as the database version just so the field is non-empty. Metadata must accurately describe the observed object.

## 17. Execution Capacity and Sizing

Check count is not the only measure. A slow check, one waiting on network, or one generating many metric samples can be heavier than many small checks.

An illustrative estimate:

```text
120 check instances
each run takes 0.5 seconds elapsed on average
each instance needs to run roughly every 15 seconds

Total converted execution time: 120 × 0.5 / 15 = 4 equivalent slots
```

This is an idealized occupancy-time load model, not a conclusion that 4 CPU cores are required. Elapsed time may include I/O; concurrency, scheduler, bursts, serialization, and practical limits also apply.

Monitor check duration, delayed checks, errors/timeouts, sample volume, and executor CPU/memory. Distinguish an Agent's internal `check runner` from the number of Cluster Check Runner Pods; they are two different layers of concurrency.

Scale when there is evidence of demand and distribution. Increasing replicas does not make a single check automatically split if that integration/mechanism does not support it.

## 18. High Availability and Handover

There are multiple layers of availability:

- Cluster Agent replicas, Service, leadership for features requiring a leader.
- Runner pool and scheduling on suitable nodes.
- Node Agent coverage.
- Integration target and network path.
- Telemetry submission path.

Adding two replicas does not by itself prove HA. You need resources, readiness, suitable anti-affinity or topology, RBAC, tokens, and verified handover behavior.

The dispatch mechanism aims for check ownership rather than running the same configuration on every node. Even so, it should not be treated as a system-wide exactly-once transaction across every restart, network partition, or handover moment. Evaluate gaps/overlaps based on telemetry and check type.

When the Cluster Agent is disrupted, node-local streams may continue to the extent they do not depend on the lost functions; metadata or check dispatch may be affected differently. Do not conclude all metrics have stopped or everything is completely normal from just one component.

## 19. Verifying Three Layers of State

You can start with read commands using placeholders for real namespace/Pod/container names:

```sh
kubectl -n <NS> get daemonsets,deployments,pods -o wide

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent status

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent configcheck

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent clusterchecks

kubectl -n <NS> exec <EXECUTOR_POD> -c <AGENT_CONTAINER> -- agent status
```

`configcheck` helps inspect received configurations; `clusterchecks` helps inspect dispatch status; status on the executor helps verify whether the check runs and produces results. Diagnostics are described in [Troubleshooting Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster_and_endpoint_checks/).

Do not share raw output if it contains sensitive target configurations or credentials. Record only the instance identity, config source, executor, and required status.

Next, check data in Datadog with the right time range and tags. A running check queried with the wrong scope can still look like missing data.

## 20. Scenario: Check Dispatched but No Metrics

The Cluster Agent receives a database configuration and assigns it to a runner. The runner Pod is Running, yet the expected data is missing.

Check in order:

1. Is the right check instance present in the runner's status?
2. Is the required integration code/version available?
3. Does the runner have the secret/certificate and properly resolved configuration?
4. Does the runner have DNS/network/TLS access to the target?
5. Does the check report authentication errors, timeouts, or query permission issues?
6. Are metrics/service checks generated and submitted?
7. Does the backend query match the cluster/target/tags and time window?

Do not scale runners immediately when the root cause is a missing credential on the executor. Do not adjust node Agent mounts if the check executes on a runner and does not need that node source.

Mapping the exact failing edge usually cuts down significantly on unrelated changes.

## 21. Scenario: Same Service Checked Multiple Times

An external database has a static configuration deployed to every node Agent, while a cluster-check config also exists on the Cluster Agent. As node count grows, monitoring connections rise abnormally.

The cause may be unclear ownership. Each node runs a local instance, while another instance is also dispatched via the cluster check mechanism.

Remediation steps:

- Identify all configuration sources targeting the same endpoint.
- Choose the unit of measurement and check ownership location.
- Remove duplicate configurations via the management source, keeping the valid path.
- Verify the actual count of executors/instances after the change.
- Reconcile connections, metric series, and results.

Do not assume every metric will scale strictly by the node count. Tags, metric types, and backend aggregation can manifest differently: duplicate series, inaccurate counts, or overwrites. The problem to solve is redundant execution and unclear data scope.

## 22. Lab Exercise and Architecture Template

In a lab cluster, using a mock HTTP endpoint and a small workload:

1. Verify node Agent coverage along with node/container data.
2. Verify Cluster Agent communication with the API and node Agents per configuration.
3. Add a cluster check to the lab endpoint, trace configuration discovery, dispatch, and executor.
4. Verify data has the right target/cluster tags.
5. If learning runners, enable the pool with a compatible config and verify the actual execution site.
6. Try adding a node or shifting a workload in a planned way, observing check ownership without disrupting production.
7. If testing restart/failover, record data intervals and before/after state without assuming zero-gap handover.
8. Clean up unused lab checks and components via the management source.

Recording template:

```text
Cluster and Kubernetes version:
Agent / Cluster Agent / chart or Operator versions:
Node Agent coverage and local sources:
Cluster Agent replicas/Service/leadership:
Runner pool and scheduling:

Each check:
Type local / cluster / endpoint:
Config source:
Target identity:
Eligible executor:
Where code/dependencies/secrets reside:
Network path:
Received tags:

Evidence:
Config discovered/resolved:
Dispatch ownership:
Check execution and errors:
Backend data:
Resources and check latency:
Failover/rollout and limits:
```

The template keeps clear who coordinates, who executes, and what is being observed.

## 23. Self-Check Questions

1. What are the three primary responsibilities of the Node Agent, Cluster Agent, and runner?
2. Why does the Cluster Agent not replace node-local usage collection?
3. Does the existence of a DaemonSet guarantee the Agent runs on every node?
4. How does Kubernetes metadata/state differ from runtime usage?
5. When should a cluster check be used instead of repeating a configuration on every node?
6. Does checking a Service URL automatically observe each backend?
7. How do standard endpoint checks relate to locality?
8. Is a runner receiving configuration sufficient to reach the target?
9. Do the internal token, Datadog API key, and database password serve the same role?
10. Why should external database metrics not carry the runner's hostname as if it were the database host?
11. Does increasing runner replicas automatically split a single check?
12. What three layers of evidence are needed to confirm a cluster check works from source to Datadog?

Describe the architecture in three sentences: what data is collected at the node, what information is coordinated at the cluster level, and which check runs on which executor. When those boundaries are clear, you can scale, assign permissions, and troubleshoot Datadog on Kubernetes without confusing metadata, configuration, and execution data.
