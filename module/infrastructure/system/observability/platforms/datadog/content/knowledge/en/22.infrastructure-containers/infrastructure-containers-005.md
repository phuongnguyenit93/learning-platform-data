# Collecting Container Metrics and Metadata

## 1. Learning Objectives

A container using high CPU only becomes useful operational information when you know which service it belongs to, which version it runs, which node hosts it, and what resource limits apply. Metrics show utilization; metadata ties those measurements to actual workloads and lifecycles.

The two parts can break independently. The Agent may see container names while failing to read cgroup measurements. Conversely, CPU metrics may reach Datadog without a `service` tag, making correlation with traces difficult.

After this lesson, you will be able to:

- Describe sources of container metrics, metadata, and how the Agent combines them.
- Choose an appropriate collection topology for Docker, containerd, Kubernetes, or managed environments.
- Verify the runtime socket, host views, cgroups, and required permissions.
- Configure service/env/version along with scoped label-to-tag mappings.
- Distinguish container usage, limits, lifecycle, and application data.
- Verify with two workloads, a small load change, and a planned restart.

Installation examples focus on Linux Docker Engine to keep scope clear. Windows, rootless runtimes, Docker Desktop, Kubernetes, and serverless require dedicated compatibility guides. Do not apply identical mounts, sockets, or permissions across all platforms.

## 2. Two data streams meet at container identity

```mermaid
flowchart LR
    A[Runtime and lifecycle information] --> M[Metadata: ID image labels status]
    B[Kernel cgroup and resource sources] --> R[Metrics: CPU memory I/O network]
    M --> C[Agent identifies container]
    R --> C
    C --> D[Attaches tags and sends data]
    D --> E[Datadog: filter workloads and investigate]
```

This diagram is a conceptual model. Actual sources may include runtime APIs, cgroups, kubelet, or other platform components depending on the integration.

Container ID is a key identifier for a specific instance lifetime. However, service name should stay stable across container replacements. Using both layers together lets you view overall service health while investigating an individual anomalous instance.

Do not use the Agent's container name as the hostname for all application data. The Agent is the collector; workloads are the observed entities. They may share a host, yet they are neither the same container nor the same service.

## 3. Metrics, metadata, and lifecycle are distinct

| Data type | Examples | Role |
|---|---|---|
| Usage metrics | CPU, memory, read/write, network | Resource consumption |
| Limits/config | CPU quota, memory limit | Denominator and constraint conditions |
| Identifying metadata | Container ID, image, pod/node, service | Linking measurements to entities |
| Labels/tags | Env, team, version, workload | Filtering, group-by, ownership |
| Lifecycle | Start, stop, restart, exit, OOM if present | Explaining appearance, missing data, or resets |
| Application telemetry | Request latency, errors, traces, logs | Impact and internal application behavior |

Having metadata does not prove full usage is collected. Having container usage does not automatically produce HTTP traces or application logs. Each source needs separate configuration and verification.

An image tag is not always a reliable artifact version either: `latest` can point to changing contents. Service version should be managed according to the software actually running.

## 4. Choosing where to place the collector

| Environment | Design point to determine |
|---|---|
| Docker Engine on host | Does the Agent see the right runtime and host resources? |
| containerd or other runtime | Do integration and endpoint/runtime namespace match? |
| Kubernetes | Collect usage per node and fetch cluster metadata/state per supported architecture |
| Docker Desktop | Which Linux VM or virtualization layer actually runs containers? |
| Rootless runtime | How do sockets, permissions, and cgroup visibility differ from rootful? |
| Unmanaged host environments | Use supported platform/sidecar/task integrations; what coverage is missing? |

Do not install an Agent inside every application container out of habit to re-measure the same host. Choose a topology with clear ownership and scope.

In Kubernetes, cluster-level components and node-level components serve different roles. Seeing Deployment metadata does not mean you have usage for every container. Collecting resource state such as replica counts or configured limits also differs from measuring actual utilization.

A sidecar model may fit certain platforms, yet it cannot automatically see all sibling containers without platform-supported mechanisms.

## 5. Runtime and kernel access prerequisites

Before starting, record:

```text
OS, runtime, and version:
Cgroup v1 or v2 if relevant:
Agent version and installation type:
Actual runtime socket/endpoint:
Host proc/cgroup views to read:
Agent namespace:
Environment permissions and policies:
Path to send to the right Datadog site:
```

On Linux, cgroups provide information related to process groups and resources; layouts differ between v1 and v2. Runtime metrics do not come solely from container names. [Docker Runtime Metrics](https://docs.docker.com/engine/containers/runmetrics/).

If the Agent sees only its own filesystem, a `/proc` or cgroup path inside the container may not represent the entire host. If the socket points to the wrong daemon, the container list may not be the workload you are investigating.

Do not fix this by granting all permissions or enabling privileged mode everywhere. Identify which source is missing, then use a supported deployment method with the necessary scope.

## 6. Example Agent startup for a Linux Docker lab

The following shell example assumes `DD_SITE`, `DD_API_KEY`, and `DD_AGENT_IMAGE` are provided to the execution environment. `DD_AGENT_IMAGE` must be an official Datadog Agent image of a chosen compatible version. Never put real keys into command docs or source code.

```sh
docker run --detach \
  --name dd-agent-lab \
  --env DD_SITE \
  --env DD_API_KEY \
  --pid=host \
  --cgroupns=host \
  --mount type=bind,source=/proc,target=/host/proc,readonly \
  --mount type=bind,source=/sys/fs/cgroup,target=/host/sys/fs/cgroup,readonly \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  "$DD_AGENT_IMAGE"
```

The host PID/cgroup views and mounts in this example serve the containerized Agent model on Linux Docker Engine. Check the standard installation for your platform at [Datadog Docker Agent](https://docs.datadoghq.com/containers/docker/) before use. This is not yet a configuration enabling all logs, APM, or application integrations.

Bind mounting the socket read-only does not turn the Docker API into a read-only API. Runtime socket access must be managed per environment policies; when using a proxy or alternative path, preserve the required collection operations. [Docker socket access](https://docs.datadoghq.com/security/default_rules/j9z-sms-f3m/).

In a lab, the Agent name must be unused. If an Agent already manages the host, look into extending the existing configuration rather than running a duplicate collector.

## 7. Verifying the Agent sees the right containers

After the collector runs, collect evidence in order:

1. Agent connects to the intended runtime.
2. Container list includes the target workloads.
3. Container identity maps to resource measurements.
4. Metadata/tags match the workload.
5. Data is sent and queryable in Datadog.

Use Agent status, corresponding checks/integrations, and supported diagnostics. Do not rely solely on a generic health check.

Some read commands for a Docker lab, when permitted on that daemon:

```sh
docker ps --no-trunc
docker stats --no-stream <CONTAINER_ID>
docker exec dd-agent-lab agent status
```

This is a starting point for comparison, not complete verification. `docker stats` and Datadog can differ in windows, memory formulas, or CPU normalization. Do not demand that two instantaneous values match identically before understanding semantics.

Avoid dumping unfiltered `docker inspect` output and sharing it; environment variables and metadata may hold data unnecessary for investigation. Select only the identity/label fields you need to check.

## 8. Metric names and units

Namespaces may include `container.*`, `docker.*`, or `containerd.*` depending on the source. Do not rename a metric in a query and assume units remain unchanged.

Examples from container integration data:

| Metric | Unit/meaning to verify |
|---|---|
| `container.cpu.usage` | CPU usage, nanocores |
| `container.cpu.limit` | CPU limit, nanocores |
| `container.memory.usage` | Total memory usage per source, bytes |
| `container.memory.limit` | Memory limit, bytes |
| `container.memory.rss` | RSS per source, bytes |
| `container.uptime` | Time since container started, seconds |

The full list along with platform/configuration conditions is at [Container data collected](https://docs.datadoghq.com/containers/docker/data_collected/).

Some additional measurements require separate configuration or exist only on specific runtimes/OSes. Missing metrics may mean missing visibility, no activity, or unsupported features; distinguish those cases.

## 9. Pairing usage with the right container limit

If CPU usage is 1.2 cores and the limit equals 2 cores:

```text
Usage/limit = 1.2 / 2 = 60%
```

Both numerator and denominator must belong to the same container, time, and unit. Do not divide one container's usage by total host CPU and call it remaining limit headroom.

Similarly for memory, pick usage matching the question and understand which components cgroup/runtime counts. RSS, working set, cache, and total usage are not independent quantities to sum arbitrarily.

If no finite limit is set or the source provides no reliable limit, a usage/limit ratio may be meaningless. Display that state explicitly rather than defaulting to zero or a very large number as real headroom.

A Kubernetes request is not automatically a limit. State data on requests/limits helps explain configuration, while usage requires appropriate node/runtime measurement sources.

## 10. Designing identity before adding tags

An example contract:

```text
Service: checkout-api
Env: staging
Version: checkout-42
Team: commerce
Container ID: identity of a single run
Image: deployed artifact
Host/node: where the container actually runs
```

Service remains stable across restarts, whereas container ID changes when the instance is recreated. Version must match the artifact; do not use container ID as version.

Image name is useful for filtering components, yet one image can serve multiple roles. Container name may include replica suffixes or orchestrator-generated names. Do not use it in place of logical service if the goal is aggregating across replicas.

Host tags and container tags also have different scopes. A host running multiple services should not receive a global `service` tag that causes every container to carry the wrong service.

## 11. Unified service tagging in Docker

For applications using the corresponding mechanisms, standard labels and tracer configs can share the same service/env/version. Example application service snippet in Compose:

```yaml
services:
  checkout:
    image: registry.example.test/checkout:checkout-42
    labels:
      com.datadoghq.tags.env: staging
      com.datadoghq.tags.service: checkout-api
      com.datadoghq.tags.version: checkout-42
      com.example.team: commerce
    environment:
      DD_ENV: staging
      DD_SERVICE: checkout-api
      DD_VERSION: checkout-42
```

This is an identity illustration fragment, not a complete runnable Compose file; the image address is an example. Labels serve metadata the Agent can read, while application env variables serve components inside the process that support them. They do not automatically load a tracer or enable logs.

Datadog recommends pairing container labels with `env`, `service`, and `version` configuration to unify telemetry. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Source values from a single reliable deployment source to avoid a new label version paired with an old tracer version. Verify actual ingested data, not only the manifest.

## 12. Extracting custom labels as tags

For example, a label `com.example.team=commerce` should not be assumed to produce a `team:commerce` tag merely because it exists in the runtime.

You can declare the mapping in Agent config per supported mechanisms:

```yaml
container_labels_as_tags:
  com.example.team: team
```

Or provide the corresponding environment variable to the Agent, for example an Agent container config fragment:

```yaml
environment:
  DD_CONTAINER_LABELS_AS_TAGS: '{"com.example.team":"team"}'
```

The mapping specifies source key and target tag key; it does not assign a team value to an application container. The application or deployment system still needs to attach the source label. [Docker Tag Extraction](https://docs.datadoghq.com/containers/docker/tag/).

Do not set the mapping variable only inside the application container and expect the Agent to pick up that configuration. Separate collector configuration from metadata on the observed object.

Keep the label list purposeful. Extracting all labels or environment variables can inject volatile values and unnecessary data into telemetry.

## 13. Kubernetes: workload labels and Pod templates

In Kubernetes, metadata must be placed on the right resource. A Deployment label does not guarantee child Pod data inherits every label the way you expect.

Abbreviated example of label placement:

```yaml
metadata:
  labels:
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: checkout-42
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: checkout-42
        example.com/team: commerce
```

This is a fragment inside a workload with a Pod template, not a full manifest. You still need application/tracer configuration with matching value sources or supported injection mechanisms; having labels alone does not guarantee the tracer is loaded.

Tag extraction for Pods, namespaces, or other resources has its own schema, version, and scope. Configuring extraction only on Deployments should not be interpreted as giving all Pod metrics/logs that tag. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

For multi-container Pods, determine Pod-level versus container-level tags. A sidecar does not necessarily belong to the same logical service as the main application.

## 14. Multi-level metadata and conflicting values

The following may coexist:

```text
Global Agent tags.
Host/cloud tags.
Namespace or Pod metadata.
Container labels/environment.
Tracer or application configuration.
```

If one layer sets `env=production` and another sets `env=staging`, do not assume one value always cleanly overrides the other. Depending on the mechanism, multiple values or inconsistencies across signals may appear.

For each important key, determine:

- The authoritative source.
- Whether the value applies to host or workload.
- Whether it is set at a higher level.
- How missing or conflicting values are handled.
- Verification evidence in ingested data.

Do not fix issues by adding `service` everywhere. That can leave a container with multiple service tags and make queries hard to interpret.

## 15. Cardinality: inventory differs from metric dimensions

An inventory UI may display container IDs and Pod names, yet that does not mean every metric is split by all those identities by default.

Cardinality levels and attached tags can differ across check metrics, orchestrator data, and other sources. Choose based on the question: viewing service totals, distinguishing workloads, or drilling down to an instance.

Illustrative potential model:

```text
10 services × 3 envs × 2 versions = 60 combinations
If each combination has 20 containers: up to 1,200 instance groups
```

This is an illustration, not an actual series count or bill. Many other metrics and tag combinations also affect results.

Do not turn request IDs, user IDs, timestamps, or full environment dumps into tags on every container metric. Those values are rarely needed for resource aggregation and can contain sensitive data.

A tag useful for drill-down does not have to appear on every measurement. Document which metrics carry required dimensions before building dashboards or alerts.

## 16. Lifecycle and short-lived containers

Containers can be very short-lived. If the collection interval is longer than the lifecycle or workload burst, periodic metrics may miss peak usage or even lack a stable time series.

Metadata and lifecycle events help explain this, yet you should not assume every runtime supplies identical events and retention. Verify actual collection pipeline capabilities.

After a restart or recreation:

- Container ID can change.
- Uptime resets.
- Source counters may reset.
- Logical name or service remains.
- Version may or may not change depending on deployment.

Do not treat a stopped old series as zero usage. Nor should you automatically treat a vanished container as an incident if the workload just completed validly. Alerts and no-data settings must understand application lifecycles.

For short jobs, you may need business metrics, job status, or dedicated logs/traces to confirm outcomes alongside container usage.

## 17. Filters and collection scope

Collectors can have include/exclude rules by container, image, or other sources. Filters for metrics, logs, inventory, or Autodiscovery do not always share the same scope.

If a container is missing, ask:

```text
Does the runtime list it?
Does the Agent identify it accurately?
Was it excluded by global or per-signal filters?
Does the integration/check apply?
Did it stay alive long enough in the viewed window?
Is the query filtering the wrong service/env/version?
```

Do not turn on full log collection or raise cardinality just to fix a missing CPU metric. Pick the right layer first.

After changing filters, test both containers that should be collected and containers expected to remain excluded. Checking only a positive case can unintentionally widen data scope.

## 18. Correlating with logs and traces

Container metrics help pinpoint resources, yet APM and logs need separate collection paths:

- Tracer/instrumentation must be loaded to generate spans.
- The application must send to an endpoint matching the topology.
- Logs need a collector/parser and required configuration.
- Service/env/version must align across sources.
- Trace/span ID correlation needs proper context and mapping.

Container name or same host is not enough to link a log to a specific request. Conversely, matching service/env/version helps filter workload groups without proving all container CPU belongs to the open trace.

Place the API key on the component designed to send to Datadog. Applications sending traces or metrics to the Agent do not automatically require copying the key into all application containers.

If using OpenTelemetry, check resource attributes and mapping rules. Container labels do not automatically replace all application resource configurations or other export paths.

## 19. Two-container verification exercise

Prepare two synthetic workloads with small load limits:

```text
A: checkout-api / staging / checkout-42 / team commerce
B: payment-api  / staging / payment-18  / team payments
```

Sharing a host while differing in service/version/team helps detect overly broad tag assignment.

Verify step by step:

1. Runtime lists both containers and their identities accurately.
2. Agent recognizes both.
3. CPU/memory metrics exist per container or designed group.
4. Labels/tags from A do not leak onto B.
5. Both correlate to the underlying host/node rather than the Agent container's logical host.
6. Generate bounded work in A; confirm only the matching metric set reflects the change.
7. Restart or recreate A per lab plan; observe identity/uptime/counters alongside stable service tag.
8. Verify queries and lifecycle do not mistakenly merge two lifetimes or treat missing data as zero.

You do not need to push CPU, memory, or I/O to limits to meet the goal. This exercise tests collection mechanics and identity; saturation testing is a different goal requiring separate design.

## 20. Comparing measurements without demanding exact matches

A `docker stats` snapshot and a Datadog point can differ due to:

- Sampling timestamps and rate windows.
- CPU units in cores, percentages, or nanocores.
- How cache is subtracted or memory working set is defined.
- Cgroup/runtime version.
- Selected process/container not sharing the exact identity.
- Query averaging or summing across multiple replicas.

First align scope, units, and appropriate time windows. Then compare trends and representative values rather than expecting an instant byte-for-byte snapshot match.

For instance, 1,000,000,000 nanocores equals one core in units. Yet to express it as a percentage of limit, you still need the exact container's limit. A percentage `docker.cpu.*` chart should not be divided directly by `container.cpu.limit` in nanocores.

If discrepancies remain after alignment, check integration semantics and source data. Do not tweak figures with arbitrary multipliers just to make two screens match.

## 21. Common troubleshooting table

| Symptom | First check |
|---|---|
| No containers visible | Runtime endpoint, socket, permissions, and actual runtime |
| Inventory exists but missing usage | Cgroup/proc visibility, namespaces, and integration support |
| Only Agent resources visible | Host mounts, namespaces, and process scope being read |
| Container present but missing service | Labels/UST, tag extraction, and identity sources |
| Custom label in runtime but no tag | Agent mapping, tag keys, and source cardinality |
| Metrics exist but no logs/traces | Separate pipelines, instrumentation, and endpoints |
| All containers share wrong service | Global tags or overly broad override config |
| Wrong host association | Host detection, topology, and platform metadata |
| Charts drop/jump after restart | Lifecycle, new identity, counter resets, and queries |
| Only one node missing | Inconsistent Agent/runtime/configuration or permissions |
| Containerd missing via Docker socket | Use matching runtime integration and endpoint |
| Short jobs have little data | Collection interval, lifecycle, and job outcome sources |

Locate the last step with verified evidence and proceed from there. An Agent successfully sending data does not by itself prove it sees all containers or attaches the right metadata.

## 22. Collection record template

```text
Environment:
OS / runtime / cgroup:
Agent version and install type:
Topology and config source:
Runtime endpoint / host views / namespace:

Workload:
Container identity and image:
Host/node:
Service / env / version:
Labels/environment source:
Custom label → tag mapping:
Filters and cardinality:

Evidence:
Runtime inventory:
Agent recognition:
CPU/memory metrics with units:
Are limits and ratios meaningful:
Actual ingested metadata/tags:
Two-workload verification:
Restart/lifecycle/counter resets:
Logs/traces if in scope:

Operations:
Agent CPU/memory:
Data volume and dimensions:
Where permissions/secrets are managed:
Unsupported metrics or platforms:
Remaining follow-up items:
```

This template separates measurement readability from metadata quality, avoiding declaring completion just because a container name appeared.

## 23. Self-check questions

1. What two roles do runtime metadata and cgroup metrics play?
2. Why does having a container name in inventory not prove usage metrics exist?
3. Does an Agent container reading its own `/proc` always represent the host?
4. Can Docker socket, containerd endpoint, and rootless runtime share the exact same config without verification?
5. Does a read-only socket bind mount make every Docker API call read-only?
6. How should service name, version, and container ID behave across restarts/deployments?
7. How do standard labels and application tracer variables complement each other?
8. Should label-to-tag mapping be placed on the Agent or only in the application container?
9. Does a Deployment label automatically guarantee Pod metrics receive every tag?
10. Why is a container ID in inventory not necessarily a dimension on every metric?
11. Which tagging errors does running two containers with different services help catch?
12. When `docker stats` and Datadog differ, what factors should you align first?

Confirm both parts: measurements come from the right container and metadata accurately describes that workload. Once identity, units, limits, and lifecycles are clear, container metrics can connect with logs and traces to explain application impact.