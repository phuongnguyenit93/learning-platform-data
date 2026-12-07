# DatadogAgent Resource, values.yaml, and Kubernetes Secret

When deploying Datadog on Kubernetes, you need to distinguish the desired configuration of the Agent, the tool that turns that configuration into workloads, and where credentials are provided. Three things commonly appear: the `DatadogAgent` resource, a Helm values file, and a Kubernetes `Secret`.

They are not three interchangeable formats for the same thing. Understanding their distinct roles helps you edit the right place, avoid running duplicate Agents, and operate configuration changes or key rotations safely.

## 1. Three Components with Different Responsibilities

| Component | Read By | Contains | How It Is Used |
|---|---|---|---|
| `DatadogAgent` resource | Datadog Operator | Desired Agent state per CRD | Submitted to Kubernetes API |
| Helm values | Matching Helm chart | Chart values used to render manifests | Passed with `-f` during render/install/upgrade |
| Kubernetes `Secret` | Kubernetes and configured workloads/controllers | Sensitive data or authentication credentials | Referenced by name and key |

The Datadog Operator continuously reconciles the `DatadogAgent` resource. The Agent chart uses values to render Kubernetes objects at deploy/upgrade time. [Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/).

A clear operational convention is:

- Collection configuration lives in version-controlled manifests or values.
- Secret values are supplied through the secret management mechanism.
- Deployment configuration holds only references to secrets.
- Which controller or release manages the workloads must be explicitly recorded.

### Two Fundamental Flows

```mermaid
flowchart TD
    OV[Operator chart values] --> O[Datadog Operator]
    D[DatadogAgent resource] --> O
    O --> W1[Agent workloads managed by Operator]
    AV[Datadog Agent chart values] --> H[Helm render and release]
    H --> W2[Agent workloads managed by Helm]
    S[Kubernetes Secret] --> W1
    S --> W2
```

The diagram shows two approaches for learning and comparison. Within a specific node/workload scope, choose a clear Agent owner; do not deploy both approaches as two independent Agent sets just to "cover all configs."

## 2. Distinguishing Two Charts That Both Use values.yaml

Two common chart names:

| Chart | Primary Role |
|---|---|
| `datadog/datadog-operator` | Installs and configures the Operator |
| `datadog/datadog` | Installs the Agent directly via the Agent chart |

Both can accept a file named `values.yaml`, yet their schemas differ.

For example, an `operator-values.yaml` file used to configure the controller does not automatically turn an Agent chart key into Agent configuration. In the Operator path, most Agent configuration lives inside the `DatadogAgent` resource managed by the controller.

Datadog installation docs present Operator and Helm as separate deployment paths. [Install the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

### Filenames Do Not Define Meaning

The following names are merely conventions:

```text
operator-values.yaml
datadog-values.yaml
datadog-agent.yaml
datadog-credentials
```

A file named `datadog-agent.yaml` can contain the wrong schema if contents were copied by mistake. Always inspect the structure and identify which tool consumes it.

| Check | DatadogAgent Manifest | Agent Chart Values |
|---|---|---|
| `apiVersion` and `kind` | Present on resource | Not required as values |
| `spec.global.clusterName` | Operator path | Not an Agent chart key |
| `datadog.clusterName` | Not a spec path | Agent chart key |
| How it enters the system | `kubectl apply` or GitOps for resource | `helm ... -f` or Helm GitOps |
| Primary validation | CRD schema and controller | Chart schema/templates and Kubernetes API |

## 3. Choosing Scope, Namespace, and Versions First

Before preparing manifests, record:

- Target Kubernetes context and cluster.
- Namespace dedicated to Datadog.
- Organization's Datadog site.
- Stable cluster name.
- Planned Operator/chart/Agent versions.
- Credentials provisioning source.
- Features to enable in the initial phase.
- Change management and rollback mechanism.

Example used throughout this lesson:

```text
Namespace: observability
DatadogAgent name: datadog
Helm Agent release if using Helm path: datadog-agent
Secret name: datadog-credentials
Secret API key field: api-key
Cluster name: learning-staging
Datadog site: fill according to actual organization
```

Namespace is part of resource identity. A Secret named `datadog-credentials` in `default` does not automatically satisfy a reference in `observability`.

Keep the Secret and the Agent-consuming resource in the namespace designed for them. Do not treat "a Secret exists somewhere in the cluster" as proof of a valid reference.

### Distinguishing Versions

Chart version, Operator version, Agent version, and Kubernetes API version are not a single number.

A newer chart may generate different manifests even if you keep values unchanged. A field shown in recent docs may not yet be supported by the installed CRD/controller. Pick specific versions, inspect the corresponding schema, and verify before upgrading.

## 4. Kubernetes Secret: Object Name and Key Name Are Different

A Secret structure can be illustrated as:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: datadog-credentials
  namespace: observability
type: Opaque
stringData:
  api-key: "<DATADOG_API_KEY_FROM_APPROVED_SECRET_SOURCE>"
```

The placeholder is not a valid key. This manifest is for understanding structure; do not commit files with real key values into a repository.

| Element | Meaning |
|---|---|
| `metadata.name` | Secret object name |
| `metadata.namespace` | Object namespace |
| `api-key` | Data field name inside the Secret |
| Value of `api-key` | Datadog API key content |

Kubernetes `stringData` accepts strings and converts them into `data`; `data` uses base64 values. Base64 is data encoding, not security encryption. Securing Secrets also requires proper access controls and storage protection mechanisms. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### A Secret Does Not Substitute Its Name for the API Key

For example:

```text
Secret object: datadog-credentials
Data key: api-key
Secret value: real key supplied by the credentials management system
```

Do not use the string `datadog-credentials` as the API key value. That is only the name used to look up the object.

Likewise, `api-key` is not the Secret name unless you deliberately name it so. Keeping distinct names reduces operational mistakes.

## 5. Creating a Secret Without Putting the Key in Commands

In real environments, prefer the organization's secret management mechanism: syncing from a secret manager, a secret-management controller, or a provisioning pipeline with appropriate permissions.

If you need to create a Secret for a lab and already have a credentials file provisioned through a secure workflow, shell example:

```bash
kubectl create secret generic datadog-credentials --namespace observability --from-file=api-key=/run/credentials/datadog-api-key --dry-run=client -o yaml | kubectl apply -f -
```

The path refers to a file on the machine or environment running `kubectl`, not automatically a file inside a Pod. The file must contain the exact intended value; verify formatting at the source without printing the key to the screen.

The pipeline passes the Secret manifest via stdin to apply. It does not create new security permissions and does not replace CI log controls. Avoid enabling shell tracing or saving output containing Secrets.

If the Secret already holds multiple keys, do not overwrite it with an incomplete replacement that accidentally deletes other keys. Update through the secret-management mechanism that owns the object.

### Common Ways Data Leaks

- Putting the real key in `--set datadog.apiKey=...`.
- Pasting the key into a manifest and committing it.
- Attaching full Secret YAML to a ticket.
- Printing the Agent environment during debugging.
- Saving rendered output with inline Secrets into CI logs.

For shareable deployment configs, keeping the Secret name and referenced key is enough.

## 6. Path A: Operator and the DatadogAgent Resource

This path requires the Operator/controller and corresponding CRD before Kubernetes accepts a `DatadogAgent` resource.

Minimal resource example for credentials and identity:

```yaml
apiVersion: datadoghq.com/v2alpha1
kind: DatadogAgent
metadata:
  name: datadog
  namespace: observability
spec:
  global:
    clusterName: learning-staging
    site: "<DATADOG_SITE>"
    credentials:
      apiSecret:
        secretName: datadog-credentials
        keyName: api-key
```

Replace `<DATADOG_SITE>` with the real site, such as `datadoghq.com` or `datadoghq.eu` per your organization. Do not choose the site based solely on where the Kubernetes cluster is hosted.

In the Operator schema:

- `secretName` is the Secret name.
- `keyName` is the field inside the Secret.
- `clusterName` and `site` sit under `spec.global`.

The credentials structure is documented in the Operator reference under `global.credentials.apiSecret`. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

### Illustrative Deployment Sequence

The following commands apply to a chosen environment authorized for deployment. This is a lesson guide, not actual deployment output.

```bash
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm upgrade --install datadog-operator datadog/datadog-operator --namespace observability --create-namespace --version "<OPERATOR_CHART_VERSION>"
```

Replace the version placeholder with the selected release. If the environment already has a platform-managed Operator, use that Operator within its configured scope; do not install an extra controller just for starting a lab.

Once the Operator/CRD is ready and the Secret exists in the right namespace:

```bash
kubectl get crd datadogagents.datadoghq.com
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
```

Server-side dry-run verifies that the Kubernetes API accepts the resource in that environment. It does not prove the API key is valid or the Agent can submit data.

### Reconciliation Differs from Editing a Pod Directly

The Operator pattern uses a controller to drive actual state toward desired state. Durable configuration therefore resides in the resource managed by the controller. [Kubernetes Operator pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/).

Editing a DaemonSet/Pod generated by the Operator directly may be overwritten on reconciliation. To change the Agent, update `DatadogAgent` or schema-supported override points.

## 7. Path B: Agent Chart and datadog-values.yaml

If choosing the `datadog/datadog` chart, a basic values file can look like:

```yaml
datadog:
  clusterName: learning-staging
  site: "<DATADOG_SITE>"
  apiKeyExistingSecret: datadog-credentials
```

Do not place `spec.global.credentials.apiSecret` into this file. The Helm chart does not automatically translate Operator schema into values schema.

In the Datadog chart, `apiKeyExistingSecret` references a Secret containing the `api-key` field. The field for an application key is `appKeyExistingSecret`, using key `app-key`. [Datadog Agent chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

### Render Before Deploying

```bash
helm show values datadog/datadog --version "<AGENT_CHART_VERSION>"
helm template datadog-agent datadog/datadog --namespace observability --version "<AGENT_CHART_VERSION>" -f datadog-values.yaml
```

Use a specific version and inspect rendered objects, secret references, and feature settings. If a configuration still includes inline credentials, rendered output may contain sensitive data; handle output per security policy.

```bash
helm upgrade --install datadog-agent datadog/datadog --namespace observability --create-namespace --version "<AGENT_CHART_VERSION>" -f datadog-values.yaml
```

The Secret must exist in the release namespace before the workloads needing it start. `--create-namespace` does not automatically create the Secret you reference.

### Values Are Inputs to the Chart

Helm merges chart defaults with deployer-supplied values. Files passed with `-f` and `--set` parameters act as overrides according to Helm rules. [Helm values files](https://helm.sh/docs/chart_template_guide/values_files/).

Record only the values you intentionally manage, rather than copying all defaults and inadvertently retaining old defaults when upgrading the chart.

Do not run `kubectl apply -f datadog-values.yaml` as if it were a Kubernetes manifest. Values must be rendered by the chart first.

## 8. Comparing the Same Intent Across Two Schemas

| Intent | DatadogAgent | Agent Chart Values |
|---|---|---|
| Cluster name | `spec.global.clusterName` | `datadog.clusterName` |
| Datadog site | `spec.global.site` | `datadog.site` |
| API key Secret | `spec.global.credentials.apiSecret.secretName` | `datadog.apiKeyExistingSecret` |
| Key inside API Secret | `apiSecret.keyName` | `api-key` per chart |
| Enable logs | `spec.features.logCollection.enabled` | `datadog.logs.enabled` |
| Collect all container logs by default | `spec.features.logCollection.containerCollectAll` | `datadog.logs.containerCollectAll` |
| App key reference when needed | `spec.global.credentials.appSecret` | `datadog.appKeyExistingSecret` |

Check the fields for your exact version before applying. The table helps locate keys; it does not replace the full schema.

### Deliberately Enabling Logs Example

Operator:

```yaml
spec:
  features:
    logCollection:
      enabled: true
      containerCollectAll: false
```

Helm Agent chart:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
```

These are fragments to merge into an existing config. When collect-all is disabled, you must configure explicit log sources for selected workloads. Enabling log collection does not automatically prove every container has logs. [Kubernetes log collection](https://docs.datadoghq.com/containers/kubernetes/log/).

Do not enable multiple features simultaneously just to match an "all features" example. Each feature has its own data requirements, permissions, resources, and collection scope.

## 9. API Key, Application Key, and Cluster Agent Token

These values serve different purposes:

| Credential | Purpose | Where Used in Example |
|---|---|---|
| API key | Agent submits data to Datadog | Secret key `api-key` |
| Application key | Calls Datadog API for features needing corresponding permissions | Secret key `app-key` when feature requires it |
| Cluster Agent token | Authenticates internal Agent–Cluster Agent exchange | Separate config managed by deployment |
| Image pull secret | Accesses private image registry | Pod/image pull configuration |

Datadog distinguishes API keys for intake from application keys for API access. Application keys need scopes/permissions matching the feature; do not automatically use broad administrative permissions for a metric-reading task. [API and application keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Do not put an API key into the Cluster Agent token field or use an image-pull Secret in place of the Datadog credentials Secret.

### Add Application Key Only When Needed

For example, the external metrics server for autoscaling requires an application key per its documentation.

Operator fragment:

```yaml
spec:
  global:
    credentials:
      appSecret:
        secretName: datadog-application-credentials
        keyName: app-key
  features:
    externalMetricsServer:
      enabled: true
```

Agent chart fragment:

```yaml
datadog:
  appKeyExistingSecret: datadog-application-credentials
clusterAgent:
  enabled: true
  metricsProvider:
    enabled: true
```

These fragments merge into the existing API key configuration. The application key Secret must also be provisioned properly. [Further configure the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/configuration/).

Do not add an app key just to fix general log submission failures. First identify which credential type the failing component actually uses.

## 10. Verifying Across Three Layers

A complete deployment is more than a command returning success.

### Layer 1: Configuration Accepted

With Operator:

```bash
kubectl get datadogagents -n observability
kubectl describe datadogagent datadog -n observability
```

Inspect status, conditions, events, and version-specific messages. Do not treat the existence of the resource as proof the controller finished reconciling.

With Helm:

```bash
helm list -n observability
helm status datadog-agent -n observability
```

Confirm the release and chart version match. A deployed release does not prove all Agent workloads are healthy or exporting data.

### Layer 2: Workloads and Credential References Active

```bash
kubectl get daemonsets,deployments,pods -n observability
kubectl get events -n observability --sort-by=.metadata.creationTimestamp
```

Compare Agent Pod counts against eligible nodes, as well as the status of other configured workloads.

Verify the Secret object exists in the right namespace without printing its values:

```bash
kubectl get secret datadog-credentials -n observability
```

Object existence does not prove the right key is inside. Verify key names through your secret source tooling or a format printing only key names; do not include `data` or `stringData` in shared output.

If an Agent Pod reports `CreateContainerConfigError`, check events to see whether a Secret/key is missing or another cause applies. If ImagePullBackOff, check registry/image pull credentials; that is a separate authentication path from the Datadog API key.

### Layer 3: Data Arrives at the Right Organization/Site

- Agent status shows required checks and no persistent authentication errors.
- Fresh host/container data appears for the expected cluster.
- Tags and site are correct.
- A test workload produces expected telemetry.
- Unenabled features are distinguished from failing features.

A Running Pod only proves one part of the Kubernetes lifecycle. It does not confirm the entire telemetry delivery pipeline.

## 11. Namespace and Permissions Are Part of the Reference

A consistent set of examples:

```text
DatadogAgent:
  namespace = observability

Agent Helm release if using Helm path:
  namespace = observability

Secret:
  namespace = observability
  name = datadog-credentials
  data key = api-key
```

Do not rely on the terminal's default namespace, as the context may point elsewhere. Include the namespace explicitly in manifests and critical commands.

### Operator Watch Scope

The Operator must be configured to manage the target namespace/resources. If `DatadogAgent` exists without new workloads or appropriate status, check the running controller, watch scope, and permissions.

Do not immediately grant broader permissions upon hitting an error. Identify the denied operation and the actor performing it: the kubectl user, Helm, Operator, or Agent ServiceAccount.

### Secret Access Is More Than Just Get Permission

Kubernetes notes that list/watch permissions on Secrets can read Secret data within that scope. Permissions to create workloads in a namespace must also be governed according to the organization's security boundaries. [Information security for Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#information-security-for-secrets).

Do not treat a Secret as safe solely because a user cannot run a specific `get` command if they still have permissions sufficient to mount the secret into their workloads.

## 12. Key Rotation: Updating the Secret and Confirming Consumers

Changing a value in a Secret is one step of rotation; it does not automatically prove every process uses the new value.

Kubernetes distinguishes Secrets mounted as files from Secrets injected as environment variables. Updating a Secret does not automatically change environment variables already loaded in a running container; an appropriate consumer update mechanism is needed. [Distribute credentials securely using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

### A Verifiable Process

1. Prepare the new key per the organization's access rules.
2. Update the exact Secret through the system that owns it.
3. Determine how the Agent consumes credentials in the actual deployment.
4. Confirm how the Operator/chart and workloads handle the change for that version.
5. If a rollout is needed, perform it through the proper owner's management mechanism.
6. Verify fresh data submits successfully.
7. Revoke the old key only after confirming all required consumers have switched over.

Do not assume the Operator always restarts all Agents automatically when a Secret changes. Nor assume every Agent needs the same action. Verify actual behavior and outcomes.

If the Secret is synced by an external controller, manual edits to the object may be overwritten. Update at the canonical source.

### Reference Unchanged While Data Changed

When the Secret remains named `datadog-credentials` and the key stays `api-key`, the manifest may show no diff. Thus, an empty diff in values does not prove credentials were not rotated.

Conversely, renaming the Secret in values does not prove the new Secret has been created or contains a valid key.

## 13. Managing Multi-Environment Configurations

Non-sensitive values should be separated by environment while keeping the schema matched to the tool.

Example:

```text
Staging:
  clusterName = learning-staging
  site = staging organization site
  Secret reference = datadog-credentials-staging

Production:
  clusterName = learning-production
  site = production organization site
  Secret reference = datadog-credentials-production
```

Different namespaces or clusters may use the same Secret name; fully qualify them when managing.

### Layered Helm Values

You can maintain base values and per-environment values according to deployment policy:

```bash
helm template datadog-agent datadog/datadog --namespace observability --version "<AGENT_CHART_VERSION>" -f values-base.yaml -f values-staging.yaml
```

Understand Helm's merge rules and inspect rendered output. Do not assume lists such as environment variables always append as intended, or that a small file automatically preserves values previously passed via CLI.

Avoid relying on undocumented `--set` overrides. The release's configuration source should be sufficient for others to reproduce and review.

### Per-Environment Operator Manifests

In the Operator path, environments can be organized using whichever manifest-management tool the team chooses. Regardless of tooling, the output must be a valid `DatadogAgent` with explicit site, cluster, secret references, and feature settings.

Do not mix templates containing unsubstituted placeholders with ready-to-apply resources. Inspect the final artifact before sending it to the API server.

## 14. Upgrades and Rollbacks Involve Multiple Objects

With the Operator, a single change may involve:

- Operator chart/controller.
- CRDs and schema.
- DatadogAgent spec.
- Agent/Cluster Agent images.
- Secrets or secret-sync sources.

With the Agent chart, changes may involve chart version, values, images, and Secret references.

Helm upgrade supports updating a release with chosen chart and values. Options that reuse values must be used intentionally. [Helm upgrade](https://helm.sh/docs/helm/helm_upgrade/).

### Do Not Treat Release Rollback as Restoring Everything

Rolling back a Helm release does not automatically restore externally managed Secret values. Revoking an old key is also not reversed merely by rolling back workloads.

Similarly, downgrading a controller must be evaluated alongside CRDs/schemas and existing resources, not just by changing an image tag.

A pre-change record should include:

| Item | Contents |
|---|---|
| Owner | Controller/release managing the Agent |
| Version | Chart, Operator, Agent, and API schema |
| Configuration | Reviewed manifests/values |
| Credentials | Secret source names and references, no values |
| Scope | Cluster, namespace, node groups |
| Verification | Signals and health criteria |
| Rollback | Artifacts/configs and recovery limits |

Keep observable changes small when appropriate. Do not change site, credentials, chart major version, and all feature settings at once and then try to diagnose an export failure.

## 15. Avoiding Two Owners Managing the Same Agent

It is possible to use Helm to install the Operator and the Operator to manage the Agent. That does not mean running two Agent sets.

Risk arises when:

```text
Helm release A deploys Agents directly onto nodes
                     +
DatadogAgent resource B instructs the Operator to deploy additional Agents
                     +
Both sets unintentionally collect the same workloads
```

Consequences include duplicate collection, port/resource contention, and difficulty determining the effective configuration.

Before installing another set, inventory existing releases, `DatadogAgent` resources, and DaemonSets/Deployments. Check owner references or management labels.

If migrating management methods, write a dedicated plan: canary scope, feature mapping, credentials, transition window, and retirement criteria for the old path. Do not delete workloads arbitrarily without confirming their owner.

## 16. Diagnosing Common Failures

| Symptom | What to Check |
|---|---|
| Kind `DatadogAgent` not recognized | Is CRD installed, is `apiVersion` supported |
| Resource exists but no Agents | Operator health, watch scope, permissions, and status |
| Field has no effect | Exact schema/chart version, overridden elsewhere? |
| Secret not found | Namespace and `secretName` |
| Key missing in Secret | `api-key`, `app-key`, or declared `keyName` |
| Agent auth failure | Credential value, site, key status |
| ImagePullBackOff | Image reference, registry, network, and `imagePullSecrets` |
| Pod Running but no data | Agent checks, egress, endpoint/site, and credentials |
| Changed Secret but error persists | Has consumer picked up the new value? |
| Config reverts automatically | Controller/GitOps/external secret manager owns the object |
| Logs not appearing yet | Are log feature and log sources configured? |
| Two Agent sets running | Overlapping Operator resources and Helm releases |

Do not disable TLS verification or grant `cluster-admin` as a default fix. Troubleshooting should target the specific component error.

When sharing details, you may send resource status, versions, redacted events, and references. You do not need to share the Secret value to explain "wrong namespace" or "wrong keyName."

## 17. Case Study: Helm Upgrade Succeeds but Agent Fails to Start

A team uses the Agent chart directly. Values declare:

```yaml
datadog:
  apiKeyExistingSecret: datadog-credentials
```

The release is in namespace `observability`, yet a Secret with the same name was created in `default`. Helm accepts the values and generates manifests, but the Agent workload cannot retrieve the required Secret.

### Investigation

The team checks:

1. Namespace of the release.
2. Pod events.
3. Namespace of the Secret.
4. Key inside the Secret.
5. Secret reference path in rendered manifests.

No decoding or sharing of the key with support is needed to identify a namespace mismatch.

### Fix at the Source

Provision the Secret in the right namespace via the environment's secret management mechanism, then verify workloads start and submit data.

Patching the Secret name in one running Pod may not persist and fails to fix the configuration source.

### Completion Evidence

- Secret reference matches namespace/name/key.
- Workloads healthy.
- Agent no longer reports credential errors.
- Fresh data arrives at the right site and cluster.
- Manifests/values and secret source are managed consistently.

## 18. Hands-On Exercise

Choose one deployment path in your learning environment: Operator or Agent chart.

Prepare the deliverables:

1. Table of versions and namespace.
2. Secret schema showing object/key names, with no real values in documentation.
3. Schema-valid `DatadogAgent` manifest or Agent chart values.
4. Matching render output or server-side validation result.
5. Status of controller/release and Agent workloads.
6. Proof of fresh telemetry arriving at the right cluster.
7. Plan to change one feature setting.
8. Credential rotation plan including consumer verification.
9. List of information allowed to be shared during troubleshooting.

Then explain:

- Why are `apiSecret.keyName` and `apiKeyExistingSecret` not the same kind of value?
- Why cannot a values file be applied directly like a resource?
- Why can using Helm to install the Operator still be a single-Agent-owner model?
- Why does an updated Secret not prove the Agent is already using the new key?
- Why does rolling back a release not automatically restore external credentials?

A strong result is a configuration with clear ownership, accurate credential references, reproducibility, and end-to-end verification from Kubernetes resources to data in Datadog.
