# Mapping Kubernetes Labels and Docker Labels to Tags

Kubernetes and Docker already carry metadata to identify applications, owning teams, and deployed versions. Having to re-declare all this information separately in every metrics, logs, and traces source easily leads to configuration drift. Mapping labels to tags lets you reuse platform metadata as observability context in Datadog.

However, a label on a Deployment is not necessarily present on a Pod, and a tag appearing on container data does not guarantee that the tracing library uses the same service name. To map accurately, you need to understand where labels live, how the Agent retrieves metadata, and which signals can be associated with that workload.

This lesson uses the `lab` environment, the `learning-checkout-api` service, and an owning-team label. Configuration snippets with placeholders must be replaced with actual values before deployment.

## 1. Three information layers to distinguish

```mermaid
flowchart LR
    L[Labels on resources] --> A[Agent reads metadata and applies mapping]
    A --> T[Tags on data associated with the resource]
    E[Instrumentation configuration in application] --> R[Context of logs and traces]
    T --> Q[Filtering, grouping, and correlation in Datadog]
    R --> Q
```

### 1.1. Platform labels

A label is a key-value pair attached to a Kubernetes or Docker object. For example:

```text
Kubernetes:
  app.kubernetes.io/name=learning-checkout-api
  example.com/team=learning

Docker:
  com.example.team=learning
```

Labels can be used for resource selection, deployment organization, or metadata. Their exact meaning is determined by the platform and organizational conventions.

### 1.2. Datadog tags

A tag is context used for filtering and grouping data, for example:

```text
service:learning-checkout-api
env:lab
team:learning
```

A label and a tag can represent the same piece of information without needing the same key name. Mapping defines which source key becomes which tag key.

### 1.3. Instrumentation context

Tracing or logging libraries running in an application may require separate service, environment, and version configuration. The Agent reading container metadata does not mean every library inside the process has received those values.

A good design has one authoritative configuration source and propagates context to both labels and instrumentation via supported mechanisms. Verify on the final data to catch discrepancies.

## 2. Standard labels for service, env, and version

Datadog uses unified tagging with the three dimensions `service`, `env`, and `version`. In supported deployments, standard label conventions serve this context.

| Context | Kubernetes label | Docker label |
| --- | --- | --- |
| Environment | `tags.datadoghq.com/env` | `com.datadoghq.tags.env` |
| Service | `tags.datadoghq.com/service` | `com.datadoghq.tags.service` |
| Version | `tags.datadoghq.com/version` | `com.datadoghq.tags.version` |

These are purpose-built keys. A custom label such as `my-service=checkout` is not automatically interpreted as `service:checkout` just because its name contains the word service.

Standard labels help the Agent attach context to resource-related data according to integration capabilities. For traces, library-emitted logs, or other collection paths, confirm how each path passes context.

### 2.1. Keep values stable and meaningful

For example:

```text
env = lab
service = learning-checkout-api
version = lab-v1
```

`service` identifies the logical application; `env` distinguishes execution purpose; `version` identifies the deployed build. Do not use Pod UIDs or container IDs as service names.

A service can run across multiple Pods or containers that are continually replaced. A stable logical identity supports observation across resource lifecycles.

### 2.2. Standard labels and application labels can coexist

`app.kubernetes.io/name` is a label describing an application under Kubernetes conventions. It may share the same value as service, but you should not assume the two concepts are always equivalent.

An application may have multiple components with different services. Choose the `service` value according to instrumentation boundaries and operational responsibility, then configure mappings intentionally.

## 3. Kubernetes: placing labels on the right object

### 3.1. Deployment metadata and Pod template are different

In a Deployment, labels in `metadata.labels` attach to the Deployment object. Labels in `spec.template.metadata.labels` attach to the Pods created from the template.

```text
Deployment
├─ metadata.labels                  → labels on the Deployment
└─ spec.template.metadata.labels    → labels on created Pods
```

If the goal is to enrich Pod/container data, putting labels only at the Deployment level may fail to supply the desired context to Pods.

### 3.2. Example manifest with standard labels

The following example illustrates the structure, using an image placeholder:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-checkout-api
  labels:
    app.kubernetes.io/name: learning-checkout-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: learning-checkout-api
    tags.datadoghq.com/version: lab-v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: learning-checkout-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: learning-checkout-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: learning-checkout-api
        tags.datadoghq.com/version: lab-v1
        example.com/team: learning
    spec:
      containers:
        - name: app
          image: "<APP_IMAGE_DA_CHON>"
```

Do not deploy placeholders verbatim. The selector in the example uses a stable application identity, avoiding putting a version that changes every release into the selector just for tagging.

When editing labels in the Pod template, applying changes usually ties into the workload's rollout lifecycle. Inspect actual created or updated Pods rather than only the source manifest.

### 3.3. Passing the same context into the application with the Downward API

If instrumentation supports the corresponding Datadog environment variables, values can be sourced from Pod labels:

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

This `env` block sits inside the corresponding container configuration. It reduces re-entering values in two places, though the application still needs the proper instrumentation library and initialization. Variables do not produce tracing when no tracer is active.

Environment variables are provided to the process according to container startup lifecycle. Do not assume changing a label later automatically updates environment variable values in a running process.

### 3.4. Multi-container Pods need service separation

A Pod may contain an application and a sidecar, or multiple components with distinct roles. Do not assign every container the same service just so they appear under the same name if doing so distorts identity.

Datadog provides container-level context-attachment mechanisms in supported deployments. Choose the appropriate mechanism and verify each container, instead of treating Pod-level labels as the answer for every case.

If an application and sidecar share a Pod, common information like `env` or owning team may make sense at the Pod level; specific service values should reflect the actual boundaries of each data source.

## 4. Mapping custom Kubernetes labels to tags

Suppose a Pod has the label:

```yaml
example.com/team: learning
```

With an Agent supporting the corresponding option, a portion of `datadog.yaml` may declare:

```yaml
kubernetes_pod_labels_as_tags:
  "example.com/team": "team"
  "app.kubernetes.io/name": "kube_application"
```

Meaning:

```text
Label example.com/team=learning
  → tag team:learning

Label app.kubernetes.io/name=learning-checkout-api
  → tag kube_application:learning-checkout-api
```

In the mapping, the right-hand value is the target tag key name, not a fixed value for every Pod. The actual label value becomes the tag value via the supported mechanism.

### 4.1. Environment variable form

In an Agent deployment using environment variables, the configuration can be represented as JSON:

```yaml
env:
  - name: DD_KUBERNETES_POD_LABELS_AS_TAGS
    value: '{"example.com/team":"team","app.kubernetes.io/name":"kube_application"}'
```

This is an Agent variable, not a variable for applications to convert labels into tags on their own. How it is set depends on the chart, manifest, operator, or Agent management tool in use.

Keep valid JSON inside YAML. Quotes and indentation must be valid at both layers.

### 4.2. Choose one authoritative configuration source

If using Helm or an Agent management tool, declare the mapping through the values and mechanisms that tool supports. Avoid editing generated configuration directly inside a Pod only for the next reconcile to overwrite it.

Do not place the same mapping at multiple layers with conflicting values. After applying, check the effective configuration and new data.

### 4.3. Pod labels differ from node and namespace labels

Labels on a node or namespace do not automatically become Pod labels. If you want to leverage metadata from those scopes, you need corresponding collection and mapping mechanisms supported by the deployment.

For example, the node-managing team may differ from the application-owning team. Mapping both to `team` without defining an authoritative source can create conflicting values. Different target keys can be used when the two pieces of information genuinely have distinct meanings.

## 5. Docker: attaching labels to the right container

### 5.1. Compose example

An application service may declare:

```yaml
services:
  checkout-api:
    image: "<APP_IMAGE_DA_CHON>"
    labels:
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: learning-checkout-api
      com.datadoghq.tags.version: lab-v1
      com.example.team: learning
    environment:
      DD_ENV: lab
      DD_SERVICE: learning-checkout-api
      DD_VERSION: lab-v1
```

The image is a placeholder to replace. The example describes only the application container; Agent configuration, networking, and log collection sources must be prepared per environment.

Labels provide container metadata. Environment variables supply context to instrumentation that supports them in the application. Repeating the same values must be managed from the deployment process's authoritative source to avoid drift.

### 5.2. Scope of labels in deployment tools

Orchestration tools may have labels at the container, service, or other deployment-resource level. Do not assume every `labels` block ends up on the container that the Agent reads.

After creating the container, inspect that container's actual metadata. If a label exists only on an orchestration object and not on the source resource associated with the Agent, the mapping may not yield the expected result.

### 5.3. Labels change across the deployment lifecycle

Editing a Compose file or template does not automatically alter the metadata of every running container. Apply changes through the mechanism supported by the tool and confirm that new or updated containers actually carry the labels.

During a rollout where two versions overlap, data carrying both `version:lab-v1` and `version:lab-v2` can be normal. Check the actual container list before treating it as a conflict.

## 6. Mapping custom Docker labels

Given a source label:

```text
com.example.team=learning
```

Agent configuration can use:

```yaml
docker_labels_as_tags:
  "com.example.team": "team"
```

The corresponding environment variable form in supported deployments:

```yaml
environment:
  DD_DOCKER_LABELS_AS_TAGS: '{"com.example.team":"team"}'
```

This belongs to the Agent. Setting the variable only on the application container does not make the Agent pick up that mapping configuration.

Confirm the Agent can read Docker metadata under your installation method. Access to the runtime and metadata has its own permission requirements; use configuration designed for the environment and do not grant excessive permissions just to test a mapping.

### 6.1. Expected outcome

With a data path properly associated with the container, you expect to see:

```text
service:learning-checkout-api
env:lab
version:lab-v1
team:learning
```

Which tags appear on which signal types still depends on the source, metadata enrichment capabilities, and configuration. Verify using a concrete metric, log source, or span; do not conclude from a general metadata page.

### 6.2. Do not use custom mappings to create conflicts

If standard labels already define service, do not simultaneously map another label with a different value onto the same `service` key without clear rules.

For example, if standard labels say `learning-checkout-api` while mapping from `app` produces `checkout`, investigators may see split data groups or conflicting context.

Keep one authoritative source for each critical identity. Only create multiple target keys when they genuinely carry distinct meanings.

## 7. Why mapping alone does not guarantee every signal has tags

### 7.1. The Agent must associate data with the resource

A container metric can be tied to the source container. A log file or DogStatsD packet sent from a different address may lack enough information for the Agent to identify the same container, depending on the collection path and configuration.

In particular, a UDP packet containing only a metric name and value does not carry full Kubernetes metadata on its own. Origin detection or another way of supplying context must be properly configured if workload-based enrichment is desired.

Mapping defines how to extract labels once source metadata is identified; it does not automatically solve every origin-identification issue.

### 7.2. Traces still depend on the tracer

Tracing libraries typically need service/env/version via the mechanisms they support. Platform labels and application environment variables must align.

If the tracer sends `service:checkout` while Agent metadata says `learning-checkout-api`, simply adding label mappings may not fix the service name on spans. Inspect the tracer's configuration source.

### 7.3. Logs can have multiple context-assignment layers

Logs can receive service from collection configuration, container metadata, or log content and pipelines. These sources must be designed consistently.

A JSON `service` field does not by itself prove the log source used the right final service. Open the ingested log in Datadog to inspect the actual fields and context.

### 7.4. Metadata scope and cardinality can differ

Tags added to one data type may be subject to metadata-scope or cardinality settings. Do not infer that seeing a tag in the container view means every custom metric or span must have the same tag set.

When a tag is missing, inspect mapping, source association, enrichment configuration, and product capabilities instead of merely repeating labels in more places.

## 8. Verification workflow from label to tag

### Step 1: inspect the live resource

Identify the running Pod or container and read its labels using permitted platform tools. Record the resource, timestamp, and env/service/version/team values.

With Kubernetes, inspect the Pod after rollout, not only the source Deployment. With Docker, inspect the live container, not only the Compose file.

### Step 2: check Agent configuration

Confirm the mapping is on the Agent or designated component, at the active configuration source. Verify the deployment was applied and the Agent reads the relevant metadata.

If using environment variables, check the environment of the Agent workload. Variables in a terminal or application container do not automatically become Agent configuration.

### Step 3: emit new identifiable data

Generate a synthetic request or record after the configuration takes effect. Record start/end times and the workload version.

Historical data may still use old tags. A new mapping should not be assumed to rewrite all previously stored data.

### Step 4: query the right signal type

For example, with an emitted application gauge properly attached with context:

```text
avg:learning.lab.queue_depth{env:lab,service:learning-checkout-api} by {team}
```

The metric name is illustrative; only use it when the source actually emits that metric and the data carries the corresponding tags.

For logs, an initial filter can be:

```text
service:learning-checkout-api env:lab team:learning
```

The syntax above assumes the values are already recognized tags/fields under the supported query style. If the data is a custom attribute instead of a tag, use the syntax appropriate for that field type.

### Step 5: cross-check each signal

| Signal | Correct service/env/version? | team tag present? | Source properly identified? |
| --- | --- | --- | --- |
| Selected metric | Record actual result | Record actual result | Host/container or available context |
| Application log | Record actual result | Record actual result | Matching container/file source |
| Span if APM is enabled | Record actual result | Record actual result | Instrumented service and operation |

If a signal is absent in the lab, mark it as unconfigured or unconfirmed. Do not substitute positive results from another pipeline.

## 9. Selecting labels to map intentionally

Mapping every label can create far more data groups than necessary. Some labels like team name or tier have small value sets; per-Pod, per-build, or per-task values can change very rapidly.

| Label/metadata | Potential benefit | Consideration |
| --- | --- | --- |
| Owning team | Find responders, group data | Clearly define which owner |
| Environment | Separate lab/test/prod | Standardized value set and trustworthy source |
| Application version | Compare releases | Do not attach one version to data not belonging to that app |
| Stable app/tier name | Architectural grouping | Avoid overlapping or conflicting with service |
| Run ID, Pod UID, fast-changing hashes | Investigate specific resources | No need to put into every metric; check metadata and cardinality capabilities |
| Sensitive content or secrets | Rarely needed for grouping | Do not put in labels/tags just for query convenience |

The number of metric series depends on the tag combinations and sources that actually appear. Adding a high-value dimension can increase cardinality, cost, and query complexity. Monitor actual data after mapping changes.

Labels can also participate in operational configuration or other policies. Do not edit or delete platform labels just to rename a tag without understanding the impact on selectors and dependent components. You can change the target tag key through mapping when that is the appropriate need.

## 10. Common mistakes

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Deployment has label but Pod metrics do not | Label is not in Pod template or Pod is not on new revision | Check labels on the actual Pod and rollout |
| Mapping is written but tag is missing | Misplaced in app config or Agent source not updated | Confirm effective Agent configuration |
| Tag appears on container but not on custom metric | Metric is not associated with source container | Check origin detection and emission path |
| Logs show a different service name than APM | Collector/pipeline config differs from tracer | Unify identity source and inspect each pipeline |
| Conflicting env values appear | Multiple layers supplying tags | Find authoritative source and remove conflict |
| Old and new versions appear together | Old resources or historical data may still exist | Check timeline and workload list |
| Node team is used as app team | Mis-scoped metadata mapping | Define target keys and sources by meaning |
| Label changed but app env vars did not | Process not recreated with new config | Apply via the appropriate deployment lifecycle |
| Group volume spikes sharply | Mapping overly granular labels or all labels indiscriminately | Keep necessary dimensions, track cardinality |
| Config lost after deployment | Edited outside authoritative source | Update chart/manifest/repository or management tool |

## 11. Managing mappings like a shared contract

When multiple teams share labels, maintain a short description table:

```text
Source: Pod label example.com/team
Target tag: team
Meaning: team responsible for the workload
Values: per the organization's team directory
Provider: application deployment template
Agent mapping owner: platform team
Verification method: new service data after deployment
```

This table helps prevent the same tag from being used for different meanings. It also clarifies who updates source labels and who updates Agent configuration.

When changing a mapping or service name, check dashboards, monitors, notification routing, and policies relying on that tag. Display filters are not access boundaries on their own; if a tag participates in a supported access mechanism, changes must be evaluated together with that enforcement mechanism.

You can roll out a new mapping in a small scope, confirm data and dependent objects, and then expand. If both old and new keys must be kept during a transition period, set a clear deadline and deprecation plan to avoid maintaining two standards forever.

## 12. Label mapping exercise

Choose Docker or Kubernetes in a permitted environment:

1. Place standard labels for `env`, `service`, and `version` on the right workload resource.
2. Add a custom label for the owning team.
3. Declare a mapping from that label to the `team` tag in the Agent configuration source.
4. If instrumentation is present, supply the same identity to the application using a supported mechanism.
5. Apply the changes and inspect the actual Pod/container.
6. Generate new synthetic data and record the timestamps.
7. Find a metric or log with the expected tags and verify source identification.
8. If APM is available, compare span service/env/version with labels and tracer configuration.
9. Explain one missing-tag scenario caused by source association rather than mapping.
10. Evaluate which label has high cardinality and should not be mapped onto every metric.

Deliverables must include source labels, mapping configuration, running resource inspection, and new data showing the target tags. By tracing all four parts, the learner proves platform context enters Datadog in a way that can be explained and maintained as workloads are replaced or scaled.