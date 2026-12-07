# Tags at Host, Container, Pod, Integration, and Application Layers

A service runs in a pod, the pod runs on a node, the Agent collects metrics from the node, and an integration connects to a database. When looking at Datadog, you can see tags in many places, yet not every tag describes the same object or automatically appears on every signal.

A `team:platform` tag placed on a host might refer to the team managing the machine. Meanwhile, a service on that machine belongs to the e-commerce team. If meanings are shared unclearly or every tag is assumed to be inherited, dashboards can group data incorrectly, logs become hard to link to traces, and metric costs rise unexpectedly.

This lesson explains the source, scope, and verification of tags across five layers: host, container, pod, integration, and application. The goal is to build consistent context for metrics, logs, and APM traces while keeping each layer's meaning accurate.

## 1. Learning objectives

After this lesson, you can:

- Distinguish the tagged object from the component supplying the tag.
- Choose the appropriate declaration location for each type of information.
- Explain why tags on a host, container, or pod do not necessarily appear automatically on all telemetry.
- Configure `env`, `service`, and `version` context in the required components.
- Identify tag conflicts and avoid assuming a single universal override order.
- Inspect tags on live data rather than looking only at configuration.
- Evaluate the impact of dynamic labels and cardinality.

You should understand hosts, containers, pods, and integration checks at a basic level. The YAML snippets in this lesson are scoped configuration examples, not complete deployment manifests.

## 2. Two questions to answer for every tag

For any `key:value` tag, ask:

1. Which object does this tag describe?
2. Which component is responsible for attaching it to the data?

Examples:

```text
host_owner:platform
→ Describes the team managing the host.
→ Can be declared in infrastructure collection configuration.

service:checkout-api
→ Describes the application service.
→ Must be configured at the appropriate source or service-identification mechanism.

version:2.4.0
→ Describes the version of a specific service.
→ Usually comes from the application build and deployment process.
```

Tags with the same name but different meanings are a major source of errors. If `team` on a host means the machine-management team while `team` on an application means the service-owning team, unify the convention or split them into clearly named keys.

### Tags are not an account routing mechanism

The `env:production` tag describes the data environment. It does not select an organization, change the site, or automatically grant permission to view data. Site, credentials, and access-control mechanisms must be configured separately.

Nor should a tag be treated as a data-protection boundary just because dashboards commonly filter by it. Access permissions must be governed according to product capabilities and policies.

## 3. Five tag layers and typical scopes

| Layer | Primary object | Common declaration source | Appropriate examples |
| --- | --- | --- | --- |
| Host | Machine or infrastructure entity identified by the Agent | Agent configuration, metadata, or infrastructure integrations | `host_owner:platform`, `host_role:worker` |
| Container | Container and corresponding workload | Container labels, metadata, and collection configuration | `service:checkout-api`, `version:2.4.0` |
| Pod | Pod and Kubernetes workload attributes | Pod labels and metadata mapping mechanisms | `env:staging`, `team:commerce` |
| Integration | Source that a check is reading | Integration and per-instance configuration | `component:cache`, `cache_role:session` |
| Application | Application service and operations | Environment variables, SDK, tracer, logs, or metric-emitting code | `env:production`, `service:checkout-api`, `version:2.4.0` |

This is a classification for design, not a rule that a tag may appear at only one layer. One piece of information may need to be declared in multiple components so that signals share the same context.

What to avoid is letting those copies drift apart or applying them to data outside the information's scope.

## 4. Host tags: describing shared infrastructure

Host tags are useful for stable attributes of machines or machine groups: infrastructure role, managing team, region, or project by design.

Example portion of Agent configuration:

```yaml
tags:
  - host_owner:platform
  - host_role:application-worker
  - cost_center:shared-platform
```

Or expressed via environment variables in the supported format:

```text
DD_TAGS=host_owner:platform host_role:application-worker cost_center:shared-platform
```

Choose a primary configuration source and check how environment variables affect file configuration. Do not maintain multiple conflicting copies without a convention.

### When should you not set a service name at host scope?

If a host runs multiple applications, `service:checkout-api` at the shared level can misdescribe data from the other applications. Similarly, a host running both staging and production workloads should not simply be interpreted as belonging to a single environment for all data.

In shared scenarios, put host-describing attributes on the host; put environment and service attributes on the workload or appropriate data source.

### Host tags are not automatically tags on every span

A UI view may show the relationship between host and service, but that does not prove every span carries all host tags as query or grouping dimensions. Attachment and display depend on the data type and enrichment mechanisms.

To use a tag for filtering traces, check it on actual tracing data. Do not look only at tags on the host page and assume every signal has that tag.

## 5. Container tags: metadata needs a path to the Agent

Containers can carry labels. Labels are container-platform metadata; they do not automatically become Datadog tags without an appropriate collection or mapping mechanism.

Example Docker labels used for service context:

```yaml
labels:
  com.datadoghq.tags.env: staging
  com.datadoghq.tags.service: checkout-api
  com.datadoghq.tags.version: "2.4.0"
  com.example.team: commerce
```

Standard labels related to `env`, `service`, and `version` play a role in unified service tagging under supported deployment mechanisms. Custom labels such as `com.example.team` must be mapped if you want to use them as tags that way.

Example Docker label mapping configuration:

```text
DD_DOCKER_LABELS_AS_TAGS={"com.example.team":"team"}
```

This illustrates the configuration value. Representing a JSON string in a shell, Compose, or deployment tool must follow the syntax of its container format.

### Conditions for enrichment to work

- The Agent or relevant component can identify the source container.
- Required metadata is accessible via a supported mechanism.
- Labels or mappings are configured correctly.
- The telemetry type in use supports the corresponding context-attachment mechanism.

Do not grant broader metadata access than necessary just to make every tag appear. Use an appropriate deployment model and evaluate access scope.

### Container labels do not automatically update the application's environment

A Java tracer inside a container may need `DD_ENV`, `DD_SERVICE`, and `DD_VERSION` in the process environment or corresponding configuration mechanism. Having container labels does not mean every library reads those labels automatically.

If using an automated mechanism to inject configuration into applications, confirm it is actually enabled and applied to the workload. With explicit configuration, you can supply the same values to labels and application variables from a shared deployment source.

## 6. Pod tags: labels must reside on the actual pod

Kubernetes labels can be declared on the controller object and on the pod template. The two locations are not equivalent.

If you want created pods to carry a label, put the label in the pod template's metadata according to the workload structure. Placing a label only in the Deployment's outer metadata does not automatically make that label appear on each pod.

Illustrative fragment:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout-api
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: "2.4.0"
        team: commerce
    spec:
      containers:
        - name: api
          # image and other settings are declared per actual deployment.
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

The fragment above shows how to pull the same pod label values into application container variables via the Downward API. It is not a complete Deployment manifest.

### Custom labels need appropriate mapping

If you want the `team` label to become a tag via pod label mapping, an example Agent configuration is:

```text
DD_KUBERNETES_POD_LABELS_AS_TAGS={"team":"team"}
```

Do not map all custom labels out of habit. Many deployment labels have rapidly changing values or are unhelpful for investigation.

### Multi-container pods

A pod may contain an application and a sidecar. The containers do not necessarily share the same application service or version. When designing tags, determine which attributes are shared at the pod level and which are specific to a container or process.

Do not take the main application's service name and blindly assign it to every sidecar. Using container-level tagging mechanisms should follow the configuration supported for the deployment model.

### Changing labels does not automatically update running processes

Environment variables supplied when a process is created do not automatically update just because metadata changes. If labels are used as the source for variables, you need to understand the rollout or restart process so the new application instance picks up the right configuration.

After deployment, inspect the actual pods and processes, not just the manifest files in the repository.

## 7. Integration tags: describing the source the check reads

An Agent can run multiple instances of the same integration. Per-instance tags help distinguish each source.

Example portion of a Redis integration configuration:

```yaml
init_config: {}

instances:
  - host: cache-staging.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:session
```

This snippet illustrates tags; permissions, authentication, and other options must be configured according to the actual source.

These tags describe data emitted by that check instance according to the integration's capabilities. They are not automatically injected into every request from applications using Redis.

### The observed source may be on another machine

The Agent can read a remote service. In that case, the host running the Agent and the observed system are two entities that must be distinguished.

A `host_owner:platform` tag on the machine running the Agent does not necessarily describe the team managing the remote Redis. Use source tags and appropriate ownership conventions to avoid confusion.

### Shared dependencies do not always belong to a single service

A cache may be used by multiple applications. Attaching only `service:checkout-api` to every cache metric can create the impression that the cache serves only checkout.

You can use source-describing dimensions such as `component`, role, or a stable dependency name by convention. If you need to attribute resources per application, there must be clear usage data and models; do not invent a relationship with an arbitrary tag.

## 8. Application tags: where service context is defined

The application knows its service name, environment, version, and business operations. This is usually the trustworthy source for service-level context when managed alongside the deployment process.

Example variables for an instrumented process:

```text
DD_ENV=staging
DD_SERVICE=checkout-api
DD_VERSION=2.4.0
```

These values must be supplied to the exact process. Setting variables on the Agent does not automatically pass them to a separate JVM; setting them in a terminal does not automatically modify a running container.

### Application metrics

For metrics sent via DogStatsD or supported APIs, tags can come from the client and origin detection mechanisms. Container enrichment depends on origin detection configuration and the ability to identify the container under the deployment model.

Do not assume custom metrics always carry every pod label. Emit a test metric with an easily checkable name and tags, then inspect the actual tag set.

### Application logs

Logs may carry `service`, `env`, and `version` in the payload, in source configuration, or via metadata enrichment. You need to know how the pipeline processes them and which fields are used as query context.

A JSON field named `service` and the service displayed by the pipeline may need to be cross-checked. Do not look only at the raw record and assume all searches use the intended field.

### Application traces

The tracer or instrumentation must receive appropriate service and environment configuration. Having the same `env`, `service`, and `version` helps correlate signals, but does not by itself create a link between a specific log and a specific trace.

Per-request correlation typically also requires trace context or compatible IDs and data that is actually collected. Service tags narrow the scope; IDs identify the individual execution.

## 9. There is no universal inheritance and override rule across all signals

A tag can be declared at host, container, integration, and application layers. How they combine depends on the pipeline, data type, metadata mechanism, and configuration.

Do not assume:

```text
Application tags always override host tags.
Host tags are always added to every trace.
Duplicate keys always collapse to one value.
```

In some contexts, multiple values for the same key can coexist; in others, a specific source takes precedence. Important keys also carry product-specific semantics.

### Resolving conflicts by design first

Suppose a host has `env:production` while a workload on it has `env:staging`. Before asking which value wins, ask why a shared host was tagged with a single workload's environment.

A durable fix is to move each attribute to its proper scope and unify sources. If you need one key for the machine-management team and one for the service-management team, name them clearly instead of expecting an override mechanism to resolve semantic differences.

For `env`, `service`, and `version`, the deployment process should emit consistent values from a managed data source.

## 10. Tag map for a sample system

Suppose a shared node runs two applications and an integration reading a remote cache.

| Object | Properly scoped tags | Recommended source |
| --- | --- | --- |
| Shared node | `host_owner:platform`, `host_role:worker` | Infrastructure configuration |
| Checkout staging pod | `env:staging`, `service:checkout-api`, `version:2.4.0` | Workload metadata and app configuration |
| Catalog production pod | `env:production`, `service:catalog-api`, `version:5.1.0` | Workload metadata and app configuration |
| Remote staging cache | `env:staging`, `component:cache`, `cache_role:session` | Integration instance |
| Checkout traces | Checkout staging context set | Tracer in the checkout process |
| Checkout logs | Context matching the checkout source | Application, source configuration, and pipeline |

The node is not simply described as production or staging for all data. Each workload retains its own environment.

The table represents the intended design. You still need to verify which tags each live data type actually has and which mechanism attaches them.

## 11. Cardinality: dynamic labels must be selective

Pod names, container IDs, UIDs, and some deployment labels can change frequently. They are useful when investigating a specific entity, but not every metric needs all those dimensions.

For metrics, the number of tag combinations can increase the number of time series and associated usage. The exact impact depends on live data, collection method, and product; do not calculate billing by multiplying every label in a manifest.

Questions to ask before mapping a label:

- Is filtering or grouping by this dimension needed?
- Are the values bounded and stable?
- Which data types will receive this tag?
- Are per-request or per-user identifiers being added to metrics?
- Is there a better place to store the detail, such as logs or traces?

Some infrastructure metadata has separate mechanisms and cardinality levels depending on the pipeline. Do not infer that because a tag appears on container data, adding the same tag to every custom metric carries no cost.

Tags must also never contain API keys, tokens, passwords, or unnecessary personal data. Metadata can spread across dashboards, queries, and notifications.

## 12. End-to-end tag verification workflow

### Step 1: pick a specific source

Choose one workload or one integration instance, note the time, and define the expected data. Do not use data aggregated across many sources to debug a conflicting tag.

### Step 2: check actual metadata

Verify that the running host, container, or pod has the right labels and configuration. For Kubernetes workloads, check which template created the pod and whether it received the required variables.

Do not print an entire environment containing secrets. Inspect only the necessary non-secret fields.

### Step 3: generate or select a small batch of new data

Use a lab request, a record, or an appropriate check run. Keep the scope tight and avoid generating unnecessary load.

### Step 4: inspect each signal

| Signal | What to verify |
| --- | --- |
| Infrastructure metrics | Right host or container, right infrastructure tags |
| Application metrics | Metric name, service tags, and actual source metadata present |
| Logs | Service, environment, version, and processed attributes |
| Traces | Service, environment, version, and related attributes |
| Integration | Right source instance and instance tags |

### Step 5: record gaps and fix the right source

If traces lack version, inspect the tracer configuration and process before editing host tags. If an integration metric gets the wrong environment, check the instance and related tag sources.

After fixing, use new data to confirm. Historical data may still carry old tags; changing configuration does not automatically rewrite all previously sent data.

## 13. Thinking practice exercise

A node has tags `env:production` and `team:platform`. Running on the node is a staging `checkout-api` pod. The Deployment only has the version label in outer metadata; the pod template is missing version. The Java tracer inside the application has not been given `DD_ENV` or `DD_VERSION`. A remote Redis integration is also running on that Agent.

Design a plan to answer:

1. Which tag is describing too broad a scope or has an ambiguous meaning?
2. Where should checkout's environment and version be placed?
3. Why is the label on the Deployment insufficient to confirm the pod has version?
4. How do you supply the same context to the tracer without assuming it reads every label automatically?
5. Which tags are appropriate to distinguish the remote Redis from the host running the Agent?
6. Which signals will you check after the fix?
7. Which dynamic tags need consideration before adding them to custom metrics?

The exercise is complete when the shared host is separated from the workload environment, deployment data sources are unified, and tags are verified on each telemetry type.

## 14. Self-check

1. How does the tagged object differ from the component supplying the tag?
2. When can host tags misdescribe application data?
3. Why are Docker labels or Kubernetes labels not automatically tags on every metric, log, and span?
4. How do labels on a controller differ from labels on a pod template?
5. Why do multi-container pods require separate consideration of service and version?
6. Which source do integration instance tags describe, and which data do they not attach to automatically?
7. Why should you verify tag combination behavior rather than assuming a universal override order?
8. Does historical data automatically change tags when new configuration is deployed?
9. Which questions help control cardinality when mapping labels to tags?

Answer using a concrete data source and tag path. Properly scoped design helps Datadog connect signals more reliably and helps operators understand exactly what each data group represents.