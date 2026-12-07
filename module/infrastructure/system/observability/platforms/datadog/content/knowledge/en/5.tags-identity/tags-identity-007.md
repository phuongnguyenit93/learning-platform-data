# Conventions for Team, Region, Cluster, and Namespace

As services and environments grow, basic identity tags need organizational and deployment-location context. `team` tells you who is responsible; `region` locates the geographic/cloud region; `cluster` and `namespace` identify the workload execution scope on an orchestration platform.

These dimensions are used in dashboards, investigations, notification routing, and usage reporting. They are reliable only when each key has a clear meaning, values come from appropriate sources, and data is verified after entering Datadog.

This lesson presents a set of conventions adaptable to an organization. For Kubernetes, Datadog typically provides tags such as `kube_cluster_name` and `kube_namespace` in corresponding deployments. Use the actual keys present on the data, preserving accurate meaning instead of creating arbitrary duplicates just because documentation refers generically to cluster or namespace.

## 1. Four dimensions answering four different questions

| Dimension | Key question | Example value | Should not be used instead of |
| --- | --- | --- | --- |
| Team | Which team is responsible under the chosen convention? | `checkout` | An individual's name or full participant list |
| Region | Where is the data source/workload located? | `ap-southeast-1` | Environment, availability zone, or user location |
| Cluster | Which deployment cluster does the workload belong to? | `commerce-prod-ap-southeast-1-01` | Service name or node name |
| Namespace | Which namespace scope within the cluster? | `checkout` | Organization-wide unique identity |

Combined with `service`, `env`, and `version`, they form context to ask: which service, running in which environment, which version, owned by which team, and in which resource scope?

```text
service:checkout-api
env:prod
version:release-42
team:checkout
region:ap-southeast-1
kube_cluster_name:commerce-prod-ap-southeast-1-01
kube_namespace:checkout
```

This is an illustrative tag set for a Kubernetes workload. Not every signal carries all of these dimensions, and not every source needs them.

## 2. Defining a contract for each key

A tag convention needs more than a list of key names. Record:

1. Exact meaning of the dimension.
2. Data types or resources to which it applies.
3. Authoritative source of values.
4. Allowed value set or naming rules.
5. Owner and change process.
6. How to check for missing, wrong, or conflicting values.
7. Dependent objects such as queries, monitors, or reports.

Example design specification:

```yaml
tag_contract:
  team:
    meaning: primary_operational_owner_of_workload
    source: service_catalog_or_deployment_metadata
    example: checkout
  region:
    meaning: deployment_region_of_observed_source
    source: trusted_platform_metadata
    example: ap-southeast-1
  cluster_dimension:
    datadog_key: kube_cluster_name
    meaning: kubernetes_cluster_identity
  namespace_dimension:
    datadog_key: kube_namespace
    meaning: namespace_of_observed_workload
```

This is not an Agent configuration schema. It expresses intent for deployment tools and participating teams to implement together.

### One meaning per key

If `team` sometimes means the development team, sometimes the on-call team, and sometimes the cost center, team-based reports become hard to interpret. Separate dimensions may be needed if the organization genuinely has multiple distinct roles.

Similarly, `region` should not hold a data-center name in one source while holding a customer-group code in another. Similar names do not make two concepts the same dimension.

## 3. Team convention: identifying the right responsible party

### 3.1. Choosing the primary ownership role

A common convention for application data is:

```text
team = primary operational owner of the workload
```

Values should be stable team identifiers such as `checkout` or `platform-runtime`. Avoid personal emails or the name of the person on call that week, because people and schedules rotate faster than service identity.

Tags can help locate the team, but they do not automatically update on-call schedules or send alerts. Routing paths must be configured via the corresponding mechanisms.

### 3.2. Distinguishing application owner from infrastructure owner

A Kubernetes node can serve workloads from multiple teams. Tagging all node data with `team:checkout` just because one checkout Pod runs there misrepresents the scope.

You can use a convention such as:

| Source | Appropriate ownership context |
| --- | --- |
| Checkout logs/spans/metrics | `team:checkout` when the source accurately identifies the workload |
| Shared node management data | A dimension like `infra_team:platform-runtime` if that is the chosen meaning |
| Shared platform data | Platform owner according to the organization's schema |

You do not have to use the exact key `infra_team`; what matters is not mixing two roles under one ambiguous meaning.

### 3.3. Sources for team

The authoritative source can be a service catalog, deployment template, or team-managed metadata. For example, a Pod has the label:

```yaml
example.com/team: checkout
```

The Agent can map the label to a tag through supported capabilities. Labels on a namespace or another object require appropriate collection/mapping mechanisms; they do not automatically become labels on every Pod.

If the same service is configured by multiple pipelines, those pipelines should draw ownership data from the same source. Avoid one place pulling the current team name while another keeps a stale value in a static file.

### 3.4. When ownership changes

Transferring a service from one team to another can affect:

- Notification destinations.
- Team dashboards and service lists.
- Usage or cost-allocation reports.
- Permissions or policies using team as a scope when supported.
- Incident runbooks.

Record the effective timestamp and how historical data should be read. Stored data may still carry the old team tag. Do not assume a deployment change rewrites history.

## 4. Region convention: location of the observed source

### 4.1. Keep the meaning at deployment level

For cloud workloads, region can usually be obtained from provider or platform metadata. For example, a value might be `ap-southeast-1` per that environment's convention.

If platforms use different naming styles, store additional provider context when needed and establish clear interpretation rules. Do not collapse distinct regions into a generic name that loses location accuracy.

### 4.2. Region differs from availability zone

One region can contain multiple zones. To investigate zone-level incidents, use the data source's appropriate dimension rather than putting zone names into `region` on some services.

If `region` is sometimes a region and sometimes a zone, grouping by that single key mixes different geographic/infrastructure levels.

### 4.3. Region is not the user's location

A user in Vietnam can call a service running in another region. User geographic data and deployment location answer two separate questions.

The `region` tag in this contract describes the observed source, not the user's country. If user geography analysis is needed, design a separate dimension with appropriate data and policies.

### 4.4. Workload region is not Datadog site

A Datadog site is the service scope receiving and processing data for an account. A source's region tag does not change the Agent's destination.

A workload with `region:ap-southeast-1` does not by itself prove observability data is stored in a corresponding location. The destination must be verified from the site configuration and actual sending path.

### 4.5. Sources without a clear region

A SaaS service or global system-wide metric may not have a sensible deployment region to assign. Do not guess from a domain name or assign a random region just to satisfy a schema.

You can mark the dimension not applicable per the contract, or intentionally leave it unset with clear interpretation. The value `global` is appropriate only when it genuinely describes a defined global scope, not as a substitute for "unknown".

## 5. Cluster convention: identifying clusters without confusion

### 5.1. Cluster names must be unique within the scope of use

Two cloud accounts might both name a cluster `prod`. When data flows into one organization, that cluster tag cannot distinguish them.

You can pick a sufficiently clear logical name, for example:

```text
commerce-prod-ap-southeast-1-01
commerce-prod-ap-southeast-2-01
commerce-staging-ap-southeast-1-01
```

The name hints at product/scope, environment, and region, yet those components still need their own tags. Do not force every query to parse the cluster name string to extract `env` or region.

Another approach is using the cluster name together with account/provider/region tags to form a complete identifier. Either approach must be consistent and prevent users from mistaking two sources for one.

### 5.2. Use actual integration keys

In many Kubernetes deployments with Datadog, the cluster dimension is represented via `kube_cluster_name`. Platform or Agent configuration has ways to declare the cluster name depending on the deployment method.

A configuration key named `cluster_name` and an output tag `kube_cluster_name` belong to two different layers. Do not guess tag names just by reading configuration option names.

If the organization also has a generic `cluster` tag across multiple platform types, define its relationship to integration tags. Avoid creating two keys with the same meaning but inconsistent values.

### 5.3. Cluster is not a node or service

A cluster contains many nodes, namespaces, and services. Node names should not be placed in the cluster key; service names also do not replace cluster names.

Grouping by cluster helps locate the affected deployment domain. From there, you can drill down by namespace, node, or workload using the corresponding dimensions.

### 5.4. When recreating or replacing a cluster

Decide whether the name describes a long-lived logical cluster or a single resource instantiation. Reusing the same name after recreating a cluster may place pre- and post-recreation history in the same group.

That can be intentional, provided you keep enough change markers and resource identifiers for investigation when needed. Do not add a new timestamp to every metric tag on each startup just to separate history.

## 6. Namespace convention: always interpret within cluster context

### 6.1. Namespaces are not unique across the fleet

The `checkout` namespace can exist in multiple clusters. Therefore:

```text
kube_namespace:checkout
```

is not enough to identify a single deployment scope. Combine it with `kube_cluster_name`, environment, and region where appropriate.

A query by namespace alone can intentionally aggregate fleet-wide, but should not be misread as viewing a single cluster.

### 6.2. Namespace and service do not have a one-to-one relationship

One namespace can hold multiple services. One service can also run in multiple namespaces depending on the organization's deployment model.

Do not automatically set `service` equal to the namespace for every span or log. Doing so can merge multiple unrelated applications.

### 6.3. Namespace does not determine environment on its own

A namespace named `checkout-prod` hints at an environment, yet a separately supplied and verified `env` value is still needed. In a model with clusters separated by environment, the namespace may simply be `checkout` in both staging and production.

Do not rely on guessing rules from namespace names when a more trustworthy configuration source exists.

### 6.4. Ephemeral namespaces

Preview or test runs can create many namespaces. Actual namespace identity helps investigation, yet if new values are continuously generated, evaluate the impact on data group counts and context retention.

You can add a stable dimension describing workload type or test group if needed. Do not replace the real namespace with a fake name on all data just to reduce group counts if that destroys source identification.

### 6.5. Namespace tags do not replace Kubernetes access policies

A namespace is a technical Kubernetes scope; the `kube_namespace` tag is context in Datadog data. A tag filter does not enforce Kubernetes RBAC, nor does it by itself restrict query permissions in Datadog.

If tags are used in a supported access-scope management mechanism, verify the enforcement mechanism and test with an appropriate identity.

## 7. Applying tags by source type

Do not force every source to carry all four dimensions by inventing guessed values. An applicability table may look like:

| Source | Team | Region | Cluster | Namespace |
| --- | --- | --- | --- | --- |
| Kubernetes workload | Workload-owning team | Deployment region if determinable | Source cluster | Source namespace |
| Kubernetes node | Infrastructure owner per defined dimension | Node region | Source cluster | Does not belong to a single app namespace |
| Managed database | Team responsible for the service/database | Resource region | Do not assign caller's Kubernetes cluster | Do not assign caller app's namespace |
| Application on VM | Application-owning team | Region or location per contract | Only if genuinely part of a defined cluster | Kubernetes namespace not applicable |
| Multi-region aggregated metric | Metric owner | Per metric scope; may have no single region | Per data semantics | Per data semantics |

The table illustrates a way of thinking. Organizations need to choose actual keys and rules, especially when running multiple cluster types or platforms.

### 7.1. Distinguish missing from not applicable

Missing `kube_namespace` on managed database data can be normal. Missing the same tag on a Kubernetes container log warrants checking collection pipeline capabilities.

Quality reports should compute over the dataset that actually requires the tag. If the denominator includes all sources, missing rates can yield misleading conclusions.

### 7.2. Unknown values require a policy

A sentinel such as `unknown` helps group unattributed cases, yet it does not fix the metadata source. If used, someone must own remediation and track remaining counts.

Do not silently replace an unknown environment with `prod` or assign a default team just to clear blank cells in a report. Data that looks complete but carries wrong meaning is harder to catch than clearly missing data.

## 8. Tag sources and metadata flow

A typical flow:

```mermaid
flowchart LR
    P[Service catalog and platform configuration] --> W[Labels or workload configuration]
    W --> A[Agent reads metadata and detects source]
    A --> D[Tags on data in Datadog]
    I[Application instrumentation] --> D
    D --> Q[Queries, dashboards, monitors, and reports]
```

### 8.1. Use trustworthy sources for each dimension

- Team comes from the managed source of workload ownership.
- Region comes from platform metadata or confirmed configuration.
- Cluster comes from an explicitly configured cluster identifier.
- Namespace comes from the workload's actual namespace.

Not every data path automatically enriches the same tag set. The Agent must associate the source with the workload; tracing libraries may need direct context; log pipelines may add or normalize fields per configuration.

### 8.2. Keep one authoritative source for the same meaning

If the Agent attaches `team:platform` globally while a Pod attaches `team:checkout`, determine whether the two carry the same meaning. If they are two roles, use clearly separate dimensions; if they are the same role, fix the conflicting source.

Avoid working around it by putting both teams into every query. That hides inconsistency and can distort reporting or policy scopes.

## 9. Using dimensions in an investigation

Suppose a checkout service is slow in production.

### Step 1: narrow by service and environment

Start with the application identity and environment to avoid mixing with tests or other workloads.

### Step 2: compare by region

Check whether one region differs from the others. Compare traffic and provisioned resources, avoiding comparing raw averages across groups with vastly different loads.

### Step 3: narrow down the cluster

If a region has multiple clusters, group further to locate the affected cluster. Cluster names must be distinct enough not to merge resources from another account.

### Step 4: identify namespace and workload

Inside the cluster, check the namespace and related services. If only one namespace has issues, examine deployment changes or dependencies of that workload group.

### Step 5: locate the responsible team

Use ownership metadata to identify the responding team, then use traces and logs to drill into specific operations. Shared tags set the scope; valid trace/span IDs connect details of the same execution.

An example gauge query might be:

```text
avg:shop.queue.depth{env:prod,team:checkout} by {region}
```

After identifying the region, Kubernetes sources can be grouped by:

```text
avg:shop.queue.depth{env:prod,team:checkout,region:ap-southeast-1} by {kube_cluster_name,kube_namespace}
```

These queries assume the metric carries those tags and averaging fits the goal. With multiple independent queues or duplicate measurement sources, review the aggregation to avoid misinterpretation.

## 10. Use in dashboards, monitors, and reports

### 10.1. Dashboards

Team, region, cluster, and namespace variables help select scope. Know which widgets use which variables and whether defaults are set to "all".

A namespace selector is useful only when viewers also know which cluster is selected. If all clusters are allowed, clearly indicate that results aggregate across multiple scopes.

### 10.2. Monitors

Splitting alerts by region or cluster helps pinpoint impact. Splitting too deeply to every namespace or resource can generate too many notification groups, while grouping too broadly can hide a small yet important group.

Choose grouping granularity based on operational responsibility and impact, and verify behavior when tags are missing or a group stops emitting data.

### 10.3. Team-based routing

The team tag can support configured routing rules. Verify the team source and destination after ownership transfers or team renames.

Do not treat the mere presence of a tag as proof that notifications reached the right people. End-to-end testing must confirm both monitor conditions and notification delivery paths.

### 10.4. Usage reports

Dimensions help split volume or resources by team and deployment location. State the exact quantity being reported: host count, metric series count, log volume, or another usage type.

Data missing team or region must be shown rather than silently omitted from totals. An allocation report is trustworthy only when tag coverage and data scope are understood.

## 11. Managing quality and cardinality

### 11.1. Valuable checks

- Are values within the allowed catalog or naming rules?
- Are there multiple spellings for the same team or region?
- Are there duplicate cluster names across scopes that need separation?
- Are namespaces interpreted alongside their clusters?
- Do workloads carry the team matching the service catalog?
- Are there conflicting values from multiple configuration layers?
- Are applicable sources missing important tags?
- Is any dimension growing unusually in distinct values after deployment?

### 11.2. Define a clear denominator

"Percentage of sources with team" must specify whether a source is a service, a resource, or a record. Percentage by service count differs from percentage by log count; a very chatty service can dominate a record-based rate.

Choose a metric suited to the goal and state the scope explicitly. If traces are sampled, a rate computed from retained traces does not automatically represent all requests.

### 11.3. Controlling cardinality

Team and region typically have relatively stable value sets. Cluster and namespace can grow as platforms scale or create ephemeral environments.

Monitor combinations that actually occur and avoid injecting per-test-run IDs or timestamps into these dimensions. Do not continuously rename clusters/namespaces just to carry information already captured in version or change events.

Optimization must preserve source identification. Dropping all deployment dimensions may cut group counts yet lose critical investigation data.

## 12. Changing conventions without losing context

When renaming a team, tag key, or cluster convention:

1. Identify sources and dependent objects.
2. Pick a start time for the new standard.
3. Test in a small scope.
4. Verify new data across key signals.
5. Update related queries, monitors, reports, and routing.
6. Document how to read historical data still using the old standard.
7. Remove transition configurations once criteria are met.

If temporarily emitting data under both old and new names, watch for duplicate series or sources. Do not sum old/new series without knowing whether they measure the same work or resource.

A tag change can affect access policies if the system uses tags in a supported restriction mechanism. Verify with a representative identity across in-scope, out-of-scope, and untagged data.

## 13. Common convention mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Team is a person's name | Hard to maintain when people or schedules change | Stable team identifier and separate contact path |
| Node team treated as every application's team | Misleading reports and routing | Separate infrastructure ownership from workload ownership |
| Region contains both regions and zones | Grouping mixes hierarchy levels | Keep both dimensions with distinct meanings |
| Region treated as Datadog site | Confusion over data destination | Verify sending configuration independently of source tags |
| Cluster named simply `prod` across accounts | Resources accidentally merged | Clearer names or complete identifying dimension set |
| Namespace treated as globally unique | Multiple clusters mixed together | Combine with appropriate cluster and environment |
| Namespace automatically used as service | Multiple applications merged | Keep service boundaries per application/instrumentation |
| Filling in guessed values to eliminate blanks | Data looks complete yet carries wrong meaning | Distinguish not applicable, unknown, and tagging errors |
| Changing tags while forgetting dependent objects | Dashboards, monitors, and reports drift | Maintain dependency list and transition plan |

## 14. Convention-building exercise

Choose a system with at least two services and one deployment scope you are permitted to observe.

1. Define the meaning of team, region, cluster, and namespace in that system.
2. Record the actual Datadog keys for each dimension, including existing integration tags.
3. Choose the authoritative source and owner for each value.
4. Build an applicability table for workloads, nodes, and a dependent service.
5. Locate a fresh data source and confirm the actual tags.
6. Write queries filtering by service/env and grouping by region or cluster/namespace.
7. Give an example of a name collision and how to distinguish it.
8. Inspect a source with missing or conflicting values and document the fix.
9. Describe the impact when a team transfers ownership or a cluster is replaced.
10. Pick a tag quality metric with a clear denominator.

The convention set succeeds when the learner can tell who is responsible and where a workload runs without guessing from resource names. Clearly defined dimensions, stable sources, and live verification help Datadog support investigation and larger-scale operations while keeping context accurate.