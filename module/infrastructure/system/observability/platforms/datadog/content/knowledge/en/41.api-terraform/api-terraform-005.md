# Managing Monitors, Dashboards, SLOs, and Log Configuration

Observability configuration is part of an operating system. A small change in a monitor query can silence alerts; editing a logs filter can drop data needed for investigations; changing an SLI can alter the meaning of reliability figures. Using APIs and Terraform gives these changes clear definitions, accountable owners, and verifiable check evidence.

This lesson uses the mock service `checkout-api` in the `lab` environment to manage four resource groups: monitors, dashboards, SLOs, and log configuration. The HCL snippets are educational examples for a project already configured with the right provider, credentials, and versions; they are not executed in the lesson. Mock metric names must be replaced with verified real signals before use in a separate environment.

## 1. Choose Where Configuration Lives and Define Ownership

APIs, UI, and Terraform can all modify resources. If the same resource is edited by multiple tools without convention, configurations easily get overwritten or flip-flop back and forth.

An operational design must answer:

- Which resources are managed by Terraform, and which are only read or managed by another process?
- Which repository/workspace and team owns them?
- When emergency edits happen via UI/API, who updates the configuration source afterward?
- Which ID maps to the running object, and which resources depend on it?

Do not use display names as unique identifiers. Two monitors can have nearly identical names; recreating a dashboard with the same title does not repoint old links to the new ID.

### 1.1. Distinguish Definition, State, and the Object in Datadog

| Component | Role | What not to infer |
| --- | --- | --- |
| Desired HCL or payload | Describes intended state | Remote object already matches definition |
| Terraform state | Maps resource addresses to managed objects | Every object in the organization is managed |
| Configuration in Datadog | Actual resource state | It will not be overwritten by later automation |
| Plan/diff | Proposed changes from one specific check | Operational behavior after change is guaranteed right |
| Post-apply checks | Evidence of configuration and working signals | Every other resource is unaffected |

### 1.2. Adopting Existing Resources

Terraform supports importing existing objects into a workspace; it requires the proper ID/identity alongside a resource address and target configuration. Importing does not substitute for writing and reconciling the desired configuration. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

For a running monitor, first identify its exact ID and current management source. After adopting it, inspect the plan for unexpected changes. Do not create a new resource with the same name and delete the old one just to avoid learning import, because that can break dashboards, SLOs, or runbooks referencing the old ID.

## 2. Inventory Dependencies Before Editing

The four resource groups relate to one another but do not replace one another:

| Group | Main purpose in example | Factors to inspect |
| --- | --- | --- |
| Monitor | Detect error rate exceeding threshold | Query, scope, units, window, grouping, conditions, and notifications |
| Dashboard | Support observation and investigation | Widget queries, filter variables, units, time, and links |
| SLO | Define reliability target by SLI | SLI type, good/total or source monitor, target, and time window |
| Logs configuration | Process and select log data | Pipeline/filter/processors/order, index, exclusions, retention/quota |

A dependency chain can look like this:

```mermaid
flowchart LR
    A["Telemetry source"] --> B["Metrics or log fields in use"]
    B --> C["Monitor"]
    C --> D["Monitor-based SLO if that type is chosen"]
    B --> E["Dashboard"]
    D --> E
    F["Log pipelines / index policies"] --> G["Searchable and usable logs for investigation"]
    G --> E
```

The diagram does not claim every metric comes from logs or every SLO requires a monitor. It helps locate resources that could be impacted when changing a source or definition.

In change records, note both direct resources and their consumers. For a monitor, check related SLOs, composite monitors, or links. For a log processor, check queries and monitors relying on the modified field.

## 3. A Testable and Reproducible API Workflow

You do not need to start with a bulk creation script. First build a workflow for a single test resource:

1. Confirm organization/site, API host, credentials, and task permissions.
2. Read the current configuration by exact ID, along with relevant dependencies.
3. Prepare the desired definition per the endpoint schema.
4. Compare meaningful attributes, paying attention to lists and order.
5. Validate payload/query with the mechanism supported for that resource type.
6. Execute the change within the managed scope.
7. Read back the configuration and verify required behavior/signals.
8. Save the ID, definition version, and result so future runs know which object to update.

### 3.1. Do Not Copy a Raw GET Response Directly as a PUT Body

Responses may contain IDs, computed statuses, timestamps, or read-only attributes. Write payloads must follow the endpoint's request schema, not every field received from GET.

Likewise, do not assume PUT updates individual fields like a patch operation. For example, the log pipeline update API states that the current configuration is replaced by the newly submitted one. If the payload only contains the newly edited processor, other parts of the configuration may no longer be as intended. [Update a pipeline](https://docs.datadoghq.com/api/latest/logs-pipelines/update-a-pipeline/).

### 3.2. Avoid Duplicate Creation When a Request Outcome Is Unclear

If a create request times out, the client may not know whether the server completed creation. Do not retry POST endlessly and treat each attempt as the same object. Reconcile results, managed ID lists, and remote state before deciding to create another.

Do not assume every endpoint supports the same idempotency mechanism or concurrent-update guards. Use capabilities confirmed by endpoint docs; if absent, coordinate write sources and re-read state before wide-ranging operations.

### 3.3. Keep Changes Readable

For a monitor edit, record before/after query and threshold. For a dashboard, record affected widgets and scopes. For logs, record both order and the set of events matching the filter. A long JSON payload that obscures impact is not an easy-to-audit change record.

## 4. Managing Monitors: Definition and Alerting Behavior

Mock metric `checkout.error_rate` is a gauge valued from 0 to 1. A threshold of `0.05` means 5%, not 0.05% or a value of 5 on a 0–100 scale. This is only the lesson's data choice; always verify the unit and calculation of real metrics.

```hcl
resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: check error rate and correlate logs/traces for checkout-api."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > 0.05"

  monitor_thresholds {
    critical = 0.05
  }

  require_full_window = false
  include_tags        = true
  tags                = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

The `datadog_monitor` resource manages monitor configuration; queries are validated by the provider during plan unless validation is disabled. Schema and options depend on the provider version in use. [datadog_monitor resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md).

The example contains no real recipient addresses. When designing alerts for real operation, add verified routing and test in the appropriate environment; do not copy recipients from a sample exercise.

### 4.1. What to Check in the Diff

- Do the query's service/env, metric, and aggregation match?
- Are thresholds consistent between the query and configuration?
- Did it switch from a single overall condition to multi-alert groups?
- Did missing-data handling, delay, evaluation schedule, or renotify change?
- Are recipients and investigation instructions still accurate?

`require_full_window = false` is an example choice. Do not treat it as suitable for every metric; decide based on how data is submitted and desired evaluation behavior.

### 4.2. Verify After Changes

Read back query/thresholds/tags for the exact monitor ID. Cross-check values using the same scope, aggregation, and window; a single point on a dashboard does not prove the monitor condition was satisfied.

If rehearsing alerts, use controlled test signals and channels. Verify both monitor state and notification delivery path. "Resource created" and "alert reaches the right team when needed" are two distinct pieces of evidence.

## 5. Managing Dashboards: Preserve Query and Filter Meaning

A dashboard is a data presentation configuration. It does not generate telemetry just because a widget exists. A successfully applied dashboard can still be empty due to wrong metric, filter, view permissions, or time range.

The example below uses the same mock metric and `lab` scope as the monitor:

```hcl
resource "datadog_dashboard" "checkout" {
  title       = "[lab] checkout operations"
  description = "Test dashboard for checkout-api; query fixed to env:lab."
  layout_type = "ordered"

  widget {
    timeseries_definition {
      title = "Checkout error rate, 0–1 scale"

      request {
        formula {
          formula_expression = "error_rate"
        }
        query {
          metric_query {
            data_source = "metrics"
            name        = "error_rate"
            query       = "avg:checkout.error_rate{service:checkout-api,env:lab}"
            aggregator  = "avg"
          }
        }
      }
    }
  }

  tags = ["team:checkout"]
}
```

The `datadog_dashboard` structure follows the current API/schema. Current provider docs only support team tags on a dashboard's `tags` field; do not assume every resource accepts the same tag set. [datadog_dashboard resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/dashboard.md).

### 5.1. Changes to Inspect Beyond Layout

When editing a widget, inspect queries, formulas, units, aggregations, and affected template variables. A chart showing lower errors after removing `env:prod` does not prove the application improved; it may simply be mixing in other environments.

If changing a template variable, document its default value and multi-value selection cases. Keep a case querying one specific service/env so investigators know which results are being compared.

Do not use layout or widget titles as proof of data. A title reading "production latency" does not guarantee the query filters production or that the metric is in milliseconds.

### 5.2. Adopting and Updating Large Dashboards

For an existing dashboard with many widgets, start from its ID and current configuration, then reconcile the portion to manage. Avoid writing a definition containing only a new widget and treating it as appending to the old dashboard.

If using the API, follow the update endpoint's request schema; if using Terraform, review the plan across the entire widget list along with defaults and provider changes. Do not apply hundreds of unexplained diff lines when the original goal was editing a label.

After changes, open the dashboard using the intended user identity, select a time range with data, and verify links to monitors/SLOs still point to the right IDs. Permission to edit dashboards and permission to read widget data are separate questions to verify.

## 6. Managing SLOs: Prevent Unintended Shifts in SLI Meaning

Datadog supports metric-based, monitor-based, and time-slice SLOs. Metric-based SLOs use the ratio of total good events to total events; monitor-based SLOs rely on monitor uptime. Pick the type based on the reliability definition to measure, not simply because a monitor already exists. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

### 6.1. Illustrative Metric-Based SLO

Suppose the application emits a count metric `checkout.requests`, with `outcome:success` for requests considered good. Total count includes both good and non-good requests in the same scope.

```hcl
resource "datadog_service_level_objective" "checkout_success" {
  name        = "[lab] checkout successful requests"
  type        = "metric"
  description = "Example: good requests / total requests in lab environment."

  query {
    numerator   = "sum:checkout.requests{service:checkout-api,env:lab,outcome:success}.as_count()"
    denominator = "sum:checkout.requests{service:checkout-api,env:lab}.as_count()"
  }

  thresholds {
    timeframe = "30d"
    target    = 99.9
  }

  timeframe        = "30d"
  target_threshold = 99.9
  tags             = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

`datadog_service_level_objective` supports good/total queries for metric SLOs and corresponding thresholds. If specifying primary timeframe/target, they must align with thresholds. [datadog_service_level_objective resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/service_level_objective.md).

Before using, verify the numerator is a true subset of the denominator, sharing the same service/env and counting method. Confirm the system does not double-count a request or drop important outcomes.

When there is zero traffic, do not report 100% success automatically just because no errors were seen. Check data and how the chosen SLO type displays and computes values.

### 6.2. Monitor-Based SLO and Dependencies

If the goal is measuring the time a monitor stays in a good state per SLO definition, reference the monitor via a Terraform expression rather than copying IDs everywhere:

```hcl
resource "datadog_service_level_objective" "checkout_monitor_uptime" {
  name        = "[lab] checkout monitor uptime"
  type        = "monitor"
  monitor_ids = [tonumber(datadog_monitor.checkout_errors.id)]

  thresholds {
    timeframe = "30d"
    target    = 99.9
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

This is a different SLI choice from the good/total request SLO above; do not treat the two examples as the same measurement. If deploying both for an exercise, name and explain them separately.

Changing the source monitor's query, grouping, or threshold can alter what "good" means for the SLO. Therefore, a PR changing only a monitor still needs review from the SLO owner for impact.

### 6.3. Modifying and Deleting SLOs

Distinguish editing target/time window from editing the SLI source. Record before/after definitions, rationale, and timestamp so report readers understand what results are being compared.

Before deleting, check dashboards, SLO alerts, and docs referencing the ID. Do not enable force delete just to bypass a dependency error; resolve those consumers first. If replacing with a new SLO, migrate links verifiably and mark the transition milestone without promising the old ID or history carries over automatically.

## 7. Managing Log Configuration Layer by Layer

"Logs configuration" spans multiple layers, not just one pipeline:

| Layer | Control in example | Impact to verify |
| --- | --- | --- |
| Pipeline and processors | Parse/remap/enrich log fields | Post-processing queries and correlation |
| Pipeline order | Processing order of pipelines | Created/overwritten fields and downstream pipelines |
| Index filter and index order | Which index logs enter | Searchability, retention/quota per index |
| Exclusion filters | Which logs are excluded from indexing | Indexed volume and investigation coverage |
| Retention/quota | Chosen retention window and limits | Query availability and usage |
| Archive/forwarding if present | Additional copies/destinations | Separate permissions, data, and rehydration paths |

A change at one layer does not guarantee remaining layers update automatically.

### 7.1. Test Custom Pipeline to Normalize Status

Mock example: the collector already attached tags `service:checkout-api` and `env:lab`; logs carry an `app_level` field with valid level values. The test pipeline remaps that field into status. Verify no other status remapper alters the expected outcome in the active topology.

```hcl
resource "datadog_logs_custom_pipeline" "checkout" {
  name       = "[lab] checkout status normalization"
  is_enabled = true

  filter {
    query = "service:checkout-api env:lab"
  }

  processor {
    status_remapper {
      name       = "Use app_level as status"
      is_enabled = true
      sources    = ["app_level"]
    }
  }
}
```

The custom pipeline resource defines one complete pipeline; pipeline order is managed by a separate resource. When creating or removing a pipeline, update its relationship in the corresponding order configuration. [datadog_logs_custom_pipeline resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_custom_pipeline.md).

Mock input for the log body:

```json
{
  "message": "checkout payment failed",
  "app_level": "error",
  "request_id": "demo-req-021"
}
```

The expectation is that in-scope events have status normalized accurately while retaining `request_id`/message needed for investigation. Also test out-of-scope events, events missing `app_level`, events with a pre-existing status, and cases passing through other pipelines.

Do not assume every processor overwrites under the same rules. Pipelines documentation describes different behavior groups, including first-write, last-write, or `override_on_conflict` per processor. Integration pipelines also have their own read-only characteristics. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

### 7.2. Pipeline Order Is a Shared Organization Configuration

The `PUT /api/v1/logs/config/pipeline-order` API replaces the current order with the new list. Logs are processed sequentially, so changing order can change the content/structure seen by other pipelines. [Update pipeline order](https://docs.datadoghq.com/api/latest/logs-pipelines/update-pipeline-order/).

In Terraform, docs require at most one `datadog_logs_pipeline_order` resource per organization. Every update replaces the entire order and can overwrite concurrent updates from UI/automation or another Terraform run. [datadog_logs_pipeline_order resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_pipeline_order.md).

Do not let each service workspace create its own order resource with its own pipeline list. Coordinate one owner for the shared configuration, read the current list, and inspect impacts on pipelines outside the service being edited.

Some versions support `ignore_unlisted_pipelines` to manage relative ordering of a listed subset. That option does not eliminate concurrent-update problems; read the exact version semantics and verify the final result.

### 7.3. Indexes and Exclusion Filters

Example dedicated index for a test scope, used only if the organization permits that retention:

```hcl
resource "datadog_logs_index" "checkout_lab" {
  name           = "checkout-lab"
  retention_days = 7

  filter {
    query = "service:checkout-api env:lab"
  }

  exclusion_filter {
    name       = "Reduce lab debug indexing"
    is_enabled = false

    filter {
      query       = "status:debug"
      sample_rate = 0.90
    }
  }
}
```

In this schema, `sample_rate` is the exclusion rate when the exclusion filter is active: `0.90` excludes 90% of matches, not keeps 90%. The example leaves the filter disabled so practitioners verify scope first. Index names cannot be edited in place; renaming can create a new index per provider behavior. [datadog_logs_index resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

Logs enter the first index whose filter matches, so creating a new index does not prove logs route there if an earlier index captures everything. Excluding from indexing does not mean stopping ingest: paths like Live Tail, log-based metrics, or archives depend on their respective configs. Retention must fit values allowed by the organization. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

After enabling an exclusion in a test environment, compare matching log types and time spans without demanding an exact percentage on a tiny sample. Check that error/critical logs needed for investigation do not accidentally fall into the excluded scope.

## 8. Deploying in One Testable Change

Do not use a wide apply across all resources as a first test. Pick a lab scope with mock data and specific verification goals.

### 8.1. Prepare the Project and Inputs

The project needs the `DataDog/datadog` provider at a tested version, API host configured for the right site, and credentials loaded via an appropriate secret mechanism. Pick read/write permissions matching all actual resources/data sources; never put secrets into HCL, outputs, or plan logs.

Verify metric/attribute definitions before deploying sample queries. Terraform accepting a metric name does not prove that metric has data or is measured accurately.

For existing resources, adopt the exact ID into state instead of creating duplicates. An illustrative import block for an existing monitor:

```hcl
import {
  to = datadog_monitor.checkout_errors
  id = "123456789"
}
```

The ID above is just an example; the destination resource must be defined and reconciled before applying the import in the right workspace. Never import the same object into multiple places intending to manage it. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

### 8.2. Validate Configuration and Inspect the Plan

A verification sequence in a test project could include:

```text
terraform init
terraform fmt -check
terraform validate
terraform plan -out=reviewed.tfplan
```

These commands are an illustrative sequence, not run automatically in this lesson. They require the right working directory, backend/workspace, and test-environment credentials.

By default, plan reads remote objects, compares with configuration, and proposes changes; plan does not execute proposed changes. Plans can be saved to apply the exact reviewed set of changes. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

When reading a plan, prioritize:

- Are any resources destroyed or replaced unintentionally?
- Do IDs and workspace match inventoried resources?
- Does any query/filter widen scope from one service/env to the whole organization?
- Are lists of processors/widgets/order truncated or reordered unexpectedly?
- Are monitor/SLO dependencies changed, recipients lost, or units altered?
- Do retention, exclusions, or quota changes alter the data window needed for investigation?

If a plan contains unexplained changes, investigate their source before applying. Do not ignore it just because primary resources show "update in-place". An in-place update can still silence a monitor or break pipeline processing.

### 8.3. Check Before Applying

Confirm no concurrent changes invalidated the reviewed plan, especially for shared pipeline order. If re-planning is required, review the new set of changes; do not use approval of an old speculative plan as evidence for every later run.

In an authorized deployment workflow, apply the reviewed set of changes and record results by resource ID. If a partial failure occurs, check already-changed resources and current state before the next run. Never assume everything rolled back just because the job exited non-zero.

### 8.4. Read Back Configuration and Verify Data

| Resource | Read back configuration | Behavior evidence |
| --- | --- | --- |
| Monitor | Query, threshold, scope, routing, and ID | Test condition/state and notification match design |
| Dashboard | Widget list, queries, variables, links | Intended users see data with right scope/units |
| SLO | Type, query or monitor IDs, target/window | SLI has data and interprets properly per chosen measurement |
| Pipeline | Filter, processors, enabled, and order | Test log set gets right fields; out-of-scope events kept as expected |
| Index | Filter, related order, exclusions, and retention/quota | Logs land in right index; kept set remains queryable |

A subsequent plan with no diff confirms configuration alignment within provider-managed scope. It does not replace the behavioral checks in the table.

## 9. Handling Drift and Emergency Changes

Drift is divergence between desired/managed configuration and the remote object. It can come from UI edits, another tool's API calls, default changes, or provider version upgrades.

Do not assume every drift must be overwritten. First determine why the change happened: a valid emergency edit, an unintended edit, or another system having write access to the same object.

### 9.1. When Emergency Edits Happen via UI/API

Record ID, time, actor, before/after configuration, and reason. Once the system stabilizes, reconcile the Terraform source and update it to keep valid changes or revert per a decision with clear ownership.

If you skip this step, the next apply may restore the old configuration. A monitor fixed in the UI while HCL still holds the old threshold does not yet have a unified configuration source.

Audit Trail and CI/CD history can help tie changes to runs and accountable owners. Keep links/evidence instead of copying secrets or sensitive data into notes.

### 9.2. For Shared Configurations

Pipeline order, indexes, and other shared configurations require coordination beyond a single service workspace. Locking one state does not stop another team from editing via another state or the UI.

Design ownership for shared lists and an update workflow that reads back state. If you only want to change checkout's pipeline, separate pipeline definitions from organization-wide order permissions where architecture and process support it.

Do not use an ignore option to hide unexplained differences. You must know which fields are intentionally managed outside Terraform, why, and what evidence ensures overall configuration remains valid.

### 9.3. Upgrade Provider Versions Intentionally

Pin tested versions and read relevant docs/release notes when upgrading. After upgrading, inspect a full plan across managed resources before combining with a major business change.

A changed field default or JSON normalization can produce a wide diff. Distinguish representational changes from meaningful changes, without dismissing the whole diff before knowing which is which.

## 10. Deletion, Replacement, and Recovery

Deleting observability resources can destroy detection or traceability even while applications stay running. Before acting, check consumers and how to transition them to a new resource if needed.

### 10.1. Monitors, Dashboards, and SLOs

If a monitor is referenced by an SLO or composite monitor, handle those dependencies first. If an SLO appears on a dashboard or has associated alerts, update consumers and verify results during transition.

A force delete option does not substitute for inventorying dependencies. A new resource with the same name does not mean old consumers switched to the new ID.

When reverting HCL, inspect the recovery plan to see whether it modifies in place or recreates objects. Reverting code does not guarantee every ID, history, and link returns as before.

### 10.2. Log Indexes and Data

Per Log Indexes documentation, a deleted index cannot be recreated with the same name; logs in a deleted index are no longer queryable as described by the product. Do not use delete/recreate as a routine way to change configuration. [Delete indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#delete-indexes).

Changing exclusions or retention also affects data future investigations can find. Do not assume reverting a filter makes previously unindexed logs reappear. If archives exist, rehydration is a separate operational path that must be verified.

### 10.3. Keep a Practical Recovery Path

Record pre-change state, commits/payloads used, IDs, and owners. Choose recovery steps by impact: restore query/threshold, restore order, switch consumers, or fix source schema.

After recovery, re-run verification checks. "API returned success" or "apply complete" does not confirm dashboards have data, monitors alert, or log fields are normalized as before.

## 11. Diagnosing Common Failures

| Symptom | Check next |
| --- | --- |
| Monitor created but does not alert | Query/units/window/grouping, data, state, missing data, and routing |
| Dashboard created but empty | Metric exists, scope, variables, time range, and read permissions |
| SLO shows unexpected ratio | Type, good/total definition, filter, source monitor, and denominator |
| Custom pipeline has ID but logs unchanged | Enabled, filter, position/order, and conflicting processors |
| New index receives no logs | Which index matched earlier, filter, exclusions/quota, and search time span |
| Apply tries to create an existing named resource | Right org/workspace/state? Was the right ID imported? |
| Pipeline order changed unexpectedly | Shared resource has multiple owners/writers, full list, concurrent updates |
| 403 on only one resource type | Endpoint/permission, credential type, owner, and resource restrictions |
| 409 or dependency error on delete | Referencing resources, concurrent changes, and API conditions |
| UI edit reverted on next run | Terraform/IaC source, commit, runner, and next run's plan |

Keep evidence per resource, request, and timestamp. Never fix a configuration failure by disabling validation or giving Admin credentials to every job without identifying the endpoint and root cause.

## 12. Practice Exercise with a Small Config Bundle

In a dedicated environment, design a bundle containing a test monitor, a one-widget dashboard, one chosen SLO type, and a narrowly scoped log pipeline/index. Prepare synthetic signals and mock logs so expected outcomes are known in advance.

### Step 1 — Build the Profile

Record organization/site, provider version, credential owner, existing resources, and new resources. Choose the management source for each object, and list dependencies and owners of shared log configs.

### Step 2 — Prepare Definitions

Replace mock metrics with verified lab data. For SLOs, choose metric-based or monitor-based and explain why. For logs, build inputs/outputs for in-scope, out-of-scope, missing-field, and conflicting-field cases.

### Step 3 — Inspect Plan and Apply Within Authorized Scope

Check schema and plan; explain each create/update/replace/delete. If adopting an existing resource, import the right ID and inspect the diff before changing functionality.

When applying in a practice environment, save resource IDs and per-step results. On partial failure, inspect current state before proceeding.

### Step 4 — Verify and Make One Small Change

Use the post-apply verification table for all four resource groups. Then change exactly one attribute—such as a widget title or test monitor threshold—and observe the plan showing only an explainable change.

Rehearse controlled drift on a test resource, read the plan, and decide whether to keep or revert the change. Record the final configuration source and verify the next run does not return the system to an unintended state.

### Handover Record

The record includes resources/IDs, owners, management sources, dependencies, definition/provider versions, change scope, configuration results, and behavioral evidence. For logs, explicitly document pipeline/index order, exclusions, and untested data paths.

The goal is for a recipient to edit a resource while understanding related consumers, reading proposed changes, and verifying the system afterward. APIs and Terraform make management repeatable; operational quality comes from accurate signal definitions, clear ownership, and verifying real data.