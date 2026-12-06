# The Role of Helm and Configuration Packaging Tools at a Conceptual Level

## Why Package Deployment Configurations?

An application running on Kubernetes typically comprises multiple resources: a Deployment or StatefulSet, Service, ConfigMap, Secret references, Ingress/Gateway, ServiceAccount, autoscaling policy, PodDisruptionBudget, and NetworkPolicy. These resources must be created with the right names, namespaces, image versions, and per-environment settings.

If every environment maintains a separate set of raw YAML files, configurations easily drift over time. A readiness probe fix might be applied to staging but forgotten in production. A new Service might be added in dev but omitted from production manifests. When rollbacks are needed or multiple applications must follow the same standard, manually copying YAML increases risk.

Configuration packaging tools help teams describe resources in a reusable, releasable, and version-controlled manner. **Helm** is a package and release management tool for Kubernetes. Helm packages manifests into a **Chart**, takes configuration inputs via **values**, renders templates into Kubernetes resources, and tracks installations/upgrades as **releases**.

Helm supports the deployment workflow, yet does not replace the Kubernetes scheduler or runtime controllers. Once manifests are submitted to the Kubernetes API, the Deployment controller, StatefulSet controller, Job controller, scheduler, and other components maintain workloads in their desired state.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand the role of Helm and configuration packaging tools, how Charts are structured, how per-environment values are managed, how releases are issued, and how Helm integrates into CI/CD or GitOps while preserving workload consistency.

## Where Does Helm Fit in the Deployment Lifecycle?

The workflow can be divided into two phases:

1. **Packaging and deployment phase:** Helm takes a Chart and values, renders templates, and creates or updates Kubernetes objects via the API.
2. **Runtime orchestration phase:** Kubernetes controllers and the scheduler watch objects, create Pods, place Pods onto nodes, check readiness, and recover whenever actual state diverges from desired state.

~~~mermaid
flowchart LR
    Source[Chart source and values] --> Package[Helm package]
    Package --> Render[Render templates]
    Render --> API[Kubernetes API]
    API --> Controllers[Deployment / StatefulSet / Job controllers]
    Controllers --> Scheduler[Scheduler]
    Scheduler --> Pods[Pods on nodes]
    Pods --> Runtime[Application runtime]
    Runtime --> Health[Probes and observed state]
    Health --> Controllers
~~~

Helm focuses on describing and releasing configurations. Kubernetes is responsible for maintaining workloads once resources have been created. If a Pod crashes after Helm installs a release successfully, recreating a replacement Pod is the responsibility of the workload controller and kubelet—not Helm running a continuous loop to recreate individual Pods.

This distinction helps select the right tool for each problem:
- Use Helm to package manifests, standardize configuration, and manage releases.
- Use Kubernetes controllers to manage Pod lifecycles and workload state.
- Use the scheduler to pick suitable nodes.
- Use autoscalers to adjust Pod or node counts by metrics and capacity.
- Use a GitOps controller or pipeline to automate delivering configuration into the cluster.

## What Are Charts, Values, and Releases?

Helm has three core concepts:

- **Chart:** a package describing an application or a related group of Kubernetes resources. A Chart contains metadata, templates, default values, and optional dependency declarations.
- **Values:** configuration data injected into templates. A single Chart can reuse the same templates while accepting different values for dev, staging, and production.
- **Release:** a specific installed instance of a Chart in a cluster. Each release has its own name, namespace, revision, and status.

For example, a Chart named `catalog` can be installed as two releases:
- `catalog-dev` in the `commerce-dev` namespace;
- `catalog-prod` in the `commerce-prod` namespace.

Both releases use the same package yet have different image tags, replica counts, hostnames, resource requests, and policies. Each release is managed as an independent deployment.

### Chart Directory Structure

A typical Chart has the following layout:

~~~text
catalog/
  Chart.yaml
  values.yaml
  values.schema.json
  charts/
  crds/
  templates/
    _helpers.tpl
    deployment.yaml
    service.yaml
    ingress.yaml
    hpa.yaml
    serviceaccount.yaml
    NOTES.txt
~~~

| Component | Role |
| --- | --- |
| `Chart.yaml` | Chart metadata: name, version, type, and application info |
| `values.yaml` | Default configuration used during rendering |
| `values.schema.json` | Rules validating structure and data types of values |
| `templates/` | Templates generating Kubernetes manifests |
| `templates/_helpers.tpl` | Shared helper templates such as fullname and labels |
| `charts/` | Packaged or downloaded dependency Charts |
| `crds/` | CustomResourceDefinitions installed via Helm's special CRD handling |
| `templates/NOTES.txt` | Usage notes displayed after install or upgrade |

Not every Chart needs every directory. Small applications may only need `Chart.yaml`, `values.yaml`, and a few templates. As a Chart grows, separate templates by resource for easier review and testing.

### Chart Metadata and Versioning

Example `Chart.yaml`:

~~~yaml
apiVersion: v2
name: catalog
description: Helm chart for the catalog service
type: application
version: 1.4.0
appVersion: "2.1.0"
~~~

**`version`** is the version of the Chart package. It changes when the Chart structure, templates, or package metadata change. **`appVersion`** describes the application version deployed by the Chart; it is purely metadata and does not automatically determine the image tag unless a template references it.

These two versions serve distinct purposes. For instance, Chart `1.4.1` might only adjust resource requests or readiness templates while still deploying application `2.1.0`. Conversely, Chart `1.5.0` might upgrade the application image to `2.2.0`.

Use explicit versions and avoid ambiguous tags like `latest`. For deployments requiring exact traceability, image digests can be referenced alongside tags.

## How Templates Make Manifests Reusable

Helm templates use Go templating and helper functions to generate YAML. Templates read values, Chart metadata, and release metadata, placing those values into Kubernetes resources.

Example `values.yaml`:

~~~yaml
replicaCount: 2

image:
  repository: registry.example.com/commerce/catalog
  tag: "2.1.0"
  pullPolicy: IfNotPresent

service:
  type: ClusterIP
  port: 8080

resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

A Deployment template can consume these values:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "catalog.fullname" . }}
  labels:
    {{- include "catalog.labels" . | nindent 4 }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      {{- include "catalog.selectorLabels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "catalog.selectorLabels" . | nindent 8 }}
    spec:
      containers:
        - name: catalog
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          ports:
            - name: http
              containerPort: 8080
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
~~~

Helpers like `catalog.fullname` and `catalog.labels` are typically defined in `templates/_helpers.tpl` to standardize naming and labels. The `nindent` function indents rendered YAML blocks; `toYaml` serializes structured values into YAML.

Changing `replicaCount` from `2` to `4` causes Helm to render the Deployment with 4 replicas without duplicating the entire manifest. Updating image tags or resource requests reuses the same template.

### Keeping Templates Clear and Controlled

Overly complex templates become hard to review and obscure the actual generated manifests. Key principles:

- Use helpers for shared names, labels, and selectors.
- Keep selectors stable; do not attach version-changing labels to a Deployment's selector.
- Use descriptive value names.
- Set sensible defaults without masking required configuration.
- Use `required` or schemas to fail fast when critical values are missing.
- Avoid embedding complex business logic inside templates.
- Inspect the rendered YAML output, not just the source templates.

Templates are configuration code that can generate many resource kinds. Indentation bugs, wrong data types, or faulty `if` conditions can yield invalid manifests or silently drop resources from a release.

## Per-Environment Values

A single Chart can accept multiple values files. Example:

~~~text
values.yaml
values-dev.yaml
values-staging.yaml
values-prod.yaml
~~~

`values.yaml` provides shared defaults. Environment-specific files override values that must differ, such as replica count, hostname, resource limits, autoscaling, or storage class.

Example `values-prod.yaml`:

~~~yaml
replicaCount: 4

image:
  tag: "2.1.0"

service:
  type: ClusterIP
  port: 8080

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 2Gi

autoscaling:
  enabled: true
  minReplicas: 4
  maxReplicas: 12
  targetCPUUtilizationPercentage: 65
~~~

When HPA is enabled, the Deployment template should omit a static `replicas` count so Helm or GitOps does not continuously overwrite the replica count managed by HPA. This demonstrates that values do not merely swap numbers; they can toggle entire resource groups or alter how workloads are managed.

In the Deployment template, `replicas` can be made conditional:

~~~yaml
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
~~~

The HPA template renders when autoscaling is enabled:

~~~yaml
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
{{- end }}
~~~

When autoscaling is off, the Deployment takes `replicas` from values. When autoscaling is on, HPA manages the scale subresource and the template does not enforce a fixed `replicas` value.

### Values Precedence

Helm merges configuration from multiple sources. As a rule:
- Default values inside the Chart form the baseline;
- Passed values files override default values;
- When multiple values files are passed, later files override earlier files on overlapping keys;
- Command-line overrides such as `--set` replace values from files.

Example:

~~~bash
helm upgrade --install catalog ./catalog \
  --namespace commerce-prod \
  --create-namespace \
  -f values.yaml \
  -f values-prod.yaml \
  --set image.tag=2.1.1
~~~

In this example, `values-prod.yaml` overrides overlapping keys from `values.yaml`; the `--set image.tag` argument on the command line overrides the `image.tag` value provided earlier.

Avoid placing extensive production configuration in shell flags, as it is hard to review and preserve in history. With GitOps, store environment values files in a controlled repository. Reserve `--set` for short-lived overrides or experiments; long-term changes belong in the authoritative configuration source.

### Validating Values with JSON Schema

A `values.schema.json` file can enforce data types, required fields, enums, patterns, and bounds. Example:

~~~json
{
  "$schema": "https://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["image", "service"],
  "properties": {
    "replicaCount": {
      "type": "integer",
      "minimum": 1
    },
    "image": {
      "type": "object",
      "required": ["repository", "tag"],
      "properties": {
        "repository": {
          "type": "string",
          "minLength": 1
        },
        "tag": {
          "type": "string",
          "minLength": 1
        }
      }
    },
    "service": {
      "type": "object",
      "required": ["port"],
      "properties": {
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        }
      }
    }
  }
}
~~~

Schemas catch misconfigurations before deployment. For example, passing `replicaCount` as a string instead of an integer, omitting `image.repository`, or specifying an out-of-range port fails validation immediately.

For optional fields, balance defaults and `required` rules so the Chart remains ergonomic while preventing unsafe configs. For instance, production may require an explicit image tag and disallow `latest`.

## Organizing Shared Charts vs. Per-Application Charts

Two organizational patterns are common:

- **One Chart per application:** each team owns the Chart for its service, making independent releases and lifecycle changes straightforward.
- **Shared platform Chart:** provides standardized deployment templates—such as Deployment, Service, probes, resources, and labels—shared across multiple applications to reduce divergence.

A shared Chart can serve as a library chart or template chart. It promotes consistency but requires version compatibility governance. When a shared platform template changes, dependent applications may render different manifests even when application source code has not changed.

Avoid creating one massive umbrella Chart for all services if they have independent release lifecycles. Umbrella Charts fit when a group of components must be released together and share explicit dependencies. If services need to scale, roll back, and release independently, separate Charts are usually easier to operate.

### Chart Dependencies

A Chart can declare dependencies in `Chart.yaml` to include subcharts. For example, an application with an API and a worker can package two subcharts, or reference an external database/cache chart.

Dependencies enable package reuse, yet introduce version coupling. You should:
- declare deliberate version constraints;
- update `Chart.lock` alongside source changes;
- fetch dependencies as part of the build process;
- inspect final rendered manifests across the full Chart;
- avoid automatically upgrading dependencies outside planned releases;
- evaluate stateful data implications before bundling databases inside application releases.

A production database typically has a very different data lifecycle than an API. Including a database subchart inside an umbrella release does not automatically make backups, upgrades, or data rollbacks safe.

## Helm Release Lifecycle Management

A release has a name, Chart version, values, and revision. Each successful upgrade creates a new revision; release history tracks deployed configurations and supports rollbacks.

Common commands:

~~~bash
# Validate Chart structure
helm lint ./catalog

# Render manifests without sending them to the cluster
helm template catalog ./catalog \
  --namespace commerce-dev \
  -f values-dev.yaml

# Install a new release
helm install catalog ./catalog \
  --namespace commerce-dev \
  --create-namespace \
  -f values-dev.yaml

# Install or upgrade if release already exists
helm upgrade --install catalog ./catalog \
  --namespace commerce-dev \
  -f values-dev.yaml

# Inspect status and history
helm status catalog -n commerce-dev
helm history catalog -n commerce-dev

# Roll back to a prior revision
helm rollback catalog 2 -n commerce-dev
~~~

**`helm template`** renders manifests strictly on the client side; it does not prove the API server will accept every resource or that the scheduler can place Pods. Validate further against target cluster schemas or validation tools.

**`helm upgrade --install`** is convenient in pipelines because a single command installs or upgrades a release. Pipelines must still control namespace, values, Chart version, and Kubernetes permissions.

### Rollback Does Not Undo Every Effect

`helm rollback` returns a release to a prior revision by re-applying that revision's configuration. It does not automatically reverse:
- data changes inside a database;
- messages already published to a queue;
- requests already processed;
- external side effects;
- manual changes outside the release;
- modified data inside PVCs.

Therefore, database migrations must be designed for backward compatibility with separate recovery plans. The expand-and-contract pattern lets old and new application versions coexist during transitions. Never assume rolling back an image equals rolling back a schema.

### Release Metadata and State Storage

Helm stores release metadata to track revisions and history. With Helm 3, the default storage driver typically uses Kubernetes Secrets in the release namespace; alternative backends such as ConfigMaps or SQL can be configured depending on version and setup.

Consequently, anyone with permission to read Secrets in that namespace can inspect release metadata, and rendered values may be stored inside release records. Never place passwords, tokens, or private keys directly in values or Chart packages. Use secret management or external secret integrations, restrict RBAC, and enable encryption at rest for sensitive cluster data.

## CRDs, Hooks, and Important Caveats

### CustomResourceDefinitions Are Not Ordinary Resources

A Chart can include CRDs under `crds/`. Helm handles CRDs specially:
- CRDs are installed before templated resources on initial install;
- files inside `crds/` are not processed as templates;
- Helm does not automatically upgrade or delete CRDs the way it manages regular resources;
- changing CRDs requires a dedicated upgrade procedure and compatibility checks with existing custom resources.

Because CRDs have cluster-wide impact and may be shared across multiple namespaces, platform teams typically manage CRDs and operators separately. Individual application teams should not upgrade cluster-wide CRDs simply by upgrading an application Chart.

### Helm Hooks

Hooks allow certain resources to run at specific points in the release lifecycle, such as `pre-install`, `post-install`, `pre-upgrade`, or `post-upgrade`. A common use case is a migration or pre-upgrade check Job.

Hooks must be used carefully:
- hook Jobs need appropriate timeouts and backoff limits;
- define deletion policies or TTLs to prevent leftover objects from accumulating;
- verify behavior when a hook fails;
- ensure operations are safe to retry;
- do not use hooks to obscure complex dependencies or ordering;
- understand that hook resources follow different lifecycle management than regular release resources.

When a migration is a critical release step, an explicit pipeline stage or standalone managed Job is often easier to observe and control than an implicit hook buried inside a Chart.

## How Do Helm, Kustomize, and Plain YAML Differ?

These tools can coexist in a workflow while solving different needs.

| Tool | Primary Model | Strengths | Considerations |
| --- | --- | --- | --- |
| Plain YAML | Direct declaration of Kubernetes objects | Simple, transparent, no template engine required | Hard to reuse and maintain across environments if copied |
| Kustomize | Bases and overlays, patches transforming manifests | Keeps YAML close to Kubernetes API without complex templates | Package/release lifecycle and dependency management are not primary focus |
| Helm | Charts, templates, values, and release revisions | Packaging, reuse, dependencies, and release management | Complex templates can be hard to debug; values require governance |
| GitOps controller | Watches config sources and reconciles into cluster | Automated sync, drift detection, and Git-based auditing | Requires clear field ownership and avoiding concurrent writes |

### When to Choose Helm?

Helm fits when:
- applications need to be packaged as versioned artifacts;
- many configuration options must be exposed via values;
- dependencies between Charts need management;
- release history and config rollbacks are needed;
- Charts will be distributed via repositories or OCI registries;
- a standardized installation interface is provided across teams.

### When to Choose Kustomize?

Kustomize fits when:
- manifests should stay close to native Kubernetes YAML;
- only base and per-environment overlays are needed;
- variants are few and package release lifecycles are unnecessary;
- specific resource patches are preferred without introducing template logic.

Kustomize can be combined with Helm on the same platform, provided the rendering pipeline is explicitly structured. Avoid having multiple tools manage the same resource or applying patches in unpredictable orders.

### Not Every Tool Is an Orchestrator

Helm, Kustomize, and GitOps controllers do not replace the Kubernetes scheduler or workload controllers. Helm creates and updates objects; Kustomize transforms manifests; GitOps controllers synchronize configuration. Kubernetes itself handles scheduling, networking, storage integration, and maintaining workload state.

## Integrating Helm into CI/CD

A typical CI/CD workflow may include:

~~~mermaid
flowchart TD
    Commit[Commit application and chart changes] --> Test[Unit and integration tests]
    Test --> Lint[helm lint and schema checks]
    Lint --> Render[Render values for target environments]
    Render --> Validate[Validate Kubernetes manifests and policies]
    Validate --> Scan[Scan image and package]
    Scan --> Package[Package and publish chart]
    Package --> Deploy[Deploy or update release]
    Deploy --> Verify[Verify rollout and service health]
    Verify -->|Healthy| Record[Record release metadata]
    Verify -->|Unhealthy| Recover[Rollback or stop rollout]
~~~

Common steps:

1. Test the application and Chart.
2. Run `helm lint` to check Chart structure and basic template errors.
3. Render the Chart against values for each environment.
4. Validate manifests against Kubernetes API schemas and internal policies.
5. Check images, dependencies, licenses, and artifacts.
6. Package the Chart into a versioned artifact.
7. Publish the Chart to a repository or OCI registry.
8. Deploy the exact reviewed Chart version and values.
9. Monitor rollout, readiness, error rates, and SLOs.
10. Record release ID, Chart version, image digest, and deployment outcome.

Illustrative commands to package and publish a Chart:

~~~bash
helm dependency build ./catalog
helm lint ./catalog
helm package ./catalog
helm push catalog-1.4.0.tgz oci://registry.example.com/helm
~~~

Registry names and paths are examples. Configure registry authentication via secure pipeline mechanisms rather than hardcoding tokens in scripts or values.

### Validating Manifests Before Deployment

Render each environment:

~~~bash
helm template catalog ./catalog \
  --namespace commerce-prod \
  -f values.yaml \
  -f values-prod.yaml \
  > rendered-prod.yaml
~~~

Then verify:
- YAML is valid;
- API versions are supported by the target cluster;
- selectors match Pod labels;
- Service `targetPort` matches container ports;
- requests/limits are declared;
- probes and `securityContext` are appropriate;
- HPA does not conflict with a fixed `replicas` field;
- namespaces, Secret references, and NetworkPolicies are correct;
- manifests violate no admission policies.

Schema and policy validators such as `kubeconform`, `kubeval`, or organizational policy engines can be used. Configure them for the exact target Kubernetes version and CRD schemas; clean rendering does not guarantee resources will run successfully.

## Helm in a GitOps Workflow

With GitOps, Git holds desired state. A controller watches the repository or artifact, renders the Chart, and reconciles resources into the cluster. For example, Argo CD or Flux can integrate Helm to deploy Charts declaratively.

A common flow:
- the team updates the Chart or values in a pull request;
- CI renders and validates for target environments;
- reviewers inspect changes;
- merging produces an approved configuration revision;
- the GitOps controller syncs the release into the cluster;
- dashboards and alerts confirm workloads reach desired state.

Establish clear field ownership. For instance, HPA manages replica counts through the scale subresource; if values or GitOps manifests continue applying a fixed `replicas` count, the two reconciliation loops can overwrite each other. When HPA is enabled, templates should omit `replicas` from the manifest or configure field ignores per the GitOps controller's mechanism and verify sync behavior.

Do not let a pipeline run `helm upgrade` directly while a GitOps controller reconciles the same release without an ownership design. Two systems modifying resources at different times cause drift or unexpected rollbacks.

## Securing Charts and Configurations

Charts and values are configuration code capable of creating access permissions and sensitive resources. Control:
- who can edit production Charts and values;
- who has permission to publish Chart packages;
- whether Chart versions and artifacts are traceable;
- whether dependencies come from trusted sources;
- whether image registries are verified and scanned;
- whether Secrets enter Git, packages, or release metadata;
- whether pipelines hold overly broad cluster permissions;
- whether manifests create privileged Pods, `hostPath` mounts, or excessive RBAC rights.

Never store credentials in `values.yaml`, `values-prod.yaml`, or Chart packages. Values are commonly stored alongside release metadata; even if a field renders a Kubernetes Secret in the manifest, its contents still appear in release records. Use external secret managers, sealed/encrypted secret workflows, or organizationally approved secret injection mechanisms.

Publish Chart packages as immutable artifacts. When changes are needed, bump the Chart version and publish a new artifact; never overwrite a package already used in production.

## Diagnosing Helm Deployment Issues

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| `helm lint` fails | Invalid Chart metadata, template, or values | Inspect lint errors and check `Chart.yaml`/templates |
| `helm template` outputs broken YAML | Indentation, data type, or helper error | Render with specific values and read output manifest |
| Upgrade reports resource ownership conflict | Resource already exists outside current release or ownership metadata mismatches | Identify owner and ownership handoff procedure |
| Release deployed but Pods Pending | Manifest valid yet scheduler cannot place Pods | Describe Pod; inspect requests, taints, affinity, quotas, and PVCs |
| Release deployed but Pods CrashLoopBackOff | Application or runtime config error | Inspect container logs, probes, Secrets/configs, and dependencies |
| HPA scales yet replicas reset | Manifest/values still render fixed `replicas` | Inspect rendered manifest and GitOps field ownership |
| Hook Job fails | Migration, permission, or dependency error | Inspect hook resource, Job logs, timeout, and retries |
| Rollback succeeds yet application still broken | Data or side effects were not rolled back | Inspect schema, messages, external state, and version compatibility |
| CRDs not upgraded as expected | CRDs reside in `crds/` with separate lifecycle | Follow independent CRD upgrade procedure |
| Release fails to delete all objects | Hook resources or special lifecycle resources remain | Check hook deletion policy and owner references |

Useful commands:

~~~bash
helm list -A
helm status catalog -n commerce-prod
helm history catalog -n commerce-prod
helm get values catalog -n commerce-prod
helm get manifest catalog -n commerce-prod
kubectl get deployment,pod,service -n commerce-prod
kubectl describe deployment catalog -n commerce-prod
kubectl get events -n commerce-prod --sort-by=.lastTimestamp
~~~

Exercise caution when sharing output from `helm get values` or `helm get manifest` because values and rendered manifests may contain sensitive data. Redact credentials and tokens before pasting into tickets or logs.

## Practice: Packaging a Service with Helm and Deploying Across Two Environments

Suppose a team runs the `catalog` service in `commerce-dev` and `commerce-prod` namespaces. The same Chart must deploy both environments with different replicas, resources, and autoscaling settings.

Steps:

1. Create the `catalog` Chart with `Chart.yaml`, `values.yaml`, and Deployment/Service templates.
2. Parameterize image repository, tag, ports, resources, and replica defaults in values.
3. Create `values-dev.yaml` and `values-prod.yaml` with environment-specific settings.
4. Add `values.schema.json` to validate types and required fields.
5. Run `helm lint` and render manifests for both environments.
6. Verify selectors, Services, probes, resources, namespaces, and HPA behavior.
7. Package the Chart with a version and store the artifact in a registry.
8. Install the `catalog-dev` release in the `commerce-dev` namespace.
9. Upgrade or install the `catalog-prod` release with production values after review.
10. Inspect Helm history, Deployment rollout, Pod readiness, and Service endpoints.
11. Perform a controlled configuration change, then roll back the release to the prior revision.
12. Verify the rollback does not lose application data and record the Chart version, image digest, and release ID.

Completion criteria:

- The Chart has clear structure and versioning.
- A single Chart deploys cleanly to both environments via separate values.
- Rendered manifests are valid and comply with cluster policies.
- Releases are installed/upgraded with revision history.
- Workloads reach Ready and Services have matching endpoints.
- HPA is not overwritten by fixed `replicas` values.
- Configuration rollback works within release scope; data and side effects are evaluated separately.
- Artifacts and values are traceable from source control to deployment environments.

## Operational Principles

- Use Charts to package and distribute reusable Kubernetes configurations.
- Distinguish Chart `version` from `appVersion` and image digests.
- Store per-environment values in reviewed source control; never store secrets directly.
- Use schemas and linting to catch misconfigurations before deployment.
- Render manifests per environment and validate against the target Kubernetes version and CRDs.
- Keep templates simple, selectors stable, and value keys clear.
- Control dependency Chart versions; do not lump unrelated applications into one umbrella release when they have independent lifecycles.
- Manage CRDs and migrations with dedicated lifecycles when needed.
- Use Helm release history for traceability and config rollback; never assume rollback reverses external data.
- Assign a single owner per field; avoid concurrent writes from pipelines and GitOps without conventions.
- Monitor rollouts and SLOs after releases apply; Helm success does not guarantee application health.
- Publish Chart packages as immutable artifacts and record Chart versions, image digests, and release IDs.

Helm standardizes how Kubernetes applications are packaged, configured, and released. A Chart defines the package; values customize per-environment configuration; templates generate manifests; releases record installation and upgrade history. Once resources are applied, Kubernetes handles scheduling and workload maintenance. Combining Helm with CI/CD or GitOps, validation, secret management, and observability enables repeatable, traceable, and well-governed deployments across environments.
