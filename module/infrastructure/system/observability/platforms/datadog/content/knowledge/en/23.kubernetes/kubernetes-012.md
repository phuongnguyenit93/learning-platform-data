# Monitoring Fargate, Autopilot, and Managed Environment Limits

Managed environments reduce node operations, yet also alter where collectors run and what data can be observed. An Agent DaemonSet suited to standard worker VMs may not run on Fargate; a host metric emitted from a sidecar may describe only the Agent container rather than the provider's physical host.

This lesson distinguishes EKS Fargate, ECS Fargate, and GKE Autopilot, then designs observation around actual boundaries. The focus is Kubernetes on EKS Fargate and Autopilot; ECS Fargate is contrasted to avoid misapplying guides merely because both share the name Fargate.

## 1. Identify the Exact Product Before Choosing Collectors

| Environment | Primary Deployment Unit | Key Identifying Features |
| --- | --- | --- |
| EKS on EC2 | Kubernetes pod on worker node | Nodes managed by your team under the corresponding EKS model |
| EKS Fargate | Kubernetes pod on Fargate | Fargate profile and per-pod compute boundaries |
| ECS Fargate | ECS task containing containers | Task definition, ECS metadata, and ECS networking |
| GKE Standard | Kubernetes pod on node pools | Node access/config depends on cluster management |
| GKE Autopilot | Kubernetes workload with GKE-managed infrastructure | Admission, resource rules, and supported workload mechanisms |

A single EKS cluster can run both EC2 nodes and Fargate pods. In that case, never treat the whole cluster as having a single collection model.

First questions to ask:

```text
Is this EKS or ECS?
Which compute type is this specific workload running on?
Who manages the nodes and which permissions are allowed?
Is the target unit a host, pod/task, workload, or request?
Which Agent/Collector collects data, and from what source?
```

An environment label set by the application does not replace scheduling evidence. In Kubernetes, check node/pod and provider metadata; in ECS, read the actual launch type/capacity and task definition.

## 2. Observation Rights Must Follow Compute Boundaries

Model for reasoning:

```mermaid
flowchart TD
    W[Workload to observe] --> P{Active compute}
    P -->|Suitable worker VM| N[Node Agent per supported model]
    P -->|EKS Fargate| S[Agent sidecar in observed pod]
    P -->|ECS Fargate| T[Agent in same observed task]
    P -->|GKE Autopilot| A[Agent deployed per Autopilot config]
    N --> D[Datadog]
    S --> D
    T --> D
    A --> D
```

In environments restricting standard host kernel/runtime access, adding host mounts or `privileged` to a manifest does not unlock collection. It may be rejected or operate with narrower scope than expected.

Therefore, an observation contract should state both available data and boundaries:

| Signal | Expected Source | Coverage to Prove |
| --- | --- | --- |
| Resource usage | Supported metadata/kubelet/runtime | Accurate container/pod/task, unit, and timestamp |
| Workload state | Kubernetes/ECS control plane | Desired/running/ready per object |
| Logs | Chosen collection path | Source/service, freshness, and duplicates |
| Traces | Matching SDK and receiver | Test requests reach right service |
| Host/kernel | Only when supported by environment | Do not infer from metric or product names |

Never use the phrase "full visibility" without confirming which cells in that table were actually verified.

## 3. EKS Fargate Does Not Run DaemonSet Agents Like EC2 Nodes

AWS explicitly notes EKS Fargate does not support DaemonSets, privileged containers, `HostPort`, or `HostNetwork` in pod manifests. Each Fargate pod has an isolated compute boundary. [AWS EKS Fargate considerations](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html).

Design consequences:

- A healthy DaemonSet on EC2 workers does not cover Fargate pods.
- Do not add tolerations trying to "force" a DaemonSet onto Fargate; it is not a standard scheduling issue.
- Do not rely on host address and `hostPort` as defaults for application → Agent traffic.
- Features requiring kernel/host privileges must be checked for support individually.

In Datadog, EKS Fargate uses an Agent sidecar inside each monitored application pod. The sidecar collects within pod scope and can connect to the Cluster Agent for cluster-level metadata/functions. System metrics reported by the sidecar may reflect only the Agent container, not the underlying host. [Datadog EKS Fargate documentation](https://docs.datadoghq.com/integrations/eks_fargate/).

A non-empty `system.cpu.*` graph is not proof you are observing total CPU of Fargate infrastructure. Inspect metadata, verify source scope, and match against the pod/container metrics you need.

## 4. EKS Fargate Needs Consistent Sidecar, Permissions, and Connectivity

Before deploying, prepare:

```text
Fargate profile matching workload namespace/labels
Agent sidecar via supported mechanism
ServiceAccount and RBAC for data to read
API key for right site/organization
Cluster Agent and unified auth token when using that path
Secret in the exact application namespace
Network path from sidecar to Cluster Agent and Datadog
Resources for both application and sidecar
```

Secrets sharing a name in two namespaces are two separate objects. If the Agent sidecar needs a secret in the workload's namespace, a Secret existing only in the Datadog namespace cannot satisfy that reference.

The Cluster Agent auth token serves a different role from the backend API key. Changing one does not replace the other. If an installer generates a random token while sidecars use a different token, pods may start while metadata/Cluster Agent communication fails.

With automatic sidecar injection, verify Admission Controller version and provider profile. Agent sidecar injection does not mean the APM SDK was injected or all log sources were enabled.

If managing sidecar manifests manually, keep configuration in the application's management source and match current version docs. Never copy Docker/EC2 Agent host mounts into a Fargate pod.

## 5. Injection Scope in Mixed Clusters

A mixed cluster must separate scopes clearly:

| Workload Group | Expected Collection Model |
|---|---|
| Pods on supported EC2 workers | Node Agent per standard Kubernetes config |
| Observed pods on Fargate | Agent sidecar inside those pods |
| Cluster-level metadata/state/events | Cluster Agent and configured checks/collectors |

Do not inject sidecars into every EC2 pod just to maintain one cluster-wide rule. That adds unnecessary data/resource overhead or overlaps with Node Agents.

Illustrative Helm fragment selecting EKS Fargate, to merge into existing config and verify against version schema:

```yaml
clusterAgent:
  admissionController:
    enabled: true
    agentSidecarInjection:
      enabled: true
      provider: fargate
      selectors:
        - objectSelector:
            matchLabels:
              observability.example.com/agent: fargate-sidecar
```

The selector label is a team-chosen lab convention. Attach it only to pod templates whose compute profile and sidecar design match. It does not move a pod onto Fargate; Fargate profiles/scheduling handle that.

In Fargate-only clusters, review disabling standard Node Agents and where the Cluster Agent runs per docs. If EC2 nodes exist, keep Node Agents on the exact target node set. Never flip a cluster-wide toggle without knowing which coverage it drops.

## 6. ECS Fargate Is a Task Model, Not a Pod Model

ECS Fargate uses an Agent container inside the same task definition to read task/container data from ECS metadata. `ECS_FARGATE=true` belongs to Agent config for this environment—a separate path from `DD_EKS_FARGATE=true` on EKS Fargate. [Datadog ECS Fargate documentation](https://docs.datadoghq.com/integrations/ecs_fargate/).

Do not apply Kubernetes ServiceAccounts, pod annotations, or Helm DaemonSets to ECS task definitions. Conversely, a task JSON is not a manifest you can `kubectl apply` to EKS.

Inspect separately:

| ECS Component | What to Verify |
|---|---|
| Task definition revision | Which application, Agent, and log router are declared? |
| Task resources | Is total CPU/memory sufficient for all containers? |
| IAM roles | Do runtime, image/secret/log drivers have right permissions? |
| Network | Does the task have routes for image pulls and telemetry? |
| Container health/lifecycle | Does Agent exit affect the task as designed? |

Cloud integrations can bring cloud service metrics into Datadog, yet do not prove every task carries an Agent or detailed application telemetry. Evaluate each source's latency and scope separately.

When one team operates both ECS and EKS, prefix environment names clearly in runbooks so on-call engineers do not mix up rollout commands and Agent checks.

## 7. Localhost Depends on Network Namespace

In EKS Fargate, application and sidecar in one pod share a network namespace; in ECS Fargate, containers in one task communicate over `localhost` under task networking. This differs sharply from two independent Docker containers on a bridge.

AWS notes each ECS Fargate task receives an ENI and containers within the task communicate over `localhost`. Outbound paths to registries/AWS services and backends still require routing. [ECS Fargate task networking documentation](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html).

Verify endpoints hop by hop:

```text
Application → Agent in same pod/task
Agent sidecar → Cluster Agent if present
Agent → Datadog site
Log router/Forwarder → Datadog per log path
Runtime → Registry/Secret service
```

An app successfully sending traces to `localhost` does not prove the Agent reaches the backend. An Agent collecting metrics does not prove the log router has valid egress.

Do not bind APM or DogStatsD receivers to public interfaces just to avoid understanding network scope. Choose address/protocol from your model's docs, then verify with a test request/metric.

## 8. GKE Autopilot Is Not Fargate Under Another Name

Autopilot remains Kubernetes, where GKE manages node infrastructure and enforces constraints on workloads. Datadog deploys using a supported Autopilot configuration rather than turning every pod into a sidecar Agent simply because nodes are managed.

Workloads needing elevated access use partner/allowlist mechanisms. Google lists Datadog as an Autopilot partner for observability; that does not mean every image, mount, or custom edit is allowed. [GKE Autopilot partners documentation](https://docs.cloud.google.com/kubernetes-engine/docs/resources/autopilot-partners).

Operational questions:

| Question | Why Ask |
|---|---|
| Which GKE version and compute class? | Constraints/resources may differ |
| Does the Datadog chart/Operator support the Autopilot provider? | Needs right configs/mounts/admission |
| Do Agent workloads match the required allowlist? | Special privileges rely on accepted workloads |
| What resources does the pod hold after admission? | Differences from source files affect scheduling |
| Do Agents cover Spot/special compute nodes? | Taints and eligibility can leave gaps |

Do not conclude "Autopilot blocks all host access" and abandon monitoring; nor conclude "Datadog is a partner" and grant arbitrary privileges. Check capabilities for your exact feature and version.

## 9. Configuring Autopilot via Chart or Operator

Helm fragments usually require the provider plus matching pod discovery path:

```yaml
providers:
  gke:
    autopilot: true

datadog:
  kubelet:
    useApiServer: true
```

This fragment omits credentials, site, cluster name, and full resource settings. Merge into the managed release using supported chart/Agent versions. `useApiServer` for documented discovery does not turn every kubelet metric into API-server data.

With newer Operators supporting the provider annotation, configuration looks like:

```yaml
metadata:
  annotations:
    agent.datadoghq.com/cluster-provider: gke-autopilot
```

Current docs specify this annotation for Operator 1.29+; older releases use different paths. Do not set both the new annotation and legacy experimental settings together just to test. [Datadog Kubernetes distributions: Autopilot](https://docs.datadoghq.com/containers/kubernetes/distributions/#autopilot).

Do not fall back to the deprecated kubelet read-only port to bypass a discovery error. Verify provider mode, RBAC, and supported paths for the running version.

After reconcile/install, inspect live pods, events, and Agent status. A values file containing `autopilot: true` does not prove every target node/workload emits fresh data.

## 10. Allowlists and Admission Are a Separate Failure Layer

Autopilot can reject a workload for violating policy/allowlists before the Agent ever starts. That failure differs from a wrong API key or unreachable Datadog intake.

Google documents `AllowlistSynchronizer` and allowlists permitting privileged workloads within supported bounds. The mechanism scopes specific workloads rather than granting general `privileged` access to arbitrary pods. [Privileged workloads on Autopilot](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/run-autopilot-partner-workloads).

When a pod is rejected:

```text
Read exact admission message and object
Check chart/Operator/provider versions
Check allowlist/synchronizer status if used by architecture
Verify images, volumes, capabilities, and resource constraints
Check whether another webhook mutates the pod after config generation
Keep edits in management source instead of ad-hoc patches on generated resources
```

Another webhook adding containers or volumes can cause a partner workload to fail allowlist matching. Resolve interactions per workload docs rather than stripping cluster-wide admission policies. [Troubleshooting Autopilot privileged workloads](https://docs.cloud.google.com/kubernetes-engine/docs/troubleshooting/autopilot-privileged-workloads).

Record redacted rejection reasons. Writing only "Agent Pending" misses the fact that admission never accepted the workload.

## 11. Collector Resource Requests Are Part of Design

In a sidecar model, overhead scales per pod/task. In a node Agent model, overhead scales with covered nodes. Those two scaling curves produce very different collector counts.

Hypothetical arithmetic example, not a sizing recommendation:

```text
100 pods × 50m sidecar CPU request = 5 CPU requested
100 pods × 128Mi sidecar memory request = 12,800 MiB = 12.5 GiB
```

Keep units consistent when summing resources and separate requests from measured usage.

This illustrates collector requests only. It excludes apps, init containers, routers, platform overhead, capacity rounding, or billing rules. Never use it as a cost estimate sheet.

On EKS Fargate, pod CPU/memory provisioning follows distinct rules; adding a sidecar can affect allocated compute tiers. Cross-check real pod resources against AWS guidance. [Fargate pod configuration](https://docs.aws.amazon.com/eks/latest/userguide/fargate-pod-configuration.html).

Size based on enabled features, container/check count, traffic, log volume, and startup duration. A memory-starved Agent can OOM and drop visibility right when the workload needs investigation.

## 12. Autopilot Can Adjust Pod Resources

Autopilot applies defaults and enforces min/max/ratios per compute configuration; admitted pods can differ from initial Git requests/limits. Therefore, inspect the object after admission, not only the Git file. [Autopilot resource requests](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/autopilot-resource-requests).

Inspect Kubernetes:

```bash
kubectl -n datadog get pods -o wide
kubectl -n datadog describe pod <AGENT_POD>
kubectl -n datadog get pod <AGENT_POD> -o yaml
```

YAML output may contain internal configuration; share only reviewed necessary parts.

Record resources per existing container: Core Agent, Trace Agent, Process Agent, System Probe, or other feature-driven components. Do not assign one "how much RAM does the Agent need" number across all topologies.

Do not assume every Autopilot cluster shares identical bursting behavior or always sets limits equal to requests. Rules vary by capabilities/version/compute class. Use accepted resource specs and observed usage to explain behavior.

If you reduce requests to save cost yet admission bumps them back up to minimums, inspect live outcomes before claiming optimization took effect.

## 13. Logs Need an Explicitly Chosen Collection Path

| Environment | Options to Consider per Support |
| --- | --- |
| ECS Fargate | FireLens/Fluent Bit to Datadog, or CloudWatch Logs and Forwarder per design |
| EKS Fargate | Agent native kubelet logging on supported versions, or Fluent Bit/CloudWatch/Forwarder |
| GKE Autopilot | Provider-supported Agent log collection, or another managed logging path |

Do not copy EC2 Docker log mounts onto every managed pod. Filesystem paths and read permissions may not exist as on self-managed hosts.

EKS Fargate now offers native logging via Agent/kubelet in supported Agent versions, so avoid repeating outdated claims that only the CloudWatch Forwarder works. Choose based on version, permissions, selection, and operational requirements; verify the live source.

Log verification criteria:

```text
A test marker with known timestamp and workload identity
Accurate service/source/environment
No two pipelines emitting duplicate records
Suitable parsing and multiline handling
Latency within expected bounds
Log router/Agent has adequate resources and understood retry/offset behavior
```

Enabling the Logs Agent does not select every source; enabling collect-all has far broader scope than selecting specific workloads. Assess volume before expanding.

## 14. APM and Instrumentation Must Be Verified Separately

Traces require an application SDK/instrumentation, a path to a receiver, and Agent submission to the backend. Having detailed container metrics does not prove requests are instrumented.

Within the same pod/task, a local path can work with a sidecar. On Autopilot using node Agents, transport must follow supported configuration; never copy Fargate's `localhost` address into an app pod in a separate network namespace.

Automatic instrumentation carries separate compatibility rules. Current SSI docs distinguish ECS Fargate as unsupported and EKS Fargate as Preview; do not assume sidecar injection working means every SSI mode shares identical support. [SSI Compatibility](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

Verification steps:

1. Pick a lab application and supported runtime.
2. Specify whether the SDK is in the image, locally injected, or SSI.
3. Verify the new pod/task holds the intended config.
4. Send test requests carrying no real data.
5. Locate fresh traces with the right service/env/version.
6. Correlate workload/task/pod identity and receiver path.

If a Preview option does not fit rollout needs, use another supported instrumentation method for the application. Do not enable multiple tracers simultaneously to "improve odds of getting traces."

## 15. Host/Kernel Features Require a Separate Support Matrix

Do not bundle every Datadog capability under a single "Agent supported" label. An environment may support metrics/logs/APM while lacking features needing specific host kernel or network visibility.

For example, Datadog docs state Cloud Network Monitoring is unsupported on EKS Fargate. That restriction does not automatically apply to every network feature or Autopilot environment; verify per product/mechanism.

Build a table against real requirements:

| Required Feature | Environment/Version | Contract Status |
| --- | --- | --- |
| Pod/container CPU and memory | Record exact source | Verified / unverified |
| Workload desired/available state | Record cluster metadata path | Configured / missing |
| App logs | Record route | Marker received / incomplete |
| APM | Record SDK and transport | Test trace present / incomplete |
| Kernel/eBPF/network feature | Record compatibility | Supported / not applicable / conditional |
| Host OS diagnostics | Record actual permissions | Any provider-imposed limits? |

"Not applicable per platform" differs from "should exist yet collector is broken." Preserve that distinction in dashboards and monitors so you do not alert permanently on data the platform never provides.

## 16. IAM, Kubernetes RBAC, and Datadog Credentials Do Not Replace One Another

Three permission layers:

| Layer | Example Responsibilities |
| --- | --- |
| Cloud IAM | Image pulls, secret retrieval, log destinations, or cloud APIs |
| Kubernetes RBAC | Reading metadata/kubelet/API resources and event collection per architecture |
| Datadog credentials | Sending telemetry to right site/org or authenticating between Agent components |

In ECS, also distinguish execution role from task role by action. In EKS, ServiceAccounts and workload IAM mechanisms play distinct roles. Adding `cluster-admin` will not fix a Secrets Manager permission error; a valid Datadog API key does not grant Kubernetes API access.

Investigate symptoms by layer: image pull, Secret resolution, pod admission, source access, local transport, and submission. Do not widen permissions across entire workloads just because one metric is missing.

In managed environments, a privilege unsupported by the platform cannot be manufactured by editing RBAC. Focus on supported mechanisms or appropriately scoped alternative telemetry sources.

## 17. Coverage in Elastic Environments Must Track Workloads

Task/pod identities are often short-lived. A virtual node or host leaving inventory may simply be normal scaling rather than an outage.

Monitor three levels:

```text
Workload/service: desired, running/ready, request errors, and latency
Collector coverage: do target pods/tasks have the contracted collector/data path?
Instance timeline: what happened to a specific pod/task in that window?
```

For example, a service has 20 replicas under a policy requiring each Fargate replica to run an Agent sidecar. When scaling to 30, do not check only that 30 replicas are Running; verify new pods actually carry the sidecar and emit telemetry.

A sidecar injection rule failing to match labels on a new revision can let the app scale while dropping observability coverage. Conversely, a pod terminated cleanly during a rollout should not leave a host-down page firing indefinitely.

Maintain monitors for missing data across expected populations alongside service capacity/availability monitors. Correlate lifecycles to separate expected decommissions from unintended collector outages.

## 18. Verification Lab on Your Available Environment

You do not need all three platforms to complete this lesson. Pick one managed lab, record exact products/versions, and change only one test workload.

### If Using EKS Fargate

Initial read-only checks:

```bash
kubectl config current-context
kubectl get nodes -L eks.amazonaws.com/compute-type
kubectl -n <APP_NAMESPACE> get pods -o wide
kubectl -n <APP_NAMESPACE> describe pod <APP_POD>
```

Check live Fargate scheduling, sidecar containers, ServiceAccount/Secret references, and post-admission resources. Run Agent status inside the exact sidecar when access allows:

```bash
kubectl -n <APP_NAMESPACE> exec <APP_POD> -c datadog-agent -- agent status
```

Container names may vary by injection mechanism; use the exact name from the pod spec. Verify fresh pod/container metrics, one log marker along the chosen route, and a test trace if APM is in scope.

### If Using GKE Autopilot

Inspect Agent workloads, admission events, and coverage:

```bash
kubectl -n datadog get daemonset,pod -o wide
kubectl -n datadog get events --sort-by=.metadata.creationTimestamp
kubectl -n datadog describe pod <AGENT_POD>
```

Check provider config, live resources, and nodes hosting test workloads. If using Spot/special compute classes, identify which nodes need matching tolerations rather than adding a wildcard for every taint.

### If Using ECS Fargate

Inspect task definition revision, running containers, non-secret Agent environment flags, task resources, and log routes. Verify data by task/container identity; do not look for Kubernetes pods that do not exist in this model.

## 19. Recording Results with a Coverage Matrix

Recording template:

```text
Environment: EKS Fargate / ECS Fargate / GKE Autopilot
Versions: platform, chart/Operator, Agent, Cluster Agent, SDK
Test workload and identity at test time
Collector placement: sidecar/task/node Agent per provider
Resource metrics: name, unit, scope, fresh timestamp
State/capacity: source and cross-checked values
Logs: route, marker, source/service, duplicate check
APM: SDK, transport, test trace if applicable
Resources: requests/limits/provisioned after admission
Known limits: unsupported features or absent data
Unverified items and next steps
```

Example bounded conclusion: "CPU/memory for the application container inside the Fargate pod and a test trace via the sidecar are verified. Logs are not yet collected via the chosen route; Agent system metrics are not used to infer underlying host utilization."

Do not write "Fargate monitored" after seeing only one aggregated cloud metric. Nor write "missing host metrics is a bug" when the observability contract has no permission/source for that metric class.

Resource optimization decisions must rely on post-admission numbers and observed usage. Missing data caused by collector OOMs must not be mistaken for an excuse to shrink collection settings further.

## 20. Pitfalls to Avoid

| Pitfall | Better Practice |
| --- | --- |
| Fargate shares one generic guide for ECS/EKS | Identify orchestrator and task/pod unit |
| DaemonSet on EC2 covers Fargate too | Verify sidecar coverage for Fargate pods |
| Autopilot requires an Agent in every app pod | Use supported provider model |
| Sidecar system CPU equals host CPU | Inspect source scope and pick container/pod metrics |
| One API key solves all permissions | Separate cloud IAM, Kubernetes RBAC, and Datadog auth |
| `localhost` is always wrong in containers | Check pod/task network namespace |
| Agent sidecar injection equals APM SDK injection | Check both mechanisms separately |
| EKS Fargate logs always require one legacy path | Check native/forwarded options by version |
| Partner allowlist permits any manifest variant | Verify workload/config matches exact rules |
| Requests in Git equal final resources | Read admitted pod and provisioned resources |
| Every missing metric deserves an alert | Separate unsupported, disabled, and broken collector |
| Current host count equals expected capacity | Track workload lifecycle and desired/ready state |
| Enable multiple pipelines to guarantee logs | Pick route, check duplicates, and control cost |
| One supported feature means all kernel features work | Build a product/version support matrix |

The exercise is complete when you identify the right environment, prove a fresh telemetry path from a test workload, and state clearly how far that data reaches. Include one platform limit and how you will observe that operational goal using an appropriate source instead of trying to recreate host privileges the environment does not provide.
