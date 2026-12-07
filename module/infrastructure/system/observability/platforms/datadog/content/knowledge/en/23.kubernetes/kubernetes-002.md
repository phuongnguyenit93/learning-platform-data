# Installing with Datadog Operator or Helm

Installing Datadog on Kubernetes means deploying a collection system with multiple components and access permissions, not just creating a pod running the Agent. You must determine who manages configuration, whether the Agent runs on the nodes you need to observe, whether the Cluster Agent can read cluster data, and whether telemetry reaches the right Datadog organization.

This lesson presents two hands-on paths: using the Datadog Operator with the `DatadogAgent` resource, or using the Helm chart to manage Agent configuration. Choose one path for a standard Linux lab; do not install both Agent sets on the same cluster to follow the lesson. Clusters with specific constraints such as Autopilot, serverless nodes, Windows, or OpenShift require configuration tailored to their respective distributions.

## 1. The Two Methods Differ in Configuration Source

| Criterion | Operator and `DatadogAgent` | Agent Helm chart |
| --- | --- | --- |
| Primary Agent configuration | `DatadogAgent` custom resource | Helm release values |
| Management component | Controller reconciles desired state | Helm renders/applies resources on install/upgrade per deployment method |
| Where to check initial status | Custom resource status, Operator logs, and workloads | Helm status, resources, and workload status |
| Long-term change method | Edit declarative resource managed by the team | Edit values/chart version in the management source |
| Common pitfall | Installing the Operator does not mean the Agent is declared | A successful Helm release does not mean data reached the backend |

Datadog currently recommends the Operator for new deployments; Helm remains a supported option. The Operator reconciles configuration continuously, while Helm manages objects based on the chart and values. [Datadog Operator documentation](https://docs.datadoghq.com/containers/datadog_operator/).

Helm can also be used to install the Operator itself. Therefore, "having a Helm release" is not enough to conclude whether the Agent is managed directly by Helm or managed by the Operator via a custom resource. You must identify which chart the release installed and who owns the workloads.

Some versions of the Agent chart may include the Operator or migration paths. Read the pinned chart and inspect rendered manifests; do not assume the current chart matches an older guide. The lab below keeps configuration ownership clear in each branch.

## 2. Understanding the Deployed Components

```mermaid
flowchart TD
    C[Declarative config: DatadogAgent or Helm values] --> W[Workloads and RBAC in Kubernetes]
    W --> N[Node Agent on eligible nodes]
    W --> D[Cluster Agent]
    N --> K[Kubelet, runtime, host, and container data]
    D --> A[Kubernetes API and cluster-level metadata]
    N --> S[Datadog site]
    D --> S
```

The Node Agent is typically deployed as a DaemonSet to collect local node/container data. The Cluster Agent handles cluster-level data and metadata, while helping reduce direct API server queries from each Node Agent. [Cluster Agent documentation](https://docs.datadoghq.com/containers/cluster_agent/).

Components do not replace one another:

- Having an Operator pod does not prove Node Agents were created.
- Having one Node Agent does not prove every node needing monitoring is covered.
- Having Node Agent CPU metrics does not prove Kubernetes state metrics are complete.
- Having a Cluster Agent does not mean every application has APM instrumentation.

A DaemonSet runs on the set of nodes matching scheduling configuration; desired count does not automatically equal every node in the cluster. Node selectors, taints/tolerations, OS, and other conditions affect that set. [Kubernetes DaemonSet documentation](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/).

In the lab, define the target set of Linux nodes to collect from beforehand. This helps catch a DaemonSet that looks healthy yet is unintentionally scheduled on only part of the cluster.

## 3. Preflight: Right Context, Permissions, and Current State

Shell commands in this lesson use Bash. Check first:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
helm version
helm list -A
```

Read the output to confirm you are in the intended lab cluster. Find existing Datadog deployments and owners before adding a new one. Do not remove/modify another team's Agent to make room for the example.

Key items to identify:

| Scope | What to Determine |
| --- | --- |
| Kubernetes version/distribution | Is it supported by the chosen Agent, Cluster Agent, chart, and Operator? |
| Nodes | Linux/Windows, node pools, taints, and target groups to cover |
| Deployment permissions | Namespace, workloads, RBAC, and CRDs when using Operator |
| Admission policies | HostPath, security context, and permissions required by features |
| Network | Image registry, Kubernetes API, kubelet, and Datadog egress |
| Current state | Existing Agent/Operator/Helm releases and their owners |

Compatibility tables and per-distribution instructions are in the Datadog installation docs. Do not rely on minimum Kubernetes versions from old examples as a guarantee that all features of newer versions work. [Install the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

If the environment restricts standard host access, choose a supported configuration rather than disabling admission policies or granting overly broad permissions just to get pods into Running state.

## 4. Choosing Namespace, Identity, and Credentials

The lab uses namespace `datadog`, cluster name `lab-observability`, and example site `datadoghq.com`. Replace the site with your organization's actual site before deploying.

The cluster name must be stable and distinguish clusters within the same observability system. Do not reuse `kubernetes` across multiple independent clusters and expect queries to stay cleanly separated.

Check the namespace:

```bash
kubectl get namespace datadog
```

If it does not exist yet and is designated for this lab, create the namespace:

```bash
kubectl create namespace datadog
```

Prepare the API key using the environment's secret mechanism. For a lab with a protected local file containing the exact raw API key without unintended trailing newlines:

```bash
kubectl -n datadog create secret generic datadog-secret \
  --from-file=api-key=./datadog-api-key.txt
```

The example file must be created using an appropriate editor/secret provisioning mechanism, kept out of Git, and omitted from shared output. The command above is for a Secret that does not yet exist; if one already exists, identify its owner and update process rather than deleting and recreating it arbitrarily.

A Kubernetes Secret is a namespace-scoped object and must be protected by appropriate access controls and cluster configuration. Base64 in the `data` field is not secret encryption. [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

Baseline metric collection requires an API key; features such as external metrics/autoscaling may require an application key and separate permissions. Do not add an app key to the lab merely because it appears in advanced examples.

## 5. Selecting and Pinning Chart Versions

Add the official repository and update the index:

```bash
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm search repo datadog/datadog-operator --versions
helm search repo datadog/datadog --versions
```

Choose versions after checking compatibility and your environment. Chart version, Operator version, and Agent image version are distinct concepts; their numbers do not always match.

Subsequent commands use Bash variables holding the chosen chart versions:

```text
DATADOG_OPERATOR_CHART_VERSION: Operator chart version for Path A
DATADOG_AGENT_CHART_VERSION: Agent chart version for Path B
```

Set the corresponding variable in your shell before running them. Commands using `${VAR:?message}` stop if you have not set the version, preventing accidental selection of the latest release.

Inspect values for the exact selected chart:

```bash
helm show values datadog/datadog-operator \
  --version "${DATADOG_OPERATOR_CHART_VERSION:?Chon version chart Operator}"
```

Or in the Helm Agent path:

```bash
helm show values datadog/datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}"
```

Create an overrides file containing only the values you need to change. Do not copy all defaults into a self-managed file and forget them during upgrades. Check new features, deprecated fields, and defaults per version, especially when a chart may install additional controllers or webhooks.

## 6. Path A: Installing the Datadog Operator

Install the Operator chart into the lab namespace:

```bash
helm upgrade --install datadog-operator datadog/datadog-operator \
  --namespace datadog \
  --version "${DATADOG_OPERATOR_CHART_VERSION:?Chon version chart Operator}" \
  --wait --timeout 5m
```

If Operator settings must differ from defaults, store them in a separate values file and pass it with `-f`. The release name `datadog-operator` here is a lab management name, not mandatory for every deployment.

Verify:

```bash
helm -n datadog status datadog-operator
kubectl -n datadog get deployment,pod
kubectl get crd datadogagents.datadoghq.com
kubectl wait --for=condition=Established \
  crd/datadogagents.datadoghq.com --timeout=120s
```

You should see the controller active and the `DatadogAgent` API available. Installing the Operator only sets up the management mechanism; the next step declares the desired Agent deployment. [Getting Started with Datadog Operator](https://docs.datadoghq.com/getting_started/containers/datadog_operator/).

If the CRD is missing, do not tweak `apiVersion` at random until `kubectl apply` stops erroring. Check the chart version, permissions to install CRDs, and resources actually created by the chart.

In a cluster that already has an Operator, do not install another controller with overlapping reconcile scope just to match the lesson's release name. Check the watch namespace configuration and custom resource owners first.

## 7. Path A: Declaring `DatadogAgent`

Create `datadog-agent.yaml`:

```yaml
apiVersion: datadoghq.com/v2alpha1
kind: DatadogAgent
metadata:
  name: datadog
  namespace: datadog
spec:
  global:
    clusterName: lab-observability
    site: datadoghq.com
    tags:
      - env:lab
      - team:platform
    credentials:
      apiSecret:
        secretName: datadog-secret
        keyName: api-key
  features:
    kubeStateMetricsCore:
      enabled: true
    logCollection:
      enabled: false
    apm:
      enabled: false
    admissionController:
      enabled: false
```

This sample focuses on infrastructure/state data. It deliberately leaves logs, APM, and admission-based instrumentation disabled so a first exercise has an easily verifiable scope. Other features still depend on Operator/version defaults; inspect the reconciled resource and actual workloads.

CRD fields must match the schema provided by the running Operator. Reference the spec for the corresponding version rather than assuming `main` branch docs always apply to an older pinned release. [DatadogAgent v2alpha1 configuration reference](https://github.com/DataDog/datadog-operator/blob/main/docs/configuration.v2alpha1.md).

Validate against the API server before applying:

```bash
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
kubectl -n datadog get datadogagent datadog
kubectl -n datadog describe datadogagent datadog
```

A successful dry-run checks part of the schema/admission at that moment; it does not prove the controller created all workloads or telemetry has been received.

As the Operator reconciles, inspect status/conditions and created resources. If a field is missing from the schema, resolve the version/schema mismatch first instead of proceeding under the assumption that the field still takes effect.

## 8. Path B: Configuring the Agent Chart with Helm Values

If you choose the Helm path, do not also apply the `DatadogAgent` from Path A to create the same set of Agents. Use `datadog-values.yaml` for the Agent release:

```yaml
datadog:
  apiKeyExistingSecret: datadog-secret
  clusterName: lab-observability
  site: datadoghq.com
  tags:
    - env:lab
    - team:platform
  kubeStateMetricsCore:
    enabled: true
  logs:
    enabled: false
    containerCollectAll: false
  apm:
    portEnabled: false
    socketEnabled: false
    instrumentation:
      enabled: false
  operator:
    enabled: false

clusterAgent:
  enabled: true
  admissionController:
    enabled: false
```

`apiKeyExistingSecret` references a Secret in the deployment namespace with key `api-key`. Cluster name, site, and tags must match your target.

In charts that include `datadog.operator.enabled`, the sample disables that dependency so the lab demonstrates direct Agent management via Helm. Verify fields and defaults for the chosen chart; charts change across versions. KSM Core/APM/logs settings must also be checked in the version-matched schema/values. [Official Datadog chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Do not treat Helm values keys as `DatadogAgent` fields: `datadog.logs.enabled` and `spec.features.logCollection.enabled` belong to two different schemas. They serve similar goals but cannot be copied into the same positions between the two files.

An unknown values key may be ignored if the chart does not use it; Helm accepting the YAML file is not enough to prove a toggle took effect. Check the rendered manifests and runtime configuration.

## 9. Path B: Rendering and Deploying the Release

Render first to inspect the intended workloads:

```bash
helm template datadog-agent datadog/datadog \
  --namespace datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}" \
  -f datadog-values.yaml
```

Because the sample references an existing Secret, no raw API key needs to be embedded in values. Still control rendered output, as other configurations may include internal details or secrets when you extend the example.

Check these items:

```text
Namespace and resource names
DaemonSet for Node Agents
Cluster Agent Deployment/Service
Secret reference with matching name/key
ServiceAccounts and RBAC
Host mounts, scheduling, and resources
Whether webhooks/controllers are created as intended
Features enabled or intentionally disabled
```

Deploy:

```bash
helm upgrade --install datadog-agent datadog/datadog \
  --namespace datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}" \
  -f datadog-values.yaml \
  --wait --timeout 5m
```

Then verify:

```bash
helm -n datadog status datadog-agent
kubectl -n datadog get daemonset,deployment,pod -o wide
```

`--wait` and timeout track certain Kubernetes deployment conditions; they do not verify whether Datadog accepted the API key or all expected metrics appeared. Flag behavior must match the environment's Helm version. [Helm upgrade reference](https://helm.sh/docs/helm/helm_upgrade/).

Record the release name, namespace, and values file in the deployment log. Future upgrade/uninstall commands must target the right release, not merely a namespace shared with other tools.

## 10. Checking Workloads and Node Coverage

Both paths require common verification:

```bash
kubectl get nodes
kubectl -n datadog get daemonset
kubectl -n datadog get deployment
kubectl -n datadog get pods -o wide
kubectl -n datadog get events --sort-by=.metadata.creationTimestamp
```

Cross-check:

| Item to Verify | How to Reason |
| --- | --- |
| DaemonSet desired | Set of nodes Kubernetes deems need the Agent per scheduling config |
| Ready/available | Pods that have met readiness conditions |
| Nodes in pod list | Which nodes actually host the Agent |
| Expected nodes uncovered | Inspect selectors, OS, taints, tolerations, and policies |
| Cluster Agent replicas | Whether enough pods are ready per desired config |
| Restarts | Whether repeated crashes/OOMs or startup errors occur |

For example, the lab has three Linux workers, yet DaemonSet desired is two. Do not conclude the install succeeded merely because Ready is also two. Explain whether the third node was intentionally excluded or missed due to an unintended selector/taint.

Conversely, Agent pod count does not always equal worker count plus one in every cluster. Control-plane nodes, virtual nodes, node groups, and selection configs change the eligible set.

If a pod is Pending, read Events and scheduling constraints first. If CrashLoopBackOff, read the failing container's logs. If ImagePullBackOff, check registry/reference/egress. Do not fix any of these error classes by granting `cluster-admin` to the Agent.

## 11. Inspecting Inside Node Agent and Cluster Agent

Pick the exact pod names from real output, then replace placeholders in the commands:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
kubectl -n datadog exec <CLUSTER_AGENT_POD> -- datadog-cluster-agent status
```

If a pod has multiple containers or different container names, pick the right container declared in the pod spec. Do not run `agent status` in the Operator container and conclude a missing binary is a Node Agent failure.

Inspect the Node Agent for:

```text
Hostname/node identity
Kubelet/runtime access
Expected system/container checks
Connection to Cluster Agent if used
Submission/forwarding and related errors
Features actually enabled
```

Inspect the Cluster Agent for API access, metadata/cluster checks, and permission or connection errors. Status showing data does not mean every advanced feature is enabled.

Fetch logs from the right place:

```bash
kubectl -n datadog logs <NODE_AGENT_POD> -c agent --tail=100
kubectl -n datadog logs <CLUSTER_AGENT_POD> --tail=100
```

In the Operator path, when resources are not created or drift from desired state, also inspect Operator pod logs and `DatadogAgent` status. In the Helm path, compare values/rendered output against live resources. These two workflows point you to the management layer at fault.

Do not share raw env or Secrets while troubleshooting. Record versions, symptoms, timestamps, and relevant errors with secrets redacted.

## 12. Verifying Data in Datadog

Open the right organization/site and locate the cluster by its declared cluster name. Look for data with timestamps after deployment rather than using historical data from an earlier test as proof.

A suitable verification sequence:

1. Correct host/node identity and fresh system metrics are present.
2. Container/pod data appears in the lab cluster scope.
3. Corresponding namespace/workload metadata is present.
4. Workload or node state metrics appear per configured collectors.
5. Environment/team and cluster tags separate the data cleanly.

Metric names and tags depend on source and version; pick them from the live Metrics Explorer/Catalog rather than guessing. An illustrative CPU user query:

```text
avg:system.cpu.user{env:lab} by {host}
```

Add cluster scope using a tag actually present in the data if your environment has multiple lab clusters. `env:lab` alone is not enough to isolate clusters.

Kubernetes state metrics and runtime usage metrics answer two different questions. Having CPU/memory usage does not prove desired/available replicas or pod readiness is collected properly. Pick at least one known workload state signal to cross-check against Kubernetes.

As for logs/APM, the baseline sample intentionally does not deploy those targets. Do not search for logs and call the metrics install broken, nor claim "full application observability" after checking only CPU/node data.

## 13. RBAC, Kubelet, and Network Must Be Diagnosed Separately

Three permission/connectivity paths are easily conflated:

| Path | Common Issues |
| --- | --- |
| Operator/Helm → Kubernetes API | Insufficient permission to create CRDs, RBAC, workloads, or blocked by admission |
| Agent/Cluster Agent → cluster data sources | Unable to read kubelet/API/runtime per config |
| Agent/Cluster Agent → Datadog | Wrong site/key, DNS, proxy, TLS, or blocked outbound |

A successfully mounted Kubernetes Secret does not prove the key is valid for the organization. A pod that can call the API server does not prove the kubelet endpoint is reachable too.

If logs report `Forbidden`, identify the component, service account, resource, and verb being denied. Compare against the RBAC created by the chart/Operator and the features required. Do not grant overly broad permissions and stop troubleshooting once the warning disappears.

If kubelet TLS fails, check node address, certificate, and trust configuration per distribution. Do not use disabling TLS verification as a default setting just to turn status green.

If submission fails, check site/key and the network path of the corresponding pod/node. A proxy used by the container runtime for image pulls does not automatically apply as the proxy for the Agent sending telemetry.

Policies may affect Node Agent, Cluster Agent, Operator, and webhooks differently. Keep the component name in your notes instead of simply writing "Datadog cannot connect."

## 14. Enabling Logs and APM After Establishing a Baseline

Once infrastructure/state is verified, expand one feature at a time with a concrete goal:

| Feature | Parts to Add |
| --- | --- |
| Container logs | Enable Logs Agent, select workloads/sources, mounts, and appropriate log processing |
| APM | Receiver/transport, application instrumentation, and service tags |
| Admission instrumentation | Webhook, namespace/workload scope, and SDK/runtime support |
| Application integrations | Templates/annotations, endpoints, and credentials |
| External metrics/HPA | Cluster Agent metrics provider, app key/permissions, and HPA config |

Do not turn on all toggles just to generate more data in an initial lab. A good change specifies a test workload, expected signal, acceptance criteria, and rollback path.

For example, enable logs for one test namespace, emit a known marker, and verify service/source and timestamp. For APM, generate a test request and find a trace with the right service/version; seeing an open receiver port is not enough to prove requests are instrumented.

In the Operator path, edit `spec.features` or the appropriate custom resource fields. In the Helm path, edit the corresponding values. Keep changes in the management source; do not patch a controller-generated DaemonSet directly and expect it to survive reconciliation/upgrades.

Application `env`, `service`, and `version` tags also need to be configured along the actual telemetry path. A global host tag does not distinguish all services running in the cluster.

## 15. Upgrades Must Manage Multiple Versions

Record at least:

```text
Kubernetes/distribution version
Helm CLI version
Chart version
Operator image version if applicable
DatadogAgent API/schema version if applicable
Node Agent image version
Cluster Agent image version
Configuration source and applied revision
```

With the Operator, upgrading the chart/controller, CRDs, and Agent deployment are separate parts to understand. Do not assume upgrading the Operator updates every Agent image to your desired version, or that rolling back the controller automatically rolls back custom resources/schemas.

With the Helm Agent, pin the chart and inspect defaults/image changes before upgrading. `--reuse-values` can carry over unintended old settings when defaults change; maintain a clearly managed values set and inspect rendered output.

CRDs have a distinct lifecycle. Helm has specific rules for CRDs in charts; specific Datadog charts may use additional management mechanisms. Follow the upgrade procedure for your exact chart/Operator version rather than assuming CRDs update and roll back like a Deployment. [Helm docs on CRDs in charts](https://helm.sh/docs/topics/charts/#custom-resource-definitions-crds).

After an upgrade, re-verify node coverage, hostname, a host metric, a state signal, and enabled features. "Helm revision incremented" or "Operator pod rolled out" does not replace verifying actual data.

If using GitOps, update the revision in the declarative source and observe controller/GitOps sync. An out-of-band manual command may be reverted by the management system.

## 16. Stage-by-Stage Troubleshooting Table

| Symptom | Check First |
| --- | --- |
| `no matches for kind DatadogAgent` | CRD, API version, and cluster context |
| Operator Running but no Agents | Does a custom resource exist, watch scope, status, and reconcile permissions |
| Secret not found or missing key | Namespace, secret name, and key `api-key` |
| Helm reports ownership conflict | Existing resources and which release/Operator owns them |
| Unknown field in custom resource | CRD schema mismatch with manifest/version |
| Values accepted but toggle has no effect | Key path for exact version and rendered manifests |
| Agent Pending | Taints/tolerations, selectors, resources, and admission |
| ImagePullBackOff | Image/reference/registry/egress and pull credentials |
| Agent Running but state metrics missing | Cluster Agent, KSM Core, API/RBAC, and collectors |
| Metrics present but no logs | Collection feature/source not enabled or not configured |
| Data going to wrong host/cluster | Cluster name, hostname/resource identity, and tags |
| Rollout creates two Agent sets | Two management sources, migration, or overlapping release scopes |
| Delete pod and it reappears | Workload controller still managing desired state |

Follow the chain: configuration source → created resources → scheduling/readiness → Agent/checks → submission → backend query. Do not alter a dashboard query to hide an Agent missing read permissions on its source.

When asking for help, provide method, versions, namespace/release/resource, error timestamps, and relevant output with secrets redacted. That is far more useful than a screenshot showing only the number of Running pods.

## 17. Cleaning Up the Lab by Owner

If using the Operator, delete the lab `DatadogAgent` before uninstalling the controller managing it:

```bash
kubectl -n datadog delete datadogagent datadog
```

Watch the resource cleanup/finalization process. If the resource gets stuck, check the Operator, events, and dependencies; do not manually delete finalizers to mask an incomplete cleanup.

Only if the Operator release belongs to this lab and manages no other resources, uninstall:

```bash
helm -n datadog uninstall datadog-operator
```

If using a dedicated lab Helm Agent release:

```bash
helm -n datadog uninstall datadog-agent
```

Secrets created outside Helm or CRDs may have a different lifecycle. Verify ownership and remaining consumers before cleaning up. Do not delete the entire namespace or all Datadog CRDs just to clean up an exercise: the namespace may hold other tools, CRDs are cluster-scoped, and custom resources may still be in use.

Stopping the collector stops new data from arriving from it; historical data or cloud integration data may still remain. Do not call an uninstall failed simply because historical hosts/metrics remain visible in Datadog.

## 18. Hands-On Exercise and Completion Criteria

Choose one branch and record:

| Evidence | What to Prove |
| --- | --- |
| Context/namespace | Right lab cluster and deployment scope |
| Chart/image versions | Can explain the running configuration |
| Source config | `DatadogAgent` or Helm values is the clear management source |
| Secret reference | Right namespace/name/key, no raw credential exposed |
| Workloads | Node Agents and Cluster Agent match design |
| Node coverage | All target nodes accounted for, exclusions explained |
| Runtime status | Required checks/connections working |
| Datadog data | Fresh host metric and state signal in the right cluster |
| Feature scope | Aware of which logs/APM or other features are unconfigured |
| Lifecycle | Know how to upgrade/change config/clean up by proper owner |

A complete exercise does not need to turn on every product. You need to deploy a collector with a clear management source, prove fresh data from the lab cluster, and explain why any node is uncovered if applicable.

Finally, compare the two methods through operational questions: where does desired configuration live, who reconciles it, where do errors surface, and which piece do you change or roll back. Answering those questions helps you pick the right install method and keep managing Datadog cleanly beyond the initial deployment.
