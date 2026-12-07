# Host Map, Host List, and Per-Host Data Scope

When a service slows down, an infrastructure map can help you quickly spot a standout host. However, a red hexagon only describes the signal used to color it; a row appearing in a list does not prove that the host has complete metrics, logs, and traces either. Proper investigation starts with identifying the host, understanding the data sources, and verifying the scope of each signal.

This lesson uses a group of lab machines running `orders-api` to guide you from the Host Map to the host list, open a host's details, and determine what is actually being observed. The goal is to use these views as operational evidence rather than inferring application health from colors or host counts.

## 1. What infrastructure object is a host?

In this lesson, a host is a physical or virtual machine that provides operating system resources. In Kubernetes, a worker node is typically the host, while pods and containers are entities running on that node. One service can run across multiple hosts; one host can run multiple services.

| Object | Example | Corresponding question |
| --- | --- | --- |
| Host | `lab-node-a` | Is this machine under CPU, memory, disk, or network pressure? |
| Container | An `orders-api` container | How are processes inside the container limits using resources? |
| Pod | A Deployment replica | Is the replica ready, restarting, or switching nodes? |
| Application service | `orders-api` | Are requests failing or slow across the whole service? |
| Cloud resource | A VM with a specific instance ID | What status and metrics is the provider reporting? |

Do not use these terms interchangeably. For example, plenty of available RAM on a node does not rule out a container hitting its memory limit. Low average node CPU does not rule out a blocked request, a slow dependency, or a CPU-throttled container.

The Host Map can display multiple entity types depending on the current configuration. Therefore, the first step is always to check which resource type is selected. If the map is drawing pods, the number of cells is not the number of machines.

## 2. Host list and Host Map serve two different perspectives

The host list is well suited for reading row by row, comparing columns, filtering configurations, and opening details. The Host Map helps you spot distributions, resource clusters sharing common characteristics, and objects that stand out from the group.

| Need | Reasonable starting point | Next step |
| --- | --- | --- |
| Find a known hostname | Host list | Open the panel, confirm aliases and data sources |
| Compare multiple hosts by CPU | Host Map or list with metric column | Check the metric, time window, and comparison group |
| Find hosts missing the Agent | Host list with source/configuration facets | Distinguish cloud-only from Agent failures |
| Spot an unusual group in the same zone | Host Map grouped by zone | Open a few hosts, compare timelines and workloads |
| List machines needing additional tags | Host list or saved view | Confirm tags are actually missing, then identify the tag management source |
| Explain slow requests | APM combined with host data | Keep the same time range, exact identity, and scope |

The two views are not two independent collection systems. They are perspectives on the data Datadog has already ingested and correlated. Switching to the map does not create missing metrics; adding a logs column does not enable log collection on a host.

According to current documentation, the Host List receives hosts from the Agent or cloud integrations and defaults to focusing on activity within the last 15 minutes. Datadog also notes not to use this list to estimate billable host counts. [Host List documentation](https://docs.datadoghq.com/infrastructure/list/).

## 3. Set scope before counting or comparing

Before reading any number, confirm:

```text
Datadog organization and site currently open
Resource type being displayed
Time range or active window of the view
Filters for environment, account/project, region, cluster, team
Options hiding objects with missing metrics or missing groups
Metric and aggregation in use
Access permissions of the viewer
```

For example, suppose the operations team expects 12 production VMs across two cloud accounts. A view filtered to one account and one region shows 5 rows. The first conclusion is "the current view has 5 hosts matching the filter", not "the system lost 7 machines".

If you need to assess coverage, you must have an expected inventory from an appropriate infrastructure management source. Datadog shows what it receives within the scope being viewed; it does not prove by itself that there are no VMs outside integration scope, outside access permissions, or not yet reporting.

A good investigation note might look like:

```text
Org: operations sandbox
Resource: Host
Scope: env:lab + one test project
Incident window: 09:00–09:20, UTC+7
Inventory viewed: current active window of the page
Goal: reconcile four expected VMs, not for billing calculation
```

Do not merge a past incident window and the currently active host list into a single fact. With autoscaling infrastructure, the set of hosts at two different times can differ even when all telemetry is collected properly.

## 4. Reading the Host Map as a visual query

Current Host Map documentation allows selecting a main resource and a secondary resource with a hierarchical relationship, using Fill by for coloring, Group by for grouping, and Filter to narrow the set of objects. Size by can be used when no secondary resource is configured. Suggested or saved queries help reopen a view. [Host Map documentation](https://docs.datadoghq.com/infrastructure/hostmap/).

An easy-to-explain learning configuration:

```text
Main resource: Host
Scope: lab machine group
Fill by: CPU usage or a specified CPU metric
Group by: environment, then zone or instance type
Secondary resource: unselected on the first pass
```

Then answer in order:

1. What object does each cell represent?
2. Which value determines the cell's color?
3. Is that value a single most recent point or aggregated over a window?
4. Does the color use a fixed scale or a dynamic data-driven scale?
5. Are objects missing values displayed or hidden?
6. Does opening that host show corresponding evidence?

If you change Fill by to error log count, the new color answers a question about logs collected within the query scope. It is no longer a CPU color. Read the title and configuration before interpreting a screenshot shared during an investigation.

A large cell does not automatically mean a host has more CPU, higher cost, or more requests. The meaning of cell area depends on Size by. If you do not note which metric drives size, someone receiving the screenshot may completely misread it.

## 5. Color is not monitor status

A red host on a CPU map does not necessarily have a monitor in Alert state. A monitor has its own query, threshold, evaluation window, missing data policy, and scope. The map may be using a different aggregation or color scale.

For example:

| Observation | Permitted conclusion | What still needs checking |
| --- | --- | --- |
| One cell is darker than others | The value used for coloring differs from the group in the current configuration | Exact metric, unit, scale, and number |
| High CPU in a window | High CPU utilization according to that metric | Is it normal for the workload, is there saturation, or are requests impacted? |
| A host has no metric color | No matching value for the current coloring configuration | Missing data, wrong filter, identity issue, or feature not enabled? |
| All cells are green | Displayed values fall in the green part of the palette | Is data complete, are there application errors or other signals? |

For dashboard widgets, Datadog lets you configure the palette and min/max bounds; custom color rules may apply. A map using an automatic scale differs from one fixed from 0 to 100 even with identical data. [Host Map Widget documentation](https://docs.datadoghq.com/dashboards/widgets/hostmap/).

When comparing two points in time, record both the scale and the aggregation. Two screenshots with the same color but different bounds do not prove identical load. Conversely, a color change when the scale changes does not prove a host just degraded.

Do not simply send a full-map screenshot saying "red node". Include the hostname, metric, value, time window, and comparison group so others can continue investigating.

## 6. Group by to form comparable groups

Group by arranges objects by a shared attribute; it does not automatically make them have the same capacity or workload. A group containing both 2 vCPU and 32 vCPU machines can be misleading when comparing CPU percentages alone.

A useful grouping sequence:

| Question | Grouping to try | Note |
| --- | --- | --- |
| Is the incident only in one environment? | `env` | The tag must be present on the displayed entity |
| Does one zone differ from the rest? | Zone then instance type | Rule out machine type differences before attributing to the zone |
| Does one cluster or node pool have an issue? | Cluster then node pool | Verify actual tags instead of guessing key names |
| Which team lacks operational ownership? | Team/owner per convention | An empty tag may be uncollected or unassigned |

Datadog supports using tags to filter and group infrastructure views. Pick keys that actually exist in your organization's data rather than copying a tag name from an example and waiting for it to appear. [Using tags guide](https://docs.datadoghq.com/getting_started/tagging/using_tags/).

For the new Host Map, the selector may show fields like `tags.<key>`, while other pages have different facets or syntax. Use the current page's autocomplete suggestions to build filters, then open an object to verify it actually matches the condition.

In a lab, change one grouping dimension at a time. If you simultaneously change environment, zone, metric, and time window, the new map makes it hard to determine which factor changed the result.

## 7. Using the host list to read row-level evidence

After spotting an outlier object, locate it in the host list. Read the hostname and identification fields first, then read the metrics.

The current list supports filters/facets, attribute, tag, or metric columns, and saved views. The host panel can show aliases, tags, metrics, containers, and enabled configuration/signal sections. Which sections appear depends on data and configured capabilities. [Host List documentation](https://docs.datadoghq.com/infrastructure/list/).

A practical column set should be small and serve a single question:

```text
Host name
Cloud/account or project
Environment
Zone/region
Telemetry source or Agent version if available
One or two relevant metrics
```

There is no need to add every column. A table that is too wide easily pushes hostname and scope off-screen, causing viewers to compare the wrong two objects.

If sorting by a metric, check for missing values. Do not assume an empty cell is 0 or let a row missing data turn into "the least utilized host". A machine without metrics should not be grouped into the same conclusion as a machine with a genuinely measured 0.

Saved views help reuse filters and column layouts; they do not replace documentation of expected hosts or collection policies. View names should describe the question, such as "Lab — cloud hosts needing Agent reconciliation", rather than vague names like "everything looks fine".

## 8. A host can appear through multiple sources

Two adjacent hosts may not have the same telemetry coverage:

| Observation source | Can provide | Should not assume |
| --- | --- | --- |
| Cloud integration | Metadata and metrics published by the cloud platform, per integration config | Agent is installed, application processes/logs are collected |
| Datadog Agent on host | System data and enabled checks/features | Every database, log file, and service is monitored |
| OpenTelemetry Collector | Data actually generated and sent by receivers/processors/exporters | Receiving traces alone means host CPU/memory exists |
| Technology-specific integration | Metrics or service checks of that technology | Data has the same latency, tags, and scope as OS metrics |

For example, a VM has a cloud logo and CPU from a cloud integration but no Agent info. That is evidence the VM is observed from the cloud; it is not yet a missing `system.*` error if the Agent or host metrics collection was never requested.

Conversely, a host with an Agent reporting still needs specific features checked. The Agent may send system metrics without having log collection, process collection, or application tracing enabled as required.

Default Agent checks provide platform-level system data; collecting other technologies requires appropriate integrations. Do not treat "Agent present" as proof that the entire stack is wired up. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

When comparing two CPU sources, do not merge them just because they share a hostname. Metric names, calculation methods, resolution, timestamps, and reporting intervals may differ. Choose one explicit source per chart and explain the rationale for comparing.

## 9. A host's data scope is a coverage matrix

Instead of writing "host onboarded", use a coverage matrix:

| Signal | Question to answer | Expected evidence |
| --- | --- | --- |
| Host identity | Which exact machine is this row? | Hostname, alias, cloud instance ID, and location |
| CPU/memory/disk/network | Are OS or expected cloud source measurements present? | Metric with exact name, tags, and timestamp |
| Integration metrics | Are Redis/database/web server metrics collected? | Running check and integration metrics |
| Container data | Are containers on the host visible accurately? | Container identity, uptime, and host correlation |
| Process data | Are processes visible as configured? | Process collection and required read permissions |
| Logs | Which logs are sent, stored, and queryable? | A record with valid source, timestamp, and identity |
| APM traces | Which requests are instrumented? | Trace/span with correct service and host correlation |
| Agent/Collector health | Is the collector functioning as expected? | Heartbeat, check status, appropriate diagnostics |

A row saying "logs: yes" is still not deep enough if the requirement is `orders-api` error logs. The host might only be sending system logs. Similarly, a trace tagged with a hostname does not guarantee coverage across every endpoint or every replica.

A useful scope description must also state limitations: "Host CPU and memory present; logs for one service present; application traces not yet collected." That phrasing tells the on-call engineer which signals can be used immediately and which need to be added.

Do not fill "no errors" into a cell that lacks data. Use "unconfirmed", "not configured", or "not applicable" with a clear reason.

## 10. Hostnames, aliases, and the risk of misattributing machines

A machine may be referred to by an OS hostname, a cloud instance ID, and aliases. An investigation must reconcile them to know which data belongs to the same resource, rather than counting every name string as a separate machine.

Two distinct errors to separate:

| Error | Visible consequence |
| --- | --- |
| One host recognized as two hosts | Cloud metrics and Agent metrics appear in two places, row count appears inflated |
| Two hosts improperly share the same identity | Data from two machines can be mixed together, hard to trace |

In AWS/Kubernetes, the Agent uses instance information to help match Agent and cloud integration data. If required metadata cannot be accessed, duplicate hosts can appear. Diagnose hostname/aliases before bulk-renaming manually. [Duplicate hosts troubleshooting on Kubernetes/AWS](https://docs.datadoghq.com/containers/troubleshooting/duplicate_hosts/).

Do not fix this by setting the same `DD_HOSTNAME` on every Agent pod. The goal is to identify each host accurately, not to shrink the cell count by merging distinct machines.

In the lab, pick a host and record:

```text
Display name in Datadog
OS hostname if accessible
Instance ID or infrastructure management ID
Existing aliases
Environment, account/project, region/zone
Host lifetime window
```

Only when those fields match should you use the host row as a pivot to logs, containers, or traces.

## 11. Host data differs from container and application data

A host may carry load from multiple workloads and system tasks. When you see CPU spike, the next step is finding what rose at the same time; do not automatically attribute all CPU to the service under investigation.

For example, host `lab-node-a` runs `orders-api`, a batch job, and a backup task. Slow requests at 09:12 coinciding with host CPU rising form a hypothesis. You need to inspect the corresponding containers/processes, batch schedule, disk or network, and request traces to evaluate that hypothesis.

```mermaid
flowchart TD
    A[Slow requests in a time window] --> B[Related service and replicas]
    B --> C[Container or process]
    C --> D[Host at the exact timestamp]
    D --> E[CPU, memory, disk, network]
    E --> F[Correlate timeline and other evidence]
```

The relationship "container is on host" also has a validity window. A pod may have been rescheduled after the incident. If you use the pod's current host to explain past data, you might inspect the wrong machine even though every service name is right.

A host looking healthy in CPU/memory does not prove dependencies are healthy. A request waiting on a database over the network can be slow while the host is nearly idle. Infrastructure is one layer of evidence in the investigation chain, not the final verdict for all application errors.

## 12. OpenTelemetry requires proper host metrics and identity

If the source is OpenTelemetry, distinguish three things:

1. The application generating application metrics/traces.
2. The collector reading operating system metrics.
3. Metadata identifying which host the metrics belong to.

A gateway Collector does not automatically read the CPU of every host sending traces to it. Host data must be collected where permissions and context for that host exist, and identity must be preserved through the pipeline.

Datadog recommends using host metrics collection for infrastructure experiences; correlating with traces requires the corresponding hostname of the underlying machine. If you already use the DDOT Collector alongside the Agent, avoid adding a duplicate host metrics collection path without verifying the need. [OTel Host Metrics documentation](https://docs.datadoghq.com/opentelemetry/integrations/host_metrics/).

One error to watch out for is data from multiple machines getting tagged with the gateway's hostname. When that happens, a single host can look overloaded or show an absurd number of workloads because source data was mislabeled.

For OTel host metadata, declaration and visibility depend on deployment and version. Especially at a gateway, do not automatically use the gateway's CPU/OS information as metadata for source hosts. [Infrastructure List Host Information documentation](https://docs.datadoghq.com/opentelemetry/mapping/host_metadata/).

During verification, compare a metric from a known host against the hostname in Datadog. Prove identity is correct before using host counts or per-host charts for operational decisions.

## 13. Time, freshness, and missing data

You must distinguish at least three timestamps:

| Timestamp | Meaning |
| --- | --- |
| Measurement/event time | When the system was measured or the event occurred |
| Backend ingestion time | When the collection pipeline delivered data to Datadog |
| User view time | When you are looking at the screen |

A host that has just appeared in the inventory may still lack a metric in the queried window. Cloud integrations, Agent metrics, and logs can also have different ingestion latencies. Therefore, read the timestamp of the specific signal rather than relying solely on the host name being present in the list.

For ephemeral infrastructure, terminated hosts may no longer appear in the current active view, yet historical metrics can still be queried by hostname/tags within the applicable retention window. Do not discard an earlier conclusion just because a machine left the active inventory. [Datadog documentation on infrastructure billing and historical data](https://docs.datadoghq.com/account_management/billing/).

When data is not visible, check in order:

```text
Correct org/site and resource type?
Does the filter exclude the host or tag you are looking for?
Correct time range and timezone?
Did the host already exist and run the workload during that window?
Does the source actually collect that metric/signal?
Is data arriving late or being dropped?
Does the data's identity match the opened host?
```

Do not treat missing intervals as zero when computing average utilization or comparing coverage. "0% CPU" and "no CPU data points" are two different observations requiring different handling in dashboards and monitors.

## 14. Separating Agent, host, and service health

These three layers are related but not identical:

| Layer | Example signal | What the signal does not prove |
| --- | --- | --- |
| Collector | Agent is still reporting | All checks succeed, logs and traces are complete |
| Operating system | CPU/memory/disk within thresholds of interest | Application returns correct results or dependencies are healthy |
| Application | Error rate/latency per request | Which host caused the issue, whether coverage across all requests is complete |

Datadog's Host monitor can track the `datadog.agent.up` service check to know whether the Agent is sending data. This checks observation continuity; it is not an HTTP health check of `orders-api`. [Host Monitor documentation](https://docs.datadoghq.com/monitors/types/host/).

For example, the Agent loses network connectivity to Datadog while the application continues serving customers. The host can lose visibility without the service experiencing downtime. Conversely, the Agent and CPU being normal while the application returns HTTP 500 is also entirely possible.

In addition, Agent infrastructure mode can proactively limit collected data. Before calling an empty metric cell an incident, verify the expected mode and configuration. Supported modes and versions must be checked against applicable documentation. [Configure Agent Infrastructure Modes documentation](https://docs.datadoghq.com/agent/configuration/infrastructure-modes/).

A good status note is: "Agent is reporting; CPU user metric has data up to 09:20; application logs unconfirmed; service has errors in APM." This format reports each piece of evidence instead of lumping everything under a "host healthy" label.

## 15. Lab: reconciling four expected hosts

Assume the lab has four VMs controlled by the team. The data below is a hypothetical scenario for practicing reasoning, not Datadog default values:

| Expected host | Observed in Datadog | Initial conclusion |
| --- | --- | --- |
| `lab-node-a` | Agent and cloud data; has CPU user, has application logs | At least two data sources present, need to confirm identity matched properly |
| `lab-node-b` | Agent metrics; CPU user stands out compared to same machine type | Candidate for CPU investigation, root cause not yet determined |
| `lab-node-c` | Cloud data; no Agent evidence yet | Verify whether planned as cloud-only or missing Agent deployment |
| `lab-node-d` | Not found in current view | Check filters, time range, integration sources, and machine lifecycle |

Practice following these steps:

1. Open the host list in the lab org/site, clear extra filters, and record the scope.
2. Search for each expected host, open the panel to reconcile IDs and aliases.
3. Add the minimal columns needed to compare sources for the same metric.
4. Open the Host Map with main resource as Host and the same scope.
5. Use the identified CPU metric for Fill by, group by machine type or zone.
6. Select `lab-node-b`, record concrete numbers rather than just color.
7. Open per-host metrics and inspect the timeline around the time of interest.
8. Cross-check workloads/containers/processes if that data is enabled.
9. Build a coverage matrix, noting what is not yet observed.

In Metrics Explorer, an illustrative query for the test host's CPU user is:

```text
avg:system.cpu.user{env:lab,host:lab-node-b} by {host}
```

Only use this after confirming that the metric and these tags actually exist in your data. `system.cpu.user` describes the CPU portion in user mode; it does not by itself represent all CPU states or all kinds of saturation. Querying by host helps cross-check a specific signal; do not swap in a different metric while keeping the same conclusion.

Note both the time aggregation and the displayed resolution. A brief spike can be smoothed out in a long window; a high average also means something different from a high value at a single point.

## 16. Note template so others can continue the investigation

A concise record should contain:

```text
Question: Why does one machine in a group of same-type hosts stand out?
Scope: org/site, env, account/project, region/zone, resource type
Host: display name + reconciled ID/aliases
Time window: start, end, and timezone
Source: Agent/cloud/OTel, along with required version or mode
Metric: name, unit, filter, aggregation, and freshness
Comparison: which machine group, why that group is equivalent
Additional data: container/process/logs/traces present and missing
Observation: what is directly seen in the data
Hypothesis: cause that needs verification
Next step: what evidence can confirm or refute the hypothesis
```

Example observation: "Between 09:10–09:15 UTC+7, `lab-node-b` CPU user is higher than three hosts of the same instance type; Agent is still sending data. No process data is available for that window."

Example hypothesis: "A batch job may be consuming CPU on this machine." This is not yet a conclusion. The next step could be checking job schedules, container metrics, or operational logs in the same window.

Separating observations from hypotheses avoids an investigation loop where everyone simply repeats "red node" and resizes resources before knowing where the problem lies.

## 17. Common mistakes and lab completion criteria

| Common mistake | Better approach |
| --- | --- |
| Counting map cells to get total system host count | Confirm resource type, scope, time window, and expected inventory |
| Host appears means Agent is installed | Check telemetry source and Agent evidence |
| An empty column means value 0 | Check missing data and collection scope |
| Red cell means monitor Alert | Open metric/monitor and check query and time window |
| Low CPU means application is healthy | Check requests, dependencies, and other resources |
| Same hostname guarantees same machine | Reconcile aliases, instance ID, and lifecycle |
| Host count increased means more VMs added | Check duplicate identity and filters first |
| Host metric is exclusively the service's metric | Drill down to container/process and check workloads |
| Host logs present means application logs present | Check source/service and specific records |
| Pod's current host explains all historical data | Confirm which host the pod was on at the incident time |
| Agent reporting means all features are enabled | Check mode, individual checks, and each needed signal |
| Current view is the billing list | Use proper usage/billing reports for that purpose |

The lab is complete when you can open the right host from the map or list, explain why the host appears, confirm its identity, read a metric over time, and clearly describe the available telemetry. You also need to point out at least one limitation of the current data and the next step to test an operational hypothesis.

A useful outcome is not a map screenshot with many cells. It is the ability to answer accurately: which host you are looking at, within what scope, observed through which source, and how far the available evidence lets you conclude.