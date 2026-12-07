# Managing Dashboards, Monitors, and SLOs with Terraform

When dashboards, monitors, and SLOs are edited manually in multiple places, a small tweak can make them describe completely different datasets. The dashboard filters `lab`, a monitor still filters `staging`, and the SLO uses an outdated success definition. Terraform records desired state, previews diffs, and manages relationships across resources through one workflow.

This hands-on lab creates one dashboard, two monitors, and one metric-based SLO for a sample API. You move from a data contract to HCL, run validation and `plan`/`apply` in a learning environment, and then practice handling drift, imports, and resource renames without accidentally creating duplicates.

These snippets are configurations for learners to assemble in a dedicated lab directory. Metric names and tags are assumptions that must be mapped or emitted beforehand; Terraform provisions observability configs, rather than generating traffic or turning an empty query into a trustworthy measurement.

## 1. Goals and management boundaries

Lab deliverables:

| Resource | Role | Source and window |
| --- | --- | --- |
| Dashboard | View request rate, error ratio, and related resource IDs | Source metrics over the viewed timeframe |
| Error ratio monitor | Detect total errors / total requests exceeding threshold | 5-minute window |
| Error count monitor | Track absolute error volume | 5-minute window |
| Availability SLO | Track good / total request ratio | 7-day window, 99.5% lab target |

The two monitors use illustrative thresholds, not tuned production alerts. The count monitor highlights that ratio and absolute volume answer different questions; do not assume both belong on the same paging channel.

```mermaid
flowchart LR
    I[Environment variables and metric contract] --> Q[Locals: scope and queries]
    Q --> M[Two monitors]
    Q --> S[Metric-based SLO]
    Q --> D[Dashboard]
    M -->|Reference IDs| D
    S -->|Reference ID| D
    C[Terraform configuration + state] --> P[Reviewed plan]
    P --> A[Applied per plan]
    A --> V[Verified config and data in Datadog]
```

The SLO here reads metrics directly rather than monitor uptime in `OK` state. Those two SLO types have different semantics; sharing a service name does not make them interchangeable.

### 1.1. One resource has one management owner

A dashboard or monitor must not be managed concurrently by two Terraform states, or by one state plus another tool writing the same fields. Matching display names do not make Terraform adopt an existing remote object automatically.

If an object already exists and needs adoption, use the import workflow later in this guide. If creating new lab objects, use a distinct prefix/tag and document which state owns them. Never create a duplicate object and delete the original just to make resource names in code look cleaner.

### 1.2. Valid HCL does not prove valid data

Distinguish three verification layers:

- Valid HCL syntax and provider schema.
- API accepts the queries and options on the target resources.
- Queries return real data matching the intended scope, unit, and definition.

`terraform validate` does not substitute for the other two layers. A clean `apply` does not prove monitors evaluate traffic properly or that the SLO has sufficient coverage.

## 2. Preparing environment, provider, and state

### 2.1. Choosing an isolated lab environment

You need a Terraform version compatible with the chosen provider and a Datadog account with read/write permissions for the lab resource types. Record organization/site, owner, CLI/provider versions, and state storage location before the first `apply`.

An Agent API key used for submitting telemetry does not grant permissions to manage dashboards, monitors, or SLOs. Provider API/application keys or another authentication mechanism must have permissions suited to the task. Use one organization-approved auth path rather than stacking overlapping credentials.

The provider block below expects API and application keys supplied via the Terraform process environment. Never place real keys into HCL or `lab.tfvars`. The Datadog provider documents authentication and API URL settings in the [provider documentation](https://registry.terraform.io/providers/DataDog/datadog/latest/docs).

### 2.2. Learner configuration directory

Suggested layout:

```text
datadog-iac-lab/
  versions.tf
  variables.tf
  main.tf
  monitors.tf
  slo.tf
  dashboard.tf
  outputs.tf
  lab.tfvars
  .terraform.lock.hcl
```

`.tf` files in the same directory belong to one root configuration; splitting files aids readability without creating separate states or apply steps.

Never commit `.terraform/`, state files, saved plans, crash logs, or credential files to source control. Commit HCL and the dependency lock file per team workflow. If `lab.tfvars` holds only approved non-sensitive inputs, you can version it with code; never assume all `.tfvars` files are safe to commit.

### 2.3. Pinning versions in `versions.tf`

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= <DATADOG_PROVIDER_VERSION>"
    }
  }
}
```

Replace `<DATADOG_PROVIDER_VERSION>` with an exact verified version number before running `init`. This is a required placeholder, not a verbatim runnable constraint. Pick a version supporting all fields used below and read documentation for that exact version.

The dependency lock file records selected providers; version constraints and the lock file work together to keep runs deterministic. [HashiCorp Provider Versioning](https://developer.hashicorp.com/terraform/tutorials/configuration-language/provider-versioning).

Do not run `init -upgrade` blindly on every CI run. Provider upgrades are changes requiring review of release notes, lockfile diffs, and fresh plans.

### 2.4. Local lab state vs. shared state

An individual learner can start with local state inside a protected directory. When multiple people or CI share management, choose a remote backend with access control, versioning/backups, and state locking. Never pass state files around over chat to coordinate applies.

Terraform locks state during writes when the backend supports it; not every backend supports locking. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

A backend lock does not prevent a *different* state from accidentally managing the same remote object. You need both locking and clear ownership rules, not just one.

## 3. Sample service data contract

This lab assumes `shop.requests` receives `COUNT` events from an appropriate source, recorded exactly once per completed request, with tags:

```text
env:lab
service:checkout-api
outcome:ok | error
```

`outcome:error` covers server errors or unhandled exceptions per API contract. `outcome:ok` covers the rest of that request set. Health checks are excluded from this sample scope. A 4xx classified under `ok` by this rule does not imply the user completed a purchase.

Good plus bad counts must equal total requests in the same scope. Never divide downstream error counts by ingress request counts if retries or boundaries differ.

### 3.1. Foundational queries

```text
Total: sum:shop.requests{env:lab,service:checkout-api}.as_count()
Good:  sum:shop.requests{env:lab,service:checkout-api,outcome:ok}.as_count()
Bad:   sum:shop.requests{env:lab,service:checkout-api,outcome:error}.as_count()
```

Check the actual metric's submission type and in-app type, along with how `.as_count()` represents interval sums. Do not take a gauge named `requests` and assume it sums like `COUNT` events.

### 3.2. Ratio monitor and SLO differ in window and unit

The lab's error ratio monitor compares `bad / total` over 5 minutes against `0.05` (5%). The dashboard multiplies the ratio by 100 to display percentages. The SLO tracks `good / total` over 7 days against target `99.5`, since SLO targets use a percentage scale.

For example, 10,000 requests and 40 errors give a 99.6% good ratio. Against a 99.5% target, allowed bad events in that set are 50, with 40 spent. This illustrates event-count math rather than translating directly into downtime minutes.

Missing traffic or missing telemetry requires checking coverage. An existing SLO object and a silent monitor do not prove the service performed well during an unmeasured gap.

## 4. Creating shared variables and queries

### 4.1. `variables.tf`

```hcl
variable "datadog_api_url" {
  type        = string
  description = "API endpoint for the target Datadog site/organization."
}

variable "environment" {
  type    = string
  default = "lab"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9_.-]*$", var.environment))
    error_message = "environment must be a single tag value without filter syntax."
  }
}

variable "service_name" {
  type    = string
  default = "checkout-api"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9_.-]*$", var.service_name))
    error_message = "service_name must be a single normalized tag value."
  }
}

variable "name_prefix" {
  type    = string
  default = "dd-iac-lab"
}
```

Validation keeps the two values interpolated into metric filters constrained per the lab contract. If your environment needs other tag characters, design and test proper escaping/quoting rather than letting arbitrary strings into filter expressions.

### 4.2. `main.tf`

```hcl
provider "datadog" {
  api_url = var.datadog_api_url
}

locals {
  scope = "env:${var.environment},service:${var.service_name}"

  total_count = "sum:shop.requests{${local.scope}}.as_count()"
  good_count  = "sum:shop.requests{${local.scope},outcome:ok}.as_count()"
  bad_count   = "sum:shop.requests{${local.scope},outcome:error}.as_count()"
  total_rate  = "sum:shop.requests{${local.scope}}.as_rate()"

  ratio_warning  = 0.02
  ratio_critical = 0.05
  count_critical = 50

  resource_tags = [
    "env:${var.environment}",
    "service:${var.service_name}",
    "team:learning-platform",
    "managed-by:terraform",
    "project:${var.name_prefix}"
  ]
}
```

Supply credentials via your runtime's secret injection; under standard setup, the provider reads API/application keys from `DD_API_KEY` and `DD_APP_KEY`. Never print them in CI debug logs or outputs.

`api_url` must be the site's API endpoint, not a dashboard URL or environment name. Verify the endpoint against your organization before planning; a wrong site causes auth errors or targets the wrong org.

Tags attached to monitors/SLOs help organize assets. They do not add tags to source metrics or alter query filters; query scope lives inside the query strings above.

### 4.3. `lab.tfvars`

```hcl
datadog_api_url = "https://api.datadoghq.com/"
environment     = "lab"
service_name    = "checkout-api"
name_prefix     = "dd-iac-lab"
```

The API URL shown is for US1; replace it if your organization is on another site. This file contains no credentials. Pick a unique prefix if multiple learners share an organization, and keep separate states for each resource set.

## 5. Declaring two monitors in `monitors.tf`

### 5.1. Window-wide error ratio

```hcl
resource "datadog_monitor" "error_ratio" {
  name = "[${var.name_prefix}] ${var.service_name} error ratio > 5%"
  type = "query alert"

  query = "sum(last_5m):${local.bad_count} / ${local.total_count} > ${local.ratio_critical}"

  message = <<-EOT
    Scope: ${local.scope}.
    Compare errors and total requests within the same 5-minute window.
    Inspect traffic, deployments, and logs/traces before concluding a root cause.
    Ratios with zero denominator or missing telemetry must be investigated separately.
  EOT

  monitor_thresholds {
    warning  = local.ratio_warning
    critical = local.ratio_critical
  }

  include_tags        = true
  require_full_window = false
  on_missing_data     = "show_no_data"
  renotify_interval   = 0
  tags                = local.resource_tags
}
```

The query and `monitor_thresholds.critical` reference the same local so the query threshold never drifts from the threshold block. If changing thresholds, update the title mentioning `5%` too so readers aren't misled by stale names.

In monitors using arithmetic with `.as_count()`, Datadog uses an evaluation path that sums over time before dividing. With `sum(last_5m)`, this query evaluates `total bad / total requests` over the window. [as_count in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

For instance, one bucket with 1,000 requests / 10 errors and another with 10 requests / 5 errors give an overall ratio of `15 / 1,010` (~1.49%), not the average of `1%` and `50%`.

Verify `on_missing_data` and full-window options for your monitor type and provider version. This lab sets missing evaluations to show no data and disables full-window gating; that alone does not define a complete telemetry-loss alerting policy.

### 5.2. Absolute error count

```hcl
resource "datadog_monitor" "error_count" {
  name = "[${var.name_prefix}] ${var.service_name} more than 50 errors in 5m"
  type = "query alert"

  query = "sum(last_5m):${local.bad_count} > ${local.count_critical}"

  message = <<-EOT
    Scope: ${local.scope}.
    Error count exceeded the lab threshold over a 5-minute window.
    Compare total requests and error ratio to understand impact.
  EOT

  monitor_thresholds {
    critical = local.count_critical
  }

  include_tags        = true
  require_full_window = false
  on_missing_data     = "show_no_data"
  renotify_interval   = 0
  tags                = local.resource_tags
}
```

One error in one request is a 100% ratio with tiny count; 100 errors in one million requests is a tiny ratio with significant absolute errors. The two monitors illustrate that distinction. In real operations, add minimum-traffic guards, impact tiers, and appropriate routing rather than paging identically on both.

The provider schema defines queries, thresholds, and options; monitor queries may be API-validated during `plan` depending on configuration and provider support. Never disable validation just to push through a rejected query. [datadog_monitor Resource](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/monitor).

### 5.3. Resource configuration vs. actual notification delivery

These sample messages contain no notification handles. However, your organization may have tag-based or monitor-type routing rules. Check lab routing paths before creating and testing alert states; never use real on-call channels as a default playground.

`renotify_interval = 0` does not disable the monitor. Test data can still trigger state transitions. When testing routing, run a scoped test with a lab recipient and record both trigger and recovery.

## 6. Declaring a metric-based SLO in `slo.tf`

```hcl
locals {
  slo_target  = 99.5
  slo_warning = 99.7
}

resource "datadog_service_level_objective" "availability" {
  name        = "[${var.name_prefix}] ${var.service_name} server availability"
  type        = "metric"
  description = "Good / total completed API requests; env=${var.environment}. Does not represent the entire user journey."

  query {
    numerator   = local.good_count
    denominator = local.total_count
  }

  thresholds {
    timeframe = "7d"
    target    = local.slo_target
    warning   = local.slo_warning
  }

  timeframe         = "7d"
  target_threshold  = local.slo_target
  warning_threshold = local.slo_warning
  tags              = local.resource_tags
}
```

The provider offers `datadog_service_level_objective` for metric-based SLOs with numerator/denominator and thresholds. SLO `warning` must be higher than `target`, and top-level primary timeframe fields must align with the matching `thresholds` block. [Terraform SLO Resource](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/service_level_objective).

Do not feed the error-ratio monitor's `ALERT`/`OK` state as the good-event numerator here. This SLO measures from the metric contract; monitors evaluate short windows and separate conditions.

### 6.1. Changing an SLO target is a meaningful change

Changing 99.5% to 99.9% alters the error budget and how teams interpret results. Do not treat it as tweaking a number to tidy up a plan. Record the rationale, scope, and owner during review.

If changing the scope or `good` definition, mark the semantic boundary timestamp. Changing filters while keeping the same name does not make before/after history comparable.

### 6.2. Accounting for missing data

A newly created SLO does not automatically have seven days of valid data. Check how long the metric has been emitted, coverage, zero/missing policies, and data retention.

A valid query with zero events must be presented as a measurement limitation. Never emit fake good events to turn an SLO green while real telemetry is absent.

## 7. Declaring the dashboard in `dashboard.tf`

This lab uses `datadog_dashboard` with typed HCL schema, tracking each widget cleanly and referencing resource IDs directly. `datadog_dashboard_json` is an alternative; never manage the same dashboard with both resource types.

```hcl
resource "datadog_dashboard" "checkout" {
  title       = "[${var.name_prefix}] ${var.service_name} — ${var.environment}"
  layout_type = "ordered"
  description = "Managed by Terraform. Owner: learning-platform. Metric contract: completed API requests, outcome ok/error."

  widget {
    note_definition {
      content = <<-EOT
        Scope: ${local.scope}
        Request rate: requests/second. Error chart: percent per bucket.
        Monitor ratio ID: ${datadog_monitor.error_ratio.id}
        Monitor count ID: ${datadog_monitor.error_count.id}
        Metric SLO ID: ${datadog_service_level_objective.availability.id}
        SLO: good/total completed requests over 7d, target ${local.slo_target}%.
        Do not average per-bucket error percentages as the overall period rate.
      EOT
    }
  }

  widget {
    timeseries_definition {
      title = "Completed requests / second"

      request {
        display_type = "line"

        formula {
          formula_expression = "traffic"
        }

        query {
          metric_query {
            name        = "traffic"
            data_source = "metrics"
            query       = local.total_rate
          }
        }
      }
    }
  }

  widget {
    timeseries_definition {
      title = "Server errors / completed requests (% per bucket)"

      request {
        display_type = "line"

        formula {
          formula_expression = "100 * errors / total"
        }

        query {
          metric_query {
            name        = "errors"
            data_source = "metrics"
            query       = local.bad_count
          }
        }

        query {
          metric_query {
            name        = "total"
            data_source = "metrics"
            query       = local.total_count
          }
        }
      }
    }
  }
}
```

Widget structures, metric queries, and formulas are supported by the provider's dashboard resource. Check the schema for your pinned provider version when adding other widget types or options. [datadog_dashboard Resource](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/dashboard).

The dashboard fixes its scope to this state's inputs without an environment dropdown, preventing a reader from switching the dashboard to another environment while monitors and SLOs stay fixed on `lab`.

### 7.1. References create real dependencies

Because the dashboard references monitor and SLO IDs, Terraform understands the dependency graph automatically. You do not need to apply once, copy IDs by hand, and commit hardcoded IDs into HCL.

Keep dependency direction clear. If monitor messages reference the dashboard URL while the dashboard references monitor IDs, you create a dependency cycle. If bidirectional links are required, redesign the structure; do not add `depends_on` randomly because it cannot break a data cycle.

### 7.2. Resource metadata is not metric data tags

Do not assume every resource type accepts the exact same `tags` list or permissions schema. The sample dashboard places owner/scope in its description and note widget; monitors and SLOs use `tags` from `locals` per their schemas.

Edit permissions or restriction policies, if managed via Terraform, require separate configuration checked against the provider/API. A `managed-by:terraform` tag does not stop someone from editing a resource in the UI.

## 8. Outputs and first plan

### 8.1. `outputs.tf`

```hcl
output "dashboard_id" {
  value = datadog_dashboard.checkout.id
}

output "dashboard_url" {
  value = datadog_dashboard.checkout.url
}

output "monitor_ids" {
  value = {
    error_ratio = datadog_monitor.error_ratio.id
    error_count = datadog_monitor.error_count.id
  }
}

output "slo_id" {
  value = datadog_service_level_objective.availability.id
}
```

Outputs aid handoff and reconciling real remote objects. Never output credentials or raw provider configs just for debugging convenience.

### 8.2. Init, format, and validate

After replacing the provider version placeholder and setting auth env vars:

```shell
terraform init
terraform fmt -check -recursive
terraform validate
```

If formatting fails, run `terraform fmt` in the lab folder and inspect the diff. `validate` checks syntax and schema against the installed provider, not whether queries return expected data.

Keep `.terraform.lock.hcl` generated by `init` and verify the recorded provider/version. Subsequent runs must use the exact reviewed lock file.

### 8.3. Creating and reading a saved plan

```shell
terraform plan -var-file=lab.tfvars -out=review.tfplan
terraform show -no-color review.tfplan
```

With a fresh lab state and only these resources, expect four objects to be created: two monitors, one SLO, and one dashboard. If importing or modifying existing state, verify against actual circumstances rather than assuming the count is always four.

Unknown IDs prior to `apply` are normal. Inspect site/inputs, queries, thresholds, missing-data options, SLO targets, and `create`/`update`/`delete`/`replace` actions. Reading only the summary line is not enough to evaluate a change.

Terraform lets you save plans so `apply` executes that exact reviewed artifact; treat saved plans as artifacts that can hold sensitive config details. [terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

If config or inputs change after review, generate and inspect a fresh plan. Never apply a stale plan just because its filename is still `review.tfplan`.

## 9. Applying and verifying both configuration and behavior

### 9.1. Applying the exact reviewed saved plan

Once the plan aligns with lab scope and team review:

```shell
terraform apply review.tfplan
terraform output
```

Applying a saved plan executes the exact reviewed plan; review happens *before* this step. Do not replace it with a plain `apply` that re-plans if your workflow requires executing the reviewed artifact.

If `apply` fails partway through, some resources may already be created or updated. Read the error, state, and actual IDs, then generate a new plan once you understand the state. Never delete state and re-run to "start clean," because created objects still exist in Datadog.

### 9.2. Verifying real objects by ID

Use the outputs and open the exact site. Check:

| Object | What to verify |
| --- | --- |
| Dashboard | Scope, rate unit, percentage formula, and IDs in the note |
| Ratio monitor | 5m query, 0.02/0.05 thresholds, missing-data setting |
| Count monitor | Threshold 50 errors in 5m (not 50 errors/second) |
| SLO | Metric-based, `good`/`total`, 7d window, 99.5% target |

Inspect source data for a window with known traffic. If a widget is empty, verify metrics/tags/timeframe before widening HCL filters.

After verifying the live objects:

```shell
terraform plan -var-file=lab.tfvars -detailed-exitcode
```

`-detailed-exitcode` returns `0` for no changes, `1` for errors, and `2` for a non-empty plan. CI pipelines must handle these codes properly. [terraform plan exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan#other-options).

A clean plan proves config matches state as read by the provider—not that the SLO meets target or that alerts have been tested.

### 9.3. Testing behavior with bounded data

Prepare lab traffic or a metric emitter matching the contract, record timestamps, and wait for evaluation windows. Illustrative distinct test sets:

| Total requests | Errors | Error ratio | What to distinguish |
| ---: | ---: | ---: | --- |
| 500 | 5 | 1% | Below all illustrative thresholds |
| 200 | 20 | 10% | Ratio exceeds 5%, count stays below 50 |
| 10,000 | 60 | 0.6% | Count exceeds 50, ratio below 2% warning |
| 0 | 0 | Undefined | Cannot infer 100% service success |

These numbers are lab exercises—no heavy load on a real service is needed. If windows overlap or other traffic runs, monitors evaluate the entire window contents, not just your latest batch.

Verify warnings, alerts, and recoveries against actual queries. For the SLO, check `good`/`total` over the measured period rather than treating the 5-minute monitor status as a 7-day ratio.

## 10. Handling drift via a small intentional change

### 10.1. Introducing drift on a lab resource

After the baseline apply, pick the ratio monitor owned by this state and edit one easily verifiable field in the UI—for instance, changing warning from `2%` (`0.02`) to `3%` (`0.03`). Record the ID, field, and timestamp; do this strictly inside your lab scope.

Re-run `plan` with the same inputs. Terraform should detect the diff between desired HCL and live remote state. Distinguish manual UI edits from provider defaults/normalization diffs.

If no diff appears, check whether you are in the right directory/state, targeting the right org/ID, modifying a provider-managed field, or hitting an `ignore_changes` rule. Do not assume drift detection is broken from one misplaced command.

### 10.2. Choosing which source of truth wins

Two valid resolutions depending on intent:

- Keep HCL as desired state: review the plan restoring warning back to code's value, then apply it.
- Accept the UI change: update HCL through code review—checking related queries/thresholds/titles—and generate a new plan.

Never leave an emergency UI edit unreconciled for days while continuing unrelated applies as if code reflected reality. Document the change and bring it back under one workflow.

### 10.3. Do not mask critical drift

Broad `ignore_changes` on queries, thresholds, or whole resources can silence plans while semantics silently diverge. Use ignore rules only with an explicit owner, clear rationale, and understanding of provider/API behavior for your version.

Governance tags added externally by another system might justify a separate ownership pattern; that does not justify ignoring all tags and options. A clean plan achieved by ignoring critical fields fails the lab criteria.

## 11. Adopting an existing resource with import

This section shows how to adopt an unmanaged object—not something to re-run on the four resources already in state. Before importing, verify the object is not owned by another state/tool and identify the owner taking it over.

### 11.1. Writing configuration matching the existing object

Inspect the target monitor and record its ID, query/type, thresholds, message, tags, and options. Write a resource block matching the intended state; never copy the ratio monitor template onto a monitor with a completely different type and meaning.

Example `import` block for an unmanaged monitor:

```hcl
import {
  to = datadog_monitor.error_ratio
  id = "<EXISTING_MONITOR_ID>"
}
```

Replace the ID with the verified value. The resource `datadog_monitor.error_ratio` must exist in HCL and must not already be bound to another remote object in this state.

Terraform supports declarative `import` blocks in the plan/apply cycle; ID formats depend on the resource/provider. [Import Block](https://developer.hashicorp.com/terraform/language/block/import).

### 11.2. Reading both the import and accompanying updates

```shell
terraform plan -var-file=lab.tfvars -out=adopt.tfplan
terraform show -no-color adopt.tfplan
```

The plan may both import the object into state and propose field updates to match your HCL. Seeing `import` does not mean `apply` is read-only. If you want zero semantic changes during adoption, adjust HCL and re-plan until the actions match your intent.

After applying the reviewed plan, verify the ID before/after and run a fresh verification plan. Document which state now owns the object. Dashboards and SLOs follow the same adoption pattern using each resource's ID and import schema.

### 11.3. Importing does not reconstruct design intent

Importing cannot tell you why a threshold was chosen, who gets paged, or whether the query actually covers the service. Nor does Terraform infer business relationships across objects from IDs alone. [HashiCorp State Import Limits](https://developer.hashicorp.com/terraform/tutorials/state/state-import).

Add contract descriptions, owners, and code references explicitly. Putting an object under Terraform does not finish understanding or validating it.

## 12. Changing a resource address while keeping the remote object

The label `error_ratio` in `datadog_monitor.error_ratio` is a Terraform resource address—distinct from Datadog's display `name` and remote object ID. Renaming each one has different consequences.

Suppose you want to rename the resource label to `server_error_ratio` for clarity. Rename the resource block, update all references in the dashboard and outputs, and add:

```hcl
moved {
  from = datadog_monitor.error_ratio
  to   = datadog_monitor.server_error_ratio
}
```

Inspect the plan to confirm Terraform treats it as an address move with zero unintended destroy/create. Renaming the block alone does not tell Terraform to preserve the existing object.

A `moved` block informs Terraform of address refactoring so it updates state mappings instead of destroying/recreating when compatible. [Refactor Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Keep `moved` blocks as long as states using older config versions might still upgrade along that path. When refactoring into modules or `for_each`, map exact instance addresses rather than relying on matching display names.

An actual replacement changes the remote ID, breaking external links/references and team workflows. Inspect which attributes force replacement and check external systems referencing IDs before proceeding.

## 13. Moving the workflow into CI with managed state and credentials

Suggested pipeline flow:

```text
Pull request
  → init with matching provider lock and backend
  → fmt / validate
  → plan against the right environment
  → inspect diff, especially delete/replace/query/target/routing
  → apply the matching saved plan per team approval process
  → verification plan and live data/object checks
```

Run `init` before `validate` so the job loads the proper provider and backend. Keep steps ordered by dependencies and tie outputs to the reviewed code revision.

### 13.1. Plan and apply inputs must target the same environment

Keep code revision, lock file, backend/state, organization/site, and var files aligned. A saved plan cannot be shared across `lab` and `prod` just because HCL looks similar.

Separate states along team-defined owner/environment boundaries. Terraform workspaces organize state files, yet do not automatically isolate credentials, permissions, or approval gates. Never swap one `environment` variable inside the same state and imagine you now manage an independent second environment.

### 13.2. Credentials and plan/state artifacts

Scope secret injection tightly per job and environment. Only apply jobs should carry write permissions under your org's access model; `plan` may need read and API-validation access, so grant permissions matching actual operations.

`sensitive` hides values from certain console outputs; it does not encrypt or scrub them from state or saved plans. HashiCorp warns that state and saved plans can contain sensitive data and must be protected accordingly. [Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Never upload full state or plan JSON to public artifact stores for convenient review. Restrict access, retention, and logs as needed. Protecting HCL/lock files in Git does not replace protecting the state backend.

### 13.3. One write at a time per state

Use backend locking and CI concurrency controls for a given state. If a lock persists, find the active run holding it before doing anything—never pass `-lock=false` to force past it.

State locks do not prevent someone from editing objects in the Datadog UI, so ownership rules and emergency-change workflows are still required. After a partial failed apply, the next run must inspect live state rather than reusing a stale plan artifact.

## 14. Common lab pitfalls

| Symptom | What to verify |
| --- | --- |
| `init` rejects version constraint | Placeholder replaced, version exists, registry/network access, compatible CLI |
| `validate` rejects a supported-looking field | Pinned provider version differs from the doc version you read |
| `plan` fails API query validation | Monitor type, syntax, modifiers, thresholds, and scope |
| 401/403 or resource read failure | Auth method, site/organization match, and effective permissions |
| `apply` creates duplicate of existing object | Object not imported, or wrong state/address/ownership |
| Post-apply `plan` always diffs the same field | Defaults/normalization, provider version, or external system managing that field |
| Dashboard green while monitor alerts | Units, aggregation, scope, and window alignment between the two formulas |
| SLO shows no data | Metric contract, `good`/`total`, timeframe, coverage, data availability |
| Rename triggers destroy/create | Missing `moved` block or wrong address/ID mapping |
| Monitor deletion blocked by dependencies | References inside/outside state and unlink plan |

Do not disable validation or force-delete as a first reflex. Preserve exact error messages, resource addresses, IDs, and versions to fix the exact cause.

Whenever a plan unexpectedly proposes deleting many objects, stop any dependent apply and verify working directory, backend, workspace, var file, and code revision. A context mistake can have massive blast radius even from a tiny file diff.

## 15. Acceptance and cleaning up lab resources

### 15.1. Learner completion criteria

| Area | Met when |
| --- | --- |
| Data contract | Can explain `good`/`bad`/`total`, units, and boundaries |
| Configuration | All four objects share consistent scope, queries, thresholds, and targets |
| Versioning | Specific provider version and lock file documented |
| State | Know which backend/state owns which IDs, with no dual ownership |
| Plan/apply | Saved plan reviewed, applied faithfully, and re-verified |
| Behavior | Distinguish ratio vs. count, warning/alert/recovery, and no data |
| Drift | Detect UI changes and reconcile back to code |
| Adoption/refactor | Know when to use `import` vs. `moved`, checking IDs before/after |
| Credentials | No secrets or sensitive state/plan artifacts exposed improperly |

Short handoff template:

```text
Organization/site and environment:
Code revision / Terraform / provider / lock file:
Backend/state owner:
Dashboard ID, monitor IDs, and SLO ID:
Metric contract, target, and limits:
Plans/applies executed, timestamps, and outcomes:
Data window reconciled, timezone:
Drift/import/move tests and evidence:
Untested items:
Decision to retain or destroy lab resources:
```

### 15.2. Cleaning up via a scoped destroy plan

If this state is dedicated solely to lab resources and no longer needed, generate a destroy plan:

```shell
terraform plan -destroy -var-file=lab.tfvars -out=destroy.tfplan
terraform show -no-color destroy.tfplan
```

Verify exact IDs, dependencies, and impact on anything outside this state. Once scoped cleanup is confirmed, execute that plan:

```shell
terraform apply destroy.tfplan
```

If another dashboard, SLO, monitor, or operational workflow still references any resource, resolve those dependencies with its owner first. Never enable force-delete just to push lab cleanup through.

### 15.3. Removing from state differs from destroying an object

`terraform state rm` removes a binding from state while leaving the remote object alive; if the resource block stays in HCL, the next `plan` will propose creating another object. [terraform state rm](https://developer.hashicorp.com/terraform/cli/commands/state/rm).

Therefore, never use `state rm` to clean up dashboards, monitors, or SLOs. Handing ownership outside Terraform also requires updating ownership metadata and removing HCL blocks cleanly, unlike a destroy plan.

The valuable outcome of this lab is a reviewable, applied configuration reconciled against real remote objects, plus the ability to explain why every query and threshold exists. Managing observability with Terraform preserves operational intent as dashboards, monitors, and SLOs evolve alongside the system.
