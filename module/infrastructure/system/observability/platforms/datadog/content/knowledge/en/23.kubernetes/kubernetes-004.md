# Cluster Identity and Mapping Namespace, Pod, and Workload to Tags

## 1. Learning Objectives

Two clusters both having a `default` namespace and a `checkout` Deployment is normal. If a query filters only by Deployment name, data may be unintentionally merged. Conversely, if every dashboard relies solely on Pod names, each rollout creates new names and makes history hard to track.

A sound tag model needs two layers: stable identifiers to aggregate by workload and specific identifiers to locate an exact instance. Cluster, namespace, workload, Pod, and container do not replace each other; they describe different scopes.

After this lesson, you will be able to:

- Set a consistent cluster name and distinguish it from kubeconfig context, env, or region.
- Describe relationships among namespace, workload owner, Pod, and container.
- Distinguish a Kubernetes Service from the application's `service` in Datadog.
- Attach service/env/version on the proper resource and Pod template.
- Configure label extraction per supported resource type and version.
- Verify tags on each signal, control cardinality, and investigate missing or conflicting metadata.

Examples use the Agent/Cluster Agent on Kubernetes. Chart/Operator schemas, extraction capabilities, and tag sets also depend on versions and actual data sources.

## 2. Identity Map

```mermaid
flowchart TD
    C[Cluster] --> N[Namespace]
    N --> W[Workload such as Deployment StatefulSet Job]
    W --> R[Intermediate controller if any]
    R --> P[Pod]
    P --> K[Container]
    S[Kubernetes Service] -. selects endpoints per config .-> P
    A[Datadog logical service] -. intentional application identity .-> K
```

The diagram is a relationship model for reasoning. A namespace is an organizational scope for names and resources, not an owner controller of every object inside it. Some resources are non-namespaced. A Pod may be created by another controller or have no owner of the example types.

A Kubernetes Service is a configured network access object. A Datadog `service` is the logical name of the observed application/service. The two names may match for convenience, though this is not mandatory and does not form a one-to-one relationship in every system.

Do not infer a logical service merely by grabbing the namespace or nearest Service name. You need clear conventions and telemetry evidence.

## 3. Role of Each Layer

| Layer | Example | Primary Purpose |
|---|---|---|
| Cluster | acme-stg-sea-01 | Distinguish the Kubernetes system under observation |
| Namespace | commerce | Resource scope and workload organization |
| Workload | Deployment checkout | Aggregate across replicas and rollout cycles |
| Pod name | checkout-... | Locate a Pod by name at a point in time |
| Pod UID | UID assigned by Kubernetes | Distinguish a specific lifetime instance of an object |
| Container ID | Runtime ID | Locate a specific container within its lifecycle |
| Logical service | checkout-api | Correlate application across traces/logs/metrics |
| Env/version | staging / checkout-42 | Distinguish environment and artifact |

A Pod with the same name can be recreated with a new UID. Names are scoped by resource type and namespace, while UIDs distinguish objects under Kubernetes mechanisms. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Do not use Pod name or container ID as a software version. They change across deployment lifecycles and serve different roles.

## 4. Cluster Name Needs a Contract

A cluster name used in Datadog should:

- Distinguish clusters exporting data within the management scope.
- Stay stable across normal application rollouts and node replacements.
- Have a clear owner and configuration source.
- Comply with character rules of the installation.

For example, `acme-stg-sea-01` may reflect organization, environment, and location by internal convention. Still, env and region should be managed with proper tags; do not force users to parse all meaning out of a single cluster name string.

A kubeconfig context name is a client-side name used to select a connection. It is not automatically the cluster identity sent by the Agent. Cloud cluster names, display names, or auto-inferred values must also be verified against actual results.

If two independent clusters run concurrently, do not let them accidentally share the same identifier. If an intentional rebuild/migration reuses a name, decide how to preserve history and avoid overlap while both coexist.

## 5. Configuring Cluster Name at the Management Source

Helm fragment example:

```yaml
datadog:
  clusterName: acme-stg-sea-01
```

Operator fragment example with matching schema:

```yaml
spec:
  global:
    clusterName: acme-stg-sea-01
```

Datadog also provides `DD_CLUSTER_NAME` for relevant deployment methods. Documentation specifies cluster identifier rules using lowercase letters, digits, and hyphens, starting with a letter and ending with a letter or digit, within documented length limits. Reference [Kubernetes Agent Configuration](https://docs.datadoghq.com/containers/kubernetes/configuration/).

These fragments express the same intent, not three sources to enable simultaneously. Pick your existing management source and confirm it reaches all required components.

Do not set cluster name on only one test Agent pod and assume all node Agents, Cluster Agent, and runners are consistent. Verify the effective manifests and received data.

## 6. Auto-Detected vs. Declared Cluster Name

Some platforms include cluster name auto-detection. You need to know whether it works in your environment, which source it uses, and the precedence when a declared value is present.

Do not rely on unverified inferred names for a multi-cluster environment. An installation lacking permissions or cloud metadata may not produce the expected result. Datadog provides a dedicated guide on [Kubernetes Cluster Name Automatic Detection](https://docs.datadoghq.com/containers/guide/kubernetes-cluster-name-detection/).

After installing or changing configuration, locate the exact cluster tag in fresh data. If history was already submitted under another name, changing current configuration does not automatically merge all past history.

Cluster name also ties into views and correlation capabilities. If an explorer page reports a missing cluster name, fix the configuration/detection source instead of simply adding a similarly named custom tag to a few logs.

## 7. Namespace Is Not Env or Service

One namespace can hold multiple applications: APIs, workers, caches, and auxiliary components. It may also represent a team or administrative boundary, not necessarily a production/staging environment.

Example:

```text
Cluster: acme-stg-sea-01
Namespace: commerce
Services: checkout-api, payment-worker
Env: staging
```

If you assign `service=commerce` to every container just because they share a namespace, you lose the distinction between the two applications. If a namespace is named `prod` yet one workload is used for special testing, consult actual policy rather than guessing meaning.

Namespace tags are useful for ownership or cost allocation when they accurately reflect the entire namespace. Service/version typically belongs at the workload/container level so every application is not forced into the same value.

Do not attach a single namespace version to represent all releases inside a namespace with multiple independent services.

## 8. Workload Identity via Owner Relationships

A Deployment typically manages ReplicaSets, which in turn manage Pods. StatefulSet, DaemonSet, Job, and CronJob have owner chains matching their workload types.

Kubernetes expresses control relationships through owner references; these differ from label selectors used to choose sets of objects. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

For durable aggregation across rollouts, use workload identity when available instead of stripping Pod name hash suffixes. Regex matching before hyphens can fail on complex app names or different controller types.

Not every Pod has a Deployment tag. A StatefulSet or Job Pod should be read by its own owner rather than fabricating a `kube_deployment` tag just so all rows share the same schema.

When owner metadata is missing, check read permissions, metadata sources, and object lifecycle before replacing it with a name-based guess.

## 9. Common Tags in Datadog

| Tag or Group | Meaning to Confirm |
|---|---|
| `kube_cluster_name` | Cluster identity |
| `kube_namespace` | Namespace of namespaced resource |
| `kube_deployment` | Related Deployment workload if present |
| `kube_stateful_set`, `kube_daemon_set`, `kube_job` | Corresponding owner/workload type when present |
| `pod_name` | Pod name per data source |
| `container_name`, `container_id` | Container metadata per source and cardinality |
| `env`, `service`, `version` | Application unified service tagging |

Datadog Kubernetes Explorer describes tags built from resource attributes, including cluster, namespace, and workload relationships. Fields shown in the explorer should not be assumed to exist as dimensions on every metric. [Kubernetes Explorer](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/).

Before writing a query, open a sample metric/log/span/resource and check the exact keys. An OpenTelemetry or other integration source may use different initial attributes before mapping.

Do not substitute `kube_pod_name` for `pod_name` solely because one looks more consistent. Use the schema of the actual source.

## 10. Labels, Annotations, and Selectors

Labels are key/value pairs on Kubernetes objects typically used to group/select resources. Annotations serve other metadata as consumed by tools; do not assume every annotation should become a metric tag.

Labels may also participate in Service or controller selectors. When standardizing tags, do not arbitrarily alter labels that govern application membership. Keep selection labels stable and add observability metadata under intentional keys. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Example separation:

```text
app=checkout: may be used by a selector.
tags.datadoghq.com/service=checkout-api: declares observation service.
example.com/team=commerce: ownership label per lab convention.
```

Three keys may relate to the same workload without replacing one another. Extraction rules should specify which key maps to which tag.

## 11. Unified Service Tagging on Workload and Pod Template

A Deployment has its own metadata and a metadata template for the Pods it creates. Putting labels on the parent benefits parent data; putting them on the Pod template ensures created Pods carry the required labels.

Condensed example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
  labels:
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: checkout-42
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: checkout-42
        example.com/team: commerce
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout:checkout-42
```

The image is an illustrative address; replace it with your lab artifact. This is not a complete production config with resources, probes, and operational safeguards.

Datadog recommends placing standard labels on both the workload and Pod template to achieve the desired unified tagging scope. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

## 12. Application Configuration Must Match Labels

Labels do not automatically load a tracer or guarantee the SDK inside a process has the right service/env/version. Use a shared deployment source or supported injection to prevent two divergent value sets.

For tracers supporting the corresponding variables, the Downward API can read Pod labels. Container fragment:

```yaml
env:
  - name: DD_ENV
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/env']
  - name: DD_SERVICE
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/service']
  - name: DD_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Verify the application implementation actually uses these variables. With the OpenTelemetry SDK, use appropriate resource configuration and mapping along the submission path; do not assume `DD_*` variables are read by every SDK.

Environment values passed to a process have a different lifecycle from later label edits. If labels/runtime config change, check whether a rollout/restart is required for the process to pick up new values under your mechanism.

Do not edit only the version tag on one side to make a chart look right while the actual running artifact differs.

## 13. Extracting Custom Labels by Resource Type

With Agent/Cluster Agent and a chart supporting the corresponding schema, a Helm fragment can declare:

```yaml
datadog:
  kubernetesResourcesLabelsAsTags:
    pods:
      example.com/team: team
    namespaces:
      example.com/cost-center: cost_center
    deployments.apps:
      example.com/tier: tier
```

This selects source object types and maps label keys to tag keys. `deployments.apps` uses plural resource form plus API group; Pods/namespaces in the core group use their respective names.

This is an extraction fragment; it does not create labels on objects. Valid source labels and delivery of the configuration to the right collectors are still required. Current docs organize resource labels/annotations configs to unify related tagging paths. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

If the installation uses an older schema, check compatibility options and migration plans. Do not mix Helm keys with Operator keys or add conflicting legacy/new mappings without understanding precedence.

## 14. Cascade Must Be Understood by Scope

Do not assume a Deployment label automatically appears on logs or usage metrics of child Pods. For a custom label needed on Pod data, place it on the Pod template and configure extraction for the proper resource.

Namespace metadata has mechanisms to propagate tags down to Pods/containers in supported versions and sources. Application to `kubernetes_state.*` also carries specific compatibility conditions. Verify the version and the component running the state check rather than inferring from container metric results.

For instance, a label `example.com/tier=backend` present only on a Deployment may be useful for Deployment resource data. It does not replace `example.com/team=commerce` on the Pod if the question is ownership of a specific container/log.

It is best to maintain a matrix:

```text
Which object holds the source label?
Which telemetry source gets the target tag?
Does it cascade, and via which mechanism/version?
Which record verified it?
```

A syntactically valid extraction rule can still miss its goal if the source label sits at the wrong level.

## 15. A Pod with Multiple Containers

A Pod may contain a main application, proxy, or other sidecars. Pod-level tags applied across the Pod may not distinguish the logical service of each container.

You must decide:

- Is the whole Pod one logical observation unit or multiple logical services?
- Which container produces the traces/logs under review?
- Does a Pod-level service tag accurately represent every container?
- Is platform-supported per-container tagging needed?

Do not attach the main application's version to a sidecar as if it ran the same artifact when that is untrue. Nor should you create new services per container ID to avoid distinguishing roles.

When tags are missing on a container, verify the exact container name in config and metadata sources. During a rolling Pod update, logical name, container image, and run identity must be checked individually.

## 16. Which Signal Owns Which Tags?

| Source | Verify Separately |
|---|---|
| Node/host metrics | Cluster/node tags; do not force every metric onto a service |
| Container usage | Cluster/namespace/workload plus service when tagging mechanism applies |
| Kubernetes state metrics | Resource type, label extraction, cluster, and namespace |
| Logs | Tags after collection/parsing, container source, and service identity |
| APM spans | Tracer/resource config, metadata association, and version |
| Resource explorer | Object metadata, owner relationships, and displayed fields |
| Profiles via separate path | Process/service/version identity per profiling mechanism |

A tag appearing in the explorer does not guarantee it exists as a metric dimension for group-by. A trace with the right service does not automatically prove a Deployment's state metric received a custom label.

Shared cluster/namespace/service narrow down context, yet log-trace correlation still needs trace/span identifiers and valid context. Do not replace those identifiers with Pod name and treat every log in the Pod as belonging to the same request.

## 17. Cardinality by Purpose

Cluster, namespace, and workload serve long-term aggregation. Pod name, UID, and container ID serve specific lifetimes whose values grow across rollouts, jobs, and autoscaling.

Model example:

```text
4 clusters × 10 namespaces × 20 workloads = 800 potential combinations
If adding 15 replicas per workload: potentially 12,000 instance groups
```

This illustrates combinatorial space, not exact active series counts or cost forecasts. Relationships between dimensions and metric sources govern actual outcomes.

Do not enable high-cardinality tags on every check just to make one dashboard easy to drill down. Select the signals and measurements needing that detail while keeping workload-level aggregation paths.

Do not turn request IDs, user IDs, long commit messages, or timestamps into labels broadly extracted as metric tags. Immutable build versions are useful, though they require policy on value count and retention lifetime.

Rollout frequency also affects historical cardinality even when concurrent Pod count is modest.

## 18. Multiple Config Sources and Conflicting Tags

A workload may receive tags from global Agent config, cloud/node, namespace, Pod labels, container config, and tracer. Setting `env` or `service` too broadly can introduce conflicts.

Example:

```text
Agent global: env=production
Pod label: env=staging
Tracer: env=stage
```

Do not assume one value cleanly overrides the other two. Depending on the source, multiple values or discrepancies across signals can arise.

For every critical tag, document the canonical source and fallback policy. Fix at the responsible source and verify fresh data. Do not layer remapping rules across every pipeline just to hide an uninvestigated conflict.

Infrastructure tags like region or node pool also have scope. Do not take the region of a gateway or management component and assign it to workloads from multiple clusters.

## 19. Verifying Along an Object's Path

Illustrative read commands:

```sh
kubectl get namespace commerce --show-labels

kubectl -n commerce get deployment checkout --show-labels

kubectl -n commerce get pods --show-labels

kubectl -n commerce get pod <POD> -o jsonpath='{.metadata.uid}'

kubectl -n commerce get pod <POD> -o jsonpath='{.metadata.ownerReferences}'
```

Cross-check Kubernetes sources first, then verify Agent/Cluster Agent metadata and backend data for the target tag. Avoid dumping full manifests or environments with unrelated details.

An inspection scope in the Datadog UI can start with:

```text
kube_cluster_name:acme-stg-sea-01
kube_namespace:commerce
kube_deployment:checkout
```

Depending on where you query, use the appropriate metric scope or search syntax. Verify the tag exists on the target metric/log/resource before using group-by; do not treat this filter snippet as a complete query across all products.

Record the timestamp of data creation, because old and new Pods may coexist during a rollout window.

## 20. Lab with Multiple Namespaces and Versions

Use a lab cluster with mock data. Prepare at least:

```text
Cluster acme-stg-sea-01:
    namespace commerce: checkout-api, version checkout-42
    namespace sandbox: checkout-api, version checkout-lab

A rollout of checkout in commerce creating new Pods.
```

If a second lab environment is available, reuse the same namespace/workload names with a different cluster name to test cluster boundaries.

Expectations:

1. Querying by cluster does not pull in another cluster.
2. Querying by namespace separates `commerce` and `sandbox`.
3. Workload identity preserves aggregation when Pods are replaced.
4. Version distinguishes old/new artifacts during rollout.
5. Pod UID/container identity pinpoints a specific run.
6. Custom team/cost tags appear on the intended resources and signals.
7. Sidecars, if present, are not unintentionally tagged with the wrong service/version.

High load is not needed. The goal is accurate identity and mapping. When testing rollout, ensure the actual code/artifact corresponds to the version rather than only changing a label.

## 21. Two Easily Misread Scenarios

### Same Deployment Name in Two Clusters

A dashboard filters only by `kube_deployment:checkout`, merging two different environments. One cluster is failing while the combined average masks the impact.

The fix is adding appropriate cluster and env boundaries, then checking source data has the right cluster identity. Do not rename all Deployments solely to compensate for missing cluster scope.

### Team Label Exists on Deployment but Missing on Logs

The parent Deployment carries `example.com/team`, extraction is configured for Deployments, yet the Pod template lacks the label. Deployment explorer shows the tag, while Pod logs lack it.

Place the label on the Pod template if that is the intended contract and configure extraction for Pods. After a rollout or appropriate update, verify new Pods and fresh logs; do not expect historical data to be re-tagged automatically.

Both scenarios highlight that tags require the right source, right level, and right query scope.

## 22. Troubleshooting Table and Mapping Contract

| Symptom | Where to Check |
|---|---|
| Multiple clusters merged | Cluster name source, inconsistent installs, and query scope |
| Cluster name missing | Declared/auto-detected value, component config, and metadata permissions |
| Pod exists without workload tag | Owner relationships, resource type, and metadata visibility |
| Custom tag only on parent | Label/extraction at parent differs from Pod template and Pod data |
| Container metric has tag but state metric lacks it | Pipeline/component/version and resource state extraction |
| Tag `env` has multiple values | Conflicting global/namespace/Pod/tracer sources |
| Rollout makes dashboard lose data | Query tied to Pod name/UID or overly specific version |
| Pod name stays same while lifecycle data changes | UID/container identity and object recreation |
| Tag missing in group-by | Cardinality and actual metric schema |
| Labels right but APM shows wrong service | Tracer/resource config and separate association |

Contract template:

```text
Cluster name and management source:
Agent / Cluster Agent / chart or Operator versions:

Each identity level:
Cluster / namespace / kind / workload:
Pod name / UID / container identity when needed:
Service / env / version and artifact:

Each mapping:
Object type and API group:
Source label/annotation:
Target tag key:
Value and responsible source:
Parent or Pod template:
Cascade/version if applicable:
Applicable signals:
Cardinality and data to avoid:

Evidence:
Actual Kubernetes object:
Collector metadata:
Received metric/log/span/explorer:
Two namespaces or clusters:
Rollout and Pod replacement:
Historical data limitations:
```

This template separates "the label exists" from "the tag is present on the signal you need."

## 23. Self-Check Questions

1. Why does the cluster name in kubeconfig context not prove the Agent's cluster tag is right?
2. Does a namespace always correspond to an env or a service?
3. How do Pod name and UID differ when an object is recreated?
4. Does a container restart inside a Pod force every identity layer to change?
5. Why is workload owner better than stripping Pod name suffixes with regex?
6. How do a Kubernetes Service and a Datadog `service` differ?
7. How does a label on a Deployment differ from a label in the Pod template?
8. Do right labels automatically load a tracer and configure service inside a process?
9. Why does extraction for `deployments.apps` not automatically mean Pod logs receive the custom tag?
10. What must be verified for namespace tag cascade per signal/version?
11. Is a tag visible in the resource explorer always a metric dimension?
12. When updating current cluster name or mapping, does historical data change automatically?

Use cluster, namespace, and workload to preserve aggregation, then use Pod/container identity to drill down to a specific run. When each tag has a clear source, scope, and evidence, you can investigate Kubernetes in Datadog without merging environments or losing history across every rollout.
