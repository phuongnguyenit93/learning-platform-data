# Managing Resources with the Datadog Terraform Provider

The Datadog Terraform provider lets you describe observability resources using configuration that can be stored in Git, diffed, and applied repeatably. A monitor or dashboard can thus be maintained alongside clear ownership, queries, tags, and change history.

To use it properly, you need to understand both desired configuration and how Terraform tracks real resources through state. Copying a resource block and running apply is not enough to manage the lifecycle of existing resources.

This lesson uses two learning resources: a metric monitor and a dashboard for service `checkout`, environment `learning`. Any create, edit, import, or delete commands in examples are executed only against authorized targets and when the corresponding work is permitted.

## 1. The Provider Manages Observability Configuration

The Datadog provider works with the Datadog API to manage supported resources, such as dashboards, monitors, and log configurations. [Datadog Terraform Integration](https://docs.datadoghq.com/integrations/terraform/).

Distinguish two tracks of work:

| Track | Example |
| --- | --- |
| Telemetry collection | Agent or application sends metrics, logs, traces |
| Observability resource management | Terraform creates monitors, dashboards, or related configs |

Creating a dashboard with Terraform does not make an application start sending data. Creating a valid monitor also does not guarantee its query has live data.

In this example, the metric `learning.checkout.queue_depth` must be emitted by a learning source if you want the graph and monitor to have data. Terraform only describes the resources that consume that metric.

The main benefit is managing changes in a reviewable, reusable, and reconcilable way. Query quality, thresholds, and investigation workflows still require operator judgment.

## 2. Five Components to Distinguish

```text
Terraform configuration
→ Terraform CLI and Datadog provider
→ Datadog API
→ real resources in the organization

State:
Maps addresses in configuration to real resources.
```

| Component | Role |
| --- | --- |
| Configuration | Describes desired state |
| Provider | Implements reading and changing via API |
| Remote resource | Real monitor/dashboard inside Datadog |
| State | Holds mappings and info Terraform needs to manage |
| Plan | Proposes changes for a single run |

Terraform uses state to map real resources to configuration and determine relevant changes. [Terraform State](https://developer.hashicorp.com/terraform/language/state).

Example:

```text
Terraform address:
datadog_monitor.queue_depth

Datadog ID:
ID of the real monitor tracked in state.

Datadog display name:
[learning] checkout queue depth
```

These three values are not interchangeable. Changing the display name is not changing the Terraform address. A UI monitor with the same name is also not automatically adopted as the resource block's target.

Maintaining exact mappings is fundamental to avoiding duplicate creation or unintended edits.

## 3. Provider Declaration Is Different from Connection Configuration

`required_providers` specifies providers to install, their sources, and version constraints. The `provider` block supplies configuration used when interacting with the target system. [Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements).

Example `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= 4.31.0"
    }
  }
}
```

The example pins provider 4.31.0 to match the resource documentation referenced in this lesson; do not treat this as a promise that it is always the latest version. Choose a toolchain maintained by the project and consult the documentation for the version in use. [Provider 4.31.0](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/index.md).

The CLI constraint above covers the syntax level of the examples, including the import block later. It does not replace project decisions on updating the CLI.

Example `providers.tf`:

```hcl
provider "datadog" {
  api_url = var.datadog_api_url
}
```

For EU1:

```hcl
variable "datadog_api_url" {
  type        = string
  description = "Datadog API base URL for the target organization"
  default     = "https://api.datadoghq.eu/"
}
```

Use the API base of the right Datadog site, not the login page URL, and do not append `/api/v2` to `api_url`. The provider chooses the operations it supports. [Provider Configuration](https://docs.datadoghq.com/integrations/terraform/#configuration).

A `DD_SITE` variable used for the Agent or another SDK should not be assumed to configure the provider properly. Verify Terraform's effective configuration.

## 4. Authenticate According to the Project's Chosen Method

For the key-pair method, the provider can read `DD_API_KEY` and `DD_APP_KEY` from the environment to avoid copying secrets into the provider block. [Datadog Terraform Setup](https://docs.datadoghq.com/integrations/terraform/#configuration).

Secret sources must be provisioned for the session or runner through the organization's mechanism. Never write real values into `.tf` files, example files, shared commands, or logs.

Provider 4.31.0 also documents methods such as bearer token, Workload Identity Federation, and pup login integration, each with its own configuration conditions. Not every organization or provider version has the same capabilities. [Datadog Provider Authentication](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/index.md).

A configuration sheet can record:

```text
Target organization:
Datadog site and API base:
Authentication method:
Execution identity:
Read/write permissions needed for resources:
Secret or identity source:
Backend/state used:
```

Never write credential values into the sheet.

Credentials for organization A must not be swapped with credentials for organization B just because both share a site. Similarly, changing an environment variable in a query does not change which organization the provider manages.

Keep automation permissions aligned with assigned resources. Do not use a query error or wrong site as an excuse to grant broad permissions without identifying the root cause.

## 5. Organizing the Example into a Small Root Configuration

An illustrative structure:

```text
observability-learning/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── monitors.tf
├── dashboards.tf
├── outputs.tf
└── .terraform.lock.hcl
```

All `.tf` files in a root configuration participate together; splitting files aids readability, not creating independent runs.

`.terraform.lock.hcl` records provider dependency selections and should be placed in version control to review dependency changes. `terraform init` creates/updates this file according to constraints and locked selections. [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock).

Distinguish:

| Committed to Git per project workflow | Managed outside Git as operational data |
| --- | --- |
| Resource definitions | State and state backups |
| Variables without secrets | Saved plan files |
| Module code | Credential values |
| Dependency lock file | Caches/provider binaries in `.terraform` |
| Usage documentation | Outputs containing sensitive data |

A file named `terraform.tfvars` is not inherently safe or unsafe; its contents determine that. If used, put only appropriate non-secret configuration into the repository and keep secrets in the chosen mechanism.

Do not delete the lock file just to make a dependency error disappear. First understand version constraints, execution platforms, and proposed changes.

## 6. Declaring Shared Variables and Tags

Additional `variables.tf` example:

```hcl
variable "environment" {
  type        = string
  description = "Environment represented by the learning resources"
  default     = "learning"

  validation {
    condition     = var.environment == "learning"
    error_message = "This example is restricted to the learning environment."
  }
}

variable "service_name" {
  type        = string
  description = "Service used by the learning queries"
  default     = "checkout"
}

variable "queue_depth_critical" {
  type        = number
  description = "Illustrative critical queue depth threshold"
  default     = 20

  validation {
    condition     = var.queue_depth_critical > 0
    error_message = "The illustrative threshold must be positive."
  }
}
```

The environment validation is an example guard to avoid accidentally changing labels during practice. It is not a credential or permission boundary in Datadog.

Example `locals.tf`:

```hcl
locals {
  common_tags = [
    format("env:%s", var.environment),
    format("service:%s", var.service_name),
    "team:checkout",
    "managed_by:terraform",
    "exercise:provider-basics"
  ]

  queue_metric = "learning.checkout.queue_depth"
}
```

Tags show scope and ownership, yet a `managed_by:terraform` tag does not lock a resource against UI edits.

Choose conventions so operators can trace the management source and contact the right team. Never put customer IDs or secrets into tags as resource identifiers.

## 7. Creating a Learning Monitor

The `datadog_monitor` resource manages monitors with fields such as name, type, query, message, and thresholds. Provider 4.31.0 docs include `draft_status`; a value of `draft` creates a draft monitor and does not send notifications under that mechanism. [Monitor Resource](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md).

Example `monitors.tf`:

```hcl
resource "datadog_monitor" "queue_depth" {
  name = format("[%s] %s queue depth", var.environment, var.service_name)
  type = "metric alert"

  query = format(
    "avg(last_5m):avg:%s{env:%s,service:%s} > %s",
    local.queue_metric,
    var.environment,
    var.service_name,
    var.queue_depth_critical
  )

  message = "Learning monitor. Owner: checkout. Inspect queue depth and incoming workload."

  monitor_thresholds {
    critical = var.queue_depth_critical
  }

  draft_status        = "draft"
  notify_no_data      = false
  require_full_window = false
  include_tags        = true

  tags = local.common_tags
}
```

The same variable drives both the comparison in `query` and `critical`, preventing editing a threshold in one place while missing the other.

These choices are learning examples:

| Choice | What to review |
| --- | --- |
| `last_5m` | Selected evaluation window |
| Two `avg`s | Time and series aggregation |
| Env/service filter | Data scope |
| Critical 20 | Illustrative threshold, not a production recommendation |
| Do not notify on no data | Not used here to detect telemetry loss |
| Draft | Step for learning resource management before live notifications |

Creating a monitor does not replace verifying the metric exists and the query is meaningful.

To move a monitor into live operation, separately decide evaluation rules, no-data handling, notifications, owner, and verification data. Do not merely toggle `draft_status` and treat a lesson snippet as production-ready alerting.

## 8. Creating a JSON Dashboard and Referencing the Monitor by ID

The provider includes `datadog_dashboard_json` to manage a dashboard from a JSON definition. [Dashboard JSON Resource](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/dashboard_json.md).

Use `jsonencode` to generate JSON from HCL instead of manual string concatenation:

```hcl
resource "datadog_dashboard_json" "checkout" {
  dashboard = jsonencode({
    title       = format("[%s] %s learning dashboard", var.environment, var.service_name)
    description = "Learning resources managed by Terraform."
    layout_type = "ordered"

    widgets = [
      {
        definition = {
          type  = "timeseries"
          title = "Queue depth"

          requests = [
            {
              q = format(
                "avg:%s{env:%s,service:%s}",
                local.queue_metric,
                var.environment,
                var.service_name
              )
              display_type = "line"
            }
          ]
        }

        layout = {
          x      = 0
          y      = 0
          width  = 6
          height = 3
        }
      },
      {
        definition = {
          type     = "alert_value"
          title    = "Learning monitor"
          alert_id = tostring(datadog_monitor.queue_depth.id)
        }

        layout = {
          x      = 6
          y      = 0
          width  = 3
          height = 3
        }
      }
    ]
  })
}
```

The key point is:

```hcl
alert_id = tostring(datadog_monitor.queue_depth.id)
```

This reference links the dashboard to the monitor managed by this configuration. Never copy a hardcoded monitor ID from the UI and hope it works across every environment.

Terraform tracks relationships through data references. If the monitor ID is not known before apply, the plan may display an unknown value; that is different from a missing-ID error.

Do not add a reverse reference from monitor back to dashboard if it creates a dependency cycle. Structure references according to real data needs.

`jsonencode` produces syntactically valid JSON, but does not prove every widget/query matches Datadog schemas or semantics. Plan inspection and post-creation verification are still required.

## 9. Outputting Identifiers for Handover

Example `outputs.tf`:

```hcl
output "queue_depth_monitor_id" {
  description = "ID of the managed learning monitor"
  value       = datadog_monitor.queue_depth.id
}

output "checkout_dashboard_id" {
  description = "ID of the managed learning dashboard"
  value       = datadog_dashboard_json.checkout.id
}
```

Identifiers help correlate real resources, tickets, and operational docs. Never use outputs to distribute secrets.

A handover should also include:

```text
Configuration path:
Organization/site:
Backend/state:
Resource addresses:
Datadog IDs:
Owner:
Purpose and limits:
How to make changes:
```

Do not send only the monitor name. Names can change or collide with other resources, whereas management requires the exact address and remote ID.

## 10. Initializing, Formatting, and Validating Configuration

In the prepared example directory, a typical sequence is:

```shell
terraform init
terraform fmt -check
terraform validate
terraform plan -out=learning.tfplan
terraform show learning.tfplan
```

These commands illustrate a workflow, not executed outputs of this lesson.

`init` prepares the working directory and providers. `fmt -check` checks formatting; when formatting needs fixing, `terraform fmt` can be used per workflow.

`validate` checks syntactic validity and internal consistency, without verifying remote services or real data. `plan` evaluates configuration against the target context. [Terraform Validate](https://developer.hashicorp.com/terraform/cli/commands/validate).

For monitors, the provider can validate queries via the API during plan under its documented default settings. Thus, plan may require connectivity and appropriate permissions; passing validate does not prove Datadog accepts the query. [Monitor Query Validation](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md).

Do not disable validation just to bypass an unexplained query error. Diagnose syntax, metric/query type, or access permissions first.

Nor should you assume plan is a purely offline operation. It reads remote information per Terraform/provider mechanisms, even though it does not apply proposed resource changes.


## 11. Reading a Plan by Operational Impact

By default, `terraform plan` reads relevant remote state, compares with configuration, and proposes actions. Plan itself does not apply those proposed changes. [Terraform Plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

If the new root configuration only defines the two sample resources and state does not yet manage them, we expect creation of the monitor and dashboard. Never treat "2 to add" as sufficient permission to apply: inspect the exact two resources and their contents.

Read in order:

1. Right organization/site and state?
2. Do resource addresses match the task scope?
3. Are there unintended deletes or replacements?
4. Do queries and tags widen scope?
5. Does the monitor change draft/published status or notifications?
6. Does the dashboard reference the right monitor?
7. Are values unknown before apply reasonable?

Common symbols:

| Symbol | What to understand |
| --- | --- |
| `+` | Create new |
| `~` | Update existing resource |
| `-` | Delete |
| Combined create/delete symbols | Replace; inspect order and reason |
| `known after apply` | Value available only after execution, such as a new ID |

For example, a query narrowing to learning while the message unexpectedly adds a notification handle is still a significant change. Reading only thresholds would miss the notification impact.

A technically valid plan does not prove a threshold of 20 is right for a live system.

## 12. Applying the Right Plan and Verifying After Changes

Once plan contents have been reviewed and applying is authorized, you can execute the saved plan:

```shell
terraform apply learning.tfplan
```

When passed a saved plan, Terraform applies the operations in that file without prompting interactively. Without a saved plan, `terraform apply` creates a new plan per its standard flow. [Terraform Apply](https://developer.hashicorp.com/terraform/cli/commands/apply).

Therefore, controlling plan files and matching them to the exact run is part of the workflow. Never pass an old plan file to another target or assume an arbitrary file with the same name was reviewed.

After apply:

| Verification | Meaning |
| --- | --- |
| Monitor ID | Exact newly managed resource |
| Dashboard ID | Exact asset and organization |
| Query/tags | Scope matches configuration |
| Draft status | Still matches expected learning status |
| Dashboard widget | Points to right ID and has right query |
| Data | Readable if telemetry source is set up |
| Subsequent plan | No unintended changes |

Re-running plan after completion checks configuration alignment within provider-tracked fields. "No changes" is a signal of alignment between config and provider data; it does not verify the full observability outcome.

If the graph is empty, check metric, tags, window, and permissions. Do not conclude Terraform failed simply because no data source is emitting yet.

In this lesson, the monitor is a draft; this is not a live notification test or a production alerting setup.

## 13. Protecting State, Plans, and Backends

The backend determines where Terraform stores state. [Backend Configuration](https://developer.hashicorp.com/terraform/language/backend).

Local state may fit an individual learning exercise in a controlled scope. When multiple people or runners manage resources, use an appropriate backend and access controls, plus versioning/recovery per storage capabilities.

Never treat state as a temp file you can delete to "reset Terraform". Losing the mapping can cause the next run to propose creating duplicates instead of recognizing existing resources.

State and plans can contain sensitive data. `sensitive = true` hides values in some CLI outputs, yet does not remove values from state/plan. [Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Distinguish:

```text
Secrets used to authenticate the provider:
Must be supplied and managed via the chosen mechanism.

Resource attributes:
Can contain sensitive data if managed resources hold them.

State/plan:
Must be protected by content, not only by what CLI redacts.
```

Do not assume every provider credential is handled identically. Keeping keys out of `.tf` files also does not automatically make all resource attributes in state safe to share.

Operational decisions required:

- Who can read/write state and plans?
- What protections does the backend provide?
- Who performs recovery when state or a run fails?
- How long are plan files retained, and who may fetch them to apply?
- Which runner is bound to the right target state?

Do not attach full state to broad tickets to ask about a small error. Extract appropriately scoped metadata and sanitized content.

## 14. State Locking Differs from the Dependency Lock File

The two uses of "lock" often cause confusion:

| Mechanism | What does it protect? |
| --- | --- |
| `.terraform.lock.hcl` | Provider dependency selections and package verification hashes |
| State locking | Prevents concurrent state writes when supported by the backend |

Terraform automatically uses state locking per backend capabilities on state-writing operations; not every backend supports it. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

If a lock error occurs, check whether another run is still active. Do not treat `-lock=false` as a default fix.

State locking also does not solve every contention type. Two root configurations using two different states can still manage the same monitor if someone created overlapping mappings.

Keep one clear management owner per resource. When handing over between states or tools, treat that as a dedicated task requiring exact IDs and sequence.

## 15. Adopting Existing Resources via Import

Datadog documents importing existing resources to manage them with Terraform or using data sources to reference them. [Manage Datadog with Terraform](https://docs.datadoghq.com/account_management/guide/manage-datadog-with-terraform/).

There are two distinct paths:

```text
Create path:
No matching remote object → new resource created.

Import path:
Remote object already exists → attach right ID to right address.
```

Do not re-import the monitor the example just created and already tracks in the same state. Likewise, never declare a new resource simply matching a UI name and expect Terraform to adopt it automatically.

With Terraform versions supporting import blocks, a structural example:

```hcl
import {
  to = datadog_monitor.queue_depth
  id = "123456789"
}
```

The ID above is illustrative and must be replaced with the real ID verified in the target organization and scope. The monitor resource supports importing by monitor ID per provider docs. [Monitor Import](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md#import).

The import workflow requires a destination resource block and matching mapping. [Terraform Import](https://developer.hashicorp.com/terraform/language/import).

Practical sequence:

1. Identify the resource and current owner.
2. Confirm it is not already managed by another state or tool.
3. Read the active configuration.
4. Prepare a resource definition reflecting the config to keep.
5. Select the right backend, credentials, and address.
6. Plan the import and inspect every diff.
7. Apply the import per workflow.
8. Verify IDs and run a subsequent plan.

Do not paste the learning draft monitor over an active alerting production monitor. If the resource block differs from the remote object, the plan may include changes after import.

"Import succeeded" does not mean all desired fields already match or that the query is sound. Review any remaining diffs before proceeding.

## 16. Resources and Data Sources Serve Different Ownership Roles

| Case | Approach |
| --- | --- |
| Team responsible for creating and maintaining | Resource with clear ownership |
| Need to read info about a resource managed elsewhere | Appropriate data source if supported by provider |
| Existing resource the team will take over | Import and maintain resource definition |
| Two teams want to write the same object | Clarify ownership first |

Data sources are for reading/referencing, not for taking over a resource's entire management lifecycle.

For example, a team managed by a platform group can be looked up for reference in another configuration. There is no need to create a duplicate team just because a monitor config wants that team reference. Data sources are documented by type in Datadog docs. [Resources and Data Sources](https://docs.datadoghq.com/account_management/guide/manage-datadog-with-terraform/).

Read the schema of the specific data source. Do not assume every resource type has an identically named data source or identical filters.

When referencing a remote ID directly, record who owns that ID and when it can change. Intentional referencing is different from copying an ID of unknown origin.

## 17. Handling Direct UI Changes

When a Terraform-managed resource is edited via the UI or another API, desired configuration and remote state may no longer align.

Example:

```text
Git:
critical queue depth = 20

UI after an emergency action:
critical queue depth = 30

Next plan:
Inspect how Terraform proposes to handle the difference.
```

Do not assume either side is right purely because it is newer.

An emergency edit may need to be kept; or it may have been a temporary test to revert. The sequence should clarify:

1. Who changed it and why?
2. Which state is chosen as desired?
3. Does code need updating?
4. Which fields does the next plan affect?
5. Is a second writer still modifying it?

If keeping the UI change, bring the matching configuration into code and review it as a meaningful change. If reverting to code, read the plan and apply within scope.

Do not add ignore rules for every field just to silence plan diffs. A quiet plan while two sources edit the same resource does not create clearer ownership.

For fields intentionally managed outside Terraform, establish explicit conventions and use supported resource features. Never use broad exclusions to mask an unexplained difference.

## 18. Changing a Threshold While Preserving Consistency

Suppose the lesson changes the illustrative threshold from 20 to 25.

Update the variable:

```hcl
queue_depth_critical = 25
```

in the appropriate value source for that run. This example is an assignment in a corresponding values file, not a line dropped arbitrarily into any `.tf` file.

Because both `query` and `monitor_thresholds.critical` reference the variable, both update consistently.

Plan review still needs to check:

| Aspect | Expectation |
| --- | --- |
| Resource | Right learning monitor |
| Query | New threshold, preserved scope |
| Thresholds | Matching value |
| Message/notifications | No unexpected changes |
| ID | Check whether plan updates or replaces |
| Dashboard reference | Remains aligned with managed monitor |

Do not assume every field change updates in place. Resource documentation and the actual plan show constraints.

If an unexpected replacement appears, stop to understand the cause—such as changing type, address, or another constraint. Do not read only the final summary count of changes.

After apply, verify the live query/threshold alongside its purpose. Never pick a threshold simply because 25 makes the alert stay quiet.

## 19. Refactoring Terraform Addresses Intentionally

Changing the label:

```text
datadog_monitor.queue_depth
→ datadog_monitor.queue_depth_learning
```

changes the Terraform address. Without explicit instructions, Terraform may treat the old resource as removed and the new resource as needing creation.

Terraform provides `moved` blocks to express an address change without destroying the resource merely due to renaming the address. [Refactor Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Example:

```hcl
moved {
  from = datadog_monitor.queue_depth
  to   = datadog_monitor.queue_depth_learning
}
```

At the same time, rename the resource block and update references in dashboards and outputs. Adding a `moved` block while leaving inconsistent code does not complete the refactor.

The plan must reflect preserving the remote object. Verify the ID is kept and check any accompanying field changes.

Do not reuse an old address for a resource with a different meaning without checking state. Stable addresses make reviews and handovers more reliable.

For moving between states, do not assume a `moved` block in an arbitrary root automatically handles every scenario. That needs a dedicated handover procedure tailored to the versions and tooling in use.

## 20. Deleting Resources and Unmanaging Are Two Different Tasks

| Intent | Desired outcome |
| --- | --- |
| Resource no longer needed | Delete the remote object cleanly per plan |
| Resource remains active under new management | Hand over ownership/state properly |
| Rename/move address in config | Keep exact object and update mapping |
| Delete local files to retry | Not a lifecycle management workflow |

Removing a managed resource from configuration can propose deleting the remote object on the next plan. Read the plan before applying.

For monitors/dashboards, check relationships before retiring:

- Is the monitor serving live on-call operations?
- Do SLOs, composite monitors, or other resources reference it?
- Is the dashboard still used in runbooks or investigations?
- Has a new owner received the exact ID?
- Have related outputs and docs been updated?

Never destroy an entire root configuration to clean up one small resource if other resources in it must stay.

Untracking from state does not delete the remote object. Conversely, deleting an object in the UI while leaving the resource in code can cause Terraform to propose recreating it on reconciliation.

State the desired outcome clearly before picking an action. In this exercise, only retire learning resources created for the exercise with confirmed ownership.

## 21. Multiple Environments Need Explicit Targets and State

An `environment` variable typically affects names, tags, and queries. It does not by itself select the Datadog organization, credentials, or backend.

A complete target definition:

```text
Target name:
Organization:
Datadog site/API base:
Authentication identity:
Backend/state location:
Input values:
Managed resource scope:
```

You can organize multiple root configurations or a module layout fitting the project. Pick an organization that lets reviewers see the target before execution, not just minimize lines of code.

Never run the same code with production credentials assuming `env:learning` creates a sandbox organization.

When using multiple provider configurations or aliases, pass the exact provider to each resource/module per Terraform schema. Do not rely on module names to infer credentials.

For this lesson, keeping one clear learning target is enough. Expand structure only when requirements and ownership are defined.

## 22. CI Must Preserve the Link Between Code, Plan, and Apply

A workflow can look like:

```text
Configuration change
→ format check and validate
→ plan for right target
→ review proposed changes
→ apply exact plan in authorized task
→ verify and store required evidence
```

Do not let untrusted code alter the backend or provider host and receive write-capable credentials.

Retain metadata:

| Data | Purpose |
| --- | --- |
| Commit/configuration revision | Know which code generated the plan |
| Provider lock selection | Know which dependency was used |
| Target/site/state | Know the execution destination |
| Run identifier | Link plan and apply |
| Plan summary and appropriate diff | Understand impact |
| IDs and verification results | Reconcile resources after change |

Do not publish full binary plans or state in broadly readable artifacts just because a pipeline wants to share a summary.

When using `terraform plan -detailed-exitcode`, codes 0, 1, and 2 represent no changes, error, and changes present, respectively. Code 2 is not a plan error. [Plan Exit Codes](https://developer.hashicorp.com/terraform/cli/commands/plan#other-options).

A pipeline must handle that meaning properly while still blocking apply on real errors or target mismatches.

## 23. A Failed Apply Does Not Mean Nothing Changed

Terraform does not automatically roll back an entire partially executed apply. After an error, some resources may have been created/modified and state updated for known changes. [Apply Errors](https://developer.hashicorp.com/terraform/cli/commands/apply#errors-during-an-apply-operation).

Hypothetical example:

```text
Monitor is created.
Dashboard hits a configuration error.
Apply exits with an error.
```

Do not delete state and rerun from scratch. That destroys the record that helps identify the monitor already created.

Instead:

1. Read the error and involved resources.
2. Inspect state alongside matching remote objects.
3. Identify what succeeded and what remains incomplete.
4. Fix the root cause, such as widget schema or permissions.
5. Generate a new plan for the current state.
6. Apply remaining changes per review results.

If a request timed out and it is unclear whether an object was created, reconcile identifiers and live resources. Do not recreate manually just to turn a pipeline green.

Keep sanitized error logs so the next person has sufficient evidence.

## 24. Upgrading the Provider Is a Dependency Change

A new provider can add resources/fields, fix behavior, or change how remote data is read. Do not bundle a version upgrade with major resource changes if that makes diffs hard to explain.

A sequence:

1. Pick a version and read relevant release notes/docs.
2. Update the version constraint intentionally.
3. Run init per appropriate dependency update steps.
4. Review the lock file.
5. Validate and plan across the chosen scope.
6. Explain resulting diffs.
7. Apply once scope and impact are clear.

`terraform init -upgrade` allows re-selecting providers within constraints; it does not override a still-present exact version constraint. [Dependency Installation Behavior](https://developer.hashicorp.com/terraform/language/files/dependency-lock#dependency-installation-behavior).

Upgrading the provider does not automatically switch every Datadog HTTP operation to v2. The provider uses whichever APIs fit the resources it supports.

Never delete the lock file, drop version constraints, or disable validation all at once just to bypass an error. Those actions alter multiple assumptions before the root cause is understood.

## 25. Exercise Managing Two Learning Resources

### Preparation

Select an authorized target and document organization, site, credentials method, state, and owner completely.

Use the cross-checked provider/version and schema. Keep both sample resources inside the learning scope; the metric needs a data source if you want to verify the graph.

### Create New

1. Prepare configuration files.
2. Init and check formatting/validation.
3. Create a saved plan.
4. Read each resource action.
5. Apply per authorized workflow.
6. Record the monitor ID and dashboard ID.
7. Verify scope, draft status, and widget link.
8. Run a reconciliation plan when needed.

Never record "tested live alerting" if you only created a draft monitor.

### Modify

Change the illustrative threshold in one value source. Verify both query and thresholds update together, keep scope intact, and inspect actual update/replace actions.

After applying, record remote values and reconciliation results.

### Existing Resources

This is an alternate practice path: pick an existing learning resource not yet managed by another state. Prepare a matching definition and build an import plan.

Never use production IDs or import a resource into two places for an exercise.

### Finish and Handover

Prepare a record:

```text
Configuration:
Provider version:
Organization/site:
State/backend:
Resource addresses and IDs:
Owner:
Plan/apply results:
Post-apply verification:
Known manual changes:
Plan to retain or retire resources:
Unverified items:
```

The exercise succeeds when resources have clear ownership, are managed by the right state, and every proposed change is understood before execution.