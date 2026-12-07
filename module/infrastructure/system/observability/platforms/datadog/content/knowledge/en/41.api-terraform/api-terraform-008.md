# Importing Existing Resources and Handling Configuration Drift

A monitor was created in the UI, a dashboard already has active users, and an SLO references that monitor. Bringing them into Terraform should not start by creating brand-new objects with the same names. You need to adopt the exact objects, preserve their identifiers, and decide which configuration will be managed from here on.

After importing, the work is not finished. If HCL differs from what is running, the next apply can edit queries, change thresholds, or replace a list of processors. Handling configuration drift therefore includes understanding differences, tracing the source of changes, and deciding how to synchronize intentionally.

This lesson uses a mock monitor for `checkout-api` in `lab`. IDs, queries, and commands are illustrative for a test environment; never run them against live resources simply because they appear in the text.

## 1. See Clearly the Three Objects Being Compared

| Object | Contents | Role in management |
| --- | --- | --- |
| Terraform configuration | HCL describing desired state | Determines which attributes should be managed |
| Terraform state | Maps resource addresses to remote objects and stored state | Tells Terraform which object it is working with |
| Object in Datadog | Actual monitor/dashboard/SLO/log configuration | Effective configuration on the platform |

Import establishes the link between an existing resource and a managed resource address. It does not by itself explain the rationale for every attribute or decide that subsequent changes should be accepted.

Terraform supports adopting existing resources into a workspace; the import flow requires an appropriate identifier and destination address in state. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

```mermaid
flowchart LR
    A["Datadog object with existing ID"] -->|"Import"| B["Resource address in state"]
    C["Desired HCL config"] --> D["Plan: read live state and compare"]
    B --> D
    A --> D
    D --> E["Decide how to handle differences"]
    E --> F["Configuration and behavior verified"]
```

### A Successful Import Does Not Mean Configuration Matches

Suppose a live monitor has a 10% threshold, while the HCL resource specifies 5%. Importing can attach the right ID into state, and the next normal plan will show a change toward the desired config. If applied without reading the plan, adoption gets mixed together with a functional change.

The goal of the initial adoption should be stated clearly: either solely bring the existing resource under management, or simultaneously alter part of the configuration. For critical resources, separating the two goals helps reviewers understand each impact.

## 2. Inventory Before Touching State

### 2.1. Confirm Where It Is Managed

Verify the right repository/root module, backend, workspace, organization/site, and provider configuration. Identical resource addresses in two different states do not mean they manage the same organization.

Write a secret-free adoption record:

```text
Resource: checkout error rate monitor in lab
Datadog organization/site: confirmed
Remote identifier: monitor ID taken from real object
Intended Terraform address: datadog_monitor.checkout_errors
Backend/workspace: where management responsibility will reside
Provider/Terraform version: selected and tested versions
Current owner and post-handover owner:
Dependent consumers: SLOs, dashboards, composite monitors, or runbooks
Other write sources: UI, API scripts, jobs, or other workspaces
Goal of this adoption: preserve current behavior or apply separately documented changes
```

Never import an object already managed by another state without handing over ownership. Two management sources can continuously overwrite the same object even as each reports success.

### 2.2. Read Configuration and Consumers

Read the monitor's query, thresholds, grouping, missing-data behavior, and notifications. For dashboards, read widgets/variables; for SLOs, confirm SLI type and source; for log configurations, read filters, processors, and relevant ordering lists.

Keep the ID in the record. Identical names are not enough to distinguish cloned monitors or recreated dashboards. Check consumers referencing the ID before treating a replace action as harmless.

### 2.3. Protect State and Artifacts

State and plans can contain resource details, metadata, or sensitive values. Marking a value `sensitive` does not remove it from saved state/plan files. Apply access controls and storage policies rather than putting artifacts in widely shared locations. [Manage sensitive data in Terraform](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Commands that inspect state or JSON plans can also output extensive data. Share only the diff needed for investigation, properly scrubbed, along with resource IDs and definition versions.

## 3. Pick the Exact Import ID and Resource Address

Import IDs are defined by the provider/resource. Do not apply a single rule across all Datadog resources.

| Resource | Identifier type to check | Common pitfall |
| --- | --- | --- |
| `datadog_monitor` | Monitor ID | Monitor name is not the ID |
| `datadog_dashboard` | String dashboard ID | Copying title or full URL as ID |
| `datadog_service_level_objective` | String SLO ID | Taking source monitor ID instead of SLO ID |
| `datadog_logs_index` | Index name per resource import format | Guessing monitor format applies to indexes |

Check the Import section of docs matching your version: [Monitor](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md), [Dashboard](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/dashboard.md), [Service Level Objective](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/service_level_objective.md), [Logs Index](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

### 3.1. Target Address Must Match Configuration Structure

Root resource example:

```text
datadog_monitor.checkout_errors
```

If the resource sits inside a module or uses `for_each`, the address must include the corresponding module path/instance key. Address format example:

```text
module.checkout.datadog_monitor.errors["lab"]
```

An address is valid only when that exact module/resource/key structure exists. For CLI commands, brackets and quotes must also be passed intact according to the shell in use. Import blocks express addresses more clearly in HCL; they do not substitute for confirming the exact instance.

### 3.2. Verify Whether It Is Already Managed

In the right workspace, state inspection commands can include:

```text
terraform state list
terraform state show datadog_monitor.checkout_errors
```

Do not infer from an address being absent in this state that the object is unmanaged everywhere. Cross-check inventories and owners of related pipelines/repositories before creating a new link.

## 4. Import Workflow with Reviewable Configuration

### 4.1. Prepare the Resource Based on Current State

The resource below only illustrates a lab monitor whose configuration is assumed known. When adopting other resources, preserve all managed attributes from the live configuration rather than overwriting them with sample values.

```hcl
resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: check checkout-api error rate."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > 0.05"

  monitor_thresholds {
    critical = 0.05
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

The metric in this example ranges from 0–1, so `0.05` corresponds to 5%. A real monitor may use completely different units and queries. Other fields such as routing, evaluation, or missing-data must be reconciled individually when writing adoption configuration.

### 4.2. Declare the Import Mapping

```hcl
import {
  to = datadog_monitor.checkout_errors
  id = "123456789"
}
```

The ID above is an example. Replace it with the confirmed ID belonging to the target organization and lab monitor to adopt. The destination resource must match the `to` address. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

### 4.3. Inspect the Plan Before Applying Import

In a project with the right provider, backend, and credentials:

```text
terraform init
terraform validate
terraform plan -out=import.tfplan
```

Verify that the plan imports exactly the one intended object and check whether any update, create, destroy, or replace actions accompany it. The goal of preserving current state must be evaluated across the entire plan, not just the "to import" line.

If the plan proposes altering messages, queries, or dropping tags unintentionally, fix HCL to match current state or document that change as a separate task. Do not apply while promising to fix it later once you already see it alters live behavior.

When workflow permits applying the reviewed plan in a test environment:

```text
terraform apply import.tfplan
```

This command applies the plan contents, so it can include other resource changes if they are in the plan. Never assume every apply with an import block is a state-only operation.

### 4.4. Read Back After Import

Confirm the resource address maps to the right ID. Run a normal plan and inspect remaining differences; cross-check monitor configuration in Datadog and observability behavior to preserve.

If after importing the plan wants to create a new monitor, delete a resource, or change many unexplained fields, the adoption goal is not met yet. Record what was imported and what config still needs alignment instead of marking everything complete.

## 5. When HCL Does Not Exist Yet: Generating Config as a Starting Point

Terraform can generate HCL for resources declared in import blocks that do not yet have corresponding resource configuration. Generated configuration is a template to review, adjust, and organize; it is not a verified business specification. [Generating configuration](https://developer.hashicorp.com/terraform/language/import/generating-configuration).

This is an alternative branch to writing the resource yourself in the previous section. Never keep two resource definitions with the same address at the same time.

### 5.1. Prepare the Import Block and Provider

Declare the import pointing to the address to manage using the real ID of the test resource. Provider configuration must select the right site/organization and credentials able to read resources. Use Terraform/provider versions supporting this workflow.

Then run the illustrative command in a test project:

```text
terraform plan -generate-config-out=generated.checkout.tf
```

The output path must be a new, non-existent file. If the resource already has configuration, do not expect this flag to overwrite it. Documentation also notes possible conflicting arguments from complex schemas; fix the generated config and re-plan. [Generating configuration workflow](https://developer.hashicorp.com/terraform/language/import/generating-configuration).

### 5.2. Review Generated Config by Attribute Group

For monitors, review query, thresholds, grouping, message/routing, and evaluation values. For dashboards, review widgets, variables, and links. For logs, inspect lists and order, not just filters.

Do not delete every field that looks like a default just to shorten HCL. Dropping a field may cause the provider to apply a different default on a future update. Conversely, do not keep a meaningless value merely because the tool emitted it. Decide based on schema and actual configuration to manage.

Replace literal IDs with references when related resources are truly managed in the same configuration or have an appropriate lookup. Track dependencies on out-of-scope objects in inventory rather than duplicating them just so everything has a resource in HCL.

### 5.3. Check Plan After Editing HCL

The plan must reflect the exact adoption goal. If preserving behavior, explain remaining differences before applying. If functional changes are intentionally bundled, state their impact and verification; do not call the entire plan "import only".

Once import finishes, organize code and records per project conventions. Import evidence can be retained in management history; avoid leaving stale import blocks conflicting with resource addresses after refactoring.

## 6. CLI Import: Understanding Its Effect on State

The CLI provides `terraform import ADDRESS ID`: it looks up the object by ID and binds it into state at the specified address. ID format depends on the resource. [terraform import command](https://developer.hashicorp.com/terraform/cli/commands/import).

Example for the lab monitor with its resource block prepared:

```text
terraform import datadog_monitor.checkout_errors 123456789
```

The command does not substitute for writing desired HCL. After importing, a normal plan may still propose updating the object toward the written resource block.

### 6.1. Pick One Workflow and Check State After Running

Import blocks put adoption mappings into configuration so you can review a plan alongside other changes. CLI import is useful in workflows needing direct mapping operations. Do not run both paths back-to-back simply because one threw an error before understanding current state.

If CLI import fails or is interrupted, check whether the resource address is in state yet, which ID is attached, and the object's live config. Never delete state and re-import everything in bulk to start over.

### 6.2. Avoid Editing State Files Directly

Use supported state management commands and backend backup/versioning procedures. State holds metadata and internal links; manual text editing is not a routine way to make a plan empty.

On state lock errors, identify which run holds the lock and how the backend supports locking. Locking prevents concurrent writes to the same state; do not disable it to bypass an active run. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

A workspace lock also cannot coordinate people editing resources via the UI or another state. Ownership from the inventory remains essential.

## 7. Detecting Drift and Reading Change Direction Correctly

Drift occurs when an object is modified outside the managed config flow, causing live state to no longer match the data Terraform uses for planning. When differences appear, you must decide whether to accept the live change or bring the object back to desired config. [Manage resource drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift).

### 7.1. Example: Monitor Threshold Changed in the UI

Suppose after deployment:

| Location | Threshold value |
| --- | --- |
| Managed HCL | 0.05 |
| State from last successful run | 0.05 |
| Monitor in Datadog after UI edit | 0.10 |

A normal plan after reading live state may propose updating from the current `0.10` back to the HCL value `0.05`. The snippet below only illustrates diff direction, not full output:

```text
~ query = "... > 0.10" -> "... > 0.05"
~ monitor_thresholds {
    ~ critical = "0.10" -> "0.05"
  }
```

Do not misread the left side as the config you want to apply and the right side as what someone just edited. Distinguish reports of out-of-band changes from the actions Terraform plans to take.

In this example, if 10% was a valid emergency decision, applying the normal plan would revert that decision. If 10% was a mistake, planning back to 5% may fit—yet you still need to check query, units, routing, and the edit source so the mistake does not repeat.

### 7.2. A Plan Diff Alone Is Not Enough to Call Every Difference Drift

A diff can also come from recently edited HCL, different input variables, a different workspace/provider, or changed provider defaults/schemas. Before concluding, compare commits, variables, provider versions, and the run's credentials/organization.

If a plan suddenly wants to change many monitors across different services, check shared config and the execution environment. Do not fix it by opening a giant PR forcing every difference back to code without knowing why they appeared.

### 7.3. Trace the Source of Change

Use Audit Trail, CI/CD history, and conversations with resource owners to find the actor, timestamp, before/after fields, and purpose. A service account in audit logs must be traced back to a job/commit; an actor name alone does not explain why config changed.

For monitors, separate query/threshold edits from notification edits. For SLOs, separate targets from SLI sources. For logs, inspect both event scope and shared ordering. Evidence guides action rather than merely counting drifted fields.

## 8. Refresh-Only Syncs State, Not Your HCL

`terraform plan -refresh-only` lets you preview changes to be recorded into state from live status. Applying refresh-only updates state/outputs to match remote objects without modifying remote objects to match HCL. [Manage resource drift — refresh-only](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift).

Illustrative workflow with preview:

```text
terraform plan -refresh-only -out=refresh.tfplan
```

After verifying the expected state updates, if the test environment's process permits writing state:

```text
terraform apply refresh.tfplan
```

Never run this apply step out of habit just to "clear drift warnings". It changes the managed record, so you must know what it records.

### 8.1. What Happens to the 0.10 Threshold?

After refresh-only, state may record live status 0.10, while HCL still says 0.05. A subsequent normal plan will still propose moving the monitor back to 0.05. Refreshing state alone does not accept the change at the desired configuration layer.

If deciding to keep 0.10, update HCL/source variables accordingly and run a normal plan to check final state. If deciding to return to 0.05, use a reviewed update plan and verify behavior afterward.

### 8.2. Avoid Confusing with the Legacy Refresh Command

`terraform refresh` is deprecated; docs describe it as equivalent to a refresh-only apply with auto-approve, meaning there is no plan review step as users might assume. Use the plan/apply refresh-only workflow when inspecting state updates. [terraform refresh command](https://developer.hashicorp.com/terraform/cli/commands/refresh).

Never use `-refresh=false` to make differences vanish and claim the environment is in sync. It changes how live state is read, without fixing the source of drift or the managed definition.

## 9. Choose a Resolution with Clear Ownership

| Decision | Action on management source | Completion evidence |
| --- | --- | --- |
| Keep out-of-band change | Update HCL/variables to accepted values | Clean normal plan and verified behavior |
| Revert unintended change | Keep/fix desired HCL, apply reviewed update plan | Object returns to right config and bad writer addressed |
| Hand over partial attributes | Document owner rules and configure bounded ignore if appropriate | Known which fields Terraform skips, checked separately |
| Move object to another manager | Execute verified state/config handover | Only one source remains responsible for writes |

When intentional code edits and drift exist together, separate them in reports and plan reviews. Reviewers need to know which actions implement new requirements and which resolve existing differences.

Never stop at an empty plan if monitoring is broken. A valid query with no data, wrong recipients, or overly broad exclusions can remain stably broken across both code and live state.

## 10. Use Lifecycle According to Real Management Responsibility

### 10.1. ignore_changes Is Not a Cure-All for Drift

`ignore_changes` ignores specified attributes during update planning; those attributes are still evaluated on resource creation. It fits intentional co-ownership with another system, not hiding unexplained differences. [Lifecycle — ignore_changes](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/#ignore_changes).

Illustrative snippet inside a resource with a `tags` field:

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

For a monitor, ignoring all `tags` may also ignore changes to `service`, `env`, or owner that you still want controlled. Before using it, document which team manages tags, allowed change scope, and how they are checked outside Terraform.

Do not ignore queries/thresholds or whole widget lists just to shorten a plan after importing. If those fields are the target of management, ignoring them blinds you to critical changes.

`ignore_changes = all` is not a read-only mode: Terraform can still create and destroy the resource even if it does not propose attribute updates under that rule. [Lifecycle reference](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/).

### 10.2. prevent_destroy Has Explicit Scope

`prevent_destroy = true` makes Terraform reject a destroy plan while the rule remains in configuration. It does not protect against deleting the resource block itself, nor does it block someone with direct delete permissions in Datadog. [Lifecycle — prevent_destroy](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/#prevent_destroy).

It is a workflow guardrail, not a substitute for ownership, platform permissions, and dependency checks. A monitor referenced by an SLO still needs a proper transition plan when replacing the object.

## 11. Refactoring Addresses Differs from Re-Importing Objects

When renaming a resource address or moving a resource into a module within the same management scope, keep the mapping to the existing object. Never import a second copy of the same ID to work around a code rename.

Terraform supports `moved` blocks to represent moving addresses without treating it by default as deleting the old object and creating a new one. [Refactor modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Address rename example:

```hcl
moved {
  from = datadog_monitor.checkout_errors
  to   = datadog_monitor.checkout_error_rate
}
```

The destination resource block must be renamed to `checkout_error_rate`; related references and remaining import blocks must also be updated. Then plan to confirm the ID is preserved and no functional changes slip in outside the refactor.

This example is not an automatic procedure for moving between two independent backends/states. Moving ownership across workspaces requires a coordinated plan so neither two writers nor an unowned gap occur.

### 11.1. state rm Does Not Make Resources Disappear

`terraform state rm` removes the binding in state without deleting the remote object. If the resource remains in HCL, the next plan may want to create a new object for the forgotten address, causing duplicates or conflicts. Docs also describe `removed` blocks for representing unmanaging inside a plan-based workflow. [terraform state rm](https://developer.hashicorp.com/terraform/cli/commands/state/rm).

Do not use dropping bindings as a routine way to eliminate drift. During handovers, decide clearly who keeps the object, update code/state via supported workflows, and confirm only one source still intends to manage it.

If only renaming in code within the same state, consider address refactoring instead of forgetting and re-importing. If suspecting a wrong ID was imported, pause applies, check mappings, and use a backed-up state repair process—never apply a plan that might touch the wrong object.

## 12. Detecting Differences in CI Without Auto-Reverting

A check job can run a normal plan from a defined commit and variables, then report differences for owners to evaluate. Do not treat every diff as an order to auto-apply back to code.

With `terraform plan -detailed-exitcode`, code 0 means success with no changes, 1 means error, and 2 means success with changes. Code 2 is not a plan failure. [terraform plan — detailed exit code](https://developer.hashicorp.com/terraform/cli/commands/plan/#other-options).

PowerShell handling example for configured projects/runners:

```powershell
terraform plan -detailed-exitcode -out=drift.tfplan
$planExit = $LASTEXITCODE

switch ($planExit) {
    0 { 'PLAN=NO_CHANGES' }
    2 { 'PLAN=CHANGES_PRESENT; classify and inspect required' }
    default { throw 'Plan did not complete successfully; inspect sanitized errors.' }
}
```

The script does not apply. It classifies outcomes without claiming every difference is drift. It might be running against a commit that just changed HCL or variables; reports must carry that context.

### 12.1. Evidence to Include in Job Output

- Commit, Terraform/provider versions, and target workspace/backend.
- Organization/site, consumer identity, and check timestamp.
- Resource address/ID, proposed action, and meaningful fields.
- Classification: intended code change, confirmed drift, or unknown cause.
- Accountable owner and links to evidence like Audit Trail/related runs.
- Limits: unread resources, permission errors, API errors, or skipped checks.

Never report "no drift" when plan failed due to missing credentials. Nor report the whole organization clean when the job only manages a small subset of resources in state.

### 12.2. Keep Plans and Outputs Appropriately Restricted

Saved plans and JSON outputs can hold sensitive configuration details. Restrict artifact read access and retention per policy; notifications should include only needed diffs, IDs, and links to controlled storage.

If out-of-band changes occur after a plan was reviewed, the deployment run must check current state/plans appropriately before applying. Never use a stale plan file as the basis for a different remediation goal.

## 13. Datadog-Specific Considerations

### 13.1. Monitor and SLO Dependencies

Preserving monitor IDs keeps consumers pointing to the right object during adoption. If a plan proposes replacing a monitor, check SLOs/composite monitors, runbooks, and links before accepting.

Syncing configuration does not guarantee the SLI still means the same thing. Changing a monitor query/threshold can be configuration drift and simultaneously a change in how a monitor-based SLO evaluates. The SLO owner needs to weigh in on keeping or reverting.

### 13.2. Dashboards with Large Widget Lists

After generating or writing dashboard HCL, review all changes to widgets/variables. Omitting part of a dashboard in desired config can become a plan to strip widgets down, rather than meaning "leave the rest unmanaged".

Check identical time ranges and filter variables before/after. A dashboard with zero diff that points to the wrong metric or stopped receiving data still needs telemetry-path investigation.

### 13.3. Log Configurations Have Shared Scope

An individual pipeline and the organization-wide pipeline order are two different managed objects. `datadog_logs_pipeline_order` docs require at most one resource per organization and note updates can overwrite concurrent changes to ordering. [datadog_logs_pipeline_order](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_pipeline_order.md).

Importing another order resource into every service workspace will not improve ownership. Pick an owner for the shared config and inspect pipelines/indexes outside the service being adopted.

For `datadog_logs_index`, import uses the index name, and index names cannot be updated in place per schema. Do not interpret a plan creating a new index due to renaming as a simple label edit. [datadog_logs_index](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

Drift in filters, exclusions, or retention also impacts investigation coverage and usage. Before reverting or keeping changes, determine which log set is affected and what data may no longer be queryable. A clean plan later does not recover logs that were not stored under prior settings.

## 14. Practice Scenarios and Completion Record

### Scenario A — Adopting an Existing Monitor

Prepare a lab monitor with a known ID and configuration. Record owner, consumers, and state location; confirm no other workspace manages the same object.

Choose an import block with hand-written HCL or config generation. Inspect the plan aiming to preserve behavior, complete adoption in a test environment, and verify address–ID mapping and a subsequent normal plan.

Passing evidence includes right ID, desired config left intact without unintended edits, and the monitor still exhibiting defined observability behavior. A line saying "Import complete" is not enough.

### Scenario B — Valid Drift to Keep

Once synced, make a controlled edit to one attribute on the test resource in the UI. Record timestamp, reason, and before/after values. Run plan to read the change direction.

Decide to keep the out-of-band change: update HCL/source variables, check normal plan, and cross-check config. If rehearsing refresh-only, explain separately what gets written to state and why HCL still needs updating.

### Scenario C — Wrong Drift to Revert

Make another test edit that violates design. Gather evidence of the change source, inspect the plan returning the resource to desired config, and apply within test-environment permissions.

Verify both config and behavior, and address whatever source might reintroduce the wrong value. Do not just fix the UI while leaving old HCL/automation as before.

### Scenario D — Refactoring While Keeping the Object

Rename the test monitor's resource address using an appropriate `moved` block and update references. The plan must show moving the mapping, not creating a new monitor just because the block name changed.

Afterward, verify ID, consumers, and normalize configuration per repository conventions. Do not use this same example to infer procedures for moving state across backends.

### Handover Record

| Item | Question to answer |
| --- | --- |
| Mapping | Which resource address maps to which ID/organization? |
| Ownership | Who manages the object and which fields are out of scope? |
| Configuration | Which commit/variables hold the current definition? |
| Import | Which workflow, timestamp, and accompanying changes were confirmed? |
| Drift | Which values changed, from what source, and what keep/revert decision was made? |
| Evidence | Which plans, resource states, and behaviors were verified? |
| Limits | Which consumers, fields, or timeframes remain unverified? |

A good import preserves the right object and builds a clear management foundation. Good drift handling aligns configuration, state, and live state behind an owner's decision while preserving alerting, investigation, and data management that observability systems must deliver.