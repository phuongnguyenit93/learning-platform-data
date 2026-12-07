# Distinguishing Cloud API Integration from the Host Agent

## 1. Learning Objectives

A cloud host can appear in Datadog through a cloud integration even without the Datadog Agent installed. That does not mean every process, filesystem, or OS-internal state is visible. Conversely, an Agent running on a VM does not automatically provide complete inventory, tags, and metrics for every cloud service in the account.

Cloud API integration and the Agent contribute two complementary views. Choosing how to collect data should start from these questions: what data does the provider supply, what needs to be observed inside the guest OS or application, and what latency and permissions does each path carry?

After this lesson, you can:

- Describe cloud account/subscription/project scope versus host/process scope.
- Distinguish the metric producer from the API, stream, or Agent transport path.
- Choose collection methods for VMs, managed services, containers, and serverless.
- Interpret differences in resolution, aggregation, and latency without prematurely concluding data is wrong.
- Correlate cloud resource identity with host and service tags.
- Verify coverage, avoid duplicate collection, and diagnose each path independently.

Examples use AWS, Azure, and Google Cloud to illustrate the model. Actual metric sets, permissions, cadences, and features must be confirmed against each specific integration, service, and configuration.

## 2. Two Observation Paths

```mermaid
flowchart TD
    RES[VMs and cloud services] --> PM[Provider monitoring and resource APIs]
    PM --> CI[Cloud integration or configured stream path]
    CI --> DD[Datadog]
    OS[Guest OS processes containers applications] --> AG[Datadog Agent and enabled integrations]
    AG --> DD
    APP[Application instrumentation] -->|Per APM architecture| AG
```

Cloud integration uses mechanisms to access provider monitoring/resource services according to granted permissions. The Agent runs within the supported OS or deployment environment, reading local sources or integration endpoints.

Datadog distinguishes integrations based on the Agent, authentication/crawler mechanisms, and application libraries. [Introduction to Integrations](https://docs.datadoghq.com/getting_started/integrations/).

The diagram does not include all log or serverless paths. Do not treat a cloud integration as an automatic tunnel reading every file inside a VM, or the Agent as a mirror of the entire cloud control plane.

## 3. Scope Comparison Table

| Criterion | Cloud API Integration | Host Agent |
|---|---|---|
| Primary access point | Provider monitoring/resource APIs per configuration | Guest OS and authorized integration sources |
| Management scope | Account, subscription, project, region, resource types | Hosts or workloads where the Agent is deployed |
| Typical data | Provider metrics, resource metadata/tags, and supported service data | System metrics, integrations, logs/processes/APM per features |
| Key prerequisites | Cloud identity, permissions, scopes, namespace/service selection | Agent/runtime support, local permissions, config, and delivery path |
| Managed resources | Observable via provider if supported by service | Cannot be arbitrarily installed on provider-managed OS |
| Non-cloud systems | Outside that cloud account integration scope | Can run on supported hosts outside the cloud |
| Resolution/latency | Depends on provider source and collection mechanism | Depends on collector/check/export and backend |
| Operations | Manage integration, credentials/roles, and collection scope | Install, upgrade, configure, and monitor Agent across fleet |

The table describes the primary model; it does not claim every integration uses only one mechanism. A setup may combine polling, streaming, forwarders, or automated instrumentation deployment.

What matters is mapping which paths are actually enabled rather than only noting “cloud connected.”

## 4. Provider View Differs from Guest View

A VM is both a cloud resource and a running guest OS. The provider knows the resource ID, instance type, provisioning state, and exposed platform metrics. The guest OS holds process tables, memory subsystems, mounts, and application state.

Example questions:

```text
Provider: Which account/region/type does the VM belong to?
Guest: Which process is consuming CPU?
Provider: What latency/IOPS metrics does the storage volume have?
Guest: Which filesystem mount is running out of inodes?
Application: Which request is slow and which dependency is involved?
```

Do not assume one layer holds full visibility into the other. Cloud volume metrics are not automatically equivalent to filesystem free bytes inside the VM. VM CPU does not tell you which Java method consumes CPU.

Runtime-appropriate APM or profiling is needed to look inside code; having the Agent installed does not mean those features are already configured.

## 5. The EC2 Memory Example

Standard EC2 metrics do not constitute a full guest memory/filesystem metric set. To obtain additional OS measurements, an appropriate data producer inside the guest or a service-supported mechanism is required.

AWS provides specific guidance to send memory/disk metrics from EC2 using the CloudWatch Agent. This illustrates that memory can reach CloudWatch via an in-guest component, not simply because the VM has default EC2 metrics. [Send memory metrics from EC2 to CloudWatch](https://repost.aws/knowledge-center/cloudwatch-memory-metrics-ec2).

With the Datadog Agent, system checks provide CPU, memory, filesystem, and I/O visibility per OS/configuration. Datadog's AWS integration documentation describes adding the Agent for deeper EC2 visibility. [Getting Started with AWS](https://docs.datadoghq.com/getting_started/integrations/aws/).

Do not conclude the cloud API can never have memory metrics. If an organization pushes custom guest metrics to the cloud monitoring service, the cloud integration can receive them when the corresponding path and namespace are supported and enabled.

## 6. Producer Differs from Transport Path

These two pipelines both pass through cloud monitoring but originate from different producers:

```text
Provider generates platform metric
    → cloud monitoring service
    → Datadog cloud integration

Agent or app generates metric in guest
    → cloud monitoring service
    → configured collection path to Datadog
```

The second pipeline does not become “Agentless in the system” just because the final hop uses an API. When investigating missing data, check both the in-guest producer and the downstream cloud path.

Name the source explicitly in the contract:

```text
Metric producer:
Namespace/provider service:
Export path:
Datadog intake point:
Unit and aggregation:
Tags/resource identity:
```

Also distinguish the Datadog Agent from provider agents or application SDKs. They may run side by side without sharing responsibilities, configs, or datasets.

## 7. Polling and Streaming in Cloud Integrations

Cloud metrics can be collected via polling APIs or delivered via provider/integration-supported streams. Choosing streaming does not automatically turn every metric into an instant OS measurement.

Separate three timings:

- The interval over which the provider measures/aggregates data.
- When the provider makes the metric available.
- When the collection path ingests and displays data in Datadog.

A per-minute aggregated metric remains a per-minute aggregation even if transported faster. A sparsely emitted metric gains no extra granularity simply by increasing query frequency.

For AWS, Datadog describes API polling and CloudWatch Metric Streams with different latencies and conditions; source services also have their own cadences. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

The Agent also has collection intervals, queues, and network delays. Never use “real-time” to promise data can never be delayed or lost under any conditions.

## 8. Resolution Differs from Latency

Suppose CPU is at 100% for 6 seconds, then 0% for 54 seconds. Under a simple model, the average across the minute is:

```text
(6 × 100 + 54 × 0) / 60 = 10%
```

A chart close to the workload may show a spike, whereas a one-minute average chart only shows 10%. Both can be accurate for their respective windows.

Maximum, Average, Sum, and other provider statistics are not interchangeable either. Sum of bytes over a period differs from bytes/second; you must divide by the proper duration if semantics require it and the integration does not already normalize it.

AWS describes basic/detailed EC2 monitoring with different periods. This is a concrete example of why source cadence must be understood before comparing. [Monitor EC2 using CloudWatch](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-cloudwatch.html).

When setting alerts, pick a source whose freshness and granularity meet the goal. An alert window much shorter than source latency can produce hard-to-explain results.

## 9. Cloud CPU and Agent CPU Should Not Be Summed

Consider two metric groups:

```text
aws.ec2.cpuutilization
system.cpu.user, system.cpu.system, and related OS states
```

They may refer to the same VM yet differ in measurement methods, states, normalization, periods, and aggregation. Do not add cloud CPU and guest CPU together to compute “total CPU,” as you may be measuring the same resource from two perspectives.

Before cross-checking:

1. Select the exact same VM/instance and time range.
2. Align units/denominators where possible.
3. Identify each source's statistic/rollup.
4. Inspect metadata, delay, and periods.
5. Compare trends or equivalent windows, noting remaining differences.

An instantaneous discrepancy is not automatically a bug. Conversely, if resource identity is wrong and the two graphs belong to two different VMs, all subsequent formula analysis is invalid.

Choose a primary source for each target monitor/dashboard, using the other source for deliberate cross-checking or supplementation.

## 10. Cloud Permissions and Host Permissions

| Permission Layer | What It Allows | What It Does Not Automatically Allow |
|---|---|---|
| Cloud integration role/identity | Reading cloud data per granted actions and scopes | Reading every file/process inside the guest |
| Agent OS/runtime permissions | Reading local sources and authorized endpoints | Viewing every cloud service in the account |
| Datadog API key | Sending data to an organization/site via key-based intake | Accessing cloud monitoring without a cloud identity |
| Integration credentials | Querying application databases/APIs per configuration | Arbitrary resource administration |

Do not make cloud account admin permissions the default prerequisite for metric collection. Policies/roles must match the integration and actually enabled features, including account/subscription/project scopes, regions, and services.

Similarly, do not copy cloud credentials onto every VM just so the Agent can send system metrics. Identify which component needs to call cloud APIs and which only needs a telemetry delivery path.

Manage credential lifecycles, rotation, and ownership. One working path does not prove the other path has a valid token or role.

## 11. Automatic Instrumentation Installation Is a Separate Feature

A cloud integration workflow may offer an option to deploy instrumentation onto eligible resources. In that case, the automation part may require different permissions from metric-only reading.

Distinguish three states:

```text
The account integration is connected.
Permissions or automation to install instrumentation are enabled.
The Agent/SDK is actually installed, running, and sending data on targets.
```

Do not treat connecting the integration as proof that every VM has the Agent. Likewise, do not claim a cloud integration can never assist Agent installation; read the specific feature selected.

When reviewing configuration, separate monitoring/resource read permissions from installation management permissions if the workflow includes both. Confirm impact on real resources before marking “installed” in a coverage report.

## 12. Azure and Google Cloud Also Need Source-Level Checks

Similar principles apply to Azure and Google Cloud, though without carrying over AWS IAM, resource scopes, or metric names directly.

| Platform | Scope to Confirm |
|---|---|
| AWS | Accounts, regions, services/namespaces, role, and polling/stream path |
| Azure | Tenant/subscriptions/resource scopes, identity/roles, and integrated services |
| Google Cloud | Projects/resources, identity/permissions, and enabled monitoring sources |

Datadog describes adding the Agent for deeper VM visibility on both [Azure](https://docs.datadoghq.com/getting_started/integrations/azure/) and [Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

There is no single permission checklist or fixed latency across all providers. Even concepts sharing names like CPU/memory still require checking metric definitions and producers.

In multi-cloud environments, standardize `service`/`env`/`team` at the organizational layer while preserving resource IDs and platform tags needed to avoid losing investigation capability.

## 13. Cloud Resource Identity and Host Aliases

A VM can have a display name, OS hostname, instance ID, account/project/subscription, and region/zone. Those values do not share the same uniqueness or lifecycle.

An identity contract should specify:

```text
Provider and account scope:
Resource ID:
Region/zone if applicable:
OS hostname or Agent host identity:
Aliases/metadata used for correlation:
Application service/env/version:
```

A display name like `web-01` can collide across two accounts or environments. Do not use it as a global unique key without other boundaries.

Datadog has resource matching/identification mechanisms per cloud integration and Agent metadata. Verify the result on a specific VM rather than just seeing two rows with similar names.

Do not set the same `DD_HOSTNAME` across all replicas to force data consolidation. Host identity describes an infrastructure entity; service identity describes a logical application that may run across many hosts.

## 14. Where Do Tags Come From?

There can be multiple sources:

- Provider resource tags/labels.
- Tags configured on the Agent.
- Deployment or container metadata.
- Tracer/SDK resource attributes.
- Pipeline processors and mapping rules.

A newly added cloud tag can take time to be fetched and attached to data. Do not treat a tag not appearing immediately as proof the Agent is broken or the VM belongs to another account.

Check key/value normalization and precedence or merging behavior per integration. If the cloud sets `env=prod` while the tracer sets `env=production`, the two sources are inconsistent even though both refer to the same environment.

Attach tags with bounded value sets to filter account/project, region, service, env, and team. Do not put user/request IDs onto every host/cloud metric dimension.

Cloud resource tags and application version do not necessarily share the same meaning either. One VM may run multiple services or releases depending on the deployment model.

## 15. Logs, Traces, and Profiling Have Separate Prerequisites

Cloud metrics integration does not automatically pull every log group, storage log, or application file into the same pipeline. Separate routing, forwarders, streams, subscriptions, or Agent log configurations may be required per source.

An installed Agent does not automatically instrument all code either. APM requires an appropriate SDK/tracer or instrumentation mechanism, context propagation, and an export path.

A provider offering a trace service or trace integration does not guarantee data is deep enough for every request/runtime. Sampling, semantics, and correlation capability must be verified.

Profiling or dynamic debugging has additional runtime/capability prerequisites. Do not mark those features complete just because a VM reports CPU metrics.

Build a matrix for the workload:

| Goal | Producer | Delivery Path | Verification Status |
|---|---|---|---|
| Provider resource metrics | Cloud service | Integration/stream | Unknown/verified |
| Guest system metrics | Agent or other guest producer | Corresponding pipeline | Unknown/verified |
| Logs | Specific source | Log path | Unknown/verified |
| APM | Application instrumentation | Trace pipeline | Unknown/verified |
| Profiling | Runtime profiler | Supported path | Unknown/verified |

## 16. Managed Databases and Managed Services

With a managed database, you typically cannot install an arbitrary host Agent onto the provider-managed OS. Cloud integrations can provide supported platform/service metrics.

If deeper visibility is needed, an external Agent or collector can run an integration connecting to the database according to supported features and permissions. Where the check runs differs from the database server itself.

Example:

```text
Cloud API: resource configuration and provider metrics.
Database integration: query/server figures exposed to the database check.
APM client spans: time the application waits on database calls.
```

The three sources have different boundaries. A 500 ms client span does not automatically mean the database spent 500 ms of CPU; pool wait, network, or other work may be included depending on instrumentation.

Do not attach the hostname of the VM running the check as if it were the database server. Keep target identity and scope clear when aggregating metrics.

## 17. Containers and Serverless

Containers on a VM still involve a host, runtime, and cgroups. Cloud APIs can report underlying node resources, while a container/node/managed-platform path is needed to observe usage per workload.

For serverless, you do not assume a user-managed host exists for VM-style Agent installation. Choose an SDK, extension, forwarder, sidecar, or platform integration according to the supported environment.

Questions to separate:

```text
What invocations, errors, throttling, or duration does the provider report?
What requests/dependencies/context does runtime instrumentation capture?
Which path do logs take?
Are there cold starts or environment lifecycle factors to examine?
Where is data sampled or aggregated?
```

Newer platforms or compute modes may have distinct compute models, so always confirm host access capabilities rather than applying one blanket rule to everything labeled serverless.

Do not fabricate fake hosts to make function metrics resemble VM metrics. Identify by function/service/version/resource fitting the actual model.

## 18. When Using Both Cloud Integration and the Agent

A combined architecture is often valuable:

- Cloud integration for inventory, provider tags, and required managed service metrics.
- Agent on managed hosts for guest/system/integration data.
- Application instrumentation for APM, log correlation, and profiling when needed.
- Dedicated serverless/container paths for workloads outside conventional host models.

Control duplicate collection and duplicate querying. Two metrics in different namespaces can both reflect CPU on one VM; do not add them. The same log forwarded via cloud and tailed by the Agent can create duplicate records without clear design.

Nor should you turn off the entire cloud integration just because the Agent is present: you might lose managed resources or necessary metadata. Choose scopes and primary sources by use case, not by a slogan that one tool replaces everything.

When switching paths, check which dashboards/monitors use which source and whether semantics stay consistent.

## 19. Verify Coverage with a Small Inventory

Prepare a small lab resource list or a clearly managed scope:

```text
VM A: cloud integration, no Datadog Agent yet.
VM B: cloud integration and Datadog Agent.
Managed service C: appropriate cloud integration.
Application on VM B: APM present or absent, explicitly noted.
```

Cross-check:

| Evidence | Must Answer |
|---|---|
| Cloud inventory | Right account/project/subscription and region? |
| Provider metrics | Which resources have data, which metrics, which timestamps? |
| Agent coverage | Which hosts actually have an Agent reporting? |
| Guest data | Are memory/filesystem/process metrics present per enabled features? |
| Identity | Are the cloud VM and Agent host linked properly? |
| App data | Are logs/traces configured separately with the right tags? |

Do not rely on a single icon or out-of-the-box dashboard as sole proof. Inspect the metric source for a specific resource and its data timestamps.

A VM with cloud metrics but no Agent may be right by design in an initial phase, yet it must be recorded as that coverage level rather than called full guest observability.

## 20. Scenario: VM Exists in Datadog but Has No Memory Metrics

An operations team sees an EC2 resource and cloud CPU, assuming the Agent is installed. When searching for RAM or filesystem metrics, expected metrics are missing.

Investigation steps:

1. Is the existing source cloud integration or the Agent?
2. Is any producer enabled for the target memory metric?
3. If using guest metrics via cloud, are namespace/permissions/filters configured properly?
4. If using the Datadog Agent, is the process/check running and sending to the right site?
5. Do host/resource identity and query scope match?

Do not grant full admin IAM to fix a missing guest producer. Do not install a second Agent if one already exists and the query simply filters the wrong host.

The conclusion should state the missing condition: producer, delivery path, permissions, or query. “Cloud integration broken” is overly broad if provider CPU continues working within scope.

## 21. Scenario: Two CPU Charts Differ

Cloud CPU shows a lower peak and lags behind guest CPU. Initially the team suspects one source calculates incorrectly.

Comparison may show the cloud metric is an Average over a long period, whereas the Agent displays a shorter window; the two graphs also use different query rollups.

Verification steps:

```text
Same resource ID/host and timeframe.
Same definition or documented state differences.
Same unit and normalization.
Same aggregation/window within source limits.
Account for provider and pipeline latency.
```

If differences persist after alignment, check specific metric definitions and sources. Do not apply a hardcoded multiplier just to make two lines overlap on one snapshot.

Choose the suitable source for short-latency alerts and the suitable source for provider/capacity tracking. Two goals may require two clearly labeled charts.

## 22. Troubleshooting, Cost, and Lab Exercise

| Symptom | Layer to Check |
|---|---|
| Missing a region/service | Integration scopes, service selection, permissions, and resource existence |
| Resources appear but metrics are missing | Provider publishing, metric namespace/filters, and monitoring permissions |
| Cloud data remains while guest data disappears | Agent lifecycle, checks, egress, and host identity |
| Agent data exists while cloud metadata is missing | Cloud role/credential, crawl/tag delay, and resource mapping |
| Logs do not arrive despite metrics existing | Separate log pipeline, selection, and source permissions |
| Increased delay across many resources | Provider cadence/API quota, stream/polling, and export health |
| Host split or mistakenly merged | Resource aliases/IDs, hostname override, and account scope |
| Duplicate data after adding a collection path | Overlapping producers/exporters/forwarders and aggregate queries |

Costs can arise at both the provider and Datadog: API calls, streaming, egress, custom metrics, or log/trace volumes depending on usage. Do not assume fewer Agents always lowers total cost, or enabling streaming has zero operational cost. Cross-check usage against active billing mechanisms; do not apply one fixed price across all organizations. [AWS Integration and CloudWatch FAQ](https://docs.datadoghq.com/integrations/guide/aws-integration-and-cloudwatch-faq/).

Mini lab exercise:

1. Pick one lab VM/resource and list available data from the cloud integration.
2. Record source, unit, cadence, tags, and observed delay.
3. If managed per lab goals, add the Agent via the platform workflow and verify new guest metrics.
4. Generate bounded activity to compare scopes and aggregations without exhausting resources.
5. Verify cloud/host identity and logs/APM if within configured scope.
6. Record which data is still missing and requires another producer/path.

Output template:

```text
Provider / account-project-subscription / region:
Resource ID and host identity:
Cloud integration method, scopes, and permissions:
Provider metric/unit/period/statistic:
Agent version/features and source metrics:
Are logs/APM/profiling configured separately:
Freshness and query window:
Verified tags and mappings:
Primary source for each dashboard/alert:
Duplicate/missing data and limitations:
Usage and costs to monitor:
```

## 23. Self-Check Questions

1. Does a VM appearing via cloud integration prove the Datadog Agent is running?
2. What two groups of questions do the provider view and guest view answer?
3. Does a memory metric arriving via a cloud API necessarily lack an in-guest producer?
4. What do polling/streaming change and what do they not change regarding source resolution?
5. Why can a 6-second CPU spike appear as a low Average over a one-minute window?
6. Does a cloud integration role automatically allow reading every file/process inside a VM?
7. Does an Agent API key replace the cloud identity used to read provider metrics?
8. How does automated instrumentation deployment via a cloud workflow differ from merely enabling metric integration?
9. Do a managed database and a VM running a remote check share the same host identity?
10. Why should cloud integration CPU and Agent CPU not be summed into one total?
11. Are logs/traces/profiling proven merely by a system CPU metric?
12. What evidence helps confirm a cloud resource and Agent host are linked properly?

Choose sources by the question, keep producers and transport paths explicit, and verify identity per resource. Cloud integration supplies context and provider data, the Agent adds guest visibility where supported, and application instrumentation explains behavior inside requests.