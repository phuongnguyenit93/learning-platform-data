# Key:value Tags and Their Role in Filtering, Aggregation, and Access Control

A CPU metric, an error log, or a span only becomes useful when you know which system it belongs to, where it is running, and who is responsible for it. Tags add that context through labels that can be used to search, group, and manage data.

In Datadog, the `key:value` format is an important convention for representing classification dimensions. For example, `env:prod` indicates the environment, `service:checkout-api` indicates the service, and `team:checkout` helps identify the responsible team according to the organization's conventions.

Tags can also participate in certain access-scope management mechanisms when supported by the product and configuration. However, a tag or query filter does not by itself create permissions. To use tags in access control, you need a clear enforcement mechanism, trustworthy data, and actual access-control checks.

## 1. Understanding the key:value structure

A tag consists of a key that describes an information dimension and a value that describes a specific group:

```text
env:prod
service:checkout-api
region:ap-southeast-1
team:checkout
version:release-42
```

| Component | Example | Meaning |
| --- | --- | --- |
| Key | `env` | Name of the classification dimension |
| Separator | `:` | Separates the key and value in this representation |
| Value | `prod` | Value of the classification dimension |

`env:prod` differs from `env:staging` in value, yet belongs to the same dimension. `team:checkout` and `service:checkout-api` describe two different dimensions even though they may be related in the organization.

Datadog also has other metadata sources and attribute types. Do not assume that every field in a JSON log or every span attribute automatically becomes the same kind of tag across all products.

### 1.1. Tags are part of the data contract

You need to define not only the key name but also its meaning:

```text
Key: env
Meaning: operational purpose of the workload
Allowed values: lab, dev, test, staging, prod
Authoritative source: workload deployment configuration
```

If `env` sometimes means the environment and other times means a cluster name, queries using it will be hard to trust. Similarly, `team` must be consistently defined as the operations team, the development team, or the cost owner.

### 1.2. Choosing a maintainable convention

A simple convention can use lowercase keys, clear names, and stable values:

```text
Consistent:
env:prod
service:checkout-api
team:checkout

Prone to fragmentation:
env:Production
environment:prod
env:prd
```

Character, length, and normalization rules depend on the data type and how tags are ingested into Datadog. Use a conservative convention, avoid unnecessary spaces or symbols, and verify the actual values received.

Do not rely on an ingestion path normalizing tags automatically to fix an inconsistent vocabulary. Two strings with the same intent can still become two separate data groups.

## 2. Tags create slices for observation

Suppose there is a metric for the number of pending jobs:

```text
metric: shop.queue.depth
value: 12
unit: job
tags:
  service:checkout-api
  env:prod
  region:ap-southeast-1
  queue:payment
```

Without tags, you only know "a queue has a value of 12". With tags, you can ask:

- Which service does this queue belong to?
- Is this production or testing?
- Which region is accumulating work?
- Is the payment queue different from other queues?

A good tag creates an operationally meaningful slice. It must be stable enough to compare over time and accurate enough not to accidentally group out-of-scope sources together.

### 2.1. Logical identity and physical resources

`service:checkout-api` identifies a logical application. Hosts, pods, or containers may be replaced while the service remains the same.

Tags for region, cluster, or resource help locate a specific deployment group. Combining these two layers lets you both view the health of the service and investigate a single instance.

Do not put constantly changing resource identifiers into the service name just to distinguish instances. That loses a stable view across deployments.

### 2.2. Three tags commonly used for correlation

Datadog uses `service`, `env`, and `version` in unified tagging to help correlate data:

| Tag | Question |
| --- | --- |
| `service` | Which application or service? |
| `env` | Which operational environment? |
| `version` | Which deployed version? |

They are valuable when properly supplied across each of the metrics, logs, and traces pipelines. An infrastructure metric serving multiple services should not be assigned an ungrounded application version just to complete the tag set.

## 3. First role: filtering to the right scope

Filtering is selecting the subset of data that satisfies a condition. For example, viewing only checkout production instead of all environments and services.

### 3.1. Filtering metrics

Suppose `shop.queue.depth` is a gauge emitted with the tags in the example. Illustrative query:

```text
avg:shop.queue.depth{env:prod,service:checkout-api}
```

The query selects the series matching the environment and service, then applies the specified aggregation. The filter does not imply that `avg` is appropriate for every queue; you still need to check the meaning of the data source.

If there are no results, possibilities include the metric not existing yet, the tag not being present on that metric, values differing from the convention, data falling outside the viewed time range, or the source being missing.

### 3.2. Filtering logs

With properly recognized tags or standard fields, a log search can start with:

```text
service:checkout-api env:prod
```

If `order_state` is a parsed custom JSON attribute, the query syntax can use the attribute form:

```text
service:checkout-api env:prod @order_state:failed
```

This illustrates the difference between tags, standard fields, and custom attributes. A string appearing in a message does not automatically turn into a tag that can be queried with the same syntax.

### 3.3. Filtering traces

In APM or trace search, service, environment, and version help select the group of work to investigate. Other attributes can help narrow down the route, status, or resource depending on how data is instrumented and retained.

Inspect span details to confirm values. The name of the currently open page or dashboard does not guarantee that all data inside is filtered as intended.

### 3.4. Broad scopes must be intentional

A query without `env` can mix production data with test data. That can be reasonable when you want a system-wide view, but it is misleading if the goal is real user experience.

When using OR conditions or multiple values, structure the query clearly and review the results. Boolean syntax and matching behavior can differ across products; do not copy a query string from logs to metrics and assume the meaning stays the same.

### 3.5. Dashboard variables are an operational convenience

An environment or service variable lets viewers switch scopes without editing individual widgets. You need to know the default value, the "all" option, and how the variable is applied in each query.

If a widget forgets to use the variable, it may still display all data even when other widgets have changed scope. Verify every important query instead of looking only at the selector at the top of the page.

## 4. Second role: grouping and aggregation

Filtering answers "which data to take". Grouping answers "which dimension to split the data by". Aggregation answers "which operation to combine the values with". These three must be read together.

### 4.1. Grouping by region

Example:

```text
avg:shop.queue.depth{env:prod,service:checkout-api} by {region}
```

Instead of a single combined line, the query produces groups by region when the data has that dimension. It helps reveal when one region differs from the others.

Similarly, you can group by host, queue, version, or an appropriate dimension already present in the data. Choose dimensions based on the hypothesis to test, avoiding opening thousands of granular groups without a specific question.

### 4.2. Choosing sum or avg based on source semantics

Suppose two workers both read the number of jobs in a shared queue. Each worker sends a gauge equal to 12. Summing the two series gives 24, double-counting the same backlog.

If each worker has an independent queue—one queue with 12 and the other with 8—a sum of 20 may be the quantity to track. An average of 10 answers a different question: the average level across sources.

Syntax cannot decide on behalf of the person designing the measurement source. You need to know what each series represents and whether the series overlap.

### 4.3. Ratios and percentiles require appropriate aggregation

If two groups have different traffic volumes, an unweighted average of their error rates can distort the system-wide rate. Typically, you need total errors divided by total requests over the same window and matching scope.

Do not take the average of per-instance p95 values and call it the overall p95. Percentiles must be computed from distribution data that supports proper aggregation.

Tags help form groups, but they do not make every quantity additive through simple operations.

### 4.4. A missing-tag group is also information

If part of the data lacks `region` or `team`, grouping results may behave differently depending on the product and query. Check the missing data instead of looking only at named groups.

A per-team report only covers data that can be accurately attributed to a team. It does not prove that untagged sources consume no resources or incur no cost.

## 5. Third role: supporting access control when an enforcement mechanism exists

### 5.1. Separating three questions about permissions

| Question | Example |
| --- | --- |
| Who is accessing? | User, team, or automation identity |
| Which action is permitted? | View data, edit monitors, manage integrations |
| Which scope can be affected? | An object or a dataset under a supported mechanism |

Tags can help express the scope in the third question, but they do not replace identity or action permissions.

A `team:checkout` tag on data does not automatically grant access to every member of the checkout team. An `env:prod` tag also does not by itself restrict who can view or edit related configurations.

### 5.2. Display filters are not access boundaries

Suppose a dashboard only displays:

```text
service:checkout-api env:prod
```

A user may still be permitted to query other data in another interface if the permission system allows it. Therefore, sharing a filtered dashboard does not prove that accessible data has been restricted.

Folder names, monitor names, or environment labels also do not create permission constraints on their own. You must check the actual permission mechanism applied to that data type or object.

### 5.3. Different mechanisms have different scopes

Datadog has permission-management and access-restriction mechanisms that vary by product and account features. For example, one mechanism may control actions on objects, while another restricts searchable data based on supported conditions.

Do not infer that a policy working for logs has the same effect for metrics, traces, dashboards, and APIs. Before relying on tags for access control, determine:

1. Which data type or object is being protected.
2. Which permission mechanism supports the scope to be expressed.
3. Whether the policy uses queries/tags in the intended way.
4. How permissions from other roles or groups combine.
5. Whether access paths via the UI, API, or links enforce the same appropriate restrictions.
6. How missing or mis-tagged data is handled.

Results must be verified with a representative identity holding actual permissions, not only with an administrator account.

### 5.4. Policy intent example

The example below is a requirements description, not a Datadog configuration that can be loaded directly:

```yaml
access_intent:
  principal_group: checkout-oncall
  action: read-supported-log-data
  intended_scope:
    service: checkout-api
    env: prod
  separate_change_permissions:
    - edit_monitors_requires_additional_permission
    - manage_integrations_requires_additional_permission
```

To enforce this intent, an administrator needs to select the right mechanism supported by the account and product. If the required boundary cannot be met within a single organization, a more suitable way of organizing data or accounts must be considered.

This example also shows that read permission for data and edit permission for monitors are two separate needs. An investigator may need full read access to handle incidents without needing permission to edit every collection configuration.

## 6. Tags used for permissions must be trustworthy

### 6.1. Identifying who can supply and modify tags

If access scope relies on `team` or `env`, you need to know who controls those values. An application or pipeline can send arbitrary tags; without proper controls, data can be misclassified.

The authoritative source can be deployment configuration, a resource management system, or managed processing rules. The choice depends on the architecture, but ownership must be clear.

Do not treat self-declared tag names from a source as sufficient proof of a trust boundary. When tags participate in permissions or critical reporting, you need a way to detect missing values, conflicts, and unexpected changes.

### 6.2. Testing edge cases

When verifying a tag-based policy, test:

- Data with tags within scope.
- Data outside scope.
- Data missing the tag.
- Data carrying conflicting values or unexpected multiple values.
- Identities with multiple roles or belonging to multiple groups.
- Access paths other than the first UI path tested.

Do not assume permission combination is intuitively AND or OR. The specific mechanism must be understood and tested against the actual configuration.

### 6.3. Updating tags can change operational scope

Changing `team:checkout` to `team:payments` can affect dashboards, notification routing, usage reports, and policies based on that scope. Do not treat this as merely editing a display label.

When changing a tag standard, inspect dependent objects, the effective time, and how historical data is read. An ingestion change should not be assumed to automatically rewrite all old data.

## 7. Cardinality: the cost of creating many groups

Cardinality is the number of distinct values of a dimension. For metrics, the tag combinations and contexts that actually occur contribute to creating time series.

For example, suppose there are:

```text
3 environments
8 services
3 regions
```

If every combination occurs, there can be up to 72 combinations of these three dimensions before considering other dimensions. The actual number depends on the combinations emitted and how the data source is processed. Dimensions with dependencies should not be multiplied mechanically as if every combination exists.

Adding a tag with a unique value per request can increase the number of combinations dramatically. It also makes grouped queries harder to read.

### 7.1. Choosing the right place for detailed information

| Information | Usually reasonable usage |
| --- | --- |
| Environment, service, region | Stable filter/grouping dimensions when accurate to the source |
| Deployment version | Release comparison and correlation when the relationship is clear |
| Request ID or trace ID | Detailed identifiers in logs/traces via supported mechanisms |
| Email, token, or personal data | Do not put into tags just for search convenience; only collect with appropriate purpose and policy |
| URLs containing specific IDs | Normalize routes when the goal is grouping endpoint behavior |

"Can be tagged" does not mean "should be tagged on every signal type". The design needs to balance investigability, query stability, and data volume.

### 7.2. Measuring cardinality with real data

Track which keys have many new values, which sources produce unexpected combinations, and which deployment changes increase series counts. If a tag that previously had only a few values suddenly grows continuously, check whether it was replaced with a per-run identifier.

Specific costs depend on the product and configuration used. Do not equate tag count, datagram count, log count, and billed metric count; they are different quantities.

## 8. Designing a small tag schema

An initial schema might include:

| Key | Meaning | Authoritative source | Notes |
| --- | --- | --- | --- |
| `env` | Environment of the workload | Deployment configuration | Standardized value set |
| `service` | Application identity | Application/instrumentation configuration | Keep stable across environments when appropriate |
| `version` | Deployed version | Release pipeline | Do not assign arbitrarily to shared infrastructure |
| `team` | Responsible team by convention | Service catalog or managed source | Clearly define the team's role |
| `region` | Regional scope of the source | Platform metadata or configuration | Do not infer from arbitrary names |
| `component` | Technical component to distinguish | Source configuration | Avoid overlapping meaning with service |

Not every key needs to be applied to all data. A shared host may belong to the platform team while the workloads on it belong to different teams. Use dimensions whose meaning matches the data scope, distinguishing the infrastructure-managing team from the application-owning team with clear keys if needed.

### 8.1. Avoiding two keys with the same meaning without rules

If `team`, `owner`, and `squad` are all used to indicate the responsible team without mapping, users must write multiple queries or risk missing sources.

Multiple genuine ownership roles can exist, but each key needs a distinct meaning. For example, the infrastructure system owner differs from the service owner; do not merge two concepts just to reduce the key count.

### 8.2. Avoiding conflicting multiple values

A workload tagged with both `env:lab` and `env:prod` may appear in unintended filters depending on how the data is processed. This situation affects both observability and tag-based configurations.

Check where tags are assigned across the Agent, application, container, cloud, and pipeline. Establish an authoritative source instead of trying to strip a value in one place only for another layer to add it back.

## 9. End-to-end example: investigating a slow region

Suppose checkout experiences increased latency in production.

### Step 1: filter by service and environment

Select data for `service:checkout-api` with `env:prod`. This prevents test traffic from appearing in the impact assessment.

### Step 2: group by region

The graph shows one region differing from the rest. Check traffic and source counts in each group, not just a single overall average.

### Step 3: filter logs and traces in the same scope

Use service, environment, region, and the same time range when those attributes exist on the data. Traces help locate the slow operation; logs add errors and context.

Shared tags establish the investigation scope. To properly link logs to traces, properly propagated trace/span context is still required.

### Step 4: identify the responder

Responsible team information helps route the issue according to process. If there is team-based notification routing or policy, check that enforcement configuration.

A `team` tag in the data does not automatically send alerts or grant permissions to the team. Those actions must be set up through the corresponding mechanisms.

### Step 5: verify permissions with an appropriate identity

The on-call responder needs to read the data required for investigation. If permissions are scope-restricted, confirm they can view the right group and cannot see outside their allowed scope by design.

Do not broaden permissions just because a dashboard appears empty before checking for missing tags or incorrect queries.

## 10. Common tag usage mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using multiple values for the same environment | Queries miss or mix data | Standard value set and source verification |
| Omitting env in production queries | Test traffic skews conclusions | Clear scope in queries and object names |
| Filtering by a tag absent on the metric | Empty results or missing sources | Check tags on the exact metric in use |
| Choosing sum for data measuring the same resource repeatedly | Double counting | Understand the source and scope of each series |
| Arbitrarily averaging rates or percentiles | Incorrect overall conclusions | Use aggregations appropriate to the quantity |
| Treating dashboard filters as access control | Access boundaries are not enforced | Choose and verify an actual permission mechanism |
| Using uncontrolled self-declared tags for critical policies | Data is misclassified | Trustworthy source and missing/conflict checks |
| Attaching request ID to every metric | Cardinality spikes sharply | Keep IDs in appropriate detailed signals |
| Changing tags without checking dependent objects | Monitors, reports, or scopes drift | Manage changes alongside a dependency list |

## 11. Lab exercise: auditing a tag schema and its roles

Choose a test service whose data you are permitted to observe.

1. List the existing tags and define the meaning of each important key.
2. Pick one metric, one log, and one trace; check whether service/env/version are consistent.
3. Write a query filtering the exact service and environment for each data type.
4. Group a metric by a meaningful dimension, then explain why you chose that dimension.
5. Point out the aggregation currently used and one aggregation that could mislead.
6. Find a high-cardinality field and decide which signal type should keep it.
7. Pick a dashboard with a service or env variable and check whether important widgets apply the scope correctly.
8. Write an authorization intent including identity, action, and scope.
9. Identify the actual mechanism that can enforce that intent in the account; if unconfirmed, clearly note the gap.
10. Describe how to test permissions with a representative identity on in-scope, out-of-scope, and untagged data.

The lesson is complete when the learner uses tags to find the right data, explains grouping and aggregation choices, and distinguishes display context from access restrictions. A small, consistent, and owned tag schema turns Datadog into a structured place for observation as services and environments grow.