# Identifying the Cluster Decision Resource and Plugin Generators

Some Application sets depend on decisions or data supplied by another system. For example, a multi-cluster manager has decided which clusters should run a workload; or a CI system holds artifact metadata that built-in generators do not return directly.

ApplicationSet provides two integration points worth recognizing: the **Cluster Decision Resource generator** reads decisions from a Kubernetes resource, while the **Plugin generator** calls an HTTP service to retrieve custom parameter sets. Both feed data into the ApplicationSet template; they do not replace AppProject, cluster credentials, or Argo CD workload rendering.

This lesson belongs to the **Generators** chapter of the **DEVOPS_ARGO_CD** module, helping you choose the right mechanism, read key configurations, understand input/output contracts, and evaluate operational consequences when application sets are driven by dynamic external sources.

## 1. Comparing the two integration mechanisms

| Question | Cluster Decision Resource | Plugin generator |
|---|---|---|
| Where does it read data from? | Kubernetes resource described via a ConfigMap | HTTP service described via a ConfigMap |
| Typical data | List of cluster selection decisions | List of parameter objects produced by the service |
| What executes the selection logic? | Controller managing the decision resource | Code inside the plugin service |
| Needs a custom HTTP service? | No for reading decisions itself | Yes, an endpoint implementing the plugin contract |
| Registers clusters automatically? | No | Not automatically, unless a separate system is designed for it |
| Where does output go? | Template to generate Applications | Template to generate Applications |

What they share is that ApplicationSet consumes output from another authoritative source. You must know which source decides values, who may edit that source, and when data updates.

### Position in the deployment flow

```mermaid
flowchart TD
    C[Placement controller] --> R[Kubernetes resource with decision status]
    R --> D[Cluster Decision Resource generator]
    X[Catalog, CI, or business source] --> P[HTTP Plugin service]
    P --> G[Plugin generator]
    D --> T[ApplicationSet template]
    G --> T
    T --> A[Application]
    A --> W[Argo CD renders and reconciles workloads]
```

The two branches illustrate integration options; not every application needs to use both simultaneously.

### When built-in generators are sufficient

If the application set comes directly from Git files or cluster registry labels, Git/Cluster generators are usually easier to understand and require fewer operational components. Only add a decision resource or custom service when it solves a concrete gap.

## 2. Cluster Decision Resource reads cluster selection decisions

This generator reads a minimal structure from a resource rather than needing its entire business schema. A ConfigMap points to which API/resource to read and which status field holds the decisions.

Example output from a placement system:

```yaml
status:
  decisions:
    - clusterName: lab-east
      reason: selected-by-placement
    - clusterName: lab-west
      reason: selected-by-placement
```

The generator extracts cluster names from the configured field, matches them against clusters registered in Argo CD, and builds the corresponding parameters.

### Placement logic lives in the decision source

If placement picks two clusters by capacity or availability, that belongs to the placement controller. ApplicationSet does not read this example and execute health-scoring or cluster-ranking algorithms on its behalf.

Open Cluster Management is an example integration: Placement produces a PlacementDecision listing selected clusters in `status`. [OCM Placement](https://open-cluster-management.io/docs/concepts/content-placement/placement/).

### Having a decision does not mean deployment preconditions are met

Cluster names must match Argo CD's registry. Credentials, connectivity, project destinations, and target Kubernetes permissions must still be valid.

A decision selecting `lab-east` does not install an Argo CD agent, create credential Secrets, or grant workload permissions. Cluster registry and permissions belong to a separate management layer. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

## 3. Identifying the Cluster Decision Resource ConfigMap

Example using `PlacementDecision` already installed and managed in an integrated environment:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: placement-decision-contract
  namespace: argocd
data:
  apiVersion: cluster.open-cluster-management.io/v1beta1
  kind: placementdecisions
  statusListKey: decisions
  matchKey: clusterName
```

Reading each key:

| Key | Meaning in the example |
|---|---|
| `apiVersion` | Group/version of the decision resource |
| `kind` | API resource name to query, here `placementdecisions` |
| `statusListKey` | List inside status, here `status.decisions` |
| `matchKey` | Key in each decision holding the cluster name to match |

### The kind field in ConfigMap must be the API resource name

The resource has Kubernetes kind `PlacementDecision`, yet the `kind` value in this mechanism's ConfigMap uses the plural API resource name `placementdecisions`.

Do not change it to the capitalized display kind just because the object's metadata uses `kind: PlacementDecision`. The implementation passes this value in `GroupVersionResource` when calling the dynamic client. [Cluster Decision Resource implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/duck_type.go).

### ConfigMap does not install CRDs or placement controllers

Creating the ConfigMap on the cluster does not make the `PlacementDecision` API appear. The CRD, controller, and decision source must already exist.

In this lesson's model, the ApplicationSet, ConfigMap, and decision resources are integrated in the `argocd` control plane namespace. Verify namespace scopes supported by your installation; do not assume the generator scans across other namespaces automatically.

### Resource read permissions are a separate precondition

The ApplicationSet controller's ServiceAccount needs permission to read the ConfigMap and decision resource. Grant permissions scoped to the required API group, resource, and namespace; do not grant admin permissions across all CRDs to fix a read error.

Verify schema and source status before treating an empty list as a valid decision.

## 4. ApplicationSet referencing decisions

The following example assumes a `PlacementDecision` in `argocd` labeled for placement `workload-lab`, with all selected clusters already registered:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: decision-config-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusterDecisionResource:
        configMapRef: placement-decision-contract
        labelSelector:
          matchLabels:
            cluster.open-cluster-management.io/placement: workload-lab
        requeueAfterSeconds: 180
  template:
    metadata:
      name: 'decision-{{.name | normalize}}'
      labels:
        lesson: decision-generator
    spec:
      project: decision-generator-lab
      source:
        repoURL: https://git.example.com/training/generator-integration-labs.git
        targetRevision: main
        path: workloads/decision-config
      destination:
        server: '{{.server}}'
        namespace: decision-lab
```

Replace URL and project for your lab environment. Workload namespace `decision-lab` must be provisioned on each target cluster. The example does not enable automated sync.

### Selecting resources by name or labelSelector

You can select a specific resource by `name` when its identity is fixed. When decision resources are partitioned across multiple objects, `labelSelector` may fit better.

Pick one mechanism rather than filling in both `name` and `labelSelector` expecting the controller to AND them. Primary fields are documented in [Cluster Decision Resource Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster-Decision-Resource/).

### Distinguish clusterName from server URL

For a decision containing `clusterName: lab-east`, the matched result can include:

```yaml
name: lab-east
server: https://api.lab-east.example.com
clusterName: lab-east
reason: selected-by-placement
```

In the template, `.server` goes into `destination.server`. Do not put `.clusterName` into `server` if `clusterName` is only a logical name like `lab-east`.

The decision resource contract in the example uses only `clusterName`/`reason` and does not overwrite `name`/`server`. If the source supplies other fields, check for name collisions and final parameter sets rather than assuming every status key is harmless metadata.

### Do not treat name normalization as a uniqueness check

`normalize` can collapse multiple input names into one name after character replacement or truncation. Verify the final Application name set, especially when a selector reads decisions from multiple objects.

Valid names also do not stop two Applications from targeting the same workload identity.

## 5. How to inspect an existing decision integration

When encountering a `clusterDecisionResource` configuration, trace the evidence chain:

```text
ApplicationSet → contract ConfigMap
→ API group/version/resource
→ selected resource in the right namespace
→ status.<statusListKey>
→ <matchKey> value
→ Argo CD cluster registry
→ parameter set and final Application
```

### Registry name mismatch differs from cluster connectivity errors

If a decision says `lab-east` while the registry uses `east-lab`, fix mapping/naming at the authoritative source. Do not assume similar strings refer to the same cluster.

If names match yet the target API server is unreachable, the failure lies in connectivity, credentials, or downstream permissions. Do not alter placement just to hide an uninvestigated certificate error.

### Missing resource, missing status, and empty decisions differ

These three states must be recorded separately. Controller unable to read the API, selector matching zero objects, and a valid source returning zero clusters can yield different behaviors/conditions per version.

They do not automatically mean the business source decided to remove all applications. Record actual responses/errors/conditions before evaluating the resulting set and lifecycle.

### Changing placement does not move application data

If decisions shift from `east` to `west`, ApplicationSet can generate a different Application set. That alone does not copy PVCs, migrate databases, update DNS, or ensure both sides do not run concurrently.

For stateful workloads or external consumers, pair placement changes with a dedicated migration procedure.

## 6. Plugin generator is an HTTP contract for fetching parameters

The Plugin generator lets the ApplicationSet controller send requests to an organization-managed service. The service reads input, executes required logic, and returns a list of parameter objects.

Those objects enter the template to generate Applications. A plugin can run as a separate Deployment or a component deployed under a supported model; its code and service must have an owner.

### Request/response flow

```text
ApplicationSet controller
→ reads endpoint/token configuration
→ POSTs to plugin endpoint
→ service validates caller and input
→ returns output.parameters
→ controller renders one Application per parameter set
```

The plugin contract is documented at [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

### Do not confuse with Config Management Plugin

| Component | Role |
|---|---|
| ApplicationSet Plugin generator | Produces parameter sets to generate Applications |
| Argo CD Config Management Plugin | Participates in rendering workload manifests from Application source |

A Plugin generator does not become a repo-server CMP sidecar. An installed CMP also does not automatically expose a generator endpoint. [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Check the right configuration location and expected output before investigating "plugin not running" errors.

### Custom code is also operational responsibility

The service must be versioned, deployed, monitored, and recoverable. Do not choose a plugin just to replace reading a Git file or filtering clusters that built-in generators already handle.

State clearly which data cannot be obtained via built-in mechanisms, then define the minimal contract to supply that data.

## 7. Configuring Plugin access with ConfigMap and Secret reference

Example ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-generator-plugin
  namespace: argocd
data:
  baseUrl: https://catalog-generator.platform.svc.cluster.local
  token: $catalog-plugin-auth:token
  requestTimeout: "20"
```

This configuration is illustrative; the service/endpoint must be genuinely provisioned and TLS must match your installation's trust model.

| Key | Meaning |
|---|---|
| `baseUrl` | Base URL of the plugin service |
| `token` | Credential reference authenticating HTTP requests |
| `requestTimeout` | Request timeout in seconds |

### The token belongs to the plugin call path

Secret `catalog-plugin-auth` with key `token` is provisioned via your environment's secret management mechanism in the appropriate namespace with Argo CD labels per integration requirements. Never put real token values in ConfigMaps or Git.

This is not automatically an Argo CD login token, cluster token, or end-user permission. The service uses it to verify the caller is authorized to invoke that HTTP contract.

Plugin generator code reads ConfigMaps/Secrets from the controller's configured namespace; verify this when running an installation in a non-default namespace. [Plugin generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/plugin.go).

### Authentication does not replace input validation

A request arriving from the controller with a valid credential does not prove every profile/revision in `input` is permitted. Both the ApplicationSet/parameter source and plugin code must constrain inputs per the chosen governance model.

Do not treat `applicationSetName` as proof of end-user identity; it is request metadata from the generator mechanism.

### Do not make endpoint edits casual self-service

Ownership of the ConfigMap, Secret reference, Service, and plugin code forms part of the integration boundary. Changing `baseUrl` can change the decision source for an entire set of apps and where credentials get sent per configuration.

Govern changes to these components commensurate with the service's privilege level.

## 8. Minimal Plugin request and response

The contract endpoint is a POST to:

```text
/api/v1/getparams.execute
```

Illustrative request:

```json
{
  "applicationSetName": "plugin-config-lab",
  "input": {
    "parameters": {
      "profile": "training",
      "catalogVersion": "lab-v1"
    }
  }
}
```

The service verifies the `Authorization: Bearer` token against the agreed credential, validates profile/version, and returns:

```json
{
  "output": {
    "parameters": [
      {
        "id": "catalog-dev",
        "environment": "dev",
        "sourcePath": "workloads/plugin-config/dev",
        "workloadRevision": "main",
        "namespace": "plugin-lab-dev"
      },
      {
        "id": "catalog-stage",
        "environment": "stage",
        "sourcePath": "workloads/plugin-config/stage",
        "workloadRevision": "main",
        "namespace": "plugin-lab-stage"
      }
    ]
  }
}
```

This is parameter data for the example, not an array of Application manifests. The service must return the exact `output.parameters` structure containing a list of objects per contract.

### Each output item is one dataset to render

Two objects with different `id` values create two Applications if template and remaining preconditions pass. A completely static app name will not work when the plugin returns multiple sets.

`sourcePath`/`namespace`/`revision` keys in the example are permitted for profile `training`. Do not accept arbitrary strings merely because JSON parses cleanly.

### Input and values have separate parameter namespaces

Plugin input can be reused in the template via `generator.input.parameters`. Extra values in `plugin.values` land under `values`.

Avoid reusing those reserved names as arbitrary fields in output. Define business keys with an owner and contract version so they do not collide with generator metadata.

### Valid JSON does not prove deployable data

Check required fields, types, allowed values, unique names, counts, and stability across calls. When using Helm/Kustomize, still render workloads and inspect actual resource identities/namespaces.

Do not use generator output to pass application secrets/credentials; parameter data can surface in templates, logs, or investigation artifacts.

## 9. ApplicationSet using Plugin with fixed project and repo

Example consuming the response above:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: plugin-config-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - plugin:
        configMapRef:
          name: catalog-generator-plugin
        input:
          parameters:
            profile: training
            catalogVersion: lab-v1
        values:
          contract: training-v1
        requeueAfterSeconds: 120
  template:
    metadata:
      name: 'plugin-{{.id}}'
      labels:
        lesson: plugin-generator
        environment: '{{.environment}}'
      annotations:
        example.com/contract: '{{.values.contract}}'
        example.com/profile: '{{.generator.input.parameters.profile}}'
    spec:
      project: plugin-generator-lab
      source:
        repoURL: https://git.example.com/training/generator-integration-labs.git
        targetRevision: '{{.workloadRevision}}'
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Replace the URL and prepare source read access and project/namespaces accordingly. Automated sync is disabled in the example to separate Application generation from workload sync.

### High-impact fields are kept fixed

`project`, `repoURL`, and `server` are not taken arbitrarily from plugin output in this lesson's design. The service returns only variables defined by the training contract.

If `project` or `cluster` varies in another design, govern both the data source and code capable of returning those values at the corresponding privilege level.

### Requeue differs from timeout and from sync

`requeueAfterSeconds: 120` is the generator's re-evaluation interval. `requestTimeout: "20"` limits one HTTP request's duration. Neither defines a completion deadline for workload deployment.

Exact defaults and behavior must be verified against your version; declaring values explicitly clarifies intent for operators.

### Combining Matrix/Merge multiplies requests or data scope

Plugin can be used inside combining structures. For example, Matrix taking each PR and calling a plugin to enrich artifacts can cause one generation cycle to call the service many times.

Before combining, estimate request counts, rate limits, caching, and final Application counts. Do not use a short interval to compensate for an undersized service.

## 10. Data stability and GitOps with external sources

Git can still hold the template, input/profile, project, and plugin code version. However, external decision state can change without any commit to the ApplicationSet.

Record sufficient extra evidence to explain output at a given point in time:

```text
Git revision of ApplicationSet/template:
Plugin or placement code version and configuration:
Profile/input for the generation run:
Decision source snapshot/version if available:
Parameter sets and final Applications:
Actual workload revision/artifact:
Data fetch timestamp and operation outcome:
```

### Identical input must have clear repeatability semantics

If a plugin returns the "latest" artifact, output can change between calls even with identical `profile`. The design should state explicitly whether tracking `latest` is intentional or whether an approved version/digest is required.

When reproducibility is needed, use sufficiently specific source IDs/versions and store provenance. A Git SHA of the template alone does not capture all external data consumed by that template.

### Generators should be idempotent, repeatable read paths

Do not place external resource creation or data migrations inside every `getparams` call without dedicated coordination/idempotency. Polling, retries, or multiple apps can invoke the same logic repeatedly.

The plugin contract should ensure repeated calls produce no unintended side effects. If provisioning is needed, design it as a stateful workflow with an explicit owner instead of hiding it inside parameter generation.

### Workload health differs from decision source health

A Healthy Application does not prove the plugin service is returning fresh data. An HTTP 200 service also does not prove workloads deployed successfully.

Monitor the decision source, Application generation, and app reconciliation separately.

## 11. Empty data, errors, and membership changes

An empty list output carries strong meaning: zero parameter sets exist in that source at an accepted point in time. It differs from request timeout, 403, malformed JSON, or resource read failures.

### Do not convert upstream errors into a successful empty list

For example, a plugin failing to call an upstream catalog must not default to returning HTTP 200 with empty `output.parameters` to mask the error. That can make the expected app set look empty, depending on generator structure and policy.

The service must clearly distinguish "valid catalog with zero registrations" from "catalog unknown due to error." Inspect actual controller conditions/errors; do not assume every error automatically keeps or deletes apps identically across all versions.

### Adding/removing decisions can add/remove Applications

App names based on cluster or output `id` help track identity. If an `id` disappears, is renamed, or a cluster leaves placement, the desired Application set can change.

ApplicationSet create/update/delete policies and `ownerReferences`/finalizer relationships determine subsequent effects. Manual sync or `prune: false` does not automatically protect all resources when Applications/ApplicationSets are deleted. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Run failure tests before production

Test timeouts, invalid tokens, malformed output schemas, duplicate output names, and empty responses in an isolated environment. Record outcomes at each layer, active policies, and recovery procedures.

Never edit live placement or empty a production catalog just to learn deletion behavior.

## 12. Recognition lab: checking the contract before syncing

This lab does not ask you to build an entire placement platform or production plugin service from scratch. Lab administrators provide the corresponding real dependencies; learners verify the wiring and generated Applications.

### 12.1. Cluster Decision Resource branch

Preconditions:

```text
Placement CRD/controller installed at compatible version.
PlacementDecision in argocd has label workload-lab and valid status.
Cluster names in status match Argo CD registry.
Contract ConfigMap and controller read permissions are in place.
Project decision-generator-lab permits only provisioned lab repo/resources/targets.
Namespace decision-lab provisioned on each target.
```

Read real sources with appropriate permissions:

```bash
kubectl get configmap placement-decision-contract -n argocd -o yaml
kubectl get placementdecisions.cluster.open-cluster-management.io -n argocd -l cluster.open-cluster-management.io/placement=workload-lab -o yaml
```

Cross-check `clusterName` with the registry, recording real names/servers. Do not apply YAML containing a sample `status` pretending the placement controller computed a decision; `status` is normally managed by the controller and the status subresource mechanism.

After placing the section 4 ApplicationSet into the lab source, inspect ApplicationSet conditions and generated Applications. Each valid selected cluster is expected to produce a corresponding `decision-...` name, `destination.server` matching registry, and namespace `decision-lab`.

When needing a workload to observe, path `workloads/decision-config` should contain only a lab-specific ConfigMap. Do not share identity with another managed Application.

### 12.2. Plugin generator branch

Preconditions:

```text
Lab service implements endpoint per section 8 contract.
Token supplied via Secret, absent from request/response files.
Section 7 ConfigMap and HTTP/TLS connectivity verified.
Profile training/lab-v1 returns the two sample objects accurately.
Project plugin-generator-lab permits only lab repo, ConfigMap, and namespaces.
Namespaces plugin-lab-dev and plugin-lab-stage provisioned.
```

The lab mock service should have contract tests proving valid requests return the expected structure, bad tokens are rejected, and unsupported inputs return clear errors. Never put real tokens into curl examples or shell history as evidence.

With supported version, connectivity, and permissions, you can preview:

```bash
argocd appset generate plugin-config-lab.yaml -o yaml
```

Preview uses your installation's mechanism; do not assume it is an offline render or skips calling external sources. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Verify the two names `plugin-catalog-dev`/`plugin-catalog-stage`, fixed project, `sourcePath`/`revision`, and namespaces matching output. `profile`/`contract` annotations must reflect declared inputs/values.

### 12.3. Inspecting workloads when dependencies are present

Each app's workload source has its own ConfigMap in its provisioned namespace. Example dev at `workloads/plugin-config/dev`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: plugin-settings
  namespace: plugin-lab-dev
data:
  environment: dev
  release: lab-v1
```

Stage uses namespace `plugin-lab-stage` and `environment: stage`. The lab project needs only `ConfigMap`, the right repository, and approved destinations; do not use wildcards to skip setup steps.

Once ApplicationSet creates apps, an authorized operator inspects source/diff and intentionally syncs:

```bash
argocd app get plugin-catalog-dev --refresh
argocd app sync plugin-catalog-dev
argocd app wait plugin-catalog-dev --sync --health --timeout 180
```

Read the ConfigMap in `plugin-lab-dev` to connect plugin output → Application → live resource. Stage and decision branches follow the same principle with their exact identities, clusters, and contexts.

This is an integration recognition exercise: if dependencies are absent, record which parts were not executed; do not substitute List output and claim Plugin or Decision worked.

## 13. Troubleshooting by integration layer

| Observation | What to check |
|---|---|
| Decision generator cannot read API | `apiVersion`/plural resource, CRD, namespace, and read permissions |
| Cannot select decision resource | `name` or `labelSelector`, actual labels, and namespace scope |
| Decision exists yet no app for that cluster | `matchKey`, actual cluster name, and Argo CD registry |
| `destination.server` receives a short name | Confused `clusterName` with server URL? |
| App fields changed unintentionally | Extra keys from decision/output colliding with template/metadata? |
| Plugin cannot load config | ConfigMap name/namespace and `baseUrl`/`token` keys |
| Plugin returns 403 | Credential/ref, server-side token, auth contract, and rotation |
| Plugin times out | `requestTimeout`, network, TLS, service load, and upstream |
| JSON parses yet render misses keys | Output schema, data types, and template lookups |
| App count spikes unexpectedly | Output list, selectors, decision resource count, and combined generators |
| App Healthy yet catalog is broken | Observe generator/source separately from workload health |
| Target shifts or app vanishes | Membership, naming formula, and lifecycle policy |

### Do not edit every layer at once

Pick one decision resource or one plugin request. Record input, accepted output, parameter set, and final Application before moving to workloads.

A source repo error does not prove the plugin returned bad data. A valid plugin token does not prove AppProject allows the destination. Separate evidence by exact question to fix the root cause.

### Protect investigation data

Do not print tokens, Secrets, or full internal payloads into shared logs. Use request IDs, versions/snapshots, and necessary fields to correlate events.

Restrict log/config access on a need-to-know basis; debug artifacts are also data with an owner and lifecycle.

## 14. Selection criteria and expected outcomes

Choose Cluster Decision Resource when your system already has a cluster-selection decision resource and you want Argo CD to consume those decisions. Choose Plugin when you need a custom parameter contract not met by built-in generators and your organization is ready to own the HTTP service and its data source.

Before adopting, establish an owner for decision sources/code, an input/output contract, ConfigMap/Secret permissions, destination/source/project validation, error observability, and a plan for membership changes. AppProject still bounds sources and deployment targets; valid generator output does not bypass that policy layer. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

You must be able to recognize which configuration reads Kubernetes status, which makes HTTP calls, which field is a cluster name, and which field is a server URL. You must also explain how external data outside Git affects desired state and why empty lists, source errors, and application deletions must be distinguished before production operation.